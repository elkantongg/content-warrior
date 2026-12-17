"""F4-D.2R restoration review closeout, server side (docs/F4D2R_ACCEPTANCE.md): reproductions R1, R4, R5 and criteria O1-O7, B1-B5, M1-M6.
Synthetic records and fictional workspaces only. No Resolve, model, network or founder data. Browser criteria U/C: tests/test_f4d2r_browser.py."""
import copy
import json
import sqlite3
import sys
import tracemalloc
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import restore  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.production import shot_digest  # noqa: E402
from cw.store import Conflict  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c3 as T3  # noqa: E402
from tests import test_f4d2 as F  # noqa: E402
from tests.harness import REPO  # noqa: E402

OUT = REPO / "evidence/f4d2r"
scene, card, shot, task, content, ids = F.scene, F.card, F.shot, F.task, F.content, F.ids
SECS = ["scenes", "cards", "shots", "tasks"]
TS = "2026-01-01T00:00:00.000+00:00"


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


class Base(F.Base):
    def raw(self, sql, *args, many=None):
        c = sqlite3.connect(self.a.root / "cw.sqlite3")  # foreign keys off: synthetic dependents without bindings or edit ops
        c.executemany(sql, many) if many is not None else c.execute(sql, args)
        c.commit(), c.close()

    def src_dest(self, src, dest):
        d = self.put(self.draft(), src)
        d2 = self.put(d, dest)
        return d, d2

    @staticmethod
    def bare(ct):
        return {s: [{k: x[k] for k in x if k != "locked"} for x in ct[top][key]] for s, (top, key) in
                {"scenes": ("script", "scenes"), "cards": ("storyboard", "cards"), "shots": ("shot_list", "shots"), "tasks": ("schedule", "tasks")}.items()}


