"""W1f-C click-through in headless Google Chrome (tests/cdp.py): C11 safe Markdown and C4 scope confirmation.

Workspaces are FICTIONAL. Replies come from the TEST FIXTURE runtime (labelled "Test fixture (not AI)" in the UI): the
hostile Markdown below is test-supplied text, not AI output. Screenshots go to evidence/w1f_c/screenshots/.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fictional import HALDEN  # noqa: E402
from harness import CHROME, REPO, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

OUT = REPO / "evidence" / "w1f_c"
HOSTILE = """## Three directions

**Bold**, *italic* and `inline code`.

| Option | Feel |
|---|---|
| 1 <br> calm | **slow** |
| 2 | <b onmouseover=alert(1)>x</b> |

- first
  - nested
- second

1. one
2. two

```
<script>window.__pwned = 1</script>
```

<script>window.__pwned = 2</script>
<img src=x onerror="window.__pwned=3">
<iframe src="javascript:window.__pwned=4"></iframe>
[click me](javascript:window.__pwned=5) [data](data:text/html,<script>x</script>) [safe](https://example.com/a)
---
> A quoted line"""

SCENES = [{"id": "sc_ui000001", "title": "Clay", "voiceover": "Wet clay.", "on_screen_text": "", "visual": "Hands.",
           "duration_s": 6, "origin": "founder", "locked": True},
          {"id": "sc_ui000002", "title": "Wheel", "voiceover": "By hand.", "on_screen_text": "", "visual": "Wheel.",
           "duration_s": 6, "origin": "founder"}]


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class W1fCClickThrough(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-w1fc-ui-"))
        cls.replies = cls.tmp / "replies.json"
        cls.replies.write_text("[]")
        os.environ.update(CW_TEST_FIXTURE_RUNTIME="1", CW_TEST_FIXTURE_REPLIES=str(cls.replies))
        try:
            cls.server = Server(cls.tmp / "data")
        finally:
            os.environ.pop("CW_TEST_FIXTURE_RUNTIME", None)
            os.environ.pop("CW_TEST_FIXTURE_REPLIES", None)
        c = cls.c = Client(cls.server)
        c.login()
        # setup (API): a fictional workspace with a project whose draft holds a locked scene and an unlocked one
        cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", {"name": "Clay reel (fictional)"})[1]["id"]
        pl = c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = SCENES
        st, cls.plan = c.call("PUT", f"/api/brands/{cls.A}/projects/{cls.pA}/planning/plans/{pl['id']}",
                              {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        assert st == 200, cls.plan
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp / "data"))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        (OUT / "screenshots").mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def js(self, expr):
        return self.br.eval(expr)

    def open_project_conv(self):
        self.js(f"location.hash = '#/partner?brand={self.A}&project={self.pA}'")
        self.br.wait_route(f"#/partner?brand={self.A}&project={self.pA}")  # W3-B closeout
        self.br.wait("document.querySelector('#conv-new-project')")
        # W2-B (disclosed): wait for the NEW conversation. The previous test's conversation could satisfy the old wait
        # before the new one rendered, and the click then hit a replaced element (flaked once in evidence/w2b/test_run_1.txt)
        self.br.wait("document.querySelector('#conv-new-project')")
        prev = self.js("(document.querySelector('[data-testid=conv-messages]') || {dataset: {}}).dataset.conv || ''")
        self.br.click("#conv-new-project")
        self.br.wait(f"document.querySelector('[data-testid=conv-messages]') && document.querySelector('[data-testid=conv-messages]').dataset.conv !== '{prev}' "
                     "&& !document.querySelector('#conv-mode-propose').disabled")

    def test_a_markdown_rendered_and_safe(self):
        br = self.br
        self.open_project_conv()
        self.replies.write_text(json.dumps([HOSTILE]))
        br.type_into("#conv-text", "Give me three directions.")
        br.click("#conv-send")
        br.wait("document.querySelector('li[data-role=assistant][data-status=ok] [data-md]')")
        q = "document.querySelector('li[data-role=assistant][data-status=ok] [data-md]')"
        counts = self.js(f"""(() => {{ const r = {q}; const n = s => r.querySelectorAll(s).length;
          return {{h4: n('h4'), strong: n('strong'), em: n('em'), code: n('code'), pre: n('pre'), table: n('table'), th: n('th'),
                  ul: n('ul'), ol: n('ol'), nested: n(':scope li ul'), hr: n('hr'), quote: n('blockquote'), br: n('td br'),
                  script: document.querySelectorAll('#main script').length, img: n('img'), iframe: n('iframe'), b: n('b'),
                  handlers: [...r.querySelectorAll('*')].filter(e => [...e.attributes].some(a => a.name.startsWith('on'))).length,
                  links: [...r.querySelectorAll('a')].map(a => [a.getAttribute('href'), a.rel]),
                  pwned: window.__pwned || 0, text: r.innerText}}; }})()""")
        self.assertEqual((counts["h4"], counts["table"], counts["th"], counts["pre"], counts["hr"], counts["quote"]), (1, 1, 2, 1, 1, 1))
        self.assertGreaterEqual(counts["strong"], 2)
        self.assertGreaterEqual(counts["em"], 1)
        self.assertEqual((counts["ul"] >= 2, counts["ol"], counts["nested"], counts["br"]), (True, 1, 1, 1))
        self.assertEqual((counts["script"], counts["img"], counts["iframe"], counts["b"], counts["handlers"], counts["pwned"]),
                         (0, 0, 0, 0, 0, 0))
        self.assertEqual(counts["links"], [["https://example.com/a", "noopener noreferrer"]])
        for shown in ("<script>window.__pwned = 2</script>", "<img src=x onerror=", "javascript:window.__pwned=5", "<iframe"):
            self.assertIn(shown, counts["text"])  # unsafe content is visible as text, not executed
        br.pump(0.3)
        br.screenshot(OUT / "screenshots" / "w1f_c_01_markdown_safe.png")

    def test_b_scope_confirmation(self):
        br = self.br
        self.open_project_conv()
        br.click("#conv-mode-propose")
        self.js("{ const s = document.querySelector('#conv-task'); s.value = 'script'; s.dispatchEvent(new Event('change')); }")
        br.type_into("#conv-text", "Only change scene 2's duration to 4 seconds. Nothing else.")
        br.click("#conv-send")
        br.wait("document.querySelector('[data-testid=scope-confirm]')")
        self.assertIn("Only scene 2 (sc_ui000002, 'Wheel'): duration_s", self.js("document.querySelector('[data-testid=scope-text]').innerText"))
        self.assertEqual(self.js("document.querySelectorAll('li[data-role=user]').length"), 0)  # nothing sent before confirming
        br.pump(0.3)
        br.screenshot(OUT / "screenshots" / "w1f_c_02_scope_confirm.png")
        self.replies.write_text(json.dumps([json.dumps({"request_id": "{request_id}", "summary": "fixture", "ops": [
            {"id": "op1", "op": "update", "section": "scenes", "target": "sc_ui000002", "changes": {"duration_s": 4}}]})]))
        br.click("[data-testid=scope-send]")
        br.wait("document.querySelector('[data-testid=conv-proposal] [data-testid=proposal-scope]')")
        self.assertIn("Narrow scope you confirmed", self.js("document.querySelector('[data-testid=proposal-scope]').innerText"))
        br.pump(0.3)
        br.screenshot(OUT / "screenshots" / "w1f_c_03_scoped_proposal.png")
        # an ambiguous narrowing request is reported, not guessed (the panel re-renders in discuss mode after a send)
        br.click("#conv-mode-propose")
        self.js("{ const s = document.querySelector('#conv-task'); s.value = 'script'; s.dispatchEvent(new Event('change')); }")
        br.type_into("#conv-text", "Only change scene 9's duration.")
        br.click("#conv-send")
        br.wait("document.querySelector('[data-testid=scope-ambiguous]')")
        self.assertIn("scene 9 does not exist", self.js("document.querySelector('[data-testid=scope-ambiguous]').innerText"))
        br.pump(0.3)
        br.screenshot(OUT / "screenshots" / "w1f_c_04_scope_ambiguous.png")


if __name__ == "__main__":
    unittest.main()
