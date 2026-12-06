"""A1 regression tests (docs/W1F_E_ACCEPTANCE.md Part 1; finding: docs/W1F_D_ACCEPTANCE.md -> "Authority finding A1").

A1 was: when one request named different fields for different items ("scene 2's voiceover and scene 3's duration"),
`proposals.interpret_scope` applied the union of the fields to every named item, and a confirmed cross-product scope let an
unrequested field change through `check_authority`. Session 19 recorded it here as two reproduction tests plus two
`expectedFailure` tests (output: evidence/w1f_d/test_run_session19.txt; readings before and after the fix:
evidence/w1f_e/a1_readings.json). W1f-E (founder-approved) attributes fields per clause; the expected-failure tests are
now ordinary tests and the reproduction tests assert the corrected scope.

Pure-code tests use a fictional draft. The integrated tests go through `python3 -m cw` with the TEST FIXTURE runtime (not
AI) on both the conversation path and the manual bridge.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fictional import HALDEN  # noqa: E402
from test_w1f import FixtureEnv  # noqa: E402
from test_w1f_c import SCENES, upd  # noqa: E402
from test_w1f_d import ORIGINAL_10, UNSEEN_NARROW, WHOLE_TASK  # noqa: E402

from cw import proposals as props  # noqa: E402
from cw import validation as v  # noqa: E402

S1, S2, S3 = "sc_c0000001", "sc_c0000002", "sc_c0000003"
COMPOUND = [  # A1.1 (request, the per-item fields the request names)
    ("Only change scene 2's voiceover and scene 3's duration.", {S2: ["voiceover"], S3: ["duration_s"]}),
    ("Change the voiceover of scene 2 and the visual of scene 3; nothing else.", {S2: ["voiceover"], S3: ["visual"]}),
    ("Only make scene 1 shorter and scene 2's on-screen text bolder.", {S1: ["duration_s"], S2: ["on_screen_text"]}),
    ("Make scene 1 4 seconds long and change scene 2's visual; leave scene 3 alone.", {S1: ["duration_s"], S2: ["visual"]}),
]
SHARED = [  # A1.2
    ("Only change scene 2's voiceover and duration.", {S2: ["duration_s", "voiceover"]}),
    ("Only change the voiceover of scenes 2 and 3.", {S2: ["voiceover"], S3: ["voiceover"]}),
    ("Only make scenes 1 and 2 shorter.", {S1: ["duration_s"], S2: ["duration_s"]}),
]
EXCLUSION = [  # A1.3
    ("Make scene 1 4 seconds long and change scene 2's visual; leave scene 3 alone.", {S1: ["duration_s"], S2: ["visual"]}),
    ("Please rewrite the voiceover in scene 2 and leave scenes 1 and 3 untouched.", {S2: ["voiceover"]}),
]
AMBIGUOUS = [  # A1.4 (request, words the reason must contain)
    ("Scene 2: new voiceover. Scene 3: 4 seconds.", "which fields belong to which scene"),
    ("Change scene 2 and scene 3, voiceover and duration.", "which fields belong to which scene"),
    ("Only change scene 2 and the duration of scene 3.", "no field could be attributed to scene 2"),
]
ROW1 = COMPOUND[0][0]
ROW1_SCOPE = {"targets": [{"section": "scenes", "id": S2, "fields": ["voiceover"]},
                          {"section": "scenes", "id": S3, "fields": ["duration_s"]}]}


def scenes(unlocked=False):
    sc = json.loads(json.dumps(SCENES))
    if unlocked:
        for s in sc:
            s.pop("locked", None)
    return sc


def draft(unlocked=False):
    return {"treatment": {"fields": {}}, "script": {"scenes": scenes(unlocked)}, "storyboard": {"cards": []},
            "shot_list": {"shots": []}, "schedule": {"tasks": []}}


def fields_by_item(scope):
    return {t["id"]: t["fields"] for t in scope["targets"]}


class A1Reading(unittest.TestCase):
    def read(self, text):
        return props.interpret_scope(text, draft(), "script")

    def test_a1_1_compound_requests_exact_per_item(self):
        for text, asked in COMPOUND:
            r = self.read(text)
            self.assertTrue(r["narrowing"], text)
            self.assertEqual(r["ambiguous"], [], text)
            self.assertEqual(fields_by_item(r["scope"]), asked, text)

    def test_a1_2_shared_fields_unchanged(self):
        for text, asked in SHARED:
            self.assertEqual(fields_by_item(self.read(text)["scope"]), asked, text)

    def test_a1_3_exclusions_never_targets(self):
        for text, asked in EXCLUSION:
            r = self.read(text)
            self.assertEqual(fields_by_item(r["scope"]), asked, text)
            self.assertNotIn(S3 if S3 not in asked else "-", fields_by_item(r["scope"]), text)

    def test_a1_4_ambiguity_gives_no_scope(self):
        for text, why in AMBIGUOUS:
            r = self.read(text)
            self.assertTrue(r["narrowing"], text)
            self.assertIsNone(r["scope"], text)
            self.assertIn(why, " ".join(r["ambiguous"]), text)
            with self.assertRaises(props.ScopeConfirmationNeeded):
                props.scope_gate(text, draft(), "script", None, None)

    def test_a1_5_table_n_unchanged(self):
        sc2 = {"targets": [{"section": "scenes", "id": S2, "fields": ["duration_s"]}]}
        for t in ORIGINAL_10:
            self.assertEqual(self.read(t)["scope"], sc2, t)
        for t, fields in UNSEEN_NARROW:
            r = self.read(t)
            self.assertTrue(r["narrowing"], t)
            if fields is None:
                self.assertIsNone(r["scope"], t)
            else:
                self.assertEqual(r["scope"], {"targets": [{"section": "scenes", "id": S2, "fields": fields}]}, t)
        r = props.interpret_scope("Update only the pacing in the treatment.", draft(), "treatment")
        self.assertEqual(r["scope"], {"targets": [{"section": "treatment", "field": "pacing"}]})
        for t in WHOLE_TASK:
            task = "shot_list" if "shot list" in t else "schedule" if "schedule" in t else "script"
            self.assertFalse(props.interpret_scope(t, draft(), task)["narrowing"], t)

    def test_a1_6_authority_refuses_unrequested_cross_item_fields(self):
        scope = self.read(ROW1)["scope"]
        self.assertEqual(scope, ROW1_SCOPE)
        ct = draft(unlocked=True)
        for op in (upd("op1", S2, duration_s=3), upd("op1", S3, voiceover="New words.")):
            with self.assertRaises(v.ValidationError) as e:
                props.check_authority([op], ct, "script", scope=scope)
            self.assertIn("outside the narrow scope", str(e.exception))
        props.check_authority([upd("op1", S2, voiceover="Thrown slowly."), upd("op2", S3, duration_s=4)], ct, "script", scope=scope)


class A1Integrated(FixtureEnv, unittest.TestCase):
    """A1.4, A1.6, A1.7 through the real app (test fixture runtime, not AI), on an unlocked three-scene draft."""

    @classmethod
    def setUpClass(cls):
        cls.start()
        c = cls.c
        cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "A1 reel (fictional)"})[1]["id"]
        pl = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = scenes(unlocked=True)
        st, plan = c.call("PUT", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{pl['id']}",
                          {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        assert st == 200, plan
        cls.plan_url = f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{pl['id']}"
        cls.pbase = f"/api/brands/{cls.A}/projects/{cls.pA}/proposals"

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def plan(self):
        return self.call("GET", self.plan_url)[1]

    def bridge_body(self, text, **extra):
        p = self.plan()
        return {"task": "script", "request": text, "plan_id": p["id"], "plan_revision": p["revision"],
                "include": {"brand": False, "brief": False, "direction": False, "annotations": False}, "references": [], **extra}

    def converse(self, text, **extra):
        cid = self.call("POST", f"/api/brands/{self.A}/conversations", {"project_id": self.pA})[1]["id"]
        return self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/messages",
                         {"text": text, "assistance": "propose", "task": "script", **extra})

    def bridge(self, text, ops, **extra):
        st, rq = self.call("POST", f"{self.pbase}/requests", self.bridge_body(text, **extra))
        assert st == 201, rq
        raw = {"request_id": rq["id"], "summary": "test fixture (not AI)", "ops": ops}
        st, imp = self.call("POST", f"{self.pbase}/requests/{rq['id']}/import", {"text": json.dumps(raw), "declared_runtime": "test fixture"})
        assert st == 201, imp
        pid = imp["proposal"]["id"] if "proposal" in imp else imp["id"]
        return self.call("GET", f"{self.pbase}/{pid}")[1]

    def conversation(self, text, ops, **extra):
        self.queue(json.dumps({"request_id": "{request_id}", "summary": "test fixture (not AI)", "ops": ops}))
        st, d = self.converse(text, **extra)
        assert st == 201, d
        return self.call("GET", f"{self.pbase}/{d['messages'][-1]['proposal_id']}")[1]

    def accept(self, p, ops):
        return self.call("POST", f"{self.pbase}/{p['id']}/accept",
                         {"plan_revision": p["request"]["plan_revision"], "selected": [{"op": o} for o in ops]})

    def test_a1_7_preview_is_per_item_on_both_paths(self):
        n0 = len(self.payloads())
        st, d = self.converse(ROW1)
        self.assertEqual((st, d["scope_confirmation"]["scope"]), (409, ROW1_SCOPE), d)
        st, d = self.call("POST", f"{self.pbase}/requests", self.bridge_body(ROW1))
        self.assertEqual((st, d["scope_confirmation"]["scope"]), (409, ROW1_SCOPE), d)
        for text, why in AMBIGUOUS:  # A1.4: ambiguity is refused on both paths, with no scope offered
            st, d = self.converse(text)
            self.assertEqual(st, 409, (text, d))
            self.assertIsNone(d["scope_confirmation"]["scope"], text)
            self.assertIn(why, json.dumps(d), text)
            st, d = self.call("POST", f"{self.pbase}/requests", self.bridge_body(text))
            self.assertEqual(st, 409, (text, d))
            self.assertIsNone(d["scope_confirmation"]["scope"], text)
        self.assertEqual(len(self.payloads()), n0, "nothing sent to a model")

    def test_a1_6_7_cross_item_change_refused_on_both_paths(self):
        for path in (self.conversation, self.bridge):
            for bad in (upd("op1", S2, duration_s=3), upd("op1", S3, voiceover="New words.")):
                p = path(ROW1, [bad], scope=ROW1_SCOPE)
                self.assertEqual(p["status"], "invalid", (path.__name__, bad))
                self.assertIn("outside the narrow scope", " ".join(p["errors"]), path.__name__)
                self.assertEqual(self.accept(p, ["op1"])[0], 409, path.__name__)
            before = self.plan()
            p = path(ROW1, [upd("op1", S2, voiceover="Thrown slowly."), upd("op2", S3, duration_s=4)], scope=ROW1_SCOPE)
            self.assertEqual(p["status"], "proposed", (path.__name__, p.get("errors")))
            st, r = self.accept(p, ["op1", "op2"])
            self.assertEqual(st, 200, r)
            new = r["plan"]["content"]["script"]["scenes"]
            old = before["content"]["script"]["scenes"]
            self.assertEqual((new[1]["voiceover"], new[2]["duration_s"]), ("Thrown slowly.", 4))
            self.assertEqual([s["id"] for s in new], [s["id"] for s in old])
            for i, s in enumerate(new):  # no other content field changed (provenance metadata is expected on changed items)
                for k in props.ITEM_FIELDS["scenes"]:
                    if (i, k) not in ((1, "voiceover"), (2, "duration_s")):
                        self.assertEqual(s.get(k), old[i].get(k), (path.__name__, i, k))


if __name__ == "__main__":
    unittest.main()
