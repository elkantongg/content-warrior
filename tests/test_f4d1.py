"""F4-D.1 unified version browser, server side: V1-V5, V13, P1-P2, D1-D7 (docs/F4D1_ACCEPTANCE.md). Synthetic records and fictional workspaces only.
The pages are tested in tests/test_f4d1_browser.py. No Resolve, model, network or founder data."""
import json
import sqlite3
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import planning, versions  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.store import Conflict, NotFound  # noqa: E402
from cw.versions import Versions  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c3 as T3  # noqa: E402
from tests.harness import REPO, Client, Server  # noqa: E402

OUT = REPO / "evidence/f4d1"
text = T3.text
SECRET = "SECRETNAME"


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True))


def scene(i, title="Scene", **k):
    return {"id": f"sc_s{i:04d}", "title": f"{title} {i}", "voiceover": "", "on_screen_text": "", "visual": "", "duration_s": 2, "origin": "founder", **k}


def card(i, caption="Card", image=None, **k):
    return {"id": f"sb_c{i:04d}", "scene_id": None, "caption": f"{caption} {i}", "image": image or {"kind": "none"}, "origin": "founder", **k}


def shot(i, subject="Hands", **k):
    return {"id": f"sh_h{i:04d}", "scene_id": None, "framing": "", "movement": "", "subject": f"{subject} {i}", "duration_s": 2, "assets": "", "notes": "", "origin": "founder", **k}


def task(i, deps=(), title="Task", **k):
    return {"id": f"tk_t{i:04d}", "title": f"{title} {i}", "date": None, "depends_on": [f"tk_t{d:04d}" for d in deps], "footage": [], "done": False, "origin": "founder", **k}


def content(scenes=(), cards=(), shots=(), tasks=(), fields=None, refs=()):
    ct = planning.empty_content()
    ct["script"]["scenes"], ct["storyboard"]["cards"], ct["shot_list"]["shots"], ct["schedule"]["tasks"] = list(scenes), list(cards), list(shots), list(tasks)
    for f, val in (fields or {}).items():
        ct["treatment"]["fields"][f] = val if isinstance(val, dict) else {"text": val, "source": None}
    ct["treatment"]["references"] = list(refs)
    return ct


class Base(T3.Base):  # helpers of T3.Links borrowed, its tests not inherited
    direction, save_dir = T3.Links.direction, T3.Links.save_dir

    def setUp(self):
        super().setUp()
        self.dirs = T3.consultation.Consultation(self.a.store)
        self.V = Versions(self.a.store)

    def put(self, d, ct, deliv=("storyboard",)):
        rev, dv, ct = planning.save_request({"revision": d["revision"], "deliverables": [{"key": k} for k in deliv], "content": ct})
        return self.a.plans.save_draft(self.a.A, self.a.pA, d["id"], rev, dv, ct)

    def draft(self, source="new", p="pA"):
        return self.a.plans.create_draft(self.a.A, getattr(self.a, p), source)

    def h(self, kind, rid=None, p="pA", **k):
        return self.V.history(kind, self.a.A, getattr(self.a, p) if p else None, rid, **k)

    def at(self, kind, address, rid=None, p="pA"):
        return self.V.at(kind, self.a.A, getattr(self.a, p) if p else None, rid, address)

    def cmp(self, kind, x, y, rid=None, p="pA"):
        return self.V.compare(kind, self.a.A, getattr(self.a, p) if p else None, rid, x, y)

    def everything(self, kind, rid=None, p="pA"):
        out, before = [], None
        while True:
            pg = self.h(kind, rid, p, limit=100, before=before)
            out += pg["entries"]
            if pg["next_before"] is None:
                return pg, out
            before = pg["next_before"]


