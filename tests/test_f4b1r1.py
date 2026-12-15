"""F4-B.1R.1 independent review closeout (docs/F4B1R1_ACCEPTANCE.md; criteria in cedb755 first).

SIMULATED readings and clocks, synthetic clips and the FAKE Resolve. No founder clip, no live bridge, no render by Resolve. The session ledger is
tested with real parallel processes. This is not evidence about real Resolve behaviour.
"""
import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_f4b1r as base  # noqa: E402
from w3b_fixture import BRIDGE, EXP9, FL, F, FakeBridge, rid  # noqa: E402

from cw import editing as ED  # noqa: E402
from cw import footage as fo  # noqa: E402
from cw import resources as rs  # noqa: E402
from cw.store import Conflict  # noqa: E402
from cw.timeline_check import TimelineCheck  # noqa: E402

OK, HOT, ss = base.OK, base.HOT, base.ss
SESSION = EXP9.parent / "014-live-session-control" / "session.py"


def guard(read, on_stop=None):
    g = rs.Guard(read, on_stop)
    g.base, g.last = OK, time.monotonic()
    return g


class SlowReadings(unittest.TestCase):
    """V1. The limit is 0.3 s here instead of 10 s; the rules are the same."""

    def setUp(self):
        p = mock.patch.object(rs, "MAX_GAP_S", 0.3)
        p.start()
        self.addCleanup(p.stop)
        self.never = threading.Event()
        self.addCleanup(self.never.set)

    def refused(self, g, why):
        with self.assertRaisesRegex(rs.Stopped, why):
            with g.publishing():
                self.fail("published")
        self.assertFalse(g.published)

    def test_a_slow_reading_is_a_lost_reading(self):
        self.refused(guard(lambda: time.sleep(0.6) or OK), "no resource reading for")
        g = guard(lambda: time.sleep(0.05) or OK)
        with g.publishing():
            pass
        self.assertTrue(g.published)

    def test_a_reading_that_ends_just_after_a_long_pause(self):
        g = guard(lambda: OK)
        g.last -= 0.29
        g.read = lambda: time.sleep(0.02) or OK  # in time by its start, too late by its end
        self.assertIn("no resource reading", g.check())

    def test_failing_readings(self):
        for e in (OSError("x"), ValueError("x")):
            def read(e=e):
                raise e
            self.refused(guard(read), type(e).__name__)

    def test_a_reading_that_never_returns(self):
        asked = []
        g = guard(lambda: self.never.wait() and OK, asked.append)
        t = threading.Thread(target=g.check)
        t0 = time.monotonic()
        t.start()
        time.sleep(0.05)
        self.assertTrue(g.stop("founder", "cancel"))  # waits for the limit, not for the reading
        t.join(5)
        self.assertLess(time.monotonic() - t0, 2)
        self.assertEqual((len(asked), g.kind), (1, "resource"))
        self.refused(g, "no resource reading")
        self.assertLess(time.monotonic() - t0, 2)  # and no second wait afterwards

    def test_before_a_start_and_during_an_inspection(self):
        r, why = rs.to_start(lambda: self.never.wait())
        self.assertEqual(r, None)
        self.assertIn("did not come back", why)
        fx = fo.Footage(None, pressure=lambda: self.never.wait(), thermal=lambda: 0)
        fx.level, fx.read_at = 1, 0.0
        self.assertIn("Stalled", fx._steady())


