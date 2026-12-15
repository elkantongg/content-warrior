"""F4-B.1R.1 LD1: the next live validation, of bridge 2.4 and the F4-B.1R changes. WRITTEN, NOT APPROVED, NOT RUN LIVE.

It makes new observations on synthetic test patterns in a new project. It does not repeat, correct or requalify F4-B.1, and it refuses F4-B.1's folders.
Every step goes through the session ledger (experiment 014): reading, time left, entry. A step runs once. A failed step closes the session.

  python3 run_live.py open <minutes>          python3 run_live.py status | watch <what> | close <why>
  python3 run_live.py run <step>              python3 run_live.py run V6-cancel --approved "<the founder's words for this one render>"
  python3 run_live.py resume <minutes> <earlier session folder> <the founder's words>       (with CW_LIVE15 set to a new folder)

  step         before it, the founder                                          it checks
  V1-bridge    opens Resolve, starts the bridge (2.4)                          the installed file is the committed one; version; nothing unsettled
  V2-build     -                                                               new project, import, two timelines; readings around them; identity
  V3-switch    -                                                               reading the timeline that is not open: switch reported and set back
  V4-manual    shortens the last clip of v-main in Resolve                     found as a change made in Resolve; v-other identical
  V5-replaced  deletes v-main, duplicates v-other and names the copy v-main    reported as replaced; edit refused until chosen again
  V6-cancel    own approval; looks at the Deliver page afterwards              a real render is cancelled: no deliverable, Resolve has stopped
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(REPO), str(REPO / "tests")]
from harness import Client, Server  # noqa: E402
from cw.editing import BridgeClient, by_uid  # noqa: E402

_s = importlib.util.spec_from_file_location("cw_session", HERE.parent / "014-live-session-control" / "session.py")
ss = importlib.util.module_from_spec(_s)
_s.loader.exec_module(ss)

HOME = Path.home()
ROOT = Path(os.environ.get("CW_BRIDGE_ROOT") or HOME / "Movies" / "CW-W3B")
LIVE = Path(os.environ.get("CW_LIVE15") or HOME / "CW-F4B" / "live-validation")
_C = HOME / "Library/Containers/com.blackmagic-design.DaVinciResolveLite/Data/Library/Application Support"
SCRIPTS = [Path(x) for x in os.environ["CW_SCRIPTS"].split(os.pathsep)] if os.environ.get("CW_SCRIPTS") else [
    _C / "Fusion/Scripts/Utility", _C / "Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility"]
BRIDGE = REPO / "experiments/009-editing-studio/cw_bridge.py"
WANT = "2.4.0"


class Stop(Exception):
    pass


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rid():
    return "er_" + uuid.uuid4().hex[:16]


def state():
    f = LIVE / "state.json"
    return json.loads(f.read_text()) if f.exists() else {}


def save(**kw):
    tmp = LIVE / "state.tmp"
    tmp.write_text(json.dumps(dict(state(), **kw), indent=1, default=str))
    os.replace(tmp, LIVE / "state.json")


def own_folder():
    """Historical evidence is never written to, whatever the environment says."""
    here, old = LIVE.resolve(), (HOME / "CW-F4B" / "live").resolve()
    if here == old or old in here.parents or (REPO / "evidence").resolve() in [here, *here.parents] or "S0" in state().get("results", {}):
        raise Stop("that folder belongs to earlier evidence; use a new one")


def bridge():
    """The running bridge, asked anew in every step: version, instance, nothing unsettled."""
    b = BridgeClient(ROOT)
    if str((b.cfg() or {}).get("version")) != WANT:
        raise Stop("bridge %s is needed, found %s" % (WANT, (b.cfg() or {}).get("version")))
    st, r = b.call("probe", {}, 10)
    if st != 200 or r["result"].get("bridge") != WANT:
        raise Stop("the bridge answers as %s" % (r.get("result") or {}).get("bridge"))
    if r["result"].get("pending_reconciliation"):
        raise Stop("the bridge holds an unsettled operation")
    return r["result"]


class CW:
    def __enter__(self):
        self.server = Server(state().get("cwdata") or LIVE / "cwdata", extra=("--bridge-root", str(ROOT)))
        self.c = Client(self.server)
        self.c.login()
        self.log = open(LIVE / "calls.jsonl", "a")
        return self

    def __exit__(self, *a):
        self.log.close()
        self.server.stop()

    def call(self, m, path, body=None, want=(200, 201, 202)):
        st, d = self.c.call(m, path, body)
        self.log.write(json.dumps({"t": time.time(), "m": m, "path": path, "body": body, "status": st, "answer": d}, default=str) + "\n")
        self.log.flush()
        if want and st not in want:
            raise Stop("%s %s: %s %s" % (m, path.split("/")[-1], st, json.dumps(d, default=str)[:500]))
        return d if want else (st, d)

    @property
    def ed(self):
        s = state()
        return "/api/brands/%s/projects/%s/editing" % (s["workspace"], s["project"])

    def op(self, op, args, want=(200, 201, 202), **kw):
        return self.call("POST", self.ed + "/ops", {"request_id": rid(), "op": op, "args": args, **kw}, want)

    def done(self, *a, **kw):
        d = self.op(*a, **kw)
        if d.get("status") != "done":
            raise Stop("%s: %s %s" % (a[0], d.get("status"), d.get("error")))
        return d

    def raw(self, name):
        """One timeline through the bridge itself, beside the studio's records. Read-only."""
        st, r = BridgeClient(ROOT).call("snapshot", {"project_id": state()["bridge_project"], "timeline": name}, 60)
        if st != 200:
            raise Stop("reading %s: %s" % (name, r.get("error")))
        return r["result"]


