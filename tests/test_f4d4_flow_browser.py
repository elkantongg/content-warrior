"""F4-D.4 cross-surface synthetic creative workflow (docs/F4D4_ACCEPTANCE.md §5, X1-X20), in one real headless Chrome session against the real server,
routes and database. One fictional brand (workspace A) works through direction, plan, board, conversation references, inline editing, the plan page,
version history, comparison, restore, approval and isolation; workspace B is the second workspace. Founder acts are explicit UI interactions or the
same application routes the pages call; nothing is mocked and no model is called. Each step asserts stored state, not clicks.
Results: evidence/f4d4/x_flow.json."""
import copy
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4d3r_repro_browser as RB  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4d3 as S  # noqa: E402
from tests.harness import REPO, approve_via_preview  # noqa: E402

OUT = REPO / "evidence/f4d4"
PLAN, DIR = RB.PLAN, RB.I.DIR
READY = "document.querySelector('[data-testid=approval-preview][data-state=ready]')"
FIVE = [{"key": k} for k in ("treatment", "script", "storyboard", "shot_list", "schedule")]


class Flow(RB.Base):
    def ok(self, got, want=200):
        st, r = got
        self.assertEqual(st, want, r)
        return r

    def get(self, path):
        return self.ok(self.c.call("GET", path))

    def put(self, d, ct, made_in="page", deliv=FIVE):
        body = {"revision": d["revision"], "deliverables": deliv, "content": ct}
        if made_in is not None:
            body["made_in"] = made_in
        return self.ok(self.c.call("PUT", f"{self.base()}/planning/plans/{d['id']}", body))

    def part(self, cv, rid):
        return self.get(f"/api/brands/{self.a.A}/conversations/{cv}/pinned-context/{rid}")

    def test_x_connected_workflow(self):
        a, X = self.a, {}
        P, A, B = self.base(), a.A, a.B
        cvs = f"/api/brands/{A}/conversations"
        # X1 fictional brand A with an approved direction; workspace B apart
        st, r = approve_via_preview(self.c.call, f"{P}/consultation/directions/{self.x['id']}/approve", {"revision": self.x["revision"]})
        self.assertEqual((st, r["status"]), (200, "approved"))
        X["X1"] = {"direction": f"direction:{self.x['id']} approved", "workspaces": [A, B]}
        # X2 a plan with treatment, script, storyboard (two cards with pictures), shot list and schedule; approved once, then a new draft
        i1, i2 = self.upload(T.flat(60, 40, (180, 40, 40)), "one.png")["id"], self.upload(T.flat(60, 40, (40, 40, 180)), "two.png")["id"]
        ct = S.rich()
        ct["storyboard"]["cards"][0]["image"] = {"kind": "upload", "image_id": i1}
        ct["storyboard"]["cards"][1]["image"] = {"kind": "upload", "image_id": i2}
        d1 = self.ok(self.c.call("POST", f"{P}/planning/plans/{self.d['id']}/repin", {"revision": self.d["revision"]}))
        d1 = self.put(d1, ct)
        st, d1 = approve_via_preview(self.c.call, f"{P}/planning/plans/{d1['id']}/approve", {"revision": d1["revision"]})
        self.assertEqual((st, d1["status"]), (200, "approved"))
        d1_rows = a.q("SELECT * FROM plan_revisions WHERE plan_id=? ORDER BY id", d1["id"])
        d2 = self.ok(self.c.call("POST", f"{P}/planning/plans", {"from": d1["id"]}), 201)
        ct2 = copy.deepcopy(d2["content"])
        ct2["treatment"]["fields"]["key_message"] = {"text": "Clay, light and patience (fictional)", "source": None}
        d2 = self.put(d2, ct2, made_in=None)  # an API save without a stated origin: "unknown" in history
        n = d2["revision"]
        sections = {k: bool(x) for k, x in (("treatment", d2["content"]["treatment"]["fields"]), ("scenes", d2["content"]["script"]["scenes"]),
                                            ("cards", d2["content"]["storyboard"]["cards"]), ("shots", d2["content"]["shot_list"]["shots"]),
                                            ("tasks", d2["content"]["schedule"]["tasks"]))}
        self.assertTrue(all(sections.values()), sections)
        X["X2"] = {"plan_1": f"plan:{d1['id']} approved", "draft": f"plan:{d2['id']}@{n}", "sections": sections}
        # X3 connected moodboard references: one board linked to a shot of the draft and to the approved direction
        m = self.make(T.item(1, "text", text="Clay in daylight (fictional)"), title="Studio light (fictional)")
        shot = d2["content"]["shot_list"]["shots"][0]["id"]
        l1 = self.ok(self.c.call("POST", f"{P}/moodboard-links", {"board": m["id"], "revision": 1, "target": {"kind": "shot", "id": d2["id"], "item": shot}}), 201)
        l2 = self.ok(self.c.call("POST", f"{P}/moodboard-links", {"board": m["id"], "revision": 1, "target": {"kind": "direction", "id": self.x["id"]}}), 201)
        X["X3"] = {"links": [l1["id"], l2["id"]]}
        # X4 explicit historical references in a conversation, at revision n
        cv = self.conv()
        refs = {s: self.ok(self.c.call("POST", f"{cvs}/{cv}/record-refs", {"kind": "plan", "record": d2["id"], **({"scope": s} if s else {})}), 201)
                for s in ("", "section:scenes", "section:cards")}
        pinned = {s: self.part(cv, r["id"]) for s, r in refs.items()}
        self.assertEqual({r["address"] for r in refs.values()}, {f"plan:{d2['id']}@{n}"})
        X["X4"] = {s or "whole": f"{r['id']} -> {r['address']}" for s, r in refs.items()}
        # X5 two independent inline editors in that conversation (a plan section and a direction group of a new direction draft)
        x2 = self.ok(self.c.call("POST", f"{P}/consultation/directions", {"from": "approved"}), 201)
        self.talk(cv)
        self.opened("plan", "section:scenes")
        self.opened("direction", "group:atmosphere")
        X["X5"] = {"editors": self.js("[...document.querySelectorAll('[data-editor]')].map(e => e.dataset.editor)")}
        self.assertEqual(len(X["X5"]["editors"]), 2)
        # X6 a scoped conversational edit
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Opening on the wheel (fictional)")
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-saved]')")
        after6 = self.get(f"{P}/planning/plans/{d2['id']}")
        made6 = a.q("SELECT made_in FROM plan_revisions WHERE plan_id=? AND revision=? AND action='saved'", d2["id"], n + 1)
        self.assertEqual((after6["revision"], after6["content"]["script"]["scenes"][0]["title"], [r[0] for r in made6]), (n + 1, "Opening on the wheel (fictional)", [cv]))
        X["X6"] = {"revision": n + 1, "made_in": cv, "receipts": [tuple(r) for r in a.q("SELECT outcome, revision FROM edit_receipts WHERE record_id=?", d2["id"])]}
        # X9 (prepared) unsaved text in the same editor; X8 a page save of another section meanwhile
        self.br.type_into(f"{PLAN} [data-item=sc_s0003] .sc-title", "Unsaved words (fictional)")
        ct8 = copy.deepcopy(after6["content"])
        ct8["shot_list"]["shots"][1]["subject"] = "Glaze close-up (fictional)"
        after8 = self.put(after6, ct8)
        self.assertEqual(after8["revision"], n + 2)
        X["X8"] = {"revision": n + 2, "made_in": "page"}
        self.click(f"{PLAN} [data-ie-refresh]")
        self.br.wait(f"document.querySelector('{PLAN}').dataset.stale === 'yes'")
        X["X9"] = {"stale": self.ed("plan", "stale"), "kept": self.title(2), "direction_editor_stale": self.ed("direction", "stale"),
                   "stored_scene_3": self.get(f"{P}/planning/plans/{d2['id']}")["content"]["script"]["scenes"][2]["title"]}
        self.assertEqual((X["X9"]["stale"], X["X9"]["kept"], X["X9"]["direction_editor_stale"]), ("yes", "Unsaved words (fictional)", "no"))
        self.assertNotEqual(X["X9"]["stored_scene_3"], "Unsaved words (fictional)")
        self.click(f"{PLAN} [data-ie-close]")
        self.br.wait("document.querySelector('[data-testid=unsaved-warning]')")
        self.dialog_ok()
        self.click(f"{DIR} [data-ie-close]")
        self.br.wait("!document.querySelector('[data-editor]')")
        # X7 the conversational edit on the dedicated plan page
        h = f"#/plan?brand={A}&project={a.pA}&plan={d2['id']}"
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('[data-tab=script]')")
        self.click("[data-tab=script]")
        self.br.wait("document.querySelector('[data-item=sc_s0001] .sc-title')")
        X["X7"] = {"page_shows": self.js("document.querySelector('[data-item=sc_s0001] .sc-title').value")}
        self.assertEqual(X["X7"]["page_shows"], "Opening on the wheel (fictional)")
        # X10 history and origins
        origins = {}
        for rev in (n, n + 1, n + 2):
            at = self.get(f"{P}/versions/plan/at?address=plan:{d2['id']}@{rev}")
            origins[rev] = [e["made_in"] for e in at["events"] if e["action"] == "saved"]
        self.assertEqual(origins, {n: [None], n + 1: [cv], n + 2: ["page"]})
        hist = self.get(f"{P}/versions/plan?limit=50")
        X["X10"] = {"origins": origins, "history_entries": len(hist["entries"])}
        # X11 comparison n vs n+2
        cmpr = self.get(f"{P}/versions/plan/compare?a=plan:{d2['id']}@{n}&b=plan:{d2['id']}@{n + 2}")
        X["X11"] = {"compare_keys": sorted(cmpr)[:12]}
        txt = json.dumps(cmpr)
        self.assertIn("sc_s0001", txt)
        self.assertIn("sh_h0002", txt)
        # X12-X14 selective restore of the scenes from revision n, in source order, preview first and confirmed with its fingerprint
        cur = self.get(f"{P}/planning/plans/{d2['id']}")
        body = {"source": f"plan:{d2['id']}@{n}", "destination": {"draft": d2["id"], "revision": cur["revision"]},
                "selection": {"sections": ["scenes"]}, "restore_order": ["scenes"]}
        pv = self.ok(self.c.call("POST", f"{P}/restore/plan/preview", body))
        X["X14"] = {"preview_impact_keys": sorted(pv["impact"]), "references_listed": pv["impact"]["conversation_references"]["total"],
                    "links_listed": pv["impact"]["moodboard_links"]["total"], "can_commit": pv["can_commit"]}
        # X15 a stale preview and an invalid selection are refused; nothing changes
        dump = a.state()[0]
        bad = self.c.call("POST", f"{P}/restore/plan", {**body, "selection": {"sections": ["nowhere"]}, "fingerprint": pv["fingerprint"]})
        self.assertEqual(bad[0], 400, bad)
        ct15 = copy.deepcopy(cur["content"])
        ct15["schedule"]["tasks"][0]["title"] = "Fire the kiln (fictional)"
        cur = self.put(cur, ct15)
        stale = self.c.call("POST", f"{P}/restore/plan", {**body, "fingerprint": pv["fingerprint"], "operation": "ro_00000000000000f1"})
        self.assertEqual(stale[0], 409, stale)
        X["X15"] = {"invalid": bad[0], "stale": stale[0]}
        body["destination"]["revision"] = cur["revision"]
        pv = self.ok(self.c.call("POST", f"{P}/restore/plan/preview", body))
        done = self.ok(self.c.call("POST", f"{P}/restore/plan", {**body, "fingerprint": pv["fingerprint"], "operation": "ro_00000000000000f2"}))
        restored = self.get(f"{P}/planning/plans/{d2['id']}")
        self.assertEqual(restored["content"]["script"]["scenes"], pinned["section:scenes"]["content"]["scenes"] if "scenes" in pinned["section:scenes"]["content"] else pinned["section:scenes"]["content"])
        self.assertEqual(restored["content"]["schedule"]["tasks"][0]["title"], "Fire the kiln (fictional)")  # only the scenes came back
        X["X12_X13"] = {"restored_revision": restored["revision"], "commit": done.get("commit", {}).get("address") if isinstance(done.get("commit"), dict) else None,
                        "scene_order": [s["id"] for s in restored["content"]["script"]["scenes"]]}
        # X16 the pinned references still return their exact revision-n content
        now16 = {s: self.part(cv, r["id"]) for s, r in refs.items()}
        self.assertEqual({s: x["content"] for s, x in now16.items()}, {s: x["content"] for s, x in pinned.items()})
        X["X16"] = {s or "whole": "identical" for s in refs}
        # X17 withdrawing one picture's permission and deleting another make those parts unavailable; the pins do not move
        self.ok(self.c.call("POST", f"{P}/board-images/{i1}/source", {"base": 1, "state": "withdrawn"}), 201)
        dl = self.get(f"{P}/board-images/{i2}/deletion")
        st, r = self.c.call("POST", f"{P}/board-images/{i2}/deletion", {"confirm": dl["confirm_phrase"], "code": dl["code"]})
        cards17 = self.part(cv, refs["section:cards"]["id"])
        def pics(x):
            if isinstance(x, dict):
                return ([x] if x.get("id") in (i1, i2) and "available" in x else []) + [y for v in x.values() for y in pics(v)]
            return [y for v in x for y in pics(v)] if isinstance(x, list) else []
        now_pics = {p["id"]: (p["available"], p["unavailable_reason"]) for p in pics(cards17.get("permissions_now"))}
        self.assertEqual({k: v[0] for k, v in now_pics.items()}, {i1: False, i2: False}, cards17.get("permissions_now"))
        self.assertEqual(cards17["content"], pinned["section:cards"]["content"])  # the pinned content itself is unchanged
        X["X17"] = {"deletion": st, "cards_part": {"outcome": cards17["outcome"], "pictures_now": now_pics},
                    "ref_address": self.get(f"{cvs}/{cv}/record-refs/{refs['section:cards']['id']}")["address"]}
        self.assertEqual(X["X17"]["ref_address"], f"plan:{d2['id']}@{n}")
        # X18 approval through its preview (dependency impact), confirmed in the plan page's dialog
        self.js("location.hash = '#/projects'")  # leave and come back, so the page draws the current revision (no stale route DOM)
        self.br.wait_route("#/projects")
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait("document.querySelector('#plan-approve') && !document.querySelector('#plan-approve').disabled")
        self.click("#plan-approve")
        self.br.wait(READY)
        X["X18"] = {"artifact": self.js("document.querySelector('[data-approval-artifact]').dataset.approvalArtifact"),
                    "approved_now": self.js("document.querySelector('[data-approval-approved-now]').dataset.approvalApprovedNow"),
                    "impact": self.js("document.querySelector('[data-approval-impact]').innerText")}
        cur = self.get(f"{P}/planning/plans/{d2['id']}")
        self.assertEqual((X["X18"]["artifact"], X["X18"]["approved_now"]), (f"plan:{d2['id']}@{cur['revision']}", f"plan:{d1['id']}@{d1['revision']}"))
        apv = self.get(f"{P}/planning/plans/{d2['id']}/approval-preview?revision={cur['revision']}")  # read-only; kept for B2a
        before_links = a.q("SELECT * FROM moodboard_links ORDER BY id")
        before_refs = a.q("SELECT * FROM record_refs ORDER BY id")
        self.click("#dialog-confirm")
        self.br.wait("!document.querySelector('.cw-dialog')")
        self.br.wait("document.querySelector('[data-testid=plan-state]') && document.querySelector('[data-testid=plan-state]').textContent === 'approved'")
        # X19 the earlier approved plan is superseded with its content and history intact; no dependent was edited
        p1 = self.get(f"{P}/planning/plans/{d1['id']}")
        self.assertEqual(p1["status"], "superseded")
        self.assertEqual(a.q("SELECT * FROM plan_revisions WHERE plan_id=? ORDER BY id", d1["id"])[:len(d1_rows)], d1_rows)
        self.assertEqual((a.q("SELECT * FROM moodboard_links ORDER BY id"), a.q("SELECT * FROM record_refs ORDER BY id")), (before_links, before_refs))
        X["X19"] = {"plan_1": p1["status"], "plan_1_history_rows_kept": len(d1_rows), "links_and_refs_unchanged": True}
        # X20 isolation throughout: every workspace-A address above is 404 from workspace B, and B lists none of A's records
        PB = f"/api/brands/{B}/projects/{a.pA}"
        probes = [f"{PB}/planning/plans/{d2['id']}", f"{PB}/planning/plans/{d2['id']}/approval-preview?revision=1", f"{PB}/versions/plan/at?address=plan:{d2['id']}@{n}",
                  f"/api/brands/{B}/conversations/{cv}/record-refs", f"/api/brands/{B}/conversations/{cv}/pinned-context/{refs['']['id']}",
                  f"/api/brands/{B}/projects/{a.pB}/moodboards/{m['id']}", f"{PB}/consultation/directions/{self.x['id']}/approval-preview?revision=1"]
        got = {p.replace(B, "<B>"): self.c.call("GET", p)[0] for p in probes}
        self.assertEqual(set(got.values()), {404}, got)
        listed = json.dumps([self.get(f"/api/brands/{B}/projects/{a.pB}/planning"), self.get(f"/api/brands/{B}/projects/{a.pB}/moodboards"),
                             self.get(f"/api/brands/{B}/projects/{a.pB}/versions/plan?limit=50")])
        self.assertFalse(any(x in listed for x in (d1["id"], d2["id"], m["id"], cv, A)))
        X["X20"] = {"probes": got, "b_lists_none_of_a": True}
        # B2a (amendment 2): documented response limits, asserted on the responses this workflow reads
        from cw import recordrefs as rrm, restore as rst, versions as vrs
        lim = {}
        hist = self.get(f"{P}/versions/plan?limit=50")
        lim["history"] = {"entries": len(hist["entries"]), "limit": 50, "page_max": vrs.PAGE_MAX,
                          "max_events_per_entry": max(len(e["events"]) for e in hist["entries"]), "events_per_entry": vrs.EVENTS_PER_ENTRY}
        self.assertLessEqual(len(hist["entries"]), min(50, vrs.PAGE_MAX))
        self.assertLessEqual(lim["history"]["max_events_per_entry"], vrs.EVENTS_PER_ENTRY)
        man = self.get(f"{cvs}/{cv}/pinned-context")
        lim["manifest_bytes"] = len(json.dumps(man).encode())
        self.assertLessEqual(lim["manifest_bytes"], 64 * 1024)
        lim["parts_json_size"] = {s_ or "whole": self.part(cv, r["id"]).get("json_size") for s_, r in refs.items()}
        self.assertTrue(all(z is not None and z <= rrm.CONTEXT_BUDGET for z in lim["parts_json_size"].values()), lim["parts_json_size"])
        lists = [x for z in (pv, apv) for x in z["impact"].values() if isinstance(x, dict) and "shown" in x]  # restore preview, approval preview
        lim["impact_lists"] = [(len(x["shown"]), x["total"]) for x in lists]
        self.assertTrue(lists and all(len(x["shown"]) <= rst.SHOWN_MAX and x["total"] >= len(x["shown"]) for x in lists), lim["impact_lists"])
        X["B2a"] = lim
        X["errors"] = self.js("window.__errs || []")
        (OUT).mkdir(parents=True, exist_ok=True)
        (OUT / "x_flow.json").write_text(json.dumps(X, indent=1, sort_keys=True, default=str))


if __name__ == "__main__":
    unittest.main()
