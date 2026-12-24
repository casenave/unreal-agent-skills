"""Explicit completed-operation counters; no Unreal dependency."""
import json
import uuid

class ExecutionMetrics:
    FIELDS = ("native_calls", "graph_edits", "generations_completed",
              "validations_completed", "saves_completed")

    def __init__(self):
        self.batch_id = uuid.uuid4().hex
        self.counts = dict.fromkeys(self.FIELDS, 0)
        self.emitted = False

    def completed(self, field, count=1):
        if self.emitted:
            raise RuntimeError("Batch already emitted")
        if field not in self.counts or type(count) is not int or count < 0:
            raise ValueError("Invalid counter")
        self.counts[field] += count

    def marker(self):
        return "UE_AUDIT_V1 " + json.dumps(
            {"batch_id": self.batch_id, "counts": self.counts}, separators=(",", ":"))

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
