# Efficient MCP execution

Optimize normal production sessions, not model rankings. T8.7's intermediate export contained 600 MCP calls, including 235 discovery calls and 71 candidate repeated static queries. These are diagnostic counts, not measured avoidable latency.

## Reuse verified contracts

- Keep a task-local catalog keyed by engine build, plugin/registry revision, toolset, exact node/class identifier and query arguments. Record verified pins, types, required parameters, defaults and source. Fetch each missing static contract once, preferably in a bounded batch.
- Reuse the catalog across graph edits and agent handoffs. Persist only non-sensitive verified contracts in an authorized local workspace; never persist credentials or private asset paths in a public catalog. If version or registry identity cannot be verified, limit reuse to the current editor connection.
- Invalidate on engine/plugin changes, reconnect with unknown registry identity, schema mismatch or binding failure. On a schema error, invalidate only the affected contract; reuse other verified schemas and symbols. Never treat graph instance state, assets, actor transforms or generated output as static schema.
- For subgraphs, include asset revision in the key; re-read changed interfaces. Do not query the same native node schema for every instance.
- Discover Python bindings only when needed; reuse verified symbols and compact signatures rather than repeating broad searches.
- Distinguish discovery identifiers from invocation names: discovery returns toolset-qualified `Toolset.Tool`; MCP `call_tool` takes `toolset_name` plus bare `tool_name` (qualified as `tool_name` failed in T08.9), while editor Python's internal `call_tool('Toolset.Tool', ...)` accepts the qualified form.
- Before batching many calls that rely on a newly discovered contract, validate one representative read-only call (argument format, reference format, response semantics); expand to a bounded batch only after it succeeds. Do not repeat the same invalid contract across assets. Return compact diagnostics and stop dependent operations when a shared prerequisite fails; preserve dependency ordering and partial-write recovery. Serialize editor tool calls: parallel calls can be refused with `slow task ... This call made no changes` (T08.9).

## Native graph construction recipes

Use a compact declarative manifest: owned graph, stable node keys, verified native classes/subgraphs, parameter values, typed pin edges, expected outputs and validation criteria. These are planning fields, not assumed Unreal API names.

1. Inspect existing graph once; resolve unique missing contracts and asset references.
2. Compute the diff against stable node identities. Preserve unrelated nodes and edges unless an explicit managed scope or explicit removal authorizes deletion; dry-run exposes destructive changes.
3. Apply bounded dependency-ordered batches: disconnect obsolete edges, remove explicitly unwanted nodes, update existing parameters (changed keys only), add nodes, connect pins, reposition nodes, read back final topology. Split parameter updates from new connections on the same node because pins may change; never silently treat omission as reset or asset replacement. Prefer verified editor Python bindings; otherwise batch native MCP calls in the client. Never substitute manual placement for available PCG operations.
4. Generate only after a coherent graph change, with explicit cleanup and dependency ordering. Verify actual output, exclusions, collision, visual quality and persistence before targeted save.

Reusable recipes: spline corridor -> spatial exclusion -> sampling -> asset spawning; terrain projection -> slope/height filtering -> density/mesh selection; shared parcel/road masks -> contextual vegetation. Resolve actual native node names and pins against the catalog; these recipes do not assert specific APIs.

## Compact evidence and telemetry

Return counts, bounded samples, changed identities, failed assertions and next checkpoint. Avoid full graph dumps and repeated screenshots without a visual question. Do not omit necessary visual evidence: if the active model cannot inspect images, use an authorized vision-capable reviewer or mark visual acceptance blocked.

For repeated Python batches, maintain explicit counters at successful native operation boundaries (use `execution_metrics.ExecutionMetrics` where available; concatenate/import the reviewed helper). Count completed verified operations, not attempted calls, and emit one marker at batch completion (including partial failure when possible) into the returned result:

```python
from execution_metrics import ExecutionMetrics
out = {}
with ExecutionMetrics() as metrics:
    # Increment after each verified operation, not before it.
    # For asynchronous generation, count only confirmed completion.
    metrics.completed("native_calls")
    metrics.into(out)  # sets out["audit_marker"] once; no print-only marker
out  # final expression returned by execute_python
```

