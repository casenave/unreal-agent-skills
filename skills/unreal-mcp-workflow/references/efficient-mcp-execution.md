# Efficient MCP execution

Optimize normal production sessions, not model rankings. T8.7's intermediate export contained 600 MCP calls, including 235 discovery calls and 71 candidate repeated static queries. These are diagnostic counts, not measured avoidable latency.

## Reuse verified contracts

- Keep a task-local catalog keyed by engine build, plugin/registry revision, toolset, exact node/class identifier and query arguments. Record verified pins, types, required parameters, defaults and source. Fetch each missing static contract once, preferably in a bounded batch.
- Reuse the catalog across graph edits and agent handoffs. Persist only non-sensitive verified contracts in an authorized local workspace; never persist credentials or private asset paths in a public catalog. If version or registry identity cannot be verified, limit reuse to the current editor connection.
- Invalidate on engine/plugin changes, reconnect with unknown registry identity, schema mismatch or binding failure. Never treat graph instance state, assets, actor transforms or generated output as static schema.
- For subgraphs, include asset revision in the key; re-read changed interfaces. Do not query the same native node schema for every instance.
- Discover Python bindings only when needed; reuse verified symbols and compact signatures rather than repeating broad searches.

## Native graph construction recipes

Use a compact declarative manifest: owned graph, stable node keys, verified native classes/subgraphs, parameter values, typed pin edges, expected outputs and validation criteria. These are planning fields, not assumed Unreal API names.

1. Inspect existing graph once; resolve unique missing contracts and asset references.
2. Compute the diff against stable node identities. Preserve unrelated nodes and edges unless an explicit managed scope or explicit removal authorizes deletion; dry-run exposes destructive changes.
3. Apply bounded dependency-ordered batches: disconnect obsolete edges, remove explicitly unwanted nodes, update existing parameters (changed keys only), add nodes, connect pins, reposition nodes, read back final topology. Split parameter updates from new connections on the same node because pins may change; never silently treat omission as reset or asset replacement. Prefer verified editor Python bindings; otherwise batch native MCP calls in the client. Never substitute manual placement for available PCG operations.
4. Generate only after a coherent graph change, with explicit cleanup and dependency ordering. Verify actual output, exclusions, collision, visual quality and persistence before targeted save.

Reusable recipes: spline corridor -> spatial exclusion -> sampling -> asset spawning; terrain projection -> slope/height filtering -> density/mesh selection; shared parcel/road masks -> contextual vegetation. Resolve actual native node names and pins against the catalog; these recipes do not assert specific APIs.

## Compact evidence and telemetry

Return counts, bounded samples, changed identities, failed assertions and next checkpoint. Avoid full graph dumps and repeated screenshots without a visual question. Do not omit necessary visual evidence: if the active model cannot inspect images, use an authorized vision-capable reviewer or mark visual acceptance blocked.

For repeated Python batches, maintain explicit counters at successful native operation boundaries. Emit one line at batch completion (including partial failure when possible):

```python
import json
counts = dict(native_calls=0, graph_edits=0, generations_completed=0,
              validations_completed=0, saves_completed=0)
# Increment after each verified operation, not before it.
# For asynchronous generation, count only confirmed completion.
print("UE_AUDIT_V1 " + json.dumps({"counts": counts}, separators=(",", ":")))
```

Count each event once; graph edits may also be native calls, so do not sum categories as a total. A completed validation may fail acceptance; report PASS/FAIL separately. Do not count scheduled work or successful tool transport as completed generation. Ensure the marker reaches the actual textual tool response; if the host wraps logs, verify the exported representation. Use the existing validation_toolkit for relevant checks rather than inventing new loops. Do not save unrelated dirty resources.

## Offline feedback loop

Export the normal OpenCode session locally and run `python tools/audit_agent_session.py SESSION.json --format markdown` from the repository root. No inference or editor connection is required. Keep raw exports private. Review static schema repeat candidates, batch sizes, Python parse coverage, runtime markers and validation evidence. Improve the relevant skill or reusable helper; evaluate during the next real production task. Do not rerun an entire task solely to compare LLMs. Counts are not quality metrics; preserve native PCG semantics, gameplay and acceptance criteria.


## Capability-aware visual acceptance

Check the effective model and endpoint capabilities before capturing a large image set. A custom client model alias must declare image input only when supported by the endpoint. Test one actual screenshot and require specific visible observations; a successful transport or a model assertion alone is not artistic acceptance. T8.7 demonstrated that a text-only client declaration can block image reading even when the configured endpoint may accept images. Correct the declaration and retest before introducing a separate reviewer. If vision remains unavailable, delegate to an authorized cloud multimodal reviewer or report acceptance blocked. Do not require local inference.

## T8.7 production lessons

Use dedicated graph copies to protect shared source assets. Compose terrain-aligned spline corridors, spatial Difference exclusions, contextual vegetation and collision-aware stone scatter using verified native PCG contracts. Validate multiple seeds, restore the baseline seed and compare digests. Check terrain seams, support, exclusion overlaps and actual PIE traversal, then save only authorized packages and reload to verify persistence. Document intentional exclusions and geometric outliers; do not silently discard failed probes. Keep terrain migration and packaged runtime performance separate from editor acceptance.

The final T8.7 audit recorded 818 MCP calls, 240 discovery calls, 73 static repeat candidates and 112 Python batches. These are baseline observations, not optimization guarantees. The final export reported zero runtime markers despite extensive validation reported by the agent; instrument actual helper calls rather than treating static detection as proof.
