"""W3-B closeout: the live driver's pass conditions (experiments/009-editing-studio/live_checks.py) refuse wrong outcomes.

Pure functions over synthetic snapshots; no Resolve, no bridge. Each test builds a correct outcome that must pass, then
the specific wrong outcomes the independent review named, each of which must fail.
"""
import copy
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "experiments" / "009-editing-studio"))
import live_checks as LC  # noqa: E402


def item(track, start, end, linked=(), markers=None, src=0, name="F1.mp4"):
    return {"track": track, "start": start, "end": end, "linked": list(linked), "markers": markers or {},
            "source_start": src, "source_end": src + end - start, "name": name}


def snap(rev, tracks, extra=()):
    """tracks: {key: [(uid, item), ...]}"""
    s = {"revision": rev, "tracks": {}, "item_unique_ids": {}, "settings": {}, "markers": {}, "length": 0}
    for key in ("V1", "V2", "A1", "A2") + tuple(extra):
        rows = tracks.get(key, [])
        s["tracks"][key] = {"items": [it for _, it in rows]}
        s["item_unique_ids"][key] = [u for u, _ in rows]
    return s


BUILT = snap("r1", {"V1": [("v1", item("V1", 0, 50, ["A1@0"])), ("v2", item("V1", 50, 100, ["A1@50"]))],
                    "A1": [("a1", item("A1", 0, 50, ["V1@0"])), ("a2", item("A1", 50, 100, ["V1@50"]))]})


def dom_of(s):
    return {"revision": s["revision"], "tracks": [k for k in s["tracks"]],
            "items": [{"uid": u, "track": it["track"], "start": it["start"], "end": it["end"]} for u, it in LC.items_by_uid(s).items()]}


class L3(unittest.TestCase):
    frames = {"F1": (100, 100), "F6": (50, 50)}

    def test_correct(self):
        self.assertTrue(LC.judge_l3(BUILT, BUILT, dom_of(BUILT), self.frames)[0])

    def test_display_differs_from_readback(self):
        d = dom_of(BUILT)
        d["items"][1]["start"] = 49  # page draws an item one frame off
        self.assertFalse(LC.judge_l3(BUILT, BUILT, d, self.frames)[0])
        d = dom_of(BUILT)
        d["items"].pop()  # page omits an item that Resolve has (e.g. on A1)
        self.assertFalse(LC.judge_l3(BUILT, BUILT, d, self.frames)[0])
        d = dom_of(BUILT)
        d["tracks"] = ["V1", "A1"]  # page omits empty tracks
        self.assertFalse(LC.judge_l3(BUILT, BUILT, d, self.frames)[0])

    def test_api_agreement_alone_is_not_enough(self):
        # CW's stored snapshot and the page agree with each other, but Resolve says otherwise
        stale = copy.deepcopy(BUILT)
        live = copy.deepcopy(BUILT)
        live["revision"] = "r2"
        live["tracks"]["A1"]["items"][1]["end"] = 90
        self.assertFalse(LC.judge_l3(live, stale, dom_of(stale), self.frames)[0])
        self.assertFalse(LC.judge_l3(None, BUILT, dom_of(BUILT), self.frames)[0])

    def test_unlinked_audio_or_frame_mismatch(self):
        s = copy.deepcopy(BUILT)
        s["tracks"]["A1"]["items"][0]["linked"] = []
        self.assertFalse(LC.judge_l3(s, s, dom_of(s), self.frames)[0])
        self.assertFalse(LC.judge_l3(BUILT, BUILT, dom_of(BUILT), {"F1": (100, 97)})[0])
        self.assertFalse(LC.judge_l3(BUILT, BUILT, dom_of(BUILT), {})[0])


