"""CW-PARALLEL-WORKSPACE-IDENTITY-CONTINUITY-01 (docs/WIC01_ACCEPTANCE.md WI1-WI14). AUTHORED, NOT EXECUTED.

Headless Chrome via tests/cdp.py on a fresh temporary server (fictional workspaces only). Two kinds of evidence are kept apart:
- REAL PRODUCER: the request reaches the actual server; outcomes are read back through the API (rows, versions, revisions).
- SIMULATED: a response is fabricated or a request is held/failed with the DevTools Fetch domain (labelled `simulated`).
No shared harness file is changed. Every wait is bounded (cdp default 30 s; explicit pumps are short and labelled).
"""
import base64
import json
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

DLG = "dialog[open][data-testid=ws-dialog]"
LOG = ("(() => { if (window.__wiLog) return; window.__wiLog = []; const f = window.fetch;"
       " window.fetch = function (u, o) { window.__wiLog.push([(o && o.method) || 'GET', String(u)]); return f.apply(this, arguments); }; })()")


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class WorkspaceIdentity(unittest.TestCase):
    def setUp(self):  # a separate fixture per test: no cleanup needed between cases
        self.tmp = tempfile.mkdtemp(prefix="cw-wic01-")
        self.server = Server(self.tmp)
        self.c = Client(self.server)
        self.c.login()
        self.br = Browser()
        self.br.navigate(new_link(self.tmp))
        self.br.wait("document.querySelector('#nav a') && document.querySelector('#ws-create')")
        self.br.eval(LOG)

    def tearDown(self):
        try:
            self.br.send("Fetch.disable")
        except Exception:
            pass
        self.br.close()
        self.server.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---------------------------------------------------------------- helpers
    def js(self, expr):
        return self.br.eval(expr)

    def brands(self):
        return self.c.call("GET", "/api/brands")[1]["brands"]

    def log(self):
        return [tuple(x) for x in json.loads(self.js("JSON.stringify(window.__wiLog || [])"))]

    def reset_log(self):
        self.js("window.__wiLog = []")

    def status(self):
        return self.js(f"(document.querySelector('{DLG}') || {{innerText: ''}}).innerText")

    def open_create(self, name, colour=None, icon=None):
        self.br.click("#ws-create")
        self.br.wait(f"document.querySelector('{DLG} #ws-name-input')")
        self.br.type_into("#ws-name-input", name)
        if colour:
            self.br.click(f"{DLG} .swatch[data-color='{colour}']")
        if icon:
            self.br.click(f"{DLG} .icon-opt[data-icon='{icon}']")

    def create_real(self, name, colour="#2E7D5B", icon="leaf"):
        n = len(self.brands())
        self.open_create(name, colour, icon)
        self.br.click("#dialog-confirm")
        self.br.wait(f"!document.querySelector('{DLG}') && document.querySelectorAll('.ws-tile[data-ws]').length === {n + 1}"
                     f" && document.querySelector('[data-testid=ws-name]') && document.querySelector('[data-testid=ws-name]').textContent === {json.dumps(name)}")
        self.br.wait_route(self.js("location.hash"))
        return self.js("document.body.dataset.workspace")

    def intercept(self, pattern, method):
        self.br.events.clear()
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": pattern, "requestStage": "Request"}]})
        t0 = time.time()
        while time.time() - t0 < 10:
            self.br.pump(0.1)
            for e in self.br.events:
                if e.get("method") == "Fetch.requestPaused" and e["params"]["request"]["method"] == method:
                    return e["params"]["requestId"]
        self.fail(f"{method} {pattern} was not intercepted")

    def fulfil(self, rid, status, body):  # simulated reply
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.br.send("Fetch.fulfillRequest", {"requestId": rid, "responseCode": status,
                                              "responseHeaders": [{"name": "Content-Type", "value": "application/json"}],
                                              "body": base64.b64encode(raw).decode()})
        self.br.send("Fetch.disable")

    def settle(self, expr):  # bounded wait for the dialog's settled state
        self.br.wait(expr, timeout=10)

    # ---------------------------------------------------------------- REAL PRODUCER: create, edit, no-op, independence (WI1, WI6, WI8, WI9, WI12, WI13)
    def test_real_create_and_edit_two_independent_workspaces(self):
        a = self.create_real("Ceramics Studio (fictional)", "#B5523B", "bag")
        b = self.create_real("Cycling Club (fictional)", "#1F7A8C", "bolt")
        rows = {x["id"]: x for x in self.brands()}
        self.assertEqual(len(rows), 2)
        self.assertEqual((rows[a]["name"], rows[a]["ws_color"], rows[a]["ws_icon"], rows[a]["version"]), ("Ceramics Studio (fictional)", "#B5523B", "bag", 1))
        self.assertEqual(self.js("document.body.dataset.workspace"), b)
        posts = [x for x in self.log() if x[0] == "POST"]
        self.assertEqual(posts, [("POST", "/api/brands"), ("POST", "/api/brands")])  # one POST per creation
        # edit: only identity fields and the frozen version; one PUT; one revision
        self.reset_log()
        self.br.click("#ws-edit")
        self.br.wait(f"document.querySelector('{DLG} #ws-name-input')")
        self.br.type_into("#ws-name-input", "Cycling Club North (fictional)")
        self.br.click(f"{DLG} .icon-opt[data-icon='globe']")
        self.br.click("#dialog-confirm")
        self.br.wait(f"!document.querySelector('{DLG}') && document.querySelector('[data-testid=ws-name]').textContent === 'Cycling Club North (fictional)'")
        got = self.c.call("GET", f"/api/brands/{b}")[1]
        self.assertEqual((got["name"], got["ws_icon"], got["ws_color"], got["version"]), ("Cycling Club North (fictional)", "globe", "#1F7A8C", 2))
        revs = self.c.call("GET", f"/api/brands/{b}/revisions")[1]["revisions"]
        self.assertEqual([sorted(r["changed_fields"]) for r in revs], [["name", "ws_icon"]])
        self.assertEqual([x for x in self.log() if x[0] == "PUT" and x[1].startswith("/api/brands/")], [("PUT", f"/api/brands/{b}")])
        self.assertEqual(self.c.call("GET", f"/api/brands/{a}")[1]["version"], 1)  # the other workspace is untouched
        # no-op: no request, explicit notice
        self.reset_log()
        self.br.click("#ws-edit")
        self.br.wait(f"document.querySelector('{DLG} #ws-name-input')")
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}').innerText.includes('Nothing changed')")
        self.assertEqual([x for x in self.log() if x[0] == "PUT" and x[1].startswith("/api/brands/")], [])
        self.assertEqual(self.c.call("GET", f"/api/brands/{b}")[1]["version"], 2)

    # ---------------------------------------------------------------- REAL PRODUCER: invalid typed hex never falls back (WI2)
    def test_invalid_hex_blocks_mutation_and_shows_no_previous_colour(self):
        self.open_create("Hex Check (fictional)", "#7A4E9E", "spark")
        self.br.type_into("#ws-color-input", "#12")
        self.assertEqual(self.js("document.querySelector('#ws-color-input').getAttribute('aria-invalid')"), "true")
        self.assertEqual(self.js(f"document.querySelectorAll('{DLG} .swatch[aria-pressed=true]').length"), 0)
        self.assertEqual(self.js(f"document.querySelector('{DLG} .ws-preview .ws-tile').style.backgroundColor"), "")
        self.reset_log()
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}').innerText.includes('Nothing was sent')")
        self.assertEqual(self.log(), [])
        self.assertEqual(self.brands(), [])
        self.assertEqual(self.js("document.querySelector('#ws-name-input').value"), "Hex Check (fictional)")  # draft kept
        self.br.click(f"{DLG} .swatch[data-color='#3D5A80']")  # the swatch picker repairs it
        self.br.click("#dialog-confirm")
        self.br.wait(f"!document.querySelector('{DLG}')")
        self.assertEqual([x["ws_color"] for x in self.brands()], ["#3D5A80"])

    def test_blank_name_and_real_validation_refusal(self):
        self.open_create("   ")
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}').innerText.includes('Name must not be empty')")
        self.assertEqual(self.brands(), [])
        # A programmatic over-length value (121 code points) is refused locally; nothing reaches the producer.
        self.js("document.querySelector('#ws-name-input').value = '\\u{1F600}'.repeat(121)")
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}').innerText.includes('exceeds 120')")  # caught locally (code points), nothing sent
        self.assertEqual(self.brands(), [])

    # ---------------------------------------------------------------- SIMULATED: pending freeze and double confirm (WI5)
    def test_pending_freezes_and_double_confirm_sends_once(self):
        self.open_create("Pending Check (fictional)", "#C08A1E", "quote")
        self.reset_log()
        self.br.click("#dialog-confirm")
        rid = self.intercept("*/api/brands", "POST")  # simulated hold of a real request
        self.assertTrue(self.js(f"document.querySelector('{DLG} #ws-name-input').disabled && document.querySelector('#dialog-cancel').disabled"
                                " && document.querySelector('#dialog-confirm').disabled"))
        self.js("document.querySelector('#dialog-confirm').click(); document.querySelector('#dialog-confirm').dispatchEvent(new Event('click'))")
        self.js(f"document.querySelector('{DLG}').dispatchEvent(new Event('cancel', {{cancelable: true}}))")
        self.br.pump(0.5)
        self.assertEqual([x for x in self.log() if x[0] == "POST"], [("POST", "/api/brands")])
        self.br.send("Fetch.continueRequest", {"requestId": rid})
        self.br.send("Fetch.disable")
        self.br.wait(f"!document.querySelector('{DLG}') && document.querySelectorAll('.ws-tile[data-ws]').length === 1")
        self.assertEqual(len(self.brands()), 1)  # REAL PRODUCER row count

    # ---------------------------------------------------------------- SIMULATED: unknown create outcome, no retry (WI6, WI7)
    def _unknown_create(self, status, body, name):
        self.open_create(name, "#4F5D2F", "camera")
        self.br.click("#dialog-confirm")
        rid = self.intercept("*/api/brands", "POST")
        self.fulfil(rid, status, body)  # simulated: the real server never sees this POST
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'unknown'")
        self.assertIn("Outcome unknown", self.status())
        self.assertTrue(self.js("document.querySelector('#dialog-confirm').disabled"))
        self.reset_log()
        self.js("document.querySelector('#dialog-confirm').disabled = false; document.querySelector('#dialog-confirm').click()")
        self.br.pump(0.3)
        self.assertEqual([x for x in self.log() if x[0] == "POST"], [])  # no second POST even when forced
        self.assertEqual(self.js("document.querySelector('#ws-name-input').value"), name)
        self.assertEqual(self.js("document.body.dataset.workspace"), "")  # nothing guessed or opened

    def test_unknown_create_malformed_receipt(self):
        self._unknown_create(201, {"id": "br_zz", "name": "x"}, "Malformed Receipt (fictional)")

    def test_unknown_create_contradictory_receipt(self):
        self._unknown_create(201, {"id": "br_0123456789abcdef", "version": 2, "name": "Other (fictional)", "ws_color": "#4F5D2F",
                                   "ws_icon": "camera", "created_at": "2026-12-22T00:00:00Z", "updated_at": "2026-12-22T00:00:00Z"},
                             "Contradictory Receipt (fictional)")

    def test_unknown_create_broken_json(self):
        self._unknown_create(201, b"{not json", "Broken Json (fictional)")

    def test_unknown_create_server_error(self):
        self._unknown_create(502, {"error": "bad gateway (simulated)"}, "Gateway Fault (fictional)")

    # ---------------------------------------------------------------- REAL PRODUCER: cap refusal is definite (WI7)
    def test_cap_refusal_keeps_draft(self):
        for i in range(200):  # setup through the API (labelled): reach the producer's 200 cap
            assert self.c.call("POST", "/api/brands", {"name": f"Cap {i} (fictional)"})[0] == 201
        self.js("state.maxWs = 1000; renderRail()")  # setup: lift the rail's disabled state so the producer itself refuses
        self.open_create("Over Cap (fictional)")
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}').innerText.includes('Not created')")
        self.assertFalse(self.js("document.querySelector('#dialog-confirm').disabled"))
        self.assertEqual(len(self.brands()), 200)

    # ---------------------------------------------------------------- REAL PRODUCER + held reply: unsaved work is not discarded (WI8)
    def test_create_with_unsaved_work_does_not_switch(self):
        a = self.create_real("Dirty Home (fictional)")
        self.br.click("a[data-cap=partner]")
        self.br.wait("document.querySelector('#brief-objective')")
        self.br.type_into("#brief-objective", "Unsaved objective (fictional).")
        self.open_create("Second Desk (fictional)", "#A23B6B", "person")
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'created'")
        self.assertIn("unsaved work", self.status())
        self.assertEqual(self.js("document.body.dataset.workspace"), a)
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), "Unsaved objective (fictional).")
        self.assertEqual(len(self.brands()), 2)
        self.br.click("#wi-open-created")  # explicit continuation goes through the existing guard
        self.br.wait("document.querySelector('dialog[open] [data-testid=unsaved-warning]')")
        self.br.click("#dialog-cancel")  # Stay
        self.br.wait("!document.querySelector('dialog[open]')")
        self.assertEqual(self.js("document.body.dataset.workspace"), a)
        self.assertEqual(self.js("document.querySelector('#brief-objective').value"), "Unsaved objective (fictional).")

    # ---------------------------------------------------------------- SIMULATED hold: stale edit GET across switch (WI4)
    def test_stale_edit_open_across_switch(self):
        a = self.create_real("Stale Open A (fictional)")
        b = self.create_real("Stale Open B (fictional)", "#5B5F66", "chart")
        self.br.click(f"[data-ws='{a}']")
        self.br.wait(f"document.body.dataset.workspace === '{a}' && document.querySelector('#main .page-head h1')")
        self.br.click("#ws-edit")
        rid = self.intercept(f"*/api/brands/{a}", "GET")
        self.br.click(f"[data-ws='{b}']")
        self.br.wait(f"document.body.dataset.workspace === '{b}'")
        self.br.wait_route(self.js("location.hash"))
        self.br.send("Fetch.continueRequest", {"requestId": rid})
        self.br.send("Fetch.disable")
        self.br.pump(1.0)  # bounded settlement of the released GET
        self.assertIsNone(self.js(f"document.querySelector('{DLG}')"))
        self.assertEqual(self.js("document.body.dataset.workspace"), b)

    # ---------------------------------------------------------------- SIMULATED: malformed existing identity (WI3)
    def test_malformed_edit_read_is_not_editable(self):
        a = self.create_real("Malformed Read (fictional)")
        self.br.click("#ws-edit")
        rid = self.intercept(f"*/api/brands/{a}", "GET")
        self.fulfil(rid, 200, {"id": a, "version": 1, "name": "Malformed Read (fictional)", "ws_color": "#12", "ws_icon": "leaf",
                               "created_at": "x", "updated_at": "x"})
        self.br.wait(f"document.querySelector('{DLG} [data-testid=wi-unreadable]')")
        self.assertIsNone(self.js(f"document.querySelector('{DLG} #ws-name-input')"))
        self.assertTrue(self.js("document.querySelector('#dialog-confirm').disabled"))

    # ---------------------------------------------------------------- REAL PRODUCER: conflict and read-only comparison (WI11)
    def test_conflict_keeps_draft_and_compares(self):
        a = self.create_real("Conflict Base (fictional)", "#3D5A80", "spark")
        self.br.click("#ws-edit")
        self.br.wait(f"document.querySelector('{DLG} #ws-name-input')")
        assert self.c.call("PUT", f"/api/brands/{a}", {"version": 1, "name": "Changed Elsewhere (fictional)"})[0] == 200  # setup: concurrent edit
        self.br.type_into("#ws-name-input", "My Draft Name (fictional)")
        self.reset_log()
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}').dataset.wiOutcome === 'conflict'")
        self.assertTrue(self.js("document.querySelector('#dialog-confirm').disabled"))
        self.assertEqual(self.js("document.querySelector('#ws-name-input').value"), "My Draft Name (fictional)")
        self.br.click("#wi-compare")
        self.br.wait(f"document.querySelector('{DLG} [data-testid=wi-compare]')")
        cells = self.js(f"Array.from(document.querySelectorAll('{DLG} [data-testid=wi-compare] tr[data-field=name] td')).map(t => t.textContent).join('|')")
        self.assertEqual(cells, "Conflict Base (fictional)|Changed Elsewhere (fictional)|My Draft Name (fictional)")
        self.assertEqual([x[0] for x in self.log() if x[1].startswith(f"/api/brands/{a}")], ["PUT", "GET"])
        got = self.c.call("GET", f"/api/brands/{a}")[1]
        self.assertEqual((got["name"], got["version"]), ("Changed Elsewhere (fictional)", 2))  # nothing overwritten

    # ---------------------------------------------------------------- SIMULATED: contradictory edit receipt (WI10)
    def test_contradictory_edit_receipt_is_not_claimed(self):
        a = self.create_real("Receipt Check (fictional)", "#1C1B18", "monogram")
        self.br.click("#ws-edit")
        self.br.wait(f"document.querySelector('{DLG} #ws-name-input')")
        self.br.click(f"{DLG} .icon-opt[data-icon='leaf']")
        self.br.click("#dialog-confirm")
        rid = self.intercept(f"*/api/brands/{a}", "PUT")
        self.fulfil(rid, 200, {"brand": {**self.c.call("GET", f"/api/brands/{a}")[1], "version": 3, "ws_icon": "leaf"},
                               "changed_fields": ["ws_icon", "ws_icon"]})  # simulated: never reaches the producer
        self.settle(f"document.querySelector('{DLG}').dataset.wiOutcome === 'unknown'")
        self.assertIn("Saved state uncertain", self.status())
        self.assertNotEqual(self.js("document.querySelector('[data-testid=ws-name]').textContent"), "")
        self.assertEqual(self.c.call("GET", f"/api/brands/{a}")[1]["version"], 1)  # REAL PRODUCER unchanged

    # ---------------------------------------------------------------- SIMULATED hold: committed edit reply after a hash change (WI12)
    def test_edit_reply_after_navigation_does_not_redraw(self):
        a = self.create_real("Late Save (fictional)")
        self.br.click("#ws-edit")
        self.br.wait(f"document.querySelector('{DLG} #ws-name-input')")
        self.br.type_into("#ws-name-input", "Late Save Renamed (fictional)")
        self.br.click("#dialog-confirm")
        rid = self.intercept(f"*/api/brands/{a}", "PUT")
        self.js("location.hash = '#/projects'")
        self.br.wait_route("#/projects")
        hash_now = self.js("location.hash")
        self.br.send("Fetch.continueRequest", {"requestId": rid})  # the REAL PRODUCER commits
        self.br.send("Fetch.disable")
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'saved'")
        self.assertIn("page changed meanwhile", self.status())
        self.assertEqual(self.js("location.hash"), hash_now)
        self.assertEqual(self.c.call("GET", f"/api/brands/{a}")[1]["version"], 2)


if __name__ == "__main__":
    unittest.main()