# ---------------------------------------------------------------- V1, D1, V2
class History(Base):
    def test_v1_d1_repeated_revision_numbers(self):
        a = self.a
        d = self.draft()
        d = self.put(d, content(scenes=[scene(1)]))
        d = self.put(d, content(scenes=[scene(1), scene(2)]))  # revision 3
        d = a.plans.approve(a.A, a.pA, d["id"], d["revision"])  # event at revision 3
        d2 = self.draft(d["id"])
        d2 = self.put(d2, content(scenes=[scene(3)]))
        a.plans.approve(a.A, a.pA, d2["id"], d2["revision"])  # plan 1 superseded: another event at its revision 3
        d3 = self.draft(d2["id"])
        a.plans.discard(a.A, a.pA, d3["id"], d3["revision"])  # event at revision 1 of plan 3
        rows = a.q("SELECT id, plan_id, revision FROM plan_revisions ORDER BY id")
        pg, entries = self.everything("plan")
        self.assertEqual(sorted((e["record"]["id"], e["revision"]) for e in entries), sorted({(r[1], r[2]) for r in rows}))
        evs = [ev for e in entries for ev in e["events"]]
        self.assertEqual(sorted(ev["address"] for ev in evs), sorted(f"plan:{r[1]}#e{r[0]}" for r in rows))
        self.assertEqual(len({ev["address"] for ev in evs}), len(rows))
        r3 = next(e for e in entries if e["record"]["id"] == d["id"] and e["revision"] == 3)
        self.assertEqual([x["action"] for x in r3["events"]], ["saved", "approved", "superseded"])
        self.assertEqual([x["status_then"] for x in r3["events"]], ["draft", "approved", "superseded"])
        self.assertEqual(r3["standing_now"], {"record_status": "superseded", "is_latest_of_record": True, "is_current_work": False, "is_approved": False})
        for ev in r3["events"]:  # an event resolves to its own row and to the same content
            x = self.at("plan", ev["address"])
            self.assertEqual((x["event"]["address"], x["address"], x["content"]), (ev["address"], f"plan:{d['id']}@3", self.at("plan", f"plan:{d['id']}@3")["content"]))
        # direction: approved, then promoted, at one revision
        dr = self.direction()
        dr = self.save_dir(dr, {**dr["choices"], "atmosphere": {**dr["choices"]["atmosphere"], "words": ["slow"]}})
        dr = self.dirs.approve(a.A, a.pA, dr["id"], dr["revision"])
        self.dirs.promote(a.A, a.pA, dr["id"], "preference_note", a.store.get_brand(a.A)["version"])
        drows = a.q("SELECT id, direction_id, revision, action FROM direction_revisions ORDER BY id")
        _, dentries = self.everything("direction")
        self.assertEqual(len(dentries), len({(r[1], r[2]) for r in drows}))
        top = next(e for e in dentries if e["revision"] == dr["revision"])
        self.assertEqual([x["action"] for x in top["events"]], ["saved", "approved", "promoted"])
        self.assertEqual(sorted(x["address"] for e in dentries for x in e["events"]), sorted(f"direction:{r[1]}#e{r[0]}" for r in drows))
        # board: revision rows and decisions, each an event once
        m = self.make(text(1, "one"))
        m = self.save(m, items=[text(1, "two")])
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 2})
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "approval_withdrawn", "revision": 2})
        _, bentries = self.everything("board", m["id"])
        self.assertEqual([e["revision"] for e in bentries], [2, 1])
        self.assertEqual([x["action"] for x in bentries[0]["events"]], ["saved", "approved", "approval_withdrawn"])
        dec = a.q("SELECT id FROM moodboard_decisions ORDER BY id")
        self.assertEqual([x["address"] for x in bentries[0]["events"]], [f"board:{m['id']}#r2", f"board:{m['id']}#d{dec[0][0]}", f"board:{m['id']}#d{dec[1][0]}"])
        note("v1_d1_counts.json", {"plan_rows": len(rows), "plan_revisions": len(entries), "direction_rows": len(drows), "direction_revisions": len(dentries), "board_events": sum(len(e["events"]) for e in bentries)})

    def test_v2_pointers_apart(self):
        a = self.a
        seen = {}
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        seen["draft only"] = self.h("plan")["pointers"]
        self.assertEqual(seen["draft only"], {"current_work": f"plan:{d['id']}@2", "approved": None})
        d = a.plans.approve(a.A, a.pA, d["id"], d["revision"])
        seen["approved only"] = self.h("plan")["pointers"]
        self.assertEqual(seen["approved only"], {"current_work": None, "approved": f"plan:{d['id']}@2"})
        d2 = self.put(self.draft(d["id"]), content(scenes=[scene(2)]))
        seen["approved + newer draft"] = self.h("plan")["pointers"]
        self.assertEqual(seen["approved + newer draft"], {"current_work": f"plan:{d2['id']}@2", "approved": f"plan:{d['id']}@2"})
        a.plans.approve(a.A, a.pA, d2["id"], d2["revision"])
        e = self.at("plan", f"plan:{d['id']}@2")["standing_now"]
        self.assertEqual((e["record_status"], e["is_approved"]), ("superseded", False))
        d3 = self.draft(d2["id"])
        a.plans.discard(a.A, a.pA, d3["id"], d3["revision"])
        seen["after discard"] = self.h("plan")["pointers"]
        self.assertEqual(seen["after discard"], {"current_work": None, "approved": f"plan:{d2['id']}@2"})
        self.assertEqual(self.at("plan", f"plan:{d3['id']}@1")["standing_now"]["record_status"], "discarded")
        # boards
        m = self.make(text(1, "one"))
        st = lambda: (self.h("board", m["id"])["pointers"], self.h("board", m["id"])["entries"][0]["standing_now"]["board_state"])  # noqa: E731
        self.assertEqual(st(), ({"current_work": f"board:{m['id']}@1", "approved": None}, "exploring"))
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 1})
        self.assertEqual(st(), ({"current_work": f"board:{m['id']}@1", "approved": f"board:{m['id']}@1"}, "approved"))
        m = self.save(m, items=[text(1, "two")])
        self.assertEqual(st(), ({"current_work": f"board:{m['id']}@2", "approved": f"board:{m['id']}@1"}, "approved_edited_since"))
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "approval_withdrawn", "revision": 1})
        self.assertEqual(st(), ({"current_work": f"board:{m['id']}@2", "approved": None}, "exploring"))
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "set_aside", "revision": 2})
        self.assertEqual(st()[1], "set_aside")
        # direction: approved plus a draft
        dr = self.direction()
        dr = self.dirs.approve(a.A, a.pA, dr["id"], dr["revision"])
        nd = self.dirs.create_draft(a.A, a.pA, "approved")
        self.assertEqual(self.h("direction")["pointers"], {"current_work": f"direction:{nd['id']}@1", "approved": f"direction:{dr['id']}@1"})
        note("v2_pointers.json", seen)