class Publishing(base.Publication):
    """V2. Inherits the studio's render path (and runs its tests again on the new code)."""

    def files(self):
        d = self.tmp / "editing" / self.b / self.p
        return sorted(x.name for x in d.iterdir()) if d.exists() else []

    def rows(self):
        with self.store._conn() as c:
            return [r["id"] + ".mp4" for r in c.execute("SELECT id FROM edit_deliverables")]

    def test_rg2_a_slow_publication_step(self):
        with mock.patch.object(rs, "MAX_GAP_S", 0.3):
            real = os.replace
            with mock.patch.object(ED.os, "replace", lambda a, b: (real(a, b), time.sleep(0.5))):
                self.nothing_published(self.render(), "failed", "publishing took too long")

    def test_rg2_a_database_that_is_busy_for_long(self):
        """Another writer holds the database while the result is being registered."""
        with mock.patch.object(rs, "MAX_GAP_S", 0.4):
            real = self.E._register

            def register(*a):
                other = sqlite3.connect(self.store.path, isolation_level=None, check_same_thread=False)
                other.execute("BEGIN IMMEDIATE")
                threading.Timer(0.8, lambda: (other.execute("ROLLBACK"), other.close())).start()
                return real(*a)
            self.E._register = register
            self.nothing_published(self.render(), "failed", "publishing took too long")

    def test_rg3_a_commit_that_succeeded_and_reported_an_error(self):
        real = self.E._register

        def register(*a):
            real(*a)
            raise sqlite3.OperationalError("simulated: disk I/O error after the commit")
        self.E._register = register
        o = self.render()
        self.assertEqual((o["status"], self.files()), ("done", self.rows()), o)
        self.assertEqual(len(self.rows()), 1)

    def test_rg3_the_database_does_not_answer(self):
        real = self.E._register
        for committed in (True, False):
            def register(*a, committed=committed):
                if committed:
                    real(*a)
                raise sqlite3.OperationalError("simulated")
            self.E._register, self.E._registered = register, lambda did: None
            o, n = self.render(), len(self.rows())
            self.assertEqual((o["status"], n), ("done" if committed else "failed", 1))  # a recorded outcome stands; a missing one is a failure
        self.assertEqual(len(self.files()), 2)  # one is not registered: kept, never offered
        self.assertEqual(len(self.E.clean_unpublished()), 1)
        self.assertEqual(self.files(), self.rows())

    def test_rg4_a_cancel_as_the_render_is_published(self):
        o, real, n = self.render(), self.E.get_op, []

        def first_look(*a):
            n.append(1)
            return dict(real(*a), status="pending") if len(n) == 1 else real(*a)
        self.E.get_op = first_look
        with self.assertRaisesRegex(Conflict, "already ended"):
            self.E.cancel_render(self.b, self.p, o["id"])
        self.assertFalse((self.root / "cancel" / self.rid).exists())

    def test_the_app_ends_before_and_after_the_commit(self):
        """A process that really ends (os._exit) inside the publication step; then a new start on the same data."""
        for when, status, files in (("before", "needs_reconciliation", 0), ("after", "done", 1)):
            self.tearDown()
            self.setUp()
            code = ("import sys, os; sys.path[:0] = [%r, %r]\nimport test_f4b1r as T\nq = T.Publication('test_normal'); q.setUp()\nreal = q.E._register\n"
                    "def reg(*a):\n    if %r == 'after': real(*a)\n    print(q.tmp, q.b, q.p, flush=True); os._exit(7)\n"
                    "q.E._register = reg\nq.render()\n") % (str(Path(__file__).parent), str(Path(__file__).parents[1]), when)
            r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 7, r.stderr)
            tmp, b, p = r.stdout.split()
            self.addCleanup(shutil.rmtree, tmp, True)
            E = ED.Editing(base.Store(Path(tmp) / "cw.sqlite3"), Path(tmp), ED.BridgeClient(Path(tmp) / "bridge"))
            d = Path(tmp) / "editing" / b / p
            self.assertEqual(len(list(d.iterdir())), 1)  # the file was in place both times
            E.recover_interrupted()
            with E.store._conn() as c:
                op = dict(c.execute("SELECT status, request_id FROM edit_ops").fetchone())
                n = c.execute("SELECT count(*) FROM edit_deliverables").fetchone()[0]
            self.assertEqual((op["status"], n, len(list(d.iterdir()))), (status, files, files), when)
            self.assertTrue((Path(tmp) / "bridge" / "staging" / op["request_id"] / "out.mp4").is_file())


