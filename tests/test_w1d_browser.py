"""W1d click-through test in headless Google Chrome (tests/cdp.py): D2, D3, D5–D10, D12–D16.

Real mouse clicks, real pointer drags and keyboard text input on the running app. Select, date and
range controls are set by script with a dispatched change/input event (as in W1b C2 and W1c); this is
stated in the results. Setup steps that are not part of the planning workflow (seeding the fictional
brand, references and approved direction; the later brand edit and brief version that make the plan
outdated) use the API and are labelled as setup.
Brands are FICTIONAL; media is SYNTHETIC.
With CW_CAPTURE=1 the run also writes screenshots and resource measurements to evidence/w1d/.
"""
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fictional import HALDEN_BRIEF  # noqa: E402
from harness import CHROME, REPO  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from test_w1d import PlanSeed, png_bytes, py_totals  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

CAPTURE = os.environ.get("CW_CAPTURE") == "1"
OUT = REPO / "evidence" / "w1d"


def rss_mb(pid):
    return int(subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout) / 1024


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class PlanningClickThrough(unittest.TestCase, PlanSeed):
    @classmethod
    def setUpClass(cls):
        cls.seed_plans()
        cls.img_dir = Path(tempfile.mkdtemp(prefix="cw-w1d-ui-img-"))
        cls.board = cls.img_dir / "founder_sketch_synthetic.png"
        cls.board.write_bytes(png_bytes(320, 180, (79, 107, 106)))
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a')")
        cls.shots_taken = []
        if CAPTURE:
            (OUT / "screenshots").mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)
        shutil.rmtree(cls.img_dir, ignore_errors=True)

    # ---- helpers ----
    def go(self, hash_):
        self.br.eval(f"location.hash = {json.dumps(hash_)}")
        self.br.wait_route(hash_)  # W3-B closeout: the current route has drawn the page

    def reload(self, ready):
        self.br.eval("window.__cwOld = true; location.reload()")
        self.br.wait(f"!window.__cwOld && ({ready})")

    def js(self, expr):
        return self.br.eval(expr)

    def set_control(self, sel, value, event="change"):
        self.js(f"(() => {{ const el = document.querySelector({json.dumps(sel)}); el.value = {json.dumps(value)};"
                f" el.dispatchEvent(new Event({json.dumps(event)}, {{bubbles: true}})); }})()")

    def tab(self, k):
        self.br.click(f"[data-tab={k}]")
        self.br.wait(f"document.querySelector('[data-tab={k}]').classList.contains('on')")

    def capture(self, name, sel=None):
        if not CAPTURE:
            return
        if sel:
            self.js(f"document.querySelector({json.dumps(sel)}).scrollIntoView({{block: 'start'}}); window.scrollBy(0, -80)")
            self.br.pump(0.3)
        path = OUT / "screenshots" / f"w1d_{len(self.shots_taken) + 1:02d}_{name}.png"
        self.br.screenshot(path)
        self.shots_taken.append(path.name)

    def drag(self, from_sel, to_sel):
        """A real pointer drag (mouse pressed on the handle, moved in steps, released over the target)."""
        self.br.box(from_sel)
        x0, y0, x1, y1 = self.js(f"""(() => {{ const a = document.querySelector({json.dumps(from_sel)}).getBoundingClientRect();
            const b = document.querySelector({json.dumps(to_sel)}).getBoundingClientRect();
            return [a.left + a.width / 2, a.top + a.height / 2, b.left + b.width / 2, b.top + b.height / 2]; }})()""")
        send = self.br.send
        send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x0, "y": y0})
        send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x0, "y": y0, "button": "left", "buttons": 1, "clickCount": 1})
        for i in range(1, 11):
            send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x0 + (x1 - x0) * i / 10, "y": y0 + (y1 - y0) * i / 10,
                                              "button": "left", "buttons": 1})
            self.br.pump(0.02)
        send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x1, "y": y1, "button": "left", "buttons": 0, "clickCount": 1})
        self.br.pump(0.2)

    def key(self, key, code, vk):
        self.br.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk, "text": "\r"})
        self.br.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk})

    def order(self, list_name):
        return self.js(f"[...document.querySelectorAll('[data-list={list_name}] > [data-item]')].map(e => e.dataset.item)")

    def api_plan(self, pid):
        return self.c.call("GET", f"{self.pbase()}/plans/{pid}")[1]

    def save(self):
        self.br.click("#plan-save")
        self.br.wait("document.querySelector('[data-testid=plan-saved]')")

    # ---- the whole workflow (D13) ----
    def test_a_planning_workflow(self):
        b, p = self.A, self.pA
        t_start = time.time()
        # creative partner -> plan workspace
        self.go(f"#/partner?brand={b}&project={p}")
        self.br.wait("document.querySelector('[data-testid=partner-plan]')")
        self.assertIn("No production plan yet", self.js("document.querySelector('[data-testid=partner-plan]').innerText"))
        self.br.click("[data-testid=open-plan]")
        self.br.wait("document.querySelector('#plan-start')")
        self.capture("start")
        self.br.click("#plan-start")
        self.br.wait("document.querySelector('[data-testid=plan-state]')")
        pid = self.js("document.querySelector('#plan-version').value")
        # D2: choose deliverables
        for k in ("treatment", "script", "storyboard", "shot_list", "schedule", "final_export"):
            self.br.click(f"[data-deliverable={k}]")
        self.set_control("[data-dv-aspect=final_export]", "9:16")
        self.br.type_into("[data-dv-length=final_export]", "30")
        self.br.type_into("[data-dv-notes=final_export]", "Reel for the launch week (fictional)")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-planned]')].map(e => e.textContent)"),
                         ["Planned output · not produced (production is not built)"] * 4)  # W4-B closeout: + final_landscape, final_vertical in the catalogue
        self.capture("deliverables", "[data-testid=deliverables]")
        self.save()
        self.reload("document.querySelector('[data-deliverable]')")
        checked = self.js("[...document.querySelectorAll('[data-deliverable]')].filter(e => e.checked).map(e => e.dataset.deliverable)")
        self.assertEqual(checked, ["treatment", "script", "storyboard", "shot_list", "schedule", "final_export"])
        api = self.api_plan(pid)
        self.assertEqual([d["key"] for d in api["deliverables"]], checked)
        self.assertEqual(api["deliverables"][-1], {"key": "final_export", "notes": "Reel for the launch week (fictional)", "aspect": "9:16", "target_length_s": 30})
        self.assertEqual(next(d for d in api["deliverable_status"] if d["key"] == "final_export")["status"], "planned")

        # treatment: labelled copies, founder edits, copy from another source
        self.tab("treatment")
        self.assertEqual(self.js("document.querySelector('[data-field=objective] [data-src]').textContent"), "Copied from brief version 1 · objective")
        self.br.type_into("#tf-visual_direction", "Hands, clay and daylight. Real kitchens. (fictional)")
        self.assertEqual(self.js("document.querySelector('[data-field=visual_direction] [data-prov]').dataset.prov"), "founder")
        self.br.click('[data-copy="audience:brand.audience"]')
        self.assertEqual(self.js("document.querySelector('[data-field=audience] [data-src]').textContent"), "Copied from brand version 1 · audience")
        self.js("document.querySelector('#tf-constraints').value = ''; document.querySelector('#tf-constraints').dispatchEvent(new Event('input'))")
        self.assertTrue(self.js("!!document.querySelector('[data-unfilled=constraints]')"))
        self.capture("treatment", "[data-field=objective]")

        # script: three scenes with all fields
        self.tab("script")
        scenes = [("Opening", "4.25", "Three new glazes.", "Spring glazes", "Glaze tests on the wheel."),
                  ("Shoreline", "6.1", "Each named after our coast.", "Named after our coast", "Coast at dawn."),
                  ("Close", "", "Pre-order now.", "Pre-order", "Logo on salt glaze.")]
        for i, (title, dur, vo, ost, vis) in enumerate(scenes):
            self.br.click("#add-scene")
            row = f"[data-list=scenes] > [data-item]:nth-child({i + 1})"
            self.br.type_into(f"{row} .sc-title", title)
            if dur:
                self.br.type_into(f"{row} .sc-dur", dur)
            self.br.type_into(f"{row} .sc-vo", vo)
            self.br.type_into(f"{row} .sc-ost", ost)
            self.br.type_into(f"{row} .sc-vis", vis)
        self.assertEqual(self.js("document.querySelector('[data-total=script]').textContent"), "Estimated total 10.35 s (2 scenes estimated, 1 not estimated)")
        ids = self.order("scenes")
        # D5: pointer drag scene 3 onto scene 1
        self.drag("[data-list=scenes] > [data-item]:nth-child(3) .drag", "[data-list=scenes] > [data-item]:nth-child(1)")
        self.assertEqual(self.order("scenes"), [ids[2], ids[0], ids[1]])
        # D5: accessible alternative, by keyboard (focus + Enter on Move down)
        self.js("document.querySelector('[data-list=scenes] > [data-item]:nth-child(1) .mv-down').focus()")
        self.key("Enter", "Enter", 13)
        self.br.pump(0.2)
        self.assertEqual(self.order("scenes"), [ids[0], ids[2], ids[1]])
        self.assertEqual(self.js("document.activeElement.closest('[data-item]').dataset.item"), ids[2])  # focus follows the item
        self.js("document.querySelector('[data-list=scenes] > [data-item]:nth-child(2) .mv-down').focus()")
        self.key("Enter", "Enter", 13)
        self.br.pump(0.2)
        self.assertEqual(self.order("scenes"), [ids[0], ids[1], ids[2]])
        self.capture("script", "[data-total=script]")

        # storyboard: reference frame, uploaded image, labelled placeholder; drag reorder
        self.tab("storyboard")
        for _ in range(3):
            self.br.click("#add-card")
        frame_opt = self.js("document.querySelector('[data-list=cards] > [data-item]:nth-child(1) .sb-image').options[1].value")
        self.set_control("[data-list=cards] > [data-item]:nth-child(1) .sb-image", frame_opt)
        self.br.wait("document.querySelector('[data-list=cards] > [data-item]:nth-child(1) img[data-img=reference]')")
        self.br.set_files("#sb-upload-file", [self.board])
        self.br.click("#sb-upload-auth")
        self.br.click("#sb-upload")
        self.br.wait("document.querySelector('[data-list=cards] > [data-item]:nth-child(2) img[data-img=upload]')")
        self.br.wait("[...document.querySelectorAll('[data-list=cards] img')].every(i => i.complete && i.naturalWidth > 0)")
        self.assertTrue(self.js("!!document.querySelector('[data-list=cards] > [data-item]:nth-child(3) [data-placeholder]')"))
        self.assertEqual(self.js("document.querySelector('[data-list=cards] > [data-item]:nth-child(3) [data-placeholder]').textContent"), "Empty placeholder · no image")
        for i, cap in enumerate(("Wheel close-up", "Founder sketch of the shoreline", "Logo card")):
            self.br.type_into(f"[data-list=cards] > [data-item]:nth-child({i + 1}) .sb-caption", cap)
        self.set_control("[data-list=cards] > [data-item]:nth-child(1) .sb-scene", ids[0])
        self.set_control("[data-list=cards] > [data-item]:nth-child(2) .sb-scene", ids[1])
        cids = self.order("cards")
        self.drag("[data-list=cards] > [data-item]:nth-child(3) .drag", "[data-list=cards] > [data-item]:nth-child(1)")
        self.assertEqual(self.order("cards"), [cids[2], cids[0], cids[1]])
        self.capture("storyboard", "[data-list=cards]")

        # shot list
        self.tab("shot_list")
        shots = [(ids[0], "Close-up", "Static (tripod)", "Hands glazing", "2.33", "Bowl, glaze bucket", "Window light"),
                 (ids[0], "Wide", "Handheld", "Studio", "1.92", "", ""),
                 (ids[1], "Extreme wide", "Pan", "Shoreline", "", "", "Weather dependent")]
        for i, (sc, fr, mv, subj, dur, assets, notes) in enumerate(shots):
            self.br.click("#add-shot")
            row = f"[data-list=shots] > [data-item]:nth-child({i + 1})"
            self.set_control(f"{row} .sh-scene", sc)
            for cls, val in (("sh-framing", fr), ("sh-move", mv), ("sh-subject", subj), ("sh-dur", dur), ("sh-assets", assets), ("sh-notes", notes)):
                if val:
                    self.br.type_into(f"{row} .{cls}", val)
        self.assertEqual(self.js("document.querySelector('[data-total=shots]').textContent"), "Total 4.25 s (2 shots estimated, 1 not estimated)")
        sids = self.order("shots")
        self.drag("[data-list=shots] > [data-item]:nth-child(3) .drag", "[data-list=shots] > [data-item]:nth-child(2)")
        self.assertEqual(self.order("shots"), [sids[0], sids[2], sids[1]])
        self.capture("shot_list", "[data-total=shots]")

        # schedule: founder dates, dependency, footage, completion
        self.tab("schedule")
        for i, (title, date) in enumerate((("Studio shoot", "2027-03-08"), ("Coast shoot", "2027-03-05"))):
            self.br.click("#add-task")
            row = f"[data-list=tasks] > [data-item]:nth-child({i + 1})"
            self.br.type_into(f"{row} .tk-title", title)
            self.set_control(f"{row} .tk-date", date, "input")
        tids = self.order("tasks")
        self.br.click(f'[data-list=tasks] > [data-item]:nth-child(2) [data-check="dep:{tids[0]}"]')
        self.br.click(f'[data-list=tasks] > [data-item]:nth-child(1) [data-check="foot:{sids[0]}"]')
        self.br.click(f'[data-list=tasks] > [data-item]:nth-child(1) [data-check="foot:{sids[1]}"]')
        self.br.click(f'[data-list=tasks] > [data-item]:nth-child(2) [data-check="foot:{sids[2]}"]')
        self.br.click("[data-list=tasks] > [data-item]:nth-child(1) .tk-done")
        self.br.wait("document.querySelector('[data-testid=schedule-rules]')")  # coast (5 Mar) is dated before the shoot it depends on
        self.capture("schedule", "[data-total=tasks]")

        # reference evidence -> treatment link
        self.tab("references")
        shot_ref = self.ev["A"]["shot"]["ref"]
        self.br.click(f'[data-link-toggle="{shot_ref}"]')
        self.capture("references", "[data-ref-asset]")
        self.save()

        # D3 / D5: the API holds exactly what was entered, in the shown order
        api = self.api_plan(pid)
        ct = api["content"]
        self.assertEqual([s["id"] for s in ct["script"]["scenes"]], ids)
        for s, (title, dur, vo, ost, vis) in zip(ct["script"]["scenes"], scenes):
            self.assertEqual((s["title"], s["duration_s"], s["voiceover"], s["on_screen_text"], s["visual"], s["origin"]),
                             (title, float(dur) if dur else None, vo, ost, vis, "founder"))
        self.assertEqual([c["id"] for c in ct["storyboard"]["cards"]], [cids[2], cids[0], cids[1]])
        kinds = [c["image"]["kind"] for c in ct["storyboard"]["cards"]]
        self.assertEqual(kinds, ["none", "reference", "upload"])
        self.assertEqual([c["caption"] for c in ct["storyboard"]["cards"]], ["Logo card", "Wheel close-up", "Founder sketch of the shoreline"])
        self.assertEqual([c["scene_id"] for c in ct["storyboard"]["cards"]], [None, ids[0], ids[1]])
        self.assertEqual([s["id"] for s in ct["shot_list"]["shots"]], [sids[0], sids[2], sids[1]])
        expect = {sids[i]: shots[i] for i in range(3)}
        for s in ct["shot_list"]["shots"]:
            sc, fr, mv, subj, dur, assets, notes = expect[s["id"]]
            self.assertEqual((s["scene_id"], s["framing"], s["movement"], s["subject"], s["duration_s"], s["assets"], s["notes"]),
                             (sc, fr, mv, subj, float(dur) if dur else None, assets, notes))
        t1, t2 = ct["schedule"]["tasks"]
        self.assertEqual((t1["title"], t1["date"], t1["depends_on"], t1["footage"], t1["done"]), ("Studio shoot", "2027-03-08", [], [sids[0], sids[1]], True))
        self.assertEqual((t2["title"], t2["date"], t2["depends_on"], t2["footage"], t2["done"]), ("Coast shoot", "2027-03-05", [tids[0]], [sids[2]], False))
        tf = ct["treatment"]["fields"]
        self.assertEqual(tf["visual_direction"], {"text": "Hands, clay and daylight. Real kitchens. (fictional)", "source": None})
        self.assertEqual(tf["audience"]["source"], {"key": "brand.audience", "version": 1})
        self.assertEqual(tf["constraints"], {"text": "", "source": None})
        self.assertEqual(tf["objective"]["source"], {"key": "brief.objective", "version": 1})
        self.assertEqual(ct["treatment"]["references"], [{"asset_id": self.ref["A"]["asset"], "job_id": self.ref["A"]["job"], "ref": shot_ref}])
        # D6: page totals equal an independent Python sum of the saved content
        (sct, sce, scu), (sht, she, shu), per = py_totals(ct)
        self.tab("script")
        self.assertEqual(int(self.js("document.querySelector('[data-total=script]').dataset.cs")), sct)
        for sid, (t, e, u) in per.items():
            self.assertEqual(int(self.js(f"document.querySelector('[data-scene-shots=\"{sid}\"]').dataset.cs")), t)
        self.assertEqual((api["totals"]["script"]["total_cs"], api["totals"]["shots"]["total_cs"]), (sct, sht))
        self.assertEqual((sct, sht), (1035, 425))
        # D5/D8: order and content survive a reload (and the server already proves restart survival in test_w1d)
        self.reload("document.querySelector('[data-tab=script]')")
        self.tab("script")
        self.assertEqual(self.order("scenes"), ids)
        self.tab("storyboard")
        self.assertEqual(self.order("cards"), [cids[2], cids[0], cids[1]])
        # D7: every evidence link on the page names existing evidence of this brand and project
        self.tab("treatment")
        links = self.js("[...document.querySelectorAll('[data-link-ref]')].map(a => [a.dataset.linkAsset, a.dataset.linkJob, a.dataset.linkRef, a.getAttribute('href')])")
        self.assertTrue(links)
        for a, j, r, href in links:
            st, ev = self.c.call("GET", f"/api/brands/{b}/projects/{p}/assets/{a}/jobs/{j}/evidence")
            self.assertEqual(st, 200)
            self.assertIn(r, {e["ref"] for e in ev["evidence"]})
            self.assertEqual(href, f"#/brand/{b}/project/{p}/asset/{a}")

        # D9: approve through the dialog; the page becomes read-only
        self.br.click("#plan-approve")
        self.br.wait("document.querySelector('[data-testid=approval-preview][data-state=ready]')")  # F4-D.4 I4
        self.capture("approve_dialog")
        self.br.click("#dialog-confirm")
        self.br.wait("document.querySelector('[data-testid=plan-state]') && document.querySelector('[data-testid=plan-state]').textContent === 'approved'")
        self.assertTrue(self.js("!!document.querySelector('[data-testid=plan-readonly]')"))
        self.assertTrue(self.js("[...document.querySelectorAll('.pl-panel textarea, .pl-panel input')].every(e => e.disabled)"))
        approved = self.api_plan(pid)
        self.assertEqual(approved["content"], ct)

        # D12: exports (opened from the page's own links) contain the saved content
        href = self.js("document.querySelector('#plan-export-html').getAttribute('href')")
        html = self.js(f"fetch({json.dumps(href)}, {{credentials: 'same-origin'}}).then(r => r.text())")
        for s in ct["script"]["scenes"]:
            self.assertIn(s["title"], html)
        self.assertIn("Founder sketch of the shoreline", html)
        self.assertNotIn("<script", html.lower())
        jhref = self.js("document.querySelector('#plan-export-json').getAttribute('href')")
        exp = self.js(f"fetch({json.dumps(jhref)}, {{credentials: 'same-origin'}}).then(r => r.json())")
        self.assertEqual(exp["plan"]["content"], ct)
        # F4-C.1: source and permission from the card; exports follow the latest entry at once
        self.assertNotIn("data:image/", html)
        self.tab("storyboard")
        def entry(**k):
            self.br.click("[data-item]:has([data-img=upload], [data-unavailable]) [data-source-of]")
            self.br.wait("document.querySelector('[data-testid=source-dialog]')")
            for key, val in k.items():
                self.set_control(f"[data-src={key}]", val)
            self.br.click("#dialog-confirm")
            self.br.wait("!document.querySelector('[data-testid=source-dialog]')")
        export = f"fetch({json.dumps(href)}, {{credentials: 'same-origin'}}).then(r => r.text())"
        credit = "document.querySelector('[data-credit]').textContent"
        self.assertEqual(self.js(credit), " · creator: not stated · origin: not stated")  # F4-C.1R R6
        entry(share="yes", origin="own_work")
        self.br.wait("document.querySelector('[data-export=yes]')")
        self.assertEqual(self.js(credit), " · creator: not stated · origin: own work (certainty not stated)")
        self.assertIn("Uploaded by the founder · creator: not stated · origin: own work (certainty not stated)", self.js(export))
        self.assertEqual(self.js(export).count("data:image/"), 1)
        entry(state="withdrawn")
        self.br.wait("document.querySelector('[data-unavailable=withdrawn]')")
        self.assertEqual(self.js(export).count("data:image/"), 0)
        entry(state="active")
        self.br.wait("document.querySelector('[data-export=yes]')")
        if CAPTURE:
            self.br.navigate(f"{self.server.origin}{href}")
            self.br.wait("document.querySelector('h1')")
            self.capture("export_html")
            (OUT / "export_sample.html").write_text(html)
            self.br.navigate(f"{self.server.origin}/#/plan?brand={b}&project={p}")
            self.br.wait("document.querySelector('[data-testid=plan-state]')")

        # a subsequent revision, approved, supersedes plan 1; plan 1 reopens read-only and unchanged
        self.br.click("#plan-revise")
        self.br.wait("document.querySelector('[data-testid=plan-state]') && document.querySelector('[data-testid=plan-state]').textContent === 'draft'")
        pid2 = self.js("document.querySelector('#plan-version').value")
        self.assertNotEqual(pid2, pid)
        self.tab("script")
        self.br.type_into("[data-list=scenes] > [data-item]:nth-child(3) .sc-dur", "3")
        self.assertEqual(self.js("document.querySelector('[data-total=script]').textContent"), "Estimated total 13.35 s (3 scenes estimated, 0 not estimated)")
        self.save()
        self.br.click("#plan-approve")
        self.br.wait("document.querySelector('[data-testid=approval-preview][data-state=ready]')")  # F4-D.4 I4
        self.br.click("#dialog-confirm")
        self.br.wait("document.querySelector('[data-testid=plan-state]').textContent === 'approved'")
        plan2 = self.api_plan(pid2)
        self.set_control("#plan-version", pid)
        self.br.wait(f"location.hash.includes('plan={pid}') && document.querySelector('[data-testid=plan-state]').textContent === 'superseded'")
        self.tab("script")
        self.assertEqual(self.js("document.querySelector('[data-total=script]').textContent"), "Estimated total 10.35 s (2 scenes estimated, 1 not estimated)")
        self.capture("earlier_version")
        self.assertEqual(self.api_plan(pid)["content"], ct)

        # D10: setup changes to source records (API, outside the planning workflow) flag the plan
        brand = self.c.call("GET", f"/api/brands/{b}")[1]
        self.c.call("PUT", f"/api/brands/{b}", {"version": brand["version"], "tone_of_voice": brand["tone_of_voice"] + " (fictional edit)"})
        self.c.call("POST", f"/api/brands/{b}/projects/{p}/briefs", {**HALDEN_BRIEF, "objective": "Revised objective (fictional).", "base_version": 1})
        self.go(f"#/plan?brand={b}&project={p}&plan={pid2}")
        self.br.wait(f"location.hash.includes('plan={pid2}') && document.querySelector('[data-testid=plan-outdated]')")
        txt = self.js("document.querySelector('[data-testid=plan-outdated]').innerText")
        self.assertIn(f"brand version {brand['version']} → version {brand['version'] + 1}", txt)
        self.assertIn("brief version 1 → version 2", txt)
        self.tab("treatment")
        self.assertIn("the brief is now version 2", self.js("document.querySelector('[data-stale=objective]').textContent"))
        self.capture("outdated", "[data-testid=plan-outdated]")
        now2 = self.api_plan(pid2)
        self.assertEqual((now2["content"], now2["sources"], now2["revision"], now2["status"]),
                         (plan2["content"], plan2["sources"], plan2["revision"], "approved"))  # flagged, never changed
        # D13: the partner page shows the plan's real state
        self.go(f"#/partner?brand={b}&project={p}")
        self.br.wait("document.querySelector('[data-testid=partner-plan] [data-plan]')")
        ptxt = self.js("document.querySelector('[data-testid=partner-plan]').innerText")
        self.assertIn("Plan 2", ptxt)
        self.assertIn("3 scenes · 13.35 s estimated", ptxt)
        self.assertIn("3 cards", ptxt)
        self.assertIn("1 of 2 tasks done", ptxt)
        self.assertIn("Final video export · planned output, not produced", ptxt)
        self.assertTrue(self.js("!!document.querySelector('[data-testid=partner-plan-outdated]')"))
        flow = self.js("document.querySelector('[data-step=plan]').innerText")
        self.assertIn("Plan 2 approved · potentially outdated", flow)
        self.capture("partner", "[data-testid=flow]")
        # D16: no simulated AI or production claims on the planning page
        self.go(f"#/plan?brand={b}&project={p}&plan={pid2}")
        self.br.wait(f"location.hash.includes('plan={pid2}') && document.querySelector('[data-testid=plan-state]')")
        page = self.js("document.querySelector('main').innerText + ' ' + document.querySelector('.sidebar').innerText")
        self.assertNotRegex(page, r"(?i)suggest|AI-written|AI-generated|rendered|ready to publish")
        for m in re.finditer(r"(?i)\w+ \w+ produced", page):
            self.assertRegex(m.group(0), r"(?i)not produced|does not produce", m.group(0))
        self.assertIn("no model connected", page)  # W1e contract change: sidebar names the manual bridge
        self.timings["workflow_s"] = round(time.time() - t_start, 1)

        if CAPTURE:  # D15 measurements
            res = {"note": "Measured by tests/test_w1d_browser.py with CW_CAPTURE=1 on fictional data.",
                   "server_rss_mb_after_tour": round(rss_mb(self.server.pid), 1),
                   "page_js_heap_mb_after_tour": round(self.js("performance.memory.usedJSHeapSize") / 2**20, 1)}
            lat = []
            for _ in range(20):
                t0 = time.perf_counter()
                self.c.call("GET", self.pbase())
                lat.append((time.perf_counter() - t0) * 1000)
            res["planning_api_ms"] = {"n": 20, "median": round(statistics.median(lat), 1), "max": round(max(lat), 1)}
            st, hdr, data = self.c.raw("GET", f"{self.pbase()}/plans/{pid}/export.html")
            res["export_html_bytes"] = len(data)
            res["export_json_bytes"] = len(self.c.raw("GET", f"{self.pbase()}/plans/{pid}/export.json")[2])
            res["plan_request_body_bytes"] = len(json.dumps({"revision": 1, "deliverables": approved["deliverables"], "content": ct}))
            time.sleep(3)
            t0 = time.time()
            c0 = subprocess.run(["ps", "-o", "cputime=", "-p", str(self.server.pid)], capture_output=True, text=True).stdout.strip()
            time.sleep(10)
            c1 = subprocess.run(["ps", "-o", "cputime=", "-p", str(self.server.pid)], capture_output=True, text=True).stdout.strip()
            def secs(x):
                parts = [float(v) for v in x.replace("-", ":").split(":")]
                return sum(v * 60 ** i for i, v in enumerate(reversed(parts)))
            res["server_idle_cpu_percent_10s"] = round((secs(c1) - secs(c0)) / (time.time() - t0) * 100, 2)
            res["server_rss_mb_idle"] = round(rss_mb(self.server.pid), 1)
            res["screenshots"] = self.shots_taken
            res["workflow_s"] = self.timings["workflow_s"]
            (OUT / "resources.json").write_text(json.dumps(res, indent=2) + "\n")

    timings = {}


if __name__ == "__main__":
    unittest.main()