# ---------------------------------------------------------------- V3, V4, D5
class Compare(Base):
    def a_b(self):
        A = content([scene(i) for i in (1, 2, 3, 4)], [card(i) for i in (1, 2, 3, 4)], [shot(i) for i in (1, 2, 3, 4)],
                    [task(1), task(2, [1]), task(3), task(4)], {"key_message": "Clay is slow"})
        B = content([scene(4), scene(2, "Opening"), scene(3, locked=True), scene(5)], [card(4), card(2, "Wide"), card(3, locked=True), card(5)],
                    [shot(4), shot(2, "Wheel"), shot(3, locked=True), shot(5)], [task(4), task(2, [3]), task(3, locked=True), task(5)],
                    {"key_message": "Clay is patient and slow", "objective": {"text": "", "source": None, "locked": True}})
        return A, B

    def test_v3_plan_compare_exact(self):
        a = self.a
        A, B = self.a_b()
        d = self.put(self.draft(), A)  # 2
        d = self.put(d, B, deliv=("storyboard", "shot_list"))  # 3
        dr = self.direction()
        self.dirs.approve(a.A, a.pA, dr["id"], dr["revision"])
        d = a.plans.repin(a.A, a.pA, d["id"], d["revision"])  # 4: pins only
        out = self.cmp("plan", f"plan:{d['id']}@2", f"plan:{d['id']}@4")
        lock = {"locked": {"from": None, "to": True}}
        sec = lambda p, f: {"added": [f"{p}0005"], "removed": [f"{p}0001"], "moved": [f"{p}0004"], "changed": [{"id": f"{p}0002", "fields": [f]}], "marks": [{"id": f"{p}0003", **lock}]}  # noqa: E731
        want = {"sections": {"scenes": sec("sc_s", "title"), "cards": sec("sb_c", "caption"), "shots": sec("sh_h", "subject"), "tasks": sec("tk_t", "depends_on")},
                "treatment": {"key_message": {"text": {"words": [{"op": "=", "n": 2}, {"op": "+", "words": ["patient", "and"]}, {"op": "=", "n": 1}]}},
                              "objective": lock},
                "references": {"added": [], "removed": []},
                "deliverables": {"from": self.at("plan", f"plan:{d['id']}@2")["content"]["deliverables"], "to": self.at("plan", f"plan:{d['id']}@4")["content"]["deliverables"]},
                "sources": ["direction"]}
        self.assertEqual(out["differences"], want)
        self.assertNotEqual(want["deliverables"]["from"], want["deliverables"]["to"])
        same = self.cmp("plan", f"plan:{d['id']}@3", f"plan:{d['id']}@4")["differences"]
        self.assertEqual((same["sources"], same["deliverables"], same["treatment"], [x for s in same["sections"].values() for x in s.values() if x]), (["direction"], None, {}, []))
        note("v3_plan_compare.json", out)

    def test_v3_origin_change(self):
        pv = {"proposal_id": "pp_" + "1" * 16, "op": "op1"}
        A = planning.content(content([scene(1, origin="ai_proposal", provenance=pv)]))
        B = planning.content(content([scene(1, "Changed", origin="ai_proposal_edited", provenance=pv)]))
        snap = lambda ct: {"content": ct, "deliverables": [], "sources": {}}  # noqa: E731
        d = versions.plan_diff(snap(A), snap(B))["sections"]["scenes"]
        self.assertEqual(d, {"added": [], "removed": [], "moved": [], "changed": [{"id": "sc_s0001", "fields": ["title"]}],
                             "marks": [{"id": "sc_s0001", "origin": {"from": "ai_proposal", "to": "ai_proposal_edited"}}]})

    def test_d5_deterministic_and_mirrored(self):
        A, B = self.a_b()
        d = self.put(self.put(self.draft(), A), B)
        x, y = f"plan:{d['id']}@2", f"plan:{d['id']}@3"
        one, two = (json.dumps(self.cmp("plan", x, y), sort_keys=True) for _ in "12")
        self.assertEqual(one, two)
        f, r = self.cmp("plan", x, y)["differences"], self.cmp("plan", y, x)["differences"]
        for k in ("scenes", "cards", "shots", "tasks"):
            self.assertEqual((f["sections"][k]["added"], f["sections"][k]["removed"]), (r["sections"][k]["removed"], r["sections"][k]["added"]))
            self.assertEqual([(m["id"], m["locked"]["from"], m["locked"]["to"]) for m in f["sections"][k]["marks"]],
                             [(m["id"], m["locked"]["to"], m["locked"]["from"]) for m in r["sections"][k]["marks"]])

    def test_v4_direction_compare(self):
        a = self.a
        dr = self.direction()
        ch = dr["choices"]
        ch2 = {**ch, "atmosphere": {**ch["atmosphere"], "words": ["slow", "warm"]}, "composition": {**ch["composition"], "aspect": "9:16"}}
        link = a.reference(a.A, a.pA)
        rev, ch2, _, links = T3.consultation.draft_save({"revision": dr["revision"], "choices": ch2, "note": "after the kiln", "evidence_links": [link]})
        dr2 = self.dirs.save_draft(a.A, a.pA, dr["id"], rev, ch2, "after the kiln", links)
        out = self.cmp("direction", f"direction:{dr['id']}@1", f"direction:{dr['id']}@{dr2['revision']}")["differences"]
        self.assertEqual(out["choices"], ["atmosphere.words", "composition.aspect"])
        self.assertEqual(out["note"], {"words": [{"op": "+", "words": ["after", "the", "kiln"]}]})
        self.assertEqual(out["evidence_links"], {"added": ["/".join((link["asset_id"], link["job_id"], link["ref"]))], "removed": []})

    def test_v4_brand_history(self):
        a, s = self.a, self.a.store
        A = a.A
        s.update_brand(A, 1, {"story": "Made by hand."})  # 2
        s.update_brand(A, 2, {"mission": "Slow clay.", "ws_color": "#112233"})  # 3
        s.update_brand(A, 3, {"ws_icon": "leaf"})  # 4: identity only
        pg, entries = self.everything("brand", p=None)
        self.assertEqual([e["revision"] for e in entries], [4, 3, 2, 1])
        self.assertTrue(all(e["available"] for e in entries))
        self.assertEqual(entries[0]["events"][0]["recorded_creative_change"], False)
        self.assertEqual(entries[3]["events"], [])  # creation is not recorded: nothing is invented
        one, cur = self.at("brand", f"brand:{A}@1", p=None), self.at("brand", f"brand:{A}@4", p=None)
        self.assertEqual((one["content"]["fields"]["story"], one["content"]["fields"]["mission"]), ("", ""))
        self.assertNotIn("current_only", one["content"])
        self.assertFalse(set(one["content"]["fields"]) & set(versions.BRAND_UNVERSIONED))
        self.assertEqual(cur["content"]["current_only"]["ws_icon"], "leaf")
        self.assertEqual(sorted(self.cmp("brand", f"brand:{A}@1", f"brand:{A}@3", p=None)["differences"]["fields"]), ["mission", "story"])
        self.assertEqual(self.cmp("brand", f"brand:{A}@3", f"brand:{A}@4", p=None)["differences"], {"fields": {}})
        # a version step that was never recorded: that version and older are unavailable, never reconstructed
        c = sqlite3.connect(a.root / "cw.sqlite3")
        c.execute("UPDATE brands SET version = version + 1 WHERE id=?", (A,))
        c.commit(), c.close()
        _, entries = self.everything("brand", p=None)
        self.assertEqual([(e["revision"], e["available"]) for e in entries], [(5, True), (4, False), (3, False), (2, False), (1, False)])
        self.assertIsNone(self.at("brand", f"brand:{A}@3", p=None)["content"])
        with self.assertRaisesRegex(Conflict, "history incomplete"):
            self.cmp("brand", f"brand:{A}@5", f"brand:{A}@3", p=None)
        note("v4_brand.json", {"versions": [(e["revision"], e["available"], e["unavailable_reason"]) for e in entries]})


