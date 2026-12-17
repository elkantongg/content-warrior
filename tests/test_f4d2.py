"""F4-D.2 restoration and dependency management, server side (docs/F4D2_ACCEPTANCE.md): V6-V13, V17, E1-E18, S1-S9, S11, P3, F3-F5.
Synthetic records and fictional workspaces only; AI replies here are TEST FIXTURES (declared "test fixture (not a model)"), not model output.
The Versions restore controls and F1/F2 are tested in tests/test_f4d2_browser.py. No Resolve, model, network or founder data."""
import copy
import json
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import planning, proposals as props, restore, store as SM, versions  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.store import Conflict, NotFound, Store  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c3 as T3  # noqa: E402
from tests import test_f4d1 as D  # noqa: E402
from tests.harness import REPO, Client, Server  # noqa: E402

OUT = REPO / "evidence/f4d2"
scene, card, shot, task, content = D.scene, D.card, D.shot, D.task, D.content
FIXTURE = "test fixture (not a model)"


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


def ids(ct, sec):
    top, key = planning.SECTIONS[sec]
    return [x["id"] for x in ct[top][key]]


class Base(D.Base):
    def setUp(self):
        super().setUp()
        self.R = restore.Restore(self.a.store)

    def body(self, source, dest, selection, **k):
        return {"source": source, "destination": dest, "selection": selection, **k}

    def dest(self, d):
        return {"draft": d["id"], "revision": d["revision"]} if d else {"draft": None}

    def pv(self, body, kind="plan", p="pA"):
        return self.R.preview(kind, self.a.A, getattr(self.a, p), body)

    def go(self, body, kind="plan", p="pA", fp=None):
        f = fp or self.pv(body, kind, p)["fingerprint"]
        return self.R.commit(kind, self.a.A, getattr(self.a, p), {**body, "fingerprint": f})

    def dump(self):
        return self.a.state()[0]

    def plan_now(self, pid):
        return self.a.plans.get(self.a.A, self.a.pA, pid)

    def two_revisions(self):
        """Revision 2 (source) and revision 3 (founder edits since) of one draft."""
        src = content(scenes=[scene(1), scene(2), scene(3)], cards=[card(1, scene_id="sc_s0001")], shots=[shot(1, scene_id="sc_s0002")],
                      tasks=[task(1), task(2, deps=[1], footage=["sh_h0001"], date="2026-03-02")], fields={"key_message": "Old message", "objective": "Old aim"})
        d = self.put(self.draft(), src)
        later = copy.deepcopy(src)
        later["script"]["scenes"] = [scene(1, title="Renamed"), scene(4), scene(2)]  # 3 removed, 4 added, 1 renamed
        later["storyboard"]["cards"][0]["caption"] = "Founder caption"
        later["schedule"]["tasks"][1]["date"] = "2026-04-01"
        later["treatment"]["fields"]["objective"] = {"text": "Founder aim", "source": None}
        later["treatment"]["fields"]["key_message"] = {"text": "New message", "source": None}
        d3 = self.put(d, later)
        return d, d3, src, later


# ---------------------------------------------------------------- V6, V7, S2, S3, E6
class Merge(Base):
    def test_v7_s3_selective_into_draft(self):
        d, d3, src, later = self.two_revisions()
        b = self.body(f"plan:{d['id']}@2", self.dest(d3), {"items": {"scenes": ["sc_s0003"]}, "treatment_fields": ["key_message"]})
        p = self.pv(b)
        self.assertTrue(p["can_commit"], p["blockers"])
        out = self.go(b)
        self.assertEqual((out["revision"], out["address"]), (4, f"plan:{d['id']}@4"))
        ct = self.plan_now(d["id"])["content"]
        self.assertEqual(ids(ct, "scenes"), ["sc_s0001", "sc_s0004", "sc_s0002", "sc_s0003"])  # after its source sibling sc_s0002
        exp = copy.deepcopy(later)
        exp["script"]["scenes"].append(scene(3))
        exp["treatment"]["fields"]["key_message"] = {"text": "Old message", "source": None}
        self.assertEqual(ct, planning.content(exp))  # every unselected item and field byte-identical (S3)
        row = self.a.q("SELECT action, status, detail FROM plan_revisions WHERE plan_id=? AND revision=4", d["id"])[0]
        self.assertEqual(row[:2], ("restored", "draft"))
        self.assertIn(f"restored from plan:{d['id']}@2", row[2])
        note("v7_selective.json", {"preview_changes": p["changes"], "detail": row[2]})

    def test_v7_whole_with_and_without_removal(self):
        d, d3, src, later = self.two_revisions()
        b = self.body(f"plan:{d['id']}@2", self.dest(d3), {"whole": True})
        self.go(b)
        ct = self.plan_now(d["id"])["content"]
        self.assertEqual(ids(ct, "scenes"), ["sc_s0001", "sc_s0004", "sc_s0002", "sc_s0003"])  # sc_s0004 kept: nothing removed implicitly
        d4 = self.plan_now(d["id"])
        with self.assertRaisesRegex(v.ValidationError, "not selected whole"):
            self.pv(self.body(f"plan:{d['id']}@2", self.dest(d4), {"items": {"scenes": ["sc_s0001"]}}, remove_absent=["scenes"]))
        self.go(self.body(f"plan:{d['id']}@2", self.dest(d4), {"whole": True}, remove_absent=list(restore.SEC_ORDER)))
        now = self.plan_now(d["id"])
        self.assertEqual(now["content"], planning.content(copy.deepcopy(src)))
        self.assertEqual(now["revision"], 5)

    def test_v6_approved_untouched_and_e6_noop(self):
        a = self.a
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        d = a.plans.approve(a.A, a.pA, d["id"], d["revision"])
        d2 = self.put(self.draft(d["id"]), content(scenes=[scene(1, title="Changed")]))
        approved = a.q("SELECT * FROM plans WHERE id=?", d["id"])
        hist = a.q("SELECT * FROM plan_revisions ORDER BY id")
        self.go(self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["scenes"]}))
        self.assertEqual(a.q("SELECT * FROM plans WHERE id=?", d["id"]), approved)
        self.assertEqual(a.q("SELECT * FROM plan_revisions ORDER BY id")[:len(hist)], hist)
        d2 = self.plan_now(d2["id"])
        before = self.dump()
        with self.assertRaisesRegex(Conflict, "nothing would change"):
            self.pv(self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["scenes"]}))
        self.assertEqual(self.dump(), before)

    def test_s2_every_section(self):
        a = self.a
        link = a.reference(a.A, a.pA)
        src = content(scenes=[scene(1), scene(2)], cards=[card(1, scene_id="sc_s0002")], shots=[shot(1, scene_id="sc_s0001"), shot(2)],
                      tasks=[task(1, date="2026-05-01"), task(2, deps=[1], footage=["sh_h0002"], done=True, date="2026-05-03")],
                      fields={f: f"Source {f}" for f in planning.TREATMENT_FIELDS}, refs=[{**link, "ref": "sh_1"}])
        d = self.put(self.draft(), src, deliv=("storyboard", "shot_list"))
        d = self.put(d, content(), deliv=("storyboard",))
        b = self.body(f"plan:{d['id']}@2", self.dest(d), {"sections": list(restore.SEC_ORDER), "treatment_fields": list(planning.TREATMENT_FIELDS),
                                                            "treatment_references": True, "deliverables": True})
        self.go(b)
        now = self.plan_now(d["id"])
        self.assertEqual((now["content"], [x["key"] for x in now["deliverables"]]), (planning.content(copy.deepcopy(src)), ["storyboard", "shot_list"]))
        t2 = now["content"]["schedule"]["tasks"][1]
        self.assertEqual((t2["date"], t2["depends_on"], t2["footage"], t2["done"]), ("2026-05-03", ["tk_t0001"], ["sh_h0002"], True))

    def test_selection_errors(self):
        d, d3, *_ = self.two_revisions()
        s = f"plan:{d['id']}@2"
        bad = [{}, {"whole": False}, {"whole": True, "sections": ["scenes"]}, {"sections": ["scenes", "scenes"]}, {"sections": ["nope"]},
               {"items": {"scenes": []}}, {"items": {"scenes": ["sc_s0001", "sc_s0001"]}}, {"sections": ["scenes"], "items": {"scenes": ["sc_s0001"]}},
               {"items": {"scenes": ["sc_s0099"]}}, {"treatment_fields": ["nope"]}, {"deliverables": "yes"}, {"sections": []}]
        before = self.dump()
        for sel in bad:
            with self.assertRaises(v.ValidationError, msg=sel):
                self.pv(self.body(s, self.dest(d3), sel))
        self.assertEqual(self.dump(), before)


