"""Offline tests for C09 orchestration helpers (no Unreal, no network)."""
import datetime
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.c09_orchestration import core, gen_wrappers, integrity, prepare_run, run_dag, run_group, ue_lock_core

EXAMPLES = ROOT / "tools" / "c09_orchestration" / "examples"


def sample_dag():
    return {
        "root": ".",
        "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2, "max_retries_failed_no_mutation": 1},
        "locks": {"scope_locks": ["/Game/Benchmarks/C09/Test/World", "/Game/Benchmarks/C09/Test/Art", "/Game/Benchmarks/C09/Test/Integration"]},
        "tasks": {
            "preflight": {"status": "done", "depends_on": [], "read_only": True},
            "world": {"status": "pending", "depends_on": ["preflight"], "write_scope": "/Game/Benchmarks/C09/Test/World"},
            "art": {"status": "pending", "depends_on": ["preflight"], "write_scope": "/Game/Benchmarks/C09/Test/Art"},
            "barrier": {"status": "pending", "depends_on": ["world", "art"], "read_only": True},
            "integrator": {"status": "pending", "depends_on": ["barrier"], "write_scope": "/Game/Benchmarks/C09/Test/Integration"},
        },
    }


def valid_proof(**overrides):
    proof = {"external": True, "dirty_memory": False, "workers_absent": True,
             "operations_in_flight": False, "verified_by": "supervisor-external-check",
             "verified_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    proof.update(overrides)
    return proof


def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj), encoding="utf-8")


def make_dir_link(link, target):
    link = str(link); target = str(target)
    if os.name == "nt":
        proc = subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True, text=True)
        if proc.returncode == 0:
            return True
        try:
            os.symlink(target, link, target_is_directory=True)
            return True
        except OSError:
            return False
    try:
        os.symlink(target, link, target_is_directory=True)
        return True
    except OSError:
        return False


def remove_dir_link(link):
    link = str(link)
    try:
        if os.path.islink(link) or (hasattr(os, "isjunction") and os.path.isjunction(link)):
            try:
                os.unlink(link)
            except OSError:
                os.rmdir(link)
    except OSError:
        pass


def good_manifest(agent="World", scope="/Game/Benchmarks/C09/R1/World", assets=None, session_id="s1"):
    return {
        "status": "PASS", "assets": list(assets if assets is not None else ["/Game/Benchmarks/C09/R1/World/PCG_C09"]),
        "dependencies": [], "placement": {}, "bindings": {}, "tests": [], "blockers": [],
        "run_id": "R1", "agent": agent, "task": agent, "session_id": session_id, "scope": scope,
    }


def external_report(assets, manifest_sha256=None):
    rows = {a: {"exists": True, "load_ok": True, "compile_ok": True, "sha256": "deadbeef" + str(i)}
            for i, a in enumerate(assets)}
    report = {"ok": True, "external": True, "assets": rows}
    if manifest_sha256 is not None:
        report["manifest_sha256"] = manifest_sha256
    return report


class AuditRegressionTests(unittest.TestCase):
    def test_incident_identity_timestamp_and_session_are_required(self):
        expected = {"incident_id": "new", "task": "world", "session_id": "ses-new"}
        now = time.time() - 0.1
        self.assertFalse(core.validate_reconciliation_proof(valid_proof(), expected=expected)["ok"])
        self.assertFalse(core.validate_reconciliation_proof(
            valid_proof(**expected, verified_utc="2000-01-01T00:00:00Z"),
            expected=expected, not_before_epoch=now)["ok"])
        self.assertFalse(core.validate_reconciliation_proof(
            valid_proof(incident_id="new", task="world", session_id="ses-old"), expected=expected)["ok"])
        self.assertTrue(core.validate_reconciliation_proof(
            valid_proof(**expected), expected=expected, not_before_epoch=now)["ok"])

    def test_shared_pool_and_quarantine_written_before_lease_release(self):
        from contextlib import contextmanager
        with tempfile.TemporaryDirectory() as td:
            pool = os.path.join(td, "common")
            orig_lease = core.writer_lease
            class TimeoutMcp:
                def __init__(self, *a, **k): pass
                def execute_python(self, *a, **k):
                    raise ue_lock_core.McpError("TRANSPORT_AMBIGUOUS", "timeout", ambiguous=True)
                def close(self): pass
            observed = []
            @contextmanager
            def lease(*args, **kwargs):
                with orig_lease(*args, **kwargs) as row:
                    yield row
                    observed.append(bool(ue_lock_core.find_quarantine("/Game/Other", pool)))
            with mock.patch.object(core, "shared_locks_root", return_value=pool), \
                 mock.patch.object(core, "writer_lease", lease), \
                 mock.patch.object(ue_lock_core, "Mcp", TimeoutMcp):
                rc = ue_lock_core.run(root=os.path.join(td, "a"), port=8000, config="C09",
                                      agent="A", scope="/Game/A", code="print(1)")
                self.assertEqual(rc, 1)
                self.assertEqual(observed, [True])
                with mock.patch.object(ue_lock_core, "Mcp") as never:
                    rc = ue_lock_core.run(root=os.path.join(td, "b"), port=8000, config="C09",
                                          agent="B", scope="/Game/B", code="print(2)", host="localhost")
                    self.assertEqual(rc, 1)
                    never.assert_not_called()
            self.assertEqual(core.instance_key("localhost"), core.instance_key("127.0.0.1"))

    def test_queued_writer_rechecks_quarantine_after_acquire(self):
        from contextlib import contextmanager
        with tempfile.TemporaryDirectory() as td:
            locks = os.path.join(td, "locks")
            orig_lease = core.writer_lease
            @contextmanager
            def lease(*args, **kwargs):
                with orig_lease(*args, **kwargs) as row:
                    ue_lock_core.quarantine_scope("/Game/Other", locks)
                    yield row
            with mock.patch.object(core, "writer_lease", lease), mock.patch.object(ue_lock_core, "Mcp") as never:
                self.assertEqual(ue_lock_core.run(root=td, locks_root=locks, port=8000, config="C09",
                                                 agent="A", scope="/Game/A", code="print(1)"), 1)
                never.assert_not_called()

    def test_historical_costs_survive_role_pointer_replacement(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td, "sessions")
            write_json(folder / "history/old.json", {"agent": "World", "session_id": "s1", "cost": 0.02})
            write_json(folder / "World.result.json", {"agent": "World", "session_id": "s2", "cost": 0.03})
            write_json(folder / "World.session.json", {"agent": "World", "session_id": "s2"})
            report = run_group.aggregate_result_files_report(str(folder))
            self.assertEqual(set(report["unique"]), {"s1", "s2"})
            self.assertAlmostEqual(sum(x["cost"] for x in report["unique"].values()), 0.05)
            self.assertFalse(report["missing_cost_agents"])
            write_json(folder / "World.session.json", {"agent": "World", "session_id": "s3"})
            report = run_group.aggregate_result_files_report(str(folder))
            self.assertIn("World", report["missing_cost_agents"])
            self.assertIsNone(report["unique"]["s3"]["cost"])
            row = run_dag._merge_session_row(None, {"agent": "World", "session_id": "s1", "cost": 0.02})
            row = run_dag._merge_session_row(row, {"agent": "World", "session_id": "s3"})
            self.assertTrue(row["cost_missing"])
            self.assertAlmostEqual(row["cost"], 0.02)


class ConfigAndScopeTests(unittest.TestCase):
    def test_expand_vars_fails_closed_without_echoing_secret(self):
        self.assertEqual(core.expand_vars({"a": "${ROOT}/x", "b": ["${N}"]}, {"ROOT": "C:/r", "N": "2"}), {"a": "C:/r/x", "b": ["2"]})
        with self.assertRaises(core.ConfigError) as ctx:
            core.expand_vars("${MISSING_VALUE}", {})
        self.assertIn("MISSING_VALUE", str(ctx.exception))
        self.assertNotIn("secret", str(ctx.exception))

    def test_load_config_makes_paths_absolute_and_rejects_missing_vars(self):
        with tempfile.TemporaryDirectory() as td:
            cfgp = Path(td, "cfg.json")
            cfgp.write_text(json.dumps({"root": "run", "project_content": "proj/Content",
                                        "ue": {"project_file": "p.uproject"}}), encoding="utf-8")
            cfg = core.load_config(cfgp, {})
            self.assertTrue(os.path.isabs(cfg["root"]))
            self.assertTrue(os.path.isabs(cfg["project_content"]))
            self.assertTrue(os.path.isabs(cfg["ue"]["project_file"]))

    def test_scope_validation_and_containment(self):
        self.assertEqual(core.normalize_scope("/Game/Benchmarks/C09/Test/World/"), "/Game/Benchmarks/C09/Test/World")
        for bad in ["", "/Game", "/Game/../Secret", "/Temp/X", "/Game//X", "/Game/X\\Y"]:
            with self.assertRaises(core.ConfigError):
                core.normalize_scope(bad)
        scopes = {"World": "/Game/Benchmarks/C09/Test/World", "Art": "/Game/Benchmarks/C09/Test/Art"}
        self.assertEqual(core.lane_for_package(scopes, "/Game/Benchmarks/C09/Test/World/PCG_C09.PCG_C09"), "World")
        self.assertEqual(core.lane_for_package(scopes, "/Game/Benchmarks/C09/Test/Worldish/X"), None)
        self.assertEqual(core.lane_for_package(scopes, "/Game/Benchmarks/T08_11_PlayableVillage/X"), None)
        self.assertTrue(core.scopes_overlap("/Game/A", "/Game/A/B"))
        self.assertTrue(core.scopes_overlap("/Game/benchmarks/X", "/Game/Benchmarks/X"))
        self.assertFalse(core.scopes_overlap("/Game/AB", "/Game/A"))

    def test_physical_path_cannot_escape_content(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); os.makedirs(content)
            p = core.physical_path_for_package(content, "/Game/Benchmarks/C09/Test/Art/BP_C09_Outpost")
            self.assertTrue(p.replace("\\", "/").endswith("/Content/Benchmarks/C09/Test/Art/BP_C09_Outpost.uasset"))
            with self.assertRaises(core.ConfigError):
                core.physical_path_for_package(content, "/Engine/Meshes/Cube")
            with self.assertRaises(core.ConfigError):
                core.physical_path_for_package(content, "/Game/X/../../evil")

    def test_symlink_or_junction_scope_root_and_nested_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content")
            real = os.path.join(td, "outside"); os.makedirs(real)
            Path(real, "escape.uasset").write_bytes(b"outside")
            parent = os.path.join(content, "Benchmarks", "C09", "Test"); os.makedirs(parent)
            link = os.path.join(parent, "World")
            if not make_dir_link(link, real):
                self.skipTest("cannot create junction/symlink in this environment")
            try:
                with self.assertRaises(core.SnapshotError):
                    core.scan_scope_files(content, "/Game/Benchmarks/C09/Test/World")
                with self.assertRaises(core.SnapshotError):
                    core.physical_path_for_package(content, "/Game/Benchmarks/C09/Test/World/A")
                with self.assertRaises(core.SnapshotError):
                    core.snapshot_tree(content)
            finally:
                remove_dir_link(link)
            # Nested junction inside a normal scope also fails closed.
            normal = os.path.join(parent, "Art"); os.makedirs(normal)
            nested = os.path.join(normal, "Linked")
            if not make_dir_link(nested, real):
                self.skipTest("cannot create nested junction/symlink in this environment")
            try:
                with self.assertRaises(core.SnapshotError):
                    core.scan_scope_files(content, "/Game/Benchmarks/C09/Test/Art")
                with self.assertRaises(core.SnapshotError):
                    core.snapshot_tree(content)
            finally:
                remove_dir_link(nested)

    def test_snapshot_oserror_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); own = os.path.join(content, "Benchmarks", "C09", "Test", "World")
            os.makedirs(own)
            def fake_walk(base, followlinks=False, onerror=None):
                if onerror:
                    onerror(OSError("denied"))
                return iter(())
            with mock.patch.object(core.os, "walk", fake_walk):
                with self.assertRaises(core.SnapshotError):
                    core.scan_scope_files(content, "/Game/Benchmarks/C09/Test/World")
            with self.assertRaises(core.SnapshotError):
                core.hash_file(os.path.join(td, "missing.uasset"))


