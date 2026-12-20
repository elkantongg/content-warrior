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

// CW-PARALLEL-VERSIONS-COMPARE-02 VC9: the comparison answer must have the shape the server builds for its kind (cw/versions.py plan_diff,
// direction_diff, brand_diff; cw/moodboards.py compare without "kind"). Returns null when valid, otherwise a short reason. Extra keys are tolerated.
function verCmpProblem(kind, d, want) {
  const obj = x => !!x && typeof x === "object" && !Array.isArray(x), strs = x => Array.isArray(x) && x.every(y => typeof y === "string");
  const ft = x => obj(x) && "from" in x && "to" in x, addRem = x => obj(x) && strs(x.added) && strs(x.removed);
  const words = x => obj(x) && (x.words === null ? typeof x.note === "string" : Array.isArray(x.words) && x.words.every(w => obj(w)
    && (w.op === "=" ? Number.isInteger(w.n) : (w.op === "+" || w.op === "-") && strs(w.words))));
  const items = x => obj(x) && strs(x.added) && strs(x.removed) && strs(x.moved)
    && Array.isArray(x.changed) && x.changed.every(c => obj(c) && typeof c.id === "string" && strs(c.fields));
  const marks = x => Array.isArray(x) && x.every(m => obj(m) && typeof m.id === "string"
    && Object.keys(m).every(k => k === "id" || (["locked", "origin", "provenance"].includes(k) && ft(m[k]))));
  const shape = {
    plan: D => obj(D.sections) && ["scenes", "cards", "shots", "tasks"].every(k => items(D.sections[k]) && marks(D.sections[k].marks))
      && obj(D.treatment) && Object.values(D.treatment).every(t => obj(t)
        && Object.entries(t).every(([k, x]) => k === "text" ? words(x) : ["source", "locked", "origin", "provenance"].includes(k) && ft(x)))
      && addRem(D.references) && (D.deliverables === null || ft(D.deliverables)) && strs(D.sources),
    direction: D => strs(D.choices) && (D.note === null || words(D.note)) && addRem(D.evidence_links),
    board: D => strs(D.parts) && obj(D.colours) && strs(D.colours.everywhere) && Array.isArray(D.colours.only) && D.colours.only.every(strs) && items(D.items),
    brand: D => obj(D.fields) && Object.values(D.fields).every(x => words(x) || ft(x)),
  }[kind];
  if (!obj(d)) return "empty answer";
  if (d.kind !== kind) return "it is for a different kind of record";
  if (want && (d.a !== want.a || d.b !== want.b)) return "it is for a different pair";
  if (!shape || !obj(d.differences)) return "no differences record";
  if (!shape(d.differences)) return "the differences record is incomplete or malformed";
  const pn = d.permissions_now;
  if (!obj(pn) || !obj(pn.pictures) || !obj(pn.references)) return "no availability";
  if (!Object.values(pn.pictures).every(u => obj(u) && typeof u.id === "string" && typeof u.available === "boolean")) return "malformed picture availability";
  if (!Object.values(pn.references).every(u => obj(u) && typeof u.key === "string" && typeof u.available === "boolean")) return "malformed reference availability";
  return null;
}