`ExecutionMetrics` markers carry a unique `batch_id` with the counts. `emit(sink)` remains for explicit sinks; `into(result)` attaches the marker to a returned JSON-compatible dict, refuses to overwrite an existing marker field, and marks the batch emitted so context-manager exit cannot double-emit. `ExecutionMetrics` auto-emits on context exit if neither method was called. `execute_batch(..., result=out)` attaches the marker to `out` on completion or partial failure, counting only verified operations. Prefer returning the marker in the tool result over `print`, which goes to editor logs rather than the textual response (T08.8/T08.9). Count each event once; graph edits may also be native calls, so do not sum categories as a total. A completed validation may fail acceptance; report PASS/FAIL separately. Do not count scheduled work or successful tool transport as completed generation. The offline audit validates plain marker lines or markers nested inside JSON/escaped executed tool results (T08.8 markers were JSON-embedded and previously missed; T08.9 emitted no marker), deduplicates identified markers by `batch_id`, treats legacy markers without `batch_id` by payload equality within one tool response (identical distinct legacy batches are ambiguous), and ignores read/file/search/documentation tool results. Use the existing validation_toolkit for relevant checks rather than inventing new loops. Do not save unrelated dirty resources.

## Offline feedback loop

Export the normal OpenCode session locally and run `python tools/audit_agent_session.py SESSION.json --format markdown` from the repository root. No inference or editor connection is required. Keep raw exports private. Review static schema repeat candidates, batch sizes, Python parse coverage, runtime markers and validation evidence. Improve the relevant skill or reusable helper; evaluate during the next real production task. Do not rerun an entire task solely to compare LLMs. Counts are not quality metrics; preserve native PCG semantics, gameplay and acceptance criteria.


## Capability-aware visual acceptance

Check the effective model and endpoint capabilities before capturing a large image set. A custom client model alias must declare image input only when supported by the endpoint. Test one actual screenshot and require specific visible observations; a successful transport or a model assertion alone is not artistic acceptance. T8.7 demonstrated that a text-only client declaration can block image reading even when the configured endpoint may accept images. Correct the declaration and retest before introducing a separate reviewer. If vision remains unavailable, delegate to an authorized cloud multimodal reviewer or report acceptance blocked. Do not require local inference.

## T8.7 production lessons

Use dedicated graph copies to protect shared source assets. Compose terrain-aligned spline corridors, spatial Difference exclusions, contextual vegetation and collision-aware stone scatter using verified native PCG contracts. Validate multiple seeds, restore the baseline seed and compare digests. Check terrain seams, support, exclusion overlaps and actual PIE traversal, then save only authorized packages and reload to verify persistence. Document intentional exclusions and geometric outliers; do not silently discard failed probes. Keep terrain migration and packaged runtime performance separate from editor acceptance.

The final T8.7 audit recorded 818 MCP calls, 240 discovery calls, 73 static repeat candidates and 112 Python batches. These are baseline observations, not optimization guarantees. The final export reported zero runtime markers despite extensive validation reported by the agent; instrument actual helper calls rather than treating static detection as proof.

## T08.8/T08.9 production lessons

T08.8 (59m31s, 171 MCP calls, 18 Python errors) and T08.9 (38m40s, 286 MCP calls, 15 Python errors) are diagnostic session observations, not controlled benchmarks. T08.9 hit 51 explicit MCP errors including 16 Blueprint DSL `Schema` errors and 16 read errors; 8 reads failed from the qualified-name invocation mistake before the contract was corrected. Lessons: validate one representative call per new contract, reuse exact DSL/reference spelling, verify conditional branches by graph readback, serialize editor calls, and instrument returned results. T08.8 emitted two legacy JSON-embedded runtime records only in its final save batch; T08.9 emitted none because no script called the marker helper. The parser now decodes JSON-embedded markers, and helpers attach markers to results; missing emission remains an agent responsibility outside those helpers. Runtime record sums are self-reported, legacy markers without `batch_id` are ambiguous when identical, and cumulative re-emission can overcount; read-only documentation/source tool results are excluded from runtime evidence.

## T08.12c/d — evidence-backed failure budget (OpenCode 2.6.7, UE 5.9)

Raw-session audit of `ses_d53254a24ffeluHlbr2ULRGNtn` (521 messages) distinguished 718 outer OpenCode tool parts from 647 nested Unreal MCP calls (including 296 `execute_python` wrappers). It found **65 explicit nested MCP errors**, 3 JS errors and 3 failed shells; the outer calls were frequently marked completed. The reported ~529 MCP log count from T08.12d is not an authoritative unique-call count. Internal `await call_tool` calls inside Python are not fully instrumented: 8,083 AST call sites are **static occurrences**, not executions; only 45/296 Python batches emitted identifiable runtime markers, totalling 882 self-reported `native_calls`. These counts are observations of one session, not before/after efficiency benchmarks. Keep raw exports and error snippets private.

**Reusable failure patterns, observed (T08.12c/d):** 13 editor slow-task/contention rejections, 8 missing/non-callable Blueprint DSL node names, 7 invalid MCP argument signatures, 7 DSL parse/else-ordering errors, 3 save-slot binding errors, 2 `LineTraceSingle` ignored-actor conversions, and multiple Python symbol/attribute assumptions. Some first probes were exploratory; repeated invalid contracts, unvalidated DSL syntax and concurrency mistakes were generally preventable. Error/event categories can overlap, so totals must come from the mutually exclusive raw-event classifier rather than summing these example buckets.

