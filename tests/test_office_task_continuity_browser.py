"""CW-PARALLEL-OFFICE-TASK-CONTINUITY-01/-02 OT1–OT18 (docs/OFFICE_TASK_CONTINUITY_ACCEPTANCE.md): Office add-task single flight,
immutable same-key retry, refusal vs unknown, sticky uncertainty, card single flight, verified success, needs-check after
409/loss/malformed replies, ownership and section coordination, in headless Chrome (tests/cdp.py). Real server with the
TEST FIXTURE runtime; fictional data; no model is called; no task is cancelled.

Controlled responses: an in-page fetch wrapper HOLDS matching requests. Each held request is released in one stated way:
`forward` (real server answer — a server fact), `forward_lose` (real commit; the browser is told the connection was lost —
injected loss), `lose` (never sent — injected loss), `fake` (never sent — injected response), `forward_fake` (real commit;
an injected response replaces the real one). Injected outcomes are never presented as server behaviour.

AUTHORED ONLY. Not executed, not syntax-checked (source-only package; see the acceptance document).
"""
import json
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from test_w4c import W4cBase  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

HOLD = r"""
(() => {
  if (window.__cw) return;
  const real = window.fetch.bind(window);
  const W = window.__cw = { rules: [], held: [] };
  const reply = (status, obj) => new Response(JSON.stringify(obj), { status, headers: { "Content-Type": "application/json" } });
  window.fetch = (url, opts) => {
    const m = (opts && opts.method) || "GET";
    if (W.rules.some(r => r.method === m && String(url).endsWith(r.path)))
      return new Promise((res, rej) => W.held.push({ url: String(url), method: m, body: opts && opts.body, res, rej, send: () => real(url, opts) }));
    return real(url, opts);
  };
  W.forward = i => { const x = W.held[i]; x.send().then(x.res, x.rej); };
  W.forward_lose = i => { const x = W.held[i]; x.send().then(() => x.rej(new TypeError("connection lost (injected)"))); };
  W.lose = i => W.held[i].rej(new TypeError("connection lost (injected)"));
  W.fake = (i, status, obj) => W.held[i].res(reply(status, obj));
  W.forward_fake = (i, status, obj) => { const x = W.held[i]; x.send().then(() => x.res(reply(status, obj))); };
})();
"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class OfficeTaskContinuity(W4cBase, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.br = Browser(width=1400, height=1000)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        super().tearDownClass()

    # ----- helpers
    def js(self, expr):
        return self.br.eval(expr)

    def tb(self, p):
        return f"/api/brands/{self.A}/projects/{p}/office/tasks"

    def task(self, p, title, **kw):
        s, t = self.call("POST", self.tb(p), {"responsibility": "script", "title": title, **kw})
        self.assertEqual(s, 201)
        return t

    def act(self, p, tid, action, version, **kw):
        s, t = self.call("POST", f"{self.tb(p)}/{tid}/action", {"action": action, "version": version, **kw})
        self.assertEqual(s, 200)
        return t

    def row(self, tid):
        con = self.db()
        r = con.execute("SELECT status, version FROM office_tasks WHERE id=?", (tid,)).fetchone()
        con.close()
        return (r[0], r[1]) if r else None

    def ntasks(self, p):
        con = self.db()
        n = con.execute("SELECT count(*) FROM office_tasks WHERE project_id=?", (p,)).fetchone()[0]
        con.close()
        return n

    def office(self, p):
        br = self.br
        br.navigate(new_link(self.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != self.A:
            self.js(f"switchWorkspace({json.dumps(self.A)}, '#/brands')")
            br.wait_route("#/brands")
        h = f"#/office?brand={self.A}&project={p}"
        self.js(f"location.hash = {json.dumps(h)}")
        br.wait_route(h)
        br.wait("document.querySelector('[data-testid=office-tasks]')")
        self.js(HOLD)
        self.js("document.querySelector('[data-testid=ot-form]').open = true")

    def hold(self, method, suffix):
        self.js(f"__cw.rules.push({{ method: {json.dumps(method)}, path: {json.dumps(suffix)} }})")

    def wait_held(self, n):
        self.br.wait(f"__cw.held.length === {n}")

    def body(self, i):
        return json.loads(self.js(f"__cw.held[{i}].body"))

    def setv(self, sel, value):
        self.js(f"(e => {{ e.value = {json.dumps(value)}; e.dispatchEvent(new Event('input')); }})(document.querySelector({json.dumps(sel)}))")

    def add_state(self):
        return self.js("document.querySelector('#ot-add').dataset.state || null")

    def card(self, tid):
        return f"li[data-task='{tid}']"

    def op_state(self, tid):
        return self.js(f"(document.querySelector(\"[data-task-op='{tid}']\") || {{dataset: {{}}}}).dataset.state || null")

    def fill_add(self, title="Voiceover pass (fictional)"):
        self.setv("#ot-title", title)
        self.setv("#ot-desc", "Fictional notes")
        self.setv("#ot-info", "Shoot date; Location")
        self.setv("#ot-deliv", "Script v1; Read-through")
        self.js("document.querySelector('[data-input=brief]').checked = true")

    # ----- OT1: single flight, immutable body and key, frozen form
    def test_ot1_add_double_click_single_flight_frozen(self):
        p, _ = self.project("Office continuity add (fictional)")
        self.office(p)
        self.fill_add()
        self.hold("POST", "/office/tasks")
        self.br.click("#ot-add")
        self.br.click("#ot-add")
        self.wait_held(1)
        self.assertEqual(self.js("__cw.held.length"), 1)
        sent = self.body(0)
        self.assertEqual(sent["title"], "Voiceover pass (fictional)")
        self.assertEqual(sent["deliverables"], ["Script v1", "Read-through"])
        self.assertEqual([i["kind"] for i in sent["inputs"]], ["brief", "info", "info"])
        self.assertTrue(self.js("['#ot-title', '#ot-desc', '#ot-info', '#ot-deliv', '#ot-resp', '#ot-add'].every(s => document.querySelector(s).disabled)"))
        self.js("__cw.forward(0)")  # server fact
        self.br.wait("document.querySelectorAll('li[data-task]').length === 1")
        self.assertEqual(self.ntasks(p), 1)

    # ----- OT2: lost response after a real commit; same-key immutable retry replays
    def test_ot2_lost_response_same_key_retry_replays(self):
        p, _ = self.project("Office continuity lost add (fictional)")
        self.office(p)
        self.fill_add("Lost reply task (fictional)")
        self.hold("POST", "/office/tasks")
        self.br.click("#ot-add")
        self.wait_held(1)
        self.js("__cw.forward_lose(0)")  # real commit, injected loss
        self.br.wait("document.querySelector('[data-testid=ot-add-unknown]')")
        self.assertEqual(self.ntasks(p), 1)
        self.assertTrue(self.js("document.querySelector('#ot-title').disabled && document.querySelector('#ot-add').disabled"))
        self.br.click("[data-testid=ot-add-retry]")
        self.wait_held(2)
        self.assertEqual(self.body(1), self.body(0))  # same key, byte-identical body
        self.js("__cw.forward(1)")  # server fact: replayed
        self.br.wait("document.querySelectorAll('li[data-task]').length === 1")
        self.assertEqual(self.ntasks(p), 1)

    # ----- OT2: definitive refusal keeps drafts, unfreezes and uses a fresh key
    def test_ot2_definitive_refusal_keeps_drafts_new_key(self):
        p, _ = self.project("Office continuity refusal (fictional)")
        self.office(p)
        self.fill_add("   ")  # blank title: the server refuses (400) before storing anything
        self.hold("POST", "/office/tasks")
        self.br.click("#ot-add")
        self.wait_held(1)
        self.js("__cw.forward(0)")  # server fact
        self.br.wait("document.querySelector('#ot-add').dataset.state === 'refused'")
        self.assertEqual(self.js("document.querySelector('#ot-desc').value"), "Fictional notes")
        self.assertFalse(self.js("document.querySelector('#ot-title').disabled || document.querySelector('#ot-add').disabled"))
        self.setv("#ot-title", "Fixed title (fictional)")
        self.br.click("#ot-add")
        self.wait_held(2)
        self.assertNotEqual(self.body(1)["request_key"], self.body(0)["request_key"])
        self.js("__cw.forward(1)")
        self.br.wait("document.querySelectorAll('li[data-task]').length === 1")
        self.assertEqual(self.ntasks(p), 1)

    # ----- OT3: a refused retry after an unknown attempt stays unknown; check is read-only; abandon needs acknowledgement
    def test_ot3_refused_retry_keeps_uncertainty_abandon_ack(self):
        p, _ = self.project("Office continuity sticky (fictional)")
        self.office(p)
        self.fill_add("Sticky task (fictional)")
        self.hold("POST", "/office/tasks")
        self.br.click("#ot-add")
        self.wait_held(1)
        self.js("__cw.lose(0)")  # injected loss, never sent
        self.br.wait("document.querySelector('[data-testid=ot-add-unknown]')")
        self.br.click("[data-testid=ot-add-retry]")
        self.wait_held(2)
        self.js("__cw.fake(1, 409, { error: 'refused (injected)' })")  # injected refusal
        self.br.wait("document.querySelector('[data-testid=ot-add-unknown][data-tries=\"2\"]')")
        self.assertEqual(self.add_state(), "unknown")
        self.br.click("[data-testid=ot-add-check-btn]")
        self.br.wait("document.querySelector('[data-testid=ot-add-check-result]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=ot-add-check-result]').dataset.matches"), "0")
        self.assertEqual(self.ntasks(p), 0)  # nothing created by the check
        self.assertTrue(self.js("document.querySelector('[data-testid=ot-add-abandon]').disabled"))
        self.br.click("[data-testid=ot-add-ack]")
        self.br.click("[data-testid=ot-add-abandon]")
        self.br.wait("document.querySelector('[data-testid=ot-add-abandoned]')")
        self.assertFalse(self.js("document.querySelector('#ot-title').disabled"))
        self.assertEqual(self.js("__cw.held.length"), 2)  # no automatic retry

    # ----- OT2: a malformed or foreign 2xx is unknown, not success
    def test_ot2_foreign_success_is_unknown(self):
        p, _ = self.project("Office continuity foreign (fictional)")
        self.office(p)
        self.fill_add("Foreign reply task (fictional)")
        self.hold("POST", "/office/tasks")
        self.br.click("#ot-add")
        self.wait_held(1)
        self.js("__cw.fake(0, 201, { id: 'ot_0123456789abcdef', brand_id: 'br_0000000000000000', project_id: 'pj_0000000000000000', title: 'Foreign reply task (fictional)' })")
        self.br.wait("document.querySelector('[data-testid=ot-add-unknown]')")
        self.assertEqual(self.ntasks(p), 0)  # injected: never sent

    # ----- OT4/OT5: card single flight and verified success reload
    def test_ot4_card_single_flight_then_verified_success(self):
        p, _ = self.project("Office continuity card (fictional)")
        t = self.task(p, "Card task (fictional)", inputs=[{"kind": "info", "label": "Shoot date"}])
        self.call("POST", f"{self.tb(p)}/{t['id']}/input", {"version": 1, "label": "Shoot date", "value": "Fictional day"})
        self.office(p)
        c = self.card(t["id"])
        self.hold("POST", "/action")
        self.hold("POST", "/input")
        self.br.click(f"{c} [data-act=start]")
        self.wait_held(1)
        self.assertTrue(self.js(f"[...document.querySelectorAll(\"{c} [data-act], {c} [data-provide], {c} [data-info]\")].every(x => x.disabled)"))
        self.br.click(f"{c} [data-act=cancel]")  # frozen: nothing sent
        self.assertEqual(self.js("__cw.held.length"), 1)
        self.assertEqual(self.body(0), {"action": "start", "version": 2})
        self.js("__cw.forward(0)")  # server fact
        self.br.wait(f"document.querySelector(\"{c}\") && document.querySelector(\"{c}\").dataset.status === 'in_progress'")
        self.assertEqual(self.row(t["id"]), ("in_progress", 3))

    # ----- OT6: lost response after a real handoff commit: intent kept, explicit check, no inferred status
    def test_ot6_lost_handoff_needs_check_note_kept(self):
        p, _ = self.project("Office continuity handoff (fictional)")
        t = self.task(p, "Handoff task (fictional)")
        self.act(p, t["id"], "start", 1)
        self.office(p)
        c = self.card(t["id"])
        self.js(f"document.querySelector(\"{c} [data-testid=ot-handoff]\").open = true")
        self.js(f"document.querySelector(\"{c} [data-ref^='plan:']\").checked = true")
        self.setv(f"{c} [data-note]", "Fictional handoff note")
        self.hold("POST", "/action")
        self.br.click(f"{c} [data-act=handoff]")
        self.wait_held(1)
        self.setv(f"{c} [data-note]", "edited after click")  # frozen intent: does not change what was sent
        self.assertEqual(self.body(0)["note"], "Fictional handoff note")
        self.js("__cw.forward_lose(0)")  # real commit, injected loss
        self.br.wait(f"document.querySelector(\"{c} [data-testid=ot-needs-check]\")")
        self.assertEqual(self.row(t["id"]), ("handed_off", 3))
        self.assertEqual(self.js(f"document.querySelector(\"{c}\").dataset.status"), "in_progress")  # not inferred
        self.assertIn("Fictional handoff note", self.js(f"document.querySelector(\"{c} [data-testid=ot-sent-note]\").textContent"))
        self.assertTrue(self.js(f"[...document.querySelectorAll(\"{c} [data-act]\")].every(x => x.disabled)"))
        self.br.click(f"{c} [data-testid=ot-check]")
        self.br.wait(f"document.querySelector(\"{c} [data-testid=ot-current]\")")
        self.assertEqual(self.js(f"document.querySelector(\"{c} [data-testid=ot-current]\").dataset.version"), "3")
        self.assertEqual(self.js("__cw.held.length"), 1)  # no automatic retry
        self.br.click(f"{c} [data-testid=ot-show-current]")
        self.br.wait(f"document.querySelector(\"{c}\") && document.querySelector(\"{c}\").dataset.status === 'handed_off'")

    # ----- OT6: a 409 because the version changed needs an explicit check; nothing retried or rebased
    def test_ot6_conflict_changed_version(self):
        p, _ = self.project("Office continuity conflict (fictional)")
        t = self.task(p, "Conflict task (fictional)", inputs=[{"kind": "info", "label": "Location"}])
        self.call("POST", f"{self.tb(p)}/{t['id']}/input", {"version": 1, "label": "Location", "value": "Fictional studio"})
        self.office(p)
        self.call("POST", f"{self.tb(p)}/{t['id']}/input", {"version": 2, "label": "Location", "value": "Another fictional studio"})
        c = self.card(t["id"])
        self.hold("POST", "/action")
        self.br.click(f"{c} [data-act=start]")
        self.wait_held(1)
        self.js("__cw.forward(0)")  # server fact: 409
        self.br.wait(f"document.querySelector(\"{c} [data-testid=ot-needs-check]\")")
        self.assertEqual(self.row(t["id"]), ("open", 3))
        self.br.click(f"{c} [data-testid=ot-check]")
        self.br.wait(f"document.querySelector(\"{c} [data-testid=ot-current]\")")
        self.assertEqual(self.js(f"document.querySelectorAll(\"{c} [data-event-version]\").length"), 1)
        self.assertEqual(self.js("__cw.held.length"), 1)

    # ----- OT5/OT6: real commit followed by a failed read (injected 500) is unknown, not success or refusal
    def test_ot5_commit_then_failed_refresh_is_unknown(self):
        p, _ = self.project("Office continuity refresh (fictional)")
        t = self.task(p, "Refresh task (fictional)")
        self.office(p)
        c = self.card(t["id"])
        self.hold("POST", "/action")
        self.br.click(f"{c} [data-act=start]")
        self.wait_held(1)
        self.js("__cw.forward_fake(0, 500, { error: 'read failed (injected)' })")
        self.br.wait(f"document.querySelector(\"{c} [data-testid=ot-needs-check]\")")
        self.assertEqual(self.op_state(t["id"]), "check")
        self.assertEqual(self.row(t["id"]), ("in_progress", 2))

    # ----- OT6/OT9: a 400 refusal keeps note and picks, unfreezes, and keeps server-gated disabled controls disabled
    def test_ot6_refusal_keeps_note_and_gates(self):
        p, _ = self.project("Office continuity 400 (fictional)")
        up = self.task(p, "Upstream task (fictional)")
        t = self.task(p, "Blocked task (fictional)", depends_on=[up["id"]], inputs=[{"kind": "info", "label": "Shoot date"}])
        self.office(p)
        c = self.card(t["id"])
        self.assertTrue(self.js(f"document.querySelector(\"{c} [data-act=start]\").disabled"))
        self.setv(f"{c} [data-info]", "x" * 501)  # over the server limit: refused before anything is stored
        self.hold("POST", "/input")
        self.br.click(f"{c} [data-provide]")
        self.wait_held(1)
        self.js("__cw.forward(0)")  # server fact: 400
        self.br.wait(f"document.querySelector(\"[data-task-op='{t['id']}']\").dataset.state === 'refused'")
        self.assertEqual(self.js(f"document.querySelector(\"{c} [data-info]\").value.length"), 501)
        self.assertFalse(self.js(f"document.querySelector(\"{c} [data-provide]\").disabled"))
        self.assertTrue(self.js(f"document.querySelector(\"{c} [data-act=start]\").disabled"))  # blocked stays blocked
        self.assertEqual(self.row(t["id"]), ("open", 1))

    # ----- OT7: a settlement after navigation changes nothing and never reloads
    def test_ot7_detached_route_settlement(self):
        p, _ = self.project("Office continuity detached (fictional)")
        t = self.task(p, "Detached task (fictional)")
        self.office(p)
        self.hold("POST", "/action")
        self.br.click(f"{self.card(t['id'])} [data-act=start]")
        self.wait_held(1)
        h = f"#/overview?brand={self.A}&project={p}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        nav = self.js("state.nav")
        self.js("__cw.forward(0)")  # real commit; its settlement belongs to a view that is gone
        for _ in range(50):
            if self.row(t["id"]) == ("in_progress", 2):
                break
            time.sleep(0.05)
        self.assertEqual(self.row(t["id"]), ("in_progress", 2))
        time.sleep(0.2)
        self.assertEqual(self.js("state.nav"), nav)
        self.assertEqual(self.js("location.hash"), h)

    # ----- OT8: a card success does not discard an unsent add-form draft
    def test_ot8_success_keeps_unsent_draft(self):
        p, _ = self.project("Office continuity coordination (fictional)")
        t = self.task(p, "Coordinated task (fictional)")
        self.office(p)
        self.setv("#ot-title", "Unsent draft (fictional)")
        nav = self.js("state.nav")
        self.hold("POST", "/action")
        self.br.click(f"{self.card(t['id'])} [data-act=start]")
        self.wait_held(1)
        self.js("__cw.forward(0)")  # server fact
        self.br.wait(f"document.querySelector(\"{self.card(t['id'])} [data-testid=ot-done]\")")
        self.assertEqual(self.js("state.nav"), nav)  # not redrawn
        self.assertEqual(self.js("document.querySelector('#ot-title').value"), "Unsent draft (fictional)")
        self.assertEqual(self.row(t["id"]), ("in_progress", 2))


    # ===== CW-PARALLEL-OFFICE-TASK-CONTINUITY-02 (amendment 1, OT11–OT18). Authored only, 0 executed.
    def fake_task(self, p, tid, version, events, status="in_progress"):
        return {"id": tid, "brand_id": self.A, "project_id": p, "version": version, "status": status, "events": events}

    def lose_add(self, p, title):
        self.office(p)
        self.fill_add(title)
        self.hold("POST", "/office/tasks")
        self.br.click("#ot-add")
        self.wait_held(1)

    # ----- OT11: still-attached controls of a superseded view send nothing (redraw held mid-way)
    def test_ot11_stale_attached_controls_send_nothing(self):
        p, _ = self.project("Office continuity stale view (fictional)")
        t = self.task(p, "Stale view task (fictional)")
        self.office(p)
        self.hold("POST", "/action")
        self.hold("GET", "/office")
        self.js("setTimeout(route, 0)")  # a redraw starts; its office read is held, so the old view stays attached
        self.wait_held(1)
        self.assertTrue(self.js(f"document.querySelector(\"{self.card(t['id'])} [data-act=start]\").isConnected"))
        self.br.click(f"{self.card(t['id'])} [data-act=start]")  # old view: must not send
        self.br.click("#ot-add")
        time.sleep(0.2)
        self.assertEqual(self.js("__cw.held.filter(x => x.method === 'POST').length"), 0)
        self.assertEqual(self.row(t["id"]), ("open", 1))

    # ----- OT12: a superseded check and an old retry never touch or create a newer attempt
    def test_ot12_superseded_check_and_old_retry(self):
        p, _ = self.project("Office continuity attempts (fictional)")
        self.lose_add(p, "First attempt (fictional)")
        self.js("__cw.lose(0)")  # injected loss, never sent
        self.br.wait("document.querySelector('[data-testid=ot-add-unknown]')")
        self.js("window.__oldRetry = document.querySelector('[data-testid=ot-add-retry]')")
        self.hold("GET", "/office")
        self.br.click("[data-testid=ot-add-check-btn]")
        self.wait_held(2)
        self.br.click("[data-testid=ot-add-ack]")
        self.br.click("[data-testid=ot-add-abandon]")  # explicit, acknowledged, while the check is still held
        self.br.wait("document.querySelector('[data-testid=ot-add-abandoned]')")
        self.setv("#ot-title", "Second attempt (fictional)")
        self.br.click("#ot-add")
        self.wait_held(3)
        self.assertNotEqual(self.body(2)["request_key"], self.body(0)["request_key"])
        self.js("__cw.forward(1)")  # server fact: the old check's answer arrives for an abandoned attempt
        time.sleep(0.2)
        self.assertEqual(self.add_state(), "sending")  # the newer attempt is untouched
        self.assertIsNone(self.js("document.querySelector('[data-testid=ot-add-check-result]')"))
        self.js("__oldRetry.click()")  # an old retry control: no new body, no new key, nothing sent
        time.sleep(0.2)
        self.assertEqual(self.js("__cw.held.length"), 3)
        self.js("__cw.forward(2)")
        self.br.wait("document.querySelectorAll('li[data-task]').length === 1")
        self.assertEqual(self.ntasks(p), 1)

    # ----- OT13: a legitimate replay after the task was edited is verified from the creation event
    def test_ot13_replay_after_edit_verified_by_creation_event(self):
        p, _ = self.project("Office continuity replay edit (fictional)")
        self.lose_add(p, "Replay task (fictional)")
        self.js("__cw.forward_lose(0)")  # real commit, injected loss
        self.br.wait("document.querySelector('[data-testid=ot-add-unknown]')")
        con = self.db()
        tid = con.execute("SELECT id FROM office_tasks WHERE project_id=?", (p,)).fetchone()[0]
        con.close()
        s, _ = self.call("PUT", f"{self.tb(p)}/{tid}", {"version": 1, "title": "Edited elsewhere (fictional)"})
        self.assertEqual(s, 200)  # server fact: current fields now differ from what was sent
        self.br.click("[data-testid=ot-add-retry]")
        self.wait_held(2)
        self.js("__cw.forward(1)")  # server fact: same key, same digest, replayed current task
        self.br.wait("document.querySelectorAll('li[data-task]').length === 1")
        self.assertEqual(self.ntasks(p), 1)

    # ----- OT13: a same-scope reply whose creation record has other inputs is unknown
    def test_ot13_same_scope_wrong_inputs_is_unknown(self):
        p, _ = self.project("Office continuity wrong inputs (fictional)")
        self.lose_add(p, "Inputs task (fictional)")
        sent = self.body(0)
        snap = {k: sent[k] for k in ("responsibility", "description", "depends_on", "deliverables")}
        snap.update(title=sent["title"].strip(), inputs=[{"kind": "brief"}], status="open")
        fake = self.fake_task(p, "ot_0123456789abcdef", 1, [{"version": 1, "action": "created", "from_status": None,
                                                              "to_status": "open", "detail": "", "snapshot": snap}], "open")
        self.js(f"__cw.fake(0, 201, {json.dumps(fake)})")  # injected, never sent
        self.br.wait("document.querySelector('[data-testid=ot-add-unknown]')")
        self.assertEqual(self.ntasks(p), 0)

    # ----- OT14: a reply with the right action but the wrong handoff note or references is unknown
    def test_ot14_wrong_handoff_snapshot_is_unknown(self):
        p, _ = self.project("Office continuity handoff snapshot (fictional)")
        t = self.task(p, "Snapshot task (fictional)")
        self.act(p, t["id"], "start", 1)
        self.office(p)
        c = self.card(t["id"])
        self.js(f"document.querySelector(\"{c} [data-testid=ot-handoff]\").open = true")
        self.js(f"document.querySelector(\"{c} [data-ref^='plan:']\").checked = true")
        self.setv(f"{c} [data-note]", "Fictional note")
        self.hold("POST", "/action")
        self.br.click(f"{c} [data-act=handoff]")
        self.wait_held(1)
        refs = self.body(0)["deliverables"]
        ev = {"version": 3, "action": "handed_off", "from_status": "in_progress", "to_status": "handed_off", "detail": "Fictional note",
              "snapshot": {"status": "handed_off", "review_note": "", "handoff": {"note": "A different note", "deliverables": refs}}}
        self.js(f"__cw.fake(0, 200, {json.dumps(self.fake_task(p, t['id'], 3, [ev], 'handed_off'))})")  # injected
        self.br.wait(f"document.querySelector(\"{c} [data-testid=ot-needs-check]\")")
        self.assertEqual(self.row(t["id"]), ("in_progress", 2))  # never sent

    # ----- OT14: an input reply with the right label but another value is unknown
    def test_ot14_wrong_input_value_is_unknown(self):
        p, _ = self.project("Office continuity input value (fictional)")
        t = self.task(p, "Input value task (fictional)", inputs=[{"kind": "info", "label": "Shoot date"}])
        self.office(p)
        c = self.card(t["id"])
        self.setv(f"{c} [data-info]", "Fictional Monday")
        self.hold("POST", "/input")
        self.br.click(f"{c} [data-provide]")
        self.wait_held(1)
        ev = {"version": 2, "action": "input_provided", "from_status": "open", "to_status": "open", "detail": "Shoot date: provided",
              "snapshot": {"status": "open", "inputs": [{"kind": "info", "label": "Shoot date", "value": "Fictional Tuesday"}]}}
        self.js(f"__cw.fake(0, 200, {json.dumps(self.fake_task(p, t['id'], 2, [ev], 'open'))})")  # injected
        self.br.wait(f"document.querySelector(\"{c} [data-testid=ot-needs-check]\")")
        self.assertEqual(self.row(t["id"]), ("open", 1))

    # ----- OT15: a 404 after a real commit, and a 400 without the server's error body, are unknown, not refused
    def test_ot15_404_after_commit_and_foreign_400_unknown(self):
        p, _ = self.project("Office continuity 404 (fictional)")
        t1 = self.task(p, "Commit then 404 (fictional)")
        t2 = self.task(p, "Foreign 400 (fictional)")
        self.office(p)
        self.hold("POST", "/action")
        self.br.click(f"{self.card(t1['id'])} [data-act=start]")
        self.wait_held(1)
        self.js("__cw.forward_fake(0, 404, { error: 'task not found (injected)' })")  # real commit, injected answer
        self.br.wait(f"document.querySelector(\"{self.card(t1['id'])} [data-testid=ot-needs-check]\")")
        self.assertEqual(self.row(t1["id"]), ("in_progress", 2))
        self.br.click(f"{self.card(t2['id'])} [data-act=start]")
        self.wait_held(2)
        self.js("__cw.fake(1, 400, { message: 'not this server (injected)' })")  # injected, never sent
        self.br.wait(f"document.querySelector(\"{self.card(t2['id'])} [data-testid=ot-needs-check]\")")
        self.assertEqual(self.op_state(t2["id"]), "check")

    # ----- OT16: a foreign or malformed check reply is not shown as current facts
    def test_ot16_foreign_check_reply_kept_unresolved(self):
        p, _ = self.project("Office continuity foreign check (fictional)")
        t = self.task(p, "Foreign check task (fictional)")
        self.office(p)
        c = self.card(t["id"])
        self.hold("POST", "/action")
        self.br.click(f"{c} [data-act=start]")
        self.wait_held(1)
        self.js("__cw.lose(0)")  # injected loss, never sent
        self.br.wait(f"document.querySelector(\"{c} [data-testid=ot-needs-check]\")")
        self.hold("GET", f"/office/tasks/{t['id']}")
        self.br.click(f"{c} [data-testid=ot-check]")
        self.wait_held(2)
        foreign = {**self.fake_task(p, t["id"], 2, [{"version": 2, "action": "started"}]), "brand_id": "br_0000000000000000"}
        self.js(f"__cw.fake(1, 200, {json.dumps(foreign)})")  # injected
        time.sleep(0.2)
        self.assertIsNone(self.js(f"document.querySelector(\"{c} [data-testid=ot-current]\")"))
        self.assertTrue(self.js(f"!!document.querySelector(\"{c} [data-testid=ot-needs-check]\")"))
        self.assertEqual(self.row(t["id"]), ("open", 1))

    # ----- OT17: a manual redraw neither discards an unknown change silently nor runs while another is sending
    def test_ot17_manual_redraw_with_unknown_and_sending(self):
        p, _ = self.project("Office continuity redraw (fictional)")
        a = self.task(p, "Unknown change (fictional)")
        b = self.task(p, "Known change (fictional)")
        c3 = self.task(p, "Sending change (fictional)")
        self.office(p)
        self.hold("POST", "/action")
        self.br.click(f"{self.card(a['id'])} [data-act=start]")
        self.wait_held(1)
        self.js("__cw.lose(0)")  # injected loss: card A unknown
        self.br.wait(f"document.querySelector(\"{self.card(a['id'])} [data-testid=ot-needs-check]\")")
        self.br.click(f"{self.card(b['id'])} [data-act=start]")
        self.wait_held(2)
        self.js("__cw.forward(1)")  # server fact: card B known success, not redrawn because A is unknown
        self.br.wait(f"document.querySelector(\"{self.card(b['id'])} [data-testid=ot-done]\")")
        self.br.click(f"{self.card(c3['id'])} [data-act=start]")
        self.wait_held(3)  # card C still sending
        nav = self.js("state.nav")
        self.br.click(f"{self.card(b['id'])} [data-testid=ot-show-updated]")
        self.br.wait(f"document.querySelector(\"{self.card(b['id'])} [data-testid=ot-redraw-wait]\")")
        self.assertEqual(self.js("state.nav"), nav)
        self.js("__cw.forward(2)")  # server fact: card C known success
        self.br.wait(f"document.querySelector(\"{self.card(c3['id'])} [data-testid=ot-done]\")")
        self.br.click(f"{self.card(b['id'])} [data-testid=ot-show-updated]")
        self.br.wait(f"document.querySelector(\"{self.card(b['id'])} [data-testid=ot-redraw-risk]\")")
        self.assertEqual(self.js(f"document.querySelector(\"{self.card(b['id'])} [data-testid=ot-redraw-risk]\").dataset.unknown"), "1")
        self.assertEqual(self.js("state.nav"), nav)  # nothing redrawn without acknowledgement
        self.br.click(f"{self.card(b['id'])} [data-testid=ot-redraw-ack]")
        self.br.click(f"{self.card(b['id'])} [data-testid=ot-redraw-confirm]")
        self.br.wait(f"state.nav > {nav} && document.querySelector(\"{self.card(b['id'])}\") && document.querySelector(\"{self.card(b['id'])}\").dataset.status === 'in_progress'")
        self.assertEqual(self.row(a["id"]), ("open", 1))  # A was never sent; its outcome was never claimed

    # ----- OT17/OT18 limit: a known success whose redraw fails leaves only inert old controls (router limit)
    def test_ot17_known_success_then_failed_redraw(self):
        p, _ = self.project("Office continuity failed redraw (fictional)")
        t = self.task(p, "Failed redraw task (fictional)")
        self.office(p)
        self.setv("#ot-title", "Unsent draft (fictional)")
        self.hold("POST", "/action")
        self.br.click(f"{self.card(t['id'])} [data-act=start]")
        self.wait_held(1)
        self.js("__cw.forward(0)")  # server fact
        self.br.wait(f"document.querySelector(\"{self.card(t['id'])} [data-testid=ot-done]\")")
        self.setv("#ot-title", "")
        self.hold("GET", "/office")
        nav = self.js("state.nav")
        self.br.click(f"{self.card(t['id'])} [data-testid=ot-show-updated]")
        self.wait_held(2)
        self.js("__cw.fake(1, 500, { error: 'read failed (injected)' })")
        self.br.wait(f"state.nav > {nav}")
        time.sleep(0.2)
        self.assertEqual(self.row(t["id"]), ("in_progress", 2))  # server fact
        nav2 = self.js("state.nav")
        self.js("(b => b && b.click())(document.querySelector('[data-testid=ot-show-updated]'))")  # any old control is inert
        time.sleep(0.2)
        self.assertEqual(self.js("state.nav"), nav2)

    # ----- OT18: a changed responsibility alone is an unsent draft
    def test_ot18_responsibility_only_draft_kept(self):
        p, _ = self.project("Office continuity responsibility draft (fictional)")
        t = self.task(p, "Responsibility draft task (fictional)")
        self.office(p)
        self.js("(s => { s.selectedIndex = s.options.length - 1; s.dispatchEvent(new Event('change')); })(document.querySelector('#ot-resp'))")
        chosen = self.js("document.querySelector('#ot-resp').value")
        nav = self.js("state.nav")
        self.hold("POST", "/action")
        self.br.click(f"{self.card(t['id'])} [data-act=start]")
        self.wait_held(1)
        self.js("__cw.forward(0)")  # server fact
        self.br.wait(f"document.querySelector(\"{self.card(t['id'])} [data-testid=ot-done]\")")
        self.assertEqual(self.js("state.nav"), nav)
        self.assertEqual(self.js("document.querySelector('#ot-resp').value"), chosen)

if __name__ == "__main__":
    unittest.main()
