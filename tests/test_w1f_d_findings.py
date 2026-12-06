"""Diagnostic tests for the open authority finding A1 (docs/W1F_D_ACCEPTANCE.md -> "Authority finding A1").

A1: when one request names different fields for different items ("scene 2's voiceover and scene 3's duration"),
`proposals.interpret_scope` applies the union of the fields to every named item (a cross product). The user is then
offered, and `check_authority` enforces, a wider scope than the request asked for.

These tests change no contract. `test_a1_reproduces_*` asserts today's behaviour so the defect stays visible;
`test_a1_expected_*` is the proposed correction, marked expectedFailure until the founder approves a fix. When the fix
lands, the reproduction tests fail and the expected tests pass unexpectedly: both must then be updated together.
Pure code, no model, fictional draft.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_w1f_c import SCENES  # noqa: E402

from cw import proposals as props  # noqa: E402
from cw import validation as v  # noqa: E402

S1, S2, S3 = "sc_c0000001", "sc_c0000002", "sc_c0000003"
CASES = [  # (request, the per-item fields the request actually names)
    ("Only change scene 2's voiceover and scene 3's duration.", {S2: ["voiceover"], S3: ["duration_s"]}),
    ("Change the voiceover of scene 2 and the visual of scene 3; nothing else.", {S2: ["voiceover"], S3: ["visual"]}),
    ("Only make scene 1 shorter and scene 2's on-screen text bolder.", {S1: ["duration_s"], S2: ["on_screen_text"]}),
]


def draft(unlocked=False):
    sc = json.loads(json.dumps(SCENES))
    if unlocked:
        for s in sc:
            s.pop("locked", None)
    return {"treatment": {"fields": {}}, "script": {"scenes": sc}, "storyboard": {"cards": []},
            "shot_list": {"shots": []}, "schedule": {"tasks": []}}


def fields_by_item(scope):
    return {t["id"]: sorted(t["fields"]) for t in scope["targets"]}


class A1CrossProductScope(unittest.TestCase):
    def test_a1_reproduces_union_applied_to_every_item(self):
        for text, asked in CASES:
            r = props.interpret_scope(text, draft(), "script")
            self.assertEqual(r["ambiguous"], [], text)
            union = sorted({f for fs in asked.values() for f in fs})
            self.assertEqual(fields_by_item(r["scope"]), {i: union for i in asked}, text)

    def test_a1_reproduces_authority_accepts_unrequested_field(self):
        text = CASES[0][0]
        scope = props.interpret_scope(text, draft(), "script")["scope"]
        op = {"id": "op1", "op": "update", "section": "scenes", "target": S2, "changes": {"duration_s": 3}}
        props.check_authority([op], draft(unlocked=True), "script", scope=scope)  # accepted today: not asked for

    @unittest.expectedFailure
    def test_a1_expected_fields_attributed_per_item(self):
        for text, asked in CASES:
            r = props.interpret_scope(text, draft(), "script")
            self.assertEqual(fields_by_item(r["scope"]), {i: sorted(f) for i, f in asked.items()}, text)

    @unittest.expectedFailure
    def test_a1_expected_authority_refuses_unrequested_field(self):
        scope = props.interpret_scope(CASES[0][0], draft(), "script")["scope"]
        op = {"id": "op1", "op": "update", "section": "scenes", "target": S2, "changes": {"duration_s": 3}}
        with self.assertRaises(v.ValidationError):
            props.check_authority([op], draft(unlocked=True), "script", scope=scope)

    def test_a1_single_item_and_shared_fields_unaffected(self):
        """Control: one item, or fields stated once for several items, are read correctly today and must stay so."""
        r = props.interpret_scope("Only change scene 2's voiceover and duration.", draft(), "script")
        self.assertEqual(fields_by_item(r["scope"]), {S2: ["duration_s", "voiceover"]})
        r = props.interpret_scope("Only change the voiceover of scenes 2 and 3.", draft(), "script")
        self.assertEqual(fields_by_item(r["scope"]), {S2: ["voiceover"], S3: ["voiceover"]})


if __name__ == "__main__":
    unittest.main()
