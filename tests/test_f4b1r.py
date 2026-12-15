"""F4-B.1R remediation (docs/F4B1R_ACCEPTANCE.md; criteria in 1f730eb first).

SIMULATED readings, synthetic bytes and the FAKE Resolve. Nothing is rendered, no founder clip is read and no live bridge is contacted.
Races are forced by events at fixed points, not by waiting. This is not evidence about real Resolve behaviour.
"""
import importlib.util
import os
import shutil
import struct
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_f4a import LAND, expect, item, snapshot  # noqa: E402
from w3b_fixture import EXP9, FL, F, Studio, ffmpeg, make_clip, rid  # noqa: E402

from cw import editing as ED  # noqa: E402
from cw import footage as fo  # noqa: E402
from cw import mp4, resources as rs, timeline_check as tc  # noqa: E402
from cw.store import Conflict, Store  # noqa: E402

G = rs.GIB
OK = {"pressure": 1, "thermal": 0, "swap": 1 * G, "free": 100 * G}
HOT = dict(OK, thermal=1)
spec = importlib.util.spec_from_file_location("cw_session", EXP9.parent / "014-live-session-control" / "session.py")
ss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ss)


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



class Bridge(unittest.TestCase):
    """Bridge 2.4.0 called directly over the FAKE Resolve; nothing is served and no file is rendered."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="cw-f4b1r-b-")
        self.ns = FL.load(str(EXP9 / "cw_bridge.py"), self.root)
        F.reset()
        self.ns["R"] = F.Res()
        for k in ("MEDIA", "STAGING", "CANCEL", "STATE_DIR"):
            os.makedirs(self.ns[k], exist_ok=True)
        (Path(self.ns["MEDIA"]) / "a.mp4").write_bytes(b"not a video; the fake does not look")
        self.call = self.ns["dispatch"]
        self.n = 0
        self.pid = self.do("create_project", label="x", fps="25", width=1920, height=1080)["project_id"]
        self.do("import_assets", project_id=self.pid, assets=[{"asset_id": "a", "file": "a.mp4"}])
        self.first, self.second = (self.build(n) for n in ("first", "second"))
        self.proj = F.P.cur

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)
        os.environ.pop("FAKE_RENDER_MODE", None)

    def do(self, op, **a):
        self.n += 1
        return self.call(op, dict(a, request_id="r%d" % self.n))

    def build(self, name):
        return self.do("build_timeline", project_id=self.pid, timeline=name, expected_revision="absent", segments=[{"asset_id": "a", "src_in": 0, "src_out": 50}])

    def read(self, name):
        return self.call("snapshot", {"project_id": self.pid, "timeline": name})

    def test_ti1_ti6_answers_name_the_project_and_the_switch(self):
        self.assertEqual(self.second["view"]["after"]["name"], "second")  # an assembly leaves its new timeline open, and says so
        r = self.read("second")  # already open: no switch at all
        self.assertEqual((r["view"]["switches"], r["view"]["restored"], r["view"]["before"]), (0, None, r["view"]["after"]))
        r = self.read("first")
        self.assertEqual((r["view"]["switches"], r["view"]["restored"], r["view"]["after"]["name"]), (2, True, "second"))
        self.assertEqual(r["identity"], {"project_id": self.pid, "project_uid": self.proj.uid})
        self.assertEqual(self.proj.cur_tl.name, "second")

    def test_ti6_way_back_fails(self):
        real, n = self.proj.SetCurrentTimeline, []
        self.proj.SetCurrentTimeline = lambda t: real(t) if not n.append(1) and len(n) == 1 else False
        v = self.read("first")["view"]
        self.assertEqual((v["restored"], v["after"]["name"]), (False, "first"))
        self.assertIn("is now “first” (before: “second”)", ED.view_text(v))

    def test_ti6_founder_opens_another_timeline_during_a_reading(self):
        third = F.TL("third")
        self.proj.tls.append(third)
        t = next(t for t in self.proj.tls if t.name == "first")
        real = t.GetTrackCount
        t.GetTrackCount = lambda k: setattr(self.proj, "cur_tl", third) or real(k)
        with self.assertRaisesRegex(self.ns["Conflict"], "another timeline was opened"):
            self.read("first")
        self.assertIs(self.proj.cur_tl, third)  # the founder's choice stays

    def test_ti2_duplicate_names(self):
        rev = self.read("first")["snapshot"]["revision"]
        self.proj.tls.append(F.TL("first"))
        before = [len(t.all()) for t in self.proj.tls]
        with self.assertRaisesRegex(self.ns["Conflict"], "2 timelines are named first"):
            self.read("first")
        with self.assertRaises(self.ns["Conflict"]):
            self.do("add_track", project_id=self.pid, timeline="first", expected_revision=rev, kind="video")
        self.assertEqual([len(t.all()) for t in self.proj.tls], before)
        self.assertEqual(self.ns["pending_reconciliation"](), [])

    def test_manual_edits_elsewhere_survive_a_targeted_edit(self):
        FL.gui_trim_end("V1", 0, 7, tl="second")
        FL.gui_clip_color("V1", 0, "Orange", tl="first")
        a, b = self.read("first")["snapshot"], self.read("second")["snapshot"]
        r = self.do("append", project_id=self.pid, timeline="first", expected_revision=a["revision"], asset_id="a", src_in=60, src_out=80)
        self.assertEqual(r["snapshot"]["tracks"]["V1"]["items"][0], a["tracks"]["V1"]["items"][0])
        self.assertEqual(self.read("second")["snapshot"]["revision"], b["revision"])
        with self.assertRaisesRegex(self.ns["Conflict"], "revision mismatch"):
            self.do("append", project_id=self.pid, timeline="first", expected_revision=a["revision"], asset_id="a", src_in=60, src_out=80)

    def render(self, **k):
        self.n += 1
        a = {"request_id": k.get("rid", "r%d" % self.n), "project_id": self.pid, "timeline": "second", "expected_revision": self.read("second")["snapshot"]["revision"],
             "output_name": "out", "width": 640, "height": 360, "max_seconds": k.get("max_seconds", 60)}
        return self.call("render", a)

    def test_rs7_cancel_before_the_start(self):
        started = []
        self.proj.StartRendering = lambda *a, **k: started.append(1)
        (Path(self.ns["CANCEL"]) / "early").write_text("stop")
        with self.assertRaisesRegex(self.ns["Conflict"], "before this render started"):
            self.render(rid="early")
        self.assertEqual((started, self.ns["pending_reconciliation"]()), ([], []))
        real = self.proj.AddRenderJob  # the cancel arrives between the check and the start
        self.proj.AddRenderJob = lambda: (Path(self.ns["CANCEL"]) / "late").write_text("stop") and real()
        r = self.render(rid="late")
        self.assertEqual((r["completed"], r["stop_reason"], r["render_ended"], started), (False, "cancel_file", True, []))

    def clock(self):
        class T:
            t = 0.0

            def __getattr__(s, k):
                return getattr(time, k)

            def time(s):
                return s.t

            def sleep(s, x):
                s.t += 1
        self.ns["time"] = T()

    def test_rs7_a_stop_that_resolve_confirms(self):
        self.clock()
        os.environ["FAKE_RENDER_MODE"] = "slow"
        r = self.render(max_seconds=5)
        self.assertEqual((r["completed"], r["stop_reason"], r["render_ended"], r["stop_returned"]), (False, "max_seconds", True, True))

    def test_rs7_a_stop_that_resolve_does_not_confirm(self):
        self.clock()
        os.environ["FAKE_RENDER_MODE"] = "slow"
        self.proj.StopRendering = lambda: False
        with self.assertRaisesRegex(self.ns["Uncertain"], "still reports a render"):
            self.render(max_seconds=5)
        self.assertEqual(self.ns["pending_reconciliation"](), [self.pid])
        self.assertEqual(len(self.proj.GetRenderJobList()), 1)  # left visible on the Deliver page


class Readings(unittest.TestCase):
    """The studio in this process, over the fake bridge."""

    @classmethod
    def setUpClass(cls):
        cls.S = S = Studio(prefix="cw-f4b1r-r-")
        cls.A, cls.p, cls.b, cls.assets = S.studio()
        cls.E = ED.Editing(Store(S.tmp / "data" / "cw.sqlite3"), S.tmp / "data", ED.BridgeClient(S.root))
        cls.E.readings = lambda path: dict(OK)
        cls.bind = cls.E.binding(cls.A, cls.p)

    @classmethod
    def tearDownClass(cls):
        cls.S.close()

    def latest(self):
        with self.E.store._conn() as c:
            return self.E.latest(c, self.bind["id"], "main")

    def log(self):
        with self.E.store._conn() as c:
            return [(r["source"], r["revision"]) for r in c.execute("SELECT source, revision FROM edit_revision_log WHERE binding_id=? ORDER BY id", (self.bind["id"],))]

    def test_ti3_reads_that_would_finish_in_the_wrong_order(self):
        E, real, entered, second_done, slow = self.E, self.E.observe, threading.Event(), threading.Event(), []

        def observe(bind, snap, source, op_id=None):
            if not slow:  # the first reading is held just before it is stored
                slow.append(1)
                entered.set()
                second_done.wait(0.7)
            return real(bind, snap, source, op_id)
        E.observe = observe
        try:
            a = threading.Thread(target=lambda: E.refresh(self.A, self.p))
            a.start()
            entered.wait(5)
            FL.gui_clip_color("V1", 0, "Lime")
            b = threading.Thread(target=lambda: (E.refresh(self.A, self.p), second_done.set()))
            b.start()
            a.join(10), b.join(10)
        finally:
            E.observe = real
        self.assertEqual(self.latest(), E.refresh(self.A, self.p)["revision"])

    def test_ti1_foreign_readings_are_refused(self):
        E, call, n = self.E, self.E.client.call, len(self.log())
        for change, why in ((lambda r: r["identity"].update(project_id="p_other"), "another Resolve project"), (lambda r: r["identity"].update(project_uid="other"), "another Resolve project"),
                            (lambda r: r.pop("identity"), "another Resolve project"), (lambda r: r["snapshot"].update(name="other"), "it shows timeline"),
                            (lambda r: r["snapshot"].update(length=1), "own revision")):
            def bad(op, args, timeout=30, change=change):
                st, res = call(op, args, timeout)
                change(res["result"])
                return st, res
            E.client.call = bad
            try:
                with self.assertRaisesRegex(Conflict, why):
                    E.refresh(self.A, self.p)
            finally:
                E.client.call = call
            self.assertFalse(E.client.lock.locked())
        self.assertEqual(len(self.log()), n)

    def test_ti1_an_edit_whose_answer_cannot_be_tied_needs_reconciliation(self):
        E, call = self.E, self.E.client.call

        def bad(op, args, timeout=30):
            st, res = call(op, args, timeout)
            if op == "add_track":
                res["result"]["identity"]["project_uid"] = "other"
            return st, res
        rev = E.refresh(self.A, self.p)["revision"]
        E.client.call = bad
        try:
            o = E.execute(self.A, self.p, {"request_id": rid(), "op": "add_track", "args": {"kind": "video"}, "expected_revision": rev})
        finally:
            E.client.call = call
        self.assertEqual((o["status"], self.latest()), ("needs_reconciliation", rev))
        with E.store._conn() as c:
            c.execute("UPDATE edit_ops SET status='reconciled' WHERE id=?", (o["id"],))
        E.refresh(self.A, self.p)

    def test_ti4_sc1_manual_edit_before_an_import(self):
        E = self.E
        E.refresh(self.A, self.p)
        FL.gui_clip_color("V1", 0, "Teal")
        shutil.copy(self.S.root / "media" / self.A / "a.mp4", self.S.root / "media" / self.A / "extra.mp4")
        o = E.execute(self.A, self.p, {"request_id": rid(), "op": "import_assets", "args": {"files": ["extra.mp4"]}})
        self.assertEqual((o["status"], self.log()[-1][0]), ("done", "external"), o)
        r = o["result"]["resources"]
        self.assertEqual((r["interruptible"], r["stopped"]), (False, None))
        self.assertGreaterEqual(r["samples"], 1)
        sent = self.S.bridge.requests
        E.readings = lambda path: dict(HOT)
        try:
            with self.assertRaisesRegex(Conflict, "Nothing was sent"):
                E.execute(self.A, self.p, {"request_id": rid(), "op": "import_assets", "args": {"files": ["b.mp4"]}})
        finally:
            E.readings = lambda path: dict(OK)
        self.assertEqual(self.S.bridge.requests, sent)

    def test_ti7_older_bridge(self):
        E, cfg = self.E, self.E.client.cfg
        E.client.cfg = lambda: dict(cfg(), version="2.3.1")
        try:
            with self.assertRaisesRegex(Conflict, "version 2.3.1"):
                E.refresh(self.A, self.p)
            self.assertEqual(E.client.status()["state"], "connected")  # only the status question is sent (the fake answers as 2.4)
        finally:
            E.client.cfg = cfg


class Marks(unittest.TestCase):
    def test_ti5_marks(self):
        import test_f4a as f4a
        S = Studio(prefix="cw-f4b1r-m-")
        self.addCleanup(S.close)
        T = type("T", (f4a.F4aApp,), {"runTest": lambda s: None})
        T.S, T.c = S, S.c
        d = S.root / "media" / S.A
        d.mkdir(parents=True, exist_ok=True)
        for n in ("a.mp4", "b.mp4", "r30.mp4"):
            make_clip(d / n, size="320x240", rate=30 if n[0] == "r" else 25)
        p, b, assets, u = T().assembled()
        FL.gui_trim_end("V1", 0, 10, tl="cut-1")
        r = S.c.call("POST", u, {})[1]
        x = next(x for x in r["discrepancies"] if x["kind"] == "shorter")
        mark = lambda rev: S.c.call("POST", f"{u}/marks", {"digest": x["digest"], "intended": True, "revision": rev})  # noqa: E731
        self.assertEqual(S.c.call("POST", f"{u}/marks", {"digest": x["digest"], "intended": True})[0], 400)
        self.assertEqual(mark("0" * 64)[0], 409)
        self.assertEqual(mark(r["revision"])[1]["counts"]["intended"], 1)
        # in this process: the same facts on a timeline with the same name and another Resolve id
        store = Store(S.tmp / "data" / "cw.sqlite3")
        E = ED.Editing(store, S.tmp / "data", ED.BridgeClient(S.root))
        chk, real = tc.TimelineCheck(store, E), E.snap_of
        self.assertEqual(chk.stored(S.A, p)["counts"]["intended"], 1)
        E.snap_of = lambda *a: dict(real(*a), unique_id="another")
        self.assertEqual(chk.stored(S.A, p)["counts"]["intended"], 0)
        with self.assertRaisesRegex(Conflict, "cannot be tied"):
            chk.mark(S.A, p, {"digest": x["digest"], "intended": True, "revision": r["revision"]})
        E.snap_of = real
        # a reading that arrives between the check and the write must wait, so no mark lands on a newer reading
        done, comp = [], chk._compute

        def compute(c, *a):
            out = comp(c, *a)
            if not done:
                done.append(1)

                def other():
                    with store._conn() as k:
                        k.execute("PRAGMA busy_timeout=50")
                        try:
                            k.execute("BEGIN IMMEDIATE")
                            done.append("wrote")
                        except Exception as e:  # noqa: BLE001
                            done.append(str(e))
                t = threading.Thread(target=other)
                t.start()
                t.join(5)
            return out
        chk._compute = compute
        chk.mark(S.A, p, {"digest": x["digest"], "intended": False, "revision": r["revision"]})
        self.assertEqual(done, [1, "database is locked"])

    def test_ti5_uncertain_and_counted_facts(self):
        near = expect(("s1", 2, "a", 0, 50), ("s2", 2, "a", 40, 90))
        r = tc.compare(near, LAND, snapshot([item("a", 0, 20, 70), item("a", 50, 40, 90)]))
        x = next(x for x in r["discrepancies"] if x["uncertain"])
        chk = tc.TimelineCheck(None, None)
        rep = {"revision": "r", "identity": {"snapshot_verified": True, "timeline_unique_id": "t"}, "discrepancies": [dict(x, intended=None)]}
        chk._compute = lambda c, b, p: rep
        with self.assertRaisesRegex(Conflict, "not certain"):
            chk._mark(None, "b", "p", {"digest": x["digest"], "intended": True, "revision": "r"}, None)
        one = expect(("s1", 4, "a", 0, 100))
        dig = []
        for off in (0, 1):  # one of two pieces disabled: the count is the same, the piece is not
            its = [item("a", 0, 0, 50), item("a", 50, 50, 100)]
            its[off]["enabled"] = False
            dig.append(next(x["digest"] for x in tc.compare(one, LAND, snapshot(its))["discrepancies"] if x["kind"] == "disabled_item"))
        self.assertNotEqual(*dig)



class Metadata(unittest.TestCase):
    """Synthetic test patterns; the contradiction is written into the container's header afterwards."""

    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="cw-f4b1r-f-"))
        make_clip(cls.d / "r3.mp4", 12, size="1072x1904", rate=30)
        make_clip(cls.d / "hd.mp4", 12, size="1920x1080")
        ffmpeg("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=25", "-frames:v", 12, "-vf", "setsar=4/3", "-c:v", "libx264", "-pix_fmt", "yuv420p", cls.d / "sar.mp4")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def measure(self, f):
        fx = fo.Footage(None, pressure=lambda: 1, thermal=lambda: 0)
        fx.level = 1
        return fx._measure(shutil.which("ffprobe"), f, 1)

    def patched(self, name, header=None, sample=None):
        """A copy whose container states another height. The stream is not touched."""
        d = bytearray((self.d / name).read_bytes())
        if header:
            i = d.index(b"tkhd") - 4  # the first track is the picture
            struct.pack_into(">I", d, i + struct.unpack_from(">I", d, i)[0] - 4, header << 16)
        if sample:
            struct.pack_into(">H", d, d.index(b"avc1", d.index(b"stsd")) - 4 + 34, sample)
        f = self.d / ("p_%s_%s_%s" % (header, sample, name))
        f.write_bytes(d)
        return f

    def v(self, P, *keys):
        return [P[k]["value"] for k in keys]

    def test_fi1_fi2_the_r3_case(self):
        P, t = self.measure(self.patched("r3.mp4", 1905, 1905))
        self.assertEqual(self.v(P, "container_width", "container_height", "sample_width", "sample_height", "width", "height", "display_height"),
                         [1072, 1905, 1072, 1905, 1072, 1904, 1904])
        self.assertIn("video stream", P["height"]["source"])
        self.assertIn("track header", P["container_height"]["source"])
        (text,) = P["contradictions"]["value"]
        for part in ("track header says 1072×1905", "sample description says 1072×1905", "stream says 1072×1904", "does not know which is right"):
            self.assertIn(part, text)
        F_ = []
        fo.Footage._format(lambda s, x, **k: F_.append((s, x)), P, lambda k: P[k]["value"], t, [], None)
        self.assertIn(("format_review", text), F_)
        P, _ = self.measure(self.patched("r3.mp4", None, 1905))
        self.assertNotIn("track header", P["contradictions"]["value"][0])

    def test_fi2_no_false_contradiction(self):
        for name in ("r3.mp4", "hd.mp4", "sar.mp4"):
            P, _ = self.measure(self.d / name)
            self.assertIsNone(P["contradictions"]["value"], (name, P["contradictions"]))
            self.assertEqual(P["contradictions"]["source"], "none between the compared values")
        P, _ = self.measure(self.d / "hd.mp4")
        self.assertEqual(self.v(P, "height", "sample_height"), [1080, 1080])
        self.assertIn(P["coded_height"]["value"], (1080, 1088))  # depends on what this ffprobe states; its label is what matters
        P, _ = self.measure(self.d / "sar.mp4")
        self.assertEqual((self.v(P, "width", "display_width"), round(P["container_width"]["value"])), ([320, 427], 427))

    def test_fi2_frame_count_and_clean_aperture(self):
        base = {k: fo.prop(x, "measured", "t") for k, x in (("width", 1920), ("height", 1080), ("frame_count", 100), ("pixel_aspect", None))}
        P = dict(base)
        fo.add_container(P, {"track_size": [1904, 1072], "sample_size": [1920, 1080], "clean_aperture": [1904, 1072]}, None, 100)
        self.assertIsNone(P["contradictions"]["value"])
        fo.add_container(P, {"track_size": [1920, 1080], "sample_size": [1920, 1080]}, None, 99)
        self.assertIn("lists 100 frames; 99", P["contradictions"]["value"][0])
        fo.add_container(P, None, "no index found")
        self.assertEqual((P["contradictions"]["source"], P["container_height"]["basis"]), ("not compared: no index found", "unavailable"))

    def test_fi3_rates_name_their_method(self):
        tick = fo.Fraction(1, 90000)
        ticks, x = [], 0
        for n in range(440):  # the shape of R3: 435 frames of 1500 ticks and five longer ones
            ticks.append(x)
            x += 1650 if n in (100, 180, 260, 340, 420) else 1500
        P = {"nominal_frame_rate": {"value": 60.0}, "average_frame_rate": {"value": 59.9}}
        t = fo.timing_state(ticks, True)
        fo.rates(P, t, ticks, tick)
        self.assertEqual((len(t["rates"]), t["one_rate"], len({r["method"] for r in t["rates"]})), (4, False, 4))
        self.assertEqual(t["rate_range"][1], 60.0)
        self.assertIn("not known", t["rate_note"])
        ticks = [3000 * n for n in range(100)]
        t = fo.timing_state(ticks, True)
        fo.rates({"nominal_frame_rate": {"value": 30.0}, "average_frame_rate": {"value": 30.0}}, t, ticks, tick)
        self.assertEqual((t["one_rate"], t["rate_range"]), (True, [30.0, 30.0]))

    def test_fi5_broken_or_huge_headers_never_fail_an_inspection(self):
        raw = (self.d / "hd.mp4").read_bytes()
        f = self.d / "broken.mp4"
        i = raw.index(b"stsd")
        for data, why in ((b"", "no index"), (raw[:40], "no index"), (raw[:i + 12] + b"\xff\xff\xff\xff" + raw[i + 16:], "broken|read"),
                          (raw.replace(b"vide", b"xxxx"), "identified"), (struct.pack(">I4s", 24, b"moov") + struct.pack(">I4sI4s", 8, b"free", 99, b"trak"), "broken")):
            f.write_bytes(data)
            box, why_not = mp4.video_track(f, 1)
            self.assertIsNone(box)
            self.assertRegex(why_not, why)
        old, mp4.MAX_MOOV = mp4.MAX_MOOV, 10
        boxes, mp4.MAX_BOXES = mp4.MAX_BOXES, 10000
        try:
            self.assertIn("larger", mp4.video_track(self.d / "hd.mp4", 1)[1])
            P, _ = self.measure(self.d / "hd.mp4")  # the inspection itself still works
            self.assertEqual((P["height"]["value"], P["container_height"]["value"]), (1080, None))
            mp4.MAX_MOOV, mp4.MAX_BOXES = old, 3
            self.assertIn("too many", mp4.video_track(self.d / "hd.mp4", 1)[1])
        finally:
            mp4.MAX_MOOV, mp4.MAX_BOXES = old, boxes


