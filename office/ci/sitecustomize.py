"""Cloud test runs on Linux only. The app refuses heavy work when it cannot read the Mac's memory pressure, heat and swap, and Linux has no such
readings. A throwaway GitHub machine supplies substitutes, so that the tests of everything else can run. This says nothing about a real Mac.
Loaded because the workflow puts this folder on PYTHONPATH; the app itself never uses it."""
import sys

if sys.platform == "linux":
    try:
        import cw.resources as r

        def _mem():
            return {k: int(v.split()[0]) * 1024 for k, v in (x.split(":", 1) for x in open("/proc/meminfo"))}

        def _pressure():
            m = _mem()
            return 1 if m["MemAvailable"] > m["MemTotal"] * 0.1 else 2

        def _swap():
            m = _mem()
            return m["SwapTotal"] - m["SwapFree"]

        r.memory_pressure, r.thermal_level, r.swap_used = _pressure, lambda: 0, _swap
    except ImportError:
        pass
