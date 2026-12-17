"""F4-D.3 inline conversational editing and pinned references, server side (docs/F4D3_ACCEPTANCE.md): V13-V15, V17, E1, E9, E12, E15, E18, S1-S17,
S24, P4. Synthetic records and fictional workspaces only. No Resolve, model, network or founder data. Browser criteria: tests/test_f4d3_browser.py."""
import copy
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import consultation, planning, recordrefs as rr, restore, store as SM  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.store import Conflict, NotFound, Store  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c3 as T3  # noqa: E402
from tests import test_f4d1 as D  # noqa: E402
from tests.harness import REPO, Client, Server  # noqa: E402

OUT = REPO / "evidence/f4d3"
scene, card, shot, task, content = D.scene, D.card, D.shot, D.task, D.content


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


def rich():
    return content(scenes=[scene(1), scene(2, locked=True), scene(3)], cards=[card(1, scene_id="sc_s0001"), card(2)],
                   shots=[shot(1, scene_id="sc_s0002"), shot(2)], tasks=[task(1), task(2, deps=[1], footage=["sh_h0001"])],
                   fields={"key_message": "Key", "objective": {"text": "Aim", "source": None, "locked": True}})


class Base(D.Base):
    conversation = T3.Links.conversation

    def setUp(self):
        super().setUp()
        self.R = rr.RecordRefs(self.a.store)

    def grant(self, kind, rid, made_in, scope):
        """F4-D.3R: a conversation save carries the grant of its editor, as the UI does (None when the conversation cannot have one)."""
        if made_in in (None, "page"):
            return None
        try:
            return self.R.grant(self.a.A, made_in, kind, rid, rr.scope_text(kind, scope))["grant"]
        except (Conflict, NotFound, v.ValidationError):
            return None

    def save(self, d, ct, scope=None, made_in=None, deliv=("storyboard",), grant_scope="same"):
        body = {"revision": d["revision"], "deliverables": [{"key": k} for k in deliv], "content": copy.deepcopy(ct)}
        if scope is not None:
            body["scope"] = scope
        if made_in is not None:
            body["made_in"] = made_in
        rev, dv, c2 = planning.save_request(body)
        sc, mi = planning.save_options(body)
        g = self.grant("plan", d["id"], mi, sc if grant_scope == "same" else rr.plan_scope(grant_scope))
        return self.a.plans.save_draft(self.a.A, self.a.pA, d["id"], rev, dv, c2, sc, mi, g)

    def dsave(self, d, ch, note_=None, links=None, scope=None, made_in=None, p="pA"):
        body = {"revision": d["revision"], "choices": copy.deepcopy(ch), "note": d.get("note", "") if note_ is None else note_,
                "evidence_links": copy.deepcopy(d.get("evidence_links", []) if links is None else links)}
        if scope is not None:
            body["scope"] = scope
        if made_in is not None:
            body["made_in"] = made_in
        rev, c2, n2, l2 = consultation.draft_save(body)
        sc, mi = consultation.save_options(body)
        g = self.grant("direction", d["id"], mi, sc) if p == "pA" else None
        return self.dirs.save_draft(self.a.A, getattr(self.a, p), d["id"], rev, c2, n2, l2, sc, mi, g)

    def made(self, t, col, rid):
        return [r[0] for r in self.a.q(f"SELECT made_in FROM {t} WHERE {col}=? ORDER BY id", rid)]

    def dump(self):
        return self.a.state()[0]

    def total(self):
        c = sqlite3.connect(self.a.root / "cw.sqlite3")
        try:
            return "\n".join(c.iterdump())
        finally:
            c.close()


