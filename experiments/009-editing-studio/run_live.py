"""W3-B live verification driver (criteria L1-L10 in docs/W3B_ACCEPTANCE.md). RUN ONLY WITH FOUNDER APPROVAL.

Every step goes through Content Warrior's own HTTP API (a CW server this driver starts with --bridge-root ~/Movies/CW-W3B),
so what is verified is the studio's code path, not a side channel. Synthetic exp 004 fixtures only; fictional workspaces.

Phases (a human step sits between them):
  prepare  no Resolve: new run dir, CW data dir, two fictional workspaces and a project; copies three SYNTHETIC fixtures
           (F1, F3, F6) into ~/Movies/CW-W3B/media/<workspace>/; records fixture, Scripts-folder and W3-A state hashes.
  install  (founder-approved) copies cw_bridge.py v2.3 to both Resolve Scripts/Utility folders as the NEW file
           cw_bridge_w3b.py. Refuses to overwrite a different file. Nothing else in those folders is touched.
  phase1   bridge v2.3 running (Workspace > Scripts > cw_bridge_w3b): L1-L4, L7, L9, screenshots; stops before the GUI edit.
  phase2   after the founder's GUI edit: L5, L6, then L8a (CW "stop bridge").
  phase3   bridge started again: records the instance, then waits while the founder quits Resolve (L8b watchdog).
  phase4   Resolve relaunched and bridge started: L8c (new instance, same revision), L10, L1 end hashes.
Every attempt is kept in <run>/results.json; nothing is AI editing. Output: experiments/009-editing-studio/out/ (gitignored
media; JSON kept) unless CW_W3B_OUT is set.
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
from harness import Client, Server  # noqa: E402

sys.path.insert(0, str(HERE))
import live_checks as LC  # noqa: E402  (pass conditions; tests/test_w3b_live_checks.py)

HOME = Path.home()
ROOT = Path(os.environ.get("CW_BRIDGE_ROOT") or HOME / "Movies" / "CW-W3B")
W3A_ROOT = HOME / "Movies" / "CW-W3A"
SRC_MEDIA = Path(os.environ.get("CW_W3B_SRC_MEDIA") or HOME / "Movies" / "CW-EXP004" / "media")
_C = HOME / "Library" / "Containers" / "com.blackmagic-design.DaVinciResolveLite" / "Data" / "Library" / "Application Support"
SCRIPTS = [Path(os.environ["CW_W3B_SCRIPTS"])] if os.environ.get("CW_W3B_SCRIPTS") else [
    _C / "Fusion" / "Scripts" / "Utility", _C / "Blackmagic Design" / "DaVinci Resolve" / "Fusion" / "Scripts" / "Utility"]
INSTALL_NAME = "cw_bridge_w3b.py"
FIX = {"F1": "F1_land25_h264.mp4", "F3": "F3_port30_h264_noaudio.mp4", "F6": "F6_endcard25_h264.mp4"}
OUTBASE = Path(os.environ.get("CW_W3B_OUT") or HERE / "out")
RUN_TXT = OUTBASE / "run.txt"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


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
    return s


def record(test, passed, **ev):
    p = run_dir() / "results.json"
    r = jload(p, {})
    r.setdefault(test, {"attempts": []})["attempts"].append(dict(ev, passed=bool(passed), t=time.strftime("%H:%M:%S")))
    r[test]["passed"] = bool(passed)  # latest attempt; every attempt is kept
    jsave(p, r)
    print("%-5s %s" % (test, "PASS" if passed else "FAIL"))
    return passed


def ps_stat(pid):
    """`ps -o stat=` for pid ('' if no such process). Read-only; nothing is signalled."""
    if not pid:
        return ""
    return subprocess.run(["ps", "-o", "stat=", "-p", str(int(pid))], capture_output=True, text=True).stdout.strip()


def rejudge_p2():
    """Re-judge L5a and L8a attempt 1 (W3-B run 2) with the corrected judges, from the recorded refresh and the pid's
    current process state. Attempt 1 stays recorded as failed; this adds attempt 2 with the judge change named."""
    s, r = state(), jload(run_dir() / "results.json", {})
    a = r["L5a"]["attempts"][0]
    rf = a["refresh"]
    ok, why = LC.judge_l5_detection(s["pre_gui_snapshot"], rf["snapshot"], rf.get("diff") or {}, s["trim_uid"], s["marker_uid"])
    record("L5a", rf.get("changed") is True and ok, reasons=why, rejudged_from="L5a attempt 1 refresh (no new Resolve read)",
           judge_change="linked audio partner of the marked item may carry the identical copied clip marker, nothing else")
    b = r["L8a"]["attempts"][0]
    pid = b["before"].get("pid")
    stat = ps_stat(pid)
    ok, why = LC.judge_pid_gone(pid if isinstance(pid, int) else None, LC.proc_running(stat), (ROOT / "bridge.json").exists())
    record("L8a", b["answer"].get("stopped") is True and b["after"].get("state") == "not_running" and ok, reasons=why,
           ps_stat=stat, parent=subprocess.run(["ps", "-o", "ppid=,command=", "-p", str(pid)], capture_output=True, text=True).stdout.strip(),
           rejudged_from="L8a attempt 1 stop answer and status; process state read now",
           judge_change="a zombie (ps stat Z: exited, not yet reaped by Resolve) is not a running bridge")


def rid():
    return "er_" + uuid.uuid4().hex[:16]


def scripts_hashes():
    return {str(f): sha(f) for d in SCRIPTS for f in sorted(glob.glob(str(d / "*.py")))}


def w3a_state_hashes():
    return {str(f): sha(f) for f in sorted(glob.glob(str(W3A_ROOT / "state" / "**" / "*.json"), recursive=True))}


def fixture_facts(folder):
    out = {}
    for k, n in FIX.items():
        p = Path(folder) / n
        st = p.stat()
        out[k] = {"file": str(p), "sha256": sha(p), "size": st.st_size, "mtime": st.st_mtime}
    return out


def ffprobe_frames(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                        "stream=nb_read_frames", "-of", "csv=p=0", str(p)], capture_output=True, text=True, timeout=120)
    return int(r.stdout.strip().split(",")[0])


class CW:
    """The CW server for this run (its data dir persists in the run dir across phases)."""

    def __enter__(self):
        self.server = Server(run_dir() / "cwdata", extra=("--bridge-root", str(ROOT)))
        self.c = Client(self.server)
        self.c.login()
        self.log = open(run_dir() / "calls.jsonl", "a")
        return self

    def __exit__(self, *a):
        self.log.close()
        self.server.stop()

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

    def snap(self):
        return self.call("GET", self.b)[1]["snapshot"]

    def items(self, track=None):
        s = self.snap()
        return [dict(d, uid=u) for k, tr in s["tracks"].items() for u, d in zip(s["item_unique_ids"].get(k, []), tr["items"])
                if track in (None, k)]

    def op(self, op, args, rev=None, **kw):
        body = {"request_id": kw.pop("request_id", None) or rid(), "op": op, "args": args, **kw}
        if op not in ("import_assets", "build_timeline"):
            body["expected_revision"] = rev or self.snap()["revision"]
        st, d = self.call("POST", f"{self.b}/ops", body)
        if st == 202 or (isinstance(d, dict) and d.get("status") == "pending"):
            d = self.wait(d["id"])
        return st, d, body

    def wait(self, oid, timeout=600):
        t0 = time.time()
        while time.time() - t0 < timeout:
            o = self.call("GET", f"{self.b}/ops/{oid}")[1]
            if o["status"] != "pending":
                return o
            time.sleep(1)
        return o

    def page(self, name):
        """Open the studio in headless Chrome; return what its timeline DISPLAYS (from the DOM) and save a screenshot."""
        from cdp import Browser
        from test_w1b_browser import new_link
        s = state()
        br = Browser(width=1600, height=1100)
        try:
            br.navigate(new_link(run_dir() / "cwdata").replace("127.0.0.1:0", f"127.0.0.1:{self.server.port}"))
            br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
            h = f"#/editing?brand={s['A']}&project={s['pA']}"
            br.navigate(f"{self.server.origin}/{h}")
            br.wait_route(h)
            br.wait("document.querySelector('[data-testid=bridge-bar]')")
            dom = br.eval("""JSON.stringify({revision: (document.querySelector('[data-testid=timeline]') || {dataset: {}}).dataset.revision,
                tracks: [...document.querySelectorAll('.et-lane')].map(l => l.dataset.track),
                items: [...document.querySelectorAll('.et-item')].map(e => ({uid: e.dataset.uid, track: e.dataset.track,
                  start: +e.dataset.start, end: +e.dataset.end}))})""")
            p = run_dir() / "screenshots" / f"{name}.png"
            p.parent.mkdir(exist_ok=True)
            br.screenshot(p, full=True)
            return json.loads(dom), str(p)
        finally:
            br.close()

    def bridge_snapshot(self):
        """Resolve's timeline read directly from the bridge (read-only `snapshot`), independent of CW's stored copy."""
        sys.path.insert(0, str(REPO))
        from cw.editing import BridgeClient
        ov = self.call("GET", self.b)[1]
        bind = ov.get("binding") or {}
        st, r = BridgeClient(ROOT).call("snapshot", {"project_id": bind.get("bridge_project_id"), "timeline": bind.get("timeline")}, 60)
        return ((r or {}).get("result") or {}).get("snapshot") if st == 200 else None

    def deliverable_files(self):
        s = state()
        d = run_dir() / "cwdata" / "editing" / s["A"] / s["pA"]
        return sorted(x.name for x in d.iterdir()) if d.exists() else []


# ------------------------------------------------------------------------------------------------ prepare / install
def prepare():
    name = "run-" + time.strftime("%Y%m%d-%H%M%S")
    OUTBASE.mkdir(parents=True, exist_ok=True)
    (OUTBASE / name).mkdir()
    RUN_TXT.write_text(name)
    with CW() as cw:
        A = cw.call("POST", "/api/brands", {"name": "Halden Ceramics (fictional)"})[1]["id"]
        B = cw.call("POST", "/api/brands", {"name": "Northbound Outfitters (fictional)"})[1]["id"]
        pA = cw.call("POST", f"/api/brands/{A}/projects", {"name": "W3-B live film (fictional)"})[1]["id"]
        pB = cw.call("POST", f"/api/brands/{B}/projects", {"name": "W3-B isolation check (fictional)"})[1]["id"]
    dst = ROOT / "media" / A
    dst.mkdir(parents=True, exist_ok=True)
    for n in FIX.values():
        shutil.copyfile(SRC_MEDIA / n, dst / n)
        os.chmod(dst / n, 0o444)
    save_state(A=A, B=B, pA=pA, pB=pB, src_fixtures=fixture_facts(SRC_MEDIA), copies=fixture_facts(dst),
               scripts_before=scripts_hashes(), w3a_state_before=w3a_state_hashes(), bridge_sha=sha(HERE / "cw_bridge.py"))
    print("run", name, "| workspaces", A, B, "| media copied to", dst)


def check_l1a(s, note=None):
    """L1a: the installed file is this bridge in every Scripts folder; every OTHER script file is unchanged. Live run 2
    found that the comparison kept the earlier cw_bridge_w3b.py (v2.3.0, present at prepare) on the `before` side: it is
    now excluded on both sides (the installed file itself is checked by hash)."""
    after = scripts_hashes()
    others = {k: v for k, v in after.items() if not k.endswith(INSTALL_NAME)}
    before = {k: v for k, v in s["scripts_before"].items() if not k.endswith(INSTALL_NAME)}
    new = {k: v for k, v in after.items() if k.endswith(INSTALL_NAME)}
    record("L1a", others == before and len(new) == len(SCRIPTS) and set(new.values()) == {s["bridge_sha"]},
           installed=new, others_unchanged=others == before, other_files=len(others), note=note)


def check_l1b(s, note=None):
    """L1b: after the whole run, every script file other than cw_bridge_w3b.py is unchanged, the installed W3-B file is
    still exactly this bridge, and the W3-A state is unchanged. Live run 2 L1b attempt 1 hit the same one-sided
    exclusion as L1a attempt 1 (the v2.3.0 file was in `scripts_before`); both sides now exclude it."""
    after = scripts_hashes()
    others = {k: v for k, v in after.items() if not k.endswith(INSTALL_NAME)}
    before = {k: v for k, v in s["scripts_before"].items() if not k.endswith(INSTALL_NAME)}
    new = {k: v for k, v in after.items() if k.endswith(INSTALL_NAME)}
    w3a = w3a_state_hashes() == s["w3a_state_before"]
    record("L1b", others == before and len(new) == len(SCRIPTS) and set(new.values()) == {s["bridge_sha"]} and w3a,
           installed=new, others_unchanged=others == before, other_files=len(others), w3a_state_unchanged=w3a, note=note)


def install():
    src = HERE / "cw_bridge.py"
    done = []
    for d in SCRIPTS:
        t = d / INSTALL_NAME
        prev = None
        if t.exists() and sha(t) != sha(src):
            # v2.3.1 live setup: only OUR earlier v2.3.0 file (byte-identical to commit 703e9ab) may be replaced
            old = subprocess.run(["git", "show", "703e9ab:experiments/009-editing-studio/cw_bridge.py"], cwd=REPO,
                                 capture_output=True).stdout
            if not old or sha(t) != hashlib.sha256(old).hexdigest():
                sys.exit(f"refused: {t} exists with different content; nothing was changed")
            prev = sha(t)
            shutil.copyfile(src, t)
        if not t.exists():
            shutil.copyfile(src, t)
        done.append({"file": str(t), "sha256": sha(t), "replaced_v230_sha256": prev})
    save_state(installed=done, scripts_after_install=scripts_hashes())
    print("installed", [x["file"] for x in done])


# ------------------------------------------------------------------------------------------------ phase 1
def phase1():
    s = state()
    with CW() as cw:
        # L1: the new file is v2.3; every other script file is unchanged
        check_l1a(s)
        # L2: connection and explicit registration, isolation
        st = cw.call("GET", f"/api/editing/status?brand={s['A']}&project={s['pA']}")[1]
        record("L2a", st.get("state") == "connected" and str(st.get("version", "")).startswith("2.3"), status=st)
        stb, bind = cw.call("POST", f"{cw.b}/bind", {"create": {"label": "live", "fps": "25", "width": 1920, "height": 1080},
                                                     "request_id": rid()})
        bB = f"/api/brands/{s['B']}/projects/{s['pB']}/editing"
        reg_st, reg_b = cw.call("GET", f"{bB}/registry")
        cross = cw.call("POST", f"{bB}/bind", {"bridge_project_id": bind.get("bridge_project_id", "x")})
        b_after = cw.call("GET", bB)[1]
        # closeout: B's registry must have been READ (an error answer has no projects and would pass vacuously), the cross
        # bind refused, and B still unbound afterwards
        record("L2b", stb == 201 and reg_st == 200 and isinstance(reg_b.get("projects"), list)
               and bind["bridge_project_id"] not in [x["bridge_project_id"] for x in reg_b["projects"]]
               and cross[0] in (403, 404, 409) and not (b_after.get("binding") or {}).get("bridge_project_id"),
               bind=bind, b_registry=reg_b, b_bind=cross, b_binding_after=b_after.get("binding"))
        # L3: real import, timeline, readback vs ffprobe
        st, o, _ = cw.op("import_assets", {"files": list(FIX.values())})
        media = cw.call("GET", f"{cw.b}/media")[1]["assets"]
        aid = {k: next(a["asset_id"] for a in media if a["file"].endswith(n)) for k, n in FIX.items()}
        st, o, _ = cw.op("build_timeline", {"timeline": "main", "segments": [
            {"asset_id": aid["F1"], "src_in": 0, "src_out": 50}, {"asset_id": aid["F6"], "src_in": 0, "src_out": 50}]})
        rf = cw.call("POST", f"{cw.b}/refresh", {})[1]
        snap = cw.snap()
        frames = {k: (int(next(a for a in media if a["asset_id"] == aid[k])["frames"]), ffprobe_frames(ROOT / "media" / s["A"] / n))
                  for k, n in FIX.items()}
        live = cw.bridge_snapshot()
        dom, shot = cw.page("L3_studio_after_build")
        ok3, why3 = LC.judge_l3(live, snap, dom, frames)
        record("L3", o.get("status") == "done" and ok3, reasons=why3, frames=frames, bridge_revision=(live or {}).get("revision"),
               displayed=dom, screenshot=shot)
        save_state(aid=aid)
        # L4: operations through CW
        res = {}
        st, o, _ = cw.op("add_track", {"kind": "video"})
        res["add_track"] = o.get("status")
        rev0 = cw.snap()["revision"]
        st, pl, _ = cw.op("place_clip", {"asset_id": aid["F6"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"})
        st, rv, _ = cw.op("revert_placement", {"op_id": pl["id"]})
        res["revert"] = dict(zip(("passed", "reasons"), LC.judge_revert(pl, rv, rev0, cw.snap()["revision"])))
        st, pl, _ = cw.op("place_clip", {"asset_id": aid["F6"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"})
        first = [cw.items("V1")[0]["uid"], cw.items("A1")[0]["uid"]]
        rev = cw.snap()["revision"]
        pf = cw.call("POST", f"{cw.b}/preflight", {"op": "remove_items", "args": {"unique_ids": first, "ripple": True},
                                                    "expected_revision": rev})[1]
        before = cw.snap()
        st, rp, _ = cw.op("remove_items", {"unique_ids": first, "ripple": True}, rev=rev, confirm={"ripple": pf["ripple_impact"]["digest"]})
        res["ripple"] = dict(zip(("passed", "reasons"), LC.judge_ripple(pf["ripple_impact"], rp, before, cw.snap())),
                             impact=pf["ripple_impact"], check=(rp.get("result") or {}).get("ripple_check"))
        repl = {}
        u = cw.items("V1")[0]["uid"]
        for op, args in (("trim_item", {"unique_id": u, "new_start": 5, "new_end": 45}), ("move_item", None), ("split_item", None)):
            if op == "move_item":
                args = {"unique_id": cw.items("V1")[0]["uid"], "new_start": 120}
            if op == "split_item":
                args = {"unique_id": next(x["uid"] for x in cw.items("V1") if x["start"] == 120), "at": 130}
            before = cw.snap()
            rev = before["revision"]
            d = cw.call("POST", f"{cw.b}/preflight", {"op": op, "args": args, "expected_revision": rev})[1].get("replacement", {})
            st, o, _ = cw.op(op, args, rev=rev, confirm={"replacement": d.get("digest", "")}) if d.get("eligible") else (None, {}, None)
            # after the ripple removal V1/A1 hold one linked item at (0, 50); expected results of each replacement:
            want = {"trim_item": {"V1": [(5, 45)], "A1": [(5, 45)]},
                    "move_item": {"V1": [(120, 160)], "A1": [(120, 160)]},
                    "split_item": {"V1": [(120, 130), (130, 160)], "A1": [(120, 130), (130, 160)]}}[op]
            ok, why = LC.judge_replacement(d, o, before, cw.snap(), want)
            repl[op] = {"passed": ok, "reasons": why, "eligibility_reasons": d.get("reasons"), "status": o.get("status"),
                        "ids": (o.get("result") or {}).get("identity_changed")}
        res["replacement"] = repl
        res["after"] = {k: [(x["start"], x["end"], len(x["linked"])) for x in cw.items(k)] for k in ("V1", "A1", "V2")}
        v2 = cw.items("V2")
        st, o, _ = cw.op("remove_items", {"unique_ids": [x["uid"] for x in v2], "ripple": False})
        res["remove_gap"] = {"status": o.get("status"), "v2_after": cw.items("V2")}
        ok4 = (res["revert"]["passed"] and res["ripple"]["passed"] and all(r["passed"] for r in repl.values())
               and res["remove_gap"]["status"] == "done" and not res["remove_gap"]["v2_after"])
        record("L4", ok4, **res)
        # L9: playhead and still
        rev = cw.snap()["revision"]
        ph = cw.call("POST", f"{cw.b}/playhead", {"frame": 30})[1]
        ph_read = cw.call("GET", f"{cw.b}/playhead")[1]  # read before the still, which moves the playhead to its frame
        target = next(x for x in cw.items("V1") if x["start"] <= 125 < x["end"])
        st, still = cw.call("POST", f"{cw.b}/still", {"frame": 125, "verification_run": True})
        sp, img = None, b""
        if st == 200:
            stt, hh, img = cw.c.raw("GET", f"{cw.b}/stills/{still['name']}", headers={"Cookie": f"cw_session={cw.c.cookie}"})
            sp = run_dir() / "still_frame125.png"
            sp.write_bytes(img)
        record("L9a", ph.get("match") is True and ph_read.get("frame") == 30, playhead=ph, read_back=ph_read)
        ok, why = LC.judge_still_export(st, img, png_size(img), rev, cw.snap()["revision"])
        record("L9b_export", ok, reasons=why, status=st, still=still, file=str(sp),
               note="export only; content and frame identity are L9b_identity and the founder's L9b_founder")
        expected = target["source_start"] + (125 - target["start"])
        errs = frame_errors(sp, ROOT / "media" / s["A"] / Path(target["file"]).name, range(expected - 3, expected + 4)) if ok else {}
        ok, why = LC.judge_still_identity(errs, expected)
        record("L9b_identity", ok, reasons=why, expected_source_frame=expected, errors=errs, item=target)
        tl_snap = cw.snap()
        expected_tc = tc_at(tl_snap, 125)
        save_state(still_expected_tc=expected_tc, still_file=str(sp))
        print("\nFOUNDER STEP (L9b_founder): see docs; expected viewer timecode %s, still %s" % (expected_tc, sp))
        # L7: render -> verified deliverable; cancelled render -> none
        st, rn, _ = cw.op("render", {"output_name": "w3b_live", "width": 1920, "height": 1080, "max_seconds": 300})
        ov = cw.call("GET", cw.b)[1]
        dl = [d for d in ov["deliverables"] if d["op_id"] == rn.get("id")]
        files_before = cw.deliverable_files()
        body = {"request_id": rid(), "op": "render", "args": {"output_name": "w3b_cancel", "width": 1920, "height": 1080,
                                                               "max_seconds": 300}, "expected_revision": cw.snap()["revision"]}
        st2, rc = cw.call("POST", f"{cw.b}/ops", body)
        cancel = cw.call("POST", f"{cw.b}/ops/{rc['id']}/cancel", {}) if rc.get("status") == "pending" else (None, "already finished")
        rc = cw.wait(rc["id"])
        dl2 = [d for d in cw.call("GET", cw.b)[1]["deliverables"] if d["op_id"] == rc["id"]]
        # CW stores a deliverable as <deliverable id>.mp4 (file_name is the bridge's output name); bytes must match its sha256
        stored = [run_dir() / "cwdata" / "editing" / state()["A"] / state()["pA"] / (d["id"] + ".mp4") for d in dl]
        same = [p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == d["sha256"] for p, d in zip(stored, dl)]
        record("L7a", rn.get("status") == "done" and len(dl) == 1 and all(same), render=rn, deliverable=dl,
               stored=[str(p) for p in stored], sha256_matches=same)
        ok, why = LC.judge_cancel(cancel, rc, dl2, files_before, cw.deliverable_files())
        record("L7b", ok, reasons=why, cancel=cancel, op=rc, note="a render that finished or failed before the cancel took effect fails")
        pre = cw.snap()
        v1 = cw.items("V1")
        save_state(pre_gui_revision=pre["revision"], pre_gui_snapshot=pre,
                   trim_uid=next(x["uid"] for x in v1 if x["start"] == 130), marker_uid=next(x["uid"] for x in v1 if x["start"] == 120))
        cw.page("L10_phase1_studio_live")
    print("\nFOUNDER STEP: in Resolve, project CW-W3B-live-*, timeline 'main' (V1 holds clips at 120-130 and 130-160):\n"
          "  1. trim the END of the clip that starts at 130 by about 10 frames (drag its right edge left; linked audio may follow);\n"
          "  2. add a clip marker on the clip that starts at 120 (select it, press M).\n"
          "Do not touch anything else. Then run: python3 run_live.py phase2")


# ------------------------------------------------------------------------------------------------ phase 2
def phase2():
    s = state()
    with CW() as cw:
        rf = cw.call("POST", f"{cw.b}/refresh", {})[1]
        diff = rf.get("diff") or {}
        ok, why = LC.judge_l5_detection(s["pre_gui_snapshot"], cw.snap(), diff, s["trim_uid"], s["marker_uid"])
        record("L5a", rf.get("changed") is True and ok, reasons=why, refresh=rf)
        st, d, _ = cw.op("add_track", {"kind": "audio"}, rev=s["pre_gui_revision"])
        record("L5b", st == 409 and d.get("current") == cw.snap()["revision"], status=st, answer=d)
        human = {x["uid"]: x for x in cw.items()}
        st, o, body = cw.op("add_track", {"kind": "audio"})
        after = {x["uid"]: x for x in cw.items()}
        ok, why = LC.judge_unchanged(human, after, [s["trim_uid"], s["marker_uid"]])
        record("L5c", o.get("status") == "done" and ok, reasons=why, op=o)
        marked = [x for x in cw.items("V1") if x["uid"] == s["marker_uid"] and x.get("markers")]
        if marked:
            st, d, _ = cw.op("move_item", {"unique_id": marked[0]["uid"], "new_start": 400}, confirm={"replacement": "a" * 64})
            rp = d.get("replacement") or {}
            record("L5d", st == 409 and rp.get("eligible") is False and any("marker" in r for r in rp.get("reasons", [])), answer=d)
        else:
            record("L5d", False, note="no V1 item with a clip marker was read back")
        # L6: identical retry
        rev = cw.snap()["revision"]
        live0 = cw.bridge_snapshot()
        st, o2 = cw.call("POST", f"{cw.b}/ops", body)
        live1 = cw.bridge_snapshot()  # closeout: Resolve itself, not only CW's stored copy, must be unchanged by the replay
        record("L6", st == 200 and o2.get("replayed") is True and o2.get("id") == o.get("id") and cw.snap()["revision"] == rev
               and live0 is not None and live1 is not None and live0["revision"] == live1["revision"] == rev,
               answer=o2, live_revisions=[(live0 or {}).get("revision"), (live1 or {}).get("revision")])
        # L8a: stop through CW
        st0 = cw.call("GET", "/api/editing/status")[1]
        r = cw.call("POST", "/api/editing/bridge/stop", {})[1]
        time.sleep(2)
        st1 = cw.call("GET", "/api/editing/status")[1]
        pid = st0.get("pid")
        stat = ps_stat(pid)
        alive = LC.proc_running(stat)
        ok, why = LC.judge_pid_gone(pid if isinstance(pid, int) else None, alive, (ROOT / "bridge.json").exists())
        record("L8a", r.get("stopped") is True and st1.get("state") == "not_running" and ok, reasons=why,
               before=st0, answer=r, after=st1, pid_alive=alive, ps_stat=stat)
    print("\nFOUNDER STEP: start the bridge again (Workspace > Scripts > cw_bridge_w3b), then run: python3 run_live.py phase3")


# ------------------------------------------------------------------------------------------------ phase 3 / 4
def phase3():
    s = state()
    with CW() as cw:
        st = cw.call("GET", f"/api/editing/status?brand={s['A']}&project={s['pA']}")[1]
        rev = cw.call("POST", f"{cw.b}/refresh", {})[1].get("revision")
        save_state(pre_quit=st, pre_quit_revision=rev)
        if rev is None:
            print("WARNING: the current revision could not be read; L8c cannot pass in this attempt")
        print("bridge instance", st.get("instance"), "pid", st.get("pid"))
        print("\nFOUNDER STEP: quit DaVinci Resolve now (Cmd-Q). This waits up to 180 s for the bridge to stop by itself.")
        pid, t0, gone = st.get("pid"), time.time(), False
        while isinstance(pid, int) and time.time() - t0 < 180:
            stat = ps_stat(pid)
            if not LC.proc_running(stat):
                gone = True
                break
            time.sleep(1)
        ok, why = LC.judge_pid_gone(pid if isinstance(pid, int) else None, not gone, (ROOT / "bridge.json").exists())
        record("L8b", ok, reasons=why, pid=pid, seconds=round(time.time() - t0, 1), ps_stat=ps_stat(pid) if isinstance(pid, int) else None)
    print("\nFOUNDER STEP: relaunch Resolve, start the bridge (Workspace > Scripts > cw_bridge_w3b), then run: python3 run_live.py phase4")


def phase4():
    s = state()
    with CW() as cw:
        st = cw.call("GET", f"/api/editing/status?brand={s['A']}&project={s['pA']}")[1]
        op = cw.call("POST", f"{cw.b}/open", {})
        rev = cw.call("POST", f"{cw.b}/refresh", {})[1].get("revision")
        ev = [e for e in cw.call("GET", cw.b)[1]["events"] if e["kind"] == "bridge_instance"
              and (e.get("detail") or {}).get("previous") == s["pre_quit"].get("instance")]
        record("L8c", st.get("state") == "connected" and st.get("instance") != s["pre_quit"].get("instance")
               and op[0] == 200 and rev is not None and rev == s["pre_quit_revision"] and bool(ev), status=st, open=op, revision=rev, expected=s["pre_quit_revision"])
        cw.page("L10_phase4_after_relaunch")
    src_now = fixture_facts(SRC_MEDIA)
    copies_now = fixture_facts(ROOT / "media" / s["A"])
    shots = [run_dir() / "screenshots" / f"{n}.png" for n in ("L10_phase1_studio_live", "L10_phase4_after_relaunch")]
    record("L10", src_now == s["src_fixtures"] and copies_now == s["copies"] and all(p.exists() for p in shots),
           src=src_now, copies=copies_now, screenshots=[str(p) for p in shots])
    check_l1b(s)
    r = jload(run_dir() / "results.json", {})
    print({k: v["passed"] for k, v in sorted(r.items())})


def still_verdict():
    """Run BY THE FOUNDER after comparing the exported still with Resolve's viewer: still-verdict yes|no '<timecode>'."""
    yes = sys.argv[2].lower() == "yes"
    v = {"by": "founder", "matches_viewer": yes, "frame_seen": sys.argv[3] if len(sys.argv) > 3 else "", "t": time.strftime("%H:%M:%S")}
    save_state(still_verdict=v)
    ok, why = LC.judge_founder_still(v, state().get("still_expected_tc"))
    record("L9b_founder", ok, reasons=why, verdict=v, expected_tc=state().get("still_expected_tc"))


