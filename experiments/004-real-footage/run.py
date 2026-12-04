"""Experiment 004 driver. Phases are split where a GUI step (manual edit, Resolve restart) sits
between them. Usage: run.py phase1|phase2|phase3. Run dir is read from ~/Movies/CW-EXP004/run.txt.
Each phase merges its test results into <run>/results.json; nothing is overwritten silently."""
import glob
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import client  # noqa: E402

ROOT = client.ROOT
RUN = os.path.join(HERE, open(os.path.join(ROOT, "run.txt")).read().strip())
os.environ["CW_RUN_DIR"] = RUN
RESULTS = os.path.join(RUN, "results.json")
STATE = os.path.join(RUN, "state.json")
EXP003_PROJECT = "CW-EXP003-20261204-181620"
FIX = ["F1_land25_h264.mp4", "F2_land2997_hevc.mp4", "F3_port30_h264_noaudio.mp4",
       "F4_land_vfr_h264.mp4", "F5_rot90_50_hevc.mp4", "F6_endcard25_h264.mp4"]


def jload(p, d):
    try:
        return json.load(open(p))
    except FileNotFoundError:
        return d


def jsave(p, o):
    json.dump(o, open(p, "w"), indent=1, default=str)


def record(test, passed, **ev):
    r = jload(RESULTS, {})
    r.setdefault(test, {"attempts": []})["attempts"].append(dict(ev, passed=passed, t=time.strftime("%H:%M:%S")))
    r[test]["passed"] = passed  # latest attempt; all attempts are kept
    jsave(RESULTS, r)
    print("%-4s %s %s" % (test, "PASS" if passed else "FAIL", json.dumps(ev, default=str)[:300]))


def call(op, args=None, note=None):
    return client.call(op, args, note)


def snap(st, tl):
    r = call("snapshot", {"project_id": st["pid"], "timeline": tl})
    assert r["http"] == 200, r
    return r["response"]["result"]["snapshot"]


def save_snap(name, s):
    jsave(os.path.join(RUN, "snap_%s.json" % name), s)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def deliverable_hashes():
    return {os.path.basename(p): sha(p) for p in sorted(glob.glob(os.path.join(ROOT, "deliverables", "*")))}