# ---------------------------------------------------------------- S1-S5 plan scopes
class PlanScope(Base):
    def start(self):
        return self.save(self.draft(), rich())

    def test_s2_every_plan_scope_in_scope(self):
        out = {}
        cases = []
        for sec in ("scenes", "cards", "shots", "tasks"):
            cases.append(({"section": sec}, "section " + sec))
        cases += [({"section": "treatment"}, "treatment"), ({"field": "key_message"}, "field")]
        cases += [({"section": "scenes", "item": "sc_s0002"}, "item scene"), ({"section": "cards", "item": "sb_c0001"}, "item card"),
                  ({"section": "shots", "item": "sh_h0002"}, "item shot"), ({"section": "tasks", "item": "tk_t0002"}, "item task")]
        for scope, name in cases:
            d = self.start()
            before = d["content"]
            ct = copy.deepcopy(before)
            if "field" in scope:
                ct["treatment"]["fields"]["key_message"] = {"text": "New key", "source": None}
            elif scope["section"] == "treatment":
                ct["treatment"]["fields"]["key_message"] = {"text": "New key", "source": None}
                ct["treatment"]["fields"]["audience"] = {"text": "Walkers", "source": None}
            elif "item" in scope:
                top, key = planning.SECTIONS[scope["section"]]
                it = next(x for x in ct[top][key] if x["id"] == scope["item"])
                if scope["section"] == "tasks":
                    it["depends_on"], it["footage"], it["title"] = [], ["sh_h0002"], "Changed task"  # its own dependencies change with it
                else:
                    it[{"scenes": "title", "cards": "caption", "shots": "subject"}[scope["section"]]] = "Changed"
                it["locked"] = True
            else:
                top, key = planning.SECTIONS[scope["section"]]
                L = ct[top][key]
                L.reverse()  # reorder
                extra = {"scenes": scene(9), "cards": card(9), "shots": shot(9), "tasks": task(9)}[scope["section"]]
                L.append(extra)  # insert
                if scope["section"] == "scenes":
                    L[:] = [x for x in L if x["id"] != "sc_s0003"]  # delete an unreferenced one
            got = self.save(d, ct, scope=scope)
            self.assertEqual(got["content"], planning.content(copy.deepcopy(ct)), name)
            self.assertEqual(got["revision"], d["revision"] + 1)
            out[name] = "saved"
            self.a.plans.discard(self.a.A, self.a.pA, got["id"], got["revision"])
        note("s2_scopes.json", out)

    def test_s3_s4_outside_scope_refused(self):
        d = self.start()
        b = d["content"]

        def mod(fn):
            ct = copy.deepcopy(b)
            fn(ct)
            return ct
        sc = lambda ct: ct["script"]["scenes"]  # noqa: E731
        cases = [
            ("item changes another item", {"section": "scenes", "item": "sc_s0001"}, mod(lambda ct: sc(ct)[1].update(title="x")), None),
            ("item reordered", {"section": "scenes", "item": "sc_s0001"}, mod(lambda ct: sc(ct).reverse()), None),
            ("item scope inserts", {"section": "scenes", "item": "sc_s0001"}, mod(lambda ct: sc(ct).append(scene(9))), None),
            ("item deletes itself", {"section": "scenes", "item": "sc_s0003"}, mod(lambda ct: sc(ct).pop(2)), None),  # sc_s0003: no card or shot names it
            ("item scope unlocks another", {"section": "scenes", "item": "sc_s0001"}, mod(lambda ct: sc(ct)[1].pop("locked")), None),
            ("field changes another field", {"field": "key_message"}, mod(lambda ct: ct["treatment"]["fields"].update(audience={"text": "x", "source": None})), None),
            ("field changes a scene", {"field": "key_message"}, mod(lambda ct: sc(ct)[0].update(title="x")), None),
            ("section changes another section", {"section": "scenes"}, mod(lambda ct: ct["shot_list"]["shots"][1].update(subject="x")), None),
            ("treatment changes a card", {"section": "treatment"}, mod(lambda ct: ct["storyboard"]["cards"][1].update(caption="x")), None),
            ("section changes deliverables", {"section": "scenes"}, b, ("storyboard", "shot_list")),
            ("task item changes another task's dependency", {"section": "tasks", "item": "tk_t0001"}, mod(lambda ct: ct["schedule"]["tasks"][1].update(depends_on=[])), None),
        ]
        out = {}
        for name, scope, ct, deliv in cases:
            before = self.total()
            with self.assertRaisesRegex(Conflict, "outside the editing scope", msg=name) as cm:
                self.save(d, ct, scope=scope, deliv=deliv or ("storyboard",))
            out[name] = str(cm.exception)
            self.assertEqual(self.total(), before, name)
        # the same bodies as whole saves are fine (the page)
        self.assertEqual(self.save(d, cases[0][2])["revision"], d["revision"] + 1)
        note("s3_outside.json", out)

    def test_s4_dependencies_and_existence(self):
        d = self.start()
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"] = [x for x in ct["script"]["scenes"] if x["id"] != "sc_s0001"]  # card 1 names it
        with self.assertRaises((v.ValidationError, Conflict)):
            self.save(d, ct, scope={"section": "scenes"})
        ct = copy.deepcopy(d["content"])
        ct["schedule"]["tasks"][0]["depends_on"] = ["tk_t0002"]  # cycle through the item's own dependency
        with self.assertRaisesRegex(v.ValidationError, "cycle|circular"):
            self.save(d, ct, scope={"section": "tasks", "item": "tk_t0001"})
        with self.assertRaisesRegex(Conflict, "not in this revision"):
            self.save(d, d["content"], scope={"section": "scenes", "item": "sc_s0099"})
        for bad in ({"section": "nope"}, {"field": "nope"}, {"section": "scenes", "item": "sh_h0001"}, {"section": "treatment", "item": "sc_s0001"}, [], {"field": "objective", "section": "scenes"}):
            with self.assertRaises(v.ValidationError, msg=bad):
                self.save(d, d["content"], scope=bad)
        self.assertEqual(self.a.plans.get(self.a.A, self.a.pA, d["id"])["revision"], d["revision"])

    def test_s5_e1_stale_scoped_save(self):
        d = self.start()
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "Founder on the page"
        d2 = self.save(d, ct, made_in="page")
        mine = copy.deepcopy(d["content"])
        mine["shot_list"]["shots"][0]["subject"] = "Mine"
        before = self.total()
        with self.assertRaisesRegex(Conflict, f"changed since revision {d['revision']} \\(now {d2['revision']}\\)"):
            self.save(d, mine, scope={"section": "shots", "item": "sh_h0001"})
        self.assertEqual(self.total(), before)
        self.assertEqual(self.a.plans.get(self.a.A, self.a.pA, d["id"])["content"]["script"]["scenes"][0]["title"], "Founder on the page")

    def test_s1_whole_scope_equals_page(self):
        d = self.start()
        ct = copy.deepcopy(d["content"])
        ct["storyboard"]["cards"].reverse()
        cv = self.conversation()
        a = self.save(d, ct, made_in=cv)  # whole scope from a conversation
        self.assertEqual(a["content"], planning.content(copy.deepcopy(ct)))
        self.assertEqual(self.made("plan_revisions", "plan_id", d["id"])[-1], cv)
        # the same body saved as a page save (a fresh draft from the same start) stores the same content
        self.a.plans.discard(self.a.A, self.a.pA, a["id"], a["revision"])
        e = self.save(self.save(self.draft(), rich()), ct, made_in="page")
        self.assertEqual(e["content"], a["content"])

    def test_sc5_locks_and_provenance_kept(self):
        d = self.start()
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "Changed"
        got = self.save(d, ct, scope={"section": "scenes", "item": "sc_s0001"})
        self.assertTrue(got["content"]["script"]["scenes"][1]["locked"])
        self.assertTrue(got["content"]["treatment"]["fields"]["objective"]["locked"])
        ct = copy.deepcopy(got["content"])
        ct["script"]["scenes"][0]["origin"] = "ai_proposal"  # forged provenance is still refused inside the scope
        with self.assertRaises(v.ValidationError):
            self.save(got, ct, scope={"section": "scenes", "item": "sc_s0001"})


