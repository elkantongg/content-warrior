"""One supervised test process with a bounded, checked end (docs/F4C_FINAL_ACCEPTANCE.md R5, R6 and Closeout O-R1 to O-R4). Used by run_targeted.py and
run_regression.py. Not a test.

Being below the child is not ownership: a browser started by a test may start programs that serve the founder too. A process is ended only when
it is reached through owned processes (or was left behind in the child's group, or was owned before), still has the same id and start time, and its
program file, asked from the system right before the signal, is one that the tests start. Everything else is spared, with what is below it, and
reported. The child is not reaped before the end, so its id, and its group's, cannot pass to another program meanwhile.

A second small process, the watchdog, waits on a pipe from the monitor. The child is held back until the watchdog has confirmed that it knows it.
When the monitor dies, says nothing for SILENCE seconds or could not finish the ending, the watchdog ends the child under the same rules.

This is not isolation. Not covered: a process that leaves the group and loses its parent between two listings is not seen; between the last check
and the signal a few microseconds remain; a process blocked inside the system cannot be ended by anyone. What is known of these is reported.
"""
import contextlib
import ctypes
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections import namedtuple
from pathlib import Path

NEVER = {"resolve", "ollama", "fuscript"}  # by program name: named in the record, never signalled
INT, TERM, KILL = signal.SIGINT, signal.SIGTERM, signal.SIGKILL
STEPS = ((INT, 10.0), (INT, 10.0), (TERM, 5.0), (KILL, 5.0))  # what the child gets, and how long it may take afterwards
GUARD_STEPS = ((INT, 5.0), (TERM, 5.0), (KILL, 5.0))
SOFT, HARD = 3.0, 5.0  # what is left below it: a request, then the end
SILENCE = 45.0  # longer than one reading, one listing and one record together may take
Row = namedtuple("Row", "ppid pgid state start name")


def listing(limit=5):
    """{pid: Row} of all processes. Raises when it cannot be read."""
    p = subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,pgid=,state=,lstart=,comm="], capture_output=True, text=True, timeout=limit, env={"LC_ALL": "C", "PATH": "/bin:/usr/bin"})
    rows = {}
    for x in p.stdout.splitlines():
        r = x.split(None, 9)
        rows[int(r[0])] = Row(int(r[1]), int(r[2]), r[3], " ".join(r[4:9]), r[9] if len(r) > 9 else "")
    if p.returncode or os.getpid() not in rows:
        raise RuntimeError("the process list could not be read")
    return rows


def short(name):
    return name.rsplit("/", 1)[-1].strip().lower()


# ---------------------------------------------------------------- what a process is (system calls only)
Facts = namedtuple("Facts", "exe argv start")  # program file, arguments, start in whole seconds
LIB = ctypes.CDLL(None)


def facts(pid):
    """What the system says about one process now, or None: gone, or not to be read."""
    path, info = ctypes.create_string_buffer(4096), ctypes.create_string_buffer(136)
    if LIB.proc_pidpath(pid, path, 4096) <= 0 or LIB.proc_pidinfo(pid, 3, ctypes.c_uint64(0), info, 136) != 136:  # PROC_PIDTBSDINFO
        return None
    start = int.from_bytes(info.raw[120:128], "little")
    mib, size = (ctypes.c_int * 3)(1, 49, pid), ctypes.c_size_t(1 << 20)  # KERN_PROCARGS2
    buf, argv = ctypes.create_string_buffer(1 << 20), []
    if LIB.sysctl(mib, 3, buf, ctypes.byref(size), None, ctypes.c_size_t(0)) == 0 and size.value > 4:
        n, rest = int.from_bytes(buf.raw[:4], "little"), buf.raw[4:size.value]
        argv = [x.decode(errors="replace") for x in rest[rest.index(b"\0"):].lstrip(b"\0").split(b"\0")[:n]] if b"\0" in rest else []
    return Facts(os.fsdecode(path.value), argv, start)


def tools():
    """The program files that the tests start, besides the browser."""
    me, found = facts(os.getpid()), {os.path.realpath(sys.executable)}
    for x in ("ffmpeg", "ffprobe"):
        if shutil.which(x):
            found.add(os.path.realpath(shutil.which(x)))
    return found | ({os.path.realpath(me.exe)} if me else set())


