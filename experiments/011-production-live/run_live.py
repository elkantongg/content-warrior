"""W4-B staged live verification (amended AR1-AR7, docs/W4B_ACCEPTANCE.md). Each phase runs only with its own founder approval.

  phase_a   APPROVAL A (founder, session 37): a run-scoped CW data dir, one fictional workspace, and the three synthetic W3-B
            fixtures (ffmpeg test patterns from ~/Movies/CW-EXP004/media) copied into ~/Movies/CW-W3B/media/<workspace>/.
            Nothing is sent to the bridge or Resolve: no project, import, timeline or render. Sources and copies are sha256-recorded
            once. The CW server started here is stopped by its own PID before the phase ends.

  phase_b1  APPROVAL B (founder, session 37): AR1-AR3 through CW's HTTP API against the INSTALLED bridge v2.3.1 (sha checked,
            never changed): one new project CW-W3B-w4b-<id> (the bridge's fixed prefix; AR1's CW-W4B- name is not possible
            unchanged), import of the three copied clips, plan and links (CW records), `main`, then `assembly-1` beside it.
            Stops for the founder's single GUI edit on assembly-1.
  phase_b2  after that edit: AR4 readback, `main` unchanged, AR7 CW-verified preservation. Then the founder's after-check.

  phase_c1  APPROVAL C (founder, session 37): exactly one 1920x1080 render of assembly-1 at the revision read in phase_b2,
            W3-B technical verification once (inside the render op); on failure it stops (no re-render, no exception). Then
            assignment to final_landscape with framing `native`. Review, acceptance and download are the founder's, in the page.
  phase_c2  after the founder's download: sha256 of the downloaded file vs the recorded one; delivery records.
 One attempt per step; a stop rule (unexpected
bridge journal growth, a reconciliation flag, an unexpected status) ends the phase at once and is recorded.
Output: experiments/011-production-live/out/run-*/ (cwdata gitignored; JSON kept). dry_run.py runs it over the FAKE Resolve.
"""
import hashlib
import json
import os
import glob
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

HOME = Path.home()
ROOT = Path(os.environ.get("CW_BRIDGE_ROOT") or HOME / "Movies" / "CW-W3B")  # bridge v2.3.1's own root; env: dry_run.py only
SRC_MEDIA = Path(os.environ.get("CW_SRC_MEDIA") or HOME / "Movies" / "CW-EXP004" / "media")
_C = HOME / "Library" / "Containers" / "com.blackmagic-design.DaVinciResolveLite" / "Data" / "Library" / "Application Support"
SCRIPTS = [Path(os.environ["CW_SCRIPTS"])] if os.environ.get("CW_SCRIPTS") else [
    _C / "Fusion" / "Scripts" / "Utility", _C / "Blackmagic Design" / "DaVinci Resolve" / "Fusion" / "Scripts" / "Utility"]
BRIDGE_SRC = REPO / "experiments" / "009-editing-studio" / "cw_bridge.py"
FIX = {"F1": "F1_land25_h264.mp4", "F3": "F3_port30_h264_noaudio.mp4", "F6": "F6_endcard25_h264.mp4"}  # as W3-B/W3-C live
OUT = Path(os.environ.get("CW_OUT") or HERE / "out")
SCENES = [{"id": "sc_open01", "title": "Opening (fictional)"}, {"id": "sc_close1", "title": "Close (fictional)"}]
SHOTS = [("sh_open01", "sc_open01", "Kiln door (fictional)"), ("sh_open02", "sc_open01", "Hands on clay (fictional)"),
         ("sh_close1", "sc_close1", "End card (fictional)")]
LINKS = {"sh_open01": ("F1", 0, 50), "sh_close1": ("F6", 0, 50)}  # sh_open02 deliberately missing (AR2)
MAIN = [("F1", 0, 100)]


class Stop(Exception):
    pass


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def media_tree():
    """Names and sizes under the bridge's media folder (no hashing of other workspaces' files)."""
    return {str(p.relative_to(ROOT)): p.stat().st_size for p in sorted((ROOT / "media").rglob("*")) if p.is_file()}