# ---------------------------------------------------------------- S6 direction groups
class DirectionScope(Base):
    EDITS = {"typography": lambda ch: ch["typography"].update(headline_text="New headline"),
             "colour": lambda ch: ch["colour"]["alternatives"].append({"name": "Alt", "colours": ["#112233"]}),
             "composition": lambda ch: ch["composition"].update(focus_x=33),
             "rhythm": lambda ch: ch["rhythm"].update(pattern="varied"),
             "transitions": lambda ch: ch["transitions"].update(duration_s=1.5),
             "atmosphere": lambda ch: ch["atmosphere"].update(note="calm")}

    def test_s6_every_group(self):
        a = self.a
        d = self.direction()
        out = {}
        for g in rr.GROUPS:
            ch = copy.deepcopy(d["choices"])
            n, links = d["note"], d["evidence_links"]
            if g in self.EDITS:
                self.EDITS[g](ch)
            elif g == "note":
                n = "A note"
            else:
                links = [{**self.link_, "ref": "sh_1"}] if hasattr(self, "link_") else [{**a.reference(a.A, a.pA), "ref": "sh_1"}]
                self.link_ = {k: links[0][k] for k in ("asset_id", "job_id")}
            d = self.dsave(d, ch, n, links, scope={"group": g}, made_in="page")
            out[g] = d["revision"]
            # something outside the group in the same body: refused, nothing written
            other = "note" if g != "note" else "typography"
            ch2, n2 = copy.deepcopy(d["choices"]), d["note"]
            if other == "note":
                n2 = d["note"] + " outside"
            else:
                self.EDITS["typography"](ch2)
                ch2["typography"]["headline_text"] = "Outside"
            before = self.total()
            with self.assertRaisesRegex(Conflict, "outside the editing scope"):
                self.dsave(d, ch2, n2, d["evidence_links"], scope={"group": g})
            self.assertEqual(self.total(), before, g)
        self.assertEqual(self.made("direction_revisions", "direction_id", d["id"])[-8:], ["page"] * 8)
        note("s6_groups.json", out)

    def test_s6_links_follow_their_group(self):
        a = self.a
        d = self.direction()
        link = {**a.reference(a.A, a.pA), "ref": "fr_1"}
        ch = copy.deepcopy(d["choices"])
        ch["composition"]["frame"] = link
        d = self.dsave(d, ch, scope={"group": "composition"})
        self.assertIn(link, d["evidence_links"])
        ch = copy.deepcopy(d["choices"])
        ch["composition"]["frame"] = None
        with self.assertRaisesRegex(Conflict, "outside the editing scope"):  # its link went with it, but a founder-listed one may not be removed here
            self.dsave(d, ch, links=[], scope={"group": "typography"})


# ---------------------------------------------------------------- S7, S8, V14 made_in
class MadeIn(Base):
    def test_v14_consecutive_revisions_and_made_in(self):
        a = self.a
        cv = self.conversation()
        d = self.draft()
        dv = [x["key"] for x in d["deliverables"]]  # a scoped save keeps the deliverables of its revision
        d = self.save(d, content(scenes=[scene(1)]), made_in=cv, scope={"section": "scenes"}, deliv=dv)
        d = self.save(d, content(scenes=[scene(1, title="Page")]), made_in="page", deliv=dv)
        d = self.save(d, content(scenes=[scene(1, title="Again")]), made_in=cv, scope={"section": "scenes", "item": "sc_s0001"}, deliv=dv)
        revs = a.q("SELECT revision, action, made_in FROM plan_revisions WHERE plan_id=? ORDER BY id", d["id"])
        self.assertEqual(revs, [(1, "created", None), (2, "saved", cv), (3, "saved", "page"), (4, "saved", cv)])
        x = self.direction()
        x = self.dsave(x, x["choices"], "one", made_in=cv)
        x = self.dsave(x, x["choices"], "two", made_in="page")
        x = self.dsave(x, x["choices"], "three", made_in=cv, scope={"group": "note"})
        self.assertEqual(a.q("SELECT revision, made_in FROM direction_revisions WHERE direction_id=? ORDER BY id", x["id"]),
                         [(1, None), (2, cv), (3, "page"), (4, cv)])
        here = self.R.list(a.A, cv)["saved_here"]
        self.assertEqual([(h["kind"], h["revision"]) for h in reversed(here)], [("plan", 2), ("plan", 4), ("direction", 2), ("direction", 4)])  # F4-D.3R: newest first
        note("v14_made_in.json", {"plan": revs, "saved_here": here})

    def test_s7_s8_conversation_identity_checked(self):
        a = self.a
        d = self.save(self.draft(), content(scenes=[scene(1)]))
        cv_ws, cv_other_project = self.conversation(None), self.conversation("pA2")
        cv_b = T3.conversations.Conversations(a.store, T3.NoRuntime()).create(a.B, T3.conversations.create_body({"project_id": a.pB}))["id"]
        msgs = a.q("SELECT COUNT(*) FROM messages")
        for bad in (cv_ws, cv_other_project, cv_b, "cv_0000000000000000"):
            before = self.total()
            with self.assertRaises(NotFound, msg=bad):
                self.save(d, content(scenes=[scene(1, title="x")]), made_in=bad)
            self.assertEqual(self.total(), before)
        for bad in ("conversation", "cv_xyz", 5, {"id": "cv_0000000000000000"}):
            with self.assertRaises(v.ValidationError):
                self.save(d, content(scenes=[scene(1, title="x")]), made_in=bad)
        # boards: a project board needs a conversation of its project, a workspace board any conversation of the workspace
        m = a.boards.create(a.A, a.pA, {"content": {"title": "Board"}})
        w = a.boards.create(a.A, None, {"content": {"title": "Workspace board"}})
        with self.assertRaises(NotFound):
            a.boards.save(a.A, a.pA, m["id"], {"revision": 1, "content": {**m["content"], "intent": "x"}, "made_in": cv_other_project})
        a.boards.save(a.A, a.pA, m["id"], {"revision": 1, "content": {**m["content"], "intent": "x"}, "made_in": self.conversation()})
        a.boards.save(a.A, None, w["id"], {"revision": 1, "content": {**w["content"], "intent": "x"}, "made_in": cv_other_project})
        with self.assertRaises(NotFound):
            a.boards.save(a.A, None, w["id"], {"revision": 2, "content": {**w["content"], "intent": "y"}, "made_in": cv_b})
        self.assertEqual(a.q("SELECT made_in FROM moodboard_revisions WHERE board_id=? ORDER BY revision", w["id"]), [(None,), (cv_other_project,)])
        self.assertEqual(a.q("SELECT COUNT(*) FROM messages"), msgs)  # S8: saves write no message

    def test_mi_b_other_actions_write_null(self):
        a = self.a
        d = self.save(self.draft(), content(scenes=[scene(1)]), made_in="page")
        a.plans.approve(a.A, a.pA, d["id"], d["revision"])
        d2 = self.draft(d["id"])
        self.assertEqual(self.made("plan_revisions", "plan_id", d["id"]), [None, "page", None])
        self.assertEqual(self.made("plan_revisions", "plan_id", d2["id"]), [None])


