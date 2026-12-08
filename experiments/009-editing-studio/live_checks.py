"""Pass conditions for the W3-B live criteria (docs/W3B_ACCEPTANCE.md L3, L4, L5, L7, L8, L9), as pure functions.

run_live.py gathers evidence; these functions decide. Each returns (passed, reasons). `reasons` lists every unmet condition,
so a failed attempt says why. tests/test_w3b_live_checks.py feeds them wrong outcomes that must not pass.
Snapshots are bridge snapshots ({"tracks": {key: {"items": [...]}}, "item_unique_ids": {key: [...]}}).
"""


def items_by_uid(snap):
    out = {}
    for key, tr in (snap.get("tracks") or {}).items():
        for uid, it in zip((snap.get("item_unique_ids") or {}).get(key, []), tr.get("items", [])):
            out[uid] = dict(it, track=key)
    return out


def spans(snap, key):
    return sorted((x["start"], x["end"]) for x in (snap.get("tracks") or {}).get(key, {}).get("items", []))


def _ok(reasons):
    return (not reasons), reasons


# ------------------------------------------------------------------------------------------------ L3
def judge_l3(bridge_snap, stored_snap, dom, frames, expect_v1=((0, 50), (50, 100))):
    """bridge_snap: read directly from the bridge (authoritative). stored_snap: what CW stored and draws from.
    dom: what the studio page displays: {"tracks": [keys in lane order], "items": [{uid, track, start, end}], "revision"}.
    frames: {fixture: (registry_frames, ffprobe_frames)}."""
    r = []
    if not bridge_snap or not bridge_snap.get("revision"):
        r.append("no authoritative bridge readback")
        return _ok(r)
    if stored_snap.get("revision") != bridge_snap["revision"]:
        r.append("CW's stored revision differs from Resolve's")
    want = {(u, it["track"], it["start"], it["end"]) for u, it in items_by_uid(bridge_snap).items()}
    shown = {(x["uid"], x["track"], int(x["start"]), int(x["end"])) for x in dom.get("items", [])}
    if not want:
        r.append("Resolve returned no items")
    if shown != want:
        r.append("displayed items differ from Resolve readback: missing %s, extra %s" % (sorted(want - shown), sorted(shown - want)))
    if len(dom.get("items", [])) != len(want):
        r.append("displayed item count differs (duplicates?)")
    lanes = [k for k in bridge_snap["tracks"] if k[0] in "VA"]
    if sorted(dom.get("tracks", [])) != sorted(lanes):
        r.append("displayed tracks %s differ from Resolve tracks %s" % (dom.get("tracks"), lanes))
    if dom.get("revision") != bridge_snap["revision"]:
        r.append("the page shows another revision")
    if spans(bridge_snap, "V1") != list(expect_v1) or spans(bridge_snap, "A1") != list(expect_v1):
        r.append("V1/A1 are not the built timeline %s" % (expect_v1,))
    by = items_by_uid(bridge_snap)
    for u, it in by.items():
        if it["track"] in ("V1", "A1") and len(it.get("linked", [])) != 1:
            r.append("%s %s is not linked to exactly one partner" % (it["track"], u))
    if not frames:
        r.append("no frame-count evidence")
    for k, (a, b) in (frames or {}).items():
        if a is None or b is None or abs(int(a) - int(b)) > 1:
            r.append("%s frames: registry %s vs ffprobe %s" % (k, a, b))
    return _ok(r)


# ------------------------------------------------------------------------------------------------ L4
def judge_revert(place_op, revert_op, rev_before, rev_after):
    r = []
    if (place_op or {}).get("status") != "done":
        r.append("placement not done")
    if (revert_op or {}).get("status") != "done":
        r.append("revert not done")
    chk = ((revert_op or {}).get("result") or {}).get("revert_check") or {}
    if chk.get("restored") is not True:
        r.append("bridge revert_check did not confirm restoration")
    if not rev_before or rev_after != rev_before:
        r.append("revision after revert differs from the revision before the placement")
    return _ok(r)


