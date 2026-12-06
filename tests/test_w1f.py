"""W1f acceptance (docs/W1F_ACCEPTANCE.md): Creative Partner conversations, runtime gate, creative authority.

Brands are FICTIONAL. Replies come from the TEST FIXTURE runtime (CW_TEST_FIXTURE_RUNTIME=1), which is canned or
test-supplied text: it verifies infrastructure only and is never evidence of AI capability (F8 stays BLOCKED).
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fictional import HALDEN, HALDEN_BRIEF, NORTHBOUND  # noqa: E402
from harness import Client, Server  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "evidence" / "w1f"
SCENE = {"id": "sc_user0001", "title": "Opening (founder script)", "voiceover": "We make every mug by hand, one at a time.",
         "on_screen_text": "", "visual": "Hands at the wheel.", "duration_s": 5, "origin": "founder"}


def rows(data, table):
    c = sqlite3.connect(f"file:{data}/cw.sqlite3?mode=ro", uri=True)
    try:
        return c.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
    finally:
        c.close()


class FixtureEnv:
    """Starts the real server with the test fixture runtime; replies are queued in a JSON file."""

    @classmethod
    def start(cls, fixture=True):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-w1f-"))
        cls.replies = cls.tmp / "replies.json"
        cls.log = cls.tmp / "payloads.jsonl"
        cls.replies.write_text("[]")
        cls.fixture = fixture
        cls.spawn()

    @classmethod
    def spawn(cls):
        saved = {k: os.environ.get(k) for k in ("CW_TEST_FIXTURE_RUNTIME", "CW_TEST_FIXTURE_REPLIES", "CW_TEST_FIXTURE_LOG")}
        if cls.fixture:
            os.environ.update(CW_TEST_FIXTURE_RUNTIME="1", CW_TEST_FIXTURE_REPLIES=str(cls.replies), CW_TEST_FIXTURE_LOG=str(cls.log))
        try:
            cls.server = Server(cls.tmp / "data")
        finally:
            for k, val in saved.items():
                if val is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = val
        cls.c = Client(cls.server)
        cls.c.login()

    @classmethod
    def stop(cls):
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, *a, **k):
        return self.c.call(*a, **k)

    def queue(self, *replies):
        self.replies.write_text(json.dumps(list(replies)))

    def payloads(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []


class W1fNoRuntime(FixtureEnv, unittest.TestCase):
    """F10 / CP10: with no authorised runtime nothing is sent; messages are stored as not_sent."""

    @classmethod
    def setUpClass(cls):
        cls.start(fixture=False)

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def test_not_configured_stores_not_sent(self):
        st, sess = self.call("GET", "/api/session")
        rt = sess["ai_runtime"]
        self.assertEqual((rt["mode"], rt["integrated"], rt["model_connected"]), ("not_configured", False, False))
        # W1f-B contract change: the disclosed limits now include the context cap (max_context_kib).
        self.assertEqual(rt["limits"], {"timeout_s": 60, "max_output_tokens": 1200, "retries": 0, "daily_request_cap": 50,
                                        "max_context_kib": 32})
        A = self.call("POST", "/api/brands", HALDEN)[1]["id"]
        st, cv = self.call("POST", f"/api/brands/{A}/conversations", {})
        self.assertEqual(st, 201, cv)
        st, d = self.call("POST", f"/api/brands/{A}/conversations/{cv['id']}/messages", {"text": "Ideas for a first reel?", "assistance": "discuss"})
        self.assertEqual(st, 201, d)
        self.assertEqual([(m["role"], m["status"]) for m in d["messages"]], [("user", "not_sent")])
        self.assertFalse(self.log.exists())


class W1fConversations(FixtureEnv, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.start()
        c = cls.c
        cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        cls.B = c.call("POST", "/api/brands", NORTHBOUND)[1]["id"]
        c.call("PUT", "/api/founder-preferences", {"working_style": "GLOBALNOTE mornings (fictional)", "taste_notes": "", "review_preferences": ""})
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Glaze reel (fictional)"})[1]["id"]
        c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/briefs", {**HALDEN_BRIEF, "base_version": 0})
        st, pl = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans", {"from": "new"})
        assert st == 201, pl
        ct = pl["content"]
        ct["script"]["scenes"] = [dict(SCENE, locked=True)]  # Scenario B: a user-supplied script, locked
        st, pl = c.call("PUT", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{pl['id']}",
                        {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        assert st == 200, pl
        cls.plan = pl

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def conv(self, b, project=None):
        st, d = self.call("POST", f"/api/brands/{b}/conversations", {"project_id": project} if project else {})
        self.assertEqual(st, 201, d)
        return d["id"]

    def send(self, b, cid, text, assistance="discuss", task=None):
        body = {"text": text, "assistance": assistance}
        if task:
            body["task"] = task
        return self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", body)

    def plan_now(self):
        return self.call("GET", f"/api/brands/{self.A}/projects/{self.pA}/planning/plans/{self.plan['id']}")[1]

    # ---------------------------------------------------------------- F3 brainstorm without a plan
    def test_f3_brainstorm_without_project_or_plan(self):
        B = self.B
        before = {t: rows(self.tmp / "data", t) for t in ("projects", "briefs", "plans", "ai_requests", "proposals")}
        cid = self.conv(B)
        st, d = self.send(B, cid, "Brainstorm five winter content ideas. No plan yet.")
        self.assertEqual(st, 201, d)
        self.assertEqual([(m["role"], m["status"]) for m in d["messages"]], [("user", "stored"), ("assistant", "ok")])
        self.assertEqual(d["messages"][1]["runtime"]["mode"], "test_fixture")
        self.assertIsNone(d["messages"][1]["proposal_id"])
        after = {t: rows(self.tmp / "data", t) for t in before}
        self.assertEqual(before, after)  # nothing auto-created (CP3)
        # a proposal from a workspace conversation is refused, nothing created
        st, e = self.send(B, cid, "Make it a plan", "propose", "script")
        self.assertEqual(st, 409, e)
        self.assertEqual({t: rows(self.tmp / "data", t) for t in before}, after)

    # ---------------------------------------------------------------- F4 assistance levels + F7 selective acceptance
    def test_f4_f7_levels_and_selective_accept(self):
        A, pA = self.A, self.pA
        cid = self.conv(A, pA)
        # discuss: the fixture reply contains JSON on purpose; nothing is parsed or applied
        st, d = self.send(A, cid, "What could the next scene be? Just talk.")
        self.assertEqual(st, 201, d)
        self.assertIn('"ops"', d["messages"][-1]["text"])
        self.assertIsNone(d["messages"][-1]["proposal_id"])
        rev0 = self.plan_now()["revision"]
        # propose: a shot-list proposal with three ops; the founder accepts two
        self.queue(json.dumps({"request_id": "{request_id}", "summary": "Three shots for the opening (test fixture).", "ops": [
            {"id": "op1", "op": "add", "section": "shots", "item": {"scene": SCENE["id"], "framing": "Close-up", "movement": "Static (tripod)",
                                                                    "subject": "Hands", "duration_s": 2, "assets": "", "notes": ""}},
            {"id": "op2", "op": "add", "section": "shots", "item": {"scene": SCENE["id"], "framing": "Wide", "movement": "Handheld",
                                                                    "subject": "Studio", "duration_s": 3, "assets": "", "notes": ""}},
            {"id": "op3", "op": "add", "section": "shots", "item": {"scene": SCENE["id"], "framing": "Top-down", "movement": "Slider",
                                                                    "subject": "Glaze", "duration_s": 4, "assets": "", "notes": ""}}]}))
        st, d = self.send(A, cid, "Propose three shots for the opening scene.", "propose", "shot_list")
        self.assertEqual(st, 201, d)
        m = d["messages"][-1]
        self.assertEqual((m["status"], m["assistance"]), ("ok", "propose"))
        pid = m["proposal_id"]
        st, p = self.call("GET", f"/api/brands/{A}/projects/{pA}/proposals/{pid}")
        self.assertEqual(p["status"], "proposed", p)
        self.assertEqual(p["request"]["mode"], "integrated")
        self.assertIn("TEST FIXTURE, not AI", p["label"])
        self.assertEqual(p["op_summary"], "3 × add shot")
        st, r = self.call("POST", f"/api/brands/{A}/projects/{pA}/proposals/{pid}/accept",
                          {"plan_revision": p["request"]["plan_revision"], "selected": [{"op": "op1"}, {"op": "op3"}], "rejected": ["op2"]})
        self.assertEqual(st, 200, r)
        shots = r["plan"]["content"]["shot_list"]["shots"]
        self.assertEqual([(s["framing"], s["origin"]) for s in shots], [("Close-up", "ai_proposal"), ("Top-down", "ai_proposal")])
        self.assertEqual(r["plan"]["revision"], rev0 + 1)
        self.assertEqual(r["plan"]["content"]["script"]["scenes"][0], dict(SCENE, locked=True))  # user script untouched
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "f7_selective_accept.json").write_text(json.dumps({"proposal": pid, "accepted": ["op1", "op3"], "rejected": ["op2"],
                                                                   "shots": shots, "runtime": "test_fixture (not AI)"}, indent=1))

    # ---------------------------------------------------------------- F5 locks and task scope
    def test_f5_locked_script_and_task_scope(self):
        A, pA = self.A, self.pA
        cid = self.conv(A, pA)
        scene_before = self.plan_now()["content"]["script"]["scenes"][0]
        rewrite = {"request_id": "{request_id}", "summary": "Tighter voiceover.", "ops": [
            {"id": "op1", "op": "update", "section": "scenes", "target": SCENE["id"], "changes": {"voiceover": "Handmade. Always."}}]}
        self.queue(json.dumps(rewrite))
        st, d = self.send(A, cid, "Improve my script.", "propose", "script")
        self.assertEqual(st, 201, d)
        st, p = self.call("GET", f"/api/brands/{A}/projects/{pA}/proposals/{d['messages'][-1]['proposal_id']}")
        self.assertEqual(p["status"], "invalid")
        self.assertIn("locked item", p["errors"][0])
        self.assertEqual(self.call("POST", f"/api/brands/{A}/projects/{pA}/proposals/{p['id']}/accept",
                                   {"plan_revision": p["request"]["plan_revision"], "selected": [{"op": "op1"}]})[0], 409)
        # task scope: a shot-list request that edits the script is refused even without a lock
        self.queue(json.dumps({**rewrite, "ops": [{"id": "op1", "op": "remove", "section": "scenes", "target": SCENE["id"]}]}))
        st, d = self.send(A, cid, "Shots please.", "propose", "shot_list")
        st, p = self.call("GET", f"/api/brands/{A}/projects/{pA}/proposals/{d['messages'][-1]['proposal_id']}")
        self.assertEqual(p["status"], "invalid")
        self.assertIn("outside the requested task 'shot_list'", p["errors"][0])
        self.assertEqual(self.plan_now()["content"]["script"]["scenes"][0], scene_before)
        # unlock is an explicit founder save; the lock flag round-trips, and a non-boolean is refused
        pl = self.plan_now()
        base = f"/api/brands/{A}/projects/{pA}/planning/plans/{pl['id']}"
        ct = json.loads(json.dumps(pl["content"]))
        ct["script"]["scenes"][0]["locked"] = "yes"
        self.assertEqual(self.call("PUT", base, {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})[0], 400)
        ct["script"]["scenes"][0].pop("locked")
        st, un = self.call("PUT", base, {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        self.assertEqual(st, 200, un)
        self.assertNotIn("locked", un["content"]["script"]["scenes"][0])
        ct["script"]["scenes"][0]["locked"] = True
        st, re_ = self.call("PUT", base, {"revision": un["revision"], "deliverables": un["deliverables"], "content": ct})
        self.assertEqual((st, re_["content"]["script"]["scenes"][0].get("locked")), (200, True))

    # ---------------------------------------------------------------- F6 rejected proposals
    def test_f6_rejected_not_applied_and_not_reimportable(self):
        A, pA = self.A, self.pA
        cid = self.conv(A, pA)
        op = {"id": "op1", "op": "add", "section": "tasks", "item": {"title": "Book the kiln room (fictional)", "date": None,
                                                                     "depends_on": [], "footage": [], "done": False}}
        self.queue(json.dumps({"request_id": "{request_id}", "summary": "One task.", "ops": [op]}),
                   json.dumps({"request_id": "{request_id}", "summary": "Same task again.", "ops": [dict(op, id="op9")]}))
        st, d = self.send(A, cid, "Schedule something.", "propose", "schedule")
        pid = d["messages"][-1]["proposal_id"]
        base = f"/api/brands/{A}/projects/{pA}/proposals"
        st, p = self.call("POST", f"{base}/{pid}/reject", {})
        self.assertEqual((st, p["status"]), (200, "rejected"))
        before = self.plan_now()
        st, e = self.call("POST", f"{base}/{pid}/accept", {"plan_revision": p["request"]["plan_revision"], "selected": [{"op": "op1"}]})
        self.assertEqual(st, 409, e)
        st, d = self.send(A, cid, "Schedule something.", "propose", "schedule")
        st, p2 = self.call("GET", f"{base}/{d['messages'][-1]['proposal_id']}")
        self.assertEqual(p2["status"], "invalid")
        self.assertIn("rejected earlier", p2["errors"][0])
        self.assertEqual(self.plan_now()["content"], before["content"])

    # ---------------------------------------------------------------- F2 + F9 isolation
    def test_f2_f9_workspace_isolation(self):
        A, B, pA = self.A, self.B, self.pA
        ca, cb = self.conv(A, pA), self.conv(B)
        self.log.write_text("")
        st, d = self.send(A, ca, "Help me plan the glaze reel.")
        self.assertEqual(st, 201, d)
        payload = json.dumps(self.payloads()[-1])
        self.assertIn(HALDEN["name"], payload)
        self.assertIn("Glaze reel (fictional)", payload)
        for s in (NORTHBOUND["name"], B, cb, "GLOBALNOTE"):
            self.assertNotIn(s, payload, s)
        # messages of other conversations are not in the context
        self.send(A, self.conv(A), "SECRET-OTHER-CONVERSATION marker")
        self.send(A, ca, "And the next step?")
        self.assertNotIn("SECRET-OTHER-CONVERSATION", json.dumps(self.payloads()[-1]))
        # lists are per workspace; mismatched ids are 404 and change nothing
        la = {c["id"] for c in self.call("GET", f"/api/brands/{A}/conversations")[1]["conversations"]}
        lb = {c["id"] for c in self.call("GET", f"/api/brands/{B}/conversations")[1]["conversations"]}
        self.assertIn(ca, la)
        self.assertNotIn(ca, lb)
        self.assertFalse(la & lb)
        n = rows(self.tmp / "data", "messages")
        self.assertEqual(self.call("GET", f"/api/brands/{B}/conversations/{ca}")[0], 404)
        self.assertEqual(self.send(B, ca, "x")[0], 404)
        self.assertEqual(self.call("POST", f"/api/brands/{B}/conversations", {"project_id": pA})[0], 404)
        self.assertEqual(rows(self.tmp / "data", "messages"), n)

    def test_f2_restart_keeps_conversations(self):
        A, B = self.A, self.B
        ca, cb = self.conv(A), self.conv(B)
        self.send(A, ca, "Persist me (A)")
        self.send(B, cb, "Persist me (B)")
        snap = {w: self.call("GET", f"/api/brands/{w}/conversations/{c}")[1]["messages"] for w, c in ((A, ca), (B, cb))}
        cls = type(self)
        cls.server.stop()
        cls.spawn()
        for w, c in ((A, ca), (B, cb)):
            self.assertEqual(self.call("GET", f"/api/brands/{w}/conversations/{c}")[1]["messages"], snap[w])

    # ---------------------------------------------------------------- F12 bounds
    def test_f12_bounds(self):
        A = self.A
        cid = self.conv(A)
        self.assertEqual(self.send(A, cid, "x" * 4001)[0], 400)
        self.assertEqual(self.send(A, cid, "  ")[0], 400)
        self.assertEqual(self.call("POST", f"/api/brands/{A}/conversations/{cid}/messages", {"text": "x", "assistance": "execute"})[0], 400)
        self.assertEqual(self.call("POST", f"/api/brands/{A}/conversations/{cid}/messages", {"text": "x", "assistance": "discuss", "task": "script"})[0], 400)
        for i in range(25):
            self.send(A, cid, f"message {i} " + "y" * 3000)
        sent = self.payloads()[-1]
        self.assertLessEqual(len(sent) - 2, 20)  # system + history (<= 20) + last
        self.assertLessEqual(sum(len(m["content"].encode()) for m in sent), 32 * 1024 + 4096)


class W1fDailyCap(FixtureEnv, unittest.TestCase):
    """F12: the app-side daily request cap returns 429 and sends nothing more."""

    @classmethod
    def setUpClass(cls):
        cls.start()

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def test_daily_cap(self):
        A = self.call("POST", "/api/brands", HALDEN)[1]["id"]
        cid = self.call("POST", f"/api/brands/{A}/conversations", {})[1]["id"]
        for i in range(50):
            self.assertEqual(self.call("POST", f"/api/brands/{A}/conversations/{cid}/messages", {"text": f"m{i}", "assistance": "discuss"})[0], 201)
        n = len(self.payloads())
        st, e = self.call("POST", f"/api/brands/{A}/conversations/{cid}/messages", {"text": "one more", "assistance": "discuss"})
        self.assertEqual(st, 429, e)
        self.assertEqual(len(self.payloads()), n)


if __name__ == "__main__":
    unittest.main()
