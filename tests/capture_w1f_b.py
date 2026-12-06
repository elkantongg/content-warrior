"""W1f-B screenshots in headless Chrome, FICTIONAL data dir (deleted afterwards).

  python3 tests/capture_w1f_b.py                       # status strip (D1 gap 4); no runtime, nothing sent
  python3 tests/capture_w1f_b.py --runtime-json PATH   # G5: one real message typed in the partner panel (founder-authorised)
"""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cdp import Browser  # noqa: E402
from harness import Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "evidence" / "w1f_b" / "screenshots"
WS = {"name": "Tidecraft Ceramics (fictional)", "description": "FICTIONAL test brand for W1f-B screenshots.",
      "tone_of_voice": "Calm, plain, specific."}


def main(a):
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="cw-w1fb-shot-"))
    data = tmp / "data"
    data.mkdir()
    if a.runtime_json:
        cfg = json.loads(Path(a.runtime_json).expanduser().read_text())
        assert cfg.get("data") == "fictional_only", 'runtime.json must say "data": "fictional_only"'
        shutil.copy(Path(a.runtime_json).expanduser(), data / "runtime.json")
    server = Server(data)
    br = None
    try:
        c = Client(server)
        c.login()
        b = c.call("POST", "/api/brands", WS)[1]["id"]
        p = c.call("POST", f"/api/brands/{b}/projects", {"name": "Clay to coffee reel (fictional)"})[1]["id"]
        br = Browser()
        br.navigate(new_link(data))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        if not a.runtime_json:
            br.eval(f"location.hash = '#/consult?brand={b}&project={p}'")
            br.wait("document.querySelector('[data-testid=flow]')")
            assert br.eval("document.querySelector('[data-testid=flow]').tagName") == "UL"
            assert not br.eval("/\\b[1-5]\\b/.test([...document.querySelectorAll('.flow-n')].map(x => x.textContent).join(''))")
            br.eval("document.querySelector('[data-testid=flow]').scrollIntoView({block: 'start'}); window.scrollBy(0, -120)")
            br.pump(0.3)
            br.screenshot(OUT / "w1f_b_01_unnumbered_status_strip.png")
            print("saved w1f_b_01_unnumbered_status_strip.png")
            return
        br.click("a[data-cap=partner]")
        br.wait("document.querySelector('[data-testid=conv-runtime]')")
        assert br.eval("document.querySelector('[data-testid=conv-runtime]').dataset.mode") == "integrated"
        br.click("#conv-new-ws")
        br.wait("document.querySelector('#conv-text')")
        br.type_into("#conv-text", "Brainstorm three cosy winter reel ideas for a small pottery studio. No plan needed.")
        br.click("#conv-send")
        br.wait("document.querySelector('li[data-role=assistant][data-status]')", timeout=90)
        st = br.eval("document.querySelector('li[data-role=assistant]').dataset.status")
        name = "w1f_b_02_live_groq_reply_in_app.png" if st == "ok" else f"w1f_b_02_live_attempt_{st}.png"
        br.screenshot(OUT / name)
        print("saved", name, "status", st)
    finally:
        if br:
            br.close()
        server.stop()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runtime-json")
    main(ap.parse_args())
