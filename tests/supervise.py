"""One supervised test process with a bounded end (docs/F4C_FINAL_ACCEPTANCE.md R4-R6). Used by run_targeted.py and run_regression.py. Not a test.

The child is started in its own session. What belongs to it: the child itself, everything below it, everything in its process group, and everything
seen below it earlier, recognised by process id and start time. Only these are ever signalled, one exact process id at a time, with the process list
read right before. The child is not reaped before the end, so its id cannot pass to another program meanwhile.

A second small process, the guard, waits on a pipe from the monitor. When the monitor dies or says nothing for SILENCE seconds, the guard ends the
child the same way. It does nothing else and reads nothing while the monitor is well.

Not covered: a process that leaves the group and loses its parent between two listings is not recognised; a process blocked inside the system cannot
be ended by anyone and is named as left.
"""
import contextlib
import json
import os
import select
import signal
import subprocess
import sys
import time
from collections import namedtuple
from pathlib import Path

NEVER = {"resolve", "ollama", "fuscript"}  # by program name: named in the record, never signalled
SHARED = ("/googleupdater/", "/googlesoftwareupdate/")  # parts of a path: started by a test's Chrome, but serving the founder's Chrome too. Never signalled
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


class Own:
    """The processes of one child. `seen`: {pid: start time}."""

    def __init__(self, pid, rows, seen=None):
        self.pid, self.seen, self.refused = pid, dict(seen or {}), {}
        self.start = self.seen.get(pid) or (rows[pid].start if pid in rows else None)
        if self.start:
            self.seen[pid] = self.start

    def look(self, rows):
        """{pid: Row} of those that still run, the child included."""
        mine = {k for k, s in self.seen.items() if k in rows and rows[k].start == s}
        group = self.pid in mine  # an unreaped child keeps its id, and with it its group's
        while True:
            more = {k for k, r in rows.items() if k not in mine and (r.ppid in mine or (group and r.pgid == self.pid))}
            if not more:
                break
            mine |= more
        mine -= {0, 1, os.getpid()}
        self.seen.update({k: rows[k].start for k in mine})
        return {k: rows[k] for k in mine if not rows[k].state.startswith("Z")}

    def signal(self, pid, sig):
        """One signal to one process that was in the list just read."""
        try:
            os.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass


def clean(own, keep_child=False, list_=listing, soft=SOFT, hard=HARD):
    """Ends what is left of `own`: a request, then the end, then a check. Takes at most about `soft` + `hard` seconds and two listings more."""
    out, told = {"ended": [], "left": [], "spared": [], "checked": False}, {}
    t0, spared = time.monotonic(), {}
    while True:
        try:
            rows = list_()
            if keep_child and own.pid in rows:  # not reaped yet: this id can only be our child's
                own.seen[own.pid] = rows[own.pid].start
            left = own.look(rows)
        except Exception as e:  # noqa: BLE001 - without the list nothing can be recognised, so nothing is signalled
            if time.monotonic() - t0 < soft:
                time.sleep(0.5)
                continue
            return {**out, "ended": [x[1] for x in told.values()], "why": "the process list could not be read (%s)" % type(e).__name__}
        if keep_child:
            left.pop(own.pid, None)
        for k in [k for k, x in left.items() if any(part in x.name.lower() for part in SHARED)]:
            spared[k] = "%d %s" % (k, left.pop(k).name)
        waited = time.monotonic() - t0
        if not left or waited > soft + hard:
            return {"ended": [x[1] for k, x in told.items() if k not in left], "left": ["%d %s" % (k, r.name) for k, r in left.items()], "spared": list(spared.values()), "checked": True}
        sig = TERM if waited <= soft else KILL
        for k, r in left.items():
            if short(r.name) in NEVER:
                continue
            if k not in told or told[k][0] != sig:
                own.signal(k, sig)
                told[k] = (sig, "%d %s" % (k, r.name))
        if all(short(r.name) in NEVER for r in left.values()):
            return {"ended": [x[1] for k, x in told.items() if k not in left], "left": ["%d %s" % (k, r.name) for k, r in left.items()], "spared": list(spared.values()), "checked": True}
        time.sleep(0.2)


