"""F4-A footage inspection, gap report and plan-to-timeline check (docs/F4A_ACCEPTANCE.md; criteria committed in 569cf7d first).

SYNTHETIC media (ffmpeg test patterns) and the FAKE Resolve (experiments/009-editing-studio/fake_live.py) behind the real bridge
code; the CW app is the real server process. This shows Content Warrior's own deterministic logic. It is not evidence about real
camera footage, real Resolve behaviour or creative quality. No model is called.
"""
import hashlib
import json
import os
import re
import sqlite3
import stat
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import REPO  # noqa: E402
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
from w3b_fixture import FL, F, Studio, ffmpeg, make_clip, rid  # noqa: E402

from cw import footage as fo  # noqa: E402
from cw import media, timeline_check as tc  # noqa: E402
from cw.editing import BridgeClient, Editing  # noqa: E402
from cw.store import Store  # noqa: E402

OUT = REPO / "evidence" / "f4a"
SCENES = [{"id": "sc_one001", "title": "One (fictional)"}, {"id": "sc_two001", "title": "Two (fictional)"}]
EVIDENCE = {"synthetic": True, "resolve": "FAKE (not Resolve)", "fixtures": {}}


def shot(i, scene="sc_one001", dur=2, **kw):
    return {"id": i, "scene_id": scene, "framing": "Wide", "movement": "Static (tripod)", "subject": "Subject %s (fictional)" % i[3:],
            "duration_s": dur, "assets": "", "notes": "", "origin": "founder", **kw}


def clip(path, size="320x180", rate="25", frames=200, audio=True, vf=None, extra=()):
    num = eval(rate)  # test constants only, e.g. 30000/1001
    a = ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={frames / num}"] if audio else []
    ffmpeg("-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}", *a, "-frames:v", frames, *(["-vf", vf] if vf else []), "-c:v", "libx264",
           "-preset", "ultrafast", "-pix_fmt", "yuv420p", *extra, *(["-c:a", "aac", "-shortest"] if audio else []), path)


def fingerprint(p):
    st = os.lstat(p)
    return hashlib.sha256(p.read_bytes()).hexdigest(), st.st_size, stat.S_IMODE(st.st_mode), st.st_mtime_ns