TOOLS = tools()
CHROME = "/Applications/Google Chrome.app/Contents/"
PLACES = ("/System/", "/usr/libexec/", "/usr/sbin/", "/sbin/", "/Library/", os.path.join(os.path.expanduser("~"), "Library") + "/")  # where services and shared helpers live


def private_profile(argv):
    """Does this browser process name a profile in the temporary folder? The founder's profile never lies there."""
    tmp = os.path.realpath(tempfile.gettempdir()) + os.sep
    return any(os.path.realpath(x.split("=", 1)[1]).startswith(tmp) for x in argv if x.startswith(("--user-data-dir=", "--database=", "--metrics-dir=")))


def kind(name, f, parent=None):
    """"owned", "shared", "founder" or "unknown", from the program file and, for the browser, its profile. `parent`: program file of an owned parent."""
    if short(name) in NEVER or (f and short(f.exe) in NEVER):
        return "founder"
    if not f:
        return "unknown"
    exe = os.path.realpath(f.exe)
    if exe in TOOLS:
        return "owned"
    if exe == CHROME + "MacOS/Google Chrome":
        return "owned" if private_profile(f.argv) else "unknown"
    if exe.startswith(CHROME) and "/Helpers/" in exe and (short(exe).startswith("google chrome helper") or short(exe) == "chrome_crashpad_handler"):
        return "owned" if private_profile(f.argv) or parent == CHROME + "MacOS/Google Chrome" else "unknown"
    return "shared" if exe.startswith(PLACES) else "unknown"


def seconds(start):
    return int(time.mktime(time.strptime(start, "%a %b %d %H:%M:%S %Y")))


def exists(pid):
    try:
        os.kill(pid, 0)  # asks only; nothing is sent
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


class Own:
    """The processes of one child. `seen`: {pid: start time} of what was owned, `other`: {pid: (start time, kind)} of what was spared."""

    def __init__(self, pid, rows, seen=None, ask=None):
        self.pid, self.seen, self.other, self.ask = pid, dict(seen or {}), {}, ask or facts
        if pid in rows and pid not in self.seen:
            self.seen[pid] = rows[pid].start

    def look(self, rows):
        """{pid: Row} of the owned ones that still run, the child included. Everything else found below it goes to `other`."""
        mine = {k for k, s in self.seen.items() if k in rows and rows[k].start == s}
        other = {k: x for k, x in self.other.items() if k in rows and rows[k].start == x[0]}
        for k in mine - {self.pid}:  # the same process may run another program by now
            f = self.ask(k)
            if f and (what := kind(rows[k].name, f, CHROME + "MacOS/Google Chrome")) != "owned":
                mine = mine - {k}
                self.seen.pop(k)
                other[k] = (rows[k].start, what)
        group, exe = self.pid in mine, {}  # an unreaped child keeps its id, and with it its group's
        ended = set()  # between the list and the question
        while True:
            new = [k for k, r in rows.items() if k not in mine and k not in other and k not in ended and k > 1 and k != os.getpid() and not r.state.startswith("Z")
                   and (r.ppid in mine or r.ppid in other or (group and r.pgid == self.pid))]
            if not new:
                break
            for k in new:
                r = rows[k]
                if r.ppid in other:  # whoever started it is not ours, so neither is this
                    other[k] = (r.start, other[r.ppid][1])
                    continue
                if r.ppid in mine and r.ppid not in exe:
                    p = self.ask(r.ppid)
                    exe[r.ppid] = p and os.path.realpath(p.exe)
                f = self.ask(k)
                if not f and not exists(k):
                    ended.add(k)
                    continue
                what = kind(r.name, f, exe.get(r.ppid))
                if what == "owned":
                    mine.add(k)
                else:
                    other[k] = (r.start, what)
        self.seen.update({k: rows[k].start for k in mine})
        self.other = {k: x for k, x in other.items() if not rows[k].state.startswith("Z")}
        return {k: rows[k] for k in mine if not rows[k].state.startswith("Z")}

    def signal(self, pid, sig, row):
        """One signal to one process, after asking the system once more what it is. False: it is no longer what was found, so nothing was sent."""
        f = self.ask(pid)
        if not f or f.start != seconds(row.start):
            return False
        if pid != self.pid and kind(row.name, f, CHROME + "MacOS/Google Chrome") != "owned":  # a helper was judged by its parent when it was found
            self.seen.pop(pid, None)
            self.other[pid] = (row.start, kind(row.name, f))
            return False
        try:
            os.kill(pid, sig)
            return True
        except (ProcessLookupError, PermissionError):
            return False

    def spared(self, rows):
        return [{"pid": k, "program": rows[k].name, "kind": x[1]} for k, x in self.other.items() if k in rows]