class L4(unittest.TestCase):
    def test_revert(self):
        ok = ({"status": "done"}, {"status": "done", "result": {"revert_check": {"restored": True}}}, "r1", "r1")
        self.assertTrue(LC.judge_revert(*ok)[0])
        self.assertFalse(LC.judge_revert(ok[0], {"status": "done", "result": {}}, "r1", "r1")[0])  # field missing
        self.assertFalse(LC.judge_revert(ok[0], ok[1], "r1", "r3")[0])  # revision not restored
        self.assertFalse(LC.judge_revert(ok[0], {"status": "failed", "result": {"revert_check": {"restored": True}}}, "r1", "r1")[0])

    def ripple_case(self):
        before = snap("r1", {"V1": [("v1", item("V1", 0, 50, ["A1@0"])), ("v2", item("V1", 50, 100, ["A1@50"]))],
                             "A1": [("a1", item("A1", 0, 50, ["V1@0"])), ("a2", item("A1", 50, 100, ["V1@50"]))],
                             "V2": [("p", item("V2", 60, 80))]})
        after = snap("r2", {"V1": [("v2", item("V1", 0, 50, ["A1@0"]))], "A1": [("a2", item("A1", 0, 50, ["V1@0"]))],
                            "V2": [("p", item("V2", 10, 30))]})
        imp = {"digest": "d1", "other_tracks_shifted": ["V2"],
               "shifts": [{"unique_id": "v2", "track": "V1", "from": 50, "to": 0}, {"unique_id": "a2", "track": "A1", "from": 50, "to": 0},
                          {"unique_id": "p", "track": "V2", "from": 60, "to": 10}]}
        op = {"status": "done", "confirmation": {"ripple": {"digest": "d1"}}, "result": {"ripple_check": {"matches_prediction": True}}}
        return imp, op, before, after

    def test_ripple(self):
        imp, op, before, after = self.ripple_case()
        self.assertTrue(LC.judge_ripple(imp, op, before, after)[0])
        bad = copy.deepcopy(op)
        bad["result"]["ripple_check"]["matches_prediction"] = False
        self.assertFalse(LC.judge_ripple(imp, bad, before, after)[0])  # recorded, but not a match
        bad = copy.deepcopy(op)
        del bad["result"]["ripple_check"]
        self.assertFalse(LC.judge_ripple(imp, bad, before, after)[0])  # comparison absent
        wrong = copy.deepcopy(after)
        wrong["tracks"]["V2"]["items"][0]["start"] = 60  # other track did not shift
        self.assertFalse(LC.judge_ripple(imp, op, before, wrong)[0])
        self.assertFalse(LC.judge_ripple(dict(imp, digest="other"), op, before, after)[0])
        self.assertFalse(LC.judge_ripple(dict(imp, other_tracks_shifted=[]), op, before, after)[0])

    def replacement_case(self):
        before = snap("r1", {"V1": [("v1", item("V1", 0, 50, ["A1@0"]))], "A1": [("a1", item("A1", 0, 50, ["V1@0"]))]})
        after = snap("r2", {"V1": [("n1", item("V1", 5, 45, ["A1@5"]))], "A1": [("n2", item("A1", 5, 45, ["V1@5"]))]})
        disc = {"eligible": True, "group": [{"unique_id": "v1"}, {"unique_id": "a1"}]}
        op = {"status": "done", "result": {"identity_changed": {"old": ["v1", "a1"], "new": ["n1", "n2"]}}}
        return disc, op, before, after

    def test_replacement(self):
        disc, op, before, after = self.replacement_case()
        self.assertTrue(LC.judge_replacement(disc, op, before, after, {"V1": [(5, 45)], "A1": [(5, 45)]})[0])
        lost_audio = snap("r2", {"V1": [("n1", item("V1", 5, 45))]})
        bad = copy.deepcopy(op)
        bad["result"]["identity_changed"]["new"] = ["n1"]
        self.assertFalse(LC.judge_replacement(disc, bad, before, lost_audio)[0])  # linked audio not preserved
        unlinked = snap("r2", {"V1": [("n1", item("V1", 5, 45))], "A1": [("n2", item("A1", 5, 45))]})
        self.assertFalse(LC.judge_replacement(disc, op, before, unlinked)[0])  # placed but not relinked
        half = copy.deepcopy(op)
        half["result"]["identity_changed"]["old"] = ["v1"]
        self.assertFalse(LC.judge_replacement(disc, half, before, after)[0])  # mapping is not the disclosed group
        still = snap("r2", {"V1": [("v1", item("V1", 0, 50, ["A1@0"])), ("n1", item("V1", 5, 45, ["A1@5"]))],
                            "A1": [("a1", item("A1", 0, 50, ["V1@0"])), ("n2", item("A1", 5, 45, ["V1@5"]))]})
        self.assertFalse(LC.judge_replacement(disc, op, before, still)[0])  # old items not removed
        self.assertFalse(LC.judge_replacement(disc, op, before, after, {"V1": [(5, 40)]})[0])  # wrong span
        nomap = copy.deepcopy(op)
        del nomap["result"]["identity_changed"]
        self.assertFalse(LC.judge_replacement(disc, nomap, before, after)[0])

    def test_replacement_link_identities(self):
        """Live brief: reciprocal link IDENTITIES. Matching spans and a link count of one are not enough."""
        disc, op, before, after = self.replacement_case()
        # the new video points at the OLD audio's position partner on another track; the span matches, count is one
        cross = snap("r2", {"V1": [("n1", item("V1", 5, 45, ["A2@5"])), ("v2", item("V1", 50, 100, ["A1@50"]))],
                            "A1": [("n2", item("A1", 5, 45, ["V1@5"])), ("a2", item("A1", 50, 100, ["V1@50"]))],
                            "A2": [("x", item("A2", 5, 45, ["V1@5"]))]})
        self.assertFalse(LC.judge_replacement(disc, op, before, cross)[0])
        # one-way link: video -> audio, but the audio links nowhere
        oneway = snap("r2", {"V1": [("n1", item("V1", 5, 45, ["A1@5"])), ("v2", item("V1", 50, 100, ["A1@50"]))],
                             "A1": [("n2", item("A1", 5, 45)), ("a2", item("A1", 50, 100, ["V1@50"]))]})
        self.assertFalse(LC.judge_replacement(disc, op, before, oneway)[0])
        # the new video links to an untouched audio item (not a new id) that happens to sit at its start
        foreign = snap("r2", {"V1": [("n1", item("V1", 5, 45, ["A1@50"])), ("v2", item("V1", 50, 100, ["A1@50"]))],
                              "A1": [("n2", item("A1", 5, 45, ["V1@5"])), ("a2", item("A1", 50, 100, ["V1@50"]))]})
        self.assertFalse(LC.judge_replacement(disc, op, before, foreign)[0])