# ---------------------------------------------------------------- S1, E7, E8, S8
class NoDraft(Base):
    def test_s1_e7_e8_from_discarded_into_new_draft(self):
        a = self.a
        d1 = self.put(self.draft(), content(scenes=[scene(1)]))
        d1 = a.plans.approve(a.A, a.pA, d1["id"], d1["revision"])
        d2 = self.put(self.draft(d1["id"]), content(scenes=[scene(1), scene(2, title="Discarded idea")]))
        a.plans.discard(a.A, a.pA, d2["id"], d2["revision"])
        b = self.body(f"plan:{d2['id']}@2", {"draft": None}, {"items": {"scenes": ["sc_s0002"]}})
        p = self.pv(b)
        self.assertEqual((p["source"]["label"], p["destination"]["creates_draft"], p["destination"]["supersedes"]), ("from discarded draft", True, d1["id"]))
        out = self.go(b)
        self.assertEqual((out["number"], out["revision"]), (3, 1))
        new = self.plan_now(out["record"])
        self.assertEqual((new["status"], new["supersedes"], ids(new["content"], "scenes")), ("draft", d1["id"], ["sc_s0001", "sc_s0002"]))
        self.assertEqual(a.q("SELECT status FROM plans WHERE id=?", d2["id"])[0][0], "discarded")
        h = a.q("SELECT action, revision, detail FROM plan_revisions WHERE plan_id=?", out["record"])
        self.assertEqual([x[:2] for x in h], [("restored", 1)])
        self.assertIn("from discarded draft", h[0][2])
        a.plans.approve(a.A, a.pA, out["record"], 1)  # E8: approval supersedes plan 1 by the existing rule
        self.assertEqual(a.q("SELECT status FROM plans WHERE id=?", d1["id"])[0][0], "superseded")
        # S8: the restored revision is a content revision of the history
        e = next(x for x in self.everything("plan")[1] if x["record"]["id"] == out["record"] and x["revision"] == 1)
        self.assertEqual(e["action"], "restored")

    def test_s1_no_approved_empty_base_and_superseded_source(self):
        a = self.a
        d1 = self.put(self.draft(), content(scenes=[scene(1)], tasks=[task(1)]))
        a.plans.discard(a.A, a.pA, d1["id"], d1["revision"])
        out = self.go(self.body(f"plan:{d1['id']}@2", {"draft": None}, {"sections": ["tasks"]}))
        ct = self.plan_now(out["record"])["content"]
        self.assertEqual((ids(ct, "scenes"), ids(ct, "tasks")), ([], ["tk_t0001"]))
        # destination given that is not the open draft / a draft exists but none given
        with self.assertRaisesRegex(Conflict, "has a draft"):
            self.pv(self.body(f"plan:{d1['id']}@2", {"draft": None}, {"sections": ["scenes"]}))


# ---------------------------------------------------------------- V8 references and cycles
class References(Base):
    def test_v8_missing_required_and_cycles(self):
        src = content(scenes=[scene(1)], cards=[card(1, scene_id="sc_s0001")], shots=[shot(1)], tasks=[task(1), task(2, deps=[1], footage=["sh_h0001"])])
        d = self.put(self.draft(), src)
        d = self.put(d, content(tasks=[task(1, deps=[2]), task(2)]))
        s = f"plan:{d['id']}@2"
        p = self.pv(self.body(s, self.dest(d), {"items": {"cards": ["sb_c0001"], "tasks": ["tk_t0002"]}}))
        got = sorted((x["kind"], x["key"], x["field"], x["missing"], json.dumps(x["required"])) for x in p["blockers"])
        self.assertEqual(got, [("missing_reference", "cards:sb_c0001", "scene_id", "sc_s0001", '{"scenes": ["sc_s0001"]}'),
                               ("missing_reference", "tasks:tk_t0002", "footage", "sh_h0001", '{"shots": ["sh_h0001"]}')])
        self.assertFalse(p["can_commit"])
        with self.assertRaises(restore.Refused):
            self.go(self.body(s, self.dest(d), {"items": {"cards": ["sb_c0001"], "tasks": ["tk_t0002"]}}), fp=p["fingerprint"])
        # adding exactly the required ids clears them; the merge now makes a cycle tk_t0001 -> tk_t0002 -> tk_t0001
        p = self.pv(self.body(s, self.dest(d), {"items": {"cards": ["sb_c0001"], "tasks": ["tk_t0002"], "scenes": ["sc_s0001"], "shots": ["sh_h0001"]}}))
        self.assertEqual([x["kind"] for x in p["blockers"]], ["cycle"])
        self.assertEqual(set(p["blockers"][0]["tasks"]), {"tk_t0001", "tk_t0002"})
        ok = self.body(s, self.dest(d), {"items": {"cards": ["sb_c0001"], "scenes": ["sc_s0001"], "shots": ["sh_h0001"]}, "sections": ["tasks"]})
        self.assertTrue(self.pv(ok)["can_commit"])
        note("v8_blockers.json", got)

    def test_v8_removal_breaks_reference(self):
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        d = self.put(d, content(scenes=[scene(1), scene(5)], cards=[card(5, scene_id="sc_s0005")]))
        p = self.pv(self.body(f"plan:{d['id']}@2", self.dest(d), {"sections": ["scenes"]}, remove_absent=["scenes"]))
        self.assertEqual([(x["kind"], x["key"], x["required"]) for x in p["blockers"]], [("removal_breaks_reference", "cards:sb_c0005", {})])


