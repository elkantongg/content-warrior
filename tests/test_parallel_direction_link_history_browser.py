"""CW-PARALLEL-DIRECTION-LINK-HISTORY-01/-02 (docs/PARALLEL_DIRECTION_LINK_HISTORY.md DH1-DH10, DR1-DR7) in headless Chrome on the F4-C.3 harness.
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
  window.__dhReal = window.fetch; window.__dhQ = []; window.__dhH = []; window.__dhHold = null;
  window.fetch = (url, o) => {
    if (window.__dhHold && String(url).includes(window.__dhHold)) return new Promise((ok, no) => window.__dhH.push(() => window.__dhReal(url, o).then(ok, no)));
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
        self.save(m["id"], title="Renamed again")  # revision 3
        st, out = approve_via_preview(self.c.call, f"{self.base()}/moodboards/{m['id']}/decisions", {"kind": "approved", "revision": 3})
        self.assertEqual(st, 201, out)  # DR6/DR7: a later revision approved, not the linked ones
        srv = {r[0]: r[1:] for r in a.q("SELECT id, created_at, withdrawn_at, board_revision FROM moodboard_links WHERE target_id=?", d["id"])}
        st, got = self.c.call("GET", f"{self.base()}/moodboard-links?target={d['id']}")
        self.assertEqual(st, 200, got)
        self.assertEqual([x["id"] for x in got["links"]], [first["id"], renewed["id"], gone["id"]])  # prerequisite: server order and rows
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
        self.assertIn("board now: at revision 3, revision 3 approved — another revision, not linked here", old)
        self.assertIn("board now: at revision 3, revision 3 approved — another revision, not linked here", self.row(renewed["id"]))
        for lid, (created, withdrawn, rev) in srv.items():  # DR7: exact server values
            self.assertEqual(self.js(f"document.querySelector('[data-history-link={lid}]').dataset.pinned"), str(rev))
            self.assertEqual(self.js(f"document.querySelector('[data-history-link={lid}] [data-history-withdrawn]')?.dataset.historyWithdrawn ?? null"), withdrawn)
            self.assertIn(self.js(f"fmtDate({json.dumps(created)})"), self.row(lid))
        self.assertEqual(self.js(f"[...document.querySelectorAll('{HIST} button')].map(b => b.dataset.testid)"), ["dh-refresh"], "no mutating control in history")
        self.assertEqual(self.js(f"document.querySelectorAll('{HIST} [data-unlink], {HIST} [data-renew], {HIST} [data-link], {HIST} #ml-carry').length"), 0)
        self.assertTrue(self.js(f"!!document.querySelector('[data-testid=direction-moodboards] [data-unlink]')"), "active controls still present")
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
        self.assertEqual(self.c.call("GET", f"{self.base()}/moodboard-links?target={e['id']}"), (200, {"links": []}), "prerequisite: new direction has no rows")
        self.visit()
        self.assertEqual(self.js(f"document.querySelector('{HIST}').dataset.direction"), e["id"])
        self.open_()
        self.wait_state("empty")
        self.assertEqual(self.js("document.querySelectorAll('[data-history-link]').length"), 0, "DH8: new direction inherits nothing")
        for p, b in (("pA2", None), ("pB", a.B)):
            o = self.direction(p, b=b)
            self.assertEqual(self.c.call("GET", f"{self.base(p, b)}/moodboard-links?target={o['id']}"), (200, {"links": []}), f"prerequisite ({p})")
            self.visit(p, b)
            self.assertEqual(self.js(f"document.querySelector('{HIST}').dataset.direction"), o["id"])
            self.open_()
            self.wait_state("empty")
            self.assertEqual(self.js("document.querySelectorAll('[data-history-link]').length"), 0, f"DH8: no rows of another place ({p})")
            self.assertNotIn(m["id"], self.text(HIST))


class NoBoards(Base):
    def test_h2_without_links_or_boards(self):
        a = self.a
        self.assertEqual([x for x in self.c.call("GET", self.base() + "/moodboards")[1]["boards"] if x["state"] != "set_aside"], [])
        self.assertEqual([x for x in self.c.call("GET", self.base(None) + "/moodboards")[1]["boards"] if x["state"] != "set_aside"], [])
        d = self.direction()
        self.assertEqual(self.c.call("GET", f"{self.base()}/moodboard-links?target={d['id']}"), (200, {"links": []}), "prerequisite: server has none")
        self.visit()
        self.assertEqual(self.js(f"document.querySelector('{HIST}').dataset.direction"), d["id"])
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


class Correction(Base):
    """CW-PARALLEL-DIRECTION-LINK-HISTORY-02 (DR1-DR7). SYNTHETIC responses from the in-page stub; route GETs held only in the gap test.
    Not a subclass of Synthetic, so its tests are not run twice."""
    setUp = Synthetic.setUp
    good = Synthetic.good

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        st, cls.d = cls.c.call("POST", f"/api/brands/{cls.a.A}/projects/{cls.a.pA}/consultation/directions", {"from": "brand_records"})
        assert st == 201, cls.d
        st, cls.d2 = cls.c.call("POST", f"/api/brands/{cls.a.A}/projects/{cls.a.pA2}/consultation/directions", {"from": "brand_records"})
        assert st == 201, cls.d2

    def n(self):
        return self.js("window.__dhQ.length")

    def test_dr5_required_keys_and_duplicates(self):
        self.open_()
        self.br.wait("window.__dhQ.length === 1")
        self.js(answer(0, 200, {"links": [self.good()]}))
        self.wait_state("ok")
        def without(k, inner=None):
            r = self.good()
            del (r[inner] if inner else r)[k]
            return r
        bad = [without("withdrawn_at"), without("note"), without("withdraw_reason"), without("title", "board"), without("project_id", "board"),
               without("id"), [self.good(), self.good()]]
        for body in bad:
            k = self.n()
            self.click("[data-testid=dh-refresh]")
            self.br.wait(f"window.__dhQ.length === {k + 1}")
            self.js(answer(k, 200, {"links": body if isinstance(body, list) else [body]}))
            self.wait_state("unavailable")
            self.assertEqual(self.js("document.querySelectorAll('[data-history-link]').length"), 0, body)
            self.assertIsNone(self.js("document.querySelector('[data-testid=dh-now]')"), "DR5: unknown withdrawal is never linked now")

    def test_dr6_optional_values_neutral_and_other_approval(self):
        self.open_()
        self.br.wait("window.__dhQ.length === 1")
        odd = self.good(production="x", sources_withdrawn="1", board={"id": "mb_" + "2" * 16, "project_id": None, "title": None, "revision": 3,
                                                                       "current_revision": "4", "approved_revision": "x", "state": 5})
        other = self.good(id="ml_" + "3" * 16, withdrawn_at="2026-12-02T10:00:00.000+00:00", withdraw_reason=None,
                          board={"id": "mb_" + "4" * 16, "project_id": self.a.pA, "title": "Later approved", "revision": 1, "current_revision": 2,
                                 "approved_revision": 2, "state": "active"})
        self.js(answer(0, 200, {"links": [odd, other]}))
        self.wait_state("ok")
        t = self.row("ml_" + "1" * 16)
        for s in ("current revision not recorded", "approval not recorded", "board state not recorded", "standing of the linked revision not recorded",
                  "source permission not recorded", '"untitled"'):
            self.assertIn(s, t)
        o = self.row("ml_" + "3" * 16)
        self.assertIn("revision 2 approved — another revision, not linked here", o)
        self.assertIn("reason not recorded", o)
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=dh-former] [data-history-link]')].map(x => x.dataset.historyLink)"), ["ml_" + "3" * 16])

    def test_dr3_refresh_while_loading(self):
        self.open_()
        self.br.wait("window.__dhQ.length === 1")
        self.assertEqual(self.state_(), "loading")
        self.click("[data-testid=dh-refresh]")  # the visible control in the loading state
        self.br.wait("window.__dhQ.length === 2")
        self.js(answer(1, 200, {"links": [self.good()]}))
        self.wait_state("ok")
        self.js(answer(0, 500, {"error": "stale"}))
        self.assertEqual(self.state_(), "ok", "older error discarded")
        self.click("[data-testid=dh-refresh]")
        self.br.wait("window.__dhQ.length === 3")
        self.click("[data-testid=dh-refresh]")
        self.br.wait("window.__dhQ.length === 4")
        self.assertEqual(self.js("document.querySelectorAll('[data-history-link]').length"), 0, "DR3 earlier rows cleared while loading")
        self.js(answer(2, 200, {"links": [self.good()]}))  # older success first: not shown
        self.assertEqual(self.state_(), "loading")
        self.js(answer(3, 200, {"links": []}))
        self.wait_state("empty")

    def cycle(self, old, new, first, expect):
        """Open (pending old), close, reopen (pending new), settle in the given order; old/new are (status, body)."""
        if self.js(f"document.querySelector('{HIST}').open"):
            self.open_()
            self.br.wait(f"!document.querySelector('{HIST}').open")
        k = self.n()
        self.open_()
        self.br.wait(f"window.__dhQ.length === {k + 1}")
        self.open_()
        self.br.wait(f"!document.querySelector('{HIST}').open")
        self.assertEqual(self.state_(), "closed")
        self.open_()
        self.br.wait(f"window.__dhQ.length === {k + 2}")
        order = [(k, old), (k + 1, new)] if first == "old" else [(k + 1, new), (k, old)]
        for i, (st, body) in order:
            self.js(answer(i, st, body))
            if i == k:
                self.assertEqual(self.state_(), "loading" if first == "old" else expect, "stale old answer discarded")
        self.wait_state(expect)
        self.assertEqual(self.state_(), expect)

    def test_dr2_close_reopen_both_orders(self):
        ok, err = (200, {"links": [self.good()]}), (500, {"error": "synthetic"})
        self.cycle(ok, err, "old", "failed")
        self.cycle(err, (200, {"links": []}), "old", "empty")
        self.cycle(ok, (200, {"links": []}), "new", "empty")
        self.cycle(err, ok, "new", "ok")

    def test_dr1_navigation_gap_old_page_attached(self):
        self.open_()
        self.br.wait("window.__dhQ.length === 1")
        self.js(answer(0, 200, {"links": [self.good()]}))
        self.wait_state("ok")
        self.click("[data-testid=dh-refresh]")
        self.br.wait("window.__dhQ.length === 2")  # pending when the route changes
        self.js(f"window.__dhHold = {json.dumps('/projects/' + self.a.pA2 + '/')}")
        n0 = len(self.br.events)
        self.js(f"location.hash = {json.dumps('#/consult?' + self.q('pA2'))}")
        self.br.wait("window.__dhH.length > 0")  # the new route's GET is held: the old page is still attached
        self.assertEqual(self.js(f"document.querySelector('{HIST}').dataset.direction"), self.d["id"], "old page still attached")
        self.assertNotEqual(self.js("String(state.nav)"), self.js("document.querySelector('main').dataset.nav"))
        self.js(answer(1, 200, {"links": [self.good()]}))  # late old answer
        self.assertEqual(self.state_(), "loading", "DR1 late answer discarded (StaleNavigation, silent)")
        self.assertEqual(self.js("document.querySelectorAll('[data-history-link]').length"), 0)
        self.click("[data-testid=dh-refresh]")  # Refresh from the old page during the gap
        self.wait_state("superseded")
        self.open_()  # close
        self.open_()  # open from the old page during the gap
        self.wait_state("superseded")
        self.assertEqual(self.n(), 2, "DR1: no old-owner history request")
        self.assertEqual([u for u in (r["url"] for r in self.sent(n0)) if ROUTE in u], [], "nothing sent on the wire either")
        self.js("window.__dhHold = null; window.__dhH.splice(0).forEach(f => f())")
        self.br.wait_route("#/consult?" + self.q("pA2"))
        self.br.wait(f"document.querySelector('{HIST}')?.dataset.direction === {json.dumps(self.d2['id'])}")
        self.open_()
        self.br.wait("window.__dhQ.length === 3")
        self.assertIn(f"target={self.d2['id']}", self.js("window.__dhQ[2].url"))
        self.assertIn(f"/projects/{self.a.pA2}/", self.js("window.__dhQ[2].url"))
        self.js(answer(2, 200, {"links": []}))
        self.wait_state("empty")


class Static(unittest.TestCase):
    def test_h6_scope_of_change(self):
        ml = (REPO_ / "cw/web/moodlink.js").read_text()
        cs = (REPO_ / "cw/web/consult.js").read_text()
        body = ml[ml.index("function mlDirHistory"):ml.index("// ---------- a reference frame")]
        self.assertEqual(re.findall(r'api\("(\w+)"', body), ["GET"], "DH2 one GET, no write")
        self.assertNotIn("setInterval", body)
        self.assertNotIn("setTimeout", body)
        self.assertNotIn("innerHTML", ml[ml.index("// ---------- link history"):ml.index("// ---------- a reference frame")])
        self.assertLess(body.index("if (!owned())"), body.index('api("GET"'), "DR1 owner checked before any request")
        self.assertIn("console.error", body, "DR4 not silent")
        self.assertEqual(cs.count("mlDirHistory("), 1)
        self.assertIn('this.boards || "", mlDirHistory(this.b, this.p, this.dir),', cs)


if __name__ == "__main__":
    unittest.main()