class DagTests(unittest.TestCase):
    def test_valid_dag_and_ready_tasks(self):
        dag = sample_dag()
        self.assertTrue(core.validate_dag(dag)["ok"])
        self.assertEqual(core.ready_tasks(dag, {"preflight": "done"}), ["art", "world"])
        self.assertEqual(core.topological_order(dag)[0], "preflight")
        self.assertEqual(core.ready_tasks(dag, {"preflight": "done", "world": "done", "art": "done"}), ["barrier"])

    def test_rejects_caps_cycles_overlaps_unlocked_and_unknown_scope(self):
        dag = sample_dag(); dag["limits"]["max_parallel_agents"] = 5
        self.assertIn("max_parallel_agents", " ".join(core.validate_dag(dag)["errors"]))
        dag = sample_dag(); dag["limits"]["max_parallel_writers"] = 3
        self.assertIn("max_parallel_writers", " ".join(core.validate_dag(dag)["errors"]))
        dag = sample_dag(); dag["tasks"]["preflight"]["depends_on"] = ["integrator"]
        self.assertIn("cycle", " ".join(core.validate_dag(dag)["errors"]))
        dag = sample_dag(); dag["tasks"]["art"]["write_scope"] = "/Game/Benchmarks/C09/Test/World/Sub"
        self.assertIn("overlapping", " ".join(core.validate_dag(dag)["errors"]))
        dag = sample_dag(); dag["locks"]["scope_locks"] = ["/Game/Benchmarks/C09/Test/World", "/Game/Benchmarks/C09/Test/Integration"]
        self.assertIn("no declared lock", " ".join(core.validate_dag(dag)["errors"]))
        dag = sample_dag(); dag["tasks"]["art"]["depends_on"] = ["missing"]
        self.assertIn("missing task", " ".join(core.validate_dag(dag)["errors"]))
        dag = sample_dag(); del dag["tasks"]["preflight"]["read_only"]
        self.assertIn("unknown", " ".join(core.validate_dag(dag)["errors"]))
        dag = sample_dag(); dag["tasks"]["world"]["write_scopes"] = ["/Game/Benchmarks/C09/Test/World"]
        self.assertIn("not both", " ".join(core.validate_dag(dag)["errors"]))
        dag = sample_dag(); dag["tasks"]["world"]["read_only"] = True
        self.assertIn("read_only", " ".join(core.validate_dag(dag)["errors"]))

    def test_multiple_write_scopes_and_agent_scopes_validated(self):
        dag = sample_dag()
        dag["locks"]["scope_locks"] = ["/Game/Benchmarks/C09/Test/World", "/Game/Benchmarks/C09/Test/Art"]
        dag["tasks"] = {"preflight": {"status": "done", "depends_on": [], "read_only": True},
                        "four": {"status": "pending", "depends_on": ["preflight"],
                                 "write_scopes": ["/Game/Benchmarks/C09/Test/World", "/Game/Benchmarks/C09/Test/Art"],
                                 "agents": {"World": {"write_scope": "/Game/Benchmarks/C09/Test/World"},
                                            "Art": {"write_scope": "/Game/Benchmarks/C09/Test/Art"}}}}
        self.assertTrue(core.validate_dag(dag)["ok"])
        dag["tasks"]["four"]["agents"]["Art"]["write_scope"] = "/Game/Benchmarks/C09/Test/World"
        self.assertIn("overlapping", " ".join(core.validate_dag(dag)["errors"]))

    def test_portable_examples_load_and_validate(self):
        env = {"RUN_ID": "R1", "C09_ROOT": "C:/scratch/root", "C09_PROJECT_CONTENT": "C:/proj/Content",
               "C09_UPROJECT": "C:/proj/P.uproject", "OPENCODE_URL": "http://127.0.0.1:4096"}
        cfg = core.load_config(EXAMPLES / "config.example.json", env)
        self.assertEqual(cfg["ue"]["writer_caps"]["global"], 2)
        self.assertEqual(cfg["opencode"]["password_env"], "OPENCODE_PASSWORD")
        self.assertNotIn("password", cfg["opencode"])
        man = core.expand_vars(json.loads((EXAMPLES / "manifest.example.json").read_text(encoding="utf-8")), env)
        self.assertEqual(man["scope"], "/Game/Benchmarks/C09/R1")
        self.assertIn("BP_C09_HUDController", json.dumps(man))
        self.assertEqual(man["level_contract"]["hud_helper_asset"], "/Game/Benchmarks/C09/R1/Integration/BP_C09_HUDController")
        dag = core.expand_vars(json.loads((EXAMPLES / "dag.example.json").read_text(encoding="utf-8")), env)
        self.assertTrue(core.validate_dag(dag)["ok"])
        self.assertEqual(core.ready_tasks(dag), ["four_agents"])
        dag["tasks"]["preflight"]["status"] = "pending"
        self.assertEqual(core.ready_tasks(dag), ["preflight"])
        for prompt in ["common.md", "world.md", "art.md", "gameplay.md", "uiaudio.md", "integrator.md"]:
            self.assertTrue((EXAMPLES / "prompts" / prompt).is_file())
        integrator = (EXAMPLES / "prompts" / "integrator.md").read_text(encoding="utf-8")
        for token in ["BP_C09_HUDController", "CreateDelegate", "SetQuestStage", "no Tick",
                      "SlateInspector", "PCGComponent.set_graph", "PCGEditorSubsystem.execute_graph_instance",
                      "SetQuestStage` manually", "not listened", "Enhance"]:
            self.assertIn(token, integrator)

    def test_retry_requires_failed_scope_unmutated_and_external_proof(self):
        dag = sample_dag()
        no_proof = core.plan_resume(dag, "world", "failed", mutated_scopes=[], observed={"preflight": "done"})
        self.assertFalse(no_proof["allowed"]); self.assertEqual(no_proof["reason"], "external_reconciliation_proof_required")
        bad = core.plan_resume(dag, "world", "failed", mutated_scopes=[], observed={"preflight": "done"},
                               external_reconciliation=valid_proof(dirty_memory=True))
        self.assertFalse(bad["allowed"]); self.assertIn("dirty_memory_not_false", bad["proof_errors"])
        ok = core.plan_resume(dag, "world", "failed", mutated_scopes=[], observed={"preflight": "done"},
                              external_reconciliation=valid_proof())
        self.assertTrue(ok["allowed"])
        self.assertEqual(ok["reason"], "failed_without_mutation_and_reconciled")
        mutated = core.plan_resume(dag, "world", "failed", mutated_scopes=["/Game/Benchmarks/C09/Test/World"],
                                   observed={"preflight": "done"}, external_reconciliation=valid_proof())
        self.assertFalse(mutated["allowed"]); self.assertEqual(mutated["reason"], "scope_mutated_reconcile_first")
        spent = core.plan_resume(dag, "world", "failed", mutated_scopes=[], observed={"preflight": "done"},
                                 retries_used=1, external_reconciliation=valid_proof())
        self.assertFalse(spent["allowed"]); self.assertEqual(spent["reason"], "retry_budget_exhausted")
        self.assertFalse(core.plan_resume(dag, "world", "ok", mutated_scopes=[], observed={"preflight": "done"})["allowed"])
        self.assertFalse(core.plan_resume(dag, "barrier", "failed", mutated_scopes=[], observed={"preflight": "done"})["allowed"])

    def test_explicit_rejection_classification(self):
        msg = "Not run: the Unreal Editor is running a slow task, which blocks editor tools. This call made no changes. The task must finish..."
        self.assertTrue(core.parse_retry_rejection(True, msg))
        self.assertFalse(core.parse_retry_rejection(True, "Tool failed after partial mutation"))
        self.assertFalse(core.parse_retry_rejection(False, msg))
        self.assertTrue(core.retry_decision(1, 3, True, msg)["retry"])
        self.assertFalse(core.retry_decision(3, 3, True, msg)["retry"])
        self.assertFalse(core.retry_decision(1, 3, True, "timeout")["retry"])


