## Graph ownership and regeneration contract

Before each world edit, identify the owning graph and its input/output contract. Modify that graph or its instance parameters first; use native subgraphs and supported interop nodes before custom construction. Prefer declarative patch reconciliation for minimal changes; use managed_scope only for an explicitly identified subset, and never infer deletion of omitted out-of-scope nodes or edges. Dry-run and review destructive changes before applying against the reviewed digest, then verify independent readback. Python batches schema-aware graph operations, not direct creation of final world geometry. Do not use reduced MCP round trips as justification for bypassing PCG.

Expose shared terrain, water corridor, crossing and exclusion inputs so downstream graphs consume the same spatial constraints. Prefer graph-derived exclusions over duplicating geometry as manually maintained boxes where supported. Explicit authored control inputs are allowed; generated outputs must be reproducible. Direct actor/mesh fallback requires a documented technical limitation and explicit agreement, and is not evidence of PCG generation.

Verify cleanup actually completed before regeneration, then execute upstream/local graphs before downstream/core graphs. If cleanup is asynchronous, split batches at that dependency boundary. Validate changed output data and actual instances, not merely empty execution message arrays. Do not manually delete invalid instances to pass acceptance.

T8 stream regression: 40 correctly tagged exclusion volumes were created; initial grouped generation aborted. Separate cleanup confirmed zero remaining instances, then local and core executions returned no errors but recreated 9,760 instances, including 284 centers in the water corridor. Cache invalidation is only a hypothesis; inspect actual exclusion data and Difference inputs before further retries. The stream exclusion test remains failed.

## Generated component ownership and dirty shared packages

- `Spawn_Assets` can produce ISM components attached to the PCG actor rather than independent actors (T08.10 observation). Inspect actual generated components and instances, not only actor enumeration.
- For unexpectedly dirty shared packages: do not blindly clear dirty flags. Establish whether a real mutation occurred, preserve pre-existing user edits, and do not save unauthorized shared packages. Disk hashes verify persisted integrity but do not prove absence of in-memory changes. Clear transient dirty flags only when justified and safe, after documenting the evidence.

