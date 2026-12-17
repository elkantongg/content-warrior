"""F4-D.4 reproductions (server, over HTTP), fixed in docs/F4D4_ACCEPTANCE.md (§3, §4, amendment 1) before any correction. Each test asserts the
corrected behaviour, so a failure at the criteria commit is the reproduction; observations go to evidence/f4d4/repro_*.json whatever the outcome.
Synthetic records and fictional workspaces only."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4d3 as S  # noqa: E402
from tests.harness import REPO, Client, Server  # noqa: E402

OUT = REPO / "evidence/f4d4"
scene, content = S.scene, S.content


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


class Repro(unittest.TestCase):
    def setUp(self):  # a fresh fictional workspace per test (harness correction after the first run: tests shared one project's drafts)
        self.a = T.App().seed()
        self.server = Server(self.a.root)
        self.c = Client(self.server)
        self.c.login()

    def tearDown(self):
        self.server.stop()
        self.a.close()

    def P(self):
        return f"/api/brands/{self.a.A}/projects/{self.a.pA}"

    def plan(self):
        c, P = self.c, self.P()
        for x in c.call("GET", f"{P}/planning")[1]["plans"]:
            if x["status"] == "draft":
                c.call("POST", f"{P}/planning/plans/{x['id']}/discard", {"revision": x["revision"]})
        st, d = c.call("POST", f"{P}/planning/plans", {"from": "new"})
        st, d = c.call("PUT", f"{P}/planning/plans/{d['id']}", {"revision": d["revision"], "deliverables": [{"key": "storyboard"}],
                                                                "content": content(scenes=[scene(1)]), "made_in": "page"})
        self.assertEqual(st, 200, d)
        return d

    def test_ir1_approval_previews_exist(self):
        c, P = self.c, self.P()
        d = self.plan()
        st, dr = c.call("POST", f"{P}/consultation/directions", {"from": "brand_records"})
        st, mb = c.call("POST", f"{P}/moodboards", T.board())
        out = {"plan": c.call("GET", f"{P}/planning/plans/{d['id']}/approval-preview?revision={d['revision']}")[0],
               "direction": c.call("GET", f"{P}/consultation/directions/{dr['id']}/approval-preview?revision={dr['revision']}")[0],
               "board": c.call("GET", f"{P}/moodboards/{mb['id']}/approval-preview?revision=1")[0]}
        note("repro_ir1.json", out)
        self.assertEqual(out, {"plan": 200, "direction": 200, "board": 200})

    def test_ir2_approval_without_fingerprint_refused(self):
        c, P = self.c, self.P()
        d = self.plan()
        st_plan, r_plan = c.call("POST", f"{P}/planning/plans/{d['id']}/approve", {"revision": d["revision"]})
        st, dr = c.call("POST", f"{P}/consultation/directions", {"from": "brand_records"})
        st_dir, r_dir = c.call("POST", f"{P}/consultation/directions/{dr['id']}/approve", {"revision": dr["revision"]})
        st, mb = c.call("POST", f"{P}/moodboards", T.board())
        st_mb, r_mb = c.call("POST", f"{P}/moodboards/{mb['id']}/decisions", {"kind": "approved", "revision": 1})
        out = {"plan": [st_plan, r_plan.get("error") or r_plan.get("status")], "direction": [st_dir, r_dir.get("error") or r_dir.get("status")],
               "board": [st_mb, r_mb.get("error") or r_mb.get("standing")]}
        note("repro_ir2.json", out)
        self.assertEqual((st_plan, st_dir, st_mb), (400, 400, 400), out)

    def test_ur3_operation_replay(self):
        c, P = self.c, self.P()
        d = self.plan()
        st, cv = c.call("POST", f"/api/brands/{self.a.A}/conversations", {"project_id": self.a.pA})
        st, g = c.call("GET", f"/api/brands/{self.a.A}/conversations/{cv['id']}/edit-grant?kind=plan&record={d['id']}&scope=section:scenes")
        self.assertEqual(st, 200, g)
        body = {"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": content(scenes=[scene(1, title="once")]),
                "made_in": cv["id"], "scope": {"section": "scenes"}, "grant": g["grant"], "operation": "eo_00000000000000a1"}
        first = c.call("PUT", f"{P}/planning/plans/{d['id']}", body)
        body2 = dict(body, grant=first[1].get("edit_grant") or g["grant"], revision=first[1].get("revision", d["revision"]))  # the same operation sent again
        second = c.call("PUT", f"{P}/planning/plans/{d['id']}", body2)
        rows = self.a.q("SELECT COUNT(*) FROM plan_revisions WHERE plan_id=?", d["id"])[0][0]
        out = {"first": [first[0], first[1].get("error") or first[1].get("revision")], "replay": [second[0], second[1].get("error") or second[1].get("revision")], "rows": rows}
        note("repro_ur3.json", out)
        self.assertEqual((first[0], second[0]), (200, 409), out)
        self.assertEqual(rows, d["revision"] + 1)


if __name__ == "__main__":
    unittest.main()