def tc_at(snap, frame):
    """Timeline timecode of `frame` (relative to the timeline start), from the snapshot's start timecode and rate."""
    tc, fps = snap.get("start_timecode"), snap.get("settings", {}).get("timelineFrameRate")
    try:
        n = int(round(float(fps)))
        h, m, sec, f = (int(x) for x in str(tc).replace(";", ":").split(":"))
    except (TypeError, ValueError):
        return None
    t = ((h * 60 + m) * 60 + sec) * n + f + frame
    return "%02d:%02d:%02d:%02d" % (t // (3600 * n), t // (60 * n) % 60, t // n % 60, t % n)


def png_size(b):
    return (int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")) if b[:8] == b"\x89PNG\r\n\x1a\n" and len(b) >= 24 else None


def _gray(args):
    """One frame as 160x90 8-bit grey bytes, by ffmpeg (args select the input and frame)."""
    cmd = ["ffmpeg", "-v", "error", *args, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "160x90", "-"]
    return subprocess.run(cmd, capture_output=True, timeout=120).stdout


def frame_errors(still, media, frames):
    """Mean absolute difference (160x90 grey) between the still and each candidate source frame (frame-exact select)."""
    s = _gray(["-i", str(still)])
    out = {}
    for n in frames:
        if n < 0:
            continue
        f = _gray(["-i", str(media), "-vf", f"select=eq(n\\,{n})", "-vsync", "0"])
        if len(f) == len(s) == 160 * 90:
            out[n] = round(sum(abs(x - y) for x, y in zip(s, f)) / len(s), 3)
    return out


def _raw(args, w, h):
    cmd = ["ffmpeg", "-v", "error", *args, "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-"]
    return subprocess.run(cmd, capture_output=True, timeout=300).stdout


def moving_region(media, thresh=16):
    """Founder-approved L9b_identity attempt 2 (out/run-*/l9b_identity_inset_method.json): bounding box, in 1920x1080
    coordinates, of the pixels whose grey value varies by more than `thresh` over all frames of the SOURCE clip (480x270
    analysis, scaled x4). None if nothing moves."""
    w, h = 480, 270
    b = _raw(["-i", str(media)], w, h)
    n = len(b) // (w * h)
    if n < 2:
        return None
    lo, hi = bytearray(b[:w * h]), bytearray(b[:w * h])
    for k in range(1, n):
        fr = b[k * w * h:(k + 1) * w * h]
        for i, v in enumerate(fr):
            if v < lo[i]:
                lo[i] = v
            elif v > hi[i]:
                hi[i] = v
    pts = [i for i in range(w * h) if hi[i] - lo[i] > thresh]
    if not pts:
        return None
    xs, ys = [i % w for i in pts], [i // w for i in pts]
    return (min(xs) * 4, min(ys) * 4, (max(xs) + 1) * 4, (max(ys) + 1) * 4)


def region_errors(still, media, frames, box):
    """MAD (8-bit grey) between the still and each candidate source frame, both cropped to `box` at 1920x1080."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    crop = f"scale=1920:1080,crop={w}:{h}:{x0}:{y0}"
    s = _raw(["-i", str(still), "-vf", crop, "-frames:v", "1"], w, h)
    out = {}
    for n in frames:
        if n < 0:
            continue
        f = _raw(["-i", str(media), "-vf", f"select=eq(n\\,{n}),{crop}", "-vsync", "0", "-frames:v", "1"], w, h)
        if len(f) == len(s) == w * h:
            out[n] = round(sum(abs(x - y) for x, y in zip(s, f)) / len(s), 3)
    return out


def identity_inset():
    """L9b_identity attempt 2 with the inset-region method fixed in l9b_identity_inset_method.json BEFORE this ran."""
    s = state()
    method = run_dir() / "l9b_identity_inset_method.json"
    if not method.exists():
        sys.exit("refused: the method definition is not recorded")
    att = jload(run_dir() / "results.json", {}).get("L9b_identity", {}).get("attempts", [])
    item, expected = att[0]["item"], att[0]["expected_source_frame"]
    media = ROOT / "media" / s["A"] / Path(item["file"]).name
    box = moving_region(media)
    errs = region_errors(run_dir() / "still_frame125.png", media, range(expected - 3, expected + 4), box) if box else {}
    ok, why = LC.judge_still_identity(errs, expected)
    record("L9b_identity", ok, reasons=why, method="inset region (attempt 2, founder-approved; definition sha256 %s)" %
           hashlib.sha256(method.read_bytes()).hexdigest(), region=box, expected_source_frame=expected, errors=errs, item=item)


if __name__ == "__main__":
    {"l1a": lambda: check_l1a(state(), "re-evaluated after the driver fix (comparison bug); the failed attempt is kept"),
     "identity-inset": identity_inset, "rejudge-p2": rejudge_p2,
     "l1b": lambda: check_l1b(state(), note="re-evaluated after the one-sided exclusion fix (attempt 1 kept)"), "still-verdict": still_verdict, "prepare": prepare, "install": install, "phase1": phase1, "phase2": phase2, "phase3": phase3, "phase4": phase4}[sys.argv[1]]()