async function versionsDialog(kind, b, p, id, title) {
  // D.1R: requests are guarded. Each kind of request (page, view, comparison) has its own sequence; only the latest answer of a kind is
  // drawn, and its error only while it is the latest. One older-page request at a time. Nothing is drawn after the dialog closed.
  const base = verBase(kind, b, p, id), entries = [], seen = new Set();
  let alive = true, next = null, paging = false, vseq = 0, cseq = 0, onPaint = null, cmpSync = null;
  const ownNav = state.nav, ownEpoch = state.wsEpoch;  // VC2: the page that opened this dialog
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
    if (cmpSync) cmpSync();  // VC1: a repaint that replaced or removed a selected option invalidates the comparison
    more.hidden = next === null;
    if (onPaint) onPaint(entries);
  };
  const load = async () => {  // D.2R: true when the page was read and drawn (the restore panel reports a failed refresh)
    if (paging || !alive) return false;
    paging = true; more.disabled = true;
    try {
      const pg = await api("GET", base + (next !== null ? `?before=${next}` : ""));
      if (!alive) return;
      listMsg.replaceChildren();
      for (const e of pg.entries) if (!seen.has(e.address)) { seen.add(e.address); entries.push(e); }
      next = pg.next_before;
      head.textContent = `Current work: ${pg.pointers.current_work || "none"} · Approved: ${pg.pointers.approved || "none"} · ${pg.total} versions`;
      paint();
      return true;
    } catch (e) { if (alive) shown(listMsg, e); return false; }
    finally { paging = false; more.disabled = false; }
  };
  more.addEventListener("click", load);
  // CW-PARALLEL-VERSIONS-COMPARE-01 (docs/PARALLEL_VERSIONS_COMPARE.md VC1-VC3): the comparison names its exact pair, has one visible state,
  // is invalidated by any selection change, is drawn only for the latest request of a still-selected pair in a live dialog of the page that
  // opened it, is validated before drawing and shows today's source availability apart from the recorded content differences.
  const result = h("div", {}), cmpStatus = h("p", { class: "small", "data-testid": "ver-cmp-status", "aria-live": "polite" });
  const diff = h("section", { "data-testid": "ver-diff" }, cmpStatus, cmpMsg, result);
  let cmpPair = null;  // the pair the shown result or the pending request belongs to
  const owned = () => alive && state.nav === ownNav && state.wsEpoch === ownEpoch;
  const live = () => owned() && dlg.open && dlg.isConnected;
  const pairNow = () => ({ a: selA.value, b: selB.value });
  const cmpState = (st, text) => { cmpStatus.dataset.state = st; cmpStatus.textContent = text; };
  cmpState("idle", "Choose two versions and press Compare.");
  const cmpEnable = () => { cmp.disabled = !owned() || !selA.value || !selB.value; };
  const cmpDrop = (st, text) => { cseq++; cmpPair = null; cmpMsg.replaceChildren(); result.replaceChildren(); cmpState(st, text); cmpEnable(); };
  const staleOwner = () => cmpDrop("stale-owner", "The page behind this dialog changed (navigation, restore or workspace). Any comparison shown here was removed; close and reopen Versions to compare.");
  cmpSync = () => {
    if (!alive) return;
    if (!owned()) { if (cmpStatus.dataset.state !== "stale-owner") staleOwner(); return; }
    const p = pairNow();
    if (cmpPair && (cmpPair.a !== p.a || cmpPair.b !== p.b)) cmpDrop("idle", "Selection changed. Press Compare to compare the selected versions.");
    else cmpEnable();
  };
  const bad = why => { throw new Error(`The comparison answer could not be read (${why}); nothing is shown as compared.`); };
  const checkAnswer = (d, want) => {
    const why = verCmpProblem(kind, d, want);
    if (why) bad(why);
    return { pics: Object.values(d.permissions_now.pictures), refs: Object.values(d.permissions_now.references) };
  };
  const why = u => (typeof u.unavailable_reason === "string" && u.unavailable_reason) || "reason not recorded";
  const cmpNodes = (d, pics, refs) => {
    const lines = verLines(d.differences).filter(l => !l.endsWith(": (none)") && !l.endsWith(": null"));
    return [h("h4", { text: `Differences from ${d.a} to ${d.b} (read only)` }),
      h("p", { class: "small muted", text: "Recorded content differences between the two selected versions." }),
      h("pre", { class: "small", text: lines.length ? lines.join("\n") : "No recorded differences." }),
      h("p", { class: "small muted", text: pics.length || refs.length
        ? "Pictures and references these versions use, with their availability as read by this comparison (when it answered). It is not updated live, and it is not the permission or approval at the time of either version."
        : "These versions use no pictures or references." }),
      pics.length || refs.length ? h("ul", { class: "small", "data-testid": "ver-cmp-permissions" },
        pics.map(u => h("li", { "data-cmp-picture": u.id, "data-available": u.available ? "yes" : "no",
          text: u.available ? `Picture ${u.id}: available when compared (${typeof u.label === "string" && u.label ? u.label : "no label"})` : `Picture ${u.id}: not available when compared, ${why(u)}` })),
        refs.map(u => h("li", { "data-cmp-reference": u.key, "data-available": u.available ? "yes" : "no",
          text: u.available ? `Reference ${u.key}: available when compared` : `Reference ${u.key}: not available when compared, ${why(u)}` }))) : null];
  };
  const current = (my, want) => live() && my === cseq && cmpPair === want && selA.value === want.a && selB.value === want.b;
  const cmp = h("button", { type: "button", id: "ver-compare", text: "Compare", disabled: true, onclick: async () => {
    if (!live()) { if (alive) staleOwner(); return; }
    const want = pairNow();
    if (!want.a || !want.b) { cmpEnable(); return; }
    cmpDrop("loading", `Comparing ${want.a} with ${want.b}…`);
    const my = cseq;
    cmpPair = want;
    let d;
    try {
      d = await api("GET", `${base}/compare?a=${encodeURIComponent(want.a)}&b=${encodeURIComponent(want.b)}`);
    } catch (e) {
      if (!alive) return;
      if (!owned()) { staleOwner(); return; }
      if (!current(my, want)) return;
      cmpState("failed", `Comparison of ${want.a} with ${want.b} failed; nothing is shown as compared.`);
      shown(cmpMsg, e);
      return;
    }
    if (!alive) return;
    if (!owned()) { staleOwner(); return; }
    if (!current(my, want)) return;
    try {
      const { pics, refs } = checkAnswer(d, want), nodes = cmpNodes(d, pics, refs);
      cmpMsg.replaceChildren();
      result.replaceChildren(...nodes.filter(Boolean));
      cmpState("ready", `Compared ${d.a} with ${d.b} (read only).`);
    } catch (e) {
      result.replaceChildren();  // VC6: cmpPair stays the attempted pair, so a selection change turns this failure into idle
      cmpState("failed", `Comparison of ${want.a} with ${want.b} failed; nothing is shown as compared.`);
      cmpMsg.replaceChildren(errorBox(e));
    }
  } });
  for (const s of [selA, selB]) s.addEventListener("change", () => cmpSync());
  const rs = (kind === "plan" || kind === "direction") && p ? restorePanel(kind, b, p, base, () => alive, () => entries) : null;
  if (rs) onPaint = rs.refresh;
  const dlg = h("dialog", { class: "cw-dialog wide", "data-testid": "versions" }, h("h3", { text: `Versions: ${title}` }),
    h("p", { class: "small muted", text: "Viewing and comparing change nothing. Every revision and every approval, supersession or discard is kept. Pictures are shown by today's permission." }),
    head, listMsg, list, more, h("div", { class: "actions" }, selA, selB, cmp), diff, view, rs ? rs.root : null,
    h("form", { method: "dialog" }, h("button", { type: "submit", text: "Close" })));
  if (rs) rs.reloadList = async () => { entries.length = 0; seen.clear(); expanded.clear(); next = null; return load(); };
  // VC7: an actual ownership change (app.js ownerChanged at the nav/epoch increments) invalidates a ready or pending comparison at once.
  const onOwner = () => {
    if (!alive || !dlg.isConnected) { ownerWatchers.delete(onOwner); return; }
    if (!owned() && cmpStatus.dataset.state !== "stale-owner") staleOwner();
  };
  ownerWatchers.add(onOwner);
  dlg.addEventListener("close", () => { alive = false; cseq++; cmpPair = null; ownerWatchers.delete(onOwner); dlg.remove(); });
  document.body.append(dlg); dlg.showModal();
  await load();
  if (alive && entries.length > 1) { selA.value = entries[1].address; selB.value = entries[0].address; }
  if (alive) cmpSync();
  return dlg;
}

