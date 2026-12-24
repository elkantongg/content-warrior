"""Task #180 (docs/COMPOSER_RESEND_ACCEPTANCE.md R1-R4, R6) in headless Chrome: sending the same words again after a lost
answer. FICTIONAL workspace, TEST FIXTURE runtime; losses are injected by the composer test's fetch wrapper.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_conversation_composer_browser as composer  # noqa: E402

WORDS = "Lost then sent again"


class ComposerResend(composer.ConversationComposer):
    def lose_first(self):  # the server really stores it; the page sees an injected network loss
        self.open_conv()
        self.hold("POST", "/messages")
        self.set_text(WORDS)
        self.br.click("#conv-send")
        self.held(1)
        self.settle(0, "lose")
        self.br.wait("document.querySelector('[data-testid=cc-unknown]')")
        self.assertEqual([m["text"] for m in self.server_user_msgs()], [WORDS])  # server fact

    def send_again(self, how):
        self.br.click("#conv-send")
        self.held(2)
        self.settle(1, how)

    def test_r1_second_send_is_shown_as_sent(self):
        self.lose_first()
        self.unknown_then_unlock()
        self.send_again("pass")
        self.br.wait("document.querySelector('[data-testid=cc-unknown]') || "
                     "(document.querySelector('#conv-text') && document.querySelector('#conv-text').value === '')")
        self.assertIsNone(self.js("document.querySelector('[data-testid=cc-unknown]')"))
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), "")
        self.assertEqual([m["text"] for m in self.server_user_msgs()], [WORDS, WORDS])
        self.assertEqual(self.posts("/messages"), 2)

    def test_r2_one_lost_answer_stays_unknown(self):
        self.lose_first()
        self.br.pump(0.5)
        self.assertTrue(self.js("!!document.querySelector('[data-testid=cc-check]')"))
        self.assertTrue(self.js("document.querySelector('#conv-send').disabled"))
        self.assertEqual(self.posts("/messages"), 1)
        self.assertEqual(len(self.server_user_msgs()), 1)

    def test_r3_second_lost_answer_is_unknown(self):
        self.lose_first()
        self.unknown_then_unlock()
        self.send_again("lose")
        self.br.wait("document.querySelector('[data-testid=cc-unknown][data-attempt=\"2\"]')")
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), WORDS)
        self.assertEqual(self.posts("/messages"), 2)

    def test_r4_failed_read_at_unlock_keeps_the_lock(self):
        self.lose_first()
        self.hold("GET", f"/conversations/{self.cid}")
        self.br.click("[data-testid=cc-unlock-ack]")
        self.br.click("[data-testid=cc-unlock]")
        self.held(2)
        self.settle(1, "inject", 503, {"error": "injected"})
        self.br.wait("document.querySelector('[data-testid=cc-unlock-failed]')")
        self.assertTrue(self.js("document.querySelector('#conv-text').readOnly"))
        self.assertTrue(self.js("document.querySelector('#conv-send').disabled"))
        self.assertEqual(self.posts("/messages"), 1)
        self.br.click("[data-testid=cc-unlock]")
        self.held(3)
        self.settle(2, "pass")
        self.br.wait("document.querySelector('[data-testid=cc-unlocked]')")
        self.assertFalse(self.js("document.querySelector('#conv-text').readOnly"))

    def test_r6_acknowledgement_withdrawn_during_the_read_keeps_the_lock(self):
        self.lose_first()
        self.hold("GET", f"/conversations/{self.cid}")
        self.br.click("[data-testid=cc-unlock-ack]")
        self.br.click("[data-testid=cc-unlock]")
        self.held(2)
        self.br.click("[data-testid=cc-unlock-ack]")  # untick while the read is in flight
        self.settle(1, "pass")
        self.br.wait("window.__cc.done >= 2")
        self.br.pump(0.5)
        self.assertIsNone(self.js("document.querySelector('[data-testid=cc-unlocked]')"))
        self.assertTrue(self.js("document.querySelector('#conv-text').readOnly"))
        self.assertTrue(self.js("document.querySelector('[data-testid=cc-unlock]').disabled"))
        self.br.click("[data-testid=cc-unlock-ack]")  # ticked again, unlocking works
        self.br.click("[data-testid=cc-unlock]")
        self.held(3)
        self.settle(2, "pass")
        self.br.wait("document.querySelector('[data-testid=cc-unlocked]')")


# only the helpers and fixtures are borrowed; the composer's own tests run from their own module
for _name in [n for n in vars(composer.ConversationComposer) if n.startswith("test_")]:
    setattr(ComposerResend, _name, None)

if __name__ == "__main__":
    unittest.main()
