"""Offline HTML export of a saved production plan (W1d). Server-rendered, every value escaped, no
script. Images are embedded as data URIs so the file works offline; printing uses the browser.
W1e R3: embedding is bounded by EMBED_BUDGET raw bytes per export; cards beyond it show a labelled
placeholder, so a large storyboard cannot make one export hold unbounded image data in memory.
F4-C.1: a picture is embedded only when its latest permission entry says it may be shown outside; otherwise the card shows a labelled gap. Only copies
without metadata are embedded, and their bytes are checked again here.
W1e A11: items from accepted AI proposals are labelled with their origin and proposal."""
import base64
import json
from html import escape

from . import validation as v
from .pictures import clean, stamp
from .planning import DELIVERABLES, PLANNED_TEXT, TREATMENT_FIELDS
from .store import Conflict

FIELD_LABEL = {"objective": "Objective", "key_message": "Key message", "audience": "Audience",
               "visual_direction": "Visual direction", "pacing": "Pacing", "typography": "Typography", "colour": "Colour",
               "constraints": "Creative constraints"}
CSS = """
body{font:14px/1.5 -apple-system,Helvetica,Arial,sans-serif;color:#1c1b18;margin:32px auto;max-width:960px;padding:0 24px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:28px 0 8px;border-bottom:1px solid #ccc;padding-bottom:4px}
.meta,.small{color:#555;font-size:12px}.warn{border:1px solid #b45309;background:#fff7ed;padding:8px 12px;margin:12px 0}
table{border-collapse:collapse;width:100%;font-size:12.5px}th,td{border:1px solid #ccc;padding:5px 7px;vertical-align:top;text-align:left}
th{background:#f3f1ec}.empty{color:#8a8a8a;font-style:italic}.src{display:inline-block;font-size:11px;color:#4f6b6a;border:1px solid #9fb4b3;padding:0 5px;border-radius:3px}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.card{border:1px solid #ccc;padding:8px;break-inside:avoid}
.card img{width:100%;display:block}.ph{aspect-ratio:16/9;display:flex;align-items:center;justify-content:center;background:#f3f1ec;color:#777;font-size:12px;text-align:center}
.ai{display:inline-block;font-size:11px;color:#6b3fa0;border:1px solid #b9a1d6;padding:0 5px;border-radius:3px}
.pre{white-space:pre-wrap}@media print{body{margin:0}a{color:inherit}h2{break-after:avoid}}
"""


def _e(x):
    return escape("" if x is None else str(x))


def _secs(cs):
    return f"{cs / 100:.2f} s"


def _txt(s, empty="Not filled in"):
    return f'<span class="pre">{_e(s)}</span>' if s else f'<span class="empty">{_e(empty)}</span>'


def _src(s):
    if not s:
        return ""
    kind, field = s["key"].split(".", 1)
    ver = f"direction {s['version']}" if kind == "direction" else f"{kind} version {s['version']}"
    return f' <span class="src">Copied from {_e(ver)} · {_e(field.replace("_", " "))}</span>'


EMBED_BUDGET = 32 << 20
AI_TEXT = {"ai_proposal": "Accepted AI proposal", "ai_proposal_edited": "AI proposal, edited by founder"}


def _ai(x):
    o = x.get("origin")
    if o not in AI_TEXT:
        return ""
    pv = x["provenance"]
    return f' <span class="ai" data-origin="{_e(o)}">{AI_TEXT[o]} · {_e(pv["proposal_id"])} {_e(pv["op"])}</span>'


def frame_bytes(paths, link, name, may, limit):
    """What may be put into a file that leaves the app for a reference frame: (mime, bytes), "over", ("left_out", reason) or None (not available)."""
    if not name or not v.FRAME_NAME_RE.match(name):
        return None
    if not may:
        return "left_out", "not marked as allowed outside Content Warrior"
    f = paths.job_dir(link["asset_id"], link["job_id"]) / "frames" / name
    if not f.is_file() or f.is_symlink():
        return None
    if f.stat().st_size > limit:
        return "over"
    try:
        return ("image/png" if name.endswith(".png") else "image/jpeg"), clean(f.read_bytes())
    except v.ValidationError:
        return "left_out", "the frame did not pass the privacy check"


