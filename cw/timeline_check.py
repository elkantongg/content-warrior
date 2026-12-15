"""F4-A plan-to-timeline check (docs/F4A_ACCEPTANCE.md N15-N20): compares the plan with what Resolve's timeline actually holds.

The actual side is the snapshot the existing bridge returned (edit_snapshots, the studio's evidence). The expected side is the
plan's shots with the range each one was assembled from, or is linked to now. `compare` is pure. Nothing here changes a timeline,
a plan, a link or a lock, and no timeline is stored: a report is recomputed from the records every time it is asked for.

A discrepancy is a difference between two records. It is not a verdict about the edit: most manual changes are intended, and the
founder can mark one as such. The only bridge operation used is the studio's own `snapshot` read (`Editing.refresh`), on request.
"""
import json
from fractions import Fraction

from .editing import Invalid, content_hash, digest, view_text
from .production import DELIVERABLES, DURATION_TOLERANCE_S, FORMATS, Production, _aspect, _note
from .store import Conflict, now

LIMIT = 200  # discrepancies, unknowns and notes listed per report; a cut is disclosed
NOTE = ("A difference is not an error: it shows where the timeline and the plan no longer say the same. Clips are matched to shots by "
        "source file and overlapping frames, so a match is inferred. Nothing was changed in Resolve or in the plan.")
NOT_COMPARED = ("the words and look of titles", "audio levels and audio-only edits", "transitions", "effects and Fusion work", "speed changes",
                "grades", "position, scale and crop")  # F4-B.0 K9: a change here is not reported, so silence proves nothing


