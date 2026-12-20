"""Offline catalog checks; no engine, network, or third-party packages."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
errors = []
skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
names = {p.parent.name for p in skills}
# Uniform context budget for core instructions; detailed references are on demand.
for p in skills:
    s = p.read_text(encoding="utf-8-sig")
    n = p.parent.name
    size = len(s)
    limit = 5000
    print(f"{n}: {size} characters (limit {limit})")
    if size > limit:
        errors.append(f"{n}: context budget exceeded")
    if not re.match(r"^---\nname: " + re.escape(n) + r"\ndescription: .+\n---\n", s):
        errors.append(f"{n}: invalid frontmatter")
for p in (ROOT / "skills").rglob("*.md"):
    s = p.read_text(encoding="utf-8-sig")
    for target in re.findall(r"\]\((references/[^)]+|[^():/\s]+\.md(?:#[^)]*)?)\)", s):
        path = (p.parent / target.split("#", 1)[0]).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            errors.append(f"{p.relative_to(ROOT)}: missing reference {target}")
ids = set()
for p in sorted((ROOT / "evals/tasks").glob("*.md")):
    s = p.read_text(encoding="utf-8-sig")
    m = re.match(r"^---\nid: ([^\n]+)\nskill: ([^\n]+)\nstatus: ([^\n]+)\n---", s)
    if not m:
        errors.append(f"{p.name}: invalid eval metadata")
        continue
    ident, skill, status = m.groups()
    if ident in ids or skill not in names or "## Required acceptance criteria" not in s:
        errors.append(f"{p.name}: invalid eval ID, skill or criteria")
    ids.add(ident)
if not {"ASSET-01", "ASSET-02"}.issubset(ids):
    errors.append("Required asset-first evaluations missing")
if len(skills) < 20 or len(ids) < 14:
    errors.append("Catalog or evaluation tasks missing")
if errors:
    print("\n".join(errors), file=sys.stderr)
    sys.exit(1)
print(f"OK: {len(skills)} skills, {len(ids)} evaluation tasks")
