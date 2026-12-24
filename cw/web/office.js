"use strict";
// W2-A: Production office (docs/W2A_ACCEPTANCE.md). Everything shown here is read from stored records: the state of play,
// who holds each responsibility, production tasks and their history. Roles are coordination records: nothing here runs on
// its own, and every change is a founder action.

const OFFICE_STATE_TEXT = { available: "available", missing: "missing", proposed: "proposed", approved: "approved", locked: "locked",
  delegated: "delegated", rejected: "rejected", superseded: "superseded" };
const TASK_STATUS_TEXT = { open: "Open", in_progress: "In progress", handed_off: "Waiting for your review", changes_requested: "Changes requested",
  approved: "Approved", cancelled: "Cancelled" };
const MODE_TEXT = { retained: "Retained by you", shared: "Shared", delegated: "Delegated" };

function stateChips(states) {
  return states.length ? states.map(s => h("span", { class: `tag sop-${s}`, "data-state": s, text: OFFICE_STATE_TEXT[s] || s }))
    : h("span", { class: "small muted", text: "not tracked" });
}
function holderText(hd) {
  if (!hd) return "—";
  return hd.recorded ? `${hd.assignee_label} · ${MODE_TEXT[hd.mode].toLowerCase()}${hd.level === "workspace" ? " (whole workspace)" : ""}`
    : "You (default)";
}

async function officePage(m) {
  const params = new URLSearchParams(m[1] || "");
  const head = pageHead("Workspace office", "Production office",
    "Who holds each creative responsibility, where the project stands, what is missing and what waits for your decision. Read from stored records; no AI is involved.");
  const ctx = await contextFor(params);
  if (!ctx.all.length || !curWs()) return noWorkspace(head);
  const { brandId, projects, projectId } = ctx;
  if (!projectId) return render(head, h("section", { class: "block" }, h("h2", { text: "No project in this workspace yet" }),
    h("a", { class: "button", href: `#/brand/${brandId}/projects/new`, text: "Create a project" })));
  const base = `/api/brands/${brandId}/projects/${projectId}/office`;
  const d = await api("GET", base);
  const opt = d.options;
  const reload = () => route();
  const projSel = h("select", { id: "office-project", onchange: e => { location.hash = `#/office?brand=${brandId}&project=${e.target.value}`; } },
    projects.map(p => h("option", { value: p.id, selected: p.id === projectId, text: p.name })));
  const selectors = h("div", { class: "selectors" }, h("div", {}, h("span", { class: "label", text: "Workspace" }), wsChip()),
    h("label", {}, h("span", { class: "label", text: "Project" }), projSel));
  const notice = h("div", { class: "notice", role: "note", "data-testid": "office-notice" }, h("p", {}, h("strong", { text: "Coordination records. " }), opt.notice));
  selectors.append(h("a", { class: "small", href: `#/overview?${projectQuery(brandId, projectId)}`, "data-testid": "office-overview", text: "Project overview" }));
  render(head, notice, selectors, h("div", { class: "office-grid" },
    h("div", {}, sopSection(d.state), workSection(d.coordination), tasksSection(brandId, projectId, d, reload)),
    h("div", {}, pendingSection(d.state, brandId, projectId), holdersSection(d.coordination), delegationsSection(brandId, projectId, d, reload))));
  const focus = params.get("task");  // W4-A U7: a link to one task scrolls to it
  const el = focus && /^ot_[0-9a-f]{16}$/.test(focus) ? document.querySelector(`li[data-task="${focus}"]`) : null;
  if (el) { el.classList.add("focus"); el.scrollIntoView({ block: "center" }); }
}

// ---------- W2-B: who holds what, and work by responsibility ----------
const LEVEL_TEXT = { project: "this project", workspace: "whole workspace", default: "no record" };
function holdersSection(co) {
  const rows = co.responsibilities.map(r => h("tr", { "data-holder": r.key, "data-level": r.holder.level || "default" },
    h("th", { scope: "row", text: r.label }),
    h("td", {}, r.holder.recorded ? r.holder.assignee_label : "You (default)",
      r.holder.assignee_kind === "role" ? h("span", { class: "small muted", text: " · runs nothing" }) : null),
    h("td", { class: "small", text: r.holder.recorded ? `${MODE_TEXT[r.holder.mode]} · ${LEVEL_TEXT[r.holder.level]}` : "no record: yours" }),
    h("td", { class: "small" }, r.overridden_workspace_record ? h("span", { "data-overridden": r.overridden_workspace_record.id,
      text: `Overrides the workspace record (${r.overridden_workspace_record.assignee_label})` }) :
      r.holder.recorded && r.holder.operations && r.holder.operations.length ? `may propose ${r.holder.operations.join(", ")}${r.holder.scope_text ? " · only " + r.holder.scope_text : ""}` : "")));
  return h("section", { class: "block", "data-testid": "office-holders" }, h("h2", { text: "Who holds each responsibility" }),
    h("p", { class: "small muted", text: "The effective holder for this project: a project record overrides a whole-workspace record; with no record, you hold it." }),
    h("table", { class: "sop" }, h("thead", {}, h("tr", {}, ["Responsibility", "Held by", "How", "Boundary"].map(t => h("th", { scope: "col", text: t })))),
      h("tbody", {}, rows)));
}

const GROUP_TEXT = { available: "Available to start", blocked: "Blocked", in_progress: "In progress", review_ready: "Ready for your review",
  changes_requested: "Changes requested", approved: "Approved", cancelled: "Cancelled" };
function workSection(co) {
  const resp = co.responsibilities.filter(r => r.tasks);
  const filter = h("select", { id: "work-filter", "aria-label": "Show responsibility" }, h("option", { value: "", text: "All responsibilities" }),
    resp.map(r => h("option", { value: r.key, text: r.label })));
  const list = h("div", {});
  const draw = () => list.replaceChildren(...resp.filter(r => !filter.value || r.key === filter.value).map(r => h("div", { class: "work-resp", "data-work": r.key },
    h("h3", {}, r.label, h("span", { class: "small muted", text: ` · ${r.holder.recorded ? r.holder.assignee_label : "You (default)"}` })),
    h("ul", { class: "small work-groups" }, Object.entries(r.groups).filter(([, g]) => g.length).map(([k, g]) => h("li", { "data-group": k },
      h("span", { class: `tag ot-${k}`, text: GROUP_TEXT[k] }), " ",
      g.map((t, i) => [i ? " · " : "", h("a", { href: "#", "data-goto": t.id, text: t.title, onclick: e => {
        e.preventDefault(); const el = document.querySelector(`li[data-task="${t.id}"]`); if (el) el.scrollIntoView({ block: "center" }); } }),
        t.reasons.length ? h("span", { class: "muted", text: ` (${t.reasons.join("; ")})` }) : null,
        t.since_handoff && t.since_handoff.blocking ? [" ", h("span", { class: "tag warn", text: "changed since handoff" })] : null])))))));
  filter.addEventListener("change", draw);
  draw();
  return h("section", { class: "block", "data-testid": "office-work" }, h("h2", { text: "Work by responsibility" }),
    resp.length ? [h("label", {}, h("span", { class: "label", text: "Show" }), filter), list] :
      h("p", { class: "empty", text: "No production tasks yet. Add one below when you want to track a piece of work; nothing requires it." }));
}

