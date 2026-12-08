"""W3-B fixture tests F1-F16 (docs/W3B_ACCEPTANCE.md, criteria committed in 5d3f163 before this file).

FAKE Resolve: bridge v2.3 runs over experiments/009-editing-studio/fake_live.py in a thread of this process; the CW app is
the real server process. These tests prove CW's and the bridge's logic only, nothing about Resolve's behaviour. Workspaces
and media are fictional/synthetic.
"""
import json
import os
import re
import sqlite3
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w3b_fixture import BRIDGE, EXP9, REPO, F, FL, FakeBridge, Studio, make_clip, rid  # noqa: E402
import png  # noqa: E402

sys.path.insert(0, str(REPO))
from cw import editing as ED  # noqa: E402

EXP8 = REPO / "experiments" / "008-editing-engine"


class W3bBridge(unittest.TestCase):
    """F1: W3-A fixture tests against v2.3, and v2.3's additions."""

    def test_f01a_w3a_tests_on_v23(self):
        out = REPO / "evidence" / "w3b" / "f1_w3a_tests_on_v23.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        p = subprocess.run([sys.executable, "test_editing.py", "--v21", "--out", str(out)], cwd=EXP8, capture_output=True,
                           text=True, timeout=600, env=dict(os.environ, CW_BRIDGE_FILE=str(BRIDGE)))
        self.assertEqual(p.returncode, 0, p.stdout[-3000:] + p.stderr[-2000:])
        self.assertIn("150/150 passed (F: 120/120, v2.1-on-v2.2: 30/30)", p.stdout)

    def test_f01d_scratch_start_project_guard(self):
        """v2.3.1 (live setup): the bridge may leave the founder's start project only if it is named exactly
        CW-W3B-Scratch AND provably empty. Every other unregistered project stays protected (no switch, no save)."""
        with tempfile.TemporaryDirectory() as root:
            ns = FL.load(str(BRIDGE), root)
            F.reset()
            ns["R"] = F.Res()
            for d in (ns["MEDIA"], ns["STAGING"], ns["CANCEL"], ns["STATE_DIR"]):
                os.makedirs(d, exist_ok=True)
            d = ns["dispatch"]
            create = {"request_id": "c", "label": "x", "fps": "25", "width": 1920, "height": 1080}
            saves, orig_save = [], F.PM.SaveProject
            F.PM.SaveProject = lambda s_: saves.append(s_.cur.GetName()) or True
            self.addCleanup(setattr, F.PM, "SaveProject", orig_save)

            def founder_project(name, timeline=False, clip=False, bin_=False, job=False):
                p_ = F.P.CreateProject(name)  # opened by hand in Resolve (not through the bridge)
                if timeline:
                    p_.mp.CreateEmptyTimeline("t")
                if clip:
                    p_.mp.root.clips.append(F.MPI("/x.mp4"))
                if bin_:
                    p_.mp.root.subs = [F.Folder()]
                if job:
                    p_.jobs = {"j": {}}
                return p_
            protected = [("CW-W3A-A-20261207-193901", {}), ("My client film", {}), ("CW-W3B-scratch", {}),
                         ("CW-W3B-Scratch ", {}), ("CW-W3B-Scratch", {"timeline": True}), ("CW-W3B-Scratch", {"clip": True}),
                         ("CW-W3B-Scratch", {"bin_": True}), ("CW-W3B-Scratch", {"job": True})]
            for i, (name, kw) in enumerate(protected):
                F.P.projects.clear()
                cur = founder_project(name, **kw)
                with self.assertRaises(ns["Conflict"], msg=(name, kw)):
                    d("create_project", dict(create, request_id="c%d" % i, label="p%d" % i))
                self.assertIs(F.P.cur, cur, (name, kw))  # still open, nothing created
                self.assertEqual(list(F.P.projects), [name])
            self.assertEqual(saves, [])
            F.P.projects.clear()
            scratch = founder_project("CW-W3B-Scratch")
            pid = d("create_project", dict(create, request_id="ok", label="live"))["project_id"]
            self.assertEqual(F.P.cur.GetName(), "CW-W3B-live")
            self.assertEqual(scratch.GetTimelineCount(), 0)  # the scratch project was saved, never changed
            self.assertEqual(saves[0], "CW-W3B-Scratch")  # saved (unchanged) before switching; later saves are the bridge's own
            self.assertTrue(all(n.startswith("CW-W3B-") and n != "CW-W3B-Scratch" for n in saves[1:]), saves)
            # a registered project's name can never be adopted as scratch: the bridge refuses to create one so named
            with self.assertRaises(ns["Conflict"]):
                d("create_project", dict(create, request_id="dup", label="Scratch"))
            self.assertTrue(pid)

    def test_f01b_v23_additions(self):
        with tempfile.TemporaryDirectory() as root:
            ns = FL.load(str(BRIDGE), root)
            F.reset()
            ns["R"] = F.Res()
            for d in (ns["MEDIA"], ns["STAGING"], ns["CANCEL"], ns["STATE_DIR"]):
                os.makedirs(d, exist_ok=True)
            os.makedirs(os.path.join(ns["MEDIA"], "br_x"))
            open(os.path.join(ns["MEDIA"], "br_x", "a.mp4"), "wb").write(b"x")
            d = ns["dispatch"]
            pr = d("probe", {})
            self.assertEqual((pr["bridge"], len(pr["instance"])), ("2.3.1", 16))
            self.assertEqual(ns["PREFIX"], "CW-W3B-")
            self.assertTrue(ns["ROOT"] == root)
            pid = d("create_project", {"request_id": "c1", "label": "x", "fps": "25", "width": 1920, "height": 1080})["project_id"]
            d("import_assets", {"request_id": "i1", "project_id": pid, "assets": [{"asset_id": "A1x", "file": "br_x/a.mp4"}]})
            with self.assertRaises(ns["Bad"]):  # two folder levels are refused by the schema
                d("import_assets", {"request_id": "i2", "project_id": pid, "assets": [{"asset_id": "A2x", "file": "a/b/a.mp4"}]})
            d("build_timeline", {"request_id": "b1", "project_id": pid, "timeline": "main", "expected_revision": "absent",
                                 "segments": [{"asset_id": "A1x", "src_in": 0, "src_out": 40}]})
            jr = dict(ns["JRN"])
            tls = d("list_timelines", {"project_id": pid})["timelines"]
            self.assertEqual([t["name"] for t in tls], ["main"])
            rev = d("snapshot", {"project_id": pid, "timeline": "main"})["snapshot"]["revision"]
            st = d("export_still", {"project_id": pid, "timeline": "main", "frame": 10})
            self.assertTrue(st["revision_unchanged"])
            self.assertEqual(st["revision"], rev)
            self.assertTrue(st["file"].startswith(os.path.join(root, "staging", "stills") + os.sep))
            self.assertEqual(os.listdir(os.path.join(root, "staging", "stills")), [os.path.basename(st["file"])])
            self.assertEqual(ns["JRN"], jr)  # read-only ops are not journaled
            with self.assertRaises(ns["Bad"]):
                d("export_still", {"project_id": pid, "timeline": "main", "frame": 40})

    def test_f01c_watchdog_stops_orphaned_bridge(self):
        with tempfile.TemporaryDirectory() as root:
            launcher = ("import subprocess, sys; p = subprocess.Popen([sys.executable, sys.argv[1], sys.argv[2], sys.argv[3]]); "
                        "print(p.pid, flush=True); sys.stdin.readline()")
            env = dict(os.environ, CW_BRIDGE_ROOT=root)
            env.pop("CW_BRIDGE_NO_MAIN", None)
            L = subprocess.Popen([sys.executable, "-c", launcher, str(EXP9 / "fake_live.py"), str(BRIDGE), root],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
            child = int(L.stdout.readline())
            cfg = Path(root) / "bridge.json"
            try:
                t0 = time.time()
                while not cfg.exists() and time.time() - t0 < 10:
                    time.sleep(0.05)
                self.assertEqual(json.loads(cfg.read_text())["pid"], child)
                time.sleep(1.5)
                self.assertTrue(cfg.exists(), "bridge must keep running while its parent lives")
                L.stdin.write("\n")
                L.stdin.flush()
                L.wait(5)
                t0 = time.time()
                while cfg.exists() and time.time() - t0 < 6:
                    time.sleep(0.05)
                gone_s = time.time() - t0
                self.assertFalse(cfg.exists(), "watchdog did not stop the orphaned bridge")
                alive = True
                while alive and time.time() - t0 < 6:
                    try:
                        os.kill(child, 0)
                        time.sleep(0.05)
                    except ProcessLookupError:
                        alive = False
                self.assertFalse(alive, "orphaned bridge process still running")
                log = (Path(root) / "bridge.log").read_text()
                self.assertIn("parent process", log)
                self.assertLess(gone_s, 4)
            finally:
                try:
                    os.kill(child, 0)
                    os.kill(child, 15)  # only if the test failed: the exact PID this test started
                except ProcessLookupError:
                    pass


class W3bStatus(unittest.TestCase):
    """F4: connection states, against BridgeClient directly (CW never ends a process)."""

    def test_f04_connection_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            c = ED.BridgeClient(r)
            self.assertEqual(c.status()["state"], "not_running")
            dead = subprocess.Popen([sys.executable, "-c", "pass"])
            dead.wait()
            (r / "bridge.json").write_text(json.dumps({"host": "127.0.0.1", "port": 9, "token": "x", "pid": dead.pid}))
            self.assertEqual(c.status()["state"], "stale")
            sl = subprocess.Popen(["sleep", "60"])
            try:
                s = socket.socket()
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
                s.close()
                (r / "bridge.json").write_text(json.dumps({"host": "127.0.0.1", "port": port, "token": "x", "pid": sl.pid}))
                st = c.status()
                self.assertEqual(st["state"], "unresponsive")
                self.assertIn("does not end processes", st["detail"])
                self.assertIsNone(sl.poll(), "CW must not end the unresponsive process")
            finally:
                sl.kill()
                sl.wait()
            (r / "bridge.json").unlink()
            old = FakeBridge(r / "w3a", bridge_file=EXP8 / "cw_bridge.py")  # the W3-A v2.2.1 bridge
            try:
                st = ED.BridgeClient(r / "w3a").status()
                self.assertEqual(st["state"], "incompatible")
                self.assertEqual(st["probe"]["bridge"], "2.2.1")
            finally:
                old.stop()
            new = FakeBridge(r / "w3b")
            try:
                st = ED.BridgeClient(r / "w3b").status()
                self.assertEqual(st["state"], "connected")
                self.assertEqual((st["probe"]["product"], st["probe"]["bridge"]), ("FAKE Resolve", "2.3.1"))
                self.assertTrue(st["instance"])
                self.assertIsInstance(st["processes"], list)
            finally:
                new.stop()

    def test_f14a_cw_sends_no_signal_but_the_probe(self):
        src = (REPO / "cw" / "editing.py").read_text()
        kills = re.findall(r"os\.kill\([^)]*\)", src)
        self.assertEqual(kills, ["os.kill(pid, 0)"])
        self.assertNotIn("killpg", src)
        self.assertNotIn("send_signal", src)
        self.assertNotIn(".terminate(", src)


class W3bStudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio()
        cls.c = cls.S.c

    @classmethod
    def tearDownClass(cls):
        cls.S.close()

    def setUp(self):
        F.FAULT.clear()
        os.environ.pop("FAKE_RENDER_MODE", None)

    def db(self):
        return sqlite3.connect(self.S.tmp / "data" / "cw.sqlite3")

    def jrn(self):
        return len(self.S.bridge.ns["JRN"])

    # ---------- F2 workspace isolation
    def test_f02_workspace_isolation(self):
        S, c = self.S, self.c
        A, pA, bA, assets = S.studio()
        pB = S.project(S.B)
        bB = S.base(S.B, pB)
        cross = f"/api/brands/{S.B}/projects/{pA}/editing"
        for m, path, body in (("GET", cross, None), ("POST", cross + "/refresh", {}), ("GET", cross + "/media", None),
                              ("POST", cross + "/ops", {"request_id": rid(), "op": "add_track", "args": {"kind": "video"},
                                                        "expected_revision": "0" * 64}),
                              ("GET", cross + "/reconcile", None), ("POST", cross + "/bind", {"bridge_project_id": "p_x"})):
            self.assertEqual(c.call(m, path, body)[0], 404, path)
        bpid = c.call("GET", bA)[1]["binding"]["bridge_project_id"]
        self.assertEqual(c.call("POST", f"{bB}/bind", {"bridge_project_id": bpid})[0], 409)
        self.assertNotIn(bpid, [x["bridge_project_id"] for x in c.call("GET", f"{bB}/registry")[1]["projects"]])
        S.media(S.B, ("z.mp4",))
        st, _ = c.call("POST", f"{bB}/bind", {"create": {"label": "iso-b", "fps": "25", "width": 1920, "height": 1080},
                                              "request_id": rid()})
        self.assertEqual(st, 201)
        files = [f["file"] for f in c.call("GET", f"{bB}/media")[1]["files"]]
        self.assertEqual(files, ["z.mp4"])  # only workspace B's media folder
        self.assertNotIn("a.mp4", json.dumps(c.call("GET", f"{bB}/media")[1]))
        ov = c.call("GET", bB)[1]
        self.assertEqual((ov["ops"], ov["deliverables"]), ([], []))
        # an asset of workspace A's Resolve project is refused in B
        c.call("POST", f"{bB}/ops", {"request_id": rid(), "op": "import_assets", "args": {"files": ["z.mp4"]}})
        with self.db() as con:
            for sql in ("UPDATE edit_bindings SET brand_id='br_0000000000000000'", "UPDATE edit_bindings SET bridge_project_id='p_x'",
                        "UPDATE edit_bindings SET project_id='pr_0000000000000000'", "DELETE FROM edit_bindings"):
                with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                    con.execute(sql)

    # ---------- F3 explicit registration
    def test_f03_explicit_registration(self):
        S, c = self.S, self.c
        p = S.project()
        b = S.base(S.A, p)
        n = S.bridge.requests
        st, d = c.call("POST", f"{b}/ops", {"request_id": rid(), "op": "add_track", "args": {"kind": "video"}, "expected_revision": "0" * 64})
        self.assertEqual(st, 409)
        self.assertIn("not registered", d["error"])
        self.assertEqual(c.call("GET", b)[1]["binding"], None)
        self.assertEqual(S.bridge.requests, n)  # nothing sent
        self.assertEqual(c.call("POST", f"{b}/bind", {})[0], 400)
        self.assertEqual(c.call("POST", f"{b}/bind", {"bridge_project_id": "p_doesnotexist"})[0], 409)
        self.assertEqual(c.call("POST", f"{b}/bind", {"create": {"label": "x"}, "request_id": rid()})[0], 400)
        with self.db() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM edit_bindings WHERE project_id=?", (p,)).fetchone()[0], 0)

    # ---------- F5 snapshots
    def test_f05_snapshots_immutable_and_drawn_from_store(self):
        S, c = self.S, self.c
        A, p, b, _ = S.studio()
        r1 = c.call("POST", f"{b}/refresh")[1]
        r2 = c.call("POST", f"{b}/refresh")[1]
        self.assertFalse(r2["changed"])
        ov = c.call("GET", b)[1]
        self.assertEqual(ov["snapshot"], r1["snapshot"])
        with self.db() as con:
            bid = ov["binding"]["id"]
            self.assertEqual(con.execute("SELECT count(*) FROM edit_snapshots WHERE binding_id=?", (bid,)).fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT count(*) FROM edit_revision_log WHERE binding_id=?", (bid,)).fetchone()[0], 1)
            for sql in ("UPDATE edit_snapshots SET snapshot='{}'", "DELETE FROM edit_snapshots", "UPDATE edit_revision_log SET source='external'",
                        "DELETE FROM edit_revision_log"):
                with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                    con.execute(sql)

    # ---------- F6 validation
    def test_f06_validation_before_bridge_contact(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        A2, p2, b2, assets2 = S.studio()
        rev = S.snap(b)["revision"]
        n = S.bridge.requests
        bad = [
            {"request_id": rid(), "op": "explode", "args": {}, "expected_revision": rev},
            {"request_id": rid(), "op": "add_track", "args": {"kind": "video", "x": 1}, "expected_revision": rev},
            {"request_id": rid(), "op": "add_track", "args": {}, "expected_revision": rev},
            {"request_id": rid(), "op": "add_track", "args": {"kind": "subtitle"}, "expected_revision": rev},
            {"request_id": rid(), "op": "place_clip", "args": {"asset_id": assets["a"], "src_in": "0", "src_out": 9, "track": 1,
                                                                "record_frame": 200, "media": "both"}, "expected_revision": rev},
            {"request_id": rid(), "op": "place_clip", "args": {"asset_id": assets["a"], "src_in": 0, "src_out": 9, "track": 51,
                                                                "record_frame": 200, "media": "both"}, "expected_revision": rev},
            {"request_id": rid(), "op": "place_clip", "args": {"asset_id": assets["a"], "src_in": 9, "src_out": 9, "track": 1,
                                                                "record_frame": 200, "media": "both"}, "expected_revision": rev},
            {"request_id": "er_short", "op": "add_track", "args": {"kind": "video"}, "expected_revision": rev},
            {"request_id": rid(), "op": "add_track", "args": {"kind": "video"}},
            {"request_id": rid(), "op": "remove_items", "args": {"unique_ids": ["a/b"], "ripple": False}, "expected_revision": rev},
            {"request_id": rid(), "op": "remove_items", "args": {"unique_ids": ["x"], "ripple": "yes"}, "expected_revision": rev},
            {"request_id": rid(), "op": "import_assets", "args": {"files": ["../a.mp4"]}},
            {"request_id": rid(), "op": "render", "args": {"output_name": "x", "width": 100, "height": 1080, "max_seconds": 60},
             "expected_revision": rev},
            {"request_id": rid(), "op": "add_track", "args": {"kind": "video"}, "expected_revision": rev, "confirm": {"ripple": "no"}},
            {"request_id": rid(), "op": "place_clip", "args": {"asset_id": assets2["a"], "src_in": 0, "src_out": 9, "track": 1,
                                                                "record_frame": 200, "media": "both"}, "expected_revision": rev},
        ]
        for body in bad:
            st, d = c.call("POST", f"{b}/ops", body)
            self.assertEqual(st, 400, (body, d))
        self.assertEqual(S.bridge.requests, n, "an invalid request reached the bridge")

    # ---------- F7 stale and duplicate
    def test_f07_stale_and_duplicate(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        rev0 = S.snap(b)["revision"]
        st, o = S.op(b, "add_track", {"kind": "video"}, rev=rev0)
        self.assertEqual((st, o["status"]), (200, "done"))
        n, j = S.bridge.requests, self.jrn()
        st, d = S.op(b, "add_track", {"kind": "audio"}, rev=rev0)  # CW knows a newer revision
        self.assertEqual(st, 409)
        self.assertTrue(d["stale"])
        self.assertEqual(list(d["diff"]["tracks"].values()), ["added"])
        self.assertEqual((S.bridge.requests, self.jrn()), (n, j))
        # behind CW's back: a GUI edit; CW's latest revision is now stale for Resolve
        uid = FL.gui_clip_color("V1", 0, "Orange")
        st, d = S.op(b, "add_track", {"kind": "audio"})
        self.assertEqual(st, 409)
        self.assertTrue(d["stale"])
        self.assertEqual(d["op"]["status"], "refused")
        self.assertEqual(d["diff"]["changed"][uid]["fields"]["clip_color"], ["", "Orange"])
        rev = S.snap(b)["revision"]
        self.assertEqual(rev, d["current"])
        # identical retry replays from CW's record; no second bridge call, no change
        body = {"request_id": rid(), "op": "add_track", "args": {"kind": "audio"}, "expected_revision": rev}
        st, o1 = c.call("POST", f"{b}/ops", body)
        self.assertEqual(o1["status"], "done")
        n, rev2 = S.bridge.requests, S.snap(b)["revision"]
        st, o2 = c.call("POST", f"{b}/ops", body)
        self.assertEqual((st, o2["replayed"], o2["id"]), (200, True, o1["id"]))
        self.assertEqual(S.bridge.requests, n)  # replayed from CW's record: no bridge call
        self.assertEqual(c.call("POST", f"{b}/refresh")[1]["revision"], rev2)
        st, d = c.call("POST", f"{b}/ops", dict(body, args={"kind": "video"}))
        self.assertEqual(st, 409)
        self.assertIn("different arguments", d["error"])

    # ---------- F8 ripple
    def test_f08_ripple_cross_track_confirmation(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        S.op(b, "add_track", {"kind": "video"})
        st, o = S.op(b, "place_clip", {"asset_id": assets["s"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"})
        self.assertEqual(o["status"], "done", o)
        v1, a1 = S.items(b, "V1"), S.items(b, "A1")
        first = [v1[0]["uid"], a1[0]["uid"]]
        j = self.jrn()
        st, d = S.op(b, "remove_items", {"unique_ids": [v1[0]["uid"]], "ripple": True})
        self.assertEqual(st, 409)
        self.assertIn("whole link group", d["error"])
        st, d = S.op(b, "remove_items", {"unique_ids": first, "ripple": True})
        self.assertEqual(st, 409)
        imp = d["ripple_impact"]
        self.assertEqual(imp["other_tracks_shifted"], ["V2"])
        self.assertEqual(sorted(x["track"] for x in imp["shifts"]), ["A1", "V1", "V2"])
        self.assertEqual({x["track"]: (x["from"], x["to"]) for x in imp["shifts"]}["V2"], (60, 10))
        self.assertEqual(self.jrn(), j)
        pf = c.call("POST", f"{b}/preflight", {"op": "remove_items", "args": {"unique_ids": first, "ripple": True},
                                               "expected_revision": S.snap(b)["revision"]})[1]
        self.assertEqual(pf["ripple_impact"]["digest"], imp["digest"])
        st, d = S.op(b, "remove_items", {"unique_ids": first, "ripple": True}, confirm={"ripple": "f" * 64})
        self.assertEqual(st, 409)
        self.assertEqual(self.jrn(), j)
        st, o = S.op(b, "remove_items", {"unique_ids": first, "ripple": True}, confirm={"ripple": imp["digest"]})
        self.assertEqual((st, o["status"]), (200, "done"), o)
        self.assertTrue(o["result"]["ripple_check"]["matches_prediction"], o["result"]["ripple_check"])
        self.assertEqual(o["confirmation"]["ripple"]["digest"], imp["digest"])
        self.assertEqual(S.items(b, "V2")[0]["start"], 10)
        v1 = S.items(b, "V1")
        st, o = S.op(b, "remove_items", {"unique_ids": [v1[0]["uid"]] + [x["uid"] for x in S.items(b, "A1")], "ripple": False})
        self.assertEqual(o["status"], "done", o)  # non-ripple: no ripple confirmation needed

    # ---------- F9 replacement
    def test_f09_replacement_safeguards(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio(files=("a.mp4", "b.mp4", "s.mp4", "r.mp4"))
        v1 = S.items(b, "V1")
        uid = v1[0]["uid"]
        j, rev = self.jrn(), S.snap(b)["revision"]
        st, d = S.op(b, "trim_item", {"unique_id": uid, "new_start": 5, "new_end": 45})
        self.assertEqual(st, 409)
        disc = d["replacement"]
        self.assertTrue(disc["eligible"], disc)
        self.assertEqual(len(disc["group"]), 2)
        self.assertEqual(disc["not_preserved_unverifiable"], ED.UNPROTECTED)
        self.assertIn("unique ids change", disc["identity_change"])
        self.assertEqual((self.jrn(), S.snap(b)["revision"]), (j, rev))
        st, o = S.op(b, "trim_item", {"unique_id": uid, "new_start": 5, "new_end": 45}, confirm={"replacement": disc["digest"]})
        self.assertEqual(o["status"], "done", o)
        res = o["result"]
        self.assertEqual(sorted(res["identity_changed"]["old"]), sorted(x["unique_id"] for x in disc["group"]))
        self.assertEqual(res["not_preserved_unverifiable"], res["unprotected_attributes"])
        self.assertNotIn("preserved_attributes", json.dumps(res))
        new = [x for x in S.items(b) if x["uid"] in res["identity_changed"]["new"]]
        self.assertEqual(sorted((x["track"], x["start"], x["end"], len(x["linked"])) for x in new), [("A1", 5, 45, 1), ("V1", 5, 45, 1)])
        # move and split, approved
        u = next(x["uid"] for x in S.items(b, "V1") if x["start"] == 50)
        for op, args in (("move_item", {"new_start": 120, "unique_id": u}), ("split_item", {"at": 130})):
            if op == "split_item":
                args["unique_id"] = next(x["uid"] for x in S.items(b, "V1") if x["start"] == 120)
            d = c.call("POST", f"{b}/preflight", {"op": op, "args": args, "expected_revision": S.snap(b)["revision"]})[1]["replacement"]
            self.assertTrue(d["eligible"], d)
            st, o = S.op(b, op, args, confirm={"replacement": d["digest"]})
            self.assertEqual(o["status"], "done", (op, o))
        self.assertEqual(sorted((x["start"], x["end"]) for x in S.items(b, "V1")), [(5, 45), (120, 130), (130, 170)])
        self.assertEqual(sorted((x["start"], x["end"]) for x in S.items(b, "A1")), [(5, 45), (120, 130), (130, 170)])
        # ineligible: item marker, locked track, other frame rate; refused even with a digest
        uid = FL.gui_marker("V1", 0)
        c.call("POST", f"{b}/refresh")
        j = self.jrn()
        st, d = S.op(b, "move_item", {"unique_id": uid, "new_start": 200}, confirm={"replacement": "a" * 64})
        self.assertEqual(st, 409)
        self.assertFalse(d["replacement"]["eligible"])
        self.assertTrue(any("marker" in r for r in d["replacement"]["reasons"]), d["replacement"]["reasons"])
        st, d = S.op(b, "move_item", {"unique_id": uid, "new_start": 200}, confirm={"replacement": d["replacement"]["digest"]})
        self.assertEqual(st, 409)
        self.assertEqual(self.jrn(), j)
        FL.gui_lock_track("A1")
        c.call("POST", f"{b}/refresh")
        u0 = next(x["uid"] for x in S.items(b, "V1") if x["start"] == 120)
        d = c.call("POST", f"{b}/preflight", {"op": "move_item", "args": {"unique_id": u0, "new_start": 300},
                                              "expected_revision": S.snap(b)["revision"]})[1]["replacement"]
        self.assertTrue(any("A1: track is locked" in r for r in d["reasons"]), d["reasons"])
        FL.gui_lock_track("A1", False)
        c.call("POST", f"{b}/refresh")
        st, o = S.op(b, "place_clip", {"asset_id": assets["r"], "src_in": 0, "src_out": 20, "track": 1, "record_frame": 400, "media": "both"})
        self.assertEqual(o["status"], "done", o)
        ur = next(x["uid"] for x in S.items(b, "V1") if x["start"] == 400)
        d = c.call("POST", f"{b}/preflight", {"op": "trim_item", "args": {"unique_id": ur, "new_start": 402, "new_end": 410},
                                              "expected_revision": S.snap(b)["revision"]})[1]["replacement"]
        self.assertTrue(any("clip rate" in r for r in d["reasons"]), d["reasons"])

    # ---------- F10 closeout: the reconciliation gate under concurrent submission
    def test_f10_gate_holds_for_a_request_waiting_on_the_bridge(self):
        """A request submitted while another is executing waits for the bridge lock. If the first ends with an uncertain
        outcome, the waiting request must be refused by the reconciliation gate, not sent to Resolve."""
        import threading
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        rev = S.snap(b)["revision"]
        orig, entered = F.MP.AppendToTimeline, threading.Event()

        def slow_uncertain(self_, infos):
            entered.set()
            time.sleep(1.5)
            raise RuntimeError("injected AppendToTimeline fault after a delay")
        F.MP.AppendToTimeline = slow_uncertain
        out = {}
        try:
            t = threading.Thread(target=lambda: out.update(first=S.op(b, "place_clip", {
                "asset_id": assets["a"], "src_in": 0, "src_out": 10, "track": 1, "record_frame": 300, "media": "both"}, rev=rev)))
            t.start()
            self.assertTrue(entered.wait(10))
            n = self.jrn()
            second = S.op(b, "add_track", {"kind": "video"}, rev=rev)  # waits for the lock while the first runs
            t.join(10)
        finally:
            F.MP.AppendToTimeline = orig
        self.assertEqual(out["first"][1].get("status"), "needs_reconciliation", out["first"])
        self.assertEqual(second[0], 409, second)
        self.assertEqual(second[1].get("blocked"), [out["first"][1]["id"]], second)
        self.assertEqual(self.jrn(), n, "the waiting request reached the bridge")
        insp = c.call("GET", f"{b}/reconcile")[1]  # leave the shared fake bridge clear for the other tests
        self.assertEqual(c.call("POST", f"{b}/reconcile", {"state_digest": insp["state_digest"]})[0], 200)

    # ---------- F10 reconciliation
    def test_f10_reconciliation_block(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        F.FAULT["append"] = "raise"
        st, o = S.op(b, "place_clip", {"asset_id": assets["a"], "src_in": 0, "src_out": 10, "track": 1, "record_frame": 300, "media": "both"})
        F.FAULT.clear()
        self.assertEqual(o["status"], "needs_reconciliation", o)
        st, d = S.op(b, "add_track", {"kind": "video"})
        self.assertEqual(st, 409)
        self.assertEqual(d["blocked"], [o["id"]])
        insp = c.call("GET", f"{b}/reconcile")[1]
        self.assertEqual([x["id"] for x in insp["uncertain_ops"]], [o["id"]])
        self.assertTrue(insp["uncertain_ops"][0]["pre_snapshot"])
        self.assertEqual(c.call("POST", f"{b}/reconcile", {"state_digest": "0" * 64})[0], 409)
        st, r = c.call("POST", f"{b}/reconcile", {"state_digest": insp["state_digest"]})
        self.assertEqual((st, r["cleared"], r["ops"]), (200, True, [o["id"]]))
        o2 = c.call("GET", f"{b}/ops/{o['id']}")[1]
        self.assertEqual(o2["status"], "reconciled")
        self.assertEqual(o2["error"], o["error"])  # the failure record is kept
        self.assertIn("reconciled", [e["kind"] for e in c.call("GET", b)[1]["events"]])
        st, o3 = S.op(b, "add_track", {"kind": "video"})
        self.assertEqual(o3["status"], "done", o3)
        # lost answer after sending: outcome unknown, blocked, then checked by an identical resend (replayed)
        H = S.bridge.ns["H"]
        orig = H.reply
        H.reply = lambda self, code, obj: None  # the bridge runs the op but the answer never arrives
        try:
            st, o = S.op(b, "add_track", {"kind": "audio"})
        finally:
            H.reply = orig
        self.assertEqual(o["status"], "needs_reconciliation", o)
        self.assertIn("outcome unknown", o["error"])
        self.assertEqual(S.op(b, "add_track", {"kind": "video"})[0], 409)
        st, r = c.call("POST", f"{b}/ops/{o['id']}/resend")
        self.assertEqual((st, r["reconciled"], r["answer"]["result"].get("replayed")), (200, True, True), r)
        self.assertEqual(S.op(b, "add_track", {"kind": "video"})[1]["status"], "done")

    # ---------- F11 external edits
    def test_f11_external_edit_readback(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        S.op(b, "add_track", {"kind": "video"})
        uid = FL.gui_trim_end("V1", 0, 5)
        r = c.call("POST", f"{b}/refresh")[1]
        self.assertTrue(r["external"])
        f = r["diff"]["changed"][uid]["fields"]
        self.assertEqual((f["end"], f["source_end"]), ([50, 45], [50, 45]))
        revs = c.call("GET", b)[1]["revisions"]
        self.assertEqual([x["source"] for x in revs][:3], ["external", "cw_op", "initial"])
        self.assertIn(uid, revs[0]["diff"]["changed"])

    # ---------- F12 renders
    def _render(self, b, name, mode, src=None, **kw):
        os.environ["FAKE_RENDER_MODE"] = mode
        if src:
            os.environ["FAKE_RENDER_SRC"] = str(src)
        st, o = self.S.op(b, "render", {"output_name": name, "width": 320, "height": 320, "max_seconds": 60}, **kw)
        self.assertEqual(st, 202, o)
        return o

    def test_f12_renders_and_deliverables(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        n = S.snap(b)["length"]
        good, short = S.tmp / "good.mp4", S.tmp / "short.mp4"
        make_clip(good, frames=n, size="320x320")
        make_clip(short, frames=n - 10, size="320x320")
        tid = c.call("POST", f"/api/brands/{A}/projects/{p}/office/tasks", {"responsibility": "editing", "title": "Cut (fictional)"})[1]["id"]
        o = self._render(b, "cut_v1", "complete", good, task_id=tid)
        o = S.wait_op(b, o["id"])
        self.assertEqual(o["status"], "done", o)
        did = o["result"]["deliverable_id"]
        d = c.call("GET", f"{b}/deliverables/{did}")[1]
        self.assertTrue(all(d["verification"]["checks"].values()), d["verification"])
        f = S.tmp / "data" / "editing" / A / p / f"{did}.mp4"
        self.assertEqual(oct(f.stat().st_mode & 0o777), "0o400")
        self.assertEqual(ED.sha256_file(f), d["sha256"])
        st, h, body = c.raw("GET", f"{b}/deliverables/{did}/download", headers={"Cookie": f"cw_session={c.cookie}"})
        self.assertEqual((st, len(body)), (200, d["bytes"]))
        self.assertIn("attachment", h["Content-Disposition"])
        self.assertEqual(c.raw("GET", f"{b}/deliverables/{did}/video", headers={"Range": "bytes=0-99"})[0], 206)
        pB = S.project(S.B)
        self.assertEqual(c.call("GET", f"/api/brands/{S.B}/projects/{p}/editing/deliverables/{did}")[0], 404)
        self.assertEqual(c.call("GET", f"/api/brands/{S.B}/projects/{pB}/editing/deliverables/{did}")[0], 404)
        task = c.call("GET", f"/api/brands/{A}/projects/{p}/office/tasks/{tid}")[1]
        self.assertEqual([x["id"] for x in task["editing"]["deliverables"]], [did])
        self.assertEqual(task["editing"]["ops"][0]["op"], "render")
        before = sorted(os.listdir(f.parent))
        # failed, cancelled, verification-failed, revision changed during the render: never deliverables
        o = S.wait_op(b, self._render(b, "cut_fail", "failed")["id"])
        self.assertEqual(o["status"], "failed")
        o = self._render(b, "cut_slow", "slow", request_id=(r := rid()))
        st, d = c.call("POST", f"{b}/ops", {"request_id": r, "op": "render", "args": {"output_name": "cut_slow", "width": 320,
                                            "height": 320, "max_seconds": 60}, "expected_revision": S.snap(b)["revision"]})
        self.assertEqual(st, 409)
        self.assertIn("in progress", d["error"])
        self.assertEqual(c.call("POST", f"{b}/ops/{o['id']}/cancel")[0], 200)
        o = S.wait_op(b, o["id"])
        self.assertEqual(o["status"], "cancelled", o)
        o = S.wait_op(b, self._render(b, "cut_short", "complete", short)["id"])
        self.assertEqual(o["status"], "failed")
        self.assertFalse(o["result"]["verification"]["checks"]["frame_count"])
        rel = S.tmp / "release"
        os.environ["FAKE_RENDER_RELEASE"] = str(rel)
        o = self._render(b, "cut_moved", "hold", good)
        time.sleep(0.5)
        FL.gui_clip_color("V1", 0, "Teal")
        rel.write_text("go")
        o = S.wait_op(b, o["id"])
        self.assertEqual(o["status"], "failed")
        self.assertIn("changed during the render", o["error"])
        self.assertEqual(sorted(os.listdir(f.parent)), before)
        with self.db() as con:
            self.assertEqual(con.execute("SELECT count(*) FROM edit_deliverables WHERE project_id=?", (p,)).fetchone()[0], 1)
            for sql in ("UPDATE edit_deliverables SET sha256='0'", "DELETE FROM edit_deliverables"):
                with self.assertRaises(sqlite3.DatabaseError):
                    con.execute(sql)

    # ---------- F13 Production Office
    def test_f13_office_tasks(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        tb = f"/api/brands/{A}/projects/{p}/office/tasks"
        t1 = c.call("POST", tb, {"responsibility": "editing", "title": "Assembly (fictional)"})[1]
        t2 = c.call("POST", tb, {"responsibility": "editing", "title": "Dropped (fictional)"})[1]
        c.call("POST", f"{tb}/{t2['id']}/action", {"action": "cancel", "version": t2["version"]})
        p2 = S.project()
        other = c.call("POST", f"/api/brands/{A}/projects/{p2}/office/tasks", {"responsibility": "editing", "title": "Other (fictional)"})[1]
        self.assertEqual(S.op(b, "add_track", {"kind": "video"}, task_id=t2["id"])[0], 409)
        self.assertEqual(S.op(b, "add_track", {"kind": "video"}, task_id=other["id"])[0], 404)
        st, o = S.op(b, "add_track", {"kind": "video"}, task_id=t1["id"])
        self.assertEqual(o["status"], "done")
        task = c.call("GET", f"{tb}/{t1['id']}")[1]
        self.assertEqual([x["id"] for x in task["editing"]["ops"]], [o["id"]])
        self.assertEqual(task["status"], "open")  # editing records never move a task

    # ---------- F14 lifecycle
    def test_f14b_stop_and_restart_detected(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        st = c.call("GET", f"/api/editing/status?brand={A}&project={p}")[1]
        first = st["instance"]
        self.assertIsInstance(st["processes"], list)
        r = c.call("POST", "/api/editing/bridge/stop")[1]
        self.assertTrue(r["stopped"])
        S.bridge.t.join(5)
        self.assertFalse(S.bridge.t.is_alive())
        self.assertEqual(c.call("GET", "/api/editing/status")[1]["state"], "not_running")
        self.assertEqual(S.op(b, "add_track", {"kind": "video"})[0], 409)  # nothing sent: bridge down
        S.bridge = FakeBridge(S.root)  # the fake's state is new (as after a restart of Resolve without saving)
        st = c.call("GET", f"/api/editing/status?brand={A}&project={p}")[1]
        self.assertNotEqual(st["instance"], first)
        self.assertEqual(st["instance_change"], {"instance": st["instance"], "previous": first})
        ev = [e for e in c.call("GET", b)[1]["events"] if e["kind"] == "bridge_instance"]
        self.assertEqual(ev[0]["detail"]["previous"], first)

    # ---------- F15 preview
    def test_f15_previews(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        st, h, data = c.raw("GET", f"{b}/source-frame?asset={assets['a']}&frame=17", headers={"Cookie": f"cw_session={c.cookie}"})
        self.assertEqual(st, 200)
        self.assertIn("not the edited timeline", h["X-CW-Preview"])
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(S.root / "media" / A / "a.mp4"), "-vsync", "0", f"{d}/%04d.png"], check=True)
            ref = (Path(d) / "0018.png").read_bytes()
        self.assertEqual(png.decode(data), png.decode(ref))
        self.assertEqual(c.raw("GET", f"{b}/source-frame?asset={assets['a']}&frame=999", headers={"Cookie": f"cw_session={c.cookie}"})[0], 400)
        rev = S.snap(b)["revision"]
        r = c.call("POST", f"{b}/playhead", {"frame": 30})[1]
        self.assertTrue(r["match"] and r["revision_unchanged"])
        self.assertEqual(c.call("GET", f"{b}/playhead")[1]["frame"], 30)
        self.assertEqual(c.call("POST", f"{b}/still", {"frame": 12})[0], 409)  # not live-verified: not offered
        st, r = c.call("POST", f"{b}/still", {"frame": 12, "verification_run": True})
        self.assertEqual(st, 200, r)
        self.assertIn("exported by Resolve", r["label"])
        st, h, img = c.raw("GET", f"{b}/stills/{r['name']}", headers={"Cookie": f"cw_session={c.cookie}"})
        self.assertEqual((st, img[:4]), (200, b"\x89PNG"))
        self.assertEqual(c.call("POST", f"{b}/refresh")[1]["revision"], rev)

    # ---------- F16 undo / recovery
    def test_f16_revert_placement(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        rev0 = S.snap(b)["revision"]
        st, pl = S.op(b, "place_clip", {"asset_id": assets["b"], "src_in": 10, "src_out": 30, "track": 1, "record_frame": 150, "media": "both"})
        self.assertIn("Revert placement", pl["recovery"])
        st, rv = S.op(b, "revert_placement", {"op_id": pl["id"]})
        self.assertEqual(rv["status"], "done", rv)
        self.assertTrue(rv["result"]["revert_check"]["restored"])
        self.assertEqual(S.snap(b)["revision"], rev0)
        self.assertIn("no undo", rv["recovery"])
        st, pl2 = S.op(b, "place_clip", {"asset_id": assets["b"], "src_in": 10, "src_out": 30, "track": 1, "record_frame": 150, "media": "both"})
        S.op(b, "add_track", {"kind": "video"})
        st, d = S.op(b, "revert_placement", {"op_id": pl2["id"]})
        self.assertEqual(st, 409)
        self.assertIn("changed after that placement", d["error"])

    def test_f16_revisited_revision_keeps_current_unique_ids(self):
        """Closeout defect (dry run of the live driver): place -> revert -> the same place again returns to an earlier
        revision (the revision excludes unique ids), but Resolve gives the new item a new unique id. CW must show and
        preflight with the ids Resolve holds now, not those stored when the revision was first seen."""
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        S.op(b, "add_track", {"kind": "video"})
        args = {"asset_id": assets["b"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"}
        st, pl = S.op(b, "place_clip", args)
        first_uid = [x["uid"] for x in S.items(b, "V2")]
        S.op(b, "revert_placement", {"op_id": pl["id"]})
        st, pl2 = S.op(b, "place_clip", args)
        self.assertEqual(pl2["status"], "done", pl2)
        bind = c.call("GET", b)[1]["binding"]
        st, r = ED.BridgeClient(S.root).call("snapshot", {"project_id": bind["bridge_project_id"], "timeline": "main"}, 30)
        live_v2 = r["result"]["snapshot"]["item_unique_ids"]["V2"]
        self.assertNotEqual(live_v2, first_uid)  # Resolve (fake) issued a new id
        self.assertEqual([x["uid"] for x in S.items(b, "V2")], live_v2)
        v1 = [x["uid"] for x in S.items(b, "V1")[:1]] + [x["uid"] for x in S.items(b, "A1")[:1]]
        pf = c.call("POST", f"{b}/preflight", {"op": "remove_items", "args": {"unique_ids": v1, "ripple": True},
                                               "expected_revision": S.snap(b)["revision"]})[1]
        self.assertIn(live_v2[0], [s["unique_id"] for s in pf["ripple_impact"]["shifts"]])
        st, rp = S.op(b, "remove_items", {"unique_ids": v1, "ripple": True}, confirm={"ripple": pf["ripple_impact"]["digest"]})
        self.assertEqual(rp["status"], "done", rp)
        self.assertTrue(rp["result"]["ripple_check"]["matches_prediction"], rp["result"]["ripple_check"])



class W3bPublishRecovery(unittest.TestCase):
    """Closeout review of render publication: no incomplete or unregistered file may remain in a workspace's deliverable
    folder after a verification crash, nor after CW stopped mid-publication (in-process, no bridge needed)."""

    def setUp(self):
        from cw.store import Store
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-w3b-pub-"))
        self.store = Store(self.tmp / "cw.sqlite3")
        self.root = self.tmp / "bridge"
        self.E = ED.Editing(self.store, self.tmp, ED.BridgeClient(self.root))
        self.bind = {"id": "eb_0000000000000000", "brand_id": "br_x", "project_id": "pr_x", "timeline": "main"}
        self.staging = self.root / "staging" / "er_1"
        self.staging.mkdir(parents=True)
        make_clip(self.staging / "out.mp4", 10)
        self.r = {"completed": True, "staging_dir": str(self.staging), "files": ["out.mp4"], "rendered_revision": "a" * 64,
                  "expect": {"width": 320, "height": 180, "fps": 25.0, "frames": 10, "audio": "required"}}
        self.bargs = {"request_id": "er_1", "output_name": "out"}

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def folder(self):
        d = self.tmp / "editing" / "br_x" / "pr_x"
        return sorted(x.name for x in d.iterdir()) if d.exists() else []

    def test_verification_crash_leaves_no_file(self):
        orig = ED.verify_render
        ED.verify_render = lambda *a: (_ for _ in ()).throw(subprocess.TimeoutExpired("ffprobe", 600))
        try:
            with self.assertRaises(subprocess.TimeoutExpired):
                self.E._deliver(self.bind, "eo_0000000000000000", self.bargs, self.r)
        finally:
            ED.verify_render = orig
        self.assertEqual(self.folder(), [])

    def test_startup_removes_incomplete_and_unregistered_outputs(self):
        d = self.tmp / "editing" / "br_x" / "pr_x"
        d.mkdir(parents=True)
        (d / "ed_1111111111111111.part").write_bytes(b"half a copy")           # stopped mid-copy
        (d / "ed_2222222222222222.mp4").write_bytes(b"published, never registered")  # stopped before the DB commit
        self.E.recover_interrupted()
        self.assertEqual(self.folder(), [])



class W3bShutdown(unittest.TestCase):
    """Closeout review: CW stops (SIGINT, its own child process) while a render is pending and after a stop mid-publication
    left a .part copy. On restart the op is marked for reconciliation, the gate holds, and the folder holds no unpublished file."""

    def test_pending_render_at_shutdown(self):
        from harness import Client, Server
        S = Studio(prefix="cw-w3b-stop-")
        try:
            A, p, b, assets = S.studio()
            os.environ["FAKE_RENDER_MODE"] = "slow"
            st, o = S.op(b, "render", {"output_name": "stopcase", "width": 1920, "height": 1080, "max_seconds": 60})
            self.assertEqual(o["status"], "pending", o)
            d = S.tmp / "data" / "editing" / A / p
            d.mkdir(parents=True, exist_ok=True)
            (d / "ed_3333333333333333.part").write_bytes(b"copy interrupted by the stop")
            S.server.stop()
            (S.root / "cancel").mkdir(exist_ok=True)
            (S.root / "cancel" / o["request_id"]).write_text("test: stop the fake render\n")  # the bridge outlives CW
            S.server = Server(S.tmp / "data", extra=("--bridge-root", str(S.root)))
            S.c = Client(S.server)
            S.c.login()
            o2 = S.c.call("GET", f"{b}/ops/{o['id']}")[1]
            self.assertEqual(o2["status"], "needs_reconciliation", o2)
            self.assertIn("stopped while this request was in progress", o2["error"])
            self.assertIn("interrupted", [e["kind"] for e in S.c.call("GET", b)[1]["events"]])
            self.assertEqual(S.op(b, "add_track", {"kind": "video"})[0], 409)
            self.assertEqual(sorted(x.name for x in d.iterdir()), [])
            self.assertEqual(S.c.call("GET", b)[1]["deliverables"], [])
        finally:
            os.environ.pop("FAKE_RENDER_MODE", None)
            S.close()


if __name__ == "__main__":
    unittest.main()