# ---------------------------------------------------------------- S9-S11, V15, E9 references
class References(Base):
    def setup_plan(self):
        d = self.save(self.draft(), rich())
        return d, self.conversation()

    def test_v15_e9_pinned_reference_keeps_its_revision(self):
        a = self.a
        d, cv = self.setup_plan()
        whole = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"]})
        item = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "item:sh_h0001"})
        field = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "field:key_message"})
        self.assertEqual((whole["address"], whole["states"], whole["digest_verified"]), (f"plan:{d['id']}@2", ["current"], True))
        rows = a.q("SELECT * FROM record_refs ORDER BY rowid")
        ct = copy.deepcopy(d["content"])
        ct["shot_list"]["shots"][0]["subject"] = "Changed later"
        d2 = self.save(d, ct)
        lst = {x["id"]: x for x in self.R.list(a.A, cv)["refs"]}
        self.assertEqual(lst[whole["id"]]["states"], ["changed_since"])
        self.assertEqual(lst[item["id"]]["states"], ["changed_since"])
        self.assertEqual(lst[field["id"]]["states"], ["current"])
        self.assertTrue(lst[field["id"]]["newer_exists"])
        got = self.R.pinned_part(a.A, cv, item["id"])  # F4-D.3R: content is read per reference (K-b)
        self.assertEqual(got["content"]["subject"], "Hands 1")  # the pinned revision, not the newer one
        ctx = self.R.pinned_context(a.A, cv)
        x = next(r for r in ctx["references"] if r["id"] == item["id"])
        self.assertEqual((got["content"]["subject"], x["digest_verified"], x["newer_exists"], x["current_work"]), ("Hands 1", True, True, f"plan:{d['id']}@3"))
        self.assertIn("not substituted", x["reading"])
        # approval, supersession, discard: rows never change; states follow
        d2 = a.plans.approve(a.A, a.pA, d2["id"], d2["revision"])
        d3 = self.draft(d2["id"])
        a.plans.approve(a.A, a.pA, d3["id"], d3["revision"])
        lst = {x["id"]: x for x in self.R.list(a.A, cv)["refs"]}
        self.assertIn("superseded", lst[whole["id"]]["states"])
        self.assertEqual(self.R.pinned_part(a.A, cv, whole["id"])["content"]["content"], d["content"])
        d4 = self.draft(d3["id"])
        a.plans.discard(a.A, a.pA, d4["id"], d4["revision"])
        r4 = self.R.create(a.A, cv, {"kind": "plan", "record": d4["id"]})
        self.assertIn("gone", r4["states"])
        self.assertEqual(a.q("SELECT * FROM record_refs ORDER BY rowid")[:3], rows)
        note("v15_states.json", {"list": self.R.list(a.A, cv)["refs"], "context": ctx})

    def test_s9_create_renew_withdraw(self):
        a = self.a
        d, cv = self.setup_plan()
        msgs, revs = a.q("SELECT COUNT(*) FROM messages"), a.q("SELECT COUNT(*) FROM plan_revisions")
        r1 = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "section:scenes"})
        with self.assertRaisesRegex(Conflict, "already refers"):
            self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "section:scenes"})
        hist = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "revision": 1})  # a historical revision
        self.assertEqual(hist["address"], f"plan:{d['id']}@1")
        with self.assertRaisesRegex(Conflict, "not in"):
            self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "revision": 1, "scope": "item:sc_s0001"})
        with self.assertRaises(NotFound):
            self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "revision": 9, "scope": "section:cards"})
        d2 = self.save(d, content(scenes=[scene(1, title="Later")]))
        new = self.R.renew(a.A, cv, r1["id"], {})
        self.assertEqual((new["address"], new["renews"], new["states"]), (f"plan:{d['id']}@{d2['revision']}", r1["id"], ["current"]))
        old = self.R.get(a.A, cv, r1["id"])
        self.assertEqual((old["states"][0], old["withdraw_reason"]), ("withdrawn", f"renewed at plan:{d['id']}@{d2['revision']}"))
        with self.assertRaisesRegex(Conflict, "withdrawn"):
            self.R.renew(a.A, cv, r1["id"], {})
        with self.assertRaisesRegex(Conflict, "already names"):
            self.R.renew(a.A, cv, new["id"], {})
        self.R.withdraw(a.A, cv, new["id"], {})
        with self.assertRaisesRegex(Conflict, "already withdrawn"):
            self.R.withdraw(a.A, cv, new["id"], {})
        self.assertEqual((a.q("SELECT COUNT(*) FROM messages"), a.q("SELECT COUNT(*) FROM plan_revisions")[0][0]), (msgs, revs[0][0] + 1))
        c = sqlite3.connect(a.root / "cw.sqlite3")
        for sql in ("UPDATE record_refs SET revision=1", "DELETE FROM record_refs", "UPDATE record_refs SET withdrawn_at='x', withdraw_reason='y' WHERE withdrawn_at IS NOT NULL"):
            with self.assertRaises(sqlite3.IntegrityError, msg=sql):
                c.execute(sql)
        c.close()
        # RR-f: at most 20 active
        self.save(d2, rich())  # the latest revision holds every item named below
        x = self.direction()
        for i in range(20 - 1):  # 'hist' is active
            self.R.create(a.A, cv, {"kind": "direction" if i == 0 else "plan", "record": x["id"] if i == 0 else d["id"],
                                    "scope": "" if i == 0 else f"section:{['scenes', 'cards', 'shots', 'tasks', 'treatment'][i % 5]}" if i < 5 else f"field:{planning.TREATMENT_FIELDS[i % 8]}" if i < 13 else ["item:sc_s0001", "item:sb_c0001", "item:sh_h0001", "item:tk_t0001", "item:tk_t0002", "item:sb_c0002"][i - 13]})
        self.assertEqual(a.q("SELECT COUNT(*) FROM record_refs WHERE withdrawn_at IS NULL")[0][0], 20)
        with self.assertRaisesRegex(Conflict, "already refers to 20"):
            self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "item:sc_s0002"})

    def test_s10_permissions_now(self):
        a = self.a
        im = self.add()
        d = self.save(self.draft(), content(cards=[card(1, image={"kind": "upload", "image_id": im["id"]})]))
        cv = self.conversation()
        ref = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "item:sb_c0001"})
        self.withdraw(im["id"])
        got = self.R.get(a.A, cv, ref["id"])
        self.assertEqual(got["permissions_now"]["pictures"][im["id"]]["available"], False)
        ctx = self.R.pinned_context(a.A, cv)["references"][0]
        self.assertEqual(ctx["permissions_now"]["pictures"][im["id"]]["unavailable_reason"], got["permissions_now"]["pictures"][im["id"]]["unavailable_reason"])
        self.assertNotIn("bytes", json.dumps(ctx))
        note("s10_permissions.json", got["permissions_now"])

    def test_s11_context_frozen(self):
        a = self.a
        d, cv = self.setup_plan()
        C = T3.conversations.Conversations(a.store, T3.NoRuntime())
        with a.store._conn() as c:
            conv = C._conv(c, a.A, cv)
            before = json.dumps(C.context(c, a.A, conv), sort_keys=True, default=str)
        self.R.create(a.A, cv, {"kind": "plan", "record": d["id"]})
        with a.store._conn() as c:
            after = json.dumps(C.context(c, a.A, conv), sort_keys=True, default=str)
        self.assertEqual(before.replace(after, ""), "")  # byte-identical
        out = C.pinned_records(a.A, cv)
        self.assertEqual((out["sent_to_ai"], len(out["references"])), (False, 1))
        self.assertEqual(self.R.pinned_part(a.A, cv, out["references"][0]["id"])["content"]["content"], d["content"])  # F4-D.3R: manifest, then content
        from cw import capabilities
        self.assertEqual((len(capabilities.REGISTRY), capabilities.VERSION), (31, "f3a1-31"))

    def test_rr_e_isolation(self):
        a = self.a
        d, cv = self.setup_plan()
        cv_ws, cv_p2 = self.conversation(None), self.conversation("pA2")
        with self.assertRaisesRegex(Conflict, "no project"):
            self.R.create(a.A, cv_ws, {"kind": "plan", "record": d["id"]})
        with self.assertRaises(NotFound):
            self.R.create(a.A, cv_p2, {"kind": "plan", "record": d["id"]})
        with self.assertRaises(NotFound):
            self.R.create(a.B, cv, {"kind": "plan", "record": d["id"]})
        ref = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"]})
        for fn in (lambda: self.R.get(a.A, cv_p2, ref["id"]), lambda: self.R.get(a.B, cv, ref["id"]), lambda: self.R.withdraw(a.A, cv_p2, ref["id"], {}),
                   lambda: self.R.renew(a.A, cv_p2, ref["id"], {})):
            with self.assertRaises(NotFound):
                fn()
        other = self.a.plans.create_draft(a.A, a.pA2, "new")
        with self.assertRaises(NotFound):
            self.R.renew(a.A, cv, ref["id"], {"record": other["id"]})
        # the trigger refuses a crossing insert even outside the application
        c = sqlite3.connect(a.root / "cw.sqlite3")
        for vals in ((a.A, a.pA2, cv, d["id"]), (a.A, a.pA, cv_p2, d["id"]), (a.B, a.pA, cv, d["id"]), (a.A, a.pA, cv, other["id"])):
            with self.assertRaisesRegex(sqlite3.IntegrityError, "stays inside", msg=vals):
                c.execute("INSERT INTO record_refs (id, brand_id, project_id, conversation_id, kind, record_id, revision, scope, digest, label, created_at)"
                          " VALUES ('rr_00000000000000aa',?,?,?,'plan',?,1,'',?, 'x', 'now')", (*vals, "0" * 64))
        c.close()


