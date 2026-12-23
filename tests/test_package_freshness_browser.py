"""CW-PARALLEL-PACKAGE-FRESHNESS-02 (docs/PARALLEL_PACKAGE_FRESHNESS.md PF12-PF26, plus PF1-PF11): behaviour of the work-package
view in the real app, in the existing Chrome/CDP harness (skips only when Chrome is absent, like every existing browser test).

The package GET (and the bridge POST) are routed through an in-page controllable `fetch` so each response can be held, released
in any order, replaced by a crafted body or rejected. Crafted bodies are TEST FIXTURES derived from the real package response.
Workspaces are FICTIONAL. Nothing is sent anywhere; no AI.
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fictional import HALDEN, HALDEN_BRIEF, NORTHBOUND  # noqa: E402
from harness import CHROME, Client, Server, approve_via_preview  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from test_w2b import fill_plan  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

HOOK = r"""(() => {
  if (window.__pk) return true;
  const of = window.fetch.bind(window);
  window.__pk = { hold: false, holdPost: false, q: [], post: [], gets: 0, posts: 0, errs: [] };
  window.addEventListener("unhandledrejection", e => window.__pk.errs.push(String(e.reason)));
  window.addEventListener("error", e => window.__pk.errs.push(String(e.message)));
  window.fetch = (u, o) => {
    const s = String(u), m = (o && o.method) || "GET", pk = window.__pk;
    if (m === "GET" && /\/office\/tasks\/[^/]+\/package$/.test(s)) {
      pk.gets++;
      if (pk.hold) return new Promise((res, rej) => pk.q.push({ u: s, o, res, rej }));
    }
    if (m === "POST" && /\/proposals\/requests$/.test(s)) {
      pk.posts++;
      if (pk.holdPost) return new Promise((res, rej) => pk.post.push({ u: s, o, res, rej }));
    }
    return of(u, o);
  };
  window.__pkRelease = (list, i, mode, body) => {
    const x = window.__pk[list][i];
    if (mode === "reject") x.rej(new TypeError("network down (test fixture)"));
    else if (mode === "real") of(x.u, x.o).then(x.res, x.rej);
    else x.res(new Response(body, { status: 200, headers: { "Content-Type": "application/json" } }));
    return true;
  };
  return true;
})()"""


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class PackageFreshnessBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-pkgfresh-ui-"))
        cls.server = Server(cls.tmp / "data")
        c = cls.c = Client(cls.server)
        c.login()
        A = cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        B = cls.B = c.call("POST", "/api/brands", NORTHBOUND)[1]["id"]
        c.call("POST", f"/api/brands/{B}/projects", {"name": "Northbound winter (fictional)"})
        p = cls.p = c.call("POST", f"/api/brands/{A}/projects", {"name": "Package freshness (fictional)"})[1]["id"]
        c.call("POST", f"/api/brands/{A}/projects/{p}/briefs", {**HALDEN_BRIEF, "base_version": 0})
        cb = f"/api/brands/{A}/projects/{p}/consultation/directions"
        d1 = c.call("POST", cb, {"from": "brand_records"})[1]
        approve_via_preview(c.call, f"{cb}/{d1['id']}/approve", {"revision": d1["revision"]})
        fill_plan(c, A, p, scenes=2)
        st, dl = c.call("POST", f"/api/brands/{A}/delegations", {"responsibility": "script", "mode": "delegated", "assignee_kind": "role",
                                                                "assignee": "copywriting", "operations": ["update"], "project_id": p,
                                                                "task": "Tighten every voiceover (fictional)."})
        assert st == 201, dl
        st, t = c.call("POST", f"/api/brands/{A}/projects/{p}/office/tasks", {
            "responsibility": "script", "title": "Voiceover pass (fictional)", "description": "Keep the tone calm.",
            "inputs": [{"kind": "brief"}, {"kind": "plan"}, {"kind": "info", "label": "Narrator", "value": "Founder (fictional)"}],
            "deliverables": ["Script v2"]})
        assert st == 201, t
        cls.tid = t["id"]
        cls.pkg_path = f"/api/brands/{A}/projects/{p}/office/tasks/{cls.tid}/package"
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        cls.br.eval(HOOK)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- helpers
    def js(self, expr):
        return self.br.eval(expr)

    def real(self):
        st, k = self.c.call("GET", self.pkg_path)
        self.assertEqual(st, 200, k)
        return k

    def office(self):
        self.js("Object.assign(window.__pk, { hold: false, holdPost: false, q: [], post: [], gets: 0, posts: 0, errs: [] })")
        self.br.wait_route(self.js(f"location.hash = '#/office?brand={self.A}&project={self.p}&r=' + Math.random()"))
        self.br.wait(f"document.querySelector(\"{self.sel()}\")")

    def sel(self, inner=""):
        return f"li[data-task='{self.tid}'] [data-testid=ot-package] {inner}".strip()

    def q(self, inner, prop):
        return self.js(f"(() => {{ const e = document.querySelector(\"{self.sel(inner)}\"); return e ? e.{prop} : null; }})()")

    def state(self):
        return self.q("[data-pkg-state]", "dataset.pkgState")

    def stale(self):
        return self.q("[data-package]", "dataset.stale || ''")

    def toggle(self):
        self.br.click(self.sel("summary"))

    def refresh(self):
        self.br.click(self.sel("[data-pkg-refresh]"))

    def hold(self, on=True):
        self.js(f"window.__pk.hold = {json.dumps(on)}")

    def queued(self, n):
        self.br.wait(f"window.__pk.q.length >= {n}")

    def release(self, i, mode="real", body=None, wait_state=None):
        self.js(f"window.__pkRelease('q', {i}, {json.dumps(mode)}, {json.dumps(json.dumps(body) if body is not None and mode == 'body' else body)})")
        if wait_state:
            self.br.wait(f"document.querySelector(\"{self.sel('[data-pkg-state]')}\").dataset.pkgState === {json.dumps(wait_state)}")
        else:
            self.br.pump(0.4)

    def wait_fresh(self):
        self.br.wait(f"document.querySelector(\"{self.sel('[data-pkg-state]')}\").dataset.pkgState === 'fresh'")

    def open_fresh(self):
        self.office()
        self.toggle()
        self.wait_fresh()

    def changes(self):
        return self.q("[data-pkg-changes]", "dataset.pkgChanges")

    def change_items(self):
        return self.js(f"[...document.querySelectorAll(\"{self.sel('[data-pkg-change]')}\")].map(e => [e.dataset.pkgChange, e.textContent])")

    def no_errors(self):
        self.assertEqual(self.js("window.__pk.errs"), [])

    # ---- PF1/PF2/PF8/PF18: one read per open, first read, unchanged re-read
    def test_a_open_close_reopen(self):
        self.open_fresh()
        self.assertEqual(self.js("window.__pk.gets"), 1)
        self.assertEqual(self.changes(), "first")
        self.toggle()  # close: no read
        self.br.pump(0.3)
        self.assertEqual(self.js("window.__pk.gets"), 1)
        self.assertEqual(self.state(), "idle")
        self.assertEqual(self.stale(), "1")
        self.toggle()
        self.br.wait(f"document.querySelector(\"{self.sel('[data-pkg-state]')}\").dataset.pkgState === 'fresh'")
        self.assertEqual(self.js("window.__pk.gets"), 2)
        self.assertEqual(self.changes(), "none")
        txt = self.q("[data-pkg-changes]", "textContent")
        self.assertIn("No change: the package read now is the same as the previous read", txt)
        self.assertIn("not all compared", txt)
        self.assertEqual(self.stale(), "")
        self.no_errors()

    # ---- PF13/PF14: null, partial and render-failing 2xx after a success; baseline not advanced
    def test_b_invalid_2xx_keeps_previous_and_baseline(self):
        self.open_fresh()
        cap = self.q("[data-testid=package-capability]", "textContent")
        broken = self.real()
        broken["plan"] = {"number": broken["plan"]["number"], "revision": 999, "status": "draft"}  # no sections: renderer throws
        for body in (None, {"capability": "partial (fixture)"}, broken):
            self.hold()
            self.refresh()
            self.queued(1)
            if body is None:
                self.js("window.__pkRelease('q', 0, 'body', 'null')")
                self.br.wait(f"document.querySelector(\"{self.sel('[data-pkg-state]')}\").dataset.pkgState === 'failed'")
            else:
                self.release(0, "body", body, wait_state="failed")
            self.assertEqual(self.stale(), "1")
            self.assertEqual(self.q("[data-testid=package-capability]", "textContent"), cap)  # earlier read kept, marked stale
            self.assertIn("earlier read", self.q("[data-pkg-state]", "textContent"))
            self.js("window.__pk.q = []")
        self.hold(False)
        self.refresh()
        self.br.wait(f"document.querySelector(\"{self.sel('[data-pkg-state]')}\").dataset.pkgState === 'fresh'")
        self.assertEqual(self.changes(), "none")  # compared with the first read, not with the failed plan revision 999
        self.no_errors()

    # ---- PF6/PF15: overlapping reads, late success and late failure discarded
    def test_c_overlap(self):
        self.open_fresh()
        newer = self.real()
        newer["brand"] = {**newer["brand"], "version": newer["brand"]["version"] + 50}
        self.hold()
        self.refresh()
        self.refresh()
        self.queued(2)
        self.release(1, "real", wait_state="fresh")
        self.release(0, "body", newer)  # late, superseded: ignored
        self.assertEqual(self.state(), "fresh")
        self.assertEqual(self.changes(), "none")
        self.js("window.__pk.q = []")
        self.refresh()
        self.refresh()
        self.queued(2)
        self.release(1, "reject", wait_state="failed")
        self.release(0, "real")  # late success after the newer failure: ignored
        self.assertEqual(self.state(), "failed")
        self.assertEqual(self.stale(), "1")
        self.no_errors()

    # ---- PF15: closing invalidates a read in flight; reopen reads once
    def test_d_close_mid_read(self):
        self.office()
        self.hold()
        self.toggle()
        self.queued(1)
        self.toggle()  # close while loading
        self.release(0, "real")
        self.assertEqual(self.state(), "idle")
        self.assertIsNone(self.q("[data-testid=package-capability]", "textContent"))  # nothing rendered hidden
        self.hold(False)
        self.toggle()
        self.br.wait(f"document.querySelector(\"{self.sel('[data-pkg-state]')}\").dataset.pkgState === 'fresh'")
        self.assertEqual(self.js("window.__pk.gets"), 2)
        self.no_errors()

    # ---- PF12: the bridge draft, prepared result and in-flight target survive refreshes, failures and reopen
    def test_e_bridge_preserved(self):
        self.open_fresh()
        ta = self.sel("textarea[data-task-request]")
        self.br.wait(f"document.querySelector(\"{ta}\")")
        self.assertTrue(self.q("[data-bridge-context=page]", "textContent"))
        self.js(f"(() => {{ const e = document.querySelector(\"{ta}\"); e.__mark = 1; e.value = 'My unsent draft <b>(fictional)</b>'; }})()")
        self.refresh()
        self.br.wait(f"document.querySelector(\"{self.sel('[data-pkg-state]')}\").dataset.pkgState === 'fresh'")
        self.hold()
        self.refresh()
        self.queued(1)
        self.release(0, "reject", wait_state="failed")
        self.hold(False)
        self.toggle()
        self.toggle()
        self.br.wait(f"document.querySelector(\"{self.sel('[data-pkg-state]')}\").dataset.pkgState === 'fresh'")
        self.assertEqual(self.js(f"document.querySelector(\"{ta}\").__mark"), 1)  # same element, never rebuilt
        self.assertEqual(self.js(f"document.querySelector(\"{ta}\").value"), "My unsent draft <b>(fictional)</b>")
        self.assertEqual(self.js("window.__pk.posts"), 0)  # no bridge request from refresh/reopen
        # in-flight bridge request: its response lands in the same, still mounted bridge after a refresh
        self.js("window.__pk.holdPost = true")
        self.br.click(self.sel("[data-bridge-prepare]"))
        self.br.wait("window.__pk.post.length === 1")
        self.refresh()
        self.br.wait(f"document.querySelector(\"{self.sel('[data-pkg-state]')}\").dataset.pkgState === 'fresh'")
        out = self.sel("[data-testid=ot-bridge] > div:last-child")
        self.js(f"document.querySelector(\"{out}\").__mark = 2")
        self.js("window.__pkRelease('post', 0, 'real')")
        self.br.wait(f"document.querySelector(\"{out}\").__mark === 2 && document.querySelector(\"{out}\").childElementCount > 0")
        self.assertEqual(self.js("window.__pk.posts"), 1)
        self.no_errors()

    # ---- PF22/PF24-PF26: pure comparison helpers, in the page that runs them (TEST FIXTURE packages)
    def test_f_comparison_rules(self):
        self.office()
        base = {"brand": {"name": "n", "version": 3}, "brief": {"version": 2},
                "decisions": {"approved_direction": None, "brand_decisions": []}, "plan": None,
                "founder_instructions": {"change_requests": []}, "delivery_record": {"identity": "a"},
                "inputs": [{"kind": "brief", "label": "Brief", "available": True, "identity": {"version": 2}},
                           {"kind": "asset", "label": "Clip", "available": False, "identity": {"job": None}},
                           {"kind": "info", "label": "Narrator", "available": True, "identity": {"value": "x"}}],
                "upstream": [{"task": "Grade", "status": "approved", "version": 5, "deliverables": [], "moved_since_approval": []},
                             {"task": "Music", "status": "approved", "version": 2, "deliverables": []}]}

        def cmp(prev, nxt):
            return self.js(f"packageChanges(packageSnapshot({json.dumps(prev)}), packageSnapshot({json.dumps(nxt)}))")

        def mod(fn):
            k = json.loads(json.dumps(base))
            fn(k)
            return k

        def only(changed=(), added=(), removed=()):
            return {"changed": list(changed), "added": list(added), "removed": list(removed)}
        self.assertEqual(cmp(base, base), only())  # absent direction, plan and job are values, not "unknown"
        self.assertEqual(cmp(base, mod(lambda k: k["inputs"].reverse() or k["upstream"].reverse())), only())
        self.assertEqual(cmp(base, mod(lambda k: k["delivery_record"].update(identity="b"))), only())
        self.assertEqual(cmp(base, mod(lambda k: k["inputs"].pop(0))), only(removed=["Input Brief"]))  # no shifted rows
        self.assertEqual(cmp(mod(lambda k: k["upstream"].pop(0)), base), only(added=["Upstream “Grade”"]))
        self.assertEqual(cmp(base, mod(lambda k: k["inputs"][1].update(available=True))), only(["Input Clip (now available)"]))
        self.assertEqual(cmp(base, mod(lambda k: k.update(plan={"number": 1}))), only(["Plan context (now recorded)"]))
        self.assertEqual(cmp(mod(lambda k: k.update(plan={"number": 1})), base), only(["Plan context (no longer recorded)"]))
        self.assertEqual(cmp(base, mod(lambda k: k["founder_instructions"]["change_requests"].append("Calmer."))),
                         only(["Your instructions and requested changes"]))
        self.assertEqual(cmp(base, mod(lambda k: k["decisions"]["brand_decisions"].append({"title": "t"}))), only(["Brand decisions"]))
        self.assertEqual(cmp(base, mod(lambda k: k.update(a_new_part=1))), only(added=["a_new_part"]))  # nothing is skipped
        twice = mod(lambda k: k["upstream"].append(dict(k["upstream"][0], version=9)))
        self.assertEqual(cmp(twice, mod(lambda k: k["upstream"].insert(0, dict(k["upstream"][0], version=9)))), only())
        self.assertEqual(cmp(base, twice), only(["Upstream “Grade” (more than one item has this name)"]))

    # ---- PF9/PF19: labels and escaped text in a crafted (fixture) response
    def test_g_labels_and_escaping(self):
        self.open_fresh()
        k = self.real()
        evil = "<img src=x onerror=\"window.__xss=1\">(fictional)"
        k["inputs"] = k["inputs"] + [{"kind": "info", "label": evil, "available": False, "detail": evil, "identity": None}]
        k["upstream"] = [
            {"task": "Grade " + evil, "responsibility": "Colour", "status": "approved", "version": 3,
             "deliverables": [{"kind": "plan", "id": "x1", "label": "Plan 1 (draft, revision 4)", "revision": 4}],
             "moved_since_approval": ["Plan 1", "Clip A (no longer available)"]},
            {"task": "Music (fictional)", "responsibility": "Music", "status": "approved", "version": 1,
             "deliverables": [], "note": "completed by you directly (no handoff records)"}]
        self.hold()
        self.refresh()
        self.queued(1)
        self.release(0, "body", k, wait_state="fresh")
        self.assertIsNone(self.js("window.__xss === undefined ? null : window.__xss"))
        self.assertEqual(self.js(f"document.querySelectorAll(\"{self.sel('img')}\").length"), 0)
        self.assertIn(evil, self.q("[data-package]", "textContent"))
        self.assertEqual(self.js(f"[...document.querySelectorAll(\"{self.sel('[data-moved]')}\")].map(e => e.dataset.moved)"),
                         ["revised", "unavailable"])
        self.assertEqual(self.js(f"[...document.querySelectorAll(\"{self.sel('[data-upstream-snapshot]')}\")].map(e => e.dataset.upstreamSnapshot)"),
                         ["handoff", "none"])
        shown = self.q("[data-upstream-snapshot=handoff]", "textContent")
        self.assertIn("Plan 1 (draft, revision 4)", shown)
        self.assertNotIn("rev 4", shown)
        self.assertIn("completed directly, no handoff records: no snapshot", self.q("[data-package]", "textContent"))
        self.assertIn("read from the current records", self.q("[data-testid=package-snapshot-note]", "textContent"))
        kinds = [x[0] for x in self.change_items()]
        self.assertIn("added", kinds)  # the new upstream rows and the input
        self.no_errors()

    # ---- PF21: typed request, pasted reply and proposal under review survive reopen and Refresh (real requests, FIXTURE reply)
    def test_h_bridge_reply_and_proposal_survive(self):
        self.open_fresh()
        req = self.sel("textarea[data-task-request]")
        self.br.wait(f"document.querySelector(\"{req}\")")

        def value(css):
            return self.q(css, "value")

        def again():
            self.toggle()
            self.toggle()
            self.wait_fresh()
            self.refresh()
            self.wait_fresh()

        self.br.type_into(req, "Make the whole script feel calmer (fictional).")
        typed = value("textarea[data-task-request]")
        again()
        self.assertEqual(value("textarea[data-task-request]"), typed)
        self.br.click(self.sel("[data-bridge-prepare]"))
        self.br.wait(f"document.querySelector(\"{self.sel('#bridge-reply')}\")")
        rid = self.q("[data-testid=bridge-package-view]", "dataset.request")
        reply = json.dumps({"request_id": rid, "summary": "TEST FIXTURE (not AI): one voiceover line.",
                            "ops": [{"id": "op1", "op": "update", "section": "scenes", "target": "sc_w2b00002",
                                     "changes": {"voiceover": "Clay turns (fictional)."}}]})
        self.br.type_into(self.sel("#bridge-reply"), reply)
        self.br.type_into(self.sel("#bridge-declared"), "test fixture, not AI")
        again()
        self.assertEqual(value("#bridge-reply"), reply)
        self.assertEqual(value("#bridge-declared"), "test fixture, not AI")
        self.br.click(self.sel("#bridge-import"))
        self.br.wait(f"document.querySelector(\"{self.sel('[data-testid=proposal]')}\")")
        edit = self.sel("textarea[data-edit='op1:voiceover']")
        self.js(f"document.querySelector(\"{edit}\").value = 'My unsaved edit (fictional).'")
        again()
        self.assertEqual(self.q("[data-testid=proposal]", "dataset.status"), "proposed")
        self.assertEqual(value("textarea[data-edit='op1:voiceover']"), "My unsaved edit (fictional).")
        self.assertEqual(self.js("window.__pk.posts"), 1)
        self.no_errors()

    # ---- PF22/PF24: no direction and no plan is a known state; a later approval is a change (real records, no fixtures in the page)
    def test_i_no_direction_no_plan_then_elsewhere_changes(self):
        base = f"/api/brands/{self.A}"
        p = self.c.call("POST", f"{base}/projects", {"name": "No direction yet (fictional)"})[1]["id"]
        self.c.call("POST", f"{base}/projects/{p}/briefs", {**HALDEN_BRIEF, "base_version": 0})
        st, t = self.c.call("POST", f"{base}/projects/{p}/office/tasks", {
            "responsibility": "script", "title": "Early script (fictional)", "inputs": [{"kind": "brief"}]})
        self.assertEqual(st, 201, t)
        self.p, self.tid = p, t["id"]  # instance attributes: this test only
        self.open_fresh()
        self.refresh()
        self.wait_fresh()
        self.assertEqual(self.changes(), "none", self.change_items())
        cb = f"{base}/projects/{p}/consultation/directions"
        d = self.c.call("POST", cb, {"from": "brand_records"})[1]
        approve_via_preview(self.c.call, f"{cb}/{d['id']}/approve", {"revision": d["revision"]})
        self.refresh()
        self.wait_fresh()
        self.assertIn(["changed", "Approved direction (now recorded): changed since the previous read"], self.change_items())
        self.no_errors()

    # ---- PF24: a change no version or revision shows (a brand decision approved elsewhere) is never "No change"
    def test_j_brand_decision_elsewhere_is_a_change(self):
        self.open_fresh()
        base = f"/api/brands/{self.A}"
        st, dec = self.c.call("POST", f"{base}/decisions", {"title": "Calm voice (fictional)", "decision": "Keep every line quiet."})
        self.assertIn(st, (200, 201), dec)
        st, ok = self.c.call("POST", f"{base}/decisions/{dec['id']}/transition", {"action": "approve"})
        self.assertEqual(st, 200, ok)
        self.refresh()
        self.wait_fresh()
        self.assertEqual(self.changes(), "some")
        self.assertIn(["changed", "Brand decisions: changed since the previous read"], self.change_items())
        self.no_errors()

    # ---- PF25: one removed input shifts no other row (TEST FIXTURE body in the real view)
    def test_k_removed_input_shifts_nothing(self):
        self.open_fresh()
        k = self.real()
        gone = k["inputs"].pop(0)
        self.hold()
        self.refresh()
        self.queued(1)
        self.release(0, "body", k, wait_state="fresh")
        self.assertEqual(self.change_items(), [["removed", f"Input {gone['label']}: no longer in the package"]])
        self.no_errors()

    # ---- PF26: missing to available is reported even where no identity is recorded (TEST FIXTURE bodies in the real view)
    def test_l_availability_without_identity(self):
        self.office()
        k = self.real()
        k["inputs"][-1] = {**k["inputs"][-1], "available": False, "identity": None}
        self.hold()
        self.toggle()
        self.queued(1)
        self.release(0, "body", k, wait_state="fresh")
        k["inputs"][-1]["available"] = True
        self.js("window.__pk.q = []")
        self.refresh()
        self.queued(1)
        self.release(0, "body", k, wait_state="fresh")
        self.assertEqual(self.change_items(), [["changed", f"Input {k['inputs'][-1]['label']} (now available): changed since the previous read"]])
        self.no_errors()

    # ---- PF7/PF15: route change and workspace switch mid-read render nothing and raise nothing
    def test_z_route_and_workspace_change(self):
        self.office()
        self.hold()
        self.toggle()
        self.queued(1)
        self.br.wait_route(self.js(f"location.hash = '#/overview?brand={self.A}&project={self.p}&r=' + Math.random()"))
        self.release(0, "real")
        self.assertIsNone(self.js(f"document.querySelector(\"{self.sel()}\")"))
        self.no_errors()
        self.office()
        self.hold()
        self.toggle()
        self.queued(1)
        self.br.click(f".ws-list [data-ws='{self.B}']")
        self.br.wait(f"document.body.dataset.workspace === '{self.B}'")
        self.release(0, "real")
        self.assertNotIn("Current package, read", self.js("document.querySelector('main').textContent"))
        self.assertIsNone(self.js("document.querySelector('[data-testid=package-capability]')"))
        self.no_errors()
        self.br.click(f".ws-list [data-ws='{self.A}']")


if __name__ == "__main__":
    unittest.main()
