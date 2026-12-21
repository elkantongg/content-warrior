// Content Warrior F4-D.3: plan and direction editors inside a project conversation, and pinned references (docs/F4D3_ACCEPTANCE.md).
// The page editors themselves (PlanEditor, Consult) are mounted here with a scope; they save the same records through the same routes, naming the scope
// and this conversation, and the server refuses anything outside the scope or made on an older revision. Several records may be open at once
// (state.editors, keyed kind:id); the same record twice focuses the first. Nothing here sends a message, and opening writes nothing.
// Safety rule as in app.js: data is written with textContent / DOM properties only. Functional only; no redesign.
"use strict";

const IE_TAB = { treatment: "treatment", scenes: "script", cards: "storyboard", shots: "shot_list", tasks: "schedule" };
const IE_ITEM = { sc: ["scenes", "Scene"], sb: ["cards", "Card"], sh: ["shots", "Shot"], tk: ["tasks", "Task"] };
const IE_SECTION_TEXT = { treatment: "Treatment", scenes: "Script scenes", cards: "Storyboard cards", shots: "Shot list", tasks: "Schedule tasks" };
const IE_GROUPS = ["typography", "colour", "composition", "rhythm", "transitions", "atmosphere", "note", "evidence_links"];
const RR_STATE_TEXT = { current: "Current", changed_since: "Changed since", superseded: "Superseded", gone: "Gone", withdrawn: "Withdrawn", inconsistent: "Inconsistent (history differs)" };

function ieScopeObj(s) {
  if (!s) return null;
  const [k, v] = [s.slice(0, s.indexOf(":")), s.slice(s.indexOf(":") + 1)];
  if (k === "group") return { group: v };
  if (k === "field") return { field: v };
  if (k === "section") return { section: v };
  return { section: IE_ITEM[v.slice(0, 2)][0], item: v };
}
function ieScopeText(kind, s, ct) {
  if (!s) return kind === "plan" ? "whole plan" : "whole direction";
  const [k, v] = [s.slice(0, s.indexOf(":")), s.slice(s.indexOf(":") + 1)];
  if (k === "group") return `group: ${v.replace(/_/g, " ")}`;
  if (k === "field") return `treatment field: ${(FIELD_TEXT[v] || v).toLowerCase()}`;
  if (k === "section") return IE_SECTION_TEXT[v].toLowerCase();
  const [sec, word] = IE_ITEM[v.slice(0, 2)], list = ct ? ieList(ct, sec) : [], i = list.findIndex(x => x.id === v);
  return `${word.toLowerCase()} ${i >= 0 ? i + 1 : "?"} (${v})`;
}
function ieCanon(x) { return JSON.stringify(x, (k, v) => v && typeof v === "object" && !Array.isArray(v) ? Object.fromEntries(Object.keys(v).sort().map(k2 => [k2, v[k2]])) : v); }
function ieList(ct, sec) { return { scenes: ct.script.scenes, cards: ct.storyboard.cards, shots: ct.shot_list.shots, tasks: ct.schedule.tasks }[sec]; }
function ieScopeOptions(kind, snap) {
  if (kind === "direction") return [["", "Whole direction"], ...IE_GROUPS.map(g => [`group:${g}`, `Group: ${g.replace(/_/g, " ")}`])];
  const ct = snap.content, out = [["", "Whole plan"], ["section:treatment", "Treatment (fields and references)"]];
  for (const f of Object.keys(ct.treatment.fields)) out.push([`field:${f}`, `Treatment field: ${FIELD_TEXT[f] || f}`]);
  for (const sec of ["scenes", "cards", "shots", "tasks"]) {
    out.push([`section:${sec}`, IE_SECTION_TEXT[sec]]);
    ieList(ct, sec).forEach((x, i) => out.push([`item:${x.id}`, `· ${IE_ITEM[x.id.slice(0, 2)][1]} ${i + 1}${x.title || x.caption || x.subject ? ": " + (x.title || x.caption || x.subject).slice(0, 40) : ""} (${x.id})`]));
  }
  return out;
}