# ---------------------------------------------------------------- S12, E15 restore impact; S13-S16 receipts
class RestoreLinks(Base):
    def setUp(self):
        super().setUp()
        self.RS = restore.Restore(self.a.store)

    def body(self, d, src_rev, **k):
        return {"source": f"plan:{d['id']}@{src_rev}", "destination": {"draft": d["id"], "revision": d["revision"]}, "selection": {"sections": ["scenes"]}, **k}

    def two(self):
        d = self.save(self.draft(), content(scenes=[scene(1), scene(2)]))
        d = self.save(d, content(scenes=[scene(1, title="Later"), scene(2)]))
        return d

    def test_s12_e15_impact_lists_references(self):
        a = self.a
        d = self.two()
        cv = self.conversation()
        r = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "item:sc_s0001"})
        r2 = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "item:sc_s0002"})
        pv = self.RS.preview("plan", a.A, a.pA, self.body(d, 2))
        cr = pv["impact"]["conversation_references"]
        by = {x["reference"]: x for x in cr["shown"]}
        self.assertEqual((cr["total"], by[r["id"]]["state_before"], by[r["id"]]["state_after"], by[r2["id"]]["state_changes"]), (2, "current", "changed_since", False))
        # a reference made between preview and commit changes the fingerprint (E15)
        self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "section:cards"})
        with self.assertRaisesRegex(Conflict, "stale"):
            self.RS.commit("plan", a.A, a.pA, {**self.body(d, 2), "fingerprint": pv["fingerprint"]})
        rows = a.q("SELECT * FROM record_refs ORDER BY rowid")
        pv = self.RS.preview("plan", a.A, a.pA, self.body(d, 2))
        self.RS.commit("plan", a.A, a.pA, {**self.body(d, 2), "fingerprint": pv["fingerprint"]})
        self.assertEqual(a.q("SELECT * FROM record_refs ORDER BY rowid"), rows)  # a restore changes no reference
        self.assertEqual(self.R.get(a.A, cv, r["id"])["states"], ["changed_since"])
        note("s12_impact.json", cr)

    def test_s13_receipt_once(self):
        a = self.a
        d = self.two()
        b = self.body(d, 2)
        fp = self.RS.preview("plan", a.A, a.pA, b)["fingerprint"]
        out = self.RS.commit("plan", a.A, a.pA, {**b, "fingerprint": fp, "operation": "ro_00000000000000a1"})
        self.assertEqual(out["operation"], "ro_00000000000000a1")
        self.assertEqual(a.q("SELECT outcome, address FROM restore_receipts"), [("applied", out["address"])])
        before = self.total()
        with self.assertRaisesRegex(Conflict, "already applied as " + out["address"]):
            self.RS.commit("plan", a.A, a.pA, {**b, "fingerprint": fp, "operation": "ro_00000000000000a1"})
        self.assertEqual(self.total(), before)
        self.assertEqual(self.RS.check("plan", a.A, a.pA, "ro_00000000000000a1"), {"operation": "ro_00000000000000a1", "outcome": "applied", "address": out["address"],
                                                                                    "at": a.q("SELECT created_at FROM restore_receipts")[0][0]})
        with self.assertRaises(NotFound):
            self.RS.check("plan", a.A, a.pA2, "ro_00000000000000a1")
        with self.assertRaises(v.ValidationError):
            self.RS.commit("plan", a.A, a.pA, {**b, "fingerprint": fp, "operation": "x"})

    def test_s14_lost_response_then_second_restore_of_same_source(self):
        a = self.a
        d = self.two()
        b1 = self.body(d, 2)
        out1 = self.RS.commit("plan", a.A, a.pA, {**b1, "fingerprint": self.RS.preview("plan", a.A, a.pA, b1)["fingerprint"], "operation": "ro_00000000000000b1"})
        # the answer of the first one is lost; the founder later restores the same source again with another operation
        d2 = self.save(self.a.plans.get(a.A, a.pA, d["id"]), content(scenes=[scene(1, title="Again later"), scene(2)]))
        b2 = self.body(d2, 2)
        out2 = self.RS.commit("plan", a.A, a.pA, {**b2, "fingerprint": self.RS.preview("plan", a.A, a.pA, b2)["fingerprint"], "operation": "ro_00000000000000b2"})
        self.assertNotEqual(out1["address"], out2["address"])
        c1 = self.RS.check("plan", a.A, a.pA, "ro_00000000000000b1")
        self.assertEqual((c1["outcome"], c1["address"]), ("applied", out1["address"]))  # the first one, not the latest restore of that source
        note("s14_lost.json", {"first": out1, "second": out2, "check_first": c1})

    def test_s15_never_arrived_is_fenced(self):
        a = self.a
        d = self.two()
        b = self.body(d, 2)
        fp = self.RS.preview("plan", a.A, a.pA, b)["fingerprint"]
        c = self.RS.check("plan", a.A, a.pA, "ro_00000000000000c1")
        self.assertEqual((c["outcome"], c["fenced_now"]), ("not_applied", True))
        before = self.total()
        with self.assertRaisesRegex(Conflict, "fenced"):
            self.RS.commit("plan", a.A, a.pA, {**b, "fingerprint": fp, "operation": "ro_00000000000000c1"})
        self.assertEqual(self.total(), before)
        self.assertEqual(self.RS.check("plan", a.A, a.pA, "ro_00000000000000c1")["fenced_now"], False)

    def test_s16_delayed_commit(self):
        a = self.a
        d = self.two()
        b = self.body(d, 2)
        fp = self.RS.preview("plan", a.A, a.pA, b)["fingerprint"]
        res, started = {}, threading.Event()
        real = self.RS._write

        def slow(*k):
            started.set()
            time.sleep(1.5)  # the commit holds the write lock
            return real(*k)
        self.RS._write = slow
        th = threading.Thread(target=lambda: res.setdefault("commit", self.RS.commit("plan", a.A, a.pA, {**b, "fingerprint": fp, "operation": "ro_00000000000000d1"})))
        th.start()
        started.wait(5)
        t0 = time.monotonic()
        during = restore.Restore(a.store).check("plan", a.A, a.pA, "ro_00000000000000d1")
        waited = time.monotonic() - t0
        th.join(10)
        self.assertNotEqual(during["outcome"], "not_applied")  # never "not applied" while that commit is in flight
        self.assertEqual(restore.Restore(a.store).check("plan", a.A, a.pA, "ro_00000000000000d1")["outcome"], "applied")
        self.assertEqual(res["commit"]["address"], a.q("SELECT address FROM restore_receipts WHERE operation='ro_00000000000000d1'")[0][0])
        note("s16_delayed.json", {"check_during": during, "waited_s": round(waited, 2)})