# ---------------------------------------------------------------- V9 locks
class Locks(Base):
    def test_v9_exact_confirmation_and_source_locks(self):
        a = self.a
        d = self.put(self.draft(), content(scenes=[scene(1, title="Source"), scene(2, locked=True)], fields={"pacing": "Source pace"}))
        d = self.put(d, content(scenes=[scene(1, title="Locked now", locked=True), scene(2)], fields={"pacing": {"text": "Locked pace", "source": None, "locked": True}}))
        s = f"plan:{d['id']}@2"
        sel = {"items": {"scenes": ["sc_s0001", "sc_s0002"]}, "treatment_fields": ["pacing"]}
        need = ["scenes:sc_s0001", "treatment:pacing"]
        p = self.pv(self.body(s, self.dest(d), sel))
        self.assertEqual((p["locks"]["confirm_needed"], [x["kind"] for x in p["blockers"]]), (need, ["locks_need_confirmation"]))
        self.assertEqual(p["locks"]["source_locks_available"], ["scenes:sc_s0002"])
        before = self.dump()
        for conf in ([], ["scenes:sc_s0001"], need + ["scenes:sc_s0002"], ["scenes:sc_s0001", "treatment:objective"]):
            with self.assertRaises(restore.Refused):
                b = self.body(s, self.dest(d), sel, confirm_locked=conf)
                self.go(b, fp=self.pv(b)["fingerprint"])
        self.assertEqual(self.dump(), before)
        with self.assertRaises(v.ValidationError):  # restore_locks may name only a selected source-locked key not locked now
            self.pv(self.body(s, self.dest(d), sel, confirm_locked=need, restore_locks=["scenes:sc_s0001"]))
        b = self.body(s, self.dest(d), sel, confirm_locked=need)
        self.go(b)
        ct = self.plan_now(d["id"])["content"]
        sc = {x["id"]: x for x in ct["script"]["scenes"]}
        self.assertEqual((sc["sc_s0001"]["title"], sc["sc_s0001"].get("locked"), sc["sc_s0002"].get("locked")), ("Source 1", True, None))  # never unlocks; source lock not applied
        self.assertEqual(ct["treatment"]["fields"]["pacing"], {"text": "Source pace", "source": None, "locked": True})
        d = self.plan_now(d["id"])
        self.go(self.body(s, self.dest(d), {"items": {"scenes": ["sc_s0002"]}}, restore_locks=["scenes:sc_s0002"]))
        self.assertTrue({x["id"]: x for x in self.plan_now(d["id"])["content"]["script"]["scenes"]}["sc_s0002"].get("locked"))

    def test_v9_removal_of_locked_needs_confirmation(self):
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        d = self.put(d, content(scenes=[scene(1), scene(7, locked=True)]))
        b = self.body(f"plan:{d['id']}@2", self.dest(d), {"sections": ["scenes"]}, remove_absent=["scenes"])
        self.assertEqual(self.pv(b)["locks"]["confirm_needed"], ["scenes:sc_s0007"])
        self.go({**b, "confirm_locked": ["scenes:sc_s0007"]})
        self.assertEqual(ids(self.plan_now(d["id"])["content"], "scenes"), ["sc_s0001"])


# ---------------------------------------------------------------- V10 provenance
class Provenance(Base):
    def proposal(self, d, ops, p="pA", accept=None, reject=()):
        a = self.a
        B = props.Bridge(a.store)
        pp = getattr(a, p)
        req = B.create_request(a.A, pp, props.request_body({"task": "revision", "request": "Scenes (fictional test).", "plan_id": d["id"], "plan_revision": d["revision"],
                                                            "include": {k: False for k in props.OPTIONAL}, "references": []}))
        pr = B.import_reply(a.A, pp, req["id"], json.dumps({"request_id": req["id"], "summary": "x", "ops": ops, "claims": []}), FIXTURE)
        if accept:
            B.accept(a.A, pp, pr["id"], {"plan_revision": d["revision"], "selected": [{"op": o} for o in accept], "rejected": list(reject)})
        return pr["id"]

    OPS = [{"id": "op1", "op": "add", "section": "scenes", "ref": "s1", "item": {"title": "Wedging", "voiceover": "Clay.", "on_screen_text": "", "visual": "Hands.", "duration_s": 4}},
           {"id": "op2", "op": "set_field", "field": "key_message", "text": "Made slowly (fixture)."},
           {"id": "op3", "op": "add", "section": "scenes", "ref": "s2", "item": {"title": "Kiln", "voiceover": "", "on_screen_text": "", "visual": "Fire.", "duration_s": 3}}]

    def forge(self, d, item_or_field, n=50):
        """A synthetic history row at revision n holding one forged item; returns its address."""
        a = self.a
        ct = planning.empty_content()
        if "id" in item_or_field:
            ct["script"]["scenes"] = [item_or_field]
        else:
            ct["treatment"]["fields"]["key_message"] = item_or_field
        c = sqlite3.connect(a.root / "cw.sqlite3")
        r = c.execute("SELECT brand_id, project_id, deliverables, sources FROM plan_revisions WHERE plan_id=? ORDER BY id LIMIT 1", (d["id"],)).fetchone()
        c.execute("INSERT INTO plan_revisions (plan_id, brand_id, project_id, revision, action, status, deliverables, content, sources, detail, created_at)"
                  " VALUES (?,?,?,?,'saved','draft',?,?,?,'synthetic forgery',?)", (d["id"], r[0], r[1], n, r[2], json.dumps(ct), r[3], "2026-01-01T00:00:00.000+00:00"))
        c.commit(), c.close()
        return f"plan:{d['id']}@{n}"

    def test_v10_verified_restore_and_forgeries(self):
        a = self.a
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        pid = self.proposal(d, self.OPS, accept=["op1", "op2"], reject=["op3"])
        d = self.plan_now(d["id"])
        acc_rev = d["revision"]
        ai = next(x for x in d["content"]["script"]["scenes"] if x.get("provenance"))
        self.assertEqual(ai["origin"], "ai_proposal")
        d = self.put(d, content(scenes=[scene(1)]))  # the founder removes the AI scene and field
        p = self.pv(self.body(f"plan:{d['id']}@{acc_rev}", self.dest(d), {"items": {"scenes": [ai["id"]]}, "treatment_fields": ["key_message"]}))
        self.assertEqual([(x["key"].split(":")[0], x["verified"]) for x in p["provenance"]], [("scenes", True), ("treatment", True)])
        self.go(self.body(f"plan:{d['id']}@{acc_rev}", self.dest(d), {"items": {"scenes": [ai["id"]]}, "treatment_fields": ["key_message"]}))
        now = self.plan_now(d["id"])["content"]
        back = next(x for x in now["script"]["scenes"] if x["id"] == ai["id"])
        self.assertEqual((back["origin"], back["provenance"]), ("ai_proposal", {"proposal_id": pid, "op": "op1"}))
        self.assertEqual(now["treatment"]["fields"]["key_message"]["origin"], "ai_proposal")
        # forgeries: each is a blocker, nothing written
        d = self.plan_now(d["id"])
        other_d = a.plans.create_draft(a.A, a.pA2, "new")
        other = self.proposal(other_d, self.OPS, p="pA2", accept=["op1"])
        pending = self.proposal(d, [dict(self.OPS[0], id="op7", ref="s7")])
        rejected_pp = self.proposal(self.plan_now(d["id"]), [dict(self.OPS[0], id="op8", ref="s8")])
        props.Bridge(a.store).reject(a.A, a.pA, rejected_pp)
        base = {k: ai[k] for k in ai if k not in ("origin", "provenance")}
        cases = {
            "unknown proposal": dict(base, id="sc_forge01", origin="ai_proposal", provenance={"proposal_id": "pp_" + "0" * 16, "op": "op1"}),
            "other project's proposal": dict(base, id="sc_forge02", origin="ai_proposal", provenance={"proposal_id": other, "op": "op1"}),
            "proposal not accepted": dict(base, id="sc_forge03", origin="ai_proposal", provenance={"proposal_id": pending, "op": "op7"}),
            "proposal rejected": dict(base, id="sc_forge06", origin="ai_proposal", provenance={"proposal_id": rejected_pp, "op": "op8"}),
            "op rejected": dict(base, id="sc_forge04", origin="ai_proposal", provenance={"proposal_id": pid, "op": "op3"}),
            "item not in accepted revision": dict(base, id="sc_forge05", origin="ai_proposal", provenance={"proposal_id": pid, "op": "op1"}),
            "content differs from accepted": dict(base, id=ai["id"], title="Not what was accepted", origin="ai_proposal", provenance={"proposal_id": pid, "op": "op1"}),
            "other provenance": dict(base, id=ai["id"], origin="ai_proposal", provenance={"proposal_id": pid, "op": "op2"}),
        }
        why = {}
        for n, (name, it) in enumerate(cases.items(), 60):
            addr = self.forge(d, it, n)
            d = self.plan_now(d["id"])
            before = self.dump()
            p = self.pv(self.body(addr, self.dest(d), {"sections": ["scenes"]}))
            bl = [x for x in p["blockers"] if x["kind"] == "provenance"]
            self.assertEqual(len(bl), 1, (name, p["blockers"]))
            why[name] = p["provenance"][0]["reason"]
            with self.assertRaises(restore.Refused):
                self.go(self.body(addr, self.dest(d), {"sections": ["scenes"]}), fp=p["fingerprint"])
            self.assertEqual(self.dump(), before)
        # an edited AI item verifies (content may differ); a destination AI item replaced by founder content stays ai_proposal_edited
        addr = self.forge(d, dict(base, id=ai["id"], title="Edited after acceptance", origin="ai_proposal_edited", provenance={"proposal_id": pid, "op": "op1"}), 90)
        self.assertTrue(self.pv(self.body(addr, self.dest(d), {"items": {"scenes": [ai["id"]]}}))["provenance"][0]["verified"])
        founder = self.forge(d, dict(base, id=ai["id"], title="Founder version", origin="founder"), 91)
        self.go(self.body(founder, self.dest(d), {"items": {"scenes": [ai["id"]]}}))
        got = next(x for x in self.plan_now(d["id"])["content"]["script"]["scenes"] if x["id"] == ai["id"])
        self.assertEqual((got["title"], got["origin"], got["provenance"]["proposal_id"]), ("Founder version", "ai_proposal_edited", pid))
        note("v10_forgeries.json", why)

    def test_e5_pending_proposal_listed_then_refused(self):
        a = self.a
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        d = self.put(d, content(scenes=[scene(1), scene(2)]))
        pid = self.proposal(d, [self.OPS[0]])
        b = self.body(f"plan:{d['id']}@2", self.dest(d), {"sections": ["scenes"]}, remove_absent=["scenes"])
        p = self.pv(b)
        self.assertEqual([x["proposal"] for x in p["impact"]["pending_proposals"]["shown"]], [pid])
        self.go(b)
        with self.assertRaises(Conflict):
            props.Bridge(a.store).accept(a.A, a.pA, pid, {"plan_revision": d["revision"], "selected": [{"op": "op1"}]})