# ---------------------------------------------------------------- steps: each returns (reasons it failed, facts)
def v1(_):
    files = [d / "cw_bridge_w3b.py" for d in SCRIPTS]
    why = ["not the committed bridge file: %s" % f.parent.parent.parent.name for f in files if not f.is_file() or sha(f) != sha(BRIDGE)]
    p = bridge()
    save(fake="FAKE" in str(p.get("product")), resolve_version=p.get("version"), bridge_sha256=sha(BRIDGE))
    return why, {"bridge": p["bridge"], "resolve": p.get("version"), "product": p.get("product")}


def v2(_):
    why = []
    with CW() as cw:
        a = cw.call("POST", "/api/brands", {"name": "Live validation (synthetic)"})["id"]
        save(workspace=a)
        save(project=cw.call("POST", "/api/brands/%s/projects" % a, {"name": "Live validation (synthetic)"})["id"])
        d = ROOT / "media" / a
        d.mkdir(parents=True)
        for n, hz in (("p1", 330), ("p2", 550)):  # test patterns with a tone; no footage of the founder
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25", "-f", "lavfi", "-i", "sine=frequency=%d:sample_rate=48000" % hz,
                            "-t", "8", "-threads", "1", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(d / (n + ".mp4"))], check=True, timeout=60)
        bind = cw.call("POST", cw.ed + "/bind", {"create": {"label": "v-" + uuid.uuid4().hex[:6], "fps": "25", "width": 1920, "height": 1080}, "request_id": rid()})
        save(bridge_project=bind["bridge_project_id"], resolve_uid=bind["resolve_uid"])
        ops = [cw.done("import_assets", {"files": ["p1.mp4", "p2.mp4"]})]
        aid = {x["file"].split("/")[-1][:2]: x["asset_id"] for x in cw.call("GET", cw.ed + "/media")["assets"]}
        seg = lambda *k: [{"asset_id": aid[x], "src_in": 0, "src_out": 100} for x in k]  # noqa: E731
        ops += [cw.done("build_timeline", {"timeline": n, "segments": seg(*k)}) for n, k in (("v-main", ("p1", "p2")), ("v-other", ("p2", "p1")))]
        for o in ops:
            r = o["result"].get("resources") or {}
            if r.get("interruptible") is not False or r.get("stopped") or not r.get("samples"):
                why.append("%s: readings around the call are missing or show a problem: %s" % (o["op"], r))
        x = cw.raw("v-main")
        if x["identity"]["project_uid"] != bind["resolve_uid"] or not bind["resolve_uid"]:
            why.append("the answer does not name the registered Resolve project")
        save(uid={"v-main": x["snapshot"]["unique_id"], "v-other": cw.raw("v-other")["snapshot"]["unique_id"]})
        if cw.call("GET", cw.ed)["binding"]["timeline"] != "v-main":
            why.append("v-main is not the chosen timeline")
    return why, {"operations": len(ops)}