async function ieConversation(b, conv) {
  const p = conv.project_id;
  if (!p) return { el: h("div", { hidden: "hidden" }), buttons: [], place: () => {} };  // workspace conversations: the board only (RR-e)
  const pUrl = `/api/brands/${b}/projects/${p}`, rUrl = `/api/brands/${b}/conversations/${conv.id}/record-refs`;
  let R = { refs: [], saved_here: [] }, thread = null;
  const load = async () => { R = await api("GET", rUrl); };
  await load();
  const msg = h("div", { "aria-live": "polite", "data-testid": "ie-msg" }), chooser = h("div", { "data-testid": "ie-chooser-box" });
  const list = h("div", { class: "ie-list", "data-testid": "conv-editors" });
  const el = h("section", { class: "ie-inline" }, msg, chooser, list);
  const fail = e => { if (!(e instanceof StaleNavigation)) mbPut(msg, errorBox(e)); };
  const act = fn => async e => { const t = e.currentTarget; t.disabled = true; try { await fn(); } catch (x) { fail(x); } t.disabled = false; };
  const mine = () => (state.editors || []).filter(x => x.b === b && x.conv === conv.id);
  const alive = X => (state.editors || []).includes(X) && X.epoch === state.wsEpoch;
  const opening = new Set();

  // ---- one editor
  // F4-D.3R (docs/F4D3R_ACCEPTANCE.md Q): one operation at a time per editor (X.op: save | reload | check; a Refresh may run beside a Save and its answer is
  // then ignored), answers older than the editor's base are ignored, an edit counter (X.gen) keeps text typed while a reload was on its way, and a save
  // whose answer is lost or unreadable is "outcome unknown" until checked against the stored revision. Nothing is resent automatically.
  const paintHead = X => {
    const E = X.E, dirty = !!(E && E.dirty);
    X.baseEl.textContent = `editing revision ${X.base}`;
    X.dirtyEl.textContent = dirty ? "Unsaved changes" : "";
    X.el.dataset.dirty = dirty ? "yes" : "no"; X.el.dataset.stale = X.stale ? "yes" : "no"; X.el.dataset.base = X.base;
    X.el.dataset.op = X.op || ""; X.el.dataset.uncertain = X.uncertain ? "yes" : "no";
    X.saveBtn.disabled = !dirty || X.stale || !!X.op || !!X.uncertain;
    X.refreshBtn.disabled = X.op === "save" || X.op === "reload" || X.op === "check" || !!X.uncertain;
    X.reloadBtn.disabled = !!X.op;
    X.stateEl.textContent = X.uncertain ? `Outcome unknown: the save of revision ${X.uncertain.base} was sent but its answer was lost. Check the outcome before saving again; nothing is resent by itself.`
      : X.stale ? `Stale: ${X.newer ? `revision ${X.newer} exists` : "this record changed"}. Your unsaved changes stay here; this editor cannot save over newer work.`
      : X.op === "save" ? "Saving…" : X.savedRev ? `Saved revision ${X.savedRev} here.` : "";
    X.reloadBtn.hidden = !X.stale;
    X.checkBtn.hidden = !X.uncertain;
    X.checkBtn.disabled = !!X.op;
  };
  const recordUrl = X => X.kind === "plan" ? `${pUrl}/planning/plans/${X.id}` : `${pUrl}/consultation/directions/${X.id}`;
  const grantFor = (kind, id, scope) => api("GET", `/api/brands/${b}/conversations/${conv.id}/edit-grant?kind=${kind}&record=${id}&scope=${encodeURIComponent(scope)}`);
  const build = async (kind, scope, epoch) => {
    let E, rec, key, ct = null;
    if (kind === "plan") {
      const [data, opts] = await Promise.all([api("GET", `${pUrl}/planning`), api("GET", "/api/planning/options")]);
      rec = data.plans.find(x => x.status === "draft");
      if (!rec) throw new Error("This project has no draft plan, so there is nothing to edit here. Start one on the plan page; opening an editor creates nothing.");
      E = new PlanEditor(b, p, data, opts, rec.id); ct = rec.content;
    } else {
      const data = await api("GET", `${pUrl}/consultation`);
      rec = data.directions.find(x => x.status === "draft");
      if (!rec) throw new Error("This project has no draft direction, so there is nothing to edit here. Start one on the consultation page; opening an editor creates nothing.");
      E = new Consult(b, p, data); E.links = await new MoodLinks(b, p, {}).load();
    }
    key = `${kind}:${rec.id}`;
    if (scope.startsWith("item:") && !ieList(ct, IE_ITEM[scope.slice(5, 7)][0]).some(x => x.id === scope.slice(5))) throw new Error(`${scope.slice(5)} is not in this draft any more.`);
    const g = await grantFor(kind, rec.id, scope);  // G-a: the server binds this editor's scope to the record, conversation and base revision
    const label = `${kind === "plan" ? "Plan" : "Direction"} ${rec.number} (draft)`, stext = ieScopeText(kind, scope, ct);
    const X = { key, kind, id: rec.id, b, conv: conv.id, scope, E, epoch, number: rec.number, base: rec.revision, stale: g.revision !== rec.revision, saving: false,
      savedRev: null, newer: g.revision !== rec.revision ? g.revision : null, grant: g.revision === rec.revision ? g.grant : null, op: null, gen: 0, uncertain: null, seq: 0,
      name: `the ${kind} editor “${label} · ${stext}”` };
    X.baseEl = h("span", { class: "small muted", "data-ie-base": "" });
    X.dirtyEl = h("span", { class: "unsaved", "data-ie-dirty": "" });
    X.stateEl = h("span", { class: "small", "data-ie-state": "" });
    X.saveBtn = h("button", { type: "button", class: "small", "data-ie-save": key, text: "Save", onclick: () => save(X) });
    X.refreshBtn = h("button", { type: "button", class: "secondary small", "data-ie-refresh": key, text: "Refresh", onclick: act(() => refresh(X)) });
    X.reloadBtn = h("button", { type: "button", class: "secondary small", "data-ie-reload": key, hidden: "hidden", text: "Load the newer revision (discards unsaved changes here)", onclick: act(() => reload(X, true)) });
    X.checkBtn = h("button", { type: "button", class: "secondary small", "data-ie-check": key, hidden: "hidden", text: "Check outcome", onclick: act(() => check(X)) });
    X.msg = h("div", { "aria-live": "polite", "data-ie-msg": key });
    const host = { scope: ieScopeObj(scope), conv: conv.id,
      bind: E2 => { E2.saveBtn = X.saveBtn; E2.approveBtn = h("button"); E2.unsaved = X.dirtyEl; },
      dirtied: () => { X.gen++; if (X.el) paintHead(X); },
      filter: panel => ieFilter(X, panel) };
    E.host = host;
    if (kind === "plan") E.mem = { tab: scope ? IE_TAB[scope.startsWith("field:") ? "treatment" : (scope.startsWith("item:") ? IE_ITEM[scope.slice(5, 7)][0] : scope.slice(8))] : (planMemory[p] || {}).tab || "treatment" };
    else E.mem = { ...(consultMemory[p] || { asset: null, shot: 0 }), tab: scope ? (["note", "evidence_links"].includes(scope.slice(6)) ? "evidence" : scope.slice(6)) : ((consultMemory[p] || {}).tab || "typography") };
    X.el = h("section", { class: "block ie-editor", "data-editor": key, "data-kind": kind, "data-scope": scope, tabindex: "-1" },
      h("div", { class: "ml-head ie-head" }, h("strong", { "data-ie-record": rec.id, text: label }), " ", h("span", { class: "small", "data-ie-scope-text": "", text: `· scope: ${stext}` }), " ", X.baseEl, " ", X.dirtyEl,
        h("span", { class: "small muted", text: " The same record as on its own page. Messages do not change it, and it is not sent with them." }),
        h("div", { class: "actions" }, X.saveBtn, X.refreshBtn, X.reloadBtn, X.checkBtn,
          h("button", { type: "button", class: "secondary small", "data-ie-close": key, text: "Close editor", onclick: act(() => close(X)) })), X.stateEl), X.msg, E.root);
    await E.mount();
    if (kind === "direction") {
      E.status.remove();
      if (scope) E.tabs.querySelectorAll("[data-tab]").forEach(t => { t.hidden = t.dataset.tab !== E.mem.tab; });
    }
    X.gen = 0;
    paintHead(X);
    return X;
  };
  const open = async (kind, scope) => {
    const have = mine().find(x => x.kind === kind);
    if (have) {  // one editor per record: the draft of this kind is already open here (E10)
      have.el.scrollIntoView({ block: "nearest" }); have.el.focus();
      return mbPut(msg, h("p", { class: "small", "data-testid": "ie-focused", text: `${have.name.replace(/^the /, "The ")} is already open here. Close it to open the record with another scope.` }));
    }
    if (opening.has(kind)) return;
    opening.add(kind);
    const epoch = state.wsEpoch, shown = state.shownHash;
    try {
      const X = await build(kind, scope, epoch);
      if (epoch !== state.wsEpoch || shown !== state.shownHash || mine().some(x => x.key === X.key)) return;  // a newer page or editor owns this place
      state.editors = [...(state.editors || []), X];
      mlHold(); draw(); mbPut(msg); mbPut(chooser);
      X.el.scrollIntoView({ block: "nearest" }); X.el.focus();
    } finally { opening.delete(kind); }
  };
  const bodyOf = X => {
    const E = X.E;
    const body = X.kind === "plan" ? { revision: E.plan.revision, deliverables: E.work.deliverables, content: E.work.content }
      : { revision: E.dir.revision, choices: E.work, note: E.note, evidence_links: E.extra };
    const scope = ieScopeObj(X.scope);
    if (scope) body.scope = scope;
    body.made_in = conv.id;
    body.grant = X.grant;
    return body;
  };
  const sentOf = body => body.content !== undefined ? { deliverables: body.deliverables, content: body.content } : { choices: body.choices, note: body.note };
  const adopt = async (X, r, typed) => {  // a saved revision becomes this editor's base; text typed since the request stays
    const E = X.E;
    X.base = r.revision; X.savedRev = r.revision; X.stale = false; X.newer = null;
    if (X.kind === "plan") { E.replacePlan(r); if (!typed) { E.reset(); await E.mount(); } }
    else { E.dir = E.draft = r; if (!typed) { E.work = clone(r.choices); E.note = r.note; E.extra = clone(r.evidence_links); E.dirty = false; } E.paint(); }
  };
  const save = async X => {
    const E = X.E;
    if (X.op || X.stale || X.uncertain || !E.dirty) return;
    if (!X.grant) { X.stale = true; paintHead(X); return mbPut(X.msg, errorBox(new Error("This editor has no editing grant for the current revision. Refresh or reload it; your text stays."))); }
    X.op = "save"; X.seq++; paintHead(X);
    const body = bodyOf(X);
    body.operation = "eo_" + [...crypto.getRandomValues(new Uint8Array(8))].map(x => x.toString(16).padStart(2, "0")).join("");  // F4-D.4 U1: this dispatch's own id
    const sent = JSON.stringify([body.deliverables, body.content, body.choices, body.note, body.evidence_links]), gen0 = X.gen, base = body.revision;
    let r;
    try {
      r = await api("PUT", recordUrl(X), body);
      if (!r || typeof r.revision !== "number") throw new TypeError("the answer could not be read");
    } catch (e) {
      X.op = null;
      if (e instanceof StaleNavigation) return;
      if (!alive(X)) return;
      if (e instanceof ApiError && e.status >= 400 && e.status < 500) {  // Q-c: a definitive refusal; nothing was written
        const m = /changed since revision [0-9]+ \(now ([0-9]+)\)/.exec(e.message || "");
        if (e.status === 409 && m) { X.stale = true; X.newer = Number(m[1]); }
        mbPut(X.msg, errorBox(new Error(`Not saved: ${e.message}. Your edits are still in this editor.`)));
      } else {  // Q-c: lost, unreadable or a server error: the save may have been written
        X.uncertain = { base, op: body.operation, sent: ieCanon(sentOf(body)) };
        mbPut(X.msg, h("p", { class: "error", "data-ie-uncertain": "", text: `Outcome unknown (${e.message || e}). The save may or may not have been written. Your edits are still here. Check the outcome before saving again.` }));
      }
      paintHead(X);
      return;
    }
    X.op = null;
    if (!alive(X)) { refreshThread(); return; }  // closed or left while saving: the save happened; nothing is drawn into a gone editor
    const E2 = X.E, now = X.kind === "plan" ? [E2.work.deliverables, E2.work.content] : [undefined, undefined, E2.work, E2.note, E2.extra];
    const typed = X.gen !== gen0 || JSON.stringify(X.kind === "plan" ? [...now, undefined, undefined, undefined] : now) !== sent;
    X.grant = r.edit_grant || null;
    await adopt(X, r, typed);
    mbPut(X.msg, h("p", { class: "small", "data-ie-saved": r.revision, text: `Saved revision ${r.revision} from this conversation.${typed ? " What you typed meanwhile is still unsaved." : ""}` }));
    paintHead(X); refreshThread();
    void base;
  };
  const current = async X => {
    const r = await api("GET", recordUrl(X).replace(/\/consultation\/directions\/.*/, "/consultation"));
    return X.kind === "plan" ? r : r.directions.find(d => d.id === X.id);
  };
  const refresh = async X => {
    if (X.op === "save" || X.op === "reload" || X.op === "check" || X.uncertain) return;
    const seq = X.seq, base = X.base;
    const rec = await current(X);
    if (!alive(X)) return;
    if (X.seq !== seq || X.base !== base || (rec && rec.revision < X.base)) return;  // Q-b: a save happened meanwhile; this answer is older
    if (!rec || rec.status !== "draft") {
      X.stale = true; X.newer = null; paintHead(X);
      return mbPut(X.msg, h("p", { class: "error", "data-ie-closed-record": "", text: `This draft is ${rec ? rec.status : "gone"} now and cannot be edited here. Your unsaved changes stay visible; close the editor when done.` }));
    }
    if (rec.revision === X.base) { X.stale = false; paintHead(X); return mbPut(X.msg, h("p", { class: "small", "data-ie-uptodate": "", text: `Up to date: revision ${rec.revision}.` })); }
    if (X.E.dirty) { X.stale = true; X.newer = rec.revision; paintHead(X); return mbPut(X.msg, h("p", { class: "small", text: `Revision ${rec.revision} exists. Your unsaved changes are kept; loading it discards them.` })); }
    await reload(X, false);
  };
  const reload = async (X, ask) => {
    if (X.op) return;
    if (ask && X.E.dirty && !(await confirmDiscard(`${X.name} (loading the newer revision discards them)`))) return;
    const gen0 = X.gen, base = X.base;
    X.op = "reload"; paintHead(X);
    let Y;
    try { Y = await build(X.kind, X.scope, X.epoch); } finally { X.op = null; if (alive(X)) paintHead(X); }
    if (!alive(X)) return;
    if (Y.key !== X.key) { mbPut(X.msg, errorBox(new Error("The draft of this project is now another record; close this editor and open the new one."))); return; }
    if (Y.base < X.base || X.base !== base) return;  // Q-b: older than what this editor already has
    if (X.gen !== gen0) {  // Q-b: typed while the reload was on its way: keep the text, the editor is stale
      X.stale = true; X.newer = Y.base; paintHead(X);
      return mbPut(X.msg, h("p", { class: "small", "data-ie-kept": "", text: `Revision ${Y.base} arrived after you typed; your new text is kept and not replaced. Load it again to discard your text.` }));
    }
    state.editors = state.editors.map(x => x === X ? Y : x);
    X.el.replaceWith(Y.el);
    mbPut(Y.msg, h("p", { class: "small", "data-ie-loaded": Y.base, text: `Loaded revision ${Y.base}.` }));
  };
  const check = async X => {  // F4-D.4 U2: the operation's own receipt decides (applied, or fenced now so it can never land); nothing is resent
    if (X.op || !X.uncertain) return;
    const u = X.uncertain, gen0 = X.gen;
    X.op = "check"; paintHead(X);
    try {
      const r = await api("POST", `/api/brands/${b}/conversations/${conv.id}/edit-receipts/${u.op}/check`, { kind: X.kind, record: X.id, revision: u.base });
      if (!alive(X)) return;
      if (r.outcome === "unknown") {
        mbPut(X.msg, h("p", { class: "small", "data-ie-checked": "unknown", text: `Still unknown: ${r.message} Your edits are still here.` }));
        return;
      }
      const rec = await current(X);
      if (!alive(X)) return;
      X.uncertain = null;
      if (r.outcome === "applied") {
        const next = r.revision;
        const typed = X.gen !== gen0 || (X.kind === "plan" ? ieCanon({ deliverables: X.E.work.deliverables, content: X.E.work.content }) : ieCanon({ choices: X.E.work, note: X.E.note })) !== u.sent;
        if (rec && rec.revision === next && rec.status === "draft") {
          const g = await grantFor(X.kind, X.id, X.scope);
          X.grant = g.revision === next ? g.grant : null;
          await adopt(X, rec, typed);
        } else { X.base = next; X.savedRev = next; X.stale = true; X.newer = rec ? rec.revision : null; }
        mbPut(X.msg, h("p", { class: "small", "data-ie-checked": "applied", text: `Saved: this editor's save is revision ${next} (from its own receipt).` }));
        refreshThread();
      } else if (rec && rec.status === "draft" && rec.revision === u.base) {
        mbPut(X.msg, h("p", { class: "small", "data-ie-checked": "not_applied", text: `Not saved: that save was not applied, and it can no longer be applied. The record is still at revision ${u.base}. Your edits are here; Save sends them once.` }));
      } else {
        X.stale = true; X.newer = rec ? rec.revision : null;
        mbPut(X.msg, h("p", { class: "small", "data-ie-checked": "not_applied", "data-ie-other": "", text: `Not saved: that save was not applied, and it can no longer be applied. Another save changed the record (${rec ? `now revision ${rec.revision}` : "the draft is gone"}). Your edits are kept; the editor is stale.` }));
      }
    } catch (e) {
      if (e instanceof StaleNavigation || !alive(X)) return;
      mbPut(X.msg, h("p", { class: "error", "data-ie-checked": "unknown", text: `Still unknown: the check could not be completed (${e.message || e}). Your edits are still here; check again.` }));
    } finally { X.op = null; if (alive(X)) paintHead(X); }
  };
  const close = async X => {
    if (X.E.dirty && !(await confirmDiscard(X.name))) return;
    state.editors = (state.editors || []).filter(x => x !== X);
    X.el.remove();
  };
  const draw = () => mbPut(list, mine().map(x => x.el));

  // ---- choosers (read only: nothing is written until Open or Pin)
  const kindSel = id => h("select", { id, "aria-label": "Record" }, h("option", { value: "plan", text: "Production plan (draft)" }), h("option", { value: "direction", text: "Creative direction (draft)" }));
  const editChooser = async () => {
    if (chooser.querySelector("[data-testid=ie-chooser]")) return mbPut(chooser);
    const k = kindSel("ie-kind"), sc = h("select", { id: "ie-scope", "aria-label": "Editing scope" }), info = h("p", { class: "small muted" });
    const fill = async () => {
      sc.replaceChildren(); info.textContent = "";
      const want = k.value;
      try {
        const snap = want === "plan" ? ((await api("GET", `${pUrl}/planning`)).plans.find(x => x.status === "draft") || null)
          : ((await api("GET", `${pUrl}/consultation`)).directions.find(x => x.status === "draft") || null);
        if (k.value !== want) return;
        if (!snap) { info.textContent = `No draft ${want} in this project. Start one on its own page; nothing is created here.`; return; }
        info.textContent = `${want === "plan" ? "Plan" : "Direction"} ${snap.number}, revision ${snap.revision}.`;
        sc.replaceChildren(...ieScopeOptions(want, snap).map(([v, t]) => h("option", { value: v, text: t })));
      } catch (e) { fail(e); }
    };
    k.addEventListener("change", fill);
    mbPut(chooser, h("div", { class: "block mb-panel", "data-testid": "ie-chooser" }, h("p", { class: "small", text: "Edit a draft here, whole or one part. Saving writes the same record as its page." }),
      h("div", { class: "mb-row" }, k, sc, h("button", { type: "button", id: "ie-go", text: "Open editor", onclick: act(() => sc.options.length ? open(k.value, sc.value) : null) })), info));
    await fill();
  };
  const pinChooser = async () => {  // F4-D.3R N: every retained version is reachable through "Show older versions"; answers are guarded by sequence
    if (chooser.querySelector("[data-testid=rr-chooser]")) return mbPut(chooser);
    const k = kindSel("rr-kind"), ver = h("select", { id: "rr-version", "aria-label": "Version" }), sc = h("select", { id: "rr-scope", "aria-label": "Part" }), info = h("p", { class: "small muted" });
    const older = h("button", { type: "button", class: "secondary small", id: "rr-older", hidden: "hidden", text: "Show older versions" });
    let next = null, fseq = 0, pseq = 0;
    const opt = (want, e) => h("option", { value: e.address, text: `${want === "plan" ? "Plan" : "Direction"} ${e.record.number}, revision ${e.revision} · ${e.standing_now.record_status}${e.standing_now.is_latest_of_record ? " (latest)" : " (historical)"}` });
    const parts = async () => {
      const addr = ver.value, mine_ = ++pseq;
      sc.replaceChildren();
      if (!addr) return;
      try {
        const x = await api("GET", `${pUrl}/versions/${k.value}/at?address=${encodeURIComponent(addr)}`);
        if (mine_ !== pseq || ver.value !== addr) return;  // N2: a newer choice owns the parts list
        sc.replaceChildren(...ieScopeOptions(k.value, x.content).map(([v, t]) => h("option", { value: v, text: t })));
      } catch (e) { if (mine_ === pseq) fail(e); }
    };
    const fill = async () => {
      ver.replaceChildren(); sc.replaceChildren(); next = null; older.hidden = true;
      const want = k.value, mine_ = ++fseq;
      try {
        const pg = await api("GET", `${pUrl}/versions/${want}?limit=50`);
        if (mine_ !== fseq || k.value !== want) return;
        ver.replaceChildren(...pg.entries.filter(e => !e.inconsistent).map(e => opt(want, e)));
        next = pg.next_before; older.hidden = next === null;
        info.textContent = pg.entries.length ? "A pinned version is historical and read-only: the conversation refers to exactly this version, and later edits do not change it. Editing happens in an editor, not here." : `No ${want} yet.`;
        await parts();
      } catch (e) { fail(e); }
    };
    older.onclick = act(async () => {
      if (next === null) return;
      const want = k.value, mine_ = fseq, keep = ver.value;
      const pg = await api("GET", `${pUrl}/versions/${want}?limit=50&before=${encodeURIComponent(next)}`);
      if (mine_ !== fseq || k.value !== want) return;
      const have = new Set([...ver.options].map(o => o.value));
      ver.append(...pg.entries.filter(e => !e.inconsistent && !have.has(e.address)).map(e => opt(want, e)));
      ver.value = keep;  // the chosen version stays chosen
      next = pg.next_before; older.hidden = next === null;
    });
    k.addEventListener("change", fill); ver.addEventListener("change", parts);
    mbPut(chooser, h("div", { class: "block mb-panel", "data-testid": "rr-chooser" }, h("div", { class: "mb-row" }, k, ver, older, sc,
      h("button", { type: "button", id: "rr-pin", text: "Pin to this conversation", onclick: act(async () => {
        if (!ver.value) return;
        const [, id, n] = ver.value.match(/^[a-z]+:([a-z]{2}_[0-9a-f]{16})@([0-9]+)$/);
        await api("POST", rUrl, { kind: k.value, record: id, revision: Number(n), scope: sc.value });
        mbPut(chooser); await refreshThread(); }) })), info));
    await fill();
  };
  const editBtn = h("button", { type: "button", class: "secondary", id: "ie-open", text: "Edit plan or direction here", onclick: act(editChooser) });
  const pinBtn = h("button", { type: "button", class: "secondary", id: "rr-open", text: "Pin a version", onclick: act(pinChooser) });

  // ---- the thread: pinned references (historical, read only) and revisions saved here, each at its time
  const renewTarget = x => {
    if (x.withdrawn_at) return null;
    const st = x.record.status_now;
    if ((st === "draft" || st === "approved") && x.record.revision_now > Number(x.address.split("@")[1])) return { record: x.record.id, revision: x.record.revision_now, text: `revision ${x.record.revision_now}` };
    const to = x.current_work || x.approved;
    if (to && to.split("@")[0] !== `${x.kind}:${x.record.id}`) { const [, id, n] = to.match(/^[a-z]+:([a-z]{2}_[0-9a-f]{16})@([0-9]+)$/); return { record: id, revision: Number(n), text: to }; }
    return null;
  };
  const refEntry = x => {
    const V = pinViewer(x), to = renewTarget(x);
    return h("li", { class: "msg rr-ref", "data-ref": x.id, "data-at": x.created_at, "data-states": x.states.join(" "), "data-withdrawn": x.withdrawn_at ? "yes" : "no" },
      h("p", { class: "small" }, h("strong", { text: "Pinned reference (historical, read-only): " }), x.label, " ",
        ...x.states.map(s => h("span", { class: "tag", "data-rr-state": s, text: RR_STATE_TEXT[s] || s })), " ",
        h("span", { class: "muted", text: `${x.address} · now: ${x.record.latest}${x.current_work ? ` · current work ${x.current_work}` : ""}${x.approved ? ` · approved ${x.approved}` : ""} · pinned ${fmtDate(x.created_at)}${x.withdrawn_at ? ` · ${x.withdraw_reason}` : ""}` })),
      h("p", { class: "small" },
        h("button", { type: "button", class: "link small", "data-rr-show": x.id, text: "Show pinned content", onclick: () => V.toggle() }), " ",
        to ? h("button", { type: "button", class: "link small", "data-rr-renew": x.id, text: `Refer to ${to.text} from now on`, onclick: act(async () => {
          await api("POST", `${rUrl}/${x.id}/renew`, { record: to.record, revision: to.revision }); await refreshThread(); }) }) : null, " ",
        x.withdrawn_at ? null : h("button", { type: "button", class: "link small", "data-rr-withdraw": x.id, text: "Stop referring to it", onclick: act(async () => {
          await api("POST", `${rUrl}/${x.id}/withdraw`, {}); await refreshThread(); }) })), V.box);
  };
  // CW-PARALLEL-PINNED-PART-NAVIGATION-01 (docs/PARALLEL_PINNED_PART_NAVIGATION.md PN1-PN9): one read-only viewer per pinned reference. The server
  // is the only authority on scope, trust and budget; this only asks for exact portions of the original pin, one GET per intentional action.
  const RR_OUTCOMES = new Set(["content", "diagnostic", "unverified", "too_large"]);
  const RR_BUDGET = 65536, RR_LIST_MAX = 250;  // server CONTEXT_BUDGET and NARROWER_MAX (cw/recordrefs.py); checked, never enforced here
  const rrIsObj = v => !!v && typeof v === "object" && !Array.isArray(v);
  const rrSize = n => Number.isInteger(n) && n >= 0;
  const rrPerms = p => rrIsObj(p) && rrIsObj(p.pictures) && rrIsObj(p.references)
    && [...Object.values(p.pictures), ...Object.values(p.references)].every(q => rrIsObj(q) && typeof q.available === "boolean" && (q.available || typeof q.unavailable_reason === "string"));
  const rrCheck = (x, want, r) => {  // PN10: the answer is for this pin and this exact request, consistent with the actual pinned_part contract
    if (!rrIsObj(r)) return "the answer was empty or unreadable";
    if (r.id !== x.id || r.kind !== x.kind || r.address !== x.address || (r.scope ?? null) !== (x.scope ?? null) || r.digest !== x.digest) return "the answer is for another reference";
    if (r.sent_to_ai !== false || typeof r.trusted !== "boolean" || typeof r.digest_verified !== "boolean" || (r.trusted && !r.digest_verified) || !RR_OUTCOMES.has(r.outcome)) return "the answer is malformed";
    const bad = "the answer is malformed", has = k => k in r, none = (...ks) => ks.every(k => !has(k));
    if (has("portion") && (r.portion ?? null) !== (want.portion || null)) return "the answer is for another part";
    if ((has("budget") && r.budget !== RR_BUDGET) || (has("json_size") && !rrSize(r.json_size)) || (has("permissions_now") && !rrPerms(r.permissions_now))) return bad;
    if (r.outcome === "unverified") return !r.trusted && typeof r.explanation === "string" && none("content", "diagnostic_content", "diagnostic_label", "narrower", "narrower_total") ? null : bad;
    if (!has("portion") || !has("budget") || !has("json_size") || !has("permissions_now")) return bad;
    if (r.outcome === "content") return r.trusted && r.json_size <= RR_BUDGET && has("content") && none("diagnostic_content", "diagnostic_label", "narrower", "narrower_total") ? null : bad;
    if (r.outcome === "diagnostic") return want.diagnostic && !r.trusted && r.json_size <= RR_BUDGET && typeof r.diagnostic_label === "string" && has("diagnostic_content")
      && none("content", "narrower", "narrower_total") ? null : bad;
    const n = r.narrower;  // too_large
    return r.json_size > RR_BUDGET && (want.diagnostic || r.trusted) && Array.isArray(n) && rrSize(r.narrower_total) && n.length === Math.min(r.narrower_total, RR_LIST_MAX)
      && n.every(p => typeof p === "string" && p.length > 0 && p.length <= 80) && new Set(n).size === n.length && typeof r.explanation === "string"
      && none("content", "diagnostic_content", "diagnostic_label") ? null : bad;
  };
  const pinViewer = x => {
    const nav0 = state.nav, ep0 = state.wsEpoch;  // PN6: owner at creation; a rebuilt thread entry gets a new viewer
    let seq = 0, path = [], diag = false, want = null;  // path: committed portions, root (null) first; diag: PN11 mode; want: the latest intended request
    const status = h("p", { class: "small", "aria-live": "polite", "data-rr-status": x.id });
    const banner = h("p", { class: "small", hidden: "hidden", "data-rr-diag-banner": x.id, text: "DIAGNOSTIC MODE — not verified, not context. Leave with Root (normal view)." });
    const crumbs = h("p", { class: "small", "data-rr-crumbs": x.id });
    const pre = h("pre", { class: "small", hidden: "hidden", "data-rr-content": x.id });
    const count = h("p", { class: "small", "data-rr-count": x.id });
    const filter = h("input", { type: "search", placeholder: "Filter the listed parts", "data-rr-filter": x.id, hidden: "hidden" });
    const listBox = h("div", { "data-rr-list": x.id });
    const addr = h("input", { type: "text", maxlength: "80", placeholder: "exact part, e.g. item:sc_… or field:…", "data-rr-address": x.id });
    const addrMsg = h("span", { class: "muted", "data-rr-address-msg": x.id });
    const retry = h("button", { type: "button", class: "link small", hidden: "hidden", "data-rr-retry": x.id, text: "Retry", onclick: () => { if (want) ask(want.portion, want.commit); } });
    const rootBtn = h("button", { type: "button", class: "link small", hidden: "hidden", "data-rr-root": x.id, text: "Root (normal view)", onclick: () => { diag = false; ask(null, () => [null]); } });
    const box = h("div", { class: "rr-viewer", hidden: "hidden", "data-rr-viewer": x.id, "data-rr-view-state": "closed" }, banner, status, h("p", { class: "small" }, crumbs, " ", rootBtn), pre, count, filter, listBox,
      h("p", { class: "small" }, addr, " ", h("button", { type: "button", class: "link small", "data-rr-go": x.id, text: "Show this exact part", onclick: () => {
        const v = addr.value.trim();
        if (!v || v.length > 80) { addrMsg.textContent = "Type an exact part of at most 80 characters; nothing was asked."; return; }
        addrMsg.textContent = "";
        ask(v, () => [null, v]);  // PN3: relative to the original pin, directly under root; mode unchanged (PN11)
      } }), " ", retry, addrMsg));
    const owned = () => box.isConnected && !box.hidden && state.nav === nav0 && state.wsEpoch === ep0;
    const partText = p => p || (x.scope ? x.scope_label : "whole pinned part");
    const chrome = () => { banner.hidden = !diag; rootBtn.hidden = !(diag || path.length > 1); };
    const setState = (s, text) => { box.dataset.rrViewState = s; status.textContent = text; retry.hidden = s !== "failed" || !want; chrome(); };
    const crumbNodes = p => {
      const nodes = [];
      p.forEach((c, i) => { if (i) nodes.push(" › "); nodes.push(i === p.length - 1 ? h("strong", { "data-rr-crumb": String(i), text: partText(c) })
        : h("button", { type: "button", class: "link small", "data-rr-crumb": String(i), text: partText(c), onclick: () => ask(p[i], () => p.slice(0, i + 1)) })); });
      if (p.length > 1) nodes.push(" ", h("button", { type: "button", class: "link small", "data-rr-back": x.id, text: "Back", onclick: () => ask(p[p.length - 2], () => p.slice(0, -1)) }));
      return nodes;
    };
    const clear = () => { pre.replaceChildren(); pre.hidden = true; listBox.replaceChildren(); count.textContent = ""; filter.hidden = true; filter.value = ""; filter.oninput = null; };
    const stage = (portion, r, next) => {  // PN12: build everything detached; nothing is drawn until the swap. PN2, PN8, PN9: text only, availability as of this answer
      const gone = r.permissions_now ? Object.values(r.permissions_now.pictures).filter(q => !q.available).map(q => `picture ${q.id ?? "?"}: ${q.unavailable_reason} (not shown)`)
        .concat(Object.entries(r.permissions_now.references).filter(([, q]) => !q.available).map(([key, q]) => `reference ${key}: ${q.unavailable_reason} (not shown)`)) : [];
      const head = `${r.address} · ${partText(portion)} · digest ${r.digest_verified ? "verified" : "does not match"}${diag ? " · diagnostic mode (not verified, not context)" : ""}`;
      const avail = gone.length ? `Availability as of this answer (not live, not historical):\n${gone.join("\n")}\n` : "";
      const out = { text: "", list: [], count: "", btns: [], crumbs: crumbNodes(next) };
      if (r.outcome === "content") out.text = `${head}\n${avail}${JSON.stringify(r.content, null, 1)}`;
      else if (r.outcome === "diagnostic") out.text = `${head}\nDIAGNOSTIC — ${r.diagnostic_label}\n${avail}${JSON.stringify(r.diagnostic_content, null, 1)}`;
      else if (r.outcome === "unverified") {
        out.text = `${head}\n${r.explanation}`;
        if (!diag) out.list.push(h("button", { type: "button", class: "link small", "data-rr-diagnostic": x.id, text: "Inspect anyway (not verified, not context)",
          onclick: () => { diag = true; ask(portion, () => next.slice()); } }));  // PN11: the only way in
      } else {
        out.text = `${head}\n${avail}${r.explanation}`;
        const n = r.narrower.length, more = r.narrower_total - n;
        out.count = n ? `${n} listed of ${r.narrower_total} narrower parts${more ? `; ${more} more are not listed — type an exact part below to ask for one` : ""}.`
          : "No narrower part exists for this part; it cannot be shown within the budget.";
        out.btns = r.narrower.map(p => h("button", { type: "button", class: "link small", "data-rr-portion": p, text: p, onclick: () => ask(p, () => next.concat(p)) }));
        out.list.push(...out.btns.flatMap(b2 => [b2, " "]));
      }
      return out;
    };
    const swap = out => {
      clear();
      pre.append(out.text); pre.hidden = false;
      listBox.append(...out.list); count.textContent = out.count;
      crumbs.replaceChildren(...out.crumbs);
      if (out.btns.length) {
        const n = out.btns.length;
        filter.hidden = false;
        filter.oninput = () => { const q = filter.value.trim().toLowerCase(); let k = 0;
          out.btns.forEach(b2 => { b2.hidden = !!q && !b2.textContent.toLowerCase().includes(q); if (!b2.hidden) k++; });
          count.textContent = q ? `${out.count} Filter: ${k} of ${n} listed match (only the listed parts are searched).` : out.count; };
      }
    };
    const ask = async (portion, commit) => {  // PN4-PN6, PN12: one GET; only the latest request of an open, current viewer may draw; never throws
      try {
        if (!owned()) return;
        const mine = ++seq, asDiag = diag;
        want = { portion, commit };
        clear(); setState("loading", `Loading ${partText(portion)}${asDiag ? " (diagnostic)" : ""}…`);
        let r, err = null;
        try { r = await api("GET", `/api/brands/${b}/conversations/${conv.id}/pinned-context/${x.id}?${portion ? `portion=${encodeURIComponent(portion)}&` : ""}${asDiag ? "diagnostic=1" : ""}`); }
        catch (e) { err = e; }
        if (mine !== seq || !owned() || err instanceof StaleNavigation) return;
        let why = err ? (err.message || String(err)) : rrCheck(x, { portion, diagnostic: asDiag }, r), out = null, next = null;
        if (!why) { try { next = commit(); out = stage(portion, r, next); } catch (e) { why = `the answer could not be shown (${e && e.message ? e.message : "display error"})`; } }
        if (mine !== seq || !owned()) return;
        if (why) { clear(); setState("failed", `Could not show ${partText(portion)}: ${why}. Nothing was changed; the breadcrumb is where it was.`); return; }
        swap(out); path = next;
        setState("ready", `Showing ${partText(portion)}${diag ? " (diagnostic)" : ""}.`);
      } catch (e) {  // PN12: any unexpected display error is a visible failure, never an unhandled rejection or advanced crumbs
        if (box.isConnected && !box.hidden) { try { clear(); setState("failed", `Could not show this part: ${e && e.message ? e.message : "display error"}. The breadcrumb is where it was.`); } catch { /* nothing more to show */ } }
      }
    };
    const toggle = () => {
      if (!box.hidden) { seq++; want = null; box.hidden = true; path = []; diag = false; clear(); crumbs.replaceChildren(); setState("closed", "Closed."); return; }
      box.hidden = false; path = []; diag = false; crumbs.replaceChildren(); addr.value = ""; addrMsg.textContent = "";
      ask(null, () => [null]);
    };
    return { box, toggle };
  };
  const savedEntry = x => h("li", { class: "msg rr-saved", "data-at": x.created_at, "data-saved-address": x.address },
    h("p", { class: "small" }, h("strong", { text: "Saved here: " }), `${x.kind === "board" ? "moodboard" : x.kind} ${x.number ? x.number + ", " : ""}revision ${x.revision} (${x.address}) · ${fmtDate(x.created_at)}`));
  const merge = (pg, key) => {  // H-b: further pages join the thread once; nothing is replaced
    if (key === "history") { const have = new Set(R.refs.map(x => x.id)); R.refs = R.refs.concat(pg.refs.filter(x => !have.has(x.id))); R.history_next = pg.history_next; }
    else { const have = new Set(R.saved_here.map(x => x.address + x.created_at)); R.saved_here = R.saved_here.concat(pg.saved_here.filter(x => !have.has(x.address + x.created_at))); R.saved_next = pg.saved_next; }
  };
  const moreHistory = h("button", { type: "button", class: "link small", id: "rr-more-history", hidden: "hidden", text: "Show older references", onclick: act(async () => {
    const pg = await api("GET", `${rUrl}?part=history&before=${encodeURIComponent(R.history_next)}`); merge(pg, "history"); if (thread) place(thread); }) });
  const moreSaved = h("button", { type: "button", class: "link small", id: "rr-more-saved", hidden: "hidden", text: "Show older saved entries", onclick: act(async () => {
    const pg = await api("GET", `${rUrl}?part=saved&before=${encodeURIComponent(R.saved_next)}`); merge(pg, "saved"); if (thread) place(thread); }) });
  el.append(h("p", { class: "small" }, moreHistory, " ", moreSaved));
  const place = ol => {
    thread = ol;
    ol.querySelectorAll(".rr-ref, .rr-saved").forEach(x => x.remove());
    moreHistory.hidden = !R.history_next; moreSaved.hidden = !R.saved_next;
    for (const node of [...R.refs.map(refEntry), ...R.saved_here.map(savedEntry)]) {
      const next = [...ol.children].find(c => (c.dataset.at || "") > node.dataset.at);
      next ? ol.insertBefore(node, next) : ol.append(node);
    }
  };
  const refreshThread = async () => { try { await load(); if (thread) place(thread); } catch (e) { fail(e); } };
  draw();
  if (mine().length) mlHold();
  return { el, buttons: [editBtn, pinBtn], place, refresh: refreshThread };
}

// The scoped view of a page editor: only its part, and no controls for structure the scope does not allow (the server refuses them anyway).
function ieFilter(X, panel) {
  const s = X.scope;
  if (!s) return;
  if (s.startsWith("field:")) {
    const f = s.slice(6);
    panel.querySelectorAll(".tf").forEach(x => { if (x.dataset.field !== f) x.remove(); });
    panel.querySelectorAll("h3, .pl-refs, p.empty").forEach(x => x.remove());
    return;
  }
  if (s.startsWith("item:")) {
    const id = s.slice(5);
    panel.querySelectorAll("[data-item]").forEach(x => { if (x.dataset.item !== id) x.remove(); });
    panel.querySelectorAll(".mv-up, .mv-down, .rm, .drag, #add-scene, #add-card, #add-shot, #add-task, .upload-box").forEach(x => x.remove());
  }
}
