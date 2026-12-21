"""CW-PARALLEL-BRAND-KNOWLEDGE-LINEAGE-01 (docs/PARALLEL_BRAND_KNOWLEDGE_LINEAGE.md BL1-BL11) in headless Chrome on the F4-C.2 harness (real
server, fictional workspaces A and B). L5 lists are SYNTHETIC: built in the test and passed to the page's helper in memory, never stored or
served. LIN-02 (LC1-LC8) corrections added. AUTHORED, NOT EXECUTED (source only, UNTESTED)."""
import json
import re
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
from tests import test_f4c2_browser as B2  # noqa: E402

LIN = "[data-testid=lineage]"
DC = re.compile(r"^dc_[0-9a-f]{16}$")


class Base(B2.Base):
    def bpath(self, b=None):
        return f"/api/brands/{b or self.a.A}"

    def decision(self, title, status="approved", supersedes=None, b=None):
        body = {"title": title, "decision": f"{title} text", "rationale": "fictional", "status": status, **({"supersedes": supersedes} if supersedes else {})}
        st, d = self.c.call("POST", self.bpath(b) + "/decisions", body)
        self.assertEqual(st, 201, d)
        return d

    def fact(self, subject, category="offering", provenance="founder_stated", supersedes=None, b=None, note=""):
        body = {"category": category, "subject": subject, "statement": f"{subject} statement", "provenance": provenance, "source_note": note,
                **({"supersedes": supersedes} if supersedes else {})}
        st, f = self.c.call("POST", self.bpath(b) + "/facts", body)
        self.assertEqual(st, 201, f)
        return f

    def visit(self, b=None):
        h = f"#/brand/{b or self.a.A}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('[data-testid=workspace-facts]')")

    def lin(self, rid):
        return f"{LIN}[data-lineage={rid}]"

    def attr(self, rid, k):
        return self.js(f"(document.querySelector({json.dumps(self.lin(rid))}) || {{dataset: {{}}}}).dataset[{json.dumps(k)}] || null")

    def body(self, rid):
        """Text of the lineage block, opened by a real click on its summary (read-only disclosure)."""
        if not self.js(f"document.querySelector({json.dumps(self.lin(rid))}).open"):
            self.click(f"{self.lin(rid)} > summary")
        return self.text(self.lin(rid))

    def sent(self, n0):
        return [e["params"]["request"] for e in self.br.events[n0:] if e.get("method") == "Network.requestWillBeSent"]


