"""Dependency-ordered orchestration of verified native operations."""
def execute_batch(operations, invoke, verify, metrics, result=None, watchdog=None):
    pending = dict(operations)
    done = {}
    try:
        while pending:
            ready = [k for k, op in pending.items() if set(op.get("depends", ())) <= done.keys()]
            if not ready:
                raise ValueError("Missing or cyclic dependencies")
            for key in ready:
                op = pending.pop(key)
                failure = None
                if watchdog is not None:
                    watchdog.admit(key)
                try:
                    try:
                        value = invoke(op, done)
                        if not verify(op, value):
                            failure = "verification_failed"
                            raise RuntimeError("Native operation failed verification: " + key)
                        metrics.completed("native_calls")
                        if op.get("metric"):
                            metrics.completed(op["metric"])
                        done[key] = value
                    except Exception as exc:
                        record = getattr(metrics, "record_error", None)
                        if callable(record):
                            try:
                                record("BatchOperation", failure or exc)
                            except Exception:
                                pass
                        raise
                finally:
                    if watchdog is not None:
                        watchdog.complete(key)
    finally:
        if result is not None and not metrics.emitted:
            metrics.into(result)
    return done