def v3(_):
    why = []
    with CW() as cw:
        r = cw.call("POST", cw.ed + "/refresh", {})
        v, facts = r["view"], {}
        facts.update(open_before=v["before"]["name"], switches=v["switches"], restored=v["restored"])
        if v["before"]["name"] != "v-main" and (v["switches"] < 2 or v["restored"] is not True or v["after"] != v["before"] or not r["view_text"]):
            why.append("the switch is not reported or not set back: %s" % v)
        if v["before"]["name"] == "v-main":
            why.append("v-main was open: nothing was tested. Open v-other in Resolve before this step")
        if r["replaced"] or r["identity"]["timeline_unique_id"] != state()["uid"]["v-main"]:
            why.append("another timeline id than at V2")
        save(other_before=cw.raw("v-other")["snapshot"]["revision"], main_before=r["revision"])
    return why, facts


def v4(_):
    why = []
    with CW() as cw:
        r = cw.call("POST", cw.ed + "/refresh", {})
        fields = sorted({f for x in (r["diff"] or {}).get("changed", {}).values() for f in x["fields"]})
        if not r["external"] or "end" not in fields:
            why.append("the manual trim was not found: %s" % fields)
        if r["replaced"]:
            why.append("an edit was taken for a replaced timeline")
        if cw.call("GET", cw.ed)["revisions"][0]["source"] != "external":
            why.append("the manual trim is not logged as made in Resolve")
        if cw.raw("v-other")["snapshot"]["revision"] != state()["other_before"]:
            why.append("v-other changed")
    return why, {"fields_changed": fields}


def v5(_):
    why = []
    with CW() as cw:
        r = cw.call("POST", cw.ed + "/refresh", {})
        if r["identity"]["timeline_unique_id"] == state()["uid"]["v-main"]:
            return ["Resolve still shows the first v-main: nothing was tested"], {}
        if not r["replaced"]:
            why.append("the replaced timeline is not reported")
        st, d = cw.op("add_track", {"kind": "video"}, want=None, expected_revision=r["revision"])
        if st != 409 or "timeline_replaced" not in d:
            why.append("an edit on the replaced timeline was not refused: %s" % st)
        again = cw.raw("v-main")["snapshot"]
        if again["revision"] != r["revision"]:
            why.append("the refused edit changed something")
        cw.call("POST", cw.ed + "/timeline", {"timeline": "v-main"})
        cw.done("add_track", {"kind": "video"}, expected_revision=r["revision"])
        n = cw.raw("v-main")["snapshot"]
        if len(n["tracks"]) != len(again["tracks"]) + 1 or len(by_uid(n)) != len(by_uid(again)):
            why.append("after choosing again: not exactly one empty track was added")
    return why, {"refused_with": st}


def v6(words):
    why = []
    with CW() as cw:
        rev = cw.call("POST", cw.ed + "/refresh", {})["revision"]
        o = cw.op("render", {"output_name": "cancel_test", "width": 1920, "height": 1080, "max_seconds": 60}, expected_revision=rev)
        job = ROOT / "staging" / o["request_id"]
        t0 = time.time()
        while not job.exists() and time.time() - t0 < 20:
            time.sleep(0.05)
        time.sleep(0.3)
        st, ans = cw.call("POST", "%s/ops/%s/cancel" % (cw.ed, o["id"]), {}, want=None)
        t0 = time.time()
        while o["status"] == "pending" and time.time() - t0 < 150:
            time.sleep(0.5)
            o = cw.call("GET", "%s/ops/%s" % (cw.ed, o["id"]))
        r = o.get("result") or {}
        facts = {"cancel_answer": st, "status": o["status"], "stop_reason": r.get("stop_reason"), "render_ended": r.get("render_ended"), "peak_percent": r.get("peak_percent"), "approved": words}
        if st != 200 and o["status"] == "done":
            return ["the render was finished before the cancel: nothing was tested"], facts
        if o["status"] != "cancelled" or r.get("stop_reason") != "cancel_file" or r.get("render_ended") is not True:
            why.append("not recorded as a cancelled render that ended")
        if cw.call("GET", cw.ed)["deliverables"]:
            why.append("a deliverable exists")
    return why, dict(facts, by_eye="whether Resolve's Deliver page shows no running job: founder")


