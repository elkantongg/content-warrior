"""W1b B4/B5 at module level: the promoted analysis (cw/analysis.py) against exp 005 ground truth and
against the experiment's own code. Fixtures are SYNTHETIC (experiments/005-*/media, ground_truth.json).
Fixture-based verification only; says nothing about accuracy on real adverts.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import REPO  # noqa: E402

sys.path.insert(0, str(REPO))
from cw import analysis as CW  # noqa: E402

EXP = REPO / "experiments" / "005-reference-intelligence"
MEDIA = EXP / "media"
GT = json.loads((MEDIA / "ground_truth.json").read_text())["fixtures"]
PARAMS = dict(CW.DEFAULT_PARAMS, **json.loads((EXP / "params.json").read_text())["params"])
PARAMS["max_extract"] = CW.DEFAULT_PARAMS["max_extract"]  # app extraction limit (documented change 3)
TESTS = ["t1_cuts_25", "t2_hard_25", "t3_portrait_30", "t4_counter_2997", "t5_counter_vfr"]


def load_exp():
    spec = importlib.util.spec_from_file_location("exp005_analyze", EXP / "analyze.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def counter_level(path):
    """Exp 005 R2 method: the PNG is full-range RGB; map back to the limited-range luma level."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:"],
                         capture_output=True, check=True).stdout
    return 16 + (sum(raw[0::3]) / (len(raw) // 3)) * 219 / 255


@unittest.skipUnless(all((MEDIA / f"{t}.mp4").exists() for t in TESTS), "exp 005 fixtures missing: run make_fixtures.py")
class AnalysisGroundTruth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-w1b-an-"))
        cls.res, cls.stages = {}, {}
        for t in TESTS:
            seen = []
            cls.res[t], _ = CW.analyze(str(MEDIA / f"{t}.mp4"), str(cls.tmp / t), dict(PARAMS), progress=seen.append)
            cls.stages[t] = seen

    def test_b04_progress_reports_every_stage_in_order(self):
        for t in TESTS:
            self.assertEqual(self.stages[t], list(CW.STAGES), t)

    def test_b04_hard_cuts_18_of_18_no_false(self):
        """Exp 005 R3 set: t1 (11) + t2 (5) + t3 (2) hard cuts, ±1 frame, no false hard cuts."""
        tp = fp = gt_n = 0
        for t in ("t1_cuts_25", "t2_hard_25", "t3_portrait_30"):
            gt = sorted(GT[t]["boundaries"])
            det = sorted(c["frame"] for c in self.res[t]["cuts"])
            used = set()
            for g in gt:
                m = next((d for d in det if d not in used and abs(d - g) <= 1), None)
                if m is not None:
                    used.add(m)
            tp += len(used)
            fp += len(det) - len(used)
            gt_n += len(gt)
        self.assertEqual((tp, gt_n, fp), (18, 18, 0))

    def test_b04_gradual_transitions_detected_t2(self):
        gt = GT["t2_hard_25"]["gradual"]
        det = self.res["t2_hard_25"]["gradual"]
        for g in gt:
            self.assertTrue(any(d["start"] <= g["end"] + 2 and d["end"] >= g["start"] - 2 for d in det), g)

    def test_b04_t3_shots_match_ground_truth(self):
        self.assertEqual(len(self.res["t3_portrait_30"]["shots"]), len(GT["t3_portrait_30"]["shots"]))

    def test_b04_counter_frame_count_and_timestamps(self):
        for t in ("t4_counter_2997", "t5_counter_vfr"):
            r, g = self.res[t], GT[t]
            self.assertEqual(r["frame_count"], g["frames"], t)
            self.assertEqual(len(r["pts"]), len(g["pts"]))
            self.assertTrue(all(abs(a - b) < 1e-6 for a, b in zip(r["pts"], g["pts"])), t)

    def test_b04_metadata(self):
        for t in TESTS:
            r = self.res[t]
            w, h = map(int, GT[t]["size"].split("x")) if "size" in GT[t] else (320, 180)
            self.assertEqual((r["metadata"]["video"]["width"], r["metadata"]["video"]["height"]), (w, h), t)
            self.assertEqual(r["metadata"]["video"]["rotation"], 0)
            if "duration" in GT[t]:
                fps = {"25": 25, "30": 30}[GT[t]["rate"]]
                self.assertLessEqual(abs(r["duration_s"] - GT[t]["duration"]), 1 / fps + 1e-6, t)

    def test_b05_representative_frames_are_exact_source_frames(self):
        """Counter fixtures encode the frame index in luma: Y = 16 + 4*(n mod 50)."""
        checked = 0
        for t in ("t4_counter_2997", "t5_counter_vfr"):
            r = self.res[t]
            for s in r["shots"]:
                k = s["representative_frame"]
                e = r["extracted"][str(k)]
                self.assertNotIn("error", e)
                self.assertAlmostEqual(e["pts"], r["pts"][k], places=6)
                y = counter_level(self.tmp / t / "frames" / e["png"])
                self.assertLessEqual(abs(y - (16 + 4 * (k % 50))), 2, (t, k, y))  # neighbours differ by 4
                checked += 1
        self.assertGreater(checked, 100)

    def test_b04_parity_with_experiment_code(self):
        """Promotion changed no measurement: identical cuts/gradual/flashes/shots/pacing/pts/luma/audio."""
        exp = load_exp()
        P = dict(exp.DEFAULT_PARAMS, **json.loads((EXP / "params.json").read_text())["params"])
        for t in ("t1_cuts_25", "t2_hard_25", "t5_counter_vfr"):
            e, _ = exp.analyze(str(MEDIA / f"{t}.mp4"), str(self.tmp / f"exp_{t}"), P)
            for k in ("cuts", "gradual", "flashes", "sustained", "shots", "pacing", "frame_count", "pts", "frame_luma", "audio"):
                self.assertEqual(self.res[t][k], e[k], (t, k))

    def test_b04_rotation_metadata(self):
        rot = self.tmp / "rot90.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-display_rotation", "90", "-i", str(MEDIA / "t4_counter_2997.mp4"),
                        "-c", "copy", str(rot)], check=True)
        meta = CW.probe(str(rot))
        self.assertEqual(abs(meta["video"]["rotation"]), 90)

    def test_b18_capabilities_declare_not_measured(self):
        caps = self.res["t1_cuts_25"]["capabilities"]
        for k in ("camera_or_subject_motion", "typography_text_overlays", "objects_faces_people", "transcription_speech",
                  "music_structure_beats", "narrative_story_structure", "style_mood_quality_brand_fit"):
            self.assertTrue(caps[k].startswith("not_measured"), k)
        self.assertFalse(self.res["t1_cuts_25"]["labels"]["is_creative_judgement"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
