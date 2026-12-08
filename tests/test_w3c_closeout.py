"""W3-C corrective closeout R1-R6 (independent review of 4235090; docs/W3C_ACCEPTANCE.md "Corrective closeout").

Each test reproduces a reported or audited defect and was run against 4235090 BEFORE the fix (failures kept in
evidence/w3c_closeout/reproduction_before_fix.txt). FAKE Resolve; fictional workspaces; replies written by the tests.
Interleavings are forced deterministically in-process (a second Editing/EditAssist on the same database and bridge root).
"""
import json
import sqlite3
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w3b_fixture import FL, F, Studio, rid  # noqa: E402
from harness import REPO  # noqa: E402
from test_w3c import tgt  # noqa: E402

sys.path.insert(0, str(REPO))
from cw import edit_assist as XA  # noqa: E402
from cw import editing as ED  # noqa: E402
from cw.store import Conflict, Store  # noqa: E402


class SpyLock:
    """The bridge mutation lock. The worker thread's `block_at`-th acquire signals `waiting` and then waits for `gate`
    before it really acquires: the test acts at that exact point (deterministic interleaving)."""

    def __init__(self, block_at=1):
        self.inner, self.waiting, self.gate, self.n, self.block_at = threading.Lock(), threading.Event(), threading.Event(), 0, block_at

    def acquire(self, timeout=-1):
        if threading.current_thread() is not threading.main_thread():
            self.n += 1
            if self.n == self.block_at:
                self.waiting.set()
                self.gate.wait(30)
        return self.inner.acquire(timeout=timeout)

    def release(self):
        self.inner.release()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = Studio(prefix="cw-w3c-close-")
        cls.c = cls.S.c

    @classmethod
    def tearDownClass(cls):
        cls.S.close()

    def setUp(self):
        F.FAULT.clear()

    def jrn(self):
        return len(self.S.bridge.ns["JRN"])

    def local(self):
        """An in-process Editing + EditAssist on the server's database and bridge root (its own bridge lock)."""
        store = Store(self.S.tmp / "data" / "cw.sqlite3")
        e = ED.Editing(store, self.S.tmp / "data", ED.BridgeClient(self.S.root))
        return e, XA.EditAssist(store, e)

    def group(self, b, index=0, track="1"):
        v = sorted(self.S.items(b, "V" + track), key=lambda x: x["start"])[index]
        a = next(x for x in self.S.items(b, "A" + track) if x["start"] == v["start"])
        return v, a

    def proposal(self, b, v, a, ripple=False, approve=True):
        xb = b + "/assist"
        st, req = self.c.call("POST", f"{xb}/requests", {"instruction": "Remove a shot (fictional)", "scope": [v["uid"]],
                                                         "allowed_ops": ["remove_items"], "allow_ripple": ripple, "include_linked": True})
        assert st == 201, req
        rep = {"edit_request_id": req["id"], "intent": "Remove (test text)", "expected_revision": req["revision"],
               "operation": {"op": "remove_items", "args": {"unique_ids": [v["uid"], a["uid"]], "ripple": ripple}},
               "targets": [tgt(v)], "linked_items": [tgt(a)], "expected_effects": "x", "risks": [],
               "confirmations": ["ripple"] if ripple else [], "advisory": []}
        st, p = self.c.call("POST", f"{xb}/requests/{req['id']}/import", {"reply": json.dumps(rep), "source": "founder"})
        assert p["status"] == "proposed", p
        if approve:
            st, d = self.c.call("POST", f"{xb}/proposals/{p['id']}/approve", {})
            if st == 409 and d.get("ripple_impact"):
                st, d = self.c.call("POST", f"{xb}/proposals/{p['id']}/approve", {"confirm": {"ripple": d["ripple_impact"]["digest"]}})
            assert d["status"] == "approved", d
        return p

    def prop(self, b, pid):
        return self.c.call("GET", f"{b}/assist/proposals/{pid}")[1]