STEPS = {"V1-bridge": (120, v1, None), "V2-build": (300, v2, "V1-bridge"), "V3-switch": (120, v3, "V2-build"), "V4-manual": (120, v4, "V3-switch"),
         "V5-replaced": (180, v5, "V4-manual"), "V6-cancel": (300, v6, "V5-replaced")}


def publish(extra=None):
    """Sanitised: step, verdict, facts. `kind` keeps new observations apart from everything recorded earlier."""
    s, se = state(), ss.Session(LIVE)
    doc = {"what": "Live validation of bridge 2.4 and F4-B.1R on synthetic clips", "kind": "FAKE Resolve: shows the driver only" if s.get("fake", True) else "new live observation",
           "not": "No result of F4-B.1 is repeated, corrected or requalified. F4-B.1 stays failed.", "resolve": s.get("resolve_version"), "bridge_sha256": s.get("bridge_sha256"),
           "steps": s.get("results", {}), "session": {k: v for k, v in se.status().items() if k in ("closed", "elapsed_s", "limit_s", "over_s", "open_step", "attempts")}, "coverage": se.coverage()}
    (LIVE / "results.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    return doc


def run(name, words=None):
    if name not in STEPS:
        raise Stop("no step %r" % name)
    budget, fn, needs = STEPS[name]
    if name == "V6-cancel" and not (words or "").strip():
        raise Stop("V6-cancel renders: it needs the founder's approval for exactly this, in their words")
    se = ss.Session(LIVE)
    st = se.status()  # no ledger, no step
    if needs and needs not in st["done"]:
        raise Stop("%s comes first" % needs)
    if name != "V1-bridge":
        bridge()  # a wrong bridge stops here, before the step is used up
    try:
        with se.step(name, budget):
            if name != "V1-bridge":
                bridge()
            why, facts = fn(words)
            save(results=dict(state().get("results", {}), **{name: {"passed": not why, "reasons": why, "facts": facts}}))
            if why:
                raise Stop("%s failed: %s" % (name, "; ".join(why)))
    except BaseException as e:
        if name in se.status()["tried"] and not isinstance(e, ss.Refused):
            se.close("step %s failed" % name)  # nothing is tried again in this session
        raise
    finally:
        publish()
    print(name, "PASS")


def main(a):
    own_folder()
    if a[:1] == ["open"] and len(a) == 2:
        ss.Session.open(LIVE, float(a[1]) * 60)
    elif a[:1] == ["resume"] and len(a) == 4:
        ss.Session.resume(LIVE, a[2], a[3], float(a[1]) * 60)
        old = Path(a[2]).resolve()
        if (old / "state.json").exists():  # go on with the project that the earlier session made, in the place where its data is
            s = json.loads((old / "state.json").read_text())
            save(**dict(s, cwdata=s.get("cwdata") or str(old / "cwdata")))
    elif a[:1] == ["run"] and len(a) in (2, 4) and a[2:3] in ([], ["--approved"]):
        run(a[1], a[3] if len(a) == 4 else None)
    elif a == ["status"]:
        print(json.dumps(publish(), indent=1))
    elif a[:1] == ["watch"] and len(a) == 2:
        ss.Session(LIVE).watch(a[1])
    elif a[:1] == ["close"] and len(a) == 2:
        ss.Session(LIVE).close(a[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (Stop, ss.Refused) as e:
        sys.exit("STOPPED: %s" % e)
