"""F2-D.1 context priority closeout X1-X11 (docs/F2D1_ACCEPTANCE.md; rules V1-V8 and these tests committed before the fix;
amendment A1 — ref bookkeeping internal, not AI-facing — committed before its implementation).

Real server processes with the TEST FIXTURE runtime (not AI) and, for editing assistance, the FAKE Resolve bridge. All workspaces,
media and replies are FICTIONAL test fixtures. Fixed rules over stored records only: nothing here is evidence of AI or of
creative quality. G6 (E1) stays failed; Q1 is untouched.
"""
import json
import statistics
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import REPO  # noqa: E402
from test_f2b import FROZEN_RULES_SHA  # noqa: E402
from test_f2c import RESPONSE_FORMAT_SHA  # noqa: E402
from test_f2d import F2dBase  # noqa: E402
from test_w2a import INCLUDE_NONE, upd  # noqa: E402
from test_w2b import LONG, fill_plan  # noqa: E402

from cw import interaction as ix  # noqa: E402
from cw import office as om  # noqa: E402
from cw import reasoning as rs  # noqa: E402
from cw import specialist as sp  # noqa: E402
from cw.office import Office  # noqa: E402
from cw.store import Conflict, Store  # noqa: E402

EVID = REPO / "evidence" / "f2d1"
QUOTE = "Clay remembers every hand"
DESC = f'No music under the opening. Keep "{QUOTE}" exactly as written. ' + LONG[:1800]
FLOORS = {"facts": 3, "rejected": 3, "brand_decisions": 2, "scenes": 3}
PROTECTED_SEL = ("locks", "constraints", "user_material", "not_known")


