"""Fault-injection tests for the v2.1 failure-handling corrections (session 4, 2026-12-05).

Runs cw_bridge.py against the FAKE in-memory Resolve in fake_resolve.py. It proves the bridge's
own failure handling, not Resolve behaviour. Expected outcomes were written before the first run
(see README "v2.1 corrections"). Usage: python3 test_corrections.py   (needs ffmpeg for C10/C11)
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_resolve as F  # noqa: E402

RESULTS = []


def bridge(root):
    """Fresh fake Resolve + fresh bridge module namespace rooted at `root`."""
    F.P = F.PM()
    os.environ["CW_BRIDGE_ROOT"], os.environ["CW_BRIDGE_NO_MAIN"] = root, "1"
    ns = {"resolve": F.Res(), "__name__": "cw_bridge"}
    exec(compile(open(os.path.join(HERE, "cw_bridge.py")).read(), "cw_bridge.py", "exec"), ns)
    for d in (ns["MEDIA"], ns["STAGING"], ns["CANCEL"], ns["STATE_DIR"]):
        os.makedirs(d, exist_ok=True)
    for n in ("a.mp4", "b.mp4", "c.mp4"):
        open(os.path.join(ns["MEDIA"], n), "wb").write(b"x")
    return ns


def call(ns, op, **args):
    try:
        return 200, ns["dispatch"](op, args)
    except ns["Err"] as e:
        return e.code, {"error": str(e), "uncertain": isinstance(e, ns["Uncertain"])}


def setup(ns, assets=("a", "b")):
    c, r = call(ns, "create_project", request_id="cp", label="t", fps="25", width=1920, height=1080)
    assert c == 200, r
    pid = r["project_id"]
    c, r = call(ns, "import_assets", request_id="im", project_id=pid,
                assets=[{"asset_id": x, "file": x + ".mp4"} for x in assets])
    assert c == 200, r
    c, r = call(ns, "build_timeline", request_id="bt", project_id=pid, timeline="main", expected_revision="absent",
                segments=[{"asset_id": x, "src_in": 0, "src_out": 50} for x in assets])
    assert c == 200, r
    return pid, r["snapshot"]["revision"]


def check(name, cond, detail=""):
    RESULTS.append({"test": name, "pass": bool(cond), "detail": detail})


TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


def run_test(fn):
    root = tempfile.mkdtemp(prefix="cw-v21-")
    try:
        fn(root)
    except Exception:  # noqa: BLE001
        RESULTS.append({"test": fn.__name__, "pass": False, "detail": traceback.format_exc()[-800:]})
    finally:
        shutil.rmtree(root, ignore_errors=True)


def blocked(ns, pid, rev):
    c, r = call(ns, "append", request_id="later", project_id=pid, timeline="main", expected_revision=rev,
                asset_id="a", src_in=0, src_out=10)
    return c == 409 and "reconciliation required" in r["error"]


@test
def C1_append_postcondition_prior_item_changed(root):
    ns = bridge(root)
    pid, rev = setup(ns)
    orig = F.MP.AppendToTimeline

    def bad(self, infos):  # appends AND moves an earlier item (simulated concurrent GUI change)
        out = orig(self, infos)
        self.proj.cur_tl.items[0].start += 3
        return out
    F.MP.AppendToTimeline = bad
    try:
        c, r = call(ns, "append", request_id="ap", project_id=pid, timeline="main", expected_revision=rev,
                    asset_id="a", src_in=0, src_out=10)
    finally:
        F.MP.AppendToTimeline = orig
    check("C1 append with prior item changed -> 500 uncertain, not 200", c == 500 and r["uncertain"], r)
    check("C1 journal entry kept as needs_reconciliation", ns["JRN"]["ap"]["state"] == "needs_reconciliation")
    check("C1 project flagged", bool(ns["REG"]["projects"][pid].get("needs_reconciliation")))
    check("C1 further mutation refused (409)", blocked(ns, pid, rev))
    c2, r2 = call(ns, "append", request_id="ap", project_id=pid, timeline="main", expected_revision=rev,
                  asset_id="a", src_in=0, src_out=10)
    check("C1 identical retry refused (409), not replayed", c2 == 409, r2)


@test
def C2_append_returns_nothing(root):
    ns = bridge(root)
    pid, rev = setup(ns)
    orig = F.MP.AppendToTimeline
    F.MP.AppendToTimeline = lambda self, infos: []
    try:
        c, r = call(ns, "append", request_id="ap", project_id=pid, timeline="main", expected_revision=rev,
                    asset_id="a", src_in=0, src_out=10)
    finally:
        F.MP.AppendToTimeline = orig
    check("C2 append that adds nothing -> 500 uncertain", c == 500 and r["uncertain"], r)
    check("C2 project flagged", blocked(ns, pid, rev))


@test
def C3_save_failure_is_error(root):
    ns = bridge(root)
    pid, rev = setup(ns)
    F.PM.SaveProject = lambda self: False
    try:
        c, r = call(ns, "append", request_id="ap", project_id=pid, timeline="main", expected_revision=rev,
                    asset_id="a", src_in=0, src_out=10)
        cs, rs = call(ns, "save", project_id=pid)
    finally:
        F.PM.SaveProject = lambda self: True
    check("C3 append whose SaveProject fails -> 500 uncertain", c == 500 and r["uncertain"], r)
    check("C3 save op reports failure, not saved:false with 200", cs != 200, rs)


@test
def C4_import_prevalidated_no_partial(root):
    ns = bridge(root)
    c, r = call(ns, "create_project", request_id="cp", label="t", fps="25", width=1920, height=1080)
    pid = r["project_id"]
    c, r = call(ns, "import_assets", request_id="im", project_id=pid,
                assets=[{"asset_id": "a", "file": "a.mp4"}, {"asset_id": "z", "file": "missing.mp4"}])
    pool = F.P.cur.mp.root.clips
    check("C4 bad 2nd asset -> 400 before any import", c == 400 and len(pool) == 0, (c, r, len(pool)))
    check("C4 nothing registered, id reusable, no flag",
          not ns["REG"]["assets"] and "im" not in ns["JRN"] and not ns["pending_reconciliation"]())
    c, r = call(ns, "import_assets", request_id="im2", project_id=pid,
                assets=[{"asset_id": "a", "file": "a.mp4"}, {"asset_id": "a", "file": "b.mp4"}])
    check("C4 repeated asset_id in one request -> 409 before any import", c == 409 and len(pool) == 0, r)


@test
def C5_import_partial_mutation(root):
    ns = bridge(root)
    c, r = call(ns, "create_project", request_id="cp", label="t", fps="25", width=1920, height=1080)
    pid = r["project_id"]
    orig, n = F.MP.ImportMedia, {"i": 0}

    def flaky(self, paths):
        n["i"] += 1
        return orig(self, paths) if n["i"] == 1 else []
    F.MP.ImportMedia = flaky
    try:
        c, r = call(ns, "import_assets", request_id="im", project_id=pid,
                    assets=[{"asset_id": "a", "file": "a.mp4"}, {"asset_id": "b", "file": "b.mp4"}])
    finally:
        F.MP.ImportMedia = orig
    check("C5 2nd ImportMedia fails -> 500 uncertain", c == 500 and r["uncertain"] and "1 of 2" in r["error"], r)
    check("C5 first asset registered (truthful), flag set",
          list(ns["REG"]["assets"]) == ["a"] and ns["pending_reconciliation"]() == [pid])


@test
def C6_conflict_after_mutation_not_treated_as_clean(root):
    ns = bridge(root)
    c, r = call(ns, "create_project", request_id="cp", label="t", fps="25", width=1920, height=1080)
    pid = r["project_id"]
    call(ns, "import_assets", request_id="im", project_id=pid, assets=[{"asset_id": "a", "file": "a.mp4"}])
    real = ns["snapshot"]

    def boom(tl):
        raise ns["Conflict"]("simulated 409 after CreateEmptyTimeline")
    ns["snapshot"] = boom
    try:
        c, r = call(ns, "build_timeline", request_id="bt", project_id=pid, timeline="main",
                    expected_revision="absent", segments=[{"asset_id": "a", "src_in": 0, "src_out": 50}])
    finally:
        ns["snapshot"] = real
    check("C6 409 raised after mutation -> reported 500 uncertain", c == 500 and r["uncertain"], r)
    check("C6 journal id NOT deleted (old code deleted on 409)", ns["JRN"].get("bt", {}).get("state") == "needs_reconciliation")
    c, r = call(ns, "build_timeline", request_id="bt", project_id=pid, timeline="main2",
                expected_revision="absent", segments=[{"asset_id": "a", "src_in": 0, "src_out": 50}])
    check("C6 reuse of the id refused", c == 409, r)


@test
def C7_reconcile_flow(root):
    ns = bridge(root)
    pid, rev = setup(ns)
    orig = F.MP.AppendToTimeline
    F.MP.AppendToTimeline = lambda self, infos: []
    call(ns, "append", request_id="ap", project_id=pid, timeline="main", expected_revision=rev,
         asset_id="a", src_in=0, src_out=10)
    F.MP.AppendToTimeline = orig
    c, r = call(ns, "reconcile", request_id="rc1", project_id=pid, state_digest="inspect")
    digest = r["report"]["state_digest"]
    check("C7 inspect returns report, does not clear", c == 200 and not r["cleared"] and ns["pending_reconciliation"]())
    c, r = call(ns, "reconcile", request_id="rc2", project_id=pid, state_digest="0" * 64)
    check("C7 wrong digest -> 409", c == 409, r)
    F.P.cur.tls[0].items[0].start += 1  # state changes after inspection (e.g. editor works)
    c, r = call(ns, "reconcile", request_id="rc3", project_id=pid, state_digest=digest)
    check("C7 stale digest after state change -> 409", c == 409, r)
    c, r = call(ns, "reconcile", request_id="rc4", project_id=pid, state_digest="inspect")
    c, r = call(ns, "reconcile", request_id="rc5", project_id=pid, state_digest=r["report"]["state_digest"])
    check("C7 fresh digest clears flag", c == 200 and r["cleared"] and not ns["pending_reconciliation"]())
    c, s = call(ns, "snapshot", project_id=pid, timeline="main")
    c, r = call(ns, "append", request_id="ap2", project_id=pid, timeline="main",
                expected_revision=s["snapshot"]["revision"], asset_id="a", src_in=0, src_out=10)
    check("C7 mutations allowed again after reconciliation", c == 200 and r["preserved_prior_v1"], r)


@test
def C8_crash_recovery_flags_started_request(root):
    ns = bridge(root)
    pid, rev = setup(ns)
    ns["JRN"]["crashed"] = {"op": "append", "digest": "d", "state": "started", "t": 0, "project_id": pid}
    ns["save"](ns["JOURNAL"], ns["JRN"])
    ns2 = bridge(root)  # simulated bridge restart: same root, new process state
    F.P = F.PM()
    ns2["load_state"]()
    check("C8 'started' journal entry becomes needs_reconciliation on restart",
          ns2["JRN"]["crashed"]["state"] == "needs_reconciliation" and ns2["pending_reconciliation"]() == [pid])


@test
def C9_create_project_save_failure_before_switch(root):
    ns = bridge(root)
    F.P.cur = F.P.projects["Untitled Project"]
    F.P.projects["Other"] = F.Proj("Other")
    pid, rev = setup(ns)  # bridge project now open
    F.PM.SaveProject = lambda self: False
    try:
        c, r = call(ns, "create_project", request_id="cp2", label="u", fps="25", width=1920, height=1080)
    finally:
        F.PM.SaveProject = lambda self: True
    check("C9 failed save of open project -> error before switching; not flagged; id reusable",
          c == 500 and not r["uncertain"] and F.P.cur.name.endswith("-t") and "cp2" not in ns["JRN"]
          and not ns["pending_reconciliation"](), (c, r, F.P.cur.name))


@test
def C10_render_binds_expectations(root):
    ns = bridge(root)
    src = os.path.join(root, "src.mp4")
    mk(src, frames=50)
    os.environ["FAKE_RENDER_SRC"] = src
    pid, rev = setup(ns, assets=("a",))
    c, r = call(ns, "render", request_id="r1", project_id=pid, timeline="main", expected_revision=rev,
                output_name="out", width=1920, height=1080, max_seconds=30)
    check("C10 render result carries expectations bound to the snapshot",
          c == 200 and r["expect"] == {"width": 1920, "height": 1080, "fps": 25.0, "frames": 50,
                                       "codec": "h264", "audio": "any"}, r.get("expect"))


def mk(path, frames, size="1920x1080"):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=%s:r=25:d=%f" % (size, frames / 25),
                    "-f", "lavfi", "-i", "sine=d=%f" % (frames / 25), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", "-y", path], check=True)


def publish_env(root, expect, frames=50):
    st = os.path.join(root, "staging", "r1")
    os.makedirs(st)
    os.makedirs(os.path.join(root, "state"), exist_ok=True)
    mk(os.path.join(st, "out.mp4"), frames)
    jr = {"r1": {"op": "render", "state": "done", "result": {
        "completed": True, "revision_changed_during_render": False, "staging_dir": st, "files": ["out.mp4"],
        "expect": expect, "status": {}, "rendered_revision": "x"}}}
    json.dump(jr, open(os.path.join(root, "state", "journal.json"), "w"))
    return os.path.join(st, "out.mp4")


def run_publish(root, *args):
    env = dict(os.environ, CW_BRIDGE_ROOT=root)
    p = subprocess.run([sys.executable, os.path.join(HERE, "publish.py")] + list(args), capture_output=True,
                       text=True, env=env)
    return p.returncode, json.loads(p.stdout or "{}")


GOOD = {"width": 1920, "height": 1080, "fps": 25.0, "frames": 50, "codec": "h264", "audio": "required"}


@test
def C11_publish_bound_to_journal(root):
    publish_env(root, GOOD)
    rc, r = run_publish(root, "r1", "good")
    check("C11 publish from journal-bound expectations succeeds", rc == 0 and r["published"], r.get("refused"))
    rc, r = run_publish(root, "r1", "x", "--width", "1920")
    check("C11 caller-supplied verify args rejected", rc == 1 and "usage" in r["refused"], r.get("refused"))
    rc, r = run_publish(root, "nope", "y")
    check("C11 unknown render request refused", rc == 1, r.get("refused"))


@test
def C12_publish_rejects_journal_mismatch(root):
    publish_env(root, dict(GOOD, frames=60))
    rc, r = run_publish(root, "r1", "bad")
    check("C12 bound frame count mismatch -> refused, nothing published",
          rc == 1 and not os.path.exists(os.path.join(root, "deliverables", "bad.mp4")), r.get("refused"))


@test
def C13_publish_verifies_the_published_bytes(root):
    """Simulate the verification-to-publication race: the staging file is swapped for other bytes
    while verification runs. The published file must be the verified copy, not the swapped file."""
    src = publish_env(root, GOOD)
    os.environ["CW_BRIDGE_ROOT"] = root
    sys.modules.pop("publish", None)
    import publish as P
    real_run = P.subprocess.run

    def swap(*a, **k):
        out = real_run(*a, **k)
        os.chmod(src, 0o644)
        open(src, "wb").write(b"tampered")
        return out
    P.subprocess.run = swap
    try:
        rec, err = P.publish("r1", "raced", [])
    finally:
        P.subprocess.run = real_run
    final = os.path.join(root, "deliverables", "raced.mp4")
    h = hashlib.sha256(open(final, "rb").read()).hexdigest() if os.path.exists(final) else None
    check("C13 published bytes == verified bytes after staging tamper",
          err is None and h == rec["sha256"] and open(src, "rb").read() == b"tampered", (err, h, rec.get("sha256")))


if __name__ == "__main__":
    for t in TESTS:
        run_test(t)
    ok = all(r["pass"] for r in RESULTS)
    for r in RESULTS:
        print(("PASS " if r["pass"] else "FAIL ") + r["test"] + ("" if r["pass"] else "  :: %s" % (r["detail"],)))
    print("%d/%d passed" % (sum(r["pass"] for r in RESULTS), len(RESULTS)))
    out = os.path.join(HERE, "out", "v21-tests.json")
    json.dump({"results": RESULTS, "passed": sum(r["pass"] for r in RESULTS), "total": len(RESULTS)},
              open(out, "w"), indent=1, default=str)
    sys.exit(0 if ok else 1)