// ---------- state of play ----------
function sopSection(s) {
  const rows = s.items.map(it => h("tr", { "data-sop": it.key },
    h("th", { scope: "row", text: it.label }), h("td", {}, h("div", { class: "sop-states" }, stateChips(it.states))),
    h("td", { class: "small", text: it.detail }), h("td", { class: "small", text: it.holder ? holderText(it.holder) : "—" })));
  return h("section", { class: "block", "data-testid": "sop" },
    h("h2", { text: "State of play" }),
    h("p", { class: "small muted", text: s.basis }),
    h("table", { class: "sop" }, h("thead", {}, h("tr", {}, ["Decision or deliverable", "State", "Detail", "Held by"].map(t => h("th", { scope: "col", text: t })))),
      h("tbody", {}, rows)),
    h("p", { class: "small muted", text: "No stage is required before another. Start from whatever you already have." }));
}

function refLink(b, p, r) {  // W4-A U7: one link map for every page (app.js refHref); tasks link to the task here
  return refHref(b, p, r);
}

function pendingSection(s, b, p) {
  const pend = s.pending.length ? h("ul", { class: "list", "data-testid": "office-pending" }, s.pending.map(x => {
    const href = refLink(b, p, x.ref);
    return h("li", { "data-pending": x.kind }, href ? h("a", { href, text: x.label }) : h("span", { text: x.label }));
  })) : h("p", { class: "empty", "data-testid": "office-pending-none", text: "Nothing waits for your decision." });
  const miss = s.missing.length ? h("ul", { class: "list", "data-testid": "office-missing" }, s.missing.map(x => h("li", {},
    h("strong", { text: x.label }), h("span", { class: "small muted", text: ` · needed for “${x.for}”` })))) :
    h("p", { class: "empty", text: "No task is missing information." });
  const t = s.tasks;
  return h("section", { class: "block", "data-testid": "office-decisions" }, h("h2", { text: "Waiting for you" }), pend,
    h("h3", { text: "Missing information" }), miss,
    h("p", { class: "small muted", "data-testid": "office-task-counts", text: `Tasks: ${Object.entries(t).filter(([, n]) => n).map(([k, n]) => `${n} ${k.replace("_", " ")}`).join(", ") || "none yet"}.` }));
}

