"""F4-D.4 amendment 2 reproductions (docs/F4D4_ACCEPTANCE.md, I3-r and I1-r), written before any correction and predicted to FAIL at the amendment
commit. Each asserts the corrected behaviour:
- I3-r: a permission withdrawn between the approval preview and its confirmation must make the preview's fingerprint stale (409, nothing approved),
  for (a) a plan card's uploaded picture, (b) a board item's picture, (c) a direction evidence link's source.
- I1-r: a draft whose scenes differ from the approved plan only in order must show that difference in the preview.
Synthetic records in a temporary workspace only."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw.store import Conflict  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4d4 as D4  # noqa: E402


class PermissionBinding(D4.Base):
    def refused(self, approve):
        dump = self.dump()
        with self.assertRaisesRegex(Conflict, "changed since the preview"):
            approve()
        self.assertEqual(self.dump(), dump)

    def test_i3r_a_plan_card_picture_withdrawn(self):
        a = self.a
        im = self.add()
        d = self.ready_plan()
        ct = copy.deepcopy(d["content"])
        ct["storyboard"]["cards"][0]["image"] = T.up(im["id"])
        d = self.save(d, ct)
        pv = a.plans.approval_preview(a.A, a.pA, d["id"], d["revision"])
        self.withdraw(im["id"])
        self.refused(lambda: a.plans.approve(a.A, a.pA, d["id"], d["revision"], pv["fingerprint"]))

    def test_i3r_b_board_picture_withdrawn(self):
        a = self.a
        im = self.add()
        m = self.make(T.item(1, image_id=im["id"]))
        pv = a.boards.approval_preview(a.A, a.pA, m["id"], 1)
        self.withdraw(im["id"])
        self.refused(lambda: a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 1, "impact_fingerprint": pv["fingerprint"]}))

    def test_i3r_c_direction_evidence_withdrawn(self):
        a = self.a
        x = self.direction()
        link = {**a.reference(a.A, a.pA), "ref": "sh_1"}
        x = self.dsave(x, x["choices"], links=[link])
        pv = self.dirs.approval_preview(a.A, a.pA, x["id"], x["revision"])
        self.withdraw_ref(link)
        self.refused(lambda: self.dirs.approve(a.A, a.pA, x["id"], x["revision"], pv["fingerprint"]))


class OrderOnly(D4.Base):
    def test_i1r_reordered_scenes_are_shown(self):
        a = self.a
        first = self.ready_plan()
        first = a.plans.approve(a.A, a.pA, first["id"], first["revision"], a.plans.approval_preview(a.A, a.pA, first["id"], first["revision"])["fingerprint"])
        d = a.plans.create_draft(a.A, a.pA, first["id"])
        ct = copy.deepcopy(d["content"])
        self.assertGreater(len(ct["script"]["scenes"]), 1)
        ct["script"]["scenes"] = list(reversed(ct["script"]["scenes"]))
        d = self.save(d, ct)
        pv = a.plans.approval_preview(a.A, a.pA, d["id"], d["revision"])
        sc = pv["differences"]["by_section"]["scenes"]
        self.assertTrue(any(sc.values()) or any(e["section"] == "scenes" for e in pv["differences"]["shown"]), pv["differences"])


if __name__ == "__main__":
    unittest.main()
