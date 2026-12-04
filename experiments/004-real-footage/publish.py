"""Promote a staged render to deliverables/ ONLY after independent checks. Runs outside Resolve.

Refuses (exit 1) unless: the bridge render result says completed, the timeline did not change
during render, staging holds exactly one .mp4, verify_export.py exits 0, and (if given) the
fixture content check exits 0. Publishing is atomic and never overwrites (hard link + unlink).
Usage: publish.py <render_result.json> <deliverable_name> <verify args...> [-- <fixture_checks args after mp4>]
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CW_BRIDGE_ROOT") or os.path.expanduser("~/Movies/CW-EXP004")
DELIV = os.path.join(ROOT, "deliverables")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def publish(result_path, name, verify_args, fixture_args):
    rec = {"name": name, "result": result_path, "t": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if not NAME.match(name):
        return rec, "invalid deliverable name"
    res = json.load(open(result_path))
    res = res.get("result", res)
    rec["render"] = {k: res.get(k) for k in ("completed", "stop_reason", "status", "rendered_revision",
                                                 "revision_changed_during_render", "staging_dir", "files")}
    if res.get("completed") is not True:
        return rec, "render not completed"
    if res.get("revision_changed_during_render") is not False:
        return rec, "timeline changed during render"
    mp4s = [f for f in res.get("files", []) if f.endswith(".mp4")]
    if len(mp4s) != 1 or len(res["files"]) != 1:
        return rec, "staging must hold exactly one mp4: %r" % res.get("files")
    src = os.path.join(res["staging_dir"], mp4s[0])
    if not os.path.realpath(src).startswith(os.path.realpath(os.path.join(ROOT, "staging")) + os.sep):
        return rec, "staged file outside staging root"
    v = subprocess.run([sys.executable, os.path.join(HERE, "verify_export.py"), src] + verify_args,
                       capture_output=True, text=True)
    rec["verify_rc"], rec["verify"] = v.returncode, v.stdout.strip()[:3000]
    if v.returncode != 0:
        return rec, "verify_export failed"
    if fixture_args:
        c = subprocess.run([sys.executable, os.path.join(HERE, "fixture_checks.py"), src] + fixture_args,
                           capture_output=True, text=True)
        rec["content_rc"], rec["content"] = c.returncode, c.stdout.strip()[:3000]
        if c.returncode != 0:
            return rec, "content check failed"
    os.makedirs(DELIV, exist_ok=True)
    final = os.path.join(DELIV, name + ".mp4")
    if os.path.exists(final):
        return rec, "deliverable exists; refusing to overwrite"
    tmp = os.path.join(DELIV, ".%s.%d.tmp" % (name, os.getpid()))
    shutil.copyfile(src, tmp)
    rec["sha256"] = sha256(tmp)
    if rec["sha256"] != sha256(src):
        os.unlink(tmp)
        return rec, "copy mismatch"
    try:
        os.link(tmp, final)  # atomic, fails if final exists
    except FileExistsError:
        return rec, "deliverable exists; refusing to overwrite"
    finally:
        os.unlink(tmp)
    with open(os.path.join(DELIV, name + ".json"), "w") as f:
        json.dump(rec, f, indent=1)
    return rec, None


if __name__ == "__main__":
    a = sys.argv[1:]
    fx = a[a.index("--") + 1:] if "--" in a else []
    a = a[:a.index("--")] if "--" in a else a
    try:
        rec, err = publish(a[0], a[1], a[2:], fx)
    except Exception as e:  # noqa: BLE001
        rec, err = {"args": a}, "error: %r" % e
    rec["published"], rec["refused"] = err is None, err
    print(json.dumps(rec))
    sys.exit(0 if err is None else 1)