def export_file(planning, pictures, paths, b, p, pid, kind):
    """(plan number, finished bytes) of the JSON or HTML export. Refused when a permission changed while it was being made."""
    exp = planning.export(b, p, pid)
    judged = exp.pop("_judged")

    def frame(link, limit):
        ev = exp["evidence"].get(f"{link['asset_id']}/{link['job_id']}/{link['ref']}")
        return frame_bytes(paths, link, ev and ev.get("frame_image"), ev and ev["may_be_exported"], limit)

    if kind == "html":
        data = render_html(exp, frame, lambda i, limit: pictures.export_bytes(b, p, i, limit)).encode()
    else:
        data = json.dumps(exp, ensure_ascii=False, indent=2).encode()
    with planning.store._conn() as c:  # F4-C.1R R7: the deciding moment for the whole file, one snapshot for all its pictures
        c.execute("BEGIN")
        if stamp(c, b, [x[0] for x in judged]) != judged:
            raise Conflict("a picture permission changed while this export was being made; nothing was exported. Try again")
    return exp["plan"]["number"], data


def render_html(exp, frame_fn, image_fn, budget=EMBED_BUDGET):
    """frame_fn(link, max_bytes) / image_fn(image_id, max_bytes) return (mime, bytes), "over" when the
    file is larger than max_bytes (not read), ("left_out", reason) when it must not leave the app, or None when unavailable."""
    d, ct = exp["plan"], exp["plan"]["content"]
    tot = d["totals"]
    scenes = ct["script"]["scenes"]
    scene_no = {s["id"]: i + 1 for i, s in enumerate(scenes)}
    shot_no = {s["id"]: i + 1 for i, s in enumerate(ct["shot_list"]["shots"])}
    task_title = {t["id"]: t["title"] or f"Task {i + 1}" for i, t in enumerate(ct["schedule"]["tasks"])}
    selected = {x["key"]: x for x in d["deliverables"]}
    out = [f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{_e(exp["project"]["name"])} · plan {d["number"]}</title>'
           f'<style>{CSS}</style></head><body>',
           f'<p class="meta">Content Warrior production plan · exported {_e(exp["exported_at"])} · format v{exp["format_version"]}</p>',
           f'<h1>{_e(exp["project"]["name"])}</h1>',
           f'<p class="meta">{_e(exp["brand"]["name"])} · plan {d["number"]} · <strong data-status>{_e(d["status"])}</strong>'
           f' · revision {d["revision"]}{" · approved " + _e(d["approved_at"]) if d["approved_at"] else ""}</p>',
           f'<p class="small">{_e(exp["labels"]["origin"])} To save as PDF, use your browser\'s Print command.</p>']
    if exp.get("unconfirmed_details"):  # F3-C R7: placeholders are named, never presented as confirmed facts
        out.append('<div class="warn" data-unconfirmed><strong>Contains unconfirmed details:</strong> '
                   + "; ".join(f'{_e(u["item"])}: “{_e(u["detail"])}” ({_e(u["state"])})' for u in exp["unconfirmed_details"])
                   + ". They are placeholders, not facts; final approval and delivery stay refused until they are confirmed.</div>")
    s = d["sources"]
    out.append('<p class="small">Made from: brand version {} · brief {} · approved direction {}.</p>'.format(
        s["brand"]["version"], f'version {s["brief"]["version"]}' if s["brief"] else "none",
        s["direction"]["number"] if s["direction"] else "none"))
    if d["outdated"]:
        out.append('<div class="warn" data-outdated><strong>Potentially outdated.</strong> Sources changed after this plan was made: '
                   + "; ".join(f'{_e(o["source"])} {_e(o["pinned"])} → {_e(o["current"])}' for o in d["outdated"])
                   + ". The plan below is unchanged.</div>")

    out.append("<h2>Deliverables</h2><table><tr><th>Deliverable</th><th>Selected</th><th>Status</th><th>Notes</th></tr>")
    for k, label, kind in DELIVERABLES:
        x = selected.get(k)
        status = (PLANNED_TEXT if kind == "planned_output" else "Planning document in this plan") if x else "—"
        spec = ""
        if x and (x["aspect"] or x["target_length_s"] is not None):
            spec = " ".join(p for p in (x["aspect"] or "", f'{x["target_length_s"]:g} s' if x["target_length_s"] is not None else "") if p) + ". "
        out.append(f'<tr data-deliverable="{_e(k)}"><td>{_e(label)}</td><td>{"Yes" if x else "No"}</td><td>{_e(status)}</td>'
                   f'<td>{_e(spec)}{_e(x["notes"]) if x else ""}</td></tr>')
    out.append("</table>")

    out.append("<h2>Creative treatment</h2><table>")
    for f in TREATMENT_FIELDS:
        fld = ct["treatment"]["fields"][f]
        out.append(f'<tr data-field="{f}"><th style="width:22%">{FIELD_LABEL[f]}</th><td>{_txt(fld["text"])}{_src(fld["source"])}{_ai(fld)}</td></tr>')
    out.append("</table>")
    refs = ct["treatment"]["references"]
    out.append("<p><strong>Reference evidence</strong></p>")
    if refs:
        out.append("<ul>")
        for r in refs:
            ev = exp["evidence"].get(f"{r['asset_id']}/{r['job_id']}/{r['ref']}") or {}
            out.append(f'<li data-ref="{_e(r["ref"])}">{_e(r["ref"])} · {_e(ev.get("type", "?"))} · {_e(ev.get("reference_file", ""))}'
                       f' · {ev.get("t_start", 0):.3f}–{ev.get("t_end", 0):.3f} s (measurement)</li>')
        out.append("</ul>")
    else:
        out.append('<p class="empty">No reference evidence linked.</p>')

    st = tot["script"]
    out.append(f'<h2>Video script</h2><p class="small" data-script-total>Estimated total {_secs(st["total_cs"])} '
               f'({st["estimated"]} scenes estimated, {st["unestimated"]} not estimated).</p>')
    if scenes:
        out.append("<table><tr><th>#</th><th>Scene</th><th>Duration</th><th>Voiceover / dialogue</th><th>On-screen text</th><th>Visual</th></tr>")
        for i, sc in enumerate(scenes):
            dur = f'{sc["duration_s"]:.2f} s' if sc["duration_s"] is not None else "not estimated"
            out.append(f'<tr data-scene="{sc["id"]}"><td>{i + 1}</td><td>{_txt(sc["title"], "Untitled")}</td><td>{dur}</td>'
                       f'<td>{_txt(sc["voiceover"])}</td><td>{_txt(sc["on_screen_text"])}</td><td>{_txt(sc["visual"])}{_ai(sc)}</td></tr>')
        out.append("</table>")
    else:
        out.append('<p class="empty">No scenes.</p>')

    cards = ct["storyboard"]["cards"]
    out.append("<h2>Storyboard</h2>")
    left = budget
    gaps = 0
    if cards:
        out.append('<div class="cards">')
        for i, cd in enumerate(cards):
            im, pic = cd["image"], None
            if im["kind"] == "reference":
                pic = frame_fn(im["link"], left)
                cap = f'Reference frame {_e(im["link"]["ref"])} (measurement)'
            elif im["kind"] == "upload":
                pic = image_fn(im["image_id"], left)
                cr = exp["uploads"].get(im["image_id"])
                cap = (f'{"Source frame, not the edit" if "taken_from" in cr else "Uploaded by the founder"} · {_e(cr["credit"])}') if cr else "Uploaded picture"
            else:
                cap = "Empty placeholder (no image)"
            if pic == "over":
                body = '<div class="ph" data-not-embedded>Image not embedded (export size limit). Open the plan in Content Warrior to see it.</div>'
            elif pic and pic[0] == "left_out":
                gaps += 1
                body = f'<div class="ph" data-left-out>Picture left out: {_e(pic[1])}.</div>'
            elif pic:
                left -= len(pic[1])
                body = f'<img alt="" src="data:{pic[0]};base64,{base64.b64encode(pic[1]).decode()}">'
            else:
                body = f'<div class="ph">{cap if im["kind"] == "none" else "Image unavailable"}</div>'
            scene = f'Scene {scene_no[cd["scene_id"]]}' if cd["scene_id"] else "No scene"
            out.append(f'<div class="card" data-card="{cd["id"]}">{body}<p class="small">{i + 1}. {scene} · {cap}{_ai(cd)}</p>{_txt(cd["caption"], "No caption")}</div>')
        out.append("</div>")
        if gaps:
            out.append(f'<p class="small" data-left-out-count="{gaps}">{gaps} picture{"s were" if gaps != 1 else " was"} left out of this file.</p>')
    else:
        out.append('<p class="empty">No storyboard cards.</p>')

    shots, sh = ct["shot_list"]["shots"], tot["shots"]
    out.append(f'<h2>Shot list</h2><p class="small" data-shot-total>Total {_secs(sh["total_cs"])} ({sh["estimated"]} shots estimated, '
               f'{sh["unestimated"]} not estimated).</p>')
    if shots:
        out.append("<table><tr><th>Shot</th><th>Scene</th><th>Framing</th><th>Movement</th><th>Subject</th><th>Duration</th><th>Required assets</th><th>Notes</th></tr>")
        for i, x in enumerate(shots):
            dur = f'{x["duration_s"]:.2f} s' if x["duration_s"] is not None else "not estimated"
            out.append(f'<tr data-shot="{x["id"]}"><td>{i + 1}</td><td>{scene_no.get(x["scene_id"], "—")}</td><td>{_txt(x["framing"], "—")}</td>'
                       f'<td>{_txt(x["movement"], "—")}</td><td>{_txt(x["subject"])}</td><td>{dur}</td><td>{_txt(x["assets"], "—")}</td><td>{_txt(x["notes"], "—")}{_ai(x)}</td></tr>')
        out.append("</table>")
    else:
        out.append('<p class="empty">No shots.</p>')

    tasks = ct["schedule"]["tasks"]
    out.append(f'<h2>Production schedule</h2><p class="small">{tot["tasks"]["done"]} of {tot["tasks"]["total"]} tasks done. Dates are founder-defined.</p>')
    if tasks:
        out.append("<table><tr><th>Task</th><th>Date</th><th>Depends on</th><th>Footage (shots)</th><th>Done</th></tr>")
        for t in tasks:
            out.append(f'<tr data-task="{t["id"]}"><td>{_txt(t["title"], "Untitled")}{_ai(t)}</td><td>{_e(t["date"] or "no date")}{(" · suggested " + _e(t["suggested_date"]) + " (AI, not approved)") if t.get("suggested_date") else ""}</td>'
                       f'<td>{_e(", ".join(task_title[x] for x in t["depends_on"]) or "—")}</td>'
                       f'<td>{_e(", ".join(str(shot_no[x]) for x in t["footage"]) or "—")}</td><td>{"Yes" if t["done"] else "No"}</td></tr>')
        out.append("</table>")
        for r in d["rules"]:
            out.append(f'<p class="small">Rule: “{_e(task_title[r["task"]])}” is dated before “{_e(task_title[r["depends_on"]])}”, which it depends on.</p>')
    else:
        out.append('<p class="empty">No tasks.</p>')
    out.append("</body></html>")
    return "".join(out)
