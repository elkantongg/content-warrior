"""F4-C.2 export of one moodboard revision (docs/F4C2_ACCEPTANCE.md M17, U12, L7, L8). HTML without script, or JSON without pictures.

The same safeguards as the plan export, by the same functions: only checked copies without metadata, only with an explicit permission, judged once
more in one database snapshot after the file is finished. What is written is an allow-list: no file name, no place where a picture was found, no
licence note, no decision note, no id of another board."""
import base64
import json

from .moodboards import LANGUAGE
from .pictures import credit, stamp
from .planning_export import CSS, EMBED_BUDGET, _e, frame_bytes
from .store import Conflict, now

STANCE = {"take": "Take", "avoid": "Avoid", "unsure": "Unsure"}
COLOUR_SOURCE = {"founder": "chosen by the founder", "brand": "brand record", "measured": "measured: mean colour of a reference shot", "picked": "picked by the founder from a picture, not measured"}
WHOLE = "The board looks at the outlined part. This file holds the whole picture."
MORE = """
.items{display:grid;grid-template-columns:repeat(6,1fr);gap:14px;align-items:start}.it{border:1px solid #ccc;padding:8px;break-inside:avoid;grid-column:span 2}.it.S{grid-column:span 1}.it.L{grid-column:span 3}
.pic{position:relative}.pic img{width:100%;display:block}.ph{padding:8px}.mark{position:absolute;border:2px solid #b5331c;box-shadow:0 0 0 1px #fff}.mark.pt{width:0;height:0;border:0;box-shadow:none}
.mark b{position:absolute;left:-9px;top:-9px;min-width:18px;height:18px;border-radius:9px;background:#b5331c;color:#fff;font:11px/18px Helvetica,Arial,sans-serif;text-align:center}
.crop{position:absolute;outline:2px dashed #1c1b18;box-shadow:0 0 0 2px #fff}.sw{display:inline-block;width:34px;height:34px;border:1px solid #999;vertical-align:middle;margin-right:8px}
.st{display:inline-block;font-size:11px;border:1px solid #1c1b18;padding:0 5px}.st.avoid{border-color:#b5331c;color:#b5331c}.st.unsure{border-style:dashed}dt{font-weight:600}dd{margin:0 0 8px}ol,ul{padding-left:20px}
"""


def standing(d):
    """What this revision is, in words."""
    n, cur, ok = d["revision"], d["current_revision"], d["approved_revision"]
    if n == ok:
        t = "Approved" + (f"; edited since (revision {cur} is newer and not approved)" if cur != ok else "")
    elif n == cur:
        t = f"Not approved. Revision {ok} is approved; this one was edited since" if ok else "Exploring; not approved"
    else:
        t = f"Earlier revision, not approved. Current: {cur}" + (f"; approved: {ok}" if ok else "")
    return t + ("; the board is set aside" if d["state"] == "set_aside" else "")


def export_file(boards, pictures, paths, b, p, mid, revision, kind):
    """(revision, finished bytes). Refused when a permission changed while the file was being made."""
    first = boards.get(b, p, mid, revision)  # 404 first
    with boards.store._conn() as c:
        shas = {u["sha256"] for u in first["images"].values()} | {c.execute("SELECT sha256 FROM assets WHERE id=? AND brand_id=?", (a, b)).fetchone()[0] for a in first["references"]}
        before = stamp(c, b, shas)
    d = boards.get(b, p, mid, first["revision"])  # read after the stamp: a change since then is noticed at the end
    names = {"workspace": boards.store.get_brand(b)["name"], "project": boards.store.get_project(b, p)["name"] if p else None}
    if kind == "html":
        data = render(d, names, lambda i, limit: pictures.export_bytes(b, p, i, limit), lambda link, name, may, limit: frame_bytes(paths, link, name, may, limit)).encode()
    else:
        data = json.dumps(as_json(d, names), ensure_ascii=False, indent=2).encode()
    with boards.store._conn() as c:  # the deciding moment for the whole file (C.1R R7)
        c.execute("BEGIN")
        if stamp(c, b, shas) != before:
            raise Conflict("a picture permission changed while this export was being made; nothing was exported. Try again")
    return d["revision"], data


def _frame(d, it):
    ref, ev = d["references"][it["link"]["asset_id"]], d["evidence"]["/".join(it["link"][k] for k in ("asset_id", "job_id", "ref"))]
    return ref, ev, ref["available"] and ref["permission"]["state"] == "active" and ref["permission"]["share"] == "yes"


def _source(d, it):
    """(label, statement) of a picture. What is stated about it is given only when it may leave the app."""
    if it["kind"] == "frame":
        ref, _, may = _frame(d, it)
        return "Measured reference frame", credit(ref["permission"]) if may else None
    u = d["images"][it["image_id"]]
    how = "taken from source footage · " if u.get("still") else "uploaded by the founder · "
    return u["label"], how + credit(u["permission"]) if u["may_be_exported"] else None


def as_json(d, names):
    ct, sec = d["content"], {s["id"]: s["name"] for s in d["content"]["sections"]}
    items = []
    for it in ct["items"]:
        x = {"kind": it["kind"], "section": sec.get(it["section"]), "size": it["size"], "text": it["text"], "about": it["aspects"], "stance": it["stance"], "reason": it["reason"]}
        if it["kind"] in ("image", "frame"):
            label, stated = _source(d, it)
            x.update(source=label, stated=stated, may_be_shown_outside=stated is not None, part_shown=it["crop"],
                     notes=[{k: a[k] for k in ("area", "aspect", "stance", "text")} for a in it["annotations"]])
        if it["kind"] == "palette":
            x["colours"] = [{"hex": c["hex"], "name": c["name"], "source": COLOUR_SOURCE[c["source"]["kind"]]} for c in it["colours"]]
        items.append(x)
    return {"format": "content-warrior.moodboard", "format_version": 1, "exported_at": now(), "labels": {"origin": "Everything on this board was arranged and written by the founder.",
                                                                                                             "pictures": "Pictures are not part of this file."},
            **names, "revision": d["revision"], "saved_at": d["saved_at"], "state": standing(d), "title": ct["title"], "intent": ct["intent"],
            "visual_language": {k: ct["language"][k]["text"] for k in LANGUAGE if ct["language"].get(k, {}).get("text")}, "sections": [s["name"] for s in ct["sections"]], "items": items}