# ---------------------------------------------------------------- V5, D2, D3, D4, D6, D7
class Reading(Base):
    def test_d2_inconsistent_snapshot(self):
        a = self.a
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        c = sqlite3.connect(a.root / "cw.sqlite3")
        r = c.execute("SELECT brand_id, project_id, status, deliverables, sources FROM plan_revisions WHERE plan_id=? AND revision=2", (d["id"],)).fetchone()
        c.execute("INSERT INTO plan_revisions (plan_id, brand_id, project_id, revision, action, status, deliverables, content, sources, detail, created_at)"
                  " VALUES (?,?,?,2,'saved',?,?,?,?,'synthetic',?)", (d["id"], r[0], r[1], r[2], r[3], json.dumps(content(scenes=[scene(9)])), r[4], "2026-01-01T00:00:00.000+00:00"))
        c.commit(), c.close()
        x = self.at("plan", f"plan:{d['id']}@2")
        self.assertTrue(x["inconsistent"])
        self.assertIn("warning", x)
        self.assertEqual(x["content"]["content"]["script"]["scenes"][0]["id"], "sc_s0001")  # the first row, said so
        self.assertEqual(len(self.everything("plan")[1]), 2)
        with self.assertRaisesRegex(Conflict, "inconsistent"):
            self.cmp("plan", f"plan:{d['id']}@1", f"plan:{d['id']}@2")

    def test_d3_addresses(self):
        a = self.a
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        other = self.a.plans.create_draft(a.A, a.pA2, "new")
        m = self.make(text(1, "x"))
        m2 = self.make(text(1, "y"))
        ev = a.q("SELECT id FROM plan_revisions WHERE plan_id=?", other["id"])[0][0]
        bad = [("plan", "", None, v.ValidationError), ("plan", "plan:x", None, v.ValidationError), ("plan", f"direction:{d['id']}@1", None, v.ValidationError),
               ("plan", f"plan:{d['id']}@0", None, v.ValidationError), ("plan", f"plan:{d['id']}#r1", None, v.ValidationError),
               ("plan", f"plan:{d['id']}@9", None, NotFound), ("plan", f"plan:{d['id']}#e999999", None, NotFound),
               ("plan", f"plan:{other['id']}@1", None, NotFound), ("plan", f"plan:{d['id']}#e{ev}", None, NotFound),
               ("board", f"board:{m['id']}@2", m["id"], NotFound), ("board", f"board:{m2['id']}@1", m["id"], NotFound), ("board", f"board:{m['id']}#e1", m["id"], v.ValidationError),
               ("brand", f"brand:{a.B}@1", None, NotFound), ("brand", f"brand:{a.A}@2", None, NotFound)]
        for kind, addr, rid, exc in bad:
            with self.assertRaises(exc, msg=addr):
                self.at(kind, addr, rid, p=None if kind == "brand" else "pA")
        note("d3_addresses.json", {"refused": len(bad)})

    def test_d4_current_permissions(self):
        a = self.a
        im = [self.add(T.flat(60 + i, 36, (i * 20, 9, 9)), name=f"{SECRET}{i}.png") for i in range(3)]
        link = a.reference(a.A, a.pA)
        d = a.plan(a.A, a.pA, [T.up(im[0]["id"]), T.up(im[1]["id"]), T.up(im[2]["id"])])
        ct = d["content"]
        ct["treatment"]["references"] = [link]
        d = self.put(d, ct)
        m = self.make(T.item(1, image_id=im[0]["id"]), text(2, "light"))
        self.save(m, items=[text(2, "light")])
        self.withdraw(im[0]["id"])
        x = a.pics.deletion(a.A, a.pA, im[1]["id"])
        a.pics.delete(a.A, a.pA, im[1]["id"], {"confirm": x["confirm_phrase"], "code": x["code"]})
        self.withdraw_ref(link)
        pa = self.at("plan", f"plan:{d['id']}@{d['revision']}")["permissions_now"]
        st = {i: (u["available"], u["unavailable_reason"]) for i, u in pa["pictures"].items()}
        self.assertEqual(st[im[2]["id"]], (True, None))
        self.assertFalse(st[im[0]["id"]][0])
        self.assertFalse(st[im[1]["id"]][0])
        self.assertEqual(set(pa["pictures"][im[0]["id"]]), {"id", "available", "unavailable_reason", "label"})
        self.assertEqual([r["available"] for r in pa["references"].values()], [False])
        bd = self.at("board", f"board:{m['id']}@1", m["id"])
        self.assertFalse(bd["permissions_now"]["pictures"][im[0]["id"]]["available"])
        outs = [self.at("plan", f"plan:{d['id']}@{d['revision']}"), bd, self.cmp("board", f"board:{m['id']}@1", f"board:{m['id']}@2", m["id"]),
                self.cmp("plan", f"plan:{d['id']}@1", f"plan:{d['id']}@{d['revision']}"), self.h("plan"), self.h("board", m["id"])]
        blob = json.dumps(outs)
        self.assertNotIn(SECRET, blob)
        self.assertNotIn("sha256", blob)
        note("d4_permissions.json", {"pictures": st, "references": [r["unavailable_reason"] for r in pa["references"].values()]})

    def test_d6_bounds(self):
        n0 = versions.matcher_calls
        self.assertIsNone(versions.word_diff(" ".join(["w"] * 2001), " ".join(["x"] * 2000)))
        self.assertEqual(versions.matcher_calls, n0)
        self.assertEqual(versions.text_change(" ".join(["w"] * 2001), " ".join(["x"] * 2000))["words"], None)
        self.assertIsNotNone(versions.word_diff("a b", "a c"))
        self.assertEqual(versions.matcher_calls, n0 + 1)
        self.put(self.draft(), content())
        for k in ({"limit": 0}, {"limit": 101}, {"limit": "x"}, {"before": "abc"}, {"before": "0"}, {"before": "-1"}):
            with self.assertRaises(v.ValidationError, msg=k):
                self.h("plan", **k)
        self.assertEqual(len(self.h("plan", limit="100")["entries"]), 2)

    def test_d7_workspace_board(self):
        m = self.make(text(1, "ws"), p=None)
        self.save(m, p=None, items=[text(1, "ws two")])
        self.assertEqual([e["revision"] for e in self.h("board", m["id"], p=None)["entries"]], [2, 1])
        self.assertEqual(self.cmp("board", f"board:{m['id']}@1", f"board:{m['id']}@2", m["id"], p=None)["differences"]["items"]["changed"], [{"id": "mi_000001", "fields": ["text"]}])
        for fn in (lambda: self.h("board", m["id"]), lambda: self.at("board", f"board:{m['id']}@1", m["id"])):
            with self.assertRaises(NotFound):
                fn()

    def test_v5_read_only(self):
        a = self.a
        d = self.put(self.draft(), content(scenes=[scene(1)]))
        m = self.make(text(1, "x"))
        dr = self.direction()
        before = a.state()
        calls = [lambda: self.h("plan"), lambda: self.at("plan", f"plan:{d['id']}@2"), lambda: self.cmp("plan", f"plan:{d['id']}@1", f"plan:{d['id']}@2"),
                 lambda: self.h("direction"), lambda: self.at("direction", f"direction:{dr['id']}@1"), lambda: self.h("board", m["id"]),
                 lambda: self.at("board", f"board:{m['id']}@1", m["id"]), lambda: self.h("brand", p=None), lambda: self.at("brand", f"brand:{a.A}@1", p=None),
                 lambda: self.at("plan", "plan:bad"), lambda: self.at("plan", f"plan:{d['id']}@7")]
        n = 0
        for fn in calls:
            try:
                fn()
            except (v.ValidationError, NotFound):
                pass
            n += 1
        self.assertEqual(a.state(), before)
        note("v5_module.json", {"calls": n, "database_changed": False})


