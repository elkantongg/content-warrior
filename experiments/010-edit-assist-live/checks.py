"""Pass conditions for the W3-C live criteria LC1-LC9 (docs/W3C_ACCEPTANCE.md), as pure functions.

run_live.py gathers evidence; these decide. Each returns (passed, reasons); `reasons` lists every unmet condition.
tests/test_w3c_live_checks.py feeds them wrong outcomes that must not pass. Snapshots are bridge snapshots.
"""


def items_by_uid(snap):
    out = {}
    for key, tr in (snap.get("tracks") or {}).items():
        for uid, it in zip((snap.get("item_unique_ids") or {}).get(key, []), tr.get("items", [])):
            out[uid] = dict(it, track=key)
    return out


def _ok(r):
    return (not r), r


def judge_package(req, live_snap, forbidden):
    """LC1: the package revision is Resolve's live revision; no file name, path or clip name appears in it."""
    r = []
    pkg = (req or {}).get("package") or ""
    if not live_snap or req.get("revision") != live_snap.get("revision"):
        r.append("request revision %s is not the live revision %s" % ((req or {}).get("revision"), (live_snap or {}).get("revision")))
    if (live_snap or {}).get("revision", "<none>") not in pkg:
        r.append("the live revision is not in the package")
    leaks = sorted({f for f in forbidden if f and f in pkg})
    if leaks:
        r.append("package contains %s" % leaks)
    if not pkg:
        r.append("empty package")
    return _ok(r)


def judge_executed(prop, journal_new, expect_journal=1):
    """The proposal executed through exactly one new bridge journal entry (its own request id), and verification passed."""
    r = []
    if (prop or {}).get("status") != "executed":
        r.append("status %s, not executed" % (prop or {}).get("status"))
    ver = (prop or {}).get("verification") or {}
    if ver.get("passed") is not True:
        r.append("verification did not pass: %s" % ver.get("problems"))
    if len(journal_new) != expect_journal:
        r.append("%d new journal entries, expected %d" % (len(journal_new), expect_journal))
    if expect_journal and (prop or {}).get("exec_request_id") not in journal_new:
        r.append("the journal entry is not this proposal's request id")
    for k, j in journal_new.items():
        if j.get("state") != "done":
            r.append("journal %s state %s" % (k, j.get("state")))
    return _ok(r)


def judge_others_unchanged(before, after, removed, shifts=None):
    """Every item not removed is still there with every observed field equal, except start/end moved by `shifts`
    ({uid: delta}) and its `linked` positions (which follow partners that moved)."""
    r = []
    b, a = items_by_uid(before or {}), items_by_uid(after or {})
    shifts = shifts or {}
    for u in removed:
        if u in a:
            r.append("removed item %s still present" % u)
    for u, x in b.items():
        if u in removed:
            continue
        if u not in a:
            r.append("item %s disappeared" % u)
            continue
        y, d = a[u], shifts.get(u, 0)
        for k in sorted(set(x) | set(y)):
            if k == "linked":
                continue
            want = x.get(k) - d if k in ("start", "end") and isinstance(x.get(k), int) else x.get(k)
            if y.get(k) != want:
                r.append("%s %s: %r, expected %r" % (u, k, y.get(k), want))
    new = set(a) - set(b)
    if new:
        r.append("unexpected new items %s" % sorted(new))
    return _ok(r)


def judge_ripple_live(impact, prop, before, after):
    """LC3: approval needed the digest; the executed shift equals the confirmed prediction on every track."""
    r = []
    if not (impact or {}).get("shifts") or not impact.get("other_tracks_shifted"):
        r.append("no cross-track shift was predicted (nothing exercised)")
    if (((prop or {}).get("approval") or {}).get("confirm") or {}).get("ripple") != (impact or {}).get("digest"):
        r.append("approval is not bound to the shown impact digest")
    shifts = {x["unique_id"]: x["from"] - x["to"] for x in (impact or {}).get("shifts", [])}
    ok, why = judge_others_unchanged(before, after, set((impact or {}).get("removed", [])), shifts)
    return _ok(r + why)


