"""W3-A live Resolve verification driver (criteria L1-L9 in docs/W3A_ACCEPTANCE.md). RUN ONLY WITH FOUNDER APPROVAL.

Phases (a human step sits between them):
  prepare  no Resolve: copies the six SYNTHETIC exp 004 fixtures (1.3 MB, read-only copies) into ~/Movies/CW-W3A/media,
           inspects them (ffprobe), records hashes, the installed Scripts folder hashes, and a new run dir.
  phase1   bridge v2.2 running (one Scripts click): L1 probe, L2 isolation, L3 readback vs ffprobe, L4 primitive matrix on
           timeline `lab`, then builds timeline `main` for the founder's GUI edit and stops.
  phase2   after the founder's GUI edit: L5 readback diff, stale 409, targeted revision preserving the edit, L6 replay,
           L7 renders 16:9 and 9:16 + independent verification + publication, L8 originals unchanged.
  phase3   after quitting and relaunching Resolve (one click): L9 reopen by registry identity, revisions equal.
Every call is logged to <run>/calls.jsonl; results.json keeps every attempt. Nothing here is AI editing.
"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EXP4 = os.path.join(os.path.dirname(HERE), "004-real-footage")
HOME = os.path.expanduser("~")
ROOT = os.environ.setdefault("CW_BRIDGE_ROOT", os.path.join(HOME, "Movies", "CW-W3A"))
sys.path.insert(0, EXP4)
import client  # noqa: E402  (exp 004 stdlib client; reads CW_BRIDGE_ROOT)

sys.path.insert(0, HERE)
import readback  # noqa: E402

SRC_MEDIA = os.environ.get("CW_W3A_SRC_MEDIA") or os.path.join(HOME, "Movies", "CW-EXP004", "media")
_C = os.path.join(HOME, "Library", "Containers", "com.blackmagic-design.DaVinciResolveLite", "Data", "Library", "Application Support")
SCRIPTS = [os.environ["CW_W3A_SCRIPTS"]] if os.environ.get("CW_W3A_SCRIPTS") else [
    os.path.join(_C, "Fusion", "Scripts", "Utility"),
    os.path.join(_C, "Blackmagic Design", "DaVinci Resolve", "Fusion", "Scripts", "Utility")]  # v2 is in both
FIX = {"F1": "F1_land25_h264.mp4", "F2": "F2_land2997_hevc.mp4", "F3": "F3_port30_h264_noaudio.mp4",
       "F4": "F4_land_vfr_h264.mp4", "F5": "F5_rot90_50_hevc.mp4", "F6": "F6_endcard25_h264.mp4"}
RUN_TXT = os.path.join(ROOT, "run.txt")
OUTBASE = os.environ.get("CW_W3A_OUT") or HERE  # dry runs write outside the repo


def jload(p, d=None):
    try:
        return json.load(open(p))
    except FileNotFoundError:
        return d


def jsave(p, o):
    json.dump(o, open(p, "w"), indent=1, default=str)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run_dir():
    return os.path.join(OUTBASE, open(RUN_TXT).read().strip())


def record(test, passed, **ev):
    p = os.path.join(run_dir(), "results.json")
    r = jload(p, {})
    r.setdefault(test, {"attempts": []})["attempts"].append(dict(ev, passed=passed, t=time.strftime("%H:%M:%S")))
    r[test]["passed"] = passed  # latest attempt; every attempt is kept
    jsave(p, r)
    print("%-4s %s" % (test, "PASS" if passed else "FAIL"))


def call(op, args=None, note=None):
    os.environ["CW_RUN_DIR"] = run_dir()
    return client.call(op, args, note)


def ok(r):
    return r["http"] == 200


def res(r):
    return r["response"].get("result", {}) if isinstance(r["response"], dict) else {}


class S:
    """Run state (state.json in the run dir)."""
    def __init__(s):
        s.p = os.path.join(run_dir(), "state.json")
        s.d = jload(s.p, {})
    def __getitem__(s, k): return s.d[k]
    def __setitem__(s, k, v): s.d[k] = v; jsave(s.p, s.d)
    def get(s, k, d=None): return s.d.get(k, d)


def snap(st, tl, name=None):
    r = call("snapshot", {"project_id": st["pid"], "timeline": tl})
    assert ok(r), r
    s = res(r)["snapshot"]
    if name:
        jsave(os.path.join(run_dir(), "snap_%s.json" % name), s)
    return s


def A(k):
    """Asset ids are global in the bridge registry: suffix them per run (attempt 3 found the collision)."""
    return "%s-%s" % (k, open(RUN_TXT).read().strip()[-15:])


def base(aid):
    return aid.split("-")[0] if aid else aid


def rid(tag):
    return "%s-%s" % (tag, open(RUN_TXT).read().strip()[-15:])


def scripts_hashes():
    return {p: sha(p) for d in SCRIPTS for p in sorted(glob.glob(os.path.join(d, "*")))}


def media_facts():
    return {os.path.basename(p): {"sha256": sha(p), "size": os.stat(p).st_size, "mtime": os.stat(p).st_mtime}
            for p in sorted(glob.glob(os.path.join(ROOT, "media", "*.mp4")))}


# ---------------------------------------------------------------------------------------------------------------------
def prepare():
    stamp = time.strftime("%Y%m%d-%H%M%S")
    rd = "out/run-" + stamp
    os.makedirs(os.path.join(OUTBASE, rd))
    for d in ("media", "staging", "cancel", "state", "deliverables"):
        os.makedirs(os.path.join(ROOT, d), mode=0o700, exist_ok=True)
    open(RUN_TXT, "w").write(rd)
    for f in FIX.values():
        dst = os.path.join(ROOT, "media", f)
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(SRC_MEDIA, f), dst)
            os.chmod(dst, 0o444)
    subprocess.run([sys.executable, os.path.join(EXP4, "inspect_media.py"), os.path.join(ROOT, "media"),
                    os.path.join(run_dir(), "media_before.json")], check=True)
    jsave(os.path.join(run_dir(), "prepare.json"), {"scripts_before": scripts_hashes(), "media": media_facts(),
                                                     "exp004_sources": {f: sha(os.path.join(SRC_MEDIA, f)) for f in FIX.values()}})
    print("prepared", rd)


def phase1():
    st = S()
    # L1: probe; the v2 file is untouched and v2.2 is a separate file.
    p = call("probe", note="L1")
    pr = res(p)
    before = jload(os.path.join(run_dir(), "prepare.json"))["scripts_before"]
    now = scripts_hashes()
    v2 = "f619447493a7c4d1165ad47e07e4059264d334be31e40e93f8d7ea7b73cb7e18"
    v2_same = all(now.get(os.path.join(d, "cw_bridge.py")) == before.get(os.path.join(d, "cw_bridge.py")) == v2 for d in SCRIPTS)
    others_same = all(now.get(k) == h for k, h in before.items())  # nothing that existed before was changed
    installed = any(k.endswith("cw_bridge_w3a.py") for k in now)
    if not ok(p) or pr.get("bridge") != "2.2.1":  # e.g. an orphaned older bridge answering: send nothing else
        record("L1", False, probe=p["response"], note="probe failed or wrong bridge version; nothing else sent")
        return
    record("L1", ok(p) and str(pr.get("bridge", "")).startswith("2.2") and str(pr.get("version", "")).startswith("21.0.3")
           and v2_same and others_same and installed, probe=pr, scripts=now)

    # L2: isolation
    ev = {}
    r = call("snapshot", {"project_id": "p_0000000000000000", "timeline": "main"}, "L2 unregistered")
    ev["unregistered"] = r["http"]
    r = call("create_project", {"request_id": rid("cpA"), "label": "A-" + rid("x")[-15:], "fps": "25",
                                "width": 1920, "height": 1080}, "L2")
    ev["create_A"] = r["http"]
    if not ok(r):
        record("L2", False, note="create_project refused (an unregistered project is open? close it in the GUI)", **ev)
        return
    st["pid"] = res(r)["project_id"]
    r = call("create_project", {"request_id": rid("cpB"), "label": "B-" + rid("x")[-15:], "fps": "25",
                                "width": 1920, "height": 1080}, "L2")
    st["pid_b"] = res(r).get("project_id")
    a_rev_probe = call("snapshot", {"project_id": st["pid"], "timeline": "none"}, "L2 not open")
    ev["op_on_A_while_B_open"] = a_rev_probe["http"]
    ev["open_after"] = res(call("probe"))["current_project"]
    r = call("open_project", {"project_id": st["pid"]}, "L2")
    ev["reopen_A"] = r["http"]
    record("L2", ev["unregistered"] == 403 and ev["op_on_A_while_B_open"] == 409 and ev["open_after"].startswith("CW-W3A-B-")
           and ok(r), **ev)

    # L3: import + readback vs ffprobe
    r = call("import_assets", {"request_id": rid("im"), "project_id": st["pid"],
                               "assets": [{"asset_id": A(k), "file": v} for k, v in FIX.items()]}, "L3")
    imported = res(r).get("imported", {})
    mb = jload(os.path.join(run_dir(), "media_before.json"))
    reg = jload(os.path.join(ROOT, "state", "registry.json"))
    rows = {}
    for k, f in FIX.items():
        m = mb.get(f, {}) if isinstance(mb, dict) else {}
        a = reg["assets"].get(A(k), {})
        rows[k] = {"resolve": imported.get(A(k)), "registry_has_audio": a.get("has_audio"), "ffprobe": {
            x: m.get(x) for x in ("r_frame_rate", "avg_fps", "frames", "audio", "display_size", "orientation", "vfr")}}
    jsave(os.path.join(run_dir(), "l3_readback.json"), rows)
    segs = [{"asset_id": A(k), "src_in": 0, "src_out": n} for k, n in (("F1", 75), ("F2", 90), ("F3", 75), ("F4", 72), ("F5", 100))]
    r = call("build_timeline", {"request_id": rid("bt"), "project_id": st["pid"], "timeline": "main",
                                "expected_revision": "absent", "segments": segs}, "L3/L5 main")
    main = snap(st, "main", "main_built") if ok(r) else {}
    linked = {base(d["asset_id"]): d["linked"] for d in main.get("tracks", {}).get("V1", {}).get("items", [])}
    l3 = ok(r) and all(rows[k]["registry_has_audio"] == rows[k]["ffprobe"]["audio"] for k in FIX) and all(
        (linked.get(k) not in (None, []) if rows[k]["ffprobe"]["audio"] else linked.get(k) == []) for k in linked)
    record("L3", l3, rows=rows, linked=linked, build=r["http"],
           note="frame-rate/frame-count agreement is judged from l3_readback.json by the reviewer (tolerance ±1)")

    # L4: primitive matrix on timeline `lab` (25p clips with audio: replacement-eligible)
    m = {}
    r = call("build_timeline", {"request_id": rid("lab"), "project_id": st["pid"], "timeline": "lab", "expected_revision": "absent",
                                "segments": [{"asset_id": A("F1"), "src_in": 0, "src_out": 50},
                                             {"asset_id": A("F6"), "src_in": 0, "src_out": 50}]}, "L4 lab")
    m["build_lab"] = r["http"]

    def step(name, op, **kw):
        s0 = snap(st, "lab")
        r = call(op, dict(kw, request_id=rid(name), project_id=st["pid"], timeline="lab", expected_revision=s0["revision"]), "L4 " + name)
        s1 = snap(st, "lab")
        m[name] = {"http": r["http"], "result": {k: v for k, v in res(r).items() if k != "snapshot"},
                   "error": r["response"].get("error") if isinstance(r["response"], dict) else r["response"],
                   "diff": readback.diff(s0, s1)}
        return r, s0, s1

    def uid(s, track, i):
        return s["item_unique_ids"][track][i]

    for kind in ("video", "audio"):
        step("add_" + kind, "add_track", kind=kind)
    step("place_video", "place_clip", asset_id=A("F6"), src_in=0, src_out=20, track=2, record_frame=10, media="video")
    step("place_audio", "place_clip", asset_id=A("F1"), src_in=0, src_out=20, track=2, record_frame=0, media="audio")
    step("place_both", "place_clip", asset_id=A("F1"), src_in=10, src_out=40, track=2, record_frame=200, media="both")
    step("place_overlap_refused", "place_clip", asset_id=A("F6"), src_in=0, src_out=20, track=1, record_frame=40, media="video")
    s = snap(st, "lab")
    step("trim", "trim_item", unique_id=uid(s, "V1", 1), new_start=55, new_end=95, method="replace_item")
    s = snap(st, "lab")
    step("split", "split_item", unique_id=uid(s, "V1", 1), at=70, method="replace_item")
    s = snap(st, "lab")
    step("move", "move_item", unique_id=uid(s, "V1", 0), new_start=300, method="replace_item")
    s = snap(st, "lab")
    pair = [uid(s, "V1", 0), next(u for u, d in zip(s["item_unique_ids"]["A1"], s["tracks"]["A1"]["items"])
                                     if d["start"] == s["tracks"]["V1"]["items"][0]["start"])]
    step("remove_no_ripple", "remove_items", unique_ids=pair, ripple=False)
    s = snap(st, "lab")
    pair = [uid(s, "V1", 0), next(u for u, d in zip(s["item_unique_ids"]["A1"], s["tracks"]["A1"]["items"])
                                     if d["start"] == s["tracks"]["V1"]["items"][0]["start"])]
    step("remove_ripple", "remove_items", unique_ids=pair, ripple=True)
    r = call("set_playhead", {"project_id": st["pid"], "timeline": "lab", "frame": 40}, "L4 playhead")
    g2 = call("get_playhead", {"project_id": st["pid"], "timeline": "lab"}, "L4 playhead")
    m["playhead"] = {"set": res(r), "get": res(g2), "http": [r["http"], g2["http"]]}
    jsave(os.path.join(run_dir(), "l4_primitives.json"), m)
    expect200 = ("add_video", "add_audio", "place_video", "place_audio", "place_both", "trim", "split", "move",
                 "remove_no_ripple", "remove_ripple")
    l4 = all(m[k]["http"] == 200 for k in expect200) and m["place_overlap_refused"]["http"] == 409 and \
        m["playhead"]["set"].get("match") is True and m["playhead"]["set"].get("revision_unchanged") is True
    record("L4", l4, summary={k: (v.get("http") if isinstance(v, dict) else v) for k, v in m.items()})
    st["main_rev_before_gui"] = main.get("revision")
    print("\nSTOP. Founder GUI edit on timeline `main` now (see docs/W3A_ACCEPTANCE.md, Live run instructions). "
          "Then: python3 run_live.py phase2")


def phase2():
    st = S()
    before = jload(os.path.join(run_dir(), "snap_main_built.json"))
    resuming = os.path.exists(os.path.join(run_dir(), "snap_main_final.json"))
    after = jload(os.path.join(run_dir(), "snap_main_after_gui.json")) if resuming else snap(st, "main", "main_after_gui")
    d = readback.diff(before, after)
    jsave(os.path.join(run_dir(), "l5_gui_diff.json"), d)
    if not d["any"]:  # nothing to protect yet: sending the "stale" request now would mutate the timeline
        record("L5", False, note="no GUI edit detected on `main`; make the edit, then rerun phase2")
        return
    by = readback.items_by_uid(before)
    changed_assets = {(base(by[u]["asset_id"]), by[u]["track"]): sorted(c["fields"]) for u, c in d["changed"].items()}
    f2_trim = any(a == "F2" and {"end", "duration"} <= set(f) for (a, t), f in changed_assets.items())
    f4_colour = any(a == "F4" and "clip_color" in f for (a, t), f in changed_assets.items())
    finalf = os.path.join(run_dir(), "snap_main_final.json")
    if resuming:
        # Resume after a recorder crash: the L5 requests were already sent. Do not resend them; reuse the kept
        # snapshots and the logged responses (calls.jsonl), so the evidence is of the original requests.
        after = jload(os.path.join(run_dir(), "snap_main_after_gui.json"))
        d = readback.diff(before, after)
        logged = {c["note"]: c for c in map(json.loads, open(os.path.join(run_dir(), "calls.jsonl")))
                  if c.get("note") in ("L5 stale", "L5 targeted revision")}
        stale, tgt = logged["L5 stale"], logged["L5 targeted revision"]
        args, final = tgt["args"], jload(finalf)
        print("phase2 resumed from kept L5 evidence (requests not resent)")
    else:
        stale = call("place_clip", {"request_id": rid("stale"), "project_id": st["pid"], "timeline": "main",
                                    "expected_revision": before["revision"], "asset_id": A("F6"), "src_in": 0,
                                    "src_out": 50, "track": 1, "record_frame": after["length"] + 10, "media": "both"},
                     "L5 stale")
        args = {"request_id": rid("rev"), "project_id": st["pid"], "timeline": "main",
                "expected_revision": after["revision"], "asset_id": A("F6"), "src_in": 0, "src_out": 50, "track": 1,
                "record_frame": after["length"], "media": "both"}
        tgt = call("place_clip", args, "L5 targeted revision")
        final = snap(st, "main", "main_final")
    d2 = readback.diff(after, final)
    record("L5", d["any"] and f2_trim and f4_colour and stale["http"] == 409 and ok(tgt) and d2["changed"] == {}
           and not d2["removed"] and len(d2["added"]) == 2,
           gui_changes={"%s@%s" % k: v for k, v in changed_assets.items()}, stale=stale["http"],
           targeted=tgt["http"], after_targeted=d2)
    rep = call("place_clip", args, "L6 replay")
    record("L6", ok(rep) and rep["response"]["result"].get("replayed") is True and snap(st, "main")["revision"] == final["revision"],
           replay=rep["http"])
    # L7: vertical (fit/letterbox), renders, independent verification, publication
    dv = call("derive_vertical", {"request_id": rid("dv"), "project_id": st["pid"], "timeline": "main",
                                  "expected_revision": final["revision"], "new_timeline": "main_9x16"}, "L7")
    vert = snap(st, "main_9x16", "main_9x16") if ok(dv) else {}
    out = {}
    for tl, s, w, h, name in (("main", final, 1920, 1080, "w3a_main_16x9"), ("main_9x16", vert, 1080, 1920, "w3a_main_9x16")):
        r = call("render", {"request_id": rid("r" + name[-4:]), "project_id": st["pid"], "timeline": tl,
                            "expected_revision": s.get("revision", "absent"), "output_name": name, "width": w, "height": h,
                            "max_seconds": 600}, "L7 render")
        jsave(os.path.join(run_dir(), "render_%s.json" % name), r["response"])
        snapf = os.path.join(run_dir(), "snap_%s.json" % ("main_final" if tl == "main" else "main_9x16"))
        p = subprocess.run([sys.executable, os.path.join(EXP4, "publish.py"), rid("r" + name[-4:]), name, "--", snapf,
                            os.path.join(run_dir(), "media_before.json"), os.path.join(ROOT, "state", "registry.json"),
                            os.path.join(run_dir(), "content_%s.json" % name)], capture_output=True, text=True)
        out[name] = {"render": r["http"], "completed": res(r).get("completed"), "publish_exit": p.returncode,
                     "publish": (p.stdout or p.stderr)[-1500:]}
    record("L7", all(v["completed"] and v["publish_exit"] == 0 for v in out.values()), outputs=out,
           vertical_method="fit/letterbox (scaleToFit), NOT reframing")
    prep = jload(os.path.join(run_dir(), "prepare.json"))
    now = media_facts()
    record("L8", now == prep["media"] and all(sha(os.path.join(SRC_MEDIA, f)) == h for f, h in prep["exp004_sources"].items()),
           media=now)
    st["final_revisions"] = {"main": final["revision"], "main_9x16": vert.get("revision")}
    print("\nSTOP. Quit Resolve, relaunch it, click Workspace > Scripts > cw_bridge_w3a, then: python3 run_live.py phase3")


def phase3():
    st = S()
    r = call("open_project", {"project_id": st["pid"]}, "L9")
    revs = {tl: snap(st, tl, tl + "_after_restart")["revision"] for tl in ("main", "main_9x16")} if ok(r) else {}
    record("L9", ok(r) and revs == st["final_revisions"], open=r["http"], revisions=revs, expected=st["final_revisions"])
    call("stop", {}, "end")
    print("scripts folder now:", json.dumps(scripts_hashes(), indent=1))


if __name__ == "__main__":
    {"prepare": prepare, "phase1": phase1, "phase2": phase2, "phase3": phase3}[sys.argv[1]]()
