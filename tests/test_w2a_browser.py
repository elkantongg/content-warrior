"""W2-A click-through in headless Google Chrome (tests/cdp.py): the Production office, the suggested-date decision in the plan,
the partner's state-of-play panel and the bridge's delegation choice.

Workspaces are FICTIONAL. No runtime is authorised (nothing is sent anywhere). Proposals are pasted fixtures, not AI.
Screenshots go to evidence/w2a/screenshots/.
"""
import json
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fictional import HALDEN, HALDEN_BRIEF, NORTHBOUND  # noqa: E402
from harness import CHROME, REPO, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

OUT = REPO / "evidence" / "w2a"
SHOTS = OUT / "screenshots"
D1 = (date.today() + timedelta(days=21)).isoformat()
SCENES = [{"id": "sc_ui0w2a01", "title": "Clay", "voiceover": "Wet clay.", "on_screen_text": "", "visual": "Hands.", "duration_s": 6,
           "origin": "founder", "locked": True},
          {"id": "sc_ui0w2a02", "title": "Wheel", "voiceover": "By hand.", "on_screen_text": "", "visual": "Wheel.", "duration_s": 6,
           "origin": "founder"}]
INC = {"brand": False, "brief": False, "direction": False, "annotations": False}


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class W2aClickThrough(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-w2a-ui-"))
        cls.server = Server(cls.tmp / "data")
        c = cls.c = Client(cls.server)
        c.login()
        A = cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        B = c.call("POST", "/api/brands", NORTHBOUND)[1]["id"]
        c.call("POST", f"/api/brands/{B}/projects", {"name": "Northbound winter (fictional)"})
        p = cls.p = c.call("POST", f"/api/brands/{A}/projects", {"name": "Clay reel (fictional)"})[1]["id"]
        c.call("POST", f"/api/brands/{A}/projects/{p}/briefs", {**HALDEN_BRIEF, "base_version": 0})
        pl = c.call("POST", f"/api/brands/{A}/projects/{p}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = SCENES
        pl = c.call("PUT", f"/api/brands/{A}/projects/{p}/planning/plans/{pl['id']}",
                    {"revision": pl["revision"], "deliverables": [{"key": "script"}, {"key": "schedule"}], "content": ct})[1]
        cls.plan_id = pl["id"]
        # an AI schedule proposal whose date is in neither the request nor the brief → accepted as a SUGGESTED date
        base = f"/api/brands/{A}/projects/{p}/proposals"
        rq = c.call("POST", f"{base}/requests", {"task": "schedule", "request": "Add a shoot day task (fictional).", "plan_id": pl["id"],
                                                 "plan_revision": pl["revision"], "include": INC, "references": []})[1]
        pp = c.call("POST", f"{base}/requests/{rq['id']}/import", {"text": json.dumps({"request_id": rq["id"], "ops": [
            {"id": "op1", "op": "add", "section": "tasks", "item": {"title": "Shoot day (fictional)", "date": D1, "depends_on": [],
                                                                     "footage": [], "done": False}}]}),
            "declared_runtime": "Test fixture (not AI)"})[1]
        assert c.call("POST", f"{base}/{pp['id']}/accept", {"plan_revision": pl["revision"], "selected": [{"op": "op1"}]})[0] == 200
        # the script is delegated to a role; one production task under it
        cls.dlg = c.call("POST", f"/api/brands/{A}/delegations", {"responsibility": "script", "project_id": p, "mode": "delegated",
                                                                  "assignee_kind": "role", "assignee": "copywriting", "operations": ["update"],
                                                                  "task": "Tighten the voiceover (fictional)", "deliverables": ["Script v2"]})[1]
        cls.t1 = c.call("POST", f"/api/brands/{A}/projects/{p}/office/tasks", {"responsibility": "script", "title": "Voiceover pass (fictional)",
                                                                               "inputs": [{"kind": "brief"}], "deliverables": ["Script v2"]})[1]
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        SHOTS.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def js(self, expr):
        return self.br.eval(expr)

    def office(self):
        self.br.wait_route(self.js(f"location.hash = '#/office?brand={self.A}&project={self.p}&r=' + Math.random()"))  # F4-C final: not the page before it
        self.br.wait("document.querySelector('[data-testid=sop] table') && document.querySelector('[data-testid=office-tasks]')")

    def test_a_office_workflow(self):
        br = self.br
        self.office()
        self.assertEqual(self.js("document.querySelector('#nav a[data-cap=office]').getAttribute('aria-current')"), "page")
        st = self.js("""(() => { const s = k => [...document.querySelectorAll(`tr[data-sop=${k}] [data-state]`)].map(e => e.dataset.state);
          return {brief: s('brief'), script: s('script'), schedule: s('schedule'), plan: s('plan'),
                  tasks: document.querySelectorAll('li[data-task]').length,
                  pending: [...document.querySelectorAll('[data-pending]')].map(e => e.dataset.pending),
                  notice: document.querySelector('[data-testid=office-notice]').innerText}; })()""")
        api = self.c.call("GET", f"/api/brands/{self.A}/projects/{self.p}/office")[1]
        self.assertEqual(st["tasks"], len(api["tasks"]))  # persisted records, not hard-coded cards
        self.assertEqual((st["brief"], st["script"], st["schedule"], st["plan"]),
                         (["available"], ["available", "locked", "delegated"], ["available", "proposed"], ["available", "proposed"]))
        self.assertEqual(st["pending"], [x["kind"] for x in api["state"]["pending"]])
        self.assertIn("suggested_date", st["pending"])
        self.assertIn("Nothing here runs on its own", st["notice"])
        self.assertNotIn("Northbound", self.js("document.querySelector('main').innerText"))
        br.pump(0.3)
        br.screenshot(SHOTS / "w2a_01_office_overview.png", full=True)

        # record a responsibility through the form
        br.click("[data-testid=dlg-form] summary")
        self.js("""{ const set = (s, v) => { const e = document.querySelector(s); e.value = v; e.dispatchEvent(new Event('change')); };
          set('#dlg-resp', 'shot_list'); set('#dlg-mode', 'delegated'); set('#dlg-kind', 'role'); set('#dlg-role', 'cinematography'); }""")
        br.click("#dlg-ops input[data-op=update]")
        br.type_into("#dlg-task", "Propose framing changes (fictional)")
        br.click("#dlg-save")
        br.wait("[...document.querySelectorAll('li.dlg')].some(e => e.innerText.includes('Cinematography guidance'))")
        dl = [x for x in self.c.call("GET", f"/api/brands/{self.A}/delegations")[1]["delegations"] if x["responsibility"] == "shot_list"]
        self.assertEqual((len(dl), dl[0]["operations"], dl[0]["assignee"]), (1, ["update"], "cinematography"))
        br.pump(0.3)
        br.screenshot(SHOTS / "w2a_02_responsibility_recorded.png", full=True)

        # add a production task that needs information and depends on the first task
        self.office()
        br.click("[data-testid=ot-form] summary")
        self.js("{ const e = document.querySelector('#ot-resp'); e.value = 'editing'; }")
        br.type_into("#ot-title", "Rough cut (fictional)")
        br.type_into("#ot-info", "Music licence")
        br.click(f"input[data-dep='{self.t1['id']}']")
        br.click("#ot-add")
        br.wait("[...document.querySelectorAll('li[data-task]')].some(e => e.innerText.includes('Rough cut'))")
        rough = self.js("[...document.querySelectorAll('li[data-task]')].find(e => e.innerText.includes('Rough cut')).dataset.task")
        self.assertTrue(self.js(f"!!document.querySelector('li[data-task=\"{rough}\"] [data-blocked]')"))
        self.assertTrue(self.js(f"document.querySelector('li[data-task=\"{rough}\"] button[data-act=start]').disabled"))

        # work the first task: start → handoff with a real record → founder review
        t1 = self.t1["id"]
        br.click(f"li[data-task='{t1}'] button[data-act=start]")
        br.wait(f"document.querySelector('li[data-task=\"{t1}\"]').dataset.status === 'in_progress'")
        self.assertIsNone(self.js(f"document.querySelector('li[data-task=\"{t1}\"] button[data-act=complete]')"))  # role-held
        br.click(f"li[data-task='{t1}'] [data-testid=ot-handoff] summary")
        br.click(f"li[data-task='{t1}'] input[data-ref='plan:{self.plan_id}']")
        br.type_into(f"input[data-note='{t1}']", "Voiceover tightened in the plan (fictional)")
        br.click(f"li[data-task='{t1}'] button[data-act=handoff]")
        br.wait(f"document.querySelector('li[data-task=\"{t1}\"]').dataset.status === 'handed_off'")
        self.assertIn("task_review", self.js("[...document.querySelectorAll('[data-pending]')].map(e => e.dataset.pending)"))
        br.pump(0.3)
        br.screenshot(SHOTS / "w2a_03_handoff_waiting_review.png", full=True)
        br.click(f"li[data-task='{t1}'] button[data-act=approve]")
        br.wait(f"document.querySelector('li[data-task=\"{t1}\"]').dataset.status === 'approved'")
        # the dependency is met; the missing information still blocks until provided
        self.assertTrue(self.js(f"document.querySelector('li[data-task=\"{rough}\"] button[data-act=start]').disabled"))
        br.type_into(f"li[data-task='{rough}'] input[data-info='Music licence']", "Licensed track (fictional)")
        br.click(f"li[data-task='{rough}'] button[data-provide='Music licence']")
        br.wait(f"document.querySelector('li[data-task=\"{rough}\"] button[data-act=start]') && "
                f"!document.querySelector('li[data-task=\"{rough}\"] button[data-act=start]').disabled")
        br.click(f"li[data-task='{t1}'] details:last-of-type summary")
        br.wait(f"document.querySelectorAll('[data-events=\"{t1}\"] li').length === 4")
        self.assertIn("by you", self.js(f"document.querySelector('[data-events=\"{t1}\"]').innerText"))
        br.pump(0.3)
        br.screenshot(SHOTS / "w2a_04_task_approved_history.png", full=True)
        # reload: the same records come back
        self.js("window.__beforeReload = 1; location.reload()")
        br.wait("!window.__beforeReload && document.querySelector('[data-testid=sop] table') && document.querySelector('li[data-task]')")
        self.assertEqual(self.js(f"document.querySelector('li[data-task=\"{t1}\"]').dataset.status"), "approved")
        self.assertEqual(self.js(f"document.querySelector('li[data-task=\"{rough}\"]').dataset.status"), "open")

    def test_b_suggested_date_decision(self):
        br = self.br
        self.js(f"location.hash = '#/plan?brand={self.A}&project={self.p}&plan={self.plan_id}'")
        br.wait("document.querySelector('button[data-tab=schedule]')")
        br.click("button[data-tab=schedule]")
        br.wait("document.querySelector('[data-testid=suggested-date]')")
        self.assertIn(f"Suggested date {D1} · not approved", self.js("document.querySelector('[data-testid=suggested-date]').innerText"))
        self.assertEqual(self.js("document.querySelector('.tk-date').value"), "")  # not scheduled
        br.pump(0.3)
        br.screenshot(SHOTS / "w2a_05_plan_suggested_date.png")
        br.click("[data-approve-date]")
        br.wait("!document.querySelector('[data-testid=suggested-date]') && document.querySelector('.tk-date').value === '%s' && "
                "!document.querySelector('#plan-save').disabled" % D1)
        br.click("#plan-save")
        br.wait("document.querySelector('#plan-save') && document.querySelector('#plan-save').disabled && "
                "document.querySelector('[data-testid=plan-unsaved]').textContent === ''")
        br.pump(0.5)
        err = self.js("(document.querySelector('.error') || {}).innerText || null")
        self.assertIsNone(err)
        task = self.c.call("GET", f"/api/brands/{self.A}/projects/{self.p}/planning/plans/{self.plan_id}")[1]["content"]["schedule"]["tasks"][0]
        self.assertEqual((task["date"], "suggested_date" in task), (D1, False))

    def test_c_partner_panel_and_bridge_delegation(self):
        br = self.br
        self.js(f"location.hash = '#/partner?brand={self.A}&project={self.p}'")
        br.wait("document.querySelector('[data-testid=partner-sop]') && document.querySelector('#bridge-task')")
        self.assertIn("Open the production office", self.js("document.querySelector('[data-testid=partner-sop]').innerText"))
        opts = self.js("[...document.querySelectorAll('#bridge-delegation option')].map(o => o.value)")
        self.assertIn(self.dlg["id"], opts)
        self.js(f"{{ const t = document.querySelector('#bridge-task'); t.value = 'script'; const d = document.querySelector('#bridge-delegation'); d.value = '{self.dlg['id']}'; }}")
        br.type_into("#bridge-request", "Tighten the voiceover across the script (fictional).")
        br.click("#bridge-prepare")
        br.wait("(document.querySelector('#bridge-package') && document.querySelector('#bridge-package').value.includes('DELEGATION recorded by the founder')) || "
                "document.querySelector('[data-testid=bridge-work] .error')")
        self.assertIsNone(self.js("document.querySelector('[data-testid=bridge-work] .error')"))
        br.pump(0.3)
        br.screenshot(SHOTS / "w2a_06_partner_state_and_delegated_request.png", full=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