# ------------------------------------------------------------------------------------------------ pure logic
class Timing(unittest.TestCase):
    def s(self, *a, **k):
        return fo.timing_state(*a, **k)["state"]

    def test_a4_states(self):
        even = [i * 512 for i in range(200)]
        self.assertEqual(self.s(even, True), "constant_measured")
        self.assertEqual(self.s(even, False), "constant_in_sample")
        self.assertEqual(self.s(list(reversed(even)), True), "constant_measured")  # reordered frames are not variation
        self.assertEqual(self.s([i * 100100 // 3003 for i in range(300)], True), "constant_measured")  # 33/34-tick rounding
        self.assertEqual(self.s([i for i in range(90) if i % 5 != 2], True), "variable_measured")  # coarse time base: 1 tick is a frame
        holes = [x for n, x in enumerate(even) if n != 150]
        r = fo.timing_state(holes, True)
        self.assertEqual((r["state"], r["off_median"]), ("variable_measured", 1))
        for bad in ([], [0], [0, 512, 1024], [0, 0, 0, 512, 1024]):
            self.assertEqual(self.s(bad, True), "inconclusive", bad)
        F25, F24 = fo.rate("25"), fo.rate("24")
        self.assertEqual(self.s(None, False, F25, F24), "variable_indicated")
        self.assertEqual(self.s(None, False, F25, F25), "unknown")
        self.assertEqual(self.s(None, False, None, F25), "unknown")

    def test_a3_parse_rotation_shape_and_missing_values(self):
        def pj(**v):
            return {"format": {"format_name": "mov,mp4,m4a"}, "streams": [dict({"index": 0, "codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080}, **v)]}
        for rot, want in ((0, "landscape"), (90, "portrait"), (-90, "portrait"), (180, "landscape"), (270, "portrait")):
            P = fo.parse(pj(side_data_list=[{"rotation": rot}]))[1]
            self.assertEqual(P["orientation"]["value"], want, rot)
            self.assertEqual((P["rotation"]["value"], P["rotation"]["basis"]), (rot % 360, "measured"))
        P = fo.parse(pj(side_data_list=[{"rotation": 12}]))[1]
        self.assertEqual((P["orientation"]["value"], P["orientation"]["basis"]), (None, "unavailable"))
        P = fo.parse(pj(side_data_list=[{"rotation": "x"}]))[1]
        self.assertIsNone(P["display_width"]["value"])
        P = fo.parse(pj())[1]
        self.assertEqual((P["rotation"]["value"], P["rotation"]["basis"]), (0, "inferred"))
        self.assertEqual(fo.parse(pj(height=1920))[1]["orientation"]["value"], "square")
        for k in ("duration_s", "frame_count", "average_frame_rate", "nominal_frame_rate", "color_transfer", "hdr", "audio_codec", "pixel_aspect", "bit_depth"):
            self.assertEqual((P[k]["value"], P[k]["basis"]), (None, "unavailable"), k)  # never filled in
        self.assertTrue(all(x["basis"] in ("measured", "calculated", "inferred", "unavailable") and x["source"] for x in P.values()))
        self.assertTrue(all((x["value"] is None) == (x["basis"] == "unavailable") for x in P.values()))
        for bad in ({"format": {"format_name": "matroska"}, "streams": []}, {"format": {"format_name": "mov"}, "streams": []},
                    {"format": {"format_name": "mov"}, "streams": [{"codec_type": "audio"}]}, pj(width=0), pj(codec_name=None)):
            with self.assertRaises(fo.Unreadable):
                fo.parse(bad)


def item(asset, start, src_in, src_out, name=None, enabled=True, **kw):
    return dict({"name": name or "%s.mp4" % asset, "start": start, "end": start + src_out - src_in, "source_start": src_in, "source_end": src_out,
                 "asset_id": asset, "enabled": enabled}, **kw)


def snapshot(*tracks, length=None, w="1920", h="1080", fps="25", **tr):
    T = {"V%d" % (n + 1): dict({"enabled": True, "items": its}, **tr) for n, its in enumerate(tracks)}
    end = max([i["end"] for t in tracks for i in t if isinstance(i["end"], int)] or [0])
    return {"settings": {"timelineFrameRate": fps, "timelineResolutionWidth": w, "timelineResolutionHeight": h}, "length": end if length is None else length,
            "tracks": T, "item_unique_ids": {k: ["%s-%d" % (k, n) for n in range(len(t["items"]))] for k, t in T.items()}}


def expect(*rows):
    return [{"shot_id": s, "subject": s, "duration_s": d, "in_plan": True, "basis": "link" if a else None,
             "segment": {"asset_id": a, "src_in": i, "src_out": o} if a else None} for s, d, a, i, o in rows]


LAND = [{"key": "final_landscape", "aspect": "16:9", "target_length_s": 4}]
EXP = expect(("s1", 2, "a", 0, 50), ("s2", 2, "b", 0, 50))
GOOD = ([item("a", 0, 0, 50), item("b", 50, 0, 50)],)


class Compare(unittest.TestCase):
    """Hand-written snapshots in the bridge's shape: SIMULATED readback."""

    def kinds(self, r):
        return sorted(d["kind"] for d in r["discrepancies"])

    def test_a12_matching_timeline_reports_nothing(self):
        r = tc.compare(EXP, LAND, snapshot(*GOOD))
        self.assertEqual((r["discrepancies"], r["unknown"], r["notes"]), ([], [], []))
        self.assertEqual([s["result"] for s in r["shots"]], ["matches", "matches"])
        one_off = ([item("a", 0, 0, 49), item("b", 49, 0, 50)],)  # one frame is inside the tolerance
        self.assertEqual(self.kinds(tc.compare(EXP, LAND, snapshot(*one_off))), [])

    def test_a12_each_discrepancy(self):
        cases = {
            "missing_shot": (snapshot([item("a", 0, 0, 50)], length=100), ["gap", "missing_shot"]),
            "extra_item": (snapshot([*GOOD[0], item("c", 100, 0, 5)]), ["extra_item"]),
            "unassigned_item": (snapshot([*GOOD[0], item(None, 100, 0, 5, name="Title")]), ["unassigned_item"]),
            "order": (snapshot([item("b", 0, 0, 50), item("a", 50, 0, 50)]), ["order"]),
            "shorter": (snapshot([item("a", 0, 0, 45), item("b", 45, 0, 50)]), ["shorter", "source_range"]),
            "longer": (snapshot([item("a", 0, 0, 55), item("b", 55, 0, 50)]), ["longer", "source_range"]),
            "source_range": (snapshot([item("a", 0, 10, 60), item("b", 50, 0, 50)]), ["source_range"]),
            "disabled_item": (snapshot([item("a", 0, 0, 50, enabled=False), item("b", 50, 0, 50)]), ["disabled_item", "gap"]),
            "gap": (snapshot([item("a", 0, 0, 50), item("b", 60, 0, 50)]), ["gap"]),
            "layered": (snapshot(GOOD[0], [item("c", 10, 0, 5)]), ["extra_item", "layered"]),
            "canvas": (snapshot(*GOOD, w="1080", h="1920"), ["canvas"]),
            "canvas_size": (snapshot(*GOOD, w="1280", h="720"), ["canvas"]),
            "total_length": (snapshot(*GOOD, length=113), ["gap", "total_length"]),
        }
        for name, (snap, want) in cases.items():
            r = tc.compare(EXP, LAND, snap)
            self.assertEqual(self.kinds(r), sorted(want), name)
            for d in r["discrepancies"]:
                self.assertTrue(d["text"] and len(d["digest"]) == 64)
            EVIDENCE.setdefault("timeline_cases", {})[name] = [d["text"] for d in r["discrepancies"]]
        r = tc.compare(EXP, LAND, snapshot([*GOOD[0][:1], item("a", 50, 100, 150)]))  # slipped completely: missing, plus other frames of the file
        self.assertEqual(self.kinds(r), ["extra_item", "missing_shot"])
        self.assertEqual(self.kinds(tc.compare(EXP, LAND, snapshot(*GOOD, length=112))), ["gap"])  # 0.48 s over: inside the tolerance

    def test_n16_split_layers_ambiguity_and_orders(self):
        r = tc.compare(EXP, LAND, snapshot([item("a", 0, 0, 20), item("a", 20, 20, 50), item("b", 50, 0, 50)]))
        self.assertEqual((self.kinds(r), r["shots"][0]["on_timeline"]), ([], 2))  # a split clip is still the shot
        twice = expect(("s1", 2, "a", 0, 50), ("s2", 2, "a", 0, 50))
        r = tc.compare(twice, LAND, snapshot([item("a", 0, 0, 50), item("a", 50, 0, 50)]))
        self.assertEqual((self.kinds(r), [s["ambiguous"] for s in r["shots"]]), ([], [True, True]))
        self.assertEqual(self.kinds(tc.compare(twice, LAND, snapshot([item("a", 0, 0, 50)], length=100))), ["gap", "missing_shot"])
        five = expect(*[("s%d" % n, 2, "c%d" % n, 0, 50) for n in range(5)])
        snap = snapshot([item("c%d" % n, k * 50, 0, 50) for k, n in enumerate([4, 0, 1, 2, 3])])
        d = [x for x in tc.compare(five, [], snap)["discrepancies"] if x["kind"] == "order"][0]
        self.assertTrue(d["text"].endswith("Moved: s4."), d["text"])  # only the shot that moved is named
        self.assertEqual(d["found"], ["s4", "s0", "s1", "s2", "s3"])

    def test_a13_unknown_is_neither_match_nor_discrepancy(self):
        E = "<error AttributeError>"
        r = tc.compare(EXP, LAND, snapshot(*GOOD, w=E, h=E, fps=E))
        self.assertEqual(r["discrepancies"], [])
        self.assertEqual({u["what"] for u in r["unknown"]}, {"timeline_rate", "resolution"})
        its = [item("a", 0, 0, 50, enabled=E), dict(item("b", 50, 0, 50), source_start=E, source_end=None)]
        r = tc.compare(EXP, LAND, snapshot(its))
        self.assertEqual(r["discrepancies"], [])
        self.assertEqual({u["what"] for u in r["unknown"]}, {"enabled", "source_range", "gaps"})
        self.assertEqual([s["result"] for s in r["shots"]], ["unknown", "unknown"])
        r = tc.compare(EXP, LAND, snapshot([dict(item("a", 0, 0, 50), start=E, end=E), item("b", 50, 0, 50)]))
        self.assertIn("position", {u["what"] for u in r["unknown"]})
        self.assertEqual(r["discrepancies"], [])
        r = tc.compare(expect(("s1", None, "a", 0, 50), ("s2", 2, None, 0, 0)), [], snapshot([item("a", 0, 0, 50)]))
        self.assertEqual(({u["what"] for u in r["unknown"]}, r["discrepancies"]), ({"planned_duration", "not_traceable", "planned_output"}, []))
        twice = expect(("s1", 2, "a", 0, 50), ("s2", 2, "a", 60, 110))
        r = tc.compare(twice, [], snapshot([dict(item("a", 0, 0, 50), source_start=None)]))
        self.assertEqual(r["discrepancies"], [])  # could be either shot: unknown, not missing
        r = tc.compare(EXP, LAND, {"tracks": {}})
        self.assertEqual(self.kinds(r), ["missing_shot", "missing_shot"])

    def test_both_formats_planned(self):
        both = LAND + [{"key": "final_vertical", "aspect": "9:16", "target_length_s": None}]
        r = tc.compare(EXP, both, snapshot(*GOOD))
        self.assertEqual((r["discrepancies"], len(r["notes"])), ([], 1))  # one timeline cannot be both: a note, not a difference


# ------------------------------------------------------------------------------------------------ with files, server and fake bridge
class F4aApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = S = Studio(prefix="cw-f4a-")
        cls.c = S.c
        cls.dir = d = S.root / "media" / S.A
        d.mkdir(parents=True)
        clip(d / "a.mp4", "1920x1080")
        clip(d / "b.mp4", "1920x1080", audio=False)
        clip(d / "port.mp4", "1080x1920")
        clip(d / "small.mp4")
        clip(d / "square.mp4", "240x240")
        clip(d / "r30.mp4", "1920x1080", rate="30")  # the fake reports 30 fps for names starting with r
        clip(d / "x2997.mp4", rate="30000/1001", frames=100)
        clip(d / "sar.mp4", vf="setsar=2/1")
        clip(d / "hdr.mp4", "1920x1080", vf="setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc",
             extra=("-color_primaries", "bt2020", "-color_trc", "smpte2084", "-colorspace", "bt2020nc"))
        clip(d / "vfr.mp4", "1920x1080", frames=200, vf="select='not(eq(mod(n,7),3))'", extra=("-fps_mode", "vfr"), audio=False)
        for r in (90, 180, 270):
            ffmpeg("-display_rotation", r, "-i", d / "small.mp4", "-c", "copy", d / ("rot%d.mp4" % r))
        ffmpeg("-f", "lavfi", "-i", "sine=duration=1", "-c:a", "aac", d / "sound.mp4")
        ffmpeg("-i", d / "small.mp4", "-c", "copy", "-f", "matroska", d / "mkv.mp4")
        raw = (d / "small.mp4").read_bytes()
        (d / "cut.mp4").write_bytes(raw[:len(raw) // 2])
        bad = bytearray(raw)
        k = bad.index(b"moov")
        bad[k + 4:k + 400] = os.urandom(396)
        (d / "moov.mp4").write_bytes(bad)
        (d / "noise.mp4").write_bytes(os.urandom(5000))
        (d / "empty.mov").write_bytes(b"")
        os.symlink(d / "a.mp4", d / "link.mp4")
        cls.before = {f.name: fingerprint(f) for f in d.iterdir() if not f.is_symlink()}
        cls.p0 = S.project(S.A, "No plan here (fictional)")
        cls.ops = []
        real = S.bridge.ns["dispatch"]

        def spy(op, args):
            cls.ops.append(op)
            return real(op, args)
        S.bridge.ns["dispatch"] = spy
        cls.store = Store(S.tmp / "data" / "cw.sqlite3")
        cls.paths = media.Paths(S.tmp / "inproc")
        cls.ed = Editing(cls.store, S.tmp / "inproc", BridgeClient(S.root))

    @classmethod
    def tearDownClass(cls):
        after = {f.name: fingerprint(f) for f in cls.dir.iterdir() if not f.is_symlink() and f.name in cls.before}
        cls.S.close()
        EVIDENCE["originals_unchanged"] = after == cls.before
        EVIDENCE["originals_checked"] = len(after)
        if os.environ.get("CW_CAPTURE"):
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / "f4a_results.json").write_text(json.dumps(EVIDENCE, indent=1, sort_keys=True))
        assert after == cls.before, "a fixture changed"  # A9

    def setUp(self):
        F.FAULT.clear()

    # ---------- helpers
    def call(self, m, url, body=None, want=200):
        st, r = self.c.call(m, url, body)
        self.assertEqual(st, want, r)
        return r

    def pb(self, p, b=None):
        return f"/api/brands/{b or self.S.A}/projects/{p}/production"

    def insp(self, ref, p=None, want=200, source="studio", b=None):
        return self.call("POST", f"{self.pb(p or self.p0, b)}/footage/inspect", {"source": source, "ref": ref}, want)

    def file(self, ref, p=None):
        return next((f for f in self.call("GET", f"{self.pb(p or self.p0)}/footage")["files"] if f["ref"] == ref), None)

    def db(self, q, *a):
        with closing(sqlite3.connect(self.S.tmp / "data" / "cw.sqlite3")) as c:
            return c.execute(q, a).fetchall()

    def inproc(self, **k):
        return fo.Footage(self.store, self.paths, self.ed, **{"pressure": lambda: 1, **k})

    def temp(self, name, make=None, **k):
        f = self.dir / name
        make(f) if make else clip(f, frames=50, **k)
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        return f

    def setup_plan(self, shots, deliverables, files=("a.mp4",), approve=True):
        S, A = self.S, self.S.A
        p = S.project(A)
        b = S.base(A, p)
        self.call("POST", f"{b}/bind", {"create": {"label": "f%s" % rid()[3:9], "fps": "25", "width": 1920, "height": 1080}, "request_id": rid()}, 201)
        op = self.call("POST", f"{b}/ops", {"request_id": rid(), "op": "import_assets", "args": {"files": list(files)}})
        self.assertEqual(op["status"], "done")
        assets = {a["file"].split("/")[-1]: a["asset_id"] for a in self.call("GET", f"{b}/media")["assets"]}
        u = f"/api/brands/{A}/projects/{p}/planning/plans"
        pl = self.call("POST", u, {"from": "new"}, 201)
        ct = pl["content"]
        ct["script"]["scenes"] = [dict(s, voiceover="", on_screen_text="", visual="", duration_s=None, origin="founder") for s in SCENES]
        ct["shot_list"]["shots"] = shots
        pl = self.call("PUT", f"{u}/{pl['id']}", {"revision": pl["revision"], "content": ct, "deliverables": deliverables})
        if approve:
            st, pl = approve_via_preview(self.c.call, f"{u}/{pl['id']}/approve", {"revision": pl["revision"]})
            self.assertEqual(st, 200, pl)
        return p, b, assets, pl

    def link(self, p, sid, aid, i, o, **k):
        return self.call("POST", f"{self.pb(p)}/links", {"shot_id": sid, "asset_id": aid, "src_in": i, "src_out": o, **k}, 201)

    def gaps(self, p):
        r = self.call("GET", f"{self.pb(p)}/footage")["report"]
        return {s["shot_id"]: s for s in r["shots"]}, r

    # ---------- inspection
    def test_a2_a3_a18_measured_properties_without_a_plan(self):
        want = {"a.mp4": dict(width=1920, height=1080, display_width=1920, display_height=1080, orientation="landscape", average_frame_rate=25.0,
                              frame_count=200, video_codec="h264", pixel_format="yuv420p", audio_streams=1, audio_codec="aac", audio_sample_rate=48000,
                              audio_channels=1, rotation=0, video_streams=1),
                "b.mp4": dict(audio_streams=0, audio_codec=None, audio_sample_rate=None, audio_channels=None),
                "port.mp4": dict(display_width=1080, display_height=1920, orientation="portrait"),
                "square.mp4": dict(orientation="square"), "x2997.mp4": dict(average_frame_rate=29.97, frame_count=100),
                "sar.mp4": dict(width=320, display_width=640, display_height=180, pixel_aspect="2:1"),
                "hdr.mp4": dict(color_transfer="smpte2084", color_primaries="bt2020", color_space="bt2020nc", hdr=True),
                "rot90.mp4": dict(width=320, height=180, display_width=180, display_height=320, orientation="portrait"),
                "rot180.mp4": dict(display_width=320, display_height=180, orientation="landscape", rotation=180),
                "rot270.mp4": dict(display_width=180, display_height=320, orientation="portrait"),
                "vfr.mp4": dict(audio_streams=0)}
        for name, props in want.items():
            r = self.insp(name)
            self.assertEqual(r["state"], "inspected", r)
            P, t = r["inspection"]["properties"], r["inspection"]["timing"]
            for k, v in props.items():
                self.assertEqual(P[k]["value"], v, (name, k))
                self.assertEqual(P[k]["basis"] == "unavailable", v is None, (name, k))
            f = self.dir / name
            self.assertEqual((P["sha256"]["value"], P["bytes"]["value"]), (self.before[name][0], f.stat().st_size))
            self.assertIn("mov", P["container"]["value"])
            self.assertEqual(t["state"], "variable_measured" if name == "vfr.mp4" else "constant_measured", name)
            EVIDENCE["fixtures"][name] = {"timing": t["state"], **{k: [P[k]["value"], P[k]["basis"]] for k in ("display_width", "display_height", "orientation",
                                          "average_frame_rate", "frame_count", "rotation", "audio_streams", "color_transfer")}}
        self.assertAlmostEqual(self.insp("a.mp4")["inspection"]["properties"]["duration_s"]["value"], 8.0, delta=0.1)
        g = self.call("GET", f"{self.pb(self.p0)}/footage")
        self.assertFalse(g["report"]["available"])
        self.assertIn("without one", g["report"]["reason"])  # no plan is needed
        self.assertNotIn("sync confirmed", json.dumps(g))

    def test_a5_unusable_files(self):
        for name, why in (("sound.mp4", "audio only"), ("mkv.mp4", "truncated|box|readable"), ("cut.mp4", "truncated"), ("moov.mp4", "readable|video|size"),
                          ("noise.mp4", "truncated|box"), ("empty.mov", "readable")):
            r = self.insp(name)
            self.assertEqual(r["state"], "unreadable", (name, r))
            self.assertRegex(r["reason"], why)
            self.assertIsNone(r["inspection"]["properties"])
            EVIDENCE["fixtures"][name] = {"unreadable": r["reason"]}
        self.assertIn("regular", self.insp("link.mp4", want=409)["error"])
        self.assertIn("missing", self.insp("gone.mp4", want=409)["error"])
        for ref in ("../a.mp4", "/etc/passwd", "a.txt", "", None, 5, "..mp4", "x/../a.mp4"):
            self.insp(ref, want=404)
        self.insp("a.mp4", want=400, source="path")
        self.call("POST", f"{self.pb(self.p0)}/footage/inspect", {"source": "studio"}, 400)
        with self.assertRaisesRegex(fo.Refused, "larger than"):
            self.inproc(bounds=fo.Bounds(max_bytes=1000)).inspect(self.S.A, self.p0, {"source": "studio", "ref": "small.mp4"})

    def test_a6_reuse_stale_and_changed(self):
        f = self.temp("life.mp4")
        a = self.insp("life.mp4")
        n = len(self.db("SELECT 1 FROM footage_inspections"))
        b = self.insp("life.mp4")
        self.assertEqual((a["reused"], b["reused"], a["inspection"]["id"], len(self.db("SELECT 1 FROM footage_inspections"))),
                         (False, True, b["inspection"]["id"], n))
        os.chmod(f, 0o640)  # only the change time moves
        self.assertEqual(self.file("life.mp4")["state"], "stale")
        self.assertFalse(self.insp("life.mp4")["reused"])
        os.utime(f, (1, 1))
        self.assertEqual(self.file("life.mp4")["state"], "changed")
        self.insp("life.mp4")
        st = f.stat()
        data = bytearray(f.read_bytes())
        data[-10] ^= 1
        f.write_bytes(data)  # same size, then the old times put back: still noticed
        os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))
        self.assertIn(self.file("life.mp4")["state"], ("stale", "changed"))
        self.insp("life.mp4")
        clip(self.dir / "life2.tmp.mp4", frames=20)
        os.replace(self.dir / "life2.tmp.mp4", f)
        self.assertEqual(self.file("life.mp4")["state"], "changed")
        r = self.insp("life.mp4")
        self.assertEqual(r["inspection"]["properties"]["frame_count"]["value"], 20)
        f.unlink()
        self.assertIsNone(self.file("life.mp4"))  # never imported: no longer listed; the records stay
        self.assertGreaterEqual(len(self.db("SELECT 1 FROM footage_inspections WHERE ref='life.mp4'")), 5)
        with closing(sqlite3.connect(self.S.tmp / "data" / "cw.sqlite3")) as c:
            for q in ("UPDATE footage_inspections SET ref='x'", "DELETE FROM footage_inspections"):
                with self.assertRaises(sqlite3.Error):
                    c.execute(q)

    def probe_script(self, body):
        f = self.S.tmp / ("probe_%s.py" % rid()[3:9])
        f.write_text("#!%s\nimport sys, time, os\n%s\n" % (sys.executable, body))
        f.chmod(0o755)
        return str(f)

    def refused(self, why, ref="small.mp4", **k):
        fp, seen = self.temp("bound_%s.mp4" % rid()[3:9]), []
        fx = self.inproc(**k)
        run = fx._run

        def spy(cmd):
            try:
                return run(cmd)
            finally:
                seen.append(True)
        fx._run = spy
        t0 = time.time()
        with self.assertRaisesRegex(fo.Refused, why):
            fx.inspect(self.S.A, self.p0, {"source": "studio", "ref": fp.name})
        self.assertIsNone(fx.proc)
        self.assertEqual(self.db("SELECT 1 FROM footage_inspections WHERE ref=?", fp.name), [])
        self.assertTrue(media.GATE.try_inspect())  # the gate was released
        media.GATE.done_inspecting()
        return time.time() - t0

    def test_a7_bounds_fail_closed(self):
        # F4-B.1R.1 finding 8: the process id comes from the start itself. The program used to write it down, but macOS can need most of the 1 s
        # limit to start a new file, and it was then ended, correctly, before it had written anything.
        pids, start = [], fo.subprocess.Popen

        def popen(*a, **k):
            p = start(*a, **k)
            if "probe_" in str(a[0][0]):
                pids.append(p.pid)  # the stand-ins, not the ffmpeg that makes the clips
            return p
        with unittest.mock.patch.object(fo.subprocess, "Popen", popen):
            for late in ("", "time.sleep(3)\n"):  # also when the program is slow to start
                self.assertLess(self.refused("longer than", ffprobe=self.probe_script(late + "time.sleep(60)"), bounds=fo.Bounds(probe_s=1.0)), 6)
        self.assertEqual(len(pids), 2)
        for pid in pids:
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)  # reaped: existence probe only
        self.refused("memory", ffprobe=self.probe_script("x = bytearray(os.urandom(1 << 20) * 200)\ntime.sleep(30)"), bounds=fo.Bounds(max_rss=100 << 20))
        self.refused("larger than the inspection limit", ffprobe=self.probe_script("while True: sys.stdout.write('x' * 65536)"), bounds=fo.Bounds(max_output=1 << 20))
        self.refused("took longer", bounds=fo.Bounds(hash_s=-1))
        self.refused("critical", pressure=lambda: 4)
        self.refused("unreadable", pressure=lambda: None)
        old, fo.resident_bytes = fo.resident_bytes, lambda pid: None
        try:
            self.refused("could not be monitored", ffprobe=self.probe_script("time.sleep(30)"))
        finally:
            fo.resident_bytes = old
        path, os.environ["PATH"] = os.environ["PATH"], "/nonexistent"
        fp = None
        try:
            fx = self.inproc()
            with self.assertRaisesRegex(fo.Refused, "not installed"):
                fx.inspect(self.S.A, self.p0, {"source": "studio", "ref": self._fresh()})
        finally:
            os.environ["PATH"] = path
        # a probe that fails or prints rubbish is a result about the file, without properties
        for body in ("sys.exit(1)", "print('not json')"):
            r = self.inproc(ffprobe=self.probe_script(body)).inspect(self.S.A, self.p0, {"source": "studio", "ref": self.temp_named(body)})
            self.assertEqual((r["state"], r["inspection"]["properties"]), ("unreadable", None))

    def _fresh(self):  # a copy made without ffmpeg (PATH is empty in that test)
        f = self.dir / "fresh.mp4"
        f.write_bytes((self.dir / "small.mp4").read_bytes())
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        return f.name

    def temp_named(self, body):
        return self.temp("odd_%s.mp4" % hashlib.sha256(body.encode()).hexdigest()[:6]).name

    def test_a7_elevated_pressure_skips_timestamps_then_measures(self):
        f = self.temp("warm.mp4")
        q = {"source": "studio", "ref": f.name}
        r = self.inproc(pressure=lambda: 2).inspect(self.S.A, self.p0, q)
        t = r["inspection"]["timing"]
        self.assertEqual((r["state"], t["state"]), ("inspected", "unknown"))
        self.assertIn("elevated", t["skipped"])
        self.assertTrue(self.inproc(pressure=lambda: 2).inspect(self.S.A, self.p0, q)["reused"])
        r = self.inproc().inspect(self.S.A, self.p0, q)
        self.assertEqual((r["reused"], r["inspection"]["timing"]["state"]), (False, "constant_measured"))
        r = self.inproc(bounds=fo.Bounds(max_packets=40))
        f2 = self.temp("part.mp4", rate="25")
        t = r.inspect(self.S.A, self.p0, {"source": "studio", "ref": f2.name})["inspection"]["timing"]
        self.assertEqual((t["state"], t["complete"], t["packets"]), ("constant_in_sample", False, 40))

    def test_a6_file_changed_during_inspection(self):
        f = self.temp("moving.mp4")
        fx = self.inproc()
        real = fx._measure

        def change(*a):
            out = real(*a)
            os.utime(f, (5, 5))
            return out
        fx._measure = change
        with self.assertRaisesRegex(fo.Refused, "changed while"):
            fx.inspect(self.S.A, self.p0, {"source": "studio", "ref": f.name})
        self.assertEqual(self.db("SELECT 1 FROM footage_inspections WHERE ref='moving.mp4'"), [])

    def test_a8_one_media_operation_at_a_time(self):
        f, g = self.temp("hold1.mp4"), self.temp("hold2.mp4")
        fx, go, inside = self.inproc(), threading.Event(), threading.Event()
        real = fx._measure

        def held(*a):
            inside.set()
            go.wait(10)
            return real(*a)
        fx._measure = held
        t = threading.Thread(target=fx.inspect, args=(self.S.A, self.p0, {"source": "studio", "ref": f.name}))
        t.start()
        self.assertTrue(inside.wait(10))
        with self.assertRaisesRegex(fo.Refused, "another media operation"):
            self.inproc().inspect(self.S.A, self.p0, {"source": "studio", "ref": g.name})
        seen = []
        w = threading.Thread(target=lambda: media.JobRunner.process(type("R", (), {"_process": lambda s, j: seen.append(media.GATE.active)})(), {}))
        w.start()
        time.sleep(0.2)
        self.assertEqual(seen, [])  # an analysis waits for the inspection
        go.set()
        t.join(10), w.join(10)
        self.assertEqual(seen, [1])
        # while an analysis, an upload check or a render runs, an inspection is refused
        q = {"source": "studio", "ref": g.name}

        def attempt(*a, **k):
            with self.assertRaisesRegex(fo.Refused, "another media operation"):
                self.inproc().inspect(self.S.A, self.p0, q)
            seen.append("refused")
            raise media.UploadRejected(422, "stop here")
        fake = type("E", (), {"_render_job": attempt, "_process": attempt})()
        for call in (lambda: Editing._render_thread(fake, None, None, None), lambda: media.JobRunner.process(fake, {})):
            with self.assertRaises(media.UploadRejected):
                call()
        old, media.inspect_upload = media.inspect_upload, attempt
        try:
            import io
            data = (self.dir / "small.mp4").read_bytes()
            with self.assertRaises(media.UploadRejected):
                media.Uploader(self.store, self.paths, media.Limits()).receive(io.BytesIO(data), self.S.A, self.p0, "u.mp4", len(data))
        finally:
            media.inspect_upload = old
        self.assertEqual(seen, [1, "refused", "refused", "refused"])
        self.assertEqual((media.GATE.active, media.GATE.inspecting), (0, False))

    def test_uploads_are_inspected_too(self):
        S, p = self.S, self.S.project(self.S.A)
        hdr = {"Origin": S.server.origin, "X-CW-CSRF": self.c.csrf, "Content-Type": "application/octet-stream", "X-CW-Filename": "ref.mp4", "X-CW-Authorisation": "confirmed"}
        st, _, out = self.c.raw("POST", f"/api/brands/{S.A}/projects/{p}/assets", (self.dir / "small.mp4").read_bytes(), hdr)
        self.assertEqual(st, 201, out)
        aid = (json.loads(out).get("asset") or json.loads(out))["id"]
        t0 = time.time()
        while time.time() - t0 < 60 and self.call("GET", f"/api/brands/{S.A}/projects/{p}/assets")["assets"][0]["latest_job"]["state"] in ("queued", "processing"):
            time.sleep(0.2)
        r = self.insp(aid, p, source="upload")
        self.assertEqual((r["state"], r["inspection"]["properties"]["orientation"]["value"]), ("inspected", "landscape"))
        orig = S.tmp / "data" / "media" / aid / "original.mp4"
        self.assertEqual(stat.S_IMODE(orig.stat().st_mode), 0o400)
        self.insp(aid, self.p0, want=404, source="upload")  # another project's upload
        self.assertIsNone(self.file(aid))
        os.chmod(orig, 0o600)
        data = bytearray(orig.read_bytes())
        data[-10] ^= 1
        orig.write_bytes(data)
        r = self.insp(aid, p, source="upload")
        self.assertEqual(r["state"], "changed")
        self.assertIn("recorded at upload", r["reason"])

    # ---------- gap report
    def test_a10_a11_every_gap_status(self):
        LV = [{"key": "final_landscape", "aspect": "16:9", "target_length_s": 10}]
        for n, src in (("gone1.mp4", "a.mp4"), ("chg1.mp4", "a.mp4"), ("swap1.mp4", "a.mp4"), ("late1.mp4", "a.mp4"), ("count1.mp4", "x2997.mp4"), ("bad1.mp4", "cut.mp4"), ("tch1.mp4", "a.mp4")):
            self.temp(n, lambda f, s=src: f.write_bytes((self.dir / s).read_bytes()))
        files = ["a.mp4", "b.mp4", "port.mp4", "small.mp4", "r30.mp4", "hdr.mp4", "vfr.mp4", "gone1.mp4", "chg1.mp4", "swap1.mp4", "late1.mp4", "count1.mp4", "bad1.mp4", "tch1.mp4"]
        rows = {"sh_okay1": ("a.mp4", 0, 50, 2), "sh_none1": None, "sh_gone1": ("gone1.mp4", 0, 50, 2), "sh_chg01": ("chg1.mp4", 0, 50, 2),
                "sh_swap1": ("swap1.mp4", 0, 50, 2), "sh_late1": ("late1.mp4", 0, 50, 2), "sh_coun1": ("count1.mp4", 0, 50, 2), "sh_bad01": ("bad1.mp4", 0, 50, 2),
                "sh_out01": ("a.mp4", 190, 240, 2), "sh_shor1": ("a.mp4", 0, 48, 2), "sh_edge1": ("a.mp4", 0, 49, 2), "sh_port1": ("port.mp4", 0, 50, 2),
                "sh_smal1": ("small.mp4", 0, 50, 2), "sh_hdr01": ("hdr.mp4", 0, 50, 2), "sh_vfr01": ("vfr.mp4", 0, 50, 2), "sh_nodur": ("a.mp4", 60, 110, None),
                "sh_r3001": ("r30.mp4", 0, 60, 2), "sh_long1": ("b.mp4", 0, 100, 2), "sh_tch01": ("tch1.mp4", 0, 50, 2), "sh_stal1": ("a.mp4", 120, 170, 2)}
        shots = [shot(k, dur=v[3] if v else 2) for k, v in rows.items()]
        shots[0]["locked"] = True
        p, b, assets, pl = self.setup_plan(shots, LV, files, approve=False)
        for k, v in rows.items():
            if v:
                self.link(p, k, assets[v[0]], v[1], v[2])
        g, r = self.gaps(p)
        self.assertEqual(g["sh_okay1"]["status"], "not_inspected")
        for f in files:
            if f != "late1.mp4":
                self.insp(f, p)
        (self.dir / "gone1.mp4").unlink()
        os.utime(self.dir / "chg1.mp4", (9, 9))
        os.chmod(self.dir / "tch1.mp4", 0o640)  # F4-B.1R FI4: only the change time moves
        (self.dir / "swap1.mp4").write_bytes((self.dir / "b.mp4").read_bytes())
        self.insp("swap1.mp4", p)  # inspected again, but no longer what was linked
        cov = self.call("GET", self.pb(p))
        # the shot changes after linking
        u = f"/api/brands/{self.S.A}/projects/{p}/planning/plans/{pl['id']}"
        ct = pl["content"]
        ct["shot_list"]["shots"][-1]["framing"] = "Close"
        pl = self.call("PUT", u, {"revision": pl["revision"], "content": ct, "deliverables": pl["deliverables"]})
        row = self.db("SELECT * FROM plans WHERE id=?", pl["id"])
        g, r = self.gaps(p)
        want = {"sh_okay1": "compatible", "sh_none1": "no_footage", "sh_gone1": "source_missing", "sh_chg01": "source_changed", "sh_swap1": "source_changed",
                "sh_late1": "not_inspected", "sh_coun1": "link_conflict", "sh_bad01": "unreadable", "sh_out01": "range_outside_source", "sh_shor1": "range_too_short",
                "sh_edge1": "compatible", "sh_port1": "format_review", "sh_smal1": "format_review", "sh_hdr01": "format_review", "sh_vfr01": "format_review",
                "sh_nodur": "unknown", "sh_r3001": "compatible", "sh_long1": "compatible", "sh_tch01": "unconfirmed", "sh_stal1": "link_conflict"}
        self.assertEqual({k: s["status"] for k, s in g.items()}, want, {k: s["findings"] for k, s in g.items()})
        self.assertEqual(set(want.values()), set(fo.STATUSES))  # every status is produced
        self.assertEqual(sum(r["totals"].values()), len(rows))
        self.assertEqual([s["shot_id"] for s in r["shots"]], list(rows))  # founder's order
        self.assertEqual([s["planned_s"] for s in r["shots"]], [v[3] if v else 2 for v in rows.values()])
        self.assertTrue(any("variable" in f["text"] for f in g["sh_vfr01"]["findings"]))
        self.assertTrue(any("longer" in f["text"] for f in g["sh_long1"]["findings"]))
        self.assertTrue(any("no sound" in f["text"] for f in g["sh_long1"]["findings"]))
        self.assertTrue(any("no planned duration" in f["text"] for f in g["sh_nodur"]["findings"]))
        self.assertTrue(any("same frames" in f["text"] for f in g["sh_okay1"]["findings"]))
        self.assertEqual(self.db("SELECT * FROM plans WHERE id=?", pl["id"]), row)  # the plan is untouched
        # A11: W4-B coverage is what it was
        self.assertEqual({s["shot_id"]: s["coverage"] for s in cov["shots"]}, {k: "missing" if not v else "out_of_range" if k == "sh_out01" else "covered" for k, v in rows.items()})
        EVIDENCE["gap_report"] = {k: {"status": s["status"], "findings": [f["text"] for f in s["findings"]]} for k, s in g.items()}
        # linking again confirms the new content
        self.link(p, "sh_swap1", assets["swap1.mp4"], 0, 50, replace=True)
        self.assertEqual(self.gaps(p)[0]["sh_swap1"]["status"], "compatible")

    def test_n13_no_invented_targets(self):
        p, b, assets, _ = self.setup_plan([shot("sh_aaaa1")], [{"key": "final_export", "aspect": None, "target_length_s": None}])
        self.link(p, "sh_aaaa1", assets["a.mp4"], 0, 50)
        self.insp("a.mp4", p)
        g, r = self.gaps(p)
        self.assertEqual(g["sh_aaaa1"]["status"], "unknown")
        self.assertIn("declares no video output shape", g["sh_aaaa1"]["findings"][0]["text"])
        self.assertEqual(r["targets"], [{"key": "final_export", "label": "Final video export (format not declared)", "aspect": None, "width": None, "height": None}])

    # ---------- timeline check through the fake bridge
    def assembled(self):
        p, b, assets, pl = self.setup_plan([shot("sh_aaaa1"), shot("sh_bbbb1"), shot("sh_cccc1", "sc_two001")],
                                           [{"key": "final_landscape", "aspect": "16:9", "target_length_s": 6}], ("a.mp4", "b.mp4", "r30.mp4"))
        for s, f, i in (("sh_aaaa1", "a.mp4", 0), ("sh_bbbb1", "b.mp4", 0), ("sh_cccc1", "a.mp4", 100)):
            self.link(p, s, assets[f], i, i + 50)
        pv = self.call("GET", f"{self.pb(p)}/assembly")
        r = self.call("POST", f"{self.pb(p)}/assembly", {"timeline": "cut-1", "preview_digest": pv["digest"], "request_id": rid()})
        self.assertIsNotNone(r["assembly"])
        return p, b, assets, f"{self.pb(p)}/timeline-check"

    def resolve_state(self):
        return [[t.name, t.tc, sorted(t.settings.items())] + [[i.uid, i.kind, i.track, i.start, i.src_in, i.src_out, i.enabled, i.color, sorted(i.props.items())] for i in t.all()]
                for t in F.P.cur.tls]

    def records(self):
        return {t: self.db(f"SELECT * FROM {t} ORDER BY 1") for t in ("plans", "footage_links", "production_assemblies", "edit_locks", "edit_ops", "edit_bindings", "output_decisions")}

    def test_a12_a14_a15_live_path(self):
        p, b, assets, u = self.assembled()
        r = self.call("POST", u, {})
        self.assertEqual((r["result"], r["read"]["live"], r["assembly"]["unchanged_since"], r["counts"]), ("matches", True, True, {"open": 0, "intended": 0, "unknown": 0}))
        state, rec, n = self.resolve_state(), self.records(), len(self.ops)
        journal = sorted((x.name, x.stat().st_size) for x in self.S.root.rglob("*") if x.is_file() and "media" not in x.parts)
        for _ in range(2):
            self.call("GET", u), self.call("GET", f"{self.pb(p)}/footage"), self.call("POST", u, {})
        self.assertEqual(set(self.ops[n:]), {"snapshot"})
        self.assertEqual((self.resolve_state(), self.records()), (state, rec))
        self.assertEqual(sorted((x.name, x.stat().st_size) for x in self.S.root.rglob("*") if x.is_file() and "media" not in x.parts and x.suffix != ".log"),
                         [j for j in journal if not j[0].endswith(".log")])
        # edits made in Resolve's own window (fake GUI)
        FL.gui_trim_end("V1", 0, 10, tl="cut-1")
        stored = self.call("GET", u)
        self.assertEqual((stored["result"], stored["read"]["live"]), ("matches", False))  # the stored reading says it was not re-read
        self.assertIn("may have changed", stored["read"]["text"])
        r = self.call("POST", u, {})
        kinds = {d["kind"]: d for d in r["discrepancies"]}
        self.assertEqual(set(kinds), {"shorter", "source_range", "gap"})
        self.assertEqual({d["since"] for d in r["discrepancies"]}, {"later"})
        self.assertEqual(r["history"], {"changed_in_resolve": 1, "studio_operations": 0})
        EVIDENCE["after_manual_trim"] = [d["text"] for d in r["discrepancies"]]
        # A14: intended, withdrawn, and lapsed when the facts change
        d = kinds["shorter"]
        before = (self.resolve_state(), self.records())
        m = self.call("POST", f"{u}/marks", {"digest": d["digest"], "intended": True, "note": "tighter (fictional)", "revision": r["revision"]})
        x = next(i for i in m["discrepancies"] if i["kind"] == "shorter")
        self.assertEqual((x["intended"]["note"], x["text"], m["counts"]["open"], m["counts"]["intended"]), ("tighter (fictional)", d["text"], 2, 1))
        self.assertEqual((self.resolve_state(), self.records()), before)
        m = self.call("POST", f"{u}/marks", {"digest": d["digest"], "intended": False, "revision": r["revision"]})
        self.assertEqual((m["counts"]["open"], m["counts"]["intended"]), (3, 0))
        for k in list(kinds.values()):
            m = self.call("POST", f"{u}/marks", {"digest": k["digest"], "intended": True, "revision": r["revision"]})
        self.assertEqual((m["result"], m["counts"]), ("matches", {"open": 0, "intended": 3, "unknown": 0}))
        FL.gui_trim_end("V1", 0, 5, tl="cut-1")
        r = self.call("POST", u, {})
        self.assertEqual((r["result"], r["counts"]["intended"]), ("differences", 0))  # new facts: shown again
        self.call("POST", f"{u}/marks", {"digest": d["digest"], "intended": True, "revision": r["revision"]}, 409)
        for bad in ({}, {"digest": d["digest"]}, {"digest": d["digest"], "intended": "yes"}, {"digest": 1, "intended": True, "x": 1}, {"digest": d["digest"], "intended": True}):
            self.call("POST", f"{u}/marks", bad, 400)
        self.call("POST", u, {"fix": True}, 400)
        with closing(sqlite3.connect(self.S.tmp / "data" / "cw.sqlite3")) as c:
            for q in ("UPDATE timeline_marks SET kind='withdrawn'", "DELETE FROM timeline_marks"):
                with self.assertRaises(sqlite3.Error):
                    c.execute(q)
        # missing, reordered and unknown through the bridge
        t = next(t for t in F.P.cur.tls if t.name == "cut-1")
        v = t.GetItemListInTrack("video", 1)
        FL._delete(t, [x for x in t.all() if x.start == v[1].start])
        v[0].start, v[2].start = v[2].start, v[0].start
        v[0].GetClipEnabled = lambda: (_ for _ in ()).throw(RuntimeError("not available"))
        r = self.call("POST", u, {})
        ks = {d["kind"] for d in r["discrepancies"]}
        self.assertTrue({"missing_shot", "order"} <= ks, ks)
        self.assertIn("enabled", {x["what"] for x in r["unknown"]})
        # relinking does not rewrite what the timeline was assembled from
        self.link(p, "sh_aaaa1", assets["b.mp4"], 60, 110, replace=True)
        r = self.call("GET", u)
        self.assertTrue(any("link changed" in n["text"] for n in r["notes"]), r["notes"])
        self.assertEqual(next(s for s in r["shots"] if s["shot_id"] == "sh_aaaa1")["expected_from"], "assembly")

    def test_a13_not_available_states(self):
        u = f"{self.pb(self.p0)}/timeline-check"
        self.assertIn("No plan", self.call("GET", u)["reason"])
        self.call("POST", u, {}, 409)
        p, b, assets, _ = self.setup_plan([shot("sh_aaaa1")], [{"key": "final_landscape"}])
        u = f"{self.pb(p)}/timeline-check"
        r = self.call("GET", u)
        self.assertEqual((r["available"], r["timeline"]), (False, None))
        self.assertIn("No timeline", r["reason"])
        self.call("POST", u, {}, 409)
        # a timeline Content Warrior did not assemble is compared with the links
        self.link(p, "sh_aaaa1", assets["a.mp4"], 0, 50)
        self.call("POST", f"{b}/ops", {"request_id": rid(), "op": "build_timeline", "args": {"timeline": "hand", "segments": [{"asset_id": assets["a.mp4"], "src_in": 0, "src_out": 50}]}})
        r = self.call("GET", u)
        self.assertEqual((r["result"], r["assembly"], r["shots"][0]["expected_from"]), ("matches", None, "link"))

    # ---------- isolation and guards
    def test_a16_isolation(self):
        S, B = self.S, self.S.B
        p, b, assets, u = self.assembled()
        FL.gui_trim_end("V1", 0, 10, tl="cut-1")
        d = self.call("POST", u, {})["discrepancies"][0]
        self.insp("a.mp4", p)
        q = S.project(B)
        for path, body in (("footage", None), ("footage/inspect", {"source": "studio", "ref": "a.mp4"}), ("timeline-check", None), ("timeline-check", {}),
                           ("timeline-check/marks", {"digest": d["digest"], "intended": True, "revision": "0" * 64})):
            self.call("POST" if body is not None else "GET", f"{self.pb(p, B)}/{path}", body, 404)
        self.insp("a.mp4", q, 409, b=B)  # B's own folder has no such file
        r = self.call("GET", f"{self.pb(q, B)}/footage")
        self.assertEqual((r["files"], r["files_total"]), ([], 0))
        bd = S.root / "media" / B
        self.addCleanup(lambda: bd.is_symlink() and bd.unlink())
        os.symlink(self.dir, bd)  # a linked workspace folder never opens another workspace's files
        self.insp("a.mp4", q, 404, b=B)
        self.assertEqual(self.call("GET", f"{self.pb(q, B)}/footage")["files"], [])
        p2 = S.project(S.A)
        self.call("POST", f"{self.pb(p2)}/timeline-check/marks", {"digest": d["digest"], "intended": True, "revision": "0" * 64}, 409)
        self.assertEqual(self.db("SELECT count(*) FROM timeline_marks WHERE project_id=?", p2), [(0,)])

    def test_a1_a9_a17_source_guards(self):
        py = (REPO / "cw" / "footage.py").read_text()
        chk = (REPO / "cw" / "timeline_check.py").read_text()
        for bad in ("O_WRONLY", "O_RDWR", "O_CREAT", ".write(", "write_bytes", "write_text", "os.rename", "os.replace", "unlink", "chmod", "utime", "shutil.copy",
                    "rmtree", "\"ffmpeg\"", "urllib", "http.client", "socket", "runtime", "pkill", "killall"):
            self.assertNotIn(bad, py, bad)
        self.assertEqual(len(re.findall(r"subprocess\.(Popen|run|call|check)", py)), 1)
        self.assertEqual(set(re.findall(r"INSERT INTO (\w+)", py + chk)), {"footage_inspections", "timeline_marks"})
        for bad in ("subprocess", "ffprobe", "execute(b", "client.call", "_ok(", "UPDATE ", "DELETE ", "runtime", "socket", "http"):
            self.assertNotIn(bad, chk, bad)
        js = (REPO / "cw" / "web" / "footage.js").read_text()
        for bad in ("setInterval", "setTimeout", "requestAnimationFrame", "EventSource", "WebSocket", "innerHTML"):
            self.assertNotIn(bad, js, bad)
        for word in ("in focus", "best moment", "good quality", "in sync"):
            for text in re.findall(r'add\("[a-z_]+", "([^"]+)"', py):
                self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