def clean(own, keep_child=False, list_=listing, soft=SOFT, hard=HARD):
    """Ends what is left of `own`: a request, then the end, then a check. At most about `soft` + `hard` seconds and two listings more.
    `checked`: two lists in a row were read and showed nothing owned. Without that nothing is claimed."""
    told, clear, t0 = {}, 0, time.monotonic()
    out = lambda left, rows, **k: {"ended": [x[1] for p, x in told.items() if p not in left], "left": ["%d %s" % (p, r.name) for p, r in left.items()], "spared": own.spared(rows), "checked": False, **k}  # noqa: E731
    left = rows = {}
    while True:
        waited = time.monotonic() - t0
        try:
            rows = list_()
            if keep_child and own.pid in rows:  # not reaped yet: this id can only be our child's
                own.seen[own.pid] = rows[own.pid].start
            left = own.look(rows)
        except Exception as e:  # noqa: BLE001 - without the list nothing can be recognised, so nothing is signalled
            clear = 0
            if waited < soft:
                time.sleep(0.5)
                continue
            return out(left, rows, why="the process list could not be read (%s)" % type(e).__name__)
        if keep_child:
            left.pop(own.pid, None)
        doubtful = any(x["kind"] != "shared" for x in own.spared(rows))
        clear = 0 if left or (doubtful and waited < soft) else clear + 1  # what is not ours gets the same time to end by itself
        if clear == 2:
            return out(left, rows, checked=True)
        if waited > soft + hard:
            return out(left, rows, why="owned processes were still running" if left else "the end was not confirmed in time")
        sig = TERM if waited <= soft else KILL
        for k, r in left.items():
            if (k not in told or told[k][0] != sig) and own.signal(k, sig, r):
                told[k] = (sig, "%d %s" % (k, r.name))
        time.sleep(0.2)


class Guard:
    """The monitor's side of the watchdog. Told: the child, what was owned below it, a sign of life, and the end."""

    def __init__(self, report, silence, steps):
        r, w = os.pipe()
        os.set_blocking(w, False)  # a watchdog that does not read is a failed monitor, not a waiting one
        self.w, self.report = w, Path(report)
        try:
            self.p = subprocess.Popen([sys.executable, __file__, "guard", str(report), str(silence), json.dumps([[int(s), t] for s, t in steps])], stdin=r, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      start_new_session=True)
        except BaseException:
            os.close(w)
            raise
        finally:
            os.close(r)

    def confirm(self, what, limit=10.0):
        """Waits for one line from the watchdog."""
        ready, _, _ = select.select([self.p.stdout], [], [], limit)
        if not ready or os.read(self.p.stdout.fileno(), 64).decode().strip() != what:
            raise RuntimeError("the watchdog did not confirm: %s" % what)

    def tell(self, **x):
        b = (json.dumps(x) + "\n").encode()
        if os.write(self.w, b) != len(b):
            raise OSError("the watchdog does not read")

    def close(self, done, limit=0.0):
        """`done`: nothing owned can be left. Otherwise the watchdog takes over when the pipe closes, and its report is awaited for `limit` seconds."""
        if done:
            with contextlib.suppress(OSError):
                self.tell(done=True)
        os.close(self.w)
        self.p.stdout.close()
        try:
            self.p.wait(5 if done else limit)
        except subprocess.TimeoutExpired:
            if not done:
                return {"why": "the watchdog was still working"}
            self.p.kill()  # our own child, not reaped yet
            self.p.wait(5)
        if not done:
            try:
                return json.loads(self.report.read_text())
            except (OSError, ValueError):
                return {"why": "the watchdog left no report"}


