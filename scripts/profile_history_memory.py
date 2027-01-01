#!/usr/bin/env python3
"""Cross-platform process-RSS and HistoryManager payload profile.

Run from the repository root:
    python scripts/profile_history_memory.py
The process RSS values are observations, not hard pass/fail thresholds.
"""
import ctypes
import gc
import json
import os
import sys


def process_memory():
    """Return current and peak resident-set sizes in bytes."""
    if os.name == "nt":
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("Psapi", use_last_error=True)
        handle = kernel32.GetCurrentProcess()
        ok = psapi.GetProcessMemoryInfo(
            handle, ctypes.byref(counters), counters.cb
        )
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())
        return {
            "rss_bytes": int(counters.WorkingSetSize),
            "peak_rss_bytes": int(counters.PeakWorkingSetSize),
            "source": "GetProcessMemoryInfo",
        }

    status_path = "/proc/self/status"
    if os.path.exists(status_path):
        values = {}
        with open(status_path, "r", encoding="ascii") as stream:
            for line in stream:
                if line.startswith(("VmRSS:", "VmHWM:")):
                    key, value = line.split(":", 1)
                    values[key] = int(value.strip().split()[0]) * 1024
        return {
            "rss_bytes": values.get("VmRSS"),
            "peak_rss_bytes": values.get("VmHWM"),
            "source": "/proc/self/status",
        }

    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        peak_bytes = int(peak)
    else:
        peak_bytes = int(peak * 1024)
    return {
        "rss_bytes": None,
        "peak_rss_bytes": peak_bytes,
        "source": "resource.getrusage (peak only)",
    }


def snapshot(model, label):
    memory = process_memory()
    return {
        "stage": label,
        "history_payload_bytes": model.history.memory_usage(),
        "rss_bytes": memory["rss_bytes"],
        "peak_rss_bytes": memory["peak_rss_bytes"],
        "rss_source": memory["source"],
    }


def main():
    # Running a script from scripts/ sets sys.path[0] to that directory;
    # add the repository root so the core package is importable.
    repository_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if repository_root not in sys.path:
        sys.path.insert(0, repository_root)

    # Import after the platform probe so this script remains easy to diagnose.
    from core.carpet_model import CarpetModel
    from core.history_manager import HistoryManager

    model = CarpetModel(1200, 800)
    model.history = HistoryManager(
        max_entries=10, max_bytes=128 * 1024 * 1024
    )
    model.history.reset(model, "شروع")
    report = [snapshot(model, "baseline")]

    model.save_undo_state("pending capture")
    report.append(snapshot(model, "pending capture retained"))

    # Cross the full-snapshot threshold to retain a large structural payload.
    model.matrix.ravel()[:450_000] = 2
    model.history.commit(model)
    report.append(snapshot(model, "full snapshot committed"))

    model.undo()
    report.append(snapshot(model, "after undo"))

    model.history.clear(model, "وضعیت فعلی")
    gc.collect()
    report.append(snapshot(model, "after clear and gc"))

    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("Note: RSS may remain high after Clear because Python/NumPy allocators "
          "can retain arenas; object-reference release is tested separately.")


if __name__ == "__main__":
    main()
