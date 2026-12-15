"""F4-B.0 resource readings and the render guard (docs/F4B0_ACCEPTANCE.md P3, K1, K2; stricter in docs/F4B1R_ACCEPTANCE.md RS1-RS5).
System calls only, no subprocess.

A reading is taken when something heavy starts and while it runs, never in the background. It shows what macOS reports at that moment;
it cannot promise that a computer stays cool or fast. A value that cannot be read is None, and None never passes a check.
"""
import contextlib
import ctypes
import os
import threading
import time

GIB = 1 << 30
PRESSURE = {1: "normal", 2: "elevated", 4: "critical"}
START_FREE, STOP_FREE, SWAP_GROWTH, STOP_THERMAL, EVERY_S = 20 * GIB, 10 * GIB, 4 * GIB, 1, 2.0  # RS4: any thermal pressure stops
MAX_GAP_S = 10.0  # RS5: readings further apart than this are lost readings


class Stopped(Exception):
    """Work ended early: a time limit, the resource guard or a cancel."""


class Stalled(RuntimeError):
    """A reading did not come back in time."""


def timed(read, limit=None):
    """F4-B.1R.1 RG1: `read()` in its own thread, waited for at most `limit` seconds. A blocked system call cannot be interrupted: it is left behind
    and its late answer is ignored. Raises Stalled, or whatever the reading raised."""
    limit, box = MAX_GAP_S if limit is None else limit, []

    def run():
        try:
            box.append((read(), None))
        except Exception as e:  # noqa: BLE001 - handed to the caller
            box.append((None, e))
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(limit)
    if not box:
        raise Stalled("a resource reading did not come back within %.0f s" % limit)
    if box[0][1]:
        raise box[0][1]
    return box[0][0]


def to_start(read, max_swap=None):
    """(reading or None, why heavy work must not start or None). A reading that fails or does not come back prevents the start."""
    try:
        r = timed(read)
        return r, start_problem(r, max_swap)
    except Stalled as e:
        return None, str(e)
    except Exception as e:  # noqa: BLE001
        return None, "resource readings failed (%s)" % type(e).__name__


def memory_pressure():
    """macOS memory pressure: 1 normal, 2 elevated, 4 critical; None when it cannot be read."""
    try:
        v, n = ctypes.c_int(0), ctypes.c_size_t(4)
        rc = ctypes.CDLL(None).sysctlbyname(b"kern.memorystatus_vm_pressure_level", ctypes.byref(v), ctypes.byref(n), None, 0)
        return v.value if rc == 0 and v.value in PRESSURE else None
    except (OSError, AttributeError):
        return None


def thermal_level():
    """macOS thermal pressure: 0 nominal, 1 moderate, 2 heavy, 3 trapping, 4 sleeping; None when it cannot be read."""
    try:
        lib, tok, v = ctypes.CDLL(None), ctypes.c_int(0), ctypes.c_uint64(0)
        if lib.notify_register_check(b"com.apple.system.thermalpressurelevel", ctypes.byref(tok)) != 0:
            return None
        rc = lib.notify_get_state(tok, ctypes.byref(v))
        lib.notify_cancel(tok)
        return int(v.value) if rc == 0 and v.value <= 4 else None
    except (OSError, AttributeError):
        return None


def swap_used():
    class Usage(ctypes.Structure):
        _fields_ = [("total", ctypes.c_uint64), ("avail", ctypes.c_uint64), ("used", ctypes.c_uint64), ("page", ctypes.c_uint32), ("enc", ctypes.c_int32)]
    try:
        x = Usage()
        n = ctypes.c_size_t(ctypes.sizeof(x))
        return int(x.used) if ctypes.CDLL(None).sysctlbyname(b"vm.swapusage", ctypes.byref(x), ctypes.byref(n), None, 0) == 0 else None
    except (OSError, AttributeError):
        return None


def free_disk(path):
    try:
        s = os.statvfs(path)
        return s.f_bavail * s.f_frsize
    except OSError:
        return None


def readings(path):
    return {"pressure": memory_pressure(), "thermal": thermal_level(), "swap": swap_used(), "free": free_disk(path)}


def _unreadable(r):
    bad = [k for k in ("pressure", "thermal", "swap", "free") if r.get(k) is None]
    return "a resource reading is unavailable (%s)" % ", ".join(bad) if bad else None


