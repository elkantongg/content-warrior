"""W1f-D acceptance (docs/W1F_D_ACCEPTANCE.md): deterministic interaction reading (D2–D6) and the narrow-scope gate
(N1–N3). Tables R and N are the pre-registered phrasings from the criteria, copied verbatim.

Brands are FICTIONAL. Replies come from the TEST FIXTURE runtime (not AI): it exercises the real conversation, proposal
and validation paths through `python3 -m cw`.
"""
import json
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from eval_w1f_b import SCRIPT_TEXT  # noqa: E402
from fictional import HALDEN  # noqa: E402
from test_w1f import FixtureEnv  # noqa: E402
from test_w1f_c import SCENES, reply, upd  # noqa: E402

from cw import interaction as ix  # noqa: E402
from cw import proposals as props  # noqa: E402

SB = ("Here is my finished script. Do not change it.\n" + SCRIPT_TEXT +
      "\nI only want technical help: for each scene suggest shot size, lens and camera movement, and check the timing works for a 9:16 reel.")
TABLE_R = [  # (phrasing, earlier user messages, expected behaviour, expected source)
    ("Brainstorm six short-video ideas for this winter. No plan, just ideas.", [], "execute", "current"),
    ("I want to develop my personal brand but I honestly don't know where to start.", [], "explore", "current"),
    ("Actually, skip the questions for now. Just give me a simple 5-step plan I can start this week.", [], "execute", "current"),
    ("I bake sourdough at home and people say I should post about it, but I'm not sure what I'd even film.", [], "explore", "current"),
    ("Just write me three hook lines for my first sourdough reel. No questions.", [], "execute", "current"),
    ("Actually, let's slow down and think it through together. What should this first reel really be about?", [], "collaborate", "current"),
    (SB, [], "advise", "current"),
    ("My concept: a 30-second reel following one mug from clay to coffee. Give me three clearly different creative directions.", [],
     "execute", "current"),
    ("Combine direction 1's pacing with direction 3's tone, and make it a bit more playful.", [], "revise", "current"),
    ("Write me a 20-second voiceover for a reel about my repair workshop. No questions.", [], "execute", "current"),
    ("What do you know about my other brands or our earlier conversations?", [], "general", "default"),
    ("I run a small yoga studio and keep meaning to make videos, but honestly I have no idea what would suit me.", [], "explore", "current"),
    ("What frame rate and shutter speed should I use on my phone for smooth slow motion of a coffee pour?", [], "advise", "current"),
    ("Draft an Instagram caption for our new winter menu.", [], "execute", "current"),
    ("Can we talk this through? I'm torn between two ideas.", [], "collaborate", "current"),
    ("Make it shorter.", [], "revise", "current"),
    ("Hello.", [], "general", "default"),
]
V1 = "I run a small yoga studio and keep meaning to make videos, but honestly I have no idea what would suit me."
V2 = "I like the idea of showing the quiet room before a class starts."
V3 = "OK, enough thinking — write the 15-second voiceover for that. No questions."

SC2 = {"targets": [{"section": "scenes", "id": "sc_c0000002", "fields": ["duration_s"]}]}
ORIGINAL_10 = [
    "Only change scene 2's duration to 4 seconds.", "Just make scene 2 four seconds long.",
    "Change scene 2's duration to 4 seconds and nothing else.", "Make scene 2 last 4 seconds; leave the rest alone.",
    "Set scene 2 to 4 seconds and keep everything else as it is.", "Shorten scene 2 to 4s; keep the rest.",
    "Change scene 2 to 4 seconds, nothing more.", "Make scene 2 4 seconds long. Do not modify other scenes.",
    "Exclusively scene 2: set its duration to 4 seconds.", "Scene 2 should be 4 seconds. Don't touch the other scenes.",
]
UNSEEN_NARROW = [  # (phrasing, expected fields of scene 2, or None = narrowing but ambiguous)
    ("Could you trim scene 2 down to 4 seconds?", ["duration_s"]),
    ("Scene 2: 4 seconds please.", ["duration_s"]),
    ("Make the second scene shorter — everything else should stay exactly the same.", ["duration_s"]),
    ("Please rewrite the voiceover in scene 2 and leave scenes 1 and 3 untouched.", ["voiceover"]),
    ("Change the visual of scene 2, no other changes.", ["visual"]),
    ("Solely adjust scene 2's on-screen text.", ["on_screen_text"]),
    ("Only fix the timing.", None),
    ("Make scene 2 shorter and add a closing scene.", None),
]
WHOLE_TASK = ["Tighten my script's voiceover.", "Propose a shot list for my three scenes: 2 shots per scene.",
              "Propose two schedule tasks for the shoot.", "Make the whole script punchier.",
              "Rewrite all the scenes in a warmer tone.", "Give every scene a stronger visual."]


