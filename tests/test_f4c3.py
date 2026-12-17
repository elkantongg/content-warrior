"""F4-C.3 server side: closeout X1-X5, M21-M26, Y1-Y12 (docs/F4C3_ACCEPTANCE.md). Synthetic pictures, synthetic clips and fictional workspaces only.
The pages are tested in tests/test_f4c3_browser.py. Processes: ffmpeg, ffprobe (clip inspection) and the app's own server. No Resolve, model or network."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import capabilities, consultation, conversations, footage, media, moodlinks, pictures as P, planning, proposals, stills  # noqa: E402
from cw import store as SM  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.overview import Overview  # noqa: E402
from cw.store import Conflict, NotFound, Store  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c2 as T2  # noqa: E402
from tests.harness import REPO, Client, Server  # noqa: E402

OUT = REPO / "evidence/f4c3"
text, colour = T2.text, T2.colour


STAND_INS = set()  # full paths of programs a test puts in the place of ffmpeg on purpose


def setUpModule():
    T.STARTED.clear()
    subprocess.Popen = T.Recorder


def tearDownModule():
    subprocess.Popen = T._popen
    kinds = {}
    for a in T.STARTED:
        n = Path(a[0]).name
        k = "stand-in for ffmpeg (sleep)" if a[0] in STAND_INS else n if n in ("ffmpeg", "ffprobe") else "server" if a[1:3] == ["-m", "cw"] else " ".join(a[:3])
        kinds[k] = kinds.get(k, 0) + 1
    note("m27_processes.json", kinds)
    if set(kinds) - {"ffmpeg", "ffprobe", "server", "stand-in for ffmpeg (sleep)"}:
        raise AssertionError(f"M27: other processes were started: {kinds}")


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True))


class Base(T2.Base):
    def withdraw(self, iid):
        return self.a.allow(self.a.A, self.a.pA, iid, state="withdrawn")

    def withdraw_ref(self, link):
        a = self.a
        sha = a.q("SELECT sha256 FROM assets WHERE id=?", link["asset_id"])[0][0]
        P.add_source(a.store, a.A, sha, {"base": 0, "state": "withdrawn"})

    def again(self, m, items, exc=None, rx=None, **k):
        if exc:
            return self.same(lambda: self.save(m, items=items, **k), exc, rx)
        return self.save(m, items=items, **k)


# ---------------------------------------------------------------- closeout
class Closeout(Base):
    def test_x1_restore_names_removed_locks(self):
        a = self.a
        m1 = self.make(text(1, "same words"), text(2, "also the same"), text(3, "free"), language={"lighting": {"text": "low"}, "colour": {"text": "clay"}})
        I = m1["content"]["items"]
        m2 = self.save(m1, items=[{**I[0], "locked": True}, {**I[1], "locked": True}, I[2]], language={"lighting": {"text": "low", "locked": True}, "colour": {"text": "clay"}})
        m3 = self.save(m2, items=[{**I[0], "locked": True}, {**I[1], "locked": True}, {**I[2], "reason": "new"}])
        go = lambda ids=None, frm=1: a.boards.restore(a.A, a.pA, m1["id"], {"revision": 3, "from": frm, **({"confirm_locked": ids} if ids is not None else {})})  # noqa: E731
        e = self.same(go, Conflict, "locked")
        self.assertEqual([(x["part"], x["id"], x["change"]) for x in e.data["locked_changes"]], [("language", "lighting", "unlocked"), ("item", "mi_000001", "unlocked"), ("item", "mi_000002", "unlocked")])
        for ids in ([], ["lighting"], ["lighting", "mi_000001"], ["lighting", "mi_000001", "mi_000002", "mi_000003"]):
            self.same(lambda: go(ids), Conflict)
        out = go(["mi_000002", "mi_000001", "lighting"])
        self.assertEqual((out["revision"], out["content"]), (4, m1["content"]))
        self.assertIn("mi_000001", out["detail"])
        # revision 2 holds the same locks: nothing to confirm
        m5 = a.boards.restore(a.A, a.pA, m1["id"], {"revision": 4, "from": 3})
        self.assertEqual(a.boards.restore(a.A, a.pA, m1["id"], {"revision": 5, "from": 2})["revision"], 6)
        self.assertEqual(m5["content"], m3["content"])
        # unlocking through a normal save stays possible
        cur = a.boards.get(a.A, a.pA, m1["id"])
        free = self.save(cur, items=[{k: x for k, x in it.items() if k != "locked"} for it in cur["content"]["items"]])
        self.assertFalse(any(it.get("locked") for it in free["content"]["items"]))
        m8 = self.save(free, items=[{**free["content"]["items"][0], "text": "other words", "locked": True}, free["content"]["items"][2], text(4, "late", locked=True)])
        e = self.same(lambda: a.boards.restore(a.A, a.pA, m1["id"], {"revision": m8["revision"], "from": 1}), Conflict)
        self.assertEqual({x["id"]: x["change"] for x in e.data["locked_changes"]}, {"mi_000001": "changed", "mi_000004": "removed", "lighting": "unlocked"})

    def test_x3_new_placements_after_withdrawal(self):
        a = self.a
        x, y = self.add(T.flat(64, 36, (9, 9, 9)))["id"], self.add(T.flat(64, 36, (99, 9, 9)))["id"]
        L = a.reference(a.A, a.pA)
        S = {**L, "ref": "sh_1"}
        ms, pk = colour("#B5533C", "measured", link=S), colour("#101010", "picked", image_id=x, x=0.5, y=0.5)
        other = self.make(T.item(1, "palette", colours=[ms]), T.item(2, "palette", colours=[pk]), T.item(3, "frame", link=L), T.item(4, image_id=x), text(5, "words"))
        m = self.make(T.item(11, image_id=x), T.item(12, image_id=y), T.item(13, "frame", link=L), T.item(14, "palette", colours=[ms]), T.item(15, "palette", colours=[pk]), T.item(16, "palette", colours=[colour("#222222")]))
        gone = self.save(m, items=m["content"]["items"][1:])
        m = self.save(gone, items=m["content"]["items"])
        self.withdraw(x)
        self.withdraw_ref(L)
        I = m["content"]["items"]
        res = {}
        for name, items in {
            "same picture as a second item": I + [T.item(21, image_id=x)],
            "another item changes to the picture": [I[0], {**I[1], "image_id": x}] + I[2:],
            "same picture as source of another picked colour": I[:5] + [{**I[5], "colours": I[5]["colours"] + [colour("#303030", "picked", image_id=x, x=0.1, y=0.1)]}],
            "a picked colour again in its own palette": I[:4] + [{**I[4], "colours": [pk, pk]}] + I[5:],
            "same frame again": I + [T.item(22, "frame", link=L)],
            "same measured colour in another palette": I[:5] + [{**I[5], "colours": I[5]["colours"] + [ms]}],
            "same measured colour twice in its own palette": I[:3] + [{**I[3], "colours": [ms, ms]}] + I[4:],
            "same measured colour in a new palette": I + [T.item(23, "palette", colours=[ms])],
        }.items():
            before = a.state()
            try:
                self.save(m, items=items)
                res[name] = "accepted"
                m = a.boards.restore(a.A, a.pA, m["id"], {"revision": a.boards.get(a.A, a.pA, m["id"])["revision"], "from": m["revision"]})
            except Conflict as e:
                res[name] = "refused" if a.state() == before and "withdrawn" in str(e) else f"refused, but: {e}"
        for name, ids in {"copying a palette with a measured colour": ["mi_000001"], "copying a palette with a picked colour": ["mi_000002"], "copying a frame": ["mi_000003"], "copying a picture": ["mi_000004"]}.items():
            before, t = a.state(), a.boards.get(a.A, a.pA, m["id"])
            try:
                a.boards.combine(a.A, a.pA, m["id"], {"revision": t["revision"], "from": {"board": other["id"], "revision": 1}, "items": ids})
                res[name] = "accepted"
            except Conflict as e:
                res[name] = "refused" if a.state() == before and "withdrawn" in str(e) else f"refused, but: {e}"
        note("x3_new_placements.json", res)
        self.assertEqual({k: x for k, x in res.items() if x != "refused"}, {})
        # a removed item is brought back
        m = a.boards.get(a.A, a.pA, m["id"])
        less = self.save(m, items=I[1:2] + I[5:])
        for i in (0, 2, 3, 4):
            self.again(less, less["content"]["items"] + [I[i]], Conflict, "withdrawn")

    def test_x3_placeholders_stay(self):
        a = self.a
        x = self.add(T.flat(64, 36, (9, 9, 9)))["id"]
        L = a.reference(a.A, a.pA)
        ms, pk = colour("#B5533C", "measured", link={**L, "ref": "sh_1"}), colour("#101010", "picked", image_id=x, x=0.5, y=0.5)
        m = self.make(T.item(1, image_id=x, reason="side light"), T.item(2, "frame", link=L), T.item(3, "palette", colours=[ms, pk]))
        first = m["content"]
        self.withdraw(x)
        self.withdraw_ref(L)
        I = m["content"]["items"]
        m = self.save(m, items=[I[2], {**I[0], "reason": "still the light"}, {**I[1], "size": "L"}, text(4, "new")])
        m = self.save(m, items=[{**m["content"]["items"][0], "colours": [{**pk, "name": "kept"}, {**ms, "name": "clay"}]}] + m["content"]["items"][1:])
        back = a.boards.restore(a.A, a.pA, m["id"], {"revision": m["revision"], "from": 1})
        self.assertEqual(back["content"], first)
        dup = a.boards.duplicate(a.A, a.pA, m["id"], {"revision": back["revision"]})
        for b in (back, dup):
            self.assertEqual((b["images"][x]["available"], b["references"][L["asset_id"]]["available"]), (False, False))
        self.assertEqual(self.save(dup, title="Goes on")["revision"], 2)
        self.same(lambda: self.save(a.boards.get(a.A, a.pA, dup["id"]), items=dup["content"]["items"] + [T.item(9, image_id=x)]), Conflict, "withdrawn")
        # a colour of an earlier brand version may be renamed but not placed again
        old = colour("#B5533C", "brand", version=1)
        m = self.make(T.item(1, "palette", colours=[old]))
        a.store.update_brand(a.A, 1, {"palette": []})
        m = self.save(m, items=[{**m["content"]["items"][0], "colours": [{**old, "name": "former clay"}]}])
        self.again(m, m["content"]["items"] + [T.item(2, "palette", colours=[old])], v.ValidationError, "brand record")

    def test_x3_into_a_project(self):
        a = self.a
        x = self.add(T.flat(64, 36, (9, 9, 9)), p=None)["id"]
        m = self.make(T.item(1, "palette", colours=[colour("#101010", "picked", image_id=x, x=0.5, y=0.5)]), p=None)
        a.allow(a.A, None, x, state="withdrawn")
        self.same(lambda: a.boards.duplicate(a.A, None, m["id"], {"revision": 1, "project_id": a.pA}), Conflict, "withdrawn")
        self.assertEqual(a.boards.duplicate(a.A, None, m["id"], {"revision": 1})["images"][x]["available"], False)

    def test_x4_origin_survives_removal(self):
        a = self.a
        src = self.make(text(1, "one"), text(2, "two"))
        m = self.make(text(9, "own"))
        m = a.boards.combine(a.A, a.pA, m["id"], {"revision": 1, "from": {"board": src["id"], "revision": 1}, "items": ["mi_000001"]})
        own, got = m["content"]["items"]
        bare = {k: x for k, x in got.items() if k != "copied_from"}
        less = self.save(m, items=[own])
        for n in range(2):
            self.again(less, [own, bare], v.ValidationError, "copied")
            self.again(less, [own, {**bare, "text": "rewritten"}], v.ValidationError, "copied")
            self.again(less, [own, {**got, "copied_from": {**got["copied_from"], "item": "mi_000002"}}], v.ValidationError, "copied")
            less = self.save(less, title=f"later {n}")
        # kept as an alternative: the same rule for the history of the board it comes from
        alt = lambda items: a.boards.create(a.A, a.pA, {"content": {"title": "Mine", "items": items}, "from": {"board": m["id"], "revision": less["revision"]}})  # noqa: E731
        self.same(lambda: alt([own, bare]), v.ValidationError, "copied")
        self.assertEqual(alt([own, got])["content"]["items"][1]["copied_from"], got["copied_from"])
        self.assertEqual(self.save(less, items=[own, got])["content"]["items"][1]["copied_from"], got["copied_from"])
        # a new item with a new id is simply new
        self.assertEqual(self.save(a.boards.get(a.A, a.pA, m["id"]), items=[own, got, {**bare, "id": "mi_00000n"}])["content"]["items"][2].get("copied_from"), None)

# ---------------------------------------------------------------- links
class NoRuntime:
    """No model is configured; anything else asked of it would fail."""
    def status(self, b):
        return {"state": "not_configured"}


class Links(Base):
    def setUp(self):
        super().setUp()
        self.L = moodlinks.Links(self.a.store)
        self.dirs = consultation.Consultation(self.a.store)

    def link(self, m, kind, tid, item="", p="pA", rev=None, **k):
        a = self.a
        t = {"kind": kind, "id": tid, **({"item": item} if item else {})}
        return self.L.create(a.A, getattr(a, p) if p else None, {"board": m["id"], "revision": rev or m["current_revision"], "target": t, **k})

    def states(self, lid, p="pA", **k):
        a = self.a
        return next(x for x in self.L.list(a.A, getattr(a, p) if p else None, **k) if x["id"] == lid)["states"]

    def plan(self):
        a = self.a
        d = a.plan(a.A, a.pA, [{"kind": "none"}])
        ct = d["content"]
        ct["shot_list"]["shots"] = [{"id": "sh_one001", "scene_id": None, "framing": "Wide", "movement": "Static", "subject": "Hands", "duration_s": 2, "assets": "", "notes": "", "origin": "founder"}]
        ct["treatment"]["fields"]["visual_direction"] = {"text": "Quiet light", "source": None}
        return self.save_plan(d, ct)

    def save_plan(self, d, ct):
        rev, dv, ct = planning.save_request({"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": ct})
        return self.a.plans.save_draft(self.a.A, self.a.pA, d["id"], rev, dv, ct)

    def direction(self):
        return self.dirs.create_draft(self.a.A, self.a.pA, "brand_records")

    def save_dir(self, d, ch):
        rev, ch, note_, links = consultation.draft_save({"revision": d["revision"], "choices": ch})
        return self.dirs.save_draft(self.a.A, self.a.pA, d["id"], rev, ch, note_, links)

    def conversation(self, p="pA"):
        a = self.a
        return conversations.Conversations(a.store, NoRuntime()).create(a.A, conversations.create_body({"project_id": getattr(a, p)} if p else {}))["id"]

    def test_m24_every_state_and_nothing_changes(self):
        a, seen = self.a, {}
        x = self.add(T.flat(64, 36, (9, 9, 9)))["id"]
        m = self.make(T.item(1, image_id=x), text(2, "low light"))
        d = self.direction()
        d = self.dirs.approve(a.A, a.pA, d["id"], d["revision"])
        pl = self.plan()
        rows = lambda: (a.q("SELECT * FROM directions"), a.q("SELECT * FROM direction_revisions"), a.q("SELECT * FROM plans"), a.q("SELECT * FROM plan_revisions"),  # noqa: E731
                        a.q("SELECT * FROM moodboards"), a.q("SELECT * FROM moodboard_revisions"))
        before = rows()
        ld, lf = self.link(m, "direction", d["id"]), self.link(m, "treatment_field", pl["id"], "visual_direction")
        lc, ls = self.link(m, "card", pl["id"], "sb_card000"), self.link(m, "shot", pl["id"], "sh_one001", note="the hands")
        self.assertEqual(rows(), before)
        self.assertEqual({tuple(q["states"]) for q in (ld, lf, lc, ls)}, {("current",)})
        seen["current"] = ld["state_labels"]
        self.assertEqual([q["target"]["label"] for q in (ld, lf, lc, ls)], ["Direction 1", f"Plan {pl['number']}, treatment: Visual direction", f"Plan {pl['number']}, card 1", f"Plan {pl['number']}, shot 1"])
        # board changed since
        m2 = self.save(m, intent="now with words")
        self.assertEqual({tuple(self.states(q["id"])) for q in (ld, lf, lc, ls)}, {("board_changed",)})
        q = self.L.get(a.A, a.pA, ls["id"])
        self.assertEqual((q["board"]["revision"], q["board"]["current_revision"], q["production"]), (1, 2, {"revision": 1, "approved": False, "standing": "exploring", "label": "revision 1, exploring", "latest_approved": None}))
        # target changed since: each kind on its own
        ct = pl["content"]
        ct["shot_list"]["shots"][0]["subject"] = "Hands and clay"
        pl = self.save_plan(pl, ct)
        self.assertEqual([self.states(q["id"]) for q in (lf, lc, ls)], [["board_changed"], ["board_changed"], ["board_changed", "target_changed"]])
        ct["shot_list"]["shots"][0]["notes"] = "a note is not the shot"
        ct["storyboard"]["cards"][0]["caption"] = "New"
        ct["treatment"]["fields"]["visual_direction"]["text"] = "Hard light"
        pl = self.save_plan(pl, ct)
        self.assertEqual([self.states(q["id"])[-1] for q in (lf, lc, ls)], ["target_changed"] * 3)
        # a plan with linked parts is approved as before, and the next version still shows the links
        pl = a.plans.approve(a.A, a.pA, pl["id"], pl["revision"])
        self.assertEqual((pl["status"], a.plans.staleness(pl["sources"], pl["sources"])), ("approved", []))
        n = a.plans.create_draft(a.A, a.pA, pl["id"])
        self.assertEqual({q["target"]["label_now"] for q in self.L.list(a.A, a.pA) if q["target"]["kind"] == "shot"}, {f"Plan {n['number']}, shot 1"})
        ct = n["content"]
        ct["shot_list"]["shots"] = []
        n = self.save_plan(n, ct)
        self.assertEqual(self.states(ls["id"]), ["board_changed", "target_gone"])
        self.assertEqual(self.states(ls["id"], plan=pl["id"]), ["board_changed", "target_changed"])
        n = a.plans.approve(a.A, a.pA, n["id"], n["revision"])
        # a newer direction: the old link says superseded, the new one has none
        e = self.dirs.create_draft(a.A, a.pA, "approved")
        self.assertEqual(self.states(ld["id"]), ["board_changed"])
        e = self.dirs.approve(a.A, a.pA, e["id"], e["revision"])
        self.assertEqual(self.states(ld["id"]), ["board_changed", "target_superseded"])
        self.assertEqual(self.L.list(a.A, a.pA, target=e["id"]), [])
        l2 = self.link(m2, "direction", e["id"])
        self.assertEqual(l2["states"], ["current"])
        # a discarded draft is gone
        f = self.dirs.create_draft(a.A, a.pA, "approved")
        l3 = self.link(m2, "direction", f["id"])
        ch = f["choices"]
        ch["composition"]["scale"] = 1.5
        f = self.save_dir(f, ch)
        self.assertEqual(self.states(l3["id"]), ["target_changed"])
        self.dirs.discard(a.A, a.pA, f["id"], f["revision"])
        self.assertIn("target_gone", self.states(l3["id"]))
        # source withdrawn, board set aside
        self.withdraw(x)
        self.assertEqual(self.states(l2["id"]), ["source_withdrawn"])
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "set_aside", "revision": 2})
        self.assertEqual(self.states(l2["id"]), ["board_set_aside", "source_withdrawn"])
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "reopened", "revision": 2})
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 2})
        self.assertEqual(self.L.get(a.A, a.pA, ls["id"])["production"], {"revision": 1, "approved": False, "standing": "exploring", "label": "revision 1, exploring", "latest_approved": 2})  # F4-C final A1
        self.assertEqual(set(moodlinks.STATE_TEXT), {"current", "board_changed", "target_changed", "target_superseded", "target_gone", "board_set_aside", "source_withdrawn"})

    def test_m24_approved_direction_row(self):
        a = self.a
        d = self.direction()
        d = self.dirs.approve(a.A, a.pA, d["id"], d["revision"])
        row = a.q("SELECT * FROM directions WHERE id=?", d["id"])
        m = self.make(text(1, "x"))
        q = self.link(m, "direction", d["id"])
        self.save(m, title="Later")
        self.L.withdraw(a.A, a.pA, q["id"], {})
        self.assertEqual(a.q("SELECT * FROM directions WHERE id=?", d["id"]), row)

    def test_y1_conversation_keeps_its_revision(self):
        a = self.a
        for p in ("pA", None):
            cv = self.conversation(p)
            m = self.make(text(1, "first words"), p=p)
            q = self.link(m, "conversation", cv, p=p)
            m2 = self.save(m, p=p, items=[text(1, "other words")])
            pid = getattr(a, p) if p else None
            self.assertEqual(self.states(q["id"], p=p), ["board_changed"])
            self.assertEqual(a.boards.get(a.A, pid, m["id"], q["board"]["revision"])["content"]["items"][0]["text"], "first words")
            r = self.link(m2, "conversation", cv, p=p, renews=q["id"])
            h = self.L.list(a.A, pid, target=cv)
            self.assertEqual([(x["board"]["revision"], bool(x["withdrawn_at"]), x["withdraw_reason"]) for x in h], [(1, True, "renewed at revision 2"), (2, False, None)])
            self.L.withdraw(a.A, pid, r["id"], {"reason": "not any more"})
            self.assertEqual([x["withdraw_reason"] for x in self.L.list(a.A, pid, target=cv)], ["renewed at revision 2", "not any more"])
            self.assertEqual(self.L.list(a.A, pid), [])

    def test_y3_rules(self):
        a = self.a
        m, w = self.make(text(1, "project")), self.make(text(1, "workspace"), p=None)
        d, pl, cv = self.direction(), self.plan(), self.conversation()
        go = lambda p, body: (lambda: self.L.create(a.A, p, body))  # noqa: E731
        T_ = lambda kind, i, item=None: {"kind": kind, "id": i, **({"item": item} if item else {})}  # noqa: E731
        ok = {"board": m["id"], "revision": 1, "target": T_("direction", d["id"])}
        for p, body, exc in ((a.pA, {**ok, "revision": 2}, NotFound), (a.pA, {**ok, "board": "mb_0123456789abcdef"}, NotFound), (a.pA, {**ok, "target": T_("direction", "cd_0123456789abcdef")}, NotFound),
                             (a.pA, {**ok, "target": T_("shot", pl["id"], "sh_none00")}, NotFound), (a.pA, {**ok, "target": T_("card", pl["id"])}, v.ValidationError), (a.pA, {**ok, "target": T_("direction", d["id"], "x")}, v.ValidationError),
                             (a.pA, {**ok, "target": T_("treatment_field", pl["id"], "nothing")}, NotFound), (a.pA, {**ok, "target": T_("brand", a.A)}, v.ValidationError), (a.pA2, ok, NotFound),
                             (None, ok, NotFound), (None, {**ok, "board": w["id"]}, NotFound), (a.pA2, {**ok, "target": T_("conversation", cv)}, NotFound), (a.pA, {**ok, "states": ["current"]}, v.ValidationError)):
            self.same(go(p, body), exc)
        q = self.L.create(a.A, a.pA, ok)
        self.same(go(a.pA, ok), Conflict, "already linked")
        self.L.create(a.A, a.pA, {**ok, "board": w["id"]})  # a workspace board informs a project record
        self.assertEqual({x["target"]["kind"] for x in self.L.of_board(a.A, None, w["id"])}, {"direction"})
        self.link(m, "shot", pl["id"], "sh_one001")
        self.same(lambda: self.link(m, "shot", pl["id"], "sh_one001"), Conflict, "already linked")
        self.same(lambda: self.link(m, "shot", pl["id"], "sh_one001", renews=q["id"]), Conflict, "renew")
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "set_aside", "revision": 1})
        self.same(lambda: self.link(m, "card", pl["id"], "sb_card000"), Conflict, "set aside")
        for sql in ("UPDATE moodboard_links SET board_revision=9", "UPDATE moodboard_links SET target_digest='x'", "DELETE FROM moodboard_links", "UPDATE moodboard_links SET withdrawn_at='x', withdraw_reason='y', note='z'",
                    "UPDATE moodboard_links SET withdrawn_at='x'", "INSERT INTO moodboard_links SELECT 'ml_0123456789abcdef', brand_id, NULL, board_id, 1, 'direction', target_id, '', '', '', '', 'founder', 'x', NULL, NULL FROM moodboard_links LIMIT 1",
                    "INSERT INTO moodboard_links SELECT 'ml_0123456789abcdef', brand_id, project_id, board_id, 7, 'direction', 'cd_x', '', '', '', '', 'founder', 'x', NULL, NULL FROM moodboard_links LIMIT 1"):
            c = sqlite3.connect(a.root / "cw.sqlite3")
            c.execute("PRAGMA foreign_keys=ON")
            with self.assertRaises(sqlite3.IntegrityError, msg=sql):
                c.execute(sql)
            c.close()
        self.L.withdraw(a.A, a.pA, q["id"], {})
        self.same(lambda: self.L.withdraw(a.A, a.pA, q["id"], {}), Conflict, "already")
        with self.assertRaises(sqlite3.IntegrityError):
            c = sqlite3.connect(a.root / "cw.sqlite3")
            try:
                c.execute("UPDATE moodboard_links SET withdrawn_at='later' WHERE id=?", (q["id"],))
            finally:
                c.close()

    def test_m25_y5_adoption(self):
        a = self.a
        x = self.add(T.flat(64, 36, (9, 9, 9)))["id"]
        wx = self.add(T.flat(64, 36, (99, 9, 9)), p=None)["id"]
        ref = a.reference(a.A, a.pA)
        cols = [colour("#B5533C", "measured", link={**ref, "ref": "sh_1"}), colour("#B5533C", "brand", version=1), colour("#0A0B0C", "picked", image_id=x, x=0.5, y=0.5), colour("#ABCDEF")]
        m = self.make(T.item(1, image_id=x), T.item(2, "frame", link=ref), T.item(3, "palette", colours=cols), text(4, "t"), language={"lighting": {"text": "One window"}}, title="Warm “and” slow")
        w = self.make(T.item(1, image_id=wx), p=None)
        take = lambda mid, **b: self.L.adopt(a.A, a.pA, mid, {"revision": 1, **b})  # noqa: E731
        plan, files = self.plan(), a.files()
        first = a.state()
        img = take(m["id"], item="mi_000001")
        self.assertEqual((img["image"], img["from"]["revision"]), ({"kind": "upload", "image_id": x}, 1))
        fr = take(m["id"], item="mi_000002")["image"]
        self.assertEqual(fr, {"kind": "reference", "link": ref})
        C = [take(m["id"], item="mi_000003", colour=i)["colour"] for i in range(4)]
        self.assertEqual([(c["hex"], c["source"]["kind"], c["source"]["link"]) for c in C],
                         [("#B5533C", "reference", {**ref, "ref": "sh_1"}), ("#B5533C", "brand", None), ("#0A0B0C", "founder", None), ("#ABCDEF", "founder", None)])
        self.assertEqual(C[2]["source"]["label"], "from moodboard “Warm “and” slow”, revision 1")
        self.assertEqual(take(m["id"], note="lighting")["text"], "One window")
        self.assertEqual(a.state(), first)  # nothing written for what is already in the project
        wi = take(w["id"], item="mi_000001")["image"]["image_id"]
        self.assertEqual((a.q("SELECT count(DISTINCT picture_id) FROM board_images WHERE id IN (?,?)", wi, wx), a.q("SELECT project_id FROM board_images WHERE id=?", wi), a.files()), ([(1,)], [(a.pA,)], files))
        # the normal saves store them
        ct = plan["content"]
        ct["storyboard"]["cards"] = [{"id": f"sb_card{i:03d}", "scene_id": None, "caption": "", "image": im, "origin": "founder"} for i, im in enumerate((img["image"], fr, T.up(wi)))]
        ct["treatment"]["fields"]["visual_direction"] = {"text": "One window", "source": None}
        plan = self.save_plan(plan, ct)
        self.assertEqual([c["image"] for c in plan["content"]["storyboard"]["cards"]], [T.up(x), fr, T.up(wi)])
        d = self.direction()
        ch = d["choices"]
        for role, c in zip(("background", "text", "accent"), (C[0], C[1], C[2])):
            ch["colour"][role], ch["colour"]["sources"][role] = c["hex"], c["source"]
        d = self.save_dir(d, ch)
        self.assertEqual([d["choices"]["colour"]["sources"][r]["kind"] for r in ("background", "text", "accent")], ["reference", "brand", "founder"])
        # refusals
        for body, exc in (({"item": "mi_000009"}, NotFound), ({"item": "mi_000004"}, v.ValidationError), ({"item": "mi_000003"}, v.ValidationError), ({"item": "mi_000003", "colour": 4}, NotFound), ({"item": "mi_000001", "colour": 0}, v.ValidationError),
                          ({"note": "texture"}, NotFound), ({}, v.ValidationError), ({"item": "mi_000001", "note": "lighting"}, v.ValidationError), ({"revision": 3, "item": "mi_000001"}, NotFound)):
            self.same(lambda: take(m["id"], **body), exc)
        # the brand record changed: the colour is no longer the brand's
        a.store.update_brand(a.A, 1, {"palette": []})
        self.assertEqual(take(m["id"], item="mi_000003", colour=1)["colour"]["source"]["kind"], "founder")
        # withdrawn: refused here and by the save itself; what the drafts already hold stays
        self.withdraw(x)
        self.withdraw_ref(ref)
        a.allow(a.A, None, wx, state="withdrawn")
        for mid, body in ((m["id"], {"item": "mi_000001"}), (m["id"], {"item": "mi_000002"}), (m["id"], {"item": "mi_000003", "colour": 0}), (m["id"], {"item": "mi_000003", "colour": 2}), (w["id"], {"item": "mi_000001"})):
            self.same(lambda: take(mid, **body), Conflict, "withdrawn")
        cards = plan["content"]["storyboard"]["cards"]
        for im in (T.up(x), fr):
            self.same(lambda: self.save_plan(plan, {**plan["content"], "storyboard": {"cards": cards + [{"id": "sb_new0001", "scene_id": None, "caption": "", "image": im, "origin": "founder"}]}}), Conflict, "withdrawn")
        self.same(lambda: self.save_plan(plan, {**plan["content"], "treatment": {**plan["content"]["treatment"], "references": [fr["link"]]}}), Conflict, "withdrawn")
        swapped = {**plan["content"], "storyboard": {"cards": [{**cards[0], "image": cards[1]["image"]}, *cards[1:]]}}
        self.same(lambda: self.save_plan(plan, swapped), Conflict, "withdrawn")
        plan = self.save_plan(plan, {**plan["content"], "storyboard": {"cards": [{**cards[1], "caption": "kept"}, cards[0], cards[2]]}})
        bad = json.loads(json.dumps(d["choices"]))
        bad["colour"]["accent"], bad["colour"]["sources"]["accent"] = bad["colour"]["background"], bad["colour"]["sources"]["background"]
        self.same(lambda: self.save_dir(d, bad), Conflict, "withdrawn")
        bad = json.loads(json.dumps(d["choices"]))
        bad["composition"]["frame"] = ref
        self.same(lambda: self.save_dir(d, bad), Conflict, "withdrawn")
        fine = json.loads(json.dumps(d["choices"]))
        fine["composition"]["scale"] = 1.4
        self.assertEqual(self.save_dir(d, fine)["choices"]["colour"], d["choices"]["colour"])

    def test_m22_packages_unchanged(self):
        a = self.a
        cv, pl = self.conversation(), self.plan()
        C = conversations.Conversations(a.store, NoRuntime())

        def packages():
            with a.store._conn() as c:
                conv = C._conv(c, a.A, cv)
                talk = C._bridge_package("bt_0123456789abcdef", C._bridge_basis(c, a.A, conv, "make a moodboard from this", [], False, []), "make a moodboard from this", C._history(c, a.A, cv))
                ctx = json.dumps(C.context(c, a.A, conv), sort_keys=True, default=str)
            return talk, ctx
        first = packages()
        x = self.add()["id"]
        m = self.make(T.item(1, image_id=x), text(2, "BOARDWORDS"), title="BOARDTITLE")
        for kind, i, it in (("conversation", cv, ""), ("shot", pl["id"], "sh_one001"), ("treatment_field", pl["id"], "visual_direction")):
            self.link(m, kind, i, it)
        self.assertEqual(packages(), first)
        self.assertNotIn("BOARD", "".join(packages()))
        self.assertEqual((len(capabilities.REGISTRY), capabilities.VERSION), (31, "f3a1-31"))
        self.assertFalse([t for t in proposals.TASKS if "mood" in t])
        src = "".join((REPO / "cw" / f).read_text() for f in ("conversations.py", "proposals.py", "office.py", "specialists.py") if (REPO / "cw" / f).exists())
        self.assertNotIn("moodboard_links", src)

    def test_m27_no_way_out_in_the_new_code(self):
        """The new modules start nothing themselves and cannot reach a network, Resolve or a model; the pages hold no timer."""
        for f in ("moodlinks.py", "stills.py"):
            src = (REPO / "cw" / f).read_text()
            for bad in ("subprocess", "socket", "urllib", "http.", "threading", "bridge", "runtime", "resolve"):
                self.assertNotIn(bad, src.lower().replace("moodboard_links", ""), (f, bad))
        js = (REPO / "cw/web/moodlink.js").read_text()
        for bad in ("setTimeout", "setInterval", "requestAnimationFrame", "EventSource", "WebSocket", "http:", "https:", "localStorage", "sessionStorage"):
            self.assertNotIn(bad, js)

    def test_y6_overview_reads_only(self):
        a = self.a
        before = a.state()
        o = Overview(a.store).project(a.A, a.pA)
        self.assertEqual((o["moodboards"], a.state()), ({"boards": [], "boards_total": 0, "links": []}, before))
        self.assertFalse([x for x in o["state"]["missing"] + o["state"]["pending"] if "mood" in json.dumps(x).lower()])
        d = self.direction()
        m = self.make(text(1, "x"), title="Shown")
        self.link(m, "direction", d["id"])
        before = a.state()
        o = Overview(a.store).project(a.A, a.pA)["moodboards"]
        self.assertEqual(([x["title"] for x in o["boards"]], [x["target"]["label"] for x in o["links"]], a.state()), (["Shown"], ["Direction 1"], before))


# ---------------------------------------------------------------- stills
def clip(path, n=25, size="320x180", extra=(), vf="", rate=25):
    """Synthetic clip: the upper half shows its frame number as a grey level (20 + 8 n), the lower half is white."""
    r = subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", f"color=size={size}:rate={rate}", "-frames:v", str(n), "-vf", f"format=yuv420p,geq=lum='if(lt(Y,H/2),20+8*N,235)':cb=128:cr=128{vf}",
                        "-c:v", "libx264", "-preset", "ultrafast", "-qp", "4", "-pix_fmt", "yuv420p", *extra, str(path)], capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr)


class Folder:
    """Stands for the Editing studio: only the place of its media folder. Nothing here can reach Resolve."""
    def __init__(self, root):
        self.root = root

    def media_dir(self, b):
        return self.root / b


class Stills(Base):
    def setUp(self):
        super().setUp()
        a = self.a
        self.dir = a.root.resolve() / "studio" / a.A
        self.dir.mkdir(parents=True)
        self.foot = footage.Footage(a.store, a.paths, Folder(self.dir.parent), pressure=lambda: 1, thermal=lambda: 0)
        self.st = stills.Stills(a.store, a.pics, self.foot)
        self.mark = len(T.STARTED)

    def clip(self, name="take_1.mp4", inspect=True, **k):
        clip(self.dir / name, **k)
        self.mark = len(T.STARTED)
        return self.inspect(name) if inspect else None

    def inspect(self, name):
        return self.foot.inspect(self.a.A, self.a.pA, {"source": "studio", "ref": name})["inspection"]["identity"]["sha256"]

    def body(self, sha, frame, ref="take_1.mp4", **k):
        return {"source": "studio", "ref": ref, "frame": frame, "clip_sha256": sha, "authorised": True, **k}

    def take(self, sha, frame, p="pA", **k):
        return self.st.take(self.a.A, getattr(self.a, p), self.body(sha, frame, **k))

    def ran(self):
        return [a for a in T.STARTED[self.mark:] if Path(a[0]).name == "ffmpeg"]

    def level(self, iid, kind="original", at=(0.5, 0.25)):
        return T.at(T.pixels(self.a.pics.bytes(self.a.A, self.a.pA, iid, kind)[1]), *at)[0]

    def test_m26_y8_the_right_frame_once(self):
        a = self.a
        sha = self.clip(extra=("-metadata", "comment=PRIVATEMARK", "-metadata", "location=+50.0+014.0/"))
        res = []
        for n in (0, 1, 13, 24):
            self.mark = len(T.STARTED)
            u, made = self.take(sha, n)
            self.assertEqual((made, len(self.ran())), (True, 1))
            want = round((20 + 8 * n - 16) * 255 / 219)
            got = [self.level(u["id"], k) for k in ("original", "preview", "export")]
            res.append({"frame": n, "expected_level": want, "levels": got})
            self.assertTrue(all(abs(g - want) <= 3 for g in got), res)
            self.assertGreater(self.level(u["id"], at=(0.5, 0.75)), 250)
            self.assertEqual((u["label"], u["still"]["frame"], u["still"]["clip_sha256"], u["still"]["file_name"], u["width"], u["height"], u["may_be_exported"]), ("Source frame, not the edit", n, sha, "take_1.mp4", 320, 180, False))
            for k in ("original", "preview", "export"):
                d = a.pics.bytes(a.A, a.pA, u["id"], k)[1]
                self.assertEqual((P.audit(d), T.leaks(d, "PRIVATEMARK")), (None, []))
        self.assertEqual(a.q("SELECT frame, clip_sha256, time_s FROM picture_stills ORDER BY id"), [(0, sha, 0.0), (1, sha, 0.04), (13, sha, 0.52), (24, sha, 0.96)])
        # the same frame again, also in another project: no decoder, the same picture
        self.mark = len(T.STARTED)
        files = a.files()
        u, made = self.take(sha, 13)
        u2, _ = self.take(sha, 13, p="pA2")
        self.assertEqual((made, self.ran(), a.files(), u["picture_id"] == u2["picture_id"], u["id"] == u2["id"]), (False, [], files, True, False))
        note("m26_frames.json", res)

    def test_y8_rotation_and_shape(self):
        clip(self.dir / "base.mp4")
        for r in (90, 180, 270):
            subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-display_rotation", str(r), "-i", str(self.dir / "base.mp4"), "-c", "copy", str(self.dir / f"rot{r}.mp4")], check=True)
        clip(self.dir / "big.mp4", size="1920x1080", vf=",setsar=2/1")
        for name, size, white in (("rot90.mp4", (180, 320), (0.75, 0.5)), ("rot180.mp4", (320, 180), (0.5, 0.25)), ("rot270.mp4", (180, 320), (0.25, 0.5)), ("big.mp4", (3840, 1080), (0.5, 0.75))):
            u, _ = self.take(self.inspect(name), 5, ref=name)
            w, h, _ = T.pixels(self.a.pics.bytes(self.a.A, self.a.pA, u["id"])[1])
            self.assertEqual(((u["width"], u["height"]), (w, h)), (size, size), name)
            self.assertGreater(self.level(u["id"], at=white), 250, name)
            self.assertLess(self.level(u["id"], at=(1 - white[0], 1 - white[1])), 90, name)

    def test_m26_changed_and_missing_clip(self):
        a = self.a
        sha = self.clip()
        u, _ = self.take(sha, 3)
        look = lambda: self.st.state(a.A, a.pA, u["id"])["clip"]["state"]  # noqa: E731
        self.assertEqual(look(), "unchanged")
        clip(self.dir / "take_1.mp4", n=30)
        self.assertEqual(look(), "changed")
        self.same(lambda: self.take(sha, 4), Conflict, "Inspect")
        new = self.inspect("take_1.mp4")
        self.assertEqual(look(), "changed")
        self.same(lambda: self.take(sha, 4), Conflict, "not the clip that was shown")
        self.same(lambda: self.take(new, 3), Conflict, "already in the workspace")  # pixel for pixel the same picture: one record, one origin
        self.assertTrue(self.take(new, 26)[1])  # another file: another still
        (self.dir / "take_1.mp4").unlink()
        self.assertEqual(look(), "missing")
        self.assertEqual(a.pics.get(a.A, a.pA, u["id"])["available"], True)
        with self.assertRaises(NotFound):
            self.st.state(a.A, a.pA, self.add()["id"])

    def test_y9_refusals(self):
        a = self.a
        self.clip(inspect=False)
        self.same(lambda: self.take("0" * 64, 1), Conflict, "not inspected")
        sha = self.inspect("take_1.mp4")
        for n, exc, rx in ((25, v.ValidationError, "25 frames"), (stills.MAX_FRAME, v.ValidationError, "first"), (-1, v.ValidationError, None), ("3", v.ValidationError, None)):
            self.same(lambda: self.take(sha, n), exc, rx)
        self.same(lambda: self.take(sha, 1, authorised=False), Conflict, "authorised")
        self.same(lambda: self.take(sha, 1, ref="../take_1.mp4"), NotFound)
        self.same(lambda: self.take(sha, 1, source="disk"), Exception)
        self.assertEqual(self.ran(), [])
        # while the decoder works: the clip changes; another media operation; warm; too long; too much memory; permission withdrawn
        run = a.pics._run

        def during(act):
            def f(*x):
                run(*x)
                act()
            return f
        a.pics._run = during(lambda: clip(self.dir / "take_1.mp4", n=26))
        self.same(lambda: self.take(sha, 1), Conflict, "changed since")
        clip(self.dir / "take_1.mp4")
        sha = self.inspect("take_1.mp4")
        a.pics._run = during(lambda: P.add_source(a.store, a.A, sha, {"base": 0, "state": "withdrawn"}))
        files = a.files()
        with self.assertRaisesRegex(Conflict, "withdrawn"):
            self.take(sha, 1)
        self.assertEqual((a.files(), a.q("SELECT count(*) FROM picture_stills")), (files, [(0,)]))
        P.add_source(a.store, a.A, sha, {"base": 1, "state": "active"})
        a.pics._run = run
        a.pics.bounds.wait_s = 0.1
        self.assertTrue(media.GATE.try_inspect())
        try:
            self.same(lambda: self.take(sha, 1), media.HeavyWork, "another media operation")
        finally:
            media.GATE.done_inspecting()
        read, a.pics.read = a.pics.read, lambda: dict(T.GOOD, thermal=1)
        self.same(lambda: self.take(sha, 1), media.HeavyWork, "warm")
        a.pics.read = lambda: dict(T.GOOD, pressure=None)
        self.same(lambda: self.take(sha, 1), media.HeavyWork)
        a.pics.read = read
        a.pics.bounds.max_rss = 1 << 20
        slow = a.root / "slow"
        slow.write_text("#!/bin/sh\nexec /bin/sleep 20\n")
        slow.chmod(0o755)
        a.pics.ffmpeg = str(slow)
        STAND_INS.add(str(slow))
        wall, P.STILL_WALL_S = P.STILL_WALL_S, 0.3
        try:
            a.pics.bounds.max_rss = 1 << 30
            self.same(lambda: self.take(sha, 1), v.ValidationError, "longer than")
            a.pics.bounds.max_rss = 1 << 10
            self.same(lambda: self.take(sha, 1), v.ValidationError, "memory")
        finally:
            P.STILL_WALL_S, a.pics.ffmpeg, a.pics.bounds.max_rss = wall, None, 1 << 30
        self.assertIsNone(a.pics.child)
        # frames that the container lists but nobody can decode
        raw = bytearray((self.dir / "take_1.mp4").read_bytes())
        k = raw.index(b"mdat")
        raw[k + 2000:k + 2400] = os.urandom(400)
        (self.dir / "broken.mp4").write_bytes(raw)
        bsha = self.inspect("broken.mp4")
        before = (a.files(), a.q("SELECT count(*) FROM board_images"))
        try:
            self.take(bsha, 20, ref="broken.mp4")
            broken = "taken"  # damage that the decoder does not report cannot be seen here
        except v.ValidationError as e:
            broken = str(e)
            self.assertEqual((a.files(), a.q("SELECT count(*) FROM board_images")), before)
        hdr = ("-color_primaries", "bt2020", "-color_trc", "smpte2084", "-colorspace", "bt2020nc")
        hsha = self.clip("hdr.mp4", vf=",setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc", extra=hdr)
        self.same(lambda: self.take(hsha, 1, ref="hdr.mp4"), Conflict, "HDR")
        self.assertEqual(list(a.paths.part_up.iterdir()), [])
        note("y9_refusals.json", {"damaged_clip": broken})

    def test_y10_n7_the_still_follows_its_clip(self):
        a = self.a
        sha = self.clip()
        u, _ = self.take(sha, 3)
        m = self.make(T.item(1, image_id=u["id"]))
        pl = a.plan(a.A, a.pA, [T.up(u["id"])])
        html = lambda: self.export(m["id"]).decode()  # noqa: E731
        self.assertEqual((html().count("data-left-out>"), T.embedded(html().encode())), (1, []))
        a.allow(a.A, a.pA, u["id"])
        h = html()
        self.assertEqual(len(T.embedded(h.encode())), 1)
        self.assertIn("Source frame, not the edit", h)
        self.assertIn("taken from source footage", h)
        self.assertNotIn("uploaded by the founder", h)
        self.assertNotIn("take_1", h)
        ph = a.export(a.A, a.pA, pl["id"]).decode()
        self.assertIn("Source frame, not the edit", ph)
        self.assertEqual(len(T.embedded(ph.encode())), 1)
        # an explicit no on the clip
        P.add_source(a.store, a.A, sha, {"base": 0, "share": "no"})
        self.assertEqual((a.pics.get(a.A, a.pA, u["id"])["may_be_exported"], T.embedded(html().encode()), T.embedded(a.export(a.A, a.pA, pl["id"]))), (False, [], []))
        self.assertEqual(a.q("SELECT count(*) FROM media_sources WHERE sha256=?", u["sha256"]), [(2,)])
        # carrying over the still's own entry does not copy the clip's no
        a.allow(a.A, a.pA, u["id"], creator="Founder (fictional)")
        self.assertEqual(a.q("SELECT share FROM media_sources WHERE sha256=? ORDER BY seq DESC LIMIT 1", u["sha256"]), [("yes",)])
        P.add_source(a.store, a.A, sha, {"base": 1, "share": "yes"})
        self.assertEqual(len(T.embedded(html().encode())), 1)
        # an export that began before the clip was withdrawn is refused
        seen = []

        class Late(type(a.boards)):
            def get(s, *x):
                if len(seen) == 1:
                    P.add_source(a.store, a.A, sha, {"base": 2, "state": "withdrawn"})
                seen.append(1)
                return super().get(*x)
        with self.assertRaisesRegex(Conflict, "changed while"):
            self.export(m["id"], boards=Late(a.store))
        v_ = a.pics.get(a.A, a.pA, u["id"])
        self.assertEqual((v_["available"], v_["unavailable_reason"]), (False, "withdrawn"))
        for k in ("original", "preview", "export"):
            with self.assertRaises(P.Gone):
                a.pics.bytes(a.A, a.pA, u["id"], k)
        self.same(lambda: self.take(sha, 3), Conflict, "withdrawn")
        self.same(lambda: self.take(sha, 4), Conflict, "withdrawn")
        self.same(lambda: self.save(m, items=m["content"]["items"] + [T.item(2, image_id=u["id"])]), Conflict, "withdrawn")
        P.add_source(a.store, a.A, sha, {"base": 3, "state": "active"})
        self.assertTrue(a.pics.get(a.A, a.pA, u["id"])["available"])
        # permanently deleted: not taken again
        d = a.pics.deletion(a.A, a.pA, u["id"])
        a.pics.delete(a.A, a.pA, u["id"], {"confirm": P.CONFIRM, "code": d["code"]})
        self.same(lambda: self.take(sha, 3), Conflict, "permanently deleted")

    def test_stills_rows_are_fixed(self):
        sha = self.clip()
        self.take(sha, 3)
        for sql in ("UPDATE picture_stills SET frame=4", "DELETE FROM picture_stills"):
            c = sqlite3.connect(self.a.root / "cw.sqlite3")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute(sql)
            c.close()

    def test_two_clicks_at_once(self):
        sha = self.clip()
        out, go = [], threading.Barrier(2)

        def one():
            go.wait()
            try:
                out.append(self.take(sha, 7)[0]["picture_id"])
            except Exception as e:  # noqa: BLE001
                out.append(type(e).__name__)
        ts = [threading.Thread(target=one) for _ in range(2)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual((self.a.q("SELECT count(*) FROM picture_stills"), self.a.q("SELECT count(*) FROM board_images")), ([(1,)], [(1,)]), out)


# ---------------------------------------------------------------- routes, migration
class Routes(Base):
    def test_y11_m21_m23_routes(self):
        a = self.a
        server = Server(a.root)
        self.addCleanup(server.stop)
        c = Client(server)
        c.login()
        A, B = f"/api/brands/{a.A}/projects/{a.pA}", f"/api/brands/{a.B}/projects/{a.pB}"
        ok = lambda st, x: self.assertIn(st, (200, 201), x) or x  # noqa: E731
        m = ok(*c.call("POST", A + "/moodboards", {"content": {"title": "A (fictional)", "items": [text(1, "words")], "language": {"colour": {"text": "clay"}}}}))
        d = ok(*c.call("POST", A + "/consultation/directions", {"from": "brand_records"}))
        q = ok(*c.call("POST", A + "/moodboard-links", {"board": m["id"], "revision": 1, "target": {"kind": "direction", "id": d["id"]}}))
        ok(*c.call("POST", B + "/moodboards", {"content": {"title": "B (fictional)"}}))
        im = self.add(T.flat(), p="pA")
        before, bad = a.state(), []
        for P_ in (B, f"/api/brands/{a.A}/projects/{a.pA2}", f"/api/brands/{a.B}", f"/api/brands/{a.B}/projects/{a.pA}"):
            own = P_ in (B, f"/api/brands/{a.A}/projects/{a.pA2}", f"/api/brands/{a.B}")
            for meth, path, body in (("POST", "/moodboard-links", {"board": m["id"], "revision": 1, "target": {"kind": "direction", "id": d["id"]}}), ("POST", f"/moodboard-links/{q['id']}/withdraw", {}), ("GET", f"/moodboards/{m['id']}/links", None),
                                     ("POST", f"/moodboards/{m['id']}/adopt", {"revision": 1, "note": "colour"}), ("GET", f"/board-images/{im['id']}/still", None),
                                     ("GET", "/moodboard-links?plan=pl_0123456789abcdef", None)):
                st, x = c.call(meth, P_ + path, body)
                if st != 404:
                    bad.append((meth, P_[-24:] + path, st, x))
            if own:
                self.assertEqual(c.call("GET", f"{P_}/moodboard-links?target={d['id']}"), (200, {"links": []}))
            else:
                self.assertEqual(c.call("POST", P_ + "/board-images/stills", {})[0], 404)
        self.assertEqual((bad, a.state()), ([], before))
        self.assertEqual(ok(*c.call("POST", f"{A}/moodboards/{m['id']}/adopt", {"revision": 1, "note": "colour"}))["text"], "clay")
        self.assertEqual(c.call("GET", f"{A}/board-images/{im['id']}/still")[0], 404)
        self.assertEqual(c.call("POST", A + "/moodboard-links", {}, )[0], 400)
        # M23: words create nothing, in both transports that work without a model
        counts = lambda: (a.q("SELECT count(*) FROM moodboards"), a.q("SELECT count(*) FROM moodboard_revisions"), a.q("SELECT count(*) FROM moodboard_links"))  # noqa: E731
        n = counts()
        for pid in (a.pA, None):
            cv = ok(*c.call("POST", f"/api/brands/{a.A}/conversations", {"project_id": pid} if pid else {}))["id"]
            for t in ("make a moodboard", "Please create a moodboard and link it to the direction"):
                c.call("POST", f"/api/brands/{a.A}/conversations/{cv}/messages", {"text": t, "assistance": "discuss"})
                ok(*c.call("POST", f"/api/brands/{a.A}/conversations/{cv}/bridge", {"text": t}))
        self.assertEqual(counts(), n)
        server.stop()
        os.environ["CW_TEST_FIXTURE_RUNTIME"] = "1"  # the labelled test fixture: canned replies, no model
        try:
            server = Server(a.root)
        finally:
            del os.environ["CW_TEST_FIXTURE_RUNTIME"]
        self.addCleanup(server.stop)
        c = Client(server)
        c.login()
        for pid in (a.pA, None):
            cv = ok(*c.call("POST", f"/api/brands/{a.A}/conversations", {"project_id": pid} if pid else {}))["id"]
            for t in ("make a moodboard", "Please create a moodboard and link it to the direction"):
                ok(*c.call("POST", f"/api/brands/{a.A}/conversations/{cv}/messages", {"text": t, "assistance": "discuss"}))
        self.assertGreater(a.q("SELECT count(*) FROM messages WHERE role='assistant'")[0][0], 0)
        self.assertEqual(counts(), n)

    def test_y12_v23_to_v24(self):
        a = self.a
        x = self.add()["id"]
        m = self.make(T.item(1, image_id=x), text(2, "w"))
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 1})
        a.plan(a.A, a.pA, [T.up(x)])
        db = a.root / "cw.sqlite3"
        c = sqlite3.connect(db)
        c.executescript("DROP TABLE moodboard_links; DROP TABLE picture_stills; PRAGMA user_version=23;"
                        # F4-D.3: a v23 database also lacks the v26 additions
                        "DROP TABLE edit_receipts; DROP INDEX IF EXISTS moodboard_revisions_made_in; DROP TABLE record_refs; DROP TABLE restore_receipts; ALTER TABLE moodboard_revisions DROP COLUMN made_in;")  # F4-D.3R: the v27 index first
        dump = lambda: {t: c.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall() for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()}  # noqa: E731
        schema = lambda: {r for r in c.execute("SELECT type, name, sql FROM sqlite_master").fetchall()}  # noqa: E731
        before, old = dump(), schema()
        self.assertNotIn("moodboard_links", before)
        # a change that fails leaves version 23 as it was
        real = SM.MIGRATION_V24
        SM.MIGRATION_V24 = real + "CREATE TABLE moodboards (id TEXT);"
        try:
            with self.assertRaises(sqlite3.OperationalError):
                Store(db)
        finally:
            SM.MIGRATION_V24 = real
        c.close()
        c = sqlite3.connect(db)
        self.assertEqual((c.execute("PRAGMA user_version").fetchone()[0], dump(), schema()), (23, before, old))
        Store(db)
        after = dump()
        after["moodboard_revisions"] = [r[:-1] for r in after["moodboard_revisions"]]  # F4-D.3: v26 adds made_in (NULL) last
        self.assertEqual({k: r for k, r in after.items() if k not in ("moodboard_links", "picture_stills", "record_refs", "restore_receipts", "edit_receipts")}, before)  # tables added by later versions (v28: F4-D.4)
        # F4-D.2: migration from 23 now continues to v25; this fixture starts from a fresh v25 schema, so the v25 rebuild recreates identical SQL
        # (the real v24 -> v25 schema change is checked by test_f4d2 V17)
        self.assertEqual((after["moodboard_links"], after["picture_stills"], {r for r in old - schema() if r[1] != "moodboard_revisions"}), ([], [], set()))
        self.assertEqual((c.execute("PRAGMA user_version").fetchone()[0], c.execute("PRAGMA foreign_key_check").fetchall(), c.execute("PRAGMA integrity_check").fetchone()[0]), (SM.SCHEMA_VERSION, [], "ok"))
        c.close()
        a.store = Store(db)
        self.assertEqual(a.boards.get(a.A, a.pA, m["id"])["content"], m["content"])


if __name__ == "__main__":
    unittest.main()