# ---------------------------------------------------------------- V11 pictures now
class Pictures(Base):
    def test_v11_withdrawn_deleted_and_kept(self):
        a = self.a
        w, gone, stay = self.add(T.flat(64, 36, (9, 9, 9))), self.add(T.flat(64, 36, (90, 9, 9))), self.add(T.flat(64, 36, (9, 90, 9)))
        link = a.reference(a.A, a.pA)
        tref = {**a.reference(a.A, a.pA, name="ref2.mp4"), "ref": "sh_1"}
        src = content(cards=[card(1, image=T.up(w["id"])), card(2, image=T.up(gone["id"])), card(3, image={"kind": "reference", "link": link}),
                             card(4, caption="Kept card", image=T.up(stay["id"]))], refs=[tref])
        d = self.put(self.draft(), src)
        d = self.put(d, content(cards=[card(4, caption="Kept card", image=T.up(stay["id"]))]))
        T3.Base.withdraw(self, w["id"]), T3.Base.withdraw(self, stay["id"]), T3.Base.withdraw_ref(self, link), T3.Base.withdraw_ref(self, tref)
        dl = a.pics.deletion(a.A, a.pA, gone["id"])
        a.pics.delete(a.A, a.pA, gone["id"], {"confirm": dl["confirm_phrase"], "code": dl["code"]})
        hist = a.q("SELECT * FROM plan_revisions ORDER BY id")
        b = self.body(f"plan:{d['id']}@2", self.dest(self.plan_now(d["id"])), {"sections": ["cards"], "treatment_references": True})
        p = self.pv(b)
        self.assertEqual(sorted((o["where"], o["reason"]) for o in p["omissions"]),
                         [("cards:sb_c0001", "withdrawn"), ("cards:sb_c0002", "deleted"), ("cards:sb_c0003", "withdrawn"), ("treatment.references", "withdrawn")])
        self.go(b)
        cards = {x["id"]: x for x in self.plan_now(d["id"])["content"]["storyboard"]["cards"]}
        self.assertEqual([cards[f"sb_c000{i}"]["image"] for i in (1, 2, 3)], [{"kind": "none"}] * 3)
        self.assertEqual([cards[f"sb_c000{i}"]["caption"] for i in (1, 2, 3)], ["Card 1", "Card 2", "Card 3"])
        self.assertEqual(cards["sb_c0004"]["image"], T.up(stay["id"]))  # already on that card: stays (hidden by today's permission)
        self.assertEqual(self.plan_now(d["id"])["content"]["treatment"]["references"], [])
        self.assertEqual(a.q("SELECT * FROM plan_revisions ORDER BY id")[:len(hist)], hist)
        note("v11_omissions.json", p["omissions"])


