"""F4-B.1 live run up to the render boundary (docs/F4B_PROTOCOL.md, Amendments 1-3). One phase per call; each phase runs once.

  prep      S0 copy and hashes, S1 inspection (no Resolve)
  ready     resource reading
  build     S2 new project and import, S3 plan and gap report, S4 assembly and timeline check
  reinspect after S3 said *inspect again*: same files, second inspection, recorded apart from S3
  read X    one timeline check from Resolve, judged as step X: S4b, S4b-undo, S6, S6b, S6b-undo
  studio    S7 and S8
  reopen    preliminary S10, after the founder closed and reopened the project
  verify    S11 hashes
  publish   sanitised results for the repository

There is no render phase. Everything with a name, path or hash stays in CW_LIVE (default ~/CW-F4B/live). Clip names are read from the
local record of exp 012. A resource problem, an uncertain outcome or a failed judgement ends the phase; nothing is retried.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(REPO), str(REPO / "tests")]
from harness import Client, Server  # noqa: E402
from cw import resources as rs  # noqa: E402
from cw.editing import BridgeClient, by_uid  # noqa: E402

HOME = Path.home()
ROOT = Path(os.environ.get("CW_BRIDGE_ROOT") or HOME / "Movies" / "CW-W3B")
LIVE = Path(os.environ.get("CW_LIVE") or HOME / "CW-F4B" / "live")
REC = Path(os.environ.get("CW_PREFLIGHT") or HOME / "CW-F4B" / "preflight")
_C = HOME / "Library/Containers/com.blackmagic-design.DaVinciResolveLite/Data/Library/Application Support"
SCRIPTS = [_C / "Fusion/Scripts/Utility", _C / "Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility"]
CLIPS = {"R1": "C11", "R2": "C01", "R3": "C02", "R4": "C05"}
SHOTS = [("sh_shot01", "R1", 0, 420, 14), ("sh_shot02", "R2", 30, 120, 3), ("sh_shot03", "R3", 0, 180, 3), ("sh_shot04", "R4", 60, 240, 6), ("sh_shot05", None, 0, 0, 2)]
TL = "f4b-assembly"
SID = {s[1]: s[0] for s in SHOTS if s[1]}


class Stop(Exception):
    pass


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def facts(p):
    st = os.lstat(p)
    return {"sha256": sha(p), "bytes": st.st_size, "mode": oct(stat.S_IMODE(st.st_mode))}


def state():
    f = LIVE / "state.json"
    return json.loads(f.read_text()) if f.exists() else {}


def save(**kw):
    s = state()
    s.update(kw)
    (LIVE / "state.json").write_text(json.dumps(s, indent=1, default=str))


def record(step, reasons, **ev):
    r = state().get("results", {})
    if step in r:
        raise Stop("%s already ran" % step)
    r[step] = dict(ev, passed=not reasons, reasons=reasons, t=time.strftime("%H:%M:%S"))
    save(results=r)
    print(step, "PASS" if not reasons else "FAIL " + json.dumps(reasons)[:900])
    return not reasons


def ready(step):
    r = rs.readings(ROOT)
    why = rs.start_problem(r, 2 * rs.GIB)
    save(readings=state().get("readings", []) + [dict(r, step=step, t=time.strftime("%H:%M:%S"), problem=why)])
    print(step, "readings: pressure %s, thermal %s, swap %.2f GiB, free %.0f GiB%s" % (r["pressure"], r["thermal"], (r["swap"] or 0) / rs.GIB, (r["free"] or 0) / rs.GIB, " PROBLEM: " + why if why else ""))
    if why:
        raise Stop("resources before %s: %s" % (step, why))


def original(k):
    cfg, rec = json.loads((REC / "names.json").read_text()), json.loads((REC / "record.json").read_text())
    c = next(x for x in rec["clips"] if x["id"] == CLIPS[k])
    return Path(os.path.expanduser(cfg["folder"])) / c["file"], c["sha256"]


def copy_of(k):
    return ROOT / "media" / state()["workspace"] / (k + ".mp4")


def rid():
    return "er_" + uuid.uuid4().hex[:16]


class CW:
    def __enter__(self):
        self.server = Server(LIVE / "cwdata", extra=("--bridge-root", str(ROOT)))
        self.c = Client(self.server)
        self.c.login()
        self.log = open(LIVE / "calls.jsonl", "a")
        return self

    def __exit__(self, *a):
        self.log.close()
        self.server.stop()

    def call(self, m, path, body=None, want=(200, 201)):
        st, d = self.c.call(m, path, body)
        self.log.write(json.dumps({"t": time.time(), "m": m, "path": path, "body": body, "status": st, "answer": d}, default=str) + "\n")
        self.log.flush()
        if want and st not in want:
            raise Stop("%s %s: %s %s" % (m, path.split("/")[-1], st, json.dumps(d, default=str)[:600]))
        return d if want else (st, d)

    @property
    def pb(self):
        s = state()
        return "/api/brands/%s/projects/%s" % (s["workspace"], s["project"])

    def op(self, op, args, **kw):
        d = self.call("POST", self.pb + "/editing/ops", {"request_id": rid(), "op": op, "args": args, **kw})
        if d.get("status") != "done":
            raise Stop("%s: %s %s" % (op, d.get("status"), d.get("error")))
        return d

    def check(self):
        r = self.call("POST", self.pb + "/production/timeline-check", {})
        if not r.get("available"):
            raise Stop("timeline check: %s" % r.get("reason"))
        return r

    def snap(self):
        return self.call("GET", self.pb + "/editing")["snapshot"]


def brief(r):
    """What a report said, without texts, names or Resolve ids."""
    return {"result": r["result"], "differences": sorted([d["kind"], d["shot_id"]] for d in r["discrepancies"]), "intended": sorted(d["kind"] for d in r["discrepancies"] if d["intended"]),
            "could_not_check": sorted([u["what"], u["shot_id"]] for u in r["unknown"]), "ambiguous": sum(s["ambiguous"] for s in r["shots"]),
            "shots": {s["shot_id"]: [s["trace"], s["planned_s"], s["actual_s"]] for s in r["shots"]},
            "reading_verified": r["identity"]["snapshot_verified"], "same_timeline": r["identity"]["same_timeline_as_assembly"], "canvas": r["canvas"]["found"], "rate": r["rate"]}


def identity(r, why):
    i = r["identity"]
    if not i["snapshot_verified"]:
        why.append("the reading does not match its own revision")
    if i["same_timeline_as_assembly"] is not True:
        why.append("the timeline is not shown to be the assembled one")
    if any(s["ambiguous"] for s in r["shots"]):
        why.append("an ambiguous shot")
    return {"binding": i["binding_id"], "timeline": i["timeline"], "timeline_id": i["timeline_unique_id"], "revision": i["revision"]}


def kinds(r, sid):
    return {d["kind"] for d in r["discrepancies"] if d["shot_id"] == sid}


# ---------------------------------------------------------------- phases
def prep():
    LIVE.mkdir(parents=True, exist_ok=True, mode=0o700)
    if state():
        raise Stop("prep already ran")
    ready("S0")
    src = {k: facts(original(k)[0]) for k in CLIPS}
    if any(src[k]["sha256"] != original(k)[1] for k in CLIPS):
        raise Stop("an original is not the file that the preflight recorded")
    others = {str(p): p.stat().st_size for p in (ROOT / "media").rglob("*") if p.is_file()} if (ROOT / "media").exists() else {}
    save(started=time.strftime("%Y-%m-%dT%H:%M:%S"), originals=src)
    with CW() as cw:
        a = cw.call("POST", "/api/brands", {"name": "F4-B real-footage test"})["id"]
        save(workspace=a)
        save(project=cw.call("POST", "/api/brands/%s/projects" % a, {"name": "F4-B workflow test"})["id"])
        dst = ROOT / "media" / a
        dst.mkdir(parents=True)
        for k in CLIPS:
            shutil.copyfile(original(k)[0], copy_of(k))
            os.chmod(copy_of(k), 0o600)
        cps = {k: facts(copy_of(k)) for k in CLIPS}
        save(copies=cps)
        now_ = {str(p): p.stat().st_size for p in (ROOT / "media").rglob("*") if p.is_file() and p.parent != dst}
        if not record("S0", ([] if all(cps[k]["sha256"] == src[k]["sha256"] for k in CLIPS) else ["a copy differs"]) + ([] if now_ == others else ["other media changed"]), clips=len(cps)):
            raise Stop("S0")
        ready("S1")
        why, rows = [], {}
        for k in CLIPS:
            r = cw.call("POST", cw.pb + "/production/footage/inspect", {"source": "studio", "ref": k + ".mp4"})
            P = {x: v["value"] for x, v in r["inspection"]["properties"].items()} if r["state"] == "inspected" else None
            if not P:
                why.append("%s: %s" % (k, r["reason"]))
                continue
            t = subprocess.run(["/usr/bin/avmediainfo", str(copy_of(k))], capture_output=True, text=True, timeout=30).stdout
            g = lambda rx: (re.search(rx, t) or [None, None])[1]  # noqa: E731
            apple = {"duration": float(g(r"\nDuration: ([\d.]+)") or 0), "size": g(r"Presentation Dimensions: (\d+ x \d+)"), "rate": float(g(r"Nominal frame rate: ([\d.]+)") or 0), "sound": "'soun'" in t}
            rows[k] = {"rate_state": r["inspection"]["timing"]["state"], "apple": apple}
            if abs(apple["duration"] - P["duration_s"]) > 0.1 or apple["size"] != "%d x %d" % (P["display_width"], P["display_height"]) or abs(apple["rate"] - P["average_frame_rate"]) > 0.01 or apple["sound"] != bool(P["audio_streams"]):
                why.append("%s: differs from avmediainfo" % k)
        if rows.get("R3", {}).get("rate_state") != "variable_measured":
            why.append("R3 is not reported as variable")
        record("S1-avmediainfo", why, clips=rows)


def installed():
    src = sha(REPO / "experiments/009-editing-studio/cw_bridge.py")
    return os.environ.get("CW_BRIDGE_ROOT") or all(sha(d / "cw_bridge_w3b.py") == src for d in SCRIPTS)


def build():
    ready("after-Resolve-opened")
    if not installed():
        raise Stop("the installed bridge is not the committed one")
    if state().get("build_started"):
        raise Stop("build already ran: no second project")
    st, r = BridgeClient(ROOT).call("probe", {}, 10)
    if st != 200 or r["result"].get("bridge") != "2.3.1" or r["result"].get("pending_reconciliation"):
        raise Stop("bridge not ready: %s" % r)
    reg = json.loads((ROOT / "state/registry.json").read_text()) if (ROOT / "state/registry.json").exists() else {"projects": {}, "assets": {}}
    save(build_started=True, registry_before=reg, resolve_version=r["result"].get("version"))
    with CW() as cw:
        ready("S2")
        bind = cw.call("POST", cw.pb + "/editing/bind", {"create": {"label": "f4b-" + uuid.uuid4().hex[:6], "fps": "30", "width": 1920, "height": 1080}, "request_id": rid()})
        save(binding=bind)
        cw.op("import_assets", {"files": [k + ".mp4" for k in CLIPS]})
        foot = {a["file"].split("/")[-1][:2]: a for a in cw.call("GET", cw.pb + "/editing/media")["assets"]}
        files = {f["ref"][:2]: f for f in cw.call("GET", cw.pb + "/production/footage")["files"]}
        rows = {k: {"resolve_frames": foot[k].get("frames"), "file_frames": files[k]["inspection"]["properties"]["frame_count"]["value"], "resolve_fps": foot[k].get("fps")} for k in foot}
        why = [] if set(foot) == set(CLIPS) else ["media pool items: %s" % sorted(foot)]
        conflict = [k for k, x in rows.items() if abs(float(x["resolve_frames"] or 0) - x["file_frames"]) > 1]
        aid = {k: a["asset_id"] for k, a in foot.items()}
        save(aid=aid)
        ready("S3")
        u = cw.pb + "/planning/plans"
        pl = cw.call("POST", u, {"from": "new"})
        ct = pl["content"]
        ct["script"]["scenes"] = [{"id": "sc_test01", "title": "Workflow test", "voiceover": "", "on_screen_text": "", "visual": "", "duration_s": None, "origin": "founder"}]
        ct["shot_list"]["shots"] = [{"id": s, "scene_id": "sc_test01", "framing": "Wide", "movement": "Static (tripod)", "subject": "Shot %s" % s[-1], "duration_s": d, "assets": "", "notes": "", "origin": "founder"} for s, _, _, _, d in SHOTS]
        pl = cw.call("PUT", "%s/%s" % (u, pl["id"]), {"revision": pl["revision"], "content": ct, "deliverables": [{"key": "shot_list"}, {"key": "final_landscape"}]})
        cw.call("POST", "%s/%s/approve" % (u, pl["id"]), {"revision": pl["revision"]})
        for s, k, i, o, _ in SHOTS:
            if k:
                cw.call("POST", cw.pb + "/production/links", {"shot_id": s, "asset_id": aid[k], "src_in": i, "src_out": o})
        rep = {s["shot_id"]: {"status": s["status"], "findings": [f["text"] for f in s["findings"]]} for s in cw.call("GET", cw.pb + "/production/footage")["report"]["shots"]}
        bad = [k for k in conflict if rep[SID[k]]["status"] != "link_conflict"]
        if not record("S2", why + ["%s: frame counts differ and the gap report does not show it" % k for k in bad], clips=rows):
            raise Stop("S2")
        want = {s: "format_review" if k else "no_footage" for s, k, *_ in SHOTS}
        miss = sorted(s for s, x in rep.items() if x["status"] == "no_footage")
        record("S3", ["no_footage: %s" % miss] if miss != ["sh_shot05"] else [], unexpected={s: [want[s], rep[s]["status"]] for s in want if rep[s]["status"] != want[s]}, report=rep)
        if miss != ["sh_shot05"]:
            raise Stop("S3")
        ready("S4")
        pv = cw.call("GET", cw.pb + "/production/assembly")
        r = cw.call("POST", cw.pb + "/production/assembly", {"timeline": TL, "preview_digest": pv["digest"], "request_id": rid()})
        if not r.get("assembly"):
            raise Stop("assembly: %s" % json.dumps(r)[:600])
        if cw.call("GET", cw.pb + "/editing")["binding"]["timeline"] != TL:
            cw.call("POST", cw.pb + "/editing/timeline", {"timeline": TL})
        r = cw.check()
        why = []
        ident = identity(r, why)
        if r["discrepancies"]:
            why.append("differences: %s" % [d["text"] for d in r["discrepancies"]])
        if [[x["what"], x["shot_id"]] for x in r["unknown"]] != [["not_traceable", "sh_shot05"]]:
            why.append("could not be checked: %s" % [[x["what"], x["text"]] for x in r["unknown"]])
        order = [i["asset_id"] for i in cw.snap()["tracks"]["V1"]["items"]]
        if order != [aid[k] for _, k, *_ in SHOTS if k]:
            why.append("segments are not in plan order")
        save(identities={"S4": ident}, s4=r)
        record("S4", why, report=brief(r))
        reg2 = json.loads((ROOT / "state/registry.json").read_text())
        save(other_projects_registered_unchanged=all(reg2["projects"].get(k) == v for k, v in reg["projects"].items()))


def reinspect():
    """Added after S3 (first result kept): the founder's normal next step when a report says *inspect it again*. S3 itself is not repeated."""
    ready("S3-after-reinspection")
    with CW() as cw:
        same = all(facts(copy_of(k)) == state()["copies"][k] for k in CLIPS)
        for k in CLIPS:
            cw.call("POST", cw.pb + "/production/footage/inspect", {"source": "studio", "ref": k + ".mp4"})
        rep = {s["shot_id"]: {"status": s["status"], "findings": [f["text"] for f in s["findings"]]} for s in cw.call("GET", cw.pb + "/production/footage")["report"]["shots"]}
        want = {s: "format_review" if k else "no_footage" for s, k, *_ in SHOTS}
        record("S3-after-reinspection", (["%s: %s" % (s, rep[s]["status"]) for s in want if rep[s]["status"] != want[s]]) + ([] if same else ["a copy changed"]), copies_identical=same, report=rep)


