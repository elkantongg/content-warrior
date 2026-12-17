// F4-D.1: read-only version browser (docs/F4D1_ACCEPTANCE.md). Functional only; no visual design. Nothing here writes.
"use strict";

function verBase(kind, b, p, id) {
  if (kind === "brand") return `/api/brands/${b}/versions/brand`;
  if (kind === "board") return p ? `/api/brands/${b}/projects/${p}/versions/moodboards/${id}` : `/api/brands/${b}/versions/moodboards/${id}`;
  return `/api/brands/${b}/projects/${p}/versions/${kind}`;
}

function verLabel(e) {
  const r = e.record || {};
  if (e.address.startsWith("plan:")) return `Plan ${r.number} · revision ${e.revision}`;
  if (e.address.startsWith("direction:")) return `Direction ${r.number} · revision ${e.revision}`;
  if (e.address.startsWith("brand:")) return `Version ${e.revision}`;
  return `Revision ${e.revision}`;
}

function verStanding(e) {
  const s = e.standing_now || {}, out = [];
  if (s.record_status) out.push(`record now ${s.record_status}`);
  if (s.board_state_label) out.push(`board now: ${s.board_state_label}`);
  if (s.is_current_work) out.push("current work");
  if (s.is_approved) out.push("approved");
  if (e.inconsistent) out.push("inconsistent history");
  if (e.available === false) out.push(`unavailable: ${e.unavailable_reason}`);
  return out.join(" · ");
}

// Flat, readable lines of a nested value: "path: value". Word changes read "- words" / "+ words".
function verLines(x, at = "", out = []) {
  if (Array.isArray(x) && x.length && x.every(y => y && typeof y === "object" && "op" in y)) {
    out.push(`${at}: ` + x.map(y => y.op === "=" ? `(${y.n} same)` : `${y.op} ${y.words.join(" ")}`).join(" "));
  } else if (x && typeof x === "object" && !Array.isArray(x)) {
    const ks = Object.keys(x);
    if (!ks.length) out.push(`${at}: (none)`);
    ks.forEach(k => verLines(x[k], at ? `${at}.${k}` : k, out));
  } else if (Array.isArray(x) && !x.length) out.push(`${at}: (none)`);
  else out.push(`${at}: ${typeof x === "string" ? x : JSON.stringify(x)}`);
  return out;
}

