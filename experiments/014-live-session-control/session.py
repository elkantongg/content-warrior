"""F4-B.1R SC2-SC4, F4-B.1R.1 SL1-SL6: the ledger and deadline of one live session with the founder, and a watch for work that Content Warrior cannot see.

A session is a folder with one append-only file, `ledger.jsonl`. The clock runs from opening to closing, through founder time, pauses, other
programs and restarts of this script. Nothing here contacts Resolve, ends a program or changes a file of the founder. It cannot stop the
founder or Resolve either: it refuses the next step and says so. Checks and entries are one step under a file lock (`ledger.lock`).

  python3 session.py open <folder> <minutes>                 python3 session.py status <folder>
  python3 session.py watch <folder> <what the founder does>  python3 session.py close <folder> <why>
  python3 session.py resume <new folder> <minutes> <earlier folder> <the founder's words>

A driver uses Session.step(name, budget_s) around every step.
"""
import contextlib
import fcntl
import hashlib
import json
import os
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cw import resources as rs  # noqa: E402

LIMIT_S, EVERY_S, GAP_S = 90 * 60, 5.0, 10.0


class Refused(Exception):
    """The session does not allow this. Nothing was started."""


def steady():
    """Seconds that go on counting while the computer sleeps and that setting the clock does not change; None where the system has no such clock."""
    c = getattr(time, "CLOCK_MONOTONIC_RAW", None)
    return time.clock_gettime(c) if c is not None else None