// ---------- responsibilities (delegation records) ----------
// One form for recording and for revising. `init` is the record being revised (null when recording a new one). The scope
// editor offers only items and fields of this project's plan; locked items are shown and cannot be picked.
function delegationForm(opt, ch, p, init, prefix, onSave) {
  const id = s => `${prefix}-${s}`;
  const respInfo = k => opt.responsibilities.find(x => x.key === k);
  const resp = h("select", { id: id("resp"), disabled: !!init }, opt.responsibilities.map(r => h("option", { value: r.key, text: r.label })));
  const level = h("select", { id: id("level"), disabled: !!init }, h("option", { value: "project", text: "This project" }), h("option", { value: "workspace", text: "Whole workspace" }));
  const mode = h("select", { id: id("mode") }, opt.modes.map(k => h("option", { value: k, text: MODE_TEXT[k] })));
  const kind = h("select", { id: id("kind") }, h("option", { value: "role", text: "A functional role (coordination only)" }), h("option", { value: "collaborator", text: "A person (collaborator)" }));
  const role = h("select", { id: id("role") }, opt.roles.map(r => h("option", { value: r.key, text: r.label })));
  const person = h("input", { type: "text", id: id("person"), maxlength: 120, placeholder: "Name of the person" });
  const ops = Object.fromEntries(opt.operations.map(o => [o, h("input", { type: "checkbox", "data-op": o })]));
  const opsRow = h("div", { class: "chk-row", id: id("ops") }, opt.operations.map(o => h("label", { class: "inline" }, ops[o], ` ${o}`)));
  const approval = h("select", { id: id("approval") }, h("option", { value: "each_change", text: "I approve each change" }), h("option", { value: "deliverable", text: "I review the delivered work (people only)" }));
  const task = h("input", { type: "text", id: id("task"), maxlength: 1000, placeholder: "What is delegated, in your words" });
  const deliv = h("input", { type: "text", id: id("deliv"), maxlength: 600, placeholder: "Expected deliverables, separated by ;" });
  // narrow-scope editor
  const scopeBox = h("div", { class: "scope-editor", id: id("scope"), "data-testid": "scope-editor" });
  let picks = [];  // [{section, id?, field?, item checkbox, field checkboxes}]
  const drawScope = () => {
    const r = respInfo(resp.value), sec = r.plan_section, ws = level.value === "workspace";
    picks = [];
    if (!sec || mode.value === "retained") { scopeBox.replaceChildren(h("p", { class: "small muted", text: sec ? "A retained responsibility has no scope." : "This responsibility has no plan items to narrow to." })); return; }
    const was = (init && init.scope ? init.scope.targets : []);
    const rows = [];
    if (sec === "treatment") {
      (ch.treatment || ch.treatment_fields.map(f => ({ field: f, locked: false }))).forEach(t => {
        const c = h("input", { type: "checkbox", "data-scope-field": t.field, disabled: t.locked, checked: was.some(x => x.field === t.field) });
        picks.push({ section: "treatment", field: t.field, box: c });
        rows.push(h("label", { class: "inline" }, c, ` ${t.field}${t.locked ? " (locked)" : ""}`));
      });
    } else if (ws) {
      rows.push(h("p", { class: "small muted", text: "Items belong to one project's plan: record the narrow scope for this project." }));
    } else if (!ch.plan) {
      rows.push(h("p", { class: "small muted", text: "This project has no plan yet, so there are no items to narrow to." }));
    } else {
      (ch.sections[sec] || []).forEach(it => {
        const prev = was.find(x => x.id === it.id);
        const c = h("input", { type: "checkbox", "data-scope-item": it.id, disabled: it.locked, checked: !!prev });
        const fields = Object.fromEntries(ch.fields[sec].map(f => [f, h("input", { type: "checkbox", "data-scope-item-field": `${it.id}:${f}`, disabled: it.locked,
          checked: !!(prev && prev.fields.includes(f)) })]));
        picks.push({ section: sec, id: it.id, box: c, fields });
        rows.push(h("div", { class: "scope-item", "data-scope-row": it.id },
          h("label", { class: "inline" }, c, ` ${sec.slice(0, -1)} ${it.position}${it.label ? " · " + it.label : ""}${it.locked ? " (locked by you)" : ""}`),
          h("span", { class: "chk-row small" }, Object.entries(fields).map(([f, fc]) => h("label", { class: "inline" }, fc, ` ${f}`)))));
      });
      if (!rows.length) rows.push(h("p", { class: "small muted", text: "The plan has no items in this section yet." }));
    }
    scopeBox.replaceChildren(h("span", { class: "label", text: `Narrow to (optional; ${ch.plan ? "plan " + ch.plan.number : "no plan"})` }), ...rows,
      h("p", { class: "small muted", text: "With a narrow scope the holder may only update the chosen items and fields." }));
    scopeBox.querySelectorAll("input").forEach(c => c.addEventListener("change", syncOps));
  };
  const scope = () => {
    const targets = picks.filter(x => x.section === "treatment" ? x.box.checked : x.box.checked || Object.values(x.fields).some(f => f.checked)).map(x =>
      x.section === "treatment" ? { section: "treatment", field: x.field } : { section: x.section, id: x.id, fields: Object.entries(x.fields).filter(([, c]) => c.checked).map(([f]) => f) });
    return targets.length ? { targets } : null;
  };
  const syncOps = () => {  // a narrow scope permits updates only
    const narrow = !!scope();
    ["add", "remove"].forEach(o => { if (narrow) { ops[o].checked = false; ops[o].disabled = true; } });
    if (narrow) ops.update.checked = true;
  };
  const sync = () => {
    const r = respInfo(resp.value);
    const retained = mode.value === "retained" || r.founder_only;
    if (r.founder_only) mode.value = "retained";
    [kind, role, person, approval].forEach(el => { el.disabled = retained; });
    role.hidden = kind.value !== "role"; person.hidden = kind.value !== "collaborator";
    opsRow.querySelectorAll("input").forEach(c => { c.disabled = retained || !r.plan_section; if (c.disabled) c.checked = false; });
    if (kind.value === "role") approval.value = "each_change";
    drawScope();
    syncOps();
  };
  if (init) {
    resp.value = init.responsibility; level.value = init.project_id ? "project" : "workspace"; mode.value = init.mode;
    if (init.assignee_kind !== "founder") { kind.value = init.assignee_kind; if (init.assignee_kind === "role") role.value = init.assignee; else person.value = init.assignee; }
    approval.value = init.approval; task.value = init.task; deliv.value = init.deliverables.join("; ");
    init.operations.forEach(o => { ops[o].checked = true; });
  } else mode.value = "delegated";
  [resp, level, mode, kind].forEach(el => el.addEventListener("change", sync));
  sync();
  if (init) init.operations.forEach(o => { if (!ops[o].disabled) ops[o].checked = true; });
  const save = h("button", { type: "button", id: id("save"), text: init ? "Save revision" : "Record" });
  save.addEventListener("click", () => {
    const body = { mode: mode.value, task: task.value, deliverables: deliv.value.split(";").map(x => x.trim()).filter(Boolean),
      operations: opt.operations.filter(o => ops[o].checked), scope: mode.value === "retained" ? null : scope() };
    if (init) Object.assign(body, { version: init.version, inputs: init.inputs });
    else { body.responsibility = resp.value; if (level.value === "project") body.project_id = p; }
    if (mode.value !== "retained") Object.assign(body, { assignee_kind: kind.value, assignee: kind.value === "role" ? role.value : person.value, approval: approval.value });
    return onSave(body);
  });
  return h("div", { "data-testid": init ? "dlg-revise-form" : "dlg-new-form" }, h("div", { class: "form-grid" },
    h("label", {}, h("span", { class: "label", text: "Responsibility" }), resp), h("label", {}, h("span", { class: "label", text: "For" }), level),
    h("label", {}, h("span", { class: "label", text: "Mode" }), mode), h("label", {}, h("span", { class: "label", text: "Held by" }), kind, role, person),
    h("div", {}, h("span", { class: "label", text: "May propose (plan items only)" }), opsRow),
    h("label", {}, h("span", { class: "label", text: "Approval" }), approval),
    h("label", {}, h("span", { class: "label", text: "Task" }), task), h("label", {}, h("span", { class: "label", text: "Deliverables" }), deliv),
    h("div", { class: "wide" }, scopeBox)),
    h("div", { class: "actions" }, save));
}

const DLG_FIELD_TEXT = { mode: "mode", assignee_kind: "holder type", assignee: "holder", operations: "operations", scope: "scope", inputs: "inputs",
  deliverables: "deliverables", approval: "approval", task: "task", status: "status" };
