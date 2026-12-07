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

    def screenshot(self, name):
        try:
            from cdp import Browser
            from test_w1b_browser import new_link
        except Exception as e:  # noqa: BLE001
            print("screenshot skipped:", e)
            return None
        s = state()
        br = Browser(width=1600, height=1100)
        try:
            br.navigate(new_link(run_dir() / "cwdata").replace("127.0.0.1:0", f"127.0.0.1:{self.server.port}"))
            br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")
            br.navigate(f"{self.server.origin}/#/editing?brand={s['A']}&project={s['pA']}")
            br.wait("document.querySelector('[data-testid=bridge-bar]')")
            br.pump(1.5)
            p = run_dir() / "screenshots" / f"{name}.png"
            p.parent.mkdir(exist_ok=True)
            br.screenshot(p, full=True)
            return str(p)
        finally:
            br.close()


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


def install():
    src = HERE / "cw_bridge.py"
    done = []
    for d in SCRIPTS:
        t = d / INSTALL_NAME
        if t.exists() and sha(t) != sha(src):
            sys.exit(f"refused: {t} exists with different content; nothing was changed")
        if not t.exists():
            shutil.copyfile(src, t)
        done.append({"file": str(t), "sha256": sha(t)})
    save_state(installed=done, scripts_after_install=scripts_hashes())
    print("installed", [x["file"] for x in done])


