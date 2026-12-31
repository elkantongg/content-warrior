"""#262: the office page opens the founder's nine current conversations.

Criteria: CHATS in office/board/page.js holds exactly these nine key/address pairs, each once.
"""
import re
import unittest
from pathlib import Path

PAGE = Path(__file__).resolve().parents[1] / "office" / "board" / "page.js"
EXPECTED = {
    "project-lead": "session_01ToXH271xk6mJG3ymN1oeXp",
    "developer": "session_01ToXH27GQQgeHWCPmV58nnD",
    "systems-architect": "session_01ToXH2AD3qGg3JPiQV2pU9Y",
    "qa-engineer": "session_01ToXH26s5i6siWSjhYXrexS",
    "ui-ux-designer": "session_01ToXH281CdTChgjAG1oU6rD",
    "product-strategist": "session_01ToXH28bk2iB99RnTg1N6E6",
    "security-cost-auditor": "session_01ToXH27YPqGeNVCmjczNsnL",
    "operations": "session_01ToXH27HMTAMuVBkzBFkWaE",
    "boardroom": "session_01ToXH2BNhnDxPF9sp3J1RNb",
}


class OfficeChats(unittest.TestCase):
    def test_nine_pairs_exactly(self):
        block = re.search(r"const CHATS = \{(.*?)\}", PAGE.read_text(encoding="utf-8"), re.S).group(1)
        pairs = re.findall(r'"([^"]+)":\s*"([^"]+)"', block)
        self.assertEqual(len(pairs), len(EXPECTED))
        self.assertEqual(dict(pairs), EXPECTED)


if __name__ == "__main__":
    unittest.main()
