"""Dependency-ordered orchestration of verified native operations."""
def execute_batch(operations, invoke, verify, metrics):
    pending = dict(operations)
    done = {}
    while pending:
        ready = [k for k, op in pending.items() if set(op.get("depends", ())) <= done.keys()]
        if not ready:
            raise ValueError("Missing or cyclic dependencies")
        for key in ready:
            op = pending.pop(key)
            result = invoke(op, done)
            if not verify(op, result):
                raise RuntimeError("Native operation failed verification: " + key)
            metrics.completed("native_calls")
            if op.get("metric"):
                metrics.completed(op["metric"])
            done[key] = result
    return done