# ---------------------------------------------------------------- V12 impact, S5 stale previews, S7, E18
class Impact(Base):
    def raw(self, sql, *args):
        c = sqlite3.connect(self.a.root / "cw.sqlite3")  # foreign keys off: synthetic dependents without bindings or edit ops
        c.execute(sql, args)
        c.commit(), c.close()

    def fixture(self):
        a = self.a
        src = content(scenes=[scene(1)], cards=[card(1)], shots=[shot(1), shot(2)], fields={"key_message": "Old"})
        d = self.put(self.draft(), src)
        d = self.put(d, content(scenes=[scene(1)], cards=[card(1, caption="New caption")], shots=[shot(1, subject="Changed"), shot(2)], fields={"key_message": "New"}))
        m = self.a.boards.create(a.A, a.pA, T.board(T3.text(1, "x")))
        self.m2 = self.a.boards.create(a.A, a.pA, T.board(T3.text(1, "y")))
        L = T3.moodlinks.Links(a.store)
        for kind, item in (("shot", "sh_h0001"), ("shot", "sh_h0002"), ("treatment_field", "key_message"), ("card", "sb_c0001")):
            L.create(a.A, a.pA, {"board": m["id"], "revision": 1, "target": {"kind": kind, "id": d["id"], "item": item}})
        ts = "2026-01-01T00:00:00.000+00:00"
        self.raw("INSERT INTO footage_links (id, binding_id, brand_id, project_id, plan_id, shot_id, shot_digest, asset_id, src_in, src_out, created_at)"
                 " VALUES ('fl_0000000000000001','eb_0000000000000001',?,?,?,'sh_h0001',?,'as_0000000000000001',0,10,?)", a.A, a.pA, d["id"], "0" * 64, ts)
        self.raw("INSERT INTO production_assemblies (id, binding_id, brand_id, project_id, plan_id, plan_number, plan_revision, timeline, op_id, segments, gaps, preview_digest, created_at)"
                 " VALUES ('pa_0000000000000001','eb_0000000000000001',?,?,?,1,2,'T','eo_0000000000000001','[]','[]',?,?)", a.A, a.pA, d["id"], "0" * 64, ts)
        self.raw("INSERT INTO conversations (id, brand_id, project_id, title, created_at, updated_at) VALUES ('cv_0000000000000001',?,?,'Talk',?,?)", a.A, a.pA, ts, ts)
        self.raw("INSERT INTO bridge_turns (id, brand_id, conversation_id, user_message_id, revision, package, package_sha256, created_at)"
                 " VALUES ('bt_0000000000000001',?,'cv_0000000000000001','ms_0000000000000001','0123456789abcdef','p',?,?)", a.A, "0" * 64, ts)
        return d, m

    def test_v12_impact_lists(self):
        d, m = self.fixture()
        p = self.pv(self.body(f"plan:{d['id']}@2", self.dest(d), {"sections": ["shots", "cards"], "treatment_fields": ["key_message"]}))
        i = p["impact"]
        self.assertEqual(sorted(x["target"] for x in i["moodboard_links"]["shown"]), ["card:sb_c0001", "shot:sh_h0001", "treatment_field:key_message"])
        self.assertEqual([(x["link"], x["after"]) for x in i["footage_links"]["shown"]], [("fl_0000000000000001", "stale (shot differs from the linked one)")])
        self.assertEqual([x["assembly"] for x in i["assemblies"]["shown"]], ["pa_0000000000000001"])
        self.assertEqual([x["turn"] for x in i["open_bridge_turns"]["shown"]], ["bt_0000000000000001"])
        self.assertEqual((i["conversation_references"]["total"], i["conversation_references"]["shown"]), (0, []))  # F4-D.3: listed now (none in this fixture); D.2 said not available
        self.assertEqual(i["pins"]["kept"], d["sources"])
        before = {t: self.a.q(f"SELECT * FROM {t}") for t in ("moodboard_links", "footage_links", "production_assemblies", "bridge_turns")}
        self.go(self.body(f"plan:{d['id']}@2", self.dest(d), {"sections": ["shots", "cards"], "treatment_fields": ["key_message"]}))
        self.assertEqual({t: self.a.q(f"SELECT * FROM {t}") for t in before}, before)  # dependents never modified
        note("v12_impact.json", i)

    def test_s5_stale_previews(self):
        a = self.a
        d, m = self.fixture()
        s = f"plan:{d['id']}@2"
        sel = {"sections": ["shots"]}
        L = T3.moodlinks.Links(a.store)
        changes = {
            "destination saved": lambda d: self.put(d, content(shots=[shot(9)])),
            "lock set": lambda d: self.put(d, content(shots=[shot(1, subject="Changed", locked=True), shot(2)])),
            "moodboard link added": lambda d: self.raw("INSERT INTO moodboard_links (id, brand_id, project_id, board_id, board_revision, target_kind, target_id, target_item, target_digest, target_label, created_at)"
                                   " VALUES ('ml_0000000000000009',?,?,?,1,'shot',?,'sh_h0001','x','L','2026-01-01T00:00:00.000+00:00')", a.A, a.pA, self.m2["id"], d["id"]),
            "proposal created": lambda d: Provenance.proposal(self, d, [Provenance.OPS[0]]),
            "footage withdrawn": lambda d: self.raw("UPDATE footage_links SET withdrawn_at='2026-02-01', withdraw_reason='x' WHERE id='fl_0000000000000001'"),
        }
        res = {}
        for name, change in changes.items():
            d = self.plan_now(d["id"])
            b = self.body(s, self.dest(d), sel)
            fp = self.pv(b)["fingerprint"]
            change(d)
            before = self.dump()
            with self.assertRaises(Conflict, msg=name) as e:
                self.go(b, fp=fp)
            res[name] = str(e.exception)
            self.assertEqual(self.dump(), before)
        b = self.body(s, self.dest(self.plan_now(d["id"])), sel)
        with self.assertRaisesRegex(Conflict, "stale"):
            self.go(b, fp="0" * 64)
        note("s5_stale.json", res)

    def test_s5_source_status_picture_and_draft_changes(self):
        a = self.a
        x = self.add()
        d1 = self.put(self.draft(), content(cards=[card(1, image=T.up(x["id"]))]))
        d1 = a.plans.approve(a.A, a.pA, d1["id"], d1["revision"])
        d2 = self.put(self.draft(d1["id"]), content())
        b = self.body(f"plan:{d1['id']}@2", self.dest(d2), {"sections": ["cards"]})
        fp = self.pv(b)["fingerprint"]
        T3.Base.withdraw(self, x["id"])
        with self.assertRaisesRegex(Conflict, "stale"):
            self.go(b, fp=fp)
        fp = self.pv(b)["fingerprint"]
        a.plans.approve(a.A, a.pA, d2["id"], d2["revision"])  # source record superseded meanwhile; destination no longer a draft
        with self.assertRaises(Conflict):
            self.go(b, fp=fp)
        b = self.body(f"plan:{d1['id']}@2", {"draft": None}, {"sections": ["cards"]})
        fp = self.pv(b)["fingerprint"]
        self.draft(d2["id"])  # a draft appears
        with self.assertRaisesRegex(Conflict, "has a draft"):
            self.go(b, fp=fp)

    def test_s7_preview_read_only_and_e18_rollback(self):
        d, m = self.fixture()
        before = self.dump()
        b = self.body(f"plan:{d['id']}@2", self.dest(d), {"sections": ["shots"]})
        self.pv(b)
        for bad in (self.body(f"plan:{d['id']}@2", self.dest(d), {"items": {"shots": ["sh_h0099"]}}), self.body(f"plan:{d['id']}@9", self.dest(d), {"sections": ["shots"]})):
            with self.assertRaises((v.ValidationError, NotFound)):
                self.pv(bad)
        self.assertEqual(self.dump(), before)
        fp = self.pv(b)["fingerprint"]
        real = planning.Planning._history

        def broken(self_, c, dd, action, detail=""):
            real(self_, c, dd, action, detail)
            raise RuntimeError("injected failure after the history row")
        planning.Planning._history = broken
        try:
            with self.assertRaises(RuntimeError):
                self.go(b, fp=fp)
        finally:
            planning.Planning._history = real
        self.assertEqual(self.dump(), before)
        nd = self.body(f"plan:{d['id']}@2", {"draft": None}, {"sections": ["shots"]})
        self.a.plans.discard(self.a.A, self.a.pA, d["id"], self.plan_now(d["id"])["revision"])
        before = self.dump()
        fp = self.pv(nd)["fingerprint"]
        planning.Planning._history = broken
        try:
            with self.assertRaises(RuntimeError):
                self.go(nd, fp=fp)
        finally:
            planning.Planning._history = real
        self.assertEqual(self.dump(), before)  # no new draft