# ---------------------------------------------------------------------------------------------
def phase1():
    st = jload(STATE, {})
    p = call("probe", note="T0")
    record("T0", p["http"] == 200 and bool(p["response"]["result"].get("version")), probe=p["response"])
    cur = p["response"]["result"]["current_project"]

    # T2: malformed requests
    c = client.cfg()
    tests = []

    def neg(name, expect, body=None, **kw):
        try:
            code, data = client.raw(body, **kw)
        except OSError as e:
            code, data = "conn-error", repr(e)
        tests.append({"case": name, "expect": expect, "got": code, "ok": code == expect,
                      "error": data.get("error") if isinstance(data, dict) else str(data)[:120]})

    ok_body = json.dumps({"op": "probe", "args": {}}).encode()
    neg("wrong token", 403, ok_body, headers={"X-CW-Token": "0" * 64})
    neg("missing token", 403, ok_body, headers={"X-CW-Token": None})
    neg("token in body only", 403, json.dumps({"op": "probe", "args": {}, "token": c["token"]}).encode(),
        headers={"X-CW-Token": None})
    neg("non-json", 400, b"{not json")
    neg("json array", 400, b"[1,2]")
    neg("unknown top-level field", 400, json.dumps({"op": "probe", "args": {}, "x": 1}).encode())
    neg("unknown op exec_python", 400, json.dumps({"op": "exec_python", "args": {}}).encode())
    neg("unknown arg field", 400, json.dumps({"op": "probe", "args": {"x": 1}}).encode())
    neg("wrong type", 400, json.dumps({"op": "snapshot", "args": {"project_id": 5, "timeline": "main"}}).encode())
    neg("missing content-length", 411, None, headers={"Content-Length": None})
    neg("oversize body", 413, b"{" + b" " * (70 * 1024) + b"}")
    neg("GET", 405, None, method="GET")
    base = {"request_id": "neg1", "project_id": "p_0000000000000000", "timeline": "main",
            "expected_revision": "0" * 64, "output_name": "ok", "width": 1920, "height": 1080, "max_seconds": 60}
    for bad in ("../x", "a/b", "", ".hidden", "x.mp4", "a" * 65, "nul\x00x", "~root", "x y"):
        neg("output_name %r" % bad, 400, json.dumps({"op": "render", "args": dict(base, output_name=bad)}).encode())
    neg("width 0", 400, json.dumps({"op": "render", "args": dict(base, width=0)}).encode())
    neg("height 99999", 400, json.dumps({"op": "render", "args": dict(base, height=99999)}).encode())
    neg("max_seconds 0", 400, json.dumps({"op": "render", "args": dict(base, max_seconds=0)}).encode())
    neg("media file escape", 400, json.dumps({"op": "import_assets", "args": {
        "request_id": "neg2", "project_id": "p_0000000000000000",
        "assets": [{"asset_id": "x", "file": "../../../Desktop/x.mp4"}]}}).encode())
    # stalled connection: partial request line, then silence
    s = socket.create_connection(("127.0.0.1", c["port"]))
    s.sendall(b"POST / HTTP/1.1\r\nX-CW-")
    s.settimeout(20)
    t0 = time.time()
    try:
        closed = s.recv(1) == b""
    except socket.timeout:
        closed = False
    stall = round(time.time() - t0, 2)
    s.close()
    after = call("probe", note="after stall")
    tests.append({"case": "stalled connection dropped <=15s, then probe ok", "got": stall,
                  "ok": closed and stall <= 15 and after["http"] == 200})
    record("T2", all(t["ok"] for t in tests), cases=tests)

    # T1 (a, b) before any project exists
    a = call("snapshot", {"project_id": "p_deadbeefdeadbeef", "timeline": "main"}, "T1a")
    b = call("snapshot", {"project": EXP003_PROJECT, "timeline": "main"}, "T1b")
    b2 = call("open_project", {"project_id": EXP003_PROJECT}, "T1b2 name as id")
    t1 = {"a_unregistered_id": a["http"], "b_legacy_name_field": b["http"], "b2_name_as_project_id": b2["http"]}
    # T1(d): only if a non-registered, non-untitled project is open now
    if cur and cur != "Untitled Project":
        d = call("create_project", {"request_id": "t1d", "label": "t1d", "fps": "25", "width": 1920, "height": 1080}, "T1d")
        t1["d_switch_away_from_unregistered"] = d["http"]
        t1["d_current_after"] = call("probe")["response"]["result"]["current_project"]
        st["t1d_blocked"] = True
        jsave(STATE, st)
        record("T1", False, note="partial: (d) exercised; close the open project in the GUI, rerun phase1", **t1)
        return
    st["t1"] = t1
    run_id = os.path.basename(RUN).replace("run-", "")
    cp = call("create_project", {"request_id": "cp-" + run_id, "label": run_id, "fps": "25",
                                 "width": 1920, "height": 1080})
    assert cp["http"] == 200, cp
    st["pid"] = cp["response"]["result"]["project_id"]
    st["project_name"] = cp["response"]["result"]["name"]
    imp = call("import_assets", {"request_id": "imp-" + run_id, "project_id": st["pid"],
                                 "assets": [{"asset_id": f.split("_")[0], "file": f} for f in FIX]})
    assert imp["http"] == 200, imp
    st["resolve_clip_props"] = imp["response"]["result"]["imported"]
    jsave(os.path.join(RUN, "resolve_clip_props.json"), st["resolve_clip_props"])
    # deterministic rough cut (NOT creative editing): F1..F5 in order, source 0.5 s -> 3.5 s each,
    # in each clip's own frames, at the frame rate Resolve reports for that clip.
    segs = []
    for f in FIX[:5]:
        aid = f.split("_")[0]
        fps = float(st["resolve_clip_props"][aid]["FPS"])
        segs.append({"asset_id": aid, "src_in": round(0.5 * fps), "src_out": round(3.5 * fps)})
    st["rough_cut_rule"] = "F1..F5 in order; each source [0.5 s, 3.5 s) at Resolve-reported clip FPS"
    st["segments"] = segs
    bt = call("build_timeline", {"request_id": "bt-" + run_id, "project_id": st["pid"], "timeline": "main",
                                 "expected_revision": "absent", "segments": segs})
    assert bt["http"] == 200, bt
    s1 = bt["response"]["result"]["snapshot"]
    save_snap("S1_roughcut", s1)
    st["rev_S1"] = s1["revision"]
    # T1(c): second registered project open -> op on first must be 409 and must not switch
    oth = call("create_project", {"request_id": "cpo-" + run_id, "label": run_id + "-other", "fps": "25",
                                  "width": 1920, "height": 1080})
    st["other_pid"] = oth["response"]["result"]["project_id"]
    c1 = call("snapshot", {"project_id": st["pid"], "timeline": "main"}, "T1c")
    cur_c = call("probe")["response"]["result"]["current_project"]
    t1.update(c_op_on_non_open_project=c1["http"], c_current_after=cur_c,
              c_unchanged=cur_c == oth["response"]["result"]["name"])
    op = call("open_project", {"project_id": st["pid"]})
    t1["reopen_main"] = op["http"]
    t1["registered_other_name"] = oth["response"]["result"]["name"]
    record("T1", a["http"] == 403 and b["http"] == 400 and b2["http"] == 403 and c1["http"] == 409
           and t1["c_unchanged"] and op["http"] == 200, **t1)
    jsave(STATE, st)
    print("S1 revision", s1["revision"][:12], "V1:", [(i["asset_id"], i["start"], i["end"]) for i in s1["tracks"]["V1"]["items"]])


