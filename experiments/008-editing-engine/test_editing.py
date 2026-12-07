"""W3-A automated fixture tests (F2-F10) for bridge v2.2, against the FAKE Resolve in fake_resolve.py.

They prove the bridge's own logic: schemas, preconditions, postconditions, journal, reconciliation, readback diff.
They prove NOTHING about Resolve's behaviour (see docs/W3A_ACCEPTANCE.md, live criteria L1-L9).
Expected outcomes are the W3-A criteria, committed before this file was written (163cf48).
Usage: python3 test_editing.py [--out FILE]      Also: --v21  runs exp 004's v2.1 tests against the v2.2 bridge.
"""
import json
import os
import shutil
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_resolve as F  # noqa: E402
import readback  # noqa: E402

# W3-B: CW_BRIDGE_FILE runs these tests against another bridge file (v2.3); default unchanged.
BRIDGE = os.environ.get("CW_BRIDGE_FILE") or os.path.join(HERE, "cw_bridge.py")
RESULTS, TESTS = [], []


def test(fn):
    TESTS.append(fn)
    return fn


def check(name, cond, detail=""):
    RESULTS.append({"test": name, "pass": bool(cond), "detail": "" if cond else detail})


def bridge(root):
    F.reset()
    os.environ["CW_BRIDGE_ROOT"], os.environ["CW_BRIDGE_NO_MAIN"] = root, "1"
    ns = {"resolve": F.Res(), "__name__": "cw_bridge"}
    exec(compile(open(BRIDGE).read(), "cw_bridge.py", "exec"), ns)
    for d in (ns["MEDIA"], ns["STAGING"], ns["CANCEL"], ns["STATE_DIR"]):
        os.makedirs(d, exist_ok=True)
    for n in ("a", "b", "s", "r"):
        open(os.path.join(ns["MEDIA"], n + ".mp4"), "wb").write(b"x")
    return ns


def call(ns, op, **args):
    try:
        return 200, ns["dispatch"](op, args)
    except ns["Err"] as e:
        return e.code, {"error": str(e), "uncertain": isinstance(e, ns["Uncertain"])}


class Ctx:
    """A project with timeline `main`: a[0,50) then b[0,50), each linked V1+A1."""
    def __init__(s, root):
        s.ns = bridge(root)
        c, r = call(s.ns, "create_project", request_id="cp", label="t", fps="25", width=1920, height=1080)
        assert c == 200, r
        s.pid = r["project_id"]
        c, r = call(s.ns, "import_assets", request_id="im", project_id=s.pid,
                    assets=[{"asset_id": x, "file": x + ".mp4"} for x in ("a", "b", "s", "r")])
        assert c == 200, r
        c, r = call(s.ns, "build_timeline", request_id="bt", project_id=s.pid, timeline="main",
                    expected_revision="absent", segments=[{"asset_id": x, "src_in": 0, "src_out": 50} for x in ("a", "b")])
        assert c == 200, r
        s.n = 0
    def snap(s):
        c, r = call(s.ns, "snapshot", project_id=s.pid, timeline="main")
        assert c == 200, r
        return r["snapshot"]
    def rev(s):
        return s.snap()["revision"]
    def uid(s, track, i):
        return s.snap()["item_unique_ids"][track][i]
    def op(s, op, rid=None, **kw):
        s.n += 1
        return call(s.ns, op, request_id=rid or "r%d" % s.n, project_id=s.pid, timeline="main", **kw)
    def tl(s):
        return next(t for t in F.P.cur.tls if t.name == "main")
    def obj(s, uid):
        return next(i for i in s.tl().all() if i.uid == uid)
    def blocked(s):
        c, r = s.op("place_clip", expected_revision=s.rev(), asset_id="s", src_in=0, src_out=10, track=2,
                    record_frame=500, media="video")
        return c == 409 and "reconciliation required" in r["error"]


def items(snap, track):
    return snap["tracks"][track]["items"]


