"""CW-PARALLEL-MOODBOARD-PORTFOLIO-01: moodboard index find/filter and producer-shaped validation (docs/MBP01_ACCEPTANCE.md P1–P11).

Fictional data only. AUTHORED, NOT EXECUTED (0 executions by bound). Real producer rows come from the running app; simulated faults are
labelled and injected with CDP Fetch interception of the one list GET.
"""
import base64
import json
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c2_browser as B2  # noqa: E402
from tests.harness import approve_via_preview  # noqa: E402

MB = lambda n: f"mb_{n:016x}"  # noqa: E731  producer-shaped fictional ids
IM = lambda n: f"im_{n:016x}"  # noqa: E731


class Portfolio(B2.Base):
    # ---- helpers
    def decide(self, mid, kind, rev, p="pA"):
        path, body = f"{self.base(p)}/moodboards/{mid}/decisions", {"kind": kind, "revision": rev}
        st, out = approve_via_preview(self.c.call, path, body) if kind == "approved" else self.c.call("POST", path, body)
        self.assertIn(st, (200, 201), out)

    def cards(self):
        return self.js("[...document.querySelectorAll('[data-testid=mb-list] .mb-card')].map(x => x.dataset.board)")

    def find(self, q="", st="all"):
        self.js(f"(() => {{ const f = document.querySelector('#mb-find'); f.value = {json.dumps(q)}; f.dispatchEvent(new Event('input', {{bubbles: true}})); }})()")
        self.choose("#mb-standing", st)

    def list_gets(self, since, p="pA"):
        u = self.base(p) + "/moodboards"
        return [x for x in self.requests(since) if x.split("?")[0].endswith(u)]

    def writes(self, since):
        return [(e["params"]["request"]["method"], e["params"]["request"]["url"]) for e in self.br.events[since:]
                if e.get("method") == "Network.requestWillBeSent" and e["params"]["request"]["method"] not in ("GET", "HEAD")]

    def fake(self, body, status=200, ctype="application/json", p="pA"):
        """SIMULATED: answer the next list GET with `body` instead of the producer."""
        url = self.base(p) + "/moodboards"
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*{url}", "requestStage": "Request"}]})
        self.addCleanup(lambda: self.br.send("Fetch.disable"))
        self.br.events.clear()
        return lambda: self.answer(body, status, ctype)

    def answer(self, body, status, ctype):
        t0, ev = time.time(), None
        while time.time() - t0 < 10 and not ev:
            self.br.pump(0.05)
            ev = next((e for e in self.br.events if e.get("method") == "Fetch.requestPaused"), None)
        self.assertIsNotNone(ev, "list GET was not intercepted")
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.br.send("Fetch.fulfillRequest", {"requestId": ev["params"]["requestId"], "responseCode": status,
                                              "responseHeaders": [{"name": "Content-Type", "value": ctype}], "body": base64.b64encode(raw).decode()})
        self.br.send("Fetch.disable")

    def go_fake(self, body, status=200, ctype="application/json", p="pA"):
        release = self.fake(body, status, ctype, p)
        h = f"#/moodboards?brand={self.a.A}" + (f"&project={getattr(self.a, p)}" if p else "&scope=workspace")
        self.js(f"location.hash = {json.dumps(h)}")
        release()
        self.br.wait_route(h)

    def row(self, n, p="pA", **k):
        """SIMULATED row in the producer's shape (cw/moodboards.py list/_head)."""
        r = {"id": MB(n), "brand_id": self.a.A, "project_id": getattr(self.a, p) if p else None, "current_revision": 1, "approved_revision": None, "state": "exploring",
             "state_label": "Exploring", "created_at": "2026-12-01T00:00:00Z", "updated_at": "2026-12-01T00:00:00Z", "derived_from": None,
             "title": f"Board {n} (fictional)", "intent": "", "items": 0, "covers": []}
        r.update(k)
        return r

    # ---- real producer rows
    def test_a_real_standings_search_filter_order(self):
        """P7/P11 on producer data: standings, producer order, local search, reset, no extra GETs or writes beyond route memory."""
        m1 = self.make(T.item(1, "text", text="a"), title="Warm and slow (fictional)", intent="clay, morning light")
        m2 = self.make(title="Cold and precise (fictional)", intent="steel")
        m3 = self.make(title="Coastal haze (fictional)", intent="warm fog")
        m4 = self.make(title="Parked idea (fictional)")
        self.decide(m2["id"], "approved", 1)
        self.decide(m3["id"], "approved", 1)
        self.save(m3["id"], title="Coastal haze, revised (fictional)")
        self.decide(m4["id"], "set_aside", 1)
        self.go()
        self.assertEqual(self.cards(), [m1["id"], m2["id"], m3["id"], m4["id"]])  # producer order, set aside in its own group
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=mb-list] [data-testid=mb-state]')].map(x => x.dataset.state)"),
                         ["exploring", "approved", "approved_edited_since", "set_aside"])
        self.assertIn("Set aside (1)", self.text("[data-testid=mb-list]"))
        since = len(self.br.events)
        self.find("warm")
        self.assertEqual(self.cards(), [m1["id"], m3["id"]])  # title OR intent, order kept
        self.assertEqual(self.text("[data-testid=mb-count]"), "Showing 2 of 4 boards.")
        self.find("", "approved")
        self.assertEqual(self.cards(), [m2["id"]])
        self.find("", "approved_edited_since")
        self.assertEqual(self.cards(), [m3["id"]])
        self.find("", "set_aside")
        self.assertEqual(self.cards(), [m4["id"]])
        self.find("nothing like this", "all")
        self.assertIn("No board matches", self.text("[data-testid=mb-no-match]"))
        self.assertIn("There are 4 boards here", self.text("[data-testid=mb-no-match]"))  # no match is not no boards
        self.click("#mb-reset")
        self.assertEqual(self.cards(), [m1["id"], m2["id"], m3["id"], m4["id"]])
        self.assertEqual(self.list_gets(since), [])  # filtering is local
        self.assertEqual(self.writes(since), [])
        self.assertNotRegex(self.text("[data-testid=mb-index]").lower(), r"\bbest\b|\bbetter\b|recommend|score|rank")

    def test_b_genuine_empty_and_workspace_scope(self):
        """P6: a real empty list keeps the original wording; workspace scope reads project_id null exactly."""
        self.go(p="pA2")
        self.assertIn("No boards here yet.", self.text("[data-testid=mb-index]"))
        self.assertFalse(self.js("!!document.querySelector('[data-testid=mb-omitted], [data-testid=mb-unavailable]')"))
        st, ws = self.c.call("POST", self.base(None) + "/moodboards", T.board(title="Workspace board (fictional)"))
        self.assertEqual(st, 201, ws)
        self.go(p=None)
        self.assertIn(ws["id"], self.cards())

    def test_c_compare_hidden_selection_cleared(self):
        """P8: a selected board hidden by the filter is deselected and disclosed; compare uses visible valid ids, same scope."""
        a1, a2, a3 = (self.make(title=t) for t in ("Alpha one (fictional)", "Alpha two (fictional)", "Beta (fictional)"))
        self.go()
        for m in (a1, a2, a3):
            self.click(f"[data-compare={m['id']}]")
        self.assertEqual(self.js("document.querySelector('#mb-compare').textContent"), "Compare (3)")
        self.find("alpha")
        self.assertIn("1 board no longer shown was taken out", self.text("[data-testid=mb-hidden-cleared]"))
        self.assertEqual(self.js("document.querySelector('#mb-compare').textContent"), "Compare (2)")
        self.click("#mb-reset")
        self.assertFalse(self.js(f"document.querySelector('[data-compare={a3['id']}]').checked"))  # not silently re-selected
        self.click("#mb-compare")
        self.br.wait("document.querySelector('[data-testid=mb-compare-page]')")
        self.assertEqual(self.js("new URLSearchParams(location.hash.split('?')[1]).get('compare')"), f"{a1['id']}-{a2['id']}")
        self.assertIn(f"project={self.a.pA}", self.js("location.hash"))

    def test_d_create_flow_unchanged(self):
        """P11: the new-board form still works with a filter applied."""
        self.make(title="Existing (fictional)")
        self.go()
        self.find("zzz")
        self.br.type_into("#mb-new-title", "Made with a filter on (fictional)")
        self.click("#mb-create")
        self.br.wait("document.querySelector('[data-testid=mb-root]')")
        self.assertIn("&board=mb_", self.js("location.hash"))

    # ---- SIMULATED faults
    def test_e_unreadable_envelopes(self):
        """P1: wrong envelope, non-JSON, 404, 500 → local unavailable; form stays; no card or image request."""
        for body, status, ctype in (({"items": []}, 200, "application/json"), (b"<html>not json</html>", 200, "text/html"),
                                    ({"error": "not found"}, 404, "application/json"), ({"error": "boom"}, 500, "application/json"), ([], 200, "application/json")):
            with self.subTest(status=status, body=body):
                since = len(self.br.events)
                self.go_fake(body, status, ctype)
                self.br.wait("document.querySelector('[data-testid=mb-unavailable]')")
                self.assertTrue(self.js("!!document.querySelector('#mb-create') && !document.querySelector('.mb-card')"))
                self.assertNotIn("No boards here yet", self.text("[data-testid=mb-index]"))
                self.assertEqual([u for u in self.requests(since) if "/board-images/" in u], [])
                self.tearDown()

    def test_f_identity_faults_omitted(self):
        """P2/P6: duplicate, foreign brand, foreign project, null mismatch, malformed id → omitted and counted; no link, compare or URL for them."""
        good = self.row(1, title="Good (fictional)")
        faults = [self.row(2), self.row(2, title="Duplicate twin"), self.row(3, brand_id=self.a.B), self.row(4, project_id=self.a.pA2),
                  self.row(5, project_id=None), self.row(6, id="mb_../../x"), self.row(7, id=None), "not an object", None]
        since = len(self.br.events)
        self.go_fake({"boards": [good] + faults})
        self.br.wait("document.querySelector('[data-testid=mb-omitted]')")
        self.assertEqual(self.cards(), [good["id"]])
        self.assertIn("9 boards in the reply could not be read safely", self.text("[data-testid=mb-omitted]"))
        html = self.js("document.querySelector('[data-testid=mb-index]').outerHTML")
        for bad in (MB(2), MB(3), MB(4), MB(5), "mb_../../x", "Duplicate twin"):
            self.assertNotIn(bad, html)
        self.assertEqual([u for u in self.requests(since) if "/board-images/" in u], [])
        # workspace scope: a row with a project id is not a workspace board
        self.tearDown()
        self.go_fake({"boards": [self.row(8, p=None), self.row(9, p=None, project_id=self.a.pA)]}, p=None)
        self.br.wait("document.querySelector('[data-testid=mb-omitted]')")
        self.assertEqual(self.cards(), [MB(8)])

    def test_g_standing_and_origin_faults(self):
        """P3/P4: inconsistent standing or malformed origin is omitted; no approval claim from a malformed shape."""
        rows = [self.row(1, state="approved", approved_revision=1),
                self.row(2, state="approved", approved_revision=2, current_revision=3),  # approved must equal current
                self.row(3, state="approved_edited_since", approved_revision=3, current_revision=3),
                self.row(4, state="exploring", approved_revision=1),
                self.row(5, state="published"), self.row(6, current_revision=0), self.row(7, current_revision="1"),
                self.row(8, title="   "), self.row(9, title="x" * 121), self.row(10, items=-1), self.row(11, covers=None),
                self.row(12, derived_from={"board": "elsewhere", "revision": 1}), self.row(13, derived_from={"board": MB(1), "revision": 1}),
                self.row(14, state="set_aside", approved_revision=1, current_revision=2)]
        self.go_fake({"boards": rows})
        self.br.wait("document.querySelector('[data-testid=mb-omitted]')")
        self.assertEqual(self.cards(), [MB(1), MB(13), MB(14)])
        self.assertIn("11 boards", self.text("[data-testid=mb-omitted]"))
        self.assertIn("Alternative of Board 1 (fictional), revision 1", self.text(f".mb-card[data-board={MB(13)}]"))
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=mb-list] [data-state=approved]').length"), 1)

    def test_h_all_rows_unreadable_vs_empty(self):
        """P6: every row rejected is not 'no boards yet'."""
        self.go_fake({"boards": [self.row(1, brand_id=self.a.B)]})
        self.br.wait("document.querySelector('[data-testid=mb-none-readable]')")
        self.assertNotIn("No boards here yet", self.text("[data-testid=mb-index]"))
        self.assertIn("1 board in the reply could not be read safely and is not shown.", self.text("[data-testid=mb-omitted]"))

    def test_i_unsafe_covers_and_markup(self):
        """P5/P10: malformed cover entries build no URL and are counted; markup in title/intent/label stays text."""
        xss = '<img src=x onerror="window.__pwned=1"><b>x</b>'
        covers = [{"image_id": IM(1), "label": xss[:200], "crop": None}, {"image_id": "../../etc", "label": "bad"}, {"image_id": IM(2), "label": ""},
                  {"image_id": IM(3)}, "nope"]
        self.go_fake({"boards": [self.row(1, title=xss[:120], intent=xss, items=5, covers=covers), self.row(2, items=2, covers=[{"image_id": 5, "label": "n"}])]})
        self.br.wait("document.querySelectorAll('.mb-card').length === 2")
        self.br.pump(0.3)
        srcs = self.js("[...document.querySelectorAll('[data-testid=mb-list] img')].map(i => i.getAttribute('src'))")
        self.assertEqual(srcs, [f"{self.base()}/board-images/{IM(1)}?copy=preview"])
        self.assertIn("4 picture entries not readable", self.text(f".mb-card[data-board={MB(1)}]"))
        self.assertIn("Picture entry not readable", self.text(f".mb-card[data-board={MB(2)}]"))
        self.assertEqual(self.js("[window.__pwned || 0, document.querySelectorAll('#main img[src=x], #main .mb-card b').length]"), [0, 0])

    def test_j_late_list_reply_after_route_change(self):
        """P9: a list reply for project A that arrives after switching to project A2 cannot draw over A2."""
        self.make(title="Only in Spring (fictional)")
        url = self.base("pA") + "/moodboards"
        self.br.send("Fetch.enable", {"patterns": [{"urlPattern": f"*{url}", "requestStage": "Request"}]})
        self.addCleanup(lambda: self.br.send("Fetch.disable"))
        self.br.events.clear()
        self.js(f"location.hash = {json.dumps(f'#/moodboards?brand={self.a.A}&project={self.a.pA}')}")
        t0, ev = time.time(), None
        while time.time() - t0 < 10 and not ev:
            self.br.pump(0.05)
            ev = next((e for e in self.br.events if e.get("method") == "Fetch.requestPaused"), None)
        if ev is None:
            self.skipTest("held request not intercepted: late-reply path not exercised (disclosed, not a pass)")
        self.br.send("Fetch.disable")  # later requests (A2) pass; the held A request stays paused until continued
        self.go(p="pA2")
        try:
            self.br.send("Fetch.continueRequest", {"requestId": ev["params"]["requestId"]})
        except Exception:  # noqa: BLE001
            self.skipTest("held request was cancelled by the browser before release: late-reply path not exercised (disclosed)")
        self.br.pump(1.0)
        self.assertIn(f"project={self.a.pA2}", self.js("location.hash"))
        self.assertNotIn("Only in Spring", self.text("#main"))


if __name__ == "__main__":
    unittest.main()
