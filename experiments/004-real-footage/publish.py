"""Promote a staged render to deliverables/ ONLY after independent checks. Runs outside Resolve.

v2.1 (2026-12-05): the caller names only the render REQUEST ID. The render result and the
verification expectations (dimensions, fps, frame count, codec, audio) are read from the bridge's
own journal, where the bridge bound them to the render request and the snapshot it rendered.
The caller can no longer supply them. The file is copied into the deliverables directory first,
and the COPY is verified and published (hard link), so a change to the staging file after
verification cannot be published. Same-user processes can still edit the journal or the private
copy; that residual risk is documented, not solved.

Refuses (exit 1) unless: the journal holds a `done` render for that id, it completed, the timeline
did not change during render, staging holds exactly one .mp4, verify_export.py exits 0 on the
copy, the copy's hash still equals the verified hash, and (if given) the fixture content check
exits 0. Never overwrites.
Usage: publish.py <render_request_id> <deliverable_name> [-- <fixture_checks args after mp4>]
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
JOURNAL = os.path.join(ROOT, "state", "journal.json")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
EXPECT_KEYS = {"width", "height", "fps", "frames", "codec", "audio"}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def publish(rid, name, fixture_args):
    rec = {"name": name, "render_request_id": rid, "t": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if not NAME.match(name) or not NAME.match(rid):
        return rec, "invalid deliverable name or request id"
    with open(JOURNAL) as f:
        j = json.load(f).get(rid)
    if not j or j.get("op") != "render" or j.get("state") != "done":
        return rec, "no completed render request %r in the bridge journal" % rid
    res = j["result"]
    rec["render"] = {k: res.get(k) for k in ("completed", "stop_reason", "status", "rendered_revision",
                                                 "revision_changed_during_render", "staging_dir", "files", "expect")}
    if res.get("completed") is not True:
        return rec, "render not completed"
    if res.get("revision_changed_during_render") is not False:
        return rec, "timeline changed during render"
    exp = res.get("expect") or {}
    if set(exp) != EXPECT_KEYS:
        return rec, "render record has no bound expectations (pre-v2.1 bridge?)"
    mp4s = [f for f in res.get("files", []) if f.endswith(".mp4")]
    if len(mp4s) != 1 or len(res["files"]) != 1:
        return rec, "staging must hold exactly one mp4: %r" % res.get("files")
    src = os.path.join(res["staging_dir"], mp4s[0])
    if not os.path.realpath(src).startswith(os.path.realpath(os.path.join(ROOT, "staging", rid)) + os.sep):
        return rec, "staged file outside this request's staging dir"
    os.makedirs(DELIV, exist_ok=True)
    final = os.path.join(DELIV, name + ".mp4")
    if os.path.exists(final):
        return rec, "deliverable exists; refusing to overwrite"
    tmp = os.path.join(DELIV, ".%s.%d.tmp.mp4" % (name, os.getpid()))
    try:
        shutil.copyfile(src, tmp)
        os.chmod(tmp, 0o400)
        rec["sha256"] = sha256(tmp)
        args = ["--width", str(exp["width"]), "--height", str(exp["height"]), "--fps", str(exp["fps"]),
                "--frames", str(exp["frames"]), "--codec", exp["codec"], "--audio", exp["audio"]]
        v = subprocess.run([sys.executable, os.path.join(HERE, "verify_export.py"), tmp] + args,
                           capture_output=True, text=True)
        rec["verify_rc"], rec["verify"] = v.returncode, v.stdout.strip()[:3000]
        if v.returncode != 0:
            return rec, "verify_export failed"
        if fixture_args:
            c = subprocess.run([sys.executable, os.path.join(HERE, "fixture_checks.py"), tmp] + fixture_args,
                               capture_output=True, text=True)
            rec["content_rc"], rec["content"] = c.returncode, c.stdout.strip()[:3000]
            if c.returncode != 0:
                return rec, "content check failed"
        if sha256(tmp) != rec["sha256"]:
            return rec, "copy changed during verification"
        try:
            os.link(tmp, final)  # atomic, fails if final exists; publishes exactly the verified bytes
        except FileExistsError:
            return rec, "deliverable exists; refusing to overwrite"
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    with open(os.path.join(DELIV, name + ".json"), "w") as f:
        json.dump(rec, f, indent=1)
    return rec, None


if __name__ == "__main__":
    a = sys.argv[1:]
    fx = a[a.index("--") + 1:] if "--" in a else []
    a = a[:a.index("--")] if "--" in a else a
    try:
        if len(a) != 2:
            raise ValueError("usage: publish.py <render_request_id> <name> [-- fixture args]")
        rec, err = publish(a[0], a[1], fx)
    except Exception as e:  # noqa: BLE001
        rec, err = {"args": a}, "error: %r" % e
    rec["published"], rec["refused"] = err is None, err
    print(json.dumps(rec))
    sys.exit(0 if err is None else 1)