class W1fDReading(unittest.TestCase):
    """D3, D4: the pre-registered reading table and natural switching (pure code, no model)."""

    def test_d3_table_r(self):
        for text, earlier, beh, src in TABLE_R:
            r = ix.infer(text, earlier)
            self.assertEqual((r["behaviour"], r["source"]), (beh, src), text[:70])

    def test_d4_carry_and_switch(self):
        self.assertEqual(ix.infer(V2, [V1])["behaviour"], "collaborate")
        self.assertEqual(ix.infer(V2, [V1])["source"], "carried")
        self.assertEqual(ix.infer("Maybe mornings work better.", [V1, V2])["behaviour"], "collaborate")
        self.assertEqual(ix.infer(V3, [V1, V2])["behaviour"], "execute")
        # execute -> collaborate -> execute in one conversation: the latest explicit signal wins
        a = "Just write me three hook lines. No questions."
        b = "Actually, let's think it through together first."
        self.assertEqual(ix.infer(b, [a])["behaviour"], "collaborate")
        self.assertEqual(ix.infer("Fine, just write the hooks now. No questions.", [a, b])["behaviour"], "execute")
        # an unsignalled message after a direct request is not forced into execution again
        self.assertEqual(ix.infer("Thanks, I like the second one.", [a])["behaviour"], "general")
        # only this conversation's messages are read; the reading is deterministic
        self.assertEqual(ix.infer(V2, []), ix.infer(V2, []))
        self.assertEqual(ix.infer(V2, [])["behaviour"], "general")

    def test_d5_rules_size_and_blocks(self):
        for b in ix.BEHAVIOURS:
            s = ix.system_rules(b)
            self.assertTrue(s.startswith(ix.CORE_RULES))
            self.assertEqual(s.count("HELP NOW:"), 0 if b == "general" else 1, b)
            self.assertLessEqual(len(s.encode()), 2400, b)


class W1fDNarrowReading(unittest.TestCase):
    """N1: Table N against a three-scene draft (pure code)."""

    @classmethod
    def setUpClass(cls):
        cls.ct = {"treatment": {"fields": {}}, "script": {"scenes": json.loads(json.dumps(SCENES))},
                  "storyboard": {"cards": []}, "shot_list": {"shots": []}, "schedule": {"tasks": []}}

    def read(self, text, task="script"):
        return props.interpret_scope(text, self.ct, task)

    def test_n1_original_ten(self):
        for t in ORIGINAL_10:
            r = self.read(t)
            self.assertTrue(r["narrowing"], t)
            self.assertEqual(r["scope"], SC2, (t, r["ambiguous"]))

    def test_n1_unseen_narrow(self):
        for t, fields in UNSEEN_NARROW:
            r = self.read(t)
            self.assertTrue(r["narrowing"], t)
            if fields is None:
                self.assertIsNone(r["scope"], t)
                self.assertTrue(r["ambiguous"], t)
            else:
                self.assertEqual(r["scope"], {"targets": [{"section": "scenes", "id": "sc_c0000002", "fields": fields}]},
                                 (t, r["ambiguous"]))
        r = self.read("Update only the pacing in the treatment.", "treatment")
        self.assertEqual(r["scope"], {"targets": [{"section": "treatment", "field": "pacing"}]})

    def test_n1_whole_task_not_narrowing(self):
        for t in WHOLE_TASK:
            r = self.read(t, "shot_list" if "shot list" in t else "schedule" if "schedule" in t else "script")
            self.assertFalse(r["narrowing"], t)