def phase_a():
    run = OUT / time.strftime("run-%Y%m%d-%H%M%S")
    run.mkdir(parents=True)
    (OUT / "run.txt").write_text(run.name)
    st = {"phase": "a", "approval": "A: fixture copy only (founder, session 37)", "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
          "bridge_contacted": False, "resolve_contacted": False}
    st["sources"] = {k: {"file": n, "sha256": sha(SRC_MEDIA / n), "bytes": (SRC_MEDIA / n).stat().st_size} for k, n in FIX.items()}
    st["media_tree_before"] = media_tree()
    server = Server(run / "cwdata", extra=("--bridge-root", str(ROOT)))
    st["cw_pid"] = server.proc.pid
    try:
        c = Client(server)
        c.login()
        s1, ws = c.call("POST", "/api/brands", {"name": "Harbourline Ceramics (fictional, W4-B live)"})
        assert s1 == 201, ws
        st["workspace"] = ws["id"]
        dst = ROOT / "media" / ws["id"]
        if dst.exists():
            raise SystemExit("refusing: %s already exists" % dst)
        dst.mkdir(parents=True)
        st["copies"] = {}
        for k, n in FIX.items():
            shutil.copyfile(SRC_MEDIA / n, dst / n)
            st["copies"][k] = {"path": str((dst / n).relative_to(ROOT)), "sha256": sha(dst / n)}
        st["copies_equal_sources"] = all(st["copies"][k]["sha256"] == st["sources"][k]["sha256"] for k in FIX)
    finally:
        server.stop()
        st["cw_stopped"] = server.proc.poll() is not None
    after = media_tree()
    added = sorted(set(after) - set(st["media_tree_before"]))
    st["media_added"] = added
    st["other_media_unchanged"] = {k: v for k, v in after.items() if k not in added} == st["media_tree_before"]
    st["pass"] = (st["copies_equal_sources"] and st["other_media_unchanged"] and st["cw_stopped"]
                  and added == sorted("media/%s/%s" % (st["workspace"], n) for n in FIX.values()))
    del st["media_tree_before"]
    (run / "state.json").write_text(json.dumps(st, indent=1))
    print(json.dumps({k: st[k] for k in ("workspace", "copies_equal_sources", "other_media_unchanged", "cw_stopped", "pass")}))


def jsha(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True, default=str).encode()).hexdigest()


def jload(p, d=None):
    try:
        return json.loads(Path(p).read_text())
    except FileNotFoundError:
        return d


def run_dir():
    return OUT / (OUT / "run.txt").read_text().strip()


def state():
    return jload(run_dir() / "state.json", {})


def save(**kw):
    s = state()
    s.update(kw)
    (run_dir() / "state.json").write_text(json.dumps(s, indent=1, default=str))


def record(test, passed, **ev):
    r = state().get("results", {})
    r.setdefault(test, {"attempts": []})["attempts"].append(dict(ev, passed=bool(passed), t=time.strftime("%H:%M:%S")))
    r[test]["passed"] = bool(passed)
    save(results=r)
    print("%-5s %s%s" % (test, "PASS" if passed else "FAIL", "" if passed else "  " + json.dumps(ev.get("reasons"))[:400]))
    return passed


def rid():
    return "er_" + uuid.uuid4().hex[:16]


def journal():
    return jload(ROOT / "state" / "journal.json", {})


def preservation(skip_ws):
    """CW-verifiable state outside the new project: bridge registry entries and journal (key by key), the bridge's snapshot,
    staging and cancel files (sha256), other workspaces' media (names and sizes), the Scripts folders (sha256)."""
    reg = jload(ROOT / "state" / "registry.json", {})
    out = {"registry_projects": {k: jsha(v) for k, v in reg.get("projects", {}).items()},
           "registry_assets": {k: jsha(v) for k, v in reg.get("assets", {}).items()},
           "journal": {k: jsha(v) for k, v in journal().items()}, "bridge_files": {}, "media": {}, "scripts": {}}
    for sub in ("state/pre", "staging", "cancel"):
        for f in sorted(glob.glob(str(ROOT / sub / "**" / "*"), recursive=True)):
            if os.path.isfile(f):
                out["bridge_files"][os.path.relpath(f, ROOT)] = sha(f)
    out["media"] = {k: v for k, v in media_tree().items() if not k.startswith("media/%s/" % skip_ws)}
    for d in SCRIPTS:
        for f in sorted(glob.glob(str(d / "*"))):
            if os.path.isfile(f):
                out["scripts"][f] = sha(f)
    return out


