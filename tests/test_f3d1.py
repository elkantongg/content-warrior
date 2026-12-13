"""F3-D.1 restriction integrity E1, E2, E4 (docs/F3D1_ACCEPTANCE.md; criteria and controls committed in 2c7bd84 before code).

Real server processes with the TEST FIXTURE runtime (NOT AI) and pasted bridge replies (NOT AI); all data FICTIONAL. Fixed rules only.
"""
import hashlib
import json
import random
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_f3d import PROTECTED, F3dBase, f31  # noqa: E402

from cw import reasoning as rs  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
CTL_PATH = REPO / "tests" / "fixtures" / "f3d1_controls.json"
CTL = json.loads(CTL_PATH.read_text())
EVID = REPO / "evidence" / "f3d1"
S1, S3 = "sc_w2a00001", "sc_w2a00003"
LED = {"entries": [], "facts": [], "decisions": [], "not_recorded": [], "direction": None, "brand_name": "Halden"}
CTX = {"runtime": True, "project": True, "plan": True, "bound": False, "targets": [], "locked": [], "rejected": [], "scope": None,
       "satisfied": []}


def one(text, key, reason):
    raw = json.dumps({"contract": "f3-1", "understanding": {"intent": "general", "help_level": "draft", "deliverable": "", "exclusions": [],
                      "constraints": [], "user_material": [], "premises_used": []}, "needs": [], "reply": "A fictional reply.",
                      "claims": [], "capabilities": [{"key": key, "reason_from_user_words": reason}]})
    con = rs.validate(raw, led=LED, user_texts=[text], current=text, routable=[], cues={}, cap_ctx=CTX)
    c = con["capabilities"][0]
    return con, (c["code"] if c["status"] == "dropped" else "")


def baseline_negated(text, reason):
    """The F3-B V-C2 negation test (punctuation-blind, window 3), reproduced for the E2 comparison only."""
    rt = rs._toks(reason)
    toks = rs._toks(text)
    pos = (" " + " ".join(toks) + " ").find(" " + " ".join(rt) + " ")
    if pos < 0:
        return None
    start = len(" ".join(toks)[:pos].split())
    return rs._negated_at(toks, start, 3) or any(rs.NEG.search(x) for x in rt), toks, start


class F3d1Unit(unittest.TestCase):
    def test_e1_vc21_controls(self):
        self.assertEqual(hashlib.sha256(CTL_PATH.read_bytes()).hexdigest(), "06bb57d81402393effb8859e5be2964b12908ed02cd89feb1d3ea5a8e2dd4655")
        out, bad = {}, []
        for c in CTL["vc2"]:
            con, got = one(c["text"], c["key"], c["reason"])
            self.assertEqual((con["version"], con["vc2"]), ("f3-1", "f3d1-vc2.1"))
            out[c["id"]] = {"expected": c["expect_code"], "got": got}
            if got != c["expect_code"]:
                bad.append((c["id"], got, c["expect_code"]))
        EVID.mkdir(parents=True, exist_ok=True)
        (EVID / "e1_vc21_controls.json").write_text(json.dumps(out, indent=1) + "\n")
        self.assertEqual(len(out), 16)
        self.assertEqual(bad, [])

    def test_e2_property_only_strong_boundaries_lift_a_negation(self):
        rnd = random.Random(1307)
        neg = ["no", "not", "never", "don't", "without", "can't", "none"]
        words = ["rush", "music", "today", "script", "storyboard", "write", "plan", "the", "shot", "list", "edit", "cut", "caption"]
        seps = [" ", ", ", ". ", "; ", ": ", "! ", "? ", " - ", " — ", "\n", " and ", " but "]
        n = {"same": 0, "lifted": 0, "both": 0}
        for i in range(400):
            parts = []
            for _ in range(rnd.randint(2, 6)):
                parts.append(rnd.choice(neg + words + words))
                parts.append(rnd.choice(seps))
            reason = " ".join(rnd.sample(words[3:], 2))
            text = "".join(parts) + reason + "."
            r = baseline_negated(text, reason)
            if r is None:
                continue
            old, toks, start = r
            new = one(text, "plan:script", reason)[1] == "reason_negated"
            self.assertFalse(new and not old, (i, text, reason))  # V-C2.1 never adds a negation
            if old and not new:
                n["lifted"] += 1
                # some strong boundary lies between every in-window negation and the reason
                win = [j for j in range(max(0, start - 3), start) if rs.NEG.search(toks[j])]
                _, segs = rs._segmented(text)
                self.assertTrue(win and all(segs[j] != segs[start] for j in win), (i, text))
            else:
                n["both" if old else "same"] += 1
        self.assertGreaterEqual(sum(n.values()), 300, n)
        self.assertGreater(n["lifted"], 30, n)
        self.assertGreater(n["both"], 10, n)
        (EVID / "e2_property.json").write_text(json.dumps(n) + "\n")