# ---- F2 readback -------------------------------------------------------------------------
@test
def f2_readback(root):
    x = Ctx(root)
    s = x.snap()
    check("F2 all tracks listed with name/enabled/locked", set(s["tracks"]) == {"V1", "V2", "A1", "A2"}
          and all({"name", "enabled", "locked", "items", "gaps"} <= set(t) for t in s["tracks"].values()), list(s["tracks"]))
    v = items(s, "V1")[1]
    check("F2 item: track, media identity, source range, timeline range",
          v["track"] == "V1" and v["asset_id"] == "b" and v["file"] == "b.mp4" and v["mpi_uid"].startswith("mpi-")
          and (v["source_start"], v["source_end"], v["start"], v["end"]) == (0, 50, 50, 100), v)
    check("F2 link group by partner position", items(s, "V1")[0]["linked"] == ["A1@0"]
          and items(s, "A1")[1]["linked"] == ["V1@50"], [i["linked"] for i in items(s, "V1")])
    check("F2 unique ids recorded outside the revision", len(s["item_unique_ids"]["V1"]) == 2
          and "item_unique_ids" not in json.dumps({k: v for k, v in s.items() if k != "item_unique_ids"}), "")
    check("F2 item-level state read", items(s, "V1")[0]["state"] == {"fusion_comps": 0, "takes": 0, "flags": [], "versions": 1},
          items(s, "V1")[0]["state"])
    check("F2 no gaps on a contiguous track", s["tracks"]["V1"]["gaps"] == [], s["tracks"]["V1"]["gaps"])


# ---- F3 placement ------------------------------------------------------------------------
@test
def f3_place(root):
    x = Ctx(root)
    s0 = x.snap()
    c, r = x.op("place_clip", expected_revision=s0["revision"], asset_id="a", src_in=10, src_out=30, track=2,
                record_frame=10, media="video")
    new = list(r.get("new_items", {}).values()) if c == 200 else []
    check("F3 video-only placement at record frame on V2", c == 200 and len(new) == 1 and new[0]["track"] == "V2"
          and (new[0]["start"], new[0]["end"], new[0]["source_start"]) == (10, 30, 10), (c, r))
    check("F3 prior items unchanged after placement",
          c == 200 and readback.diff(s0, r["snapshot"])["changed"] == {} and not readback.diff(s0, r["snapshot"])["removed"], "")
    c, r = x.op("place_clip", expected_revision=x.rev(), asset_id="b", src_in=0, src_out=20, track=2,
                record_frame=0, media="audio")
    new = list(r.get("new_items", {}).values()) if c == 200 else []
    check("F3 audio-only placement on A2", c == 200 and [d["track"] for d in new] == ["A2"], (c, r))
    c, r = x.op("place_clip", expected_revision=x.rev(), asset_id="a", src_in=0, src_out=40, track=2,
                record_frame=200, media="both")
    new = list(r.get("new_items", {}).values()) if c == 200 else []
    check("F3 linked A/V placement", c == 200 and sorted(d["track"] for d in new) == ["A2", "V2"]
          and all(len(d["linked"]) == 1 for d in new), (c, r))
    c, r = x.op("place_clip", expected_revision=x.rev(), asset_id="s", src_in=0, src_out=40, track=2,
                record_frame=300, media="both")
    check("F3 silent asset 'both' places video only", c == 200 and [d["track"] for d in r["new_items"].values()] == ["V2"], (c, r))
    c, r = x.op("place_clip", expected_revision=x.rev(), asset_id="s", src_in=0, src_out=40, track=2,
                record_frame=400, media="audio")
    check("F3 audio placement of a silent asset refused 400", c == 400, (c, r))
    rev = x.rev()
    c, r = x.op("place_clip", expected_revision=rev, asset_id="a", src_in=0, src_out=10, track=1, record_frame=45, media="video")
    check("F3 overlap refused 409, revision unchanged", c == 409 and "overlap" in r["error"] and x.rev() == rev, (c, r))
    x.tl().locked[("video", 1)] = True
    rev = x.rev()
    c, r = x.op("place_clip", expected_revision=rev, asset_id="a", src_in=0, src_out=10, track=1, record_frame=500, media="video")
    check("F3 locked track refused 409", c == 409 and "locked" in r["error"] and x.rev() == rev, (c, r))
    c, r = x.op("place_clip", expected_revision=rev, asset_id="a", src_in=0, src_out=10, track=3, record_frame=500, media="video")
    check("F3 out-of-range track refused 400", c == 400 and x.rev() == rev, (c, r))
    c, r = x.op("place_clip", expected_revision=rev, asset_id="r", src_in=0, src_out=30, track=2, record_frame=600, media="video")
    check("F3 mixed-rate placement allowed, duration not asserted", c == 200, (c, r))


