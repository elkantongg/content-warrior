"""CW-PARALLEL-SPECIALIST-RUN-CONTINUITY-01 T1-T9 (docs/SPECIALIST_RUN_CONTINUITY_ACCEPTANCE.md; criteria committed in 97ed393
before code) in headless Google Chrome (tests/cdp.py).

Deterministic controlled responses: an in-page `fetch` controller (CTL) holds a chosen request's response until the test releases
it, or reports a network failure without sending (`fail`) or after the server applied the request (`fail_after`). The server is
the real one with the TEST FIXTURE runtime (NOT AI) and pasted bridge text (NOT AI); all data FICTIONAL. Passing proves only the
Specialist runs block's ownership, single-flight and draft rules in the browser, not model behaviour or creative quality.
Writes no evidence or screenshot files (Q12: targeted runs must not rewrite tracked evidence).

AUTHORED, NOT EXECUTED: no test, syntax or CI run was authorised for this package (0 executed).
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_f3e import DECL, F3eBase, rep  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

# One-shot rules {method, path (exact pathname), mode: hold | fail | fail_after}; every fetch is logged with its parsed body.
CTL = r"""
(() => {
  if (window.__ctl) return "already";
  const real = window.fetch.bind(window);
  const ctl = window.__ctl = { rules: [], held: [], log: [] };
  window.fetch = (url, opts) => {
    const o = opts || {}, method = o.method || "GET", u = String(url), path = new URL(u, location.href).pathname;
    let body = null; try { body = o.body ? JSON.parse(o.body) : null; } catch (_) { body = o.body; }
    ctl.log.push({ method, path, body });
    const i = ctl.rules.findIndex(r => r.method === method && r.path === path);
    if (i < 0) return real(url, opts);
    const r = ctl.rules.splice(i, 1)[0];
    if (r.mode === "fail") return Promise.reject(new TypeError("Failed to fetch (test: request not sent)"));
    const sent = real(url, opts);
    if (r.mode === "fail_after") return sent.then(() => { throw new TypeError("Failed to fetch (test: response lost)"); });
    return new Promise((res, rej) => {
      const e = { method, path, settled: false };
      e.go = () => sent.then(v => { e.settled = true; res(v); }, x => { e.settled = true; rej(x); });
      ctl.held.push(e);
    });
  };
  return "installed";
})()
"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class RunsContinuity(F3eBase, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.br = Browser(width=1500, height=1400)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        super().tearDownClass()

    # ---------------------------------------------------------------- helpers
    def js(self, expr):
        return self.br.eval(expr)

    def base(self, b, p):
        return f"/api/brands/{b}/projects/{p}/specialist-runs"

    def setup_project(self, b=None):
        b = b or self.A
        p = self.proj(b)
        return b, p, self.route(b, p, ["script", "storyboard", "sound"])

    def open(self, b, p):
        br = self.br
        br.navigate(new_link(self.tmp / "data"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if self.js("document.body.dataset.workspace") != b:
            self.js(f"switchWorkspace({json.dumps(b)}, '#/brands')")
            br.wait_route("#/brands")
        self.assertEqual(self.js(CTL), "installed")
        self.goto(b, p)

    def goto(self, b, p):
        hsh = f"#/overview?brand={b}&project={p}"
        self.js(f"location.hash = {json.dumps(hsh)}")
        self.br.wait_route(hsh)
        self.br.wait("document.querySelector('[data-testid=runs-results] p, [data-testid=runs-results] [data-batch]')")

    def rule(self, method, path, mode="hold"):
        self.js(f"(__ctl.rules.push({{method: {json.dumps(method)}, path: {json.dumps(path)}, mode: {json.dumps(mode)}}}), true)")

    def wait_held(self, n):
        self.br.wait(f"__ctl.held.length >= {n}")

    def release(self, i):
        self.js(f"(__ctl.held[{i}].go(), true)")
        self.br.wait(f"__ctl.held[{i}].settled")
        self.br.pump(0.5)  # let api() parse the body and its caller continue

    def posts(self, path):
        return self.js(f"__ctl.log.filter(e => e.method === 'POST' && e.path === {json.dumps(path)}).map(e => e.body)")

    def gets(self, path):
        return self.js(f"__ctl.log.filter(e => e.method === 'GET' && e.path === {json.dumps(path)}).length")

    def tick(self, t):
        self.js(f"document.querySelector('input[data-run-task=\"{t}\"]').click()")

    def set_transport(self, value, event=True):
        ev = "s.dispatchEvent(new Event('change'));" if event else ""
        self.js(f"(() => {{ const s = document.querySelector('[data-testid=runs-transport]'); s.value = {json.dumps(value)}; {ev} return true; }})()")

    def click(self, sel):
        self.js(f"document.querySelector({json.dumps(sel)}).click()")

    def force_click(self, sel):  # bypass the disabled attribute to prove the in-code single-flight guard
        self.js(f"(() => {{ const x = document.querySelector({json.dumps(sel)}); x.disabled = false; x.click(); return true; }})()")

    def type_draft(self, rid, text, tool):
        self.js(f"""(() => {{
          for (const [sel, v] of [['[data-run-paste="{rid}"]', {json.dumps(text)}], ['[data-run-tool="{rid}"]', {json.dumps(tool)}]]) {{
            const x = document.querySelector(sel); x.value = v; x.dispatchEvent(new Event('input')); }}
          return true; }})()""")

    def preview_shown(self):
        return self.js("!!document.querySelector('[data-testid=runs-calls]')")

    def bridge_batch(self, b, p, tids):
        pv = self.preview(b, p, tids, "bridge")
        self.assertTrue(pv["eligible"], pv)
        return self.confirm(b, p, pv, tids, transport="bridge")

    def reply_for(self, run, key):
        text = rep(key)
        return text.replace("{request_id}", run["request_id"]) if run["kind"] == "proposal" else text

    def view(self, b, p):
        return self.call("GET", self.base(b, p))[1]

    # ---------------------------------------------------------------- T1-T3 preview ownership (C1)
    def test_t1_older_preview_response_is_discarded(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.tick(ts["sound"])
        self.set_transport("bridge")
        self.rule("POST", self.base(b, p) + "/preview")
        self.click("[data-testid=runs-preview-btn]")
        self.wait_held(1)
        self.click("[data-testid=runs-preview-btn]")  # the newer preview passes straight through
        self.br.wait("document.querySelector('[data-testid=runs-calls]')")
        self.js("(document.querySelector('[data-testid=runs-calls]').dataset.mark = 'newer', true)")
        self.release(0)
        self.assertEqual(self.js("document.querySelector('[data-testid=runs-calls]').dataset.mark"), "newer")
        self.assertEqual(self.js("document.querySelectorAll('[data-run-row]').length"), 1)

    def test_t2_order_change_discards_inflight_preview_and_confirm_posts_snapshot(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.set_transport("bridge")
        self.tick(ts["sound"])
        self.tick(ts["script"])
        self.rule("POST", self.base(b, p) + "/preview")
        self.click("[data-testid=runs-preview-btn]")
        self.wait_held(1)
        self.tick(ts["script"])  # untick while the preview is in flight (C1d)
        self.release(0)
        self.assertFalse(self.preview_shown())
        self.assertEqual(self.posts(self.base(b, p) + "/preview")[0]["task_ids"], [ts["sound"], ts["script"]])  # C1a snapshot sent
        self.click("[data-testid=runs-preview-btn]")
        self.br.wait("document.querySelector('[data-testid=runs-confirm]') && !document.querySelector('[data-testid=runs-confirm]').disabled")
        self.click("[data-testid=runs-confirm]")
        self.br.wait("document.querySelector('[data-batch]')")
        sent = self.posts(self.base(b, p))
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["task_ids"], [ts["sound"]])
        self.assertEqual(sent[0]["transport"], "bridge")
        self.assertEqual(self.view(b, p)["batches"][0]["task_ids"], [ts["sound"]])

    def test_t3_transport_change_discards_inflight_preview(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.set_transport("bridge")
        self.tick(ts["sound"])
        self.rule("POST", self.base(b, p) + "/preview")
        self.click("[data-testid=runs-preview-btn]")
        self.wait_held(1)
        self.set_transport("integrated")
        self.release(0)
        self.assertFalse(self.preview_shown())
        self.assertEqual(self.js("document.querySelector('[data-testid=runs-transport]').dataset.set"), "1")
        self.assertEqual(self.js("document.querySelector('[data-testid=runs-transport]').value"), "integrated")

    # ---------------------------------------------------------------- T4-T5 confirm (C2)
    def test_t4_double_confirm_sends_one_post_and_locks_inputs(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.set_transport("bridge")
        self.tick(ts["sound"])
        self.click("[data-testid=runs-preview-btn]")
        self.br.wait("document.querySelector('[data-testid=runs-confirm]') && !document.querySelector('[data-testid=runs-confirm]').disabled")
        self.rule("POST", self.base(b, p))
        self.click("[data-testid=runs-confirm]")
        self.wait_held(1)
        self.force_click("[data-testid=runs-confirm]")
        self.click("[data-testid=runs-preview-btn]")  # disabled: no preview while a confirm is in flight
        self.assertTrue(self.js("[...document.querySelectorAll('input[data-run-task]')].every(x => x.disabled)"))
        self.assertTrue(self.js("document.querySelector('[data-testid=runs-transport]').disabled"))
        self.assertEqual(len(self.posts(self.base(b, p))), 1)
        self.assertEqual(len(self.posts(self.base(b, p) + "/preview")), 1)
        self.release(0)
        self.br.wait("document.querySelector('[data-batch]')")
        self.assertFalse(self.preview_shown())
        self.assertFalse(self.js("document.querySelector('[data-testid=runs-transport]').disabled"))
        self.assertEqual(len(self.view(b, p)["batches"]), 1)

    def test_t5_unknown_outcome_check_then_explicit_same_key_retry(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.set_transport("integrated")
        self.tick(ts["sound"])
        self.click("[data-testid=runs-preview-btn]")
        self.br.wait("document.querySelector('[data-testid=runs-confirm]') && !document.querySelector('[data-testid=runs-confirm]').disabled")
        n0 = len(self.payloads())
        self.queue(rep("advice_plain"))
        g0 = self.gets(self.base(b, p))
        self.rule("POST", self.base(b, p), "fail_after")  # the server creates and runs the batch; the browser never hears back
        self.click("[data-testid=runs-confirm]")
        self.br.wait("document.querySelector('[data-testid=runs-unknown]')")
        self.assertIn("may or may not have been created", self.js("document.querySelector('[data-testid=runs-unknown]').textContent"))
        self.assertEqual(len(self.posts(self.base(b, p))), 1)  # no automatic retry
        self.assertIsNone(self.js("document.querySelector('[data-testid=runs-retry]')"))  # no retry before the read-only check
        self.assertEqual(self.gets(self.base(b, p)), g0)  # and no automatic refresh
        self.assertEqual(len(self.payloads()), n0 + 1)
        self.click("[data-testid=runs-check]")
        self.br.wait("document.querySelector('[data-testid=runs-retry]')")
        self.assertEqual(self.gets(self.base(b, p)), g0 + 1)
        self.assertEqual(len(self.posts(self.base(b, p))), 1)  # the check is GET only
        self.assertEqual(self.js("document.querySelectorAll('[data-batch]').length"), 1)
        self.click("[data-testid=runs-retry]")
        self.br.wait("!document.querySelector('[data-testid=runs-calls]')")
        sent = self.posts(self.base(b, p))
        self.assertEqual(len(sent), 2)
        self.assertEqual(sent[0], sent[1])  # identical body, same request key (F3-E.1 R6 replay)
        self.assertTrue(sent[0]["request_key"].startswith("rk-"))
        self.assertEqual(len(self.payloads()), n0 + 1)  # the replay made no new AI call
        self.assertEqual(len(self.view(b, p)["batches"]), 1)

    def test_t5b_known_refusal_spends_the_preview(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.set_transport("bridge")
        self.tick(ts["script"])
        self.click("[data-testid=runs-preview-btn]")
        self.br.wait("document.querySelector('[data-testid=runs-confirm]') && !document.querySelector('[data-testid=runs-confirm]').disabled")
        pl = self.draft(b, p)  # the founder edits the script elsewhere: the preview is now stale (as F3-E E3a)
        ct = pl["content"]
        ct["script"]["scenes"][2]["voiceover"] = "Edited by the founder (fictional)."
        st, d = self.call("PUT", f"/api/brands/{b}/projects/{p}/planning/plans/{pl['id']}",
                          {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        self.assertEqual(st, 200, d)
        self.click("[data-testid=runs-confirm]")
        self.br.wait("document.querySelector('[data-testid=runs-confirm-status] .error')")
        self.assertIn("stale", self.js("document.querySelector('[data-testid=runs-confirm-status]').textContent"))
        self.assertIn("Preview again", self.js("document.querySelector('[data-testid=runs-confirm-status]').textContent"))
        self.assertIsNone(self.js("document.querySelector('[data-testid=runs-unknown]')"))
        self.assertIsNone(self.js("document.querySelector('[data-testid=runs-retry]')"))
        self.assertTrue(self.js("document.querySelector('[data-testid=runs-confirm]').disabled"))
        self.assertEqual(len(self.posts(self.base(b, p))), 1)
        self.assertEqual(self.view(b, p)["batches"], [])

    # ---------------------------------------------------------------- T6-T8 loads, drafts, import/next (C3, C4)
    def test_t6_older_load_response_does_not_render(self):
        b, p, ts = self.setup_project()
        self.bridge_batch(b, p, [ts["script"]])
        self.bridge_batch(b, p, [ts["sound"]])
        v = self.view(b, p)["batches"]
        r_script = next(bt["runs"][0] for bt in v if bt["task_ids"] == [ts["script"]])
        r_sound = next(bt["runs"][0] for bt in v if bt["task_ids"] == [ts["sound"]])
        self.open(b, p)
        self.type_draft(r_sound["id"], self.reply_for(r_sound, "advice_plain"), DECL)
        self.rule("GET", self.base(b, p))  # the load after this import is held (it predates the script import)
        self.click(f'[data-run-import="{r_sound["id"]}"]')
        self.wait_held(1)
        self.type_draft(r_script["id"], self.reply_for(r_script, "script_update"), DECL)
        self.click(f'[data-run-import="{r_script["id"]}"]')
        self.br.wait(f"document.querySelector('[data-run=\"{r_script['id']}\"] [data-run-state]').dataset.runState !== 'awaiting_reply'")
        newer = self.js(f"document.querySelector('[data-run=\"{r_script['id']}\"] [data-run-state]').dataset.runState")
        self.release(0)
        self.assertEqual(self.js(f"document.querySelector('[data-run=\"{r_script['id']}\"] [data-run-state]').dataset.runState"), newer)
        self.assertIsNone(self.js(f"document.querySelector('[data-run-paste=\"{r_script['id']}\"]')"))

    def test_t7_bridge_draft_survives_refresh_and_is_dropped_after_import(self):
        b, p, ts = self.setup_project()
        self.bridge_batch(b, p, [ts["script"]])
        self.bridge_batch(b, p, [ts["sound"]])
        v = self.view(b, p)["batches"]
        r_script = next(bt["runs"][0] for bt in v if bt["task_ids"] == [ts["script"]])
        r_sound = next(bt["runs"][0] for bt in v if bt["task_ids"] == [ts["sound"]])
        self.open(b, p)
        self.type_draft(r_script["id"], "Unsent founder draft (fictional)", "fixture chat (fictional test, NOT AI)")
        self.type_draft(r_sound["id"], self.reply_for(r_sound, "advice_plain"), DECL)
        g0 = self.gets(self.base(b, p))
        self.click(f'[data-run-import="{r_sound["id"]}"]')  # an unrelated import refreshes the whole results list
        self.br.wait(f"__ctl.log.filter(e => e.method === 'GET' && e.path === {json.dumps(self.base(b, p))}).length > {g0}")
        self.br.wait(f"!document.querySelector('[data-run-paste=\"{r_sound['id']}\"]')")
        self.assertEqual(self.js(f"document.querySelector('[data-run-paste=\"{r_script['id']}\"]').value"), "Unsent founder draft (fictional)")
        self.assertEqual(self.js(f"document.querySelector('[data-run-tool=\"{r_script['id']}\"]').value"), "fixture chat (fictional test, NOT AI)")
        # a failed import (network failure, not sent) keeps the draft and shows one error, replaced not stacked (C4b)
        self.rule("POST", self.base(b, p) + "/import", "fail")
        self.rule("POST", self.base(b, p) + "/import", "fail")
        self.click(f'[data-run-import="{r_script["id"]}"]')
        self.br.wait(f"document.querySelector('[data-run-import-error=\"{r_script['id']}\"] .error')")
        self.click(f'[data-run-import="{r_script["id"]}"]')
        self.br.wait(f"!document.querySelector('[data-run-import=\"{r_script['id']}\"]').disabled")
        self.assertEqual(self.js(f"document.querySelectorAll('[data-run-import-error=\"{r_script['id']}\"] .error').length"), 1)
        self.assertEqual(self.js(f"document.querySelector('[data-run-paste=\"{r_script['id']}\"]').value"), "Unsent founder draft (fictional)")
        # successful import: the draft is gone from the next render
        self.type_draft(r_script["id"], self.reply_for(r_script, "script_update"), DECL)
        self.click(f'[data-run-import="{r_script["id"]}"]')
        self.br.wait(f"!document.querySelector('[data-run-paste=\"{r_script['id']}\"]')")

    def test_t8_double_import_and_double_next_send_one_post_each(self):
        b, p, ts = self.setup_project()
        bt = self.bridge_batch(b, p, [ts["script"], ts["sound"]])
        r1 = bt["runs"][0]
        n0 = len(self.payloads())
        self.open(b, p)
        self.type_draft(r1["id"], self.reply_for(r1, "script_update"), DECL)
        self.rule("POST", self.base(b, p) + "/import")
        self.click(f'[data-run-import="{r1["id"]}"]')
        self.wait_held(1)
        self.force_click(f'[data-run-import="{r1["id"]}"]')
        self.assertEqual(len(self.posts(self.base(b, p) + "/import")), 1)
        self.release(0)
        self.br.wait(f"document.querySelector('[data-run-next=\"{bt['id']}\"]')")
        self.rule("POST", self.base(b, p) + "/next")
        self.click(f'[data-run-next="{bt["id"]}"]')
        self.wait_held(2)
        self.force_click(f'[data-run-next="{bt["id"]}"]')
        self.assertEqual(len(self.posts(self.base(b, p) + "/next")), 1)
        self.release(1)
        self.br.wait(f"!document.querySelector('[data-run-next=\"{bt['id']}\"]')")
        runs = self.view(b, p)["batches"][0]["runs"]
        self.assertEqual(runs[1]["state"], "awaiting_reply")
        self.assertEqual(len(self.payloads()), n0)  # bridge: Content Warrior makes no model call

    # ---------------------------------------------------------------- T9 navigation and workspace (C1b, C3a, C3c)
    def test_t9_late_preview_after_project_change_and_no_draft_transfer(self):
        b, p, ts = self.setup_project()
        _, p2, _ = self.setup_project(b)
        bt = self.bridge_batch(b, p, [ts["script"]])
        r1 = bt["runs"][0]
        self.open(b, p)
        self.type_draft(r1["id"], "Draft that must stay in this view only (fictional)", "fixture chat (fictional test, NOT AI)")
        self.set_transport("bridge")
        self.tick(ts["sound"])
        self.rule("POST", self.base(b, p) + "/preview")
        self.click("[data-testid=runs-preview-btn]")
        self.wait_held(1)
        self.goto(b, p2)
        self.release(0)
        self.assertFalse(self.preview_shown())
        self.assertIsNone(self.js(f"document.querySelector('[data-run-paste=\"{r1['id']}\"]')"))
        self.goto(b, p)  # a new block: memory-only drafts are not restored (no persistence)
        self.assertEqual(self.js(f"document.querySelector('[data-run-paste=\"{r1['id']}\"]').value"), "")

    def test_t9b_late_responses_after_workspace_switch_render_nothing(self):
        b, p, ts = self.setup_project()
        other = self.ws()
        self.open(b, p)
        self.set_transport("bridge")
        self.tick(ts["sound"])
        self.rule("POST", self.base(b, p) + "/preview")
        self.click("[data-testid=runs-preview-btn]")
        self.wait_held(1)
        self.js(f"switchWorkspace({json.dumps(other)}, '#/brands')")
        self.br.wait_route("#/brands")
        self.release(0)
        self.assertFalse(self.preview_shown())
        self.assertIsNone(self.js("document.querySelector('[data-testid=runs] .error')"))


if __name__ == "__main__":
    unittest.main()