class Decisions(Base):
    def test_l1_decision_chain_and_independent_records(self):
        a = self.a
        da = self.decision("Same title")
        db = self.decision("Middle", supersedes=da["id"])
        dc = self.decision("Same title", supersedes=db["id"])  # title collision with A: resolution is by id only
        ind = self.decision("Independent approved")
        prop = self.decision("Still proposed", status="proposed")
        wd = self.decision("Withdrawn one", status="proposed")
        st, out = self.c.call("POST", f"{self.bpath()}/decisions/{wd['id']}/transition", {"action": "withdraw"})
        self.assertEqual(st, 200, out)
        got = {r[0]: r[1:] for r in a.q("SELECT id, status, supersedes, superseded_by FROM decisions WHERE id IN (?,?,?)", da["id"], db["id"], dc["id"])}
        self.assertEqual(got, {da["id"]: ("superseded", None, db["id"]), db["id"]: ("superseded", da["id"], dc["id"]), dc["id"]: ("approved", db["id"], None)})  # prerequisite, keyed (no assumed ms order)
        rows0 = a.q("SELECT * FROM decisions ORDER BY id")
        self.visit()
        order = self.js("[...document.querySelectorAll('article.decision')].map(x => x.dataset.decision)")
        listed = self.c.call("GET", self.bpath() + "/decisions")[1]["decisions"]
        self.assertEqual(order, [x["id"] for x in reversed(listed)], "BL1: existing newest-first order of the actual returned list kept")
        row = {x["id"]: x for x in listed}
        self.assertEqual((row[da["id"]]["updated_at"], row[db["id"]]["updated_at"]), (row[db["id"]]["created_at"], row[dc["id"]]["created_at"]), "store contract: one ts per supersede")
        self.assertEqual([self.attr(x["id"], "chronology") for x in (da, db, dc)], ["same", "same", "same"], "LC6")
        self.assertEqual((self.attr(da["id"], "linkState"), self.attr(da["id"], "pred"), self.attr(da["id"], "succ")), ("linked", None, db["id"]))
        self.assertEqual((self.attr(db["id"], "linkState"), self.attr(db["id"], "pred"), self.attr(db["id"], "succ")), ("linked", da["id"], dc["id"]))
        self.assertEqual((self.attr(dc["id"], "linkState"), self.attr(dc["id"], "pred"), self.attr(dc["id"], "succ")), ("linked", db["id"], None))
        self.assertEqual([self.attr(x["id"], "current") for x in (da, db, dc)], [None, None, "yes"], "BL7: only the tip is current")
        old = self.body(da["id"])
        self.assertIn("Record 1 of 3", old)
        self.assertIn(f"Superseded by {db['id']}", old)
        self.assertIn("Replaced — not currently approved or locked.", old)
        self.assertIn(f"Approval recorded {row[da['id']]['approved_at']}", old)  # LC5: exact recorded string
        self.assertIn(f"at {row[da['id']]['updated_at']}", old)
        self.assertIn("(historical)", old)
        self.assertNotIn("Current approved decision", old)
        mid = self.body(db["id"])
        self.assertIn(f"Supersedes {da['id']}", mid)
        self.assertIn("recorded status: superseded", mid)
        self.assertIn(f"Superseded by {dc['id']}", mid)
        tip = self.body(dc["id"])
        self.assertIn("Record 3 of 3", tip)
        self.assertIn("Current approved decision of this lineage.", tip)
        for x, word in ((ind, "Independent record"), (prop, "Independent record"), (wd, "Withdrawn, not replaced")):
            self.assertEqual(self.attr(x["id"], "linkState"), "independent")
            self.assertIn(word, self.body(x["id"]))
        self.assertNotIn("Superseded by", self.body(wd["id"]), "BL6: withdrawal is not supersession")
        self.assertIsNone(self.attr(prop["id"], "current"))
        self.assertTrue(self.text(f"article[data-decision='{da['id']}'] > p.meta").startswith("Superseded "), "existing meta line untouched")
        self.assertTrue(self.js(f"!!document.querySelector(\"article[data-decision='{dc['id']}'] button.link\")"), "BL1: supersede control kept")
        self.assertTrue(self.js(f"[...document.querySelectorAll(\"article[data-decision='{prop['id']}'] button\")].map(b => b.textContent).join() === 'Approve,Withdraw'"))
        self.assertEqual(a.q("SELECT * FROM decisions ORDER BY id"), rows0, "read-only: nothing changed")


class Facts(Base):
    def test_l2_fact_corrections_and_plain_retirement(self):
        a = self.a
        fa = self.fact("Opening hours", category="schedule")
        fb = self.fact("Opening times", category="schedule", provenance="client_supplied", supersedes=fa["id"])
        fc = self.fact("Opening times", category="policy", provenance="founder_stated", supersedes=fb["id"], note="From the menu")
        alone = self.fact("Old price")
        st, out = self.c.call("POST", f"{self.bpath()}/facts/{alone['id']}/retire", {})
        self.assertEqual(st, 200, out)
        keep = self.fact("Location")
        self.assertEqual(a.q("SELECT status, superseded_by FROM workspace_facts WHERE id=?", alone["id"]), [("retired", None)])  # prerequisite
        self.visit()
        listed = self.c.call("GET", self.bpath() + "/facts")[1]["facts"]
        row = {x["id"]: x for x in listed}
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=workspace-facts] > ul.list > li')].map(x => x.dataset.fact)"),
                         [x["id"] for x in listed if x["status"] == "active"], "existing active order = actual returned order")
        self.assertEqual((row[fa["id"]]["retired_at"], row[fb["id"]]["retired_at"]), (row[fb["id"]]["created_at"], row[fc["id"]]["created_at"]))
        self.assertIn("3 retired", self.text("[data-testid=workspace-facts] details:not(.version):not(.lineage) > summary"))
        self.assertEqual((self.attr(fa["id"], "succ"), self.attr(fb["id"], "pred"), self.attr(fb["id"], "succ"), self.attr(fc["id"], "pred")),
                         (fb["id"], fa["id"], fc["id"], fb["id"]))
        self.assertEqual(self.attr(fc["id"], "current"), "yes")
        self.assertEqual(self.attr(keep["id"], "current"), "yes")
        self.assertEqual(self.attr(keep["id"], "linkState"), "independent")
        self.click("[data-testid=workspace-facts] details:not(.version):not(.lineage) > summary")  # retired disclosure, as before
        t_a = self.body(fa["id"])
        self.assertIn(f"Corrected by {fb['id']}", t_a)
        self.assertIn("Replaced — no longer current.", t_a)
        self.assertNotIn("Retired without replacement", t_a, "BL6: corrected is not plain retirement")
        t_b = self.body(fb["id"])
        self.assertIn("changed from it: subject, statement, source", t_b)
        self.assertIn("source: supplied by the client", t_b)
        t_c = self.body(fc["id"])
        self.assertIn("changed from it: category, source, source note", t_c)  # LC4: labels only
        self.assertNotIn("From the menu", t_c.split("This record")[1] if "This record" in t_c else t_c)
        self.assertIn(f"replaced {row[fb['id']]['retired_at']}", t_c)
        self.assertEqual([self.attr(x["id"], "chronology") for x in (fa, fb, fc)], ["same", "same", "same"])
        t_alone = self.body(alone["id"])
        self.assertEqual(self.attr(alone["id"], "linkState"), "independent")
        self.assertIn(f"Retired without replacement {row[alone['id']]['retired_at']}", t_alone)
        self.assertNotIn("Corrected by", t_alone)
        self.assertIsNone(self.attr(alone["id"], "current"))
        self.assertTrue(self.js(f"[...document.querySelectorAll(\"li[data-fact='{fc['id']}'] button\")].map(b => b.textContent).join() === 'Correct,Retire'"))


