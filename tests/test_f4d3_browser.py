"""F4-D.3 in a real headless Chrome (docs/F4D3_ACCEPTANCE.md S17-S23, V16, E1, E10, E11): plan and direction editors inside a project conversation beside a board,
stale editors, page and conversation editing the same record, request races, pinned references in the thread and the restore receipt. Responses are held
and released by the fetch wrapper of the F4-D.2R browser file. Synthetic records and fictional workspaces only."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4c3_browser as B3  # noqa: E402 - the name discovery uses
import test_f4d2r_browser as R2  # noqa: E402
from tests import test_f4d1 as D  # noqa: E402
from tests import test_f4d3 as S  # noqa: E402
from tests.harness import REPO  # noqa: E402

OUT = REPO / "evidence/f4d3"
PLAN, DIR = '[data-editor^="plan:"]', '[data-editor^="direction:"]'


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


class InlineBase(B3.Base):  # helpers of B3.Conversation borrowed, its tests not inherited (F4-D.3R: helpers apart from tests, for reuse)
    conv, hash, talk, start, say = B3.Conversation.conv, B3.Conversation.hash, B3.Conversation.talk, B3.Conversation.start, B3.Conversation.say
    def setUp(self):
        a = self.a
        for x in self.c.call("GET", f"{self.base()}/planning")[1]["plans"]:
            if x["status"] == "draft":
                a.plans.discard(a.A, a.pA, x["id"], x["revision"])
        for x in self.c.call("GET", f"{self.base()}/consultation")[1]["directions"]:
            if x["status"] == "draft":
                st, out = self.c.call("POST", f"{self.base()}/consultation/directions/{x['id']}/discard", {"revision": x["revision"]})
                self.assertEqual(st, 200, out)
        st, d = self.c.call("POST", f"{self.base()}/planning/plans", {"from": "new"})
        self.assertIn(st, (200, 201), d)
        self.d = self.put_plan(d, S.rich())
        st, x = self.c.call("POST", f"{self.base()}/consultation/directions", {"from": "brand_records"})
        self.assertEqual(st, 201, x)
        self.x = x

    def tearDown(self):
        self.js("(() => { window.__rx = null; (window.__held || []).forEach(x => x.go('ok')); window.fetch = window.__f || window.fetch; state.editors = []; state.inline = null; state.leave = null; state.guards = []; })()")
        self.br.pump(0.3)
        super().tearDown()

    # ---- helpers
    def put_plan(self, d, ct, made_in="page"):
        dv = [{"key": k} for k in ("treatment", "script", "storyboard", "shot_list", "schedule")]  # every document tab shows on the page
        st, out = self.c.call("PUT", f"{self.base()}/planning/plans/{d['id']}", {"revision": d["revision"], "deliverables": dv, "content": ct, "made_in": made_in})
        self.assertEqual(st, 200, out)
        return out

    def plan_now(self):
        return self.c.call("GET", f"{self.base()}/planning/plans/{self.d['id']}")[1]

    def edit(self, kind, scope):
        if not self.js("!!document.querySelector('[data-testid=ie-chooser]')"):
            self.click("#ie-open")
        self.br.wait("document.querySelector('#ie-scope') && document.querySelector('#ie-scope').options.length > 0")
        if self.js("document.querySelector('#ie-kind').value") != kind:
            self.choose("#ie-kind", kind)
            self.br.wait(f"[...document.querySelector('#ie-scope').options].some(o => o.value === {json.dumps(scope)})")
        self.choose("#ie-scope", scope)
        self.click("#ie-go")

    def opened(self, kind, scope):
        n = self.js("document.querySelectorAll('[data-editor]').length")
        self.edit(kind, scope)
        self.br.wait(f"document.querySelectorAll('[data-editor]').length === {n + 1}")
        return self.js(f"document.querySelector('[data-editor^=\"{kind}:\"]').dataset.editor")

    def ed(self, kind, what):
        return self.js(f"document.querySelector('[data-editor^=\"{kind}:\"]').dataset.{what}")

    def guard_text(self, go):
        self.js(go)
        self.br.wait("document.querySelector('[data-testid=unsaved-warning]')")
        t = self.text("[data-testid=unsaved-warning]")
        self.click("#dialog-cancel")
        self.br.wait("!document.querySelector('.cw-dialog')")
        return t

    visit = B3.Connected.visit


class Inline(InlineBase):
    # ---- S17, S18, V16, E10, E11
    def test_s17_s18_v16_e10_e11_several_editors(self):
        br, a = self.br, self.a
        cv, other = self.conv(), self.conv()
        self.talk(cv)
        before = a.state()
        self.click("#ie-open")
        br.wait("document.querySelector('#ie-scope') && document.querySelector('#ie-scope').options.length > 0")
        self.choose("#ie-kind", "direction")
        br.wait("[...document.querySelector('#ie-scope').options].some(o => o.value === 'group:atmosphere')")
        self.click("#rr-open")
        br.wait("document.querySelector('#rr-version') && document.querySelector('#rr-version').options.length > 0")
        self.assertEqual(a.state(), before)  # S17: choosers read only
        self.opened("plan", "item:sc_s0001")
        self.assertEqual(a.state(), before)  # S17: an open editor writes nothing
        self.assertEqual(self.js(f"[...document.querySelectorAll('{PLAN} [data-item]')].map(x => x.dataset.item)"), ["sc_s0001"])
        br.type_into(f'{PLAN} [data-item=sc_s0001] .sc-title', "Typed in the conversation")
        self.opened("direction", "group:atmosphere")
        br.type_into(f"{DIR} #atmo-note", "Direction words")
        mid = self.start("Board beside")
        br.type_into("#mb-intent", "board words")
        self.assertEqual((self.ed("plan", "dirty"), self.ed("direction", "dirty")), ("yes", "yes"))
        # saving one keeps the others' unsaved input
        self.click(f"{PLAN} [data-ie-save]")
        br.wait(f"document.querySelector('{PLAN} [data-ie-saved]')")
        now = self.plan_now()
        self.assertEqual((now["revision"], now["content"]["script"]["scenes"][0]["title"]), (self.d["revision"] + 1, "Typed in the conversation"))
        self.assertEqual(a.q("SELECT made_in FROM plan_revisions WHERE plan_id=? ORDER BY id DESC LIMIT 1", self.d["id"]), [(cv,)])
        self.assertEqual(self.js(f"[document.querySelector('{DIR} #atmo-note').value, document.querySelector('#mb-intent').value]"), ["Direction words", "board words"])
        self.assertEqual((self.ed("plan", "dirty"), self.ed("direction", "dirty")), ("no", "yes"))
        self.assertEqual(a.q("SELECT revision FROM directions WHERE id=?", self.x["id"]), [(self.x["revision"],)])
        self.assertEqual(self.stored(mid)["current_revision"], 1)
        # E10: the same record again focuses the first
        self.edit("plan", "section:scenes")
        br.wait("document.querySelector('[data-testid=ie-focused]')")
        self.assertEqual((self.js(f"document.querySelectorAll('{PLAN}').length"), self.js("document.activeElement.dataset.editor || ''").startswith("plan:")), (1, True))
        # V16, E11: every way out names each dirty editor
        br.type_into(f'{PLAN} [data-item=sc_s0001] .sc-title', "Typed again")
        out = {}
        for name, go in (("navigation", "location.hash = '#/projects'"), ("workspace", f"document.querySelector('#rail [data-ws={a.B}]').click()"),
                         ("conversation", f"document.querySelector('[data-conv={other}] button').click()")):
            t = out[name] = self.guard_text(go)
            for want in ("the plan editor", "the direction editor", "the moodboard"):
                self.assertIn(want, t, name)
            self.assertEqual(self.js("location.hash"), self.hash(cv), name)
        out["beforeunload_prevented"] = self.js("(() => { const e = new Event('beforeunload', {cancelable: true}); window.dispatchEvent(e); return e.defaultPrevented; })()")
        self.assertTrue(out["beforeunload_prevented"])
        out["native_tab_close"] = "checked as a cancelled beforeunload event only; the browser's own prompt cannot be driven headless"
        self.shot("s18_three_editors")
        note("v16_e11_guard.json", out)

    # ---- S19, E1
    def test_s19_e1_stale_editor(self):
        br = self.br
        cv = self.conv()
        self.talk(cv)
        self.opened("plan", "section:scenes")
        br.type_into(f'{PLAN} [data-item=sc_s0001] .sc-title', "Mine, not saved")
        ct = self.plan_now()["content"]
        ct["script"]["scenes"][2]["title"] = "From the page"
        page = self.put_plan(self.plan_now(), ct)
        self.click(f"{PLAN} [data-ie-save]")
        br.wait(f"document.querySelector('{PLAN}').dataset.stale === 'yes'")
        self.assertEqual(self.js(f"document.querySelector('{PLAN} [data-item=sc_s0001] .sc-title').value"), "Mine, not saved")
        self.assertIn(f"revision {page['revision']} exists", self.text(f"{PLAN} [data-ie-state]"))
        self.assertEqual(self.plan_now()["revision"], page["revision"])
        self.assertTrue(self.js(f"document.querySelector('{PLAN} [data-ie-save]').disabled"))
        self.click(f"{PLAN} [data-ie-refresh]")
        br.wait(f"document.querySelector('{PLAN} [data-ie-msg]').textContent.includes('loading it discards')")
        self.click(f"{PLAN} [data-ie-reload]")
        br.wait("document.querySelector('[data-testid=unsaved-warning]')")
        named = self.text("[data-testid=unsaved-warning]")
        self.assertIn("the plan editor", named)
        self.dialog_ok()
        br.wait(f"document.querySelector('{PLAN} [data-ie-loaded]')")
        self.assertEqual((self.ed("plan", "base"), self.ed("plan", "stale")), (str(page["revision"]), "no"))
        self.assertEqual(self.js(f"[...document.querySelectorAll('{PLAN} .sc-title')].map(x => x.value)")[2], "From the page")
        note("s19_stale.json", {"page_revision": page["revision"], "named": named})

    # ---- S20
    def test_s20_page_and_conversation_same_record(self):
        br = self.br
        cv = self.conv()
        self.talk(cv)
        self.opened("plan", "field:key_message")
        self.assertEqual(self.js(f"[...document.querySelectorAll('{PLAN} .tf')].map(x => x.dataset.field)"), ["key_message"])
        br.type_into(f"{PLAN} #tf-key_message", "Said in the conversation")
        self.click(f"{PLAN} [data-ie-save]")
        br.wait(f"document.querySelector('{PLAN} [data-ie-saved]')")
        self.click(f"{PLAN} [data-ie-close]")
        br.wait(f"!document.querySelector('{PLAN}')")
        self.visit(f"#/plan?{B3.Connected.q(self)}&plan={self.d['id']}", "document.querySelector('[data-tab=treatment]')")
        self.click("[data-tab=treatment]")
        br.wait("document.querySelector('#tf-key_message')")
        self.assertEqual(self.js("document.querySelector('#tf-key_message').value"), "Said in the conversation")
        br.type_into("#tf-key_message", "Written on the page")
        self.click("#plan-save")
        br.wait("document.querySelector('[data-testid=plan-saved]')")
        page = self.plan_now()
        self.assertEqual(page["content"]["treatment"]["fields"]["key_message"]["text"], "Written on the page")
        self.assertEqual(self.a.q("SELECT made_in FROM plan_revisions WHERE plan_id=? ORDER BY id DESC LIMIT 2", self.d["id"]), [("page",), (cv,)])
        self.talk(cv)
        self.opened("plan", "field:key_message")
        self.assertEqual(self.js(f"document.querySelector('{PLAN} #tf-key_message').value"), "Written on the page")
        # a clean editor loads a newer page revision on Refresh
        ct = page["content"]
        ct["treatment"]["fields"]["key_message"]["text"] = "Again from the page"
        again = self.put_plan(page, ct)
        self.click(f"{PLAN} [data-ie-refresh]")
        br.wait(f"document.querySelector('{PLAN} [data-ie-loaded]')")
        self.assertEqual((self.ed("plan", "base"), self.js(f"document.querySelector('{PLAN} #tf-key_message').value")), (str(again["revision"]), "Again from the page"))

    # ---- S21
    def test_s21_races(self):
        br, a = self.br, self.a
        cv, other = self.conv(), self.conv()
        self.talk(cv)
        self.click("#ie-open")
        br.wait("document.querySelector('#ie-scope') && document.querySelector('#ie-scope').options.length > 0")
        self.choose("#ie-scope", "section:scenes")
        self.js(R2.HOLD2)
        self.js("window.__rx = '/planning$'")
        self.click("#ie-go")
        br.wait("window.__held.length >= 1")
        self.js("window.__rx = null")
        self.talk(other)  # leave while the editor is being opened
        self.js("window.__held.forEach(x => x.go('ok'))")
        br.pump(0.8)
        out = {"editors_after_leaving_open": self.js("document.querySelectorAll('[data-editor]').length + (state.editors || []).length"), "errors": self.js("window.__errs")}
        self.assertEqual(out["editors_after_leaving_open"], 0)
        # double Save: one request
        self.talk(cv)
        self.opened("plan", "section:scenes")
        br.type_into(f'{PLAN} [data-item=sc_s0001] .sc-title', "Once")
        self.js("window.__log = []")
        self.js(f"(() => {{ const s = document.querySelector('{PLAN} [data-ie-save]'); s.click(); s.disabled = false; s.click(); }})()")
        br.wait(f"document.querySelector('{PLAN} [data-ie-saved]')")
        out["save_requests_double_click"] = self.js("window.__log.filter(x => x.startsWith('PUT ')).length")
        self.assertEqual(out["save_requests_double_click"], 1)
        # close while a save is in flight: the save happens, nothing is drawn into the gone editor
        rev = self.plan_now()["revision"]
        br.type_into(f'{PLAN} [data-item=sc_s0001] .sc-title', "Closed while saving")
        self.js("window.__rx = '/planning/plans/'")
        self.click(f"{PLAN} [data-ie-save]")
        br.wait("window.__held.length >= 1")
        self.click(f"{PLAN} [data-ie-close]")
        br.wait("document.querySelector('[data-testid=unsaved-warning]')")
        self.dialog_ok()
        br.wait(f"!document.querySelector('{PLAN}')")
        self.js("window.__rx = null; window.__held.forEach(x => x.go('ok'))")
        br.pump(0.8)
        out["after_close_while_saving"] = {"editors": self.js("document.querySelectorAll('[data-editor]').length"), "revision": self.plan_now()["revision"], "errors": self.js("window.__errs")}
        self.assertEqual(out["after_close_while_saving"]["editors"], 0)
        self.assertEqual(out["after_close_while_saving"]["revision"], rev + 1)
        self.assertEqual(out["after_close_while_saving"]["errors"], [])
        self.assertEqual(a.q("SELECT made_in FROM plan_revisions WHERE plan_id=? ORDER BY id DESC LIMIT 1", self.d["id"]), [(cv,)])
        note("s21_races.json", out)

    # ---- S22, S8
    def test_s22_references_in_the_thread(self):
        br, a = self.br, self.a
        cv = self.conv()
        self.talk(cv)
        revs = a.q("SELECT COUNT(*) FROM plan_revisions")
        self.say("A message before the reference")
        self.assertEqual(a.q("SELECT COUNT(*) FROM plan_revisions"), revs)  # S8: a message writes no revision
        msgs = a.q("SELECT * FROM messages WHERE conversation_id=?", cv)
        self.click("#rr-open")
        br.wait("document.querySelector('#rr-scope') && document.querySelector('#rr-scope').options.length > 0")
        addr = f"plan:{self.d['id']}@{self.d['revision']}"
        self.assertIn(addr, self.js("[...document.querySelector('#rr-version').options].map(o => o.value)"))
        self.choose("#rr-version", addr)
        br.wait("[...document.querySelector('#rr-scope').options].some(o => o.value === 'section:scenes')")
        self.choose("#rr-scope", "section:scenes")
        self.click("#rr-pin")
        br.wait("document.querySelector('.rr-ref')")
        self.assertEqual(self.js("document.querySelector('.rr-ref').dataset.states"), "current")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=conv-messages] > li')].map(x => x.dataset.message ? 'message' : x.classList.contains('rr-ref') ? 'ref' : 'other')"),
                         ["message"] * len(msgs) + ["ref"])
        self.click(".rr-ref [data-rr-show]")
        br.wait("!document.querySelector('.rr-ref [data-rr-content]').hidden")
        self.assertIn("digest verified", self.text(".rr-ref [data-rr-content]"))
        # saved here, then the reference is behind
        self.opened("plan", "section:scenes")
        br.type_into(f'{PLAN} [data-item=sc_s0001] .sc-title', "Later words")
        self.click(f"{PLAN} [data-ie-save]")
        br.wait(f"document.querySelector('{PLAN} [data-ie-saved]')")
        saved = f"plan:{self.d['id']}@{self.d['revision'] + 1}"
        br.wait(f"document.querySelector('.rr-saved[data-saved-address=\"{saved}\"]') && document.querySelector('.rr-ref').dataset.states.includes('changed_since')")
        self.assertIn(f"revision {self.d['revision'] + 1}", self.text(f".rr-saved[data-saved-address=\"{saved}\"]"))
        self.assertEqual(a.q("SELECT * FROM messages WHERE conversation_id=?", cv), msgs)  # S8: a save writes no message
        self.shot("s22_reference_and_saved_here")
        self.click(".rr-ref [data-rr-renew]")
        br.wait("document.querySelectorAll('.rr-ref').length === 2")
        self.assertEqual(sorted(self.js("[...document.querySelectorAll('.rr-ref')].map(x => x.dataset.withdrawn)")), ["no", "yes"])
        self.click(".rr-ref[data-withdrawn=no] [data-rr-withdraw]")
        br.wait("document.querySelectorAll('.rr-ref[data-withdrawn=yes]').length === 2")
        rows = a.q("SELECT revision, scope, renews IS NOT NULL, withdraw_reason FROM record_refs WHERE conversation_id=? ORDER BY rowid", cv)
        self.assertEqual([r[:3] for r in rows], [(self.d["revision"], "section:scenes", 0), (self.d["revision"] + 1, "section:scenes", 1)])
        self.assertTrue(rows[0][3].startswith("renewed at"))
        note("s22_thread.json", {"rows": rows})


# ---- S23: the restore panel asks its receipt
class Receipt(B3.Base):  # helpers of R2.Panel borrowed, its tests not inherited
    P = R2.Panel
    visit, q, records, put_plan, setup_plan, A, parts, tick, release = P.visit, P.q, P.records, P.put_plan, P.setup_plan, P.A, P.parts, P.tick, P.release
    preview_now, confirm_state, msg, count, lost = P.preview_now, P.confirm_state, P.msg, P.count, P.lost

    def tearDown(self):  # as R2.Panel.tearDown (its super() is bound to its own class)
        self.js("(() => { window.__rx = null; window.__failrx = null; (window.__held || []).forEach(x => x.go('ok')); window.fetch = window.__f || window.fetch; state.formDirty = false; })()")
        self.br.pump(0.3)
        self.js("(() => { const d = document.querySelector('dialog[data-testid=versions]'); if (d) d.close(); })()")
        super().tearDown()
    def test_s23_receipt_reconciliation(self):
        out = {}
        for mode in ("lost", "net"):
            d, res = self.lost(mode)
            res["receipts"] = self.a.q("SELECT outcome, address IS NOT NULL FROM restore_receipts ORDER BY rowid DESC LIMIT 1")
            res["check_requests"] = self.count("^POST .*/restore/plan/operations/ro_[0-9a-f]{16}/check$")
            out[mode] = res
            self.tearDown()
        note("s23_receipts.json", out)
        self.assertIn("Restored (found by its receipt)", out["lost"]["reconciled"])
        self.assertEqual(out["lost"]["receipts"], [("applied", 1)])
        self.assertIn("Not restored", out["net"]["reconciled"])
        self.assertEqual(out["net"]["receipts"], [("fenced", 0)])
        for mode in out:
            self.assertEqual((out[mode]["check_requests"], out[mode]["commit_requests"]), (1, 1), mode)


if __name__ == "__main__":
    unittest.main()
