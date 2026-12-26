"""Explicit completed-operation counters; no Unreal dependency."""
import json
import re
import uuid

class ExecutionMetrics:
    FIELDS = ("native_calls", "graph_edits", "generations_completed",
              "validations_completed", "saves_completed")
    MAX_ERRORS = 20
    MAX_TOKEN = 64

    def __init__(self):
        self.batch_id = uuid.uuid4().hex
        self.counts = dict.fromkeys(self.FIELDS, 0)
        self.errors = []
        self.emitted = False

    def completed(self, field, count=1):
        if self.emitted:
            raise RuntimeError("Batch already emitted")
        if field not in self.counts or type(count) is not int or count < 0:
            raise ValueError("Invalid counter")
        self.counts[field] += count

    @classmethod
    def _safe_token(cls, value, default):
        """Keep a short symbolic token only; never retain paths, arguments or messages."""
        if isinstance(value, BaseException):
            value = type(value).__name__
        if not isinstance(value, str):
            return default
        value = value.strip()
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,%d}" % (cls.MAX_TOKEN - 1), value):
            return value
        return default

    def record_error(self, operation, error=None):
        """Record one bounded sanitized internal error without changing success counts.

        Only a symbolic operation token and an error class/code token are kept.
        Exception messages, arguments, paths and stack traces are never emitted.
        """
        if self.emitted:
            raise RuntimeError("Batch already emitted")
        if len(self.errors) >= self.MAX_ERRORS:
            return
        self.errors.append({
            "operation": self._safe_token(operation, "unknown"),
            "error": self._safe_token(error, "error"),
        })

    def marker(self):
        payload = {"batch_id": self.batch_id, "counts": self.counts}
        if self.errors:
            payload["errors"] = list(self.errors)
        return "UE_AUDIT_V1 " + json.dumps(payload, separators=(",", ":"))

    def emit(self, sink=print):
        if self.emitted:
            raise RuntimeError("Batch already emitted")
        sink(self.marker())
        self.emitted = True

    def into(self, result, key="audit_marker"):
        """Attach one marker to a returned result dict instead of print-only logs."""
        if self.emitted:
            raise RuntimeError("Batch already emitted")
        if not isinstance(result, dict):
            raise TypeError("Result must be a dictionary")
        if key in result:
            raise ValueError("Result already contains audit marker field: " + key)
        result[key] = self.marker()
        self.emitted = True
        return result

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if not self.emitted:
            self.emit()
        return False