@test
def f3_add_track(root):
    x = Ctx(root)
    s0 = x.snap()
    c, r = x.op("add_track", expected_revision=s0["revision"], kind="video")
    check("F3 add_track adds V3, every item unchanged", c == 200 and r["track"] == "V3" and "V3" in r["snapshot"]["tracks"]
          and readback.diff(s0, r["snapshot"])["changed"] == {}, (c, r))
    c, r = x.op("add_track", expected_revision=s0["revision"], kind="audio")
    check("F3 add_track stale revision 409", c == 409, (c, r))
    F.FAULT["track"] = "false"
    c, r = x.op("add_track", expected_revision=x.rev(), kind="audio")
    F.FAULT.clear()
    check("F3 add_track failure -> needs_reconciliation", c == 500 and r["uncertain"] and x.blocked(), (c, r))


# ---- F4 removal --------------------------------------------------------------------------
@test
def f4_remove(root):
    x = Ctx(root)
    s0 = x.snap()
    va = [s0["item_unique_ids"]["V1"][0], s0["item_unique_ids"]["A1"][0]]
    c, r = x.op("remove_items", expected_revision=s0["revision"], unique_ids=[va[0]], ripple=False)
    check("F4 removing one member of a link group refused 409", c == 409 and "linked" in r["error"] and x.rev() == s0["revision"], (c, r))
    c, r = x.op("remove_items", expected_revision=s0["revision"], unique_ids=va, ripple=False)
    d = readback.diff(s0, r["snapshot"]) if c == 200 else {}
    check("F4 non-ripple removal: exactly the group removed, gap left, others unchanged",
          c == 200 and sorted(d["removed"]) == sorted(va) and d["changed"] == {} and not d["added"]
          and r["gaps"]["V1"] == [[0, 50]] and r["gaps"]["A1"] == [[0, 50]], (c, r))
    y = Ctx(root + "-2")
    s0 = y.snap()
    va = [s0["item_unique_ids"]["V1"][0], s0["item_unique_ids"]["A1"][0]]
    c, r = y.op("remove_items", expected_revision=s0["revision"], unique_ids=va, ripple=True)
    b = s0["item_unique_ids"]["V1"][1]
    after = readback.items_by_uid(r["snapshot"]) if c == 200 else {}
    check("F4 ripple removal: later items keep asset/source, shift reported",
          c == 200 and after[b]["start"] == 0 and after[b]["source_start"] == 0 and b in r["observed_shifts"]
          and r["observed_shifts"][b] == {"track": "V1", "from": 50, "to": 0} and r["gaps"]["V1"] == [], (c, r))
    shutil.rmtree(root + "-2", ignore_errors=True)


