"""Portable stdlib host resource snapshot (no Unreal, no network, no secrets)."""
from __future__ import annotations

import ctypes
import datetime as _dt
import json
import os
import platform
import shutil
import subprocess
import sys


def _memory_mb() -> dict:
    out = {"total_ram_mb": None, "free_ram_mb": None}
    try:
        if os.name == "nt":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                out["total_ram_mb"] = round(status.ullTotalPhys / (1024 * 1024), 0)
                out["free_ram_mb"] = round(status.ullAvailPhys / (1024 * 1024), 0)
        elif os.path.isfile("/proc/meminfo"):
            values = {}
            with open("/proc/meminfo", "r", encoding="utf-8") as handle:
                for line in handle:
                    parts = line.split(":")
                    if len(parts) == 2:
                        values[parts[0].strip()] = parts[1].strip().split()[0]
            if "MemTotal" in values:
                out["total_ram_mb"] = round(int(values["MemTotal"]) / 1024, 0)
            if "MemAvailable" in values:
                out["free_ram_mb"] = round(int(values["MemAvailable"]) / 1024, 0)
    except Exception:
        pass
    return out


def _disk() -> dict:
    try:
        usage = shutil.disk_usage(os.path.abspath(os.sep))
        return {"disk_total_gb": round(usage.total / (1024 ** 3), 2),
                "disk_used_gb": round(usage.used / (1024 ** 3), 2),
                "disk_free_gb": round(usage.free / (1024 ** 3), 2)}
    except Exception:
        return {"disk_total_gb": None, "disk_used_gb": None, "disk_free_gb": None}


def _gpu() -> str:
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5)
        return (proc.stdout or "").strip() if proc.returncode == 0 else ""
    except Exception:
        return ""


def snapshot() -> dict:
    memory = _memory_mb()
    host = {"platform": platform.platform(), "cpu_count": os.cpu_count(), **memory, **_disk()}
    try:
        host["load_average"] = list(os.getloadavg())
    except (AttributeError, OSError):
        host["load_average"] = None
    return {
        "utc": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "host": host,
        "gpu": _gpu(),
    }


def main(argv: list[str] | None = None) -> int:
    print(json.dumps(snapshot(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