# ---------------------------------------------------------------- R1, O1-O7
class Order(Base):
    def four(self, rev=False, title="Old"):
        sc = [scene(i, title=title) for i in (1, 2, 3)]
        cd = [card(i, caption=title) for i in (1, 2)]
        sh = [shot(i, subject=title) for i in (1, 2)]
        tk = [task(i, title=title) for i in (1, 2)]
        if rev:
            sc, cd, sh, tk = sc[::-1], cd[::-1], sh[::-1], tk[::-1]
        return content(scenes=sc, cards=cd, shots=sh, tasks=tk)

    def test_o1_r1_exact_whole_order(self):
        src = self.four()
        d, d2 = self.src_dest(src, self.four(rev=True, title="New"))
        b = self.body(f"plan:{d['id']}@2", self.dest(d2), {"whole": True}, remove_absent=SECS)
        p = self.pv(b)
        self.go(b)
        now = self.plan_now(d["id"])["content"]
        got = {s: ids(now, s) for s in SECS}
        note("o1_exact_order.json", {"source": {s: ids(src, s) for s in SECS}, "result": got, "moved": {s: p["changes"]["sections"][s]["moved"] for s in SECS}})
        self.assertEqual(got, {s: ids(src, s) for s in SECS})
        self.assertEqual(self.bare(now), self.bare(src))

    def test_o2_r1_order_only_is_a_change(self):
        src = self.four()
        d, d2 = self.src_dest(src, self.four(rev=True))
        b = self.body(f"plan:{d['id']}@2", self.dest(d2), {"whole": True}, remove_absent=SECS)
        try:
            p = self.pv(b)
        except Conflict as e:
            note("o2_order_only.json", {"preview": f"409 {e}"})
            raise
        moved = {s: p["changes"]["sections"][s]["moved"] for s in SECS}
        self.assertTrue(all(moved[s] for s in SECS), moved)
        self.assertEqual(p["order_from_source"], SECS)
        self.go(b)
        now = self.plan_now(d["id"])
        self.assertEqual({s: ids(now["content"], s) for s in SECS}, {s: ids(src, s) for s in SECS})
        with self.assertRaisesRegex(Conflict, "nothing would change"):
            self.pv(self.body(f"plan:{d['id']}@2", self.dest(now), {"whole": True}, remove_absent=SECS))
        note("o2_order_only.json", {"moved": moved, "result": {s: ids(now["content"], s) for s in SECS}})

    def test_o3_restore_order_without_removal(self):
        src = content(scenes=[scene(1), scene(2), scene(3)], cards=[card(1), card(2)])
        dest = content(scenes=[scene(3), scene(1), scene(4), scene(2)], cards=[card(2), card(1)])
        d, d2 = self.src_dest(src, dest)
        b = self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["scenes", "cards"]}, restore_order=["scenes"])
        p = self.pv(b)
        self.go(b)
        now = self.plan_now(d["id"])["content"]
        self.assertEqual(ids(now, "scenes"), ["sc_s0001", "sc_s0004", "sc_s0002", "sc_s0003"])  # 4 kept after its destination neighbour 1
        self.assertEqual(ids(now, "cards"), ["sb_c0002", "sb_c0001"])  # merged in place: destination order
        self.assertEqual(p["order_from_source"], ["scenes"])
        note("o3_restore_order.json", {"scenes": ids(now, "scenes"), "cards": ids(now, "cards")})

    def test_o4_selective_keeps_destination_order(self):
        src = content(scenes=[scene(1, title="Old"), scene(2, title="Old"), scene(3, title="Old")])
        dest = content(scenes=[scene(3), scene(2), scene(5), scene(1)])
        d, d2 = self.src_dest(src, dest)
        b = self.body(f"plan:{d['id']}@2", self.dest(d2), {"items": {"scenes": ["sc_s0001", "sc_s0002"]}})
        self.go(b)
        now = self.plan_now(d["id"])["content"]["script"]["scenes"]
        self.assertEqual([(x["id"], x["title"]) for x in now], [("sc_s0003", "Scene 3"), ("sc_s0002", "Old 2"), ("sc_s0005", "Scene 5"), ("sc_s0001", "Old 1")])
        with self.assertRaisesRegex(v.ValidationError, "restore_order"):
            self.pv(self.body(f"plan:{d['id']}@2", self.dest(self.plan_now(d["id"])), {"items": {"scenes": ["sc_s0001"]}}, restore_order=["scenes"]))

    def test_o5_locked_item_moved_needs_confirmation(self):
        src = content(scenes=[scene(1), scene(2), scene(3)])
        d, d2 = self.src_dest(src, content(scenes=[scene(2), scene(1, locked=True), scene(3)]))
        b = self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["scenes"]}, remove_absent=["scenes"])
        p = self.pv(b)
        self.assertEqual(p["locks"]["moved"], ["scenes:sc_s0001"])
        self.assertEqual(p["locks"]["confirm_needed"], ["scenes:sc_s0001"])
        self.assertFalse(p["can_commit"])
        b2 = {**b, "confirm_locked": ["scenes:sc_s0001"]}
        self.go(b2)
        now = self.plan_now(d["id"])["content"]["script"]["scenes"]
        self.assertEqual([(x["id"], x.get("locked")) for x in now], [("sc_s0001", True), ("sc_s0002", None), ("sc_s0003", None)])
        # a locked item whose predecessors stay the same needs no confirmation
        now = self.plan_now(d["id"])
        self.a.plans.discard(self.a.A, self.a.pA, now["id"], now["revision"])
        e, e2 = self.src_dest(src, content(scenes=[scene(1, locked=True), scene(3), scene(2)]))
        p = self.pv(self.body(f"plan:{e['id']}@2", self.dest(e2), {"sections": ["scenes"]}, remove_absent=["scenes"]))
        self.assertEqual((p["locks"]["moved"], p["locks"]["confirm_needed"], p["can_commit"]), ([], [], True))

    def test_o6_order_bound_by_fingerprint(self):
        src = content(scenes=[scene(1), scene(2)])
        d, d2 = self.src_dest(src, content(scenes=[scene(2), scene(1), scene(3)]))
        with self.assertRaisesRegex(Conflict, "nothing would change"):  # merge in place: the same content, no reorder
            self.pv(self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["scenes"]}))
        ordered = self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["scenes"]}, restore_order=["scenes"])
        p = self.pv(ordered)
        self.assertEqual((p["order_from_source"], p["restore_order"]), (["scenes"], ["scenes"]))
        self.assertTrue(p["changes"]["sections"]["scenes"]["moved"])
        self.assertEqual(p["result"]["content"]["script"]["scenes"][0]["id"], "sc_s0001")  # source order; scene 3 after its destination neighbour 1
        d2 = self.put(d2, content(scenes=[scene(2), scene(1, title="Edited"), scene(3)]))
        plain = self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["scenes"]})
        ordered = {**plain, "restore_order": ["scenes"]}
        other = self.pv(plain)  # a change without the reorder
        with self.assertRaisesRegex(Conflict, "stale"):
            self.go(ordered, fp=other["fingerprint"])

    def test_o7_reorder_still_validated(self):
        src = content(shots=[shot(1), shot(2)], tasks=[task(1)])
        dest = content(shots=[shot(3), shot(2), shot(1)], tasks=[task(1, footage=["sh_h0003"])])
        d, d2 = self.src_dest(src, dest)
        p = self.pv(self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["shots"]}, remove_absent=["shots"]))
        self.assertEqual([(x["kind"], x["key"]) for x in p["blockers"]], [("removal_breaks_reference", "tasks:tk_t0001")])


