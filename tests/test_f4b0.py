"""F4-B.0 real-footage preflight: safety corrections K1-K9 and the sanitised evidence (docs/F4B0_ACCEPTANCE.md; criteria in 120eced first).

SYNTHETIC media, SIMULATED resource readings and the FAKE Resolve. No founder clip is read here: the only founder-related input is the
committed, sanitised evidence file. This is not evidence about real Resolve behaviour.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import REPO  # noqa: E402
from test_f4a import EXP, GOOD, LAND, expect, item, snapshot  # noqa: E402
from w3b_fixture import FL, Studio, make_clip, rid  # noqa: E402

from cw import editing as ED  # noqa: E402
from cw import footage as fo  # noqa: E402
from cw import media, resources as rs, timeline_check as tc  # noqa: E402
from cw.store import Conflict, Store  # noqa: E402

G = rs.GIB
OK = {"pressure": 1, "thermal": 0, "swap": 1 * G, "free": 100 * G}
spec = importlib.util.spec_from_file_location("preflight", REPO / "experiments" / "012-real-footage-preflight" / "preflight.py")
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)


class Resources(unittest.TestCase):
    def test_k2_start_and_stop_rules(self):
        self.assertIsNone(rs.start_problem(OK))
        self.assertIsNone(rs.stop_problem(OK, OK))
        for k, v in (("pressure", 2), ("pressure", 4), ("thermal", 1), ("free", 19 * G), *((k, None) for k in OK)):
            self.assertTrue(rs.start_problem(dict(OK, **{k: v})), (k, v))
        self.assertTrue(rs.start_problem(dict(OK, swap=3 * G), 2 * G))
        for k, v in (("pressure", 2), ("pressure", 4), ("thermal", 1), ("thermal", 2), ("swap", 5.1 * G), ("free", 9 * G), *((k, None) for k in OK)):
            self.assertTrue(rs.stop_problem(dict(OK, **{k: v}), OK), (k, v))
        self.assertIsNone(rs.stop_problem(dict(OK, swap=4.9 * G, free=11 * G), OK))  # F4-B.1R RS4: thermal 1 is now a stop, above

    def test_k2_guard_stops_once_and_fails_closed(self):
        seq, hits = iter([OK, dict(OK, pressure=2), dict(OK, pressure=4)]), []
        g = rs.Guard(lambda: next(seq), hits.append)
        g.base = OK
        g.check(), g.check(), g.check(), g.check()  # the fourth reading raises StopIteration
        self.assertEqual((hits, g.why, g.samples), (["memory pressure became elevated"], "memory pressure became elevated", 4))
        g = rs.Guard(lambda: 1 / 0, hits.append, every=0.02).start(OK)
        time.sleep(0.3)
        self.assertIn("readings failed", g.close()["stopped"])
        n = g.samples
        time.sleep(0.1)
        self.assertEqual(g.samples, n)  # nothing is sampled after close

    def test_readings_on_this_computer_are_readable(self):
        self.assertTrue(all(v is not None for v in rs.readings("/").values()))


class Gate(unittest.TestCase):
    def test_k3_one_heavy_operation(self):
        g = media.MediaGate()
        with g.other():
            with self.assertRaises(media.HeavyWork):
                with g.render():
                    self.fail("rendered beside another operation")
        self.assertTrue(g.try_inspect())
        with self.assertRaises(media.HeavyWork):
            with g.render():
                self.fail("rendered beside an inspection")
        g.done_inspecting()
        order = []

        def analysis():
            with g.other(wait_render=True):
                order.append("analysis")
        with g.render():
            self.assertFalse(g.try_inspect())
            for again in (g.render, g.other):
                with self.assertRaises(media.HeavyWork):
                    with again():
                        self.fail("two heavy operations")
            t = threading.Thread(target=analysis)
            t.start()
            time.sleep(0.2)
            self.assertEqual(order, [])
            order.append("render ends")
        t.join(5)
        self.assertEqual((order, g.busy()), (["render ends", "analysis"], False))


class Steady(unittest.TestCase):
    """K1 on the real inspector with simulated pressure."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="cw-f4b0-"))
        self.f = self.d / "a.mp4"
        make_clip(self.f, 20)
        self.old, fo.RECHECK_S = fo.RECHECK_S, 0.0

    def tearDown(self):
        fo.RECHECK_S = self.old
        fo.shutil.rmtree(self.d, ignore_errors=True)

    def test_k1_pressure_rising_while_hashing_or_probing(self):
        ident, _ = fo.stat_of(self.f)
        slow = self.d / "probe"
        slow.write_text("#!/bin/sh\nexec sleep 30\n")
        slow.chmod(0o755)
        for level, why in ((2, "rose"), (4, "rose"), (None, "could not be read")):
            fx = fo.Footage(None, pressure=lambda: level)
            fx.level = 1
            with self.assertRaisesRegex(fo.Refused, why):
                fx._hash(self.f, ident)
            t0 = time.time()
            with self.assertRaisesRegex(fo.Refused, why):
                fx._measure(str(slow), self.f, 1)
            self.assertLess(time.time() - t0, 5)
            self.assertIsNone(fx.proc)
        fx = fo.Footage(None, pressure=lambda: 2)
        fx.level = 2  # started under elevated pressure (headers only, F4-A N6): the same level is not a rise
        self.assertEqual(len(fx._hash(self.f, ident)), 64)

    def test_k4_verification_ends_at_its_limit_or_on_a_stop(self):
        for deadline, stop, why in ((time.monotonic() - 1, lambda: None, "longer than"), (time.monotonic() + 60, lambda: "guard says stop", "guard says stop")):
            t0 = time.time()
            with self.assertRaisesRegex(ED.Stopped, why):
                ED._bounded(["sleep", "30"], deadline, stop)
            self.assertLess(time.time() - t0, 5)
        rc, out, err = ED._bounded(["sh", "-c", "echo out; echo err >&2; exit 3"], time.monotonic() + 60, lambda: None, True)
        self.assertEqual((rc, out, err), (3, b"out\n", b"err\n"))
        self.assertTrue(ED.verify_render(self.f, 320, 240, 25, 20, "required")[1])