class Scope(Base):
    def test_l3_workspaces_collisions_and_wrong_routes(self):
        a = self.a
        fa = self.fact("Shared subject")
        fb_other = self.fact("Shared subject", b=a.B)
        db_other = self.decision("Secret other title", b=a.B)
        st, out = self.c.call("POST", self.bpath() + "/facts", {"category": "other", "subject": "x", "statement": "y", "provenance": "founder_stated", "supersedes": fb_other["id"]})
        self.assertEqual(st, 404, out)  # cross-workspace correction refused by the server (unchanged)
        st, out = self.c.call("POST", self.bpath() + "/decisions", {"title": "x", "decision": "y", "status": "approved", "supersedes": db_other["id"]})
        self.assertEqual(st, 404, out)
        self.visit()
        page = self.js("document.querySelector('#main').innerHTML")
        self.assertIn(fa["id"], page)
        for leak in (fb_other["id"], db_other["id"], "Secret other title"):
            self.assertNotIn(leak, page)  # innerHTML includes every data-* attribute
        self.assertEqual(self.attr(fa["id"], "linkState"), "independent")
        self.visit(a.B)  # real workspace switch by route
        self.assertEqual(self.js("document.body.dataset.workspace"), a.B)
        page_b = self.js("document.querySelector('#main').innerHTML")
        self.assertIn(fb_other["id"], page_b)
        self.assertNotIn(fa["id"], page_b)
        h = "#/brand/br_" + "0" * 16
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('#main .error, #main [role=alert]') || /went wrong|not found/i.test(document.querySelector('#main').innerText)")
        self.assertEqual(self.js(f"document.querySelectorAll('{LIN}').length"), 0)
        self.visit()


class Requests(Base):
    def test_l4_disclosure_is_read_only_and_requests_nothing(self):
        d = self.decision("Quiet")
        f = self.fact("Quiet fact")
        self.visit()
        # LC8: the route's own bookkeeping PUT /api/workspace-state (rememberRoute) follows render. Wait for its completion entry, bounded,
        # because the app may legitimately skip it (same route already saved). Cadence limit: CDP events only, not exhaustive attribution.
        try:
            self.br.wait("performance.getEntriesByType('resource').some(e => e.name.endsWith('/api/workspace-state'))", timeout=5)
        except Exception:
            pass
        for rid in (d["id"], f["id"]):
            self.assertFalse(self.js(f"document.querySelector({json.dumps(self.lin(rid))}).open"), "BL1: closed initially")
            n0 = len(self.br.events)
            self.click(f"{self.lin(rid)} > summary")
            self.br.wait(f"document.querySelector({json.dumps(self.lin(rid))}).open")
            self.click(f"{self.lin(rid)} > summary")
            self.br.wait(f"!document.querySelector({json.dumps(self.lin(rid))}).open")
            self.assertEqual(self.sent(n0), [], "BL1: opening/closing lineage sends no request (observed until the toggle completed)")
            self.assertEqual(self.js(f"document.querySelectorAll({json.dumps(self.lin(rid) + ' a, ' + self.lin(rid) + ' button, ' + self.lin(rid) + ' input')}).length"), 0)
        self.assertTrue(self.js("!!document.querySelector('#decision-form') && !!document.querySelector('#fact-form')"))


