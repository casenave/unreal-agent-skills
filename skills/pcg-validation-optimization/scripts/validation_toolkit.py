"""Bounded, opt-in validation helpers for editor Python / native MCP.

No import of Unreal at module load, no actor creation, no implicit generation,
PIE lifecycle or saves. Adapter functions receive the live unreal module.
Distances are centimeters; coordinates and AABBs must share world space.
"""
import asyncio
import math
import time

MAX_ITEMS = 100_000


def _items(values, limit=MAX_ITEMS):
    result = []
    for value in values:
        if len(result) >= limit:
            raise ValueError("sample budget exceeded; split the batch")
        result.append(value)
    if not result:
        raise ValueError("empty sample set cannot pass")
    return result


def _number(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("nonfinite measurement")
    return value


def _nonnegative(value):
    value = _number(value)
    if value < 0:
        raise ValueError("negative tolerance")
    return value


def _report(name, total, failures, **extra):
    return dict(check=name, status="FAIL" if failures else "PASS",
                tested=total, failure_count=len(failures),
                examples=failures[:10], **extra)


def _point(point, dimensions=3):
    coordinates = tuple(_number(x) for x in point)
    if len(coordinates) != dimensions:
        raise ValueError("incorrect coordinate length")
    return coordinates


def audit_mesh_collision(probes, geometry_hit, physics_hit, tolerance_cm=1):
    """Compare independent vertical geometry and first blocking physics hits.

    Callbacks accept (x,y) and return (surface_id, world_z) or None.
    Do not mask unexpected physical hits. Missing expected geometry is failure:
    choose probes in the actual expected surface domain.
    """
    tolerance = _nonnegative(tolerance_cm)
    failures = []
    probes = _items(probes)
    for probe in probes:
        xy = _point(probe, 2)
        expected, actual = geometry_hit(xy), physics_hit(xy)
        if expected is None or actual is None:
            failures.append((xy, expected, actual, "missing hit"))
        elif expected[0] != actual[0] or abs(_number(expected[1]) -
                                             _number(actual[1])) > tolerance:
            failures.append((xy, expected, actual, "identity/elevation mismatch"))
    return _report("mesh_collision", len(probes), failures,
                   tolerance_cm=tolerance)


def audit_terrain_seams(probes, physics_hit, max_step_cm=40, offset_cm=5):
    """Probe either side of, and exactly on, each expected seam.

    Probes: (x,y,axis) where axis is the normal to the seam ('x' or 'y').
    physics_hit returns (surface_id,z) or None, already scoped to walkable
    surfaces. Does not prove capsule clearance or slopes at all points.
    """
    step = _nonnegative(max_step_cm)
    offset = _number(offset_cm)
    if offset <= 0:
        raise ValueError("offset must be positive")
    probes = _items(probes)
    failures = []
    for x, y, axis in probes:
        x, y = _point((x, y), 2)
        if axis not in ("x", "y"):
            raise ValueError("seam axis must be x or y")
        hits = [physics_hit((x + d if axis == "x" else x,
                            y + d if axis == "y" else y))
                for d in (-offset, 0, offset)]
        z = [_number(h[1]) for h in hits if h is not None]
        if len(z) != 3 or max(z) - min(z) > step:
            failures.append(((x, y, axis), hits))
    return _report("terrain_seams", len(probes), failures,
                   traces=3 * len(probes), max_step_cm=step)


def audit_instance_support(instances, physics_hit, tolerance_cm=5):
    """Check declared world-space support point (not necessarily mesh pivot).

    Input (id,(x,y,z)); caller must account for mesh pivot/contact offset.
    Trace ignores only the explicitly audited generated component/actor.
    """
    tolerance = _nonnegative(tolerance_cm)
    instances = _items(instances)
    failures = []
    for ident, position in instances:
        x, y, z = _point(position)
        hit = physics_hit((x, y))
        if hit is None or abs(z - _number(hit[1])) > tolerance:
            failures.append((ident, (x, y, z), hit))
    return _report("instance_support", len(instances), failures,
                   tolerance_cm=tolerance)


def _box(record):
    ident, low, high = record
    low, high = _point(low), _point(high)
    if any(a > b for a, b in zip(low, high)):
        raise ValueError("inverted AABB")
    return ident, low, high


def audit_instance_overlaps(boxes, others=None, clearance_cm=0,
                            comparison_budget=1_000_000):
    """Conservative world AABB broad phase; touching alone is not overlap.

    Records: (unique_id, world_min_xyz, world_max_xyz).
    If others omitted, test distinct pairs within boxes; else cross sets.
    AABB positives need narrow-phase/intent review, not automatic deletion.
    """
    clearance = _nonnegative(clearance_cm)
    if comparison_budget <= 0:
        raise ValueError("positive comparison budget required")
    left = [_box(x) for x in _items(boxes)]
    cross = others is not None
    right = [_box(x) for x in _items(others)] if cross else left
    ids = [b[0] for b in left] + ([b[0] for b in right] if cross else [])
    if len(set(ids)) != len(ids):
        raise ValueError("AABB IDs must be unique")
    # Sweep on X, retaining only currently relevant boxes.
    events = sorted([(b[1][0], 0, b) for b in left] +
                    ([(b[1][0], 1, b) for b in right] if cross else []),
                    key=lambda e: e[0])
    active = []
    failures, comparisons = [], 0
    for start, group, box in events:
        active = [(g, b) for g, b in active if b[2][0] + clearance > start]
        for g, b in active:
            if cross and g == group:
                continue
            comparisons += 1
            if comparisons > comparison_budget:
                raise ValueError("pair comparison budget exceeded")
            if all(a1 + clearance > b0 and b1 + clearance > a0
                   for a0, a1, b0, b1 in
                   zip(box[1], box[2], b[1], b[2])):
                failures.append((b[0], box[0]))
        active.append((group, box))
    return _report("aabb_overlap", len(ids), failures,
                   candidate_pairs=comparisons, clearance_cm=clearance)


async def validate_pcg_seeds(seeds, *, snapshot, apply_seed, generate,
                             check, restore, check_restored):
    """Opt-in serial PCG validation, preserving instance override state.

    Callbacks: synchronous snapshot(); await apply_seed(seed), generate(),
    check(seed)->nonempty reports, restore(snapshot), check_restored()->reports.
    generate must inspect native diagnostics, raise on error, await completion.
    restore must restore exact override presence/values AND regenerate baseline.
    No saves. Exceptions propagate after restoration attempt; no false PASS.
    """
    seeds = _items(seeds, 100)
    if len(set(seeds)) != len(seeds):
        raise ValueError("duplicate seed values")
    original = snapshot()
    runs = []
    restored = None
    try:
        for seed in seeds:
            await apply_seed(seed)
            await generate()
            reports = _items(await check(seed), 100)
            runs.append(dict(seed=seed, status=("PASS" if
                             all(r.get("status") == "PASS" for r in reports)
                             else "FAIL"), checks=reports))
    finally:
        await restore(original)
        restored = _items(await check_restored(), 100)
    return dict(check="pcg_seeds", status=("PASS" if
                all(x["status"] == "PASS" for x in runs) and
                all(r.get("status") == "PASS" for r in restored) else "FAIL"),
                tested=len(runs), runs=runs, restored=restored)


async def test_pie_traversal(*, position, grounded, move, destination,
                             timeout_s=25, arrival_cm=30, stall_s=2,
                             sample_interval_s=.25, clock=time.monotonic,
                             tick=None, max_ticks=100_000):
    """Behavior-only movement toward a fixed world-space XY target.

    Caller owns and verifies the PIE session; move(dx,dy) applies normalized
    movement input per editor tick, not teleportation. No keyboard acceptance,
    session creation/termination, jump test or guarantee of path planning.
    """
    timeout = _number(timeout_s)
    radius = _nonnegative(arrival_cm)
    stall = _number(stall_s)
    interval = _number(sample_interval_s)
    if min(timeout, stall, interval, max_ticks) <= 0 or timeout > 60:
        raise ValueError("invalid bounded traversal configuration")
    destination = _point(destination, 2)
    if tick is None:
        async def tick():
            await asyncio.sleep(0)
    start = clock()
    last_progress = start
    best = math.inf
    last_sample = -math.inf
    samples = []
    reason = "tick budget"
    total = 0
    for total in range(1, max_ticks + 1):
        now = clock()
        p = _point(position())
        dx, dy = destination[0] - p[0], destination[1] - p[1]
        distance = math.hypot(dx, dy)
        on_ground = bool(grounded())
        if now - last_sample >= interval:
            samples.append((round(now - start, 3), p, on_ground))
            last_sample = now
        if not on_ground:
            reason = "not grounded"
            break
        if distance <= radius:
            reason = "arrived"
            break
        if now - start >= timeout:
            reason = "timeout"
            break
        if distance < best - 1:
            best, last_progress = distance, now
        elif now - last_progress >= stall:
            reason = "stalled"
            break
        move(dx / distance, dy / distance)
        await tick()
    return dict(check="pie_traversal", status="PASS" if reason == "arrived"
                else "FAIL", reason=reason, ticks=total,
                end=p, distance_cm=distance, samples=samples)


def save_validated_assets(*, reports, expected_world, current_world,
                          pie_active, dirty_packages, allowed_packages,
                          save_package, confirm=False):
    """Explicit, opt-in save gate. Exact package names only. No global save.

    Refuses unrelated dirty packages; callback must save only its named
    package and return True. No rollback of a partially completed save.
    """
    reports = _items(reports, 100)
    allowed = set(_items(allowed_packages, 1000))
    def guard():
        if current_world() != expected_world or pie_active():
            raise RuntimeError("world changed or PIE active")
        dirty = set(dirty_packages())
        if dirty - allowed:
            raise RuntimeError("unrelated dirty packages")
        return dirty
    if not confirm or any(r.get("status") != "PASS" for r in reports):
        raise RuntimeError("explicit confirmation and all PASS reports required")
    pending = guard()
    if not pending:
        raise RuntimeError("no dirty package to save; verify persistence separately")
    saved = []
    for package in sorted(pending):
        if package not in guard():
            raise RuntimeError("dirty state changed during save")
        if save_package(package) is not True:
            raise RuntimeError("save failed: " + package)
        saved.append(package)
    if guard():
        raise RuntimeError("dirty packages remain after save")
    return dict(check="targeted_save", status="PASS", saved=saved)


def make_unreal_vertical_trace(unreal, world, *, top_z, bottom_z,
                               object_types, ignored_actors=(),
                               trace_complex=False):
    """UE editor/PIE adapter: nearest blocking object, actor path and hit Z.

    Verify line_trace_multi_for_objects and HitResult.to_tuple against live
    stubs first. Use actual pawn-channel sweeps separately: object traces
    are geometry diagnostics, not a complete Pawn response simulation.
    """
    top, bottom = _number(top_z), _number(bottom_z)
    if top <= bottom:
        raise ValueError("trace top must exceed bottom")
    types = _items(object_types, 32)
    ignored = list(ignored_actors)
    def trace(xy):
        x, y = _point(xy, 2)
        hits = unreal.SystemLibrary.line_trace_multi_for_objects(
            world, unreal.Vector(x, y, top), unreal.Vector(x, y, bottom),
            types, trace_complex, ignored, unreal.DrawDebugTrace.NONE)
        blocking = [h.to_tuple() for h in (hits or []) if h.to_tuple()[0]]
        if not blocking:
            return None
        first = min(blocking, key=lambda h: h[3])
        if first[1]:
            raise RuntimeError("trace starts penetrating; raise trace origin")
        return first[9].get_path_name(), first[5].z
    return trace


def make_unreal_mesh_bvh(unreal, mesh, *, origin_xyz, surface_id, top_z):
    """UE 5.9 observed GeometryScript BVH contract (translation-only mesh).

    Caller MUST verify mesh/component transform contains only translation;
    rebuild after any mesh mutation, use fresh BVH. For rotated/scaled meshes,
    supply a callback with correctly transformed rays and hit positions.
    """
    ox, oy, oz = _point(origin_xyz)
    top = _number(top_z)
    _, bvh = mesh.build_bvh_for_mesh()
    def trace(xy):
        x, y = _point(xy, 2)
        _, hit, _ = mesh.find_nearest_ray_intersection_with_mesh(
            bvh, unreal.Vector(x - ox, y - oy, top - oz),
            unreal.Vector(0, 0, -1), unreal.GeometryScriptSpatialQueryOptions())
        h = hit.to_tuple()
        return (surface_id, h[3].z + oz) if h[0] else None
    return trace