def start_problem(r, max_swap=None):
    """Why heavy work must not start now, or None. `max_swap` is the session rule; the app has no fixed swap limit of its own."""
    return (_unreadable(r) or ("memory pressure is %s" % PRESSURE[r["pressure"]] if r["pressure"] != 1 else None) or
            ("the computer is already warm (thermal level %d)" % r["thermal"] if r["thermal"] > 0 else None) or
            ("only %.0f GiB of disk is free; %d GiB are needed" % (r["free"] / GIB, START_FREE // GIB) if r["free"] < START_FREE else None) or
            ("swap use is %.1f GiB; the limit to start is %.1f" % (r["swap"] / GIB, max_swap / GIB) if max_swap is not None and r["swap"] > max_swap else None))


def stop_problem(r, base, thermal=STOP_THERMAL, growth=SWAP_GROWTH):
    """Why running work must stop, or None. `base` holds the readings at the start."""
    return (_unreadable(r) or ("memory pressure became %s" % PRESSURE[r["pressure"]] if r["pressure"] != 1 else None) or
            ("thermal level reached %d" % r["thermal"] if r["thermal"] >= thermal else None) or
            ("swap grew by more than %.0f GiB" % (growth / GIB) if r["swap"] - base["swap"] > growth else None) or
            ("less than %d GiB of disk is free" % (STOP_FREE // GIB) if r["free"] < STOP_FREE else None))


class Guard:
    """The stop record of one piece of heavy work, and its readings every `every` seconds between start() and close().

    Resource problems, lost readings and a founder cancel all end in stop(): the first reason is kept in `why`/`kind` and `on_stop` is
    called once. A reading, a stop and the publication step hold the same lock, so none of them can fall between the parts of another. A
    reading holds it for at most MAX_GAP_S, also when it never comes back. `last` is the end of the last good reading.
    """

    def __init__(self, read, on_stop=None, every=EVERY_S):
        self.read, self.on_stop, self.every = read, on_stop, every
        self.why, self.kind, self.samples, self.peak = None, None, 0, {}
        self.base, self._end, self._t = None, threading.Event(), None
        self.lock, self.last, self.published, self.unsent = threading.RLock(), None, False, None

    def start(self, base):
        self.base, self.last = base, time.monotonic()
        self._t = threading.Thread(target=self._loop, daemon=True)
        self._t.start()
        return self

    def _loop(self):
        while not self._end.wait(self.every):
            self.check()

    def stop(self, why, kind="resource"):
        """Ask for an end. False: too late, the result is already published."""
        with self.lock:
            if self.published:
                return False
            if not self.why:
                self.why, self.kind = why, kind
                if self.on_stop:
                    try:
                        self.on_stop(why)
                    except Exception as e:  # noqa: BLE001 - the stop stands even when the request to Resolve could not be left
                        self.unsent = type(e).__name__
            return True

    def age(self):
        return 0.0 if self.last is None else time.monotonic() - self.last

    def still_fresh(self):
        """RG2: asked inside the publication step, right before the commit."""
        if self.age() > MAX_GAP_S:
            raise Stopped("publishing took too long: no resource reading for %.0f s" % self.age())

    def check(self):
        with self.lock:
            r, why, left = {}, None, MAX_GAP_S - self.age()
            if left > 0:
                try:
                    r = timed(self.read, left)
                    why = stop_problem(r, self.base)
                except Stalled:
                    pass  # named below, as any other gap
                except Exception as e:  # noqa: BLE001 - a guard that cannot read must stop the work, not die quietly
                    why = "resource readings failed (%s)" % type(e).__name__
            if not why and (not r or self.age() > MAX_GAP_S):  # RG1: measured after the reading, so its own time counts
                why = "no resource reading for %.0f s" % max(self.age(), MAX_GAP_S)
            if not why:
                self.last = time.monotonic()
            self.samples += 1
            for k in ("pressure", "thermal", "swap"):
                if r.get(k) is not None:
                    self.peak[k] = max(self.peak.get(k, 0), r[k])
            if r.get("free") is not None:
                self.peak["free_min"] = min(self.peak.get("free_min", r["free"]), r["free"])
            if why:
                self.stop(why)
            return self.why

    @contextlib.contextmanager
    def publishing(self):
        """RS2: the step that makes a result real. Starts with one more reading; refuses when anything asked for a stop before it."""
        with self.lock:
            self.check()
            if self.why:
                raise Stopped(self.why)
            yield
            self.published = True

    def close(self):
        self._end.set()
        if self._t:
            self._t.join(5)
        return self.report()

    def report(self):
        return {"stopped": self.why, "kind": self.kind, "samples": self.samples, "every_s": self.every, "start": self.base, "peak": dict(self.peak),
                **({"stop_request_failed": self.unsent} if self.unsent else {})}
