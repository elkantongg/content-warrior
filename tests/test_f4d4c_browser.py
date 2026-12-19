"""F4-D.4 amendment 3 (docs/F4D4_ACCEPTANCE.md Q1-Q9) in a real headless Chrome: the approval dialog's Confirm while a preview loads, after a failed or
blocked refresh, after a non-409 failure and when the dialog is closed during a refresh; no automatic retry. Board approvals use the shared
`approvalDialog` (plans and directions use the same function; their successful refreshes are I4/I4a in test_f4d4_browser). Answers are held by the
HOLD3 wrapper of the D.3R reproductions. Synthetic records and fictional workspaces only."""
import json
import re
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4c2_browser as C2  # noqa: E402
import test_f4d3r_repro_browser as RB  # noqa: E402
from tests.harness import REPO  # noqa: E402

OUT = REPO / "evidence/f4d4"
BOX = "document.querySelector('[data-testid=approval-preview]')"
READY = BOX + " && " + BOX + ".dataset.state === 'ready'"
CONFIRM_DISABLED = "document.querySelector('#dialog-confirm').disabled"


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


class Static(unittest.TestCase):
    def test_q1_no_timer_in_the_approval_dialog(self):
        js = (REPO / "cw/web/consult.js").read_text()
        start = js.index("function approvalDialog(")
        body = js[start:js.index("\n}\n", start)]
        self.assertEqual(re.findall(r"setTimeout|setInterval|requestAnimationFrame|queueMicrotask", body), [])
        self.assertEqual(js.count("// founder-started preview"), 9)  # as at 3395fc8 (amendment 3a: the criterion said 1 in error; none may be added)


