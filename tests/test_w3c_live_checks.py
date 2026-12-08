"""W3-C live judges (experiments/010-edit-assist-live/checks.py): wrong outcomes must not pass. No Resolve."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / "010-edit-assist-live"))
import checks as K  # noqa: E402


def snap(items, rev="r1"):
    tracks, ids = {}, {}
    for u, t, s, e, *rest in items:  # rest: [linked, source_start]
        ln, src = (rest + [[], 0])[:2] if len(rest) < 2 else rest
        tracks.setdefault(t, {"items": []})["items"].append({"name": "c", "start": s, "end": e, "source_start": src, "clip_color": "",
                                                            "linked": ln})
        ids.setdefault(t, []).append(u)
    return {"revision": rev, "tracks": tracks, "item_unique_ids": ids}


class Judges(unittest.TestCase):
    def test_package(self):
        live = snap([("u1", "V1", 0, 50)])
        good = {"revision": "r1", "package": "rev r1 items u1"}
        self.assertTrue(K.judge_package(good, live, ["F1.mp4"])[0])
        self.assertFalse(K.judge_package(dict(good, package="r1 F1.mp4"), live, ["F1.mp4"])[0])
        self.assertFalse(K.judge_package(dict(good, revision="r0"), live, [])[0])

    def test_executed(self):
        p = {"status": "executed", "verification": {"passed": True}, "exec_request_id": "er_1"}
        self.assertTrue(K.judge_executed(p, {"er_1": {"state": "done"}})[0])
        self.assertFalse(K.judge_executed(p, {"er_1": {"state": "done"}, "er_2": {"state": "done"}})[0])
        self.assertFalse(K.judge_executed(dict(p, verification={"passed": False}), {"er_1": {"state": "done"}})[0])
        self.assertFalse(K.judge_executed(p, {"er_9": {"state": "done"}})[0])

    def test_others_unchanged(self):
        b = snap([("u1", "V1", 0, 50), ("u2", "V1", 50, 100), ("u3", "V2", 60, 80)])
        a = snap([("u2", "V1", 0, 50), ("u3", "V2", 10, 30)])
        self.assertTrue(K.judge_others_unchanged(b, a, {"u1"}, {"u2": 50, "u3": 50})[0])
        self.assertFalse(K.judge_others_unchanged(b, a, {"u1"}, {"u2": 50})[0])  # an unpredicted shift
        c = copy.deepcopy(a)
        c["tracks"]["V2"]["items"][0]["clip_color"] = "Orange"
        self.assertFalse(K.judge_others_unchanged(b, c, {"u1"}, {"u2": 50, "u3": 50})[0])
        self.assertFalse(K.judge_others_unchanged(b, snap([("u2", "V1", 0, 50)]), {"u1"}, {"u2": 50})[0])  # u3 gone

    def test_replacement(self):
        b = snap([("v", "V1", 0, 50, ["A1@0"]), ("a", "A1", 0, 50, ["V1@0"])])
        disc = {"eligible": True, "digest": "d", "group": [{"unique_id": "v", "track": "V1"}, {"unique_id": "a", "track": "A1"}],
                "pieces": [{"start": 5, "src_in": 5, "src_out": 45}]}
        prop = {"approval": {"confirm": {"replacement": "d"}}}
        good = snap([("v2", "V1", 5, 45, ["A1@5"], 5), ("a2", "A1", 5, 45, ["V1@5"], 5)])
        self.assertTrue(K.judge_replacement_live(disc, prop, b, good)[0])
        unlinked = snap([("v2", "V1", 5, 45, [], 5), ("a2", "A1", 5, 45, ["V1@5"], 5)])
        self.assertFalse(K.judge_replacement_live(disc, prop, b, unlinked)[0])
        wrong = snap([("v2", "V1", 5, 40, ["A1@5"], 5), ("a2", "A1", 5, 45, ["V1@5"], 5)])
        self.assertFalse(K.judge_replacement_live(disc, prop, b, wrong)[0])
        self.assertFalse(K.judge_replacement_live(disc, {"approval": {"confirm": {}}}, b, good)[0])

    def test_refused_and_preservation(self):
        self.assertTrue(K.judge_refused_nothing_changed(409, {}, {"a": 1}, {"a": 1}, "r", "r")[0])
        self.assertFalse(K.judge_refused_nothing_changed(409, {}, {"a": 1}, {"a": 1, "b": 2}, "r", "r")[0])
        self.assertFalse(K.judge_refused_nothing_changed(409, {}, {}, {}, "r", "s")[0])
        self.assertFalse(K.judge_refused_nothing_changed(200, {}, {}, {}, "r", "r")[0])
        before = {"journal": {"j1": "h"}}
        self.assertTrue(K.judge_preservation(before, {"journal": {"j1": "h", "j2": "x"}}, {"journal": lambda k: k == "j2"})[0])
        self.assertFalse(K.judge_preservation(before, {"journal": {"j1": "changed"}}, {})[0])
        self.assertFalse(K.judge_preservation(before, {"journal": {"j1": "h", "j3": "x"}}, {"journal": lambda k: k == "j2"})[0])


if __name__ == "__main__":
    unittest.main()