class LockAndWriterTests(unittest.TestCase):
    def test_scope_lock_is_exclusive_cleans_up_and_never_auto_removes_stale(self):
        with tempfile.TemporaryDirectory() as td:
            lock = os.path.join(td, "scope")
            order = []
            entered = threading.Event(); release = threading.Event()
            def first():
                with core.acquired_dir_lock(lock, "a", timeout_s=2):
                    order.append("a-in"); entered.set(); release.wait(2); order.append("a-out")
            t = threading.Thread(target=first); t.start(); entered.wait(2)
            with self.assertRaises(core.LockTimeout):
                with core.acquired_dir_lock(lock, "b", timeout_s=0.05):
                    order.append("unexpected-b-in")
            release.set(); t.join(2)
            with core.acquired_dir_lock(lock, "b", timeout_s=2):
                order.append("b-in")
            self.assertEqual(order, ["a-in", "a-out", "b-in"])
            self.assertFalse(os.path.exists(lock))
            os.makedirs(lock)
            write_json(os.path.join(lock, "owner.json"), {"owner": "dead", "owner_token": "tok", "pid": 999999})
            with self.assertRaises(core.LockTimeout):
                with core.acquired_dir_lock(lock, "c", timeout_s=0.02):
                    pass
            self.assertTrue(os.path.isdir(lock))
            shutil.rmtree(lock)

    def test_shared_writer_cap_reaches_two_and_never_exceeds_without_wait_or_static_count(self):
        with tempfile.TemporaryDirectory() as td:
            active = 0; peak = 0; guard = threading.Lock(); errors = []
            def worker(i):
                nonlocal active, peak
                try:
                    with core.writer_lease(os.path.join(td, "locks"), port=8000, config="C09", owner=f"w{i}",
                                           scope=f"/Game/Benchmarks/C09/Test/Lane{i}", global_max=2, port_max=2,
                                           timeout_s=5, project_identity="C:/proj"):
                        with guard:
                            active += 1; peak = max(peak, active)
                        time.sleep(0.08)
                        with guard:
                            active -= 1
                except Exception as exc:
                    errors.append(repr(exc))
            threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
            for t in threads: t.start()
            for t in threads: t.join(6)
            self.assertFalse(errors)
            self.assertEqual(peak, 2)
            leftovers = list(Path(td, "locks").rglob("owner.json"))
            self.assertEqual(leftovers, [])

    def test_scope_lock_blocks_same_parent_child_alias_and_cross_campaign(self):
        with tempfile.TemporaryDirectory() as td:
            lock_root = os.path.join(td, "locks")
            common = dict(port=8000, owner="A", timeout_s=0.08, host="127.0.0.1", project_identity="C:/proj")
            with core.writer_lease(lock_root, config="C09", scope="/Game/Benchmarks/C09/Test/World",
                                   global_max=2, port_max=2, **common):
                for scope, cfg_name in [("/Game/Benchmarks/C09/Test/World", "C10"),
                                        ("/Game/Benchmarks/C09/Test/World/Sub", "C09"),
                                        ("/Game/benchmarks/c09/test/world", "C09")]:
                    with self.assertRaises(core.LockTimeout, msg=f"{cfg_name}:{scope}"):
                        with core.writer_lease(lock_root, config=cfg_name, scope=scope,
                                               global_max=2, port_max=2, **common):
                            pass
                # Sibling works but shares global pool (cap 2).
                with core.writer_lease(lock_root, config="C10", scope="/Game/Benchmarks/C09/Test/Art",
                                       global_max=2, port_max=2, **common):
                    pass
            # Stale scope entry is not auto-deleted and blocks.
            base = os.path.join(lock_root, "instances", core.instance_key("127.0.0.1", 8000, "C:/proj"))
            stale = os.path.join(base, "scope_locks", "stale")
            os.makedirs(stale)
            write_json(os.path.join(stale, "meta.json"), {"scope": "/Game/Benchmarks/C09/Test/World",
                                                          "canonical_scope": "/game/benchmarks/c09/test/world",
                                                          "owner": "dead"})
            with self.assertRaises(core.LockTimeout):
                with core.writer_lease(lock_root, config="C09", scope="/Game/Benchmarks/C09/Test/World",
                                       global_max=2, port_max=2, **common):
                    pass
            self.assertTrue(os.path.isdir(stale))


class LockCoreTests(unittest.TestCase):
    def test_static_guard_rejects_before_any_mcp_call_and_logs_start(self):
        with tempfile.TemporaryDirectory() as td:
            rc = ue_lock_core.run(root=td, locks_root=os.path.join(td, "locks"), port=8000, config="C09", agent="A", scope="/Game/Benchmarks/C09/Test/A",
                                  code="import unreal\nunreal.EditorAssetLibrary.save_directory('/Game/X')\n", timeout_s=5)
            self.assertEqual(rc, 2)
            logs = list(Path(td, "logs").rglob("*.json"))
            self.assertEqual(len(logs), 1)
            doc = json.loads(logs[0].read_text(encoding="utf-8"))
            self.assertEqual(doc["status"], "REJECTED_STATIC_GUARD")
            self.assertIn("forbidden tokens", doc["errors"][0])
            self.assertNotIn("lease_start_utc", doc)
            self.assertEqual(doc["events"][0]["event"], "start")

    def test_bad_config_or_port_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                ue_lock_core.run(root=td, locks_root=os.path.join(td, "locks"), port=8000, config="B", agent="A", scope="/Game/Benchmarks/C09/Test/A", code="x")
            with self.assertRaises(ValueError):
                ue_lock_core.run(root=td, locks_root=os.path.join(td, "locks"), port=8001, config="C09", agent="A", scope="/Game/Benchmarks/C09/Test/A", code="x")

    def test_static_guard_rejects_global_save_packages_and_out_of_scope_literal(self):
        with tempfile.TemporaryDirectory() as td:
            rc = ue_lock_core.run(root=td, locks_root=os.path.join(td, "locks"), port=8000, config="C09", agent="A", scope="/Game/Benchmarks/C09/Test/A",
                                  code="import unreal\nunreal.EditorLoadingAndSavingUtils.save_packages(True, [])\n", timeout_s=5)
            self.assertEqual(rc, 2)
            rc = ue_lock_core.run(root=td, locks_root=os.path.join(td, "locks"), port=8000, config="C09", agent="A", scope="/Game/Benchmarks/C09/Test/A",
                                  code="import unreal\nunreal.EditorAssetLibrary.save_asset('/Game/Benchmarks/C09/Test/B/X', False)\n", timeout_s=5)
            self.assertEqual(rc, 2)
            logs = sorted(Path(td, "logs").rglob("*.json"))
            doc = json.loads(logs[-1].read_text(encoding="utf-8"))
            self.assertEqual(doc["status"], "REJECTED_SCOPE_GUARD")
            self.assertEqual(ue_lock_core.scope_guard_violations("save_asset('/Game/Benchmarks/C09/Test/A/X', False)", "/Game/Benchmarks/C09/Test/A"), [])
            self.assertEqual(ue_lock_core.scope_guard_violations("save_asset('/Game/Benchmarks/C09/Test/AB/X', False)", "/Game/Benchmarks/C09/Test/A"), ["/Game/Benchmarks/C09/Test/AB/X"])

    def test_json_string_port_keys_normalized(self):
        normalized = ue_lock_core.normalize_limits({"C09": {"global": 2, "ports": {"8000": 2}}})
        self.assertIn(8000, normalized["C09"]["ports"])
        self.assertEqual(normalized["C09"]["ports"][8000], 2)

    def test_sse_parser_and_malformed(self):
        rpc = {"jsonrpc": "2.0", "id": 1, "result": {"ok": True}}
        raw = "event: message\ndata: " + json.dumps(rpc) + "\n\n"
        self.assertEqual(ue_lock_core.parse_rpc(raw), rpc)
        self.assertEqual(ue_lock_core.parse_rpc(json.dumps(rpc)), rpc)
        self.assertIsNone(ue_lock_core.parse_rpc("not json"))
        self.assertIsNone(ue_lock_core.parse_rpc("data: {bad"))

    def _fake_mcp(self, responses):
        class Resp:
            def __init__(self, status, raw):
                self.status = status; self._raw = raw
            def read(self): return self._raw.encode("utf-8")
            def getheaders(self): return [("Mcp-Session-Id", "sess1")] if self.status == 200 else []
        class Conn:
            def __init__(self): self.responses = list(responses); self.timeout = 1
            def request(self, *a, **k): pass
            def getresponse(self):
                return Resp(*self.responses.pop(0))
            def close(self): pass
        conn = Conn()
        with mock.patch.object(ue_lock_core.http.client, "HTTPConnection", return_value=conn):
            return ue_lock_core.Mcp("127.0.0.1", 8000, 5, "test"), conn

    def test_mcp_fail_closed_http_malformed_missing_result_iserror_content_and_nested_error(self):
        init_ok = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": ue_lock_core.PROTO}})
        notif = "{}"
        with mock.patch.object(ue_lock_core.http.client, "HTTPConnection", return_value=mock.Mock(getresponse=mock.Mock(return_value=mock.Mock(status=500, read=lambda: b"err", getheaders=lambda: [])))):
            with self.assertRaises(ue_lock_core.McpError) as ctx:
                ue_lock_core.Mcp("127.0.0.1", 8000, 5, "test")
            self.assertEqual(ctx.exception.kind, "HTTP_NON2XX")
            self.assertTrue(ctx.exception.ambiguous)
        mcp, _ = self._fake_mcp([(200, init_ok), (200, notif), (200, "{bad")])
        with self.assertRaises(ue_lock_core.McpError) as ctx:
            mcp.execute_python("print(1)", 5)
        self.assertEqual(ctx.exception.kind, "MALFORMED_RPC_RESPONSE")
        mcp, _ = self._fake_mcp([(200, init_ok), (200, notif), (200, json.dumps({"jsonrpc": "2.0", "id": 2}))])
        with self.assertRaises(ue_lock_core.McpError) as ctx:
            mcp.execute_python("print(1)", 5)
        self.assertEqual(ctx.exception.kind, "MISSING_RESULT")
        mcp, _ = self._fake_mcp([(200, init_ok), (200, notif),
                                 (200, json.dumps({"jsonrpc": "2.0", "id": 2, "result": {"content": [{"type": "text", "text": "{\"returnValue\": 1}"}]}}))])
        with self.assertRaises(ue_lock_core.McpError) as ctx:
            mcp.execute_python("print(1)", 5)
        self.assertEqual(ctx.exception.kind, "MISSING_IS_ERROR")
        mcp, _ = self._fake_mcp([(200, init_ok), (200, notif),
                                 (200, json.dumps({"jsonrpc": "2.0", "id": 2, "result": {"isError": False, "content": []}}))])
        with self.assertRaises(ue_lock_core.McpError) as ctx:
            mcp.execute_python("print(1)", 5)
        self.assertEqual(ctx.exception.kind, "MISSING_CONTENT")
        mcp, _ = self._fake_mcp([(200, init_ok), (200, notif),
                                 (200, json.dumps({"jsonrpc": "2.0", "id": 2, "result": {"isError": False, "content": [{"type": "text", "text": json.dumps({"returnValue": {"error": "native blew up"}})}]}}))])
        res = mcp.execute_python("print(1)", 5)
        self.assertTrue(res["is_error"])
        self.assertTrue(res["nested_errors"])
        self.assertTrue(res["ambiguous_transport"])

    def test_ue59_empty_notification_ack_not_empty_request(self):
        init = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": ue_lock_core.PROTO}})
        for ack in (202, 204):
            with self.subTest(ack=ack):
                mcp, _ = self._fake_mcp([(200, init), (ack, ""), (ack, "")])
                with self.assertRaises(ue_lock_core.McpError) as ctx:
                    mcp.execute_python("print(1)", 5)
                self.assertEqual(ctx.exception.kind, "MALFORMED_RPC_RESPONSE")
                self.assertTrue(ctx.exception.ambiguous)

    def test_ue59_optional_iserror_requires_concordant_structured_content(self):
        init = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": ue_lock_core.PROTO}})
        def execute(result):
            raw = json.dumps({"jsonrpc": "2.0", "id": 3, "result": result})
            mcp, _ = self._fake_mcp([(200, init), (202, ""), (200, raw)])
            return mcp.execute_python("print(1)", 5)

        def envelope(rv, structured):
            return {"content": [{"type": "text", "text": json.dumps({"returnValue": rv})}],
                    "structuredContent": structured}

        self.assertFalse(execute(envelope({"ok": True}, {"returnValue": {"ok": True}}))["is_error"])
        self.assertFalse(execute(envelope("plain text", {"returnValue": "plain text"}))["is_error"])
        for flag, kind in [(None, "MISSING_IS_ERROR"), ("false", "MISSING_IS_ERROR")]:
            result = envelope(1, {"returnValue": 1})
            result["isError"] = flag
            with self.assertRaises(ue_lock_core.McpError) as ctx:
                execute(result)
            self.assertEqual(ctx.exception.kind, kind)
        for rv, actual in [(1, 2), (1, True), ({"ok": True}, {"error": "failure"})]:
            with self.assertRaises(ue_lock_core.McpError) as ctx:
                execute(envelope(rv, {"returnValue": actual}))
            self.assertEqual(ctx.exception.kind, "CONFLICTING_TOOL_CONTENT")
            self.assertTrue(ctx.exception.ambiguous)
        result = envelope(1, {})
        result["isError"] = False
        with self.assertRaises(ue_lock_core.McpError) as ctx:
            execute(result)
        self.assertEqual(ctx.exception.kind, "MALFORMED_STRUCTURED_CONTENT")
        self.assertTrue(execute(envelope(1, {"returnValue": 1, "error": "native failure"}))["is_error"])
        self.assertTrue(execute(envelope({"error": "native failure"},
                                         {"returnValue": {"error": "native failure"}}))["ambiguous_transport"])

    def test_timeout_quarantines_and_blocks_writes_until_external_reconciliation(self):
        calls = {"n": 0}
        class TimeoutMcp:
            def __init__(self, *a, **k): pass
            def execute_python(self, content, timeout_s):
                calls["n"] += 1
                raise ue_lock_core.McpError("TRANSPORT_AMBIGUOUS", "timed out", ambiguous=True)
            def close(self): pass
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(ue_lock_core, "Mcp", TimeoutMcp):
                rc = ue_lock_core.run(root=td, locks_root=os.path.join(td, "locks"), port=8000, config="C09", agent="A",
                                      scope="/Game/Benchmarks/C09/Test/A", code="print(1)", timeout_s=5,
                                      project_identity="C:/proj")
            self.assertEqual(rc, 1); self.assertEqual(calls["n"], 1)
            logs = sorted(Path(td, "logs").rglob("*.json"))
            doc = json.loads(logs[-1].read_text(encoding="utf-8"))
            self.assertEqual(doc["status"], "RECONCILIATION_REQUIRED")
            self.assertIn("quarantine_marker", doc)
            self.assertIn("lease_start_utc", doc); self.assertIn("lease_end_utc", doc)
            events = [e["event"] for e in doc["events"]]
            for ev in ("start", "acquire", "http", "release"):
                self.assertIn(ev, events)
            # Second call is blocked before MCP.
            with mock.patch.object(ue_lock_core, "Mcp", TimeoutMcp):
                rc2 = ue_lock_core.run(root=td, locks_root=os.path.join(td, "locks"), port=8000, config="C09", agent="A",
                                       scope="/Game/Benchmarks/C09/Test/A", code="print(1)", timeout_s=5,
                                       project_identity="C:/proj")
            self.assertEqual(rc2, 1); self.assertEqual(calls["n"], 1)
            locks_root = os.path.join(td, "locks")
            bad_clear = ue_lock_core.clear_quarantine(locks_root, "/Game/Benchmarks/C09/Test/A",
                                                      valid_proof(workers_absent=False),
                                                      host="127.0.0.1", port=8000, project_identity="C:/proj")
            self.assertFalse(bad_clear["ok"])
            stale_clear = ue_lock_core.clear_quarantine(locks_root, "/Game/Benchmarks/C09/Test/A", valid_proof(),
                                                        project_identity="C:/proj")
            self.assertFalse(stale_clear["ok"])
            markers = ue_lock_core.find_quarantine("/Game/Other", locks_root, project_identity="C:/proj")
            proof = valid_proof(instance_key=core.instance_key("127.0.0.1", 8000, "C:/proj"),
                                marker_ids=sorted(m["marker_id"] for m in markers))
            good_clear = ue_lock_core.clear_quarantine(locks_root, "/Game/Benchmarks/C09/Test/A", proof,
                                                       host="127.0.0.1", port=8000, project_identity="C:/proj")
            self.assertTrue(good_clear["ok"])

    def test_slow_task_retries_only_explicit_no_mutation_keeps_lease_and_bounded_deadline(self):
        msg = "Not run: the Unreal Editor is running a slow task, which blocks editor tools. This call made no changes."
        state = {"seq": ["slow", "slow", "ok"]}
        class SlowMcp:
            instances = 0
            def __init__(self, *a, **k): SlowMcp.instances += 1
            def execute_python(self, content, timeout_s):
                item = state["seq"].pop(0)
                if item == "slow":
                    return {"is_error": True, "content_text": msg, "return_value": None, "rpc_error": None,
                            "nested_errors": [], "explicit_rejection": True, "no_mutation": True,
                            "ambiguous_transport": False, "duration_ms": 1, "http_start_utc": core.utc_now(),
                            "http_end_utc": core.utc_now(), "t0_mono_ns": 0, "t1_mono_ns": 1}
                return {"is_error": False, "content_text": "{\"returnValue\": 7}", "return_value": 7,
                        "rpc_error": None, "nested_errors": [], "explicit_rejection": False,
                        "no_mutation": False, "ambiguous_transport": False, "duration_ms": 1,
                        "http_start_utc": core.utc_now(), "http_end_utc": core.utc_now(),
                        "t0_mono_ns": 0, "t1_mono_ns": 1}
            def close(self): pass
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(ue_lock_core, "Mcp", SlowMcp):
                rc = ue_lock_core.run(root=td, locks_root=os.path.join(td, "locks"), port=8000, config="C09", agent="A",
                                      scope="/Game/Benchmarks/C09/Test/A", code="print(1)", timeout_s=5,
                                      retry_deadline_s=5, project_identity="C:/proj")
            self.assertEqual(rc, 0)
            doc = json.loads(sorted(Path(td, "logs").rglob("*.json"))[-1].read_text(encoding="utf-8"))
            self.assertEqual(doc["status"], "OK"); self.assertEqual(len(doc["attempts"]), 3)
            self.assertEqual([e["event"] for e in doc["events"]].count("acquire"), 1)
            self.assertEqual([e["event"] for e in doc["events"]].count("release"), 1)
            self.assertEqual(SlowMcp.instances, 1)
            self.assertFalse(ue_lock_core.find_quarantine("/Game/Benchmarks/C09/Test/A", os.path.join(td, "locks"),
                                                          host="127.0.0.1", port=8000, project_identity="C:/proj"))
        state["seq"] = ["slow", "ok"]
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(ue_lock_core, "Mcp", SlowMcp):
                rc = ue_lock_core.run(root=td, locks_root=os.path.join(td, "locks"), port=8000, config="C09", agent="A",
                                      scope="/Game/Benchmarks/C09/Test/A", code="print(1)", timeout_s=5,
                                      retry_deadline_s=-1, project_identity="C:/proj")
            self.assertEqual(rc, 1)
            doc = json.loads(sorted(Path(td, "logs").rglob("*.json"))[-1].read_text(encoding="utf-8"))
            self.assertEqual(doc["status"], "ERROR"); self.assertEqual(len(doc["attempts"]), 1)
            self.assertIn("retry_deadline_exhausted", [e["event"] for e in doc["events"]])


