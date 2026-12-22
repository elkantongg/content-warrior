"""CW-PARALLEL-DIRECTION-LINK-HISTORY-01 (docs/PARALLEL_DIRECTION_LINK_HISTORY.md DH1-DH10) in headless Chrome on the F4-C.3 harness.
Fictional workspaces and synthetic boards only. Responses marked SYNTHETIC are produced in the page by a controlled fetch stub, never by the
server, and are labelled so in the test. AUTHORED, NOT EXECUTED in this package (source only, UNTESTED)."""
import json
import re
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c3_browser as B3  # noqa: E402
from tests.harness import approve_via_preview  # noqa: E402

HIST = "[data-testid=direction-link-history]"
ROUTE = "/moodboard-links?target="

# SYNTHETIC: a stub for history reads only. Each call is queued; the test resolves or rejects it by index. Other requests pass through.
STUB = """(() => {
  if (window.__dhReal) return;
  window.__dhReal = window.fetch; window.__dhQ = [];
  window.fetch = (url, o) => {
    if (!String(url).includes(%s)) return window.__dhReal(url, o);
    return new Promise((ok, no) => window.__dhQ.push({ url: String(url), ok, no }));
  };
})()""" % json.dumps(ROUTE)
UNSTUB = "(() => { if (window.__dhReal) { window.fetch = window.__dhReal; delete window.__dhReal; window.__dhQ = []; } })()"


def answer(i, status, body):
    # A plain response-like object: api() reads ok/status/statusText/json() only, and json() settles in microtasks, so the page has handled
    # the answer before the next CDP evaluation (no timers or waits needed to observe a discarded stale answer).
    return f"window.__dhQ[{i}].ok({{ ok: {str(200 <= status < 300).lower()}, status: {status}, statusText: 'synthetic', json: async () => ({json.dumps(body)}) }})"


class Base(B3.Base):
    def tearDown(self):
        self.js(UNSTUB)
        super().tearDown()

    def q(self, p="pA", b=None):
        return f"brand={b or self.a.A}&project={getattr(self.a, p)}"

    def direction(self, p="pA", frm="brand_records", b=None):
        st, d = self.c.call("POST", self.base(p, b) + "/consultation/directions", {"from": frm})
        self.assertEqual(st, 201, d)  # each class has its own fresh App; a second open draft would be a 409 and fail here, not be reused
        return d

    def link(self, mid, rev, did, p="pA", note=None, renews=None):
        body = {"board": mid, "revision": rev, "target": {"kind": "direction", "id": did}, **({"note": note} if note else {}), **({"renews": renews} if renews else {})}
        st, x = self.c.call("POST", self.base(p) + "/moodboard-links", body)
        self.assertEqual(st, 201, x)
        return x

    def visit(self, p="pA", b=None):
        h = f"#/consult?{self.q(p, b)}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait(f"document.querySelector('{HIST}')")

    def gets(self, n0, did):
        """Requests the page sent since n0 whose URL is the history read of this direction (real route, Network events)."""
        return [e["params"]["request"]["url"] for e in self.br.events[n0:] if e.get("method") == "Network.requestWillBeSent" and f"{ROUTE}{did}" in e["params"]["request"]["url"]]

    def sent(self, n0):
        return [e["params"]["request"] for e in self.br.events[n0:] if e.get("method") == "Network.requestWillBeSent"]

    def open_(self):
        self.click(f"{HIST} > summary")

    def state_(self):
        return self.js(f"document.querySelector('{HIST}').dataset.state")

    def wait_state(self, *st):
        self.br.wait(f"{json.dumps(list(st))}.includes(document.querySelector('{HIST}').dataset.state)")

    def row(self, lid):
        return self.text(f"[data-history-link={lid}]")