function delegationsSection(b, p, d, reload) {
  const opt = d.options, sec = h("section", { class: "block", "data-testid": "office-delegations" });
  const msg = h("div", {});
  const fail = e => msg.replaceChildren(errorBox(e));
  const rows = d.delegations.map(x => {
    const act = async (path, body) => { try { await api("POST", `/api/brands/${b}/delegations/${x.id}/${path}`, body); reload(); } catch (e) { fail(e); } };
    const hist = h("details", { class: "small" }, h("summary", { text: `History (${x.version} version${x.version > 1 ? "s" : ""})` }),
      h("div", { "data-history": x.id }, h("p", { class: "muted", text: "Loading…" })));
    hist.addEventListener("toggle", async () => {
      if (!hist.open) return;
      const full = await api("GET", `/api/brands/${b}/delegations/${x.id}`);
      hist.querySelector("[data-history]").replaceChildren(h("ol", {}, full.history.map(r => h("li", { "data-version": r.version },
        `v${r.version} · ${r.action} · ${fmtDate(r.created_at)} · ${MODE_TEXT[r.snapshot.mode]} · ${r.snapshot.assignee_kind === "founder" ? "you" : r.snapshot.assignee}`
        + (r.snapshot.operations.length ? ` · may ${r.snapshot.operations.join(", ")}` : "")
        + (r.changes.length ? ` · changed: ${r.changes.map(k => DLG_FIELD_TEXT[k] || k).join(", ")}` : "")))));
    });
    let revise = null;
    if (x.status === "active") {
      revise = h("details", { class: "dlg-form", "data-testid": "dlg-revise" }, h("summary", { text: "Revise" }),
        delegationForm(opt, d.scope_choices, p, x, `rv-${x.id}`, async body => {
          try { await api("PUT", `/api/brands/${b}/delegations/${x.id}`, body); reload(); } catch (e) { fail(e); } }));
    }
    return h("li", { class: "dlg", "data-delegation": x.id, "data-status": x.status, "data-version": x.version },
      h("div", { class: "item-head" }, h("strong", { text: x.responsibility_label }),
        h("span", { class: `tag ${x.status === "ended" ? "superseded" : x.mode === "retained" ? "" : "approved"}`, text: x.status === "ended" ? "ended" : MODE_TEXT[x.mode] }),
        h("span", { class: "small muted", text: (x.project_id ? "this project" : "whole workspace") + (x.status === "active" && x.effective === false ? " · overridden here by the project record" : "") })),
      h("p", { class: "small" }, h("span", { class: "label", text: "Held by " }), x.assignee_label,
        x.assignee_kind === "role" ? h("span", { class: "small muted", text: " · coordination label, runs nothing" }) : null),
      x.task ? h("p", { class: "small", text: x.task }) : null,
      opt.responsibilities.find(r => r.key === x.responsibility).plan_section ? h("p", { class: "small", "data-testid": "dlg-boundary" },
        h("span", { class: "label", text: "Boundary " }),
        x.mode === "retained" ? "only you change it" : `may propose: ${x.operations.join(", ") || "nothing"}` + (x.scope_text ? ` · only ${x.scope_text}` : "") +
        " · locks, rejected changes and your approval of each change still apply") : null,
      x.deliverables.length ? h("p", { class: "small" }, h("span", { class: "label", text: "Deliverables " }), x.deliverables.join(" · ")) : null,
      h("p", { class: "small muted", text: `Approval: ${x.approval === "deliverable" ? "you review the delivered work" : "you approve each change"} · version ${x.version} · recorded ${fmtDate(x.created_at)}` }),
      x.status === "active" ? h("div", { class: "actions" },
        x.mode !== "retained" ? h("button", { type: "button", class: "secondary", "data-reclaim": x.id, text: "Reclaim", onclick: () => act("reclaim", { version: x.version }) }) : null,
        h("button", { type: "button", class: "secondary", "data-end": x.id, text: "End record", onclick: () => act("end", { version: x.version }) })) : null,
      revise, hist);
  });
  const form = delegationForm(opt, d.scope_choices, p, null, "dlg", async body => {
    try { await api("POST", `/api/brands/${b}/delegations`, body); reload(); } catch (e) { fail(e); } });
  sec.append(h("h2", { text: "Responsibilities" }),
    h("p", { class: "small muted", text: "No record means you hold it. Final approval always stays with you." }),
    rows.length ? h("ol", { class: "pl-items" }, rows) : h("p", { class: "empty", "data-testid": "dlg-none", text: "No responsibility recorded yet: you hold all of them." }),
    msg,
    h("details", { class: "dlg-form", "data-testid": "dlg-form" }, h("summary", { text: "Record who holds a responsibility" }), form));
  return sec;
}

// ---------- production tasks ----------
function tasksSection(b, p, d, reload) {
  const opt = d.options, sec = h("section", { class: "block", "data-testid": "office-tasks" });
  const base = `/api/brands/${b}/projects/${p}/office/tasks`;
  const msg = h("div", {});
  const cards = d.tasks.map(t => taskCard(b, p, base, t, d.records, msg, reload, d));
  // new task
  const resp = h("select", { id: "ot-resp" }, opt.responsibilities.map(r => h("option", { value: r.key, text: r.label })));
  const title = h("input", { type: "text", id: "ot-title", maxlength: 160, placeholder: "What needs doing" });
  const desc = h("textarea", { id: "ot-desc", rows: 2, maxlength: 2000, placeholder: "Notes (optional)" });
  const deps = d.tasks.filter(t => t.status !== "cancelled").map(t => [t.id, h("input", { type: "checkbox", "data-dep": t.id }), t.title]);
  const std = ["brief", "direction", "plan"].map(k => [k, h("input", { type: "checkbox", "data-input": k })]);
  const info = h("input", { type: "text", id: "ot-info", maxlength: 400, placeholder: "Information needed from you, separated by ; (e.g. Shoot date; Location)" });
  const deliv = h("input", { type: "text", id: "ot-deliv", maxlength: 600, placeholder: "Expected deliverables, separated by ;" });
  const add = h("button", { type: "button", id: "ot-add", text: "Add task" });
  // W4-C.1 F1: one retry key per form, so a double click or a retried request creates one task
  const rk = "rk-" + Array.from(crypto.getRandomValues(new Uint8Array(12)), x => x.toString(16).padStart(2, "0")).join("");
  add.addEventListener("click", async () => {
    if (add.disabled) return;
    const inputs = std.filter(([, c]) => c.checked).map(([k]) => ({ kind: k }))
      .concat(info.value.split(";").map(x => x.trim()).filter(Boolean).map(label => ({ kind: "info", label })))
      .concat(deps.filter(([, c]) => c.checked).map(([id]) => ({ kind: "task", id })));
    add.disabled = true;
    try {
      await api("POST", base, { responsibility: resp.value, title: title.value, description: desc.value, inputs, request_key: rk,
        depends_on: deps.filter(([, c]) => c.checked).map(([id]) => id), deliverables: deliv.value.split(";").map(x => x.trim()).filter(Boolean) });
      reload();
    } catch (e) { add.disabled = false; msg.replaceChildren(errorBox(e)); }
  });
  const STD_LABEL = { brief: "Brief", direction: "Approved creative direction", plan: "Production plan" };
  sec.append(h("h2", { text: "Production tasks" }),
    h("p", { class: "small muted", text: "Coordination records for this project. The holder comes from Responsibilities. Nothing starts, moves or completes unless you do it." }),
    msg, cards.length ? h("ol", { class: "pl-items" }, cards) : h("p", { class: "empty", "data-testid": "ot-none", text: "No tasks yet." }),
    h("details", { class: "dlg-form", "data-testid": "ot-form" }, h("summary", { text: "Add a production task" }),
      h("div", { class: "form-grid" },
        h("label", {}, h("span", { class: "label", text: "Responsibility" }), resp), h("label", {}, h("span", { class: "label", text: "Title" }), title),
        h("label", { class: "wide" }, h("span", { class: "label", text: "Description" }), desc),
        h("div", {}, h("span", { class: "label", text: "Needs" }), h("div", { class: "chk-row" }, std.map(([k, c]) => h("label", { class: "inline" }, c, ` ${STD_LABEL[k]}`)))),
        h("div", {}, h("span", { class: "label", text: "Depends on (approved first)" }), h("div", { class: "chk-row" },
          deps.length ? deps.map(([, c, t]) => h("label", { class: "inline" }, c, ` ${t}`)) : h("span", { class: "small muted", text: "No other tasks" }))),
        h("label", {}, h("span", { class: "label", text: "Information needed" }), info), h("label", {}, h("span", { class: "label", text: "Deliverables" }), deliv)),
      h("div", { class: "actions" }, add)));
  return sec;
}