class IsolationAndResumeTests(unittest.TestCase):
    def test_scope_mutation_detects_only_own_scope_and_same_size_rewrite(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); own = os.path.join(content, "Benchmarks", "C09", "Test", "World")
            other = os.path.join(content, "Benchmarks", "T08_11_PlayableVillage")
            os.makedirs(own); os.makedirs(other)
            target = Path(own, "asset.uasset"); target.write_bytes(b"abc")
            before = core.scan_scope_files(content, "/Game/Benchmarks/C09/Test/World")
            Path(other, "untouched.uasset").write_bytes(b"x")
            self.assertFalse(core.scope_mutated(content, "/Game/Benchmarks/C09/Test/World", before))
            target.write_bytes(b"xyz")
            self.assertEqual(target.stat().st_size, 3)
            self.assertTrue(core.scope_mutated(content, "/Game/Benchmarks/C09/Test/World", before))

    def test_dag_barrier_strict_validation(self):
        with tempfile.TemporaryDirectory() as td:
            wd = Path(td, "w"); wd.mkdir()
            manifest_path = wd / "result.json"
            assets = ["/Game/Benchmarks/C09/R1/World/PCG_C09"]
            doc = good_manifest(assets=assets)
            write_json(manifest_path, doc)
            report_path = Path(td, "validation.json")
            report = external_report(assets)
            write_json(report_path, report)
            dag = {
                "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2},
                "locks": {"scope_locks": ["/Game/Benchmarks/C09/Test/World"]},
                "tasks": {
                    "preflight": {"status": "done", "depends_on": [], "read_only": True},
                    "barrier": {"status": "pending", "depends_on": ["preflight"], "read_only": True,
                                "result_paths": ["{root}/w/result.json"],
                                "manifest_required_keys": list(core.REQUIRED_MANIFEST_KEYS),
                                "require_external_validation": True,
                                "expected_manifests": {"{root}/w/result.json": {
                                    "expected_run_id": "R1", "expected_task": "World",
                                    "expected_session_id": "s1", "expected_assets": assets,
                                    "expected_scopes": ["/Game/Benchmarks/C09/R1/World"],
                                    "external_validation_path": "{root}/validation.json",
                                    "require_external_validation": True}}},
                },
            }
            dag_path = os.path.join(td, "dag.json"); write_json(dag_path, dag)
            state_path = Path(td, "results", "dag_state.json")
            def run_once():
                write_json(state_path, {"statuses": {"preflight": "done", "barrier": "pending"},
                                        "retries": {}, "snapshots": {}, "events": [],
                                        "run_started_epoch": time.time() - 100})
                return run_dag.run_dag(dag_path, root=td)
            ok = run_once(); self.assertTrue(ok["ok"]); self.assertEqual(ok["statuses"]["barrier"], "done")
            for bad_doc, label in [
                ({**doc, "status": "FAIL"}, "FAIL"), ({**doc, "status": "BLOCKED"}, "BLOCKED"),
                ({**doc, "status": "UNKNOWN"}, "UNKNOWN"),
                ({**doc, "status": "PARTIAL"}, "PARTIAL-no-waiver"),
                ({**doc, "placement": []}, "type"),
                ({**doc, "run_id": "OTHER"}, "run"),
                ({**doc, "task": "Art", "agent": "Art"}, "task"),
                ({**doc, "session_id": "s2"}, "session"),
                ({**doc, "assets": ["/Game/Benchmarks/C09/R1/World/Other"]}, "asset"),
                ({**doc, "scope": "/Game/Benchmarks/C09/R1/Art"}, "scope"),
            ]:
                write_json(manifest_path, bad_doc)
                res = run_once()
                self.assertFalse(res["ok"], label); self.assertEqual(res["statuses"]["barrier"], "blocked", label)
            write_json(manifest_path, doc)
            # Stale mtime refused.
            old = time.time() - 1000
            os.utime(manifest_path, (old, old))
            res = run_once(); self.assertFalse(res["ok"]); self.assertEqual(res["statuses"]["barrier"], "blocked")
            write_json(manifest_path, doc)
            # Missing external validation refused.
            report_path.unlink()
            res = run_once(); self.assertFalse(res["ok"]); self.assertEqual(res["statuses"]["barrier"], "blocked")
            write_json(report_path, report)
            # Stale manifest hash refused.
            write_json(report_path, {**report, "manifest_sha256": "wrong"})
            res = run_once(); self.assertFalse(res["ok"]); self.assertEqual(res["statuses"]["barrier"], "blocked")
            write_json(report_path, report)
            # PARTIAL allowed only with explicit waiver and task permission.
            partial = {**doc, "status": "PARTIAL", "waiver": "explicit supervisor waiver"}
            write_json(manifest_path, partial)
            res = run_once(); self.assertFalse(res["ok"])
            dag["tasks"]["barrier"]["allow_partial_waiver"] = True
            write_json(dag_path, dag)
            res = run_once(); self.assertTrue(res["ok"]); self.assertEqual(res["statuses"]["barrier"], "done")

    def test_interrupted_running_multi_scope_missing_snapshot_mutation_and_proof(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content")
            for sub in ("World", "Art"):
                os.makedirs(os.path.join(content, "Benchmarks", "C09", "Test", sub))
            Path(content, "Benchmarks", "C09", "Test", "World", "a.uasset").write_bytes(b"same")
            Path(content, "Benchmarks", "C09", "Test", "Art", "b.uasset").write_bytes(b"same")
            cfg_path = os.path.join(td, "config.json")
            write_json(cfg_path, {"root": td, "project_content": content})
            scope_w = "/Game/Benchmarks/C09/Test/World"; scope_a = "/Game/Benchmarks/C09/Test/Art"
            dag = {"root": td,
                   "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2, "max_retries_failed_no_mutation": 1},
                   "locks": {"scope_locks": [scope_w, scope_a]},
                   "tasks": {"preflight": {"status": "done", "depends_on": [], "read_only": True},
                             "both": {"status": "pending", "depends_on": ["preflight"],
                                      "write_scopes": [scope_w, scope_a], "command": ["both"]}}}
            dag_path = os.path.join(td, "dag.json"); write_json(dag_path, dag)
            state_path = Path(td, "results", "dag_state.json")
            snap_w = {"a.uasset": core.hash_file(Path(content, "Benchmarks/C09/Test/World/a.uasset"))}
            snap_a = {"b.uasset": core.hash_file(Path(content, "Benchmarks/C09/Test/Art/b.uasset"))}
            calls = {"n": 0}
            def runner(cmd, cwd, capture_output, text):
                calls["n"] += 1
                class P: returncode = 0; stdout = ""; stderr = ""
                return P()
            def prepare(state):
                write_json(state_path, state)
            # Missing one scope snapshot fails closed.
            prepare({"statuses": {"preflight": "done", "both": "running"}, "retries": {},
                     "snapshots": {"both": {scope_w: snap_w}}, "events": []})
            res = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertFalse(res["ok"]); self.assertEqual(calls["n"], 0)
            self.assertEqual(res["statuses"]["both"], "reconciliation_required")
            # Mutation in second scope fails closed even with proof.
            Path(content, "Benchmarks/C09/Test/Art/b.uasset").write_bytes(b"edit")
            write_json(Path(td, "results/reconciliation/both.json"), valid_proof())
            prepare({"statuses": {"preflight": "done", "both": "running"}, "retries": {},
                     "snapshots": {"both": {scope_w: snap_w, scope_a: snap_a}}, "events": []})
            res = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertFalse(res["ok"]); self.assertEqual(calls["n"], 0)
            self.assertEqual(res["statuses"]["both"], "reconciliation_required")
            # Unmutated but no proof -> reconciliation_required, no auto retry.
            (Path(td, "results/reconciliation/both.json")).unlink()
            Path(content, "Benchmarks/C09/Test/Art/b.uasset").write_bytes(b"same")
            snap_a = {"b.uasset": core.hash_file(Path(content, "Benchmarks/C09/Test/Art/b.uasset"))}
            prepare({"statuses": {"preflight": "done", "both": "running"}, "retries": {},
                     "snapshots": {"both": {scope_w: snap_w, scope_a: snap_a}}, "events": []})
            res = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertFalse(res["ok"]); self.assertEqual(calls["n"], 0)
            self.assertEqual(res["statuses"]["both"], "reconciliation_required")
            # Valid external proof bound to this incident -> one bounded retry.
            incident = {"id": "both-current", "started_epoch": time.time() - 1}
            write_json(Path(td, "results/reconciliation/both.json"), valid_proof(incident_id=incident["id"], task="both"))
            prepare({"statuses": {"preflight": "done", "both": "running"}, "retries": {},
                     "incidents": {"both": incident},
                     "snapshots": {"both": {scope_w: snap_w, scope_a: snap_a}}, "events": []})
            res = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertTrue(res["ok"]); self.assertEqual(calls["n"], 1); self.assertEqual(res["retries"]["both"], 1)

    def test_command_timeout_requires_proof_and_mutating_timeout_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); own = os.path.join(content, "Benchmarks", "C09", "Test", "World")
            os.makedirs(own)
            cfg_path = os.path.join(td, "config.json")
            write_json(cfg_path, {"root": td, "project_content": content})
            scope = "/Game/Benchmarks/C09/Test/World"
            dag = {"root": td, "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2, "max_retries_failed_no_mutation": 1},
                   "locks": {"scope_locks": [scope]},
                   "tasks": {"preflight": {"status": "done", "depends_on": [], "read_only": True},
                             "world": {"status": "pending", "depends_on": ["preflight"], "write_scope": scope,
                                       "command": ["world"], "timeout_s": 0.01}}}
            dag_path = os.path.join(td, "dag.json"); write_json(dag_path, dag)
            state_path = Path(td, "results", "dag_state.json")
            calls = {"n": 0}
            def timeout_runner(cmd, cwd, capture_output, text, timeout=None):
                calls["n"] += 1
                self.assertEqual(timeout, 0.01)
                raise subprocess.TimeoutExpired(cmd, timeout)
            write_json(state_path, {"statuses": {"preflight": "done", "world": "pending"},
                                    "retries": {}, "snapshots": {}, "events": []})
            res = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=timeout_runner)
            self.assertFalse(res["ok"]); self.assertEqual(calls["n"], 1)
            self.assertEqual(res["statuses"]["world"], "reconciliation_required")
            write_json(Path(td, "results/reconciliation/world.json"), valid_proof(incident_id="old", task="world"))
            res = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=timeout_runner)
            self.assertFalse(res["ok"]); self.assertEqual(calls["n"], 1)
            incident = json.loads(state_path.read_text(encoding="utf-8"))["incidents"]["world"]
            write_json(Path(td, "results/reconciliation/world.json"), valid_proof(incident_id=incident["id"], task="world"))
            def retry_runner(cmd, cwd, capture_output, text, timeout=None):
                calls["n"] += 1
                class P: returncode = 0; stdout = ""; stderr = ""
                return P()
            res = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=retry_runner)
            self.assertTrue(res["ok"]); self.assertEqual(calls["n"], 2); self.assertEqual(res["retries"]["world"], 1)
            # Mutating timeout fails closed even with proof.
            write_json(state_path, {"statuses": {"preflight": "done", "world": "pending"},
                                    "retries": {}, "snapshots": {}, "events": []})
            def mutating_timeout(cmd, cwd, capture_output, text, timeout=None):
                Path(own, "changed.uasset").write_bytes(b"x")
                raise subprocess.TimeoutExpired(cmd, timeout)
            res2 = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=mutating_timeout)
            self.assertEqual(res2["statuses"]["world"], "reconciliation_required")

    def test_dag_runner_retries_unmutated_failure_only_with_proof(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); os.makedirs(content)
            cfg_path = os.path.join(td, "config.json")
            write_json(cfg_path, {"root": td, "project_content": content})
            scope = "/Game/Benchmarks/C09/Test/World"
            dag = {"root": td, "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2, "max_retries_failed_no_mutation": 1},
                   "locks": {"scope_locks": [scope]},
                   "tasks": {"preflight": {"status": "done", "depends_on": [], "read_only": True},
                             "world": {"status": "pending", "depends_on": ["preflight"], "write_scope": scope,
                                       "command": ["world"]}}}
            dag_path = os.path.join(td, "dag.json"); write_json(dag_path, dag)
            calls = {"n": 0}
            def runner(cmd, cwd, capture_output, text):
                calls["n"] += 1
                if calls["n"] == 1:
                    incident = json.loads(Path(td, "results", "dag_state.json").read_text(encoding="utf-8"))["incidents"]["world"]
                    write_json(Path(td, "results/reconciliation/world.json"), valid_proof(incident_id=incident["id"], task="world"))
                class P: returncode = 1 if calls["n"] == 1 else 0; stdout = ""; stderr = ""
                return P()
            result = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertTrue(result["ok"]); self.assertEqual(calls["n"], 2); self.assertEqual(result["retries"]["world"], 1)
            journal = [json.loads(line) for line in Path(result["journal"]).read_text(encoding="utf-8").splitlines()]
            self.assertTrue(any(e.get("event") == "task_retry" and e.get("task") == "world" for e in journal))

    def test_group_interruption_reconciles_per_agent_never_relaunches_group(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content")
            for sub in ("World", "Art"):
                os.makedirs(os.path.join(content, "Benchmarks", "C09", "Test", sub))
            Path(content, "Benchmarks", "C09", "Test", "World", "a.uasset").write_bytes(b"same")
            Path(content, "Benchmarks", "C09", "Test", "Art", "b.uasset").write_bytes(b"same")
            cfg_path = os.path.join(td, "config.json")
            write_json(cfg_path, {"root": td, "project_content": content})
            sw = "/Game/Benchmarks/C09/Test/World"; sa = "/Game/Benchmarks/C09/Test/Art"
            dag = {"root": td, "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2, "max_retries_failed_no_mutation": 1},
                   "locks": {"scope_locks": [sw, sa]},
                   "tasks": {"preflight": {"status": "done", "depends_on": [], "read_only": True},
                             "four_agents": {"status": "pending", "depends_on": ["preflight"],
                                             "write_scopes": [sw, sa],
                                             "agents": {"World": {"write_scope": sw}, "Art": {"write_scope": sa}},
                                             "command": ["group"]}}}
            dag_path = os.path.join(td, "dag.json"); write_json(dag_path, dag)
            state_path = Path(td, "results", "dag_state.json")
            snaps = {"World": {sw: {"a.uasset": core.hash_file(Path(content, "Benchmarks/C09/Test/World/a.uasset"))}},
                     "Art": {sa: {"b.uasset": core.hash_file(Path(content, "Benchmarks/C09/Test/Art/b.uasset"))}}}
            incident = {"id": "group-current", "started_epoch": time.time() - 1}
            write_json(Path(td, "results/reconciliation/four_agents__World.json"),
                       valid_proof(incident_id=incident["id"], task="four_agents", agent="World", session_id="sesW"))
            write_json(Path(td, "results/reconciliation/four_agents__Art.json"),
                       valid_proof(incident_id=incident["id"], task="four_agents", agent="Art", session_id="sesA"))
            write_json(Path(td, "sessions"), {}) if False else None
            os.makedirs(os.path.join(td, "sessions"), exist_ok=True)
            write_json(Path(td, "sessions/World.session.json"), {"agent": "World", "session_id": "sesW", "cost": 0.01})
            write_json(Path(td, "sessions/Art.session.json"), {"agent": "Art", "session_id": "sesA", "cost": 0.02})
            write_json(state_path, {"statuses": {"preflight": "done", "four_agents": "running"},
                                    "retries": {}, "snapshots": {}, "agent_snapshots": {"four_agents": snaps},
                                    "incidents": {"four_agents": incident},
                                    "sessions": {}, "agent_states": {}, "events": []})
            calls = {"n": 0}
            def runner(cmd, cwd, capture_output, text):
                calls["n"] += 1
                class P: returncode = 0; stdout = ""; stderr = ""
                return P()
            res = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertFalse(res["ok"]); self.assertEqual(calls["n"], 0)
            self.assertEqual(res["statuses"]["four_agents"], "reconciliation_required")
            self.assertEqual(res["agent_states"]["four_agents"]["World"]["status"], "resume_eligible_individual_only")
            self.assertEqual(res["agent_states"]["four_agents"]["Art"]["status"], "resume_eligible_individual_only")
            self.assertEqual(res["sessions"]["four_agents"]["World"]["cost"], 0.01)
            self.assertEqual(res["sessions"]["four_agents"]["World"]["session_id"], "sesW")
            # Continuation without cost never drops previous cost.
            write_json(Path(td, "sessions/World.result.json"), {"agent": "World", "session_id": "sesW", "status": "TIMEOUT_INTERRUPTED"})
            merged = run_dag._merge_session_row(res["sessions"]["four_agents"]["World"],
                                                json.loads(Path(td, "sessions/World.result.json").read_text(encoding="utf-8")))
            self.assertAlmostEqual(merged["cost"], 0.01)
            self.assertEqual(merged["session_id"], "sesW")

    def test_group_command_failure_never_relaunches_blindly(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); os.makedirs(os.path.join(content, "Benchmarks", "C09", "Test", "World"))
            cfg_path = os.path.join(td, "config.json"); write_json(cfg_path, {"root": td, "project_content": content})
            sw = "/Game/Benchmarks/C09/Test/World"
            dag = {"root": td, "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2, "max_retries_failed_no_mutation": 1},
                   "locks": {"scope_locks": [sw]},
                   "tasks": {"preflight": {"status": "done", "depends_on": [], "read_only": True},
                             "four_agents": {"status": "pending", "depends_on": ["preflight"], "write_scopes": [sw],
                                             "agents": {"World": {"write_scope": sw}}, "command": ["group"]}}}
            dag_path = os.path.join(td, "dag.json"); write_json(dag_path, dag)
            calls = {"n": 0}
            def runner(cmd, cwd, capture_output, text):
                calls["n"] += 1
                class P: returncode = 1; stdout = ""; stderr = "fail"
                return P()
            res = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertFalse(res["ok"]); self.assertEqual(calls["n"], 1)
            self.assertEqual(res["statuses"]["four_agents"], "reconciliation_required")

    def test_snapshot_error_before_task_fails_closed_and_readonly_needs_no_config(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); os.makedirs(content)
            cfg_path = os.path.join(td, "config.json"); write_json(cfg_path, {"root": td, "project_content": content})
            sw = "/Game/Benchmarks/C09/Test/World"
            dag = {"root": td, "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2},
                   "locks": {"scope_locks": [sw]},
                   "tasks": {"preflight": {"status": "done", "depends_on": [], "read_only": True},
                             "world": {"status": "pending", "depends_on": ["preflight"], "write_scope": sw,
                                       "command": ["world"]}}}
            dag_path = os.path.join(td, "dag.json"); write_json(dag_path, dag)
            calls = {"n": 0}
            def runner(cmd, cwd, capture_output, text):
                calls["n"] += 1
                class P: returncode = 0; stdout = ""; stderr = ""
                return P()
            with mock.patch.object(core, "scan_scope_files", side_effect=core.SnapshotError("read fail")):
                res = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertFalse(res["ok"]); self.assertEqual(calls["n"], 0)
            self.assertEqual(res["statuses"]["world"], "reconciliation_required")
            # Missing project_content for writer task fails closed too.
            res2 = run_dag.run_dag(dag_path, root=td, config_path=None, command_runner=runner)
            self.assertFalse(res2["ok"]); self.assertEqual(calls["n"], 0)

    def test_run_dag_expands_vars_and_runs_module_import_from_scratch(self):
        with tempfile.TemporaryDirectory() as td:
            dag = {"root": td, "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2},
                   "tasks": {"preflight": {"status": "done", "depends_on": [], "read_only": True},
                             "import_check": {"status": "pending", "depends_on": ["preflight"], "read_only": True,
                                              "command": [sys.executable, "-c",
                                                          "import tools.c09_orchestration.core as c; print('RUN_${RUN_ID}', c.MAX_AGENTS_HARD)"]}}}
            dag_path = os.path.join(td, "dag.json"); write_json(dag_path, dag)
            res = run_dag.run_dag(dag_path, root=td, env={"RUN_ID": "R9"})
            self.assertTrue(res["ok"]); self.assertEqual(res["statuses"]["import_check"], "done")
            dry = run_dag.run_dag(dag_path, root=td, dry_run=True, env={"RUN_ID": "R9"})
            self.assertTrue(dry["ok"]); self.assertEqual(dry["order"], ["preflight", "import_check"])
            self.assertTrue(os.path.isabs(dry["root"]))


class IntegrityAndWrapperTests(unittest.TestCase):
    def test_hash_snapshot_diff_allows_only_declared_scope(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); os.makedirs(os.path.join(content, "T08")); os.makedirs(os.path.join(content, "C09", "World"))
            Path(content, "T08", "map.umap").write_bytes(b"source")
            cfg = os.path.join(td, "Config"); os.makedirs(cfg); Path(cfg, "DefaultEngine.ini").write_text("x", encoding="utf-8")
            up = os.path.join(td, "p.uproject"); Path(up).write_text("{}", encoding="utf-8")
            base = integrity.snapshot(content, cfg, up)
            cur = integrity.snapshot(content, cfg, up)
            self.assertTrue(integrity.verify(base, cur, ["C09/"])["ok"])
            Path(content, "C09", "World", "PCG.uasset").write_bytes(b"new")
            cur = integrity.snapshot(content, cfg, up)
            ver = integrity.verify(base, cur, ["C09/"])
            self.assertTrue(ver["ok"]); self.assertEqual(ver["content"]["added_allowed"], ["C09/World/PCG.uasset"])
            Path(content, "T08", "map.umap").write_bytes(b"changed")
            cur = integrity.snapshot(content, cfg, up)
            ver = integrity.verify(base, cur, ["C09/"])
            self.assertFalse(ver["ok"]); self.assertIn("T08/map.umap", ver["content"]["modified"])

    def test_generated_wrapper_is_parseable_and_imports_repo_tools(self):
        import py_compile
        with tempfile.TemporaryDirectory() as td:
            p = gen_wrappers.render(repo_root=str(ROOT), root=td, host="127.0.0.1", port=8000, config="C09",
                                    limits={"C09": {"global": 2, "ports": {"8000": 2}}}, agent="A",
                                    scope="/Game/Benchmarks/C09/Test/A", workdir=os.path.join(td, "A"),
                                    project_identity="C:/proj/Content")
            py_compile.compile(p, doraise=True)
            text = Path(p).read_text(encoding="utf-8")
            self.assertIn("port=8000", text)
            self.assertIn(str(ROOT), text)
            self.assertIn("'ports': {8000: 2}", text)
            self.assertIn("project_identity", text)
            ns = {"__name__": "generated_wrapper_test"}
            exec(compile(text, p, "exec"), ns)
            self.assertEqual(Path(ns["core"].__file__).resolve(), (ROOT / "tools" / "c09_orchestration" / "ue_lock_core.py").resolve())


class MetricsTests(unittest.TestCase):
    def test_costs_unique_overlaps_and_lease_only_writer_concurrency(self):
        per_session = [
            {"agent": "World", "session_id": "s1", "cost": 0.01, "start": 0, "end": 10},
            {"agent": "World", "session_id": "s1", "cost": 0.01, "start": 0, "end": 10},
            {"agent": "Art", "session_id": "s2", "cost": 0.02, "start": 5, "end": 15},
        ]
        logs = [
            {"status": "OK", "lease_start_utc": "2026-12-26T17:00:00.000Z", "lease_end_utc": "2026-12-26T17:00:02.000Z",
             "wait_ms": 10, "attempts": [{"slow_task_rejected": False}]},
            # equal end/start: half-open, not overlapping
            {"status": "OK", "lease_start_utc": "2026-12-26T17:00:02.000Z", "lease_end_utc": "2026-12-26T17:00:04.000Z",
             "wait_ms": 20, "attempts": [{"slow_task_rejected": False}, {"slow_task_rejected": True}]},
            {"status": "REJECTED_STATIC_GUARD", "lease_start_utc": "2026-12-26T17:00:00.000Z",
             "lease_end_utc": "2026-12-26T17:00:04.000Z", "wait_ms": 100, "attempts": []},
        ]
        m = core.compute_metrics(per_session, 0.010, 0.050, budget=0.15,
                                 journal=[{"event": "phase", "name": "preparation", "duration_s": 12.5}], wrapper_logs=logs)
        self.assertEqual(m["agents_unique_cost_usd"], 0.03)
        self.assertEqual(m["supervisor_delta_usd"], 0.04)
        self.assertEqual(m["marginal_total_usd"], 0.07)
        self.assertFalse(m["budget_threshold_reached"])
        self.assertEqual(m["budget_mode"], "indicative_precheck_not_hard_cap")
        self.assertEqual(m["session_overlaps"]["max_overlap_agents"], 2)
        self.assertEqual(sorted(r["overlap_s"] for r in m["session_overlaps"]["pairwise"]), [5])
        wc = m["writer_concurrency"]
        self.assertEqual(wc["observed_max_concurrent_writers"], 1)
        self.assertEqual(wc["lease_interval_union_s"], 4.0)
        self.assertNotIn("engine_interval_union_s", wc)
        self.assertEqual(wc["lock_wait_ms_total"], 130)
        self.assertEqual(wc["retry_extra_total"], 1)
        self.assertEqual(wc["static_or_quarantined_rejects"], 1)
        self.assertEqual(m["phase_timings_s"]["preparation"], 12.5)
        # Actual overlap when a third lease spans boundary.
        logs2 = [
            {"status": "OK", "lease_start_utc": "2026-12-26T17:00:00.000Z", "lease_end_utc": "2026-12-26T17:00:03.000Z"},
            {"status": "OK", "lease_start_utc": "2026-12-26T17:00:01.000Z", "lease_end_utc": "2026-12-26T17:00:04.000Z"},
        ]
        self.assertEqual(core.writer_concurrency(logs2)["observed_max_concurrent_writers"], 2)
        reached = core.compute_metrics(per_session, 0.010, 0.300, budget=0.15)
        self.assertTrue(reached["budget_threshold_reached"])
        missing = core.compute_metrics([{"agent": "X", "session_id": "sx", "cost": None}], 0.0, 0.0)
        self.assertEqual(missing["missing_cost_sessions"], ["sx"])

    def test_duplicate_continuation_uses_highest_cost_and_latest_end(self):
        rows = [
            {"agent": "UI", "session_id": "s1", "cost": 0.010, "start": 0, "end": 5},
            {"agent": "UI", "session_id": "s1", "cost": 0.025, "start": 10, "end": 20},
        ]
        metrics = core.compute_metrics(rows, 0.0, 0.0)
        self.assertEqual(metrics["agents_unique_cost_usd"], 0.025)
        self.assertEqual(len(metrics["unique_sessions"]), 1)
        self.assertEqual(metrics["unique_sessions"][0]["start"], 0)
        self.assertEqual(metrics["unique_sessions"][0]["end"], 20)

    def test_group_aggregation_flags_missing_and_manifest_types(self):
        with tempfile.TemporaryDirectory() as td:
            sessions = Path(td, "sessions"); sessions.mkdir()
            (sessions / "a.result.json").write_text(json.dumps({"agent": "UI", "session_id": "s1", "cost": 0.01, "utc_ended": "t1"}), encoding="utf-8")
            (sessions / "b.result.json").write_text(json.dumps({"agent": "UI", "session_id": "s1", "cost": 0.03, "utc_ended": "t2"}), encoding="utf-8")
            (sessions / "c.result.json").write_text(json.dumps({"agent": "Art", "session_id": "s2", "cost": 0.02}), encoding="utf-8")
            agg = run_group.aggregate_result_files(str(sessions))
            self.assertEqual(agg["s1"]["cost"], 0.03)
            self.assertEqual(sum(r["cost"] for r in agg.values()), 0.05)
            (sessions / "d.result.json").write_text(json.dumps({"agent": "Missing", "session_id": "s3", "cost": None}), encoding="utf-8")
            rep = run_group.aggregate_result_files_report(str(sessions))
            self.assertIn("Missing", rep["missing_cost_agents"])
            self.assertFalse(run_group.manifest_state(td)["present"])
            Path(td, "result.json").write_text(json.dumps({"status": "PASS"}), encoding="utf-8")
            ms = run_group.manifest_state(td)
            self.assertTrue(ms["present"]); self.assertFalse(ms["schema_ok"]); self.assertIn("assets", ms["missing"])
            Path(td, "result.json").write_text(json.dumps({**good_manifest(), "placement": []}), encoding="utf-8")
            self.assertFalse(run_group.manifest_state(td)["schema_ok"])

    def test_snapshot_resources_has_no_windows_shell_dependency(self):
        from tools.c09_orchestration import snapshot_resources
        source = (ROOT / "tools" / "c09_orchestration" / "snapshot_resources.py").read_text(encoding="utf-8")
        self.assertNotIn("powershell", source.lower())
        snap = snapshot_resources.snapshot()
        self.assertIn("host", snap); self.assertIn("cpu_count", snap["host"])

    def test_report_schema_requires_exact_keys(self):
        good = {"status": "PASS", "assets": [], "dependencies": [], "placement": {}, "bindings": {}, "tests": [], "blockers": []}
        summary = core.summarize_results([{"agent": "World", "session_id": "s1", "result": good},
                                          {"agent": "Art", "session_id": "s2", "result": {"status": "PASS"}}])
        self.assertFalse(summary["all_schema_ok"])
        self.assertEqual(summary["statuses"][1]["missing_keys"], ["assets", "bindings", "blockers", "dependencies", "placement", "tests"])
        self.assertTrue(core.summarize_results([{"agent": "World", "session_id": "s1", "result": good}])["all_schema_ok"])


class GroupRunnerTests(unittest.TestCase):
    def test_terminal_outcome_requires_explicit_success(self):
        self.assertTrue(run_group.is_terminal_success("success"))
        self.assertTrue(run_group.is_terminal_success({"status": "completed"}))
        for bad in (True, 1, "weird", {"foo": 1}, {"status": "error"}, {"status": "success", "error": "x"}):
            self.assertFalse(run_group.is_terminal_success(bad), bad)
        self.assertTrue(run_group.is_timeout_error(TimeoutError("timed out")))
        self.assertTrue(run_group.is_timeout_error(socket.timeout("timeout")))

    class FakeClient:
        def __init__(self, *, sup_cost=0.01, outcome="success", wait_ok=True, wait_timeout=False,
                     prompt_exc=None, confirmed=True, agent_cost=0.01, prompt_ack="m1", reuse_sid=False):
            self.sup_cost = sup_cost
            self.outcome = outcome
            self.wait_ok = wait_ok
            self.wait_timeout = wait_timeout
            self.prompt_exc = prompt_exc
            self.confirmed = confirmed
            self.agent_cost = agent_cost
            self.prompt_calls = 0
            self.interrupt_calls = 0
            self.sid_counter = 0
            self.sessions = {}
            self.prompt_ack = prompt_ack
            self.reuse_sid = reuse_sid
        def session_info(self, sid):
            if sid == "sup":
                return {"id": "sup", "cost": self.sup_cost}
            return self.sessions.get(sid, {"id": sid, "cost": self.agent_cost})
        def create_session(self, title, directory, agent, model, metadata=None):
            self.sid_counter += 1
            sid = "s1" if self.reuse_sid and self.sid_counter == 1 else f"s{self.sid_counter}"
            self.sessions[sid] = {"id": sid, "cost": self.agent_cost, "outcome": self.outcome}
            return {"id": sid}
        def prompt(self, sid, text):
            self.prompt_calls += 1
            if self.prompt_exc is not None:
                raise self.prompt_exc
            return {"data": {"id": self.prompt_ack}}
        def wait_session(self, sid, timeout=420.0, poll=1.0):
            if self.wait_timeout:
                return {"ok": False, "timeout": True, "session": {"id": sid}}
            if not self.wait_ok:
                return {"ok": False, "ambiguous_outcome": True, "outcome": {"weird": 1}, "session": {"id": sid}}
            return {"ok": True, "outcome": self.outcome, "session": {"id": sid, "cost": self.agent_cost}}
        def interrupt(self, sid):
            self.interrupt_calls += 1
            return {"ok": True}
        def confirm_stopped(self, sid, deadline_s=5.0, poll=0.25):
            return {"confirmed": self.confirmed}
        def summarize_session(self, sid):
            return {"session": {"id": sid, "cost": self.agent_cost, "outcome": self.outcome},
                    "tools": {"execute": 1}, "final_text": "done", "messages": 2}

    def _spec(self, td, agent="World"):
        return {"agent": agent, "title": agent, "workdir": os.path.join(td, "wd_" + agent),
                "prompt": "do task", "scope": f"/Game/Benchmarks/C09/R1/{agent}"}

    def _cfg(self):
        return {"agent": "build", "campaign": "C09", "model": {"id": "m"}, "interrupt_confirm_timeout_s": 0.05}

    def test_prompt_timeout_is_ambiguous_no_redispatch_and_persisted(self):
        with tempfile.TemporaryDirectory() as td:
            client = self.FakeClient(prompt_exc=TimeoutError("timed out"))
            res = run_group.run_one(client, self._spec(td), td, self._cfg())
            self.assertEqual(res["status"], "PROMPT_AMBIGUOUS")
            self.assertTrue(res["ambiguous_transport"]); self.assertTrue(res["reconciliation_required"])
            self.assertEqual(client.prompt_calls, 1)
            self.assertTrue(os.path.isfile(os.path.join(td, "sessions", "World.result.json")))
            journal = Path(td, "results", "group_journal.jsonl").read_text(encoding="utf-8")
            self.assertIn("prompt_error", journal)

    def test_interrupt_unconfirmed_requires_reconciliation_confirmed_timeout_fails_group(self):
        with tempfile.TemporaryDirectory() as td:
            client = self.FakeClient(wait_ok=False, wait_timeout=True, confirmed=False)
            res = run_group.run_one(client, self._spec(td), td, self._cfg())
            self.assertEqual(res["status"], "RECONCILIATION_REQUIRED")
            self.assertTrue(res["reconciliation_required"]); self.assertTrue(res["stop_unconfirmed"])
            self.assertEqual(client.interrupt_calls, 1)
        with tempfile.TemporaryDirectory() as td:
            client = self.FakeClient(wait_ok=False, wait_timeout=True, confirmed=True)
            spec = self._spec(td)
            summary = run_group.run_group(client, [spec], td, self._cfg(), "sup", 0.0, 1.0)
            self.assertFalse(summary["ok"])
            self.assertEqual(summary["phase"], "STOP_FAILED")
            self.assertEqual(summary["results"][0]["status"], "TIMEOUT_INTERRUPTED")

    def test_budget_precheck_ambiguity_and_missing_costs(self):
        with tempfile.TemporaryDirectory() as td:
            client = self.FakeClient(sup_cost=2.0)
            summary = run_group.run_group(client, [self._spec(td)], td, self._cfg(), "sup", 0.0, 0.15)
            self.assertEqual(summary["phase"], "STOP_BUDGET"); self.assertFalse(summary["ok"])
            self.assertEqual(client.prompt_calls, 0)
        with tempfile.TemporaryDirectory() as td:
            client = self.FakeClient(sup_cost=None)
            summary = run_group.run_group(client, [self._spec(td)], td, self._cfg(), "sup", 0.0, 1.0)
            self.assertEqual(summary["phase"], "STOP_AMBIGUOUS"); self.assertFalse(summary["ok"])
            self.assertIn("supervisor", summary["missing_costs"])
        with tempfile.TemporaryDirectory() as td:
            client = self.FakeClient(agent_cost=None)
            summary = run_group.run_group(client, [self._spec(td)], td, self._cfg(), "sup", 0.0, 1.0)
            self.assertFalse(summary["ok"]); self.assertIn("World", summary["missing_costs"])
        with tempfile.TemporaryDirectory() as td:
            sessions = Path(td, "sessions"); sessions.mkdir()
            (sessions / "old.result.json").write_text(json.dumps({"agent": "World", "session_id": "s0", "cost": None}), encoding="utf-8")
            summary = run_group.run_group(self.FakeClient(), [self._spec(td)], td, self._cfg(), "sup", 0.0, 1.0)
            self.assertEqual(summary["phase"], "STOP_AMBIGUOUS"); self.assertFalse(summary["ok"])

    def test_group_success_nonzero_main_for_budget_and_failure(self):
        with tempfile.TemporaryDirectory() as td:
            client = self.FakeClient(agent_cost=0.01)
            summary = run_group.run_group(client, [self._spec(td)], td, self._cfg(), "sup", 0.0, 1.0)
            self.assertTrue(summary["ok"]); self.assertEqual(summary["phase"], "group_done")
            self.assertEqual(summary["agents_unique_cost"], 0.01)
            self.assertAlmostEqual(summary["marginal_total"], 0.02)
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td, "cfg.json")
            root = Path(td, "run"); (root / "baseline").mkdir(parents=True)
            write_json(root / "baseline" / "supervisor_session_initial.json", {"id": "sup", "cost": 0.0})
            write_json(Path(td, "specs.json"), [self._spec(str(root))])
            write_json(cfg_path, {"root": str(root), "project_content": str(Path(td, "Content")),
                                  "budget_usd": 0.05, "agent": "build", "model": {"id": "m"},
                                  "opencode": {"base_url": "http://127.0.0.1:4096", "username": "opencode",
                                               "password_env": "OPENCODE_PASSWORD"}})
            with mock.patch.dict(os.environ, {"OPENCODE_PASSWORD": "secret"}, clear=False):
                with mock.patch.object(run_group, "OpenCodeClient", return_value=self.FakeClient(sup_cost=2.0)):
                    rc = run_group.main(["--config", str(cfg_path), "--specs", str(Path(td, "specs.json"))])
                self.assertEqual(rc, 1)
                with mock.patch.object(run_group, "OpenCodeClient", return_value=self.FakeClient(wait_timeout=True, confirmed=False)):
                    rc = run_group.main(["--config", str(cfg_path), "--specs", str(Path(td, "specs.json")),
                                         "--budget", "10"])
                self.assertEqual(rc, 1)
                client = self.FakeClient(agent_cost=0.01)
                with mock.patch.object(run_group, "OpenCodeClient", return_value=client):
                    rc = run_group.main(["--config", str(cfg_path), "--specs", str(Path(td, "specs.json")),
                                         "--budget", "10"])
                self.assertEqual(rc, 1)
                self.assertEqual(client.prompt_calls, 0)


