"""F4-B.1R remediation (docs/F4B1R_ACCEPTANCE.md; criteria in 1f730eb first).

SIMULATED readings, synthetic bytes and the FAKE Resolve. Nothing is rendered, no founder clip is read and no live bridge is contacted.
Races are forced by events at fixed points, not by waiting. This is not evidence about real Resolve behaviour.
"""
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import REPO  # noqa: E402,F401

from cw import editing as ED  # noqa: E402
from cw import footage as fo  # noqa: E402
from cw import resources as rs  # noqa: E402
from cw.store import Conflict, Store  # noqa: E402

G = rs.GIB
OK = {"pressure": 1, "thermal": 0, "swap": 1 * G, "free": 100 * G}
HOT = dict(OK, thermal=1)


class GuardRules(unittest.TestCase):
    def test_rs4_thermal_one_and_unreadable(self):
        for v in (1, 2, None):
            self.assertTrue(rs.start_problem(dict(OK, thermal=v)), v)
            self.assertTrue(rs.stop_problem(dict(OK, thermal=v), OK), v)

    def test_rs5_lost_readings(self):
        g = rs.Guard(lambda: OK)
        g.base, g.last = OK, time.monotonic() - rs.MAX_GAP_S - 1
        self.assertIn("no resource reading", g.check())

    def test_rs1_first_reason_stays_and_a_failed_request_is_kept(self):
        def full(why):
            raise OSError(28, "no space")
        g = rs.Guard(lambda: HOT, full)
        g.base = OK
        self.assertTrue(g.stop("founder", "cancel"))
        g.check()
        self.assertEqual((g.why, g.kind, g.report()["stop_request_failed"]), ("founder", "cancel", "OSError"))
        with self.assertRaises(rs.Stopped):
            with g.publishing():
                self.fail("published after a stop")

    def test_rs2_a_reading_in_progress_is_waited_for(self):
        """The guard thread has begun a bad reading when publication starts: publication must wait for it and then refuse."""
        begun, go, out = threading.Event(), threading.Event(), []

        def read():
            begun.set()
            go.wait(5)
            return HOT
        g = rs.Guard(read)
        g.base = OK
        t = threading.Thread(target=g.check)
        t.start()
        begun.wait(5)

        def publish():
            try:
                with g.publishing():
                    out.append("published")
            except rs.Stopped as e:
                out.append(str(e))
        p = threading.Thread(target=publish)
        p.start()
        p.join(0.1)
        self.assertEqual(out, [])
        go.set()
        t.join(5), p.join(5)
        self.assertEqual(out, ["thermal level reached 1"])

    def test_rs2_a_cancel_during_publication_is_too_late(self):
        g, inside, out = rs.Guard(lambda: OK), threading.Event(), []
        g.base = OK
        t = threading.Thread(target=lambda: (inside.wait(5), out.append(g.stop("late", "cancel"))))
        t.start()
        with g.publishing():
            inside.set()
            t.join(0.1)
            self.assertEqual(out, [])  # the cancel waits
        t.join(5)
        self.assertEqual((out, g.why), ([False], None))