# ---- F5 / F6 replacement (trim, move, split) and link groups ------------------------------
@test
def f5_replace(root):
    x = Ctx(root)
    b = x.uid("V1", 1)
    for extra in ({}, {"method": "native"}):
        c, r = call(x.ns, "trim_item", request_id="t0", project_id=x.pid, timeline="main", expected_revision=x.rev(),
                    unique_id=b, new_start=60, new_end=90, **extra)
        check("F5 trim without method=replace_item refused 400 %s" % extra, c == 400, (c, r))
    x.obj(b).props["ZoomX"] = 1.5  # a "GUI" property change before the trim
    x.obj(b).color = "Orange"
    s0 = x.snap()
    c, r = x.op("trim_item", expected_revision=s0["revision"], unique_id=b, new_start=60, new_end=90, method="replace_item")
    new = list(r.get("new_items", {}).values()) if c == 200 else []
    check("F5 trim: new range, source alignment kept, identity change reported",
          c == 200 and sorted((d["track"], d["start"], d["end"], d["source_start"]) for d in new)
          == [("A1", 60, 90, 10), ("V1", 60, 90, 10)] and b in r["identity_changed"]["old"]
          and set(r["identity_changed"]["new"]).isdisjoint(r["identity_changed"]["old"]), (c, r))
    check("F5 trim: unprotected attributes disclosed", c == 200 and "grades and node graphs" in r["unprotected_attributes"]
          and "retime/speed" in r["unprotected_attributes"], r.get("unprotected_attributes"))
    v = next((d for d in new if d["track"] == "V1"), {})
    check("F5 trim: properties and clip colour carried over", v.get("properties", {}).get("ZoomX") == 1.5
          and v.get("clip_color") == "Orange", v)
    d = readback.diff(s0, r["snapshot"]) if c == 200 else {}
    check("F5 trim: every other item unchanged", c == 200 and d["changed"] == {} and len(d["removed"]) == 2, d)
    check("F6 trim: group relinked", c == 200 and all(len(i["linked"]) == 1 for i in new), [i.get("linked") for i in new])
    a = x.uid("V1", 0)
    c, r = x.op("move_item", expected_revision=x.rev(), unique_id=a, new_start=300, method="replace_item")
    new = list(r.get("new_items", {}).values()) if c == 200 else []
    check("F5 move: new position, same source range, linked", c == 200
          and sorted((d["track"], d["start"], d["end"], d["source_start"]) for d in new) == [("A1", 300, 350, 0), ("V1", 300, 350, 0)]
          and all(len(d["linked"]) == 1 for d in new), (c, r))
    tb = x.uid("V1", 0)  # the trimmed b at 60
    c, r = x.op("split_item", expected_revision=x.rev(), unique_id=tb, at=70, method="replace_item")
    new = list(r.get("new_items", {}).values()) if c == 200 else []
    got = sorted((d["track"], d["start"], d["end"], d["source_start"]) for d in new)
    check("F5 split: two contiguous pieces with abutting source ranges, same total",
          c == 200 and got == [("A1", 60, 70, 10), ("A1", 70, 90, 20), ("V1", 60, 70, 10), ("V1", 70, 90, 20)], (c, got))
    check("F6 split: each piece is its own linked pair", c == 200 and all(len(d["linked"]) == 1 for d in new), "")
    c, r = x.op("move_item", expected_revision=x.rev(), unique_id=x.uid("V1", 1), new_start=300, method="replace_item")
    check("F5 move into an occupied range refused 409", c == 409 and "overlap" in r["error"], (c, r))


@test
def f5_setter_false_on_equal_value(root):
    """W3-A live finding: SetProperty returned False for a value already equal. Read-back is the verdict."""
    x = Ctx(root)
    b = x.uid("V1", 1)
    x.obj(b).props["ZoomX"] = 1.5
    F.FAULT["prop"] = "false_if_equal"
    for o in x.tl().all():
        o.props.setdefault("AnchorPointX", 0.0)
    c, r = x.op("trim_item", expected_revision=x.rev(), unique_id=b, new_start=55, new_end=95, method="replace_item")
    F.FAULT.clear()
    v = next((d for d in r.get("new_items", {}).values() if d["track"] == "V1"), {}) if c == 200 else {}
    check("F5 setter False on an equal value does not fail a correct replacement", c == 200
          and v.get("properties", {}).get("ZoomX") == 1.5, (c, r.get("error")))


@test
def f5_refusals(root):
    for label, mut in (("Fusion comp", lambda o: setattr(o, "fusion", 1)), ("take", lambda o: setattr(o, "takes", 2)),
                       ("flag", lambda o: setattr(o, "flags", ["Blue"])), ("item marker", lambda o: o.markers.update({5: {}})),
                       ("second colour version", lambda o: o.versions.append("v2"))):
        y = Ctx(root + "-r")
        u = y.uid("V1", 0)
        mut(y.obj(u))
        rev = y.rev()
        c, r = y.op("trim_item", expected_revision=rev, unique_id=u, new_start=10, new_end=40, method="replace_item")
        check("F5 item with %s refused 409, unchanged" % label, c == 409 and y.rev() == rev, (c, r))
        shutil.rmtree(root + "-r", ignore_errors=True)
    x = Ctx(root)
    a, b = x.uid("V1", 0), x.uid("V1", 1)
    c, r = x.op("place_clip", expected_revision=x.rev(), asset_id="r", src_in=0, src_out=30, track=2, record_frame=200, media="video")
    ru = [u for u, d in readback.items_by_uid(x.snap()).items() if d["asset_id"] == "r"][0]
    rev = x.rev()
    c, r = x.op("trim_item", expected_revision=rev, unique_id=ru, new_start=200, new_end=210, method="replace_item")
    check("F5 mixed-rate replacement refused 409", c == 409 and "rate" in r["error"] and x.rev() == rev, (c, r))
    x.tl().SetClipsLinked([x.obj(a), x.obj(x.uid("A1", 1))], True)  # V of a linked to A of b: inconsistent group
    rev = x.rev()
    c, r = x.op("move_item", expected_revision=rev, unique_id=a, new_start=400, method="replace_item")
    check("F6 inconsistent link group refused 409", c == 409 and "link group" in r["error"] and x.rev() == rev, (c, r))
    c, r = x.op("trim_item", expected_revision=x.rev(), unique_id=b, new_start=50, new_end=260, method="replace_item")
    check("F5 trim beyond the source media refused 400", c == 400, (c, r))