class Guard:
    """The other end of the pipe. Told: the child, what was seen below it, a sign of life, and the end."""

    def __init__(self, report, silence, steps):
        r, w = os.pipe()
        os.set_blocking(w, False)  # a guard that does not read is a failed monitor, not a waiting one
        self.w, self.report = w, Path(report)
        try:
            self.p = subprocess.Popen([sys.executable, __file__, "guard", str(report), str(silence), json.dumps([[int(s), t] for s, t in steps])], stdin=r, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      start_new_session=True)
        finally:
            os.close(r)

    def tell(self, **x):
        b = (json.dumps(x) + "\n").encode()
        if os.write(self.w, b) != len(b):
            raise OSError("the guard does not read")

    def close(self, done):
        """`done` only after a complete ending; otherwise the guard takes over when the pipe closes."""
        if done:
            with contextlib.suppress(OSError):
                self.tell(done=True)
        os.close(self.w)
        if not done:
            return
        try:
            self.p.wait(5)
        except subprocess.TimeoutExpired:
            self.p.kill()  # our own child, not reaped yet
            self.p.wait(5)


def guard(report, silence, steps):
    """Runs in its own process. Blocks on the pipe; acts only when the monitor is gone or silent."""
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, signal.SIG_IGN)
    buf, pid, seen, why = b"", None, {}, None
    while not why:
        ready, _, _ = select.select([0], [], [], silence)
        chunk = os.read(0, 1 << 16) if ready else None
        if chunk is None:
            why = "the monitor was silent for %.0f s" % silence
        elif not chunk:
            why = "the monitor is gone"
        else:
            *lines, buf = (buf + chunk).split(b"\n")
            for x in map(json.loads, lines):
                if x.get("done"):
                    return
                pid = x.get("child", pid)
                seen.update({int(k): v for k, v in x.get("seen", {}).items()})
    if pid is None:
        return
    out = {"why": why, "child": pid}
    try:
        own = Own(pid, listing(), seen)
        for sig, wait in steps:
            if pid not in own.look(listing()):
                break
            own.signal(pid, sig)
            end = time.monotonic() + wait
            while time.monotonic() < end and pid in own.look(listing()):
                time.sleep(0.25)
        out.update(clean(own))
    except Exception as e:  # noqa: BLE001 - recorded; there is nobody left to tell
        out["failed"] = "%s: %s" % (type(e).__name__, e)
    Path(report).write_text(json.dumps(out, indent=1))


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

    p = g = own = None
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        old[s] = signal.signal(s, on)
    try:
        try:
            g = Guard(guard_report, silence, guard_steps)
            with open(output, "w") as o:
                p = subprocess.Popen(cmd, cwd=cwd, stdout=o, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, env=env)
            own = Own(p.pid, {})
            g.tell(child=p.pid)
            rows = list_()
            own = Own(p.pid, rows)
            g.tell(seen=own.seen)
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
        if p:
            d["ending"] = _end(p, own, d, g, stop_file, grace, steps, list_, take, record, soft)
            try:
                d["exit"] = p.wait(0.5)
            except subprocess.TimeoutExpired:
                d["exit"] = None
    finally:
        if g:
            g.close(done=not p or d["ending"] is not None)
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
    return {"sent": sent, "child_ended": gone(p), **c}


def complete(d):
    """May anything else start after this one?"""
    e = d["ending"]
    return bool(not d["why"] and e and e["child_ended"] and e["checked"] and not e["left"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["guard"]:
        guard(sys.argv[2], float(sys.argv[3]), [(signal.Signals(s), t) for s, t in json.loads(sys.argv[4])])
    else:
        sys.exit(__doc__)
