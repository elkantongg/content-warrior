"""F3-E.1: baseline outcome of B1, B2, B5a/b at f8d1651 (before code). Fixture runtime, fictional data; records outcomes only."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_f3c import MENU, f2c  # noqa: E402
from test_f3e import DECL, F3eBase, rep  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "evidence" / "f3e1" / "baseline_probe.json"


class Probe(F3eBase, unittest.TestCase):
    def placeholder_task(self, b, p, resp="script"):
        cid = self.conv(b, project=p)
        self.queue(f2c(specialists=[(resp, "Instagram caption")]))
        d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", {"text": MENU, "assistance": "discuss"})[1]
        m = [x for x in d["messages"] if x["role"] == "assistant"][-1]
        um = [x for x in d["messages"] if x["role"] == "user"][-1]["id"]
        self.call("POST", f"/api/brands/{b}/premise-holds/{m['hold']['premises'][0]['hold_id']}/resolve", {"action": "placeholder"})
        st, wr = self.call("POST", f"/api/brands/{b}/projects/{p}/agency/requests", {"conversation_id": cid, "message_id": um, "responsibilities": [resp]})
        return wr["tasks"][0]["id"]

    def marks(self, pid):
        return self.db().execute("SELECT count(*) FROM premise_marks WHERE ref_table='proposals' AND ref_id=?", (pid,)).fetchone()[0]

    def test_probe(self):
        out = {}
        b = self.ws()
        p = self.proj(b)
        t = self.placeholder_task(b, p)
        pv = self.preview(b, p, [t], "bridge")
        bt = self.confirm(b, p, pv, [t], "bridge")
        r = bt["runs"][0]
        st, pp = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/requests/{r['request_id']}/import",
                           {"text": rep("script_update").replace("{request_id}", r["request_id"]), "declared_runtime": DECL})
        out["B1_ordinary_marks"] = self.marks(pp["id"])
        # B2: held mark placed after the package
        p2 = self.proj(b)
        t2 = self.route(b, p2, ["script"])["script"]
        pv = self.preview(b, p2, [t2], "bridge")
        bt = self.confirm(b, p2, pv, [t2], "bridge")
        r = bt["runs"][0]
        cid = self.conv(b, project=p2)
        self.queue(f2c())
        d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", {"text": "Draft a reel script announcing our weekend pottery workshop.", "assistance": "discuss"})[1]
        hid = [x for x in d["messages"] if x["role"] == "assistant"][-1]["hold"]["premises"][0]["hold_id"]
        db = self.db()
        db.execute("INSERT INTO premise_marks (id, brand_id, project_id, hold_id, ref_table, ref_id, created_at) VALUES (?,?,?,?,?,?,?)",
                   ("pm_" + "b" * 16, b, p2, hid, "office_tasks", t2, "2026-12-13T00:00:00.000+00:00"))
        db.close()
        st, pp = self.call("POST", f"/api/brands/{b}/projects/{p2}/proposals/requests/{r['request_id']}/import",
                           {"text": rep("script_update").replace("{request_id}", r["request_id"]), "declared_runtime": DECL})
        out["B2_ordinary_status"] = pp.get("status")
        # B5a: W2-B request for the held task
        pl = self.draft(b, p2)
        st, rq = self.call("POST", f"/api/brands/{b}/projects/{p2}/proposals/requests",
                           {"task": "script", "request": "Revise (fictional).", "plan_id": pl["id"], "plan_revision": pl["revision"],
                            "include": {"brand": False, "brief": False, "direction": False, "annotations": False}, "references": [], "office_task_id": t2})
        out["B5a_http"] = st
        out["B5a_error"] = rq.get("error")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    unittest.main()