def _pct(x):
    return f"{100 * x:.3f}%"


def render(d, names, image_fn, frame_fn, budget=EMBED_BUDGET):
    ct = d["content"]
    out = [f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{_e(ct["title"])} · moodboard</title><style>{CSS}{MORE}</style></head><body>',
           f'<p class="meta">Content Warrior moodboard · exported {_e(now())}</p><h1>{_e(ct["title"])}</h1>',
           f'<p class="meta">{_e(names["workspace"])} · {_e(names["project"] or "whole workspace")} · revision {d["revision"]} · <strong data-state>{_e(standing(d))}</strong></p>',
           '<p class="small">Arranged and written by the founder. To save as PDF, use your browser\'s Print command.</p>',
           f'<p class="pre" data-intent>{_e(ct["intent"])}</p>' if ct["intent"] else '<p class="empty">No intent written.</p>']
    notes = [(k, ct["language"][k]["text"]) for k in LANGUAGE if ct["language"].get(k, {}).get("text")]
    if notes:
        out.append("<h2>Visual language</h2><dl>" + "".join(f'<dt>{k.capitalize()}</dt><dd class="pre" data-language="{k}">{_e(t)}</dd>' for k, t in notes) + "</dl>")
    left, gaps = budget, 0
    for sid, name in [(None, None)] + [(s["id"], s["name"]) for s in ct["sections"]]:
        items = [it for it in ct["items"] if it["section"] == sid]
        if name:
            out.append(f"<h2>{_e(name)}</h2>" + ("" if items else '<p class="empty">Empty section.</p>'))
        if not items:
            continue
        out.append('<div class="items">')
        for it in items:
            out.append(f'<div class="it {it["size"]}" data-kind="{it["kind"]}">')
            if it["kind"] in ("image", "frame"):
                label, stated = _source(d, it)
                pic = image_fn(it["image_id"], left) if it["kind"] == "image" else frame_fn(it["link"], _frame(d, it)[1]["jpg"], _frame(d, it)[2], left)
                if it["kind"] == "frame" and not d["references"][it["link"]["asset_id"]]["available"]:
                    pic = ("left_out", "permission withdrawn")
                if pic == "over" or not pic or pic[0] == "left_out":
                    gaps += 1
                    why = "export size limit" if pic == "over" else pic[1] if pic else "picture not available"
                    out.append(f'<div class="ph" data-left-out>Picture left out: {_e(why)}.</div>')
                else:
                    left -= len(pic[1])
                    marks = "".join(_mark(i + 1, a["area"]) for i, a in enumerate(it["annotations"]))
                    crop = it["crop"]
                    if crop:
                        marks += '<div class="crop" style="left:{};top:{};width:{};height:{}"></div>'.format(*(_pct(crop[k]) for k in ("x", "y", "w", "h")))
                    out.append(f'<div class="pic"><img alt="" src="data:{pic[0]};base64,{base64.b64encode(pic[1]).decode()}">{marks}</div>')
                    if crop:
                        out.append(f'<p class="small" data-whole>{WHOLE}</p>')
                out.append(f'<p class="small" data-source>{_e(label)}{" · " + _e(stated) if stated else ""}</p>')
            for c in it.get("colours", []):
                out.append(f'<p data-colour="{c["source"]["kind"]}"><span class="sw" style="background:{_e(c["hex"])}"></span>{_e(c["hex"])} {_e(c["name"])} <span class="small">({_e(COLOUR_SOURCE[c["source"]["kind"]])})</span></p>')
            if it["text"]:
                out.append(f'<p class="pre">{_e(it["text"])}</p>')
            if it["stance"] or it["aspects"]:
                out.append("<p>" + _stance(it["stance"]) + f'<span class="small">{_e(", ".join(it["aspects"]))}</span></p>')
            if it["reason"]:
                out.append(f'<p class="pre">{_e(it["reason"])}</p>')
            elif it["kind"] in ("image", "frame"):
                out.append('<p class="empty small">No reason given yet.</p>')
            if it.get("annotations"):
                out.append("<ol>" + "".join(f'<li data-note>{_stance(a["stance"])}{_e(a["aspect"]) + ": " if a["aspect"] else ""}<span class="pre">{_e(a["text"])}</span></li>' for a in it["annotations"]) + "</ol>")
            out.append("</div>")
        out.append("</div>")
    if not ct["items"]:
        out.append('<p class="empty">This board has no items.</p>')
    if gaps:
        out.append(f'<p class="small" data-left-out-count="{gaps}">{gaps} picture{"s were" if gaps != 1 else " was"} left out of this file.</p>')
    out.append("</body></html>")
    return "".join(out)


def _stance(s):
    return f'<span class="st {s}">{STANCE[s]}</span> ' if s else ""


def _mark(n, a):
    if "w" in a:
        return '<div class="mark" style="left:{};top:{};width:{};height:{}"><b>{}</b></div>'.format(*(_pct(a[k]) for k in ("x", "y", "w", "h")), n)
    return f'<div class="mark pt" style="left:{_pct(a["x"])};top:{_pct(a["y"])}"><b>{n}</b></div>'