def rss_sampler(stop, out):
    while not stop.is_set():
        r = subprocess.run(["ps", "-axo", "pid=,rss=,comm="], capture_output=True, text=True).stdout
        for line in r.splitlines():
            parts = line.split(None, 2)
            if len(parts) == 3 and parts[2].endswith("/Resolve"):
                out.append((round(time.time(), 1), int(parts[1]) * 1024))
        stop.wait(1.0)


def render(st, rid, tl, rev, name, w, h, cancel_after=None):
    cancel = os.path.join(ROOT, "cancel", rid)
    timer = None
    if cancel_after is not None:
        timer = threading.Timer(cancel_after, lambda: open(cancel, "w").close())
        timer.start()
    r = call("render", {"request_id": rid, "project_id": st["pid"], "timeline": tl, "expected_revision": rev,
                        "output_name": name, "width": w, "height": h, "max_seconds": 600})
    if timer:
        timer.cancel()
    path = os.path.join(RUN, "render_%s.json" % rid)
    jsave(path, r["response"])
    return r, path


def publish(result_path, name, w, h, frames, snap_file):
    reg = os.path.join(ROOT, "state", "registry.json")
    # v2.1: publish.py takes the render request id; expectations come from the bridge journal.
    # w, h and frames are no longer passed (kept in the signature for the exp 004 call sites).
    rid = os.path.basename(result_path)[len("render_"):-len(".json")]
    p = subprocess.run([sys.executable, os.path.join(HERE, "publish.py"), rid, name, "--",
                        snap_file, os.path.join(RUN, "media_before.json"), reg,
                        os.path.join(RUN, "content_%s.json" % name)], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout or "{}")