def compare(name="manual-compare"):
    """Added for S5 (approved): read the founder's hand-made timeline beside f4b-assembly. Read-only; interprets nothing."""
    ready("S5-compare")
    s, inv = state(), {v: k for k, v in state()["aid"].items()}
    out = {}
    for tl in (TL, name):
        st, r = BridgeClient(ROOT).call("snapshot", {"project_id": s["binding"]["bridge_project_id"], "timeline": tl}, 60)
        if st != 200:
            print(tl, st, str(r)[:300])
            return None
        n = r["result"]["snapshot"]
        out[tl] = {"revision_prefix": str(n.get("revision") or r["result"].get("revision"))[:12], "settings": n["settings"],
                   "tracks": {k: {"enabled": t["enabled"], "locked": t["locked"], "items": [{"clip": inv.get(i["asset_id"]), "timeline": [i["start"], i["end"]],
                              "source": [i["source_start"], i["source_end"]], "enabled": i["enabled"], "linked": i["linked"], "state": i["state"]} for i in t["items"]]} for k, t in n["tracks"].items()}}
    print(json.dumps(out, indent=1))
    return out


def read(step):
    ready(step)
    with CW() as cw:
        before = cw.snap()
        r = cw.check()
        snap, why = cw.snap(), []
        ident = identity(r, why)
        s4 = state()["s4"]
        same = lambda: None if r["revision"] == s4["revision"] else why.append("not equal to S4: %s" % [d["text"] for d in r["discrepancies"]])  # noqa: E731
        if step == "S4b":
            gone = [s["shot_id"] for s in r["shots"] if s["trace"] == "missing"]
            if gone != ["sh_shot02"] or "missing_shot" not in kinds(r, "sh_shot02"):
                why.append("missing shots reported: %s" % gone)
        elif step == "S4b-undo":
            same()
        elif step == "S6":
            if not {"shorter", "source_range"} <= kinds(r, SID["R4"]):
                why.append("the trim of R4 is not reported")
            if not any(d["kind"] == "order" and "Shot 2" in d["text"] for d in r["discrepancies"]):
                why.append("the move of R2 is not reported")
            if sum(d["kind"] == "unassigned_item" for d in r["discrepancies"]) != 1:
                why.append("the title is not reported once")
            wrong = [d["text"] for d in r["discrepancies"] if d["shot_id"] not in (None, SID["R4"])]
            if wrong:
                why.append("reported without a change: %s" % wrong)
            if s4["revision"] == r["revision"]:
                why.append("nothing changed since S4")
            save(s6=r)
        elif step == "S6b":
            if "source_gap" not in kinds(r, SID["R4"]):
                why.append("left-out source frames are not reported")
        elif step == "S6b-undo":
            if r["revision"] != state()["s6"]["revision"]:
                why.append("not equal to S6: %s" % [d["text"] for d in r["discrepancies"]])
        ids = state()["identities"]
        if {ident["binding"], ident["timeline_id"]} != {ids["S4"]["binding"], ids["S4"]["timeline_id"]}:
            why.append("another binding or timeline")
        save(identities=dict(ids, **{step: ident}), **{"texts_" + step: [d["text"] for d in r["discrepancies"]], "previous_" + step: before["revision"]}, last_items=len(by_uid(snap)))
        record(step, why, report=brief(r))