# SYNTHETIC lists for the page helper (in memory only).
BR = "br_" + "a" * 16
OTHER = "br_" + "b" * 16


def dec(n, status="approved", sup=None, by=None, brand=BR, **k):
    r = {"id": f"dc_{n:016x}", "brand_id": brand, "title": f"T{n}", "decision": "d", "rationale": "", "status": status,
         "supersedes": sup if sup is None else f"dc_{sup:016x}", "superseded_by": by if by is None else f"dc_{by:016x}",
         "created_at": "2026-12-01T00:00:00.000+00:00", "approved_at": "2026-12-01T00:00:00.000+00:00", "updated_at": "2026-12-02T00:00:00.000+00:00"}
    r.update(k)
    return r


def fct(n, status="active", sup=None, by=None, **k):
    r = {"id": f"wf_{n:016x}", "brand_id": BR, "category": "other", "subject": f"S{n}", "statement": "s", "provenance": "founder_stated",
         "source_note": "", "status": status, "supersedes": sup if sup is None else f"wf_{sup:016x}",
         "superseded_by": by if by is None else f"wf_{by:016x}", "created_at": "2026-12-01T00:00:00.000+00:00",
         "retired_at": "2026-12-02T00:00:00.000+00:00" if status == "retired" else None}
    r.update(k)
    return r