def judge_replacement_live(disc, prop, before, after):
    """LC4: the disclosed group was replaced by exactly the disclosed pieces (span, source range), on the same tracks,
    with reciprocal A/V links; everything else unchanged."""
    r = []
    if not (disc or {}).get("eligible"):
        r.append("disclosure not eligible")
    if (((prop or {}).get("approval") or {}).get("confirm") or {}).get("replacement") != (disc or {}).get("digest"):
        r.append("approval is not bound to the disclosure digest")
    b, a = items_by_uid(before or {}), items_by_uid(after or {})
    group = {g["unique_id"]: g["track"] for g in (disc or {}).get("group", [])}
    new = {u: x for u, x in a.items() if u not in b}
    for u, t in group.items():
        want = sorted((p["start"], p["start"] + p["src_out"] - p["src_in"], p["src_in"]) for p in disc["pieces"])
        got = sorted((x["start"], x["end"], x["source_start"]) for x in new.values() if x["track"] == t)
        if got != want:
            r.append("%s new pieces %s, disclosed %s" % (t, got, want))
    if len(new) != len(group) * len((disc or {}).get("pieces", [])):
        r.append("%d new items, expected %d" % (len(new), len(group) * len((disc or {}).get("pieces", []))))
    pos = {"%s@%s" % (x["track"], x["start"]): u for u, x in new.items()}
    for u, x in new.items():
        ln = x.get("linked")
        if not isinstance(ln, list) or len(ln) != 1 or ln[0] not in pos:
            r.append("new item %s links %r, not exactly one new partner" % (u, ln))
            continue
        m = new[pos[ln[0]]]
        if m.get("linked") != ["%s@%s" % (x["track"], x["start"])]:
            r.append("partner of %s does not link back to it alone" % u)
    ok, why = judge_others_unchanged(before, _drop(after, set(new)), set(group))
    return _ok(r + why)


def _drop(snap, uids):
    """A copy of snap without the items in uids (so the unchanged check ignores the new pieces)."""
    if not snap:
        return {}
    tracks, ids = {}, {}
    for k, tr in snap["tracks"].items():
        keep = [(u, it) for u, it in zip(snap["item_unique_ids"].get(k, []), tr["items"]) if u not in uids]
        tracks[k] = dict(tr, items=[it for _, it in keep])
        ids[k] = [u for u, _ in keep]
    return dict(snap, tracks=tracks, item_unique_ids=ids)


def judge_refused_nothing_changed(status, answer, journal_before, journal_after, rev_before, rev_after, need=None):
    """A refusal (409) that sent nothing: the journal is unchanged and Resolve's live revision did not move."""
    r = []
    if status != 409:
        r.append("status %s, expected a 409 refusal" % status)
    if need and not need(answer or {}):
        r.append("refusal does not show the expected reason: %s" % str(answer)[:300])
    if journal_before != journal_after:
        r.append("bridge journal changed")
    if not rev_before or rev_before != rev_after:
        r.append("live revision changed (%s -> %s)" % (rev_before, rev_after))
    return _ok(r)


def judge_preservation(before, after, allowed_new):
    """Existing records unchanged (same keys, same hashes); new keys only where allowed (a predicate per section)."""
    r = []
    for sec, b in before.items():
        a = after.get(sec, {})
        for k, h in b.items():
            if k not in a:
                r.append("%s: %s disappeared" % (sec, k))
            elif a[k] != h:
                r.append("%s: %s changed" % (sec, k))
        extra = sorted(set(a) - set(b))
        bad = [k for k in extra if not allowed_new.get(sec, lambda k: False)(k)]
        if bad:
            r.append("%s: unexpected new %s" % (sec, bad))
    return _ok(r)