def judge_ripple(preflight_impact, op, snap_before, snap_after):
    """The ripple removal executed, its observed shifts equal the prediction for every item, and the shifts the
    snapshots show on OTHER tracks equal the confirmed cross-track impact."""
    r = []
    if (op or {}).get("status") != "done":
        r.append("ripple removal not done")
    res = (op or {}).get("result") or {}
    chk = res.get("ripple_check") or {}
    if chk.get("matches_prediction") is not True:
        r.append("observed shift does not match the prediction")
    conf = ((op or {}).get("confirmation") or {}).get("ripple") or {}
    if not preflight_impact or conf.get("digest") != preflight_impact.get("digest"):
        r.append("executed without the confirmation bound to the shown impact")
    if not (preflight_impact or {}).get("other_tracks_shifted"):
        r.append("no cross-track impact was exercised")
    b, a = items_by_uid(snap_before or {}), items_by_uid(snap_after or {})
    for x in (preflight_impact or {}).get("shifts", []):
        u = x.get("unique_id")
        if u is None or u not in a:
            r.append("predicted item %s missing after the removal" % (u,))
        elif a[u]["start"] != x["to"]:
            r.append("%s %s at %s, predicted %s" % (x.get("track"), u, a[u]["start"], x["to"]))
    moved = {u for u in a if u in b and a[u]["start"] != b[u]["start"]}
    predicted = {x.get("unique_id") for x in (preflight_impact or {}).get("shifts", [])}
    if moved - predicted:
        r.append("items moved that were not predicted: %s" % sorted(moved - predicted))
    return _ok(r)


def judge_replacement(disclosure, op, snap_before, snap_after, expect_spans=None):
    """An approved replacement: old link group gone, new ids present, every new video item linked to an audio item with
    the same span (linked A/V preserved), and (if given) the expected spans on the group's tracks."""
    r = []
    if not (disclosure or {}).get("eligible"):
        r.append("not eligible")
    if (op or {}).get("status") != "done":
        r.append("replacement not done")
    ids = ((op or {}).get("result") or {}).get("identity_changed") or {}
    old, new = set(ids.get("old") or []), set(ids.get("new") or [])
    group = {g.get("unique_id") for g in (disclosure or {}).get("group", [])}
    if not old or old != group:
        r.append("replaced ids %s are not the disclosed link group %s" % (sorted(old), sorted(group)))
    b, a = items_by_uid(snap_before or {}), items_by_uid(snap_after or {})
    if old & set(a):
        r.append("old ids still present: %s" % sorted(old & set(a)))
    if not new or not new <= set(a):
        r.append("new ids missing from readback")
    if new & set(b):
        r.append("new ids existed before")
    vids = sorted(u for u in new if u in a and a[u]["track"].startswith("V"))
    auds = sorted(u for u in new if u in a and a[u]["track"].startswith("A"))
    had_audio = any(b[u]["track"].startswith("A") for u in old if u in b)
    if had_audio:
        # founder live brief: actual reciprocal link IDENTITIES, not matching spans or link counts. Each new video item
        # is linked to exactly one item, a NEW audio item with its span, and that audio item links back to it alone.
        used = set()
        for v in vids:
            pv = partners(snap_after or {}, v)
            mates = [x for x in auds if a[x]["start"] == a[v]["start"] and a[x]["end"] == a[v]["end"]]
            if len(pv) != 1 or not pv <= set(auds):
                r.append("video %s is linked to %s, not to exactly one new audio item" % (v, sorted(pv)))
                continue
            (m,) = pv
            if m not in mates:
                r.append("video %s is linked to %s, whose span differs" % (v, m))
            if partners(snap_after or {}, m) != {v}:
                r.append("audio %s does not link back to %s alone (links %s)" % (m, v, sorted(partners(snap_after or {}, m))))
            if m in used:
                r.append("audio %s is linked to more than one new video item" % m)
            used.add(m)
        if set(auds) - used:
            r.append("new audio items without a video partner: %s" % sorted(set(auds) - used))
    for key, want in (expect_spans or {}).items():
        if spans(snap_after or {}, key) != sorted(want):
            r.append("%s spans %s, expected %s" % (key, spans(snap_after or {}, key), sorted(want)))
    return _ok(r)