async function versionsDialog(kind, b, p, id, title) {
  // D.1R: requests are guarded. Each kind of request (page, view, comparison) has its own sequence; only the latest answer of a kind is
  // drawn, and its error only while it is the latest. One older-page request at a time. Nothing is drawn after the dialog closed.
  const base = verBase(kind, b, p, id), entries = [], seen = new Set();
  let alive = true, next = null, paging = false, vseq = 0, cseq = 0, onPaint = null;
  const listMsg = h("div", { "aria-live": "polite" }), viewMsg = h("div", { "aria-live": "polite" }), cmpMsg = h("div", { "aria-live": "polite" });
  const list = h("ol", { class: "list", "data-testid": "ver-list" }), viewBody = h("div", {}), view = h("section", { "data-testid": "ver-view" }, viewMsg, viewBody);
  const selA = h("select", { id: "ver-a", "aria-label": "Compare from" }), selB = h("select", { id: "ver-b", "aria-label": "Compare to" });
  const more = h("button", { type: "button", class: "secondary", id: "ver-older", text: "Older versions", hidden: true });
  const head = h("p", { class: "small", "data-testid": "ver-pointers" });
  const shown = (box, e) => { if (!(e instanceof StaleNavigation)) box.replaceChildren(errorBox(e)); };
  const evText = ev => `${ev.action}${ev.status_then ? " (" + ev.status_then + ")" : ""}${ev.changed_fields ? ": " + ev.changed_fields.join(", ") : ""}${ev.detail ? " · " + ev.detail : ""} · ${fmtDate(ev.at)}`;
  const show = async (address) => {
    const my = ++vseq;
    try {
      const x = await api("GET", `${base}/at?address=${encodeURIComponent(address)}`);
      if (!alive || my !== vseq) return;
      viewMsg.replaceChildren();
      const pics = Object.values((x.permissions_now || {}).pictures || {}), refs = Object.values((x.permissions_now || {}).references || {});
      viewBody.replaceChildren(h("h4", { text: `${verLabel(x)} (read only)` }),
        x.warning ? h("p", { class: "error", text: x.warning }) : null, x.note ? h("p", { class: "notice", text: x.note }) : null,
        pics.length || refs.length ? h("ul", { class: "small", "data-testid": "ver-permissions" },
          pics.map(u => h("li", { "data-picture": u.id, "data-available": u.available ? "yes" : "no", text: u.available ? `Picture ${u.id}: available (${u.label || "no label"})` : `Picture ${u.id}: not shown, ${u.unavailable_reason}` })),
          refs.map(u => h("li", { "data-reference": u.key, "data-available": u.available ? "yes" : "no", text: u.available ? `Reference ${u.key}: available` : `Reference ${u.key}: not shown, ${u.unavailable_reason}` }))) : null,
        x.content ? h("pre", { class: "small", "data-testid": "ver-content", text: verLines(x.content).join("\n") }) : null);
    } catch (e) { if (alive && my === vseq) shown(viewMsg, e); }
  };
  // D.2 F1/F2: events of one revision are paged explicitly, one page per click, one request at a time per revision. What was expanded is kept
  // per address and drawn again after every history page, so loading older versions never collapses or refetches it.
  const expanded = new Map();
  const moreEvents = (e) => async () => {
    const x = expanded.get(e.address) || { events: [], next: null, started: false, pending: false };
    if (x.pending || (x.started && x.next === null)) return;
    x.pending = true; expanded.set(e.address, x); paint();
    try {
      const pg = await api("GET", `${base}/events?address=${encodeURIComponent(e.address)}${x.next !== null ? `&after=${x.next}` : ""}`);
      if (!alive) return;
      const have = new Set(x.events.map(ev => ev.address));
      x.events.push(...pg.events.filter(ev => !have.has(ev.address)));
      x.next = pg.next_after; x.started = true;
    } catch (err) { if (alive) shown(listMsg, err); }
    finally { x.pending = false; if (alive) paint(); }
  };
  const paint = () => {
    list.replaceChildren(...entries.map(e => {
      const x = expanded.get(e.address), evs = x && x.started ? x.events : e.events;
      const ul = h("ul", { class: "small" }, evs.map(ev => h("li", { "data-event": ev.address, text: evText(ev) })));
      const left = x && x.started ? x.next !== null : e.events_total > e.events.length;
      const extra = left ? h("button", { type: "button", class: "link small", "data-all-events": e.address, disabled: !!(x && x.pending),
        text: x && x.started ? `More events (${evs.length} of ${e.events_total} shown)` : `Show all ${e.events_total} events` }) : null;
      if (extra) extra.addEventListener("click", moreEvents(e));
      return h("li", { "data-address": e.address },
        h("span", {}, h("strong", { text: verLabel(e) }), ` · ${verStanding(e)} · ${fmtDate(e.created_at)}`), ul, extra,
        h("button", { type: "button", class: "link", "data-view": e.address, text: "View", onclick: () => show(e.address) }));
    }));
    for (const s of [selA, selB]) {
      const keep = s.value;
      s.replaceChildren(...entries.filter(e => e.available !== false && !e.inconsistent).map(e => h("option", { value: e.address, text: verLabel(e) })));
      if (keep) s.value = keep;
    }
    more.hidden = next === null;
    if (onPaint) onPaint(entries);
  };
  const load = async () => {
    if (paging || !alive) return;
    paging = true; more.disabled = true;
    try {
      const pg = await api("GET", base + (next !== null ? `?before=${next}` : ""));
      if (!alive) return;
      listMsg.replaceChildren();
      for (const e of pg.entries) if (!seen.has(e.address)) { seen.add(e.address); entries.push(e); }
      next = pg.next_before;
      head.textContent = `Current work: ${pg.pointers.current_work || "none"} · Approved: ${pg.pointers.approved || "none"} · ${pg.total} versions`;
      paint();
    } catch (e) { if (alive) shown(listMsg, e); }
    finally { paging = false; more.disabled = false; }
  };
  more.addEventListener("click", load);
  const result = h("div", {}), diff = h("section", { "data-testid": "ver-diff" }, cmpMsg, result);
  const cmp = h("button", { type: "button", id: "ver-compare", text: "Compare", onclick: async () => {
    const my = ++cseq;
    try {
      const d = await api("GET", `${base}/compare?a=${encodeURIComponent(selA.value)}&b=${encodeURIComponent(selB.value)}`);
      if (!alive || my !== cseq) return;
      cmpMsg.replaceChildren();
      const lines = verLines(d.differences).filter(l => !l.endsWith(": (none)") && !l.endsWith(": null"));
      result.replaceChildren(h("h4", { text: `Differences from ${d.a} to ${d.b}` }), h("pre", { class: "small", text: lines.length ? lines.join("\n") : "No differences." }));
    } catch (e) { if (alive && my === cseq) shown(cmpMsg, e); }
  } });
  const rs = (kind === "plan" || kind === "direction") && p ? restorePanel(kind, b, p, base, () => alive, () => entries) : null;
  if (rs) onPaint = rs.refresh;
  const dlg = h("dialog", { class: "cw-dialog wide", "data-testid": "versions" }, h("h3", { text: `Versions: ${title}` }),
    h("p", { class: "small muted", text: "Viewing and comparing change nothing. Every revision and every approval, supersession or discard is kept. Pictures are shown by today's permission." }),
    head, listMsg, list, more, h("div", { class: "actions" }, selA, selB, cmp), diff, view, rs ? rs.root : null,
    h("form", { method: "dialog" }, h("button", { type: "submit", text: "Close" })));
  if (rs) rs.reloadList = async () => { entries.length = 0; seen.clear(); expanded.clear(); next = null; await load(); };
  dlg.addEventListener("close", () => { alive = false; dlg.remove(); });
  document.body.append(dlg); dlg.showModal();
  await load();
  if (alive && entries.length > 1) { selA.value = entries[1].address; selB.value = entries[0].address; }
  return dlg;
}

