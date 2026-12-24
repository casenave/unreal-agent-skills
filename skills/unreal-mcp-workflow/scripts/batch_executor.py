"""Dependency-ordered orchestration of verified native operations."""
def execute_batch(operations, invoke, verify, metrics, result=None):
    pending = dict(operations)
    done = {}
    try:
        while pending:
            ready = [k for k, op in pending.items() if set(op.get("depends", ())) <= done.keys()]
            if not ready:
                raise ValueError("Missing or cyclic dependencies")
            for key in ready:
                op = pending.pop(key)
                value = invoke(op, done)
                if not verify(op, value):
                    raise RuntimeError("Native operation failed verification: " + key)
                metrics.completed("native_calls")
                if op.get("metric"):
                    metrics.completed(op["metric"])
                done[key] = value
    finally:
        if result is not None and not metrics.emitted:
            metrics.into(result)
    return done