def plain_items(snap, skip):
    """Every item except one clip's, without the ids Resolve may renew: position, range, enabled state, name, properties, links."""
    keep = [k for k in ("track", "start", "end", "source_start", "source_end", "enabled", "name", "asset_id", "properties", "clip_color", "markers", "state", "linked")]
    return sorted(json.dumps({k: d.get(k) for k in keep}, sort_keys=True, default=str) for d in by_uid(snap).values() if d.get("asset_id") != skip)


def trim(cw, k, frames):
    """Ask for the trim as the studio does: disclosure first, then the confirmed request. Returns (eligible, reasons, before, after)."""
    snap, aid = cw.snap(), state()["aid"][k]
    uid, d = next((u, x) for u, x in by_uid(snap).items() if x["asset_id"] == aid and x["track"] == "V1")
    args = {"unique_id": uid, "new_start": d["start"], "new_end": d["end"] - frames}
    disc = cw.call("POST", cw.pb + "/editing/preflight", {"op": "trim_item", "args": args, "expected_revision": snap["revision"]})["replacement"]
    if disc["eligible"]:
        cw.op("trim_item", args, expected_revision=snap["revision"], confirm={"replacement": disc["digest"]})
    return disc["eligible"], disc["reasons"], snap, cw.snap()


def studio():
    ready("S7")
    with CW() as cw:
        if cw.check()["revision"] != state()["s6"]["revision"]:
            raise Stop("the timeline changed since S6")
        why, ev = [], {}
        ok, reasons, a, _ = trim(cw, "R3", 15)
        ev["R3_refused"] = not ok
        if ok or not any("rate" in x for x in reasons) or cw.check()["revision"] != a["revision"]:
            why.append("R3: not refused, or something changed")
            record("S7", why, **ev)
            raise Stop("S7")
        ok, reasons, a, b = trim(cw, "R1", 15)
        if not ok:
            record("S7", ["R1: refused: %s" % reasons], **ev)
            raise Stop("S7")
        one = state()["aid"]["R1"]
        ev["other_items_compared"] = len(plain_items(a, one))
        if plain_items(a, one) != plain_items(b, one):
            why.append("another item changed")
        r = cw.check()
        new = {(d["kind"], d["shot_id"], d["digest"]) for d in r["discrepancies"]} ^ {(d["kind"], d["shot_id"], d["digest"]) for d in state()["s6"]["discrepancies"]}
        ev["reports_that_changed"] = sorted({x[0] for x in new})
        if not {"shorter", "source_range"} <= kinds(r, SID["R1"]):
            why.append("the trim of R1 is not reported")
        ids = dict(state()["identities"], S7=identity(r, why))
        save(identities=ids)
        if not record("S7", why, report=brief(r), checked_by_eye="title words and look, sound, effects, transitions: founder", **ev):
            raise Stop("S7")
        save(s7=r)