# ---- F7 stale / duplicate ----------------------------------------------------------------
@test
def f7_retry(root):
    cases = {
        "place_clip": dict(asset_id="a", src_in=0, src_out=10, track=2, record_frame=500, media="video"),
        "remove_items": dict(unique_ids=None, ripple=False),
        "trim_item": dict(unique_id=None, new_start=55, new_end=95, method="replace_item"),
        "move_item": dict(unique_id=None, new_start=400, method="replace_item"),
        "split_item": dict(unique_id=None, at=70, method="replace_item"),
    }
    for op, kw in cases.items():
        y = Ctx(root + "-" + op)
        stale = y.rev()
        y.obj(y.uid("V1", 0)).props["Pan"] = 3.0  # external change after the caller read the timeline
        cur = y.rev()
        kw = dict(kw)
        for k in ("unique_id",):
            if k in kw:
                kw[k] = y.uid("V1", 1)
        if "unique_ids" in kw:
            kw["unique_ids"] = [y.uid("V1", 1), y.uid("A1", 1)]
        c, r = y.op(op, rid="s1", expected_revision=stale, **kw)
        check("F7 %s stale revision 409, unchanged" % op, c == 409 and "revision mismatch" in r["error"] and y.rev() == cur, (c, r))
        c1, r1 = y.op(op, rid="d1", expected_revision=cur, **kw)
        after = y.rev()
        c2, r2 = y.op(op, rid="d1", expected_revision=cur, **kw)
        check("F7 %s identical retry replays, no change" % op, c1 == 200 and c2 == 200 and r2.get("replayed") and y.rev() == after, (c1, r1, c2))
        kw2 = dict(kw, **({"record_frame": 600} if op == "place_clip" else {"ripple": True} if op == "remove_items"
                          else {"new_start": 401} if op == "move_item" else {"at": 71} if op == "split_item" else {"new_end": 96}))
        c3, r3 = y.op(op, rid="d1", expected_revision=cur, **kw2)
        check("F7 %s same id, different args 409" % op, c3 == 409 and y.rev() == after, (c3, r3))
        shutil.rmtree(root + "-" + op, ignore_errors=True)