class Route(Base):
    def test_h1_renewed_and_withdrawn_rows_real_route(self):
        a, br = self.a, self.br
        m = self.make(B3.text(1, "first"), title="Old <b>title</b>")
        n = self.make(B3.text(1, "other"), title="Second board")
        d = self.direction()
        first = self.link(m["id"], 1, d["id"], note="the early mood")
        self.save(m["id"], title="Renamed later")  # revision 2
        renewed = self.link(m["id"], 2, d["id"], note="the early mood", renews=first["id"])
        gone = self.link(n["id"], 1, d["id"])
        st, out = self.c.call("POST", f"{self.base()}/moodboard-links/{gone['id']}/withdraw", {"reason": "not this one <i>"})
        self.assertIn(st, (200, 201), out)
        self.assertEqual(a.q("SELECT id, withdrawn_at IS NOT NULL, withdraw_reason FROM moodboard_links WHERE target_id=? ORDER BY rowid", d["id"]),
                         [(first["id"], 1, "renewed at revision 2"), (renewed["id"], 0, None), (gone["id"], 1, "not this one <i>")])  # prerequisite data
        row0 = a.q("SELECT * FROM directions WHERE id=?", d["id"])
        n0 = len(br.events)
        self.visit()
        self.assertEqual(self.state_(), "closed")
        self.assertEqual(self.gets(n0, d["id"]), [], "DH1/DH2: nothing read before opening")
        n1 = len(br.events)
        self.open_()
        self.wait_state("ok")
        self.assertEqual(len(self.gets(n1, d["id"])), 1, "DH2: one GET on open")
        self.assertEqual([r["method"] for r in self.sent(n1)], ["GET"], "DH2: no other request on open")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=dh-now] [data-history-link]')].map(x => x.dataset.historyLink)"), [renewed["id"]])
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=dh-former] [data-history-link]')].map(x => x.dataset.historyLink)"), [first["id"], gone["id"]])
        old = self.row(first["id"])
        self.assertIn("revision 1", old)
        self.assertIn("renewed at revision 2", old)
        self.assertIn("the early mood", old)
        self.assertIn(m["id"], old)
        self.assertIn("board now: at revision 2", old)
        self.assertIn("not this one <i>", self.row(gone["id"]))  # DH5 literal text
        self.assertEqual(self.js(f"document.querySelector('{HIST} i, {HIST} b')"), None)
        self.assertEqual(self.js(f"document.querySelector('[data-history-link={first['id']}] a').getAttribute('href')"),
                         f"#/moodboards?brand={a.A}&project={a.pA}&board={m['id']}&revision=1")  # DH6 pinned revision
        self.assertEqual(self.js(f"document.querySelector('[data-history-link={first['id']}]').dataset.withdrawn"), "yes")
        n2 = len(br.events)
        self.open_()  # close
        br.wait(f"!document.querySelector('{HIST}').open")
        self.assertEqual(self.state_(), "closed")
        self.assertEqual(self.sent(n2), [], "DH2: closing asks for nothing")
        self.open_()
        self.wait_state("ok")
        n3 = len(br.events)
        self.click("[data-testid=dh-refresh]")
        self.wait_state("ok")
        self.assertEqual(len(self.gets(n3, d["id"])), 1, "DH2: one GET on refresh")
        self.assertEqual(a.q("SELECT * FROM directions WHERE id=?", d["id"]), row0, "direction unchanged")


class Scope(Base):
    def test_h3_scope_new_direction_projects_workspaces(self):
        a = self.a
        m = self.make(B3.text(1, "x"), title="Scoped board")
        d = self.direction()
        self.link(m["id"], 1, d["id"])
        st, d2 = approve_via_preview(self.c.call, f"{self.base()}/consultation/directions/{d['id']}/approve", {"revision": d["revision"]})
        self.assertEqual(st, 200, d2)
        e = self.direction(frm="approved")
        self.visit()
        self.assertEqual(self.js(f"document.querySelector('{HIST}').dataset.direction"), e["id"])
        self.open_()
        self.wait_state("empty")
        self.assertEqual(self.js("document.querySelectorAll('[data-history-link]').length"), 0, "DH8: new direction inherits nothing")
        for p, b in (("pA2", None), ("pB", a.B)):
            self.direction(p, b=b)
            self.visit(p, b)
            self.open_()
            self.wait_state("empty", "ok")
            self.assertNotIn(m["id"], self.text(HIST), f"DH8: no rows of another place ({p})")


class NoBoards(Base):
    def test_h2_without_links_or_boards(self):
        a = self.a
        self.assertEqual([x for x in self.c.call("GET", self.base() + "/moodboards")[1]["boards"] if x["state"] != "set_aside"], [])
        self.assertEqual([x for x in self.c.call("GET", self.base(None) + "/moodboards")[1]["boards"] if x["state"] != "set_aside"], [])
        d = self.direction()
        self.visit()
        self.assertEqual(self.js("document.querySelector('[data-testid=direction-moodboards]')"), None, "prerequisite: active section omitted")
        n0 = len(self.br.events)
        self.open_()
        self.wait_state("empty")
        self.assertEqual(len(self.gets(n0, d["id"])), 1)
        self.assertIn("No moodboard has ever been linked to this direction.", self.text(HIST))
        self.assertIn("As read at", self.text(HIST))
        self.assertEqual(a.q("SELECT count(*) FROM moodboard_links"), [(0,)])


