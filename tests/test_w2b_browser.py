"""W2-B click-through in headless Google Chrome (tests/cdp.py): the end-to-end fictional production project (B18), delegation
revision and the narrow-scope editor (B1, B2), effective precedence on the page (B3) and the refreshed-handoff path (B11).

Workspaces are FICTIONAL. No runtime is authorised (nothing is sent anywhere). The one imported reply is a pasted TEST FIXTURE,
labelled as such, not AI. Seeding through the API covers only records W2-B does not build (workspaces, brief, plan text,
direction); every W2-B action is a real click in the page. Screenshots go to evidence/w2b/screenshots/.
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
from fictional import HALDEN, HALDEN_BRIEF, NORTHBOUND  # noqa: E402
from harness import CHROME, REPO, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from test_w2b import fill_plan  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

SHOTS = REPO / "evidence" / "w2b" / "screenshots"
FIX = "Test fixture (not AI)"


def lock_first_scene(ct):
    ct["script"]["scenes"][0]["locked"] = True


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class W2bClickThrough(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-w2b-ui-"))
        cls.server = Server(cls.tmp / "data")
        c = cls.c = Client(cls.server)
        c.login()
        A = cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        B = c.call("POST", "/api/brands", NORTHBOUND)[1]["id"]
        c.call("POST", f"/api/brands/{B}/projects", {"name": "Northbound winter (fictional)"})
        p = cls.p = c.call("POST", f"/api/brands/{A}/projects", {"name": "Spring glaze film (fictional)"})[1]["id"]
        c.call("POST", f"/api/brands/{A}/projects/{p}/briefs", {**HALDEN_BRIEF, "base_version": 0})
        cb = f"/api/brands/{A}/projects/{p}/consultation/directions"
        d1 = c.call("POST", cb, {"from": "brand_records"})[1]
        approve_via_preview(c.call, f"{cb}/{d1['id']}/approve", {"revision": d1["revision"]})
        cls.plan = fill_plan(c, A, p, scenes=3, extra=lock_first_scene)
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        SHOTS.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # helpers
    def js(self, expr):
        return self.br.eval(expr)

    def office(self):
        self.br.wait_route(self.js(f"location.hash = '#/office?brand={self.A}&project={self.p}&r=' + Math.random()"))  # F4-C.3: not the page before it
        self.br.wait("document.querySelector('[data-testid=office-holders] table') && document.querySelector('[data-testid=office-tasks]')")

    def shot(self, name, full=True):
        self.br.pump(0.3)
        self.br.screenshot(SHOTS / name, full=full)

    def setv(self, sel, val):
        self.js(f"{{ const e = document.querySelector({json.dumps(sel)}); e.value = {json.dumps(val)}; e.dispatchEvent(new Event('change')); }}")

    def api(self, method, path, body=None):
        return self.c.call(method, f"/api/brands/{self.A}{path}", body)

    def dlgs(self):
        return {x["responsibility"]: x for x in self.api("GET", "/delegations")[1]["delegations"] if x["status"] == "active" and x["project_id"]}

    def task_id(self, title):
        return self.js(f"[...document.querySelectorAll('li[data-task]')].find(e => e.querySelector('.item-head strong').textContent === {json.dumps(title)}).dataset.task")

    def card(self, tid, sel=""):
        return f"li[data-task='{tid}'] {sel}".strip()

    def status(self, tid):
        return self.js(f"document.querySelector(\"{self.card(tid)}\").dataset.status")

    def record(self, resp, role=None, person=None, ops=(), level="project", mode="delegated", approval=None, task="", scope=()):
        br = self.br
        self.office()
        br.click("[data-testid=dlg-form] summary")
        self.setv("#dlg-resp", resp)
        self.setv("#dlg-level", level)
        self.setv("#dlg-mode", mode)
        if mode != "retained":
            self.setv("#dlg-kind", "role" if role else "collaborator")
            if role:
                self.setv("#dlg-role", role)
            else:
                br.type_into("#dlg-person", person)
            if approval:
                self.setv("#dlg-approval", approval)
        for o in ops:
            br.click(f"#dlg-ops input[data-op={o}]")
        for s in scope:
            br.click(f"#dlg-scope input[data-scope-item-field='{s}']")
        if task:
            br.type_into("#dlg-task", task)
        br.click("#dlg-save")

    def test_a_end_to_end_production(self):
        br, A, p = self.br, self.A, self.p
        self.office()
        self.assertEqual(self.js("[...document.querySelectorAll('tr[data-holder]')].every(r => r.dataset.level === 'default')"), True)
        self.assertNotIn("Northbound", self.js("document.querySelector('main').innerText"))
        self.shot("w2b_01_office_nobody_delegated.png")

        # ---- B2: narrow-scope editor. Scene 1 is locked: its boxes are disabled. Pick scene 2 · voiceover.
        br.click("[data-testid=dlg-form] summary")
        self.setv("#dlg-resp", "script")
        self.assertTrue(self.js("document.querySelector(\"#dlg-scope input[data-scope-item='sc_w2b00001']\").disabled"))
        self.assertIn("locked by you", self.js("document.querySelector(\"[data-scope-row='sc_w2b00001']\").innerText"))
        self.shot("w2b_02_scope_editor_locked_item.png")
        self.record("script", role="copywriting", ops=("update",), task="Make every voiceover one calm sentence (fictional).",
                    scope=("sc_w2b00002:voiceover",))
        br.wait("[...document.querySelectorAll('li.dlg')].some(e => e.innerText.includes('Copywriting'))")
        d = self.dlgs()["script"]
        self.assertEqual((d["scope"], d["operations"]), ({"targets": [{"section": "scenes", "id": "sc_w2b00002", "fields": ["voiceover"]}]}, ["update"]))
        # ---- more responsibilities: shot list to a role (add + update), editing to a named person (deliverable review)
        self.record("shot_list", role="cinematography", ops=("add", "update"), task="Propose the shot list (fictional).")
        br.wait("[...document.querySelectorAll('li.dlg')].some(e => e.innerText.includes('Cinematography'))")
        self.record("editing", person="Rui (fictional)", approval="deliverable", task="Assemble the 30 s film (fictional).")
        br.wait("[...document.querySelectorAll('li.dlg')].some(e => e.innerText.includes('Rui (fictional)'))")

        # ---- B1: revise the shot list holder: role → another role (no add), then → a named collaborator
        self.office()
        sid = self.dlgs()["shot_list"]["id"]
        br.click(f"li[data-delegation='{sid}'] [data-testid=dlg-revise] summary")
        self.setv(f"#rv-{sid}-role", "production_planning")
        br.click(f"#rv-{sid}-ops input[data-op=add]")  # untick add
        br.click(f"#rv-{sid}-save")
        br.wait(f"document.querySelector(\"li[data-delegation='{sid}']\").dataset.version === '2'")
        x = self.dlgs()["shot_list"]
        self.assertEqual((x["assignee"], x["operations"], x["version"]), ("production_planning", ["update"], 2))
        br.click(f"li[data-delegation='{sid}'] [data-testid=dlg-revise] summary")
        self.setv(f"#rv-{sid}-mode", "shared")
        self.setv(f"#rv-{sid}-kind", "collaborator")
        br.type_into(f"#rv-{sid}-person", "Mia (fictional)")
        self.setv(f"#rv-{sid}-approval", "deliverable")
        br.click(f"#rv-{sid}-save")
        br.wait(f"document.querySelector(\"li[data-delegation='{sid}']\").dataset.version === '3'")
        x = self.dlgs()["shot_list"]
        self.assertEqual((x["mode"], x["assignee_kind"], x["assignee"], x["approval"]), ("shared", "collaborator", "Mia (fictional)", "deliverable"))
        br.click(f"li[data-delegation='{sid}'] details:last-of-type summary")
        br.wait(f"document.querySelectorAll(\"[data-history='{sid}'] li\").length === 3")
        hist = self.js(f"[...document.querySelectorAll(\"[data-history='{sid}'] li\")].map(e => e.innerText)")
        self.assertIn("changed: holder, operations", hist[1])
        self.assertIn("changed: mode, holder type, holder", hist[2])
        self.shot("w2b_03_delegation_revised_history.png")
        # a revision from a stale page: the record changed elsewhere (version 1 → 2); the page shows the 409 and changes nothing
        did = self.dlgs()["script"]["id"]
        br.click(f"li[data-delegation='{did}'] [data-testid=dlg-revise] summary")
        cur = self.api("GET", f"/delegations/{did}")[1]
        st, _ = self.api("PUT", f"/delegations/{did}", {"version": 1, "mode": "delegated", "assignee_kind": "role", "assignee": "copywriting",
                                                       "operations": ["update"], "scope": cur["scope"], "task": cur["task"] + " Keep it warm."})
        self.assertEqual(st, 200)
        self.setv(f"#rv-{did}-role", "research")
        br.click(f"#rv-{did}-save")
        br.wait("document.querySelector('[data-testid=office-delegations] .error')")
        self.assertIn("changed", self.js("document.querySelector('[data-testid=office-delegations] .error').innerText"))
        self.assertEqual(self.api("GET", f"/delegations/{did}")[1]["assignee"], "copywriting")
        self.assertEqual(self.api("GET", f"/delegations/{did}")[1]["version"], 2)

        # ---- B3: colour for the whole workspace, overridden here by a retained project record
        self.record("colour", role="colour", level="workspace", task="Grade every film (fictional).")
        br.wait("document.querySelector(\"tr[data-holder='colour']\").dataset.level === 'workspace'")
        self.record("colour", mode="retained")
        br.wait("document.querySelector(\"tr[data-holder='colour']\").dataset.level === 'project'")
        self.assertIn("Overrides the workspace record", self.js("document.querySelector(\"tr[data-holder='colour']\").innerText"))
        co = {r["key"]: r for r in self.c.call("GET", f"/api/brands/{A}/projects/{p}/office/coordination")[1]["responsibilities"]}
        page = self.js("Object.fromEntries([...document.querySelectorAll('tr[data-holder]')].map(r => [r.dataset.holder, r.dataset.level]))")
        self.assertEqual(page, {k: r["holder"].get("level", "default") for k, r in co.items()})
        self.shot("w2b_04_who_holds_what.png")

        # ---- production tasks through the form: voiceover (script) → shot list (after voiceover) → assembly (after shot list)
        def add_task(resp, title, std=(), info="", after=(), deliv=""):
            self.office()
            br.click("[data-testid=ot-form] summary")
            self.setv("#ot-resp", resp)
            br.type_into("#ot-title", title)
            for k in std:
                br.click(f"[data-testid=ot-form] input[data-input={k}]")
            if info:
                br.type_into("#ot-info", info)
            for t in after:
                br.click(f"input[data-dep='{t}']")
            if deliv:
                br.type_into("#ot-deliv", deliv)
            br.click("#ot-add")
            br.wait(f"[...document.querySelectorAll('li[data-task]')].some(e => e.innerText.includes({json.dumps(title)}))")
            return self.task_id(title)
        vo = add_task("script", "Voiceover pass (fictional)", std=("plan",), info="Narrator", deliv="Script v2")
        sl = add_task("shot_list", "Shot list v1 (fictional)", after=(vo,), deliv="Shot list")
        asm = add_task("editing", "Assembly (fictional)", after=(sl,), deliv="30 s cut")
        self.office()
        groups = self.js("Object.fromEntries([...document.querySelectorAll('[data-work]')].map(w => [w.dataset.work, [...w.querySelectorAll('[data-group]')].map(g => g.dataset.group)]))")
        self.assertEqual(groups, {"script": ["blocked"], "shot_list": ["blocked"], "editing": ["blocked"]})
        br.type_into(self.card(vo, "input[data-info='Narrator']"), "The founder (fictional)")
        br.click(self.card(vo, "button[data-provide='Narrator']"))
        br.wait(f"!document.querySelector(\"{self.card(vo, 'button[data-act=start]')}\").disabled")
        br.click(self.card(vo, "button[data-act=start]"))
        br.wait(f"document.querySelector(\"{self.card(vo)}\").dataset.status === 'in_progress'")

        # ---- the work package for the voiceover task
        br.click(self.card(vo, "[data-testid=ot-package] summary"))
        br.wait(f"document.querySelector(\"{self.card(vo, '[data-testid=package-capability]')}\")")
        txt = self.js(f"document.querySelector(\"{self.card(vo, '[data-testid=ot-package]')}\").innerText")
        for want in ("No AI was involved", "Make every voiceover one calm sentence", "Narrator: The founder (fictional)", "approved direction 1",
                     "scenes · update · only scenes sc_w2b00002 (voiceover)", "Script v2"):
            self.assertIn(want, txt)
        self.shot("w2b_05_work_package.png")

        # ---- a bridge request prepared from the task; a pasted FIXTURE reply (not AI) is imported and accepted per change
        br.type_into(self.card(vo, f"textarea[data-task-request='{vo}']"), "Rewrite the voiceover of the scenes I scoped as one calm sentence (fictional).")
        br.click(self.card(vo, f"button[data-bridge-prepare='{vo}']"))
        br.wait(f"(document.querySelector(\"{self.card(vo, '#bridge-package')}\") && document.querySelector(\"{self.card(vo, '#bridge-package')}\").value.includes('ASSIGNMENT')) "
                f"|| document.querySelector(\"{self.card(vo, '[data-testid=ot-bridge] .error')}\")")
        self.assertIsNone(self.js(f"document.querySelector(\"{self.card(vo, '[data-testid=ot-bridge] .error')}\")"))
        rid = self.js(f"document.querySelector(\"{self.card(vo, '[data-testid=bridge-package-view]')}\").dataset.request")
        reply = {"request_id": rid, "summary": "TEST FIXTURE (not AI): one voiceover line.",
                 "ops": [{"id": "op1", "op": "update", "section": "scenes", "target": "sc_w2b00002",
                          "changes": {"voiceover": "Each glaze is named for a stretch of our coast (fictional)."}}]}
        br.type_into(self.card(vo, "#bridge-reply"), json.dumps(reply))
        br.type_into(self.card(vo, "#bridge-declared"), FIX)
        br.click(self.card(vo, "#bridge-import"))
        br.wait(f"document.querySelector(\"{self.card(vo, '[data-testid=proposal]')}\")")
        self.assertIn("Delegation", self.js(f"document.querySelector(\"{self.card(vo, '[data-testid=proposal]')}\").innerText"))
        self.assertTrue(self.js(f"document.querySelector(\"{self.card(vo, 'input[data-accept=op1]')}\").checked"))  # each change chosen by you
        br.click(self.card(vo, "#proposal-accept"))
        br.wait(f"document.querySelector(\"{self.card(vo, '[data-testid=proposal-accepted]')}\")")
        self.shot("w2b_06_bridge_fixture_accepted.png")
        plan = self.c.call("GET", f"/api/brands/{A}/projects/{p}/planning/plans/{self.plan['id']}")[1]
        self.assertEqual(plan["content"]["script"]["scenes"][1]["voiceover"], "Each glaze is named for a stretch of our coast (fictional).")

        # ---- handoff → founder requests changes → restart → handoff again
        def handoff(note=""):
            self.office()
            if not self.js(f"document.querySelector(\"{self.card(vo, '[data-testid=ot-handoff]')}\").open"):
                br.click(self.card(vo, "[data-testid=ot-handoff] summary"))
            br.click(self.card(vo, f"input[data-ref='plan:{self.plan['id']}']"))
            if note:
                br.type_into(f"input[data-note='{vo}']", note)
            br.click(self.card(vo, "button[data-act=handoff]"))
            br.wait(f"document.querySelector(\"{self.card(vo)}\") && document.querySelector(\"{self.card(vo)}\").dataset.status === 'handed_off'")
        handoff("Voiceover done (fictional)")
        br.type_into(f"input[data-note='{vo}']", "Scene 3 still needs the calm line (fictional).")
        br.click(self.card(vo, "button[data-act=request_changes]"))
        br.wait(f"document.querySelector(\"{self.card(vo)}\").dataset.status === 'changes_requested'")
        self.assertEqual(self.c.call("GET", f"/api/brands/{A}/projects/{p}/office/tasks/{vo}/package")[1]["founder_instructions"]["change_requests"],
                         ["Scene 3 still needs the calm line (fictional)."])
        br.click(self.card(vo, "button[data-act=start]"))
        br.wait(f"document.querySelector(\"{self.card(vo)}\").dataset.status === 'in_progress'")
        handoff()

        # ---- B11: a deliverable and an input change after the handoff → shown, approval refused → refreshed handoff → approve
        pl = self.c.call("GET", f"/api/brands/{A}/projects/{p}/planning/plans/{self.plan['id']}")[1]
        pl["content"]["script"]["scenes"][2]["voiceover"] = "Made by hand, one at a time (fictional)."
        self.assertEqual(self.c.call("PUT", f"/api/brands/{A}/projects/{p}/planning/plans/{pl['id']}",
                                     {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": pl["content"]})[0], 200)
        self.office()
        br.type_into(self.card(vo, "input[data-info='Narrator']"), "A potter from the studio (fictional)")
        br.click(self.card(vo, "button[data-provide='Narrator']"))
        br.wait(f"document.querySelector(\"{self.card(vo, '[data-testid=ot-since-handoff]')}\") && "
                f"document.querySelectorAll(\"{self.card(vo, '[data-changed]')}\").length === 3")
        changed = self.js(f"[...document.querySelectorAll(\"{self.card(vo, '[data-changed]')}\")].map(e => e.dataset.changed)")
        self.assertEqual(sorted(changed), ["deliverable", "material", "material"])
        self.assertTrue(self.js(f"document.querySelector(\"{self.card(vo, 'button[data-act=approve]')}\").disabled"))
        cur = self.c.call("GET", f"/api/brands/{A}/projects/{p}/office/tasks/{vo}")[1]
        st, e = self.c.call("POST", f"/api/brands/{A}/projects/{p}/office/tasks/{vo}/action", {"action": "approve", "version": cur["version"]})
        self.assertEqual(st, 409)  # the server refuses too, not only the page
        self.assertIn("Narrator", e["error"])
        groups = self.js("[...document.querySelectorAll(\"[data-work='script'] [data-group]\")].map(g => g.textContent).join(' ')")
        self.assertIn("changed since handoff", groups)
        self.shot("w2b_07_changed_since_handoff.png")
        br.click(self.card(vo, f"input[data-ref='plan:{self.plan['id']}']"))
        br.click(self.card(vo, "button[data-act=handoff]"))  # refreshed handoff of the current revision and inputs
        br.wait(f"document.querySelector(\"{self.card(vo)}\") && !document.querySelector(\"{self.card(vo, '[data-testid=ot-since-handoff]')}\")")
        self.assertFalse(self.js(f"document.querySelector(\"{self.card(vo, 'button[data-act=approve]')}\").disabled"))
        br.click(self.card(vo, "button[data-act=approve]"))
        br.wait(f"document.querySelector(\"{self.card(vo)}\").dataset.status === 'approved'")
        ev = [e["action"] for e in self.c.call("GET", f"/api/brands/{A}/projects/{p}/office/tasks/{vo}")[1]["events"]]
        self.assertEqual(ev.count("handed_off"), 3)
        self.assertEqual(ev[-1], "approved")

        # ---- downstream: the shot list is now available and names the exact upstream record and revision
        self.office()
        self.assertEqual(self.js("[...document.querySelectorAll(\"[data-work='shot_list'] [data-group]\")].map(g => g.dataset.group)"), ["available"])
        up = self.js(f"document.querySelector(\"{self.card(sl, '[data-testid=ot-upstream]')}\").innerText")
        self.assertIn("Voiceover pass (fictional)", up)
        self.assertRegex(up, r"Plan 1 \(draft, revision \d+\)")
        self.assertEqual(self.js("[...document.querySelectorAll(\"[data-work='editing'] [data-group]\")].map(g => g.dataset.group)"), ["blocked"])
        self.shot("w2b_08_downstream_available.png")
        # the editing package (a collaborator's work: no plan items) is a download, labelled
        br.click(self.card(asm, "[data-testid=ot-package] summary"))
        br.wait(f"document.querySelector(\"{self.card(asm, '[data-testid=package-download]')}\")")
        self.assertIsNone(self.js(f"document.querySelector(\"{self.card(asm, '[data-testid=ot-bridge]')}\")"))
        # reload: the same records come back
        self.js("window.__beforeReload = 1; location.reload()")
        br.wait("!window.__beforeReload && document.querySelector('[data-testid=office-holders] table') && document.querySelector('li[data-task]')")
        self.assertEqual((self.status(vo), self.status(sl), self.status(asm)), ("approved", "open", "open"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