class Renders(unittest.TestCase):
    """The studio in this process, on the fake bridge, so that the readings can be simulated."""

    @classmethod
    def setUpClass(cls):
        cls.S = S = Studio(prefix="cw-f4b0-r-")
        cls.A, cls.p, cls.b, cls.assets = S.studio()
        cls.store = Store(S.tmp / "data" / "cw.sqlite3")
        cls.E = ED.Editing(cls.store, S.tmp / "data", ED.BridgeClient(S.root))
        cls.rev = S.snap(cls.b)["revision"]
        cls.good = S.tmp / "good.mp4"
        make_clip(cls.good, frames=S.snap(cls.b)["length"], size="320x320")
        os.environ["FAKE_RENDER_SRC"] = str(cls.good)

    @classmethod
    def tearDownClass(cls):
        for k in ("FAKE_RENDER_MODE", "FAKE_RENDER_SRC"):
            os.environ.pop(k, None)
        cls.S.close()

    def setUp(self):
        self.E.guard_s, self.now = 0.05, dict(OK)
        self.E.readings = lambda path: dict(self.now)
        os.environ["FAKE_RENDER_MODE"] = "complete"
        self.sent = self.S.bridge.requests

    def render(self, name):
        return self.E.execute(self.A, self.p, {"request_id": rid(), "op": "render", "expected_revision": self.rev,
                                               "args": {"output_name": name, "width": 320, "height": 320, "max_seconds": 60}})

    def done(self, o):
        t0 = time.time()
        while time.time() - t0 < 40:
            x = self.E.get_op(self.A, self.p, o["id"])
            if x["status"] != "pending" and not media.GATE.busy():
                return x
            time.sleep(0.05)
        self.fail("render still pending")

    def deliverables(self):
        d = self.S.tmp / "data" / "editing" / self.A / self.p
        return sorted(x.name for x in d.iterdir()) if d.exists() else []

    def test_k2_not_started(self):
        with self.store._conn() as c:
            n = c.execute("SELECT count(*) FROM edit_ops").fetchone()[0]
        for k, v in (("pressure", 2), ("thermal", 1), ("free", G), ("swap", None)):
            self.now = dict(OK, **{k: v})
            with self.assertRaisesRegex(Conflict, "Nothing was sent"):
                self.render("no")
        self.now = dict(OK)
        with media.GATE.other():
            with self.assertRaises(media.HeavyWork):
                self.render("no")
        with self.store._conn() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM edit_ops").fetchone()[0], n)
        self.assertTrue(self.E.client.lock.acquire(timeout=1))
        self.E.client.lock.release()

    def test_k2_normal_render_still_delivers_and_records_its_readings(self):
        before = self.deliverables()
        o = self.done(self.render("fine"))
        self.assertEqual(o["status"], "done", o)
        self.assertEqual(len(self.deliverables()), len(before) + 1)
        e = o["result"]["resources"]
        self.assertEqual((e["stopped"], e["start"]["pressure"]), (None, 1))
        self.assertGreaterEqual(e["samples"], 1)

    def test_k2_stopped_while_rendering(self):
        before = self.deliverables()
        os.environ["FAKE_RENDER_MODE"] = "slow"
        o = self.render("hot")
        time.sleep(0.4)
        self.assertEqual(self.E.get_op(self.A, self.p, o["id"])["status"], "pending")
        with self.assertRaises(Conflict):  # K3: no source frame beside a render (the bridge lock already refuses it here)
            self.E.source_frame(self.A, self.p, self.assets["a"], 1)
        self.now = dict(OK, thermal=2)
        x = self.done(o)
        self.assertEqual((x["status"], x["result"]["stop_reason"]), ("failed", "cancel_file"))
        self.assertIn("thermal level reached 2", x["error"])
        self.assertEqual(self.deliverables(), before)
        self.assertEqual(x["result"]["resources"]["stopped"], "thermal level reached 2")

    def test_k2_late_stop_after_the_file_was_finished(self):
        before, real = self.deliverables(), ED.verify_render

        def warm(*a):
            r = real(*a[:6])
            self.now = dict(OK, pressure=4)
            time.sleep(0.3)  # the file is complete and correct; the guard trips now
            return r
        ED.verify_render = warm
        try:
            x = self.done(self.render("late"))
        finally:
            ED.verify_render = real
        self.assertTrue(x["result"]["completed"])
        self.assertEqual(x["status"], "failed")
        self.assertIn("critical", x["error"])
        self.assertEqual(self.deliverables(), before)

    def test_k4_lost_answer_and_restart_leave_a_stop_request(self):
        call = self.E.client.call

        def lost(op, args, timeout=30):
            raise ED.BridgeLost("simulated")
        self.E.client.call = lost
        try:
            x = self.done(self.render("lost"))
        finally:
            self.E.client.call = call
        self.assertEqual(x["status"], "needs_reconciliation")
        self.assertTrue((self.S.root / "cancel" / x["request_id"]).is_file())
        body = {"request_id": rid(), "op": "render", "args": {}, "expected_revision": self.rev}
        oid = self.E._insert(self.E.binding(self.A, self.p), body, "0" * 64, {}, "main")  # as left by a stop during a render
        self.E.recover_interrupted()
        self.assertEqual(self.E.get_op(self.A, self.p, oid)["status"], "needs_reconciliation")
        self.assertIn("restarted", (self.S.root / "cancel" / body["request_id"]).read_text())
        with self.store._conn() as c:  # leave the shared fixture usable for the other tests
            c.execute("UPDATE edit_ops SET status='reconciled' WHERE status='needs_reconciliation'")


