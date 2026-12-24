"""Local, version-scoped cache for verified static Unreal contracts."""
import hashlib
import json
import os
import tempfile
from pathlib import Path

class SchemaCache:
    def __init__(self, directory, engine, registry):
        if not engine or not registry:
            raise ValueError("Verified engine and registry identity required")
        self.directory = Path(directory)
        self.scope = [engine, registry]

    def _path(self, toolset, operation, arguments):
        if operation.lower() not in {"getnativenodeschema", "get_symbol", "getsymbol"}:
            raise ValueError("Only verified static contract queries are supported")
        key = json.dumps([self.scope, toolset, operation, arguments], sort_keys=True)
        return self.directory / (hashlib.sha256(key.encode()).hexdigest() + ".json")

    def get(self, toolset, operation, arguments):
        path = self._path(toolset, operation, arguments)
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return None

    def put(self, toolset, operation, arguments, verified_contract):
        path = self._path(toolset, operation, arguments)
        self.directory.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(verified_contract, stream, ensure_ascii=False)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def invalidate(self, toolset, operation, arguments):
        self._path(toolset, operation, arguments).unlink(missing_ok=True)