class CW:
    def __enter__(self):
        self.server = Server(run_dir() / "cwdata", extra=("--bridge-root", str(ROOT)))
        self.pid = self.server.proc.pid
        self.c = Client(self.server)
        self.c.login()
        self.log = open(run_dir() / "calls.jsonl", "a")
        return self

    def __exit__(self, *a):
        self.log.close()
        self.server.stop()
        save(cw_stopped_by_pid=self.pid, cw_exit=self.server.proc.poll())

    def call(self, method, path, body=None):
        st, d = self.c.call(method, path, body)
        self.log.write(json.dumps({"t": time.time(), "method": method, "path": path, "body": body, "status": st, "answer": d},
                                  default=str) + "\n")
        self.log.flush()
        return st, d

    @property
    def pb(self):
        s = state()
        return f"/api/brands/{s['workspace']}/projects/{s['project']}"

    def op(self, op, args):
        st, d = self.call("POST", f"{self.pb}/editing/ops", {"request_id": rid(), "op": op, "args": args})
        while isinstance(d, dict) and d.get("status") == "pending":  # bounded by the op's own timeout; 1 s between reads
            time.sleep(1)
            d = self.call("GET", f"{self.pb}/editing/ops/{d['id']}")[1]
        if st != 200 or d.get("status") != "done":
            raise Stop("%s: %s %s" % (op, st, d))
        return d

    def live(self, timeline):
        """Resolve's timeline read from the bridge (read-only `snapshot`), independent of CW's stored copy."""
        from cw.editing import BridgeClient
        st, r = BridgeClient(ROOT).call("snapshot", {"project_id": state()["binding"]["bridge_project_id"], "timeline": timeline}, 60)
        if st != 200:
            raise Stop("live snapshot of %s failed: %s %s" % (timeline, st, r))
        return r["result"]["snapshot"]

    def probe(self):
        from cw.editing import BridgeClient
        st, r = BridgeClient(ROOT).call("probe", {}, 10)
        return r.get("result") if st == 200 else {"error": r}

    def guard(self, j0, expect, what):
        j = journal()
        new = {k: v for k, v in j.items() if k not in j0}
        pend = (self.probe() or {}).get("pending_reconciliation")
        if len(new) != expect or any(v.get("state") != "done" for v in new.values()) or pend:
            record("STOP", False, reasons=["%s: %d new journal entries (expected %d), pending %s" % (what, len(new), expect, pend)])
            raise Stop(what)
        return j