# ---------------------------------------------------------------- E13, S9, V13
class Eligibility(Base):
    def test_e13_s9_and_isolation(self):
        a = self.a
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        d = self.put(d, content(scenes=[scene(2)]))
        c = sqlite3.connect(a.root / "cw.sqlite3")
        r = c.execute("SELECT brand_id, project_id, deliverables, sources FROM plan_revisions WHERE plan_id=? AND revision=2", (d["id"],)).fetchone()
        bad = planning.empty_content()
        bad["script"]["scenes"] = [{**scene(1), "colour": "unknown field"}]
        for n, ct in ((2, content(scenes=[scene(9)])), (40, bad)):
            c.execute("INSERT INTO plan_revisions (plan_id, brand_id, project_id, revision, action, status, deliverables, content, sources, detail, created_at)"
                      " VALUES (?,?,?,?,'saved','draft',?,?,?,'synthetic',?)", (d["id"], r[0], r[1], n, r[2], json.dumps(ct), r[3], "2026-01-01T00:00:00.000+00:00"))
        c.commit(), c.close()
        o = self.draft(p="pA2")
        rev, dv, ct = planning.save_request({"revision": o["revision"], "deliverables": [{"key": "storyboard"}], "content": content(scenes=[scene(3)])})
        other = a.plans.save_draft(a.A, a.pA2, o["id"], rev, dv, ct)
        before = self.dump()
        with self.assertRaisesRegex(Conflict, "inconsistent"):
            self.pv(self.body(f"plan:{d['id']}@2", self.dest(d), {"sections": ["scenes"]}))
        with self.assertRaisesRegex(Conflict, "today's rules"):
            self.pv(self.body(f"plan:{d['id']}@40", self.dest(d), {"sections": ["scenes"]}))
        with self.assertRaises(NotFound):  # source of another project
            self.pv(self.body(f"plan:{other['id']}@2", self.dest(d), {"sections": ["scenes"]}))
        with self.assertRaises(NotFound):  # destination of another project
            self.pv(self.body(f"plan:{d['id']}@1", {"draft": other["id"], "revision": other["revision"]}, {"sections": ["scenes"]}))
        with self.assertRaises(NotFound):  # another workspace
            self.R.preview("plan", a.B, a.pB, self.body(f"plan:{d['id']}@1", {"draft": None}, {"sections": ["scenes"]}))
        self.assertEqual(self.dump(), before)


# ---------------------------------------------------------------- S4 directions
class Directions(Base):
    def test_s4_groups_links_and_colour_reference(self):
        a = self.a
        link = a.reference(a.A, a.pA)
        shotlink = {**link, "ref": "sh_1"}
        dr = self.direction()
        ch = copy.deepcopy(dr["choices"])
        ch["composition"]["frame"] = link
        ch["atmosphere"]["words"] = ["slow"]
        ch["colour"]["accent"] = T3.consultation.mean_rgb_hex([181, 83, 60])
        ch["colour"]["sources"]["accent"] = {"kind": "reference", "label": "Kiln", "link": shotlink}
        rev, ch, _, links = T3.consultation.draft_save({"revision": dr["revision"], "choices": ch, "note": "Source note", "evidence_links": []})
        dr2 = self.dirs.save_draft(a.A, a.pA, dr["id"], rev, ch, "Source note", links)
        rev, ch3, _, links3 = T3.consultation.draft_save({"revision": dr2["revision"], "choices": dr["choices"], "note": "Later note", "evidence_links": []})
        dr3 = self.dirs.save_draft(a.A, a.pA, dr["id"], rev, ch3, "Later note", links3)
        s = f"direction:{dr['id']}@2"
        b = self.body(s, self.dest(dr3), {"groups": ["atmosphere", "note"]})
        p = self.pv(b, "direction")
        self.assertEqual(sorted(x["path"] for x in p["changes"]["choices"]), ["atmosphere.words"])
        self.go(b, "direction")
        now = self.dirs.get(a.A, a.pA, dr["id"])
        self.assertEqual((now["choices"]["atmosphere"]["words"], now["note"], now["choices"]["composition"]["frame"]), (["slow"], "Source note", None))
        # composition brings its frame back, and with it the evidence link (rule 11)
        self.go(self.body(s, self.dest(now), {"groups": ["composition"]}), "direction")
        now = self.dirs.get(a.A, a.pA, dr["id"])
        self.assertEqual((now["choices"]["composition"]["frame"], link in now["evidence_links"]), (link, True))
        # a withdrawn colour reference blocks the colour group; a withdrawn frame is omitted (from a state without it)
        T3.Base.withdraw_ref(self, link)
        now = self.dirs.get(a.A, a.pA, dr["id"])
        p = self.pv(self.body(s, self.dest(now), {"groups": ["colour"]}), "direction")
        self.assertEqual([x["kind"] for x in p["blockers"]], ["colour_reference"])
        self.assertEqual(self.dirs.get(a.A, a.pA, dr["id"])["revision"], now["revision"])
        # whole restore into a new draft from a discarded direction
        self.dirs.discard(a.A, a.pA, dr["id"], now["revision"])
        p = self.pv(self.body(f"direction:{dr['id']}@3", {"draft": None}, {"whole": True}), "direction")
        self.assertEqual((p["source"]["label"], p["can_commit"]), ("from discarded draft", True))
        out = self.go(self.body(f"direction:{dr['id']}@3", {"draft": None}, {"whole": True}), "direction")
        self.assertEqual(a.q("SELECT action, revision FROM direction_revisions WHERE direction_id=?", out["record"]), [("restored", 1)])
        with self.assertRaises(v.ValidationError):
            self.pv(self.body(s, {"draft": None}, {"groups": ["colour"]}, confirm_locked=["x"]), "direction")