class Helper(Base):
    def run_(self, kind, recs):
        """States, labels and text of lineageView for each SYNTHETIC record, in list order; never throws."""
        return self.js(f"""(() => {{ const L = {json.dumps(recs)}; const m = brandLineage({json.dumps(kind)}, L, {json.dumps(BR)});
          return L.map(r => {{ const v = lineageView({json.dumps(kind)}, m.get(r), r); return [v.dataset.linkState, v.dataset.current || null, v.textContent, v.innerHTML]; }}); }})()""")

    def states(self, kind, recs):
        return [x[0] for x in self.run_(kind, recs)]

    def test_l5_malformed_and_inconsistent_fail_closed(self):
        self.visit()
        good = [dec(1, "superseded", by=2), dec(2, sup=1)]
        self.assertEqual(self.states("decision", good), ["linked", "linked"])
        cases = {
            "one-sided forward": [dec(1, "superseded", by=2), dec(2)],
            "one-sided back": [dec(1), dec(2, sup=1)],
            "missing target": [dec(2, sup=1)],
            "self link": [dec(1, "superseded", sup=1, by=1)],
            "cycle": [dec(1, "superseded", sup=2, by=2), dec(2, "superseded", sup=1, by=1)],
            "fork": [dec(1, "superseded", by=2), dec(2, sup=1), dec(3, sup=1)],
            "unknown status": [dec(1, "weird", by=2), dec(2, sup=1)],
            "superseded without successor": [dec(1, "superseded")],
            "withdrawn as successor": [dec(1, "superseded", by=2), dec(2, "withdrawn", sup=1)],
            "malformed pointer": [dec(1, superseded_by="dc_XYZ<b>")],
            "cross-kind pointer": [dec(1, "superseded", superseded_by="wf_" + "1" * 16)],
        }
        for name, recs in cases.items():
            with self.subTest(name):
                out = self.run_("decision", recs)
                self.assertTrue(all(s == "inconsistent" for s, *_ in out), (name, out))
                self.assertTrue(all(c is None for _, c, *_ in out), name)  # no current claim
                self.assertFalse(any("Independent" in t or "Current approved" in t or "Superseded by" in t for _, _, t, _ in out), name)
                self.assertNotIn("XYZ", "".join(t for _, _, t, _ in out))
        dup = [dec(1), dec(1)]
        self.assertEqual(self.states("decision", dup), ["unverifiable", "unverifiable"])
        wrong = [dec(1, brand=OTHER), dec(2, "approved", sup=1)]
        out = self.run_("decision", wrong)
        self.assertEqual([x[0] for x in out], ["unverifiable", "inconsistent"])
        self.assertNotIn("T1", "".join(x[2] for x in out), "no other-workspace detail")
        bad_id = [dict(dec(1), id="dc_1")]
        self.assertEqual(self.states("decision", bad_id), ["unverifiable"])
        missing = dec(1, "withdrawn")
        del missing["superseded_by"]
        self.assertEqual(self.states("decision", [missing]), ["incomplete"])
        self.assertEqual(self.states("decision", [dec(1, "withdrawn")]), ["independent"])  # explicit null vs missing
        self.assertEqual(self.js("(() => { const m = brandLineage('decision', {not: 'a list'}, 'x'); return m.size; })()"), 0)
        self.assertEqual(self.js("lineageView('decision', undefined, {id: 'dc_1'}).dataset.linkState"), "unverifiable")

    def test_l5b_facts_null_vs_missing_provenance_and_hostile_text(self):
        self.visit()
        alone_null = fct(1, "retired")
        alone_missing = fct(2, "retired")
        del alone_missing["superseded_by"]
        hostile = fct(3, subject="<img src=x onerror=window.__pwned=1>", provenance="partner_claimed")
        out = self.run_("fact", [alone_null, alone_missing, hostile])
        self.assertEqual([x[0] for x in out], ["independent", "incomplete", "independent"])
        self.assertIn("Retired without replacement", out[0][2])
        self.assertNotIn("Retired without replacement", out[1][2])
        self.assertIn("source: source not recorded", out[2][2], "BL8: unknown provenance is not client-supplied")
        self.assertNotIn("<img", out[2][3])  # subject is text, never markup (only shown in a linked neighbour line; none here)
        chain = [fct(1, "retired", by=2), fct(2, sup=1, subject="S1", category="pricing", provenance="client_supplied")]
        out = self.run_("fact", chain)
        self.assertEqual([x[0] for x in out], ["linked", "linked"])
        self.assertIn("changed from it: category, source", out[1][2])
        hostile_chain = [fct(1, "retired", by=2, subject="<b>x</b>"), fct(2, sup=1)]
        out = self.run_("fact", hostile_chain)
        self.assertIn("“<b>x</b>”", out[1][2])
        self.assertNotIn("<b>", out[1][3].replace("&lt;b&gt;", ""))
        self.assertIsNone(self.js("window.__pwned || null"))
        bad_time = [fct(1, "retired", retired_at="yesterday")]
        self.assertIn("Retired without replacement invalid value (not shown)", self.run_("fact", bad_time)[0][2])  # LC5 invalid vs missing
        self.assertIn("Retired without replacement not recorded", self.run_("fact", [fct(1, "retired", retired_at=None)])[0][2])
        active_with_successor = [fct(1, "active", by=2), fct(2, sup=1)]
        self.assertEqual([x[0] for x in self.run_("fact", active_with_successor)], ["inconsistent", "inconsistent"])


    def test_l5c_excluded_claimants_fallback_times_and_compare(self):
        """LIN-02 LC1-LC6 on SYNTHETIC in-memory lists."""
        self.visit()
        T = "2026-12-02T00:00:00.000+00:00"
        dup_a, dup_b = dict(dec(9), superseded_by=f"dc_{1:016x}"), dec(9)
        claimants = {
            "duplicate claimant": [dec(1, "withdrawn"), dup_a, dup_b],
            "invalid-id claimant": [dec(1, "withdrawn"), dict(dec(9, sup=1), id="dc_bad")],
            "wrong-brand claimant": [dec(1, "withdrawn"), dec(9, sup=1, brand=OTHER, title="Foreign secret")],
        }
        for name, recs in claimants.items():
            with self.subTest(name):
                out = self.run_("decision", recs)
                self.assertEqual(out[0][0], "inconsistent", (name, out))  # never false independent
                self.assertTrue(all(s == "unverifiable" for s, *_ in out[1:]), name)
                txt = "".join(x[2] + x[3] for x in out)
                self.assertNotIn("dc_bad", txt)
                self.assertNotIn("Foreign secret", txt)
                self.assertNotIn(f"dc_{9:016x}", txt, "LC1: no unverified id in text or data-*")
        chain = [dec(1, "superseded", by=2, updated_at=T), dec(2, sup=1, created_at=T), dict(dec(3, sup=1), id="dc_" + "z" * 16)]
        self.assertEqual(self.states("decision", chain)[:2], ["inconsistent", "inconsistent"], "LC2: extra excluded claimant on a reciprocal chain")
        unrelated = [dec(1, "superseded", by=2, updated_at=T), dec(2, sup=1, created_at=T), dec(7, brand=OTHER, supersedes=f"dc_{8:016x}")]
        self.assertEqual(self.states("decision", unrelated)[:2], ["linked", "linked"], "LC2: unrelated foreign row does not contaminate")
        self.assertEqual(self.js(f"[...brandLineage('decision', {json.dumps([dec(1)])}, 'br_X').values()].map(v => v.state)"), ["unverifiable"], "LC1: bad page brand")
        self.assertEqual(self.js(f"[...brandLineage('decision', [[{json.dumps(dec(1))}]], {json.dumps(BR)}).values()].map(v => v.state)"), ["unverifiable"], "LC1: array row")
        thrown = self.js(f"""(() => {{ const L = [{json.dumps(dec(1))}, {json.dumps(dict(dec(2), id='dc_raw<x>'))}];
          Object.defineProperty(L[0], 'status', {{ get() {{ throw new Error('boom'); }} }});
          const m = brandLineage('decision', L, {json.dumps(BR)});
          return L.map(r => {{ const v = lineageView('decision', m.get(r), {{id: r.id}}); return [v.dataset.linkState, v.outerHTML]; }}); }})()""")
        self.assertEqual([x[0] for x in thrown], ["inconsistent", "unverifiable"], "LC3 fallback")
        self.assertNotIn("dc_raw", thrown[1][1])
        late = "2026-12-02T00:00:01.000+00:00"
        out = self.run_("decision", [dec(1, "superseded", by=2, updated_at=T), dec(2, sup=1, created_at=late)])
        self.assertIn("recorded times disagree; chronology not verified", out[0][2])
        same_instant = [dec(1, "superseded", by=2, updated_at="2026-12-02T08:00:00.000+08:00"), dec(2, sup=1, created_at=T)]
        self.assertIn("recorded at the same moment", self.run_("decision", same_instant)[0][2], "LC6: same instant, different zone")
        for bad in ("2026-02-30T00:00:00Z", "2026-12-02T24:00:00Z", "2026-12-02T00:00:00", "2026-12-02 00:00:00Z", "2026-12-02T00:00:00+15:00", "2026-13-01T00:00:00Z"):
            with self.subTest(bad):
                self.assertIn("Retired without replacement invalid value (not shown)", self.run_("fact", [fct(1, "retired", retired_at=bad)])[0][2])
        self.assertIn("2024-02-29T00:00:00.000+00:00", self.run_("fact", [fct(1, "retired", retired_at="2024-02-29T00:00:00.000+00:00")])[0][2])
        no_appr = self.run_("decision", [dec(1, "superseded", by=2, approved_at=None), dec(2, sup=1)])[0][2]
        self.assertIn("Approval time not recorded (historical).", no_appr)
        p, s = fct(1, "retired", by=2, source_note="old note"), fct(2, sup=1, source_note="new note")
        del s["statement"]
        txt = self.run_("fact", [p, s])[1][2]
        self.assertIn("changed from it: source note", txt)
        self.assertIn("could not compare: statement", txt)
        self.assertNotIn("old note", txt)
        self.assertNotIn("new note", txt)
        q = fct(2, sup=1, provenance="partner_claimed")
        txt = self.run_("fact", [fct(1, "retired", by=2), q])[1][2]
        self.assertIn("could not compare: source", txt)
        self.assertNotIn("changed from it", txt)
        self.assertNotIn("no compared field changed", txt)


class Static(unittest.TestCase):
    def test_l6_scope_of_change(self):
        src = (REPO_ / "cw/web/app.js").read_text()
        self.assertEqual(src.count("brandLineage("), 3)  # definition + decisionsSection + factsSection
        self.assertEqual(src.count("lineageView("), 3)
        start, end = src.index("const LIN = {"), src.index("function decisionsSection(")
        block = src[start:end]
        self.assertIn("linChrono(", block)
        self.assertIn("safe === true", block)
        for banned in ("api(", "fetch(", "setTimeout", "setInterval", "localStorage", "sessionStorage", "innerHTML", "location.", "route("):
            self.assertNotIn(banned, block, banned)


if __name__ == "__main__":
    unittest.main()
