"""CW-PARALLEL-BRAND-KNOWLEDGE-LINEAGE-01 (docs/PARALLEL_BRAND_KNOWLEDGE_LINEAGE.md BL1-BL11) in headless Chrome on the F4-C.2 harness (real
server, fictional workspaces A and B). L5 lists are SYNTHETIC: built in the test and passed to the page's helper in memory, never stored or
served. AUTHORED, NOT EXECUTED in this package (source only, UNTESTED)."""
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

    def fact(self, subject, category="offering", provenance="founder_stated", supersedes=None, b=None):
        body = {"category": category, "subject": subject, "statement": f"{subject} statement", "provenance": provenance, "source_note": "",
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
        self.assertEqual(a.q("SELECT id, status, supersedes, superseded_by FROM decisions WHERE id IN (?,?,?) ORDER BY created_at, id", da["id"], db["id"], dc["id"]),
                         [(da["id"], "superseded", None, db["id"]), (db["id"], "superseded", da["id"], dc["id"]), (dc["id"], "approved", db["id"], None)])  # prerequisite
        rows0 = a.q("SELECT * FROM decisions ORDER BY id")
        self.visit()
        order = self.js("[...document.querySelectorAll('article.decision')].map(x => x.dataset.decision)")
        listed = self.c.call("GET", self.bpath() + "/decisions")[1]["decisions"]
        self.assertEqual(order, [x["id"] for x in reversed(listed)], "BL1: existing newest-first order kept")
        self.assertEqual((self.attr(da["id"], "linkState"), self.attr(da["id"], "pred"), self.attr(da["id"], "succ")), ("linked", None, db["id"]))
        self.assertEqual((self.attr(db["id"], "linkState"), self.attr(db["id"], "pred"), self.attr(db["id"], "succ")), ("linked", da["id"], dc["id"]))
        self.assertEqual((self.attr(dc["id"], "linkState"), self.attr(dc["id"], "pred"), self.attr(dc["id"], "succ")), ("linked", db["id"], None))
        self.assertEqual([self.attr(x["id"], "current") for x in (da, db, dc)], [None, None, "yes"], "BL7: only the tip is current")
        old = self.body(da["id"])
        self.assertIn("Record 1 of 3", old)
        self.assertIn(f"Superseded by {db['id']}", old)
        self.assertIn("Replaced — not currently approved or locked.", old)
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
        fc = self.fact("Opening times", category="policy", provenance="founder_stated", supersedes=fb["id"])
        alone = self.fact("Old price")
        st, out = self.c.call("POST", f"{self.bpath()}/facts/{alone['id']}/retire", {})
        self.assertEqual(st, 200, out)
        keep = self.fact("Location")
        self.assertEqual(a.q("SELECT status, superseded_by FROM workspace_facts WHERE id=?", alone["id"]), [("retired", None)])  # prerequisite
        self.visit()
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=workspace-facts] > ul.list > li')].map(x => x.dataset.fact)"), [fc["id"], keep["id"]])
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
        self.assertIn("changed from it: category, source", self.body(fc["id"]))
        t_alone = self.body(alone["id"])
        self.assertEqual(self.attr(alone["id"], "linkState"), "independent")
        self.assertIn("Retired without replacement", t_alone)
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
            self.assertNotIn(leak, page)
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
        self.assertIn("Retired without replacement not recorded", self.run_("fact", bad_time)[0][2])
        active_with_successor = [fct(1, "active", by=2), fct(2, sup=1)]
        self.assertEqual([x[0] for x in self.run_("fact", active_with_successor)], ["inconsistent", "inconsistent"])


class Static(unittest.TestCase):
    def test_l6_scope_of_change(self):
        src = (REPO_ / "cw/web/app.js").read_text()
        self.assertEqual(src.count("brandLineage("), 3)  # definition + decisionsSection + factsSection
        self.assertEqual(src.count("lineageView("), 3)
        start, end = src.index("const LIN = {"), src.index("function decisionsSection(")
        block = src[start:end]
        for banned in ("api(", "fetch(", "setTimeout", "setInterval", "localStorage", "sessionStorage", "innerHTML", "location.", "route("):
            self.assertNotIn(banned, block, banned)


if __name__ == "__main__":
    unittest.main()