class Synthetic(Base):
    """SYNTHETIC responses from the in-page stub; the server is not asked for history in these tests."""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        st, cls.d = cls.c.call("POST", f"/api/brands/{cls.a.A}/projects/{cls.a.pA}/consultation/directions", {"from": "brand_records"})
        assert st == 201, cls.d

    def setUp(self):
        self.visit()
        self.js(STUB)

    def good(self, **over):
        row = {"id": "ml_" + "1" * 16, "project_id": self.a.pA, "states": ["current"], "state_labels": ["Current"], "note": "<img src=x onerror=alert(1)>",
               "created_at": "2026-12-01T10:00:00.000+00:00", "withdrawn_at": None, "withdraw_reason": None, "sources_withdrawn": 1,
               "board": {"id": "mb_" + "2" * 16, "project_id": None, "title": "Synthetic", "revision": 3, "current_revision": 4, "approved_revision": None, "state": "set_aside", "state_label": "Set aside"},
               "target": {"kind": "direction", "id": self.d["id"], "item": None, "label": "Direction 1", "label_now": "Direction 1"},
               "production": {"revision": 3, "approved": False, "standing": "exploring", "label": "revision 3, exploring", "latest_approved": None}}
        row.update(over)
        return row

    def test_h4_failed_and_unavailable_are_not_empty(self):
        self.open_()
        self.br.wait("window.__dhQ.length === 1")
        self.js(answer(0, 500, {"error": "synthetic failure"}))
        self.wait_state("failed")
        self.assertIn("could not be read", self.text(HIST))
        self.assertNotIn("ever been linked", self.text(HIST))
        bad = [{"links": "x"}, {"links": [self.good(target={"kind": "direction", "id": self.d["id"] + "0"})]},
               {"links": [self.good(project_id=self.a.pA2)]}, {"links": [self.good(created_at="yesterday")]},
               {"links": [self.good(id="ml_123")]}, {"links": [self.good(states=["current", "x"])]}, {"links": [self.good(board={"id": "mb_" + "2" * 16, "revision": "3"})]}]
        for i, body in enumerate(bad, start=1):
            self.click("[data-testid=dh-refresh]")
            self.br.wait(f"window.__dhQ.length === {i + 1}")
            self.js(answer(i, 200, body))
            self.wait_state("unavailable")
            self.assertEqual(self.js("document.querySelectorAll('[data-history-link]').length"), 0, body)

    def test_h4_safe_text_permission_and_no_controls(self):
        self.open_()
        self.br.wait("window.__dhQ.length === 1")
        self.js(answer(0, 200, {"links": [self.good()]}))
        self.wait_state("ok")
        t = self.text(HIST)
        self.assertIn("<img src=x onerror=alert(1)>", t)  # DH5 literal
        self.assertIn("permission withdrawn for 1 source", t)
        self.assertIn("board now: at revision 4, none approved, set aside", t)
        self.assertIn("linked revision: revision 3, exploring", t)
        self.assertEqual(self.js(f"document.querySelectorAll('{HIST} img, {HIST} input, {HIST} select').length"), 0, "DH6 no media or inputs")
        self.assertEqual(self.js(f"[...document.querySelectorAll('{HIST} button')].map(b => b.dataset.testid)"), ["dh-refresh"], "DH6 only Refresh")
        self.assertEqual(self.js(f"[...document.querySelectorAll('{HIST} a')].map(a => a.getAttribute('href'))"),
                         [f"#/moodboards?brand={self.a.A}&scope=workspace&board={'mb_' + '2' * 16}&revision=3"])

    def test_h4_stale_success_and_error_discarded(self):
        self.open_()
        self.br.wait("window.__dhQ.length === 1")
        self.open_()  # close while the read is pending
        self.br.wait(f"!document.querySelector('{HIST}').open")
        self.open_()
        self.br.wait("window.__dhQ.length === 2")
        self.js(answer(1, 200, {"links": []}))
        self.wait_state("empty")
        self.js(answer(0, 200, {"links": [self.good()]}))  # old success arrives late
        self.js("window.__dhQ[0].no(new TypeError('synthetic late error'))")  # already settled: no effect; the queued answer above is the stale one
        self.assertEqual(self.state_(), "empty", "DH7 stale success/error discarded")
        self.click("[data-testid=dh-refresh]")
        self.br.wait("window.__dhQ.length === 3")
        self.click("[data-testid=dh-refresh]")  # overlap
        self.br.wait("window.__dhQ.length === 4")
        self.js(answer(3, 200, {"links": [self.good()]}))
        self.wait_state("ok")
        self.js(answer(2, 500, {"error": "late"}))
        self.assertEqual(self.state_(), "ok")
        self.click("[data-testid=dh-refresh]")
        self.br.wait("window.__dhQ.length === 5")
        self.js("location.hash = '#/projects'")  # navigation while pending
        self.br.wait_route("#/projects")
        self.js(answer(4, 200, {"links": [self.good()]}))
        self.assertEqual(self.js(f"document.querySelector('{HIST}')"), None)


class Static(unittest.TestCase):
    def test_h6_scope_of_change(self):
        ml = (REPO_ / "cw/web/moodlink.js").read_text()
        cs = (REPO_ / "cw/web/consult.js").read_text()
        body = ml[ml.index("function mlDirHistory"):ml.index("// ---------- a reference frame")]
        self.assertEqual(re.findall(r'api\("(\w+)"', body), ["GET"], "DH2 one GET, no write")
        self.assertNotIn("setInterval", body)
        self.assertNotIn("setTimeout", body)
        self.assertNotIn("innerHTML", ml[ml.index("// ---------- link history"):ml.index("// ---------- a reference frame")])
        self.assertEqual(cs.count("mlDirHistory("), 1)
        self.assertIn('this.boards || "", mlDirHistory(this.b, this.p, this.dir),', cs)


if __name__ == "__main__":
    unittest.main()
