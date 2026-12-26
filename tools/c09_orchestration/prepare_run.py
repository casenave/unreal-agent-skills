"""Portable run preparation kit (no Unreal, no dispatch, no secrets).

From a config, frozen manifest and prompt templates, generate a complete scratch
run layout: unique run id, absolute config/manifest/DAG, rendered prompts without
placeholders, per-agent workdirs, specs, wrappers, journal and baseline
instructions. The DAG is intentionally a minimal phased sequence with parallel
groups, not a general adaptive scheduler.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Any

from . import core, gen_wrappers

PLACEHOLDER_RE = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")
RUN_ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
ROLE_TEMPLATES = {
    "World": "world.md", "Art": "art.md", "Gameplay": "gameplay.md",
    "UIAudio": "uiaudio.md", "Integration": "integrator.md", "Integrator": "integrator.md",
}


def new_run_id() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]


def render_template(text: str, values: dict[str, str], name: str) -> str:
    def repl(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            raise core.ConfigError(f"unresolved template placeholder {key} in {name}")
        return values[key]
    rendered = PLACEHOLDER_RE.sub(repl, text)
    if "{{" in rendered or "}}" in rendered:
        raise core.ConfigError(f"unresolved template marker in {name}")
    return rendered


def contract_assets(contract: dict[str, Any]) -> list[str]:
    assets: list[str] = []
    if isinstance(contract.get("primary_asset"), str):
        assets.append(contract["primary_asset"])
    if isinstance(contract.get("primary_assets"), list):
        assets.extend([a for a in contract["primary_assets"] if isinstance(a, str)])
    return assets


def _validate_limits(cfg: dict[str, Any], manifest: dict[str, Any], producer_count: int) -> dict[str, int]:
    raw_limits = cfg.get("limits") or {}
    max_agents = int(raw_limits.get("max_parallel_agents", core.MAX_AGENTS_HARD))
    max_writers = int(raw_limits.get("max_parallel_writers", core.MAX_WRITERS_HARD))
    if not (1 <= max_agents <= core.MAX_AGENTS_HARD):
        raise core.ConfigError("max_parallel_agents must be 1..4")
    if not (1 <= max_writers <= core.MAX_WRITERS_HARD):
        raise core.ConfigError("max_parallel_writers must be 1..2")
    ue = cfg.get("ue") or {}
    caps = ue.get("writer_caps") or {"global": max_writers, "ports": {str(ue.get("port", 8000)): max_writers}}
    if int(caps.get("global", 1)) < 1 or int(caps.get("global", 1)) > max_writers:
        raise core.ConfigError("writer_caps.global inconsistent with max_parallel_writers")
    for port, cap in (caps.get("ports") or {}).items():
        if int(cap) < 1 or int(cap) > max_writers:
            raise core.ConfigError(f"writer_caps.ports[{port}] inconsistent with max_parallel_writers")
    if producer_count > max_agents:
        raise core.ConfigError(f"manifest producers ({producer_count}) exceed max_parallel_agents ({max_agents})")
    if int(manifest.get("writer_policy", {}).get("global_max_writers", max_writers)) > max_writers:
        raise core.ConfigError("manifest writer_policy exceeds max_parallel_writers")
    return {"max_parallel_agents": max_agents, "max_parallel_writers": max_writers,
            "max_retries_failed_no_mutation": int(raw_limits.get("max_retries_failed_no_mutation", 1))}


def prepare_run(config_path: str, manifest_path: str, templates_dir: str, *,
                out_root: str | None = None, run_id: str | None = None,
                env: dict[str, str] | None = None, dry_run: bool = False) -> dict[str, Any]:
    config_path = os.path.abspath(config_path)
    manifest_path = os.path.abspath(manifest_path)
    templates_dir = os.path.abspath(templates_dir)
    env_map = dict(os.environ if env is None else env)
    if run_id is None:
        candidate = env_map.get("RUN_ID")
        run_id = candidate if candidate and RUN_ID_RE.fullmatch(candidate) else new_run_id()
    if not RUN_ID_RE.fullmatch(run_id):
        raise core.ConfigError("run_id contains invalid characters")
    env_map["RUN_ID"] = run_id
    cfg = core.load_config(config_path, env_map)
    raw_manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    manifest = core.expand_vars(raw_manifest, env_map)
    if not isinstance(manifest, dict):
        raise core.ConfigError("manifest must be a JSON object")
    root = os.path.abspath(out_root or cfg.get("root") or os.path.join(os.getcwd(), "run_" + run_id))
    cfg["root"] = root
    cfg["run_id"] = run_id
    root_parent = os.path.dirname(root)
    if root_parent and not os.path.isdir(root_parent):
        os.makedirs(root_parent, exist_ok=True)
    if os.path.exists(root) and os.listdir(root) and not dry_run:
        # Only allow generation into an existing directory when it is empty/new.
        # Tests use fresh temp directories; avoid overwriting prior evidence.
        existing_run = Path(root, "run.json")
        if existing_run.exists():
            raise core.ConfigError(f"run root already prepared: {root}")
    os.makedirs(root, exist_ok=True)
    manifest["run_id"] = run_id
    cfg.setdefault("project_content", cfg.get("project_content") or (cfg.get("ue") or {}).get("project_content"))
    if cfg.get("project_content"):
        cfg["project_content"] = os.path.abspath(cfg["project_content"])
    contracts = manifest.get("contracts")
    if not isinstance(contracts, dict) or not contracts:
        raise core.ConfigError("manifest contracts required")
    contracts = {str(k): v for k, v in contracts.items() if isinstance(v, dict)}
    integrator_name = "Integration" if "Integration" in contracts else None
    producers = [name for name in contracts if name != integrator_name]
    limits = _validate_limits(cfg, manifest, len(producers))
    ue = cfg.get("ue") or {}
    port = int(ue.get("port", 8000))
    host = str(ue.get("host", "127.0.0.1"))
    config_name = str(ue.get("config", "C09"))
    caps = ue.get("writer_caps") or {"global": limits["max_parallel_writers"],
                                     "ports": {str(port): limits["max_parallel_writers"]}}
    wrapper_limits = {config_name: {"global": int(caps.get("global", limits["max_parallel_writers"])),
                                    "ports": {int(k): int(v) for k, v in (caps.get("ports") or {str(port): 1}).items()}}}
    project_identity = str(cfg.get("project_content") or ue.get("project_file") or "default")

    for sub in ("workdirs", "scripts", "results", "sessions", "logs", "locks", "baseline", "prompts"):
        os.makedirs(os.path.join(root, sub), exist_ok=True)
    resolved_config_path = os.path.join(root, "config.resolved.json")
    core.atomic_write_json(resolved_config_path, cfg)
    manifest_path_out = os.path.join(root, "manifest.json")
    core.atomic_write_json(manifest_path_out, manifest)

    templates: dict[str, str] = {}
    common_path = os.path.join(templates_dir, "common.md")
    common_text = Path(common_path).read_text(encoding="utf-8") if os.path.isfile(common_path) else ""
    prompts: dict[str, str] = {}
    files: list[str] = []
    for agent, contract in contracts.items():
        if not isinstance(contract.get("write_scope"), str):
            raise core.ConfigError(f"contract {agent} missing write_scope")
        workdir = os.path.join(root, "workdirs", agent)
        os.makedirs(workdir, exist_ok=True)
        tpl_name = ROLE_TEMPLATES.get(agent, agent.casefold() + ".md")
        tpl_path = os.path.join(templates_dir, tpl_name)
        if not os.path.isfile(tpl_path):
            raise core.ConfigError(f"missing prompt template: {tpl_name}")
        role_text = Path(tpl_path).read_text(encoding="utf-8")
        raw_prompt = (common_text + "\n\n" + role_text) if (common_text and agent != integrator_name) else role_text
        values = {
            "SCOPE": contract["write_scope"], "WORKDIR": workdir, "ROOT": root,
            "RUN_ID": run_id, "MANIFEST": manifest_path_out, "CONFIG": resolved_config_path,
            "PROJECT_CONTENT": str(cfg.get("project_content") or ""), "AGENT": agent,
            "REPO_ROOT": str(Path(__file__).resolve().parents[2]),
        }
        rendered = render_template(raw_prompt, values, tpl_name)
        prompts[agent] = rendered
        prompt_path = os.path.join(root, "prompts", agent + ".md")
        Path(prompt_path).write_text(rendered, encoding="utf-8", newline="\n")
        files.append(prompt_path)
        wrapper_path = gen_wrappers.render(
            repo_root=str(Path(__file__).resolve().parents[2]), root=root, host=host, port=port,
            config=config_name, limits=wrapper_limits, agent=agent, scope=contract["write_scope"],
            workdir=workdir, timeout=int(ue.get("timeout_s", 180)), project_identity=project_identity)
        files.append(wrapper_path)

    def make_spec(agent: str) -> dict[str, Any]:
        contract = contracts[agent]
        workdir = os.path.join(root, "workdirs", agent)
        scopes = [contract["write_scope"]]
        return {"agent": agent, "title": f"{run_id} {agent}", "workdir": workdir,
                "prompt": prompts[agent], "model": cfg.get("model"), "scope": contract["write_scope"],
                "write_scopes": scopes, "max_wall_s": int(cfg.get("max_wall_s", 420))}

    producer_specs = [make_spec(a) for a in producers]
    specs_path = os.path.join(root, "scripts", "spec_group_agents.json")
    core.atomic_write_json(specs_path, producer_specs)
    files.append(specs_path)
    integrator_specs_path = None
    if integrator_name:
        integrator_specs_path = os.path.join(root, "scripts", "spec_integrator.json")
        core.atomic_write_json(integrator_specs_path, [make_spec(integrator_name)])
        files.append(integrator_specs_path)

    all_scopes = [contracts[a]["write_scope"] for a in contracts]
    tasks: dict[str, Any] = {
        "preflight": {"status": "done", "depends_on": [], "read_only": True,
                      "note": "Baseline and supervisor cost checkpoint must be captured before launch; see baseline/README.md."},
        "four_agents": {
            "status": "pending", "depends_on": ["preflight"],
            "write_scopes": [contracts[a]["write_scope"] for a in producers],
            "agents": {a: {"write_scope": contracts[a]["write_scope"],
                           "workdir": os.path.join(root, "workdirs", a)} for a in producers},
            "specs_path": "{root}/scripts/spec_group_agents.json",
            "command": ["{python}", "-m", "tools.c09_orchestration.run_group",
                        "--config", "{config}", "--specs", "{root}/scripts/spec_group_agents.json",
                        "--max-workers", str(min(len(producers), limits["max_parallel_agents"]))],
            "note": "Parallel group in one phase; wrapper enforces locks/shared writer cap; deterministic dispatch/journal.",
        },
    }
    expected_manifests: dict[str, Any] = {}
    for agent in producers:
        manifest_task = {"expected_run_id": run_id, "expected_task": agent,
                         "expected_assets": contract_assets(contracts[agent]),
                         "expected_scopes": [contracts[agent]["write_scope"]],
                         "external_validation_path": "{root}/results/validation.json",
                         "require_external_validation": True}
        expected_manifests["{root}/workdirs/" + agent + "/result.json"] = manifest_task
    tasks["manifest_barrier"] = {
        "status": "pending", "depends_on": ["four_agents"], "read_only": True,
        "manifest_required_keys": list(core.REQUIRED_MANIFEST_KEYS),
        "require_external_validation": True,
        "allow_partial_waiver": bool(cfg.get("allow_partial_waiver", False)),
        "expected_manifests": expected_manifests,
        "result_paths": ["{root}/workdirs/" + a + "/result.json" for a in producers],
        "note": "Refuses non-terminal/stale/identity/asset/scope mismatches and requires external native readback.",
    }
    if integrator_name:
        tasks["integrator"] = {
            "status": "pending", "depends_on": ["manifest_barrier"],
            "write_scopes": [contracts[integrator_name]["write_scope"]],
            "agents": {integrator_name: {"write_scope": contracts[integrator_name]["write_scope"],
                                         "workdir": os.path.join(root, "workdirs", integrator_name)}},
            "specs_path": "{root}/scripts/spec_integrator.json",
            "command": ["{python}", "-m", "tools.c09_orchestration.run_group",
                        "--config", "{config}", "--specs", "{root}/scripts/spec_integrator.json",
                        "--max-workers", "1"],
            "result_paths": ["{root}/workdirs/" + integrator_name + "/result.json"],
        }
    tasks["validation"] = {
        "status": "pending", "depends_on": ["integrator" if integrator_name else "manifest_barrier"],
        "read_only": True, "result_paths": ["{root}/results/validation.json"],
        "note": "Independent external native readback (exists/hash/load/compile/runtime); offline kit never verifies Unreal.",
    }
    dag = {
        "dag_version": "C09-1.1-phased",
        "run_id": run_id, "root": root, "config_resolved": resolved_config_path,
        "state": "results/dag_state.json", "journal": "results/journal.jsonl",
        "limits": {"max_parallel_agents": limits["max_parallel_agents"],
                   "max_parallel_writers": limits["max_parallel_writers"],
                   "port": port, "budget_marginal_usd": float(cfg.get("budget_usd", 0.15)),
                   "max_retries_failed_no_mutation": limits["max_retries_failed_no_mutation"]},
        "locks": {"shared_root": os.path.join(root, "locks"), "scope_locks": all_scopes,
                  "writer_slots": [f"port_{port}_slot_0", f"port_{port}_slot_1"],
                  "global_slots": ["global_slot_0", "global_slot_1"]},
        "tasks": tasks,
    }
    validation = core.validate_dag(dag)
    if not validation["ok"]:
        raise core.ConfigError("generated DAG invalid: " + "; ".join(validation["errors"]))
    dag_path = os.path.join(root, "dag.json")
    core.atomic_write_json(dag_path, dag)
    files.append(dag_path)

    baseline_readme = (
        "# Baseline before dispatch\n\n"
        "1. Before preparation/dispatch, record the supervisor session `id` and `cost` from the\n"
        "   existing OpenCode supervisor session into `baseline/supervisor_session_initial.json`.\n"
        f"2. Capture read-only project hashes from the repo root: `python -m tools.c09_orchestration.integrity snapshot "
        f"--content \"{cfg.get('project_content', '')}\" --config \"...\" --uproject \"{ue.get('project_file', '')}\" "
        f"--out \"{root}/baseline/preexisting_hashes.json\"`.\n"
        "3. Keep private evidence, session ids and secrets outside the repository; config stores only env var names.\n"
        "4. Launch with `python -m tools.c09_orchestration.run_dag --dag dag.json --config config.resolved.json`.\n"
        "   The generated DAG is a minimal phased sequence with parallel groups, not an adaptive scheduler.\n"
        "5. Journal files: `results/journal.jsonl` (DAG), `results/group_journal.jsonl` (session group, immediate), `logs/`.\n"
        "6. Budget precheck is indicative, not a hard cap. Barriers require external native readback reports.\n"
    )
    Path(root, "baseline", "README.md").write_text(baseline_readme, encoding="utf-8", newline="\n")
    files.append(os.path.join(root, "baseline", "README.md"))
    journal_readme = (
        "# Journal and baseline instructions\n\n"
        "- Persist events immediately: DAG journal, group journal, per-session result rows.\n"
        "- Deduplicate costs by session id, keep max cumulative cost on continuation; flag missing costs.\n"
        "- Baseline includes supervisor cost captured before preparation.\n"
        "- Do not put secrets, session ids or private paths in public docs.\n"
    )
    Path(root, "baseline", "journal_instructions.md").write_text(journal_readme, encoding="utf-8", newline="\n")
    files.append(os.path.join(root, "baseline", "journal_instructions.md"))

    # Secret-leak guard: never copy configured password env values into generated files.
    pw_env = str((cfg.get("opencode") or {}).get("password_env") or "")
    secret = env_map.get(pw_env) if pw_env else None
    if secret and len(secret) >= 4:
        for path in files + [resolved_config_path, manifest_path_out]:
            try:
                if secret in Path(path).read_text(encoding="utf-8"):
                    raise core.ConfigError(f"secret leaked into generated file: {os.path.basename(path)}")
            except UnicodeDecodeError:
                continue

    result = {
        "ok": True, "run_id": run_id, "root": root, "dry_run": bool(dry_run),
        "config": resolved_config_path, "manifest": manifest_path_out, "dag": dag_path,
        "prompts": {a: os.path.join(root, "prompts", a + ".md") for a in contracts},
        "specs": specs_path, "integrator_specs": integrator_specs_path,
        "workdirs": {a: os.path.join(root, "workdirs", a) for a in contracts},
        "limits": limits, "scopes": all_scopes,
        "files": sorted(files + [resolved_config_path, manifest_path_out]),
    }
    core.atomic_write_json(os.path.join(root, "run.json"), result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare a portable C09 run layout (dry-run capable)")
    parser.add_argument("--config", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--templates", required=True)
    parser.add_argument("--out")
    parser.add_argument("--run-id")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = prepare_run(args.config, args.manifest, args.templates,
                             out_root=args.out, run_id=args.run_id, dry_run=args.dry_run)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:400]}"}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