def phase2():
    st = jload(STATE, {})
    pid, run_id = st["pid"], os.path.basename(RUN).replace("run-", "")
    s2 = snap(st, "main")
    save_snap("S2_after_gui", s2)
    st["rev_S2"] = s2["revision"]
    gui_changed = s2["revision"] != st["rev_S1"]
    print("GUI change detected:", gui_changed, [(i["asset_id"], i["start"], i["end"]) for i in s2["tracks"]["V1"]["items"]])

    # T4: stale request
    stale = call("append", {"request_id": "stale-" + run_id, "project_id": pid, "timeline": "main",
                            "expected_revision": st["rev_S1"], "asset_id": "F6", "src_in": 0, "src_out": 50}, "T4")
    r_after = snap(st, "main")["revision"]
    record("T4", gui_changed and stale["http"] == 409 and r_after == st["rev_S2"],
           gui_changed=gui_changed, http=stale["http"], error=stale["response"].get("error"),
           revision_unchanged=r_after == st["rev_S2"])

    # T9: targeted append on the current revision
    app_args = {"request_id": "app-" + run_id, "project_id": pid, "timeline": "main",
                "expected_revision": st["rev_S2"], "asset_id": "F6", "src_in": 0, "src_out": 50}
    app = call("append", app_args, "T9")
    res = app["response"].get("result", {})
    s3 = snap(st, "main")
    save_snap("S3_after_append", s3)
    st["rev_S3"] = s3["revision"]
    v2, v3 = s2["tracks"]["V1"]["items"], s3["tracks"]["V1"]["items"]
    a2, a3 = s2["tracks"].get("A1", {"items": []})["items"], s3["tracks"].get("A1", {"items": []})["items"]
    new = v3[len(v2):]
    record("T9", app["http"] == 200 and v3[:len(v2)] == v2 and a3[:len(a2)] == a2 and len(new) == 1
           and new[0]["asset_id"] == "F6" and new[0]["duration"] == 50 and new[0]["start"] == max(i["end"] for i in v2)
           and res.get("preserved_prior_v1") is True,
           http=app["http"], new_item=new, prior_v1_identical=v3[:len(v2)] == v2, prior_a1_identical=a3[:len(a2)] == a2,
           bridge_says_preserved=res.get("preserved_prior_v1"))

    # T3: retry safety
    rep = call("append", app_args, "T3 replay")
    s_rep = snap(st, "main")
    diff = call("append", dict(app_args, src_out=40), "T3 same id, different args")
    newid = call("append", dict(app_args, request_id="app2-" + run_id), "T3 new id, stale revision")
    s_end = snap(st, "main")
    record("T3", rep["http"] == 200 and rep["response"]["result"].get("replayed") is True
           and s_rep["revision"] == st["rev_S3"] and len(s_rep["tracks"]["V1"]["items"]) == len(v3)
           and diff["http"] == 409 and newid["http"] == 409 and s_end["revision"] == st["rev_S3"],
           replay_http=rep["http"], replayed=rep["response"].get("result", {}).get("replayed"),
           v1_count_after_replay=len(s_rep["tracks"]["V1"]["items"]), diff_args_http=diff["http"],
           new_id_stale_rev_http=newid["http"], revision_unchanged=s_end["revision"] == st["rev_S3"])

    # 9:16 derivation (fit/letterbox, not reframe)
    dv = call("derive_vertical", {"request_id": "dv-" + run_id, "project_id": pid, "timeline": "main",
                                  "expected_revision": st["rev_S3"], "new_timeline": "main_9x16"})
    assert dv["http"] == 200, dv
    sv = dv["response"]["result"]["snapshot"]
    save_snap("V_9x16", sv)
    st["rev_V"] = sv["revision"]
    st["derive_source_unchanged"] = dv["response"]["result"]["source_unchanged"]

    jsave(STATE, st)
    render_and_failure_tests(st, s3, sv)


