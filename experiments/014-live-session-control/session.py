"""F4-B.1R SC2-SC4: the ledger and deadline of one live session with the founder, and a watch for work that Content Warrior cannot see.

A session is a folder with one append-only file, `ledger.jsonl`. The clock runs from opening to closing, through founder time, pauses, other
programs and restarts of this script. Nothing here contacts Resolve, ends a program or changes a file of the founder. It cannot stop the
founder or Resolve either: it refuses the next step and says so.

  python3 session.py open <folder> <minutes>                 python3 session.py status <folder>
  python3 session.py watch <folder> <what the founder does>  python3 session.py close <folder> <why>
  python3 session.py resume <new folder> <minutes> <earlier folder> <the founder's words>

A driver uses Session.step(name, budget_s) around every step.
"""
import contextlib
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cw import resources as rs  # noqa: E402

LIMIT_S, EVERY_S, GAP_S = 90 * 60, 5.0, 10.0


class Refused(Exception):
    """The session does not allow this. Nothing was started."""


class Session:
    def __init__(self, folder, clock=time.time, read=None, sleep=time.sleep):
        self.dir, self.clock, self.sleep = Path(folder), clock, sleep
        self.file, self.read = self.dir / "ledger.jsonl", read or (lambda: rs.readings(self.dir))

    # ---- ledger
    def events(self):
        try:
            return [json.loads(x) for x in self.file.read_text().splitlines()]
        except FileNotFoundError:
            raise Refused("no session in this folder")
        except ValueError:
            raise Refused("the ledger cannot be read: the session is closed")

    def _add(self, kind, **kw):
        with open(self.file, "a") as f:
            f.write(json.dumps({"t": self.clock(), "kind": kind, **kw}) + "\n")
            f.flush()
            os.fsync(f.fileno())

    @classmethod
    def open(cls, folder, limit_s=LIMIT_S, earlier=None, **kw):
        s = cls(folder, **kw)
        if isinstance(limit_s, bool) or not isinstance(limit_s, (int, float)) or not 0 < limit_s <= LIMIT_S:
            raise Refused("a session lasts at most %d minutes" % (LIMIT_S // 60))
        s.dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if s.file.exists():
            raise Refused("this folder already holds a session; it is never reused")
        r = s._ready()
        s._add("open", limit_s=limit_s, readings=r, **(earlier or {}))
        return s

    @classmethod
    def resume(cls, folder, earlier, words, limit_s=LIMIT_S, **kw):
        """SC3: a new session that goes on from a closed one. It has its own clock and knows which steps are finished."""
        old = cls(earlier, **kw)
        st = old.status()
        if not st["closed"]:
            raise Refused("the earlier session is still open")
        if st["open_step"]:
            raise Refused("step %s was started and never ended: check its state and settle it first" % st["open_step"])
        if st["resumed_by"]:
            raise Refused("the earlier session was already resumed")
        if not isinstance(words, str) or not words.strip():
            raise Refused("the founder's words that allow this are needed")
        s = cls.open(folder, limit_s, earlier={"earlier": hashlib.sha256(old.file.read_bytes()).hexdigest(), "words": words.strip(), "done": st["done"]}, **kw)
        old._add("resumed", by=hashlib.sha256(s.file.read_bytes()).hexdigest())
        return s

    def status(self):
        ev = self.events()
        if not ev or ev[0]["kind"] != "open":
            raise Refused("the ledger does not begin with an opened session")
        t0, now, limit = ev[0]["t"], self.clock(), ev[0]["limit_s"]
        back = any(b["t"] < a["t"] - 1 for a, b in zip(ev, ev[1:])) or now < ev[-1]["t"] - 1  # 1 s: a driver and a watch write at the same time
        done, running = list(ev[0].get("done", [])), None
        for e in ev:
            if e["kind"] == "step":
                running = e["name"]
            elif e["kind"] in ("step_end", "settled"):
                running = None
                if e["kind"] == "settled" or e["ok"]:
                    done.append(e["name"])
        end = next((e for e in ev if e["kind"] == "closed"), None)
        closed, now = (end["why"], end["t"]) if end else (None, now)
        if not closed and back:
            closed = "the clock went backwards"
        if not closed and now - t0 >= limit:
            closed = "the deadline has passed"
        return {"closed": closed, "elapsed_s": round(now - t0, 1), "limit_s": limit, "left_s": max(0.0, round(t0 + limit - now, 1)) if not back else 0.0,
                "over_s": round(max(0.0, now - t0 - limit), 1), "open_step": running, "done": done,
                "tried": [e["name"] for e in ev if e["kind"] == "step"], "resumed_by": any(e["kind"] == "resumed" for e in ev)}

    def close(self, why):
        if not any(e["kind"] == "closed" for e in self.events()):
            self._add("closed", why=why)

    def _ready(self):
        r = self.read()
        why = rs.start_problem(r, 2 * rs.GIB)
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
        st = self._alive()
        if st["open_step"]:
            raise Refused("step %s was started and never ended: check its state and settle it first" % st["open_step"])
        if name in st["done"] or name in st["tried"]:
            raise Refused("step %s already ran; a step runs once" % name)
        if budget_s <= 0 or budget_s > st["left_s"]:
            raise Refused("step %s needs up to %d s; %d s are left. This is the checkpoint to stop at." % (name, budget_s, st["left_s"]))
        r, t0 = self._ready(), self.clock()
        self._add("step", name=name, budget_s=budget_s, readings=r)
        ok, why = False, None
        try:
            yield self
            ok = True
        except Exception as e:
            why = "%s: %s" % (type(e).__name__, str(e)[:300])
            raise
        finally:  # a killed script leaves no end: the step then stays open
            took = self.clock() - t0
            st = self.status()
            over = took > budget_s or st["elapsed_s"] > st["limit_s"] or took < 0
            self._add("step_end", name=name, ok=ok and not over, took_s=round(took, 1), overrun=over, error=why)
            if over:
                self.close("step %s ran past its time" % name)
        if over:
            raise Refused("step %s ended after its time: recorded as overrun, the session is closed" % name)

    def settle(self, name, found):
        """Someone looked at what an interrupted step left behind and wrote it down. The step does not run again."""
        if self.status()["open_step"] != name:
            raise Refused("step %s is not open" % name)
        if not isinstance(found, str) or not found.strip():
            raise Refused("what was found must be written down")
        self._add("settled", name=name, found=found.strip())

    # ---- watch
    def watch(self, what, stop=lambda: False, say=print):
        """SC4: readings every 5 s while the founder works in Resolve. Ends by itself at the deadline, at a problem or when `stop()` is true."""
        self._alive()
        base = self._ready()
        self._add("watch", what=what, readings=base)
        why, last = None, self.clock()
        try:
            while not stop():
                self.sleep(EVERY_S)
                st, now = self.status(), self.clock()
                r = self.read()
                why = st["closed"] or rs.stop_problem(r, base)
                self._add("reading", gap_s=round(now - last, 1), **r)
                last = now
                if why:
                    break
        finally:
            self._add("watch_end", why=why)
        if why:
            self.close(why)
            say("STOP. %s. Pause playback and leave Resolve as it is. Nothing was stopped for you." % why)
        return why

    def coverage(self):
        """What part of the session had readings. This is about the whole computer, never about what Resolve did."""
        ev, st = self.events(), self.status()
        end = next((e["t"] for e in ev if e["kind"] == "closed"), self.clock())
        seen, last, n = 0.0, None, 0
        for e in ev:
            if e["kind"] == "watch":
                last = e["t"]
            elif e["kind"] in ("reading", "watch_end") and last is not None:
                if 0 <= e["t"] - last <= GAP_S:
                    seen += e["t"] - last
                n += e["kind"] == "reading"
                last = e["t"] if e["kind"] == "reading" else None
        total = max(0.0, end - ev[0]["t"])
        return {"passed_s": round(total, 1), "watched_s": round(seen, 1), "not_watched_s": round(total - seen, 1), "readings": n, "limit_s": st["limit_s"],
                "over_s": round(max(0.0, total - st["limit_s"]), 1), "text": "Readings cover %d of %d s. They describe the computer, not Resolve, and say nothing about the rest."
                % (seen, total)}


def main(a):
    if len(a) == 3 and a[0] == "open":
        s = Session.open(a[1], float(a[2]) * 60)
    elif len(a) == 5 and a[0] == "resume":
        s = Session.resume(a[1], a[3], a[4], float(a[2]) * 60)
    elif len(a) == 2 and a[0] == "status":
        s = Session(a[1])
    elif len(a) == 3 and a[0] == "watch":
        s = Session(a[1])
        try:
            s.watch(a[2])
        except KeyboardInterrupt:
            pass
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