# ---------------------------------------------------------------- P1, P2
class Performance(Base):
    def big(self, k):
        long = lambda tag: " ".join(f"{tag}{i % 97}" for i in range(560))[:4000]  # noqa: E731
        return content([scene(i, f"S{k if i % 2 else ''}") for i in range(1, 201)], [card(i, f"C{k if i % 3 else ''}") for i in range(1, 201)],
                       [shot(i, f"H{k if i % 5 else ''}") for i in range(1, 201)], [task(i, [i - 1] if i > 1 else [], f"T{k if i % 7 else ''}") for i in range(1, 201)],
                       {f: long(f"{f[:2]}{k}" if j % 2 else f[:2]) for j, f in enumerate(planning.TREATMENT_FIELDS)})

    def test_p1_compare_time(self):
        d = self.put(self.put(self.draft(), self.big(1)), self.big(2))
        times = []
        for _ in range(5):
            t = time.perf_counter()
            out = self.cmp("plan", f"plan:{d['id']}@2", f"plan:{d['id']}@3")
            times.append(round((time.perf_counter() - t) * 1000, 1))
        size = len(json.dumps(out).encode())
        note("p1_compare_time.json", {"ms": times, "limit_ms": 300, "response_bytes": size, "items_per_section": 200})
        self.assertTrue(all(x <= 300 for x in times), times)

    def test_p2_history_pages(self):
        d = self.draft()
        for i in range(119):
            d = self.put(d, content(scenes=[scene(1, f"T{i}")]))
        sizes, seen, before = [], [], None
        for _ in range(5):
            pg = self.h("plan", before=before)
            sizes.append(len(json.dumps(pg).encode()))
            seen += [e["address"] for e in pg["entries"]]
            before = pg["next_before"]
            if before is None:
                break
        self.assertEqual([len(seen), len(set(seen)), pg["total"]], [120, 120, 120])
        self.assertEqual(sizes and len(sizes), 3)
        self.assertEqual(len(self.h("plan", limit=100)["entries"]), 100)
        note("p2_pages.json", {"page_bytes": sizes, "limit_bytes": 256 * 1024, "revisions": 120})
        self.assertTrue(all(x <= 256 * 1024 for x in sizes), sizes)