function versionsButton(kind, b, p, id, title) {
  return h("button", { type: "button", class: "secondary", "data-versions": kind, text: "Versions", onclick: () => versionsDialog(kind, b, p, id, title) });
}

// F4-D.2: restore a plan or direction version (docs/F4D2_ACCEPTANCE.md). Functional only. Nothing is written before "Confirm restore", and that
// sends exactly what the shown preview was made from, with its fingerprint; the server recomputes it and refuses when anything changed.
// D.2R (docs/F4D2R_ACCEPTANCE.md): every input a preview depends on invalidates it at once (sequence + disabled confirm); a preview is made from an
// immutable snapshot and drawn only while it is the latest; the parts list is drawn only for the source it was asked for; confirm sends only the
// preview it was drawn with, once; a commit's outcome is refused / done / done-but-refresh-failed / unknown, and an unknown one is checked against
// the history before anything else can be sent.
const RS_SECTIONS = [["scenes", "Script scenes", "script", "scenes", x => x.title], ["cards", "Storyboard cards", "storyboard", "cards", x => x.caption],
  ["shots", "Shots", "shot_list", "shots", x => x.subject], ["tasks", "Schedule tasks", "schedule", "tasks", x => x.title]];
const RS_GROUPS = ["typography", "colour", "composition", "rhythm", "transitions", "atmosphere", "note", "evidence_links"];

