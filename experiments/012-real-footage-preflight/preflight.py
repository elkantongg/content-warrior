"""F4-B.0 read-only preflight of named local clips (docs/F4B0_ACCEPTANCE.md P1-P8).

    python3 -I experiments/012-real-footage-preflight/preflight.py ready <local dir>
    python3 -I experiments/012-real-footage-preflight/preflight.py inspect <local dir>
    python3 -I experiments/012-real-footage-preflight/preflight.py publish <local dir> <repo evidence dir>

<local dir> is outside the repository and holds names.json: {"folder": "...", "files": [...], "derived": [...], "claps": [...]}.
Names, paths, dates, hashes, exact sizes and device tags stay there. `publish` writes the sanitised copy. Nothing is decoded.
"""
import hashlib
import itertools
import json
import os
import stat
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from cw import footage as fo  # noqa: E402
from cw import resources as rs  # noqa: E402

START_SWAP, GROWTH = 2 * rs.GIB, 1 * rs.GIB
CAMERA = ("com.apple.quicktime.make", "com.apple.quicktime.model", "com.apple.quicktime.software", "make", "model", "com.android.version")
TOOLS = ("lavf", "lavc", "handbrake", "x264", "x265", "adobe", "premiere", "davinci", "resolve", "capcut", "topaz", "compressor")
PUBLIC = ("container", "major_brand", "duration_s", "video_duration_s", "video_streams", "audio_streams", "video_codec", "video_profile", "pixel_format",
          "width", "height", "display_width", "display_height", "rotation", "orientation", "pixel_aspect", "frame_count", "nominal_frame_rate",
          "average_frame_rate", "audio_codec", "audio_sample_rate", "audio_channels", "audio_layout", "color_primaries", "color_transfer", "color_space",
          "color_range", "bit_depth", "hdr", "dolby_vision")


def show(r):
    return {"memory_pressure": r["pressure"], "thermal_level": r["thermal"], "swap_gib": None if r["swap"] is None else round(r["swap"] / rs.GIB, 2),
            "free_disk_gib": None if r["free"] is None else round(r["free"] / rs.GIB)}


