"""F4-D.4 in a real headless Chrome (docs/F4D4_ACCEPTANCE.md U4, U6, U8, U11 and I4): one PUT per Save through a lost answer and its Check, typed
text kept through a pending Check, closing an editor while its Check is pending, the board's honest lost-answer message, and the approval preview
dialog (bound to its preview, a fresh preview after a material change). Answers are held by the HOLD3 wrapper of the D.3R reproductions.
Synthetic records and fictional workspaces only."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4c2_browser as C2  # noqa: E402
import test_f4d3r_repro_browser as RB  # noqa: E402
from tests.harness import REPO, approve_via_preview  # noqa: E402

OUT = REPO / "evidence/f4d4"
PLAN = RB.PLAN
READY = "document.querySelector('[data-testid=approval-preview][data-state=ready]')"


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


class Inline(RB.Base):
    def puts(self):
        return self.js("window.__log.filter(x => x.startsWith('PUT ')).length")

    def receipts(self):
        return [tuple(r) for r in self.a.q("SELECT outcome, revision FROM edit_receipts ORDER BY created_at, operation")]

    def test_u4_u6_one_put_and_typing_during_check(self):
        self.scenes_editor()
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Sent once")
        base, earlier = self.plan_now()["revision"], len(self.receipts())
        self.hold("PUT", "/planning/plans/")
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait("window.__q.length === 1")
        self.release("lost")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-uncertain]')")
        self.hold("POST", "/edit-receipts/")
        self.click(f"{PLAN} [data-ie-check]")
        self.br.wait("window.__q.length === 2")  # the queue keeps the released save
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Typed during the check")
        self.release("ok", 1)
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-checked]')")
        now = self.plan_now()
        out = {"checked": self.js(f"document.querySelector('{PLAN} [data-ie-checked]').dataset.ieChecked"), "puts": self.puts(), "revision": now["revision"],
               "stored_title": now["content"]["script"]["scenes"][0]["title"], "typed_kept": self.title(0), "dirty": self.ed("plan", "dirty"),
               "receipts": self.receipts()[earlier:]}
        note("u4_u6_browser.json", out)
        self.assertEqual((out["checked"], out["puts"], out["revision"], out["stored_title"]), ("applied", 1, base + 1, "Sent once"))
        self.assertEqual((out["typed_kept"], out["dirty"]), ("Typed during the check", "yes"))
        self.assertEqual(out["receipts"], [("applied", base + 1)])

    def test_u8_close_while_check_pending(self):
        self.scenes_editor()
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Closing")
        base, earlier = self.plan_now()["revision"], len(self.receipts())  # the fixture is shared by the tests of this class
        self.hold("PUT", "/planning/plans/", send=False)
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait("window.__q.length === 1")
        self.release("net")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-uncertain]')")
        self.hold("POST", "/edit-receipts/")
        self.click(f"{PLAN} [data-ie-check]")
        self.br.wait("window.__q.length === 2")
        self.click(f"{PLAN} [data-ie-close]")
        self.br.wait("document.querySelector('[data-testid=unsaved-warning]')")
        self.dialog_ok()
        self.br.wait(f"!document.querySelector('{PLAN}')")
        self.release("ok", 1)
        self.br.pump(0.6)
        text = self.js("document.body.innerText")
        out = {"editors": self.js("document.querySelectorAll('[data-editor]').length"), "errors": self.js("window.__errs"), "revision": self.plan_now()["revision"],
               "claims": [w for w in ("cancelled", "Not saved", "failed", "Outcome unknown") if w in text], "receipts": self.receipts()[earlier:]}
        note("u8_close_during_check.json", out)
        self.assertEqual((out["editors"], out["errors"], out["revision"], out["claims"]), (0, [], base, []))
        self.assertEqual(out["receipts"], [("fenced", None)])


class Approval(RB.Base):
    def test_i4_plan_approval_dialog(self):
        a = self.a
        P = self.base()
        st, r = approve_via_preview(self.c.call, f"{P}/consultation/directions/{self.x['id']}/approve", {"revision": self.x["revision"]})
        self.assertEqual(st, 200, r)
        st, d = self.c.call("POST", f"{P}/planning/plans/{self.d['id']}/repin", {"revision": self.d["revision"]})
        self.assertEqual(st, 200, d)
        h = f"#/plan?brand={a.A}&project={a.pA}&plan={d['id']}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('#plan-approve')")
        self.js(RB.HOLD3)
        self.hold("GET", "/approval-preview")
        self.click("#plan-approve")
        self.br.wait("window.__q.length === 1")
        out = {"confirm_disabled_while_loading": self.js("document.querySelector('#dialog-confirm').disabled")}
        self.release("ok")
        self.br.wait(READY)
        fp1 = self.js("document.querySelector('[data-testid=approval-preview]').dataset.fingerprint")
        out |= {"artifact": self.js("document.querySelector('[data-approval-artifact]').dataset.approvalArtifact"),
                "confirm_enabled_when_ready": not self.js("document.querySelector('#dialog-confirm').disabled")}
        # a material change after the preview: a conversation reference to this plan
        cv = self.conv()
        st, ref = self.c.call("POST", f"/api/brands/{a.A}/conversations/{cv}/record-refs", {"kind": "plan", "record": d["id"]})
        self.assertEqual(st, 201, ref)
        self.click("#dialog-confirm")
        self.br.wait(".cw-dialog .error" and "document.querySelector('.cw-dialog .error')")
        self.br.wait(READY)
        fp2 = self.js("document.querySelector('[data-testid=approval-preview]').dataset.fingerprint")
        out |= {"refused_message": self.js("document.querySelector('.cw-dialog .error').innerText"), "status_after_refusal": self.c.call("GET", f"{P}/planning/plans/{d['id']}")[1]["status"],
                "new_preview": fp2 != fp1, "references_listed": self.js("document.querySelector('[data-impact=conversation_references]').innerText")}
        self.br.pump(0.2)
        self.click("#dialog-confirm")
        self.br.wait("!document.querySelector('.cw-dialog')")
        self.br.wait("document.querySelector('[data-testid=plan-state]') && document.querySelector('[data-testid=plan-state]').textContent === 'approved'")
        out["status_after_confirmation"] = self.c.call("GET", f"{P}/planning/plans/{d['id']}")[1]["status"]
        note("i4_approval_dialog.json", out)
        self.assertTrue(out["confirm_disabled_while_loading"])
        self.assertEqual(out["artifact"], f"plan:{d['id']}@{d['revision']}")
        self.assertTrue(out["confirm_enabled_when_ready"])
        self.assertIn("changed since the preview", out["refused_message"])
        self.assertEqual((out["status_after_refusal"], out["new_preview"], out["status_after_confirmation"]), ("draft", True, "approved"))
        self.assertIn("conversation references: 1", out["references_listed"])


class Board(C2.Base):
    def test_u11_board_lost_answer_is_unknown(self):
        m = self.make(C2.T.item(1, "text", text="start"), title="Lost answer (fictional)")
        self.open(m["id"])
        self.click("[data-item=mi_000001] .mb-open")
        self.br.type_into("#mb-reason", "written, answer lost")
        self.js("""(() => { const f = window.__fb = window.__fb || window.fetch; window.fetch = (u, o) => {
          if (((o && o.method) || 'GET') === 'PUT' && String(u).includes('/moodboards/')) { window.fetch = f; return f(u, o).then(() => { throw new TypeError('connection lost'); }); }
          return f(u, o); }; })()""")
        self.click("#mb-save")
        self.br.wait("document.querySelector('[data-testid=mb-kept]')")
        out = {"outcome": self.js("document.querySelector('[data-testid=mb-kept]').dataset.mbOutcome"), "message": self.text("[data-testid=mb-kept]"),
               "stored_revision": self.stored(m["id"])["current_revision"], "typed_kept": "written, answer lost" in self.text("[data-testid=mb-canvas]")}
        # saving again is refused (the board changed since revision 1) and shows what changed: no duplicate revision
        self.click("#mb-save")
        self.br.pump(1.0)
        out["revision_after_second_save"] = self.stored(m["id"])["current_revision"]
        note("u11_board_lost_answer.json", out)
        self.assertEqual((out["outcome"], out["stored_revision"], out["typed_kept"], out["revision_after_second_save"]), ("unknown", 2, True, 2))
        self.assertNotIn("Nothing was saved", out["message"])


if __name__ == "__main__":
    unittest.main()