function taskCard(b, p, base, t, records, msg, reload, d) {
  const sh = t.since_handoff;
  const act = async (action, extra) => {
    try { await api("POST", `${base}/${t.id}/action`, { action, version: t.version, ...extra }); reload(); } catch (e) { msg.replaceChildren(errorBox(e)); }
  };
  const note = h("input", { type: "text", maxlength: 2000, placeholder: "Note (needed to request changes)", "data-note": t.id });
  const acts = h("div", { class: "actions" });
  const founder = t.holder.assignee_kind === "founder";
  if (["open", "changes_requested"].includes(t.status))
    acts.append(h("button", { type: "button", "data-act": "start", disabled: t.blocked, text: "Start", onclick: () => act("start") }));
  if (t.status === "in_progress" && founder) acts.append(h("button", { type: "button", "data-act": "complete", text: "Mark complete", onclick: () => act("complete") }));
  let handoff = null;
  if (t.status === "in_progress" || t.status === "handed_off") {  // handed_off: a refreshed handoff of changed deliverables
    const picks = records.map(r => [r, h("input", { type: "checkbox", "data-ref": `${r.kind}:${r.id}` })]);
    handoff = h("details", { "data-testid": "ot-handoff", open: !!(sh && sh.blocking) }, h("summary", { class: "small", text: t.status === "handed_off" ? "Record a refreshed handoff (current revisions)" : founder ? "Or hand off with deliverables" : "Hand off for your review" }),
      picks.length ? h("div", { class: "chk-row" }, picks.map(([r, c]) => h("label", { class: "inline" }, c, ` ${r.label}`))) :
        h("p", { class: "small muted", text: "This project has no records to hand off yet." }),
      h("div", { class: "actions" }, h("button", { type: "button", "data-act": "handoff", text: "Record handoff",
        onclick: () => act("handoff", { deliverables: picks.filter(([, c]) => c.checked).map(([r]) => ({ kind: r.kind, id: r.id })), note: note.value }) })));
  }
  if (t.status === "handed_off") acts.append(
    h("button", { type: "button", "data-act": "approve", text: "Approve", disabled: !!(sh && sh.blocking),
      title: sh && sh.blocking ? "Changed since the handoff: record a refreshed handoff first" : null, onclick: () => act("approve", { note: note.value }) }),
    h("button", { type: "button", class: "secondary", "data-act": "request_changes", text: "Request changes", onclick: () => act("request_changes", { note: note.value }) }));
  if (!["approved", "cancelled"].includes(t.status))
    acts.append(h("button", { type: "button", class: "link", "data-act": "cancel", text: "Cancel task", onclick: () => act("cancel") }));
  const inputs = t.inputs_status.length ? h("ul", { class: "small ot-inputs" }, t.inputs_status.map(it => {
    let provide = null;
    if (it.kind === "info" && !["approved", "cancelled"].includes(t.status)) {
      const box = h("input", { type: "text", maxlength: 500, value: it.value || "", "data-info": it.label, "aria-label": it.label });
      provide = h("span", {}, " ", box, h("button", { type: "button", class: "secondary", "data-provide": it.label, text: "Save", onclick: async () => {
        try { await api("POST", `${base}/${t.id}/input`, { version: t.version, label: it.label, value: box.value }); reload(); } catch (e) { msg.replaceChildren(errorBox(e)); } } }));
    }
    return h("li", { "data-input-ok": String(it.available) }, h("span", { class: `tag ${it.available ? "approved" : "warn"}`, text: it.available ? "available" : "missing" }),
      ` ${it.label} · ${it.kind === "info" && it.value ? `“${it.value}” (yours)` : it.detail}`, provide);
  })) : null;
  // W2-B: what changed since the handoff (deliverables and the inputs the work was produced against)
  let since = null;
  if (sh && (sh.deliverables.length || sh.inputs.length || sh.inputs_unknown)) {
    since = h("div", { class: `notice ${sh.blocking ? "warn" : ""}`, "data-testid": "ot-since-handoff", "data-blocking": String(sh.blocking) },
      h("p", {}, h("strong", { text: t.status === "approved" ? "Changed since your approval " : "Changed since the handoff " }),
        sh.blocking ? "· check the work against the current records, then record a refreshed handoff before approving." : t.status === "approved" ? "· your approval stays a record of what was handed off." : "· nothing here blocks approval."),
      h("ul", { class: "small" },
        sh.deliverables.map(x => h("li", { "data-changed": "deliverable" }, h("span", { class: "tag warn", text: "deliverable" }), ` ${x}`)),
        sh.inputs.map(x => h("li", { "data-changed": x.material ? "material" : "informational" }, h("span", { class: `tag ${x.material ? "warn" : ""}`, text: x.material ? "input · material" : "input · not relied on" }), ` ${x.label}: ${x.detail}`)),
        sh.inputs_unknown ? h("li", { "data-changed": "unknown" }, "Input revisions were not recorded with this handoff.") : null));
  }
  const upstream = (t.upstream || []).length ? h("div", { class: "small", "data-testid": "ot-upstream" }, h("span", { class: "label", text: "Relies on " }),
    h("ul", {}, t.upstream.map(u => h("li", {}, `“${u.task}” (${u.responsibility}, ${TASK_STATUS_TEXT[u.status].toLowerCase()})`,
      u.deliverables && u.deliverables.length ? `: ${u.deliverables.map(r => r.label).join(" · ")}` : "",
      u.moved_since_approval && u.moved_since_approval.length ? h("span", { class: "tag warn", text: `moved since approval: ${u.moved_since_approval.join(", ")}` }) : null)))) : null;
  const need = workPackageView(b, p, base, t, d, msg, reload);
  const events = h("details", { class: "small" }, h("summary", { text: "History" }), h("div", { "data-events": t.id }));
  events.addEventListener("toggle", async () => {
    if (!events.open) return;
    const full = await api("GET", `${base}/${t.id}`);
    events.querySelector("[data-events]").replaceChildren(h("ol", {}, full.events.map(e => h("li", {},
      `${fmtDate(e.created_at)} · ${e.action.replace("_", " ")} · ${e.from_status ? TASK_STATUS_TEXT[e.from_status] + " → " : ""}${TASK_STATUS_TEXT[e.to_status]}${e.detail ? " · " + e.detail : ""} · by you`))));
  });
  return h("li", { class: "pl-item ot", "data-task": t.id, "data-status": t.status },
    h("div", { class: "item-head" }, h("strong", { text: t.title }),
      h("span", { class: `tag ot-${t.status}`, text: TASK_STATUS_TEXT[t.status] }), t.blocked ? h("span", { class: "tag warn", "data-blocked": "1", text: "blocked" }) : null),
    h("p", { class: "small" }, h("span", { class: "muted", text: `${t.responsibility_label} · held by ` }), holderText(t.holder)),
    t.description ? h("p", { class: "small prose", text: t.description }) : null,
    t.work_request ? h("p", { class: "small muted", "data-testid": "ot-work-request", "data-wr": t.work_request.id },
      `From your work request ${t.work_request.id} · ${fmtDate(t.work_request.created_at)}`,
      t.work_request.conversation_id ? h("span", {}, " · ", h("a", { href: refHref(b, p, { kind: "conversation", id: t.work_request.conversation_id }), text: "open the conversation" })) : null) : null,
    t.work_request ? h("div", { class: "notice small", "data-testid": "ot-scope" }, h("p", { text: t.work_request.scope.statement }),
      (t.work_request.notes || []).length ? h("ul", { class: "muted" }, t.work_request.notes.map(n => h("li", { text: n }))) : null) : null,
    t.dependencies.length ? h("p", { class: "small" }, h("span", { class: "label", text: "After " }),
      t.dependencies.map(x => `${x.title} (${TASK_STATUS_TEXT[x.status].toLowerCase()})`).join(" · ")) : null,
    inputs,
    t.deliverables.length ? h("p", { class: "small" }, h("span", { class: "label", text: "Deliverables " }), t.deliverables.join(" · ")) : null,
    t.handoff ? h("p", { class: "small", "data-testid": "ot-handoff-refs" }, h("span", { class: "label", text: "Handed off " }),
      t.handoff.deliverables.map(r => r.label).join(" · ") + (t.handoff.note ? ` — “${t.handoff.note}”` : "")) : null,
    t.review_note ? h("p", { class: "small" }, h("span", { class: "label", text: "Your review " }), t.review_note) : null,
    upstream, since,
    ["in_progress", "handed_off"].includes(t.status) ? note : null, acts, handoff, need, events);
}