def ffprobe_frames(p):
    """Frame count from the container header (nb_frames): no decoding."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames", "-of", "csv=p=0",
                        str(p)], capture_output=True, text=True, timeout=30)
    return int(r.stdout.strip())


def phase_b1():
    s = state()
    if s.get("phase_b1_started"):
        raise SystemExit("refused: phase_b1 already ran in this run (one attempt; no second project)")
    installed = {str(d / "cw_bridge_w3b.py"): sha(d / "cw_bridge_w3b.py") for d in SCRIPTS}
    if set(installed.values()) != {sha(BRIDGE_SRC)}:
        raise SystemExit("refused: the installed bridge is not v2.3.1 as committed; nothing was done")
    save(phase_b1_started=time.strftime("%Y-%m-%dT%H:%M:%S"), approval_b="founder, session 37", installed_bridge=installed,
         preservation_before=preservation(s["workspace"]))
    try:
        with CW() as cw:
            _phase_b1(cw)
    except Stop as e:
        print("STOPPED:", e)
        save(stopped=str(e))


def _phase_b1(cw):
    pr = cw.probe()
    save(probe_start=pr)
    if pr.get("bridge") != "2.3.1" or pr.get("pending_reconciliation"):
        raise Stop("bridge not ready: %s" % pr)
    A = state()["workspace"]
    st, p = cw.call("POST", f"/api/brands/{A}/projects", {"name": "W4-B live film (fictional)"})
    if st != 201:
        raise Stop("project: %s %s" % (st, p))
    save(project=p["id"])
    j = journal()
    label = "w4b-" + uuid.uuid4().hex[:6]
    st, bind = cw.call("POST", f"{cw.pb}/editing/bind", {"create": {"label": label, "fps": "25", "width": 1920, "height": 1080},
                                                         "request_id": rid()})
    if st != 201:
        raise Stop("bind create failed: %s %s" % (st, bind))
    save(binding=bind, resolve_project=bind.get("resolve_name"))
    cw.op("import_assets", {"files": list(FIX.values())})
    j = cw.guard(j, 2, "project + import")
    # AR1: Resolve's frame counts (CW's import records) equal ffprobe of the same copied files
    prod = cw.call("GET", f"{cw.pb}/production")[1]
    by_file = {a["file"].split("/")[-1] if a["file"] else None: a for a in prod["footage"]}
    rows = {k: {"resolve_frames": (by_file.get(n) or {}).get("frames"), "ffprobe_frames": ffprobe_frames(ROOT / "media" / A / n),
                "asset_id": (by_file.get(n) or {}).get("asset_id")} for k, n in FIX.items()}
    aid = {k: r["asset_id"] for k, r in rows.items()}
    save(aid=aid)
    record("AR1", bind.get("resolve_name", "").startswith("CW-W3B-w4b-") and all(r["resolve_frames"] == r["ffprobe_frames"] for r in rows.values()),
           frames=rows, resolve_project=bind.get("resolve_name"), reasons=["frame count mismatch or name"])
    # AR2: approved plan (three shots, final_landscape 4 s), two links, one missing
    pl_base = f"{cw.pb}/planning/plans"
    st, pl = cw.call("POST", pl_base, {"from": "new"})
    ct = pl["content"]
    ct["script"]["scenes"] = [dict(x, voiceover="", on_screen_text="", visual="", duration_s=None, origin="founder") for x in SCENES]
    ct["shot_list"]["shots"] = [{"id": i, "scene_id": sc, "framing": "Wide", "movement": "Static (tripod)", "subject": sub,
                                 "duration_s": 2, "assets": "", "notes": "", "origin": "founder"} for i, sc, sub in SHOTS]
    st, pl = cw.call("PUT", f"{pl_base}/{pl['id']}", {"revision": pl["revision"], "content": ct, "deliverables": [
        {"key": "shot_list"}, {"key": "final_landscape", "target_length_s": 4}]})
    st, pl = cw.call("POST", f"{pl_base}/{pl['id']}/approve", {"revision": pl["revision"]})
    if st != 200:
        raise Stop("plan approve: %s %s" % (st, pl))
    for shot, (k, i, o) in LINKS.items():
        st, ln = cw.call("POST", f"{cw.pb}/production/links", {"shot_id": shot, "asset_id": aid[k], "src_in": i, "src_out": o})
        if st != 201:
            raise Stop("link %s: %s %s" % (shot, st, ln))
    tot = cw.call("GET", f"{cw.pb}/production")[1]["coverage_totals"]
    record("AR2", (tot["covered"], tot["missing"], tot["shots"]) == (2, 1, 3), coverage=tot, reasons=["coverage %s" % tot])
    # AR3: main first, selected; then assembly-1 beside it
    cw.op("build_timeline", {"timeline": "main", "segments": [{"asset_id": aid[k], "src_in": i, "src_out": o} for k, i, o in MAIN]})
    j = cw.guard(j, 1, "build main")
    sel = cw.call("GET", f"{cw.pb}/editing")[1]["binding"]["timeline"]
    main0 = cw.live("main")
    tl0 = cw.call("GET", f"{cw.pb}/editing/timelines")[1]
    pv = cw.call("GET", f"{cw.pb}/production/assembly")[1]
    st, asm = cw.call("POST", f"{cw.pb}/production/assembly", {"timeline": "assembly-1", "preview_digest": pv["digest"], "request_id": rid()})
    if st != 200 or not asm.get("assembly"):
        raise Stop("assembly: %s %s" % (st, asm))
    j = cw.guard(j, 1, "build assembly-1")
    tl1 = cw.call("GET", f"{cw.pb}/editing/timelines")[1]
    names = sorted(t["name"] if isinstance(t, dict) else t for t in (tl1.get("timelines") if isinstance(tl1, dict) else tl1))
    a1 = cw.live("assembly-1")
    main1 = cw.live("main")
    sel1 = cw.call("GET", f"{cw.pb}/editing")[1]["binding"]["timeline"]
    v1 = sorted(a1["tracks"].get("V1", {}).get("items", []), key=lambda x: x["start"])
    exp = [(aid[LINKS[s][0]], LINKS[s][2] - LINKS[s][1]) for s in ("sh_open01", "sh_close1")]
    got = [(x.get("asset_id") or x.get("media_pool_item") or x.get("name"), x["end"] - x["start"]) for x in v1]
    reasons = []
    if sel != "main" or sel1 != "main":
        reasons.append("selected timeline %s -> %s" % (sel, sel1))
    if not {"main", "assembly-1"} <= set(names):
        reasons.append("timelines %s" % names)
    if main0["revision"] != main1["revision"]:
        reasons.append("main revision changed")
    if a1.get("length") != 100 or [g[1] for g in got] != [e[1] for e in exp]:
        reasons.append("assembly-1 length %s, V1 %s" % (a1.get("length"), got))
    record("AR3", not reasons, reasons=reasons, timelines_before=tl0, timelines_after=names, main_revision=main0["revision"],
           assembly=asm["assembly"], assembly_v1=got, expected=exp, assembly_revision=a1["revision"], assembly_length=a1.get("length"))
    save(main_revision=main0["revision"], assembly_revision_before_gui=a1["revision"], probe_end=cw.probe())
    print("NEXT: founder GUI edit on assembly-1 (one step at a time), then phase_b2")


def phase_b2():
    s = state()
    if not s.get("results", {}).get("AR3", {}).get("passed") or s.get("phase_b2_started"):
        raise SystemExit("refused: AR3 did not pass, or phase_b2 already ran")
    save(phase_b2_started=time.strftime("%Y-%m-%dT%H:%M:%S"))
    try:
        with CW() as cw:
            st, r = cw.call("POST", f"{cw.pb}/editing/timeline", {"timeline": "assembly-1"})
            ref = cw.call("POST", f"{cw.pb}/editing/refresh", {})[1]
            a2, m2 = cw.live("assembly-1"), cw.live("main")
            record("AR4", a2["revision"] != s["assembly_revision_before_gui"] and m2["revision"] == s["main_revision"],
                   select=st, refresh=ref, assembly_revision_after=a2["revision"], main_revision_after=m2["revision"],
                   reasons=["assembly revision unchanged or main changed"])
            after = preservation(s["workspace"])
            before, diff = s["preservation_before"], {}
            for sec in before:
                changed = sorted(k for k in before[sec] if after[sec].get(k) != before[sec][k])
                added = sorted(set(after[sec]) - set(before[sec]))
                diff[sec] = {"changed": changed, "added": added}
            bp = s["binding"]["bridge_project_id"]
            ok = all(not d["changed"] for d in diff.values()) and diff["registry_projects"]["added"] == [bp] and not diff["scripts"]["added"] \
                and not diff["media"]["added"]
            record("AR7_cw", ok, diff=diff, reasons=["unexpected change outside the new project"])
            save(probe_end_b2=cw.probe())
    except Stop as e:
        print("STOPPED:", e)
        save(stopped_b2=str(e))


def phase_c1():
    s = state()
    if not s.get("results", {}).get("AR4", {}).get("passed") or s.get("phase_c1_started"):
        raise SystemExit("refused: AR4 did not pass, or phase_c1 already ran (exactly one render)")
    save(phase_c1_started=time.strftime("%Y-%m-%dT%H:%M:%S"), approval_c="founder, session 37")
    rev = s["results"]["AR4"]["attempts"][-1]["assembly_revision_after"]
    try:
        with CW() as cw:
            if cw.call("GET", f"{cw.pb}/editing")[1]["binding"]["timeline"] != "assembly-1":
                raise Stop("assembly-1 is not the selected timeline")
            j = journal()
            st, o = cw.call("POST", f"{cw.pb}/editing/ops", {"request_id": rid(), "op": "render", "expected_revision": rev, "args": {
                "output_name": "w4b_assembly1_landscape", "width": 1920, "height": 1080, "max_seconds": 120}})
            t0 = time.time()
            while isinstance(o, dict) and o.get("status") == "pending" and time.time() - t0 < 300:  # 2 s between reads, bounded
                time.sleep(2)
                o = cw.call("GET", f"{cw.pb}/editing/ops/{o['id']}")[1]
            save(render_op=o)
            did = (o.get("result") or {}).get("deliverable_id")
            if not record("AR5", st in (200, 202) and o.get("status") == "done" and bool(did), op_id=o.get("id"), status=o.get("status"),
                          error=o.get("error"), result=o.get("result"), reasons=["render or verification failed: %s" % o.get("error")]):
                raise Stop("AR5 failed: no re-render (founder rule)")
            cw.guard(j, 1, "render")
            out = cw.call("GET", f"{cw.pb}/production/outputs/{did}")[1]
            st, a = cw.call("POST", f"{cw.pb}/production/outputs/{did}/assign", {"deliverable": "final_landscape", "framing": "native"})
            save(deliverable_id=did, render_state=out, assign=a)
            record("AR6_assign", st == 200 and a["spec_check"]["compliance"] == "compliant", spec_check=a.get("spec_check"),
                   technical_verification=out.get("technical_verification"), reasons=["assign %s / %s" % (st, a)])
    except Stop as e:
        print("STOPPED:", e)
        save(stopped_c1=str(e))


def phase_c2(downloaded):
    s = state()
    p = Path(downloaded)
    got = sha(p)
    with CW() as cw:
        r = cw.call("GET", f"{cw.pb}/production/outputs/{s['deliverable_id']}")[1]
    kinds = [d["kind"] for d in r["decisions"]]
    record("AR6", got == r["sha256"] and r["acceptance"] == "current" and r["review"] == "approved" and r["acceptance_basis"] == "compliant"
           and kinds[-2:] == ["download_started", "download_completed"] and r["delivery"]["completed"] == 1,
           downloaded_name=p.name, downloaded_bytes=p.stat().st_size, downloaded_sha256=got, recorded_sha256=r["sha256"],
           kinds=kinds, delivery=r["delivery"], acceptance=r["acceptance"], basis=r["acceptance_basis"],
           reasons=["sha, state or delivery records differ"])
    after = preservation(s["workspace"])
    diff = {sec: {"changed": sorted(k for k in s["preservation_before"][sec] if after[sec].get(k) != s["preservation_before"][sec][k]),
                  "added": sorted(set(after[sec]) - set(s["preservation_before"][sec]))} for sec in s["preservation_before"]}
    bp = s["binding"]["bridge_project_id"]
    record("AR7_cw_final", all(not d["changed"] for d in diff.values()) and diff["registry_projects"]["added"] == [bp]
           and not diff["scripts"]["added"] and not diff["media"]["added"], diff=diff,
           reasons=["unexpected change outside the new project after the render and download"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["phase_c2"]:
        phase_c2(sys.argv[2])
        raise SystemExit
    ph = {"phase_a": phase_a, "phase_b1": phase_b1, "phase_b2": phase_b2, "phase_c1": phase_c1}
    if sys.argv[1:2] not in [[k] for k in ph]:
        raise SystemExit("usage: run_live.py phase_a|phase_b1|phase_b2   (approval C is not granted)")
    ph[sys.argv[1]]()