class R1LockBypass(Base):
    def test_r1a_revert_placement_respects_locks(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        st, pl = S.op(b, "place_clip", {"asset_id": assets["b"], "src_in": 0, "src_out": 20, "track": 1, "record_frame": 150, "media": "both"})
        placed = pl["result"]["new_items"]
        c.call("POST", f"{b}/locks", {"unique_id": sorted(placed)[0], "locked": True})
        j = self.jrn()
        st, d = S.op(b, "revert_placement", {"op_id": pl["id"]})
        self.assertEqual(st, 409, d)
        self.assertIn("locked", d["error"])
        self.assertEqual(self.jrn(), j)

    def test_r1b_resend_respects_locks(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        v, a = self.group(b, 0)
        H = S.bridge.ns["H"]
        orig = H.reply
        H.reply = lambda self_, code, obj: None if obj.get("op") == "remove_items" else orig(self_, code, obj)
        try:
            st, o = S.op(b, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": False})
        finally:
            H.reply = orig
        self.assertEqual(o["status"], "needs_reconciliation", o)
        # the outcome check would RUN the removal if it never arrived; a lock placed since must stop it
        with sqlite3.connect(S.tmp / "data" / "cw.sqlite3") as db:
            bind = db.execute("SELECT id, brand_id, project_id FROM edit_bindings WHERE project_id=?", (p,)).fetchone()
            db.execute("INSERT INTO edit_locks (binding_id, brand_id, project_id, unique_id, label, locked_at) VALUES (?,?,?,?,?,?)",
                       (*bind, v["uid"], "", "2026-12-08T00:00:00Z"))
        n = S.bridge.requests
        st, d = c.call("POST", f"{b}/ops/{o['id']}/resend")
        self.assertEqual(st, 409, d)
        self.assertIn("locked", d["error"])
        self.assertEqual(S.bridge.requests, n)
        insp = c.call("GET", f"{b}/reconcile")[1]
        c.call("POST", f"{b}/reconcile", {"state_digest": insp["state_digest"]})


class R2Rejection(Base):
    def test_r2_rejecting_an_identical_proposal_stops_an_approved_one(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        v, a = self.group(b, 0)
        p1 = self.proposal(b, v, a)                 # approved
        p2 = self.proposal(b, v, a, approve=False)  # identical operation, still open
        st, r = c.call("POST", f"{b}/assist/proposals/{p2['id']}/reject", {})
        self.assertEqual(r["status"], "rejected")
        j = self.jrn()
        st, d = c.call("POST", f"{b}/assist/proposals/{p1['id']}/execute", {})
        self.assertEqual(st, 409, d)
        self.assertIn("rejected", d["error"])
        self.assertEqual(self.jrn(), j)
        self.assertIn(v["uid"], [x["uid"] for x in S.items(b)])


class R3QueuedAuthority(Base):
    def queued(self, e, fn, block_at):
        """Start `fn` in a thread and return when it is about to take the bridge lock for the `block_at`-th time."""
        e.client.lock = SpyLock(block_at)
        out = {}

        def run():
            try:
                out["ok"] = fn()
            except Exception as ex:  # noqa: BLE001
                out["err"] = ex
        t = threading.Thread(target=run)
        t.start()
        self.assertTrue(e.client.lock.waiting.wait(10))
        return t, out

    def insert_lock(self, p, uid):
        with sqlite3.connect(self.S.tmp / "data" / "cw.sqlite3") as db:
            bind = db.execute("SELECT id, brand_id, project_id FROM edit_bindings WHERE project_id=?", (p,)).fetchone()
            db.execute("INSERT INTO edit_locks (binding_id, brand_id, project_id, unique_id, label, locked_at) VALUES (?,?,?,?,?,?)",
                       (*bind, uid, "", "2026-12-08T00:00:00Z"))

    def test_r3a_direct_op_queued_then_target_locked(self):
        S = self.S
        A, p, b, assets = S.studio()
        v, a = self.group(b, 0)
        e, x = self.local()
        body = {"request_id": rid(), "op": "remove_items", "args": {"unique_ids": [v["uid"], a["uid"]], "ripple": False},
                "expected_revision": S.snap(b)["revision"]}
        t, out = self.queued(e, lambda: e.execute(A, p, body), 1)  # 1st acquire: submission (no bridge read before it)
        self.insert_lock(p, v["uid"])  # committed while the request waits for the bridge
        j = self.jrn()
        e.client.lock.gate.set()
        t.join(30)
        self.assertIsInstance(out.get("err"), ED.Needs, out)
        self.assertIn("locked", str(out["err"]))
        self.assertEqual(self.jrn(), j)

    def test_r3b_proposal_queued_then_target_locked(self):
        S = self.S
        A, p, b, assets = S.studio()
        v, a = self.group(b, 0)
        pr = self.proposal(b, v, a)
        e, x = self.local()
        t, out = self.queued(e, lambda: x.execute(A, p, pr["id"]), 2)  # 1st acquire: the fresh Resolve read; 2nd: submission
        self.insert_lock(p, a["uid"])
        j = self.jrn()
        e.client.lock.gate.set()
        t.join(30)
        self.assertIn("err", out, out)
        self.assertIn("locked", str(out["err"]))
        self.assertEqual(self.jrn(), j)
        self.assertNotEqual(self.prop(b, pr["id"])["status"], "executed")

    def test_r3d_proposal_queued_then_identical_operation_rejected(self):
        S = self.S
        A, p, b, assets = S.studio()
        v, a = self.group(b, 0)
        pr = self.proposal(b, v, a)
        e, x = self.local()
        t, out = self.queued(e, lambda: x.execute(A, p, pr["id"]), 2)
        with sqlite3.connect(S.tmp / "data" / "cw.sqlite3") as db:  # a rejection committed while the execution waits
            bind = db.execute("SELECT id, brand_id, project_id FROM edit_bindings WHERE project_id=?", (p,)).fetchone()
            db.execute("INSERT INTO edit_rejected_ops (binding_id, brand_id, project_id, fingerprint, proposal_id, created_at)"
                       " VALUES (?,?,?,?,?,?)", (*bind, pr["fingerprint"], pr["id"], "2026-12-08T00:00:00Z"))
        j = self.jrn()
        e.client.lock.gate.set()
        t.join(30)
        self.assertIn("rejected", str(out.get("err")), out)
        self.assertEqual(self.jrn(), j)

    def test_r3c_lock_waits_for_an_inflight_mutation(self):
        S = self.S
        A, p, b, assets = S.studio()
        v, a = self.group(b, 0)
        e, x = self.local()
        e.client.lock = SpyLock()
        e.client.lock.inner.acquire()  # a mutation is in flight
        try:
            with self.assertRaises(ED.Busy):
                x.lock(A, p, {"unique_id": v["uid"], "locked": True})
        finally:
            e.client.lock.release()
        self.assertEqual([l["unique_id"] for l in x.lock_list(A, p) if not l["released_at"]], [])


class R4ExecutionRace(Base):
    def test_r4a_second_caller_before_the_op_row_exists(self):
        S = self.S
        A, p, b, assets = S.studio()
        v, a = self.group(b, 0)
        pr = self.proposal(b, v, a)
        e, x = self.local()
        real, seen = e.execute, {}

        def interleaved(b_, p_, body, *args, **kw):  # the first caller is past approved->executing, no edit_ops row yet
            try:
                seen["second"] = x.execute(A, p, pr["id"])
            except Exception as ex:  # noqa: BLE001
                seen["second"] = ex
            seen["status_between"] = self.prop(b, pr["id"])["status"]
            return real(b_, p_, body, *args, **kw)
        e.execute = interleaved
        first = x.execute(A, p, pr["id"])
        self.assertIsInstance(seen["second"], Conflict, seen)
        self.assertEqual(seen["status_between"], "executing")
        self.assertEqual(first["status"], "executed", first)
        self.assertEqual(self.prop(b, pr["id"])["status"], "executed")

    def test_r4b_interrupted_execution_recovered_at_startup(self):
        S = self.S
        A, p, b, assets = S.studio()
        v, a = self.group(b, 0)
        pr = self.proposal(b, v, a)
        with sqlite3.connect(S.tmp / "data" / "cw.sqlite3") as db:  # CW stopped after approved->executing, before sending
            db.execute("UPDATE edit_proposals SET status='executing' WHERE id=?", (pr["id"],))
        e, x = self.local()  # a new process
        self.assertTrue(hasattr(x, "recover"), "no startup recovery for interrupted executions")
        x.recover()
        self.assertEqual(self.prop(b, pr["id"])["status"], "approved")


def mk(items, settings=None):
    """A synthetic snapshot: items = [(uid, track, start, end, extra dict)]."""
    tracks, ids = {}, {}
    for uid, tr, s, e, extra in items:
        tracks.setdefault(tr, {"name": "", "enabled": True, "locked": False, "items": []})["items"].append(
            dict({"name": "c", "track": tr, "start": s, "end": e, "duration": e - s, "source_start": 0, "source_end": e - s,
                  "asset_id": "ea1", "enabled": True, "clip_color": "", "properties": {}, "markers": {}, "state": {},
                  "linked": []}, **extra))
        ids.setdefault(tr, []).append(uid)
    return {"revision": "r", "settings": settings or {"timelineFrameRate": "25"}, "markers": {}, "length": 200, "tracks": tracks,
            "item_unique_ids": ids}


class R5Verification(unittest.TestCase):
    def ripple_case(self, after_items):
        before = mk([("v1", "V1", 0, 50, {"linked": ["A1@0"]}), ("a1", "A1", 0, 50, {"linked": ["V1@0"]}),
                     ("v2", "V1", 50, 100, {"linked": ["A1@50"]}), ("a2", "A1", 50, 100, {"linked": ["V1@50"]}),
                     ("t", "V2", 60, 80, {})])
        after = mk(after_items)
        op = {"op": "remove_items", "args": {"unique_ids": ["v1", "a1"], "ripple": True}}
        return XA.verify(before, after, op, {"confirmation": {}})

    GOOD = [("v2", "V1", 0, 50, {"linked": ["A1@0"]}), ("a2", "A1", 0, 50, {"linked": ["V1@0"]}), ("t", "V2", 10, 30, {})]

    def test_r5a_ripple_good_passes(self):
        self.assertTrue(self.ripple_case(self.GOOD)["passed"], self.ripple_case(self.GOOD))

    def test_r5b_ripple_duration_changed(self):
        bad = [("v2", "V1", 0, 40, {"linked": ["A1@0"], "duration": 50, "source_end": 50}), self.GOOD[1], self.GOOD[2]]  # only `end` differs
        self.assertFalse(self.ripple_case(bad)["passed"])

    def test_r5c_ripple_wrong_link(self):
        bad = [("v2", "V1", 0, 50, {"linked": ["A1@50"]}), self.GOOD[1], self.GOOD[2]]
        self.assertFalse(self.ripple_case(bad)["passed"])

    def test_r5d_ripple_link_partner_dropped(self):
        bad = [("v2", "V1", 0, 50, {"linked": []}), ("a2", "A1", 0, 50, {"linked": []}), self.GOOD[2]]
        self.assertFalse(self.ripple_case(bad)["passed"])

    def replacement_case(self, new_items):
        before = mk([("v1", "V1", 0, 50, {"linked": ["A1@0"], "clip_color": "Teal", "properties": {"Pan": 1.0}}),
                     ("a1", "A1", 0, 50, {"linked": ["V1@0"], "clip_color": "Teal"}), ("w", "V1", 100, 150, {})])
        after = mk(new_items + [("w", "V1", 100, 150, {})])
        disc = {"group": [{"unique_id": "v1", "track": "V1"}, {"unique_id": "a1", "track": "A1"}],
                "pieces": [{"start": 5, "src_in": 5, "src_out": 45}]}
        op = {"op": "trim_item", "args": {"unique_id": "v1", "new_start": 5, "new_end": 45}}
        return XA.verify(before, after, op, {"confirmation": {"replacement": disc}})

    def new(self, **over):
        v = {"linked": ["A1@5"], "clip_color": "Teal", "properties": {"Pan": 1.0}, "source_start": 5, "source_end": 45}
        a = {"linked": ["V1@5"], "clip_color": "Teal", "source_start": 5, "source_end": 45}
        v.update(over.get("v", {}))
        a.update(over.get("a", {}))
        return [("n1", "V1", 5, 45, v), ("n2", "A1", 5, 45, a)]

    def test_r5e_replacement_good_passes(self):
        r = self.replacement_case(self.new())
        self.assertTrue(r["passed"], r)

    def test_r5f_replacement_wrong_source(self):
        self.assertFalse(self.replacement_case(self.new(v={"source_start": 9, "source_end": 49}))["passed"])

    def test_r5g_replacement_not_relinked(self):
        self.assertFalse(self.replacement_case(self.new(v={"linked": []}, a={"linked": []}))["passed"])

    def test_r5h_replacement_attributes_not_carried(self):
        self.assertFalse(self.replacement_case(self.new(v={"clip_color": "", "properties": {"Pan": 0.0}}))["passed"])

    def test_r5i_replacement_other_asset(self):
        self.assertFalse(self.replacement_case(self.new(a={"asset_id": "ea2"}))["passed"])


class R6AfterVerificationFailure(Base):
    def test_r6_verification_failure_blocks_further_assisted_edits_until_acknowledged(self):
        S, c = self.S, self.c
        A, p, b, assets = S.studio()
        S.op(b, "add_track", {"kind": "video"})
        S.op(b, "place_clip", {"asset_id": assets["s"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"})
        v, a = self.group(b, 0)
        pr = self.proposal(b, v, a, ripple=True)
        orig = F.TL.DeleteClips

        def partial(s, items, ripple=False):
            keep = {id(x): x.start for x in s.tracks["video"][1]}
            out = orig(s, items, ripple)
            for x in s.tracks["video"][1]:
                x.start = keep[id(x)]
            return out
        F.TL.DeleteClips = partial
        try:
            ex = c.call("POST", f"{b}/assist/proposals/{pr['id']}/execute", {})[1]
        finally:
            F.TL.DeleteClips = orig
        self.assertEqual(ex["status"], "verification_failed", ex)
        v, a = self.group(b, 0)
        nxt = self.proposal(b, v, a, approve=False)
        j = self.jrn()
        st, d = c.call("POST", f"{b}/assist/proposals/{nxt['id']}/approve", {})
        self.assertEqual(st, 409, d)
        self.assertIn("acknowledge", d["error"])
        self.assertEqual(self.jrn(), j)
        st, ack = c.call("POST", f"{b}/assist/proposals/{pr['id']}/acknowledge", {})
        self.assertEqual((st, bool(ack.get("acknowledged_at"))), (200, True), ack)
        self.assertEqual(ack["status"], "verification_failed")  # the record is not rewritten
        st, d = c.call("POST", f"{b}/assist/proposals/{nxt['id']}/approve", {})
        self.assertEqual((st, d.get("status")), (200, "approved"), d)


if __name__ == "__main__":
    unittest.main()
