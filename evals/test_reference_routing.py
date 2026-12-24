"""Regression tests for structural MUST-read reference routing."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/validate_catalog.py"
spec = importlib.util.spec_from_file_location("validate_catalog", SCRIPT)
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.skill = self.root / "skills/example"
        (self.skill / "references").mkdir(parents=True)
        (self.skill / "references/action.md").write_text("Execution contract\n", encoding="utf-8")

    def check(self, body, exemptions=None):
        (self.skill / "SKILL.md").write_text(body, encoding="utf-8")
        return validator.validate_reference_routing(self.root, exemptions or {})[0]

    def test_explicit_gate(self):
        row = "| Before creating a graph, MUST read | [`references/action.md`](references/action.md) |\n"
        self.assertEqual(self.check(row), [])

    def test_missing_and_optional_gate(self):
        for body in ("See [reference](references/action.md) for details.", "Read [action](references/action.md) when needed."):
            self.assertTrue(any("orphaned" in e for e in self.check(body)))

    def test_bad_path_fails(self):
        bad = "| Before creating a graph, MUST read | [`references/missing.md`](references/missing.md) |"
        errors = self.check(bad)
        self.assertTrue(any("absent from catalog" in e for e in errors))
        self.assertTrue(any("orphaned" in e for e in errors))

    def test_exemption_is_explicit_and_checked(self):
        path = "skills/example/references/action.md"
        self.assertEqual(self.check("", {path: "Historical record only, without an operative contract."}), [])
        self.assertTrue(any("stale exemption" in e for e in self.check("", {"skills/example/references/absent.md": "Historical record only, no instructions."})))
        self.assertTrue(any("exempt reference also" in e for e in self.check(
            "| Before creating a graph, MUST read | [`references/action.md`](references/action.md) |",
            {path: "Historical record only, without an operative contract."})))

    def test_duplicate_route_fails(self):
        row = "| Before creating a graph, MUST read | [`references/action.md`](references/action.md) |\n"
        self.assertTrue(any("duplicate" in e for e in self.check(row * 2)))


if __name__ == "__main__":
    unittest.main()