# ------------------------------------------------------------------------------------------------ L5
def partners(snap, uid):
    """Unique ids of the items linked to `uid` (the snapshot records links as "<track>@<start>")."""
    by = items_by_uid(snap)
    it = by.get(uid) or {}
    out = set()
    for ref in it.get("linked", []):
        key, _, start = ref.partition("@")
        out |= {u for u, x in by.items() if x["track"] == key and str(x["start"]) == start}
    return out


def judge_l5_detection(pre_snap, post_snap, diff, trim_uid, marker_uid, trim_range=(5, 20)):
    """Both founder GUI edits are detected, attributed to the right items and fields, and nothing else changed.
    pre_snap: before the edit. trim_uid: first V1 item (its END trimmed by trim_range frames); its linked audio may trim
    with it. marker_uid: the V1 item that gets a clip marker. diff: CW's refresh diff."""
    r = []
    pre_items = items_by_uid(pre_snap or {})
    post = items_by_uid(post_snap or {})
    ch = (diff or {}).get("changed") or {}
    if trim_uid not in pre_items or trim_uid not in post:
        r.append("trimmed item not found by its unique id (a GUI trim must not replace it)")
    else:
        p0, p1 = pre_items[trim_uid], post[trim_uid]
        cut = p0["end"] - p1["end"]
        if p1["start"] != p0["start"] or not (trim_range[0] <= cut <= trim_range[1]):
            r.append("item %s not end-trimmed by %s-%s frames (start %s->%s, end %s->%s)" % (
                trim_uid, trim_range[0], trim_range[1], p0["start"], p1["start"], p0["end"], p1["end"]))
        if p0.get("source_end") is not None and p0["source_end"] - p1.get("source_end", p0["source_end"]) != cut:
            r.append("source end did not move with the trim")
        f = (ch.get(trim_uid) or {}).get("fields", {})
        if "end" not in f:
            r.append("diff does not name the trimmed item's end")
    if marker_uid not in pre_items or marker_uid not in post:
        r.append("marked item not found by its unique id")
    else:
        if pre_items[marker_uid].get("markers"):
            r.append("marked item already had markers")
        if not post[marker_uid].get("markers"):
            r.append("no clip marker read back on %s" % marker_uid)
        if "markers" not in (ch.get(marker_uid) or {}).get("fields", {}):
            r.append("diff does not name the marker change")
    allowed = {trim_uid, marker_uid}
    # The trim's linked audio may follow the trim: only its end-side fields, by the same number of frames.
    for u in partners(pre_snap or {}, trim_uid):
        f = (ch.get(u) or {}).get("fields", {})
        if u not in ch:
            continue
        if (set(f) <= {"end", "duration", "right_offset", "source_end"} and u in post and u in pre_items
                and trim_uid in post and trim_uid in pre_items and post[u]["start"] == pre_items[u]["start"]
                and pre_items[u]["end"] - post[u]["end"] == pre_items[trim_uid]["end"] - post[trim_uid]["end"]):
            allowed.add(u)
    # Resolve 21 copies a clip marker added on a linked video item to its linked audio item (observed live, W3-B run 2,
    # L5a attempt 1). That copy is part of the same founder edit only if the partner's ONLY change is the markers field
    # and its markers equal the marked item's markers. Any other change on it stays unexpected.
    for u in partners(pre_snap or {}, marker_uid):
        f = (ch.get(u) or {}).get("fields", {})
        if (u in ch and set(f) == {"markers"} and u in post and marker_uid in post
                and post[u].get("markers") == post[marker_uid].get("markers") and not (pre_items.get(u) or {}).get("markers")):
            allowed.add(u)
    others = sorted(u for u in ch if u not in allowed)
    if others:
        r.append("unexpected changes on %s" % others)
    if (diff or {}).get("added") or (diff or {}).get("removed"):
        r.append("items were added or removed")
    return _ok(r)


def judge_unchanged(before_items, after_items, must_include):
    r = []
    if not before_items or not set(must_include) <= set(before_items):
        r.append("the human-edited items are not in the comparison")
    for u, x in (before_items or {}).items():
        if after_items.get(u) != x:
            r.append("%s changed" % u)
    return _ok(r)


