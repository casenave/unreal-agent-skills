"""Offline behavior checks, not Unreal integration tests."""
import asyncio
import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / "skills/pcg-validation-optimization/scripts/validation_toolkit.py"
SPEC = importlib.util.spec_from_file_location("validation_toolkit", PATH)
T = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(T)


class SpatialTests(unittest.TestCase):
    def test_collision_matches_and_ghost(self):
        geom = lambda xy: ("terrain", 0)
        self.assertEqual(T.audit_mesh_collision([(0, 0)], geom, geom)["status"], "PASS")
        for actual in [None, ("ghost", 0), ("terrain", 100)]:
            self.assertEqual(T.audit_mesh_collision([(0, 0)], geom, lambda _: actual)["failure_count"], 1)

    def test_empty_and_invalid_numbers(self):
        for probes, tolerance in [([], 1), ([(0, 0)], -1), ([(float("nan"), 0)], 1)]:
            with self.assertRaises(ValueError):
                T.audit_mesh_collision(probes, lambda _: None, lambda _: None, tolerance)

    def test_seam(self):
        probes = [(0, 0, "x"), (10, 10, "y")]
        self.assertEqual(T.audit_terrain_seams(probes, lambda _: ("t", 0))["traces"], 6)
        self.assertEqual(T.audit_terrain_seams(probes, lambda q: None if q[0] == 0 else ("t", 0))["status"], "FAIL")
        self.assertEqual(T.audit_terrain_seams(probes, lambda q: ("t", 100*q[0]))["status"], "FAIL")

    def test_instance_support(self):
        reports = T.audit_instance_support([("a", (0, 0, 0)), ("b", (10, 0, 50))],
                                           lambda _: ("ground", 0))
        self.assertEqual(reports["failure_count"], 1)

    def test_overlap_touching_and_clearance(self):
        a = ("a", (0, 0, 0), (1, 1, 1))
        b = ("b", (1, 0, 0), (2, 1, 1))
        c = ("c", (.5, .5, .5), (1.5, 1.5, 1.5))
        self.assertEqual(T.audit_instance_overlaps([a, b])["failure_count"], 0)
        self.assertEqual(T.audit_instance_overlaps([a, b], clearance_cm=.1)["failure_count"], 1)
        self.assertEqual(T.audit_instance_overlaps([a, b], [c])["failure_count"], 2)
        self.assertEqual(T.audit_instance_overlaps([a, b, c])["failure_count"], 2)
        with self.assertRaises(ValueError):
            T.audit_instance_overlaps([a, a])

    def test_overlap_budget(self):
        boxes = [(i, (0, 0, 0), (1, 1, 1)) for i in range(5)]
        with self.assertRaises(ValueError):
            T.audit_instance_overlaps(boxes, comparison_budget=1)


class AsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_seed_restore_on_pass_and_exception(self):
        state = {"seed": 9}
        async def apply(seed):
            state["seed"] = seed
        async def generate():
            if state["seed"] == 2:
                raise RuntimeError("generation failure")
        async def report(*args):
            return [{"status": "PASS"}]
        async def restore(original):
            state.update(original)
            await generate()
        opts = dict(snapshot=lambda: dict(state), apply_seed=apply,
                    generate=generate, check=report, restore=restore, check_restored=report)
        result = await T.validate_pcg_seeds([0, 1], **opts)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(state["seed"], 9)
        with self.assertRaises(RuntimeError):
            await T.validate_pcg_seeds([1, 2], **opts)
        self.assertEqual(state["seed"], 9)

    async def test_seed_nonpass(self):
        async def ignore(*args):
            pass
        async def fail(*args):
            return [{"status": "NOT TESTED"}]
        result = await T.validate_pcg_seeds([1], snapshot=lambda: None,
                 apply_seed=ignore, generate=ignore, check=fail, restore=ignore,
                 check_restored=fail)
        self.assertEqual(result["status"], "FAIL")

    async def test_traversal_arrival_stall_and_fall(self):
        for mode, reason in [("walk", "arrived"), ("stall", "stalled"), ("fall", "not grounded")]:
            p, now = [0, 0, 90], [0]
            def move(dx, dy):
                if mode == "walk":
                    p[0] += dx * 10
                    p[1] += dy * 10
            async def tick():
                now[0] += .1
            r = await T.test_pie_traversal(position=lambda: p,
                 grounded=lambda: mode != "fall", move=move, destination=(100, 0),
                 arrival_cm=1, clock=lambda: now[0], tick=tick)
            self.assertEqual(r["reason"], reason)
            self.assertEqual(r["status"], "PASS" if mode == "walk" else "FAIL")


class SaveTests(unittest.TestCase):
    def test_targeted_save_and_refusals(self):
        dirty = {"map", "graph"}
        saved = []
        def save(p):
            saved.append(p)
            dirty.remove(p)
            return True
        options = dict(reports=[{"status": "PASS"}], expected_world="map",
                       current_world=lambda: "map", pie_active=lambda: False,
                       dirty_packages=lambda: dirty, allowed_packages=["map", "graph"],
                       save_package=save, confirm=True)
        for override in [dict(confirm=False), dict(pie_active=lambda: True),
                         dict(current_world=lambda: "other"),
                         dict(allowed_packages=["map"]), dict(reports=[{"status": "FAIL"}])]:
            with self.assertRaises(RuntimeError):
                T.save_validated_assets(**(options | override))
            self.assertEqual(saved, [])
        self.assertEqual(T.save_validated_assets(**options)["saved"], ["graph", "map"])
        self.assertEqual(dirty, set())

    def test_save_failed(self):
        with self.assertRaises(RuntimeError):
            T.save_validated_assets(reports=[{"status": "PASS"}], expected_world="map",
                current_world=lambda: "map", pie_active=lambda: False,
                dirty_packages=lambda: ["map"], allowed_packages=["map"],
                save_package=lambda _: False, confirm=True)


if __name__ == "__main__":
    unittest.main()