class Replay(unittest.TestCase):
    """V3, V4: the studio in this process over the fake bridge."""
    setUpClass, tearDownClass = base.Readings.__dict__["setUpClass"], base.Readings.__dict__["tearDownClass"]
    latest, log = base.Readings.latest, base.Readings.log

    def setUp(self):
        self.rev = self.E.refresh(self.A, self.p)["revision"]
        self.call = self.E.client.call
        self.addCleanup(lambda: setattr(self.E.client, "call", self.call))

    def edit(self, rev=None, **kw):
        return self.E.execute(self.A, self.p, {"request_id": rid(), "op": "add_track", "args": {"kind": "video"}, "expected_revision": rev or self.rev}, **kw)

    def lost(self, arrives=True):
        def call(op, args, timeout=30):
            if op != "add_track":
                return self.call(op, args, timeout)
            if arrives:
                self.call(op, args, timeout)
            raise ED.BridgeLost("simulated")
        self.E.client.call = call
        o = self.edit()
        self.E.client.call = self.call
        self.assertEqual(o["status"], "needs_reconciliation")
        return o

    def test_ob1_a_replayed_answer_never_becomes_the_current_state(self):
        o = self.lost()
        FL.gui_clip_color("V1", 0, "Pink")
        cur = self.E.refresh(self.A, self.p)["revision"]
        log = self.log()
        r = self.E.resend(self.A, self.p, o["id"])
        self.assertEqual((r["answer"]["result"]["replayed"], r["reconciled"], self.latest(), self.log()), (True, True, cur, log))
        self.assertNotEqual(r["operation_revision"], cur)
        self.assertEqual((r["current"]["revision"], r["current"]["same_as_operation"]), (cur, False))
        self.assertIn("changed since", r["text"])
        with self.E.store._conn() as c:
            self.assertIsNone(self.E.snap_of(c, self.bind["id"], "main", r["operation_revision"]))  # nor is it stored as a reading

    def test_ob2_nothing_changed_since(self):
        o = self.lost()
        r = self.E.resend(self.A, self.p, o["id"])
        self.assertEqual((r["current"]["same_as_operation"], self.latest(), self.log()[-1]), (True, r["operation_revision"], ("cw_op", r["operation_revision"])))

    def test_ob2_a_manual_change_nobody_has_read_yet(self):
        o = self.lost()
        FL.gui_clip_color("V1", 0, "Navy")
        r = self.E.resend(self.A, self.p, o["id"])
        self.assertEqual((self.log()[-1], r["current"]["same_as_operation"]), (("external", r["current"]["revision"]), False))

    def test_ob1_the_new_reading_fails(self):
        o = self.lost()

        def call(op, args, timeout=30):
            if op == "snapshot":
                raise ED.BridgeLost("simulated")
            return self.call(op, args, timeout)
        self.E.client.call = call
        r = self.E.resend(self.A, self.p, o["id"])
        self.assertEqual((r["reconciled"], r["current"]["read"], self.latest()), (True, False, self.rev))
        self.assertIn("could not be read", r["text"])

    def test_a_request_that_never_arrived(self):
        o = self.lost(arrives=False)
        r = self.E.resend(self.A, self.p, o["id"])  # runs now, on the revision it was asked for
        self.assertEqual((r["answer"]["result"].get("replayed"), r["reconciled"], self.log()[-1][0]), (None, True, "cw_op"))
        self.rev = self.E.refresh(self.A, self.p)["revision"]
        o = self.lost(arrives=False)
        FL.gui_clip_color("V1", 0, "Rose" if self.log()[-1] else "")
        r = self.E.resend(self.A, self.p, o["id"])  # the timeline moved on: refused by the bridge, still unsettled, and read again
        self.assertEqual((r["http"], r["reconciled"], r["current"]["revision"], self.log()[-1][0]), (409, False, self.latest(), "external"))
        with self.E.store._conn() as c:
            c.execute("UPDATE edit_ops SET status='reconciled' WHERE id=?", (o["id"],))

    # ---- V4
    def swap(self, uid):
        tl = next(t for t in F.P.cur.tls if t.name == "main")
        old, tl.uid = tl.uid, uid
        self.addCleanup(lambda: (setattr(tl, "uid", old), self.E._set_timeline(self.E.binding(self.A, self.p), "main")))

    def test_bd2_a_replaced_timeline_is_read_but_not_edited(self):
        old = self.edit()
        self.swap("tl-other")
        r = self.E.refresh(self.A, self.p)
        self.assertEqual((r["replaced"], r["external"], r["identity"]["timeline_unique_id"], len(r["diff"]["timeline_replaced"])), (True, True, "tl-other", 2))
        self.assertTrue(self.E.overview(self.A, self.p)["timeline_replaced"])
        n = self.S.bridge.requests
        with self.assertRaisesRegex(ED.Needs, "replaced by another") as e:
            self.edit(r["revision"])
        self.assertEqual(e.exception.data["timeline_replaced"][1], "tl-other")
        with self.assertRaisesRegex(ED.Needs, "replaced"):
            self.E.execute(self.A, self.p, {"request_id": rid(), "op": "render", "args": {"output_name": "x", "width": 320, "height": 320, "max_seconds": 60}, "expected_revision": r["revision"]})
        self.assertEqual(self.S.bridge.requests, n)  # nothing was sent
        self.assertTrue(self.E.refresh(self.A, self.p)["replaced"])  # reading again does not accept it
        self.E.select_timeline(self.A, self.p, {"timeline": "main"})
        self.assertFalse(self.E.refresh(self.A, self.p)["replaced"])
        self.assertEqual((old["status"], self.edit(r["revision"])["status"]), ("done", "done"))

    def test_bd1_a_choice_recorded_before_this_rule(self):
        with self.E.store._conn() as c:
            self.E._event(c, self.A, self.p, self.bind["id"], "timeline_selected", {"timeline": "main", "was": None})
            c.execute("DROP TRIGGER edit_events_immutable")
            c.execute("UPDATE edit_events SET created_at='2000-01-01T00:00:00Z' WHERE id=(SELECT max(id) FROM edit_events)")
        self.assertFalse(self.E.refresh(self.A, self.p)["replaced"])
        self.swap("tl-late")
        for _ in range(2):  # the exchanged one is seen, and stays seen after it was read
            self.assertTrue(self.E.refresh(self.A, self.p)["replaced"])

    def test_bd3_another_timeline_is_chosen_while_an_edit_waits(self):
        a = sorted(self.E.known_assets(self.bind))[0]
        name = "other-" + rid()[-4:]
        self.E.execute(self.A, self.p, {"request_id": rid(), "op": "build_timeline", "args": {"timeline": name, "segments": [{"asset_id": a, "src_in": 0, "src_out": 20}]}})
        o, real, out, waiting = self.lost(), self.E._gate_locked, [], threading.Event()
        with self.E.store._conn() as c:
            c.execute("UPDATE edit_ops SET status='reconciled' WHERE id=?", (o["id"],))
        rev = self.E.refresh(self.A, self.p)["revision"]
        chosen = threading.Event()

        def gate(*x):  # the edit has passed every earlier check; the choice is made before its last one
            waiting.set()
            self.E.client.lock.release()
            chosen.wait(5)
            self.E.client.lock.acquire()
            return real(*x)
        self.E._gate_locked = gate
        self.addCleanup(lambda: (setattr(self.E, "_gate_locked", real), self.E._set_timeline(self.E.binding(self.A, self.p), "main")))

        def run():
            try:
                out.append(self.edit(rev))
            except Conflict as e:
                out.append(str(e))
        t = threading.Thread(target=run)
        t.start()
        waiting.wait(5)
        self.E.select_timeline(self.A, self.p, {"timeline": name})
        chosen.set()
        t.join(10)
        self.assertIn("chosen timeline is now", str(out[0]))

    def test_bd3_an_outcome_check_after_another_choice(self):
        a, name = sorted(self.E.known_assets(self.bind))[0], "other-" + rid()[-4:]
        self.E.execute(self.A, self.p, {"request_id": rid(), "op": "build_timeline", "args": {"timeline": name, "segments": [{"asset_id": a, "src_in": 0, "src_out": 20}]}})
        o = self.lost(arrives=False)
        self.E.select_timeline(self.A, self.p, {"timeline": name})
        n = self.S.bridge.requests
        with self.assertRaisesRegex(Conflict, "chosen timeline is now"):
            self.E.resend(self.A, self.p, o["id"])  # asked for "main": sending it again would run it there
        self.assertEqual(self.S.bridge.requests, n)
        self.E.select_timeline(self.A, self.p, {"timeline": "main"})
        self.assertTrue(self.E.resend(self.A, self.p, o["id"])["reconciled"])

    def test_bd3_choosing_waits_and_needs_a_reading(self):
        self.E.client.lock.acquire()
        try:
            with mock.patch.object(self.E, "timelines", lambda b, p: [{"name": "main"}]), mock.patch.object(ED.Editing._call, "__defaults__", (30, 0.1, None, None)):
                v = self.E.binding(self.A, self.p)["version"]
                with self.assertRaises(ED.Busy):
                    self.E.select_timeline(self.A, self.p, {"timeline": "main"})
        finally:
            self.E.client.lock.release()
        self.assertEqual(self.E.binding(self.A, self.p)["version"], v)

    def test_bd4_identity_of_a_report_and_of_a_registration(self):
        with self.E.store._conn() as c:
            pid = self.E.store.create_project(self.A, {"name": "x", "summary": "", "status": "active", "creative_direction": ""})["id"]
            self.assertTrue(pid)
            good = self.E.refresh(self.A, self.p)["identity"]
            plan = mock.patch("cw.timeline_check.Production._ref_plan", lambda *a: {"id": "x"})
            for k in good:
                with plan, self.assertRaisesRegex(Conflict, "read it again"):
                    TimelineCheck(self.E.store, self.E)._compute(c, self.A, self.p, dict(good, **{k: "other"}))
        res = self.call("snapshot", {"project_id": self.bind["bridge_project_id"], "timeline": "main"})[1]["result"]
        self.assertIsNone(ED.reading_problem(self.bind, "main", res))
        self.assertIn("another Resolve project", ED.reading_problem(dict(self.bind, resolve_uid=None), "main", res))
        res["identity"]["project_uid"] = None
        self.assertIn("no Resolve project id", ED.reading_problem(dict(self.bind, resolve_uid=None), "main", res))