// ---------- W2-B: the specialist work package, and a bridge request prepared from it ----------
// CW-PARALLEL-PACKAGE-FRESHNESS-01/-02 and issue #155 (docs/PARALLEL_PACKAGE_FRESHNESS.md PF1-PF26): every explicit open or Refresh reads the package
// again (one GET, no timers); a late, superseded or closed-view response is discarded; an earlier read is never shown as current; a
// response is validated and rendered off-document before it replaces anything; the bridge is mounted once and never rebuilt.
// Comparison (PF22/PF24-PF26, docs/PARALLEL_PACKAGE_FRESHNESS.md): the response IS what the package is made of, so every part of it
// is compared except `delivery_record` (internal bookkeeping, never shown or downloaded). Inputs and upstream rows are matched by name,
// never by position. A recorded absence (null) is a value like any other.
const PACKAGE_PARTS = { capability: "Capability note", project: "Project", brand: "Brand context", task: "Task", holder: "Who holds it",
  founder_instructions: "Your instructions and requested changes", "decisions.approved_direction": "Approved direction",
  "decisions.brand_decisions": "Brand decisions", brief: "Brief", missing: "Missing", authority: "May change and approval",
  omitted: "What was left out to keep it short", selected: "Related workspace records", plan: "Plan context",
  premise_marks: "Unconfirmed details" };