class Matching(unittest.TestCase):
    """SIMULATED snapshots in the bridge's shape."""

    def kinds(self, r):
        return sorted(d["kind"] for d in r["discrepancies"])

    def whats(self, r):
        return sorted(u["what"] for u in r["unknown"])

    def test_k5_ambiguity(self):
        twice = expect(("s1", 2, "a", 0, 50), ("s2", 2, "a", 0, 50))
        r = tc.compare(twice, LAND, snapshot([item("a", 0, 0, 50), item("a", 50, 0, 50)]))
        self.assertEqual((self.kinds(r), self.whats(r), [s["result"] for s in r["shots"]]), ([], ["ambiguous_match"] * 2, ["unknown"] * 2))
        near = expect(("s1", 2, "a", 0, 50), ("s2", 2, "a", 40, 90))  # handles overlap
        r = tc.compare(near, LAND, snapshot([item("a", 0, 0, 50), item("a", 50, 40, 90)]))
        self.assertEqual((self.kinds(r), self.whats(r)), ([], []))  # each fits one shot exactly: certain
        r = tc.compare(near, LAND, snapshot([item("a", 0, 20, 70), item("a", 50, 40, 90)]))
        self.assertIn("ambiguous_match", self.whats(r))
        d = [x for x in r["discrepancies"] if x["uncertain"]]
        self.assertTrue(d and all("uncertain" in x["text"] for x in d))
        one = tc.compare(twice, LAND, snapshot([item("a", 0, 0, 50)], length=100))
        self.assertIn("another shot uses the same frames", next(x["text"] for x in one["discrepancies"] if x["kind"] == "missing_shot"))

    def test_k6_discontinuous_ranges(self):
        one = expect(("s1", 4, "a", 0, 100))
        cases = {
            "split, nothing removed": ([item("a", 0, 0, 40), item("a", 40, 40, 100)], []),
            "one-frame readback slack": ([item("a", 0, 0, 39), item("a", 39, 40, 100)], []),
            "middle removed, hole closed": ([item("a", 0, 0, 40), item("a", 40, 60, 100)], ["shorter", "source_gap"]),
            "frames used twice": ([item("a", 0, 0, 60), item("a", 60, 40, 100)], ["longer", "source_repeated"]),
            "halves swapped": ([item("a", 0, 50, 100), item("a", 50, 0, 50)], ["pieces_rearranged"]),
            "middle replaced by its own start": ([item("a", 0, 0, 40), item("a", 40, 0, 20), item("a", 60, 60, 100)], ["source_gap", "source_repeated"]),
        }
        for name, (its, want) in cases.items():
            r = tc.compare(one, [], snapshot(its))
            self.assertEqual(self.kinds(r), want, name)
        two = expect(("s1", 4, "a", 0, 100), ("s2", 2, "b", 0, 50))
        r = tc.compare(two, [], snapshot([item("a", 0, 0, 50), item("b", 50, 0, 50), item("a", 100, 50, 100)]))
        self.assertEqual(self.kinds(r), ["pieces_rearranged"])  # another shot between the pieces; F4-A reported nothing

    def test_k7_missing_or_untraceable(self):
        title, other = item(None, 100, 0, 50, name="Title", mpi_uid=None), item(None, 100, 0, 50, name="x.mov", mpi_uid="mpi-9")
        first = GOOD[0][0]
        r = tc.compare(EXP, LAND, snapshot([first, title]))
        self.assertIn("missing_shot", self.kinds(r))  # a title cannot be the shot
        self.assertEqual([s["trace"] for s in r["shots"]], ["found", "missing"])
        r = tc.compare(EXP, LAND, snapshot([first, other]))
        self.assertNotIn("missing_shot", self.kinds(r))
        self.assertIn("missing_shot", self.whats(r))
        self.assertEqual([s["trace"] for s in r["shots"]], ["found", "untraceable"])
        r = tc.compare(expect(("s1", 2, "a", 0, 50), ("s2", 2, None, 0, 0)), LAND, snapshot([first]))
        self.assertEqual((r["shots"][1]["trace"], r["shots"][1]["result"]), ("untraceable", "unknown"))
        self.assertNotIn("missing_shot", self.kinds(r))


