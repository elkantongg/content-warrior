"""W1e A4 evidence: one real round trip through the MANUAL bridge, in two phases, with FICTIONAL data.

  python3 tests/capture_w1e_a4.py prepare   # seeds a fictional workspace, prepares a request in the UI,
                                            # writes evidence/w1e/a4/package.txt
  (a real model reads package.txt and writes its JSON reply to evidence/w1e/a4/reply.txt)
  python3 tests/capture_w1e_a4.py import "<declared tool/model>"
                                            # pastes reply.txt in the UI, reviews, accepts the valid ops

The workspace lives in a temporary folder named in evidence/w1e/a4/a temporary folder (deleted after the run).
Servers and Chrome are started here and stopped by their own PID.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import REPO, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402
from test_w1d import PlanSeed  # noqa: E402
from cdp import Browser  # noqa: E402

OUT = REPO / "evidence" / "w1e" / "a4"
REQUEST = ("Write a 30-second launch script for the three new glazes: 4 to 6 scenes with voiceover, on-screen text and "
           "visuals, plus a shot list linked to the scenes. Keep the brand's calm, plain voice. Tighten the key message.")


class Seed(PlanSeed):
    pass


def shot(br, name, sel=None):
    if sel:
        br.eval(f"document.querySelector({json.dumps(sel)}).scrollIntoView({{block: 'start'}}); window.scrollBy(0, -40)")
        br.pump(0.3)
    (OUT / "screenshots").mkdir(parents=True, exist_ok=True)
    br.screenshot(OUT / "screenshots" / f"a4_{name}.png")


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    Seed.seed_plans()
    c, A, pA = Seed.c, Seed.A, Seed.pA
    st, pl = c.call("POST", f"/api/brands/{A}/projects/{pA}/planning/plans", {"from": "new"})
    assert st == 201, pl
    st, pl = c.call("PUT", f"/api/brands/{A}/projects/{pA}/planning/plans/{pl['id']}",
                    {"revision": 1, "deliverables": [{"key": "treatment"}, {"key": "script"}, {"key": "shot_list"}], "content": pl["content"]})
    assert st == 200, pl
    br = Browser()
    try:
        br.navigate(new_link(Seed.tmp))
        br.wait("document.querySelector('#nav a')")
        br.eval(f"location.hash = '#/partner?brand={A}&project={pA}'")
        br.wait("document.querySelector('#bridge-request')")
        br.type_into("#bridge-request", REQUEST)
        br.click("#bridge-prepare")
        br.wait("document.querySelector('#bridge-package') && document.querySelector('#bridge-package').value.length > 100")
        pkg = br.eval("document.querySelector('#bridge-package').value")
        shot(br, "1_package", "[data-testid=bridge-package-view]")
    finally:
        br.close()
        Seed.server.stop()
    (OUT / "package.txt").write_text(pkg)
    (OUT / "state.json").write_text(json.dumps({"tmp": Seed.tmp, "A": A, "pA": pA, "plan": pl["id"],
                                                "request": re.search(r"Request id: (rq_\w+)", pkg).group(1)}, indent=1))
    print("package:", OUT / "package.txt", len(pkg.encode()), "bytes")


def do_import(declared):
    st = json.loads((OUT / "state.json").read_text())
    reply = (OUT / "reply.txt").read_text()
    server = Server(st["tmp"])
    c = Client(server)
    c.login()
    br = Browser()
    try:
        br.navigate(new_link(st["tmp"]))
        br.wait("document.querySelector('#nav a')")
        br.eval(f"location.hash = '#/partner?brand={st['A']}&project={st['pA']}'")
        br.wait(f"document.querySelector('[data-request={st['request']}] button')")
        br.click(f"[data-request={st['request']}] button")
        br.wait("document.querySelector('#bridge-reply')")
        br.type_into("#bridge-reply", reply)
        br.type_into("#bridge-declared", declared)
        br.click("#bridge-import")
        br.wait("document.querySelector('[data-testid=proposal]')")
        pid = br.eval("document.querySelector('[data-testid=proposal]').dataset.proposal")
        status = br.eval("document.querySelector('[data-testid=proposal]').dataset.status")
        shot(br, "2_review", "[data-testid=proposal]")
        prop = c.call("GET", f"/api/brands/{st['A']}/projects/{st['pA']}/proposals/{pid}")[1]
        result = {"proposal_id": pid, "status": status, "errors": prop["errors"], "warnings": prop["warnings"],
                  "ops": len(prop["parsed"]["ops"]) if prop["parsed"] else 0,
                  "claims": [{"type": x["type"], "check": x["check"]} for x in (prop["parsed"] or {}).get("claims", [])]}
        if status == "proposed":
            br.click("#proposal-accept")  # every op selected by default; the founder may deselect
            br.wait("document.querySelector('[data-testid=proposal-accepted]') || document.querySelector('.error')")
            shot(br, "3_accepted", "[data-testid=proposal]")
            plan = c.call("GET", f"/api/brands/{st['A']}/projects/{st['pA']}/planning/plans/{st['plan']}")[1]
            result["accepted_text"] = br.eval("(document.querySelector('[data-testid=proposal-accepted]') || document.querySelector('.error')).innerText")
            result["plan_revision"] = plan["revision"]
            result["origins"] = sorted({i["origin"] for k in ("script", "shot_list") for i in plan["content"][k]["scenes" if k == "script" else "shots"]})
            br.eval(f"location.hash = '#/plan?brand={st['A']}&project={st['pA']}&plan={st['plan']}'")
            br.wait("document.querySelector('[data-tab=script]')")
            br.click("[data-tab=script]")
            br.wait("document.querySelector('.prov-ai')")
            shot(br, "4_plan_script", "[data-list=scenes]")
        (OUT / "result.json").write_text(json.dumps(result, indent=1))
        print(json.dumps(result, indent=1))
    finally:
        br.close()
        server.stop()


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare()
    else:
        do_import(sys.argv[2])
