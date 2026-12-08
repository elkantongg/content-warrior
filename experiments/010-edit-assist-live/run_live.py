"""W3-C live verification driver (criteria LC1-LC9 and the reviewed live plan in docs/W3C_ACCEPTANCE.md).
RUN ONLY WITH FOUNDER APPROVAL (given session 33: fixture copy, live mutations in one new CW-W3B- project, one GUI edit).

Every step goes through Content Warrior's HTTP API (a CW server started here with --bridge-root ~/Movies/CW-W3B) against the
INSTALLED bridge v2.3.1 (sha checked, never installed or changed). Proposals are founder-written test text or manual-bridge
replies with a declared fixture tool: nothing here is AI. No render, no still.

  phase1  preservation baseline, fixture copy, new project, LC1-LC4, LC6-LC9, then LC5's two proposals; stops for the GUI edit.
  phase2  after the founder's GUI edit: LC5, preservation check, resource observation.
A stop rule (unexpected journal growth, a reconciliation flag, an authority violation) ends the phase at once; every attempt
is kept in <run>/results.json. Output: experiments/010-edit-assist-live/out/ (cwdata and media gitignored).
"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO))
from harness import Client, Server  # noqa: E402

sys.path.insert(0, str(HERE))
import checks as K  # noqa: E402

HOME = Path.home()
ROOT = Path(os.environ.get("CW_BRIDGE_ROOT") or HOME / "Movies" / "CW-W3B")  # env overrides: dry_run.py only
SRC_MEDIA = HOME / "Movies" / "CW-EXP004" / "media"
_C = HOME / "Library" / "Containers" / "com.blackmagic-design.DaVinciResolveLite" / "Data" / "Library" / "Application Support"
SCRIPTS = [Path(os.environ["CW_W3C_SCRIPTS"])] if os.environ.get("CW_W3C_SCRIPTS") else [_C / "Fusion" / "Scripts" / "Utility", _C / "Blackmagic Design" / "DaVinci Resolve" / "Fusion" / "Scripts" / "Utility"]
BRIDGE_SRC = REPO / "experiments" / "009-editing-studio" / "cw_bridge.py"
FIX = {"F1": "F1_land25_h264.mp4", "F3": "F3_port30_h264_noaudio.mp4", "F6": "F6_endcard25_h264.mp4"}
OUTBASE = Path(os.environ.get("CW_W3C_OUT") or HERE / "out")
RUN_TXT = OUTBASE / "run.txt"
TREES = [Path(x) for x in os.environ["CW_W3C_TREES"].split(":")] if os.environ.get("CW_W3C_TREES") else [REPO / "experiments" / "008-editing-engine" / "out", REPO / "experiments" / "009-editing-studio" / "out", HOME / "Movies" / "CW-W3A"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def jsha(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True, default=str).encode()).hexdigest()


def jload(p, d=None):
    try:
        return json.loads(Path(p).read_text())
    except FileNotFoundError:
        return d


def jsave(p, o):
    Path(p).write_text(json.dumps(o, indent=1, default=str))


def run_dir():
    return OUTBASE / RUN_TXT.read_text().strip()


def state():
    return jload(run_dir() / "state.json", {})


def save_state(**kw):
    s = state()
    s.update(kw)
    jsave(run_dir() / "state.json", s)


class Stop(Exception):
    pass


def record(test, passed, **ev):
    p = run_dir() / "results.json"
    r = jload(p, {})
    r.setdefault(test, {"attempts": []})["attempts"].append(dict(ev, passed=bool(passed), t=time.strftime("%H:%M:%S")))
    r[test]["passed"] = bool(passed)
    jsave(p, r)
    print("%-6s %s%s" % (test, "PASS" if passed else "FAIL", "" if passed else "  " + "; ".join(map(str, ev.get("reasons") or []))[:400]))
    return passed


def rid():
    return "er_" + uuid.uuid4().hex[:16]


def journal():
    return jload(ROOT / "state" / "journal.json", {})


def preservation():
    """Hashes of everything that must stay as it was (the reviewed plan's list). Sections are compared key by key."""
    reg = jload(ROOT / "state" / "registry.json", {})
    out = {"registry_projects": {k: jsha(v) for k, v in reg.get("projects", {}).items()},
           "registry_assets": {k: jsha(v) for k, v in reg.get("assets", {}).items()},
           "journal": {k: jsha(v) for k, v in journal().items()},
           "bridge_files": {}, "scripts": {}, "trees": {}}
    for sub in ("state/pre", "media", "staging", "cancel"):
        for f in sorted(glob.glob(str(ROOT / sub / "**" / "*"), recursive=True)):
            if os.path.isfile(f):
                out["bridge_files"][os.path.relpath(f, ROOT)] = sha(f)
    for d in SCRIPTS:
        for f in sorted(glob.glob(str(d / "*"))):
            if os.path.isfile(f):
                out["scripts"][f] = sha(f)
    for t in TREES:
        for f in sorted(glob.glob(str(t / "**" / "*"), recursive=True)):
            if os.path.isfile(f):
                out["trees"][f] = sha(f)
    return out


def resources(label):
    """One lightweight observation (two `top` samples one second apart; the second is the interval CPU%), no monitoring."""
    pids = {}
    cfg = jload(ROOT / "bridge.json", {}) or {}
    if cfg.get("parent_pid"):
        pids["resolve"] = cfg["parent_pid"]
    if cfg.get("pid"):
        pids["bridge_fuscript"] = cfg["pid"]
    if state().get("cw_pid"):
        pids["cw_server"] = state()["cw_pid"]
    obs = {"label": label, "t": time.strftime("%H:%M:%S")}
    for name, pid in pids.items():
        r = subprocess.run(["top", "-l", "2", "-s", "1", "-pid", str(pid), "-stats", "pid,cpu,mem,threads"], capture_output=True,
                           text=True, timeout=20).stdout.strip().splitlines()
        rows = [ln.split() for ln in r if ln.strip().startswith(str(pid))]
        obs[name] = {"pid": pid, "cpu_percent": rows[-1][1] if rows else None, "mem": rows[-1][2] if rows else None,
                     "threads": rows[-1][3] if rows else None}
    la = subprocess.run(["sysctl", "-n", "vm.loadavg"], capture_output=True, text=True).stdout.strip()
    obs["loadavg"] = la
    s = state().get("resources", [])
    save_state(resources=s + [obs])
    return obs


class CW:
    def __enter__(self):
        self.server = Server(run_dir() / "cwdata", extra=("--bridge-root", str(ROOT)))
        self.c = Client(self.server)
        self.c.login()
        save_state(cw_pid=getattr(self.server, "proc", None) and self.server.proc.pid)
        self.log = open(run_dir() / "calls.jsonl", "a")
        return self

    def __exit__(self, *a):
        self.log.close()
        self.server.stop()
        save_state(cw_pid=None)

    def call(self, method, path, body=None):
        st, d = self.c.call(method, path, body)
        self.log.write(json.dumps({"t": time.time(), "method": method, "path": path, "body": body, "status": st, "answer": d},
                                  default=str) + "\n")
        self.log.flush()
        return st, d

    @property
    def b(self):
        s = state()
        return f"/api/brands/{s['A']}/projects/{s['pA']}/editing"

    @property
    def xb(self):
        return self.b + "/assist"

    def op(self, op, args, **kw):
        body = {"request_id": rid(), "op": op, "args": args, **kw}
        if op not in ("import_assets", "build_timeline"):
            body["expected_revision"] = self.live()["revision"]
        st, d = self.call("POST", f"{self.b}/ops", body)
        while isinstance(d, dict) and d.get("status") == "pending":
            time.sleep(1)
            d = self.call("GET", f"{self.b}/ops/{d['id']}")[1]
        return st, d

    def live(self):
        """Resolve's timeline read directly from the bridge (read-only `snapshot`), independent of CW's stored copy."""
        from cw.editing import BridgeClient
        bind = self.call("GET", self.b)[1].get("binding") or {}
        st, r = BridgeClient(ROOT).call("snapshot", {"project_id": bind.get("bridge_project_id"), "timeline": bind.get("timeline")}, 60)
        if st != 200:
            raise Stop("live snapshot failed: %s %s" % (st, r))
        return r["result"]["snapshot"]

    def probe(self):
        from cw.editing import BridgeClient
        st, r = BridgeClient(ROOT).call("probe", {}, 10)
        return r.get("result") if st == 200 else {"error": r}

    def items(self, snap, track):
        return sorted((dict(d, uid=u) for u, d in zip(snap["item_unique_ids"].get(track, []), snap["tracks"].get(track, {}).get("items", []))),
                      key=lambda x: x["start"])

    def group(self, snap, start, track="1"):
        v = next(x for x in self.items(snap, "V" + track) if x["start"] == start)
        a = next((x for x in self.items(snap, "A" + track) if x["start"] == start), None)
        return v, a

    def request(self, scope, ops=("remove_items",), ripple=False, text="Targeted edit (fictional, live check)"):
        return self.call("POST", f"{self.xb}/requests", {"instruction": text, "scope": scope, "allowed_ops": list(ops),
                                                         "allow_ripple": ripple, "include_linked": True})

    def reply(self, req, op, args, v, a, conf=()):
        t = lambda x: {"unique_id": x["uid"], "track": x["track"], "start": x["start"], "end": x["end"]}  # noqa: E731
        return {"edit_request_id": req["id"], "intent": "Live check edit (founder-written test text, not AI)",
                "expected_revision": req["revision"], "operation": {"op": op, "args": args}, "targets": [t(v)],
                "linked_items": [t(a)] if a else [], "expected_effects": "As the operation states.", "risks": ["none"],
                "confirmations": list(conf), "advisory": []}

    def imp(self, req, reply, founder=True):
        body = {"reply": json.dumps(reply), "source": "founder"} if founder else \
            {"reply": json.dumps(reply), "source": "manual_ai_bridge", "declared_runtime": "Test fixture text (no AI)"}
        return self.call("POST", f"{self.xb}/requests/{req['id']}/import", body)

    def act(self, pid, action, body=None):
        return self.call("POST", f"{self.xb}/proposals/{pid}/{action}", body)

    def prop(self, pid):
        return self.call("GET", f"{self.xb}/proposals/{pid}")[1]


def guard(cw, j0, expect, what):
    """Stop rule: the journal grew by exactly `expect` entries (all done) and nothing awaits reconciliation."""
    j = journal()
    new = {k: v for k, v in j.items() if k not in j0}
    pend = (cw.probe() or {}).get("pending_reconciliation")
    if len(new) != expect or any(v.get("state") != "done" for v in new.values()) or pend:
        record("STOP", False, reasons=["%s: %d new journal entries (expected %d), pending reconciliation %s" % (what, len(new), expect, pend)],
               new=new)
        raise Stop(what)
    return j, new


# ------------------------------------------------------------------------------------------------ phase 1
def phase1():
    name = "run-" + time.strftime("%Y%m%d-%H%M%S")
    (OUTBASE / name).mkdir(parents=True)
    RUN_TXT.write_text(name)
    pres = preservation()
    installed = {f: sha(f) for f in (str(d / "cw_bridge_w3b.py") for d in SCRIPTS)}
    save_state(preservation_before=pres, installed=installed, bridge_src_sha=sha(BRIDGE_SRC))
    if set(installed.values()) != {sha(BRIDGE_SRC)}:
        sys.exit("refused: the installed bridge is not v2.3.1 as committed; nothing was done")
    try:
        _phase1()
    except Stop as e:
        print("STOPPED:", e)


def _phase1():
    with CW() as cw:
        pr = cw.probe()
        save_state(probe_start=pr)
        if pr.get("bridge") != "2.3.1" or pr.get("pending_reconciliation"):
            raise Stop("bridge not ready: %s" % pr)
        resources("idle: Resolve open, bridge idle, CW server started, before any operation")
        A = cw.call("POST", "/api/brands", {"name": "Tidewater Bakery (fictional)"})[1]["id"]
        pA = cw.call("POST", f"/api/brands/{A}/projects", {"name": "W3-C live film (fictional)"})[1]["id"]
        save_state(A=A, pA=pA)
        dst = ROOT / "media" / A
        dst.mkdir(parents=True)
        for n in FIX.values():
            shutil.copyfile(SRC_MEDIA / n, dst / n)
            os.chmod(dst / n, 0o444)
        save_state(copies={k: sha(dst / n) for k, n in FIX.items()}, sources={k: sha(SRC_MEDIA / n) for k, n in FIX.items()})
        j = journal()
        bind_rid = rid()
        save_state(bind_request_id=bind_rid)
        st, bind = cw.call("POST", f"{cw.b}/bind", {"create": {"label": "w3c", "fps": "25", "width": 1920, "height": 1080},
                                                    "request_id": bind_rid})
        if st != 201:
            raise Stop("bind create failed: %s %s" % (st, bind))
        save_state(binding=bind)
        st, o = cw.op("import_assets", {"files": list(FIX.values())})
        media = cw.call("GET", f"{cw.b}/media")[1]["assets"]
        aid = {k: next(a["asset_id"] for a in media if a["file"].endswith(n)) for k, n in FIX.items()}
        st, o = cw.op("build_timeline", {"timeline": "main", "segments": [
            {"asset_id": aid["F6"], "src_in": 0, "src_out": 50}, {"asset_id": aid["F1"], "src_in": 0, "src_out": 50},
            {"asset_id": aid["F1"], "src_in": 50, "src_out": 100}]})
        cw.call("POST", f"{cw.b}/refresh", {})
        cw.op("add_track", {"kind": "video"})
        cw.op("place_clip", {"asset_id": aid["F6"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 160, "media": "video"})
        j, new = guard(cw, j, 5, "setup")
        s0 = cw.live()
        save_state(aid=aid, setup_snapshot=s0)
        resources("after setup (project, import, build, track, place)")

        # LC1 + LC2: non-ripple removal of the third group (100-150), founder-written
        v, a = cw.group(s0, 100)
        st, req = cw.request([v["uid"]])
        live = cw.live()
        forbidden = list(FIX.values()) + [str(ROOT), str(ROOT / "media"), ".mp4", "/Users/"] + \
            [x["name"] for t in live["tracks"].values() for x in t["items"]]
        ok, why = K.judge_package(req, live, forbidden)
        record("LC1", st == 201 and ok, reasons=why, request_id=req.get("id"), revision=req.get("revision"),
               live_revision=live["revision"], package_sha256=req.get("package_sha256"), package=req.get("package"))
        st, p2 = cw.imp(req, cw.reply(req, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": False}, v, a))
        st, ap = cw.act(p2["id"], "approve", {})
        before = cw.live()
        st, ex = cw.act(p2["id"], "execute")
        after = cw.live()
        j, new = guard(cw, j, 1, "LC2")
        ok1, w1 = K.judge_executed(ex, new)
        ok2, w2 = K.judge_others_unchanged(before, after, {v["uid"], a["uid"]})
        record("LC2", ap.get("status") == "approved" and ok1 and ok2, reasons=w1 + w2, proposal=ex, journal_entry=new,
               before=before, after=after)
        # LC8: the identical execute again
        st, again = cw.act(p2["id"], "execute")
        live8 = cw.live()
        why = ([] if st == 200 and again.get("replayed") is True and again.get("status") == "executed" else ["not a replay: %s %s" % (st, str(again)[:200])]) \
            + ([] if j == journal() else ["bridge journal changed"]) + ([] if live8["revision"] == after["revision"] else ["live revision changed"])
        record("LC8", not why, reasons=why, answer_status=st, answer=again, revisions=[after["revision"], live8["revision"]])

        # LC3: ripple removal of the first group (0-50); V2 (160) must move left by 50
        s = cw.live()
        v, a = cw.group(s, 0)
        st, req = cw.request([v["uid"]], ripple=True)
        st, p3 = cw.imp(req, cw.reply(req, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": True}, v, a, ["ripple"]),
                        founder=False)
        st0, refused = cw.act(p3["id"], "approve", {})
        imp = refused.get("ripple_impact") or {}
        status_after_refusal = cw.prop(p3["id"])["status"]
        st, ap = cw.act(p3["id"], "approve", {"confirm": {"ripple": imp.get("digest", "")}})
        before = cw.live()
        st, ex = cw.act(p3["id"], "execute")
        after = cw.live()
        j, new = guard(cw, j, 1, "LC3")
        ok1, w1 = K.judge_executed(ex, new)
        ok2, w2 = K.judge_ripple_live(imp, ex, before, after)
        record("LC3", st0 == 409 and status_after_refusal == "proposed" and ap.get("status") == "approved" and ok1 and ok2,
               reasons=w1 + w2, refusal_status=st0, impact=imp, proposal=ex, journal_entry=new, before=before, after=after,
               observed={x["uid"]: (x["track"], x["start"]) for t in after["tracks"] for x in cw.items(after, t)})
        resources("after LC3 (ripple removal executed)")

        # LC4: trim by replacement on the F1 group now at 0-50 -> 5-45
        s = cw.live()
        v, a = cw.group(s, 0)
        st, req = cw.request([v["uid"]], ops=("trim_item",))
        st, p4 = cw.imp(req, cw.reply(req, "trim_item", {"unique_id": v["uid"], "new_start": 5, "new_end": 45}, v, a, ["replacement"]))
        st0, refused = cw.act(p4["id"], "approve", {})
        disc = refused.get("replacement") or {}
        st, ap = cw.act(p4["id"], "approve", {"confirm": {"replacement": disc.get("digest", "")}})
        before = cw.live()
        st, ex = cw.act(p4["id"], "execute")
        after = cw.live()
        j, new = guard(cw, j, 1, "LC4")
        ok1, w1 = K.judge_executed(ex, new)
        ok2, w2 = K.judge_replacement_live(disc, ex, before, after)
        record("LC4", st0 == 409 and ap.get("status") == "approved" and ok1 and ok2, reasons=w1 + w2, refusal_status=st0,
               disclosure=disc, proposal=ex, journal_entry=new, before=before, after=after,
               new_links={x["uid"]: (x["track"], x["start"], x["end"], x["linked"]) for t in after["tracks"] for x in cw.items(after, t)
                          if x["uid"] not in K.items_by_uid(before)})

        # LC6: place -> proposal approved -> revert -> place again (same revision, new ids) -> execute refused
        args = {"asset_id": aid["F1"], "src_in": 60, "src_out": 80, "track": 1, "record_frame": 200, "media": "both"}
        st, pl = cw.op("place_clip", args)
        j, _ = guard(cw, j, 1, "LC6 place")
        s = cw.live()
        v, a = cw.group(s, 200)
        st, req = cw.request([v["uid"]])
        st, p6 = cw.imp(req, cw.reply(req, "remove_items", {"unique_ids": [v["uid"], a["uid"]], "ripple": False}, v, a))
        st, ap = cw.act(p6["id"], "approve", {})
        cw.op("revert_placement", {"op_id": pl["id"]})
        cw.op("place_clip", args)
        j, _ = guard(cw, j, 2, "LC6 revert+place")
        s = cw.live()
        nv, na = cw.group(s, 200)
        st, ans = cw.act(p6["id"], "execute")
        s2 = cw.live()
        ok, why = K.judge_refused_nothing_changed(st, ans, j, journal(), s["revision"], s2["revision"],
                                                  need=lambda d: any("no longer the item" in x for x in d.get("problems", [])))
        record("LC6", ap.get("status") == "approved" and s["revision"] == req["revision"] and nv["uid"] != v["uid"] and ok
               and nv["uid"] in K.items_by_uid(s2), reasons=why, same_revision=s["revision"] == req["revision"],
               old_ids=[v["uid"], a["uid"]], new_ids=[nv["uid"], na["uid"]], answer=ans, proposal=cw.prop(p6["id"]))

        # LC7: lock the re-placed item: the proposal prepared before the lock is invalid; a direct removal is refused
        st, req = cw.request([nv["uid"]])
        st, lk = cw.call("POST", f"{cw.b}/locks", {"unique_id": nv["uid"], "locked": True, "label": "live check lock"})
        st, p7 = cw.imp(req, cw.reply(req, "remove_items", {"unique_ids": [nv["uid"], na["uid"]], "ripple": False}, nv, na))
        st2, d = cw.op("remove_items", {"unique_ids": [nv["uid"], na["uid"]], "ripple": False})
        s3 = cw.live()
        ok, why = K.judge_refused_nothing_changed(st2, d, j, journal(), s2["revision"], s3["revision"],
                                                  need=lambda x: nv["uid"] in (x.get("locked") or []))
        record("LC7", p7.get("status") == "invalid" and ok, reasons=why, lock=lk, proposal=p7, direct=d)

        # LC9: a request from a project conversation appears in the studio with the same id
        cv = cw.call("POST", f"/api/brands/{A}/conversations", {"title": "Opening edit (fictional)", "project_id": pA})[1]
        st, creq = cw.call("POST", f"/api/brands/{A}/conversations/{cv['id']}/edit-requests",
                           {"instruction": "Shorten the end card (fictional)", "scope": [cw.items(s3, "V2")[0]["uid"]],
                            "allowed_ops": ["remove_items"], "allow_ripple": False, "include_linked": True})
        ov = cw.call("GET", cw.xb)[1]
        dom = page_requests(cw)
        record("LC9", st == 201 and creq.get("conversation_id") == cv["id"] and creq["id"] in [r["id"] for r in ov["requests"]]
               and creq["id"] in dom["requests"], request=creq, studio_requests=dom, journal_unchanged=j == journal())
        guard(cw, j, 0, "LC7/LC9")

        # LC5 setup: two proposals on the V2 item: one left proposed, one approved; then the founder's GUI edit
        s = cw.live()
        w = cw.items(s, "V2")[0]
        props = []
        for _ in range(2):
            st, req = cw.request([w["uid"]])
            st, p = cw.imp(req, cw.reply(req, "remove_items", {"unique_ids": [w["uid"]], "ripple": False}, w, None))
            props.append(p["id"])
        st, ap = cw.act(props[1], "approve", {})
        save_state(lc5=props, lc5_pre=s, lc5_target=w["uid"], journal_pre_gui=list(journal()), lc5_approved=ap.get("status"))
        resources("end of phase 1")
    print("\nREADY FOR THE GUI EDIT (phase 2 after it).")


def page_requests(cw):
    """Open the studio in headless Chrome once; return the request ids it displays; screenshot; close the browser."""
    from cdp import Browser
    from test_w1b_browser import new_link
    s = state()
    br = Browser(width=1600, height=1100)
    try:
        br.navigate(new_link(run_dir() / "cwdata").replace("127.0.0.1:0", f"127.0.0.1:{cw.server.port}"))
        br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
        h = f"#/editing?brand={s['A']}&project={s['pA']}"
        br.navigate(f"{cw.server.origin}/{h}")
        br.wait_route(h)
        br.wait("document.querySelector('[data-testid=xa-panel]')")
        ids = br.eval("JSON.stringify([...document.querySelectorAll('[data-request]')].map(e => e.dataset.request))")
        p = run_dir() / "screenshots" / "LC9_studio.png"
        p.parent.mkdir(exist_ok=True)
        br.screenshot(p, full=True)
        return {"requests": json.loads(ids), "screenshot": str(p)}
    finally:
        br.close()


# ------------------------------------------------------------------------------------------------ phase 2
def phase2():
    s = state()
    try:
        with CW() as cw:
            j = journal()
            if sorted(j) != sorted(s["journal_pre_gui"]):
                raise Stop("the journal changed between the phases")
            live = cw.live()
            pa, pb = s["lc5"]
            st1, a1 = cw.act(pa, "approve", {})
            st2, a2 = cw.act(pb, "execute")
            live2 = cw.live()
            tgt = s["lc5_target"]
            ok1, w1 = K.judge_refused_nothing_changed(st1, a1, j, journal(), live["revision"], live2["revision"], need=lambda d: d.get("stale") is True and tgt in ((d.get("diff") or {}).get("changed") or {}))
            ok2, w2 = K.judge_refused_nothing_changed(st2, a2, j, journal(), live["revision"], live2["revision"], need=lambda d: d.get("stale") is True)
            st3, new = cw.act(pa, "refresh")
            stat = {pid: cw.prop(pid)["status"] for pid in (pa, pb)}
            record("LC5", live["revision"] != s["lc5_pre"]["revision"] and ok1 and ok2 and st3 == 201
                   and new.get("refreshed_from") == cw.prop(pa)["request"]["id"] and new.get("revision") == live2["revision"]
                   and stat == {pa: "superseded", pb: "stale"} and journal() == j,
                   reasons=w1 + w2, gui_diff=a1.get("diff"), approve=a1, execute=a2, refresh=new, statuses=stat,
                   revisions={"before_gui": s["lc5_pre"]["revision"], "after_gui": live["revision"], "after_refusals": live2["revision"]})
            guard(cw, j, 0, "LC5")
            resources("phase 2 after LC5")
            pres = preservation()
        ids = set()
        import sqlite3
        with sqlite3.connect(run_dir() / "cwdata" / "cw.sqlite3") as db:
            ids = {r[0] for r in db.execute("SELECT request_id FROM edit_ops")}
        st = state()
        ids.add(st["bind_request_id"])
        bind_pid = (st.get("binding") or {}).get("bridge_project_id")
        allowed = {"registry_projects": lambda k: k == bind_pid,
                   "registry_assets": lambda k: True,  # checked below: every new asset belongs to the new project
                   "journal": lambda k: k in ids,
                   "bridge_files": lambda k: k.startswith("media/%s/" % st["A"]) or k[len("state/pre/"):-5] in ids}
        ok, why = K.judge_preservation(st["preservation_before"], pres, allowed)
        reg = jload(ROOT / "state" / "registry.json", {})
        foreign = [k for k in set(pres["registry_assets"]) - set(st["preservation_before"]["registry_assets"])
                   if reg["assets"][k].get("project_id") != bind_pid]
        copies = {k: sha(ROOT / "media" / st["A"] / n) for k, n in FIX.items()}
        srcs = {k: sha(SRC_MEDIA / n) for k, n in FIX.items()}
        jn = jload(ROOT / "state" / "journal.json", {})
        other = [k for k in set(pres["journal"]) - set(st["preservation_before"]["journal"]) if jn[k].get("project_id") not in (bind_pid, None)]
        why += ["assets of another project: %s" % foreign] if foreign else []
        why += ["journal entries for another project: %s" % other] if other else []
        why += ["fixture copies or sources changed"] if copies != st["copies"] or srcs != st["sources"] else []
        record("PRESERVATION", ok and not foreign and not other and copies == st["copies"] and srcs == st["sources"], reasons=why,
               new={sec: sorted(set(pres[sec]) - set(st["preservation_before"][sec])) for sec in pres})
    except Stop as e:
        print("STOPPED:", e)
    print({k: v["passed"] for k, v in sorted(jload(run_dir() / "results.json", {}).items())})


if __name__ == "__main__":
    {"phase1": phase1, "phase2": phase2}[sys.argv[1]]()