class Publication(unittest.TestCase):
    """The studio's own render path with a stand-in bridge client and a stand-in verification. The 'render' is 3 MiB of zeros."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-f4b1r-"))
        self.store = Store(self.tmp / "cw.sqlite3")
        self.root = self.tmp / "bridge"
        self.E = E = ED.Editing(self.store, self.tmp, ED.BridgeClient(self.root))
        self.now, self.sent = dict(OK), []
        E.readings, E.guard_s = (lambda path: dict(self.now)), 3600  # no background reading: every reading is the code's own
        self.b = self.store.create_brand({"name": "Fictional"})["id"]
        self.p = self.store.create_project(self.b, {"name": "Fictional", "summary": "", "status": "active", "creative_direction": ""})["id"]
        t = "2026-12-16T00:00:00Z"
        with self.store._conn() as c:
            c.execute("INSERT INTO edit_bindings (id, brand_id, project_id, bridge_root, bridge_project_id, resolve_name, resolve_uid, timeline,"
                      " created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)", ("eb_0000000000000001", self.b, self.p, str(self.root), "p_1", "CW-W3B-x", "u", "main", t, t))
        self.bind = E.binding(self.b, self.p)
        self.old = ED.verify_render, ED.sha256_file, ED.copy_file
        ED.verify_render = lambda *a: ({"checks": {"stand_in": True}}, True)
        self.answer = {}
        E.client.call = self.bridge
        self.n = 0

    def tearDown(self):
        ED.verify_render, ED.sha256_file, ED.copy_file = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def bridge(self, op, args, timeout=30):
        self.sent.append(op)
        d = self.root / "staging" / args["request_id"]
        d.mkdir(parents=True)
        (d / "out.mp4").write_bytes(b"\0" * (3 << 20))
        r = dict({"completed": True, "staging_dir": str(d), "files": ["out.mp4"], "rendered_revision": "a" * 64, "render_ended": True,
                  "expect": {"width": 320, "height": 180, "fps": 25.0, "frames": 10, "audio": "any"}}, **self.answer)
        return 200, {"ok": True, "result": r}

    def render(self):
        self.n += 1
        rid = "er_%016x" % self.n
        oid = self.E._insert(self.bind, {"request_id": rid, "op": "render", "args": {}, "expected_revision": "a" * 64}, "%064x" % self.n, {}, "main")
        self.rid, self.oid = rid, oid
        self.E.guards[rid] = rs.Guard(lambda: self.E.readings(None), self.E._guard_stop(rid), 3600)
        self.E.client.lock.acquire()
        self.E._render_thread(self.bind, oid, {"request_id": rid, "output_name": "out", "max_seconds": 5})
        self.assertEqual(self.E.guards, {})
        self.assertFalse(self.E.client.lock.locked())
        return self.E.get_op(self.b, self.p, oid)

    def nothing_published(self, o, status, why):
        self.assertEqual(o["status"], status, o)
        self.assertIn(why, o["error"])
        d = self.tmp / "editing" / self.b / self.p
        self.assertEqual([x.name for x in d.iterdir()] if d.exists() else [], [])
        with self.store._conn() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM edit_deliverables").fetchone()[0], 0)
        self.assertEqual(o["result"]["staging_kept"]["files"], ["out.mp4"])  # RS6
        self.assertEqual((self.root / "staging" / self.rid / "out.mp4").stat().st_size, 3 << 20)

    def at(self, name, then):
        """Run `then` right after the named function has done its real work."""
        real = getattr(ED, name)

        def f(*a, **k):
            r = real(*a, **k)
            then()
            return r
        setattr(ED, name, f)

    def warm(self):
        self.now = dict(HOT)

    def cancel(self):
        self.assertEqual(self.E.cancel_render(self.b, self.p, self.oid)["cancel_requested"], True)

    def test_normal(self):
        o = self.render()
        self.assertEqual(o["status"], "done", o)
        self.assertIsNone(o["result"]["resources"]["stopped"])
        with self.assertRaises(Conflict):
            self.E.cancel_render(self.b, self.p, self.oid)

    def test_stop_after_hashing_before_publication(self):  # finding 1: the old code published here
        self.at("sha256_file", self.warm)
        o = self.render()
        self.nothing_published(o, "failed", "thermal level reached 1")
        self.assertEqual(o["result"]["resources"]["kind"], "resource")

    def test_stop_after_copy_and_after_verification(self):
        for step in ("copy_file", "verify_render"):
            self.now = dict(OK)
            real = getattr(ED, step)
            self.at(step, lambda: (self.warm(), next(iter(self.E.guards.values())).check()))
            self.nothing_published(self.render(), "failed", "thermal")
            setattr(ED, step, real)

    def test_copy_and_hash_end_on_a_stop(self):
        f = self.tmp / "x"
        f.write_bytes(b"\0" * (5 << 20))
        n = []
        stop = lambda: n.append(1) or ("enough" if len(n) == 2 else None)  # noqa: E731
        with self.assertRaisesRegex(ED.Stopped, "enough"):
            ED.copy_file(f, self.tmp / "y", stop)
        self.assertEqual((self.tmp / "y").stat().st_size, 2 << 20)
        n.clear()
        with self.assertRaisesRegex(ED.Stopped, "enough"):
            ED.sha256_file(f, stop)

    def test_founder_cancel_after_the_bridge_answered(self):  # finding 1: was ignored and the file published
        for step in ("copy_file", "verify_render", "sha256_file"):
            real = getattr(ED, step)
            self.at(step, self.cancel)
            self.nothing_published(self.render(), "cancelled", "cancel requested by the founder")
            self.assertIn("founder", (self.root / "cancel" / self.rid).read_text())
            setattr(ED, step, real)

    def test_two_stops_keep_the_first(self):
        self.at("verify_render", lambda: (self.cancel(), self.warm()))
        o = self.render()
        self.nothing_published(o, "cancelled", "founder")
        self.assertEqual(o["result"]["resources"]["kind"], "cancel")

    def test_unreadable_at_the_last_moment(self):
        self.at("sha256_file", lambda: self.now.update(thermal=None))
        self.nothing_published(self.render(), "failed", "unavailable (thermal)")

    def test_failed_commit_leaves_no_file(self):
        with self.store._conn() as c:
            c.execute("CREATE TRIGGER t BEFORE INSERT ON edit_deliverables BEGIN SELECT RAISE(ABORT, 'simulated'); END")
        self.nothing_published(self.render(), "failed", "simulated")

    def test_cancel_before_sending(self):
        real = self.E.readings

        def read(path):
            self.E.guards[self.rid].stop("cancel requested by the founder", "cancel")
            return real(path)
        self.E.readings = read
        o = self.render()
        self.assertEqual((o["status"], self.sent), ("cancelled", []))
        self.assertIn("nothing was sent", o["error"])

    def test_rs7_render_that_did_not_end_is_uncertain(self):
        self.answer = {"completed": False, "stop_reason": "cancel_file", "render_ended": False}
        o = self.render()
        self.assertEqual(o["status"], "needs_reconciliation", o)
        self.assertIn("outcome unknown", o["error"])


class InspectionThermal(unittest.TestCase):
    def test_rs4_while_reading(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "x.mp4"
            f.write_bytes(b"\0" * (2 << 20))
            old, fo.RECHECK_S = fo.RECHECK_S, 0.0
            try:
                for hot, why in ((1, "rose to 1"), (None, "could not be read")):
                    fx = fo.Footage(None, pressure=lambda: 1, thermal=lambda h=hot: h)
                    fx.level = 1
                    with self.assertRaisesRegex(fo.Refused, why):
                        fx._hash(f, fo.stat_of(f)[0])
            finally:
                fo.RECHECK_S = old


if __name__ == "__main__":
    unittest.main()