# ------------------------------------------------------------------------------------------------ phase 1
def phase1():
    s = state()
    with CW() as cw:
        # L1: the new file is v2.3; every other script file is unchanged
        after = scripts_hashes()
        others = {k: v for k, v in after.items() if not k.endswith(INSTALL_NAME)}
        new = {k: v for k, v in after.items() if k.endswith(INSTALL_NAME)}
        record("L1a", others == s["scripts_before"] and len(new) == len(SCRIPTS) and set(new.values()) == {s["bridge_sha"]},
               installed=new, others_unchanged=others == s["scripts_before"])
        # L2: connection and explicit registration, isolation
        st = cw.call("GET", f"/api/editing/status?brand={s['A']}&project={s['pA']}")[1]
        record("L2a", st.get("state") == "connected" and str(st.get("version", "")).startswith("2.3"), status=st)
        stb, bind = cw.call("POST", f"{cw.b}/bind", {"create": {"label": "live", "fps": "25", "width": 1920, "height": 1080},
                                                     "request_id": rid()})
        bB = f"/api/brands/{s['B']}/projects/{s['pB']}/editing"
        reg_b = cw.call("GET", f"{bB}/registry")[1]
        cross = cw.call("POST", f"{bB}/bind", {"bridge_project_id": bind.get("bridge_project_id", "x")})
        record("L2b", stb == 201 and bind["bridge_project_id"] not in [x["bridge_project_id"] for x in reg_b.get("projects", [])]
               and cross[0] in (403, 404, 409), bind=bind, b_registry=reg_b, b_bind=cross)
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
        v1 = cw.items("V1")
        record("L3", o.get("status") == "done" and rf.get("revision") == snap["revision"]
               and [(x["start"], x["end"]) for x in v1] == [(0, 50), (50, 100)]
               and all(abs(a - b) <= 1 for a, b in frames.values()), frames=frames, v1=v1, refresh=rf)
        save_state(aid=aid)
        # L4: operations through CW
        res = {}
        st, o, _ = cw.op("add_track", {"kind": "video"})
        res["add_track"] = o.get("status")
        rev0 = cw.snap()["revision"]
        st, pl, _ = cw.op("place_clip", {"asset_id": aid["F6"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"})
        st, rv, _ = cw.op("revert_placement", {"op_id": pl["id"]})
        res["revert"] = {"place": pl.get("status"), "revert": rv.get("status"), "restored": cw.snap()["revision"] == rev0,
                         "check": (rv.get("result") or {}).get("revert_check")}
        st, pl, _ = cw.op("place_clip", {"asset_id": aid["F6"], "src_in": 0, "src_out": 20, "track": 2, "record_frame": 60, "media": "video"})
        first = [cw.items("V1")[0]["uid"], cw.items("A1")[0]["uid"]]
        rev = cw.snap()["revision"]
        pf = cw.call("POST", f"{cw.b}/preflight", {"op": "remove_items", "args": {"unique_ids": first, "ripple": True},
                                                    "expected_revision": rev})[1]
        st, rp, _ = cw.op("remove_items", {"unique_ids": first, "ripple": True}, rev=rev, confirm={"ripple": pf["ripple_impact"]["digest"]})
        res["ripple"] = {"impact": pf["ripple_impact"], "status": rp.get("status"), "check": (rp.get("result") or {}).get("ripple_check")}
        repl = {}
        u = cw.items("V1")[0]["uid"]
        for op, args in (("trim_item", {"unique_id": u, "new_start": 5, "new_end": 45}), ("move_item", None), ("split_item", None)):
            if op == "move_item":
                args = {"unique_id": cw.items("V1")[0]["uid"], "new_start": 120}
            if op == "split_item":
                args = {"unique_id": next(x["uid"] for x in cw.items("V1") if x["start"] == 120), "at": 130}
            rev = cw.snap()["revision"]
            d = cw.call("POST", f"{cw.b}/preflight", {"op": op, "args": args, "expected_revision": rev})[1].get("replacement", {})
            st, o, _ = cw.op(op, args, rev=rev, confirm={"replacement": d.get("digest", "")}) if d.get("eligible") else (None, {}, None)
            repl[op] = {"eligible": d.get("eligible"), "reasons": d.get("reasons"), "status": o.get("status"),
                        "ids": (o.get("result") or {}).get("identity_changed")}
        res["replacement"] = repl
        res["after"] = {k: [(x["start"], x["end"], len(x["linked"])) for x in cw.items(k)] for k in ("V1", "A1", "V2")}
        v2 = cw.items("V2")
        st, o, _ = cw.op("remove_items", {"unique_ids": [x["uid"] for x in v2], "ripple": False})
        res["remove_gap"] = {"status": o.get("status"), "v2_after": cw.items("V2")}
        ok4 = (res["revert"]["restored"] and res["ripple"]["status"] == "done" and all(r["status"] == "done" for r in repl.values())
               and res["remove_gap"]["status"] == "done" and not res["remove_gap"]["v2_after"])
        record("L4", ok4, **res)
        # L9: playhead and still
        rev = cw.snap()["revision"]
        ph = cw.call("POST", f"{cw.b}/playhead", {"frame": 30})[1]
        ph_read = cw.call("GET", f"{cw.b}/playhead")[1]  # read before the still, which moves the playhead to its frame
        st, still = cw.call("POST", f"{cw.b}/still", {"frame": 12, "verification_run": True})
        sp = None
        if st == 200:
            stt, hh, img = cw.c.raw("GET", f"{cw.b}/stills/{still['name']}", headers={"Cookie": f"cw_session={cw.c.cookie}"})
            sp = run_dir() / "still_frame12.png"
            sp.write_bytes(img)
        record("L9a", ph.get("match") is True and ph_read.get("frame") == 30, playhead=ph, read_back=ph_read)
        record("L9b", st == 200 and sp is not None and cw.snap()["revision"] == rev, status=st, still=still, file=str(sp),
               note="pass/fail of ExportCurrentFrameAsStill on this machine; the founder compares the PNG with Resolve's viewer")
        # L7: render -> verified deliverable; cancelled render -> none
        st, rn, _ = cw.op("render", {"output_name": "w3b_live", "width": 1920, "height": 1080, "max_seconds": 300})
        ov = cw.call("GET", cw.b)[1]
        dl = [d for d in ov["deliverables"] if d["op_id"] == rn.get("id")]
        body = {"request_id": rid(), "op": "render", "args": {"output_name": "w3b_cancel", "width": 1920, "height": 1080,
                                                               "max_seconds": 300}, "expected_revision": cw.snap()["revision"]}
        st2, rc = cw.call("POST", f"{cw.b}/ops", body)
        cancel = cw.call("POST", f"{cw.b}/ops/{rc['id']}/cancel", {}) if rc.get("status") == "pending" else (None, "already finished")
        rc = cw.wait(rc["id"])
        dl2 = [d for d in cw.call("GET", cw.b)[1]["deliverables"] if d["op_id"] == rc["id"]]
        record("L7a", rn.get("status") == "done" and len(dl) == 1, render=rn, deliverable=dl)
        record("L7b", rc["status"] in ("cancelled", "failed") and not dl2, cancel=cancel, op=rc,
               note="if the render finished before the cancel arrived this attempt fails and is kept")
        save_state(pre_gui_revision=cw.snap()["revision"], pre_gui_items=cw.items())
        cw.screenshot("L10_phase1_studio_live")
    print("\nFOUNDER STEP: in Resolve, project CW-W3B-live-*, timeline 'main':\n"
          "  1. trim the END of the first clip on V1 by about 10 frames (drag its right edge left);\n"
          "  2. add a clip marker on the clip at 120 on V1 (select it, press M).\n"
          "Do not touch anything else. Then run: python3 run_live.py phase2")


# ------------------------------------------------------------------------------------------------ phase 2
def phase2():
    s = state()
    with CW() as cw:
        rf = cw.call("POST", f"{cw.b}/refresh", {})[1]
        diff = rf.get("diff") or {}
        record("L5a", rf.get("changed") is True and bool(diff), refresh=rf)
        st, d, _ = cw.op("add_track", {"kind": "audio"}, rev=s["pre_gui_revision"])
        record("L5b", st == 409 and d.get("current") == cw.snap()["revision"], status=st, answer=d)
        human = {x["uid"]: x for x in cw.items()}
        st, o, body = cw.op("add_track", {"kind": "audio"})
        after = {x["uid"]: x for x in cw.items()}
        same = {u: after.get(u) == x for u, x in human.items()}
        record("L5c", o.get("status") == "done" and all(same.values()), op=o, unchanged=same)
        marked = [x for x in cw.items("V1") if x.get("markers")]
        if marked:
            st, d, _ = cw.op("move_item", {"unique_id": marked[0]["uid"], "new_start": 400}, confirm={"replacement": "a" * 64})
            rp = d.get("replacement") or {}
            record("L5d", st == 409 and rp.get("eligible") is False and any("marker" in r for r in rp.get("reasons", [])), answer=d)
        else:
            record("L5d", False, note="no V1 item with a clip marker was read back")
        # L6: identical retry
        rev = cw.snap()["revision"]
        st, o2 = cw.call("POST", f"{cw.b}/ops", body)
        record("L6", st == 200 and o2.get("replayed") is True and o2.get("id") == o.get("id") and cw.snap()["revision"] == rev, answer=o2)
        # L8a: stop through CW
        st0 = cw.call("GET", "/api/editing/status")[1]
        r = cw.call("POST", "/api/editing/bridge/stop", {})[1]
        time.sleep(2)
        st1 = cw.call("GET", "/api/editing/status")[1]
        pid = st0.get("pid")
        alive = False
        if pid:
            try:
                os.kill(int(pid), 0)  # existence probe only; nothing is signalled
                alive = True
            except OSError:
                alive = False
        record("L8a", r.get("stopped") is True and not (ROOT / "bridge.json").exists() and st1.get("state") == "not_running"
               and not alive, before=st0, answer=r, after=st1, pid_alive=alive)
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
        while time.time() - t0 < 180:
            try:
                os.kill(int(pid), 0)  # existence probe only
            except (OSError, TypeError, ValueError):
                gone = True
                break
            time.sleep(1)
        record("L8b", gone and not (ROOT / "bridge.json").exists(), pid=pid, seconds=round(time.time() - t0, 1),
               bridge_json_left=(ROOT / "bridge.json").exists())
    print("\nFOUNDER STEP: relaunch Resolve, start the bridge (Workspace > Scripts > cw_bridge_w3b), then run: python3 run_live.py phase4")


def phase4():
    s = state()
    with CW() as cw:
        st = cw.call("GET", f"/api/editing/status?brand={s['A']}&project={s['pA']}")[1]
        op = cw.call("POST", f"{cw.b}/open", {})
        rev = cw.call("POST", f"{cw.b}/refresh", {})[1].get("revision")
        ev = [e for e in cw.call("GET", cw.b)[1]["events"] if e["kind"] == "bridge_instance"]
        record("L8c", st.get("state") == "connected" and st.get("instance") != s["pre_quit"].get("instance")
               and op[0] == 200 and rev is not None and rev == s["pre_quit_revision"] and bool(ev), status=st, open=op, revision=rev, expected=s["pre_quit_revision"])
        cw.screenshot("L10_phase4_after_relaunch")
    src_now = fixture_facts(SRC_MEDIA)
    copies_now = fixture_facts(ROOT / "media" / s["A"])
    record("L10", src_now == s["src_fixtures"] and copies_now == s["copies"]
           and len(list((run_dir() / "screenshots").glob("*.png"))) >= 2, src=src_now, copies=copies_now)
    others = {k: v for k, v in scripts_hashes().items() if not k.endswith(INSTALL_NAME)}
    record("L1b", others == s["scripts_before"] and w3a_state_hashes() == s["w3a_state_before"],
           w3a_state_unchanged=w3a_state_hashes() == s["w3a_state_before"])
    r = jload(run_dir() / "results.json", {})
    print({k: v["passed"] for k, v in sorted(r.items())})


if __name__ == "__main__":
    {"prepare": prepare, "install": install, "phase1": phase1, "phase2": phase2, "phase3": phase3, "phase4": phase4}[sys.argv[1]]()