# ------------------------------------------------------------------------------------------------ L7
def judge_cancel(cancel_answer, op, deliverables_for_op, files_before, files_after):
    """The cancellation request was accepted while the render ran, the render stopped BECAUSE of it (the bridge saw the
    cancel file), the op is `cancelled` (not failed for another reason) and nothing was published."""
    r = []
    st, body = cancel_answer if isinstance(cancel_answer, (list, tuple)) else (None, None)
    if st != 200 or not (body or {}).get("cancel_requested"):
        r.append("the cancel request was not accepted while the render was in progress")
    if (op or {}).get("status") != "cancelled":
        r.append("render ended as %r, not cancelled" % (op or {}).get("status"))
    if ((op or {}).get("result") or {}).get("stop_reason") != "cancel_file":
        r.append("the bridge did not stop the render because of the cancel request (stop_reason %r)" %
                 ((op or {}).get("result") or {}).get("stop_reason"))
    if deliverables_for_op:
        r.append("a deliverable was published")
    if set(files_after or ()) - set(files_before or ()):
        r.append("new files in the deliverable folder: %s" % sorted(set(files_after) - set(files_before)))
    return _ok(r)


# ------------------------------------------------------------------------------------------------ L8
def proc_running(stat):
    """Classify `ps -o stat=` output. Empty = no such process. 'Z' = a zombie: the process has exited and only its
    process-table entry remains until the parent (Resolve) reaps it, so it runs no code. W3-B run 2, L8a attempt 1."""
    stat = (stat or "").strip()
    return bool(stat) and not stat.startswith("Z")


def judge_pid_gone(pid, alive_after, bridge_json_left):
    r = []
    if not isinstance(pid, int) or pid <= 1:
        r.append("no bridge pid was known before the stop")
    if alive_after:
        r.append("bridge process still alive")
    if bridge_json_left:
        r.append("bridge.json left behind")
    return _ok(r)


# ------------------------------------------------------------------------------------------------ L9
def judge_still_export(status, png_bytes, size, revision_before, revision_after):
    """Export only: a PNG of the timeline size was produced and nothing changed. Says nothing about content."""
    r = []
    if status != 200 or not png_bytes:
        r.append("no still exported")
    elif png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        r.append("not a PNG")
    if size is None or tuple(size[:2]) != (1920, 1080):
        r.append("still size %s, timeline 1920x1080" % (size,))
    if not revision_before or revision_before != revision_after:
        r.append("timeline revision changed")
    return _ok(r)


def judge_still_identity(errors, expected_frame):
    """Frame identity: of the candidate source frames, the expected one is the closest to the still, by a margin.
    errors: {frame_number: mean absolute difference}. Says nothing about colour fidelity (founder comparison)."""
    r = []
    if not errors or expected_frame not in errors:
        r.append("no comparison for the expected frame")
        return _ok(r)
    best = min(errors, key=errors.get)
    if best != expected_frame:
        r.append("closest source frame is %s, expected %s" % (best, expected_frame))
    others = sorted(v for k, v in errors.items() if k != expected_frame)
    if not others or others[0] <= errors[expected_frame] * 1.5:
        r.append("the expected frame is not clearly closer than its neighbours")
    return _ok(r)


def judge_founder_still(verdict, expected_tc):
    """The founder put Resolve's viewer on the EXACT expected timecode (typed as Resolve shows it) and confirmed that the
    exported still depicts that frame. A different timecode fails even when the images look alike."""
    r = []
    v = verdict or {}
    if v.get("by") != "founder":
        r.append("no founder comparison recorded")
    if not expected_tc:
        r.append("no expected timecode recorded by phase1")
    if (v.get("frame_seen") or "").strip().replace(";", ":") != (expected_tc or "-"):
        r.append("viewer timecode %r is not the expected %r" % (v.get("frame_seen"), expected_tc))
    if v.get("matches_viewer") is not True:
        r.append("founder did not confirm the still depicts the viewer's frame")
    return _ok(r)
