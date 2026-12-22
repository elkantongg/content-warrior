"""CW-PARALLEL-PROJECT-EDIT-GUARD-01 (docs/PARALLEL_PROJECT_EDIT_GUARD.md PG1-PG10) in headless Chrome on the F4-C.1 harness
pattern (real server subprocess, fictional workspaces A and B). `Real` cases use actual scoped HTTP against the fixture server.
`Controlled` cases replace window.fetch in the page for project POST/PUT only with a deferred / failing / malformed stub: those
responses are SYNTHETIC, the stub records call count and payload, and nothing reaches the server. AUTHORED, NOT EXECUTED."""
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
  window.__pg = { calls: [], mode: 'defer', pending: [] };
  window.fetch = (url, opts) => {
    const m = (opts && opts.method) || 'GET';
    if (!/\\/api\\/brands\\/br_[0-9a-f]{16}\\/projects(\\/pr_[0-9a-f]{16})?$/.test(String(url)) || m === 'GET') return real(url, opts);
    window.__pg.calls.push({ method: m, url: String(url), body: opts.body });
    const mode = window.__pg.mode;
    if (mode === 'network') return Promise.reject(new TypeError('Failed to fetch'));
    const reply = (status, obj) => new Response(JSON.stringify(obj), { status, headers: { 'Content-Type': 'application/json' } });
    if (mode === 'malformed') return Promise.resolve(reply(200, { ok: true }));
    if (mode === '500') return Promise.resolve(reply(500, { error: 'internal' }));
    if (mode === '422') return Promise.resolve(reply(422, { error: 'name is required' }));
    return new Promise(res => window.__pg.pending.push(obj => res(reply(200, obj))));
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

    def tearDown(self):
        if self.js("!!document.querySelector('dialog[open]')"):
            self.js("document.querySelector('dialog[open] #dialog-confirm').click()")
        self.js("window.__pg && (window.__pg.mode = 'defer', window.__pg.calls = [], window.__pg.pending = [])")
        self.js("location.hash = '#/projects'")
        self.br.wait_route("#/projects")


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
        self.assertGreater(after["version"], before["version"])
        self.assertEqual(len(self.mutations(n0)), 1)

    def test_r2_create_navigates_to_returned_scoped_id(self):
        a = self.a
        n_before = len(self.projects(a.A))
        self.open_edit(a.A)
        self.br.type_into("#p-name", "Fictional winter")
        n0 = len(self.br.events)
        self.js("document.querySelector('#p-name').form.requestSubmit(); document.querySelector('#p-name').form.requestSubmit()")
        self.br.wait("/#\\/brand\\/br_[0-9a-f]{16}\\/project\\/pr_[0-9a-f]{16}$/.test(location.hash)")
        self.assertEqual(len(self.mutations(n0)), 1)  # PG5: double submit, one POST
        self.assertEqual(len(self.projects(a.A)), n_before + 1)
        self.assertIn(self.js("location.hash").rsplit("/", 1)[1], [p["id"] for p in self.projects(a.A)])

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

    def test_r4_status_only_change_is_dirty_and_revert_is_clean(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        orig = self.js("document.querySelector('#p-status').value")
        other = "on_hold" if orig != "on_hold" else "active"
        self.js(f"const s = document.querySelector('#p-status'); s.value = {json.dumps(other)}; s.dispatchEvent(new Event('input', {{bubbles: true}}))")
        self.assertTrue(self.js("!!state.leave()"))
        self.js(f"const s = document.querySelector('#p-status'); s.value = {json.dumps(orig)}; s.dispatchEvent(new Event('input', {{bubbles: true}}))")
        self.assertIsNone(self.js("state.leave()"))
        self.leave_to("#/projects")  # clean: no prompt
        self.br.wait_route("#/projects")
        self.assertFalse(self.js("!!document.querySelector('dialog[open]')"))

    def test_r5_cross_workspace_guard_still_asks(self):
        a = self.a
        h = self.open_edit(a.A, a.pA)
        self.br.type_into("#p-name", "Spring edited")
        n0 = len(self.br.events)
        self.js(f"switchWorkspace({json.dumps(a.B)})")
        self.assertIn("Switching discards", self.dialog_text())
        self.br.click("#dialog-cancel")
        self.br.wait(f"location.hash === {json.dumps(h)} && document.body.dataset.workspace === {json.dumps(a.A)}")
        self.assertEqual(self.js("document.querySelector('#p-name').value"), "Spring edited")
        self.assertEqual(self.mutations(n0), [])

    def test_r6_stale_version_conflict_keeps_form_and_version(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        cur = self.project(a.A, a.pA)
        st, _ = self.c.call("PUT", f"/api/brands/{a.A}/projects/{a.pA}", {"name": cur["name"], "summary": "changed elsewhere (fictional)",
                            "creative_direction": cur["creative_direction"], "status": cur["status"], "version": cur["version"]})
        self.assertEqual(st, 200)
        server_snapshot = self.project(a.A, a.pA)
        self.br.type_into("#p-summary", "My conflicting edit")
        self.br.click("#project-form button[type=submit]")
        msg = self.br.wait("(document.querySelector('[data-testid=project-rejected]') || {}).innerText")
        self.assertIn("Nothing was overwritten", msg)
        self.assertNotIn("reload", msg.lower())
        self.assertEqual(self.js("document.querySelector('#p-summary').value"), "My conflicting edit")
        self.assertFalse(self.js("document.querySelector('#project-form button[type=submit]').disabled"))
        self.assertEqual(self.project(a.A, a.pA), server_snapshot)
        self.assertTrue(self.js("!!state.leave()"))  # definitive rejection: the leave guard is active again


class Controlled(Base):
    """SYNTHETIC responses from the page-side stub; no server writes."""

    def setUp(self):
        self.js(STUB)

    def calls(self):
        return self.js("window.__pg.calls")

    def test_c1_pending_locks_and_keyboard_double_submit_sends_one(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        self.br.type_into("#p-name", "Pending name")
        self.js("const f = document.querySelector('#project-form'); f.requestSubmit(); f.requestSubmit()")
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
        self.assertIsNone(self.js("state.leave()"))  # PG8: no "nothing has been saved" prompt while pending

    def test_c2_stale_success_after_navigation_does_not_redirect(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        self.br.type_into("#p-name", "Late reply")
        self.js("document.querySelector('#project-form').requestSubmit()")
        self.leave_to("#/projects")
        self.br.wait_route("#/projects")
        self.assertFalse(self.js("!!document.querySelector('dialog[open]')"))
        self.js(f"document.querySelector('#main').dataset.marker = 'newer'; window.__pg.pending[0]({{id: {json.dumps(a.pA)}, version: 99}})")
        self.br.pump(0.5)
        self.assertEqual(self.js("location.hash"), "#/projects")
        self.assertEqual(self.js("document.querySelector('#main').dataset.marker"), "newer")
        self.assertEqual(len(self.calls()), 1)

    def test_c3_stale_reply_after_workspace_switch_is_dropped(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        self.br.type_into("#p-name", "Switch while pending")
        self.js("document.querySelector('#project-form').requestSubmit()")
        self.js(f"switchWorkspace({json.dumps(a.B)}, '#/projects')")
        self.br.wait_route("#/projects")
        self.assertFalse(self.js("!!document.querySelector('dialog[open]')"))
        self.js(f"window.__pg.pending[0]({{id: {json.dumps(a.pA)}, version: 99}})")
        self.br.pump(0.5)
        self.assertEqual(self.js("document.body.dataset.workspace"), a.B)
        self.assertEqual(self.js("location.hash"), "#/projects")

    def test_c4_network_failure_on_create_is_uncertain_not_retried(self):
        a = self.a
        self.open_edit(a.A)
        self.js("window.__pg.mode = 'network'")
        self.br.type_into("#p-name", "Maybe created")
        self.js("document.querySelector('#project-form').requestSubmit()")
        msg = self.br.wait("(document.querySelector('[data-testid=project-unsure]') || {}).innerText")
        self.assertIn("may or may not have been recorded", msg)
        self.assertIn("duplicate", msg)
        self.assertNotIn("nothing has been saved", msg.lower())
        self.assertNotIn("not saved", msg.lower())
        self.assertTrue(self.js("!!document.querySelector('[data-testid=project-check]')"))
        self.br.pump(1.0)
        self.assertEqual(len(self.calls()), 1)  # no automatic retry
        self.assertEqual(self.js("document.querySelector('#p-name').value"), "Maybe created")

    def test_c5_server_error_and_malformed_success_are_uncertain(self):
        a = self.a
        for mode in ("500", "malformed"):
            with self.subTest(mode=mode):
                h = self.open_edit(a.A, a.pA)
                self.js(f"window.__pg.mode = {json.dumps(mode)}; window.__pg.calls = []")
                self.br.type_into("#p-summary", f"edit {mode}")
                self.js("document.querySelector('#project-form').requestSubmit()")
                self.br.wait("document.querySelector('[data-testid=project-unsure]')")
                self.assertEqual(self.js("location.hash"), h)
                self.assertEqual(len(self.calls()), 1)
                self.assertIsNone(self.js("state.leave()"))
                self.leave_to("#/projects")
                self.br.wait_route("#/projects")

    def test_c6_definitive_rejection_unlocks_and_keeps_payload(self):
        a = self.a
        self.open_edit(a.A, a.pA)
        version = self.project(a.A, a.pA)["version"]
        self.js("window.__pg.mode = '422'")
        self.br.type_into("#p-name", "Rejected name")
        self.js("document.querySelector('#project-form').requestSubmit()")
        msg = self.br.wait("(document.querySelector('[data-testid=project-rejected]') || {}).innerText")
        self.assertIn("Not saved", msg)
        self.assertFalse(self.js("document.querySelector('#p-name').disabled"))
        self.assertEqual(self.js("document.querySelector('#p-name').value"), "Rejected name")
        self.assertEqual(json.loads(self.calls()[0]["body"])["version"], version)
        self.js("document.querySelector('#project-form').requestSubmit()")  # an explicit second save is allowed after a definitive error
        self.br.wait("window.__pg.calls.length === 2")
        self.assertEqual(json.loads(self.calls()[1]["body"])["version"], version)  # original version, never rebased


if __name__ == "__main__":
    unittest.main()