def whole(v):
    """A whole number Resolve reported, or None. Text (including bridge '<error ...>' markers) is never interpreted."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v):
        return None
    return int(v)


def number(v):
    try:
        f = Fraction(str(v).strip())
        return f if f > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def union(ranges):
    out = []
    for a, b in sorted(ranges):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def in_order(seq):
    """Positions of one longest increasing run of `seq`: everything else has moved."""
    best = []
    for i, x in enumerate(seq):
        prev = max((b for b in best if seq[b[-1]] < x), key=len, default=[])
        best.append(prev + [i])
    return set(max(best, key=len, default=[]))


def picture_items(snap):
    out = []
    for key, tr in (snap.get("tracks") or {}).items():
        if not key.startswith("V"):
            continue
        ids = (snap.get("item_unique_ids") or {}).get(key, [])
        for n, d in enumerate(tr.get("items") or []):
            on = False if d.get("enabled") is False or tr.get("enabled") is False else True if d.get("enabled") is True and tr.get("enabled") is True else None
            out.append({"uid": ids[n] if n < len(ids) else None, "name": str(d.get("name")), "track": key, "start": whole(d.get("start")),
                        "end": whole(d.get("end")), "src_in": whole(d.get("source_start")), "src_out": whole(d.get("source_end")),
                        "asset_id": d.get("asset_id") if isinstance(d.get("asset_id"), str) else None, "enabled": on,
                        # media Content Warrior cannot identify; a title has no media at all (the bridge then returns mpi_uid null)
                        "foreign": d.get("asset_id") is None and d.get("mpi_uid") is not None,
                        "shot_id": None, "ambiguous": False, "range_known": True})
    return sorted(out, key=lambda i: (i["start"] is None, i["start"] or 0, i["track"]))


def assign(items, expected):
    """N16: each item goes to the shot whose expected range it overlaps most; equal candidates are shared out in order.
    F4-B.0 K5: ambiguous when candidates are equal, or when no shot fits exactly and more than one overlaps."""
    ties = {}
    for it in items:
        cand = [e for e in expected if e["segment"] and it["asset_id"] and e["segment"]["asset_id"] == it["asset_id"]]
        if not cand:
            continue
        if it["src_in"] is None or it["src_out"] is None:
            it["range_known"] = False
            if len(cand) == 1:
                it["shot_id"] = cand[0]["shot_id"]
            continue
        score = [(min(it["src_out"], e["segment"]["src_out"]) - max(it["src_in"], e["segment"]["src_in"]), e["shot_id"]) for e in cand]
        top = max(x for x, _ in score)
        if top <= 0:
            continue
        best = tuple(s for x, s in score if x == top)
        if len(best) == 1:
            it["shot_id"] = best[0]
            seg = next(e["segment"] for e in cand if e["shot_id"] == best[0])
            exact = max(abs(it["src_in"] - seg["src_in"]), abs(it["src_out"] - seg["src_out"])) <= 1
            it["ambiguous"] = not exact and sum(x > 0 for x, _ in score) > 1
        else:
            ties.setdefault(best, []).append(it)
    for shots, its in ties.items():
        for n, it in enumerate(its):
            it["shot_id"], it["ambiguous"] = shots[min(n, len(shots) - 1)], True


def pieces(mine):
    """F4-B.0 K6: how the pieces of one shot lie in its source: ([first, last] ranges, frames skipped, frames used twice, in source order)."""
    runs = [[i["src_in"], i["src_out"]] for i in sorted(mine, key=lambda i: (i["start"] is None, i["start"] or 0))]
    skipped = repeated = 0
    end = None
    for a, b in sorted(runs):
        if end is not None:
            skipped, repeated = skipped + (a - end if a - end > 1 else 0), repeated + (min(b, end) - a if min(b, end) - a > 1 else 0)
        end = b if end is None else max(end, b)
    return runs, skipped, repeated, all(x[0] <= y[0] for x, y in zip(runs, runs[1:]))


def compare(expected, outputs, snap):
    """expected: plan shots in plan order ({shot_id, subject, duration_s, in_plan, segment|None, basis}); outputs: the plan's video
    outputs. Returns facts only."""
    fps, length = number((snap.get("settings") or {}).get("timelineFrameRate")), whole(snap.get("length"))
    items = picture_items(snap)
    assign(items, expected)
    diffs, unknown, notes, shots = [], [], [], []
    unsure = {i["shot_id"] for i in items if i["ambiguous"]}
    foreign = sum(i["foreign"] for i in items)

    def diff(kind, text, shot=None, planned=None, found=None, which=None):
        facts = {"kind": kind, "shot_id": shot, "planned": planned, "found": found}
        if which is not None:  # F4-B.1R TI5: where the fact is only a count, the clips that were counted belong to it
            facts["which"] = sorted([i["track"], i["asset_id"], i["src_in"], i["src_out"]] for i in which)
        sure = shot not in unsure
        diffs.append(dict(facts, text=text if sure else text + " Which shot this clip belongs to is uncertain.", uncertain=not sure, digest=digest(facts)))

    def unk(what, text, shot=None):
        unknown.append({"what": what, "shot_id": shot, "text": text})

    if fps is None:
        unk("timeline_rate", "Resolve did not return the timeline's frame rate, so no duration can be compared.")
    present = []
    for e in expected:
        sid, seg, name = e["shot_id"], e["segment"], e["subject"] or e["shot_id"]
        mine = [i for i in items if i["shot_id"] == sid]
        row = {"shot_id": sid, "subject": e["subject"], "planned_s": e["duration_s"], "actual_s": None, "on_timeline": len(mine),
               "expected_from": e["basis"], "ambiguous": sid in unsure, "in_plan": e["in_plan"], "trace": "found", "result": "matches"}
        if not e["in_plan"]:
            if mine:
                diff("shot_not_in_plan", "%s is on the timeline but is no longer in the plan." % name, sid, None, len(mine), mine)
            continue
        shots.append(row)
        d0, u0 = len(diffs), len(unknown)
        if not seg:
            row["trace"] = "untraceable"
            unk("not_traceable", "%s has no footage linked, so it cannot be looked for on the timeline. This does not say that it is missing." % name, sid)
        elif not mine:
            same = [i for i in items if i["asset_id"] == seg["asset_id"] and (i["shot_id"] is None)]
            row["trace"] = "missing"
            if foreign:
                row["trace"] = "untraceable"
                unk("missing_shot", "%s was not found, but the timeline has %d clip%s of media that Content Warrior did not import and cannot identify." %
                    (name, foreign, "" if foreign == 1 else "s"), sid)
            elif any(not i["range_known"] for i in same):
                row["trace"] = "untraceable"
                unk("missing_shot", "%s may be on the timeline: a clip of its file is there, but Resolve did not return its frames." % name, sid)
            else:
                diff("missing_shot", "%s is planned but none of its linked frames are on the timeline%s." %
                     (name, " (other frames of the same file are)" if same else " of its own: another shot uses the same frames" if any(
                         i["ambiguous"] and i["asset_id"] == seg["asset_id"] for i in items) else ""), sid, seg, None)
        else:
            if row["ambiguous"]:
                unk("ambiguous_match", "A clip on the timeline fits %s and another shot. The records cannot show which one it is; the best or next fit was used." % name, sid)
            live = [i for i in mine if i["enabled"] is not False]
            off = len(mine) - len(live)
            if off:
                diff("disabled_item", "%s: %d of %d clips disabled (clip or track), so not shown." % (name, off, len(mine)), sid, 0, off, [i for i in mine if i["enabled"] is False])
            if any(i["enabled"] is None for i in mine):
                unk("enabled", "Resolve did not say whether a clip of %s is enabled." % name, sid)
            if any(i["start"] is None or i["end"] is None for i in live):
                unk("position", "Resolve did not return where a clip of %s starts or ends." % name, sid)
            else:
                if live:
                    present.append((min(i["start"] for i in live), sid, name))
                frames = sum(b - a for a, b in union([i["start"], i["end"]] for i in live))
                if fps:
                    row["actual_s"] = round(float(frames / fps), 4)
                    if e["duration_s"] is None:
                        unk("planned_duration", "%s has no planned duration to compare." % name, sid)
                    elif live and abs(Fraction(str(e["duration_s"])) - frames / fps) > 1 / fps:
                        diff("shorter" if frames / fps < Fraction(str(e["duration_s"])) else "longer", "%s is %.2f s on the timeline; the plan says %.2f s."
                             % (name, row["actual_s"], e["duration_s"]), sid, e["duration_s"], row["actual_s"])
            if any(not i["range_known"] for i in mine):
                unk("source_range", "Resolve did not return the source frames of a clip of %s." % name, sid)
            else:
                got = [min(i["src_in"] for i in mine), max(i["src_out"] for i in mine)]
                want = [seg["src_in"], seg["src_out"]]
                if max(abs(got[0] - want[0]), abs(got[1] - want[1])) > 1:
                    diff("source_range", "%s uses source frames %d–%d; %s frames %d–%d." % (name, *got, {"assembly": "it was assembled from",
                         "link": "its link says"}[e["basis"]], *want), sid, want, got)
                runs, skipped, repeated, ordered = pieces(mine)
                if skipped:
                    diff("source_gap", "%s leaves out %d source frames between its pieces." % (name, skipped), sid, want, runs)
                if repeated:
                    diff("source_repeated", "%s uses %d source frames more than once." % (name, repeated), sid, want, runs)
                at = [i["start"] for i in mine]
                between = [] if None in at else [i for i in items if i["shot_id"] not in (None, sid) and i["start"] is not None and min(at) < i["start"] < max(at)
                                                 and i["track"] in {m["track"] for m in mine}]
                if len(mine) > 1 and (not ordered or between):
                    diff("pieces_rearranged", "The pieces of %s are %s." % (name, "in another order than in the source" if not ordered else
                         "separated by another shot"), sid, want, runs)
        row["result"] = "differs" if len(diffs) > d0 else "unknown" if len(unknown) > u0 else "matches"
    # order
    plan_pos = {e["shot_id"]: n for n, e in enumerate(expected)}
    present.sort(key=lambda x: (x[0], plan_pos[x[1]]))
    seq = [plan_pos[s] for _, s, _ in present]
    keep = in_order(seq)
    if len(keep) < len(seq):
        planned = [s for _, s, _ in sorted(present, key=lambda x: plan_pos[x[1]])]
        diff("order", "The shots are in a different order from the plan. Moved: %s." % ", ".join(present[n][2] for n in range(len(seq)) if n not in keep),
             None, planned, [s for _, s, _ in present])
    # items no shot accounts for
    for i in items:
        if i["shot_id"]:
            continue
        where = {"name": i["name"], "track": i["track"], "start": i["start"], "end": i["end"]}
        at = "%s at %s" % (i["track"], "frames %d–%d" % (i["start"], i["end"]) if None not in (i["start"], i["end"]) else "an unreported position")
        if i["asset_id"] is None:
            diff("unassigned_item", "“%s” (%s) is not footage Content Warrior imported: a title, a generator or a clip added in Resolve." % (i["name"], at),
                 None, None, where)
        elif not i["range_known"] and any(e["segment"] and e["segment"]["asset_id"] == i["asset_id"] for e in expected):
            unk("item", "“%s” (%s) could belong to more than one shot: Resolve did not return its source frames." % (i["name"], at))
        else:
            diff("extra_item", "“%s” (%s) matches no planned shot." % (i["name"], at), None, None,
                 dict(where, asset_id=i["asset_id"], src_in=i["src_in"], src_out=i["src_out"]))
    # empty picture and layers
    shown = [i for i in items if i["enabled"] is not False]
    if length is None or any(i["start"] is None or i["end"] is None or i["enabled"] is None for i in items):
        unk("gaps", "Gaps and layers were not checked: Resolve did not return every position or enabled state.")
    else:
        cur, ends = 0, union([i["start"], i["end"]] for i in shown) + [[length, length]]
        for a, b in ends:
            if a > cur:
                diff("gap", "No picture from frame %d to %d%s." % (cur, a, " (%.2f s)" % ((a - cur) / fps) if fps else ""), None, None, [cur, a])
            cur = max(cur, b)
        pairs = [(x, y) for n, x in enumerate(shown[:500]) for y in shown[n + 1:500] if x["track"] != y["track"] and x["start"] < y["end"] and y["start"] < x["end"]]
        for x, y in pairs[:LIMIT]:
            r = [max(x["start"], y["start"]), min(x["end"], y["end"])]
            diff("layered", "“%s” (%s) and “%s” (%s) overlap at frames %d–%d." % (x["name"], x["track"], y["name"], y["track"], *r), None, None,
                 {"tracks": [x["track"], y["track"]], "names": [x["name"], y["name"]], "frames": r})
    # output shape and total length
    st = snap.get("settings") or {}
    w, hh = number(st.get("timelineResolutionWidth")), number(st.get("timelineResolutionHeight"))
    size = [int(w), int(hh)] if w and hh and w.denominator == hh.denominator == 1 else None
    canvas = {"found": size, "aspect": _aspect(*size) if size else None, "outputs": []}
    declared = [d for d in outputs if d.get("aspect")]
    if not size:
        unk("resolution", "Resolve did not return the timeline's resolution.")
    elif not declared:
        unk("planned_output", "The plan declares no video output shape to compare with.")
    else:
        for d in declared:
            f = FORMATS.get(d["key"])
            ok = size == [f["width"], f["height"]] if f else canvas["aspect"] == d["aspect"]
            canvas["outputs"].append({"key": d["key"], "label": DELIVERABLES[d["key"]], "aspect": d["aspect"], "size": [f["width"], f["height"]] if f else None, "matches": ok})
        hit = [o for o in canvas["outputs"] if o["matches"]]
        if not hit:
            diff("canvas", "The timeline is %d×%d (%s); the plan asks for %s." % (*size, canvas["aspect"], " or ".join(o["label"] for o in canvas["outputs"])), None,
                 [[o["key"], o["size"] or o["aspect"]] for o in canvas["outputs"]], size)
        elif len(hit) < len(canvas["outputs"]):
            notes.append({"shot_id": None, "text": "This timeline has the shape of %s. %s needs its own timeline or framing." % (
                " and ".join(o["label"] for o in hit), " and ".join(o["label"] for o in canvas["outputs"] if not o["matches"]))})
    total = {"actual_s": round(float(length / fps), 4) if fps and length is not None else None, "tolerance_s": DURATION_TOLERANCE_S,
             "targets": [{"key": d["key"], "target_s": d["target_length_s"]} for d in outputs if d.get("target_length_s") is not None]}
    if total["actual_s"] is None and fps:
        unk("length", "Resolve did not return the timeline's length.")
    for x in total["targets"]:
        if total["actual_s"] is not None and abs(Fraction(str(x["target_s"])) - length / fps) > Fraction(str(DURATION_TOLERANCE_S)):
            diff("total_length", "The timeline is %.2f s; %s is planned at %.2f s." % (total["actual_s"], DELIVERABLES[x["key"]], x["target_s"]),
                 None, x["target_s"], total["actual_s"])
    return {"shots": shots, "discrepancies": diffs, "unknown": unknown, "notes": notes, "canvas": canvas, "length": total,
            "items": len(items), "rate": float(fps) if fps else None}


class TimelineCheck:
    def __init__(self, store, editing):
        self.store, self.editing = store, editing

    def read(self, b, p, body):
        """Read Resolve now through the studio's own refresh (a `snapshot` read), then compare."""
        if body not in ({}, None):
            raise Invalid("body: {}")
        self.store.get_project(b, p)
        if not self.editing:
            raise Conflict("the Editing studio is not available")
        got = self.editing.refresh(b, p)  # F4-B.0 K8: report on exactly this snapshot, or not at all
        return dict(self._report(b, p, got["identity"]), read={"live": True, "at": now(), "view": got["view"],
                    "text": " ".join(["Read from Resolve just now."] + [x for x in [got["view_text"]] if x])})

    def stored(self, b, p):
        self.store.get_project(b, p)
        return self._report(b, p)

    def _expected(self, c, pr, b, p, plan, bind, timeline):
        shots, _ = pr._coverage(c, b, p, plan, bind, pr._imported(c, bind))
        a = c.execute("SELECT a.*, o.result_revision FROM production_assemblies a JOIN edit_ops o ON o.id=a.op_id WHERE a.brand_id=? AND a.project_id=?"
                      " AND a.binding_id=? AND a.timeline=? ORDER BY a.created_at DESC LIMIT 1", (b, p, bind["id"], timeline)).fetchone()
        segs = {s["shot_id"]: {k: s[k] for k in ("asset_id", "src_in", "src_out")} for s in json.loads(a["segments"])} if a else {}
        out, notes = [], []
        for s in shots:
            ln = s["link"]
            link = {k: ln[k] for k in ("asset_id", "src_in", "src_out")} if ln else None
            seg = segs.pop(s["shot_id"], None)
            if seg and link != seg:
                notes.append({"shot_id": s["shot_id"], "text": "%s: the footage link changed or was withdrawn after this timeline was assembled." % (s["subject"] or s["shot_id"])})
            if s["coverage"] == "stale":
                notes.append({"shot_id": s["shot_id"], "text": "%s: the shot changed after its footage was linked." % (s["subject"] or s["shot_id"])})
            out.append({"shot_id": s["shot_id"], "subject": s["subject"], "duration_s": s["duration_s"], "in_plan": True,
                        "segment": seg or link, "basis": "assembly" if seg else "link" if link else None})
        out += [{"shot_id": k, "subject": k, "duration_s": None, "in_plan": False, "segment": v, "basis": "assembly"} for k, v in segs.items()]
        return out, notes, a

    def _report(self, b, p, exact=None):
        with self.store._conn() as c:
            return self._compute(c, b, p, exact)

    def _compute(self, c, b, p, exact=None):
        pr = Production(self.store, self.editing)
        plan, bind = pr._ref_plan(c, b, p), pr._binding(c, b, p)
        no = None
        if not plan:
            no = "No plan in this project. A plan is optional; there is nothing to compare the timeline with."
        elif not bind:
            no = "No Resolve project is registered for this project yet."
        elif not bind["timeline"]:
            no = "No timeline is chosen in the Editing studio yet."
        tl = bind["timeline"] if bind else None
        rev = self.editing.latest(c, bind["id"], tl) if not no and self.editing else None
        snap = self.editing.snap_of(c, bind["id"], tl, rev) if rev else None
        uid = c.execute("SELECT resolve_uid FROM edit_bindings WHERE id=?", (bind["id"],)).fetchone()["resolve_uid"] if bind else None
        if exact and (not snap or exact != {"binding_id": bind["id"], "resolve_uid": uid, "timeline": tl, "timeline_unique_id": snap.get("unique_id"), "revision": rev}):
            raise Conflict("the timeline changed while it was being read: read it again")  # F4-B.1R.1 BD4: every part of the identity
        if not no and not snap:
            no = "Resolve's timeline has not been read yet."
        if no:
            return {"available": False, "reason": no, "timeline": tl, "discrepancies": [], "unknown": [], "notes": []}
        d = c.execute("SELECT deliverables FROM plans WHERE id=? AND brand_id=?", (plan["id"], b)).fetchone()
        outputs = [x for x in json.loads(d["deliverables"]) if x["key"] in DELIVERABLES]
        exp, notes, asm = self._expected(c, pr, b, p, plan, bind, tl)
        res = compare(exp, outputs, snap)
        res["notes"] = notes + res["notes"]
        same_tl = None
        first = None
        if asm:
            first = self.editing.snap_of(c, bind["id"], tl, asm["result_revision"]) if asm["result_revision"] else None
            then = {(x["kind"], x["shot_id"]) for x in compare(exp, outputs, first)["discrepancies"]} if first else None
        if first and first.get("unique_id") and snap.get("unique_id"):
            same_tl = first["unique_id"] == snap["unique_id"]
        ident = {"binding_id": bind["id"], "timeline": tl, "timeline_unique_id": snap.get("unique_id"), "revision": rev,
                 "snapshot_verified": content_hash(snap) == rev == snap.get("revision"), "assembly_revision": asm["result_revision"] if asm else None,
                 "same_timeline_as_assembly": same_tl, "chosen_timeline": snap.get("unique_id") == self.editing.target(c, bind)}
        if not ident["chosen_timeline"] and same_tl is not False:  # otherwise said below
            res["unknown"].append({"what": "timeline_not_chosen", "shot_id": None, "text": "Resolve's timeline was replaced by another with the same name since it was chosen here. It can be compared, but not edited until it is chosen again in the Editing studio."})
        if not ident["snapshot_verified"]:
            res["unknown"].append({"what": "snapshot_identity", "shot_id": None, "text": "The stored reading does not match its own revision. Read Resolve again before relying on this report."})
        if same_tl is False:
            res["unknown"].append({"what": "timeline_replaced", "shot_id": None, "text": "Resolve's timeline has the assembly's name but is not the same timeline. It may have been deleted and made again."})
        for x in res["discrepancies"]:
            x["since"] = ("unknown" if not asm or then is None else "assembly" if (x["kind"], x["shot_id"]) in then else "later")
        marks = {}
        # F4-B.1R TI5: a mark counts for the timeline it was made on (Resolve's id in the reading it names), not for its name
        for r in c.execute("SELECT m.fact_digest, m.kind, m.note, m.created_at FROM timeline_marks m JOIN edit_snapshots s ON s.binding_id=m.binding_id"
                           " AND s.timeline=m.timeline AND s.revision=m.revision WHERE m.binding_id=? AND m.brand_id=? AND m.project_id=? AND m.timeline=?"
                           " AND json_extract(s.snapshot, '$.unique_id')=? ORDER BY m.id DESC LIMIT 2000", (bind["id"], b, p, tl, snap.get("unique_id"))):
            marks.setdefault(r["fact_digest"], dict(r))
        for x in res["discrepancies"]:
            m = marks.get(x["digest"])
            x["intended"] = {"note": m["note"], "at": m["created_at"]} if m and m["kind"] == "intended" else None
        log = {r["source"]: r["n"] for r in c.execute("SELECT source, count(*) AS n FROM edit_revision_log WHERE binding_id=? AND timeline=?"
                                                      " GROUP BY source LIMIT 10", (bind["id"], tl))}
        seen = c.execute("SELECT created_at FROM edit_revision_log WHERE binding_id=? AND timeline=? ORDER BY id DESC LIMIT 1", (bind["id"], tl)).fetchone()
        open_ = [x for x in res["discrepancies"] if not x["intended"]]
        counts = {"open": len(open_), "intended": len(res["discrepancies"]) - len(open_), "unknown": len(res["unknown"])}
        cut = {k: len(res[k]) for k in ("discrepancies", "unknown", "notes") if len(res[k]) > LIMIT}
        for k in cut:
            res[k] = res[k][:LIMIT]
        return dict(res, available=True, reason=None, timeline=tl, revision=rev, truncated=cut, counts=counts,
                    result="differences" if open_ else "incomplete" if res["unknown"] else "matches",
                    plan={k: plan[k] for k in ("id", "number", "status", "revision")},
                    assembly={"id": asm["id"], "plan_number": asm["plan_number"], "plan_revision": asm["plan_revision"],
                              "unchanged_since": asm["result_revision"] == rev} if asm else None,
                    identity=ident, not_compared=list(NOT_COMPARED),
                    history={"changed_in_resolve": log.get("external", 0), "studio_operations": log.get("cw_op", 0)}, note=NOTE,
                    read={"live": False, "at": seen["created_at"], "text": "From the last time the studio read this timeline. Resolve may have changed since."})

    def mark(self, b, p, body):
        """The founder says one difference is intended, or takes that back. Bound to the exact facts; changes nothing else."""
        if not isinstance(body, dict) or set(body) - {"digest", "intended", "note", "revision"} or not {"digest", "intended", "revision"} <= set(body) \
                or not isinstance(body["intended"], bool) or not isinstance(body["revision"], str):
            raise Invalid("body: {digest, intended, revision (the one on screen), note}")
        note = _note(body.get("note"))
        self.store.get_project(b, p)
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")  # the check and the mark are one step: no reading or plan change can come in between
            try:
                r = self._mark(c, b, p, body, note)
                c.execute("COMMIT")
            except BaseException:
                c.execute("ROLLBACK")
                raise
        return r

    def _mark(self, c, b, p, body, note):
        r = self._compute(c, b, p)
        if body["revision"] != r.get("revision"):
            raise Conflict("the timeline was read again since this report: look at the new report first")
        x = next((x for x in r["discrepancies"] if x["digest"] == body["digest"]), None)
        if not x:
            raise Conflict("that difference is no longer in the report: read it again")
        if not r["identity"]["snapshot_verified"] or not r["identity"]["timeline_unique_id"]:
            raise Conflict("this reading cannot be tied to one timeline: read Resolve again first")
        if x["uncertain"] and body["intended"]:
            raise Conflict("it is not certain which shot this difference belongs to, so it cannot be marked")
        if bool(x["intended"]) == body["intended"]:
            return r
        c.execute("INSERT INTO timeline_marks (binding_id, brand_id, project_id, timeline, fact_digest, kind, facts, note, revision, created_at)"
                  " VALUES (?,?,?,?,?,?,?,?,?,?)", (r["identity"]["binding_id"], b, p, r["timeline"], x["digest"], "intended" if body["intended"] else "withdrawn",
                                                    json.dumps({k: x[k] for k in ("kind", "shot_id", "planned", "found", "text")}), note, r["revision"], now()))
        return self._compute(c, b, p)