function canonicalJson(v) {  // pure: JSON with sorted keys
  if (Array.isArray(v)) return `[${v.map(canonicalJson).join(",")}]`;
  if (v && typeof v === "object") return `{${Object.keys(v).sort().map(k => `${JSON.stringify(k)}:${canonicalJson(v[k])}`).join(",")}}`;
  return JSON.stringify(v === undefined ? null : v);
}
function packageSnapshot(k) {  // pure: name of a part -> { label, items (sorted canonical JSON), absent, avail }
  const out = new Map();
  const part = (key, v) => out.set(key, { label: PACKAGE_PARTS[key] || key, items: [canonicalJson(v)], absent: v === null });
  for (const [key, v] of Object.entries(k)) {
    if (["delivery_record", "inputs", "upstream"].includes(key)) continue;
    if (key === "decisions") for (const [sub, x] of Object.entries(v)) part(`decisions.${sub}`, x);
    else part(key, v);
  }
  const rows = (key, label, x) => {
    if (!out.has(key)) out.set(key, { label, items: [], avails: [] });
    out.get(key).items.push(canonicalJson(x));
    out.get(key).avails.push(x.available);
  };
  for (const x of k.inputs) rows(`input:${canonicalJson([x.kind, x.label])}`, `Input ${x.label}`, x);
  for (const u of k.upstream) rows(`upstream:${u.task}`, `Upstream “${u.task}”`, u);
  for (const x of out.values()) {
    x.items.sort();
    if (x.avails && x.avails.length === 1) x.avail = x.avails[0];
  }
  return out;
}
function packageChanges(prev, next) {  // pure: compare two packageSnapshot maps; null prev = no earlier read in this view
  if (!prev) return null;
  const r = { changed: [], added: [], removed: [] };
  for (const [key, n] of next) {
    const o = prev.get(key);
    if (!o) r.added.push(n.label);
    else if (canonicalJson(o.items) !== canonicalJson(n.items)) {
      let note = "";
      if (o.items.length > 1 || n.items.length > 1) note = " (more than one item has this name)";
      else if (o.avail !== n.avail) note = ` (now ${n.avail ? "available" : "missing"})`;
      else if (o.absent) note = " (now recorded)";
      else if (n.absent) note = " (no longer recorded)";
      r.changed.push(n.label + note);
    }
  }
  for (const [key, o] of prev) if (!next.has(key)) r.removed.push(o.label);
  return r;
}
function packageChangeNote(ch) {
  if (!ch) return h("p", { class: "small muted", "data-pkg-changes": "first", text: "First read in this view: no earlier read to compare with." });
  const rows = [["changed", ch.changed, "changed since the previous read"], ["added", ch.added, "new since the previous read"],
    ["removed", ch.removed, "no longer in the package"]];
  const caveat = "Text left out or shortened to fit the package is not all compared.";
  if (!rows.some(([, xs]) => xs.length)) return h("p", { class: "small", "data-pkg-changes": "none",
    text: `No change: the package read now is the same as the previous read. ${caveat}` });
  return h("div", { class: "notice warn small", "data-pkg-changes": "some" }, h("p", { text: "Compared with the package shown before this read:" }),
    h("ul", {}, rows.flatMap(([kind, xs, txt]) => xs.map(x => h("li", { "data-pkg-change": kind, text: `${x}: ${txt}` })))),
    h("p", { class: "muted", text: caveat }));
}
function packageShapeOk(k) {  // pure (PF13): the fields the renderer reads
  const obj = x => x !== null && typeof x === "object" && !Array.isArray(x), arr = Array.isArray;
  return obj(k) && typeof k.capability === "string" && obj(k.holder) && obj(k.authority) && obj(k.decisions) && obj(k.task) && obj(k.brand)
    && arr(k.inputs) && arr(k.upstream) && arr(k.missing) && arr(k.omitted) && arr(k.decisions.brand_decisions)
    && arr(k.authority.plan_sections_changeable) && arr(k.authority.operations) && arr(k.task.expected_deliverables)
    && obj(k.founder_instructions) && arr(k.founder_instructions.change_requests) && arr(k.founder_instructions.provided_information)
    && k.inputs.every(obj) && k.upstream.every(obj);
}
function upstreamItem(u) {  // PF19
  const moved = u.moved_since_approval || [], snap = (u.deliverables || []).length > 0;
  const recs = (u.deliverables || []).map(r => r.label).join(" · ");  // PF23: the server's label already names the revision
  return h("li", { "data-upstream-moved": String(!!moved.length), "data-upstream-snapshot": snap ? "handoff" : "none" },
    snap ? `“${u.task}” — approved handoff snapshot (revisions handed off): ${recs}`
      : `“${u.task}” — completed directly, no handoff records: no snapshot${u.note ? ` (${u.note})` : ""}`,
    moved.map(m => /\(no longer available\)$/.test(m)
      ? h("span", { class: "tag warn", "data-moved": "unavailable", text: `unavailable now: ${m.replace(/ \(no longer available\)$/, "")}` })
      : h("span", { class: "tag warn", "data-moved": "revised", text: `revised since approval: ${m}` })));
}
function workPackageView(b, p, base, t, d, msg, reload) {
  const box = h("div", { "data-package": t.id });
  const bridgeSlot = h("div", { "data-pkg-bridge": t.id });  // PF12: outside the re-rendered box, filled once
  const status = h("div", { class: "small", role: "status", "data-pkg-state": "idle" });
  let seq = 0, shownSnap = null, shownAt = null, bridgeMounted = false;
  const setState = (st, ...kids) => { status.dataset.pkgState = st; box.dataset.pkgState = st; status.replaceChildren(...kids); };
  const earlier = () => shownAt ? ` The package below is an earlier read (${fmtDate(shownAt)}) and may be out of date.` : "";
  const markStale = () => { if (shownAt) box.dataset.stale = "1"; };
  const load = async () => {  // never rejects (PF15)
    const mine = ++seq, nav = state.nav, epoch = state.wsEpoch;
    const current = () => mine === seq && det.open && det.isConnected && nav === state.nav && epoch === state.wsEpoch;
    markStale();
    setState(shownAt ? "refreshing" : "loading", `Reading the current package…${earlier()}`);
    const fail = (why, e) => {
      markStale();
      setState("failed", h("strong", { text: why }), earlier() || " Nothing is shown.", e ? " " : null, e ? errorBox(e) : null);
    };
    let k;
    try { k = await api("GET", `${base}/${t.id}/package`); }
    catch (e) { if (current() && !(e instanceof StaleNavigation)) fail("Could not read the current package.", e); return; }
    if (!current()) return;
    if (!packageShapeOk(k)) { fail("Could not read the current package: the response was empty or incomplete."); return; }
    let nodes, snap;
    try { snap = packageSnapshot(k); nodes = packageNodes(k, packageChanges(shownSnap, snap)); }
    catch (e) { fail("Could not show the current package.", e); return; }  // PF14: nothing replaced, baseline kept
    box.replaceChildren(...nodes);
    shownSnap = snap; shownAt = new Date().toISOString();
    delete box.dataset.stale;
    setState("fresh", `Current package, read ${fmtDate(shownAt)}.`);
    if (!bridgeMounted) {
      bridgeMounted = true;
      let br;
      try { br = bridgeFromTask(b, p, t, d, msg); } catch (e) { br = errorBox(e); }
      if (br) bridgeSlot.replaceChildren(br.dataset && br.dataset.testid === "ot-bridge" ? h("p", { class: "small muted", "data-bridge-context": "page",
        text: "The bridge below uses the task as loaded with this page; refreshing the work package does not change or resend it." }) : "", br);
    }
  };
  const refresh = h("button", { type: "button", class: "secondary", "data-pkg-refresh": t.id, text: "Refresh", onclick: () => { load(); } });
  const det = h("details", { class: "small", "data-testid": "ot-package" }, h("summary", { text: "What this needs (work package)" }),
    h("div", { class: "actions" }, refresh), status, box, bridgeSlot);
  det.addEventListener("toggle", () => {
    if (det.open) { load(); return; }  // PF1/PF8: each explicit open reads again
    seq++;  // PF15: closing invalidates a read in flight
    if (shownAt) { markStale(); setState("idle", `Closed. The package below is an earlier read (${fmtDate(shownAt)}); opening reads it again.`); }
    else setState("idle");
  });
  const packageNodes = (k, changes) => {
    const fi = k.founder_instructions, au = k.authority, dir = k.decisions.approved_direction;
    const kv = (label, val) => val === null || val === undefined || val === "" || (Array.isArray(val) && !val.length) ? null : [h("dt", { text: label }), h("dd", {}, val)];
    const appr = k.upstream.filter(u => u.status === "approved");
    return [
      packageChangeNote(changes),
      h("p", { class: "muted", "data-testid": "package-capability", text: k.capability }),
      h("dl", { class: "kv" },
        kv("Held by", `${k.holder.label} · ${MODE_TEXT[k.holder.mode]}${k.holder.runs_nothing ? " · a coordination label, runs nothing" : ""}`),
        kv("Your instructions", [fi.delegation_task, fi.task_description].filter(Boolean).join(" — ")),
        kv("Changes you requested", fi.change_requests.length ? h("ol", {}, fi.change_requests.map(n => h("li", { text: n }))) : null),
        kv("Information you provided", fi.provided_information.map(x => `${x.label}: ${x.value}`).join(" · ")),
        kv("Creative decisions", [dir ? `approved direction ${dir.number}` : "", k.decisions.brand_decisions.length ? `${k.decisions.brand_decisions.length} approved brand decision(s)` : ""].filter(Boolean).join(" · ")),
        kv("Brand context", Object.keys(k.brand).filter(x => !["name", "version"].includes(x)).join(", ")),
        kv("Inputs", h("ul", {}, k.inputs.map(x => h("li", {}, h("span", { class: `tag ${x.available ? "approved" : "warn"}`, text: x.available ? "available" : "missing" }), ` ${x.label} · ${x.detail}`)))),
        kv("Approved upstream work", appr.length ? [h("ul", {}, appr.map(upstreamItem)), h("p", { class: "muted", "data-testid": "package-snapshot-note",
          text: "Only these upstream entries are approval snapshots; the brief, plan and inputs above are read from the current records. Nothing was adopted or approved automatically." })] : null),
        kv("Missing", k.missing.join(" · ")),
        kv("May change", au.plan_sections_changeable.length ? `${au.plan_sections_changeable.join(", ")} · ${au.operations.join(", ") || "nothing"}${au.scope ? " · only " + au.scope : ""}` : "no plan items (you or a collaborator record the result as a handoff)"),
        kv("Expected deliverables", k.task.expected_deliverables.join(" · ")),
        kv("Approval", `${au.approval}; ${au.locks}; final approval is ${au.final_approval}`),
        kv("Plan context", k.plan ? `plan ${k.plan.number} (${k.plan.status}, revision ${k.plan.revision}): ${Object.keys(k.plan.sections).join(", ")}` : "no plan"),
        kv("Left out to keep it short", k.omitted.join(" · "))),
      h("div", { class: "actions" }, h("a", { class: "button secondary", href: `${base}/${t.id}/package.txt`, download: "", "data-testid": "package-download", text: "Download for a collaborator (.txt)" })),
      h("p", { class: "small muted", "data-testid": "package-download-note", text: "The download is generated again from the current records when you click it, so it can differ from the copy shown here if records changed since this read." }),
    ];
  };
  return det;
}