# ---------------------------------------------------------------- R4, B1-B5
class Bounds(Base):
    def turns(self, n, start=0):
        a = self.a
        self.raw("INSERT OR IGNORE INTO conversations (id, brand_id, project_id, title, created_at, updated_at) VALUES ('cv_0000000000000001',?,?,'Talk',?,?)", a.A, a.pA, TS, TS)
        self.raw("INSERT INTO bridge_turns (id, brand_id, conversation_id, user_message_id, revision, package, package_sha256, created_at)"
                 " VALUES (?,?,'cv_0000000000000001','ms_0000000000000001','0123456789abcdef','p',?,?)",
                 many=[(f"bt_{i:016x}", a.A, "0" * 64, f"2026-01-01T00:00:{i // 1000:02d}.{i % 1000:03d}+00:00") for i in range(start, start + n)])

    def plan_pair(self):
        return self.src_dest(content(scenes=[scene(1, title="Old")]), content(scenes=[scene(1)]))

    def sizes(self, b):
        seen = []
        real = restore._sha

        def spy(x):
            if isinstance(x, dict) and "impact" in x:
                seen.append(len(restore._canon(x)))
            return real(x)
        restore._sha = spy
        try:
            p = self.pv(b)
        finally:
            restore._sha = real
        return p, max(seen)

    def peak(self, b):
        tracemalloc.start()
        try:
            self.pv(b)
            return tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    def test_b1_b5_r4_fingerprint_input_and_retained_data(self):
        d, d2 = self.plan_pair()
        b = self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["scenes"]})
        self.turns(200)
        p200, s200 = self.sizes(b)
        m200 = self.peak(b)
        self.turns(4800, start=200)
        p5k, s5k = self.sizes(b)
        m5k = self.peak(b)
        t = p5k["impact"]["open_bridge_turns"]
        res = {"fingerprint_input_bytes": {"200": s200, "5000": s5k}, "peak_traced_bytes": {"200": m200, "5000": m5k},
               "shown": len(t["shown"]), "total": t["total"]}
        note("b1_b5_bounds.json", res)
        self.assertEqual((len(t["shown"]), t["total"]), (200, 5000))
        self.assertLessEqual(abs(s5k - s200), 0.01 * s200, res)
        self.assertLess(m5k, 1.5 * m200, res)

    def test_b2_b4_change_past_shown_entries(self):
        d, d2 = self.plan_pair()
        b = self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["scenes"]})
        self.turns(5000)
        p = self.pv(b)
        self.assertEqual(self.pv(b)["fingerprint"], p["fingerprint"])  # B4
        self.assertEqual(self.pv(b)["impact"]["open_bridge_turns"]["shown"], p["impact"]["open_bridge_turns"]["shown"])
        self.raw("UPDATE bridge_turns SET status='answered', answered_at=?, reply_message_id='ms_0000000000000002' WHERE id=?", TS, f"bt_{4000:016x}")
        self.turns(1, start=9000)
        self.assertEqual(self.pv(b)["impact"]["open_bridge_turns"]["total"], 5000)
        before = self.dump()
        with self.assertRaisesRegex(Conflict, "stale"):
            self.go(b, fp=p["fingerprint"])
        self.assertEqual(self.dump(), before)

    def test_b3_scan_limit_refuses(self):
        d, d2 = self.plan_pair()
        b = self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["scenes"]})
        self.turns(60)
        fp = self.pv(b)["fingerprint"]
        real = getattr(restore, "IMPACT_SCAN_MAX", None)
        restore.IMPACT_SCAN_MAX = 50
        try:
            before = self.dump()
            with self.assertRaisesRegex(Conflict, "open_bridge_turns.*50") as e:
                self.pv(b)
            with self.assertRaisesRegex(Conflict, "50"):
                self.go(b, fp=fp)
            self.assertEqual(self.dump(), before)
        finally:
            if real is None:
                del restore.IMPACT_SCAN_MAX
            else:
                restore.IMPACT_SCAN_MAX = real
        note("b3_scan_limit.json", {"refusal": str(e.exception)})


