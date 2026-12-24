"""Offline skill/reference routing checks; no engine/network/third-party dependencies."""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
ROUTE = re.compile(
    r"^\|\s*Before\s+(.+?),\s+MUST read\s+\|\s*"
    r"\[\x60references/([^\x60]+)\x60\]\(references/([^)]+)\)\s*\|\s*$",
    re.MULTILINE,
)
LINK = re.compile(r"\]\(([^)]+\.md(?:#[^)]*)?)\)")


def validate_reference_routing(root: Path, exemptions: dict[str, str]) -> tuple[list[str], int]:
    """Only explicit MUST-read table rows count; never infer obligations from vague prose."""
    errors: list[str] = []
    skills = sorted((root / "skills").glob("*/SKILL.md"))
    found: set[str] = set()
    routed = 0
    for skill in skills:
        name = skill.parent.name
        body = skill.read_text(encoding="utf-8-sig")
        paths = {
            p.relative_to(root).as_posix()
            for p in (skill.parent / "references").glob("*.md")
        }
        local: set[str] = set()
        for match in ROUTE.finditer(body):
            condition, label_path, target_path = match.groups()
            rel = PurePosixPath("references") / label_path
            key = (skill.parent / rel.as_posix()).relative_to(root).as_posix()
            if label_path != target_path or not condition.strip() or condition.strip().lower() in {"needed", "necessary", "relevant"}:
                errors.append(f"{name}: ambiguous/incorrect mandatory reference route: {match.group(0)}")
            if "/" in label_path or "\\" in label_path or label_path in (".", "..") or not label_path.endswith(".md"):
                errors.append(f"{name}: invalid reference filename: {label_path}")
            if key not in paths:
                errors.append(f"{name}: mandatory reference absent from catalog: {key}")
            if key in local:
                errors.append(f"{name}: duplicate mandatory route: {key}")
            local.add(key)
            routed += 1
        found.update(paths)
        for path in sorted(paths - local - exemptions.keys()):
            errors.append(f"{name}: operational reference orphaned (no MUST-read condition): {path}")
        for path in sorted(paths & local & exemptions.keys()):
            errors.append(f"{name}: exempt reference also marked operational: {path}")
    for path, reason in exemptions.items():
        if path not in found:
            errors.append(f"stale exemption for absent reference: {path}")
        if not isinstance(reason, str) or len(reason.strip()) < 20:
            errors.append(f"exemption requires explicit rationale: {path}")
        if not re.fullmatch(r"skills/[^/]+/references/[^/]+\.md", path):
            errors.append(f"invalid exemption path: {path}")
    return errors, routed


def validate_catalog(root: Path) -> tuple[list[str], int, int]:
    errors: list[str] = []
    skills = sorted((root / "skills").glob("*/SKILL.md"))
    names = {p.parent.name for p in skills}
    for path in skills:
        body = path.read_text(encoding="utf-8-sig")
        name = path.parent.name
        size = len(body)
        print(f"{name}: {size} characters (limit 5000)")
        if size > 5000:
            errors.append(f"{name}: context budget exceeded")
        if not re.match(r"^---\nname: " + re.escape(name) + r"\ndescription: .+\n---\n", body):
            errors.append(f"{name}: invalid frontmatter")
    for path in (root / "skills").rglob("*.md"):
        body = path.read_text(encoding="utf-8-sig")
        for target in LINK.findall(body):
            if target.startswith(("http://", "https://", "mailto:", "file://")):
                continue
            resolved = (path.parent / target.split("#", 1)[0]).resolve()
            if not resolved.is_relative_to(root.resolve()) or not resolved.is_file():
                errors.append(f"{path.relative_to(root)}: missing reference {target}")
    exemption_file = root / "scripts/reference_exemptions.json"
    try:
        payload = json.loads(exemption_file.read_text(encoding="utf-8"))
        if payload.get("version") != 1 or not isinstance(payload.get("exemptions"), dict):
            raise ValueError("invalid exemption schema")
        exemptions = payload["exemptions"]
    except (OSError, ValueError, TypeError) as exc:
        errors.append(f"invalid reference exemptions: {exc}")
        exemptions = {}
    routing_errors, count = validate_reference_routing(root, exemptions)
    errors.extend(routing_errors)

    ids: set[str] = set()
    for path in sorted((root / "evals/tasks").glob("*.md")):
        body = path.read_text(encoding="utf-8-sig")
        match = re.match(r"^---\nid: ([^\n]+)\nskill: ([^\n]+)\nstatus: ([^\n]+)\n---", body)
        if not match:
            errors.append(f"{path.name}: invalid eval metadata")
            continue
        ident, skill, _status = match.groups()
        if ident in ids or skill not in names or "## Required acceptance criteria" not in body:
            errors.append(f"{path.name}: invalid eval ID, skill or criteria")
        ids.add(ident)
    if not {"ASSET-01", "ASSET-02"}.issubset(ids):
        errors.append("Required asset-first evaluations missing")
    if len(skills) < 20 or len(ids) < 14:
        errors.append("Catalog or evaluation tasks missing")
    return errors, len(skills), count


def main() -> int:
    errors, skills, routed = validate_catalog(ROOT)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"OK: {skills} skills, {routed} conditional reference routes and evaluated task catalog")
    return 0


if __name__ == "__main__":
    sys.exit(main())