class L5(unittest.TestCase):
    pre = snap("r1", {"V1": [("t", item("V1", 5, 45, ["A1@5"])), ("m", item("V1", 120, 130, ["A1@120"]))],
                      "A1": [("ta", item("A1", 5, 45, ["V1@5"])), ("ma", item("A1", 120, 130, ["V1@120"]))]})

    def edited(self, cut=10, marker=True, trim_uid="t", extra=None):
        s = copy.deepcopy(self.pre)
        by = {u: it for k in s["tracks"] for u, it in zip(s["item_unique_ids"][k], s["tracks"][k]["items"])}
        for u in (trim_uid, "ta"):
            by[u]["end"] -= cut
            by[u]["source_end"] -= cut
        if marker:
            by["m"]["markers"] = {"0": {"color": "Blue"}}
        if extra:
            extra(by)
        return s

    def diff(self, post):
        from cw.editing import diff
        return diff(self.pre, post)

    def setUp(self):
        sys.path.insert(0, str(REPO))

    def test_both_edits_detected(self):
        post = self.edited()
        self.assertTrue(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])

    def test_any_nonempty_diff_is_not_enough(self):
        post = self.edited(marker=False)  # only the trim: the marker was not detected
        self.assertFalse(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])
        post = self.edited(cut=0)  # only the marker
        self.assertFalse(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])
        post = self.edited(cut=40)  # a different edit than intended
        self.assertFalse(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])

    def test_wrong_items_or_extra_changes(self):
        post = self.edited()
        self.assertFalse(LC.judge_l5_detection(self.pre, post, self.diff(post), "m", "t")[0])  # identities swapped
        post = self.edited(extra=lambda by: by["ma"].update(clip_color="Orange"))
        self.assertFalse(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])  # unrelated change
        start_moved = self.edited(extra=lambda by: by["t"].update(start=6))
        self.assertFalse(LC.judge_l5_detection(self.pre, start_moved, self.diff(start_moved), "t", "m")[0])
        replaced = copy.deepcopy(self.edited())
        replaced["item_unique_ids"]["V1"][0] = "t2"  # trim reported as a new identity
        self.assertFalse(LC.judge_l5_detection(self.pre, replaced, self.diff(replaced), "t", "m")[0])

    def test_marker_copied_to_linked_audio(self):
        """Resolve 21 copies a clip marker on a linked V item to its A partner (W3-B run 2, L5a attempt 1)."""
        mk = {"0": {"color": "Blue"}}
        post = self.edited(extra=lambda by: by["ma"].update(markers=dict(mk)))
        self.assertTrue(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])
        post = self.edited(extra=lambda by: by["ma"].update(markers={"3": {"color": "Red"}}))  # not the same marker
        self.assertFalse(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])
        post = self.edited(extra=lambda by: by["ma"].update(markers=dict(mk), end=128))  # marker plus another change
        self.assertFalse(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])
        post = self.edited(extra=lambda by: by["ta"].update(markers=dict(mk)))  # marker on a non-partner of m
        self.assertFalse(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])
        post = self.edited(extra=lambda by: by["ta"].update(end=30))  # trim partner cut by a different amount
        self.assertFalse(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])
        post = self.edited(marker=False, extra=lambda by: by["ma"].update(markers=dict(mk)))  # marker only on audio
        self.assertFalse(LC.judge_l5_detection(self.pre, post, self.diff(post), "t", "m")[0])

    def test_unchanged_requires_the_edited_items(self):
        b = {"t": {"end": 35}, "m": {"markers": {"0": 1}}}
        self.assertTrue(LC.judge_unchanged(b, dict(b), ["t", "m"])[0])
        self.assertFalse(LC.judge_unchanged({}, {}, ["t", "m"])[0])  # vacuous comparison
        self.assertFalse(LC.judge_unchanged(b, {"t": {"end": 36}, "m": b["m"]}, ["t", "m"])[0])