# ---------------------------------------------------------------- E17, S11, V17
class Authority(Base):
    def test_e17_no_ai_path_and_s11_no_brand_route(self):
        src = "".join((REPO / "cw" / f).read_text() for f in ("conversations.py", "proposals.py", "office.py", "specialist.py", "reasoning.py",
                                                              "agency.py", "edit_assist.py", "interaction.py"))
        self.assertEqual([w for w in src.lower().split() if "restor" in w], ["restored"])  # one word in an office message; no call, import or route
        self.assertNotIn("restore", json.dumps(props.TASKS))
        a = self.a  # a proposal op cannot name a restore: the reply is recorded invalid and cannot be accepted
        d = self.draft()
        B = props.Bridge(a.store)
        req = B.create_request(a.A, a.pA, props.request_body({"task": "revision", "request": "Restore (fictional test).", "plan_id": d["id"], "plan_revision": d["revision"],
                                                             "include": {k: False for k in props.OPTIONAL}, "references": []}))
        pr = B.import_reply(a.A, a.pA, req["id"], json.dumps({"request_id": req["id"], "summary": "x", "ops": [
            {"id": "op1", "op": "restore", "source": f"plan:{d['id']}@1", "confirm_locked": ["scenes:sc_s0001"]}], "claims": []}), FIXTURE)
        self.assertEqual(pr["status"], "invalid")
        from cw import server
        paths = [rx.pattern for _, rx, _ in server.ROUTES if "/restore/" in rx.pattern]
        self.assertEqual(len(paths), 2)  # F4-D.3: the commit and its operation receipt check, both plan or direction only
        self.assertTrue(all("(plan|direction)" in x for x in paths))


class Migration(unittest.TestCase):
    def test_v17_v24_to_v25(self):
        root = Path(tempfile.mkdtemp(prefix="cw-f4d2-mig-"))
        db = root / "cw.sqlite3"
        real_m, real_v, real_26, real_27, real_28 = SM.MIGRATION_V25, SM.SCHEMA_VERSION, SM.MIGRATION_V26, SM.MIGRATION_V27, SM.MIGRATION_V28
        self.addCleanup(lambda: setattr(SM, "MIGRATION_V28", real_28))  # F4-D.4: v28 blanked for this whole test (v24 -> v25 only)
        SM.MIGRATION_V28 = ""
        SM.MIGRATION_V25, SM.SCHEMA_VERSION, SM.MIGRATION_V26, SM.MIGRATION_V27 = "", 24, "", ""  # F4-D.3: v24 fixture; this test checks v24 -> v25 only (v26: test_f4d3; v27: test_f4d3r)
        try:
            s = Store(db)
            A = s.create_brand(v.brand_create({"name": "Halden Clay (fictional)"}))["id"]
            P = s.create_project(A, v.project_create({"name": "Spring"}))["id"]
            pl = planning.Planning(s)
            d = pl.create_draft(A, P, "new")
            rev, dv, ct = planning.save_request({"revision": 1, "deliverables": [{"key": "storyboard"}], "content": content(scenes=[scene(1)])})
            d = pl.save_draft(A, P, d["id"], rev, dv, ct)
            pl.approve(A, P, d["id"], d["revision"])
            dirs = T3.consultation.Consultation(s)
            dr = dirs.create_draft(A, P, "brand_records")
            dirs.approve(A, P, dr["id"], dr["revision"])
        finally:
            SM.MIGRATION_V25, SM.SCHEMA_VERSION, SM.MIGRATION_V26, SM.MIGRATION_V27 = real_m, real_v, real_26, real_27
        self.addCleanup(lambda: (setattr(SM, "MIGRATION_V26", real_26), setattr(SM, "MIGRATION_V27", real_27), setattr(SM, "SCHEMA_VERSION", real_v)))  # registered before the patch below
        SM.MIGRATION_V26, SM.MIGRATION_V27, SM.SCHEMA_VERSION = "", "", 25  # restored at the end of this test
        c = sqlite3.connect(db)
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 24)
        dump = lambda: {t: c.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall() for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()}  # noqa: E731
        schema = lambda: {r for r in c.execute("SELECT type, name, tbl_name, sql FROM sqlite_master").fetchall()}  # noqa: E731
        before, old = dump(), schema()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO plan_revisions (plan_id, brand_id, project_id, revision, action, status, deliverables, content, sources, created_at)"
                      " SELECT plan_id, brand_id, project_id, 9, 'restored', status, deliverables, content, sources, created_at FROM plan_revisions LIMIT 1")
        SM.MIGRATION_V25 = real_m + "CREATE TABLE plans (id TEXT);"  # a migration that fails leaves v24 as it was
        try:
            with self.assertRaises(sqlite3.OperationalError):
                Store(db)
        finally:
            SM.MIGRATION_V25 = real_m
        c.close()
        c = sqlite3.connect(db)
        self.assertEqual((c.execute("PRAGMA user_version").fetchone()[0], dump(), schema()), (24, before, old))
        Store(db)
        self.assertEqual(dump(), before)  # every row, row ids included
        new = schema()
        changed = {(r[0], r[1]) for r in old ^ new}
        self.assertEqual(changed, {("table", "plan_revisions"), ("table", "direction_revisions")})
        self.assertEqual({r[1] for r in new if r[2] in ("plan_revisions", "direction_revisions")},
                         {"plan_revisions", "plan_revisions_plan_v5", "plan_revisions_immutable", "plan_revisions_no_delete",
                          "direction_revisions", "direction_revisions_dir", "direction_revisions_immutable", "direction_revisions_no_delete"})
        self.assertEqual((c.execute("PRAGMA user_version").fetchone()[0], c.execute("PRAGMA foreign_key_check").fetchall(), c.execute("PRAGMA integrity_check").fetchone()[0]), (25, [], "ok"))
        for t, col in (("plan_revisions", "plan_id"), ("direction_revisions", "direction_id")):
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute(f"UPDATE {t} SET detail='x'")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute(f"DELETE FROM {t}")
        c.rollback()
        c.execute("PRAGMA foreign_keys=ON")
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO plan_revisions (plan_id, brand_id, project_id, revision, action, status, deliverables, content, sources, created_at)"
                      " VALUES ('pl_0000000000000000', 'x', 'y', 1, 'restored', 'draft', '[]', '{}', '{}', 'now')")
        self.assertEqual("made_in" in [r[1] for r in c.execute("PRAGMA table_info(plan_revisions)")], False)
        c.close()
        note("v17_migration.json", {"tables": {k: len(x) for k, x in before.items() if x}, "schema_changed": sorted(changed)})