# ---- F8 partial failure and reconciliation ------------------------------------------------
@test
def f8_faults(root):
    plans = [
        ("place_clip append raises", "append", "raise", "place_clip",
         lambda y: dict(asset_id="a", src_in=0, src_out=10, track=2, record_frame=500, media="video")),
        ("place_clip lands at the wrong frame (postcondition)", "append", "shift", "place_clip",
         lambda y: dict(asset_id="a", src_in=0, src_out=10, track=2, record_frame=500, media="video")),
        ("remove_items DeleteClips raises", "delete", "raise", "remove_items",
         lambda y: dict(unique_ids=[y.uid("V1", 1), y.uid("A1", 1)], ripple=False)),
        ("remove_items DeleteClips returns False", "delete", "false", "remove_items",
         lambda y: dict(unique_ids=[y.uid("V1", 1), y.uid("A1", 1)], ripple=False)),
        ("trim placement returns nothing after delete", "append", "empty", "trim_item",
         lambda y: dict(unique_id=y.uid("V1", 1), new_start=55, new_end=95, method="replace_item")),
        ("move relink fails", "link", "false", "move_item",
         lambda y: dict(unique_id=y.uid("V1", 1), new_start=400, method="replace_item")),
        ("linked placement places only the video (postcondition)", "append", "drop_audio", "place_clip",
         lambda y: dict(asset_id="a", src_in=0, src_out=10, track=2, record_frame=500, media="both")),
        ("place_clip disturbs an untouched item (postcondition)", "append", "collateral", "place_clip",
         lambda y: dict(asset_id="a", src_in=0, src_out=10, track=2, record_frame=500, media="video")),
        ("trim disturbs an untouched item (postcondition)", "append", "collateral", "trim_item",
         lambda y: dict(unique_id=y.uid("V1", 1), new_start=55, new_end=95, method="replace_item")),
        ("trim places the wrong source range (postcondition)", "append", "src", "trim_item",
         lambda y: dict(unique_id=y.uid("V1", 1), new_start=55, new_end=95, method="replace_item")),
        ("ripple also moves an item before the removed range (postcondition)", "delete", "ripple_all", "remove_items",
         lambda y: dict(unique_ids=[y.uid("V1", 1), y.uid("A1", 1)], ripple=True)),
        ("property set reports success but is not applied (postcondition)", "prop", "ignore", "move_item",
         lambda y: (setattr(y.obj(y.uid("V1", 1)), "props", {"Pan": 0.0, "ZoomX": 2.0, "CropLeft": 0.0}),
                    dict(unique_id=y.uid("V1", 1), new_start=400, method="replace_item"))[1]),
        # Changed after the live run (W3-A L4 attempt 1): a False return alone is no longer a failure. The fault is now a
        # DIFFERING value the setter refuses and does not apply; the read-back must catch it.
        ("split: a differing property is refused and not applied (read-back)", "prop", "false", "split_item",
         lambda y: (y.obj(y.uid("V1", 1)).props.update(ZoomX=2.0), dict(unique_id=y.uid("V1", 1), at=70, method="replace_item"))[1]),
    ]
    for n, (label, key, val, op, kw) in enumerate(plans):
        y = Ctx("%s-%d" % (root, n))
        args = kw(y)
        F.FAULT[key] = val
        c, r = y.op(op, rid="f1", expected_revision=y.rev(), **args)
        F.FAULT.clear()
        ok = c == 500 and r.get("uncertain")
        pre = os.path.join(y.ns["STATE_DIR"], "pre", "f1.json")
        check("F8 %s -> needs_reconciliation, pre-snapshot kept" % label, ok and os.path.exists(pre)
              and y.ns["JRN"]["f1"]["state"] == "needs_reconciliation", (c, r))
        check("F8 %s -> further mutations blocked" % label, y.blocked(), "")
        c, rep = call(y.ns, "reconcile", request_id="rc1", project_id=y.pid, state_digest="inspect")
        check("F8 %s -> report lists the pre-snapshot" % label, c == 200 and "f1" in rep["report"]["pre_snapshots"], (c, rep))
        c, cl = call(y.ns, "reconcile", request_id="rc2", project_id=y.pid, state_digest=rep["report"]["state_digest"])
        c2, r2 = y.op("place_clip", expected_revision=y.rev(), asset_id="s", src_in=0, src_out=10, track=2,
                      record_frame=700, media="video")
        check("F8 %s -> fresh digest clears, automation resumes" % label, c == 200 and cl["cleared"] and c2 == 200, (c, cl, c2, r2))
        shutil.rmtree("%s-%d" % (root, n), ignore_errors=True)


# ---- F9 readback diff of external edits ---------------------------------------------------
@test
def f9_diff(root):
    x = Ctx(root)
    s0 = x.snap()
    d0 = readback.diff(s0, x.snap())
    check("F9 identical snapshots -> no change", not d0["any"] and not d0["revision_changed"], d0)
    tl = x.tl()
    a, b = x.obj(x.uid("V1", 0)), x.obj(x.uid("V1", 1))
    b.src_out = 40  # external trim of the tail
    a.start += 0
    aa = x.obj(x.uid("A1", 0))
    tl.DeleteClips([aa], False)  # external delete
    tl.tracks["video"][1].append(F.Item(tl, a.mpi, "video", 2, tl.s0 + 120, 0, 25))  # external add
    tl.locked[("audio", 2)] = True
    tl.settings["timelineResolutionWidth"] = "1280"
    d = readback.diff(s0, x.snap())
    bu = s0["item_unique_ids"]["V1"][1]
    check("F9 external trim named by id and field", bu in d["changed"] and set(d["changed"][bu]["fields"]) >= {"end", "source_end", "duration"},
          d["changed"].get(bu))
    check("F9 external delete and add", list(d["removed"]) == [s0["item_unique_ids"]["A1"][0]] and len(d["added"]) == 1
          and list(d["added"].values())[0]["track"] == "V2", (d["removed"].keys(), d["added"]))
    check("F9 track lock and setting change", d["tracks"].get("A2") == {"locked": [False, True]}
          and d["settings"] == {"timelineResolutionWidth": ["1920", "1280"]}, (d["tracks"], d["settings"]))
    check("F9 linked state change seen on the partner", s0["item_unique_ids"]["V1"][0] in d["changed"]
          and "linked" in d["changed"][s0["item_unique_ids"]["V1"][0]]["fields"], "")
    s1 = x.snap()
    b.start += 5  # external move (Resolve GUI move keeps the item)
    d = readback.diff(s1, x.snap())
    check("F9 external move named", bu in d["changed"] and set(d["changed"][bu]["fields"]) >= {"start", "end"}, d["changed"].get(bu))