def mark():
    """S8, split from S7 so that the founder's look at the title comes between them. The checks are unchanged."""
    ready("S8")
    with CW() as cw:
        r = cw.check()
        if r["revision"] != state()["s7"]["revision"]:
            raise Stop("the timeline changed since S7")
        why, u = [], cw.pb + "/production/timeline-check"
        d = next(x for x in r["discrepancies"] if x["kind"] == "shorter" and x["shot_id"] == SID["R1"])
        body = {"digest": d["digest"], "intended": True, "revision": r["revision"]}
        st, _ = cw.call("POST", u + "/marks", dict(body, revision=state()["s6"]["revision"]), want=None)
        if st != 409:
            why.append("a mark with an older revision was accepted")
        cw.call("POST", u + "/marks", body)
        held = next(x for x in cw.check()["discrepancies"] if x["digest"] == d["digest"])
        if not held["intended"]:
            why.append("the mark did not hold")
        ok, reasons, *_ = trim(cw, "R1", 15)
        if not ok:
            why.append("second trim refused: %s" % reasons)
        r = cw.check()
        d2 = [x for x in r["discrepancies"] if x["kind"] == "shorter" and x["shot_id"] == SID["R1"]]
        if len(d2) != 1 or d2[0]["intended"] or d2[0]["digest"] == d["digest"]:
            why.append("the mark did not lapse")
        save(identities=dict(state()["identities"], S8=identity(r, why)))
        record("S8", why, report=brief(r))


