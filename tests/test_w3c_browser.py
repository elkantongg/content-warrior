"""W3-C C15: editing assistance in the Editing studio and the Creative Partner conversation, in headless Google Chrome
(tests/cdp.py), against bridge v2.3.1 over the FAKE Resolve.

Nothing here is evidence of Resolve's behaviour or of any AI's quality: replies are written by this test and imported as
"written by me" or as a manual-bridge reply with a declared fixture tool. Every studio action is a real click; "GUI edits"
stand in for a human working in Resolve. Screenshots go to evidence/w3c/screenshots/.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, REPO  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from w3b_fixture import FL, Studio  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "w3c" / "screenshots"


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class W3cClickThrough(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-w3c-ui-")
        cls.br = Browser(width=1600, height=1100)
        cls.br.navigate(new_link(cls.S.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        SHOTS.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.S.close()

    def js(self, expr):
        return self.br.eval(expr)

    def shot(self, name):
        self.br.screenshot(SHOTS / f"{name}.png", full=not self.js("!!document.querySelector('dialog[open]')"))

    def open_studio(self):
        h = f"#/editing?brand={self.A}&project={self.p}"
        self.js(f"location.hash = '#/brands'")
        self.br.wait_route("#/brands")
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('[data-testid=xa-panel]')")

    def card(self, pid, status):
        self.br.wait(f"document.querySelector(\"[data-proposal='{pid}'][data-status='{status}']\")")

    def reply(self, req, v, a, ripple):
        return {"edit_request_id": req["id"], "intent": "Drop the slow first shot (test text, not AI)", "expected_revision": req["revision"],
                "operation": {"op": "remove_items", "args": {"unique_ids": [v["uid"], a["uid"]], "ripple": ripple}},
                "targets": [{k: v[k2] for k, k2 in (("unique_id", "uid"), ("track", "track"), ("start", "start"), ("end", "end"))}],
                "linked_items": [{k: a[k2] for k, k2 in (("unique_id", "uid"), ("track", "track"), ("start", "start"), ("end", "end"))}],
                "expected_effects": "The film opens on the second shot.", "risks": ["the opening loses its establishing shot"],
                "confirmations": ["ripple"] if ripple else [], "advisory": ["Consider a J-cut into the second shot"]}

    def test_assist_click_through(self):
        S, br = self.S, self.br
        A, p, b, assets = S.studio()
        self.A, self.p, xb = A, p, b + "/assist"
        S.op(b, "add_track", {"kind": "video"})
        S.op(b, "place_clip", {"asset_id": assets["s"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"})
        self.open_studio()
        # 1. choose a clip, prepare the request
        br.click(".et-item[data-track=V1][data-start='0']")
        br.wait("document.querySelector('[data-testid=insp-name]')")
        br.click("[data-testid=xa-new]")
        br.wait("document.querySelector('#xa-text') && document.querySelector('#xa-text').offsetParent")
        v = next(x for x in S.items(b, "V1") if x["start"] == 0)
        a = next(x for x in S.items(b, "A1") if x["start"] == 0)
        self.assertTrue(self.js(f"document.querySelector(\"[data-scope='{v['uid']}']\").checked"))
        br.type_into("#xa-text", "Cut the slow first shot (fictional)")
        br.click("#xa-ripple")
        br.click("[data-testid=xa-prepare]")
        br.wait("document.querySelector('[data-testid=xa-package]') && document.querySelector('[data-testid=xa-package]').value.length > 0")
        req = S.c.call("GET", xb)[1]["requests"][0]
        self.assertIn(req["id"], self.js("document.querySelector('[data-testid=xa-package]').value"))
        self.assertEqual(req["scope"]["all"], sorted([v["uid"], a["uid"]]))
        self.shot("01_request_package")
        # 2. paste the reply (manual bridge, declared tool), import for review
        self.js(f"document.querySelector('[data-testid=xa-reply]').value = {json.dumps(json.dumps(self.reply(req, v, a, True)))}")
        br.type_into("[data-testid=xa-tool]", "Test fixture text (no AI)")
        br.click("[data-testid=xa-import]")
        br.wait("document.querySelector('[data-proposal]')")
        pid = S.c.call("GET", xb)[1]["proposals"][0]["id"]
        self.card(pid, "proposed")
        review = self.js(f"document.querySelector(\"[data-proposal='{pid}'] [data-testid=xa-review]\").textContent")
        for need in ("Remove", v["uid"], a["uid"], "opens on the second shot", "establishing shot", "ripple", "J-cut"):
            self.assertIn(need, review)
        self.shot("02_proposal_review")
        # 3. approve: the ripple impact must be confirmed in the page
        br.click(f"[data-proposal='{pid}'] [data-testid=xa-approve]")
        br.wait("document.querySelector('[data-testid=xa-ripple-impact]')")
        self.assertIn("V2", self.js("document.querySelector('[data-testid=xa-ripple-impact]').textContent"))
        br.click("#dialog-confirm")  # not acknowledged: refused in the page
        br.wait("document.querySelector('dialog[open] .error')")
        self.assertEqual(S.c.call("GET", f"{xb}/proposals/{pid}")[1]["status"], "proposed")
        br.click("#xa-ripple-ack")
        self.shot("03_ripple_approval")
        br.click("#dialog-confirm")
        self.card(pid, "approved")
        # 4. execute, verified
        br.click(f"[data-proposal='{pid}'] [data-testid=xa-execute]")
        self.card(pid, "executed")
        br.wait(f"document.querySelector(\"[data-proposal='{pid}'] [data-testid=xa-verification][data-passed=true]\")")
        self.assertNotIn(v["uid"], [x["uid"] for x in S.items(b)])
        self.assertEqual([x["start"] for x in S.items(b, "V2")], [10])
        self.shot("04_executed_verified")
        # 5. stale: Resolve changes after a proposal is prepared -> refused with the changes, then refreshed
        v, a = (next(x for x in S.items(b, t) if x["start"] == 0) for t in ("V1", "A1"))
        st, req2 = S.c.call("POST", f"{xb}/requests", {"instruction": "Remove the new first shot (fictional)", "scope": [v["uid"]],
                                                       "allowed_ops": ["remove_items"], "allow_ripple": False, "include_linked": True})
        st, p2 = S.c.call("POST", f"{xb}/requests/{req2['id']}/import", {"reply": json.dumps(self.reply(req2, v, a, False)), "source": "founder"})
        self.open_studio()
        self.card(p2["id"], "proposed")
        uid = FL.gui_clip_color("V1", 0, "Orange")
        br.click(f"[data-proposal='{p2['id']}'] [data-testid=xa-approve]")
        br.wait(f"document.querySelector(\"[data-proposal='{p2['id']}'] [data-testid=xa-card-out] .error\")")
        out = self.js(f"document.querySelector(\"[data-proposal='{p2['id']}'] [data-testid=xa-card-out]\").textContent")
        self.assertIn("stale", out)
        self.assertIn(uid, out)
        self.shot("05_stale_refused")
        self.open_studio()
        self.card(p2["id"], "stale")
        br.click(f"[data-proposal='{p2['id']}'] [data-testid=xa-refresh]")
        self.card(p2["id"], "superseded")
        reqs = S.c.call("GET", xb)[1]["requests"]
        self.assertEqual(reqs[0]["refreshed_from"], req2["id"])
        # 6. reject
        v, a = (next(x for x in S.items(b, t) if x["start"] == 0) for t in ("V1", "A1"))
        st, p3 = S.c.call("POST", f"{xb}/requests/{reqs[0]['id']}/import", {"reply": json.dumps(self.reply(reqs[0], v, a, False)), "source": "founder"})
        self.assertEqual(p3["status"], "proposed", p3)
        self.open_studio()
        br.click(f"[data-proposal='{p3['id']}'] [data-testid=xa-reject]")
        self.card(p3["id"], "rejected")
        self.assertIn(v["uid"], [x["uid"] for x in S.items(b)])
        # 7. Creative Partner conversation: the same records
        cv = S.c.call("POST", f"/api/brands/{A}/conversations", {"title": "Opening edit (fictional)", "project_id": p})[1]
        h = f"#/partner?brand={A}&project={p}&conv={cv['id']}"
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        br.wait("document.querySelector('[data-testid=conv-editing]')")
        br.click("[data-testid=conv-xa-new]")
        br.wait("document.querySelector('[data-testid=conv-editing] [data-scope]') && document.querySelector('[data-testid=conv-editing] [data-scope]').offsetParent")
        br.click(f"[data-testid=conv-editing] [data-scope='{v['uid']}']")
        br.type_into("[data-testid=conv-editing] #xa-text", "Shorten the opening (fictional)")
        br.click("[data-testid=conv-editing] [data-testid=xa-prepare]")
        br.wait("document.querySelector('[data-testid=conv-xa-list] li')")
        conv_req = S.c.call("GET", f"/api/brands/{A}/conversations/{cv['id']}")[1]["editing"]["requests"][0]
        self.assertEqual(conv_req["conversation_id"], cv["id"])
        self.assertIn(conv_req["id"], [r["id"] for r in S.c.call("GET", xb)[1]["requests"]])
        self.assertIn(f"#/editing?brand={A}&project={p}", self.js("document.querySelector('[data-testid=conv-xa-open]').getAttribute('href')"))
        self.shot("06_conversation_editing")
        ov = S.c.call("GET", xb)[1]
        (REPO / "evidence" / "w3c" / "browser_records.json").write_text(json.dumps(
            {"note": "FAKE Resolve; replies written by the test, not AI; CW records after the click-through",
             "requests": len(ov["requests"]), "proposals": [(x["id"], x["status"]) for x in ov["proposals"]]}, indent=1))


if __name__ == "__main__":
    unittest.main()