# ---------------------------------------------------------------- V13, V5 over HTTP
class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = a = T.App().seed()
        cls.server = Server(a.root)
        cls.c = Client(cls.server)
        cls.c.timeout = 30
        cls.c.login()

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls.a.close()

    def test_v13_v5_isolation_and_methods(self):
        a, c = self.a, self.c
        d = a.plan(a.A, a.pA, [{"kind": "none"}])
        dB = a.plan(a.B, a.pB, [{"kind": "none"}])
        d2 = a.plan(a.A, a.pA2, [{"kind": "none"}])
        m = a.boards.create(a.A, a.pA, T.board(text(1, "x")))
        w = a.boards.create(a.A, None, T.board(text(1, "w")))
        P, W = f"/api/brands/{a.A}/projects/{a.pA}/versions", f"/api/brands/{a.A}/versions"
        ok = [f"{P}/plan", f"{P}/plan/at?address=plan:{d['id']}@1", f"{P}/plan/compare?a=plan:{d['id']}@1&b=plan:{d['id']}@2", f"{P}/direction",
              f"{P}/moodboards/{m['id']}", f"{P}/moodboards/{m['id']}/at?address=board:{m['id']}@1", f"{W}/moodboards/{w['id']}", f"{W}/brand", f"{W}/brand/at?address=brand:{a.A}@1"]
        before = a.state()
        for u in ok:
            st, out = c.call("GET", u)
            self.assertEqual(st, 200, (u, out))
        wrong = [f"/api/brands/{a.B}/projects/{a.pA}/versions/plan", f"/api/brands/{a.A}/projects/{a.pB}/versions/plan",
                 f"{P}/plan/at?address=plan:{dB['id']}@1", f"{P}/plan/at?address=plan:{d2['id']}@1", f"{P}/plan/compare?a=plan:{d['id']}@1&b=plan:{d2['id']}@1",
                 f"/api/brands/{a.A}/projects/{a.pA2}/versions/moodboards/{m['id']}", f"/api/brands/{a.B}/projects/{a.pB}/versions/moodboards/{m['id']}",
                 f"{P}/moodboards/{w['id']}", f"/api/brands/{a.B}/versions/moodboards/{w['id']}", f"{W}/moodboards/{m['id']}",
                 f"/api/brands/{a.B}/versions/brand/at?address=brand:{a.A}@1", f"{W}/brand/at?address=brand:{a.B}@1", "/api/brands/br_" + "0" * 16 + "/versions/brand"]
        for u in wrong:
            st, out = c.call("GET", u)
            self.assertEqual(st, 404, (u, out))
        n405 = 0
        for meth in ("POST", "PUT", "DELETE", "PATCH"):
            for u in (f"{P}/plan", f"{P}/plan/at", f"{P}/moodboards/{m['id']}/compare", f"{W}/brand", f"{W}/moodboards/{w['id']}"):
                st, out = c.call(meth, u, {} if meth in ("POST", "PUT") else None)
                self.assertEqual(st, 405, (meth, u, out))
                n405 += 1
        st, _ = c.call("GET", f"{P}/plan?limit=500")
        self.assertEqual(st, 400)
        self.assertEqual(a.state(), before)
        note("v13_v5_http.json", {"ok": len(ok), "not_found": len(wrong), "method_not_allowed": n405, "database_changed": False})


if __name__ == "__main__":
    unittest.main()