# ---- F10 playhead ------------------------------------------------------------------------
@test
def f10_playhead(root):
    x = Ctx(root)
    rev = x.rev()
    c, r = call(x.ns, "set_playhead", project_id=x.pid, timeline="main", frame=40)
    check("F10 set_playhead round-trips", c == 200 and r["match"] and r["requested"] == "01:00:01:15" and r["revision_unchanged"], (c, r))
    c, r = call(x.ns, "get_playhead", project_id=x.pid, timeline="main")
    check("F10 get_playhead returns the frame", c == 200 and r["frame"] == 40, (c, r))
    c, r = call(x.ns, "set_playhead", project_id=x.pid, timeline="main", frame=101)
    check("F10 frame beyond the end 400", c == 400, (c, r))
    c, r = call(x.ns, "set_playhead", project_id=x.pid, timeline="main", frame=-1)
    check("F10 negative frame 400 (schema)", c == 400, (c, r))
    check("F10 playhead not part of the revision", x.rev() == rev, "")


def run_v21_on_v22():
    """exp 004's 30 v2.1 fault-injection tests, with the v2.2 bridge swapped in (and exp 004's fake)."""
    d4 = os.path.join(os.path.dirname(HERE), "004-real-footage")
    mine = sys.modules.pop("fake_resolve")  # exp 004's tests must get exp 004's fake, not this one
    sys.path.insert(0, d4)
    try:
        import test_corrections as T  # noqa: E402
    finally:
        sys.path.remove(d4)
        sys.modules["fake_resolve"] = mine
    src = BRIDGE

    def bridge4(root):
        T.F.P = T.F.PM()
        os.environ["CW_BRIDGE_ROOT"], os.environ["CW_BRIDGE_NO_MAIN"] = root, "1"
        ns = {"resolve": T.F.Res(), "__name__": "cw_bridge"}
        exec(compile(open(src).read(), "cw_bridge.py", "exec"), ns)
        for dd in (ns["MEDIA"], ns["STAGING"], ns["CANCEL"], ns["STATE_DIR"]):
            os.makedirs(dd, exist_ok=True)
        for nm in ("a.mp4", "b.mp4", "c.mp4"):
            open(os.path.join(ns["MEDIA"], nm), "wb").write(b"x")
        return ns
    T.bridge = bridge4
    for t in T.TESTS:
        T.run_test(t)
    return T.RESULTS


def main():
    out = None
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    for fn in TESTS:
        root = tempfile.mkdtemp(prefix="cw-w3a-")
        try:
            fn(root)
        except Exception:  # noqa: BLE001
            RESULTS.append({"test": fn.__name__, "pass": False, "detail": traceback.format_exc()[-1500:]})
        finally:
            shutil.rmtree(root, ignore_errors=True)
    v21 = run_v21_on_v22() if "--v21" in sys.argv else []
    for r in RESULTS + [dict(x, test="v2.1-on-v2.2 " + x["test"]) for x in v21]:
        print(("PASS " if r["pass"] else "FAIL ") + r["test"] + ("" if r["pass"] else "  :: %s" % (r["detail"],)))
    allr = RESULTS + v21
    n = sum(r["pass"] for r in allr)
    print("%d/%d passed (F: %d/%d, v2.1-on-v2.2: %d/%d)" % (n, len(allr), sum(r["pass"] for r in RESULTS), len(RESULTS),
                                                             sum(r["pass"] for r in v21), len(v21)))
    if out:
        json.dump({"fixture_tests_fake_resolve": RESULTS, "v21_on_v22": v21, "passed": n, "total": len(allr),
                   "note": "FAKE Resolve: bridge logic only, nothing about Resolve behaviour"}, open(out, "w"), indent=1, default=str)
    return 0 if n == len(allr) else 1


if __name__ == "__main__":
    sys.exit(main())