def reopen():
    ready("S10-preliminary")
    with CW() as cw:
        r, why = cw.check(), []
        i, last = identity(r, why), state()["identities"]["S8"]
        if i != last:
            why.append("differs from the last reading: %s" % [k for k in i if i[k] != last[k]])
        n = len(cw.snap()["tracks"])
        cw.op("add_track", {"kind": "video"}, expected_revision=r["revision"])
        s = cw.snap()
        if len(s["tracks"]) != n + 1:
            why.append("the timeline could not be edited")
        save(identities=dict(state()["identities"], **{"S10-preliminary": i, "after-edit-test": {"revision": s["revision"]}}))
        record("S10-preliminary", why, editable="an empty video track was added by the studio after the comparison", report=brief(r))


def verify():
    ready("S11")
    s, why = state(), []
    for k in CLIPS:
        if facts(original(k)[0]) != s["originals"][k]:
            why.append("%s: original changed" % k)
        if facts(copy_of(k)) != s["copies"][k]:
            why.append("%s: copy changed" % k)
    reg = json.loads((ROOT / "state/registry.json").read_text())
    if not all(reg["projects"].get(k) == v for k, v in s.get("registry_before", {}).get("projects", {}).items()):
        why.append("an earlier project's record changed")
    record("S11", why, files=2 * len(CLIPS))


