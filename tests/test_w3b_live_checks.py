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
        self.assertTrue(LC.judge_founder_still({"by": "founder", "matches_viewer": True, "frame_seen": "01:00:00:12"})[0])
        self.assertFalse(LC.judge_founder_still(None)[0])
        self.assertFalse(LC.judge_founder_still({"by": "driver", "matches_viewer": True, "frame_seen": "x"})[0])
        self.assertFalse(LC.judge_founder_still({"by": "founder", "matches_viewer": False, "frame_seen": "x"})[0])


if __name__ == "__main__":
    unittest.main()