def guard(report, silence, steps):
    """Runs in its own process. Blocks on the pipe; acts only when the monitor is gone or silent, or gave up."""
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, signal.SIG_IGN)
    say = lambda x: os.write(1, (x + "\n").encode())  # noqa: E731
    buf, pid, seen, why = b"", None, {}, None
    say("ready")
    while not why:
        ready, _, _ = select.select([0], [], [], silence)
        chunk = os.read(0, 1 << 16) if ready else None
        if chunk is None:
            why = "the monitor was silent for %.0f s" % silence
        elif not chunk:
            why = "the monitor is gone or could not finish"
        else:
            *lines, buf = (buf + chunk).split(b"\n")
            for x in map(json.loads, lines):
                if x.get("done"):
                    return
                seen.update({int(k): v for k, v in x.get("seen", {}).items()})
                if "child" in x:
                    pid = x["child"]
                    with contextlib.suppress(Exception):  # no confirmation: the monitor stops and the child is never released
                        seen[pid] = listing()[pid].start
                        say("registered")
    if pid is None:
        return
    out = {"why": why, "child": pid, "checked": False}
    try:
        if pid not in seen:
            raise RuntimeError("the child was never recognised")
        own = Own(pid, {}, seen)
        for sig, wait in steps:
            left = own.look(listing())
            if pid not in left:
                break
            own.signal(pid, sig, left[pid])
            end = time.monotonic() + wait
            while time.monotonic() < end and pid in own.look(listing()):
                time.sleep(0.25)
        out.update(clean(own))
    except Exception as e:  # noqa: BLE001 - recorded; there is nobody left to tell
        out["failed"] = "%s: %s" % (type(e).__name__, e)
    t = Path(str(report) + ".new")
    t.write_text(json.dumps(out, indent=1))
    os.replace(t, report)


def hold(fd, cmd):
    """What the child runs first: it waits for the release and becomes the test program, with the same id. Without a release it ends."""
    if os.read(fd, 1) != b"g":
        sys.exit("not released")
    os.close(fd)
    os.execvp(cmd[0], cmd)


class Asked(BaseException):
    """The monitor itself was asked to end."""


def gone(p):
    """Has the child ended? Asked without reaping it."""
    if p.returncode is not None:
        return True
    r = os.waitid(os.P_PID, p.pid, os.WEXITED | os.WNOWAIT | os.WNOHANG)
    return r is not None and r.si_code in (os.CLD_EXITED, os.CLD_KILLED, os.CLD_DUMPED)  # macOS also answers for a suspended one


def wait(p, seconds):
    end = time.monotonic() + seconds
    while not gone(p):
        left = end - time.monotonic()
        if left <= 0:
            return False
        time.sleep(min(0.1, left))
    return True


def run(cmd, cwd, output, read, record, limit_s, guard_report, *, stop_file=None, grace=0.0, every=2.0, gap=10.0, list_every=5, steps=STEPS, silence=SILENCE, guard_steps=GUARD_STEPS,
        list_=listing, env=None, soft=SOFT):
    """Runs `cmd` once. read(limit) -> (values, problem or None), at most `limit` seconds. record(dict) stores one reading.
    Returns {exit, why, seconds, readings, monitor_failed, ending}. `why` is None only when nothing asked for a stop."""
    t0 = last = time.monotonic()
    d = {"exit": None, "why": None, "readings": 0, "monitor_failed": False, "ending": None}
    asked, old = [], {}

    def on(sig, _):
        if not asked:
            asked.append(sig)
            raise Asked("the monitor was asked to end (%s)" % signal.Signals(sig).name)

    def take(limit, **more):
        nonlocal last
        r, bad = read(limit)
        now = time.monotonic()
        d["readings"] += 1
        if not bad and now - last > gap:
            bad = "no reading for %.0f s" % (now - last)
        return r, bad, {"t": time.time(), "gap_s": round(now - last, 2), **more, **r}, now

    p = g = own = go = None
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        old[s] = signal.signal(s, on)
    try:
        try:
            g = Guard(guard_report, silence, guard_steps)
            g.confirm("ready")
            held, go = os.pipe()
            try:
                with open(output, "w") as o:
                    p = subprocess.Popen([sys.executable, __file__, "hold", str(held), *cmd], cwd=cwd, stdout=o, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, env=env, pass_fds=(held,))
            finally:
                os.close(held)
            own = Own(p.pid, {})
            g.tell(child=p.pid)
            g.confirm("registered")
            own = Own(p.pid, list_())
            os.write(go, b"g")  # only now the test program starts
            os.close(go)
            go = None
            while not wait(p, every):
                r, bad, line, last = take(gap)
                if not bad and d["readings"] % list_every == 0:
                    rows = list_()
                    known = set(own.seen)
                    own.look(rows)
                    g.tell(seen={k: s for k, s in own.seen.items() if k not in known})
                    apps = ["%d %s" % (k, x.name) for k, x in rows.items() if short(x.name) in NEVER and not x.state.startswith("Z")]
                    bad = "running: " + "; ".join(apps) if apps else None
                else:
                    g.tell(alive=True)
                if not bad and time.monotonic() - t0 > limit_s:
                    bad = "the time limit of %.0f s was reached" % limit_s
                record({**line, "problem": bad})
                if bad:
                    d["why"] = bad
                    break
            if not d["why"] and g.report.exists():
                d["why"], d["monitor_failed"] = "the guard ended the run: the monitor had been silent", True
            elif not d["why"] and time.monotonic() - last > gap + every:
                d["why"], d["monitor_failed"] = "no reading for %.0f s" % (time.monotonic() - last), True
        except Asked as e:
            d["why"], d["monitor_failed"] = str(e), True
        except Exception as e:  # noqa: BLE001 - a monitor that fails is a stop (R6)
            d["why"], d["monitor_failed"] = "the monitor failed (%s: %s)" % (type(e).__name__, e), True
        asked.append(None)  # from here on the ending itself is bounded, and a further request does not cut it short
        if go is not None:  # not released: it ends by itself when this closes
            os.close(go)
        if p:
            d["ending"] = _end(p, own, d, g, stop_file, grace, steps, list_, take, record, soft)
            try:
                d["exit"] = p.wait(0.5)
            except subprocess.TimeoutExpired:
                d["exit"] = None
    finally:
        if g:
            e = d["ending"]
            left = g.close(done=not p or bool(e and e["child_ended"] and e["checked"]), limit=sum(t for _, t in guard_steps) + SOFT + HARD + 5)
            if left:
                d["watchdog"] = left  # recorded; it never makes the ending a verified one
        for s, h in old.items():
            signal.signal(s, h)
    d["seconds"] = round(time.monotonic() - t0, 1)
    return d