CHILD = '''
import sys, time, importlib.util
s = importlib.util.spec_from_file_location("s", %r); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
OK = %r
a = sys.argv
try:
    if a[1] == "open": m.Session.open(a[2], 600, read=lambda: time.sleep(0.3) or OK)
    elif a[1] == "resume": m.Session.resume(a[2], a[3], "fictional words", 600, read=lambda: time.sleep(0.3) or OK)
    elif a[1] == "settle": m.Session(a[2]).settle(a[3], "seen (fictional)")
    elif a[1] == "close": m.Session(a[2]).close(a[3])
    elif a[1] == "die":
        import os
        with m.Session(a[2], read=lambda: OK).step(a[3], 60): os._exit(9)
    else:
        with m.Session(a[2], read=lambda: time.sleep(0.3) or OK).step(a[3], 60): time.sleep(0.8)
    print("admitted")
except m.Refused as e: print("refused:", e)
''' % (str(SESSION), OK)


class Ledger(unittest.TestCase):
    """V5 with real processes."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="cw-f4b1r1-l-"))
        self.addCleanup(shutil.rmtree, self.d, True)

    def both(self, *cmds):
        ps = [subprocess.Popen([sys.executable, "-c", CHILD, *map(str, x)], stdout=subprocess.PIPE, text=True) for x in cmds]
        return sorted(p.communicate(timeout=60)[0].strip() for p in ps)

    def test_sl1_only_one_is_admitted(self):
        s = self.d / "s"
        a, r = self.both(("open", s), ("open", s))
        self.assertEqual(a, "admitted")
        self.assertIn("never reused", r)
        a, r = self.both(("step", s, "S2"), ("step", s, "S2"))
        self.assertEqual(a, "admitted")
        self.assertRegex(r, "already ran|never ended")
        a, r = self.both(("step", s, "S3"), ("step", s, "S4"))
        self.assertEqual(a, "admitted")
        self.assertIn("never ended", r)
        self.both(("close", s, "one"), ("close", s, "two"))
        self.assertEqual(sum(e["kind"] == "closed" for e in ss.Session(s).events()), 1)
        a, r = self.both(("resume", self.d / "t", s), ("resume", self.d / "u", s))
        self.assertEqual(a, "admitted")
        self.assertIn("already resumed", r)
        self.assertEqual(sum((self.d / x / "ledger.jsonl").exists() for x in "tu"), 1)

    def test_sl1_a_dead_process_leaves_no_lock_and_an_open_step(self):
        s = self.d / "s"
        ss.Session.open(s, 600, read=lambda: OK)
        self.assertEqual(self.both(("die", s, "S2")), [""])
        self.assertEqual(ss.Session(s).status()["open_step"], "S2")
        a, r = self.both(("settle", s, "S2"), ("settle", s, "S2"))
        self.assertEqual((a, r), ("admitted", "refused: step S2 is not open"))

    def test_sl3_every_attempt_is_inherited(self):
        kw = dict(read=lambda: OK)
        s = ss.Session.open(self.d / "a", 600, **kw)
        with s.step("S1", 10):
            pass
        with self.assertRaises(ZeroDivisionError):
            with s.step("S5", 10):
                1 / 0
        with self.assertRaises(KeyboardInterrupt):
            with s.step("S6", 10):
                raise KeyboardInterrupt
        s.close("x")
        for new, old in (("b", "a"), ("c", "b")):  # over two sessions
            s = ss.Session.resume(self.d / new, self.d / old, "fictional", 600, **kw)
            for name in ("S1", "S5", "S6"):
                with self.assertRaisesRegex(ss.Refused, "already ran"):
                    with s.step(name, 10):
                        self.fail("ran again")
            with s.step("S5-second-attempt-" + new, 10):
                pass
            s.close("x")
        self.assertEqual([(a["name"], a["result"]) for a in s.status()["attempts"]],
                         [("S1", "done"), ("S5", "failed"), ("S6", "failed"), ("S5-second-attempt-b", "done"), ("S5-second-attempt-c", "done")])
        self.assertEqual(len({a["session"] for a in s.status()["attempts"]}), 3)

    def test_sl3_a_refused_and_a_broken_resume(self):
        s = ss.Session.open(self.d / "a", 600, read=lambda: OK)
        s.close("x")
        with self.assertRaisesRegex(ss.Refused, "warm"):
            ss.Session.resume(self.d / "b", self.d / "a", "fictional", 600, read=lambda: HOT)
        self.assertIsNone(s.status()["resumed_by"])  # refused before anything began: still possible
        with mock.patch.object(ss.Session, "open", side_effect=KeyboardInterrupt):  # the script dies in between
            with self.assertRaises(KeyboardInterrupt):
                ss.Session.resume(self.d / "c", self.d / "a", "fictional", 600, read=lambda: OK)
        with self.assertRaisesRegex(ss.Refused, "already resumed"):
            ss.Session.resume(self.d / "e", self.d / "a", "fictional", 600, read=lambda: OK)
        with self.assertRaisesRegex(ss.Refused, "new folder"):
            ss.Session.resume(self.d / "a", self.d / "a", "fictional", 600, read=lambda: OK)


class Watching(unittest.TestCase):
    """V6 with simulated clocks."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="cw-f4b1r1-w-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        self.t, self.m, self.n, self.said = 1000.0, 50.0, 0, []

    def wait(self, s):
        self.t += s
        self.m += s

    def open(self, limit=5400, read=lambda: OK, **kw):
        self.n += 1
        s = ss.Session.open(self.d / str(self.n), limit, clock=lambda: self.t, mono=lambda: self.m, read=lambda: OK, sleep=self.wait, **kw)
        s.read = read
        return s

    def ended(self, s):
        return [(x["by"], x["why"]) for x in s.coverage()["watches_ended"]]

    def test_sl2_time_is_taken_after_the_reading(self):
        s = self.open(100, read=lambda: self.wait(9) or OK)
        with self.assertRaisesRegex(ss.Refused, "91 s are left"):
            with s.step("S2", 92):
                self.fail("admitted")
        s = self.open(100, read=lambda: self.wait(101) or OK)
        with self.assertRaisesRegex(ss.Refused, "deadline"):
            with s.step("S2", 1):
                self.fail("admitted")
        s = self.open(100)
        self.wait(50.04)  # 49.96 s are left and are shown as 50.0
        with self.assertRaisesRegex(ss.Refused, "checkpoint"):
            with s.step("S2", 50):
                self.fail("admitted")
        for bad in (0, -1, float("nan"), float("inf"), True, None):
            with self.assertRaises(ss.Refused):
                with s.step("S3", bad):
                    self.fail("admitted")
        with s.step("S4", 49.96 - 0.01):
            pass

    def test_sl4_whatever_ends_a_watch_closes_the_session(self):
        def boom():
            raise OSError("simulated")
        for read, why in ((boom, "resource readings failed"), (lambda: dict(OK, pressure=3), "resource readings failed"), (lambda: dict(OK, swap=None), "unavailable"),
                          (lambda: self.wait(11) or OK, "nothing was read for 16 s"), (lambda: self.wait(-60) or OK, "backwards")):
            s = self.open()
            first = [OK]
            s.read = lambda read=read, first=first: first.pop() if first else read()
            got = s.watch("playback", say=self.said.append)
            self.assertIn(why, got)
            self.assertEqual((s.status()["closed"], self.ended(s)), (got, [("the watch", got)]))
            self.assertIn("STOP", self.said[-1])
            with self.assertRaisesRegex(ss.Refused, "closed"):
                with s.step("S2", 1):
                    self.fail("admitted")

    def test_sl4_the_watch_itself_breaks_or_the_person_ends_it(self):
        s = self.open()
        s.sleep = lambda x: (_ for _ in ()).throw(RuntimeError("simulated"))
        self.assertIn("the watch itself failed (RuntimeError)", s.watch("x", say=self.said.append))
        self.assertTrue(s.status()["closed"])
        s = self.open()
        s.sleep = lambda x: (_ for _ in ()).throw(KeyboardInterrupt())
        self.assertIsNone(s.watch("x", say=self.said.append))
        self.assertEqual((s.status()["closed"], self.ended(s)), (None, [("the person", None)]))

    def test_sl4_the_watch_ends_at_the_deadline(self):
        s = self.open(62)
        self.assertIn("deadline", s.watch("x", say=self.said.append))
        self.assertEqual(s.status()["over_s"], 0.0)

    def test_sl4_a_step_during_which_the_session_was_closed(self):
        s = self.open()
        with self.assertRaisesRegex(ss.Refused, "does not count"):
            with s.step("S5", 60):
                ss.Session(s.dir, clock=lambda: self.t, mono=lambda: self.m).close("thermal level reached 1")
        self.assertEqual((s.status()["done"], s.status()["attempts"][-1]["result"], s.status()["open_step"]), ([], "failed", None))

    def test_sl5_a_small_step_back_of_the_wall_clock(self):
        s = self.open()
        self.wait(600)
        self.assertIsNone(s.status()["closed"])
        self.t -= 300  # still later than the last entry: the wall clock alone does not show it
        self.assertEqual(s.status()["closed"], "the clock went backwards")
        s = self.open()
        self.m = 0.0  # a restart of the computer: the steady clock begins again
        self.t += 60
        self.assertIsNone(s.status()["closed"])

    def test_sl6_coverage_names_the_holes_and_counts_parallel_watches_once(self):
        s = self.open()
        self.wait(100)
        a, b = ss.Session(s.dir, clock=lambda: self.t, mono=lambda: self.m, read=lambda: OK), []

        def sleep(x):
            self.wait(5)
            if not b:
                b.append(1)
                n = []
                a.sleep = self.wait
                a.watch("second", stop=lambda: n.append(1) or len(n) > 1, say=self.said.append)  # a second watch inside the first
        k = []
        s.sleep = sleep
        s.watch("first", stop=lambda: k.append(1) or len(k) > 4, say=self.said.append)
        self.wait(40)
        c = s.coverage()
        self.assertEqual((c["passed_s"], c["watched_s"], c["not_watched"]), (165, 25, [[0.0, 100.0], [125.0, 165.0]]))
        self.assertEqual(c["watched_s"] + c["not_watched_s"], c["passed_s"])
        s._add("watch", what="killed", readings=OK, watch="dead")
        self.assertIn("no end was recorded", s.coverage()["watches_ended"][-1]["by"])