class L7(unittest.TestCase):
    ok_op = {"status": "cancelled", "result": {"stop_reason": "cancel_file", "status": {"JobStatus": "Cancelled"}}}

    def test_cancel_caused_stop(self):
        self.assertTrue(LC.judge_cancel((200, {"cancel_requested": True}), self.ok_op, [], ["a.mp4"], ["a.mp4"])[0])

    def test_unrelated_failure_does_not_pass(self):
        failed = {"status": "failed", "result": {"stop_reason": None, "status": {"JobStatus": "Failed"}}}
        self.assertFalse(LC.judge_cancel((200, {"cancel_requested": True}), failed, [], [], [])[0])
        resolve_cancel = {"status": "cancelled", "result": {"stop_reason": None, "status": {"JobStatus": "Cancelled"}}}
        self.assertFalse(LC.judge_cancel((200, {"cancel_requested": True}), resolve_cancel, [], [], [])[0])  # not our cancel
        self.assertFalse(LC.judge_cancel((None, "already finished"), self.ok_op, [], [], [])[0])  # cancel never sent
        self.assertFalse(LC.judge_cancel((409, {"error": "x"}), self.ok_op, [], [], [])[0])
        self.assertFalse(LC.judge_cancel((200, {"cancel_requested": True}), self.ok_op, [{"id": "ed_x"}], [], [])[0])
        self.assertFalse(LC.judge_cancel((200, {"cancel_requested": True}), self.ok_op, [], [], ["ed_x.part"])[0])