function restorePanel(kind, b, p, base, isAlive, getEntries) {
  const url = `/api/brands/${b}/projects/${p}/restore/${kind}`;
  const src = h("select", { id: "rs-source", "aria-label": "Restore from" }), whole = h("input", { type: "checkbox", id: "rs-whole" });
  const remove = h("input", { type: "checkbox", id: "rs-remove" }), order = h("input", { type: "checkbox", id: "rs-order" });
  const parts = h("div", { "data-testid": "rs-parts" });
  const msg = h("div", { "aria-live": "polite", "data-testid": "rs-msg" }), out = h("div", { "data-testid": "rs-preview" });
  let shown = null, pseq = 0, partsSeq = 0, committing = false, uncertain = null, reconciling = false;
  const confirmBtn = () => out.querySelector("#rs-confirm");
  // Invalidate the shown preview now: no older answer may draw, and the old confirm cannot be used. keepOut: lock choices stay visible.
  const invalidate = (keepOut) => { pseq++; shown = null; const c = confirmBtn(); if (c) c.disabled = true; if (!keepOut) out.replaceChildren(); };
  [src, whole, remove, order].forEach(x => x.addEventListener("change", () => { invalidate(); if (x === src) { partsSeq++; parts.replaceChildren(); } }));
  const box = (attrs, label) => { const i = h("input", { type: "checkbox", ...attrs, onchange: () => invalidate() }); return h("label", { class: "small", style: "display:block" }, i, " ", label); };
  const choose = async () => {
    if (!src.value) return;
    const my = ++partsSeq, addr = src.value;
    try {
      const x = await api("GET", `${base}/at?address=${encodeURIComponent(addr)}`);
      if (!isAlive() || my !== partsSeq || src.value !== addr) return;
      invalidate();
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
    } catch (e) { if (isAlive() && my === partsSeq && !(e instanceof StaleNavigation)) msg.replaceChildren(errorBox(e)); }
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
  // Everything the preview is made from, read at once when it starts (the destination is added from one fresh read).
  const snapshot = () => {
    const body = { source: src.value, selection: selection() };
    if (kind === "plan") {
      const sel = body.selection, secs = sel.whole ? RS_SECTIONS.map(x => x[0]) : (sel.sections || []);
      if (remove.checked) body.remove_absent = secs;
      if (order.checked) body.restore_order = secs;
      body.confirm_locked = [...out.querySelectorAll("[data-confirm]")].filter(x => x.checked).map(x => x.dataset.confirm);
      body.restore_locks = [...out.querySelectorAll("[data-restore-lock]")].filter(x => x.checked).map(x => x.dataset.restoreLock);
    }
    return JSON.parse(JSON.stringify(body));
  };
  const lines = x => verLines(x).filter(l => !l.endsWith(": (none)") && !l.endsWith(": null") && !l.endsWith(": false"));
  const previewBtn = h("button", { type: "button", id: "rs-preview-btn", text: "Preview restore", onclick: () => preview() });
  const preview = async () => {
    if (committing || uncertain) return;
    const my = ++pseq;
    shown = null;
    const old = confirmBtn(); if (old) old.disabled = true;
    msg.replaceChildren();
    const snap = snapshot();
    try {
      const pg = await api("GET", `${base}?limit=1`);  // the destination as it is now: the open draft and its revision, or none
      if (!isAlive() || my !== pseq) return;
      const cur = pg.pointers.current_work, m = cur && cur.match(/^[a-z]+:([a-z]{2}_[0-9a-f]{16})@([0-9]+)$/);
      const body = Object.freeze({ ...snap, destination: m ? { draft: m[1], revision: Number(m[2]) } : { draft: null } });
      const r = await api("POST", `${url}/preview`, body);
      if (!isAlive() || my !== pseq) return;
      const mine = { body, fingerprint: r.fingerprint, source: r.source };
      shown = mine;
      const conf = new Set(body.confirm_locked || []), rl = new Set(body.restore_locks || []);
      const req = r.blockers.filter(x => x.required && Object.keys(x.required).length);
      const relock = () => { invalidate(true); preview(); };
      const moved = new Set((r.locks && r.locks.moved) || []);
      out.replaceChildren(
        h("p", { "data-testid": "rs-what", text: `From ${r.source.address} (${r.source.label}) into ${r.destination.creates_draft ? `a new draft (number ${r.destination.number})` : `draft ${r.destination.number}, revision ${r.destination.revision}`}; base: ${r.base}.` }),
        h("p", { class: "small", "data-testid": "rs-mode", text: r.order_from_source && r.order_from_source.length ? `Source order taken in: ${r.order_from_source.join(", ")}${(r.remove_absent || []).length ? `; exactly the source (items and order) in: ${r.remove_absent.join(", ")}` : ""}.` : "Merge: restored items replace current ones in place; the current order is kept." }),
        r.blockers.length ? h("ul", { class: "error", "data-testid": "rs-blockers" }, r.blockers.map(x => h("li", { "data-blocker": x.kind, text: x.message }))) : null,
        req.length ? h("button", { type: "button", class: "link", id: "rs-add-required", text: "Add the required items to the selection", onclick: () => {
          for (const x of req) for (const [sec, ids] of Object.entries(x.required)) for (const id of ids) { const c = parts.querySelector(`[data-item="${sec}:${id}"]`); if (c) c.checked = true; }
          invalidate(); preview(); } }) : null,
        r.locks && r.locks.confirm_needed.length ? h("fieldset", { "data-testid": "rs-locks" }, h("legend", { text: "Locked parts this restore changes, moves or removes: confirm each" }),
          r.locks.confirm_needed.map(k => h("label", { class: "small", style: "display:block" }, h("input", { type: "checkbox", "data-confirm": k, checked: conf.has(k) || null, onchange: relock }), " ", k, moved.has(k) ? " (moved)" : ""))) : null,
        r.locks && r.locks.source_locks_available.length ? h("fieldset", {}, h("legend", { text: "Locks the source had (not applied unless chosen)" }),
          r.locks.source_locks_available.map(k => h("label", { class: "small", style: "display:block" }, h("input", { type: "checkbox", "data-restore-lock": k, checked: rl.has(k) || null, onchange: relock }), " ", k))) : null,
        r.omissions.length ? h("ul", { class: "small", "data-testid": "rs-omissions" }, r.omissions.map(o => h("li", { text: `Left out: ${o.what} ${o.id} at ${o.where} (${o.reason}); ${o.kept}` }))) : null,
        h("h5", { text: "Proposed changes" }), h("pre", { class: "small", "data-testid": "rs-changes", text: lines(r.changes).join("\n") || "None." }),
        r.permissions && r.permissions.length ? h("pre", { class: "small", "data-testid": "rs-permissions", text: r.permissions.map(x => `${x.what} ${x.id} at ${x.where}: ${x.decision} (now ${x.now})`).join("\n") }) : null,
        r.provenance && r.provenance.length ? h("pre", { class: "small", "data-testid": "rs-provenance", text: r.provenance.map(x => `${x.key}: ${x.origin} from ${x.proposal}/${x.op} · ${x.verified ? "verified" : "not verified: " + x.reason}`).join("\n") }) : null,
        h("h5", { text: "Dependents (not changed by the restore)" }), h("pre", { class: "small", "data-testid": "rs-impact", text: lines(r.impact).join("\n") }),
        h("div", { class: "actions" },
          h("button", { type: "button", id: "rs-confirm", disabled: !r.can_commit, text: "Confirm restore", onclick: () => commit(mine) }),
          h("button", { type: "button", class: "secondary", id: "rs-cancel", text: "Cancel", onclick: () => {
            if (committing) { msg.replaceChildren(h("p", { class: "small", "data-testid": "rs-sent", text: "The restore was already sent and cannot be cancelled; its outcome follows." })); return; }
            invalidate(); msg.replaceChildren(h("p", { class: "small", text: "Cancelled. Nothing was changed." })); } })));
    } catch (e) { if (isAlive() && my === pseq) { invalidate(); if (!(e instanceof StaleNavigation)) msg.replaceChildren(errorBox(e)); } }
  };
  const refreshAfter = async (r) => {
    let ok = true, why = "";
    try { if (panel.reloadList) ok = (await panel.reloadList()) !== false; } catch (e) { ok = false; why = e.message; }
    try { route(); } catch (e) { ok = false; why = why || e.message; }  // the page shows the restored draft from the server
    if (!ok && isAlive()) msg.append(h("p", { class: "error", "data-testid": "rs-refresh-failed", text: `The restore was made (${r.address}), but refreshing the history failed${why ? ` (${why})` : ""}. Reload the page to see it.` }));
  };
  const unknown = (mine, e) => {
    uncertain = mine; previewBtn.disabled = true; out.replaceChildren();
    if (!isAlive()) return;
    msg.replaceChildren(h("div", { class: "error", role: "alert", "data-testid": "rs-uncertain",
      text: `The restore was sent, but its outcome is unknown (${e.message || e}). It may or may not have been written. Check the history before trying again.` }),
      h("button", { type: "button", id: "rs-reconcile", text: "Check outcome", onclick: reconcile }));
  };
  // F4-D.3: an uncertain commit is reconciled by its own operation receipt (docs/F4D3_ACCEPTANCE.md §2). The check is ordered against that commit on the
  // server: applied (its receipt and address) or not applied (fenced, so a late arrival is refused). An unchanged pointer proves nothing; nothing is resent.
  const reconcile = async () => {
    const mine = uncertain;
    if (!mine || reconciling) return;
    reconciling = true;
    try {
      const r = await api("POST", `${url}/operations/${mine.op}/check`, {});
      if (!isAlive()) return;
      if (r.outcome === "unknown") { msg.append(h("p", { class: "small", "data-testid": "rs-still-unknown", text: r.message })); return; }
      uncertain = null; previewBtn.disabled = false;
      const n = r.outcome === "applied" ? (r.address.match(/@([0-9]+)$/) || [])[1] : null;
      const text = r.outcome === "applied" ? `Restored (found by its receipt): ${r.address}, revision ${n}.`
        : `Not restored: this restore (${mine.op}) was not applied, and it can no longer be applied. You can preview again.`;
      msg.replaceChildren(h("p", { class: "small", "data-testid": "rs-reconciled", "data-outcome": r.outcome, text }));
      if (r.outcome === "applied") await refreshAfter(r);
    } catch (err) {
      if (isAlive()) msg.append(errorBox(new Error(`Could not check the outcome (${err.message}). It is still unknown; check again.`)));
    } finally { reconciling = false; }
  };
  const commit = async (mine) => {
    if (committing || uncertain || !mine || shown !== mine) return;
    if (isDirty()) { msg.replaceChildren(h("p", { class: "error", "data-testid": "rs-dirty", text: "This page has unsaved changes. Save or discard them first; nothing was restored." })); return; }
    committing = true; shown = null;
    const c = confirmBtn(); if (c) c.disabled = true;
    previewBtn.disabled = true;
    msg.replaceChildren(h("p", { class: "small", "data-testid": "rs-sending", text: "Restoring…" }));
    let r;
    try {
      mine.op = mine.op || ("ro_" + Array.from(crypto.getRandomValues(new Uint8Array(8)), x => x.toString(16).padStart(2, "0")).join(""));  // one id per dispatch
      r = await api("POST", url, { ...mine.body, fingerprint: mine.fingerprint, operation: mine.op });
    } catch (e) {
      committing = false;
      if (e instanceof ApiError && e.status >= 400 && e.status < 500) {  // refused: the server's transaction wrote nothing
        previewBtn.disabled = false; out.replaceChildren();
        if (isAlive()) msg.replaceChildren(errorBox(new Error(`Not restored: ${e.message}. Nothing was changed; preview again.`)));
        return;
      }
      unknown(mine, e);  // network failure, server error or a changed workspace: the outcome cannot be told from this answer
      return;
    }
    committing = false;
    if (!r || typeof r.address !== "string") { unknown(mine, new Error("the answer could not be read")); return; }
    previewBtn.disabled = false; out.replaceChildren();
    if (isAlive()) msg.replaceChildren(h("p", { class: "ok", "data-testid": "rs-done", text: `Restored as ${kind} ${r.number}, revision ${r.revision} (${r.address}).` }));
    await refreshAfter(r);
  };
  const panel = {
    root: h("section", { "data-testid": "restore" }, h("h4", { text: "Restore" }),
      h("p", { class: "small muted", text: "A restore never changes an approved or earlier version. It becomes the next revision of the open draft, or a new draft. Preview first; nothing is written until you confirm." }),
      h("div", { class: "actions" }, src, h("button", { type: "button", class: "secondary", id: "rs-parts-btn", text: "Choose parts", onclick: choose })),
      h("label", { class: "small", style: "display:block" }, whole, " Whole version"),
      kind === "plan" ? h("p", { class: "small muted", text: "Without the options below a restore merges: restored items replace current ones in place and the current order stays. Whole version with the first option is the exact historical version." }) : null,
      kind === "plan" ? h("label", { class: "small", style: "display:block" }, remove, " Make whole sections exactly the source's: remove items it does not have and take its order") : null,
      kind === "plan" ? h("label", { class: "small", style: "display:block" }, order, " Take the source order in whole sections (keeps items the source does not have)") : null,
      parts, previewBtn, msg, out),
    refresh: es => {
      const keep = src.value;
      src.replaceChildren(...es.filter(e => e.available !== false && !e.inconsistent).map(e => h("option", { value: e.address, text: verLabel(e) })));
      if (keep) src.value = keep;
      if (src.value !== keep) { invalidate(); partsSeq++; parts.replaceChildren(); }
    },
    reloadList: null,
  };
  return panel;
}