function versionsButton(kind, b, p, id, title) {
  return h("button", { type: "button", class: "secondary", "data-versions": kind, text: "Versions", onclick: () => versionsDialog(kind, b, p, id, title) });
}

// F4-D.2: restore a plan or direction version (docs/F4D2_ACCEPTANCE.md). Functional only. Nothing is written before "Confirm restore", and that
// sends exactly what the shown preview was made from, with its fingerprint; the server recomputes it and refuses when anything changed.
const RS_SECTIONS = [["scenes", "Script scenes", "script", "scenes", x => x.title], ["cards", "Storyboard cards", "storyboard", "cards", x => x.caption],
  ["shots", "Shots", "shot_list", "shots", x => x.subject], ["tasks", "Schedule tasks", "schedule", "tasks", x => x.title]];
const RS_GROUPS = ["typography", "colour", "composition", "rhythm", "transitions", "atmosphere", "note", "evidence_links"];

function restorePanel(kind, b, p, base, isAlive, getEntries) {
  const url = `/api/brands/${b}/projects/${p}/restore/${kind}`;
  const src = h("select", { id: "rs-source", "aria-label": "Restore from" }), whole = h("input", { type: "checkbox", id: "rs-whole" });
  const remove = h("input", { type: "checkbox", id: "rs-remove" }), parts = h("div", { "data-testid": "rs-parts" });
  const msg = h("div", { "aria-live": "polite", "data-testid": "rs-msg" }), out = h("div", { "data-testid": "rs-preview" });
  let shown = null, pseq = 0, busy = false, sourceContent = null;
  const stale = () => { shown = null; out.replaceChildren(); };
  [src, whole, remove].forEach(x => x.addEventListener("change", () => { stale(); if (x === src) parts.replaceChildren(); }));
  const box = (attrs, label) => { const i = h("input", { type: "checkbox", ...attrs, onchange: stale }); return h("label", { class: "small", style: "display:block" }, i, " ", label); };
  const choose = async () => {
    if (!src.value) return;
    try {
      const x = await api("GET", `${base}/at?address=${encodeURIComponent(src.value)}`);
      if (!isAlive()) return;
      sourceContent = x.content; stale();
      if (kind === "plan") {
        const ct = x.content.content;
        parts.replaceChildren(...RS_SECTIONS.map(([sec, label, top, key, name]) => h("fieldset", {}, h("legend", { text: label }),
            box({ "data-section": sec }, `All ${label.toLowerCase()} of this version`),
            ct[top][key].map((it, i) => box({ "data-item": `${sec}:${it.id}` }, `${i + 1}. ${name(it) || "(untitled)"} · ${it.id}`)))),
          h("fieldset", {}, h("legend", { text: "Treatment" }), Object.keys(ct.treatment.fields).map(f => box({ "data-field": f }, f.replace(/_/g, " "))),
            box({ "data-refs": "1" }, "Treatment references"), box({ "data-deliv": "1" }, "Deliverables")));
      } else {
        parts.replaceChildren(h("fieldset", {}, h("legend", { text: "Direction parts" }), RS_GROUPS.map(g => box({ "data-group": g }, g.replace(/_/g, " ")))));
      }
    } catch (e) { if (isAlive()) msg.replaceChildren(errorBox(e)); }
  };
  const selection = () => {
    if (whole.checked) return { whole: true };
    const q = s => [...parts.querySelectorAll(s)].filter(x => x.checked);
    if (kind === "direction") return { groups: q("[data-group]").map(x => x.dataset.group) };
    const secs = q("[data-section]").map(x => x.dataset.section), items = {};
    for (const x of q("[data-item]")) { const [sec, id] = x.dataset.item.split(":"); if (!secs.includes(sec)) (items[sec] = items[sec] || []).push(id); }
    const sel = {};
    if (secs.length) sel.sections = secs;
    if (Object.keys(items).length) sel.items = items;
    const f = q("[data-field]").map(x => x.dataset.field);
    if (f.length) sel.treatment_fields = f;
    if (q("[data-refs]").length) sel.treatment_references = true;
    if (q("[data-deliv]").length) sel.deliverables = true;
    return sel;
  };
  const request = async () => {
    const pg = await api("GET", `${base}?limit=1`);  // the destination as it is now: the open draft and its revision, or none
    const cur = pg.pointers.current_work, m = cur && cur.match(/^[a-z]+:([a-z]{2}_[0-9a-f]{16})@([0-9]+)$/);
    const body = { source: src.value, destination: m ? { draft: m[1], revision: Number(m[2]) } : { draft: null }, selection: selection() };
    if (kind === "plan") {
      const sel = body.selection, secs = sel.whole ? RS_SECTIONS.map(x => x[0]) : (sel.sections || []);
      if (remove.checked) body.remove_absent = secs;
      body.confirm_locked = [...out.querySelectorAll("[data-confirm]")].filter(x => x.checked).map(x => x.dataset.confirm);
      body.restore_locks = [...out.querySelectorAll("[data-restore-lock]")].filter(x => x.checked).map(x => x.dataset.restoreLock);
    }
    return body;
  };
  const lines = x => verLines(x).filter(l => !l.endsWith(": (none)") && !l.endsWith(": null") && !l.endsWith(": false"));
  const preview = async () => {
    const my = ++pseq;
    msg.replaceChildren();
    try {
      const body = await request();
      const r = await api("POST", `${url}/preview`, body);
      if (!isAlive() || my !== pseq) return;
      shown = { body, fingerprint: r.fingerprint };
      const conf = new Set(body.confirm_locked || []), rl = new Set(body.restore_locks || []);
      const req = r.blockers.filter(x => x.required && Object.keys(x.required).length);
      out.replaceChildren(
        h("p", { "data-testid": "rs-what", text: `From ${r.source.address} (${r.source.label}) into ${r.destination.creates_draft ? `a new draft (number ${r.destination.number})` : `draft ${r.destination.number}, revision ${r.destination.revision}`}; base: ${r.base}.` }),
        r.blockers.length ? h("ul", { class: "error", "data-testid": "rs-blockers" }, r.blockers.map(x => h("li", { "data-blocker": x.kind, text: x.message }))) : null,
        req.length ? h("button", { type: "button", class: "link", id: "rs-add-required", text: "Add the required items to the selection", onclick: () => {
          for (const x of req) for (const [sec, ids] of Object.entries(x.required)) for (const id of ids) { const c = parts.querySelector(`[data-item="${sec}:${id}"]`); if (c) c.checked = true; }
          preview(); } }) : null,
        r.locks && r.locks.confirm_needed.length ? h("fieldset", { "data-testid": "rs-locks" }, h("legend", { text: "Locked parts this restore changes or removes: confirm each" }),
          r.locks.confirm_needed.map(k => h("label", { class: "small", style: "display:block" }, h("input", { type: "checkbox", "data-confirm": k, checked: conf.has(k) || null, onchange: preview }), " ", k))) : null,
        r.locks && r.locks.source_locks_available.length ? h("fieldset", {}, h("legend", { text: "Locks the source had (not applied unless chosen)" }),
          r.locks.source_locks_available.map(k => h("label", { class: "small", style: "display:block" }, h("input", { type: "checkbox", "data-restore-lock": k, checked: rl.has(k) || null, onchange: preview }), " ", k))) : null,
        r.omissions.length ? h("ul", { class: "small", "data-testid": "rs-omissions" }, r.omissions.map(o => h("li", { text: `Left out: ${o.what} ${o.id} at ${o.where} (${o.reason}); ${o.kept}` }))) : null,
        h("h5", { text: "Proposed changes" }), h("pre", { class: "small", "data-testid": "rs-changes", text: lines(r.changes).join("\n") || "None." }),
        r.provenance && r.provenance.length ? h("pre", { class: "small", "data-testid": "rs-provenance", text: r.provenance.map(x => `${x.key}: ${x.origin} from ${x.proposal}/${x.op} · ${x.verified ? "verified" : "not verified: " + x.reason}`).join("\n") }) : null,
        h("h5", { text: "Dependents (not changed by the restore)" }), h("pre", { class: "small", "data-testid": "rs-impact", text: lines(r.impact).join("\n") }),
        h("div", { class: "actions" },
          h("button", { type: "button", id: "rs-confirm", disabled: !r.can_commit, text: "Confirm restore", onclick: commit }),
          h("button", { type: "button", class: "secondary", id: "rs-cancel", text: "Cancel", onclick: () => { pseq++; stale(); msg.replaceChildren(h("p", { class: "small", text: "Cancelled. Nothing was changed." })); } })));
    } catch (e) { if (isAlive() && my === pseq) { stale(); msg.replaceChildren(errorBox(e)); } }
  };
  const commit = async () => {
    if (!shown || busy) return;
    if (isDirty()) { msg.replaceChildren(h("p", { class: "error", "data-testid": "rs-dirty", text: "This page has unsaved changes. Save or discard them first; nothing was restored." })); return; }
    busy = true;
    const sent = shown;
    try {
      const r = await api("POST", url, { ...sent.body, fingerprint: sent.fingerprint });
      if (!isAlive()) return;
      stale();
      msg.replaceChildren(h("p", { class: "ok", "data-testid": "rs-done", text: `Restored as ${kind} ${r.number}, revision ${r.revision} (${r.address}).` }));
      if (panel.reloadList) await panel.reloadList();
      route();  // the page shows the restored draft from the server
    } catch (e) {
      if (!isAlive()) return;
      stale();
      msg.replaceChildren(errorBox(new Error(`Not restored: ${e.message}. Nothing was changed; preview again.`)));
    } finally { busy = false; }
  };
  const panel = {
    root: h("section", { "data-testid": "restore" }, h("h4", { text: "Restore" }),
      h("p", { class: "small muted", text: "A restore never changes an approved or earlier version. It becomes the next revision of the open draft, or a new draft. Preview first; nothing is written until you confirm." }),
      h("div", { class: "actions" }, src, h("button", { type: "button", class: "secondary", id: "rs-parts-btn", text: "Choose parts", onclick: choose })),
      h("label", { class: "small", style: "display:block" }, whole, " Whole version"),
      kind === "plan" ? h("label", { class: "small", style: "display:block" }, remove, " Also remove items the source does not have (only in whole sections)") : null,
      parts, h("button", { type: "button", id: "rs-preview-btn", text: "Preview restore", onclick: preview }), msg, out),
    refresh: es => { const keep = src.value; src.replaceChildren(...es.filter(e => e.available !== false && !e.inconsistent).map(e => h("option", { value: e.address, text: verLabel(e) }))); if (keep) src.value = keep; },
    reloadList: null,
  };
  return panel;
}
