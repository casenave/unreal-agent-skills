"""Offline tests for C09 orchestration helpers (no Unreal, no network)."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.c09_orchestration import core, run_dag, ue_lock_core


def sample_dag():
    return {
        "root": ".",
        "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2, "max_retries_failed_no_mutation": 1},
        "locks": {"scope_locks": ["/Game/Benchmarks/C09/Test/World", "/Game/Benchmarks/C09/Test/Art", "/Game/Benchmarks/C09/Test/Integration"]},
        "tasks": {
            "preflight": {"status": "done", "depends_on": []},
            "world": {"status": "pending", "depends_on": ["preflight"], "write_scope": "/Game/Benchmarks/C09/Test/World"},
            "art": {"status": "pending", "depends_on": ["preflight"], "write_scope": "/Game/Benchmarks/C09/Test/Art"},
            "barrier": {"status": "pending", "depends_on": ["world", "art"]},
            "integrator": {"status": "pending", "depends_on": ["barrier"], "write_scope": "/Game/Benchmarks/C09/Test/Integration"},
        },
    }


class ConfigAndScopeTests(unittest.TestCase):
    def test_expand_vars_fails_closed_without_echoing_secret(self):
        self.assertEqual(core.expand_vars({"a": "${ROOT}/x", "b": ["${N}"]}, {"ROOT": "C:/r", "N": "2"}), {"a": "C:/r/x", "b": ["2"]})
        with self.assertRaises(core.ConfigError) as ctx:
            core.expand_vars("${MISSING_VALUE}", {})
        self.assertIn("MISSING_VALUE", str(ctx.exception))
        self.assertNotIn("secret", str(ctx.exception))

    def test_scope_validation_and_containment(self):
        self.assertEqual(core.normalize_scope("/Game/Benchmarks/C09/Test/World/"), "/Game/Benchmarks/C09/Test/World")
        for bad in ["", "/Game", "/Game/../Secret", "/Temp/X", "/Game//X", "/Game/X\\Y"]:
            with self.assertRaises(core.ConfigError):
                core.normalize_scope(bad)
        scopes = {"World": "/Game/Benchmarks/C09/Test/World", "Art": "/Game/Benchmarks/C09/Test/Art"}
        self.assertEqual(core.lane_for_package(scopes, "/Game/Benchmarks/C09/Test/World/PCG_C09.PCG_C09"), "World")
        self.assertEqual(core.lane_for_package(scopes, "/Game/Benchmarks/C09/Test/Worldish/X"), None)
        self.assertEqual(core.lane_for_package(scopes, "/Game/Benchmarks/T08_11_PlayableVillage/X"), None)

    def test_physical_path_cannot_escape_content(self):
        p = core.physical_path_for_package("/tmp/proj/Content", "/Game/Benchmarks/C09/Test/Art/BP_C09_Outpost")
        self.assertTrue(p.replace("\\", "/").endswith("/Content/Benchmarks/C09/Test/Art/BP_C09_Outpost.uasset"))
        with self.assertRaises(core.ConfigError):
            core.physical_path_for_package("/tmp/proj/Content", "/Engine/Meshes/Cube")
        with self.assertRaises(core.ConfigError):
            core.physical_path_for_package("/tmp/proj/Content", "/Game/X/../../evil")


class DagTests(unittest.TestCase):
    def test_valid_dag_and_ready_tasks(self):
        dag = sample_dag()
        self.assertTrue(core.validate_dag(dag)["ok"])
        self.assertEqual(core.ready_tasks(dag, {"preflight": "done"}), ["art", "world"])
        self.assertEqual(core.topological_order(dag)[0], "preflight")
        self.assertEqual(core.ready_tasks(dag, {"preflight": "done", "world": "done", "art": "done"}), ["barrier"])

    def test_rejects_caps_cycles_overlaps_and_unlocked_writers(self):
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

    def test_portable_examples_load_and_validate(self):
        env = {"RUN_ID": "R1", "C09_ROOT": "C:/scratch/root", "C09_PROJECT_CONTENT": "C:/proj/Content",
               "C09_UPROJECT": "C:/proj/P.uproject", "OPENCODE_URL": "http://127.0.0.1:4096"}
        examples = ROOT / "tools" / "c09_orchestration" / "examples"
        cfg = core.load_config(examples / "config.example.json", env)
        self.assertEqual(cfg["ue"]["writer_caps"]["global"], 2)
        self.assertEqual(cfg["opencode"]["password_env"], "OPENCODE_PASSWORD")
        self.assertNotIn("password", cfg["opencode"])
        man = core.expand_vars(json.loads((examples / "manifest.example.json").read_text(encoding="utf-8")), env)
        self.assertEqual(man["scope"], "/Game/Benchmarks/C09/R1")
        dag = core.expand_vars(json.loads((examples / "dag.example.json").read_text(encoding="utf-8")), env)
        self.assertTrue(core.validate_dag(dag)["ok"])
        self.assertEqual(core.ready_tasks(dag), ["four_agents"])
        dag["tasks"]["preflight"]["status"] = "pending"
        self.assertEqual(core.ready_tasks(dag), ["preflight"])
        for prompt in ["common.md", "world.md", "art.md", "gameplay.md", "uiaudio.md", "integrator.md"]:
            self.assertTrue((examples / "prompts" / prompt).is_file())

    def test_retry_only_when_failed_and_scope_unmutated(self):
        dag = sample_dag()
        ok = core.plan_resume(dag, "world", "failed", mutated_scopes=[], observed={"preflight": "done"})
        self.assertTrue(ok["allowed"])
        self.assertEqual(ok["reason"], "failed_without_mutation")
        mutated = core.plan_resume(dag, "world", "failed", mutated_scopes=["/Game/Benchmarks/C09/Test/World"], observed={"preflight": "done"})
        self.assertFalse(mutated["allowed"]); self.assertEqual(mutated["reason"], "scope_mutated_reconcile_first")
        spent = core.plan_resume(dag, "world", "failed", mutated_scopes=[], observed={"preflight": "done"}, retries_used=1)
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
    def test_scope_lock_is_exclusive_and_cleans_up(self):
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
            with self.assertRaises(core.LockTimeout):
                with core.acquired_dir_lock(lock, "c", timeout_s=0.01):
                    pass
            os.rmdir(lock)

    def test_shared_writer_cap_reaches_two_and_never_exceeds(self):
        with tempfile.TemporaryDirectory() as td:
            active = 0; peak = 0; guard = threading.Lock(); errors = []

            def worker(i):
                nonlocal active, peak
                try:
                    with core.writer_lease(os.path.join(td, "locks"), port=8000, config="C09", owner=f"w{i}",
                                           scope=f"/Game/Benchmarks/C09/Test/Lane{i}", global_max=2, port_max=2, timeout_s=5):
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
            base = os.path.join(td, "locks", "C09")
            self.assertEqual(sorted(os.listdir(base)), [])

    def test_scope_lock_blocks_same_scope_concurrent_writer(self):
        with tempfile.TemporaryDirectory() as td:
            peak = 0; active = 0; guard = threading.Lock(); errors = []
            def worker(i):
                nonlocal active, peak
                try:
                    with core.writer_lease(os.path.join(td, "locks"), port=8000, config="C09", owner=f"w{i}",
                                           scope="/Game/Benchmarks/C09/Test/Same", global_max=2, port_max=2, timeout_s=5):
                        with guard:
                            active += 1; peak = max(peak, active)
                        time.sleep(0.03)
                        with guard:
                            active -= 1
                except Exception as exc:
                    errors.append(repr(exc))
            ts = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
            for t in ts: t.start()
            for t in ts: t.join(6)
            self.assertFalse(errors); self.assertEqual(peak, 1)


class LockCoreTests(unittest.TestCase):
    def test_static_guard_rejects_global_save_before_any_mcp_call(self):
        with tempfile.TemporaryDirectory() as td:
            rc = ue_lock_core.run(root=td, port=8000, config="C09", agent="A", scope="/Game/Benchmarks/C09/Test/A",
                                  code="import unreal\nunreal.EditorAssetLibrary.save_directory('/Game/X')\n", timeout_s=5)
            self.assertEqual(rc, 2)
            logs = list(Path(td, "logs").rglob("*.json"))
            self.assertEqual(len(logs), 1)
            doc = json.loads(logs[0].read_text(encoding="utf-8"))
            self.assertEqual(doc["status"], "REJECTED_STATIC_GUARD")
            self.assertIn("forbidden tokens", doc["errors"][0])

    def test_bad_config_or_port_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                ue_lock_core.run(root=td, port=8000, config="B", agent="A", scope="/Game/Benchmarks/C09/Test/A", code="x")
            with self.assertRaises(ValueError):
                ue_lock_core.run(root=td, port=8001, config="C09", agent="A", scope="/Game/Benchmarks/C09/Test/A", code="x")

    def test_static_guard_rejects_global_save_packages_and_out_of_scope_literal(self):
        with tempfile.TemporaryDirectory() as td:
            rc = ue_lock_core.run(root=td, port=8000, config="C09", agent="A", scope="/Game/Benchmarks/C09/Test/A",
                                  code="import unreal\nunreal.EditorLoadingAndSavingUtils.save_packages(True, [])\n", timeout_s=5)
            self.assertEqual(rc, 2)
            rc = ue_lock_core.run(root=td, port=8000, config="C09", agent="A", scope="/Game/Benchmarks/C09/Test/A",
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

    def test_sse_parser(self):
        rpc = {"jsonrpc": "2.0", "id": 1, "result": {"ok": True}}
        raw = "event: message\ndata: " + json.dumps(rpc) + "\n\n"
        self.assertEqual(ue_lock_core.parse_rpc(raw), rpc)
        self.assertEqual(ue_lock_core.parse_rpc(json.dumps(rpc)), rpc)


class IsolationAndResumeTests(unittest.TestCase):
    def test_scope_mutation_detects_only_own_scope(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); own = os.path.join(content, "Benchmarks", "C09", "Test", "World")
            other = os.path.join(content, "Benchmarks", "T08_11_PlayableVillage")
            os.makedirs(own); os.makedirs(other)
            before = core.scan_scope_files(content, "/Game/Benchmarks/C09/Test/World")
            Path(other, "untouched.uasset").write_bytes(b"x")
            self.assertFalse(core.scope_mutated(content, "/Game/Benchmarks/C09/Test/World", before))
            Path(own, "PCG_C09.uasset").write_bytes(b"new")
            self.assertTrue(core.scope_mutated(content, "/Game/Benchmarks/C09/Test/World", before))

    def test_same_size_scope_rewrite_is_detected(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); own = os.path.join(content, "Benchmarks", "C09", "Test", "World")
            os.makedirs(own)
            target = Path(own, "asset.uasset")
            target.write_bytes(b"abc")
            before = core.scan_scope_files(content, "/Game/Benchmarks/C09/Test/World")
            target.write_bytes(b"xyz")
            self.assertEqual(target.stat().st_size, 3)
            self.assertTrue(core.scope_mutated(content, "/Game/Benchmarks/C09/Test/World", before))

    def test_dag_barrier_validates_result_manifest_keys(self):
        with tempfile.TemporaryDirectory() as td:
            manifest = Path(td, "result.json")
            manifest.write_text(json.dumps({"status": "PASS"}), encoding="utf-8")
            dag = {
                "limits": {"max_parallel_agents": 4, "max_parallel_writers": 2},
                "locks": {"scope_locks": ["/Game/Benchmarks/C09/Test/World"]},
                "tasks": {
                    "barrier": {"status": "pending", "depends_on": [], "result_paths": ["{root}/result.json"],
                                "manifest_required_keys": ["status", "assets", "dependencies", "placement", "bindings", "tests", "blockers"]}
                },
            }
            dag_path = os.path.join(td, "dag.json"); Path(dag_path).write_text(json.dumps(dag), encoding="utf-8")
            bad = run_dag.run_dag(dag_path, root=td, config_path=None)
            self.assertFalse(bad["ok"]); self.assertEqual(bad["statuses"]["barrier"], "blocked")
            manifest.write_text(json.dumps({"status": "PASS", "assets": [], "dependencies": [], "placement": {},
                                            "bindings": {}, "tests": [], "blockers": []}), encoding="utf-8")
            state_path = Path(td, "results", "dag_state.json")
            if state_path.exists():
                state_path.unlink()
            good = run_dag.run_dag(dag_path, root=td, config_path=None)
            self.assertTrue(good["ok"]); self.assertEqual(good["statuses"]["barrier"], "done")

    def test_interrupted_running_task_reconciles_or_retries_from_saved_snapshot(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); own = os.path.join(content, "Benchmarks", "C09", "Test", "World")
            os.makedirs(own); Path(own, "a.uasset").write_bytes(b"same")
            cfg_path = os.path.join(td, "config.json")
            Path(cfg_path).write_text(json.dumps({"root": td, "project_content": content}), encoding="utf-8")
            dag = sample_dag(); dag["root"] = td
            dag["locks"]["scope_locks"] = ["/Game/Benchmarks/C09/Test/World"]
            dag["tasks"] = {"preflight": {"status": "done", "depends_on": []},
                            "world": {"status": "pending", "depends_on": ["preflight"], "write_scope": "/Game/Benchmarks/C09/Test/World",
                                      "command": ["world"], "result_paths": ["{root}/result.json"]}}
            Path(td, "result.json").write_text('{"status":"PASS"}', encoding="utf-8")
            dag_path = os.path.join(td, "dag.json"); Path(dag_path).write_text(json.dumps(dag), encoding="utf-8")
            # Mutated while running: no blind retry.
            before_mutated = {"a.uasset": core.hash_file(Path(own, "a.uasset"))}
            Path(own, "a.uasset").write_bytes(b"edit")
            state_path = Path(td, "results", "dag_state.json")
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(json.dumps({"statuses": {"preflight": "done", "world": "running"}, "retries": {},
                                              "snapshots": {"world": before_mutated}, "events": []}), encoding="utf-8")
            calls = {"n": 0}
            def runner(*args, **kwargs):
                calls["n"] += 1
                class P: returncode = 0; stdout = ""; stderr = ""
                return P()
            blocked = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertFalse(blocked["ok"]); self.assertEqual(calls["n"], 0)
            self.assertEqual(blocked["statuses"]["world"], "reconciliation_required")
            # Unchanged while interrupted: one bounded retry runs.
            state_path.write_text(json.dumps({"statuses": {"preflight": "done", "world": "running"}, "retries": {},
                                              "snapshots": {"world": {"a.uasset": core.hash_file(Path(own, "a.uasset"))}}, "events": []}), encoding="utf-8")
            retried = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertTrue(retried["ok"]); self.assertEqual(calls["n"], 1)
            self.assertEqual(retried["retries"]["world"], 1)

    def test_command_timeout_reconciles_mutation_and_retries_clean_failure(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); own = os.path.join(content, "Benchmarks", "C09", "Test", "World")
            os.makedirs(own)
            cfg_path = os.path.join(td, "config.json")
            Path(cfg_path).write_text(json.dumps({"root": td, "project_content": content}), encoding="utf-8")
            dag = sample_dag(); dag["root"] = td
            dag["locks"]["scope_locks"] = ["/Game/Benchmarks/C09/Test/World"]
            dag["tasks"] = {"preflight": {"status": "done", "depends_on": []},
                            "world": {"status": "pending", "depends_on": ["preflight"], "write_scope": "/Game/Benchmarks/C09/Test/World",
                                      "command": ["world"], "timeout_s": 0.01, "result_paths": ["{root}/result.json"]}}
            dag_path = os.path.join(td, "dag.json"); Path(dag_path).write_text(json.dumps(dag), encoding="utf-8")
            Path(td, "result.json").write_text('{"status":"PASS"}', encoding="utf-8")
            calls = {"n": 0}
            def timeout_runner(cmd, cwd, capture_output, text, timeout=None):
                calls["n"] += 1
                self.assertEqual(timeout, 0.01)
                raise __import__("subprocess").TimeoutExpired(cmd, timeout)
            result = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=timeout_runner)
            self.assertFalse(result["ok"]); self.assertEqual(calls["n"], 2)  # one bounded retry, no mutation
            self.assertEqual(result["retries"]["world"], 1)
            # Mutating timeout must stop for reconciliation.
            state_path = Path(td, "results", "dag_state.json")
            if state_path.exists(): state_path.unlink()
            def mutating_timeout(cmd, cwd, capture_output, text, timeout=None):
                Path(own, "changed.uasset").write_bytes(b"x")
                raise __import__("subprocess").TimeoutExpired(cmd, timeout)
            state_path.write_text(json.dumps({"statuses": {"preflight": "done", "world": "pending"}, "retries": {}, "snapshots": {}, "events": []}), encoding="utf-8")
            result2 = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=mutating_timeout)
            self.assertEqual(result2["statuses"]["world"], "reconciliation_required")

    def test_dag_runner_retries_unmutated_failure_once(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); os.makedirs(content)
            Path(td, "result.json").write_text('{"status":"PASS"}', encoding="utf-8")
            dag = sample_dag(); dag["root"] = td; dag["locks"]["scope_locks"] = ["/Game/Benchmarks/C09/Test/World"]
            dag["tasks"] = {
                "preflight": {"status": "done", "depends_on": [], "result_paths": ["{root}/result.json"]},
                "world": {"status": "pending", "depends_on": ["preflight"], "write_scope": "/Game/Benchmarks/C09/Test/World",
                           "command": ["world"], "result_paths": ["{root}/result.json"]},
                "barrier": {"status": "pending", "depends_on": ["world"], "result_paths": ["{root}/result.json"]},
            }
            calls = {"n": 0}
            def runner(cmd, cwd, capture_output, text):
                calls["n"] += 1
                class P: returncode = 1 if calls["n"] == 1 else 0; stdout = ""; stderr = ""
                return P()
            dag_path = os.path.join(td, "dag.json"); Path(dag_path).write_text(json.dumps(dag), encoding="utf-8")
            result = run_dag.run_dag(dag_path, root=td, config_path=None, command_runner=runner)
            self.assertTrue(result["ok"]); self.assertEqual(calls["n"], 2); self.assertEqual(result["retries"]["world"], 1)
            journal = [json.loads(line) for line in Path(result["journal"]).read_text(encoding="utf-8").splitlines()]
            self.assertTrue(any(e.get("event") == "task_retry" and e.get("task") == "world" for e in journal))

    def test_dag_runner_blocks_retry_if_scope_mutated(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); os.makedirs(content)
            cfg_path = os.path.join(td, "config.json")
            Path(cfg_path).write_text(json.dumps({"root": td, "project_content": content}), encoding="utf-8")
            dag = sample_dag(); dag["root"] = td; dag["locks"]["scope_locks"] = ["/Game/Benchmarks/C09/Test/World"]
            dag["tasks"] = {"preflight": {"status": "done", "depends_on": []},
                            "world": {"status": "pending", "depends_on": ["preflight"], "write_scope": "/Game/Benchmarks/C09/Test/World", "command": ["world"]}}
            dag_path = os.path.join(td, "dag.json"); Path(dag_path).write_text(json.dumps(dag), encoding="utf-8")
            calls = {"n": 0}
            def runner(cmd, cwd, capture_output, text):
                calls["n"] += 1
                os.makedirs(os.path.join(content, "Benchmarks", "C09", "Test", "World"), exist_ok=True)
                Path(content, "Benchmarks", "C09", "Test", "World", "PCG_C09.uasset").write_bytes(b"mutated")
                class P: returncode = 1; stdout = ""; stderr = "boom"
                return P()
            result = run_dag.run_dag(dag_path, root=td, config_path=cfg_path, command_runner=runner)
            self.assertFalse(result["ok"]); self.assertEqual(calls["n"], 1)
            self.assertEqual(result["statuses"]["world"], "reconciliation_required")


class IntegrityAndWrapperTests(unittest.TestCase):
    def test_hash_snapshot_diff_allows_only_declared_scope(self):
        with tempfile.TemporaryDirectory() as td:
            content = os.path.join(td, "Content"); os.makedirs(os.path.join(content, "T08")); os.makedirs(os.path.join(content, "C09", "World"))
            Path(content, "T08", "map.umap").write_bytes(b"source")
            cfg = os.path.join(td, "Config"); os.makedirs(cfg); Path(cfg, "DefaultEngine.ini").write_text("x", encoding="utf-8")
            up = os.path.join(td, "p.uproject"); Path(up).write_text("{}", encoding="utf-8")
            from tools.c09_orchestration import integrity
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
        from tools.c09_orchestration import gen_wrappers
        with tempfile.TemporaryDirectory() as td:
            p = gen_wrappers.render(repo_root=str(ROOT), root=td, host="127.0.0.1", port=8000, config="C09",
                                    limits={"C09": {"global": 2, "ports": {"8000": 2}}}, agent="A",
                                    scope="/Game/Benchmarks/C09/Test/A", workdir=os.path.join(td, "A"))
            py_compile.compile(p, doraise=True)
            text = Path(p).read_text(encoding="utf-8")
            self.assertIn("port=8000", text)
            self.assertIn(str(ROOT), text)
            self.assertIn("'ports': {8000: 2}", text)
            ns = {"__name__": "generated_wrapper_test"}
            exec(compile(text, p, "exec"), ns)
            self.assertEqual(Path(ns["core"].__file__).resolve(), (ROOT / "tools" / "c09_orchestration" / "ue_lock_core.py").resolve())


class MetricsTests(unittest.TestCase):
    def test_costs_unique_overlaps_writers_and_schema(self):
        per_session = [
            {"agent": "World", "session_id": "s1", "cost": 0.01, "start": 0, "end": 10},
            {"agent": "World", "session_id": "s1", "cost": 0.01, "start": 0, "end": 10},
            {"agent": "Art", "session_id": "s2", "cost": 0.02, "start": 5, "end": 15},
        ]
        logs = [
            {"status": "OK", "utc_start": "2026-12-26T17:00:00.000Z", "utc_end": "2026-12-26T17:00:02.000Z", "wait_ms": 10, "attempts": [{"slow_task_rejected": False}]},
            {"status": "OK", "utc_start": "2026-12-26T17:00:01.000Z", "utc_end": "2026-12-26T17:00:03.000Z", "wait_ms": 20, "attempts": [{"slow_task_rejected": False}, {"slow_task_rejected": True}]},
        ]
        m = core.compute_metrics(per_session, 0.010, 0.050, budget=0.15, journal=[{"event": "phase", "name": "preparation", "duration_s": 12.5}], wrapper_logs=logs)
        self.assertEqual(m["agents_unique_cost_usd"], 0.03)
        self.assertEqual(m["supervisor_delta_usd"], 0.04)
        self.assertEqual(m["marginal_total_usd"], 0.07)
        self.assertFalse(m["budget_threshold_reached"])
        self.assertEqual(len(m["unique_sessions"]), 2)
        self.assertEqual(m["session_overlaps"]["max_overlap_agents"], 2)
        self.assertEqual(m["session_overlaps"]["pairwise"][0]["overlap_s"], 5)
        self.assertEqual(m["writer_concurrency"]["observed_max_concurrent_writers"], 2)
        self.assertEqual(m["writer_concurrency"]["lock_wait_ms_total"], 30)
        self.assertEqual(m["writer_concurrency"]["retry_extra_total"], 1)
        self.assertEqual(m["phase_timings_s"]["preparation"], 12.5)
        reached = core.compute_metrics(per_session, 0.010, 0.300, budget=0.15)
        self.assertTrue(reached["budget_threshold_reached"])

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

    def test_group_aggregation_prefers_highest_cost_and_manifest_state(self):
        from tools.c09_orchestration import run_group
        with tempfile.TemporaryDirectory() as td:
            sessions = Path(td, "sessions"); sessions.mkdir()
            (sessions / "a.result.json").write_text(json.dumps({"agent": "UI", "session_id": "s1", "cost": 0.01, "utc_ended": "t1"}), encoding="utf-8")
            (sessions / "b.result.json").write_text(json.dumps({"agent": "UI", "session_id": "s1", "cost": 0.03, "utc_ended": "t2"}), encoding="utf-8")
            (sessions / "c.result.json").write_text(json.dumps({"agent": "Art", "session_id": "s2", "cost": 0.02}), encoding="utf-8")
            agg = run_group.aggregate_result_files(str(sessions))
            self.assertEqual(agg["s1"]["cost"], 0.03)
            self.assertEqual(sum(r["cost"] for r in agg.values()), 0.05)
            self.assertFalse(run_group.manifest_state(td)["present"])
            Path(td, "result.json").write_text(json.dumps({"status": "PASS"}), encoding="utf-8")
            ms = run_group.manifest_state(td)
            self.assertTrue(ms["present"]); self.assertFalse(ms["schema_ok"]); self.assertIn("assets", ms["missing"])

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


if __name__ == "__main__":
    unittest.main()