# ---------------------------------------------------------------- S17 opening writes nothing; V13 routes
class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = T.App().seed()
        cls.server = Server(cls.a.root)
        cls.c = Client(cls.server)
        cls.c.login()

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls.a.close()

    def call(self, m, path, body=None):
        return self.c.call(m, path, body)

    def test_v13_s17_isolation_and_reads(self):
        a, c = self.a, self.c
        P = f"/api/brands/{a.A}/projects/{a.pA}"
        st, d = c.call("POST", f"{P}/planning/plans", {"from": "new"})
        st, d = c.call("PUT", f"{P}/planning/plans/{d['id']}", {"revision": 1, "deliverables": [{"key": "storyboard"}], "content": content(scenes=[scene(1)]), "made_in": "page"})
        self.assertEqual(st, 200, d)
        st, cv = c.call("POST", f"/api/brands/{a.A}/conversations", {"project_id": a.pA})
        st, cvB = c.call("POST", f"/api/brands/{a.B}/conversations", {"project_id": a.pB})
        st, ref = c.call("POST", f"/api/brands/{a.A}/conversations/{cv['id']}/record-refs", {"kind": "plan", "record": d["id"]})
        self.assertEqual(st, 201, ref)
        # S17: the reads an editor or chooser makes change nothing
        dump = a.state()[0]
        for path in (f"{P}/planning", "/api/planning/options", f"{P}/consultation", f"/api/brands/{a.A}/conversations/{cv['id']}/record-refs",
                     f"/api/brands/{a.A}/conversations/{cv['id']}/record-refs/{ref['id']}", f"/api/brands/{a.A}/conversations/{cv['id']}/pinned-context",
                     f"{P}/versions/plan?limit=50", f"{P}/planning/plans/{d['id']}"):
            st, _ = c.call("GET", path)
            self.assertEqual(st, 200, path)
        self.assertEqual("\n".join(x for x in a.state()[0].splitlines() if not x.startswith(('INSERT INTO "ui_state"', 'INSERT INTO "workspace_ui"', 'INSERT INTO "sessions"'))),
                         "\n".join(x for x in dump.splitlines() if not x.startswith(('INSERT INTO "ui_state"', 'INSERT INTO "workspace_ui"', 'INSERT INTO "sessions"'))))
        # V13: another workspace's or project's address is 404 everywhere, and nothing is written
        dump = a.state()[0]
        bad = [("GET", f"/api/brands/{a.B}/conversations/{cv['id']}/record-refs", None),
               ("GET", f"/api/brands/{a.B}/conversations/{cv['id']}/record-refs/{ref['id']}", None),
               ("GET", f"/api/brands/{a.A}/conversations/{cvB['id']}/record-refs/{ref['id']}", None),
               ("POST", f"/api/brands/{a.B}/conversations/{cv['id']}/record-refs", {"kind": "plan", "record": d["id"]}),
               ("POST", f"/api/brands/{a.B}/conversations/{cvB['id']}/record-refs", {"kind": "plan", "record": d["id"]}),
               ("POST", f"/api/brands/{a.B}/conversations/{cv['id']}/record-refs/{ref['id']}/withdraw", {}),
               ("POST", f"/api/brands/{a.A}/conversations/{cvB['id']}/record-refs/{ref['id']}/renew", {}),
               ("GET", f"/api/brands/{a.B}/conversations/{cv['id']}/pinned-context", None),
               ("PUT", f"/api/brands/{a.A}/projects/{a.pA2}/planning/plans/{d['id']}", {"revision": 2, "deliverables": [], "content": content(), "scope": {"section": "scenes"}}),
               ("PUT", f"{P}/planning/plans/{d['id']}", {"revision": 2, "deliverables": [{"key": "storyboard"}], "content": content(scenes=[scene(1, title="x")]), "made_in": cvB["id"]}),
               ("POST", f"/api/brands/{a.B}/projects/{a.pA}/restore/plan/operations/ro_0000000000000001/check", {}),
               ("POST", f"/api/brands/{a.A}/projects/{a.pB}/restore/plan/operations/ro_0000000000000001/check", {})]
        out = {}
        for m, path, body in bad:
            st, r = c.call(m, path, body)
            out[f"{m} {path}"] = st
            self.assertEqual(st, 404, (m, path, r))
        self.assertEqual(a.state()[0], dump)
        st, r = c.call("PUT", f"{P}/planning/plans/{d['id']}", {"revision": 2, "deliverables": [{"key": "storyboard"}], "content": content(scenes=[scene(1, title="x")]), "scope": {"section": "cards"}})
        self.assertEqual(st, 409, r)
        st, r = c.call("POST", f"{P}/restore/plan/operations/ro_0000000000000002/check", {})
        self.assertEqual((st, r["outcome"]), (200, "not_applied"))
        note("v13_routes.json", out)


