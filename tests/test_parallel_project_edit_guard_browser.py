"""Issue #156 (docs/PARALLEL_PROJECT_EDIT_GUARD.md, criteria PG and E1-E6) in headless Chrome on the F4-C.1 harness: real server
subprocess, fictional workspaces A and B. `Real` cases use actual scoped HTTP against the fixture server. `Controlled` cases replace
window.fetch in the page for project POST/PUT only with a deferred / failing / malformed stub: those responses are SYNTHETIC, the
stub records call count and payload, and nothing reaches the server. Each stubbed reply exposes a completion barrier
(`__pg.settled`): it resolves one macrotask after the app has read the body."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
from tests import test_f4c1 as T  # noqa: E402
from tests.harness import CHROME, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

# Page-side stub: only project mutations are intercepted; every other request goes to the real server.
STUB = """(() => { if (window.__pg) return; const real = window.fetch.bind(window);
  window.__pg = { calls: [], mode: 'defer', pending: [], settled: [] };
  const tick = () => new Promise(r => setTimeout(r, 0));
  const reply = (status, obj) => { const r = new Response(JSON.stringify(obj), { status, headers: { 'Content-Type': 'application/json' } });
    const j = r.json.bind(r); let done; window.__pg.settled.push(new Promise(d => { done = d; }));
    r.json = () => { const q = j(); q.then(tick, tick).then(done); return q; }; return r; };
  const FIXED = { malformed: [200, { ok: true }], '500': [500, { error: 'internal' }], '400': [400, { error: 'name must not be empty' }],
    '422': [422, { error: 'unprocessable' }], '409post': [409, { error: 'conflict' }], noerror: [400, { detail: 'x' }] };
  window.fetch = (url, opts) => {
    const m = (opts && opts.method) || 'GET';
    if (!/\\/api\\/brands\\/br_[0-9a-f]{16}\\/projects(\\/pr_[0-9a-f]{16})?$/.test(String(url)) || m === 'GET') return real(url, opts);
    window.__pg.calls.push({ method: m, url: String(url), body: opts.body });
    const mode = window.__pg.mode;
    if (mode === 'network') { window.__pg.settled.push(tick().then(tick)); return Promise.reject(new TypeError('Failed to fetch')); }
    if (FIXED[mode]) return Promise.resolve(reply(...FIXED[mode]));
    return new Promise(res => window.__pg.pending.push((obj, status) => res(reply(status || 200, obj))));
  }; })()"""

class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not Path(CHROME).exists():
            raise unittest.SkipTest("Google Chrome not installed")
        cls.a = T.App().seed()
        cls.server = Server(cls.a.root)
        cls.c = Client(cls.server)
        cls.c.timeout = 30
        cls.c.login()
        cls.br = Browser()
        cls.br.navigate(new_link(cls.a.root))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        cls.a.close()

    def js(self, x):
        return self.br.eval(x)

    def project(self, b, p):
        status, out = self.c.call("GET", f"/api/brands/{b}/projects/{p}")
        self.assertEqual(status, 200)
        return out

    def projects(self, b):
        return self.c.call("GET", f"/api/brands/{b}/projects")[1]["projects"]

    def open_edit(self, b, p=None):
        h = f"#/brand/{b}/project/{p}/edit" if p else f"#/brand/{b}/projects/new"
        self.js(f"switchWorkspace({json.dumps(b)}, {json.dumps(h)})")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('#project-form')")
        return h

    def dialog_text(self):
        return self.br.wait("(document.querySelector('dialog[open]') || {}).innerText")

    def leave_to(self, dest):
        self.js(f"location.hash = {json.dumps(dest)}")

    def mutations(self, n0):
        return [e["params"]["request"] for e in self.br.events[n0:] if e.get("method") == "Network.requestWillBeSent"
                and e["params"]["request"]["method"] in ("POST", "PUT") and "/projects" in e["params"]["request"]["url"]]

    def settle(self, i=-1):
        """Completion barrier of the i-th stubbed reply (see module docstring)."""
        self.js(f"window.__pg.settled.at({i})")

    def go(self, dest):
        """Navigate, explicitly confirm a dirty prompt raised by THIS transition (if any), then wait for the completed route."""
        self.leave_to(dest)
        self.br.wait(f"!!document.querySelector('dialog[open]') || (state.shownHash === {json.dumps(dest)} && "
                     "document.querySelector('main').dataset.nav === String(state.nav))")
        if self.js("!!document.querySelector('dialog[open]')"):
            self.js("document.querySelector('dialog[open] #dialog-confirm').click()")
        self.br.wait_route(dest)

    def tearDown(self):
        if self.js("!!document.querySelector('dialog[open]')"):  # a prompt left open by a failed assertion
            self.js("document.querySelector('dialog[open] #dialog-cancel').click()")
        self.js("window.__pg && Object.assign(window.__pg, {mode: 'defer', calls: [], pending: [], settled: []})")
        if self.js("document.body.dataset.workspace") != self.a.A:
            self.js(f"switchWorkspace({json.dumps(self.a.A)}, '#/projects'); 0")
            if self.js("!!document.querySelector('dialog[open]')"):
                self.js("document.querySelector('dialog[open] #dialog-confirm').click()")
            self.br.wait_route("#/projects")
        else:
            self.go("#/projects")


class Real(Base):
    """Actual HTTP fixture cases (fictional workspaces A/B)."""

    def test_r1_edit_saves_once_and_returns_persisted_fields(self):
        a = self.a
        before = self.project(a.A, a.pA)
        self.open_edit(a.A, a.pA)
        self.br.type_into("#p-summary", "Fictional spring summary")
        n0 = len(self.br.events)
        self.br.click("#project-form button[type=submit]")
        self.br.wait_route(f"#/brand/{a.A}/project/{a.pA}")
        after = self.project(a.A, a.pA)
        self.assertEqual(after["summary"], "Fictional spring summary")
        self.assertEqual(after["brand_id"], a.A)
        self.assertGreater(after["version"], before["version"])
        self.assertEqual(len(self.mutations(n0)), 1)

    def test_r2_create_navigates_to_returned_scoped_id(self):
        a = self.a
        ids0 = {p["id"] for p in self.projects(a.A)}
        self.open_edit(a.A)
        self.br.type_into("#p-name", "Fictional winter")
        n0 = len(self.br.events)
        self.js("document.querySelector('#p-name').form.requestSubmit(); document.querySelector('#p-name').form.requestSubmit()")
        self.br.wait("/#\\/brand\\/br_[0-9a-f]{16}\\/project\\/pr_[0-9a-f]{16}$/.test(location.hash)")
        new = [p["id"] for p in self.projects(a.A) if p["id"] not in ids0]
        self.assertEqual(len(new), 1)
        self.br.wait_route(f"#/brand/{a.A}/project/{new[0]}")  # completed route, not only the hash
        self.assertEqual(len(self.mutations(n0)), 1)  # PG5: double submit, one POST

    def test_r3_dirty_same_workspace_stay_then_discard(self):
        a = self.a
        before = self.project(a.A, a.pA)
        h = self.open_edit(a.A, a.pA)
        self.br.type_into("#p-direction", "Unsaved fictional direction")
        self.br.click("#project-form a.button.secondary")  # Cancel
        self.assertIn("nothing has been saved", self.dialog_text())
        self.br.click("#dialog-cancel")  # Stay
        self.br.wait(f"location.hash === {json.dumps(h)} && !document.querySelector('dialog[open]')")
        self.assertEqual(self.js("document.querySelector('#p-direction').value"), "Unsaved fictional direction")
        n0 = len(self.br.events)
        self.leave_to(f"#/brand/{a.A}/project/{a.pA2}")  # deep link, same workspace
        self.dialog_text()
        self.br.click("#dialog-confirm")  # Discard and leave
        self.br.wait_route(f"#/brand/{a.A}/project/{a.pA2}")
        self.assertEqual(self.mutations(n0), [])
        self.assertEqual(self.project(a.A, a.pA)["version"], before["version"])

    def test_r3b_browser_back_dirty_stay(self):
        a = self.a
        self.go(f"#/brand/{a.A}/project/{a.pA}")
        h = self.open_edit(a.A, a.pA)
        self.br.type_into("#p-name", "Back pressed (fictional)")
        n0 = len(self.br.events)
        self.js("history.back()")
        self.assertIn("nothing has been saved", self.dialog_text())
        self.br.click("#dialog-cancel")
        self.br.wait(f"location.hash === {json.dumps(h)} && !document.querySelector('dialog[open]')")
        self.assertEqual(self.js("document.querySelector('#p-name').value"), "Back pressed (fictional)")
        self.assertTrue(self.js("document.querySelector('#project-form').isConnected"))
        self.assertEqual(self.mutations(n0), [])

    def test_r4_status_only_change_is_dirty_and_revert_is_clean(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        orig = self.js("document.querySelector('#p-status').value")
        other = "on_hold" if orig != "on_hold" else "active"
        for ev in ("input", "change"):
            self.js(f"{{ const s = document.querySelector('#p-status'); s.value = {json.dumps(other)}; s.dispatchEvent(new Event('{ev}', {{bubbles: true}})) }}")
            self.assertTrue(self.js("!!state.leave() && isDirty()"))
            self.js(f"{{ const s = document.querySelector('#p-status'); s.value = {json.dumps(orig)}; s.dispatchEvent(new Event('{ev}', {{bubbles: true}})) }}")
            self.assertIsNone(self.js("state.leave()"))
            self.assertFalse(self.js("isDirty()"))  # PG11: the broad flag was never set by this form
        self.leave_to("#/projects")  # clean: no prompt
        self.br.wait_route("#/projects")
        self.assertFalse(self.js("!!document.querySelector('dialog[open]')"))

    def test_r5_cross_workspace_guard_stay_revert_and_discard(self):
        a = self.a
        before = self.project(a.A, a.pA)
        h = self.open_edit(a.A, a.pA)
        orig = self.js("document.querySelector('#p-name').value")
        self.br.type_into("#p-name", "Spring edited")
        n0 = len(self.br.events)
        self.js(f"switchWorkspace({json.dumps(a.B)}); 0")
        self.assertIn("Switching discards", self.dialog_text())
        self.br.click("#dialog-cancel")  # Stay
        self.br.wait(f"location.hash === {json.dumps(h)} && document.body.dataset.workspace === {json.dumps(a.A)} && !document.querySelector('dialog[open]')")
        self.assertEqual(self.js("document.querySelector('#p-name').value"), "Spring edited")
        self.br.type_into("#p-name", orig)  # exact revert: clean for the cross-workspace prompt too
        self.assertFalse(self.js("isDirty()"))
        self.br.type_into("#p-name", "Spring edited again")
        self.js(f"switchWorkspace({json.dumps(a.B)}, '#/projects'); 0")
        self.dialog_text()
        self.br.click("#dialog-confirm")  # explicit discard
        self.br.wait(f"document.body.dataset.workspace === {json.dumps(a.B)}")
        self.br.wait_route("#/projects")
        self.assertEqual(self.mutations(n0), [])
        self.assertEqual(self.project(a.A, a.pA)["version"], before["version"])

    def test_r5b_cross_workspace_clean_after_revert_does_not_ask(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        orig = self.js("document.querySelector('#p-summary').value")
        self.br.type_into("#p-summary", "temporary")
        self.br.type_into("#p-summary", orig)
        self.js(f"switchWorkspace({json.dumps(a.B)}, '#/projects'); 0")
        self.br.wait_route("#/projects")
        self.assertEqual(self.js("document.body.dataset.workspace"), a.B)
        self.assertFalse(self.js("!!document.querySelector('dialog[open]')"))

    def test_r6_stale_version_conflict_keeps_form_and_version(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        cur = self.project(a.A, a.pA)
        st, _ = self.c.call("PUT", f"/api/brands/{a.A}/projects/{a.pA}", {"name": cur["name"], "summary": "changed elsewhere (fictional)",
                            "creative_direction": cur["creative_direction"], "status": cur["status"], "version": cur["version"]})
        self.assertEqual(st, 200)
        server_snapshot = self.project(a.A, a.pA)
        self.br.type_into("#p-summary", "My conflicting edit")
        n0 = len(self.br.events)
        self.br.click("#project-form button[type=submit]")
        msg = self.br.wait("(document.querySelector('[data-testid=project-rejected]') || {}).innerText")
        self.assertIn("Nothing was overwritten", msg)
        self.assertNotIn("reload", msg.lower())
        self.assertEqual(self.js("document.querySelector('#p-summary').value"), "My conflicting edit")
        self.assertFalse(self.js("document.querySelector('#project-form button[type=submit]').disabled"))
        self.assertEqual(self.project(a.A, a.pA), server_snapshot)
        self.assertEqual(json.loads(self.mutations(n0)[0]["postData"])["version"], cur["version"])
        self.assertTrue(self.js("!!state.leave()"))  # definitive rejection: the leave guard is active again

    def test_r7_known_validation_rejection_is_definitive(self):
        a = self.a
        before = self.project(a.A, a.pA)
        self.open_edit(a.A, a.pA)
        self.br.type_into("#p-name", "   ")  # passes the browser's required check; the server rejects it (400)
        self.br.click("#project-form button[type=submit]")
        msg = self.br.wait("(document.querySelector('[data-testid=project-rejected]') || {}).innerText")
        self.assertIn("Not saved", msg)
        self.assertFalse(self.js("!!document.querySelector('[data-testid=project-unsure]')"))
        self.assertFalse(self.js("document.querySelector('#p-name').disabled || document.querySelector('#p-name').readOnly"))
        self.assertEqual(self.project(a.A, a.pA), before)


class Controlled(Base):
    """SYNTHETIC responses from the page-side stub; no server writes."""

    def setUp(self):
        self.js(STUB)

    def calls(self):
        return self.js("window.__pg.calls")

    def frozen(self):
        return self.js("['#p-name','#p-summary','#p-direction'].every(s => document.querySelector(s).readOnly)"
                       " && document.querySelector('#p-status').disabled && document.querySelector('#project-form button[type=submit]').disabled")

    def test_c1_pending_locks_and_keyboard_double_submit_sends_one(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        self.br.type_into("#p-name", "Pending name")
        self.js("{ const f = document.querySelector('#project-form'); f.requestSubmit(); f.requestSubmit() }")
        self.br.click("#p-summary")  # disabled: no focus, no input
        self.br.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13})
        calls = self.calls()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["method"], "PUT")
        self.assertEqual(json.loads(calls[0]["body"])["name"], "Pending name")
        self.assertTrue(self.js("['#p-name','#p-summary','#p-direction','#p-status','#project-form button[type=submit]']"
                                ".every(s => document.querySelector(s).disabled)"))
        self.assertEqual(self.js("document.querySelector('#project-form').getAttribute('aria-busy')"), "true")
        self.assertIn("does not cancel", self.js("document.querySelector('[data-testid=project-saving]').innerText"))
        self.assertTrue(self.js("!!state.leave() && isDirty()"))  # E1: typed text is still at risk while pending
        self.js(f"window.__pg.pending[0]({{id: {json.dumps(a.pA)}, brand_id: {json.dumps(a.A)}, version: 99}})")  # valid scope: redirects
        self.settle()
        self.br.wait_route(f"#/brand/{a.A}/project/{a.pA}")

    def test_c2_stale_success_and_error_after_navigation_leave_newer_page_alone(self):
        a = self.a
        for outcome in ("success", "error"):
            with self.subTest(outcome=outcome):
                self.js("Object.assign(window.__pg, {calls: [], pending: [], settled: []})")
                self.open_edit(a.A, a.pA)
                self.br.type_into("#p-name", "Late reply")
                self.js("document.querySelector('#project-form').requestSubmit()")
                self.leave_to(f"#/brand/{a.A}/project/{a.pA2}/edit")  # newer form, same workspace
                self.assertIn("has been sent", self.dialog_text())
                self.br.click("#dialog-confirm")
                self.br.wait_route(f"#/brand/{a.A}/project/{a.pA2}/edit")
                self.assertFalse(self.js("!!document.querySelector('dialog[open]')"))
                self.br.type_into("#p-summary", "newer unsaved text")
                self.js("document.querySelector('#main').dataset.marker = 'newer'")
                if outcome == "success":
                    self.js(f"window.__pg.pending[0]({{id: {json.dumps(a.pA)}, brand_id: {json.dumps(a.A)}, version: 99}})")
                else:
                    self.js("window.__pg.pending[0]({error: 'internal'}, 500)")
                self.settle(0)
                self.assertEqual(self.js("location.hash"), f"#/brand/{a.A}/project/{a.pA2}/edit")
                self.assertEqual(self.js("document.querySelector('#main').dataset.marker"), "newer")
                self.assertEqual(self.js("document.querySelector('#p-summary').value"), "newer unsaved text")
                self.assertFalse(self.js("!!document.querySelector('[data-testid=project-unsure], [data-testid=project-rejected]')"))
                self.assertTrue(self.js("!!state.leave() && isDirty()"))  # the newer form's dirty state is intact
                self.assertEqual(len(self.calls()), 1)
                self.go("#/projects")

    def test_c3_stale_reply_after_workspace_switch_is_dropped(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        self.br.type_into("#p-name", "Switch while pending")
        self.js("document.querySelector('#project-form').requestSubmit()")
        self.js(f"switchWorkspace({json.dumps(a.B)}, '#/projects'); 0")
        self.assertIn("has been sent", self.dialog_text())
        self.br.click("#dialog-confirm")
        self.br.wait_route("#/projects")
        self.js(f"window.__pg.pending[0]({{id: {json.dumps(a.pA)}, brand_id: {json.dumps(a.A)}, version: 99}})")
        self.settle()
        self.assertEqual(self.js("document.body.dataset.workspace"), a.B)
        self.assertEqual(self.js("location.hash"), "#/projects")

    def test_c4_network_failure_on_create_is_uncertain_frozen_not_retried(self):
        a = self.a
        h = self.open_edit(a.A)
        self.js("window.__pg.mode = 'network'")
        self.br.type_into("#p-name", "Maybe created")
        self.js("document.querySelector('#project-form').requestSubmit()")
        self.settle()
        msg = self.br.wait("(document.querySelector('[data-testid=project-unsure]') || {}).innerText")
        self.assertIn("may or may not have been recorded", msg)
        self.assertIn("duplicate", msg)
        self.assertIn("does not cancel", msg)
        self.assertNotIn("nothing has been saved", msg.lower())
        self.assertNotIn("not saved", msg.lower())
        self.assertTrue(self.js("!!document.querySelector('[data-testid=project-check]')"))
        self.assertIn("Maybe created", self.js("document.querySelector('[data-testid=project-sent]').value"))
        self.assertTrue(self.frozen())
        # explicit repeat attempts inside the uncertain form: none sends anything
        self.js("{ const f = document.querySelector('#project-form'); f.requestSubmit(); f.dispatchEvent(new Event('submit', {cancelable: true})) }")
        self.br.click("#p-name")
        self.br.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13})
        self.br.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13})
        self.br.send("Input.insertText", {"text": "x"})  # read-only: no change
        self.assertEqual(self.js("document.querySelector('#p-name').value"), "Maybe created")
        self.assertEqual(len(self.calls()), 1)  # no automatic or repeated submission
        self.assertEqual(self.js("location.hash"), h)
        self.br.click("[data-testid=project-check]")  # leaving for the check route asks, without claiming nothing was saved
        prompt = self.dialog_text()
        self.assertIn("may or may not have been recorded", prompt)
        self.assertNotIn("nothing has been saved", prompt)
        self.br.click("#dialog-confirm")
        self.br.wait_route(f"#/brand/{a.A}")

    def test_c5_unexpected_or_malformed_replies_are_uncertain(self):
        a = self.a
        cases = {"500": None, "422": None, "noerror": None, "malformed": None,
                 "nobrand": {"id": a.pA, "version": 99}, "foreign": {"id": a.pA, "brand_id": a.B, "version": 99},
                 "wrongid": {"id": a.pA2, "brand_id": a.A, "version": 99}, "array": [{"id": a.pA, "brand_id": a.A}]}
        for mode, obj in cases.items():
            with self.subTest(mode=mode):
                self.js("Object.assign(window.__pg, {calls: [], pending: [], settled: []})")
                h = self.open_edit(a.A, a.pA)
                self.js(f"window.__pg.mode = {json.dumps('defer' if obj is not None else mode)}")
                self.br.type_into("#p-summary", f"edit {mode}")
                self.js("document.querySelector('#project-form').requestSubmit()")
                if obj is not None:
                    self.js(f"window.__pg.pending[0]({json.dumps(obj)})")
                self.settle()
                self.br.wait("document.querySelector('[data-testid=project-unsure]')")
                self.assertEqual(self.js("location.hash"), h)  # never redirects
                self.assertTrue(self.frozen())
                self.js("document.querySelector('#project-form').requestSubmit()")
                self.assertEqual(len(self.calls()), 1)
                self.assertTrue(self.js("!!state.leave()"))
                self.go("#/projects")

    def test_c5b_conflict_on_create_is_uncertain(self):
        a = self.a
        self.open_edit(a.A)
        self.js("window.__pg.mode = '409post'")
        self.br.type_into("#p-name", "Create conflict")
        self.js("document.querySelector('#project-form').requestSubmit()")
        self.settle()
        self.br.wait("document.querySelector('[data-testid=project-unsure]')")
        self.assertFalse(self.js("!!document.querySelector('[data-testid=project-rejected]')"))

    def test_c6_definitive_rejection_unlocks_and_keeps_payload(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        version = self.project(a.A, a.pA)["version"]
        self.js("window.__pg.mode = '400'")
        self.br.type_into("#p-name", "Rejected name")
        self.js("document.querySelector('#project-form').requestSubmit()")
        self.settle()
        msg = self.br.wait("(document.querySelector('[data-testid=project-rejected]') || {}).innerText")
        self.assertIn("Not saved", msg)
        self.assertFalse(self.js("document.querySelector('#p-name').disabled || document.querySelector('#p-name').readOnly"))
        self.assertEqual(self.js("document.querySelector('#p-name').value"), "Rejected name")
        self.assertTrue(self.js("!!state.leave() && isDirty()"))  # accurate dirty after a definitive rejection
        self.assertEqual(json.loads(self.calls()[0]["body"])["version"], version)
        self.js("document.querySelector('#project-form').requestSubmit()")  # an explicit second save is allowed after a definitive error
        self.br.wait("window.__pg.calls.length === 2")
        self.assertEqual(json.loads(self.calls()[1]["body"])["version"], version)  # original version, never rebased

    def test_c7_stale_form_submit_sends_nothing(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        self.js("window.__oldForm = document.querySelector('#project-form')")
        self.go(f"#/brand/{a.A}/project/{a.pA2}/edit")
        self.br.type_into("#p-summary", "newer form edit")
        self.js("window.__oldForm.dispatchEvent(new Event('submit', {cancelable: true}))")  # detached older form
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.js("document.querySelector('#p-summary').value"), "newer form edit")
        self.assertFalse(self.js("!!document.querySelector('[data-testid=project-saving]')"))
        self.assertTrue(self.js("!!state.leave()"))
        self.js("delete window.__oldForm")


class NoSilentLoss(Base):
    """Issue #156 E1-E6. SYNTHETIC save replies only where the test says so (`STUB`)."""

    def value(self, sel):
        return self.js(f"document.querySelector({json.dumps(sel)}).value")

    def change_elsewhere(self, **changes):
        a = self.a
        cur = self.project(a.A, a.pA)
        body = {k: cur[k] for k in ("name", "summary", "creative_direction", "status", "version")}
        status, _ = self.c.call("PUT", f"/api/brands/{a.A}/projects/{a.pA}", {**body, **changes})
        self.assertEqual(status, 200)
        return self.project(a.A, a.pA)

    def test_n1_navigate_away_and_back_keeps_text_or_asked(self):
        a = self.a
        recorded = self.project(a.A, a.pA)["summary"]
        h = self.open_edit(a.A, a.pA)
        self.br.type_into("#p-summary", "Typed, not saved")
        self.leave_to("#/projects")
        self.dialog_text()
        self.br.click("#dialog-cancel")  # Stay
        self.br.wait(f"location.hash === {json.dumps(h)} && !document.querySelector('dialog[open]')")
        self.assertEqual(self.value("#p-summary"), "Typed, not saved")
        self.leave_to("#/projects")
        self.assertIn("discards", self.dialog_text())  # the loss is asked for
        self.br.click("#dialog-confirm")
        self.br.wait_route("#/projects")
        self.open_edit(a.A, a.pA)
        self.assertEqual(self.value("#p-summary"), recorded)

    def test_n2_reload_or_close_asks_only_when_text_is_at_risk(self):
        a = self.a
        asks = "(() => { const e = new Event('beforeunload', {cancelable: true}); window.dispatchEvent(e); return e.defaultPrevented; })()"
        self.open_edit(a.A, a.pA)
        self.assertFalse(self.js(asks))
        self.br.type_into("#p-name", "Typed before reload")
        self.assertTrue(self.js(asks))
        self.go("#/projects")
        self.assertFalse(self.js(asks))

    def test_n3_redraw_of_the_same_page_keeps_typed_text(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        self.br.type_into("#p-direction", "Typed before the workspace dialog")
        self.br.click("#ws-edit")  # real control: rename dialog; Save redraws the current page
        self.br.wait("document.querySelector('[data-testid=ws-dialog] #dialog-confirm')")
        nav = self.js("state.nav")
        self.br.click("[data-testid=ws-dialog] #dialog-confirm")
        self.br.wait("!document.querySelector('dialog[open]')")
        self.br.pump(0.5)  # the redraw, if any, follows the dialog closing
        self.assertEqual(self.value("#p-direction"), "Typed before the workspace dialog")
        self.assertEqual(self.js("state.nav"), nav)
        self.assertTrue(self.js("!!state.leave()"))

    def test_n4_change_elsewhere_is_shown_and_recoverable(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        other = self.change_elsewhere(name="Renamed elsewhere (fictional)", summary="Summary from elsewhere (fictional)")
        self.br.type_into("#p-summary", "My summary")
        n0 = len(self.br.events)
        self.br.click("#project-form button[type=submit]")
        self.br.wait("document.querySelector('[data-testid=project-continue]')")
        self.assertEqual(self.value("#rec-summary"), "Summary from elsewhere (fictional)")
        self.assertEqual(self.value("#p-summary"), "My summary")
        self.br.click("[data-testid=project-continue]")
        self.br.wait("document.querySelector('[data-testid=project-continued]')")
        self.assertEqual(self.value("#p-name"), "Renamed elsewhere (fictional)")  # untouched: takes the recorded value
        self.assertEqual(self.value("#p-summary"), "My summary")  # typed: kept
        self.assertEqual(len(self.mutations(n0)), 1)  # continuing sends nothing
        self.assertEqual(self.project(a.A, a.pA), other)
        self.br.click("#project-form button[type=submit]")
        self.br.wait_route(f"#/brand/{a.A}/project/{a.pA}")
        after = self.project(a.A, a.pA)
        self.assertEqual((after["name"], after["summary"]), ("Renamed elsewhere (fictional)", "My summary"))

    def test_n5_lost_answer_is_uncertain_not_repeated_and_can_be_checked(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        self.js(STUB)
        self.js("window.__pg.mode = 'network'")
        self.br.type_into("#p-summary", "Answer lost")
        self.br.click("#project-form button[type=submit]")
        self.br.wait("document.querySelector('[data-testid=project-unsure]')")
        self.br.pump(1.5)
        self.assertEqual(len(self.js("window.__pg.calls")), 1)  # not repeated by itself
        self.br.click("[data-testid=project-recheck]")
        self.br.wait("document.querySelector('[data-testid=project-continue]')")
        self.assertEqual(len(self.js("window.__pg.calls")), 1)
        self.assertEqual(self.value("#p-summary"), "Answer lost")
        self.br.click("[data-testid=project-continue]")
        self.br.wait("!document.querySelector('[data-testid=project-unsure]')")
        self.assertFalse(self.js("document.querySelector('#p-summary').readOnly || document.querySelector('#project-form button[type=submit]').disabled"))
        self.assertTrue(self.js("!!state.leave()"))
        self.assertEqual(len(self.js("window.__pg.calls")), 1)

    def test_n5b_lost_create_answer_check_lists_and_stays_frozen(self):
        a = self.a
        self.open_edit(a.A)
        self.js(STUB)
        self.js("window.__pg.mode = 'network'")
        name = self.project(a.A, a.pA)["name"]
        self.br.type_into("#p-name", name)
        self.br.click("#project-form button[type=submit]")
        self.br.wait("document.querySelector('[data-testid=project-recheck]')")
        self.br.click("[data-testid=project-recheck]")
        self.br.wait("(document.querySelector('[data-testid=project-recorded]') || {}).innerText.includes('with this name')")
        self.assertTrue(self.js("document.querySelector('#project-form button[type=submit]').disabled"))
        self.assertFalse(self.js("!!document.querySelector('[data-testid=project-continue]')"))
        self.assertEqual(len(self.js("window.__pg.calls")), 1)

    def test_n6_success_under_an_open_prompt_reports_in_place(self):
        a = self.a
        h = self.open_edit(a.A, a.pA)
        self.js(STUB)
        self.br.type_into("#p-name", "Saved under a prompt")
        self.js("document.querySelector('#project-form').requestSubmit()")
        self.js(f"switchWorkspace({json.dumps(a.B)}); 0")
        self.assertIn("has been sent", self.dialog_text())
        self.js(f"window.__pg.pending[0]({{id: {json.dumps(a.pA)}, brand_id: {json.dumps(a.A)}, version: 99}})")
        self.settle()
        self.br.wait("document.querySelector('[data-testid=project-saved]')")
        self.assertEqual(self.js("location.hash"), h)
        self.br.click("#dialog-cancel")


if __name__ == "__main__":
    unittest.main()