class Touched(unittest.TestCase):
    """FI4 on a real file entry: what opening a clip elsewhere does, and what an exchanged content with the old date does."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-f4b1r-t-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        store = Store(self.tmp / "cw.sqlite3")
        self.b = store.create_brand({"name": "Fictional"})["id"]
        self.p = store.create_project(self.b, {"name": "Fictional", "summary": "", "status": "active", "creative_direction": ""})["id"]
        E = ED.Editing(store, self.tmp, ED.BridgeClient(self.tmp / "bridge"))
        E.media_dir(self.b).mkdir(parents=True)
        self.f = E.media_dir(self.b) / "x.mp4"
        make_clip(self.f, 20)
        self.fx, self.store = fo.Footage(store, None, E, pressure=lambda: 1, thermal=lambda: 0), store
        self.runs, real = [], self.fx._measure
        self.fx._measure = lambda *a: self.runs.append(1) or real(*a)

    def insp(self):
        return self.fx.inspect(self.b, self.p, {"source": "studio", "ref": "x.mp4"})

    def state(self):
        with self.store._conn() as c:
            return self.fx.file_state(c, self.b, self.p, "studio", "x.mp4")

    def test_fi4(self):
        a = self.insp()
        self.assertEqual((a["state"], a["confirmed"], len(self.runs)), ("inspected", False, 1))
        os.chmod(self.f, 0o640)
        s = self.state()
        self.assertEqual((s["state"], s["unconfirmed"]), ("stale", True))
        b = self.insp()
        self.assertEqual((b["state"], b["confirmed"], b["unconfirmed"], len(self.runs)), ("inspected", True, False, 1))  # read and compared, not measured again
        self.assertEqual(b["inspection"]["properties"], a["inspection"]["properties"])
        self.assertEqual(b["inspection"]["resources"]["facts_from"], a["inspection"]["id"])
        st, data = self.f.stat(), bytearray(self.f.read_bytes())
        data[-10] ^= 1
        self.f.write_bytes(data)
        os.utime(self.f, ns=(st.st_atime_ns, st.st_mtime_ns))  # same size, old date
        self.assertTrue(self.state()["unconfirmed"])
        c = self.insp()
        self.assertEqual((c["confirmed"], len(self.runs)), (False, 2))  # other bytes: everything is measured again
        self.assertNotEqual(c["inspection"]["identity"]["sha256"], a["inspection"]["identity"]["sha256"])
        os.utime(self.f, (5, 5))
        self.assertEqual((self.state()["state"], self.state()["unconfirmed"]), ("changed", False))


class LiveSession(unittest.TestCase):
    """SC2-SC4 with a simulated clock."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-f4b1r-s-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.t, self.now = 1000.0, dict(OK)
        self.kw = dict(clock=lambda: self.t, read=lambda: dict(self.now), sleep=self.wait)

    def wait(self, s):
        self.t += s

    def open(self, name="s", minutes=90):
        return ss.Session.open(self.tmp / name, minutes * 60, **self.kw)

    def again(self, name="s"):
        return ss.Session(self.tmp / name, **self.kw)  # as after a restart of the script

    def test_sc2_founder_time_counts_and_nothing_starts_late(self):
        s = self.open()
        with s.step("S2", 300):
            self.wait(200)
        self.wait(80 * 60)  # the founder watches clips; no script runs
        s = self.again()
        with self.assertRaisesRegex(ss.Refused, "checkpoint"):
            with s.step("S4", 600):
                self.fail("started without enough time")
        with s.step("S4", 300):
            pass
        self.wait(10 * 60)
        with self.assertRaisesRegex(ss.Refused, "deadline has passed"):
            with s.step("S5", 1):
                self.fail("started after the deadline")
        self.wait(3600)
        st = s.status()
        self.assertEqual((st["closed"], st["done"], st["left_s"]), ("the deadline has passed", ["S2", "S4"], 0.0))
        self.assertEqual(st["elapsed_s"], 200 + 5400)  # the session ended when it was found closed; it does not go on growing
        for bad in (91, 0, -1):
            with self.assertRaises(ss.Refused):
                self.open("x", bad)
        with self.assertRaisesRegex(ss.Refused, "never reused"):
            self.open()

    def test_sc2_the_f4b1_times_would_have_been_stopped(self):
        s = self.open()
        self.wait(88 * 60)  # 21:55:26 to 23:23: S6
        with s.step("S6", 60):
            pass
        self.wait(13 * 60)
        with self.assertRaises(ss.Refused):
            with s.step("S6b", 60):
                self.fail("S6b ran 102 minutes after the start in F4-B.1")

    def test_sc2_overrun_failure_and_clock(self):
        s = self.open("a")
        with self.assertRaisesRegex(ss.Refused, "after its time"):
            with s.step("S2", 10):
                self.wait(11)
        self.assertEqual((s.status()["done"], s.status()["closed"]), ([], "step S2 ran past its time"))
        s = self.open("b")
        with self.assertRaises(ZeroDivisionError):
            with s.step("S2", 10):
                1 / 0
        with self.assertRaisesRegex(ss.Refused, "already ran"):
            with s.step("S2", 10):
                self.fail("a failed step was repeated")
        self.t -= 60
        with self.assertRaisesRegex(ss.Refused, "backwards"):
            with s.step("S3", 10):
                self.fail("ran with a clock that went backwards")
        s = self.open("c")
        self.now = dict(HOT)
        with self.assertRaisesRegex(ss.Refused, "already warm"):
            with s.step("S2", 10):
                self.fail("ran warm")
        self.now = dict(OK, swap=None)
        with self.assertRaisesRegex(ss.Refused, "unavailable"):
            self.open("d")

    def test_sc3_resume(self):
        s = self.open()
        with s.step("S2", 10):
            pass
        s._add("step", name="S4", budget_s=60)  # the script was killed inside S4
        s = self.again()
        with self.assertRaisesRegex(ss.Refused, "never ended"):
            with s.step("S5", 10):
                self.fail("ran beside an open step")
        go = lambda words="continue with S5 (fictional)", n="t": ss.Session.resume(self.tmp / n, self.tmp / "s", words, **self.kw)  # noqa: E731
        with self.assertRaisesRegex(ss.Refused, "still open"):
            go()
        s.close("pause")
        with self.assertRaisesRegex(ss.Refused, "never ended"):
            go()
        with self.assertRaisesRegex(ss.Refused, "written down"):
            s.settle("S4", " ")
        s.settle("S4", "timeline exists, revision read (fictional)")
        with self.assertRaisesRegex(ss.Refused, "words"):
            go(" ")
        self.wait(86400)
        n = go()
        self.assertEqual((n.status()["done"], n.status()["elapsed_s"]), (["S2", "S4"], 0.0))
        with self.assertRaisesRegex(ss.Refused, "already ran"):
            with n.step("S4", 10):
                self.fail("a finished step ran again")
        with self.assertRaisesRegex(ss.Refused, "already resumed"):
            go(n="u")

    def test_sc4_watch_and_coverage(self):
        s, said, n = self.open(minutes=10), [], []
        self.assertIsNone(s.watch("playback", stop=lambda: n.append(1) or len(n) > 12, say=said.append))
        self.wait(240)  # nobody watches
        c = s.coverage()
        self.assertEqual((c["passed_s"], c["watched_s"], c["not_watched_s"], c["readings"]), (300, 60, 240, 12))
        self.assertNotIn("complete", c["text"])
        self.assertIn("deadline", s.watch("playback", say=said.append))
        self.assertIn("STOP", said[-1])
        self.assertLessEqual(s.status()["over_s"], ss.EVERY_S)
        s = self.open("hot")
        real = self.kw["sleep"]
        s.sleep = lambda x: (real(x), self.now.update(thermal=1))
        self.assertEqual(s.watch("playback", say=said.append), "thermal level reached 1")
        self.assertIn("Nothing was stopped for you", said[-1])
        self.assertEqual(self.again("hot").status()["closed"], "thermal level reached 1")
        self.now = dict(OK)
        s = self.open("gap")
        s.sleep = lambda x: real(600)  # the computer slept
        n.clear()
        s.watch("playback", stop=lambda: n.append(1) or len(n) > 1, say=said.append)
        self.assertEqual(s.coverage()["watched_s"], 0)


if __name__ == "__main__":
    unittest.main()
