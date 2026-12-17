// Content Warrior W1d: production planning workspace. Vanilla JS, loaded after app.js and consult.js (uses h, api,
// render, pageHead, errorBox, fmtDate, contextFor, assetBase, flowStrip, evLink, prov, dialog, clone, state).
// Safety rule as in app.js: data is written with textContent / DOM properties only.
// Honesty rules: every field is founder text or a labelled copy of a founder record; unfilled fields stay
// visibly unfilled; nothing is generated; planned outputs (video project, final export) are never shown as produced.
"use strict";

const PLAN_TABS = [["treatment", "Creative treatment"], ["script", "Video script"], ["storyboard", "Storyboard"],
  ["shot_list", "Shot list"], ["schedule", "Production schedule"], ["references", "Reference evidence"]];
const FIELD_TEXT = { objective: "Objective", key_message: "Key message", audience: "Audience", visual_direction: "Visual direction",
  pacing: "Pacing", typography: "Typography", colour: "Colour", constraints: "Creative constraints" };
const planMemory = {};  // per project: open tab (in-page only)

function newItemId(prefix) {
  const a = new Uint8Array(5); crypto.getRandomValues(a);
  return prefix + "_" + Array.from(a, x => x.toString(16).padStart(2, "0")).join("");
}
// F4-C.1R R6: the uploader is not the creator; what is not stated stays so. Same words as cw/pictures.py credit().
const ORIGIN_TEXT = { own_work: "own work", client_supplied: "supplied by the client", third_party: "third-party reference", stock: "stock", ai_generated: "AI-generated elsewhere" };
function creditText(p) {
  const sure = p.creator || p.origin !== "not_known" ? { not_certain: " (not certain)", not_known: " (certainty not stated)", stated: "" }[p.certainty] : "";
  return `creator: ${p.creator || "not stated"} · origin: ${ORIGIN_TEXT[p.origin] || "not stated"}${sure}`;
}
// F4-C.1: what the founder states about a picture or a reference video. Every save adds an entry; the latest one counts everywhere in this workspace.
// F4-C.2: one dialog for storyboard cards and moodboards. `url` = the picture or the video; onSaved(picture or null).
async function openSourceDialog(url, upload, onSaved, extra) {
  let now = upload ? (await api("GET", `${url}/record`)).image.permission : (await api("GET", `${url}/source`)).permission;
  const F = {}, yes = [["not_known", "Not known (counts as no)"], ["yes", "Yes"], ["no", "No"]];
  const sel = (k, label, opts) => h("label", {}, h("span", { class: "label", text: label }), F[k] = h("select", { "data-src": k }, opts.map(([v, t]) => h("option", { value: v, text: t, selected: v === now[k] }))));
  const txt = (k, label, n) => h("label", {}, h("span", { class: "label", text: label }), F[k] = h("input", { type: "text", "data-src": k, maxlength: n, value: now[k] }));
  return dialog("Source and permission", h("div", { "data-testid": "source-dialog" },
    h("p", { class: "hint", text: `Applies to ${upload ? "this picture" : "this whole reference video and its frames"} everywhere in this workspace. Earlier entries are kept. Files already exported cannot be recalled.` }),
    sel("origin", "Origin", [["not_known", "Not known"], ["own_work", "Own work"], ["client_supplied", "Supplied by the client"], ["third_party", "Third-party reference"], ["stock", "Stock"], ["ai_generated", "AI-generated elsewhere"]]),
    txt("creator", "Creator", 200), txt("found_at", "Where it was found (text only, never opened)", 1000), txt("licence_note", "Licence note", 1000),
    sel("certainty", "How certain is this", [["not_known", "Not known"], ["stated", "I am certain"], ["not_certain", "Not certain"]]),
    sel("share", "May be shown outside (exports)", yes), sel("output", "May appear in finished work", yes), sel("ai_transfer", "May be sent to an AI service", yes),
    sel("state", "Permission", [["active", "In use"], ["withdrawn", "Withdrawn: hide it everywhere"]]), extra || ""), "Save entry", async () => {
    now = (await api("POST", `${url}/source`, { base: now.seq, ...Object.fromEntries(Object.entries(F).map(([k, el]) => [k, el.value])) })).permission;
    let img = null;
    if (upload) {
      img = (await api("GET", `${url}/record`)).image;
      if (now.share === "yes" && now.state === "active" && !img.copies.includes("export")) img = await api("POST", `${url}/copies`, {});  // a picture from before v23
    }
    onSaved(img, now);
  });
}
function csOf(x) { return x === null || x === undefined ? null : Math.round(x * 100); }
function secs(cs) { return (cs / 100).toFixed(2) + " s"; }
function durTotal(items) {
  const known = items.filter(i => i.duration_s !== null && i.duration_s !== undefined).map(i => csOf(i.duration_s));
  return { total_cs: known.reduce((a, b) => a + b, 0), estimated: known.length, unestimated: items.length - known.length };
}
function durText(t, noun) { return `${secs(t.total_cs)} (${t.estimated} ${noun} estimated, ${t.unestimated} not estimated)`; }
function scheduleRules(ct) {
  const by = Object.fromEntries(ct.schedule.tasks.map(t => [t.id, t]));
  const out = [];
  for (const t of ct.schedule.tasks) for (const d of t.depends_on) if (t.date && by[d].date && t.date < by[d].date) out.push([t, by[d]]);
  return out;
}
function sourceText(s) {
  const [kind, field] = s.key.split(".");
  return `Copied from ${kind === "direction" ? `direction ${s.version}` : `${kind} version ${s.version}`} · ${field.replace(/_/g, " ")}`;
}
// W1e: label for content that came from an accepted AI proposal (the server keeps origin and provenance).
function aiBadge(x) {
  if (!x || !x.provenance) return null;
  const edited = x.origin === "ai_proposal_edited";
  return h("span", { class: "prov prov-ai", "data-origin": x.origin, title: `Proposal ${x.provenance.proposal_id} · ${x.provenance.op}`,
    text: edited ? "AI proposal · edited by you" : "Accepted AI proposal" });
}
function moveItem(arr, from, to) { if (to < 0 || to >= arr.length || from === to) return false; arr.splice(to, 0, arr.splice(from, 1)[0]); return true; }

// Pointer-based drag reordering (works with mouse, pen and touch). The accessible alternative is the Move up /
// Move down buttons on every item.
function dragSort(handle, item, list, onMove) {
  handle.addEventListener("pointerdown", e => {
    if (e.button !== 0) return;
    e.preventDefault();
    handle.setPointerCapture(e.pointerId);
    const items = () => [...list.children].filter(x => x.dataset.item);
    const from = items().indexOf(item);
    let to = from;
    item.classList.add("dragging");
    const target = ev => {
      let best = from, bestD = Infinity;
      items().forEach((x, i) => {
        const r = x.getBoundingClientRect();
        if (ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom) { best = i; bestD = -1; }
        const d = Math.hypot(ev.clientX - (r.left + r.width / 2), ev.clientY - (r.top + r.height / 2));
        if (bestD >= 0 && d < bestD) { best = i; bestD = d; }
      });
      return best;
    };
    const move = ev => { to = target(ev); items().forEach((x, i) => x.classList.toggle("drop-target", i === to && i !== from)); };
    const up = ev => {
      handle.removeEventListener("pointermove", move); handle.removeEventListener("pointerup", up); handle.removeEventListener("pointercancel", up);
      items().forEach(x => x.classList.remove("drop-target", "dragging"));
      if (ev.type === "pointerup") { to = target(ev); if (to !== from) onMove(from, to); }
    };
    handle.addEventListener("pointermove", move); handle.addEventListener("pointerup", up); handle.addEventListener("pointercancel", up);
  });
}