**Safe recovery contract:** on `slow task`, serialize calls, inspect editor/PIE state and wait for the pending editor action to finish; do not retry an uncertain write blindly. On Blueprint DSL `unknown-node-type`, request a narrow `Schema`/`FindNodeReferences`/native `Docs` read of the exact symbol; on `else-not-last`, `parse-failed`, or missing graph, validate DSL structure and create the graph before the next write, then read back the generated branches. Before using a Python reflected method, inspect its live symbol and argument types, not only C++ docs; prefer a representative read-only probe over a batch of untested calls. Verify `execute_python(script={language, content})` and the distinction between external versus internal tool names. Do not copy literal project paths or unverified engine API spellings into generic executable recipes.

**Instrumentation follow-up:** the offline analyzer now reports nested/direct explicit failures separately and redacts raw error contents, but cannot attribute every script-internal operation or detect all semantic failures with status `completed`. A future bounded instrumentation pass should emit unique batch IDs and per-operation error summaries at the **point of execution** (not AST counts), without logging private payloads. Treat the observed 23 exploratory / 42 avoidable MCP split as a reviewer heuristic, not a fully reproducible ground-truth label.

## T08.12e/f — measured iteration and context observations (OpenCode 2.6.7, UE 5.9)

Source: read-only extraction from the local OpenCode session database (this client version had no export subcommand) into the JSON schema accepted by `tools/audit_agent_session.py`; raw exports stayed private. These are two diagnostic production sessions, not controlled benchmarks.

| Metric | T08.12e (`ses_d523fb58fffeypiopjbqN6pvwy`) | T08.12f (`ses_d520476c5ffeoPE6gBRRxehaKc`) |
|---|---:|---:|
| Assistant messages / wall time | 115 / 49.7 min | 232 / 88.7 min |
| Outer tool parts | 153 (102 `execute`, 18 `shell`, 27 `read`, 4 `grep`, 2 `skill`) | 312 (225 `execute`, 47 `shell`, 37 `read`, 2 `grep`, 1 `glob`) |
| Nested Unreal MCP calls | 122 (69 `execute_python`) | 230 (149 `execute_python`) |
| Explicit nested MCP errors | 6 (`execute_python` 4, `read_me` 1, `describe_toolsets` 1) | 13 (`execute_python` 12, `Snapshot` 1) |
| Identical request retry candidates | 0 | 1 (`execute_python`) |
| Outer `execute` parts carrying 1 / 2 / 4 nested MCP calls | 82 / 18 / 1 | 218 / 6 / 0 |
| Python batches parsed / unparsed | 69 / 0 | 149 / 0 |
| Runtime marker records / self-reported `native_calls` | 41 / 262 (`saves_completed` 3) | 18 / 110 (`graph_edits` 28, `saves_completed` 12) |
| Context tokens first → max (`input + cache_read`) | 10,749 → 389,440 | 10,832 → 831,559 |
| Recorded compaction / >40% context drops | 0 / 0 | 0 / 0 |
| Session cost (USD) | 0.0596 | 0.1801 |

Facts and boundaries:

- Direct tool parts reported 0 explicit errors while nested metadata reported 6 and 13; the layers overlap and must never be added. All 69/149 Python batches parsed and static schema-repeat candidates and repeated reference reads were 0, but that does not mean internal operations were cheap or successful.
- `execute` was mostly a transport wrapper for one nested call, not evidence of batching. Runtime markers covered only 41 records for 69 Python batches and 18 for 149; self-reported `native_calls` (262/110) cannot be equated with nested call counts or AST call sites. Count verified operations at the point of execution, not outer calls.
- Context grew almost monotonically to 389k/832k tokens with no recorded compaction or >40% drop (`time_compacting` null, no compaction message); text response bytes were 878 KB / 1.67 MB and image bytes 1.78 MB / 14.19 MB. Wall time includes assistant/tool waits (tool interval unions about 354 s / 363 s); per-phase durations are not identifiable without explicit stage markers. T08.12f's session cost exceeds the sum of assistant message costs by $0.001073 (~0.6%), so keep the discrepancy visible.
- Actionable inferences (not claimed future gains): batch independent reads/assertions inside one outer call and report aggregate counts; return compact digests/examples plus paths to full diagnostics; limit bulk images and repeated reads; emit one `batch_id` marker per instrumented batch at execution time; validate one live signature before repeating; add compact phase markers if per-phase timing is needed. Before/after evaluation at constant model/harness/fixture should compare calls, executed operations with marker coverage, errors/retries, max context, compactions, wall/tool time and cost, without treating call count as quality.
