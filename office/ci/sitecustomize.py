"""Cloud test runs on Linux only. The app refuses heavy work when it cannot read the Mac's memory pressure, heat and swap, and Linux has no such
readings. A throwaway GitHub machine supplies substitutes, so that the tests of everything else can run: heat is always "normal"; memory, swap and
process memory are real Linux readings. This says nothing about a real Mac. Loaded because the workflow puts this folder on PYTHONPATH; the app itself
never uses it. Older app versions that some tests start from another folder are left alone."""
import os
import sys

ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _mem():
    return {k: int(v.split()[0]) * 1024 for k, v in (x.split(":", 1) for x in open("/proc/meminfo"))}


def _pressure():
    m = _mem()
    return 1 if m["MemAvailable"] > m["MemTotal"] * 0.1 else 2


def _swap():
    m = _mem()
    return m["SwapTotal"] - m["SwapFree"]


def _resident(pid):
    try:
        with open("/proc/%d/statm" % pid) as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError, IndexError):
        return None


if sys.platform == "linux" and os.path.realpath(os.getcwd()) == ROOT:
    sys.path.insert(0, ROOT)
    try:
        import cw.resources as r
        r.memory_pressure, r.thermal_level, r.swap_used = _pressure, lambda: 0, _swap
        import cw.footage as f
        f.resident_bytes = _resident
    except ImportError:
        pass
    sys.path.remove(ROOT)