def _end(p, own, d, g, stop_file, grace, steps, list_, take, record, soft):
    sent, reading = [], [True]

    def look():
        """Before the child loses its children: what is below it is recognised while the family is still together."""
        with contextlib.suppress(Exception):
            rows = list_()
            if p.pid in rows:
                own.seen[p.pid] = rows[p.pid].start
            own.look(rows)
            g.tell(seen=own.seen)

    def tick(seconds):
        """Waits for the child; keeps reading every 2 s while that works, never longer than 2 s at a time."""
        end = time.monotonic() + seconds
        while not wait(p, max(0.0, min(2.0, end - time.monotonic()))):
            with contextlib.suppress(OSError, ValueError):
                g and g.tell(alive=True)
            if reading[0]:
                try:
                    record({**take(2.0)[2], "problem": d["why"], "ending": True})
                except Exception as e:  # noqa: BLE001 - the ending goes on without readings
                    reading[0] = False
                    d["readings_lost_while_ending"] = type(e).__name__
            if time.monotonic() >= end:
                return gone(p)
        return True

    if d["why"] and not gone(p):
        look()
        if stop_file:
            try:
                t = Path(str(stop_file) + ".new")
                t.write_text(d["why"])
                os.replace(t, stop_file)  # never seen half written
                tick(grace)
            except OSError:
                pass
        for sig, seconds in steps:
            if gone(p):
                break
            look()
            os.kill(p.pid, sig)  # not reaped yet, so the id is still our child's
            sent.append(signal.Signals(sig).name)
            if sig == KILL:  # a suspended or deaf child ends here
                wait(p, seconds)
            else:
                tick(seconds)
    elif not d["why"]:
        wait(p, 5)
    time.sleep(0 if d["why"] else 0.3)  # browser helpers end a moment after their browser
    c = clean(own, keep_child=True, list_=list_, soft=soft)
    ended = gone(p)
    return {"sent": sent, "child_ended": ended, **c, "verified": ended and c["checked"] and all(x["kind"] == "shared" for x in c["spared"])}


def complete(d):
    """May anything else start after this one? Only after a run that nothing stopped and an ending that was verified."""
    return bool(not d["why"] and not d["monitor_failed"] and d["ending"] and d["ending"]["verified"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["guard"]:
        guard(sys.argv[2], float(sys.argv[3]), [(signal.Signals(s), t) for s, t in json.loads(sys.argv[4])])
    elif sys.argv[1:2] == ["hold"]:
        hold(int(sys.argv[2]), sys.argv[3:])
    else:
        sys.exit(__doc__)