class Session:
    def __init__(self, folder, clock=time.time, read=None, sleep=time.sleep, mono=steady):
        self.dir, self.clock, self.sleep, self.mono = Path(folder), clock, sleep, mono
        self.file, self.read = self.dir / "ledger.jsonl", read or (lambda: rs.readings(self.dir))
        self._held = 0

    # ---- ledger
    @contextlib.contextmanager
    def _lock(self):
        """SL1: one process at a time between a check and the entry that follows from it. The system frees the lock when a process dies. A Session
        object belongs to one thread; another thread or process uses its own object."""
        if self._held:
            self._held += 1
            try:
                yield
            finally:
                self._held -= 1
            return
        try:
            fd = os.open(self.dir / "ledger.lock", os.O_CREAT | os.O_RDWR, 0o600)
        except FileNotFoundError:
            raise Refused("no session in this folder")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            self._held = 1
            try:
                yield
            finally:
                self._held = 0
        finally:
            os.close(fd)

    def events(self):
        try:
            with self._lock():  # never while another process is writing a line
                return [json.loads(x) for x in self.file.read_text().splitlines()]
        except FileNotFoundError:
            raise Refused("no session in this folder")
        except ValueError:
            raise Refused("the ledger cannot be read: the session is closed")

    def _add(self, kind, **kw):
        with self._lock(), open(self.file, "a") as f:
            f.write(json.dumps({"t": self.clock(), "m": self.mono() if self.mono else None, "kind": kind, **kw}) + "\n")
            f.flush()
            os.fsync(f.fileno())

    @classmethod
    def open(cls, folder, limit_s=LIMIT_S, earlier=None, **kw):
        s = cls(folder, **kw)
        if isinstance(limit_s, bool) or not isinstance(limit_s, (int, float)) or not 0 < limit_s <= LIMIT_S:
            raise Refused("a session lasts at most %d minutes" % (LIMIT_S // 60))
        s.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        with s._lock():
            if s.file.exists():
                raise Refused("this folder already holds a session; it is never reused")
            r = s._ready()
            s._add("open", id=uuid.uuid4().hex, limit_s=limit_s, readings=r, **(earlier or {}))
        return s

    @classmethod
    def resume(cls, folder, earlier, words, limit_s=LIMIT_S, **kw):
        """SC3, SL3: a new session that goes on from a closed one. It has its own clock and knows every step that was ever tried."""
        old = cls(earlier, **kw)
        if Path(folder).resolve() == old.dir.resolve():
            raise Refused("a session goes on in a new folder")
        with old._lock():
            st = old.status()
            if not st["closed"]:
                raise Refused("the earlier session is still open")
            if st["open_step"]:
                raise Refused("step %s was started and never ended: check its state and settle it first" % st["open_step"])
            if st["resumed_by"]:
                raise Refused("the earlier session was already resumed")
            if not isinstance(words, str) or not words.strip():
                raise Refused("the founder's words that allow this are needed")
            old.close(st["closed"])  # a session that only ran out is closed in writing before another follows it
            tag = uuid.uuid4().hex
            old._add("resumed", by=tag)  # first: if the script dies here, nobody can resume this session a second time
            try:
                return cls.open(folder, limit_s, earlier={"earlier": hashlib.sha256(old.file.read_bytes()).hexdigest(), "resumes": tag, "words": words.strip(),
                                                          "done": st["done"], "attempts": st["attempts"]}, **kw)
            except Exception:
                f = Path(folder) / "ledger.jsonl"
                if not (f.exists() and tag in f.read_text()):  # refused, nothing written: the old session may be resumed later
                    old._add("not_resumed", by=tag)
                raise

    def status(self):
        ev = self.events()
        if not ev or ev[0]["kind"] != "open":
            raise Refused("the ledger does not begin with an opened session")
        t0, now, limit = ev[0]["t"], self.clock(), ev[0]["limit_s"]
        seq = [(e["t"], e.get("m")) for e in ev] + [(now, self.mono() if self.mono else None)]
        back = any(b[0] < a[0] - 1 for a, b in zip(seq, seq[1:]))  # 1 s: a driver and a watch write at the same time
        # SL5: steady time that went on while the wall clock did not. After a restart the steady clock begins again and says nothing.
        back = back or any(None not in (a[1], b[1]) and b[1] >= a[1] and (b[1] - a[1]) - (b[0] - a[0]) > 2 for a, b in zip(seq, seq[1:]))
        done, running = list(ev[0].get("done", [])), None
        attempts = [dict(a) for a in ev[0].get("attempts", [])]
        resumed = None
        for e in ev:
            if e["kind"] == "step":
                running = e["name"]
                attempts.append({"name": e["name"], "session": ev[0].get("id"), "result": "never ended"})
            elif e["kind"] in ("step_end", "settled"):
                running = None
                attempts[-1]["result"] = "settled" if e["kind"] == "settled" else "done" if e["ok"] else "failed"
                if e["kind"] == "settled" or e["ok"]:
                    done.append(e["name"])
            elif e["kind"] in ("resumed", "not_resumed"):
                resumed = e["by"] if e["kind"] == "resumed" else None
        end = next((e for e in ev if e["kind"] == "closed"), None)
        closed, now = (end["why"], end["t"]) if end else (None, now)
        if not closed and back:
            closed = "the clock went backwards"
        if not closed and now - t0 >= limit:
            closed = "the deadline has passed"
        return {"closed": closed, "elapsed_s": round(now - t0, 1), "limit_s": limit, "left_s": max(0.0, round(t0 + limit - now, 1)) if not back else 0.0,
                "over_s": round(max(0.0, now - t0 - limit), 1), "open_step": running, "done": done, "left_exact": 0.0 if closed else t0 + limit - now,
                "tried": [a["name"] for a in attempts], "attempts": attempts, "resumed_by": resumed}

    def close(self, why):
        with self._lock():
            if not any(e["kind"] == "closed" for e in self.events()):
                self._add("closed", why=why)

    def _ready(self):
        r, why = rs.to_start(self.read, 2 * rs.GIB)
        if why:
            raise Refused("resources: %s" % why)
        return r

    def _alive(self):
        st = self.status()
        if st["closed"]:
            self.close(st["closed"])
            raise Refused("the session is closed: %s. Going on needs a new session with the founder's words." % st["closed"])
        return st

    # ---- steps
    @contextlib.contextmanager
    def step(self, name, budget_s):
        """One step with its own time budget. It begins only when the whole budget still fits before the deadline."""
        if isinstance(budget_s, bool) or not isinstance(budget_s, (int, float)) or not 0 < budget_s <= LIMIT_S:
            raise Refused("step %s needs a time budget" % name)
        with self._lock():  # SL1, SL2: reading, then the time that is left after it, then the entry
            self._alive()
            r = self._ready()
            st = self._alive()
            if st["open_step"]:
                raise Refused("step %s was started and never ended: check its state and settle it first" % st["open_step"])
            if name in st["tried"] or name in st["done"]:
                raise Refused("step %s already ran; a step runs once, and a new attempt needs its own name" % name)
            if budget_s > st["left_exact"]:
                raise Refused("step %s needs up to %d s; %d s are left. This is the checkpoint to stop at." % (name, budget_s, st["left_s"]))
            t0 = self.clock()
            self._add("step", name=name, budget_s=budget_s, readings=r)
        ok, why, over, shut = False, None, False, None
        try:
            yield self
            ok = True
        except BaseException as e:  # also an interrupt from the keyboard: the step did not end by itself
            why = "%s: %s" % (type(e).__name__, str(e)[:300])
            raise
        finally:  # a killed script leaves no end: the step then stays open
            with self._lock():
                took, st = self.clock() - t0, self.status()
                over = took > budget_s or st["elapsed_s"] > st["limit_s"] or took < 0
                shut = st["closed"] if not over else None  # SL4: a watch or a person closed the session while the step ran
                self._add("step_end", name=name, ok=ok and not over and not shut, took_s=round(took, 1), overrun=over, error=why or (shut and "the session was closed during it: %s" % shut))
                if over:
                    self.close("step %s ran past its time" % name)
                elif shut:
                    self.close(shut)
        if over:
            raise Refused("step %s ended after its time: recorded as overrun, the session is closed" % name)
        if shut:
            raise Refused("the session was closed while step %s ran: %s. The step does not count as done" % (name, shut))

    def settle(self, name, found):
        """Someone looked at what an interrupted step left behind and wrote it down. The step does not run again."""
        with self._lock():
            if self.status()["open_step"] != name:
                raise Refused("step %s is not open" % name)
            if not isinstance(found, str) or not found.strip():
                raise Refused("what was found must be written down")
            self._add("settled", name=name, found=found.strip())

    # ---- watch
    def watch(self, what, stop=lambda: False, say=print):
        """SC4: readings every 5 s while the founder works in Resolve. Ends by itself at the deadline, at a problem or when `stop()` is true.
        SL4: every other end than by the person closes the session, with the reason."""
        with self._lock():
            self._alive()
            base = self._ready()
            self._alive()
            w = uuid.uuid4().hex[:12]
            self._add("watch", what=what, readings=base, watch=w)
        why, by, last = None, None, self.clock()
        try:
            while not stop():
                self.sleep(min(EVERY_S, max(0.1, self.status()["left_exact"])))
                r, bad = {}, None
                try:
                    r = rs.timed(self.read)
                    bad = rs.stop_problem(r, base)
                except rs.Stalled as e:
                    bad = str(e)
                except Exception as e:  # noqa: BLE001
                    bad = "resource readings failed (%s)" % type(e).__name__
                st, now = self.status(), self.clock()  # after the reading: its own time counts
                gap = now - last
                why = st["closed"] or bad or ("nothing was read for %d s" % gap if gap > GAP_S else None)
                if r:
                    self._add("reading", watch=w, gap_s=round(gap, 1), **{k: r.get(k) for k in ("pressure", "thermal", "swap", "free")})
                last = now
                if why:
                    break
            by = "the watch" if why else "the person"
        except KeyboardInterrupt:
            by = "the person"
        except Exception as e:  # noqa: BLE001 - a watch that breaks must not look like one that ended well
            why, by = "the watch itself failed (%s)" % type(e).__name__, "an error"
        finally:
            try:
                self._add("watch_end", watch=w, why=why, by=by or "an interrupt")
            except Exception as e:  # noqa: BLE001 - e.g. a full disk: said below; the ledger then shows a watch without an end
                why = why or "the end of the watch could not be written (%s)" % type(e).__name__
        if why:
            say("STOP. %s. Pause playback and leave Resolve as it is. Nothing was stopped for you." % why)
            self.close(why)
        return why

    def coverage(self):
        """What part of the session had readings. This is about the whole computer, never about what Resolve did."""
        ev, st = self.events(), self.status()
        t0 = ev[0]["t"]
        end = max(t0, next((e["t"] for e in ev if e["kind"] == "closed"), self.clock()))
        last, n, seen, ends = {}, 0, [], []
        for e in ev:
            w = e.get("watch") if e["kind"] in ("watch", "reading", "watch_end") else None
            if e["kind"] == "watch":
                last[w] = e["t"]
            elif e["kind"] == "reading" and w in last:
                if 0 <= e["t"] - last[w] <= GAP_S:
                    seen.append([last[w], min(e["t"], end)])
                last[w], n = e["t"], n + 1
            elif e["kind"] == "watch_end":
                last.pop(w, None)  # the time after the last reading was not read
                ends.append({"at_s": round(e["t"] - t0, 1), "by": e.get("by"), "why": e.get("why")})
        ends += [{"at_s": None, "by": "unknown: no end was recorded", "why": None} for _ in last]
        covered = []  # SL6: parallel watches count once
        for a, b in sorted(x for x in seen if x[1] > x[0]):
            if covered and a <= covered[-1][1]:
                covered[-1][1] = max(covered[-1][1], b)
            else:
                covered.append([a, b])
        holes, at = [], t0
        for a, b in covered + [[end, end]]:
            if a > at:
                holes.append([round(at - t0, 1), round(a - t0, 1)])
            at = max(at, b)
        watched, total = sum(b - a for a, b in covered), end - t0
        return {"passed_s": round(total, 1), "watched_s": round(watched, 1), "not_watched_s": round(total - watched, 1), "not_watched": holes, "readings": n, "watches_ended": ends,
                "limit_s": st["limit_s"], "over_s": round(max(0.0, total - st["limit_s"]), 1),
                "text": "Readings cover %d of %d s. They describe the computer, not Resolve, and say nothing about the rest." % (watched, total)}


def main(a):
    if len(a) == 3 and a[0] == "open":
        s = Session.open(a[1], float(a[2]) * 60)
    elif len(a) == 5 and a[0] == "resume":
        s = Session.resume(a[1], a[3], a[4], float(a[2]) * 60)
    elif len(a) == 2 and a[0] == "status":
        s = Session(a[1])
    elif len(a) == 3 and a[0] == "watch":
        s = Session(a[1])
        s.watch(a[2])
    elif len(a) == 3 and a[0] == "close":
        s = Session(a[1])
        s.close(a[2])
    else:
        sys.exit(__doc__)
    print(json.dumps({**s.status(), "coverage": s.coverage()}, indent=1))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Refused as e:
        sys.exit("REFUSED: %s" % e)