// ---------- page ----------
async function planPage(m) {
  const params = new URLSearchParams(m[1] || "");
  const ctx = await contextFor(params);
  const head = pageHead("Production planning", "Production plan",
    "Choose what this project needs, then write its treatment, script, storyboard, shot list and schedule as one versioned plan, linked to the approved creative direction and your reference evidence.");
  if (!ctx.all.length) return noWorkspace(head);
  const { all, brandId: b, projects, projectId: p } = ctx;
  const go = (bb, pp) => { location.hash = `#/plan?brand=${bb}${pp ? `&project=${pp}` : ""}`; };
  const selectors = h("div", { class: "selectors" },
    h("div", {}, h("span", { class: "label", text: "Workspace" }), wsChip()),
    h("label", {}, h("span", { class: "label", text: "Project" }), h("select", { id: "pl-project", disabled: !projects.length, onchange: e => go(b, e.target.value) },
      projects.length ? projects.map(x => h("option", { value: x.id, selected: x.id === p, text: x.name })) : h("option", { text: "No projects yet" }))));
  if (!p) return render(head, selectors, h("section", { class: "block" }, h("h2", { text: "No project in this workspace yet" }),
    h("a", { class: "button", href: `#/brand/${b}/projects/new`, text: "Create a project" })));
  const [data, opts, cons] = await Promise.all([api("GET", `/api/brands/${b}/projects/${p}/planning`), api("GET", "/api/planning/options"),
    api("GET", `/api/brands/${b}/projects/${p}/consultation`)]);
  const P = new PlanEditor(b, p, data, opts, params.get("plan"));
  state.guards.push(() => P.dirty);  // W1.5
  render(head, selectors, flowStrip(b, p, cons, "plan", data.plans), P.root);
  await P.mount();
}

class PlanEditor {
  constructor(b, p, data, opts, want) {
    this.b = b; this.p = p; this.data = data; this.opts = opts;
    const ps = data.plans;
    this.plan = ps.find(x => x.id === want) || ps.find(x => x.status === "draft") || ps.find(x => x.status === "approved") || ps[0] || null;
    this.editable = !!this.plan && this.plan.status === "draft";
    this.mem = planMemory[p] || (planMemory[p] = { tab: "treatment" });
    this.host = null;  // F4-D.3 (inline.js): set when this editor is mounted in a conversation; it then saves with the scope and the conversation
    this.refs = null;
    this.root = h("div", { class: "plan", "data-testid": "plan-root" });
    this.reset();
  }
  reset() { this.work = this.plan ? { deliverables: clone(this.plan.deliverables), content: clone(this.plan.content) } : null; this.dirty = false; }
  url(path) { return `/api/brands/${this.b}/projects/${this.p}/planning${path || ""}`; }
  get ct() { return this.work.content; }
  selected(key) { return this.work.deliverables.some(d => d.key === key); }

  async loadRefs() {
    if (this.refs) return this.refs;
    const out = [];
    for (const r of this.data.references) {
      if (!r.job_id) continue;
      const v = await api("GET", assetBase(this.b, this.p, r.asset_id));
      if (!v.analysis) continue;
      const ev = v.analysis.evidence;
      out.push({ asset_id: r.asset_id, file: r.original_filename, job: v.analysis.job_id, display: { width: (v.asset.media || {}).display_width, height: (v.asset.media || {}).display_height },
        frames: ev.filter(e => e.type === "frame_image" && !e.value.error), shots: ev.filter(e => e.type === "shot"), pacing: ev.find(e => e.type === "pacing") });
    }
    this.refs = out;
    return out;
  }
  frameOf(link) {
    const R = (this.refs || []).find(r => r.asset_id === link.asset_id && r.job === link.job_id);
    return R ? R.frames.find(f => f.ref === link.ref) : null;
  }
  frameUrl(link) { const f = this.frameOf(link); return f ? `${assetBase(this.b, this.p, link.asset_id)}/jobs/${link.job_id}/frames/${f.value.jpg}` : null; }
  imageUrl(id) { return `/api/brands/${this.b}/projects/${this.p}/board-images/${id}`; }

  async mount() {
    this.status = h("div", { class: "cs-status", "data-testid": "plan-status" });
    this.msg = h("div", { class: "cs-msg", "data-testid": "plan-msg", "aria-live": "polite" });
    if (!this.plan) { this.root.replaceChildren(this.startBlock()); return; }
    await this.loadRefs();
    this.links = await new MoodLinks(this.b, this.p, { plan: this.plan.id, ro: !["draft", "approved"].includes(this.plan.status) }).load();  // F4-C.3
    if (this.host && this.host.scope) {  // F4-D.3: a scoped editor shows only its part; the server enforces the scope
      this.deliv = h("section", { hidden: "hidden" }); this.tabs = h("div", { hidden: "hidden" });
      this.panel = h("div", { class: "cs-panel pl-panel", role: "region" });
      this.root.replaceChildren(this.msg, this.panel);
      this.renderStatus(); this.renderPanel();
      return;
    }
    this.deliv = h("section", { class: "block", "data-testid": "deliverables" });
    this.tabs = h("div", { class: "cs-tabs", role: "tablist" });
    this.panel = h("div", { class: "cs-panel pl-panel", role: "tabpanel" });
    this.root.replaceChildren(this.status, this.msg, this.outdatedBlock(), this.deliv, this.tabs, this.panel);
    this.renderStatus(); this.renderDeliv(); this.renderTabs(); this.renderPanel();
  }

