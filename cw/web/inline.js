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
  const paintHead = X => {
    const E = X.E, dirty = !!(E && E.dirty);
    X.baseEl.textContent = `editing revision ${X.base}`;
    X.dirtyEl.textContent = dirty ? "Unsaved changes" : "";
    X.el.dataset.dirty = dirty ? "yes" : "no"; X.el.dataset.stale = X.stale ? "yes" : "no"; X.el.dataset.base = X.base;
    X.saveBtn.disabled = !dirty || X.stale || X.saving;
    X.stateEl.textContent = X.stale ? `Stale: ${X.newer ? `revision ${X.newer} exists` : "this record changed"}. Your unsaved changes stay here; this editor cannot save over newer work.`
      : X.saving ? "Saving…" : X.savedRev ? `Saved revision ${X.savedRev} here.` : "";
    X.reloadBtn.hidden = !X.stale;
  };
  const recordUrl = X => X.kind === "plan" ? `${pUrl}/planning/plans/${X.id}` : `${pUrl}/consultation/directions/${X.id}`;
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
    const label = `${kind === "plan" ? "Plan" : "Direction"} ${rec.number} (draft)`, stext = ieScopeText(kind, scope, ct);
    const X = { key, kind, id: rec.id, b, conv: conv.id, scope, E, epoch, number: rec.number, base: rec.revision, stale: false, saving: false, savedRev: null, newer: null,
      name: `the ${kind} editor “${label} · ${stext}”` };
    X.baseEl = h("span", { class: "small muted", "data-ie-base": "" });
    X.dirtyEl = h("span", { class: "unsaved", "data-ie-dirty": "" });
    X.stateEl = h("span", { class: "small", "data-ie-state": "" });
    X.saveBtn = h("button", { type: "button", class: "small", "data-ie-save": key, text: "Save", onclick: () => save(X) });
    X.reloadBtn = h("button", { type: "button", class: "secondary small", "data-ie-reload": key, hidden: "hidden", text: "Load the newer revision (discards unsaved changes here)", onclick: act(() => reload(X, true)) });
    X.msg = h("div", { "aria-live": "polite", "data-ie-msg": key });
    const host = { scope: ieScopeObj(scope), conv: conv.id,
      bind: E2 => { E2.saveBtn = X.saveBtn; E2.approveBtn = h("button"); E2.unsaved = X.dirtyEl; },
      dirtied: () => { if (X.el) paintHead(X); },
      filter: panel => ieFilter(X, panel) };
    E.host = host;
    if (kind === "plan") E.mem = { tab: scope ? IE_TAB[scope.startsWith("field:") ? "treatment" : (scope.startsWith("item:") ? IE_ITEM[scope.slice(5, 7)][0] : scope.slice(8))] : (planMemory[p] || {}).tab || "treatment" };
    else E.mem = { ...(consultMemory[p] || { asset: null, shot: 0 }), tab: scope ? (["note", "evidence_links"].includes(scope.slice(6)) ? "evidence" : scope.slice(6)) : ((consultMemory[p] || {}).tab || "typography") };
    X.el = h("section", { class: "block ie-editor", "data-editor": key, "data-kind": kind, "data-scope": scope, tabindex: "-1" },
      h("div", { class: "ml-head ie-head" }, h("strong", { "data-ie-record": rec.id, text: label }), " ", h("span", { class: "small", "data-ie-scope-text": "", text: `· scope: ${stext}` }), " ", X.baseEl, " ", X.dirtyEl,
        h("span", { class: "small muted", text: " The same record as on its own page. Messages do not change it, and it is not sent with them." }),
        h("div", { class: "actions" }, X.saveBtn, h("button", { type: "button", class: "secondary small", "data-ie-refresh": key, text: "Refresh", onclick: act(() => refresh(X)) }), X.reloadBtn,
          h("button", { type: "button", class: "secondary small", "data-ie-close": key, text: "Close editor", onclick: act(() => close(X)) })), X.stateEl), X.msg, E.root);
    await E.mount();
    if (kind === "direction") {
      E.status.remove();
      if (scope) E.tabs.querySelectorAll("[data-tab]").forEach(t => { t.hidden = t.dataset.tab !== E.mem.tab; });
    }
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
  const save = async X => {
    const E = X.E;
    if (X.saving || X.stale || !E.dirty) return;
    X.saving = true; paintHead(X);
    const body = X.kind === "plan" ? { revision: E.plan.revision, deliverables: E.work.deliverables, content: E.work.content }
      : { revision: E.dir.revision, choices: E.work, note: E.note, evidence_links: E.extra };
    const scope = ieScopeObj(X.scope);
    if (scope) body.scope = scope;
    body.made_in = conv.id;
    const sent = JSON.stringify([body.deliverables, body.content, body.choices, body.note, body.evidence_links]);
    try {
      const r = await api("PUT", recordUrl(X), body);
      if (!alive(X)) { refreshThread(); return; }  // closed or left while saving: the save happened; nothing is drawn into a gone editor
      const now = X.kind === "plan" ? [E.work.deliverables, E.work.content] : [undefined, undefined, E.work, E.note, E.extra];
      const typed = JSON.stringify(X.kind === "plan" ? [...now, undefined, undefined, undefined] : now) !== sent;
      X.base = r.revision; X.savedRev = r.revision; X.saving = false;
      if (X.kind === "plan") { E.replacePlan(r); if (!typed) { E.reset(); await E.mount(); } }
      else { E.dir = E.draft = r; if (!typed) { E.work = clone(r.choices); E.note = r.note; E.extra = clone(r.evidence_links); E.dirty = false; } E.paint(); }
      mbPut(X.msg, h("p", { class: "small", "data-ie-saved": r.revision, text: `Saved revision ${r.revision} from this conversation.${typed ? " What you typed meanwhile is still unsaved." : ""}` }));
      paintHead(X); refreshThread();
    } catch (e) {
      X.saving = false;
      if (e instanceof StaleNavigation) return;
      const m = /changed since revision [0-9]+ \(now ([0-9]+)\)/.exec(e.message || "");
      if (e.status === 409 && m) { X.stale = true; X.newer = Number(m[1]); }
      if (alive(X)) { mbPut(X.msg, errorBox(new Error(`Not saved: ${e.message}. Your edits are still in this editor.`))); paintHead(X); }
    }
  };
  const refresh = async X => {
    const r = await api("GET", recordUrl(X).replace(/\/consultation\/directions\/.*/, "/consultation"));
    if (!alive(X)) return;
    const rec = X.kind === "plan" ? r : r.directions.find(d => d.id === X.id);
    if (!rec || rec.status !== "draft") {
      X.stale = true; X.newer = null; paintHead(X);
      return mbPut(X.msg, h("p", { class: "error", "data-ie-closed-record": "", text: `This draft is ${rec ? rec.status : "gone"} now and cannot be edited here. Your unsaved changes stay visible; close the editor when done.` }));
    }
    if (rec.revision === X.base) { X.stale = false; paintHead(X); return mbPut(X.msg, h("p", { class: "small", "data-ie-uptodate": "", text: `Up to date: revision ${rec.revision}.` })); }
    if (X.E.dirty) { X.stale = true; X.newer = rec.revision; paintHead(X); return mbPut(X.msg, h("p", { class: "small", text: `Revision ${rec.revision} exists. Your unsaved changes are kept; loading it discards them.` })); }
    await reload(X, false);
  };
  const reload = async (X, ask) => {
    if (ask && X.E.dirty && !(await confirmDiscard(`${X.name} (loading the newer revision discards them)`))) return;
    const Y = await build(X.kind, X.scope, X.epoch);
    if (!alive(X)) return;
    if (Y.key !== X.key) { mbPut(X.msg, errorBox(new Error("The draft of this project is now another record; close this editor and open the new one."))); return; }
    state.editors = state.editors.map(x => x === X ? Y : x);
    X.el.replaceWith(Y.el);
    mbPut(Y.msg, h("p", { class: "small", "data-ie-loaded": Y.base, text: `Loaded revision ${Y.base}.` }));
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
  const pinChooser = async () => {
    if (chooser.querySelector("[data-testid=rr-chooser]")) return mbPut(chooser);
    const k = kindSel("rr-kind"), ver = h("select", { id: "rr-version", "aria-label": "Version" }), sc = h("select", { id: "rr-scope", "aria-label": "Part" }), info = h("p", { class: "small muted" });
    const parts = async () => {
      sc.replaceChildren();
      const addr = ver.value;
      if (!addr) return;
      try {
        const x = await api("GET", `${pUrl}/versions/${k.value}/at?address=${encodeURIComponent(addr)}`);
        if (ver.value !== addr) return;
        sc.replaceChildren(...ieScopeOptions(k.value, x.content).map(([v, t]) => h("option", { value: v, text: t })));
      } catch (e) { fail(e); }
    };
    const fill = async () => {
      ver.replaceChildren(); sc.replaceChildren();
      const want = k.value;
      try {
        const pg = await api("GET", `${pUrl}/versions/${want}?limit=50`);
        if (k.value !== want) return;
        ver.replaceChildren(...pg.entries.filter(e => !e.inconsistent).map(e => h("option", { value: e.address, text: `${want === "plan" ? "Plan" : "Direction"} ${e.record.number}, revision ${e.revision} · ${e.standing_now.record_status}${e.standing_now.is_latest_of_record ? " (latest)" : ""}` })));
        info.textContent = pg.entries.length ? "The conversation will refer to exactly this version; later edits do not change what it refers to." : `No ${want} yet.`;
        await parts();
      } catch (e) { fail(e); }
    };
    k.addEventListener("change", fill); ver.addEventListener("change", parts);
    mbPut(chooser, h("div", { class: "block mb-panel", "data-testid": "rr-chooser" }, h("div", { class: "mb-row" }, k, ver, sc,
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
    const pre = h("pre", { class: "small", hidden: "hidden", "data-rr-content": x.id }), to = renewTarget(x);
    return h("li", { class: "msg rr-ref", "data-ref": x.id, "data-at": x.created_at, "data-states": x.states.join(" "), "data-withdrawn": x.withdrawn_at ? "yes" : "no" },
      h("p", { class: "small" }, h("strong", { text: "Pinned reference (historical, read-only): " }), x.label, " ",
        ...x.states.map(s => h("span", { class: "tag", "data-rr-state": s, text: RR_STATE_TEXT[s] || s })), " ",
        h("span", { class: "muted", text: `${x.address} · now: ${x.record.latest}${x.current_work ? ` · current work ${x.current_work}` : ""}${x.approved ? ` · approved ${x.approved}` : ""} · pinned ${fmtDate(x.created_at)}${x.withdrawn_at ? ` · ${x.withdraw_reason}` : ""}` })),
      h("p", { class: "small" },
        h("button", { type: "button", class: "link small", "data-rr-show": x.id, text: "Show pinned content", onclick: act(async () => {
          if (!pre.hidden) { pre.hidden = true; return; }
          const r = await api("GET", `${rUrl}/${x.id}`);
          const gone = Object.values(r.permissions_now.pictures).filter(q => !q.available).map(q => `picture ${q.id}: ${q.unavailable_reason} (not shown)`)
            .concat(Object.entries(r.permissions_now.references).filter(([, q]) => !q.available).map(([key, q]) => `reference ${key}: ${q.unavailable_reason} (not shown)`));
          pre.textContent = `${r.address}${r.scope ? " · " + r.scope_label : ""} · digest ${r.digest_verified ? "verified" : "does not match"}\n${gone.length ? gone.join("\n") + "\n" : ""}${JSON.stringify(r.pinned, null, 1)}`;
          pre.hidden = false; }) }), " ",
        to ? h("button", { type: "button", class: "link small", "data-rr-renew": x.id, text: `Refer to ${to.text} from now on`, onclick: act(async () => {
          await api("POST", `${rUrl}/${x.id}/renew`, { record: to.record, revision: to.revision }); await refreshThread(); }) }) : null, " ",
        x.withdrawn_at ? null : h("button", { type: "button", class: "link small", "data-rr-withdraw": x.id, text: "Stop referring to it", onclick: act(async () => {
          await api("POST", `${rUrl}/${x.id}/withdraw`, {}); await refreshThread(); }) })), pre);
  };
  const savedEntry = x => h("li", { class: "msg rr-saved", "data-at": x.created_at, "data-saved-address": x.address },
    h("p", { class: "small" }, h("strong", { text: "Saved here: " }), `${x.kind === "board" ? "moodboard" : x.kind} ${x.number ? x.number + ", " : ""}revision ${x.revision} (${x.address}) · ${fmtDate(x.created_at)}`));
  const place = ol => {
    thread = ol;
    ol.querySelectorAll(".rr-ref, .rr-saved").forEach(x => x.remove());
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