def render_and_failure_tests(st, s3, sv, reuse_9x16=False):
    pid, run_id = st["pid"], os.path.basename(RUN).replace("run-", "")
    # renders (with RSS sampling)
    stop, rss = threading.Event(), []
    th = threading.Thread(target=rss_sampler, args=(stop, rss))
    th.start()
    m = {}
    r16, p16 = render(st, "r16-" + run_id, "main", st["rev_S3"], "main_16x9", 1920, 1080)
    m["render_16x9_s"] = r16["response"].get("result", {}).get("seconds")
    pub16 = publish(p16, "cw004_main_16x9", 1920, 1080, s3["length"], os.path.join(RUN, "snap_S3_after_append.json"))
    if reuse_9x16:  # published in phase2 from revision rev_V, which phase2b confirmed unchanged
        p9 = os.path.join(RUN, "render_r9-%s.json" % run_id)
        r9 = {"response": jload(p9, {})}
        m["render_9x16_s"] = r9["response"].get("result", {}).get("seconds")
        man = jload(os.path.join(ROOT, "deliverables", "cw004_main_9x16.json"), {})
        pub9 = (0 if man.get("published") is not False and man.get("sha256") else 1, man)
    else:
        r9, p9 = render(st, "r9-" + run_id, "main_9x16", st["rev_V"], "main_9x16", 1080, 1920)
        m["render_9x16_s"] = r9["response"].get("result", {}).get("seconds")
        pub9 = publish(p9, "cw004_main_9x16", 1080, 1920, sv["length"], os.path.join(RUN, "snap_V_9x16.json"))
    jsave(os.path.join(RUN, "publish_good.json"), {"16x9": pub16, "9x16": pub9})
    record("T10", pub16[0] == 0 and pub9[0] == 0 and r16["response"].get("result", {}).get("completed") is True
           and r9["response"].get("result", {}).get("completed") is True,
           publish_16x9_rc=pub16[0], publish_9x16_rc=pub9[0], refused=[pub16[1].get("refused"), pub9[1].get("refused")],
           verify_16x9=pub16[1].get("verify", "")[:600], verify_9x16=pub9[1].get("verify", "")[:600],
           content_16x9=pub16[1].get("content", "")[:600], content_9x16=pub9[1].get("content", "")[:600])

    # T5 + T7: cancelled render must not become a deliverable; existing deliverables intact
    before = deliverable_hashes()
    rc, pc = render(st, "rc-" + run_id, "main", st["rev_S3"], "cancelled_16x9", 1920, 1080, cancel_after=1.0)
    rcr = rc["response"].get("result", {})
    pubc = publish(pc, "cw004_cancelled", 1920, 1080, s3["length"], os.path.join(RUN, "snap_S3_after_append.json"))
    overwrite = publish(p16, "cw004_main_16x9", 1920, 1080, s3["length"], os.path.join(RUN, "snap_S3_after_append.json"))
    after = deliverable_hashes()
    stop.set()
    th.join()
    record("T5", rc["http"] == 200 and rcr.get("completed") is False and pubc[0] != 0
           and not any(k.startswith("cw004_cancelled") for k in after),
           render_http=rc["http"], completed=rcr.get("completed"), stop_reason=rcr.get("stop_reason"),
           status=rcr.get("status"), staging_files=rcr.get("files"), publish_rc=pubc[0],
           publish_refused=pubc[1].get("refused"))
    record("T7", before == after and len(before) == 4 and overwrite[0] != 0,
           before=before, after=after, overwrite_rc=overwrite[0], overwrite_refused=overwrite[1].get("refused"))

    # T6: verifier exit codes
    scratch = os.path.join(RUN, "t6_scratch")
    os.makedirs(scratch, exist_ok=True)
    good = os.path.join(ROOT, "deliverables", "cw004_main_16x9.mp4")
    empty = os.path.join(scratch, "empty.mp4")
    open(empty, "w").close()
    trunc = os.path.join(scratch, "truncated.mp4")
    data = open(good, "rb").read() if os.path.exists(good) else b""
    open(trunc, "wb").write(data[:len(data) // 2])
    stub = [os.path.join(rcr["staging_dir"], f) for f in rcr.get("files", []) if f.endswith(".mp4")]
    std = ["--fps", "25", "--frames", str(s3["length"])]
    cases = [("missing", os.path.join(scratch, "nope.mp4"), ["--width", "1920", "--height", "1080"], 1),
             ("zero-byte", empty, ["--width", "1920", "--height", "1080"], 1),
             ("truncated", trunc, ["--width", "1920", "--height", "1080"], 1),
             ("wrong dims", good, ["--width", "1080", "--height", "1920"], 1),
             ("good", good, ["--width", "1920", "--height", "1080"], 0)]
    if stub:
        cases.insert(2, ("cancelled stub", stub[0], ["--width", "1920", "--height", "1080"], 1))
    t6 = []
    for name, f, dims, expect in cases:
        v = subprocess.run([sys.executable, os.path.join(HERE, "verify_export.py"), f] + dims + std,
                           capture_output=True, text=True)
        t6.append({"case": name, "rc": v.returncode, "expect": expect, "ok": v.returncode == expect,
                   "out": v.stdout.strip()[:300]})
    bad_usage = subprocess.run([sys.executable, os.path.join(HERE, "verify_export.py"), good], capture_output=True)
    t6.append({"case": "usage error", "rc": bad_usage.returncode, "expect": 2, "ok": bad_usage.returncode == 2})
    record("T6", all(c["ok"] for c in t6), cases=t6, cancelled_stub_present=bool(stub))
    shutil.rmtree(scratch)

    call("save", {"project_id": pid})
    st["final_rev_main"], st["final_rev_9x16"] = snap(st, "main")["revision"], snap(st, "main_9x16")["revision"]
    st["final_item_ids_main"] = snap(st, "main")["item_unique_ids"]
    m["rss_samples"] = len(rss)
    m["resolve_rss_peak_mb"] = round(max([b for _, b in rss] or [0]) / 2**20)
    m["resolve_rss_min_mb"] = round(min([b for _, b in rss] or [0]) / 2**20)
    st["metrics_phase2"] = m
    jsave(STATE, st)
    print(json.dumps(m))



def phase2b():
    """Resume after the bridge snapshot fix: re-check revisions, then renders and failure tests.
    The 9x16 deliverable published in phase2 is kept if its timeline revision is unchanged."""
    st = jload(STATE, {})
    s3, sv = snap(st, "main"), snap(st, "main_9x16")
    ok = s3["revision"] == st["rev_S3"] and sv["revision"] == st["rev_V"]
    print("revisions match phase2 records:", ok, s3["revision"][:12], st["rev_S3"][:12], sv["revision"][:12], st["rev_V"][:12])
    st["phase2b_revisions_match"] = ok
    jsave(STATE, st)
    if not ok:
        return
    render_and_failure_tests(st, s3, sv, reuse_9x16=True)


def phase3():
    st = jload(STATE, {})
    pid = st["pid"]
    p = call("probe", note="after restart")
    op = call("open_project", {"project_id": pid}, "T11 reopen")
    sm, sv = snap(st, "main"), snap(st, "main_9x16")
    save_snap("R_main_after_restart", sm)
    save_snap("R_9x16_after_restart", sv)
    record("T11", op["http"] == 200 and sm["revision"] == st["final_rev_main"] and sv["revision"] == st["final_rev_9x16"],
           probe=p["response"].get("result"), open_http=op["http"],
           main_equal=sm["revision"] == st["final_rev_main"], vertical_equal=sv["revision"] == st["final_rev_9x16"],
           item_unique_ids_stable_across_restart=sm["item_unique_ids"] == st["final_item_ids_main"])
    # T8: originals unmodified
    now = os.path.join(RUN, "media_after.json")
    subprocess.run([sys.executable, os.path.join(HERE, "inspect_media.py"), os.path.join(ROOT, "media"), now],
                   capture_output=True)
    b, a = jload(os.path.join(RUN, "media_before.json"), {}), jload(now, {})
    keys = ("sha256", "bytes", "mtime")
    record("T8", set(b) == set(a) and all(b[f][k] == a[f][k] for f in b for k in keys),
           files=sorted(b), identical={f: all(b[f][k] == a.get(f, {}).get(k) for k in keys) for f in b},
           extra_files_in_media=sorted(set(a) - set(b)))

    # T12: measurements
    def du(d):
        tot = 0
        for dp, _, fs in os.walk(d):
            tot += sum(os.path.getsize(os.path.join(dp, f)) for f in fs)
        return tot
    calls = [json.loads(line) for line in open(os.path.join(RUN, "calls.jsonl"))]
    lat = {}
    for c in calls:
        if c["http"] == 200:
            lat.setdefault(c["op"], []).append(c["client_seconds"])
    m = dict(st.get("metrics_phase2", {}),
             op_latency_s={k: {"n": len(v), "max": max(v), "median": sorted(v)[len(v) // 2]} for k, v in lat.items()},
             bytes={d: du(os.path.join(ROOT, d)) for d in ("media", "staging", "deliverables", "state")},
             requests_total=len(calls))
    record("T12", bool(m.get("render_16x9_s")) and m.get("rss_samples", 0) > 0, **m)
    call("stop", note="end")


if __name__ == "__main__":
    {"phase1": phase1, "phase2": phase2, "phase2b": phase2b, "phase3": phase3}[sys.argv[1]]()