def ident(path):
    st = os.lstat(path)
    return {"dev": st.st_dev, "ino": st.st_ino, "size": st.st_size, "mode": stat.S_IMODE(st.st_mode), "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns}


def origin(tags, derived):
    """P5. Tags are an indication only."""
    low = {k.lower(): str(v).lower() for k, v in tags.items()}
    tool = any(t in v for k, v in low.items() if "encoder" in k or "software" in k or "comment" in k for t in TOOLS)
    if derived:
        return "derived"
    if tool:
        return "re_encoded"
    return "original_candidate" if any(k in low for k in CAMERA) else "undetermined"


def inspect(local):
    cfg = json.loads((local / "names.json").read_text())
    folder = Path(os.path.expanduser(cfg["folder"]))
    base = rs.readings(local)
    why = rs.start_problem(base, START_SWAP)
    if why:
        raise SystemExit("not started: " + why)
    samples = []

    def pressure():
        """P3 through the inspector's own pressure input: any stop condition reads as critical and ends the file."""
        r = rs.readings(local)
        samples.append(r)
        return 4 if rs.stop_problem(r, base, thermal=1, growth=GROWTH) else 1

    fx = fo.Footage(None, pressure=pressure)
    probe = fo.shutil.which("ffprobe")
    listed = set(cfg["files"])
    out = {"start": base, "others_in_folder": sum(n not in listed for n in os.listdir(folder)), "clips": [], "stopped": None}
    for n, name in enumerate(cfg["files"], 1):
        path, row = folder / name, {"id": "C%02d" % n, "file": name, "derived": name in cfg["derived"], "claps": name in cfg["claps"]}
        out["clips"].append(row)
        if out["stopped"]:
            row.update(status="not_inspected", reason="the run had stopped")
            continue
        t0, k = time.time(), len(samples)
        r0 = rs.readings(local)
        row["before"] = r0
        try:
            why = rs.stop_problem(r0, base, thermal=1, growth=GROWTH)
            if why:
                raise fo.Refused(why)
            st, problem = fo.stat_of(path)
            if problem:
                row.update(status="unreadable", reason=problem)
                continue
            a = ident(path)
            fx.level, fx.read_at = 1, time.time()
            row["sha256"], row["bytes"] = fx._hash(path, st), st["size"]
            try:
                row["properties"], row["timing"] = fx._measure(probe, path, 1)
                rc, raw = fx._run([probe, "-v", "error", "-threads", "1", "-protocol_whitelist", "file", "-f", "mov", "-show_entries",
                                   "format=bit_rate,start_time:format_tags:stream=index,codec_type,codec_tag_string,start_time,duration,bit_rate,level,has_b_frames:stream_tags",
                                   "-of", "json", "file:" + str(path)])
                pj = json.loads(raw) if rc == 0 else {}
                fmt, streams = pj.get("format") or {}, pj.get("streams") or []
                tags = dict(fmt.get("tags") or {})
                for s in streams:
                    tags.update({"%s:%s" % (s.get("codec_type"), x): v for x, v in (s.get("tags") or {}).items()})
                row["tags"], row["streams"], row["bit_rate"] = tags, streams, fmt.get("bit_rate")
                row["origin"] = origin(tags, row["derived"])
                row["status"] = "inspected"
            except fo.Unreadable as e:
                row.update(status="unreadable", reason=str(e))
            row["unchanged"] = ident(path) == a
            if not row["unchanged"]:
                out["stopped"] = "%s changed while it was read" % row["id"]
        except fo.Refused as e:
            row.update(status="not_inspected", reason=str(e))
            out["stopped"] = str(e)
        finally:
            row["after"], row["wall_s"], row["readings"] = rs.readings(local), round(time.time() - t0, 2), len(samples) - k
    out["end"], out["samples"] = rs.readings(local), samples
    (local / "record.json").write_text(json.dumps(out, indent=1))
    os.chmod(local / "record.json", 0o600)
    return out


def suitability(c):
    """P7."""
    if c["status"] != "inspected":
        return False, [c.get("reason") or c["status"]]
    v, why = {k: x["value"] for k, x in c["properties"].items()}, []
    if not v["video_duration_s"]:
        why.append("video duration unknown")
    elif v["video_duration_s"] < 3:
        why.append("shorter than 3 s")
    if v["orientation"] is None:
        why.append("rotation is not a multiple of 90°")
    if max(v["width"], v["height"]) > 4096:
        why.append("larger than the application's size limit")
    return not why, why


def covers(c):
    """P8: the properties one clip brings. Two rates and two resolutions are judged over a set."""
    v = {k: x["value"] for k, x in c["properties"].items()}
    t = {v["orientation"], "audio" if v["audio_streams"] else "no_audio", "codec:" + v["video_codec"], "rate:%g" % round(v["average_frame_rate"] or 0),
         "size:%dx%d" % tuple(sorted((v["display_width"], v["display_height"])))}
    if c["timing"]["state"].startswith("variable"):
        t.add("variable_rate")
    if v["hdr"]:
        t.add("hdr")
    return t


def score(group):
    t = set().union(*(covers(c) for c in group))
    n = lambda p: sum(x.startswith(p) for x in t)  # noqa: E731
    got = {"landscape": "landscape" in t, "portrait": "portrait" in t, "two_frame_rates": n("rate:") > 1, "audio": "audio" in t, "no_audio": "no_audio" in t,
           "variable_rate": "variable_rate" in t, "two_resolutions": n("size:") > 1, "second_codec": n("codec:") > 1, "hdr": "hdr" in t}
    return got


def select(clips):
    ok = [c for c in clips if not c["derived"] and suitability(c)[0]]
    best = None
    for k in range(1, 5):
        for g in itertools.combinations(ok, k):
            if not any(c["claps"] for c in g):
                continue
            key = (-sum(score(g).values()), k, sum(c["bytes"] for c in g))
            if best is None or key < best[0]:
                best = (key, g)
    return list(best[1]) if best else []


def publish(local, out):
    raw = (local / "record.json").read_bytes()
    rec = json.loads(raw)
    rows = []
    for c in rec["clips"]:
        row = {k: c.get(k) for k in ("id", "derived", "claps", "status", "unchanged", "wall_s", "readings")}
        row["resources"] = {"before": show(c["before"]), "after": show(c["after"])} if "before" in c else None
        if c["status"] == "inspected":
            ok, why = suitability(c)
            st = {s["codec_type"]: s for s in c["streams"] if s.get("codec_type") in ("video", "audio")}
            f = lambda k, x: round(float(st[k][x]), 4) if k in st and st[k].get(x) not in (None, "N/A") else None  # noqa: E731
            low = [k.lower() for k in c["tags"]]
            row.update(origin=c["origin"], suitable=ok, suitability_reasons=why, size_mb=round(c["bytes"] / 1e6, 1), sha256="recorded locally",
                       bit_rate_mbps=round(int(c["bit_rate"]) / 1e6, 2) if c["bit_rate"] else None,
                       video_tag=st["video"].get("codec_tag_string"), av_start_difference_s=None if "audio" not in st else round(f("audio", "start_time") - f("video", "start_time"), 4),
                       av_length_difference_s=None if "audio" not in st else round(f("audio", "duration") - f("video", "duration"), 4),
                       location_tag_present=any("location" in k for k in low), device_tag_present=any(k in low for k in CAMERA),
                       timing=c["timing"], properties={k: {"value": c["properties"][k]["value"], "basis": c["properties"][k]["basis"]} for k in PUBLIC})
        else:
            row["reason"] = "see the local record" if c["status"] == "unreadable" else c.get("reason")
        rows.append(row)
    done = [c for c in rec["clips"] if c["status"] == "inspected"]
    sel = select(done)
    got = score(sel) if sel else {}
    s = rec["samples"]
    doc = {"what": "F4-B.0 read-only preflight of founder clips: container headers, timestamps and hashes. No picture or sound was decoded.",
           "named_files": len(rec["clips"]), "inspected": len(done), "other_entries_in_folder_not_opened": rec["others_in_folder"], "stopped": rec["stopped"],
           "local_record_sha256": hashlib.sha256(raw).hexdigest(), "resources": {"start": show(rec["start"]), "end": show(rec["end"]), "readings_while_reading": len(s),
               "highest": {"memory_pressure": max((x["pressure"] for x in s), default=None), "thermal_level": max((x["thermal"] for x in s), default=None)}},
           "selection": {"clips": [c["id"] for c in sel], "covered": sorted(k for k, v in got.items() if v), "not_covered": sorted(k for k, v in got.items() if not v)},
           "clips": rows}
    out.mkdir(parents=True, exist_ok=True)
    (out / "preflight.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    return doc


if __name__ == "__main__":
    cmd, local = sys.argv[1], Path(sys.argv[2])
    if cmd == "ready":
        r = rs.readings(local)
        print(json.dumps(dict(show(r), problem=rs.start_problem(r, START_SWAP))))
    elif cmd == "inspect":
        r = inspect(local)
        print(json.dumps({"stopped": r["stopped"], "status": [c["status"] for c in r["clips"]]}))
    elif cmd == "publish":
        d = publish(local, Path(sys.argv[3]))
        print(json.dumps(d["selection"]))