# ---------------------------------------------------------------- R5a, M1, M2
class Permissions(Base):
    def test_m1_r5a_grandfathered_picture_bound(self):
        a = self.a
        x = self.add(T.flat(64, 36, (9, 9, 9)))
        d, d2 = self.src_dest(content(cards=[card(1, caption="Old", image=T.up(x["id"]))]), content(cards=[card(1, caption="New", image=T.up(x["id"]))]))
        b = self.body(f"plan:{d['id']}@2", self.dest(d2), {"items": {"cards": ["sb_c0001"]}})
        p = self.pv(b)
        T3.Base.withdraw(self, x["id"])
        after = self.pv(b)
        res = {"before": p.get("permissions"), "after": after.get("permissions")}
        before = self.dump()
        try:
            with self.assertRaisesRegex(Conflict, "stale"):
                self.go(b, fp=p["fingerprint"])
            self.assertEqual(self.dump(), before)
        finally:
            res["committed_with_old_preview"] = self.dump() != before
            note("m1_grandfathered.json", res)
        self.go(b)  # a fresh preview: still kept by the existing rule (grandfathered)
        self.assertEqual(self.plan_now(d["id"])["content"]["storyboard"]["cards"][0]["image"], T.up(x["id"]))
        self.assertIn("kept", json.dumps(after["permissions"]))

    def test_m2_new_picture_withdrawn_still_stale(self):
        x = self.add(T.flat(64, 36, (90, 9, 9)))
        d, d2 = self.src_dest(content(cards=[card(1, caption="Old", image=T.up(x["id"]))]), content(cards=[card(1)]))
        b = self.body(f"plan:{d['id']}@2", self.dest(d2), {"items": {"cards": ["sb_c0001"]}})
        p = self.pv(b)
        self.assertEqual([y["decision"] for y in p["permissions"]], ["usable"])
        T3.Base.withdraw(self, x["id"])
        with self.assertRaisesRegex(Conflict, "stale"):
            self.go(b, fp=p["fingerprint"])


