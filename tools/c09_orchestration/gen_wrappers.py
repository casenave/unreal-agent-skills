"""Generate one minimal ue.py wrapper per agent (portable, no hardcoded paths)."""
from __future__ import annotations

import argparse
import json
import os
import sys

TEMPLATE = '''# Generated C09 UE write helper: scope lock + shared writer cap + static guard.
# Static checks are best-effort only; dynamic saves and direct MCP bypass them.
import sys
sys.path.insert(0, r"{package_parent}")
from tools.c09_orchestration import ue_lock_core as core

def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", default=None)
    ap.add_argument("--code", default=None)
    ap.add_argument("--timeout", type=int, default={timeout})
    a = ap.parse_args()
    if not a.script and a.code is None:
        print("usage: python ue.py --script <file.py> (or --code ...)")
        return 2
    return core.run(root=r"{root}", port={port}, config="{config}", agent="{agent}",
                    scope="{scope}", script=a.script, code=a.code, timeout_s=a.timeout,
                    host="{host}", limits={limits_repr}, project_identity=r"{project_identity}")

if __name__ == "__main__":
    sys.exit(main())
'''


def render(*, repo_root: str, root: str, host: str, port: int, config: str, limits: dict,
           agent: str, scope: str, workdir: str | None = None, timeout: int = 180,
           project_identity: str = "default") -> str:
    wd = workdir or os.path.join(root, "workdirs", agent)
    os.makedirs(wd, exist_ok=True)
    path = os.path.join(wd, "ue.py")
    normalized = {name: {"global": int(cap.get("global", 1)),
                         "ports": {int(k): int(v) for k, v in (cap.get("ports") or {}).items()}}
                  for name, cap in limits.items()}
    text = TEMPLATE.format(package_parent=os.path.abspath(repo_root), root=os.path.abspath(root),
                           host=host, port=int(port), config=config, agent=agent,
                           scope=scope, timeout=timeout, limits_repr=repr(normalized),
                           project_identity=project_identity.replace("\\", "\\\\"))
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate per-agent portable C09 wrappers")
    parser.add_argument("--config", required=True); parser.add_argument("--manifest", required=True); parser.add_argument("--repo-root", required=True)
    args = parser.parse_args(argv)
    from . import core
    cfg = core.load_config(args.config); manifest = json.load(open(args.manifest, encoding="utf-8"))
    out = {}
    for agent, contract in manifest["contracts"].items():
        limits = {str(cfg["ue"].get("config", "C09")): {
            "global": cfg["ue"]["writer_caps"]["global"],
            "ports": {int(k): int(v) for k, v in cfg["ue"]["writer_caps"]["ports"].items()}}}
        out[agent] = render(repo_root=args.repo_root, root=cfg["root"], host=cfg["ue"].get("host", "127.0.0.1"),
                            port=int(cfg["ue"].get("port", 8000)), config=str(cfg["ue"].get("config", "C09")),
                            limits=limits, agent=agent, scope=contract["write_scope"],
                            project_identity=str(cfg.get("project_content") or cfg["ue"].get("project_file") or "default"))
    print(json.dumps(out, indent=2)); return 0


if __name__ == "__main__":
    sys.exit(main())
