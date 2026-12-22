"""CW-CLOUD-SUPPLEMENT-01 (docs/CLOUD_SUPPLEMENT_ACCEPTANCE.md L1, L2, L7): tests/supervise.py on Linux, without changing it.

`load()` imports the original file under the module name "supervise" (so run_regression.py and tests that import it get this copy). During that one
import, macOS `proc_pidpath` is answered with "not readable", so the module-level tool list does not fail. Afterwards only the macOS-specific parts are
replaced: facts() reads /proc, the tool list, the browser path, the system places (none on Linux) and kind(). Ownership, watchdog and ending logic run
unchanged. The watchdog and hold processes start this file, which loads the same adapter before it hands over to the original functions.
"""
import ctypes
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parent.parent
ORIGINAL = REPO / "tests" / "supervise.py"
BTIME = HZ = None


class _NotReadable:
    """Answers the macOS calls made at import time with 'not readable'. Used for that import only."""

    def __getattr__(self, name):
        return lambda *a, **k: 0


def _boot():
    global BTIME, HZ
    if BTIME is None:
        with open("/proc/stat") as f:
            BTIME = int(next(x for x in f if x.startswith("btime")).split()[1])
        HZ = os.sysconf("SC_CLK_TCK")
    return BTIME, HZ


def facts(pid):
    """Linux Facts(exe, argv, start seconds) from /proc, or None: gone, a kernel thread or not to be read. Start = btime + starttime / CLK_TCK,
    which is how `ps -o lstart` computes it (checked against ps in docs/CLOUD_SUPPLEMENT_ACCEPTANCE.md §1, S2)."""
    S = sys.modules["supervise"]
    try:
        exe = os.readlink("/proc/%d/exe" % pid)
        with open("/proc/%d/cmdline" % pid, "rb") as f:
            argv = [x.decode(errors="replace") for x in f.read().split(b"\0")[:-1]]
        with open("/proc/%d/stat" % pid) as f:
            st = f.read()
        ticks = int(st[st.rindex(")") + 2:].split()[19])
    except (OSError, ValueError, IndexError):
        return None
    b, hz = _boot()
    return S.Facts(exe, argv, b + ticks // hz)


def chrome_exe():
    """The real browser binary for a future run (L9), from CW_LINUX_CHROME. A script wrapper is not accepted: /proc/<pid>/exe never shows it."""
    p = os.environ.get("CW_LINUX_CHROME")
    if not p:
        return None
    p = os.path.realpath(p)
    try:
        with open(p, "rb") as f:
            return p if f.read(4) == b"\x7fELF" else None
    except OSError:
        return None


def tools():
    """This Python, ffmpeg and ffprobe: the program files the tests start, besides the browser."""
    found = {os.path.realpath(sys.executable)}
    me = facts(os.getpid())
    for x in ("ffmpeg", "ffprobe"):
        if shutil.which(x):
            found.add(os.path.realpath(shutil.which(x)))
    return found | ({os.path.realpath(me.exe)} if me else set())


def kind(name, f, parent=None):
    """L7. "owned", "founder" or "unknown"; Linux has no "shared" places here, so anything unfamiliar is unknown (spared, ending not verified)."""
    S = sys.modules["supervise"]
    if S.short(name) in S.NEVER or (f and S.short(f.exe) in S.NEVER):
        return "founder"
    if not f:
        return "unknown"
    exe = os.path.realpath(f.exe)
    if exe in S.TOOLS:
        return "owned"
    browser = S.BROWSER
    if browser and exe == browser:
        helper = any(x.startswith("--type=") for x in f.argv)
        owned_parent = parent in (browser, S.CHROME + "MacOS/Google Chrome")  # the original passes this constant for an already-judged helper
        return "owned" if S.private_profile(f.argv) or (helper and owned_parent) else "unknown"
    if browser and exe == os.path.join(os.path.dirname(browser), "chrome_crashpad_handler"):
        return "owned" if S.private_profile(f.argv) or parent in (browser, S.CHROME + "MacOS/Google Chrome") else "unknown"
    return "unknown"


def load():
    """The original supervisor, adapted for Linux. Idempotent."""
    S = sys.modules.get("supervise")
    if S is not None and getattr(S, "LINUX_ADAPTER", False):
        return S
    if sys.platform != "linux":
        raise RuntimeError("the Linux adapter runs on Linux only")
    spec = importlib.util.spec_from_file_location("supervise", ORIGINAL)
    S = importlib.util.module_from_spec(spec)
    real = ctypes.CDLL
    ctypes.CDLL = lambda *a, **k: _NotReadable()
    try:
        spec.loader.exec_module(S)  # runs `TOOLS = tools()` against the stand-in: it finds no macOS facts
    finally:
        ctypes.CDLL = real
    sys.modules["supervise"] = S
    S.LINUX_ADAPTER = True
    S.LIB = None  # nothing may call macOS here
    S.facts, S.kind = facts, kind
    S.TOOLS = tools()
    S.BROWSER = chrome_exe()
    S.CHROME = "/nonexistent-macos-chrome/"  # keeps the original's constant parent hint meaningless on Linux
    S.PLACES = ()
    S.__file__ = str(HERE)  # watchdog and hold start this adapter, not the macOS module
    S.ADAPTER_NOTE = "Linux adapter: /proc facts, no shared places, browser %s; tempdir %s" % (S.BROWSER, tempfile.gettempdir())
    return S


if __name__ == "__main__":
    S = load()
    if sys.argv[1:2] == ["guard"]:
        import json
        import signal
        S.guard(sys.argv[2], float(sys.argv[3]), [(signal.Signals(s), t) for s, t in json.loads(sys.argv[4])])
    elif sys.argv[1:2] == ["hold"]:
        S.hold(int(sys.argv[2]), sys.argv[3:])
    else:
        sys.exit(__doc__)