# ---------------------------------------------------------------- V17, S24, E18 migration from a genuine synthetic v25 database
class Migration(unittest.TestCase):
    BASE = "751329f"  # the v25 baseline commit (F4-D.2R)
    BUILD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from cw import consultation, planning
from cw.moodlinks import Links
from tests import test_f4c1 as T, test_f4c3 as T3, test_f4d1 as D
s, c, sh, t, ct = D.scene, D.card, D.shot, D.task, D.content
rich = ct(scenes=[s(1), s(2, locked=True), s(3)], cards=[c(1, scene_id="sc_s0001"), c(2)], shots=[sh(1, scene_id="sc_s0002"), sh(2)],
          tasks=[t(1), t(2, deps=[1], footage=["sh_h0001"])], fields={"key_message": "Key", "objective": {"text": "Aim", "source": None, "locked": True}})
a = T.App(Path(sys.argv[2])).seed()
d = a.plans.create_draft(a.A, a.pA, "new")
rev, dv, cc = planning.save_request({"revision": 1, "deliverables": [{"key": "storyboard"}], "content": rich})
d = a.plans.save_draft(a.A, a.pA, d["id"], rev, dv, cc)
a.plans.approve(a.A, a.pA, d["id"], d["revision"])
dirs = consultation.Consultation(a.store)
x = dirs.create_draft(a.A, a.pA, "brand_records")
dirs.approve(a.A, a.pA, x["id"], x["revision"])
m = a.boards.create(a.A, a.pA, {"content": {"title": "Board"}})
a.boards.save(a.A, a.pA, m["id"], {"revision": 1, "content": {**m["content"], "intent": "x"}})
cv = T3.conversations.Conversations(a.store, T3.NoRuntime()).create(a.A, T3.conversations.create_body({"project_id": a.pA}))["id"]
Links(a.store).create(a.A, a.pA, {"board": m["id"], "revision": 2, "target": {"kind": "conversation", "id": cv}})
print(json.dumps({"A": a.A, "pA": a.pA, "pA2": a.pA2, "cv": cv}))
"""

    def v25(self):
        """A genuine v25 database written by the v25 code itself: the baseline commit's cw/ and tests/ are extracted from git
        into a temporary folder and run in a separate interpreter. Plans, directions, boards, a conversation and a link."""
        import subprocess
        import tarfile
        from types import SimpleNamespace
        root = Path(tempfile.mkdtemp(prefix="cw-f4d3-mig-"))
        src, data = root / "v25src", root / "data"
        src.mkdir()
        data.mkdir()
        tar = root / "v25.tar"
        subprocess.run(["git", "-C", str(REPO), "archive", "-o", str(tar), self.BASE, "cw", "tests"], check=True, timeout=60)
        with tarfile.open(tar) as tf:
            tf.extractall(src, filter="data")
        r = subprocess.run([sys.executable, "-I", "-c", self.BUILD, str(src), str(data)], cwd=str(src), capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        ids = json.loads(r.stdout.strip().splitlines()[-1])
        db = data / "cw.sqlite3"

        def q(sql, *args):
            c = sqlite3.connect(db)
            try:
                return c.execute(sql, args).fetchall()
            finally:
                c.close()
        a = SimpleNamespace(A=ids["A"], pA=ids["pA"], pA2=ids["pA2"], q=q)
        return a, db, ids["cv"]

    @staticmethod
    def dump(c):
        return {t: c.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall() for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}

    @staticmethod
    def schema(c):
        return {r for r in c.execute("SELECT type, name, tbl_name, sql FROM sqlite_master")}

    def test_v17_s24_e18(self):
        real27, real28, realv = SM.MIGRATION_V27, SM.MIGRATION_V28, SM.SCHEMA_VERSION  # F4-D.3R: this test checks v25 -> v26 only (v27: test_f4d3r; v28: test_f4d4)
        self.addCleanup(lambda: (setattr(SM, "MIGRATION_V27", real27), setattr(SM, "MIGRATION_V28", real28), setattr(SM, "SCHEMA_VERSION", realv)))
        SM.MIGRATION_V27, SM.MIGRATION_V28, SM.SCHEMA_VERSION = "", "", 26
        a, db, cv = self.v25()
        c = sqlite3.connect(db)
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 25)
        before, old = self.dump(c), self.schema(c)
        self.assertGreater(len(before["plan_revisions"]), 2)
        self.assertNotIn("record_refs", before)
        hashes = {t: [hash(r) for r in rows] for t, rows in before.items()}
        # E18: a migration that fails leaves v25 exactly as it was
        real = SM.MIGRATION_V26
        SM.MIGRATION_V26 = real + "CREATE TABLE plans (id TEXT);"
        try:
            with self.assertRaises(sqlite3.OperationalError):
                Store(db)
        finally:
            SM.MIGRATION_V26 = real
        self.assertEqual((c.execute("PRAGMA user_version").fetchone()[0], self.dump(c), self.schema(c)), (25, before, old))
        Store(db)
        after, new = self.dump(c), self.schema(c)
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 26)
        # V17: every old row of every old table, old columns, unchanged; new columns NULL
        for t, rows in before.items():
            n_old = len(rows[0]) if rows else None
            got = after[t]
            self.assertEqual(len(got), len(rows), t)
            if t in ("plan_revisions", "direction_revisions", "moodboard_revisions"):
                self.assertEqual([r[:-1] for r in got], rows, t)
                self.assertEqual({r[-1] for r in got}, {None}, t)
            else:
                self.assertEqual(got, rows, t)
            if n_old is not None:
                self.assertEqual([hash(r[:n_old]) for r in got], hashes[t], t)
        self.assertEqual(after["moodboard_links"], before["moodboard_links"])
        self.assertEqual((after["record_refs"], after["restore_receipts"]), ([], []))
        # S24: exactly the preregistered objects are new or changed
        added = {(r[0], r[1]) for r in new - old}
        removed = {(r[0], r[1]) for r in old - new}
        self.assertEqual(removed, {("table", "plan_revisions"), ("table", "direction_revisions"), ("table", "moodboard_revisions")})  # their SQL gained made_in
        self.assertEqual(added, removed | {("table", "record_refs"), ("index", "record_refs_active"), ("index", "record_refs_record"), ("index", "sqlite_autoindex_record_refs_1"),
                                           ("trigger", "record_refs_scope"), ("trigger", "record_refs_withdraw_once"), ("trigger", "record_refs_no_delete"),
                                           ("table", "restore_receipts"), ("index", "sqlite_autoindex_restore_receipts_1"),
                                           ("trigger", "restore_receipts_immutable"), ("trigger", "restore_receipts_no_delete")})
        self.assertEqual((c.execute("PRAGMA foreign_key_check").fetchall(), c.execute("PRAGMA integrity_check").fetchone()[0]), ([], "ok"))
        c.close()
        # new metadata and constraints work on the migrated database
        a.store = Store(db)
        a.plans = planning.Planning(a.store)
        pl = a.q("SELECT id FROM plans WHERE status='approved'")[0][0]
        d2 = a.plans.create_draft(a.A, a.pA, pl)
        rev, dv, ct = planning.save_request({"revision": 1, "deliverables": [{"key": "storyboard"}], "content": rich()})
        R = rr.RecordRefs(a.store)
        a.plans.save_draft(a.A, a.pA, d2["id"], rev, dv, ct, None, cv, R.grant(a.A, cv, "plan", d2["id"], "")["grant"])
        self.assertEqual(a.q("SELECT made_in FROM plan_revisions WHERE plan_id=? ORDER BY id DESC LIMIT 1", d2["id"])[0][0], cv)
        ref = R.create(a.A, cv, {"kind": "plan", "record": pl})
        self.assertEqual((ref["address"], ref["digest_verified"]), (f"plan:{pl}@2", True))  # pinned to a pre-v26 revision
        c = sqlite3.connect(db)
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO record_refs (id, brand_id, project_id, conversation_id, kind, record_id, revision, scope, digest, label, created_at)"
                      " VALUES ('rr_00000000000000ab',?,?,?,'plan',?,1,'',?, 'x', 'now')", (a.A, a.pA2, cv, pl, "0" * 64))
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("UPDATE plan_revisions SET made_in='page'")
        c.close()
        note("v17_migration.json", {"tables": {t: len(r) for t, r in before.items()}, "added": sorted(added - removed)})


# ---------------------------------------------------------------- P4
class Performance(Base):
    def big(self, n=200):
        return content(scenes=[scene(i, voiceover="v" * 200) for i in range(1, n + 1)], cards=[card(i) for i in range(1, n + 1)],
                       shots=[shot(i) for i in range(1, n + 1)], tasks=[task(i) for i in range(1, n + 1)])

    def test_p4(self):
        a = self.a
        d = self.save(self.draft(), self.big())
        times = []
        for i in range(5):
            ct = copy.deepcopy(d["content"])
            ct["shot_list"]["shots"][100]["subject"] = f"Run {i}"
            t0 = time.perf_counter()
            d = self.save(d, ct, scope={"section": "shots", "item": "sh_h0101"})
            times.append((time.perf_counter() - t0) * 1000)
        cv = self.conversation()
        for i in range(20):  # 20 whole references, each to another plan of the chain (one active reference per record and scope)
            self.R.create(a.A, cv, {"kind": "plan", "record": d["id"]})
            d = a.plans.approve(a.A, a.pA, d["id"], d["revision"])
            d = self.draft(d["id"])
        ct_times, size = [], 0
        for _ in range(3):
            t0 = time.perf_counter()
            out = self.R.pinned_context(a.A, cv)
            ct_times.append((time.perf_counter() - t0) * 1000)
            size = len(json.dumps(out).encode())
        note("p4.json", {"scoped_save_ms": [round(x, 1) for x in times], "context_ms": [round(x, 1) for x in ct_times], "context_bytes": size, "refs": len(out["references"])})
        self.assertLessEqual(max(times), 300)
        self.assertLessEqual(max(ct_times), 1000)
        self.assertEqual(len(out["references"]), 20)


if __name__ == "__main__":
    unittest.main()
