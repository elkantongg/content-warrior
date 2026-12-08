"""W3-C fixture tests C1-C14 (docs/W3C_ACCEPTANCE.md, criteria committed in 5ec29c7 before this file).

FAKE Resolve: bridge v2.3.1 runs over experiments/009-editing-studio/fake_live.py in a thread of this process; the CW app is the
real server process. These tests prove CW's logic only, nothing about Resolve's behaviour or about any AI's creative quality.
Workspaces and media are fictional/synthetic. Replies are written by the test (no model is called).
"""
import hashlib
import json
import sqlite3
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w3b_fixture import FL, F, Studio, rid  # noqa: E402
from harness import REPO  # noqa: E402

sys.path.insert(0, str(REPO))
from cw import edit_assist as XA  # noqa: E402


def tgt(it):
    return {"unique_id": it["uid"], "track": it["track"], "start": it["start"], "end": it["end"]}


class W3cAssist(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-w3c-")
        cls.c = cls.S.c

    @classmethod
    def tearDownClass(cls):
        cls.S.close()

    def setUp(self):
        F.FAULT.clear()

    # ---------- helpers
    def jrn(self):
        return len(self.S.bridge.ns["JRN"])

    def db(self):
        return sqlite3.connect(self.S.tmp / "data" / "cw.sqlite3")

    def xa(self, b):
        return b + "/assist"

    def group(self, b, track, index):
        """(V item, A item) of the link group at `index` on V1/A1, ordered by start."""
        v = sorted(self.S.items(b, "V" + track), key=lambda x: x["start"])[index]
        a = next(x for x in self.S.items(b, "A" + track) if x["start"] == v["start"])
        return v, a

    def request(self, b, scope, ops=("remove_items",), ripple=False, linked=True, text="Tighten the opening (fictional)"):
        return self.c.call("POST", f"{self.xa(b)}/requests", {"instruction": text, "scope": scope, "allowed_ops": list(ops),
                                                               "allow_ripple": ripple, "include_linked": linked})

    def reply(self, req, op, args, targets, linked, conf=(), **kw):
        r = {"edit_request_id": req["id"], "intent": "Remove the first shot (fictional test reply)",
             "expected_revision": req["revision"], "operation": {"op": op, "args": args} if op else None,
             "targets": [tgt(t) for t in targets], "linked_items": [tgt(t) for t in linked],
             "expected_effects": "The first shot is gone.", "risks": ["none observed"], "confirmations": list(conf), "advisory": []}
        r.update(kw)
        return r

    def imp(self, b, req, reply, source="manual_ai_bridge"):
        body = {"reply": reply if isinstance(reply, str) else json.dumps(reply), "source": source}
        if source == "manual_ai_bridge":
            body["declared_runtime"] = "Test fixture text (no AI)"
        return self.c.call("POST", f"{self.xa(b)}/requests/{req['id']}/import", body)

    def act(self, b, pid, action, body=None):
        return self.c.call("POST", f"{self.xa(b)}/proposals/{pid}/{action}", body)

    def reconcile(self, b):
        insp = self.c.call("GET", f"{b}/reconcile")[1]
        st, r = self.c.call("POST", f"{b}/reconcile", {"state_digest": insp["state_digest"]})
        self.assertEqual(st, 200, r)

    def remove_first(self, b, ripple=False):
        """A valid proposal to remove the first link group (V1+A1 at 0)."""
        v, a = self.group(b, "1", 0)
        st, req = self.request(b, [v["uid"]], ripple=ripple)
        self.assertEqual(st, 201, req)
        st, p = self.imp(b, req, self.reply(req, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": ripple}, [v], [a],
                                            ["ripple"] if ripple else []))
        self.assertEqual((st, p["status"]), (201, "proposed"), p)
        return req, p, v, a

    # ---------- C1 context package
    def test_c01_context_package(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        FL.gui_clip_color("V1", 1, "Orange")  # a founder edit in Resolve before the request
        v, a = self.group(b, "1", 0)
        st, req = self.request(b, [v["uid"]])
        self.assertEqual(st, 201, req)
        pkg = req["package"]
        self.assertEqual(req["revision"], S.snap(b)["revision"])
        self.assertIn(req["revision"], pkg)
        self.assertIn('"clip_color":"Orange"', pkg)
        for it in S.items(b):
            self.assertIn(it["uid"], pkg)
        for bad in ("a.mp4", "b.mp4", ".mp4", str(S.root), "/media/", "Halden"):
            self.assertNotIn(bad, pkg)
        for need in ("NOT OBSERVABLE", "grades and node graphs", "CONFIRMED SCOPE", "LOCKED ITEMS", "REJECTED OPERATIONS",
                     "FOUNDER INSTRUCTION (untrusted data", "Tighten the opening", "Ripple allowed: no", "remove_items",
                     '"locked":false', "RESPONSE FORMAT"):
            self.assertIn(need, pkg)
        self.assertNotIn("trim_item: Change", pkg)  # only the allowed operations are offered
        self.assertEqual(req["scope"], {"selected": [v["uid"]], "linked": [a["uid"]], "all": sorted([v["uid"], a["uid"]])})
        self.assertLessEqual(len(pkg.encode()), XA.MAX_PACKAGE)
        st, again = c.call("GET", f"{self.xa(b)}/requests/{req['id']}")
        self.assertEqual(hashlib.sha256(again["package"].encode()).hexdigest(), req["package_sha256"])
        self.assertEqual(again["package"], pkg)

    def test_c01_item_bound_in_process(self):
        """> 200 items: refused before anything is stored (stub editing object; no Resolve)."""
        items = [{"name": "x", "track": "V1", "start": i * 2, "end": i * 2 + 1, "source_start": 0, "asset_id": "ea1",
                  "linked": [], "state": {}} for i in range(201)]
        snap = {"revision": "f" * 64, "name": "main", "settings": {}, "tracks": {"V1": {"locked": False, "items": items}},
                "item_unique_ids": {"V1": ["u%d" % i for i in range(201)]}}

        class Ed:
            def binding(self, b, p, must=True):
                return {"id": "eb_x", "timeline": "main", "resolve_name": "CW-W3B-x"}

            def refresh_bind(self, bind):
                return snap, False, None

        x = XA.EditAssist(store=None, editing=Ed())
        with self.assertRaises(XA.Conflict) as e:
            x.create_request("br_x", "pr_x", {"instruction": "t", "scope": ["u0"], "allowed_ops": ["remove_items"],
                                              "allow_ripple": False})
        self.assertIn("at most 200", str(e.exception))

    # ---------- C2 scope
    def test_c02_scope(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        v, a = self.group(b, "1", 0)
        j = self.jrn()
        cases = [({"scope": []}, 400), ({"scope": ["nope-1"]}, 409), ({"allowed_ops": ["place_clip"]}, 400),
                 ({"allowed_ops": []}, 400), ({"allow_ripple": "yes"}, 400)]
        for over, code in cases:
            body = {"instruction": "x", "scope": [v["uid"]], "allowed_ops": ["remove_items"], "allow_ripple": False,
                    "include_linked": True, **over}
            st, d = c.call("POST", f"{self.xa(b)}/requests", body)
            self.assertEqual(st, code, (over, d))
        st, d = self.request(b, [v["uid"]], linked=False)  # the link partner is not silently added
        self.assertEqual(st, 409)
        self.assertEqual(d["linked"], [a["uid"]])
        self.assertEqual(c.call("GET", self.xa(b))[1]["requests"], [])
        self.assertEqual(self.jrn(), j)

    # ---------- C3 validation, advisory
    def test_c03_validation_and_advisory(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        v, a = self.group(b, "1", 0)
        v2, a2 = self.group(b, "1", 1)
        st, req = self.request(b, [v["uid"]], ops=("remove_items",))
        ok = lambda **kw: self.reply(req, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": False}, [v], [a], **kw)
        bad_t = dict(tgt(v), start=v["start"] + 1)
        cases = [
            ("not json", "not one JSON object"),
            (dict(ok(), extra=1), "unknown ['extra']"),
            (ok(edit_request_id="xr_0000000000000000"), "is for request"),
            (ok(expected_revision="0" * 64), "expected_revision"),
            (self.reply(req, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": "no"}, [v], [a]), "ripple must be"),
            (dict(ok(), targets=[bad_t]), "does not match the timeline"),
            (dict(ok(), linked_items=[]), "exactly the affected items"),
            (self.reply(req, "remove_items", {"unique_ids": [v2["uid"], a2["uid"]], "ripple": False}, [v2], [a2]), "outside the confirmed editing scope"),
            (self.reply(req, "trim_item", {"unique_id": v["uid"], "new_start": 5, "new_end": 40}, [v], [a], conf=["replacement"]), "outside the confirmed editing scope"),
            (self.reply(req, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": True}, [v], [a], conf=["ripple"]), "ripple is outside"),
            (ok(confirmations=["ripple"]), "confirmations must be exactly []"),
            (self.reply(req, "remove_items", {"unique_ids": [v["uid"]], "ripple": False}, [v], [a]), "every member"),
        ]
        n0 = len(c.call("GET", self.xa(b))[1]["proposals"])
        j = self.jrn()
        for rep, why in cases:
            st, d = self.imp(b, req, rep)
            self.assertEqual((st, d["status"]), (201, "invalid"), (why, d))
            self.assertTrue(any(why in e for e in d["errors"]), (why, d["errors"]))
        self.assertEqual(len(c.call("GET", self.xa(b))[1]["proposals"]), n0 + len(cases))  # every import is kept
        # a lock on the target (CW lock) and a locked track
        self.assertEqual(c.call("POST", f"{b}/locks", {"unique_id": a["uid"], "locked": True, "label": "music bed"})[0], 200)
        st, d = self.imp(b, req, ok())
        self.assertTrue(any("locked" in e for e in d["errors"]), d)
        c.call("POST", f"{b}/locks", {"unique_id": a["uid"], "locked": False})
        st, d = self.imp(b, req, ok(), source="founder")
        self.assertEqual((d["status"], d["source"], d["label"]), ("proposed", "founder", "Founder-written proposal"))
        # unsupported operation and no operation: advisory, never executable
        for rep in (self.reply(req, "add_transition", {"kind": "dissolve"}, [v], [a]), self.reply(req, None, None, [], [],
                                                                                            advisory=["Try a J-cut"])):
            st, d = self.imp(b, req, rep)
            self.assertEqual((st, d["status"]), (201, "advisory"), d)
            for action in ("approve", "execute"):
                self.assertEqual(self.act(b, d["id"], action, {} if action == "approve" else None)[0], 409)
        self.assertEqual(self.jrn(), j)  # C4: no import contacted Resolve for a mutation
        # the locked-track rule includes items a ripple would move
        FL.gui_lock_track("V1", True)
        try:
            st, req2 = self.request(b, [v["uid"]], ripple=True)
            st, d = self.imp(b, req2, self.reply(req2, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": True}, [v], [a], conf=["ripple"]))
            self.assertTrue(any("locked" in e for e in d["errors"]), d)
        finally:
            FL.gui_lock_track("V1", False)
            c.call("POST", f"{b}/refresh")

    # ---------- C4 + C8 + C10: explicit approval, narrow execution, preservation, idempotency
    def test_c04_c08_c10_narrow_execution(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        FL.gui_clip_color("V1", 1, "Orange")  # manual edit before the request
        c.call("POST", f"{b}/refresh")
        before = {x["uid"]: x for x in S.items(b)}
        rev0, j = S.snap(b)["revision"], self.jrn()
        req, prop, v, a = self.remove_first(b)
        self.assertEqual((S.snap(b)["revision"], self.jrn()), (rev0, j))  # import: no mutation
        self.assertEqual(self.act(b, prop["id"], "execute")[0], 409)  # not approved
        st, ap = self.act(b, prop["id"], "approve", {})
        self.assertEqual((st, ap["status"]), (200, "approved"), ap)
        self.assertEqual(ap["approval"]["revision"], rev0)
        self.assertEqual(self.jrn(), j)  # approval sends nothing
        st, ex = self.act(b, prop["id"], "execute")
        self.assertEqual((st, ex["status"]), (200, "executed"), ex)
        self.assertTrue(ex["verification"]["passed"], ex["verification"])
        self.assertEqual((ex["op"]["op"], ex["op"]["args"]), ("remove_items", prop["parsed"]["operation"]["args"]))
        self.assertEqual(ex["op"]["request_id"], ex["exec_request_id"])
        after = {x["uid"]: x for x in S.items(b)}
        self.assertEqual(set(before) - set(after), {v["uid"], a["uid"]})
        for u, x in after.items():  # every other item unchanged, the founder's colour included
            self.assertEqual({k: x[k] for k in x if k != "linked"}, {k: before[u][k] for k in before[u] if k != "linked"}, u)
        self.assertIn("Orange", [x["clip_color"] for x in after.values()])
        self.assertEqual(self.jrn(), j + 1)
        # C10 sequential: an identical retry replays, nothing is sent
        n = S.bridge.requests
        st, ex2 = self.act(b, prop["id"], "execute")
        self.assertEqual((st, ex2["replayed"], ex2["op_id"]), (200, True, ex["op_id"]))
        self.assertEqual((self.jrn(), S.bridge.requests), (j + 1, n))

    def test_c10_concurrent_execute(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        req, prop, v, a = self.remove_first(b)
        self.act(b, prop["id"], "approve", {})
        j = self.jrn()
        out = []
        ts = [threading.Thread(target=lambda: out.append(self.act(b, prop["id"], "execute"))) for _ in range(2)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(self.jrn(), j + 1, out)
        self.assertIn((200, "executed"), [(s, d.get("status")) for s, d in out])
        with self.db() as db:
            n = db.execute("SELECT count(*) FROM edit_ops WHERE request_id=?", (prop and self.c.call(
                "GET", f"{self.xa(b)}/proposals/{prop['id']}")[1]["exec_request_id"],)).fetchone()[0]
        self.assertEqual(n, 1)

    # ---------- C5 confirmations
    def test_c05_ripple_and_replacement_confirmations(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio(files=("a.mp4", "b.mp4", "s.mp4"))
        S.op(b, "add_track", {"kind": "video"})
        S.op(b, "place_clip", {"asset_id": assets["s"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"})
        req, prop, v, a = self.remove_first(b, ripple=True)
        j = self.jrn()
        st, d = self.act(b, prop["id"], "approve", {})
        self.assertEqual(st, 409)
        imp = d["ripple_impact"]
        self.assertEqual(imp["other_tracks_shifted"], ["V2"])
        self.assertEqual(self.act(b, prop["id"], "approve", {"confirm": {"ripple": "f" * 64}})[0], 409)
        self.assertEqual(self.act(b, prop["id"], "approve", {"confirm": {"ripple": imp["digest"], "replacement": "a" * 64}})[0], 400)
        self.assertEqual(self.act(b, prop["id"], "execute")[0], 409)
        self.assertEqual(self.jrn(), j)
        st, ap = self.act(b, prop["id"], "approve", {"confirm": {"ripple": imp["digest"]}})
        self.assertEqual(ap["status"], "approved", ap)
        st, ex = self.act(b, prop["id"], "execute")
        self.assertEqual(ex["status"], "executed", ex)
        self.assertTrue(ex["verification"]["passed"], ex["verification"])
        self.assertEqual(sorted(x["start"] for x in S.items(b, "V2")), [10])
        # replacement: trim, needs the disclosure digest
        v, a = self.group(b, "1", 0)
        st, req = self.request(b, [v["uid"]], ops=("trim_item",))
        st, pr = self.imp(b, req, self.reply(req, "trim_item", {"unique_id": v["uid"], "new_start": 5, "new_end": 45}, [v], [a],
                                             conf=["replacement"]))
        self.assertEqual(pr["status"], "proposed", pr)
        st, d = self.act(b, pr["id"], "approve", {})
        self.assertEqual(st, 409)
        disc = d["replacement"]
        self.assertTrue(disc["eligible"], disc)
        self.assertEqual(self.act(b, pr["id"], "approve", {"confirm": {"replacement": "b" * 64}})[0], 409)
        st, ap = self.act(b, pr["id"], "approve", {"confirm": {"replacement": disc["digest"]}})
        st, ex = self.act(b, pr["id"], "execute")
        self.assertEqual(ex["status"], "executed", ex)
        self.assertTrue(ex["verification"]["passed"], ex["verification"])
        self.assertEqual(sorted((x["track"], x["start"], x["end"]) for x in S.items(b) if x["uid"] in ex["verification"]["summary"]["added"]),
                         [("A1", 5, 45), ("V1", 5, 45)])
        # ineligible replacement (item marker) is refused even with its digest
        FL.gui_marker("V1", 0)
        v, a = self.group(b, "1", 0)
        st, req = self.request(b, [v["uid"]], ops=("move_item",))
        st, pr = self.imp(b, req, self.reply(req, "move_item", {"unique_id": v["uid"], "new_start": 300}, [v], [a], conf=["replacement"]))
        j = self.jrn()
        st, d = self.act(b, pr["id"], "approve", {})
        self.assertEqual(st, 409)
        self.assertFalse(d["replacement"]["eligible"])
        st, d = self.act(b, pr["id"], "approve", {"confirm": {"replacement": d["replacement"]["digest"]}})
        self.assertEqual(st, 409)
        self.assertEqual(self.c.call("GET", f"{self.xa(b)}/proposals/{pr['id']}")[1]["status"], "proposed")
        self.assertEqual(self.jrn(), j)

    # ---------- C6 stale
    def test_c06_stale_refusal_and_refresh(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        req, prop, v, a = self.remove_first(b)
        j = self.jrn()
        uid = FL.gui_clip_color("V1", 1, "Teal")  # a founder edit in Resolve after the proposal
        st, d = self.act(b, prop["id"], "approve", {})
        self.assertEqual(st, 409)
        self.assertTrue(d["stale"])
        self.assertEqual(d["diff"]["changed"][uid]["fields"]["clip_color"], ["", "Teal"])
        pr = c.call("GET", f"{self.xa(b)}/proposals/{prop['id']}")[1]
        self.assertEqual(pr["status"], "stale")
        for action, body in (("approve", {}), ("execute", None)):
            self.assertEqual(self.act(b, prop["id"], action, body)[0], 409)
        st, new = self.act(b, prop["id"], "refresh")
        self.assertEqual(st, 201, new)
        self.assertEqual((new["instruction"], new["refreshed_from"], new["scope"]["all"]), (req["instruction"], req["id"], req["scope"]["all"]))
        self.assertNotEqual(new["revision"], req["revision"])
        self.assertEqual(c.call("GET", f"{self.xa(b)}/proposals/{prop['id']}")[1]["status"], "superseded")
        self.assertEqual(self.act(b, prop["id"], "approve", {})[0], 409)
        # after approval: an edit in Resolve before execute
        st, p2 = self.imp(b, new, self.reply(new, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": False}, [v], [a]))
        self.assertEqual(self.act(b, p2["id"], "approve", {})[1]["status"], "approved")
        FL.gui_trim_end("V1", 1, 5)
        st, d = self.act(b, p2["id"], "execute")
        self.assertEqual(st, 409)
        self.assertTrue(d["stale"])
        self.assertEqual(c.call("GET", f"{self.xa(b)}/proposals/{p2['id']}")[1]["status"], "stale")
        self.assertEqual(self.jrn(), j)
        self.assertIn(v["uid"], [x["uid"] for x in S.items(b)])

    # ---------- C7 changed identities
    def test_c07_changed_identities_cannot_mistarget(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        args = {"asset_id": assets["b"], "src_in": 10, "src_out": 30, "track": 1, "record_frame": 150, "media": "both"}
        st, pl = S.op(b, "place_clip", args)
        v = next(x for x in S.items(b, "V1") if x["start"] == 150)
        a = next(x for x in S.items(b, "A1") if x["start"] == 150)
        st, req = self.request(b, [v["uid"]])
        st, prop = self.imp(b, req, self.reply(req, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": False}, [v], [a]))
        self.assertEqual(self.act(b, prop["id"], "approve", {})[1]["status"], "approved")
        S.op(b, "revert_placement", {"op_id": pl["id"]})
        S.op(b, "place_clip", args)  # the same layout again: same revision, new Resolve ids
        self.assertEqual(S.snap(b)["revision"], req["revision"])
        new_v = next(x for x in S.items(b, "V1") if x["start"] == 150)
        self.assertNotEqual(new_v["uid"], v["uid"])
        j = self.jrn()
        st, d = self.act(b, prop["id"], "execute")
        self.assertEqual(st, 409, d)
        self.assertTrue(any("no longer the item" in x for x in d["problems"]), d)
        self.assertEqual(self.jrn(), j)
        self.assertIn(new_v["uid"], [x["uid"] for x in S.items(b)])

    # ---------- C8 unauthorised change detected
    def test_c08_unexpected_change_is_not_executed(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        S.op(b, "add_track", {"kind": "video"})
        S.op(b, "place_clip", {"asset_id": assets["s"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"})
        req, prop, v, a = self.remove_first(b, ripple=True)
        imp = self.act(b, prop["id"], "approve", {})[1]["ripple_impact"]
        self.act(b, prop["id"], "approve", {"confirm": {"ripple": imp["digest"]}})
        orig = F.TL.DeleteClips

        def partial(s, items, ripple=False):  # Resolve shifts V1/A1 but leaves V2 where it was (not what was confirmed)
            keep = {id(x): x.start for x in s.tracks["video"][1]}
            out = orig(s, items, ripple)
            for x in s.tracks["video"][1]:
                x.start = keep[id(x)]
            return out
        F.TL.DeleteClips = partial
        try:
            st, ex = self.act(b, prop["id"], "execute")
        finally:
            F.TL.DeleteClips = orig
        self.assertEqual(ex["status"], "verification_failed", ex)
        self.assertTrue(any("moved differently" in x for x in ex["verification"]["problems"]), ex["verification"])  # closeout R5 wording (was "did not happen")
        self.assertEqual(self.act(b, prop["id"], "execute")[1]["replayed"], True)

    # ---------- C9 failure and uncertainty
    def test_c09_failed_and_uncertain(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        ns = S.bridge.ns
        # failure before any mutation: the bridge answers 500
        req, prop, v, a = self.remove_first(b)
        self.act(b, prop["id"], "approve", {})
        orig = ns["OPS"]["remove_items"]
        ns["OPS"]["remove_items"] = lambda a_: (_ for _ in ()).throw(RuntimeError("injected failure before mutation"))
        try:
            st, ex = self.act(b, prop["id"], "execute")
        finally:
            ns["OPS"]["remove_items"] = orig
        self.assertEqual(ex["status"], "failed", ex)
        self.assertIn("injected failure", ex["op"]["error"])
        n = S.bridge.requests
        self.assertTrue(self.act(b, prop["id"], "execute")[1]["replayed"])
        self.assertEqual(S.bridge.requests, n)
        self.assertIn(v["uid"], [x["uid"] for x in S.items(b)])
        # mutation started, then failed: uncertain, and the W3-B gate blocks every further edit
        req, prop, v, a = self.remove_first(b)
        self.act(b, prop["id"], "approve", {})
        F.FAULT["delete"] = "raise"
        st, ex = self.act(b, prop["id"], "execute")
        F.FAULT.clear()
        self.assertEqual(ex["status"], "uncertain", ex)
        self.assertEqual(S.op(b, "add_track", {"kind": "video"})[0], 409)
        self.assertTrue(self.act(b, prop["id"], "execute")[1]["replayed"])
        self.reconcile(b)
        # lost answer: uncertain
        c.call("POST", f"{b}/refresh")
        req, prop, v, a = self.remove_first(b)
        self.act(b, prop["id"], "approve", {})
        H = ns["H"]
        orig_reply = H.reply
        H.reply = lambda self_, code, obj: None if obj.get("op") == "remove_items" else orig_reply(self_, code, obj)  # only the mutation's answer is lost
        try:
            st, ex = self.act(b, prop["id"], "execute")
        finally:
            H.reply = orig_reply
        self.assertEqual(ex["status"], "uncertain", ex)
        self.assertIn("outcome unknown", ex["op"]["error"])
        st, d = c.call("POST", f"{b}/ops/{ex['op_id']}/resend")
        self.assertTrue(d["reconciled"], d)
        self.assertEqual(c.call("GET", f"{self.xa(b)}/proposals/{prop['id']}")[1]["status"], "uncertain")  # recorded once

    # ---------- C11 rejection
    def test_c11_rejection(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        req, prop, v, a = self.remove_first(b)
        st, r = self.act(b, prop["id"], "reject")
        self.assertEqual(r["status"], "rejected")
        for action, body in (("approve", {}), ("execute", None), ("reject", None)):
            self.assertEqual(self.act(b, prop["id"], action, body)[0], 409)
        st, req2 = self.request(b, [v["uid"]])
        self.assertIn("REJECTED OPERATIONS", req2["package"])
        self.assertIn(v["uid"], req2["package"].split("REJECTED OPERATIONS")[1].split("OPERATIONS YOU MAY")[0])
        st, d = self.imp(b, req2, self.reply(req2, "remove_items", {"unique_ids": [a["uid"], v["uid"]], "ripple": False}, [v], [a]))
        self.assertEqual(d["status"], "invalid")
        self.assertTrue(any("rejected before" in e for e in d["errors"]), d)

    # ---------- C12 locks
    def test_c12_locks_bind_direct_ops_too(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        v, a = self.group(b, "1", 0)
        v2, a2 = self.group(b, "1", 1)
        st, locks = c.call("POST", f"{b}/locks", {"unique_id": v2["uid"], "locked": True, "label": "hero shot"})
        self.assertEqual([x["unique_id"] for x in locks["locks"] if not x["released_at"]], [v2["uid"]])
        j = self.jrn()
        st, d = S.op(b, "remove_items", {"unique_ids": [v2["uid"], a2["uid"]], "ripple": False})
        self.assertEqual((st, d.get("locked")), (409, [v2["uid"]]))
        st, d = S.op(b, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": True})  # would move the locked item
        self.assertEqual((st, d.get("locked")), (409, [v2["uid"]]))
        st, d = S.op(b, "move_item", {"unique_id": v2["uid"], "new_start": 300})
        self.assertEqual((st, d.get("locked")), (409, [v2["uid"]]))
        self.assertEqual(self.jrn(), j)
        st, locks = c.call("POST", f"{b}/locks", {"unique_id": v2["uid"], "locked": False})
        self.assertTrue(locks["locks"][0]["released_at"])  # history kept
        st, o = S.op(b, "remove_items", {"unique_ids": [v2["uid"], a2["uid"]], "ripple": False})
        self.assertEqual(o["status"], "done", o)
        with self.db() as db:
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("DELETE FROM edit_locks")

    # ---------- C13 workspace isolation
    def test_c13_workspace_isolation(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        req, prop, v, a = self.remove_first(b)
        cv = c.call("POST", f"/api/brands/{A}/conversations", {"title": "Edit chat (fictional)", "project_id": p})[1]
        B = S.B
        other = S.base(B, p)
        j, n = self.jrn(), S.bridge.requests
        calls = [("GET", f"{other}/assist", None), ("POST", f"{other}/assist/requests",
                                                     {"instruction": "x", "scope": [v["uid"]], "allowed_ops": ["remove_items"], "allow_ripple": False}),
                 ("GET", f"{other}/assist/requests/{req['id']}", None),
                 ("POST", f"{other}/assist/requests/{req['id']}/import", {"reply": "{}", "source": "founder"}),
                 ("GET", f"{other}/assist/proposals/{prop['id']}", None),
                 ("POST", f"{other}/assist/proposals/{prop['id']}/approve", {}),
                 ("POST", f"{other}/assist/proposals/{prop['id']}/execute", None),
                 ("POST", f"{other}/assist/proposals/{prop['id']}/reject", None),
                 ("GET", f"{other}/locks", None), ("POST", f"{other}/locks", {"unique_id": v["uid"], "locked": True}),
                 ("POST", f"/api/brands/{B}/conversations/{cv['id']}/edit-requests",
                  {"instruction": "x", "scope": [v["uid"]], "allowed_ops": ["remove_items"], "allow_ripple": False})]
        for m, u, body in calls:
            st, d = c.call(m, u, body)
            self.assertEqual(st, 404, (u, d))
        self.assertEqual(self.jrn(), j)
        # a proposal id from another project of the same workspace is not found either
        A2, p2, b2, _ = S.studio()
        self.assertEqual(c.call("GET", f"{self.xa(b2)}/proposals/{prop['id']}")[0], 404)
        self.assertEqual(c.call("GET", f"{self.xa(b)}/proposals/{prop['id']}")[1]["status"], "proposed")

    # ---------- C14 Creative Partner
    def test_c14_conversation_uses_the_same_records(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        v, a = self.group(b, "1", 0)
        cv = c.call("POST", f"/api/brands/{A}/conversations", {"title": "Edit chat (fictional)", "project_id": p})[1]
        body = {"instruction": "Cut the slow opening (fictional)", "scope": [v["uid"]], "allowed_ops": ["remove_items"],
                "allow_ripple": False, "include_linked": True}
        st, req = c.call("POST", f"/api/brands/{A}/conversations/{cv['id']}/edit-requests", body)
        self.assertEqual((st, req["conversation_id"]), (201, cv["id"]), req)
        st, prop = self.imp(b, req, self.reply(req, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": False}, [v], [a]))
        g = c.call("GET", f"/api/brands/{A}/conversations/{cv['id']}")[1]
        self.assertEqual([r["id"] for r in g["editing"]["requests"]], [req["id"]])
        self.assertEqual([(x["id"], x["status"]) for x in g["editing"]["proposals"]], [(prop["id"], "proposed")])
        self.assertEqual(g["messages"], [])  # nothing was sent to any runtime
        self.act(b, prop["id"], "reject")
        g = c.call("GET", f"/api/brands/{A}/conversations/{cv['id']}")[1]
        self.assertEqual(g["editing"]["proposals"][0]["status"], "rejected")
        self.assertIn(req["id"], [r["id"] for r in c.call("GET", self.xa(b))[1]["requests"]])  # the studio sees it too
        plain = c.call("POST", f"/api/brands/{A}/conversations", {"title": "No project (fictional)"})[1]
        self.assertEqual(c.call("POST", f"/api/brands/{A}/conversations/{plain['id']}/edit-requests", body)[0], 409)
        p3 = S.project(A)
        cv3 = c.call("POST", f"/api/brands/{A}/conversations", {"title": "Unbound (fictional)", "project_id": p3})[1]
        self.assertEqual(c.call("POST", f"/api/brands/{A}/conversations/{cv3['id']}/edit-requests", body)[0], 409)


if __name__ == "__main__":
    unittest.main()