class Identity(unittest.TestCase):
    """K8, K9 through the server and the fake bridge."""

    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-f4b0-i-")

    @classmethod
    def tearDownClass(cls):
        cls.S.close()

    def test_k8_k9_identity(self):
        S, c = self.S, self.S.c
        A, p, b, assets = S.studio()
        u, pl = f"/api/brands/{A}/projects/{p}/production/timeline-check", f"/api/brands/{A}/projects/{p}/planning/plans"
        plan = c.call("POST", pl, {"from": "new"})[1]
        ct = plan["content"]
        ct["script"]["scenes"] = [{"id": "sc_one001", "title": "One (fictional)", "voiceover": "", "on_screen_text": "", "visual": "", "duration_s": None, "origin": "founder"}]
        ct["shot_list"]["shots"] = [{"id": "sh_aaaa1", "scene_id": "sc_one001", "framing": "Wide", "movement": "Static (tripod)", "subject": "Cup (fictional)",
                                     "duration_s": 2, "assets": "", "notes": "", "origin": "founder"}]
        st, r = c.call("PUT", f"{pl}/{plan['id']}", {"revision": plan["revision"], "content": ct, "deliverables": [{"key": "final_landscape", "aspect": "16:9", "target_length_s": None}]})
        self.assertEqual(st, 200, r)
        st, r = c.call("POST", u, {})
        self.assertEqual(st, 200, r)
        i = r["identity"]
        self.assertEqual((i["snapshot_verified"], i["revision"], i["timeline"], bool(i["timeline_unique_id"])), (True, S.snap(b)["revision"], "main", True))
        self.assertIn("transitions", r["not_compared"])
        old, d = r["revision"], r["discrepancies"][0]
        self.assertEqual(c.call("POST", f"{u}/marks", {"digest": d["digest"], "intended": True, "revision": old})[0], 200)
        FL.gui_clip_color("V1", 0, "Orange")  # the facts of the difference stay the same; the revision does not
        self.assertEqual(c.call("POST", u, {})[0], 200)
        st, r = c.call("POST", f"{u}/marks", {"digest": d["digest"], "intended": False, "revision": old})
        self.assertEqual((st, "read again" in r["error"]), (409, True), r)
        # in this process: a changed stored reading, a replaced timeline and a reading that is no longer the latest
        store = Store(S.tmp / "data" / "cw.sqlite3")
        E = ED.Editing(store, S.tmp / "data", ED.BridgeClient(S.root))
        real, chk = E.snap_of, tc.TimelineCheck(store, E)
        self.assertTrue(chk.stored(A, p)["identity"]["snapshot_verified"])
        E.snap_of = lambda *a: dict(real(*a), length=999)
        r = chk.stored(A, p)
        self.assertEqual((r["identity"]["snapshot_verified"], "snapshot_identity" in {x["what"] for x in r["unknown"]}), (False, True))
        E.snap_of = real
        with self.assertRaisesRegex(Conflict, "changed while"):
            chk._report(A, p, ("main", old))

    def test_k8_replaced_timeline(self):
        import test_f4a as f4a
        T = type("T", (f4a.F4aApp,), {"runTest": lambda s: None})
        S = self.S
        T.S, T.c = S, S.c
        d = S.root / "media" / S.A
        d.mkdir(parents=True, exist_ok=True)
        for n in ("a.mp4", "b.mp4", "r30.mp4"):
            make_clip(d / n, size="320x240", rate=30 if n[0] == "r" else 25)
        p, b, assets, u = T().assembled()
        self.assertIs(S.c.call("POST", u, {})[1]["identity"]["same_timeline_as_assembly"], True)
        t = next(t for t in f4a.F.P.cur.tls if t.name == "cut-1")
        t.GetUniqueId = lambda: "another-timeline"
        r = S.c.call("POST", u, {})[1]
        self.assertIs(r["identity"]["same_timeline_as_assembly"], False)
        self.assertEqual((r["result"], [x["what"] for x in r["unknown"]]), ("incomplete", ["timeline_replaced"]))