class PrepareRunTests(unittest.TestCase):
    def _env(self, td):
        return {"C09_ROOT": os.path.join(td, "scratch"), "C09_PROJECT_CONTENT": os.path.join(td, "proj", "Content"),
                "C09_UPROJECT": os.path.join(td, "proj", "P.uproject"), "OPENCODE_URL": "http://127.0.0.1:4096",
                "OPENCODE_PASSWORD": "super-secret-password-value"}

    def test_prepare_run_dry_run_generates_complete_portable_kit_without_placeholders_or_secrets(self):
        with tempfile.TemporaryDirectory() as td:
            env = self._env(td)
            out = os.path.join(td, "run_root")
            res = prepare_run.prepare_run(str(EXAMPLES / "config.example.json"), str(EXAMPLES / "manifest.example.json"),
                                          str(EXAMPLES / "prompts"), out_root=out, run_id="R1", env=env, dry_run=True)
            self.assertTrue(res["ok"]); self.assertEqual(res["run_id"], "R1")
            self.assertTrue(os.path.isabs(res["config"])); self.assertTrue(os.path.isabs(res["dag"]))
            cfg = json.loads(Path(res["config"]).read_text(encoding="utf-8"))
            self.assertTrue(os.path.isabs(cfg["root"])); self.assertTrue(os.path.isabs(cfg["project_content"]))
            self.assertEqual(cfg["run_id"], "R1")
            dag = json.loads(Path(res["dag"]).read_text(encoding="utf-8"))
            self.assertTrue(core.validate_dag(dag)["ok"])
            self.assertEqual(dag["tasks"]["four_agents"]["write_scopes"], [
                f"/Game/Benchmarks/C09/R1/{a}" for a in ["World", "Art", "Gameplay", "UIAudio"]])
            self.assertIn("read_only", dag["tasks"]["preflight"])
            self.assertTrue(os.path.isabs(dag["root"]))
            specs = json.loads(Path(res["specs"]).read_text(encoding="utf-8"))
            self.assertEqual([s["agent"] for s in specs], ["World", "Art", "Gameplay", "UIAudio"])
            self.assertLessEqual(len(specs), dag["limits"]["max_parallel_agents"])
            for agent, prompt_path in res["prompts"].items():
                text = Path(prompt_path).read_text(encoding="utf-8")
                self.assertNotIn("{{", text); self.assertNotIn("}}", text)
                self.assertIn("/Game/Benchmarks/C09/R1/", text)
                self.assertNotIn(env["OPENCODE_PASSWORD"], text)
                self.assertTrue(os.path.isfile(os.path.join(res["workdirs"][agent], "ue.py")))
            self.assertIn("BP_C09_HUDController", Path(res["prompts"]["Integration"]).read_text(encoding="utf-8"))
            self.assertIn("CreateDelegate", Path(res["prompts"]["Integration"]).read_text(encoding="utf-8"))
            self.assertIn("SlateInspector", Path(res["prompts"]["Integration"]).read_text(encoding="utf-8"))
            # Secret must not appear in any generated file.
            for p in Path(out).rglob("*"):
                if p.is_file():
                    self.assertNotIn(env["OPENCODE_PASSWORD"], p.read_text(encoding="utf-8", errors="ignore"), str(p))
            self.assertTrue((Path(out) / "baseline" / "README.md").is_file())
            self.assertTrue((Path(out) / "baseline" / "journal_instructions.md").is_file())
            self.assertTrue((Path(out) / "run.json").is_file())
            # Exact assets in generated barrier include all producer contracts.
            exp = dag["tasks"]["manifest_barrier"]["expected_manifests"]["{root}/workdirs/Gameplay/result.json"]
            self.assertEqual(set(exp["expected_assets"]), {
                "/Game/Benchmarks/C09/R1/Gameplay/BP_C09_Quest", "/Game/Benchmarks/C09/R1/Gameplay/BP_C09_Relic"})
            self.assertTrue(exp["require_external_validation"])

    def test_prepare_run_unique_ids_limits_validation_and_cli_from_scratch(self):
        with tempfile.TemporaryDirectory() as td:
            env = self._env(td)
            r1 = prepare_run.prepare_run(str(EXAMPLES / "config.example.json"), str(EXAMPLES / "manifest.example.json"),
                                         str(EXAMPLES / "prompts"), out_root=os.path.join(td, "a"), env=env, dry_run=True)
            r2 = prepare_run.prepare_run(str(EXAMPLES / "config.example.json"), str(EXAMPLES / "manifest.example.json"),
                                         str(EXAMPLES / "prompts"), out_root=os.path.join(td, "b"), env=env, dry_run=True)
            self.assertNotEqual(r1["run_id"], r2["run_id"])
            bad_cfg = json.loads((EXAMPLES / "config.example.json").read_text(encoding="utf-8"))
            bad_cfg["limits"]["max_parallel_agents"] = 1
            bad_cfg_path = Path(td, "bad.json"); write_json(bad_cfg_path, bad_cfg)
            with self.assertRaises(core.ConfigError):
                prepare_run.prepare_run(str(bad_cfg_path), str(EXAMPLES / "manifest.example.json"),
                                        str(EXAMPLES / "prompts"), out_root=os.path.join(td, "c"), env=env, dry_run=True)
            bad_cfg = json.loads((EXAMPLES / "config.example.json").read_text(encoding="utf-8"))
            bad_cfg["ue"]["writer_caps"]["global"] = 3
            write_json(bad_cfg_path, bad_cfg)
            with self.assertRaises(core.ConfigError):
                prepare_run.prepare_run(str(bad_cfg_path), str(EXAMPLES / "manifest.example.json"),
                                        str(EXAMPLES / "prompts"), out_root=os.path.join(td, "d"), env=env, dry_run=True)
            # CLI dry-run launched from a scratch cwd (module import needs PYTHONPATH like run_dag supplies).
            scratch_cwd = os.path.join(td, "scratch_cwd"); os.makedirs(scratch_cwd)
            cli_env = {**os.environ, **env, "PYTHONPATH": str(ROOT)}
            proc = subprocess.run([sys.executable, "-B", "-m", "tools.c09_orchestration.prepare_run",
                                   "--config", str(EXAMPLES / "config.example.json"),
                                   "--manifest", str(EXAMPLES / "manifest.example.json"),
                                   "--templates", str(EXAMPLES / "prompts"),
                                   "--out", os.path.join(td, "cli_run"), "--run-id", "RCLI", "--dry-run"],
                                  cwd=scratch_cwd, env=cli_env, capture_output=True, text=True, timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["ok"]); self.assertEqual(payload["run_id"], "RCLI")
            self.assertTrue(os.path.isfile(os.path.join(td, "cli_run", "dag.json")))

    def test_docs_cover_c01_to_c09r_and_correct_c09_partial_wording(self):
        doc = (ROOT / "docs" / "c09-adaptive-orchestration.md").read_text(encoding="utf-8")
        for tok in ["C01", "C02", "C03", "C04", "C05.1", "C05.2/R", "C05.3R", "C05.4", "C05.5", "C06R", "C07/C08", "C09R"]:
            self.assertIn(tok, doc)
        for tok in ["2363", "2954", "3307", "3842", "5.1647", "4.6105", "9.8714", "8.0468", "2.026",
                    "22.9914", "18.4399", "1.7398", "2.085", "2.483", "2.220", "2.062", "0.103780", ".470308485",
                    ".574088485", ".157532", "snapshot", "final", "50.7", "9.95MB", "6348", "8202", "8470"]:
            self.assertIn(tok, doc)
        compat = (ROOT / "docs" / "compatibility.md").read_text(encoding="utf-8")
        self.assertIn("C09R", compat)
        self.assertIn("initial partial", compat.lower())


if __name__ == "__main__":
    unittest.main()