  startBlock() {
    const d = this.data.direction;
    const btn = h("button", { type: "button", id: "plan-start", text: "Start production plan" });
    const status = h("div", { "aria-live": "polite" });
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      try { await api("POST", this.url("/plans"), { from: "new" }); route(); } catch (e) { btn.disabled = false; status.replaceChildren(errorBox(e)); }
    });
    return h("section", { class: "block", "data-testid": "plan-empty" }, h("h2", { text: "No production plan yet" }),
      d ? h("p", { class: "muted", text: `The plan will be linked to approved direction ${d.number}. Treatment fields that match a founder record (brief, brand, direction) are copied and labelled with their source and version; everything else starts empty.` })
        : h("p", { class: "muted", "data-testid": "plan-no-direction" }, "No creative direction is approved. You can plan without one (for example from your own script); the plan records that, and an approved direction can be linked later by re-pinning. ", h("a", { href: `#/consult?brand=${this.b}&project=${this.p}`, text: "Open the consultation" })),
      btn, status);
  }

  outdatedBlock() {
    const o = this.plan.outdated;
    if (!o.length || this.host) return h("div", { hidden: "hidden" });
    const changes = o.map(x => `${x.source} ${x.pinned} → ${x.current}`).join("; ");
    const box = h("div", { class: "notice warn", role: "status", "data-testid": "plan-outdated" },
      h("p", {}, h("strong", { text: "Potentially outdated. " }), `Sources changed after this plan was pinned: ${changes}. The plan has not been changed.`));
    if (this.editable) {
      const b = h("button", { type: "button", class: "secondary", id: "plan-repin", text: "Re-pin to current sources" });
      b.addEventListener("click", () => this.act("repin", "Re-pin this draft to the current brand, brief and direction? Its content is not changed; copied fields keep their original source labels so you can review them."));
      box.append(h("p", { class: "small", text: "Approval needs current sources. Review the plan, then re-pin it." }), b);
    } else box.append(h("p", { class: "small", text: "This version is kept exactly as it was. Create a revision to plan against the current sources." }));
    return box;
  }

  renderStatus() {
    if (this.host) { this.status.replaceChildren(); return this.host.bind(this); }  // F4-D.3: the conversation editor's own head
    const P = this.plan, s = P.sources, ps = this.data.plans, draft = ps.find(x => x.status === "draft");
    const sel = h("select", { id: "plan-version", "aria-label": "Plan version", onchange: e => { location.hash = `#/plan?brand=${this.b}&project=${this.p}&plan=${e.target.value}`; } },
      ps.map(x => h("option", { value: x.id, selected: x.id === P.id, text: `Plan ${x.number} · ${x.status}${x.approved_at ? " " + fmtDate(x.approved_at) : ""}` })));
    const actions = [];
    if (this.editable) {
      this.saveBtn = h("button", { type: "button", id: "plan-save", disabled: !this.dirty, text: "Save draft", onclick: () => this.save() });
      this.approveBtn = h("button", { type: "button", class: "secondary", id: "plan-approve", disabled: this.dirty, text: "Approve plan",
        onclick: () => this.act("approve", `Approve plan ${P.number}? An approved plan is locked: later changes need a new revision, and the earlier version stays readable.`) });
      actions.push(this.saveBtn, this.approveBtn, h("button", { type: "button", class: "link", id: "plan-discard", text: "Discard draft",
        onclick: () => this.act("discard", `Discard draft plan ${P.number}? It stays in the history as discarded.`) }));
    } else if (!draft && (P.status === "approved" || P.status === "superseded")) {
      actions.push(h("button", { type: "button", id: "plan-revise", text: P.status === "approved" ? "Create revision" : "Start a new draft from this version",
        onclick: () => this.revise() }));
    }
    actions.push(versionsButton("plan", this.b, this.p, null, "plans of this project"));
    actions.push(h("a", { class: "button secondary", id: "plan-export-html", href: this.url(`/plans/${P.id}/export.html`), target: "_blank", rel: "noopener", text: "Export (HTML, printable)" }),
      h("a", { class: "button secondary", id: "plan-export-json", href: this.url(`/plans/${P.id}/export.json`), download: `plan-${P.number}.json`, text: "Export JSON" }));
    this.unsaved = h("span", { class: "unsaved", "data-testid": "plan-unsaved", text: this.dirty ? "Unsaved changes" : "" });
    this.status.replaceChildren(
      h("div", { class: "cs-status-text" }, h("span", { class: "kicker", text: "Production plan · this project" }),
        h("strong", { text: `Plan ${P.number}` }), " ", h("span", { class: `tag ${P.status}`, "data-testid": "plan-state", text: P.status }), " ",
        h("span", { class: "small muted", text: `revision ${P.revision}` }), " ", this.unsaved,
        h("p", { class: "small muted", "data-testid": "plan-pins", text: `Made from brand version ${s.brand.version} · brief ${s.brief ? "version " + s.brief.version : "none"} · approved direction ${s.direction ? s.direction.number : "none"}` })),
      h("div", { class: "actions" }, sel, ...actions));
  }
  markDirty() {
    this.dirty = true;
    if (this.saveBtn) { this.saveBtn.disabled = false; this.approveBtn.disabled = true; }
    if (this.unsaved) this.unsaved.textContent = "Unsaved changes";
    if (this.host) this.host.dirtied();
  }

  async save() {
    this.saveBtn.disabled = true;
    try {
      const r = await api("PUT", this.url(`/plans/${this.plan.id}`), { revision: this.plan.revision, deliverables: this.work.deliverables, content: this.work.content, made_in: "page" });  // F4-D.3
      this.replacePlan(r); this.reset();
      await this.mount();
      this.msg.replaceChildren(h("p", { class: "small", "data-testid": "plan-saved", text: `Saved revision ${r.revision}.` }));
    } catch (e) { this.saveBtn.disabled = false; this.msg.replaceChildren(errorBox({ message: `Not saved: ${e.message}` })); }
  }
  replacePlan(r) { const i = this.data.plans.findIndex(x => x.id === r.id); if (i >= 0) this.data.plans[i] = r; else this.data.plans.unshift(r); this.plan = r; this.editable = r.status === "draft"; }
  act(kind, question) {
    if (kind === "approve") {  // F4-D.4 I4: through the approval preview
      return approvalDialog(`Approve plan ${this.plan.number}?`, this.url(`/plans/${this.plan.id}/approval-preview?revision=${this.plan.revision}`), async fp => {
        await api("POST", this.url(`/plans/${this.plan.id}/approve`), { revision: this.plan.revision, impact_fingerprint: fp });
        route();
      }, h("p", { class: "small", text: question }));
    }
    dialog(kind === "approve" ? "Approve plan" : kind === "repin" ? "Re-pin sources" : "Discard draft", h("p", { text: question }), kind === "approve" ? "Approve" : kind === "repin" ? "Re-pin" : "Discard", async () => {
      await api("POST", this.url(`/plans/${this.plan.id}/${kind}`), { revision: this.plan.revision });
      route();
    });
  }
  async revise() {
    try { const r = await api("POST", this.url("/plans"), { from: this.plan.id }); location.hash = `#/plan?brand=${this.b}&project=${this.p}&plan=${r.id}`; }
    catch (e) { this.msg.replaceChildren(errorBox(e)); }
  }

  // ----- deliverables
  renderDeliv() {
    const ed = this.editable;
    const rows = this.opts.deliverables.map(d => {
      const cur = this.work.deliverables.find(x => x.key === d.key);
      const planned = d.kind === "planned_output";
      const box = h("input", { type: "checkbox", id: `dv-${d.key}`, "data-deliverable": d.key, disabled: !ed, onchange: e => {
        if (e.target.checked) { const i = this.opts.deliverables.findIndex(x => x.key === d.key); const n = { key: d.key, notes: "", aspect: null, target_length_s: null };
          const at = this.work.deliverables.findIndex(x => this.opts.deliverables.findIndex(y => y.key === x.key) > i);
          if (at < 0) this.work.deliverables.push(n); else this.work.deliverables.splice(at, 0, n); }
        else this.work.deliverables = this.work.deliverables.filter(x => x.key !== d.key);
        this.markDirty(); this.renderDeliv(); this.renderTabs(); this.renderPanel(); } });
      box.checked = !!cur;
      const extra = [];
      if (cur && planned) {
        extra.push(d.format ? h("span", { class: "small", "data-dv-format": d.key, text: `${d.format.width}×${d.format.height}, ${d.format.aspect} (this format's own)` })
          : h("label", { class: "inline" }, h("span", { class: "label", text: "Aspect" }),
          h("select", { "data-dv-aspect": d.key, disabled: !ed, onchange: e => { cur.aspect = e.target.value || null; this.markDirty(); } },
            h("option", { value: "", text: "Not set" }), this.opts.aspects.map(a => h("option", { value: a, selected: cur.aspect === a, text: a })))),
          h("label", { class: "inline" }, h("span", { class: "label", text: "Target length (s)" }),
            h("input", { type: "number", min: 0, max: 3600, step: 0.01, "data-dv-length": d.key, disabled: !ed, value: cur.target_length_s ?? "", placeholder: "Not set",
              oninput: e => { cur.target_length_s = e.target.value === "" ? null : Math.round(Number(e.target.value) * 100) / 100; this.markDirty(); } })));
      }
      if (cur) extra.push(h("input", { type: "text", maxlength: 500, "data-dv-notes": d.key, disabled: !ed, value: cur.notes, placeholder: "Notes (optional)",
        oninput: e => { cur.notes = e.target.value; this.markDirty(); } }));
      return h("li", { class: `dv ${cur ? "on" : ""}`, "data-dv": d.key },
        h("label", { class: "dv-main" }, box, h("span", { text: d.label })),
        planned ? h("span", { class: "tag planned", "data-planned": d.key, text: this.opts.planned_output_text })
          : (cur ? h("span", { class: "small muted", text: "Planning document in this plan" }) : null),
        extra.length ? h("div", { class: "dv-extra" }, extra) : null);
    });
    this.deliv.replaceChildren(h("h2", { text: "Deliverables" }),
      h("p", { class: "hint", text: "Select what this project needs. Selecting an output records the requirement; it does not produce anything. Editable video projects and final exports are planned outputs: production is not built." }),
      h("ul", { class: "dv-list" }, rows));
  }

  // ----- tabs
  visibleTabs() { return PLAN_TABS.filter(([k]) => k === "references" || this.selected(k)); }
  renderTabs() {
    const vis = this.visibleTabs();
    if (!vis.some(([k]) => k === this.mem.tab)) this.mem.tab = vis[0][0];
    this.tabs.replaceChildren(...vis.map(([k, label]) => h("button", { type: "button", role: "tab", "data-tab": k, class: k === this.mem.tab ? "on" : "",
      "aria-selected": k === this.mem.tab ? "true" : "false", text: label, onclick: () => { this.mem.tab = k; this.renderTabs(); this.renderPanel(); } })));
  }
  renderPanel() {
    const k = this.mem.tab, ed = this.editable;
    const fn = { treatment: this.treatmentPanel, script: this.scriptPanel, storyboard: this.storyboardPanel, shot_list: this.shotPanel,
      schedule: this.schedulePanel, references: this.referencesPanel }[k];
    const notSel = !this.work.deliverables.some(d => PLAN_TABS.some(([t]) => t === d.key)) ? h("p", { class: "notice", text: "Select a planning document above to start writing it." }) : null;
    this.panel.replaceChildren(...[ed ? null : h("p", { class: "notice", "data-testid": "plan-readonly", text: `Plan ${this.plan.number} is ${this.plan.status} and read-only.` }), notSel, fn.call(this)].filter(Boolean));
    if (this.host) this.host.filter(this.panel);  // F4-D.3
  }
  refreshTotals() {
    const ct = this.ct, sc = durTotal(ct.script.scenes), sh = durTotal(ct.shot_list.shots);
    this.panel.querySelectorAll("[data-total=script]").forEach(e => { e.textContent = `Estimated total ${durText(sc, "scenes")}`; e.dataset.cs = sc.total_cs; });
    this.panel.querySelectorAll("[data-total=shots]").forEach(e => { e.textContent = `Total ${durText(sh, "shots")}`; e.dataset.cs = sh.total_cs; });
    this.panel.querySelectorAll("[data-scene-shots]").forEach(e => {
      const id = e.dataset.sceneShots, scene = ct.script.scenes.find(s => s.id === id), t = durTotal(ct.shot_list.shots.filter(s => s.scene_id === id));
      e.dataset.cs = t.total_cs;
      e.textContent = `Shots in this scene: ${durText(t, "shots")} · scene estimate ${scene && scene.duration_s !== null ? secs(csOf(scene.duration_s)) : "not set"}`;
    });
  }
  itemControls(arr, i, label, rerender) {
    const ed = this.editable;
    const btn = (text, cls, fn, dis) => h("button", { type: "button", class: `link ${cls}`, disabled: !ed || dis, text, "aria-label": `${text}: ${label}`, onclick: fn });
    return h("span", { class: "item-ctl" },
      btn("Move up", "mv-up", () => { if (moveItem(arr, i, i - 1)) { this.markDirty(); rerender(); this.focusMoved(arr[i - 1].id, "mv-up"); } }, i === 0),
      btn("Move down", "mv-down", () => { if (moveItem(arr, i, i + 1)) { this.markDirty(); rerender(); this.focusMoved(arr[i + 1].id, "mv-down"); } }, i === arr.length - 1),
      btn("Remove", "rm", () => { arr.splice(i, 1); this.markDirty(); rerender(); }),
      this.lockBox(arr[i], label));
  }
  // W1f: a locked item or field cannot be changed or removed by any AI proposal (server-enforced). Only you lock or unlock it.
  lockBox(obj, label) {
    const c = h("input", { type: "checkbox", class: "lock", "data-lock": obj.id || label, disabled: !this.editable, "aria-label": `Lock ${label} against AI changes` });
    c.checked = !!obj.locked;
    c.addEventListener("change", () => { if (c.checked) obj.locked = true; else delete obj.locked; this.markDirty(); });
    return h("label", { class: "inline small lock-label", title: "Locked: AI proposals cannot change or remove this. You can still edit it." }, c, " Locked");
  }
  focusMoved(id, cls) { const b = this.panel.querySelector(`[data-item="${id}"] .${cls}:not([disabled])`) || this.panel.querySelector(`[data-item="${id}"] .drag`); if (b) b.focus(); }
  handle(label) { return h("button", { type: "button", class: "drag", disabled: !this.editable, "aria-label": `Drag to reorder ${label}`, title: "Drag to reorder (or use Move up / Move down)", text: "⠿" }); }
  field(tag, attrs, value, onval) {
    const el = h(tag, { ...attrs, disabled: !this.editable, value: value ?? "", oninput: e => { onval(e.target.value); this.markDirty(); } });
    return el;
  }
  durInput(obj, attrs) {
    return this.field("input", { type: "number", min: 0, max: 3600, step: 0.01, placeholder: "not estimated", ...attrs }, obj.duration_s,
      val => { obj.duration_s = val === "" || !isFinite(Number(val)) ? null : Math.round(Math.max(0, Number(val)) * 100) / 100; this.refreshTotals(); });
  }

  // F4-C.3: moodboards linked to a saved part of this plan. `take` fills the open draft, which Save stores.
  moodBox(kind, item, take) {
    const ct = this.plan.content, saved = kind === "treatment_field" || (kind === "card" ? ct.storyboard.cards : ct.shot_list.shots).some(x => x.id === item);
    return saved ? this.links.box(kind, this.plan.id, item, this.editable ? take : null) : null;
  }

  // ----- treatment
  treatmentPanel() {
    // editing AI text keeps its provenance (the server marks it edited); editing other text makes it founder text
    const fld0 = (old, val) => ({ ...(old.provenance && val ? { text: val, source: null, origin: "ai_proposal_edited", provenance: old.provenance } : { text: val, source: null }),
      ...(old.locked ? { locked: true } : {}) });
    const T = this.ct.treatment, cur = this.data.current_sources, vals = this.data.source_values, ed = this.editable;
    const stale = s => {
      const [kind] = s.key.split(".");
      if (kind === "brief") return cur.brief && cur.brief.version !== s.version ? `the brief is now version ${cur.brief.version}` : null;
      if (kind === "brand") return cur.brand.version !== s.version ? `the brand is now version ${cur.brand.version}` : null;
      return !cur.direction || cur.direction.id !== s.direction_id ? (cur.direction ? `direction ${cur.direction.number} is now approved` : "no direction is approved now") : null;
    };
    const chip = f => {
      const fld = T.fields[f];
      if (fld.source) { const st = stale(fld.source); return h("span", { class: "tf-src" }, h("span", { class: "prov prov-brand", "data-src": fld.source.key, text: sourceText(fld.source) }),
        st ? h("span", { class: "prov prov-rule", "data-stale": f, text: `Source changed: ${st}` }) : null); }
      if (fld.provenance) return aiBadge(fld);
      return fld.text ? prov("founder") : h("span", { class: "empty-tag", "data-unfilled": f, text: "Not filled in" });
    };
    const rows = this.opts.treatment_fields.map(f => {
      const chipBox = h("span", {}, chip(f));
      const ta = this.field("textarea", { id: `tf-${f}`, rows: 3, maxlength: 4000, placeholder: "Not filled in" }, T.fields[f].text, val => {
        T.fields[f] = fld0(T.fields[f], val); chipBox.replaceChildren(chip(f)); });
      const copies = (this.opts.field_sources[f] || []).filter(k => vals[k]).map(k => h("button", { type: "button", class: "link", "data-copy": `${f}:${k}`, disabled: !ed,
        title: vals[k].text, text: `Copy from ${k.split(".")[0] === "direction" ? "approved direction" : k.split(".")[0]} · ${k.split(".")[1].replace(/_/g, " ")}`,
        onclick: () => { T.fields[f] = { ...clone(vals[k]), ...(T.fields[f].locked ? { locked: true } : {}) }; this.markDirty(); this.renderPanel(); } }));
      return h("div", { class: "tf", "data-field": f }, h("div", { class: "panel-head" }, h("label", { class: "label", for: `tf-${f}`, text: FIELD_TEXT[f] }), chipBox, this.lockBox(T.fields[f], `treatment ${f}`)),
        ta, copies.length ? h("div", { class: "tf-copy small" }, copies) : null,
        this.moodBox("treatment_field", f, T.fields[f].locked ? null : [{ what: "note", text: "Use words from a moodboard…", use: out => { const t = T.fields[f].text; T.fields[f] = fld0(T.fields[f], t ? `${t}\n${out.text}` : out.text); this.markDirty(); this.renderPanel(); } }]));
    });
    const refs = T.references.length ? h("ul", { class: "pl-refs" }, T.references.map((l, i) => {
      const R = (this.refs || []).find(r => r.asset_id === l.asset_id && r.job === l.job_id);
      const ev = R && [...R.shots, ...R.frames, R.pacing].find(e => e && e.ref === l.ref);
      return h("li", { "data-treatment-ref": l.ref }, evLink(this.b, this.p, l), " ", h("span", { class: "small muted", text: ev ? `${ev.type} · ${R.file} · ${ev.t_start.toFixed(2)}–${ev.t_end.toFixed(2)} s` : "evidence" }), " ",
        prov("measurement"), ed ? h("button", { type: "button", class: "link", text: "Remove", onclick: () => { T.references.splice(i, 1); this.markDirty(); this.renderPanel(); } }) : null);
    })) : h("p", { class: "empty", text: "No reference evidence linked. Link shots, frames or pacing in the Reference evidence tab." });
    return h("div", {}, h("p", { class: "hint", text: "Copied text is labelled with its source and version; editing it makes it your text. Text from an accepted AI proposal is labelled as such, also after you edit it." }),
      rows, h("h3", { text: "Reference evidence" }), refs);
  }

  // ----- script
  scriptPanel() {
    const S = this.ct.script.scenes, ed = this.editable, list = h("ol", { class: "pl-items", "data-list": "scenes" });
    S.forEach((sc, i) => {
      const lbl = `scene ${i + 1}`, hd = this.handle(lbl);
      const li = h("li", { class: "pl-item scene", "data-item": sc.id },
        h("div", { class: "item-head" }, hd, h("strong", { class: "item-n", text: `Scene ${i + 1}` }), aiBadge(sc),
          this.field("input", { type: "text", class: "sc-title", maxlength: 120, placeholder: "Scene title", "aria-label": `Title of ${lbl}` }, sc.title, val => { sc.title = val; }),
          h("label", { class: "inline" }, h("span", { class: "label", text: "Duration (s)" }), this.durInput(sc, { class: "sc-dur", "aria-label": `Duration of ${lbl} in seconds` })),
          this.itemControls(S, i, lbl, () => this.renderPanel())),
        h("div", { class: "sc-grid" },
          h("label", {}, h("span", { class: "label", text: "Voiceover / dialogue" }), this.field("textarea", { class: "sc-vo", rows: 3, maxlength: 2000, placeholder: "Not filled in" }, sc.voiceover, val => { sc.voiceover = val; })),
          h("label", {}, h("span", { class: "label", text: "On-screen text" }), this.field("textarea", { class: "sc-ost", rows: 3, maxlength: 500, placeholder: "Not filled in" }, sc.on_screen_text, val => { sc.on_screen_text = val; })),
          h("label", {}, h("span", { class: "label", text: "Visual description" }), this.field("textarea", { class: "sc-vis", rows: 3, maxlength: 2000, placeholder: "Not filled in" }, sc.visual, val => { sc.visual = val; }))),
        h("p", { class: "small muted", "data-scene-shots": sc.id }));
      if (ed) dragSort(hd, li, list, (a, b) => { moveItem(S, a, b); this.markDirty(); this.renderPanel(); });
      list.append(li);
    });
    const add = h("button", { type: "button", class: "secondary", id: "add-scene", disabled: !ed, text: "Add scene", onclick: () => {
      S.push({ id: newItemId("sc"), title: "", voiceover: "", on_screen_text: "", visual: "", duration_s: null, origin: "founder" }); this.markDirty(); this.renderPanel(); } });
    const out = h("div", {}, h("p", { class: "pl-total", "data-total": "script" }), prov("rule", "sum of scene estimates"),
      S.length ? list : h("p", { class: "empty", text: "No scenes yet." }), add);
    queueMicrotask(() => this.refreshTotals());
    return out;
  }

  // ----- storyboard
  storyboardPanel() {
    const C = this.ct.storyboard.cards, ed = this.editable, list = h("ol", { class: "pl-cards", "data-list": "cards" });
    const scenes = this.ct.script.scenes;
    const frames = (this.refs || []).flatMap(R => R.frames.map(f => ({ R, f })));
    C.forEach((cd, i) => {
      const lbl = `card ${i + 1}`, hd = this.handle(lbl), im = cd.image;
      let pic, cap;
      if (im.kind === "reference") {
        const u = this.frameUrl(im.link);
        pic = u ? h("img", { src: u, alt: `Reference frame ${im.link.ref}`, "data-img": "reference" }) : h("div", { class: "ph", text: "Reference frame unavailable" });
        cap = h("span", {}, prov("measurement"), " ", evLink(this.b, this.p, im.link, `Reference frame ${im.link.ref}`));
      } else if (im.kind === "upload") {
        const meta = this.data.images.find(x => x.id === im.image_id);
        pic = meta && !meta.available ? h("div", { class: "ph", "data-unavailable": meta.unavailable_reason, text: meta.unavailable_reason === "deleted" ? "Picture permanently deleted" : "Permission withdrawn: picture hidden" })
          : h("img", { src: this.imageUrl(im.image_id), alt: "Image uploaded by the founder", "data-img": "upload" });
        cap = h("span", {}, meta && meta.still ? `${meta.label}: frame ${meta.still.frame} of ${meta.still.file_name}` : `Uploaded by you${meta ? " · " + meta.original_filename : ""}`,
          meta ? h("span", { class: "small muted", "data-credit": im.image_id, text: " · " + creditText(meta.permission) }) : "",
          meta ? h("span", { class: "small muted", "data-export": meta.may_be_exported ? "yes" : "no", text: meta.may_be_exported ? " · shown in exports" : " · left out of exports" }) : "");
      } else {
        pic = h("div", { class: "ph", "data-placeholder": cd.id, text: "Empty placeholder · no image" });
        cap = h("span", { class: "small muted", text: "No image chosen" });
      }
      const opt = (value, text) => h("option", { value, text, selected: value === (im.kind === "reference" ? `ref:${im.link.asset_id}:${im.link.job_id}:${im.link.ref}` : im.kind === "upload" ? `up:${im.image_id}` : "none") });
      const pick = h("select", { class: "sb-image", disabled: !ed, "aria-label": `Image for ${lbl}`, onchange: e => {
        const v = e.target.value;
        if (v === "none") cd.image = { kind: "none" };
        else if (v.startsWith("up:")) cd.image = { kind: "upload", image_id: v.slice(3) };
        else { const [, a, j, r] = v.split(":"); cd.image = { kind: "reference", link: { asset_id: a, job_id: j, ref: r } }; }
        this.markDirty(); this.renderPanel(); } },
        opt("none", "Empty placeholder (no image)"),
        frames.map(({ R, f }) => opt(`ref:${R.asset_id}:${R.job}:${f.ref}`, `Reference frame ${f.ref} · ${R.file} · ${f.t_start.toFixed(2)} s`)),
        this.data.images.filter(x => x.available || x.id === im.image_id).map(x => opt(`up:${x.id}`, `${x.still ? "Source frame" : "Uploaded"} · ${x.original_filename}`)));
      const li = h("li", { class: "pl-card", "data-item": cd.id },
        h("div", { class: "item-head" }, hd, h("strong", { class: "item-n", text: `Card ${i + 1}` }), aiBadge(cd), this.itemControls(C, i, lbl, () => this.renderPanel())),
        h("div", { class: "sb-pic" }, pic), h("p", { class: "small" }, cap),
        im.kind === "none" ? "" : h("button", { type: "button", class: "secondary small", "data-source-of": cd.id, text: "Source and permission", onclick: () => this.sourceDialog(im) }),
        h("label", {}, h("span", { class: "label", text: "Scene" }), h("select", { class: "sb-scene", disabled: !ed, onchange: e => { cd.scene_id = e.target.value || null; this.markDirty(); } },
          h("option", { value: "", text: "No scene" }), scenes.map((s, k) => h("option", { value: s.id, selected: s.id === cd.scene_id, text: `Scene ${k + 1}${s.title ? " · " + s.title : ""}` })))),
        h("label", {}, h("span", { class: "label", text: "Image" }), pick),
        h("label", {}, h("span", { class: "label", text: "Caption" }), this.field("textarea", { class: "sb-caption", rows: 2, maxlength: 500, placeholder: "Not filled in" }, cd.caption, val => { cd.caption = val; })),
        this.moodBox("card", cd.id, cd.locked ? null : [{ what: "image", text: "Use a picture from a moodboard…", use: async out => {
          const im2 = out.image;
          if (im2.kind === "upload" && !this.data.images.some(x => x.id === im2.image_id)) this.data.images.push((await api("GET", `${this.imageUrl(im2.image_id)}/record`)).image);
          cd.image = im2; this.markDirty(); this.renderPanel(); } }]));
      if (ed) dragSort(hd, li, list, (a, b) => { moveItem(C, a, b); this.markDirty(); this.renderPanel(); });
      list.append(li);
    });
    const add = h("button", { type: "button", class: "secondary", id: "add-card", disabled: !ed, text: "Add card", onclick: () => {
      C.push({ id: newItemId("sb"), scene_id: null, caption: "", image: { kind: "none" }, origin: "founder" }); this.markDirty(); this.renderPanel(); } });
    return h("div", {}, h("p", { class: "hint", text: "Cards show a real reference frame, an image you uploaded, or a labelled empty placeholder. No image is generated." }),
      C.length ? list : h("p", { class: "empty", text: "No storyboard cards yet." }), add, ed ? this.uploadBox() : null);
  }
  async sourceDialog(im) {
    const upload = im.kind === "upload", url = upload ? this.imageUrl(im.image_id) : assetBase(this.b, this.p, im.link.asset_id);
    try {
      await openSourceDialog(url, upload, img => { if (img) this.data.images[this.data.images.findIndex(x => x.id === im.image_id)] = img; this.renderPanel(); });
    } catch (e) { this.msg.replaceChildren(errorBox(e)); }
  }
  uploadBox() {
    const file = h("input", { type: "file", id: "sb-upload-file", accept: "image/png,image/jpeg" });
    const auth = h("input", { type: "checkbox", id: "sb-upload-auth" });
    const status = h("div", { "aria-live": "polite" });
    const go = h("button", { type: "button", class: "secondary", id: "sb-upload", text: "Upload image", onclick: async () => {
      const f = file.files[0];
      if (!f) return status.replaceChildren(errorBox({ message: "Choose a PNG or JPEG image first." }));
      if (!auth.checked) return status.replaceChildren(errorBox({ message: "Confirm that you are authorised to use this image." }));
      go.disabled = true;
      try {
        const res = await fetch(`/api/brands/${this.b}/projects/${this.p}/board-images`, { method: "POST", credentials: "same-origin", body: f,
          headers: { "Content-Type": "application/octet-stream", "X-CW-CSRF": state.csrf, "X-CW-Filename": encodeURIComponent(f.name), "X-CW-Authorisation": "confirmed" } });
        const d = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(d.error || res.statusText);
        if (!this.data.images.some(x => x.id === d.id)) this.data.images.push(d);
        status.replaceChildren(h("p", { class: "small", "data-testid": "upload-ok", text: `Uploaded ${d.original_filename} (${d.width}×${d.height}). Choose it in a card's Image list.` }));
        const empty = this.ct.storyboard.cards.find(c => c.image.kind === "none");
        if (empty) { empty.image = { kind: "upload", image_id: d.id }; this.markDirty(); this.renderPanel(); }
      } catch (e) { go.disabled = false; status.replaceChildren(errorBox(e)); }
    } });
    return h("div", { class: "upload-box" }, h("h3", { text: "Upload a storyboard image" }),
      h("p", { class: "hint", text: "PNG or JPEG, up to 5 MB. Stored read-only in this workspace and counted in the storage quota. It stays out of exports until you mark it as allowed outside (Source and permission on the card). If a card has an empty placeholder, the first one uses the image." }),
      file, h("label", { class: "inline" }, auth, " I am authorised to use this image"), go, status);
  }

  // ----- shot list
  shotPanel() {
    const S = this.ct.shot_list.shots, ed = this.editable, scenes = this.ct.script.scenes;
    const body = h("tbody", { "data-list": "shots" });
    S.forEach((sh, i) => {
      const lbl = `shot ${i + 1}`, hd = this.handle(lbl);
      const tr = h("tr", { "data-item": sh.id },
        h("td", {}, hd), h("td", { class: "item-n" }, String(i + 1), aiBadge(sh)),
        h("td", {}, h("select", { class: "sh-scene", disabled: !ed, "aria-label": `Scene of ${lbl}`, onchange: e => { sh.scene_id = e.target.value || null; this.markDirty(); this.refreshTotals(); } },
          h("option", { value: "", text: "—" }), scenes.map((s, k) => h("option", { value: s.id, selected: s.id === sh.scene_id, text: `Scene ${k + 1}` })))),
        h("td", {}, this.field("input", { type: "text", class: "sh-framing", list: "dl-framing", maxlength: 80, "aria-label": `Framing of ${lbl}` }, sh.framing, val => { sh.framing = val; })),
        h("td", {}, this.field("input", { type: "text", class: "sh-move", list: "dl-movement", maxlength: 80, "aria-label": `Camera movement of ${lbl}` }, sh.movement, val => { sh.movement = val; })),
        h("td", {}, this.field("input", { type: "text", class: "sh-subject", maxlength: 300, "aria-label": `Subject of ${lbl}` }, sh.subject, val => { sh.subject = val; })),
        h("td", {}, this.durInput(sh, { class: "sh-dur", "aria-label": `Duration of ${lbl} in seconds` })),
        h("td", {}, this.field("input", { type: "text", class: "sh-assets", maxlength: 500, "aria-label": `Required assets for ${lbl}` }, sh.assets, val => { sh.assets = val; })),
        h("td", {}, this.field("input", { type: "text", class: "sh-notes", maxlength: 1000, "aria-label": `Production notes for ${lbl}` }, sh.notes, val => { sh.notes = val; }), this.moodBox("shot", sh.id)),
        h("td", {}, this.itemControls(S, i, lbl, () => this.renderPanel())));
      if (ed) dragSort(hd, tr, body, (a, b) => { moveItem(S, a, b); this.markDirty(); this.renderPanel(); });
      body.append(tr);
    });
    const add = h("button", { type: "button", class: "secondary", id: "add-shot", disabled: !ed, text: "Add shot", onclick: () => {
      S.push({ id: newItemId("sh"), scene_id: null, framing: "", movement: "", subject: "", duration_s: null, assets: "", notes: "", origin: "founder" }); this.markDirty(); this.renderPanel(); } });
    const out = h("div", {},
      h("datalist", { id: "dl-framing" }, this.opts.framings.map(x => h("option", { value: x }))),
      h("datalist", { id: "dl-movement" }, this.opts.movements.map(x => h("option", { value: x }))),
      h("p", { class: "pl-total", "data-total": "shots" }), prov("rule", "sum of shot durations"),
      h("p", { class: "hint", text: "Framing and movement lists are built-in options for convenience; you can type anything. Shot numbers follow the order." }),
      S.length ? h("div", { class: "table-wrap" }, h("table", { class: "pl-table" }, h("thead", {}, h("tr", {}, ["", "Shot", "Scene", "Framing", "Movement", "Subject", "Duration (s)", "Required assets", "Production notes", ""].map(x => h("th", { text: x })))), body))
        : h("p", { class: "empty", text: "No shots yet." }),
      add, scenes.length ? h("div", { class: "pl-scene-totals" }, h("h3", { text: "Duration by scene" }), scenes.map((s, k) => h("p", { class: "small" }, h("strong", { text: `Scene ${k + 1}${s.title ? " · " + s.title : ""}: ` }), h("span", { "data-scene-shots": s.id })))) : null);
    queueMicrotask(() => this.refreshTotals());
    return out;
  }

  // ----- schedule
  schedulePanel() {
    const T = this.ct.schedule.tasks, ed = this.editable, shots = this.ct.shot_list.shots;
    const list = h("ol", { class: "pl-items", "data-list": "tasks" });
    T.forEach((tk, i) => {
      const lbl = `task ${i + 1}`;
      const checks = (items, chosen, name, text) => h("div", { class: "chk-row" }, items.length ? items.map(([id, t]) => {
        const c = h("input", { type: "checkbox", disabled: !ed, "data-check": `${name}:${id}`, onchange: e => {
          const k = chosen.indexOf(id); if (e.target.checked && k < 0) chosen.push(id); if (!e.target.checked && k >= 0) chosen.splice(k, 1); this.markDirty(); this.renderPanel(); } });
        c.checked = chosen.includes(id);
        return h("label", { class: "inline" }, c, " " + t);
      }) : h("span", { class: "small muted", text }));
      const done = h("input", { type: "checkbox", class: "tk-done", disabled: !ed, "aria-label": `${lbl} done`, onchange: e => { tk.done = e.target.checked; this.markDirty(); } });
      done.checked = tk.done;
      list.append(h("li", { class: "pl-item task", "data-item": tk.id },
        h("div", { class: "item-head" }, h("strong", { class: "item-n", text: `Task ${i + 1}` }), aiBadge(tk),
          this.field("input", { type: "text", class: "tk-title", maxlength: 160, placeholder: "Task", "aria-label": `Title of ${lbl}` }, tk.title, val => { tk.title = val; }),
          h("label", { class: "inline" }, h("span", { class: "label", text: "Date" }), this.field("input", { type: "date", class: "tk-date", "aria-label": `Date of ${lbl}` }, tk.date, val => { tk.date = val || null; })),
          h("label", { class: "inline" }, done, " Done"), this.itemControls(T, i, lbl, () => this.renderPanel())),
        tk.suggested_date ? h("div", { class: "notice warn small tk-suggest", "data-testid": "suggested-date", "data-task": tk.id },  // W2-A (E)
          h("span", { class: "prov prov-ai", text: "AI suggestion" }), ` Suggested date ${tk.suggested_date} · not approved. It is not in your request or brief, so it is not scheduled. `,
          h("button", { type: "button", class: "secondary", disabled: !ed, "data-approve-date": tk.id, text: "Use this date", onclick: () => {
            tk.date = tk.suggested_date; delete tk.suggested_date; this.markDirty(); this.renderPanel(); } }), " ",
          h("button", { type: "button", class: "link", disabled: !ed, "data-dismiss-date": tk.id, text: "Dismiss", onclick: () => {
            delete tk.suggested_date; this.markDirty(); this.renderPanel(); } }),
          h("span", { class: "muted", text: " Save the draft to record your decision." })) : null,
        h("div", { class: "small" }, h("span", { class: "label", text: "Depends on" }), checks(T.filter(x => x.id !== tk.id).map(x => [x.id, x.title || `Task ${T.indexOf(x) + 1}`]), tk.depends_on, "dep", "No other tasks")),
        h("div", { class: "small" }, h("span", { class: "label", text: "Required footage" }), checks(shots.map((s, k) => [s.id, `Shot ${k + 1}${s.subject ? " · " + s.subject : ""}`]), tk.footage, "foot", "No shots in the shot list"))));
    });
    const rules = scheduleRules(this.ct);
    const add = h("button", { type: "button", class: "secondary", id: "add-task", disabled: !ed, text: "Add task", onclick: () => {
      T.push({ id: newItemId("tk"), title: "", date: null, depends_on: [], footage: [], done: false, origin: "founder" }); this.markDirty(); this.renderPanel(); } });
    return h("div", {}, h("p", { class: "small", "data-total": "tasks", text: `${T.filter(t => t.done).length} of ${T.length} tasks done. Dates are yours; nothing is scheduled automatically.` }),
      rules.length ? h("div", { class: "notice", "data-testid": "schedule-rules" }, rules.map(([t, d]) => h("p", { class: "small" }, prov("rule"), ` “${t.title || "Untitled"}” is dated ${t.date}, before “${d.title || "Untitled"}” (${d.date}), which it depends on.`))) : null,
      T.length ? list : h("p", { class: "empty", text: "No tasks yet." }), add);
  }

  // ----- reference evidence
  referencesPanel() {
    const T = this.ct.treatment.references, ed = this.editable;
    if (!this.refs.length) return h("p", { class: "empty" }, "No measured references in this project. ", h("a", { href: `#/references?brand=${this.b}&project=${this.p}`, text: "Upload a reference" }));
    const linked = l => T.some(x => x.asset_id === l.asset_id && x.job_id === l.job_id && x.ref === l.ref);
    const toggle = (l, text) => {
      const c = h("input", { type: "checkbox", disabled: !ed || (!linked(l) && T.length >= 30), "data-link-toggle": l.ref, onchange: e => {
        if (e.target.checked) T.push(l); else T.splice(T.findIndex(x => x.asset_id === l.asset_id && x.job_id === l.job_id && x.ref === l.ref), 1);
        this.markDirty(); } });
      c.checked = linked(l);
      return h("label", { class: "inline small" }, c, ` ${text}`);
    };
    return h("div", {}, h("p", { class: "hint", text: "Measured evidence from this project's references (deterministic measurement, not interpretation). Link evidence to the treatment; use frames in storyboard cards." }),
      this.refs.map(R => {
        const L = ref => ({ asset_id: R.asset_id, job_id: R.job, ref });
        const anns = this.data.annotations.filter(a => a.asset_id === R.asset_id && !a.retracted_at);
        return h("section", { class: "block", "data-ref-asset": R.asset_id }, h("h3", { text: R.file }),
          R.pacing && R.pacing.value.median_s !== undefined ? h("p", {}, prov("measurement"), ` Pacing: median shot ${R.pacing.value.median_s.toFixed(3)} s over ${R.pacing.value.shots} shots `, evLink(this.b, this.p, L(R.pacing.ref)), " ", toggle(L(R.pacing.ref), "Link to treatment")) : null,
          h("div", { class: "pl-frames" }, R.frames.map(f => h("figure", { class: "pl-frame" },
            // W3-B closeout: the frame's known size reserves its space, so controls below do not move while images load
            h("img", { src: `${assetBase(this.b, this.p, R.asset_id)}/jobs/${R.job}/frames/${f.value.jpg}`, alt: `Frame ${f.ref}`,
              width: R.display.width || null, height: R.display.height || null }),
            h("figcaption", { class: "small" }, evLink(this.b, this.p, L(f.ref)), ` · ${f.t_start.toFixed(2)} s `, toggle(L(f.ref), "Link"))))),
          h("table", { class: "pl-table small" }, h("thead", {}, h("tr", {}, ["Shot", "Time", "Duration", "Evidence", ""].map(x => h("th", { text: x })))),
            h("tbody", {}, R.shots.map((s, k) => h("tr", {}, h("td", { text: String(k + 1) }), h("td", { text: `${s.t_start.toFixed(2)}–${s.t_end.toFixed(2)} s` }),
              h("td", { text: `${s.value.duration_s.toFixed(3)} s` }), h("td", {}, evLink(this.b, this.p, L(s.ref))), h("td", {}, toggle(L(s.ref), "Link to treatment")))))),
          anns.length ? h("div", {}, h("h3", { text: "Your annotations" }), anns.map(a => h("p", { class: "small" }, prov("founder"), ` ${a.t_s.toFixed(2)} s · ${a.kind}: ${a.text}`))) : null);
      }));
  }
}