class Preflight(unittest.TestCase):
    EVIDENCE = REPO / "evidence" / "f4b0" / "preflight.json"

    def c(self, i, w, h, fps=30, size=1, audio=1, **k):
        V = dict(video_duration_s=10, orientation="landscape" if w > h else "portrait", width=w, height=h, display_width=w, display_height=h, audio_streams=audio,
                 video_codec="h264", average_frame_rate=fps, hdr=None)
        V.update(k.pop("V", {}))
        return dict({"id": i, "status": "inspected", "derived": False, "claps": False, "bytes": size, "timing": {"state": "constant_measured"},
                     "properties": {x: {"value": v} for x, v in V.items()}}, **k)

    def test_b3_selection_rule(self):
        cl = [self.c("C1", 1280, 720, claps=True), self.c("C2", 720, 1280, size=9), self.c("C3", 720, 1280, size=2), self.c("C4", 3840, 2160, derived=True),
              self.c("C5", 720, 1280, 60, V={"video_duration_s": 2})]
        self.assertEqual([x["id"] for x in pf.select(cl)], ["C1", "C3"])  # smaller of two equals; never the derived or the too short clip
        self.assertEqual(pf.select(cl[1:]), [])

    def test_p5_origin(self):
        self.assertEqual(pf.origin({"com.apple.quicktime.make": "x"}, False), "original_candidate")
        self.assertEqual(pf.origin({"encoder": "Lavf1", "com.apple.quicktime.make": "x"}, False), "re_encoded")
        self.assertEqual(pf.origin({"major_brand": "mp42"}, False), "undetermined")
        self.assertEqual(pf.origin({"com.apple.quicktime.make": "x"}, True), "derived")

    def test_p3_stops_without_opening_the_next_file(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "in").mkdir(), (d / "l").mkdir()
            for n in ("a.mp4", "b.mp4"):
                make_clip(d / "in" / n, 10)
            (d / "l" / "names.json").write_text(json.dumps({"folder": str(d / "in"), "files": ["a.mp4", "b.mp4"], "derived": [], "claps": []}))
            real, n = rs.readings, []
            rs.readings = lambda p: n.append(1) or dict(OK, thermal=1 if len(n) > 3 else 0)
            try:
                r = pf.inspect(d / "l")
            finally:
                rs.readings = real
            self.assertEqual([c["status"] for c in r["clips"]], ["inspected", "not_inspected"])
            self.assertNotIn("sha256", r["clips"][1])
            rs.readings = lambda p: dict(OK, swap=3 * G)
            try:
                with self.assertRaisesRegex(SystemExit, "swap"):
                    pf.inspect(d / "l")
            finally:
                rs.readings = real

    def test_b4_committed_evidence_is_sanitised(self):
        raw = self.EVIDENCE.read_text()
        d = json.loads(raw)
        texts = {"evidence": raw.replace(d["local_record_sha256"], "")}
        for f in ("docs/F4B0_ACCEPTANCE.md", "docs/F4B_PROTOCOL.md", "experiments/012-real-footage-preflight/preflight.py", "experiments/012-real-footage-preflight/README.md"):
            texts[f] = (REPO / f).read_text()
        local = Path.home() / "CW-F4B" / "preflight" / "names.json"  # only on the founder's computer
        names = [Path(n).stem for n in json.loads(local.read_text())["files"]] if local.is_file() else []
        for where, t in texts.items():
            for bad in (r"IMG_\d", r"/Users/", r"\b[0-9a-f]{64}\b", *map(re.escape, names)):
                self.assertIsNone(re.search(bad, t), (where, bad))
        for bad in (r"\d{4}-\d\d-\d\dT", r"(?i)iso6709", r"(?i)creation", r"(?i)iphone", r"\.(mp4|mov)\b"):
            self.assertIsNone(re.search(bad, texts["evidence"]), bad)
        self.assertEqual({c["sha256"] for c in d["clips"]}, {"recorded locally"})
        self.assertEqual((d["named_files"], d["inspected"], {c["unchanged"] for c in d["clips"]}), (12, 12, {True}))
        tracked = subprocess.run(["git", "ls-files", "evidence/f4b0", "experiments/012-real-footage-preflight"], cwd=REPO, capture_output=True, text=True).stdout.split("\n")
        self.assertEqual([x for x in tracked if x and not x.endswith((".json", ".txt", ".md", ".py"))], [])


if __name__ == "__main__":
    unittest.main()
