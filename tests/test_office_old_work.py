"""Rules for old and unlisted work on the office page that no test held (issue #267; acceptance #199, G1).

Stand-in records of GitHub only; office/board/model.js and office/ledger.js run unchanged, driven as in tests/test_office_states.py.
These tests are no live observation.
"""
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_office_states as S  # noqa: E402  (its class is not imported by name, so that it does not run twice)

T = S.T


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class OldWork(unittest.TestCase):
    ROOT, js, show, states = S.Unseen.ROOT, S.Unseen.js, S.Unseen.show, S.Unseen.states
    published, seen, node = S.Unseen.published, S.Unseen.seen, S.Unseen.node

    def test_a_newer_record_on_one_item_does_not_revive_an_ended_record_on_another(self):
        # ECHO's probe on pull request #258, across two items. Neither the ledger nor the page lists #196 or #233.
        # ECHO's record is older than the publication, which did not take it, so it has ended; NEO's is newer.
        led = {**self.published([]), "made": S.stamp(5000)}
        ended = S.record("qa-engineer", "reviewing", 6000, 6009)
        for minutes in (1441, 4000):
            newer = (233, *S.record("developer", "working", minutes, minutes + 9)[1:])
            for name, comments, neo, title in [("the ended record alone", [ended], "available", "Idle"), ("with a newer one on #233", [ended, newer], "unverified", "Unknown")]:
                with self.subTest(name, minutes=minutes):
                    m = self.seen(led, comments=comments)
                    self.assertEqual((self.states(m), m["office"]["title"]), (S.eight("available", NEO=neo), title))
                    self.assertNotIn("#196", m["office"]["text"])

    def test_a_closed_issue_ends_an_old_record_on_its_open_task_pull_request(self):
        # The record is on pull request #197, which stays open, and is older than a day: only the close of #196 ends it.
        comments = [(197, *S.record("qa-engineer", "reviewing", 3000, 3009)[1:])]
        closed = T.issue(196, "cw:direct", state="closed", closed_at=T.ago(2000))
        m = self.show([T.lock(at=T.ago(20000))], [closed], [(197, "claude/cw-task-196", {})], comments)
        self.assertEqual((self.states(m), m["office"]["title"]), (S.eight("available"), "Idle"))
        self.assertNotIn("ended without proof", str(m["team"]))


if __name__ == "__main__":
    unittest.main()