class L8(unittest.TestCase):
    def test_pid_required(self):
        self.assertTrue(LC.judge_pid_gone(4242, False, False)[0])
        self.assertFalse(LC.judge_pid_gone(None, False, False)[0])  # vacuous: nothing was checked
        self.assertFalse(LC.judge_pid_gone(4242, True, False)[0])
        self.assertFalse(LC.judge_pid_gone(4242, False, True)[0])

    def test_zombie_is_not_running(self):
        """W3-B run 2, L8a attempt 1: the stopped bridge stayed as a zombie until Resolve reaped it."""
        for stat in ("", "Z", "Z+", "Zs"):
            self.assertFalse(LC.proc_running(stat), stat)
        for stat in ("S", "S+", "R", "Ss", "U", "T", "I"):
            self.assertTrue(LC.proc_running(stat), stat)
        self.assertFalse(LC.proc_running(None))


class L9(unittest.TestCase):
    png = b"\x89PNG\r\n\x1a\n" + b"x" * 10

    def test_export_is_not_content(self):
        self.assertTrue(LC.judge_still_export(200, self.png, (1920, 1080), "r1", "r1")[0])
        self.assertFalse(LC.judge_still_export(200, b"GIF89a", (1920, 1080), "r1", "r1")[0])
        self.assertFalse(LC.judge_still_export(200, self.png, (4, 2), "r1", "r1")[0])  # placeholder-sized image
        self.assertFalse(LC.judge_still_export(200, self.png, (1920, 1080), "r1", "r2")[0])

    def test_identity(self):
        self.assertTrue(LC.judge_still_identity({10: 9.0, 11: 8.5, 12: 0.8, 13: 8.7}, 12)[0])
        self.assertFalse(LC.judge_still_identity({10: 9.0, 11: 0.7, 12: 0.8, 13: 8.7}, 12)[0])  # wrong frame
        self.assertFalse(LC.judge_still_identity({11: 1.0, 12: 0.9, 13: 1.0}, 12)[0])  # not distinguishable
        self.assertFalse(LC.judge_still_identity({}, 12)[0])

    def test_founder_comparison_required(self):
        tc = "01:00:05:00"
        ok = {"by": "founder", "matches_viewer": True, "frame_seen": tc}
        self.assertTrue(LC.judge_founder_still(ok, tc)[0])
        self.assertTrue(LC.judge_founder_still(dict(ok, frame_seen=" 01;00;05;00"), tc)[0])  # drop-frame separators as typed
        self.assertFalse(LC.judge_founder_still(None, tc)[0])
        self.assertFalse(LC.judge_founder_still(dict(ok, by="driver"), tc)[0])
        self.assertFalse(LC.judge_founder_still(dict(ok, matches_viewer=False), tc)[0])
        self.assertFalse(LC.judge_founder_still(dict(ok, frame_seen="01:00:05:01"), tc)[0])  # viewer one frame off
        self.assertFalse(LC.judge_founder_still(dict(ok, frame_seen=""), tc)[0])
        self.assertFalse(LC.judge_founder_still(ok, None)[0])  # phase1 recorded no expected timecode

    def test_expected_timecode(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("w3b_run_live", REPO / "experiments" / "009-editing-studio" / "run_live.py")
        RL = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(RL)
        s = {"start_timecode": "01:00:00:00", "settings": {"timelineFrameRate": "25"}}
        self.assertEqual(RL.tc_at(s, 125), "01:00:05:00")
        self.assertEqual(RL.tc_at(s, 24), "01:00:00:24")
        self.assertIsNone(RL.tc_at({"settings": {}}, 125))



class L9Inset(unittest.TestCase):
    """Founder-approved L9b_identity attempt 2: the moving region comes from the SOURCE clip, and the unchanged judge must
    still refuse a wrong frame. Synthetic clip: a static yellow card with a small moving testsrc2 inset (like F6)."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        import subprocess
        import tempfile
        spec = importlib.util.spec_from_file_location("w3b_run_live", REPO / "experiments" / "009-editing-studio" / "run_live.py")
        cls.RL = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.RL)
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-l9inset-"))
        cls.clip = cls.tmp / "card.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0xE8C020:s=1920x1080:r=25:d=1.2",
                        "-f", "lavfi", "-i", "testsrc2=s=320x180:r=25:d=1.2", "-filter_complex", "[0][1]overlay=40:40",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-qp", "0", str(cls.clip)], check=True)
        cls.still = {}
        for n in (10, 12):  # a "Resolve still": the frame as PNG with a small level offset, like the live still
            out = cls.tmp / f"still{n}.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(cls.clip), "-vf", f"select=eq(n\\,{n}),lutyuv=y=val+3",
                            "-vsync", "0", "-frames:v", "1", str(out)], check=True)
            cls.still[n] = out

    @classmethod
    def tearDownClass(cls):
        import shutil
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_region_from_source(self):
        x0, y0, x1, y1 = self.RL.moving_region(self.clip)
        self.assertTrue(36 <= x0 <= 48 and 36 <= y0 <= 48 and 352 <= x1 <= 364 and 212 <= y1 <= 224, (x0, y0, x1, y1))

    def test_right_frame_passes_wrong_frame_fails(self):
        box = self.RL.moving_region(self.clip)
        ok, why = LC.judge_still_identity(self.RL.region_errors(self.still[10], self.clip, range(7, 14), box), 10)
        self.assertTrue(ok, why)
        self.assertFalse(LC.judge_still_identity(self.RL.region_errors(self.still[12], self.clip, range(7, 14), box), 10)[0])


class L1Comparison(unittest.TestCase):
    """W3-B run 2, L1a/L1b attempt 1: an earlier cw_bridge_w3b.py present at prepare stayed on the `before` side of the
    'other scripts unchanged' comparison. Both sides now exclude it; the installed file is checked by hash instead."""

    @staticmethod
    def module():
        """Load exp 009's driver by path: other experiments also have a run_live.py on sys.path."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("w3b_run_live", REPO / "experiments" / "009-editing-studio" / "run_live.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def run_check(self, fn, before, after, w3a_same=True):
        R = self.R
        got = []
        saved = (R.scripts_hashes, R.w3a_state_hashes, R.record, R.SCRIPTS)
        try:
            R.scripts_hashes = lambda: dict(after)
            R.w3a_state_hashes = lambda: "w" if w3a_same else "x"
            R.record = lambda test, passed, **ev: got.append(passed)
            R.SCRIPTS = ["/s1", "/s2"]
            fn({"scripts_before": before, "bridge_sha": "B", "w3a_state_before": "w"})
        finally:
            R.scripts_hashes, R.w3a_state_hashes, R.record, R.SCRIPTS = saved
        return got[0]

    def test_l1_checks(self):
        R = self.R = self.module()
        before = {"/s1/other.py": "o", "/s1/cw_bridge_w3b.py": "OLD", "/s2/cw_bridge_w3b.py": "OLD"}
        good = {"/s1/other.py": "o", "/s1/cw_bridge_w3b.py": "B", "/s2/cw_bridge_w3b.py": "B"}
        for fn in (R.check_l1a, R.check_l1b):
            self.assertTrue(self.run_check(fn, before, good), fn.__name__)
            self.assertFalse(self.run_check(fn, before, dict(good, **{"/s1/other.py": "changed"})), fn.__name__)
            self.assertFalse(self.run_check(fn, before, dict(good, **{"/s1/new.py": "n"})), fn.__name__)  # file added
            self.assertFalse(self.run_check(fn, before, dict(good, **{"/s2/cw_bridge_w3b.py": "OLD"})), fn.__name__)
            self.assertFalse(self.run_check(fn, before, {k: v for k, v in good.items() if k != "/s2/cw_bridge_w3b.py"}), fn.__name__)
        self.assertFalse(self.run_check(R.check_l1b, before, good, w3a_same=False))  # W3-A state changed


if __name__ == "__main__":
    unittest.main()