# ---------------------------------------------------------------- F3, F4 brand follow-up (versions.py)
class BrandFollowUp(Base):
    def test_f3_broken_older_step(self):
        a, s = self.a, self.a.store
        A = a.A
        for i in range(2, 7):  # versions 2..6
            s.update_brand(A, i - 1, {"story": f"Story {i}"})
        c = sqlite3.connect(a.root / "cw.sqlite3")  # the step that replaced version 3 lost its previous value (synthetic damage)
        c.execute("DROP TRIGGER IF EXISTS revisions_immutable")
        c.execute("UPDATE brand_revisions SET previous_values='{}' WHERE brand_id=? AND replaced_version=3", (A,))
        c.commit(), c.close()
        self.assertEqual(self.at("brand", f"brand:{A}@5", p=None)["content"]["fields"]["story"], "Story 5")
        self.assertEqual(self.at("brand", f"brand:{A}@4", p=None)["content"]["fields"]["story"], "Story 4")
        self.assertIsNone(self.at("brand", f"brand:{A}@3", p=None)["content"])
        self.assertEqual(sorted(self.cmp("brand", f"brand:{A}@6", f"brand:{A}@4", p=None)["differences"]["fields"]), ["story"])
        with self.assertRaisesRegex(Conflict, f"brand:{A}@2 cannot be reconstructed"):  # the older side alone is incomplete
            self.cmp("brand", f"brand:{A}@5", f"brand:{A}@2", p=None)

    def test_f3_floor_side_named(self):
        a, s = self.a, self.a.store
        A = a.A
        for i in range(2, 6):
            s.update_brand(A, i - 1, {"story": f"Story {i}"})
        c = sqlite3.connect(a.root / "cw.sqlite3")
        c.execute("UPDATE brands SET version = version + 1 WHERE id=?", (A,))  # an unrecorded step: versions below 6 unavailable
        c.commit(), c.close()
        with self.assertRaisesRegex(Conflict, f"brand:{A}@3 cannot be reconstructed"):
            self.cmp("brand", f"brand:{A}@6", f"brand:{A}@3", p=None)
        self.assertIsNotNone(self.at("brand", f"brand:{A}@6", p=None)["content"])

    def test_f4_exact_event(self):
        a, s = self.a, self.a.store
        A = a.A
        s.update_brand(A, 1, {"story": "Two"})
        c = sqlite3.connect(a.root / "cw.sqlite3")
        r = c.execute("SELECT brand_id, replaced_version, changed_fields, previous_values, created_at FROM brand_revisions WHERE brand_id=?", (A,)).fetchone()
        for _ in range(25):  # 26 events at version 2 (synthetic duplicates: that version becomes "history incomplete" by count, the events stay addressable)
            c.execute("INSERT INTO brand_revisions (brand_id, replaced_version, changed_fields, previous_values, created_at) VALUES (?,?,?,?,?)", r)
        c.commit()
        last = c.execute("SELECT max(id) FROM brand_revisions WHERE brand_id=?", (A,)).fetchone()[0]
        c.close()
        x = None
        try:
            x = self.at("brand", f"brand:{A}#e{last}", p=None)
        except Conflict as e:  # version 2 has 26 steps: not reconstructable; the event is refused, never answered without its event
            self.assertIn("history incomplete", str(e))
        if x is not None:
            self.assertEqual(x["event"]["address"], f"brand:{A}#e{last}")
        s.update_brand(A, 2, {"story": "Three"})
        good = a.q("SELECT max(id) FROM brand_revisions WHERE brand_id=?", A)[0][0]
        y = self.at("brand", f"brand:{A}#e{good}", p=None)
        self.assertEqual((y["event"]["address"], y["revision"]), (f"brand:{A}#e{good}", 3))
        with self.assertRaises(NotFound):
            self.V.at("brand", a.B, None, None, f"brand:{A}#e{good}")
        with self.assertRaises(NotFound):
            self.at("brand", f"brand:{A}#e999999", p=None)


# ---------------------------------------------------------------- P3 bounds
class Bounds(Base):
    def test_p3_large_whole_restore(self):
        long = " ".join(f"w{i}" for i in range(600))
        big = content(scenes=[scene(i, visual=long[:1900]) for i in range(200)], cards=[card(i) for i in range(200)], shots=[shot(i) for i in range(200)],
                      tasks=[task(i) for i in range(200)], fields={f: long[:3900] for f in planning.TREATMENT_FIELDS})
        d = self.put(self.draft(), big)
        small = copy.deepcopy(big)
        for sec in ("scenes", "cards", "shots", "tasks"):
            top, key = planning.SECTIONS[sec]
            small[top][key] = small[top][key][::2]
        b = self.body(f"plan:{d['id']}@2", None, {"whole": True}, remove_absent=list(restore.SEC_ORDER))
        times, ctimes, sizes = [], [], []
        for _ in range(5):
            d = self.put(self.plan_now(d["id"]), small)
            b["destination"] = self.dest(d)
            t = time.perf_counter()
            p = self.pv(b)
            times.append(round((time.perf_counter() - t) * 1000, 1))
            sizes.append(len(json.dumps(p)))
            t = time.perf_counter()
            self.go(b, fp=p["fingerprint"])
            ctimes.append(round((time.perf_counter() - t) * 1000, 1))
        note("p3_bounds.json", {"preview_ms": times, "commit_ms": ctimes, "preview_bytes": sizes})
        self.assertTrue(all(x <= 500 for x in times), times)
        self.assertTrue(all(x <= 800 for x in ctimes), ctimes)
        self.assertTrue(all(x <= 1024 * 1024 for x in sizes), sizes)


# ---------------------------------------------------------------- S6 concurrency and HTTP (founder routes)
class Http(Base):
    def test_s6_concurrent_commits_and_routes(self):
        a = self.a
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        d = self.put(d, content(scenes=[scene(2)]))
        srv = Server(a.root)
        try:
            c = Client(srv)
            c.login()
            P = f"/api/brands/{a.A}/projects/{a.pA}/restore/plan"
            b = self.body(f"plan:{d['id']}@2", self.dest(d), {"sections": ["scenes"]})
            st, p = c.call("POST", P + "/preview", b)
            self.assertEqual(st, 200, p)
            res = []

            def one():
                cc = Client(srv)
                cc.cookie, cc.csrf = c.cookie, c.csrf
                res.append(cc.call("POST", P, {**b, "fingerprint": p["fingerprint"]})[0])
            th = [threading.Thread(target=one) for _ in range(2)]
            [t.start() for t in th], [t.join() for t in th]
            self.assertEqual(sorted(res), [200, 409])
            self.assertEqual(a.q("SELECT count(*) FROM plan_revisions WHERE plan_id=? AND action='restored'", d["id"])[0][0], 1)
            # no draft: two concurrent restores create exactly one draft
            d = self.plan_now(d["id"])
            a.plans.discard(a.A, a.pA, d["id"], d["revision"])
            b = self.body(f"plan:{d['id']}@2", {"draft": None}, {"sections": ["scenes"]})
            st, p = c.call("POST", P + "/preview", b)
            res.clear()
            th = [threading.Thread(target=one) for _ in range(2)]
            [t.start() for t in th], [t.join() for t in th]
            self.assertEqual(sorted(res), [200, 409])
            self.assertEqual(a.q("SELECT count(*) FROM plans WHERE status='draft' AND project_id=?", a.pA)[0][0], 1)
            # founder only: no CSRF -> 403; another workspace -> 404; brand restore -> 404; /versions stays GET only
            self.assertEqual(c.raw("POST", P + "/preview", json.dumps(b).encode(), {"Content-Type": "application/json", "Origin": srv.origin})[0], 403)
            self.assertEqual(c.call("POST", f"/api/brands/{a.B}/projects/{a.pA}/restore/plan/preview", b)[0], 404)
            self.assertEqual(c.call("POST", f"/api/brands/{a.A}/restore/brand/preview", b)[0], 404)
            self.assertEqual(c.call("POST", f"/api/brands/{a.A}/projects/{a.pA}/versions/plan", b)[0], 405)
            st, out = c.call("POST", P, {**b, "fingerprint": "0" * 64})
            self.assertEqual(st, 409)
        finally:
            srv.stop()


if __name__ == "__main__":
    unittest.main()
