"""CW-PARALLEL-WORKSPACE-IDENTITY-CONTINUITY-02 (docs/WIC01_ACCEPTANCE.md amendment 1, WA1-WA10). AUTHORED, NOT EXECUTED.

Evidence kinds are kept apart and labelled per test:
- REAL PRODUCER: the request reaches the actual server; outcomes are proved independently through the API (rows, versions, revisions).
- RESPONSE-STAGE: the real producer has committed; the DevTools Fetch domain then holds, alters or drops only the reply (after-commit fault).
- REQUEST-MODIFIED: the request body is altered before it reaches the real producer, which then refuses it (genuine pre-commit refusal).
- SIMULATED: a reply is fabricated without reaching the producer (shape-only; never producer proof).
Fetch is armed BEFORE the initiating action and stays enabled until the paused request is released. Separate fixture per test.
No shared harness file is changed. All waits are bounded. Original WIC01 tests are kept; superseded assertions are listed in the doc.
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
class WorkspaceIdentityCorrection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="cw-wic02-")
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

    def reqs(self, method, prefix):
        return [x for x in json.loads(self.js("JSON.stringify(window.__wiLog || [])")) if x[0] == method and x[1] == prefix]

    def reset_log(self):
        self.js("window.__wiLog = []")

    def dlg(self, prop):
        return self.js(f"(document.querySelector('{DLG}') || {{dataset: {{}}, innerText: ''}}).{prop}")

    def settle(self, expr):
        self.br.wait(expr, timeout=10)

    def arm(self, pattern, stage):  # armed before the action that sends the request
        self.br.events.clear()
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": pattern, "requestStage": stage}]})

    def paused(self, method, n=1, timeout=10):
        ids, t0 = [], time.time()
        while time.time() - t0 < timeout and len(ids) < n:
            self.br.pump(0.1)
            for e in self.br.events:
                p = e.get("params", {})
                if e.get("method") == "Fetch.requestPaused" and p["request"]["method"] == method and p["requestId"] not in [i for i, _ in ids]:
                    ids.append((p["requestId"], p))
        self.assertEqual(len(ids), n, f"{method} not paused {n} time(s)")
        return ids

    def body_of(self, rid):
        r = self.br.send("Fetch.getResponseBody", {"requestId": rid})
        return json.loads(base64.b64decode(r["body"]) if r.get("base64Encoded") else r["body"])

    def fulfil(self, rid, status, body):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.br.send("Fetch.fulfillRequest", {"requestId": rid, "responseCode": status,
                                              "responseHeaders": [{"name": "Content-Type", "value": "application/json"}],
                                              "body": base64.b64encode(raw).decode()})

    def release(self):
        self.br.send("Fetch.disable")

    def open_create(self, name, colour="#2E7D5B", icon="leaf"):
        self.br.click("#ws-create")
        self.br.wait(f"document.querySelector('{DLG} #ws-name-input')")
        self.br.type_into("#ws-name-input", name)
        self.br.click(f"{DLG} .swatch[data-color='{colour}']")
        self.br.click(f"{DLG} .icon-opt[data-icon='{icon}']")

    def create_real(self, name, colour="#2E7D5B", icon="leaf"):
        n = len(self.brands())
        self.open_create(name, colour, icon)
        self.br.click("#dialog-confirm")
        self.br.wait(f"!document.querySelector('{DLG}') && document.querySelectorAll('.ws-tile[data-ws]').length === {n + 1}")
        self.br.wait_route(self.js("location.hash"))
        self.assertEqual(len(self.brands()), n + 1)
        return self.js("document.body.dataset.workspace")

    def open_edit(self):
        self.br.click("#ws-edit")
        self.br.wait(f"document.querySelector('{DLG} #ws-name-input')")

    # ---------------------------------------------------------------- REAL PRODUCER: definite success, exact requests (WA5, WA6)
    def test_real_create_success_one_post_one_refresh_then_switch(self):
        self.reset_log()
        a = self.create_real("Pottery Desk (fictional)", "#B5523B", "bag")
        self.assertEqual(len(self.reqs("POST", "/api/brands")), 1)
        self.assertEqual(len(self.reqs("GET", "/api/brands")), 1)  # the scoped refresh only; brands(true) not used
        row = self.c.call("GET", f"/api/brands/{a}")[1]
        self.assertEqual((row["name"], row["ws_color"], row["ws_icon"], row["version"]), ("Pottery Desk (fictional)", "#B5523B", "bag", 1))
        self.assertTrue(self.js(f"state.brands.some(b => b.id === '{a}' && b.name === 'Pottery Desk (fictional)')"))

    # ---------------------------------------------------------------- RESPONSE-STAGE: committed, reply lost; no retry (WA3, WA7)
    def test_create_after_commit_delivery_fault_is_unknown_and_never_resent(self):
        self.open_create("Lost Reply (fictional)")
        self.reset_log()
        self.arm("*/api/brands", "Response")
        self.br.click("#dialog-confirm")
        (rid, p), = self.paused("POST")
        self.assertEqual(p.get("responseStatusCode"), 201)  # the real producer committed
        self.br.send("Fetch.failRequest", {"requestId": rid, "errorReason": "ConnectionReset"})
        self.release()
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'unknown'")
        self.assertIn("may or may not", self.dlg("innerText"))
        self.assertNotIn("not created", self.dlg("innerText").lower())
        self.assertTrue(self.js("document.querySelector('#dialog-confirm').disabled"))
        self.js("document.querySelector('#dialog-confirm').disabled = false; document.querySelector('#dialog-confirm').click()")  # programmatic repeat
        self.settle(f"document.querySelector('{DLG}').innerText.includes('will not send again')")
        self.assertEqual(len(self.reqs("POST", "/api/brands")), 1)
        self.assertEqual(len(self.reqs("GET", "/api/brands")), 0)  # no refresh claimed
        self.assertEqual([b["name"] for b in self.brands()], ["Lost Reply (fictional)"])  # independent producer proof: exactly one row

    # ---------------------------------------------------------------- RESPONSE-STAGE: committed edit, reply lost; truthful compare (WA7, WA9)
    def test_edit_after_commit_fault_uncertain_and_compare_labels(self):
        a = self.create_real("Uncertain Edit (fictional)", "#3D5A80", "spark")
        self.open_edit()
        self.br.type_into("#ws-name-input", "Uncertain Edit Two (fictional)")
        self.reset_log()
        self.arm(f"*/api/brands/{a}", "Response")
        self.br.click("#dialog-confirm")
        (rid, p), = self.paused("PUT")
        self.assertEqual(p.get("responseStatusCode"), 200)
        self.br.send("Fetch.failRequest", {"requestId": rid, "errorReason": "ConnectionReset"})
        self.release()
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'unknown'")
        self.assertTrue(self.js("document.querySelector('#ws-name-input').disabled"))  # attempted-only view, frozen
        self.assertFalse(self.js("document.querySelector('#dialog-cancel').disabled"))
        self.br.click("#wi-compare")
        self.br.wait(f"document.querySelector('{DLG} [data-testid=wi-compare]')")
        head = self.js(f"document.querySelector('{DLG} [data-testid=wi-compare] tr').innerText")
        self.assertIn("Attempted (outcome uncertain)", head)
        self.assertNotIn("not saved", head)
        cells = self.js(f"Array.from(document.querySelectorAll('{DLG} [data-testid=wi-compare] tr[data-field=name] td')).map(t => t.textContent).join('|')")
        self.assertEqual(cells, "Uncertain Edit (fictional)|Uncertain Edit Two (fictional)|Uncertain Edit Two (fictional)")
        self.assertEqual(len(self.reqs("PUT", f"/api/brands/{a}")), 1)
        self.assertEqual(self.c.call("GET", f"/api/brands/{a}")[1]["version"], 2)  # producer proof

    # ---------------------------------------------------------------- REQUEST-MODIFIED: genuine pre-commit refusal allows a new attempt (WA3)
    def test_real_precommit_400_keeps_draft_and_allows_new_attempt(self):
        self.open_create("Refused Once (fictional)")
        self.arm("*/api/brands", "Request")
        self.br.click("#dialog-confirm")
        (rid, p), = self.paused("POST")
        bad = json.dumps({**json.loads(p["request"]["postData"]), "ws_icon": "not-an-icon"})
        self.br.send("Fetch.continueRequest", {"requestId": rid, "postData": base64.b64encode(bad.encode()).decode()})
        self.release()
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').innerText.includes('Not created')")
        self.assertEqual(self.brands(), [])  # the producer wrote nothing
        self.assertEqual(self.js("document.querySelector('#ws-name-input').value"), "Refused Once (fictional)")
        self.assertFalse(self.js("document.querySelector('#dialog-confirm').disabled"))
        self.br.click("#dialog-confirm")  # a new, unmodified attempt
        self.br.wait(f"!document.querySelector('{DLG}')")
        self.assertEqual([b["name"] for b in self.brands()], ["Refused Once (fictional)"])

    # ---------------------------------------------------------------- REAL PRODUCER: 409 conflict is terminal; compare (WA3, WA9)
    def test_real_conflict_terminal_frozen_and_compare(self):
        a = self.create_real("Conflict Base (fictional)", "#3D5A80", "spark")
        self.open_edit()
        assert self.c.call("PUT", f"/api/brands/{a}", {"version": 1, "name": "Changed Elsewhere (fictional)"})[0] == 200  # setup: concurrent edit
        self.br.type_into("#ws-name-input", "My Draft (fictional)")
        self.reset_log()
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'conflict'")
        self.assertTrue(self.js("document.querySelector('#dialog-confirm').disabled"))
        self.assertTrue(self.js("document.querySelector('#ws-name-input').disabled"))
        self.assertEqual(self.js("document.querySelector('#ws-name-input').value"), "My Draft (fictional)")
        self.br.click("#wi-compare")
        self.br.wait(f"document.querySelector('{DLG} [data-testid=wi-compare]')")
        self.assertIn("Attempted (refused — not saved)", self.js(f"document.querySelector('{DLG} [data-testid=wi-compare] tr').innerText"))
        cells = self.js(f"Array.from(document.querySelectorAll('{DLG} [data-testid=wi-compare] tr[data-field=name] td')).map(t => t.textContent).join('|')")
        self.assertEqual(cells, "Conflict Base (fictional)|Changed Elsewhere (fictional)|My Draft (fictional)")
        self.assertEqual([x[0] for x in json.loads(self.js("JSON.stringify(window.__wiLog)")) if x[1] == f"/api/brands/{a}"], ["PUT", "GET"])
        got = self.c.call("GET", f"/api/brands/{a}")[1]
        self.assertEqual((got["name"], got["version"]), ("Changed Elsewhere (fictional)", 2))

    # ---------------------------------------------------------------- SIMULATED compare row: older/contradictory current is not used (WA9)
    def test_compare_rejects_contradictory_current(self):
        a = self.create_real("Contra (fictional)")
        self.open_edit()
        assert self.c.call("PUT", f"/api/brands/{a}", {"version": 1, "name": "Elsewhere (fictional)"})[0] == 200
        self.br.type_into("#ws-name-input", "Mine (fictional)")
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'conflict'")
        self.arm(f"*/api/brands/{a}", "Response")
        self.br.click("#wi-compare")
        (rid, _), = self.paused("GET")
        row = self.body_of(rid)
        self.fulfil(rid, 200, {**row, "version": 1, "name": "Older Than Opened (fictional)"})  # simulated contradictory row
        self.release()
        self.br.wait(f"document.querySelector('{DLG} [data-testid=wi-compare]')")
        cells = self.js(f"Array.from(document.querySelectorAll('{DLG} [data-testid=wi-compare] tr[data-field=name] td')).map(t => t.textContent).join('|')")
        self.assertEqual(cells, "Contra (fictional)|contradictory — not used|Mine (fictional)")

    # ---------------------------------------------------------------- REAL PRODUCER cap: 409 terminal (WA3). UI cap lift is labelled setup, not cap-UI proof
    def test_real_cap_refusal_is_terminal(self):
        for i in range(200):
            assert self.c.call("POST", "/api/brands", {"name": f"Cap {i} (fictional)"})[0] == 201
        self.js("state.maxWs = 1000; renderRail()")  # setup only
        self.reset_log()
        self.open_create("Over Cap (fictional)")
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'refused'")
        self.assertTrue(self.js("document.querySelector('#dialog-confirm').disabled"))
        self.assertEqual(len(self.reqs("POST", "/api/brands")), 1)
        self.assertEqual(len(self.brands()), 200)

    # ---------------------------------------------------------------- REAL PRODUCER + held refresh: no duplicate during refresh (WA2)
    def test_no_duplicate_cancel_escape_or_second_dialog_during_refresh(self):
        self.open_create("Busy Refresh (fictional)")
        self.reset_log()
        self.arm("*/api/brands", "Request")
        self.br.click("#dialog-confirm")
        (post, _), = self.paused("POST")
        self.br.send("Fetch.continueRequest", {"requestId": post})  # the real producer commits
        (get, _), = self.paused("GET")  # the refresh is now held
        self.assertTrue(self.js("document.querySelector('#dialog-confirm').disabled && document.querySelector('#dialog-cancel').disabled"))
        self.js("document.querySelector('#dialog-confirm').disabled = false; document.querySelector('#dialog-confirm').click()")
        self.js(f"document.querySelector('{DLG}').dispatchEvent(new Event('cancel', {{cancelable: true}}))")
        self.js("createWorkspaceDialog(); editWorkspaceDialog(state.ws)")
        self.assertEqual(self.js("document.querySelectorAll('dialog[data-testid=ws-dialog]').length"), 1)
        self.br.send("Fetch.continueRequest", {"requestId": get})
        self.release()
        self.br.wait(f"!document.querySelector('{DLG}')")
        self.assertEqual(len(self.reqs("POST", "/api/brands")), 1)
        self.assertEqual([b["name"] for b in self.brands()], ["Busy Refresh (fictional)"])

    # ---------------------------------------------------------------- held GETs: older edit open never mounts over a newer one (WA1)
    def test_overlapping_edit_opens_newest_wins(self):
        a = self.create_real("Overlap (fictional)")
        self.arm(f"*/api/brands/{a}", "Request")
        self.br.click("#ws-edit")
        self.js("editWorkspaceDialog(state.ws)")
        (r1, _), (r2, _) = self.paused("GET", 2)
        self.br.send("Fetch.continueRequest", {"requestId": r2})
        self.br.wait(f"document.querySelector('{DLG} #ws-name-input')")
        self.br.send("Fetch.continueRequest", {"requestId": r1})
        self.release()
        self.br.pump(1.0)  # bounded: give the stale reply time to (not) mount
        self.assertEqual(self.js("document.querySelectorAll('dialog[data-testid=ws-dialog]').length"), 1)

    # ---------------------------------------------------------------- RESPONSE-STAGE: detached dialog; committed reply does nothing else (WA1)
    def test_committed_edit_after_dialog_closed_no_refresh_or_redraw(self):
        a = self.create_real("Detached (fictional)")
        self.open_edit()
        self.br.type_into("#ws-name-input", "Detached Renamed (fictional)")
        self.js("document.getElementById('main').dataset.wiMarker = '1'")
        self.reset_log()
        self.arm(f"*/api/brands/{a}", "Response")
        self.br.click("#dialog-confirm")
        (rid, _), = self.paused("PUT")
        self.js("document.querySelector('dialog[data-testid=ws-dialog]').close()")  # programmatic detach while pending
        self.br.send("Fetch.continueRequest", {"requestId": rid})
        self.release()
        self.br.pump(1.0)  # bounded
        self.assertEqual(len(self.reqs("GET", "/api/brands")), 0)
        self.assertEqual(self.js("document.getElementById('main').dataset.wiMarker"), "1")  # not redrawn
        self.assertNotEqual(self.js("document.querySelector('[data-testid=ws-name]').textContent"), "Detached Renamed (fictional)")
        self.assertEqual(self.c.call("GET", f"/api/brands/{a}")[1]["version"], 2)  # committed (producer proof)

    # ---------------------------------------------------------------- RESPONSE-STAGE: malformed typed receipts after a real commit (WA4)
    def _malformed_create(self, mutate):
        self.open_create("Typed Receipt (fictional)")
        self.reset_log()
        self.arm("*/api/brands", "Response")
        self.br.click("#dialog-confirm")
        (rid, _), = self.paused("POST")
        self.fulfil(rid, 201, mutate(self.body_of(rid)))
        self.release()
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'unknown'")
        self.assertEqual(len(self.reqs("POST", "/api/brands")), 1)
        self.assertEqual(len(self.reqs("GET", "/api/brands")), 0)
        self.assertEqual(len(self.brands()), 1)  # it did commit; the dialog must not claim either way

    def test_receipt_numeric_id(self):
        self._malformed_create(lambda b: {**b, "id": 123})

    def test_receipt_array_icon(self):
        self._malformed_create(lambda b: {**b, "ws_icon": [b["ws_icon"]]})

    def test_receipt_empty_timestamp(self):
        self._malformed_create(lambda b: {**b, "updated_at": ""})

    def test_receipt_string_version(self):
        self._malformed_create(lambda b: {**b, "version": "1"})

    # ---------------------------------------------------------------- RESPONSE-STAGE refresh: malformed list not adopted (WA5)
    def test_malformed_refresh_not_adopted_no_switch(self):
        self.open_create("Refresh Check (fictional)")
        before = self.js("JSON.stringify(state.brands)")
        self.arm("*/api/brands", "Response")
        self.br.click("#dialog-confirm")
        (post, _), = self.paused("POST")
        self.br.send("Fetch.continueRequest", {"requestId": post})
        (get, _), = self.paused("GET")
        rows = self.body_of(get)["brands"]
        self.fulfil(get, 200, {"brands": [{**r, "id": 7} for r in rows]})  # simulated malformed list
        self.release()
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'created'")
        self.assertIn("could not be confirmed", self.dlg("innerText"))
        self.assertIsNone(self.js("document.querySelector('#wi-open-created')"))
        self.assertEqual(self.js("JSON.stringify(state.brands)"), before)
        self.assertEqual(len(self.brands()), 1)

    # ---------------------------------------------------------------- REAL PRODUCER: unsaved real form is kept; explicit cancel (WA6)
    def test_unsaved_brand_form_blocks_switch_and_cancel_keeps_it(self):
        a = self.create_real("Dirty Home (fictional)")
        self.js(f"location.hash = '#/brand/{a}/edit'")
        self.br.wait("document.querySelector('#brand-form textarea')")
        self.br.type_into("#brand-form textarea", "Unsaved note (fictional).")
        self.assertTrue(self.js("isDirty()"))  # verified, not assumed
        self.open_create("Second Desk (fictional)", "#A23B6B", "person")
        self.br.click("#dialog-confirm")
        self.settle(f"document.querySelector('{DLG}') && document.querySelector('{DLG}').dataset.wiOutcome === 'created'")
        self.assertIn("unsaved work", self.dlg("innerText"))
        self.assertEqual(self.js("document.body.dataset.workspace"), a)
        self.assertTrue(self.js("isDirty()"))
        self.br.click("#dialog-cancel")  # intentional cancel of the receipt dialog
        self.br.wait(f"!document.querySelector('{DLG}')")
        self.br.pump(0.5)
        self.assertEqual(self.js("document.body.dataset.workspace"), a)
        self.assertEqual(self.js("document.querySelector('#brand-form textarea').value"), "Unsaved note (fictional).")
        self.assertEqual(len(self.brands()), 2)


if __name__ == "__main__":
    unittest.main()