class Dialog(C2.Base):
    def setUp(self):
        self.n0 = len(self.br.events)

    def tearDown(self):
        self.js("(() => { window.__rule = null; (window.__q || []).forEach(x => x.go('ok')); window.__q = []; "
                "document.querySelectorAll('dialog.cw-dialog').forEach(d => d.close()); })()")
        self.br.pump(0.3)

    def hold(self, m, rx, send=True):
        self.js(f"window.__rule = {{m: {json.dumps(m)}, rx: {json.dumps(rx)}, send: {'true' if send else 'false'}, once: true}}")

    def release(self, mode="ok", i=0):
        self.js(f"window.__q[{i}].go('{mode}')")
        self.br.pump(0.6)

    def decisions(self):
        return len([e for e in self.br.events[self.n0:] if e.get("method") == "Network.requestWillBeSent" and e["params"]["request"]["method"] == "POST"
                    and e["params"]["request"]["url"].split("?")[0].endswith("/decisions")])

    def board(self, title, rgb):
        im = self.upload(C2.T.flat(40, 30, rgb), "keep.png")["id"]  # one picture per test: the class shares one workspace
        m = self.make(C2.T.item(1, image_id=im), title=title)
        self.open(m["id"])
        self.js(RB.HOLD3)
        return m, im

    def withdraw(self, im):
        st, r = self.c.call("POST", f"{self.base()}/board-images/{im}/source", {"base": 1, "state": "withdrawn"})
        self.assertEqual(st, 201, r)

    def state(self):
        return {"preview": self.js(f"({BOX} || {{dataset: {{}}}}).dataset.state || null"), "confirm_disabled": self.js(CONFIRM_DISABLED),
                "error": self.js("(document.querySelector('.cw-dialog [aria-live] .error') || {innerText: ''}).innerText")}

    def test_q2_q3_first_preview_loading_and_failed(self):
        m, _ = self.board("First preview fails (fictional)", (91, 120, 60))
        self.hold("GET", "/approval-preview")
        self.click("#mb-approve")
        self.br.wait("window.__q.length === 1")
        out = {"disabled_while_loading": self.js(CONFIRM_DISABLED)}
        self.release("net")
        self.br.wait(BOX + ".dataset.state === 'failed'")
        self.click("#dialog-confirm")
        self.br.pump(1.5)
        out |= {**self.state(), "requests": self.decisions(), "approved": self.stored(m["id"]).get("approved_revision")}
        note("s86_q2_q3_first_preview.json", out)
        self.assertEqual((out["disabled_while_loading"], out["preview"], out["confirm_disabled"], out["requests"], out["approved"]), (True, "failed", True, 0, None))

    def test_q4_failed_refresh_leaves_confirm_disabled(self):
        m, im = self.board("Refresh fails (fictional)", (92, 120, 60))
        self.click("#mb-approve")
        self.br.wait(READY)
        self.withdraw(im)
        self.hold("GET", "/approval-preview")
        self.click("#dialog-confirm")
        self.br.wait("window.__q.length === 1")  # the approval was refused (409) and the refresh is held
        out = {"disabled_while_refreshing": self.js(CONFIRM_DISABLED)}
        self.release("net")
        self.br.pump(1.5)
        out |= self.state()
        out["fingerprint_shown"] = self.js(f"{BOX}.dataset.state === 'ready'")
        self.click("#dialog-confirm")
        self.br.pump(1.0)
        out |= {"requests": self.decisions(), "approved": self.stored(m["id"]).get("approved_revision"), "errors": self.js("window.__errs")}
        note("s86_q4_failed_refresh.json", out)
        self.assertTrue(out["disabled_while_refreshing"], out)
        self.assertEqual((out["preview"], out["confirm_disabled"], out["fingerprint_shown"]), ("failed", True, False), out)
        self.assertIn("changed since the preview", out["error"])
        self.assertEqual((out["requests"], out["approved"]), (1, None), out)

    def test_q5_blocked_refresh_leaves_confirm_disabled(self):
        m, _ = self.board("Set aside after the preview (fictional)", (93, 120, 60))
        self.click("#mb-approve")
        self.br.wait(READY)
        fp1 = self.js(f"{BOX}.dataset.fingerprint")
        st, r = self.c.call("POST", f"{self.base()}/moodboards/{m['id']}/decisions", {"kind": "set_aside", "revision": 1})
        self.assertEqual(st, 201, r)
        n_api = self.decisions()  # the set-aside above went through the test client, not the page
        self.click("#dialog-confirm")
        self.br.wait("document.querySelector('.cw-dialog [aria-live] .error')")
        self.br.pump(1.5)
        out = {**self.state(), "blockers": self.js("(document.querySelector('[data-approval-blockers]') || {innerText: ''}).innerText"),
               "new_fingerprint": self.js(f"{BOX}.dataset.fingerprint") != fp1}
        self.click("#dialog-confirm")
        self.br.pump(1.0)
        out |= {"requests": self.decisions() - n_api, "approved": self.stored(m["id"]).get("approved_revision")}
        note("s86_q5_blocked_refresh.json", out)
        self.assertEqual((out["preview"], out["confirm_disabled"], out["new_fingerprint"]), ("ready", True, True), out)
        self.assertIn("set aside", out["blockers"])
        self.assertEqual((out["requests"], out["approved"]), (1, None), out)

    def test_q8_close_during_refresh(self):
        m, im = self.board("Closed during the refresh (fictional)", (94, 120, 60))
        self.click("#mb-approve")
        self.br.wait(READY)
        self.withdraw(im)
        self.hold("GET", "/approval-preview")
        self.click("#dialog-confirm")
        self.br.wait("window.__q.length === 1")
        self.click("#dialog-cancel")
        self.br.wait("!document.querySelector('.cw-dialog')")
        self.release("ok")
        self.br.pump(1.5)
        out = {"dialogs": self.js("document.querySelectorAll('dialog').length"), "errors": self.js("window.__errs"), "requests": self.decisions(),
               "approved": self.stored(m["id"]).get("approved_revision"), "page_state": self.js("document.querySelector('[data-testid=mb-state]').dataset.state"),
               "stored_state": self.stored(m["id"]).get("state")}
        note("s86_q8_close_during_refresh.json", out)
        self.assertEqual((out["dialogs"], out["errors"], out["requests"], out["approved"]), (0, [], 1, None), out)
        self.assertEqual((out["page_state"], out["stored_state"]), ("exploring", "exploring"), out)

    def test_q9_network_failure_needs_an_explicit_click(self):
        m, _ = self.board("Network failure (fictional)", (95, 120, 60))
        self.click("#mb-approve")
        self.br.wait(READY)
        self.hold("POST", "/decisions", send=False)
        self.click("#dialog-confirm")
        self.br.wait("window.__q.length === 1")
        out = {"disabled_while_sending": self.js(CONFIRM_DISABLED)}
        self.release("net")
        self.br.pump(1.5)
        out |= {**self.state(), "requests_after_failure": self.js("window.__log.filter(x => x.startsWith('POST ') && x.includes('/decisions')).length"),
                "approved_after_failure": self.stored(m["id"]).get("approved_revision")}
        self.click("#dialog-confirm")
        self.br.wait("document.querySelector('[data-testid=mb-state]').dataset.state === 'approved'")
        out |= {"requests_total": self.js("window.__log.filter(x => x.startsWith('POST ') && x.includes('/decisions')).length"),
                "approved": self.stored(m["id"]).get("approved_revision")}
        note("s86_q9_network_failure.json", out)
        self.assertEqual((out["disabled_while_sending"], out["preview"], out["confirm_disabled"]), (True, "ready", False), out)
        self.assertEqual((out["requests_after_failure"], out["approved_after_failure"], out["requests_total"], out["approved"]), (1, None, 2, 1), out)


if __name__ == "__main__":
    unittest.main()
