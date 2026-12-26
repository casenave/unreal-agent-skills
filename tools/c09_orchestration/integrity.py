"""Portable project hash baseline/diff (no Unreal, read-only)."""
from __future__ import annotations

import argparse
import json
import sys

from . import core


def snapshot(project_content: str, config_dir: str | None = None, uproject: str | None = None) -> dict:
    out = {"content": core.snapshot_tree(project_content), "config": core.snapshot_tree(config_dir) if config_dir else {}}
    if uproject:
        import os
        out["uproject_sha256"] = core.hash_file(uproject) if os.path.isfile(uproject) else None
    return out


def verify(baseline: dict, current: dict, allowed_scope_prefixes: list[str]) -> dict:
    content = core.diff_hash_snapshots(baseline.get("content", {}), current.get("content", {}), allowed_scope_prefixes)
    config = core.diff_hash_snapshots(baseline.get("config", {}), current.get("config", {}))
    uproject_ok = baseline.get("uproject_sha256") == current.get("uproject_sha256")
    return {"ok": bool(content["ok"] and config["ok"] and uproject_ok), "content": content, "config": config, "uproject_unchanged": uproject_ok}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="C09 project integrity snapshot/diff")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_snap = sub.add_parser("snapshot"); p_snap.add_argument("--content", required=True); p_snap.add_argument("--config"); p_snap.add_argument("--uproject"); p_snap.add_argument("--out", required=True)
    p_ver = sub.add_parser("verify"); p_ver.add_argument("--baseline", required=True); p_ver.add_argument("--current", required=True); p_ver.add_argument("--allow-prefix", action="append", default=[])
    args = parser.parse_args(argv)
    if args.cmd == "snapshot":
        core.atomic_write_json(args.out, snapshot(args.content, args.config, args.uproject))
        print(json.dumps({"ok": True, "out": args.out})); return 0
    base = json.load(open(args.baseline, encoding="utf-8")); cur = json.load(open(args.current, encoding="utf-8"))
    result = verify(base, cur, args.allow_prefix)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    if __package__ in (None, ""):
        sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))))
        from tools.c09_orchestration import core as _core  # noqa: F401
    sys.exit(main())