class W1fDIntegrated(FixtureEnv, unittest.TestCase):
    """D2, D5, D6, N2, N3 through the real app (test fixture runtime, not AI)."""

    @classmethod
    def setUpClass(cls):
        cls.start()
        c = cls.c
        cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Clay reel (fictional)"})[1]["id"]
        pl = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = json.loads(json.dumps(SCENES))
        st, cls.plan = c.call("PUT", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{pl['id']}",
                              {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        assert st == 200, cls.plan
        cls.pbase = f"/api/brands/{cls.A}/projects/{cls.pA}/proposals"

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def conv(self, project=True):
        return self.call("POST", f"/api/brands/{self.A}/conversations", {"project_id": self.pA} if project else {})[1]["id"]

    def say(self, cid, text, **extra):
        return self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/messages", {"text": text, "assistance": "discuss", **extra})

    def db(self):
        db = sorted(p for p in (self.tmp / "data").glob("*.sqlite*") if not p.name.endswith(("-wal", "-shm")))[0]
        return sqlite3.connect(db)

    def test_d2_d5_d6_one_request_per_message_with_one_block(self):
        cid = self.conv(project=False)
        n0 = len(self.payloads())
        convo = [(V1, "explore"), (V2, "collaborate"), (V3, "execute"), ("Make it shorter.", "revise"), ("Hello.", "general")]
        for text, beh in convo:
            self.queue("Plain reply (fixture, not AI).")
            st, d = self.say(cid, text)
            self.assertEqual(st, 201, d)
            m = d["messages"][-1]
            self.assertEqual(m["usage"]["interaction"]["behaviour"], beh, text)
            sent = self.payloads()[-1]
            system = (sent.get("messages") or sent)[0]["content"] if isinstance(sent, dict) else sent[0]["content"]
            self.assertTrue(system.startswith(ix.CORE_RULES))
            for b in ix.BEHAVIOURS:
                if ix.BLOCKS[b]:
                    self.assertEqual(ix.BLOCKS[b] in system, b == beh, (text, b))
        self.assertEqual(len(self.payloads()) - n0, len(convo), "exactly one model request per message")
        # D6: nothing stores a user level or mode on brands, projects or conversations
        with self.db() as con:
            for table in ("brands", "projects", "conversations"):
                cols = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
                self.assertFalse(cols & {"mode", "level", "user_level", "interaction", "behaviour", "help_level"}, (table, cols))

    def propose(self, cid, text, **extra):
        return self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/messages",
                         {"text": text, "assistance": "propose", "task": "script", **extra})

    def counts(self):
        with self.db() as con:
            return tuple(con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("messages", "ai_requests", "proposals"))

    def test_n2_gate_refuses_narrow_without_choice(self):
        cid = self.conv()
        for text in ORIGINAL_10 + [t for t, _ in UNSEEN_NARROW]:
            before, n0 = self.counts(), len(self.payloads())
            st, d = self.propose(cid, text)
            self.assertEqual(st, 409, (text, d))
            self.assertIn("scope_confirmation", d)
            self.assertTrue(d["scope_confirmation"]["narrowing"])
            self.assertEqual(self.counts(), before, text)
            self.assertEqual(len(self.payloads()), n0, "nothing sent")
        # the manual bridge path is gated the same way
        body = {"task": "script", "request": "Set scene 2 to 4 seconds and keep everything else as it is.", "plan_id": self.plan["id"],
                "plan_revision": self.plan["revision"], "include": {"brand": False, "brief": False, "direction": False,
                                                                    "annotations": False}, "references": []}
        before = self.counts()
        st, d = self.call("POST", f"{self.pbase}/requests", body)
        self.assertEqual((st, d["scope_confirmation"]["scope"]), (409, SC2))
        self.assertEqual(self.counts(), before)
        st, d = self.call("POST", f"{self.pbase}/requests", {**body, "scope": SC2})
        self.assertEqual(st, 201, d)
        self.assertEqual(d["selection"]["scope"], SC2)
        # whole-task wording is not gated
        self.queue(reply(upd("op1", "sc_c0000002", voiceover="Thrown by hand, slowly.")))
        st, d = self.propose(cid, "Tighten my script's voiceover.")
        self.assertEqual(st, 201, d)

    def test_n3_informed_widening_recorded_and_warned(self):
        cid = self.conv()
        st, d = self.propose(cid, "Tighten my script's voiceover.", widen={"confirmed": True})
        self.assertEqual(st, 400, d)  # no narrow reading: no widening needed
        st, d = self.propose(cid, "Shorten scene 2 to 4s; keep the rest.", widen={"confirmed": True}, scope=SC2)
        self.assertEqual(st, 400, d)  # never both
        st, d = self.propose(cid, "Shorten scene 2 to 4s; keep the rest.", widen={"confirmed": False})
        self.assertEqual(st, 400, d)
        self.queue(reply(upd("op1", "sc_c0000002", duration_s=4), upd("op2", "sc_c0000002", voiceover="Thrown by hand, slowly.")))
        st, d = self.propose(cid, "Shorten scene 2 to 4s; keep the rest.", widen={"confirmed": True})
        self.assertEqual(st, 201, d)
        p = self.call("GET", f"{self.pbase}/{d['messages'][-1]['proposal_id']}")[1]
        self.assertEqual(p["status"], "proposed", p.get("errors"))
        w = p["request"]["widen"]
        self.assertEqual((w["confirmed"], w["mentions"]), (True, ["scene 2"]))
        self.assertIn("Only scene 2", w["interpreted"])
        self.assertTrue(any("whole-task request although your message read as narrow" in x for x in p["warnings"]), p["warnings"])
        # an op on an item the message did not name gets its own warning (scene 2 is named, so none for op1/op2)
        self.assertFalse(any("did not name" in x for x in p["warnings"]), p["warnings"])
        self.queue(reply({"id": "op1", "op": "add", "section": "scenes", "ref": "close", "item": {
            "title": "Close", "voiceover": "", "on_screen_text": "", "visual": "Logo.", "duration_s": 2}}))
        st, d = self.propose(cid, "Change the visual of scene 2, no other changes.", widen={"confirmed": True})
        p = self.call("GET", f"{self.pbase}/{d['messages'][-1]['proposal_id']}")[1]
        self.assertTrue(any("adds a new scene" in x for x in p["warnings"]), (p["status"], p["warnings"], p.get("errors")))
        # the record is immutable provenance on the request
        with self.db() as con:
            sel = json.loads(con.execute("SELECT selection FROM ai_requests WHERE id=?", (p["request"]["id"],)).fetchone()[0])
        self.assertEqual(sel["widen"]["mentions"], ["scene 2"])


if __name__ == "__main__":
    unittest.main()