class Rates(unittest.TestCase):
    """V8: distances 10, 10, 11, 12, 13. The most common is 10, the median 11."""

    def test_mt1(self):
        ticks = [0, 10, 20, 31, 43, 56]
        t = fo.timing_state(ticks, True)
        fo.rates({"nominal_frame_rate": {"value": 100.0}, "average_frame_rate": {"value": 89.0}}, t, ticks, fo.Fraction(1, 1000))
        by = {r["method"]: r for r in t["rates"]}
        self.assertEqual(by["median distance between display times"]["fps"], round(1000 / 11, 4))
        text = json.dumps(t, ensure_ascii=False)
        self.assertNotIn("÷", text)
        self.assertIn("not necessarily the most common", by["median distance between display times"]["limit"])
        self.assertIn("not checked", by["average rate as reported by ffprobe"]["limit"])


class Driver(unittest.TestCase):
    """V7: experiment 015 on the FAKE Resolve. It shows that the driver and its judgements work, nothing about Resolve."""

    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix="cw-f4b1r1-d-"))
        self.addCleanup(shutil.rmtree, self.t, True)
        for d in ("root", "scripts"):
            (self.t / d).mkdir()
        shutil.copy(BRIDGE, self.t / "scripts" / "cw_bridge_w3b.py")
        env = mock.patch.dict(os.environ, CW_BRIDGE_ROOT=str(self.t / "root"), CW_LIVE15=str(self.t / "live"), CW_SCRIPTS=str(self.t / "scripts"), FAKE_RENDER_MODE="slow")
        env.start()
        self.addCleanup(env.stop)
        spec = importlib.util.spec_from_file_location("cw_live15", EXP9.parent / "015-live-validation" / "run_live.py")
        self.R = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.R)
        self.b = FakeBridge(self.t / "root")
        self.addCleanup(self.b.stop)

    def run_(self, *a):
        self.R.main(list(a))

    def results(self):
        return json.loads((self.t / "live" / "results.json").read_text())

    def test_all_steps(self):
        R = self.R
        with self.assertRaisesRegex(R.ss.Refused, "no session"):  # admission comes from the ledger only
            self.run_("run", "V1-bridge")
        except_ = R.ss.Refused
        self.run_("open", "30")
        with self.assertRaisesRegex(R.Stop, "comes first"):
            self.run_("run", "V2-build")
        for s in ("V1-bridge", "V2-build", "V3-switch"):
            self.run_("run", s)
        with self.assertRaisesRegex(except_, "already ran"):
            self.run_("run", "V3-switch")
        FL.gui_trim_end("V1", 1, 10, tl="v-main")
        self.run_("run", "V4-manual")
        next(t for t in F.P.cur.tls if t.name == "v-main").uid = "tl-made-by-hand"
        self.run_("run", "V5-replaced")
        n = self.b.requests
        with self.assertRaisesRegex(R.Stop, "approval"):
            self.run_("run", "V6-cancel")
        self.assertEqual(self.b.requests, n)
        self.run_("run", "V6-cancel", "--approved", "one cancelled render (fictional)")
        d = self.results()
        self.assertEqual([k for k, x in d["steps"].items() if x["passed"]], list(R.STEPS))
        self.assertIn("FAKE", d["kind"])
        self.assertIn("stays failed", d["not"])
        self.assertEqual(d["steps"]["V6-cancel"]["facts"]["status"], "cancelled")
        self.assertEqual(d["steps"]["V3-switch"]["facts"], {"open_before": "v-other", "switches": 2, "restored": True})

    def test_refusals(self):
        R = self.R
        self.run_("open", "30")
        (self.t / "scripts" / "cw_bridge_w3b.py").write_text("# older\n")
        with self.assertRaisesRegex(R.Stop, "not the committed bridge"):
            self.run_("run", "V1-bridge")
        self.assertIn("failed", ss.Session(self.t / "live").status()["closed"])  # a failed step ends the session; nothing is tried again
        with self.assertRaisesRegex(R.ss.Refused, "closed"):
            self.run_("run", "V1-bridge")
        cfg = json.loads((self.t / "root" / "bridge.json").read_text())
        (self.t / "root" / "bridge.json").write_text(json.dumps(dict(cfg, version="2.3.1")))
        with self.assertRaisesRegex(R.Stop, "found 2.3.1"):
            R.bridge()
        with mock.patch.object(R, "HOME", self.t), mock.patch.object(R, "LIVE", self.t / "CW-F4B" / "live"):
            with self.assertRaisesRegex(R.Stop, "earlier evidence"):
                self.run_("open", "30")
        (self.t / "live" / "state.json").write_text(json.dumps({"results": {"S0": {}}}))
        with self.assertRaisesRegex(R.Stop, "earlier evidence"):
            self.run_("status")


if __name__ == "__main__":
    unittest.main()