def publish():
    s = state()
    G = lambda x: None if x is None else round(x / rs.GIB, 2)  # noqa: E731
    ids = s.get("identities", {})
    doc = {"what": "F4-B.1: four founder clips in live Resolve up to the render boundary. Sanitised: ids, technical facts, verdicts. No render.",
           "resolve_version": s.get("resolve_version"), "clips": CLIPS, "steps": s.get("results", {}), "stops": s.get("stops", []),
           "readings": [{"step": r["step"], "pressure": r["pressure"], "thermal": r["thermal"], "swap_gib": G(r["swap"]), "free_gib": G(r["free"]), "problem": r["problem"]} for r in s.get("readings", [])],
           "identity": {k: {"same_binding_as_S4": v.get("binding") == ids["S4"]["binding"], "same_timeline_as_S4": v.get("timeline_id") == ids["S4"]["timeline_id"], "revision": v["revision"][:12]} for k, v in ids.items() if "binding" in v},
           "overall": s.get("overall"), "founder": s.get("founder", {}), "local_record_sha256": sha(LIVE / "state.json")}
    out = Path(os.environ.get("CW_OUT") or REPO / "evidence/f4b1")
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False).replace(".mp4", "") + "\n")


if __name__ == "__main__":
    cmd, rest = sys.argv[1], sys.argv[2:]
    try:
        {"prep": prep, "ready": lambda: ready(rest[0] if rest else "check"), "build": build, "reinspect": reinspect, "compare": compare, "read": lambda: read(rest[0]), "studio": studio, "mark": mark, "reopen": reopen,
         "verify": verify, "publish": publish}[cmd]()
    except Stop as e:
        save(stops=state().get("stops", []) + [{"phase": " ".join(sys.argv[1:]), "why": str(e)[:600], "t": time.strftime("%H:%M:%S")}])
        print("STOPPED:", e)
        sys.exit(1)
