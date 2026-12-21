"""CW-PARALLEL-SPECIALIST-RUN-CONTINUITY-01 T1-T9 and -02 T10-T18 (docs/SPECIALIST_RUN_CONTINUITY_ACCEPTANCE.md; criteria committed in 97ed393
before code) in headless Google Chrome (tests/cdp.py).

Deterministic controlled responses: an in-page `fetch` controller (CTL) holds a chosen request's response until the test releases
it, or reports a network failure without sending (`fail`) or after the server applied the request (`fail_after`). -02 adds
`fake` (an INJECTED response, never sent: it is not a server fact) and `map` (the real response, rewritten by a test function, e.g.
to drop a batch as if capped out of the latest-20 list). The server is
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
    const js = { "Content-Type": "application/json" };
    if (r.mode === "fake") return Promise.resolve(new Response(JSON.stringify(r.body), { status: r.status, headers: js }));
    const sent = real(url, opts);
    if (r.mode === "fail_after") return sent.then(() => { throw new TypeError("Failed to fetch (test: response lost)"); });
    if (r.mode === "map") return sent.then(async res => {
      const d = await res.json();
      return new Response(JSON.stringify(new Function("d", r.fn)(d)), { status: res.status, headers: js });
    });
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

    def rule_fake(self, method, path, status, body):  # INJECTED response; the request is not sent
        self.js(f"(__ctl.rules.push({{method: {json.dumps(method)}, path: {json.dumps(path)}, mode: 'fake', status: {status}, body: {json.dumps(body)}}}), true)")

    def rule_map(self, method, path, fn):  # the real response, rewritten by `fn` (body of function(d))
        self.js(f"(__ctl.rules.push({{method: {json.dumps(method)}, path: {json.dumps(path)}, mode: 'map', fn: {json.dumps(fn)}}}), true)")

    def drop_batch(self, bid):
        return f"d.batches = d.batches.filter(x => x.id !== {json.dumps(bid)}); return d;"

    def unknown_bridge_confirm(self, b, p, t):  # the server creates the batch (no AI call: bridge); the browser never hears back
        self.set_transport("bridge")
        self.tick(t)
        self.click("[data-testid=runs-preview-btn]")
        self.br.wait("document.querySelector('[data-testid=runs-confirm]') && !document.querySelector('[data-testid=runs-confirm]').disabled")
        self.rule("POST", self.base(b, p), "fail_after")
        self.click("[data-testid=runs-confirm]")
        self.br.wait("document.querySelector('[data-testid=runs-unknown]')")

    def unknown_text(self):
        return self.js("document.querySelector('[data-testid=runs-confirm-status]').textContent")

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
        # a refused import keeps the draft and shows one error, replaced not stacked (C4b). Changed in -02: a network failure is
        # now an unknown outcome (K8), so the refusal is an INJECTED 409 (not sent; not a server fact)
        refusal = {"error": "test: injected refusal; this run is not waiting for a reply"}
        self.rule_fake("POST", self.base(b, p) + "/import", 409, refusal)
        self.rule_fake("POST", self.base(b, p) + "/import", 409, refusal)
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

    # ---------------------------------------------------------------- -02 T10-T18 (K1-K10; authored, 0 executed)
    def test_t10_failed_check_keeps_unknown_then_recheck_offers_retry(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.unknown_bridge_confirm(b, p, ts["sound"])
        self.rule("GET", self.base(b, p), "fail")  # K2: the check itself fails (not sent)
        self.click("[data-testid=runs-check]")
        self.br.wait("document.querySelector('[data-testid=runs-unknown]') && document.querySelector('[data-testid=runs-unknown]').textContent.includes('did not complete')")
        self.assertIsNone(self.js("document.querySelector('[data-testid=runs-retry]')"))
        self.assertFalse(self.js("document.querySelector('[data-testid=runs-check]').disabled"))
        self.assertEqual(len(self.posts(self.base(b, p))), 1)  # nothing retried
        self.click("[data-testid=runs-check]")
        self.br.wait("document.querySelector('[data-testid=runs-retry]')")
        self.assertEqual(len(self.posts(self.base(b, p))), 1)

    def test_t11_superseded_check_is_not_success_and_capped_list_is_disclosed(self):
        b, p, ts = self.setup_project()
        r1 = self.bridge_batch(b, p, [ts["script"]])["runs"][0]
        self.open(b, p)
        self.unknown_bridge_confirm(b, p, ts["sound"])
        self.rule("GET", self.base(b, p))  # the check's GET is held
        self.click("[data-testid=runs-check]")
        self.wait_held(1)
        g0 = self.gets(self.base(b, p))
        self.type_draft(r1["id"], self.reply_for(r1, "script_update"), DECL)
        self.click(f'[data-run-import="{r1["id"]}"]')  # its refresh is a newer load
        self.br.wait(f"__ctl.log.filter(e => e.method === 'GET' && e.path === {json.dumps(self.base(b, p))}).length > {g0}")
        self.br.wait(f"!document.querySelector('[data-run-paste=\"{r1['id']}\"]')")
        self.release(0)
        self.br.wait("document.querySelector('[data-testid=runs-unknown]').textContent.includes('did not complete')")
        self.assertIsNone(self.js("document.querySelector('[data-testid=runs-retry]')"))
        self.click("[data-testid=runs-check]")
        self.br.wait("document.querySelector('[data-testid=runs-retry]')")
        self.assertIn("at most the 20 most recent batches", self.unknown_text())
        self.assertIn("cannot prove", self.unknown_text())

    def test_t12_unknown_confirm_survives_input_changes_and_abandon_needs_acknowledgment(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.unknown_bridge_confirm(b, p, ts["sound"])
        key = self.js("document.querySelector('[data-testid=runs-unknown]').dataset.requestKey")
        self.assertTrue(key.startswith("rk-"))
        self.assertTrue(self.js("[...document.querySelectorAll('input[data-run-task]')].every(x => x.disabled)"))
        self.assertTrue(self.js("document.querySelector('[data-testid=runs-transport]').disabled"))
        self.assertTrue(self.js("document.querySelector('[data-testid=runs-preview-btn]').disabled"))
        self.force_click(f'input[data-run-task="{ts["script"]}"]')  # a stale/forced control cannot change the inputs
        self.assertFalse(self.js(f"document.querySelector('input[data-run-task=\"{ts['script']}\"]').checked"))
        self.set_transport("integrated")
        self.assertEqual(self.js("document.querySelector('[data-testid=runs-transport]').value"), "bridge")
        self.force_click("[data-testid=runs-preview-btn]")
        self.force_click("[data-testid=runs-confirm]")
        self.assertEqual(len(self.posts(self.base(b, p) + "/preview")), 1)
        self.assertEqual(len(self.posts(self.base(b, p))), 1)
        self.assertEqual(self.js("document.querySelector('[data-testid=runs-unknown]').dataset.requestKey"), key)  # notice and key kept
        self.force_click("[data-testid=runs-abandon]")  # without the acknowledgment nothing happens
        self.assertIsNotNone(self.js("document.querySelector('[data-testid=runs-unknown]')"))
        self.click("[data-testid=runs-abandon-ack]")
        self.click("[data-testid=runs-abandon]")
        self.br.wait("document.querySelector('[data-testid=runs-abandoned]')")
        self.assertIn("may run these tasks again", self.js("document.querySelector('[data-testid=runs-abandoned]').textContent"))
        self.assertFalse(self.js("document.querySelector('[data-testid=runs-transport]').disabled"))
        self.assertFalse(self.preview_shown())
        self.assertEqual(len(self.posts(self.base(b, p))), 1)  # abandoning sends nothing

    def test_t13_refusal_classes_postcommit_like_409_and_malformed_2xx_are_unknown(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.set_transport("bridge")
        self.tick(ts["sound"])
        cases = [  # INJECTED responses (not server facts): status, body, expected class
            (409, {"error": "the previous run is waiting for its reply; paste it first (runs are sequential)"}, "unknown"),
            (400, {"error": "test: injected validation error"}, "unknown"),
            (200, {"ok": True}, "unknown"),
            (409, {"error": "stale: the tasks or their inputs changed since the preview; nothing was created or sent. Preview again"}, "refused"),
        ]
        for status, body, want in cases:
            self.click("[data-testid=runs-preview-btn]")
            self.br.wait("document.querySelector('[data-testid=runs-confirm]') && !document.querySelector('[data-testid=runs-confirm]').disabled")
            self.rule_fake("POST", self.base(b, p), status, body)
            self.click("[data-testid=runs-confirm]")
            if want == "unknown":
                self.br.wait("document.querySelector('[data-testid=runs-unknown]')")
                self.assertNotIn("Nothing was created", self.unknown_text())
                self.click("[data-testid=runs-abandon-ack]")
                self.click("[data-testid=runs-abandon]")
                self.br.wait("document.querySelector('[data-testid=runs-abandoned]')")
            else:
                self.br.wait("document.querySelector('[data-testid=runs-confirm-status] .error')")
                self.assertIsNone(self.js("document.querySelector('[data-testid=runs-unknown]')"))
                self.assertIn("Nothing was created", self.unknown_text())
                self.assertTrue(self.js("document.querySelector('[data-testid=runs-confirm]').disabled"))
        self.assertEqual(self.view(b, p)["batches"], [])  # every response above was injected; nothing reached the server

    def test_t14_transport_default_frozen_while_confirm_in_flight(self):
        b, p, ts = self.setup_project()
        r1 = self.bridge_batch(b, p, [ts["script"]])["runs"][0]
        self.assertTrue(self.view(b, p)["runtime_gate"]["allowed"])  # precondition: the default would be integrated
        self.open(b, p)
        self.set_transport("bridge", event=False)  # not an explicit choice: dataset.set stays empty
        self.tick(ts["sound"])
        self.click("[data-testid=runs-preview-btn]")
        self.br.wait("document.querySelector('[data-testid=runs-confirm]') && !document.querySelector('[data-testid=runs-confirm]').disabled")
        self.rule("POST", self.base(b, p))
        self.click("[data-testid=runs-confirm]")
        self.wait_held(1)
        g0 = self.gets(self.base(b, p))
        self.type_draft(r1["id"], self.reply_for(r1, "script_update"), DECL)
        self.click(f'[data-run-import="{r1["id"]}"]')  # its refresh runs while the confirm is in flight
        self.br.wait(f"__ctl.log.filter(e => e.method === 'GET' && e.path === {json.dumps(self.base(b, p))}).length > {g0}")
        self.br.wait(f"!document.querySelector('[data-run-paste=\"{r1['id']}\"]')")
        self.assertEqual(self.js("document.querySelector('[data-testid=runs-transport]').value"), "bridge")
        self.assertTrue(self.preview_shown())
        self.release(0)
        self.br.wait("document.querySelector('[data-testid=runs-confirmed]')")
        self.assertEqual(self.posts(self.base(b, p))[0]["transport"], "bridge")

    def test_t15_pending_run_without_blocks_confirm_and_a_second_run_without(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.set_transport("bridge")
        self.tick(ts["storyboard"])
        self.tick(ts["sound"])
        self.click("[data-testid=runs-preview-btn]")
        self.br.wait(f"document.querySelector('[data-run-row=\"{ts['storyboard']}\"] [data-run-without]')")
        rw = f"/api/brands/{b}/projects/{p}/office/tasks/{ts['storyboard']}/run-without"
        self.rule("POST", rw)
        self.click(f'[data-run-row="{ts["storyboard"]}"] [data-run-without="{ts["script"]}"]')
        self.wait_held(1)
        self.assertTrue(self.js("document.querySelector('[data-testid=runs-preview-btn]').disabled"))
        self.assertTrue(self.js("[...document.querySelectorAll('input[data-run-task]')].every(x => x.disabled)"))
        self.assertTrue(self.js("document.querySelector('[data-testid=runs-confirm]').disabled"))
        self.force_click(f'[data-run-row="{ts["storyboard"]}"] [data-run-without="{ts["script"]}"]')
        self.force_click("[data-testid=runs-confirm]")
        self.assertEqual(len(self.posts(rw)), 1)
        self.assertEqual(len(self.posts(self.base(b, p))), 0)
        self.release(0)
        self.br.wait(f"document.querySelector('[data-run-row=\"{ts['storyboard']}\"]') && document.querySelector('[data-run-row=\"{ts['storyboard']}\"]').dataset.refused === ''")
        self.assertFalse(self.js("document.querySelector('[data-testid=runs-confirm]').disabled"))

    def test_t16_block_detached_before_first_response_renders_nothing(self):
        b, p, ts = self.setup_project()
        _, p2, _ = self.setup_project(b)
        self.bridge_batch(b, p, [ts["script"]])
        self.open(b, p2)
        self.rule("GET", self.base(b, p))  # the first load of the next block is held before it is ever answered
        hsh = f"#/overview?brand={b}&project={p}"
        self.js(f"location.hash = {json.dumps(hsh)}")
        self.wait_held(1)
        self.goto(b, p2)
        self.release(0)
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=runs]').length"), 1)
        self.assertIsNone(self.js("document.querySelector('[data-testid=runs] [data-batch]')"))  # p2 has no batch; p's never renders here
        self.assertIsNone(self.js("document.querySelector('[data-testid=runs] .error')"))

    def test_t17_draft_kept_when_run_absent_from_list_and_frozen_while_import_pending(self):
        b, p, ts = self.setup_project()
        bx = self.bridge_batch(b, p, [ts["script"]])
        r1 = bx["runs"][0]
        r2 = self.bridge_batch(b, p, [ts["sound"]])["runs"][0]
        st, d = self.call("POST", f"/api/brands/{b}/projects/{p}/office/tasks/{ts['storyboard']}/run-without", {"upstream_task_id": ts["script"]})
        self.assertEqual(st, 201, d)
        r3 = self.bridge_batch(b, p, [ts["storyboard"]])["runs"][0]
        self.open(b, p)
        self.type_draft(r1["id"], "Keep me (fictional draft)", "fixture chat (fictional test, NOT AI)")
        reply3 = self.reply_for(r3, "storyboard_add")
        self.type_draft(r3["id"], reply3, DECL)
        self.rule("POST", self.base(b, p) + "/import")
        self.click(f'[data-run-import="{r3["id"]}"]')
        self.wait_held(1)
        self.assertTrue(self.js(f"document.querySelector('[data-run-paste=\"{r3['id']}\"]').readOnly"))
        self.type_draft(r2["id"], self.reply_for(r2, "advice_plain"), DECL)
        self.rule_map("GET", self.base(b, p), self.drop_batch(bx["id"]))  # as if capped out of the latest-20 list
        self.click(f'[data-run-import="{r2["id"]}"]')
        self.br.wait(f"!document.querySelector('[data-run-paste=\"{r2['id']}\"]')")
        self.assertIsNone(self.js(f"document.querySelector('[data-run-paste=\"{r1['id']}\"]')"))
        self.assertTrue(self.js(f"document.querySelector('[data-run-paste=\"{r3['id']}\"]').readOnly"))  # re-rendered, still frozen
        self.assertEqual(self.js(f"document.querySelector('[data-run-paste=\"{r3['id']}\"]').value"), reply3)
        self.assertTrue(self.js(f"document.querySelector('[data-run-import=\"{r3['id']}\"]').disabled"))
        self.release(0)
        self.br.wait(f"!document.querySelector('[data-run-paste=\"{r3['id']}\"]') && document.querySelector('[data-run-paste=\"{r1['id']}\"]')")
        self.assertEqual(self.js(f"document.querySelector('[data-run-paste=\"{r1['id']}\"]').value"), "Keep me (fictional draft)")

    def test_t18_confirmed_success_with_failed_refresh_is_reported_accurately(self):
        b, p, ts = self.setup_project()
        self.open(b, p)
        self.set_transport("bridge")
        self.tick(ts["sound"])
        self.click("[data-testid=runs-preview-btn]")
        self.br.wait("document.querySelector('[data-testid=runs-confirm]') && !document.querySelector('[data-testid=runs-confirm]').disabled")
        self.rule("GET", self.base(b, p), "fail")
        self.click("[data-testid=runs-confirm]")
        self.br.wait("document.querySelector('[data-testid=runs-refresh-failed]')")
        self.assertIn("Confirmed: batch", self.js("document.querySelector('[data-testid=runs-refresh-failed]').textContent"))
        self.assertIn("Nothing was repeated", self.js("document.querySelector('[data-testid=runs-refresh-failed]').textContent"))
        self.assertIsNone(self.js("document.querySelector('[data-testid=runs-unknown]')"))
        self.assertEqual(len(self.posts(self.base(b, p))), 1)
        self.click("[data-testid=runs-refresh]")
        self.br.wait("document.querySelector('[data-batch]') && !document.querySelector('[data-testid=runs-refresh-failed]')")
        self.assertEqual(len(self.posts(self.base(b, p))), 1)
        self.assertEqual(len(self.view(b, p)["batches"]), 1)


if __name__ == "__main__":
    unittest.main()