def canon(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def rej_ref(x):
    return f"rejected:{x['proposal']}/{x['section']}:{x['target']}"


class F2d1Office(F2dBase, unittest.TestCase):
    big = None

    def store(self):
        return Store(self.tmp / "data" / "cw.sqlite3")

    def oversized(self):
        """One oversized project in workspace A (built once per class): 60 more facts, 10 long brand decisions, 60 long scenes
        and shots, 40 rejected scene changes, scenes 50 and 2 locked, a narrow script delegation (scenes 55 and 58) and a
        script task with a 1,900-character description holding an exclusion and a quoted line."""
        if F2d1Office.big:
            return F2d1Office.big
        for k in range(60):
            self.fact(("offering", "service", "people", "pricing", "policy", "other")[k % 6], f"Itemno{k:02d}", statement=LONG[:300])
        for k in range(10):
            st, d = self.call("POST", f"/api/brands/{self.A}/decisions", {"title": f"Rule {k:02d} (fictional)", "decision": LONG[:400],
                                                                         "status": "approved"})
            self.assertEqual(st, 201, d)
        p, pl = self.project("Oversized (fictional)", scenes=60, text=LONG[:600], shots=60)
        rq = self.preq(p, "script", None, "x (fictional)")
        ops = [upd(f"op{k}", f"sc_w2b{k:05d}", voiceover=LONG[:400]) for k in range(1, 41)]
        st, prop = self.imp(p, rq, *ops)
        self.assertEqual(prop["status"], "proposed", prop)
        self.reject(p, prop)

        def lock(ct):
            ct["script"]["scenes"][49]["locked"] = True
            ct["script"]["scenes"][1]["locked"] = True
        self.save_plan(p, lock)
        scope = {"targets": [{"section": "scenes", "id": "sc_w2b00055", "fields": ["voiceover"]},
                             {"section": "scenes", "id": "sc_w2b00058", "fields": ["voiceover"]}]}
        self.dl(p, "script", ops=("update",), scope=scope, task="Only the voiceover of scenes 55 and 58 (fictional).")
        t = self.mk_task(p, responsibility="script", title="Big script (fictional)", description=DESC)
        F2d1Office.big = (p, t, scope)
        return F2d1Office.big

    def uncut(self, p, tid, for_bridge=False):
        s = self.store()
        o = Office(s)
        o._fit = lambda pkg: pkg  # the same package before any size cut
        with s._conn() as c:
            return o._package(c, self.A, p, tid, for_bridge=for_bridge)

    def bridge(self, p, tid):
        s = self.store()
        with s._conn() as c:
            return Office(s)._package(c, self.A, p, tid, for_bridge=True)

    # ---------------------------------------------------------------- X1 relevant records kept alongside plan items
    def test_x1_oversized_keeps_relevant_records(self):
        p, t, _ = self.oversized()
        pk = self.pkg(p, t)
        raw = canon({k: x for k, x in pk.items() if k != "delivery_record"}).encode()  # A1: the AI-facing package is measured
        self.assertLessEqual(len(raw), om.PACKAGE_LIMIT)
        sel = pk["selected"]
        got = {"facts": len(sel["facts"]), "rejected": len(sel["rejected"]),
               "brand_decisions": len(pk["decisions"]["brand_decisions"]), "scenes": len(pk["plan"]["sections"]["scenes"])}
        for k, n in FLOORS.items():
            self.assertGreaterEqual(got[k], n, (k, got))
        self.assertEqual(pk["task"]["description"], "(same as founder_instructions.task_description)")
        om_ = pk["omitted"]
        relevant = [i for i, x in enumerate(om_) if x.startswith(("workspace facts:", "rejected changes:", "approved brand decision",
                                                                  "plan scenes:", "plan shots:", "plan cards:", "plan tasks:"))
                    and "shortened" not in x]  # a shortening is peripheral even when it names a relevant section
        peripheral = [i for i, x in enumerate(om_) if "shortened" in x or x.startswith(("measured references:", "task description"))]
        self.assertTrue(relevant and peripheral, om_)
        self.assertLess(max(peripheral), min(relevant), om_)
        EVID.mkdir(parents=True, exist_ok=True)
        (EVID / "x1_oversized.json").write_text(json.dumps({"bytes": len(raw), "limit": om.PACKAGE_LIMIT, "transmitted": got,
                                                            "omitted": om_}, indent=1, ensure_ascii=False) + "\n")

    # ---------------------------------------------------------------- X2 protected parts never cut
    def test_x2_protected_parts_equal(self):
        p, t, _ = self.oversized()
        pk, full = self.pkg(p, t), self.uncut(p, t["id"])
        self.assertEqual(canon(pk["authority"]), canon(full["authority"]))
        self.assertEqual(canon(pk["founder_instructions"]), canon(full["founder_instructions"]))
        for k in PROTECTED_SEL:
            self.assertEqual(canon(pk["selected"][k]), canon(full["selected"][k]), k)
        self.assertIn(QUOTE, canon(pk["selected"]["user_material"]))
        self.assertIn("music", canon(pk["selected"]["constraints"]))
        self.assertEqual(pk["brief"]["constraints"], full["brief"]["constraints"])

    # ---------------------------------------------------------------- X3 narrow scope in an oversized project
    def test_x3_narrow_scope(self):
        p, t, scope = self.oversized()
        pk, full = self.pkg(p, t), self.uncut(p, t["id"])
        scenes = {s["id"]: s for s in pk["plan"]["sections"]["scenes"]}
        fscenes = {s["id"]: s for s in full["plan"]["sections"]["scenes"]}
        for sid in ("sc_w2b00055", "sc_w2b00058", "sc_w2b00050", "sc_w2b00002"):
            self.assertIn(sid, scenes, sid)
            self.assertEqual(canon(scenes[sid]), canon(fscenes[sid]), sid)  # 400-character excerpt text, marks kept
        self.assertTrue(scenes["sc_w2b00055"].get("in_scope") and scenes["sc_w2b00058"].get("in_scope"))
        self.assertTrue(scenes["sc_w2b00050"].get("locked"))
        self.assertEqual(pk["authority"]["scope_items"], ["scenes:sc_w2b00055 (voiceover)", "scenes:sc_w2b00058 (voiceover)"])
        rq = self.preq(p, "script", None, "Only the voiceover of scenes 55 and 58 (fictional).", office_task=t["id"], scope=scope)
        st, bad = self.imp(p, rq, upd("op1", "sc_w2b00003", voiceover="Outside (fictional)."))
        self.assertEqual(bad["status"], "invalid", bad)
        self.assertIn("narrow scope", " ".join(bad["errors"]))

    # ---------------------------------------------------------------- X4 rejected recommendations
    def test_x4_rejected_newest_kept(self):
        p, t, _ = self.oversized()
        pk, full = self.pkg(p, t), self.uncut(p, t["id"])
        sent, allsel = pk["selected"]["rejected"], full["selected"]["rejected"]
        self.assertEqual(len(allsel), sp.MAX_REJECTED)
        self.assertGreaterEqual(len(sent), 3)
        self.assertEqual(canon([{k: x[k] for k in ("proposal", "section", "target")} for x in sent]),
                         canon([{k: x[k] for k in ("proposal", "section", "target")} for x in allsel[:len(sent)]]))
        ctx = pk["delivery_record"]  # A1
        self.assertTrue({rej_ref(x) for x in allsel} <= set(ctx["selected_refs"]))
        self.assertEqual({r for r in ctx["omitted_refs"] if r.startswith("rejected:")}, {rej_ref(x) for x in allsel[len(sent):]})

    # ---------------------------------------------------------------- X5 bridge assignment, same principles
    def test_x5_bridge_assignment(self):
        p, t, _ = self.oversized()
        a, pk = self.bridge(p, t["id"]), self.pkg(p, t)
        self.assertLessEqual(len(canon(a).encode()), om.PACKAGE_LIMIT)
        self.assertGreaterEqual(len(a["selected"]["facts"]), 3)
        self.assertGreaterEqual(len(a["selected"]["rejected"]), 3)
        for k in ("authority", "founder_instructions"):
            self.assertEqual(canon(a[k]), canon(pk[k]), k)
        for k in PROTECTED_SEL:
            self.assertEqual(canon(a["selected"][k]), canon(pk["selected"][k]), k)

    # ---------------------------------------------------------------- X7 selected / transmitted / omitted
    def test_x7_selected_transmitted_omitted(self):
        p, t, _ = self.oversized()
        pk, full = self.pkg(p, t), self.uncut(p, t["id"])
        ctx, sel = pk["delivery_record"], pk["selected"]  # A1: internal bookkeeping
        present = [f["ref"] for f in sel["facts"]] + sel["locks"] + [rej_ref(x) for x in sel["rejected"]]
        self.assertEqual(set(ctx["transmitted_refs"]), set(present))
        fs = full["selected"]
        allsel = [f["ref"] for f in fs["facts"]] + fs["locks"] + [rej_ref(x) for x in fs["rejected"]]
        self.assertEqual(set(ctx["selected_refs"]), set(allsel))
        rev = full["plan"]["revision"]
        plan_cut = {f"plan@r{rev}.{sec}:{i['id']}" for sec, items in full["plan"]["sections"].items() if sec != "treatment"
                    for i in items if i["id"] not in {j["id"] for j in pk["plan"]["sections"].get(sec, [])}}
        self.assertTrue(plan_cut)
        self.assertEqual(set(ctx["omitted_refs"]), (set(allsel) - set(present)) | plan_cut)
        self.assertFalse(set(ctx["omitted_refs"]) & set(ctx["transmitted_refs"]))
        # A1: none of the lists is AI-facing; the bridge request stores the assignment's record
        keys = ("selected_refs", "transmitted_refs", "omitted_refs", "creative_refs")
        self.assertFalse([k for k in keys if k in om.package_text(pk)])
        self.assertFalse([k for k in keys if k in canon(self.bridge(p, t["id"]))])
        rq = self.preq(p, "script", None, "Only the voiceover of scenes 55 and 58 (fictional).", office_task=t["id"],
                       scope=F2d1Office.big[2])
        self.assertFalse([k for k in keys if k in rq["package"]])
        rec = rq["selection"]["assignment_record"]
        a = self.bridge(p, t["id"])
        sent = {f["ref"] for f in a["selected"]["facts"]} | set(a["selected"]["locks"]) | {rej_ref(x) for x in a["selected"]["rejected"]}
        self.assertEqual(set(rec["transmitted_refs"]), sent)
        self.assertEqual(set(rec["omitted_refs"]), set(rec["selected_refs"]) - sent)
        self.assertEqual(rec["identity"], a["selected"]["context"]["identity"])

    # ---------------------------------------------------------------- X8 conservative stale (bridge)
    def test_x8_stale_on_omitted_record_bridge(self):
        p, t, scope = self.oversized()
        pk = self.pkg(p, t)
        gone = next(r for r in pk["delivery_record"]["omitted_refs"] if r.startswith("fact:"))  # A1
        rq = self.preq(p, "script", None, "Only the voiceover of scenes 55 and 58 (fictional).", office_task=t["id"], scope=scope)
        st, out = self.call("POST", f"/api/brands/{self.A}/facts/{gone.split(':', 1)[1]}/retire", {})
        self.assertEqual(st, 200, out)
        F2d1Office.big = None  # the shared project's records changed; later tests rebuild (selection only grows by new facts)
        st, e = self.imp(p, rq, upd("op1", "sc_w2b00055", voiceover="Clay rests (fictional)."))
        self.assertEqual(st, 409, e)
        self.assertIn("assignment", e["error"])

    # ---------------------------------------------------------------- X9 essential overflow refused, never truncated
    def test_x9_essential_overflow_refused(self):
        p, pl0 = self.project("Overflow (fictional)")
        self.dl(p, "script", ops=("update",), task="Rework the script (fictional).")
        t = self.mk_task(p, responsibility="script", title="Overflow (fictional)", description=LONG[:1890] + " Founder text end.")
        for k in range(6):
            self.do(p, t, "start")
            self.do(p, t, "handoff", deliverables=[{"kind": "plan", "id": pl0["id"]}])
            self.do(p, t, "request_changes", note=f"Change {k} (fictional): " + LONG[:1960])
        st, e = self.call("GET", f"{self.obase(p)}/tasks/{t['id']}/package")
        self.assertEqual(st, 409, e)
        self.assertIn("essential context", e["error"])
        self.assertIn("founder instructions", e["error"])
        pl = next(x for x in self.call("GET", f"/api/brands/{self.A}/projects/{p}/planning")[1]["plans"] if x["status"] == "draft")
        body = {"task": "script", "request": "x (fictional)", "plan_id": pl["id"], "plan_revision": pl["revision"],
                "include": INCLUDE_NONE, "references": [],
                "office_task_id": t["id"]}
        st, e2 = self.call("POST", f"/api/brands/{self.A}/projects/{p}/proposals/requests", body)
        self.assertEqual(st, 409, e2)
        self.assertIn("essential context", e2["error"])
        (EVID / "x9_overflow.json").write_text(json.dumps({"office": e, "bridge_request": e2}, indent=1, ensure_ascii=False) + "\n")

    # ---------------------------------------------------------------- X10 nothing changes under the limit
    def test_x10_under_limit_unchanged(self):
        p = self.rejected_project("Small (fictional)")
        for resp in ("script", "colour", "final_approval"):
            pk = self.pkg(p, self.mk_task(p, responsibility=resp, title=f"{resp} (fictional)"))
            self.assertFalse([x for x in pk["omitted"] if "to fit" in x or "shortened" in x], resp)
            ctx = pk["delivery_record"]  # A1
            self.assertEqual(ctx["omitted_refs"], [], resp)
            self.assertEqual(ctx["transmitted_refs"], ctx["selected_refs"], resp)
            self.assertNotEqual(pk["task"]["description"], "(same as founder_instructions.task_description)")

    # ---------------------------------------------------------------- X11 determinism and resources
    def test_x11_determinism_and_resources(self):
        n0 = len(self.payloads())
        p, t, _ = self.oversized()
        self.assertEqual(self.call("GET", f"{self.obase(p)}/tasks/{t['id']}/package"),
                         self.call("GET", f"{self.obase(p)}/tasks/{t['id']}/package"))
        self.assertEqual(canon(self.bridge(p, t["id"])), canon(self.bridge(p, t["id"])))
        s = self.store()
        o = Office(s)
        times = []
        for _ in range(10):
            t0 = time.perf_counter()
            o.work_package(self.A, p, t["id"])
            times.append((time.perf_counter() - t0) * 1000)
        med = statistics.median(times)
        self.assertLessEqual(med, 250)
        self.assertEqual(len(self.payloads()), n0)
        import hashlib
        self.assertEqual(hashlib.sha256((ix.CORE_RULES + json.dumps(ix.BLOCKS, sort_keys=True)).encode()).hexdigest(), FROZEN_RULES_SHA)
        self.assertEqual(hashlib.sha256(rs.RESPONSE_FORMAT.encode()).hexdigest(), RESPONSE_FORMAT_SHA)
        EVID.mkdir(parents=True, exist_ok=True)
        (EVID / "x11_resources.json").write_text(json.dumps({"oversized_build_ms_median": round(med, 2), "max": round(max(times), 2),
                                                             "n": len(times), "model_requests": 0}, indent=1) + "\n")


class F2d1Editing(unittest.TestCase):
    """X6, X7, X8, X9, X10 and X11 for editing assistance. FAKE Resolve bridge in this process; nothing about Resolve."""
    INSTR = f'No music under the opening. Keep "{QUOTE}" exactly as written (fictional).'

    @classmethod
    def setUpClass(cls):
        from w3b_fixture import Studio
        cls.S = Studio(prefix="cw-f2d1-")
        cls.c = cls.S.c

    @classmethod
    def tearDownClass(cls):
        cls.S.close()

    def store(self):
        return Store(self.S.tmp / "data" / "cw.sqlite3")

    def save(self, A, p, pl, fn):
        pb = f"/api/brands/{A}/projects/{p}/planning/plans/{pl['id']}"
        cur = self.c.call("GET", pb)[1]
        fn(cur["content"])
        st, out = self.c.call("PUT", pb, {"revision": cur["revision"], "deliverables": cur["deliverables"], "content": cur["content"]})
        self.assertEqual(st, 200, out)

    def first(self, b):
        v = sorted(self.S.items(b, "V1"), key=lambda x: x["start"])[0]
        a = next(x for x in self.S.items(b, "A1") if x["start"] == v["start"])
        return v, a

    def request(self, b, v, text=None, expect=201):
        st, req = self.c.call("POST", f"{b}/assist/requests", {"instruction": text or self.INSTR, "scope": [v["uid"]],
                                                               "allowed_ops": ["remove_items"], "allow_ripple": False, "include_linked": True})
        self.assertEqual(st, expect, req)
        return req

    def imp(self, b, req, v, a):
        t = lambda it: {"unique_id": it["uid"], "track": it["track"], "start": it["start"], "end": it["end"]}  # noqa: E731
        r = {"edit_request_id": req["id"], "intent": "Remove the first shot (fictional test reply)", "expected_revision": req["revision"],
             "operation": {"op": "remove_items", "args": {"unique_ids": [v["uid"], a["uid"]], "ripple": False}}, "targets": [t(v)],
             "linked_items": [t(a)], "expected_effects": "The first shot is gone.", "risks": [], "confirmations": [], "advisory": []}
        st, pr = self.c.call("POST", f"{b}/assist/requests/{req['id']}/import",
                             {"reply": json.dumps(r), "source": "manual_ai_bridge", "declared_runtime": "Test fixture text (no AI)"})
        self.assertEqual(st, 201, pr)
        return pr

    def oversized(self):
        A, p, b, _ = self.S.studio()
        for k in range(12):  # all selected (cap 12), so a cut is a size cut, not a selection cut
            st, f = self.c.call("POST", f"/api/brands/{A}/facts", {"category": ("offering", "policy")[k % 2], "subject": f"Edfact{k:02d} item",
                                                                   "statement": LONG[:300]})
            self.assertEqual(st, 201, f)
        for k in range(5):
            self.assertEqual(self.c.call("POST", f"/api/brands/{A}/decisions", {"title": f"Rule {k} (fictional)", "decision": LONG[:300],
                                                                                "status": "approved"})[0], 201)
        pl = fill_plan(self.c, A, p, scenes=60, text=LONG[:600])
        self.save(A, p, pl, lambda ct: [s.update(visual=LONG[:400]) for s in ct["script"]["scenes"]] and
                  ct["script"]["scenes"][39].update(locked=True))
        return A, p, b, pl

    def creative(self, A, p, instr=None, record=None):
        s = self.store()
        with s._conn() as c:
            return sp.creative_for_editing(c, s, A, p, instr or self.INSTR, record=record)

    # ---------------------------------------------------------------- X6 / X7 / X11 editing context
    def test_x6_x7_editing_oversized(self):
        A, p, b, pl = self.oversized()
        rec = {}
        cr = self.creative(A, p, record=rec)  # A1: the ref lists are filled into `record`, not carried in `creative`
        self.assertEqual(canon(cr), canon(self.creative(A, p)))  # X11 determinism
        self.assertNotIn("refs", cr)
        self.assertLessEqual(len(canon({k: x for k, x in cr.items() if k != "identity"}).encode()), 8 * 1024)
        ids = [s["ref"].rsplit(":", 1)[1] for s in cr["scenes"]]
        self.assertIn("sc_w2b00040", ids)
        locked = next(s for s in cr["scenes"] if s["ref"].endswith("sc_w2b00040"))
        self.assertEqual(len(locked["visual"]), 400)  # protected: not shortened
        self.assertGreaterEqual(len(cr["facts"]), 3)
        self.assertGreaterEqual(len([s for s in cr["scenes"] if not s.get("locked")]), 3)
        self.assertGreaterEqual(len(cr["brand_decisions"]), 2)
        self.assertIn(QUOTE, canon(cr["user_material"]))
        self.assertIn('"excluded":"music"', canon(cr["constraints"]))
        refs = rec
        present = [f["ref"] for f in cr["facts"]] + cr["locks"] + [s["ref"] for s in cr["scenes"]]
        self.assertEqual(set(refs["transmitted"]), set(present))
        self.assertEqual(set(refs["omitted"]), set(refs["selected"]) - set(refs["transmitted"]))
        self.assertTrue(any(r.endswith("sc_w2b00060") for r in refs["omitted"]))
        self.assertTrue(set(refs["selected"]) <= set(refs["transmitted"]) | set(refs["omitted"]))
        EVID.mkdir(parents=True, exist_ok=True)
        (EVID / "x6_editing.json").write_text(json.dumps({"bytes": len(canon(cr).encode()), "facts": len(cr["facts"]),
                                                          "scenes": len(cr["scenes"]), "brand_decisions": len(cr["brand_decisions"]),
                                                          "omitted": cr["omitted"]}, indent=1, ensure_ascii=False) + "\n")

    # ---------------------------------------------------------------- X8 conservative stale (editing)
    def test_x8_stale_on_cut_record_editing(self):
        """A plan save changes every plan ref's revision (and so the identity) either way. Here a fact that was selected but cut to
        fit is retired and an unrelated fact (ranked last, so also cut) is added: the transmitted records and the cut counts stay
        the same, so only an identity over the full selection notices."""
        A, p, b, pl = self.oversized()
        v, a = self.first(b)
        req = self.request(b, v)
        cr = self.creative(A, p)
        s = self.store()
        with s._conn() as c:
            selected = [f["ref"] for f in sp.facts(c, s, A, "editing", self.INSTR)[0]]
        cut = [r for r in selected if r not in {f["ref"] for f in cr["facts"]}]
        self.assertTrue(cut)
        st, out = self.c.call("POST", f"/api/brands/{A}/facts/{cut[-1].split(':', 1)[1]}/retire", {})
        self.assertEqual(st, 200, out)
        st, out = self.c.call("POST", f"/api/brands/{A}/facts", {"category": "policy", "subject": "Quietref item", "statement": "Quietref (fictional)."})
        self.assertEqual(st, 201, out)
        after = self.creative(A, p)
        self.assertEqual(canon(after["facts"]), canon(cr["facts"]))  # what is sent did not change
        pr = self.imp(b, req, v, a)
        self.assertEqual(pr["status"], "invalid", pr)
        self.assertIn("stale: the creative context changed", pr["errors"][0])

    # ---------------------------------------------------------------- X9 essential creative overflow
    def test_x9_editing_overflow_refused(self):
        A, p, b, _ = self.S.studio()
        pl = fill_plan(self.c, A, p, scenes=30, text=LONG[:400])
        self.save(A, p, pl, lambda ct: [s.update(visual=LONG[:400], locked=True) for s in ct["script"]["scenes"]])
        v, _ = self.first(b)
        e = self.request(b, v, expect=409)
        self.assertIn("essential creative context", e["error"])
        s = self.store()
        with s._conn() as c:
            with self.assertRaises(Conflict):
                sp.creative_for_editing(c, s, A, p, self.INSTR)

    # ---------------------------------------------------------------- X10 under the limit
    def test_x10_editing_under_limit(self):
        A, p, b, _ = self.S.studio()
        fill_plan(self.c, A, p)
        rec = {}
        cr = self.creative(A, p, record=rec)
        self.assertFalse([x for x in cr["omitted"] if "left out" in x or "shortened" in x])
        self.assertEqual(rec["omitted"], [])
        self.assertEqual(rec["transmitted"], rec["selected"])
        # A1: the request stores the lists beside `creative`; the rendered package carries none of them
        v, _ = self.first(b)
        req = self.request(b, v)
        self.assertNotIn("creative_refs", req["package"])
        self.assertNotIn('"refs"', req["package"])
        import sqlite3
        con = sqlite3.connect(self.S.tmp / "data" / "cw.sqlite3")
        stored = json.loads(con.execute("SELECT context FROM edit_assist_requests WHERE id=?", (req["id"],)).fetchone()[0])
        con.close()
        self.assertEqual(stored["creative_refs"]["selected"], rec["selected"])


if __name__ == "__main__":
    unittest.main()