function bridgeFromTask(b, p, t, d, msg) {
  const r = d.options.responsibilities.find(x => x.key === t.responsibility);
  const ch = d.scope_choices;
  if (!r.proposal_task || t.holder.assignee_kind !== "role" || !["open", "in_progress", "changes_requested"].includes(t.status)) return null;
  const out = h("div", {});
  if (!ch.plan || ch.plan.status !== "draft") return h("p", { class: "small muted", text: "A bridge request changes a draft plan only. Open or start a draft in Production planning first." });
  const req = h("textarea", { rows: 3, maxlength: 2000, "data-task-request": t.id, placeholder: "Your request for this task, in your own words" });
  req.value = t.description || "";
  const base = `/api/brands/${b}/projects/${p}/proposals`;
  const send = async extra => {
    const body = { task: r.proposal_task, request: req.value, plan_id: ch.plan.id, plan_revision: ch.plan.revision,
      include: { brand: false, brief: true, direction: true, annotations: false }, references: [], office_task_id: t.id, ...extra };
    if (t.holder.scope) body.scope = t.holder.scope;
    try { out.replaceChildren(packageView(b, p, base, await api("POST", `${base}/requests`, body))); }
    catch (e) {
      if (e.status === 409 && e.data && e.data.scope_confirmation) {
        const pv = e.data.scope_confirmation;
        out.replaceChildren(scopeChoice(pv, { scope: () => send({ scope: pv.scope }), widen: () => send({ widen: { confirmed: true } }),
          reword: () => { out.replaceChildren(); req.focus(); }, cancel: () => out.replaceChildren() }));
      } else out.replaceChildren(errorBox(e));
    }
  };
  return h("div", { class: "bridge-from-task", "data-testid": "ot-bridge" }, h("h4", { text: "Ask for help through the manual AI bridge" }),
    h("p", { class: "small muted", text: `Prepares a context package for ${t.holder.assignee_label} under its delegation, with this work package attached. Nothing is sent: you copy it into an AI chat yourself, paste the reply back and accept each change.` }),
    req, h("div", { class: "actions" }, h("button", { type: "button", "data-bridge-prepare": t.id, text: "Prepare bridge request", onclick: () => send({}) })),
    (t.requests || []).length ? h("p", { class: "small muted", "data-testid": "ot-requests", text: `${t.requests.length} request(s) prepared for this task: ` +
      t.requests.map(q => `${q.id} (${q.replies || "no reply yet"})`).join(", ") }) : null, out);
}

// ---------- compact state of play for the Creative Partner page ----------
async function partnerStatePanel(b, p) {
  let s;
  try { s = await api("GET", `/api/brands/${b}/projects/${p}/office/state`); } catch (e) { if (e instanceof StaleNavigation) throw e; return null; }  // a newer route owns the page
  const keys = ["brief", "creative_direction", "plan", "script", "schedule"];
  return h("section", { class: "block", "data-testid": "partner-sop" }, h("h2", { text: "State of play" }),
    h("dl", { class: "kv" }, s.items.filter(i => keys.includes(i.key)).map(i => [h("dt", { text: i.label }), h("dd", {}, stateChips(i.states))])),
    h("p", { class: "small", text: s.pending.length ? `${s.pending.length} decision${s.pending.length > 1 ? "s" : ""} wait for you.` : "Nothing waits for your decision." }),
    s.pending.length ? h("ul", { class: "list small", "data-testid": "partner-pending" }, s.pending.slice(0, 8).map(x => {  // W4-A U7
      const href = refHref(b, p, x.ref);
      return h("li", { "data-pending": x.kind }, href ? h("a", { href, text: x.label }) : h("span", { text: x.label }));
    })) : null,
    h("div", { class: "actions" },
      h("a", { class: "button secondary", href: `#/overview?${projectQuery(b, p)}`, "data-testid": "open-overview", text: "Open project overview" }),
      h("a", { class: "button secondary", href: `#/office?brand=${b}&project=${p}`, "data-testid": "open-office", text: "Open the production office" })));
}