class F3d1Transport(F3dBase, unittest.TestCase):
    T = CTL["text"]

    def counts(self):
        db = self.db()
        have = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        return {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in PROTECTED if t in have}

    def spec(self, needs=(), target=None):
        cap = {"key": self.T["capability"]["key"], "reason": self.T["capability"]["reason"], **({"target": target} if target else {})}
        return {"intent": "general", "help_level": "draft", "deliverable": "", "exclusions": [], "constraints": [], "user_material": [],
                "needs": list(needs), "reply": "A fictional reply (test fixture, not AI).", "deliverables": [], "capabilities": [cap]}

    def cap_of(self, a):
        con = a["grounding"]["contract"]
        if con.get("status") == "refused":
            return ("refused", con.get("code"), [])
        c = con["capabilities"][0]
        return (c["status"], c.get("code"), c.get("sources") or [])

    def expect(self, got, consult):
        if consult:
            self.assertEqual(got[:2], ("dropped", "consultation_only"), got)
            self.assertIn("founder", got[2])
        else:
            self.assertEqual(got[0], "offered", got)

    def test_t1_more_context_integrated(self):
        res = {}
        for consult in (True, False):
            cid = self.conv(project=self.pA)
            a, _, _ = self.turn(cid, self.T["turn"], self.spec(["Need " + S3]), "integrated", consult)
            self.assertEqual(a["grounding"]["contract"]["context_requests"], [S3])
            self.expect(self.cap_of(a), consult)
            self.queue(f31(self.spec()))
            n0 = self.counts()
            st, d = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/messages/{a['id']}/more-context", {"refs": [S3]})
            self.assertEqual(st, 201, d)
            last = [m for m in d["messages"] if m["role"] == "assistant"][-1]
            self.assertEqual(last["usage"]["more_context_of"], a["id"])
            got = self.cap_of(last)
            self.expect(got, consult)
            self.assertEqual(self.counts(), n0)  # context authorises records only: nothing created
            res["T1" if consult else "T1n"] = got
        (EVID / "t1.json").write_text(json.dumps(res) + "\n")

    def test_t2_retry_integrated(self):
        for consult in (True, False):
            cid = self.conv(project=self.pA)
            self.queue(json.dumps({"contract": "f3-1", "reply": "half (fixture, not AI)"}))
            st, d = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/messages",
                              {"text": self.T["turn"], "assistance": "discuss", **({"consult_only": True} if consult else {})})
            self.assertIn(st, (200, 201), d)
            a = [m for m in d["messages"] if m["role"] == "assistant"][-1]
            self.assertIn(a["grounding"]["contract"]["reply_state"], rs.UNREADABLE)
            self.queue(f31(self.spec()))
            st, d = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/messages/{a['id']}/retry", {})
            self.assertEqual(st, 201, d)
            self.expect(self.cap_of([m for m in d["messages"] if m["role"] == "assistant"][-1]), consult)

    def _bridge_refs(self, cid, body):
        st, t = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/bridge", body)
        self.assertEqual(st, 201, t)
        g = json.loads(self.db().execute("SELECT grounding FROM messages WHERE id=?", (t["turn"]["user_message_id"],)).fetchone()[0])
        raw = f31(self.spec(), {"turn": t["turn"]["id"], "revision": t["turn"]["revision"]})
        st, d = self.reply(cid, t["turn"]["id"], raw)
        self.assertIn(st, (200, 201), d)
        return t, g, self.cap_of([m for m in d["messages"] if m["role"] == "assistant"][-1])

    def test_t3_bridge_refs(self):
        revs = {}
        for name, consult, body_consult in (("T3", True, None), ("T3b", True, False), ("T3n", False, None)):
            cid = self.conv(project=self.pA)
            a, _, _ = self.turn(cid, self.T["turn"], self.spec(["Need " + S3]), "bridge", consult)
            self.assertEqual(a["grounding"]["contract"]["context_requests"], [S3])
            body = {"text": self.T["turn"], "refs": [S3], **({} if body_consult is None else {"consult_only": body_consult})}
            t, g, got = self._bridge_refs(cid, body)
            self.assertEqual(bool(g.get("consult_only")), consult, name)
            self.assertEqual(g.get("more_context_refs"), [S3])
            self.expect(got, consult)
            revs[name] = t["turn"]["revision"]
        self.assertEqual(revs["T3"], revs["T3b"])
        self.assertNotEqual(revs["T3"], revs["T3n"])

    def test_t4_context_never_widens_authority(self):
        for tr in ("integrated", "bridge"):
            cid = self.conv(project=self.pA)
            a, _, _ = self.turn(cid, self.T["turn"], self.spec(["Need " + S1]), tr)
            self.assertEqual(a["grounding"]["contract"]["context_requests"], [S1])
            n0 = self.counts()
            if tr == "integrated":
                self.queue(f31(self.spec(target=S1)))
                st, d = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/messages/{a['id']}/more-context", {"refs": [S1]})
                self.assertEqual(st, 201, d)
                self.assertEqual(self.cap_of([m for m in d["messages"] if m["role"] == "assistant"][-1])[:2], ("refused", "locked_target"))
            else:
                st, t = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/bridge", {"text": self.T["turn"], "refs": [S1]})
                self.assertEqual(st, 201, t)
                raw = f31(self.spec(target=S1), {"turn": t["turn"]["id"], "revision": t["turn"]["revision"]})
                st, e = self.reply(cid, t["turn"]["id"], raw)
                self.assertEqual(st, 409, e)
                self.assertTrue(re.search("locked", json.dumps(e)), e)
            self.assertEqual(self.counts(), n0)


if __name__ == "__main__":
    unittest.main()