# ---------------------------------------------------------------- R5b, R5c, M3-M6
class ImpactStates(Base):
    def link_footage(self, lid, plan_id, shot_id, dg):
        self.raw("INSERT INTO footage_links (id, binding_id, brand_id, project_id, plan_id, shot_id, shot_digest, asset_id, src_in, src_out, created_at)"
                 " VALUES (?,'eb_0000000000000001',?,?,?,?,?,'as_0000000000000001',0,10,?)", lid, self.a.A, self.a.pA, plan_id, shot_id, dg, TS)

    def test_m3_r5b_new_draft_over_approved(self):
        a = self.a
        d1 = self.put(self.draft(), content(shots=[shot(1, subject="Old")]))
        d1 = a.plans.approve(a.A, a.pA, d1["id"], d1["revision"])
        d2 = self.put(self.draft(d1["id"]), content(shots=[shot(1, subject="New")]))
        d2 = a.plans.approve(a.A, a.pA, d2["id"], d2["revision"])
        self.link_footage("fl_0000000000000001", d2["id"], "sh_h0001", shot_digest(shot(1, subject="New")))
        p = self.pv(self.body(f"plan:{d1['id']}@2", {"draft": None}, {"sections": ["shots"]}))
        f = p["impact"]["footage_links"]
        note("m3_new_draft_footage.json", f)
        self.assertEqual(f["total"], 0, f)
        self.assertIn("approved plan", p["impact"]["footage_note"])

    def test_m4_m5_m6_states(self):
        a = self.a
        src = content(shots=[shot(1, subject="Old"), shot(2, subject="Old")])
        d, d2 = self.src_dest(src, content(shots=[shot(1), shot(2)]))
        self.link_footage("fl_0000000000000001", d["id"], "sh_h0001", shot_digest(shot(1)))   # matches now; stale after
        self.link_footage("fl_0000000000000002", d["id"], "sh_h0002", "0" * 64)               # stale before and after
        m = a.boards.create(a.A, a.pA, T.board(T3.text(1, "x")))
        L = T3.moodlinks.Links(a.store)
        L.create(a.A, a.pA, {"board": m["id"], "revision": 1, "target": {"kind": "shot", "id": d["id"], "item": "sh_h0001"}})
        L.create(a.A, a.pA, {"board": m["id"], "revision": 1, "target": {"kind": "shot", "id": d["id"], "item": "sh_h0002"}})
        d2 = self.put(self.plan_now(d["id"]), content(shots=[shot(1), shot(2, subject="Changed")]))  # link 2 now target_changed
        self.raw("INSERT INTO production_assemblies (id, binding_id, brand_id, project_id, plan_id, plan_number, plan_revision, timeline, op_id, segments, gaps, preview_digest, created_at)"
                 " VALUES ('pa_0000000000000001','eb_0000000000000001',?,?,?,1,2,'T','eo_0000000000000001','[]','[]',?,?)", a.A, a.pA, d["id"], "0" * 64, TS)
        p = self.pv(self.body(f"plan:{d['id']}@2", self.dest(d2), {"sections": ["shots"]}))
        i = p["impact"]
        note("m4_m5_m6_states.json", i)
        fl = {x["link"]: x for x in i["footage_links"]["shown"]}
        self.assertEqual((fl["fl_0000000000000001"]["state_before"], fl["fl_0000000000000001"]["state_after"], fl["fl_0000000000000001"]["state_changes"]), ("matches", "stale", True))
        self.assertEqual((fl["fl_0000000000000002"]["state_before"], fl["fl_0000000000000002"]["state_after"], fl["fl_0000000000000002"]["state_changes"]), ("stale", "stale", False))
        self.assertEqual(i["footage_links"]["state_changes_total"], 1)
        ml = {x["target"]: x for x in i["moodboard_links"]["shown"]}
        self.assertEqual((ml["shot:sh_h0001"]["state_before"], ml["shot:sh_h0001"]["state_after"], ml["shot:sh_h0001"]["state_changes"]), ("current", "target_changed", True))
        self.assertEqual((ml["shot:sh_h0002"]["state_before"], ml["shot:sh_h0002"]["state_after"], ml["shot:sh_h0002"]["state_changes"]), ("target_changed", "target_changed", False))
        self.assertEqual(i["moodboard_links"]["state_changes_total"], 1)
        self.assertEqual([(x["assembly"], x["state_changes"]) for x in i["assemblies"]["shown"]], [("pa_0000000000000001", False)])
        self.assertIn("unchanged", i["assemblies"]["shown"][0]["after"])

    def test_m5_target_gone(self):
        a = self.a
        d, d2 = self.src_dest(content(shots=[shot(1, subject="Old")]), content(shots=[shot(1), shot(3)]))
        m = a.boards.create(a.A, a.pA, T.board(T3.text(1, "x")))
        T3.moodlinks.Links(a.store).create(a.A, a.pA, {"board": m["id"], "revision": 1, "target": {"kind": "shot", "id": d["id"], "item": "sh_h0003"}})
        i = self.pv(self.body(f"plan:{d['id']}@2", self.dest(self.plan_now(d["id"])), {"sections": ["shots"]}, remove_absent=["shots"]))["impact"]
        x = i["moodboard_links"]["shown"][0]
        self.assertEqual((x["target"], x["state_before"], x["state_after"], x["state_changes"]), ("shot:sh_h0003", "current", "target_gone", True))

if __name__ == "__main__":
    unittest.main()