// ---------- creative partner: plan state (real records only) ----------
function planSummary(b, p, planning) {
  const ps = planning.plans, draft = ps.find(x => x.status === "draft"), appr = ps.find(x => x.status === "approved");
  const head = h("p", { class: "kicker", text: "Production plan · this project" });
  const open = h("a", { class: "button secondary", href: `#/plan?brand=${b}&project=${p}`, "data-testid": "open-plan", text: ps.length ? "Open production plan" : "Plan production" });
  const line = (pl) => {
    const c = pl.content, t = pl.totals;
    return h("div", { class: "plan-sum", "data-plan": pl.id },
      h("div", { class: "section-head" }, h("strong", { text: `Plan ${pl.number}` }), h("span", { class: `tag ${pl.status}`, text: pl.status }),
        pl.outdated.length ? h("span", { class: "tag warn", "data-testid": "partner-plan-outdated", text: "potentially outdated" }) : null),
      h("dl", { class: "kv small" },
        h("dt", { text: "Deliverables" }), h("dd", { "data-testid": "partner-deliverables" }, pl.deliverable_status.length ? pl.deliverable_status.map(d => h("div", { text: `${planning_label(d.key)} · ${d.status === "planned" ? "planned output, not produced" : "planning document"}` })) : "none selected"),
        h("dt", { text: "Script" }), h("dd", { text: `${c.script.scenes.length} scenes · ${secs(t.script.total_cs)} estimated${t.script.unestimated ? ` (${t.script.unestimated} not estimated)` : ""}` }),
        h("dt", { text: "Storyboard" }), h("dd", { text: `${c.storyboard.cards.length} cards` }),
        h("dt", { text: "Shot list" }), h("dd", { text: `${c.shot_list.shots.length} shots · ${secs(t.shots.total_cs)}` }),
        h("dt", { text: "Schedule" }), h("dd", { text: `${t.tasks.done} of ${t.tasks.total} tasks done` })));
  };
  const body = appr || draft ? [appr ? line(appr) : null, draft ? (appr ? h("p", { class: "small muted", text: `Draft plan ${draft.number} is open (revision ${draft.revision}).` }) : line(draft)) : null]
    : [h("p", { class: "empty", text: "No production plan yet." })];
  return h("section", { class: "block", "data-testid": "partner-plan" }, head, ...body, open);
}
const PLAN_DELIV_LABEL = { treatment: "Creative treatment", script: "Video script", storyboard: "Storyboard", shot_list: "Shot list",
  schedule: "Production schedule", video_project: "Editable video project", final_export: "Final video export",
  final_landscape: "Landscape export (1920×1080)", final_vertical: "Vertical export (1080×1920)" };
function planning_label(k) { return PLAN_DELIV_LABEL[k] || k; }
