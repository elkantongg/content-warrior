"""Readback of external (human) Resolve edits: a pure diff of two bridge v2.2 snapshots. Standard library only.

Items are matched by Resolve unique id (recorded by the bridge outside the revision). A replaced item (trim/move/split by
the bridge, or a GUI edit that Resolve implements as a new item) appears as removed + added. The diff only sees what the
snapshot covers; grades, effects, retime, audio levels and transitions are invisible to it (see W3A_ACCEPTANCE.md).
"""


def items_by_uid(snap):
    out = {}
    for key, tr in snap["tracks"].items():
        for uid, d in zip(snap.get("item_unique_ids", {}).get(key, []), tr["items"]):
            out[uid] = d
    return out


def diff(before, after):
    b, a = items_by_uid(before), items_by_uid(after)
    changed = {}
    for u in sorted(set(b) & set(a)):
        fields = sorted(k for k in set(b[u]) | set(a[u]) if b[u].get(k) != a[u].get(k))
        if fields:
            changed[u] = {"name": a[u].get("name"), "track": a[u].get("track"),
                          "fields": {k: [b[u].get(k), a[u].get(k)] for k in fields}}
    tracks = {}
    for k in sorted(set(before["tracks"]) | set(after["tracks"])):
        tb, ta = before["tracks"].get(k), after["tracks"].get(k)
        if tb is None or ta is None:
            tracks[k] = "added" if tb is None else "removed"
            continue
        f = {x: [tb.get(x), ta.get(x)] for x in ("name", "enabled", "locked") if tb.get(x) != ta.get(x)}
        if f:
            tracks[k] = f
    settings = {k: [before["settings"].get(k), after["settings"].get(k)]
                for k in sorted(set(before["settings"]) | set(after["settings"]))
                if before["settings"].get(k) != after["settings"].get(k)}
    out = {"added": {u: a[u] for u in sorted(set(a) - set(b))},
           "removed": {u: b[u] for u in sorted(set(b) - set(a))},
           "changed": changed, "tracks": tracks, "settings": settings,
           "markers_changed": before.get("markers") != after.get("markers"),
           "length": [before.get("length"), after.get("length")]}
    out["any"] = bool(out["added"] or out["removed"] or changed or tracks or settings or out["markers_changed"]
                      or before.get("length") != after.get("length"))
    out["revision_changed"] = before.get("revision") != after.get("revision")
    return out
