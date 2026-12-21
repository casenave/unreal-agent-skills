"""Offline unit tests for the optional performance skill CSV helper."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = (Path(__file__).resolve().parents[1] / "skills" /
          "performance-profiling" / "scripts" / "summarize_frame_times.py")
SPEC = importlib.util.spec_from_file_location("summarize_frame_times", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class FrameTimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "frames.csv"

    def tearDown(self):
        self.temp.cleanup()

    def write(self, text):
        self.path.write_text(text, encoding="utf-8-sig")

    def test_summary_and_budget(self):
        self.write("frame,dt\n0,100\n1,4\n2,1\n3,2\n4,3\n")
        result = MODULE.summarize(self.path, "dt", "ms", 1, 2)
        self.assertEqual(result["count"], 4)
        self.assertEqual(result["excluded_warmup_rows"], 1)
        self.assertEqual(result["median"], 2.5)
        self.assertAlmostEqual(result["p95"], 3.85)
        self.assertAlmostEqual(result["p99"], 3.97)
        self.assertEqual(result["over_budget_count"], 2)
        self.assertEqual(result["over_budget_fraction"], 0.5)

    def test_units_and_single_sample(self):
        for unit, raw in [("s", "0.016"), ("us", "16000")]:
            with self.subTest(unit=unit):
                self.write(f"duration\n{raw}\n")
                result = MODULE.summarize(self.path, "duration", unit)
                self.assertEqual(result["count"], 1)
                self.assertEqual(result["p99"], 16)

    def test_invalid_input(self):
        for text in ["other\n1\n", "dt\ndt\n", "dt\nNaN\n",
                     "dt\ninf\n", "dt\n-1\n", "dt\n0\n",
                     "dt,frame\n1\n", "dt\n1,2\n", "dt,dt\n1,2\n"]:
            with self.subTest(csv=text):
                self.write(text)
                with self.assertRaises(ValueError):
                    MODULE.summarize(self.path, "dt", "ms")

    def test_empty_after_warmup_and_invalid_parameters(self):
        self.write("dt\n1\n")
        for kwargs in [{"warmup_rows": 1}, {"warmup_rows": -1},
                       {"budget_ms": float("nan")}, {"budget_ms": 0}]:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    MODULE.summarize(self.path, "dt", "ms", **kwargs)


if __name__ == "__main__":
    unittest.main()
