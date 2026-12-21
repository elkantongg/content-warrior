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
// CW-PARALLEL-OFFICE-TASK-CONTINUITY-01/-02 (docs/OFFICE_TASK_CONTINUITY_ACCEPTANCE.md OT1–OT18): one in-flight change per
// form or card, frozen intent, success only when the server's own event record matches what was sent, unknown outcomes kept
// until the founder checks, and every click and settlement only for the view that drew it.
const OT_EVENT = { start: ["started", "in_progress"], handoff: ["handed_off", "handed_off"], approve: ["approved", "approved"],
  request_changes: ["changes_requested", "changes_requested"], complete: ["completed", "approved"], cancel: ["cancelled", "cancelled"] };
const OT_ID = /^ot_[0-9a-f]{16}$/;
function otFailure(e, extra) {  // OT15: refused only when this server answered on a path that stores nothing
  const pre = [400, 403, 413].concat(extra || []);
  return e instanceof ApiError && e.data && typeof e.data.error === "string" && pre.includes(e.status) ? "refused" : "unknown";
}
function otKey() { return "rk-" + Array.from(crypto.getRandomValues(new Uint8Array(12)), x => x.toString(16).padStart(2, "0")).join(""); }
function otCanon(x) {  // key-order-independent JSON, for deep equality of server records with what was sent
  if (Array.isArray(x)) return `[${x.map(otCanon).join(",")}]`;
  if (x && typeof x === "object") return `{${Object.keys(x).sort().map(k => JSON.stringify(k) + ":" + otCanon(x[k])).join(",")}}`;
  return JSON.stringify(x === undefined ? null : x);
}
const otSame = (x, y) => otCanon(x) === otCanon(y);
const otTrim = s => String(s == null ? "" : s).trim();
function otCreated(t, b, p, body) {  // OT13: the creation event (version 1) carries exactly what was sent; not proof of the caller
  if (!t || typeof t !== "object" || !OT_ID.test(String(t.id || "")) || t.brand_id !== b || t.project_id !== p || !Array.isArray(t.events)) return false;
  const ev = t.events.find(e => e && e.version === 1), s = ev && ev.snapshot;
  return !!s && typeof s === "object" && ev.action === "created" && ev.from_status == null && ev.to_status === "open" && s.status === "open"
    && s.responsibility === body.responsibility && s.title === otTrim(body.title) && s.description === otTrim(body.description)
    && otSame(s.depends_on, body.depends_on) && otSame(s.inputs, body.inputs) && otSame(s.deliverables, body.deliverables);
}
function otApplied(r, b, p, t, sent) {  // OT14: the event at rendered + 1 records exactly this change; returns that event
  if (!r || typeof r !== "object" || r.id !== t.id || r.brand_id !== b || r.project_id !== p || !Number.isInteger(r.version)
    || r.version <= t.version || !Array.isArray(r.events)) return null;
  const ev = r.events.find(e => e && e.version === t.version + 1), s = ev && ev.snapshot;
  if (!s || typeof s !== "object" || ev.from_status !== t.status) return null;
  const note = otTrim(sent.body.note);
  let ok;
  if (sent.kind === "input") {
    const val = otTrim(sent.body.value), label = otTrim(sent.label);
    const it = Array.isArray(s.inputs) ? s.inputs.find(x => x && x.kind === "info" && x.label === label) : null;
    ok = ev.action === "input_provided" && ev.to_status === t.status && ev.detail === `${label}: ${val ? "provided" : "cleared"}`
      && !!it && (val ? it.value === val : !("value" in it));
  } else {
    const [action, to] = OT_EVENT[sent.action] || [];
    ok = !!action && ev.action === action && ev.to_status === to && ev.detail === note;
    if (ok && (sent.action === "approve" || sent.action === "request_changes")) ok = s.review_note === note;
    if (ok && sent.action === "handoff") {
      const hd = s.handoff;
      ok = !!hd && typeof hd === "object" && hd.note === note && Array.isArray(hd.deliverables)
        && otSame(hd.deliverables.map(x => x && typeof x === "object" ? { kind: x.kind, id: x.id } : null), sent.body.deliverables);
    }
  }
  return ok && s.status === ev.to_status ? ev : null;
}
function otIntent(s) {
  const v = s.kind === "input" ? String(s.body.value).trim() : "";
  return (s.kind === "input" ? `Information “${s.label}” ${v ? `set to “${v}”` : "cleared"}` : `${s.action.replace("_", " ")}`) + ` at version ${s.body.version}`;
}
function otCoordinator(reload, root) {  // OT11/OT17: one owner per drawn section; no redraw silently discards another change
  const nav = state.nav, hash = state.shownHash, epoch = state.wsEpoch;
  const ops = new Map(), drafts = new Map();
  const live = () => root.isConnected && nav === state.nav && hash === state.shownHash && epoch === state.wsEpoch;
  const others = (tok, phase) => [...ops].filter(([k, o]) => k !== tok && o.phase === phase).map(([, o]) => o.label);
  const draftCount = () => [...drafts.values()].filter(f => f()).length;
  const co = {
    live,
    hold: (tok, label) => ops.set(tok, { phase: "sending", label }),
    unknown: tok => { const o = ops.get(tok); if (o) o.phase = "unknown"; },
    release: tok => ops.delete(tok),
    addDraft: (tok, f) => drafts.set(tok, f),
    redraw(tok, box) {  // every explicit redraw of the tasks goes through here
      if (!live()) return;
      const sending = others(tok, "sending");
      if (sending.length) {
        box.replaceChildren(h("p", { class: "notice warn small", role: "status", "data-testid": "ot-redraw-wait",
          text: `Not redrawn: still being sent: ${sending.join("; ")}. Wait until it settles.` }));
        return;
      }
      const unk = others(tok, "unknown"), n = draftCount();
      if (!unk.length && !n) { reload(); return; }
      const ack = h("input", { type: "checkbox", "data-testid": "ot-redraw-ack" });
      const go = h("button", { type: "button", class: "secondary", "data-testid": "ot-redraw-confirm", disabled: true, text: "Redraw anyway",
        onclick: () => { if (ack.checked && live() && !others(tok, "sending").length) reload(); } });
      ack.addEventListener("change", () => { go.disabled = !ack.checked; });
      box.replaceChildren(h("div", { class: "notice warn small", role: "alert", "data-testid": "ot-redraw-risk", "data-unknown": String(unk.length), "data-drafts": String(n) },
        unk.length ? h("p", { text: `Still unresolved here (outcome unknown): ${unk.join("; ")}. Redrawing removes their notices; their outcome stays unknown until you check those tasks.` }) : null,
        n ? h("p", { text: `${n} unsent note, choice or draft here would be discarded (copy it first).` }) : null,
        h("label", { class: "inline" }, ack, " I understand what the redraw discards"), h("div", { class: "actions" }, go)));
    },
    settle(tok, box, text) {  // a verified success redraws automatically only when nothing else would be lost
      const o = ops.get(tok);
      if (o) o.phase = "done";
      if (!others(tok, "sending").length && !others(tok, "unknown").length && !draftCount()) { reload(); return; }
      const res = h("div", {});
      box.replaceChildren(h("div", { class: "notice", role: "status", "data-testid": "ot-done" },
        h("p", { text: `${text} Not redrawn yet: another change here is pending or unresolved, or an unsent note or draft would be discarded. This part stays frozen because it shows the earlier version.` }),
        h("div", { class: "actions" }, h("button", { type: "button", class: "secondary", "data-testid": "ot-show-updated",
          text: "Show updated tasks", onclick: () => co.redraw(tok, res) })), res));
    },
  };
  return co;
}

function tasksSection(b, p, d, reload) {
  const opt = d.options, sec = h("section", { class: "block", "data-testid": "office-tasks" });
  const base = `/api/brands/${b}/projects/${p}/office/tasks`;
  const msg = h("div", {});
  const co = otCoordinator(reload, sec);
  const cards = d.tasks.map(t => taskCard(b, p, base, t, d.records, msg, reload, d, co));
  // new task
  const resp = h("select", { id: "ot-resp" }, opt.responsibilities.map(r => h("option", { value: r.key, text: r.label })));
  const title = h("input", { type: "text", id: "ot-title", maxlength: 160, placeholder: "What needs doing" });
  const desc = h("textarea", { id: "ot-desc", rows: 2, maxlength: 2000, placeholder: "Notes (optional)" });
  const deps = d.tasks.filter(t => t.status !== "cancelled").map(t => [t.id, h("input", { type: "checkbox", "data-dep": t.id }), t.title]);
  const std = ["brief", "direction", "plan"].map(k => [k, h("input", { type: "checkbox", "data-input": k })]);
  const info = h("input", { type: "text", id: "ot-info", maxlength: 400, placeholder: "Information needed from you, separated by ; (e.g. Shoot date; Location)" });
  const deliv = h("input", { type: "text", id: "ot-deliv", maxlength: 600, placeholder: "Expected deliverables, separated by ;" });
  const add = h("button", { type: "button", id: "ot-add", text: "Add task" });
  const addBox = h("div", { "data-testid": "ot-add-state" });
  const fields = [resp, title, desc, info, deliv, ...std.map(([, c]) => c), ...deps.map(([, c]) => c)];
  const freeze = on => { fields.forEach(x => { x.disabled = on; }); add.disabled = on; };
  // W4-C.1 F1: one retry key per attempt, so a double click or a retried request creates one task. OT1/OT12: body and key
  // are captured once per attempt; only the Add button starts an attempt; retry, check and abandon act on their own attempt.
  let rk = otKey(), att = null, created = false;
  const addTok = {}, resp0 = resp.value;
  co.addDraft(addTok, () => !att && !created && !!(resp.value !== resp0 || title.value.trim() || desc.value.trim() || info.value.trim()
    || deliv.value.trim() || fields.some(x => x.type === "checkbox" && x.checked)));
  const capture = () => {
    const inputs = std.filter(([, c]) => c.checked).map(([k]) => ({ kind: k }))
      .concat(info.value.split(";").map(x => x.trim()).filter(Boolean).map(label => ({ kind: "info", label })))
      .concat(deps.filter(([, c]) => c.checked).map(([id]) => ({ kind: "task", id })));
    return { responsibility: resp.value, title: title.value, description: desc.value, inputs, request_key: rk,
      depends_on: deps.filter(([, c]) => c.checked).map(([id]) => id), deliverables: deliv.value.split(";").map(x => x.trim()).filter(Boolean) };
  };
  const current = a => !!a && att === a && co.live();
  const checkAdd = async (a, box) => {  // OT3/OT16: read-only; a title match is not proof of this attempt
    if (!current(a) || a.sending || a.checking) return;
    a.checking = true;
    const want = a.body.title.trim();
    box.replaceChildren(h("p", { class: "small muted", text: "Reading the current tasks…" }));
    let cur = null, err = null;
    try { cur = await api("GET", `/api/brands/${b}/projects/${p}/office`); } catch (e) { err = e; }
    a.checking = false;
    if (!current(a) || !box.isConnected) return;  // abandoned, replaced or another view: nothing here changes
    const ok = !err && !!cur && Array.isArray(cur.tasks) && cur.tasks.every(x => x && OT_ID.test(String(x.id || "")) && x.brand_id === b && x.project_id === p);
    if (!ok) { box.replaceChildren(errorBox(err || new Error("The reply was not this project's tasks; still unknown."))); return; }
    const same = cur.tasks.filter(x => x.title === want);
    box.replaceChildren(h("div", { class: "small", "data-testid": "ot-add-check-result", "data-matches": String(same.length) },
      h("p", { text: same.length ? `${same.length} current task(s) titled “${want}”. A matching title does not show that this attempt created it: request keys are not viewable.`
        : `No current task is titled “${want}”. That does not prove the attempt was not stored.` }),
      same.length ? h("ul", {}, same.map(x => h("li", { text: `${x.title} · ${TASK_STATUS_TEXT[x.status] || x.status} · created ${fmtDate(x.created_at)}` }))) : null,
      h("p", { class: "muted", text: "Retrying the same request is safe: if this key already created a task, the server returns that task instead of creating another." })));
  };
  const unknown = (a, err) => {
    const ack = h("input", { type: "checkbox", "data-testid": "ot-add-ack" });
    const abandon = h("button", { type: "button", class: "link", "data-testid": "ot-add-abandon", disabled: true, text: "Abandon this attempt",
      onclick: () => {
        if (!ack.checked || !current(a) || a.sending) return;
        att = null; rk = otKey(); freeze(false); co.release(addTok); add.dataset.state = "abandoned";
        addBox.replaceChildren(h("p", { class: "small muted", "data-testid": "ot-add-abandoned",
          text: "Attempt abandoned; the form is yours again. If it was stored, sending again may create a duplicate task." }));
      } });
    ack.addEventListener("change", () => { abandon.disabled = !ack.checked; });
    const res = h("div", { "data-testid": "ot-add-check" });
    addBox.replaceChildren(h("div", { class: "notice warn", role: "alert", "data-testid": "ot-add-unknown", "data-tries": String(a.tries) },
      h("p", {}, h("strong", { text: "Outcome unknown. " }), "The task may or may not have been created",
        err ? ` (${a.tries > 1 ? "latest retry: " : ""}${err.message || err})` : " (the reply did not show this task's creation record)",
        a.tries > 1 ? ". An earlier attempt is still unknown, so a refused retry does not settle it." : ".",
        " Nothing is retried automatically; the form stays exactly as sent."),
      h("div", { class: "actions" }, h("button", { type: "button", "data-testid": "ot-add-retry", text: "Retry the same request", onclick: () => sendAttempt(a) }),
        h("button", { type: "button", class: "secondary", "data-testid": "ot-add-check-btn", text: "Check current tasks", onclick: () => checkAdd(a, res) })),
      res, h("label", { class: "inline small" }, ack, " I understand that abandoning may leave this task created and a new send may duplicate it"),
      h("div", { class: "actions" }, abandon)));
  };
  const sendAttempt = async a => {  // OT12: sends exactly attempt `a`; never a new body or key
    if (!current(a) || a.sending || a.checking) return;
    a.sending = true; a.tries++; freeze(true); co.hold(addTok, `new task “${a.body.title.trim()}”`); add.dataset.state = "sending";
    addBox.replaceChildren(h("p", { class: "small muted", text: "Creating the task…" }));
    let out = null, err = null;
    try { out = await api("POST", base, a.body); } catch (e) { err = e; }
    a.sending = false;
    if (!current(a)) return;  // another view or attempt: nothing here changes, nothing reloads
    if (!err && otCreated(out, b, p, a.body)) {
      att = null; created = true; add.dataset.state = "created";
      co.settle(addTok, addBox, `Task “${out.title}” ${out.replayed ? "had already been created by this request" : "created"}.`);
      return;
    }
    if (!a.uncertain && err && otFailure(err, [409]) === "refused") {  // OT15: refused on a path that stores nothing; drafts stay
      att = null; rk = otKey(); freeze(false); co.release(addTok); add.dataset.state = "refused";
      addBox.replaceChildren(errorBox(err));
      return;
    }
    a.uncertain = true; co.unknown(addTok); add.dataset.state = "unknown";
    unknown(a, err);
  };
  add.addEventListener("click", () => {
    if (add.disabled || att || created || !co.live()) return;
    att = { body: capture(), tries: 0, uncertain: false };
    sendAttempt(att);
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
      h("div", { class: "actions" }, add), addBox));
  return sec;
}

function taskCard(b, p, base, t, records, msg, reload, d, co) {
  const sh = t.since_handoff;
  // OT4: every mutation control of this card, frozen together while one change is sending, unresolved or not yet redrawn
  const tok = {}, ctl = [], picksAll = [], boxes = [];
  const reg = el => { el.dataset.otOff = el.disabled ? "1" : "0"; ctl.push(el); return el; };
  const lock = on => ctl.forEach(x => { x.disabled = on || x.dataset.otOff === "1"; });
  const opBox = h("div", { "data-testid": "ot-op", "data-task-op": t.id });
  let op = null;
  const current = o => !!o && op === o && co.live();  // OT11/OT12: this operation, in the view that drew this card
  const check = async (o, res) => {  // OT6/OT16: explicit and read-only; never attributes later events to this click
    if (!current(o) || o.sending || o.checking) return;
    o.checking = true;
    res.replaceChildren(h("p", { class: "small muted", text: "Reading the current task…" }));
    let cur = null, err = null;
    try { cur = await api("GET", `${base}/${t.id}`); } catch (e) { err = e; }
    o.checking = false;
    if (!current(o) || !res.isConnected) return;
    const ok = !err && !!cur && cur.id === t.id && cur.brand_id === b && cur.project_id === p && Number.isInteger(cur.version)
      && cur.version >= t.version && Object.prototype.hasOwnProperty.call(TASK_STATUS_TEXT, cur.status) && Array.isArray(cur.events)
      && cur.events.every(e => e && Number.isInteger(e.version) && typeof e.action === "string");
    if (!ok) {
      res.replaceChildren(errorBox(err || new Error("The reply was not this task's current record; the outcome is still unresolved.")));
      return;
    }
    const after = cur.events.filter(e => e.version > t.version), redrawBox = h("div", {});
    res.replaceChildren(h("div", { class: "small", "data-testid": "ot-current", "data-version": String(cur.version), "data-status": String(cur.status) },
      h("p", { text: `Now ${TASK_STATUS_TEXT[cur.status]}, version ${cur.version} (this card showed version ${t.version}).` }),
      after.length ? h("ul", {}, after.map(e => h("li", { "data-event-version": String(e.version),
        text: `v${e.version} · ${String(e.action).replace("_", " ")}${e.detail ? " · " + e.detail : ""} · ${fmtDate(e.created_at)}` })))
        : h("p", { text: "No change is recorded after this card's version yet." }),
      after.length ? h("p", { class: "muted", text: "This page cannot tell which request made these changes; they are not attributed to your click." }) : null,
      h("div", { class: "actions" }, h("button", { type: "button", "data-testid": "ot-show-current", text: "Show the current task",
        onclick: () => { if (current(o)) co.redraw(tok, redrawBox); } })),
      redrawBox,
      h("p", { class: "muted", text: "Showing it redraws the tasks: unsent notes, picks and drafts on this page are discarded (copy them first)." })));
  };
  const needsCheck = (o, err) => {
    const s = o.sent, res = h("div", { "data-testid": "ot-check-result" });
    opBox.replaceChildren(h("div", { class: "notice warn", role: "alert", "data-testid": "ot-needs-check" },
      h("p", {}, h("strong", { text: err && err.status === 409 ? "Outcome unknown: the server reported a conflict. This change, or another one, may already be recorded. " : "Outcome unknown. " }),
        `${otIntent(s)}${err ? ` · ${err.message || err}` : " · the reply did not show this change's record"}. Nothing is retried; check the task before anything else.`),
      s.body.note ? h("p", { class: "small", "data-testid": "ot-sent-note" }, h("span", { class: "label", text: "Your note " }), s.body.note) : null,
      s.refs && s.refs.length ? h("p", { class: "small", "data-testid": "ot-sent-refs" }, h("span", { class: "label", text: "Your deliverables " }), s.refs.join(" · ")) : null,
      h("div", { class: "actions" }, h("button", { type: "button", class: "secondary", "data-testid": "ot-check", text: "Check this task", onclick: () => check(o, res) })),
      res));
  };
  const mutate = async sent => {  // sent: the intent frozen at the click
    if (op || !co.live()) return;
    const o = op = { sent, sending: true };
    lock(true); co.hold(tok, `“${t.title}”: ${otIntent(sent)}`); opBox.dataset.state = "sending";
    opBox.replaceChildren(h("p", { class: "small muted", text: `${otIntent(sent)}: recording…` }));
    let r = null, err = null;
    try { r = await api("POST", `${base}/${t.id}/${sent.kind === "input" ? "input" : "action"}`, sent.body); } catch (e) { err = e; }
    o.sending = false;
    if (!current(o)) return;  // another view: nothing here changes, nothing reloads
    const ev = err ? null : otApplied(r, b, p, t, sent);
    if (ev) {
      opBox.dataset.state = "done";
      const now = TASK_STATUS_TEXT[r.status] || r.status;
      co.settle(tok, opBox, `${otIntent(sent)}: recorded as version ${ev.version}.` + (r.version > ev.version
        ? ` The task has changed again since (version ${r.version}, ${now}); those later changes are not attributed to this click.` : ` Now ${now}.`));
      return;
    }
    if (err && otFailure(err) === "refused") {  // OT15: refused on a path that stores nothing; notes and picks stay
      op = null; lock(false); co.release(tok); opBox.dataset.state = "refused";
      opBox.replaceChildren(errorBox(err));
      return;
    }
    co.unknown(tok); opBox.dataset.state = "check";
    needsCheck(o, err);
  };
  const act = (action, extra) => mutate({ kind: "action", action, refs: extra && extra.refs,
    body: { action, version: t.version, ...(extra ? extra.body : {}) } });
  const note = reg(h("input", { type: "text", maxlength: 2000, placeholder: "Note (needed to request changes)", "data-note": t.id }));
  const acts = h("div", { class: "actions" });
  const founder = t.holder.assignee_kind === "founder";
  if (["open", "changes_requested"].includes(t.status))
    acts.append(reg(h("button", { type: "button", "data-act": "start", disabled: t.blocked, text: "Start", onclick: () => act("start") })));
  if (t.status === "in_progress" && founder) acts.append(reg(h("button", { type: "button", "data-act": "complete", text: "Mark complete", onclick: () => act("complete") })));
  let handoff = null;
  if (t.status === "in_progress" || t.status === "handed_off") {  // handed_off: a refreshed handoff of changed deliverables
    const picks = records.map(r => [r, reg(h("input", { type: "checkbox", "data-ref": `${r.kind}:${r.id}` }))]);
    picksAll.push(...picks.map(([, c]) => c));
    handoff = h("details", { "data-testid": "ot-handoff", open: !!(sh && sh.blocking) }, h("summary", { class: "small", text: t.status === "handed_off" ? "Record a refreshed handoff (current revisions)" : founder ? "Or hand off with deliverables" : "Hand off for your review" }),
      picks.length ? h("div", { class: "chk-row" }, picks.map(([r, c]) => h("label", { class: "inline" }, c, ` ${r.label}`))) :
        h("p", { class: "small muted", text: "This project has no records to hand off yet." }),
      h("div", { class: "actions" }, reg(h("button", { type: "button", "data-act": "handoff", text: "Record handoff",
        onclick: () => {
          const chosen = picks.filter(([, c]) => c.checked).map(([r]) => r);
          act("handoff", { refs: chosen.map(r => r.label), body: { deliverables: chosen.map(r => ({ kind: r.kind, id: r.id })), note: note.value } });
        } }))));
  }
  if (t.status === "handed_off") acts.append(
    reg(h("button", { type: "button", "data-act": "approve", text: "Approve", disabled: !!(sh && sh.blocking),
      title: sh && sh.blocking ? "Changed since the handoff: record a refreshed handoff first" : null, onclick: () => act("approve", { body: { note: note.value } }) })),
    reg(h("button", { type: "button", class: "secondary", "data-act": "request_changes", text: "Request changes", onclick: () => act("request_changes", { body: { note: note.value } }) })));
  if (!["approved", "cancelled"].includes(t.status))
    acts.append(reg(h("button", { type: "button", class: "link", "data-act": "cancel", text: "Cancel task", onclick: () => act("cancel") })));
  acts.append(opBox);
  co.addDraft(tok, () => {  // OT18: unsent edits, excluding exactly the frozen submitted intent
    const sent = op && op.sent;
    return (note.value.trim() !== "" && !(sent && sent.body.note === note.value))
      || (picksAll.some(c => c.checked) && !(sent && sent.action === "handoff"))
      || boxes.some(([box, it]) => box.value.trim() !== (it.value || "") && !(sent && sent.kind === "input" && sent.label === it.label));
  });
  const inputs = t.inputs_status.length ? h("ul", { class: "small ot-inputs" }, t.inputs_status.map(it => {
    let provide = null;
    if (it.kind === "info" && !["approved", "cancelled"].includes(t.status)) {
      const box = reg(h("input", { type: "text", maxlength: 500, value: it.value || "", "data-info": it.label, "aria-label": it.label }));
      boxes.push([box, it]);
      provide = h("span", {}, " ", box, reg(h("button", { type: "button", class: "secondary", "data-provide": it.label, text: "Save",
        onclick: () => mutate({ kind: "input", label: it.label, body: { version: t.version, label: it.label, value: box.value } }) })));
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
function workPackageView(b, p, base, t, d, msg, reload) {
  const box = h("div", { "data-package": t.id });
  const det = h("details", { class: "small", "data-testid": "ot-package" }, h("summary", { text: "What this needs (work package)" }), box);
  det.addEventListener("toggle", async () => {
    if (!det.open || box.dataset.loaded) return;
    let k;
    try { k = await api("GET", `${base}/${t.id}/package`); } catch (e) { box.replaceChildren(errorBox(e)); return; }
    box.dataset.loaded = "1";
    const fi = k.founder_instructions, au = k.authority, dir = k.decisions.approved_direction;
    const kv = (label, val) => val === null || val === undefined || val === "" || (Array.isArray(val) && !val.length) ? null : [h("dt", { text: label }), h("dd", {}, val)];
    box.replaceChildren(
      h("p", { class: "muted", "data-testid": "package-capability", text: k.capability }),
      h("dl", { class: "kv" },
        kv("Held by", `${k.holder.label} · ${MODE_TEXT[k.holder.mode]}${k.holder.runs_nothing ? " · a coordination label, runs nothing" : ""}`),
        kv("Your instructions", [fi.delegation_task, fi.task_description].filter(Boolean).join(" — ")),
        kv("Changes you requested", fi.change_requests.length ? h("ol", {}, fi.change_requests.map(n => h("li", { text: n }))) : null),
        kv("Information you provided", fi.provided_information.map(x => `${x.label}: ${x.value}`).join(" · ")),
        kv("Creative decisions", [dir ? `approved direction ${dir.number}` : "", k.decisions.brand_decisions.length ? `${k.decisions.brand_decisions.length} approved brand decision(s)` : ""].filter(Boolean).join(" · ")),
        kv("Brand context", Object.keys(k.brand).filter(x => !["name", "version"].includes(x)).join(", ")),
        kv("Inputs", h("ul", {}, k.inputs.map(x => h("li", {}, h("span", { class: `tag ${x.available ? "approved" : "warn"}`, text: x.available ? "available" : "missing" }), ` ${x.label} · ${x.detail}`)))),
        kv("Approved upstream work", k.upstream.filter(u => u.status === "approved").map(u => `“${u.task}”: ${(u.deliverables || []).map(r => r.label).join(" · ") || u.note || ""}`).join(" | ")),
        kv("Missing", k.missing.join(" · ")),
        kv("May change", au.plan_sections_changeable.length ? `${au.plan_sections_changeable.join(", ")} · ${au.operations.join(", ") || "nothing"}${au.scope ? " · only " + au.scope : ""}` : "no plan items (you or a collaborator record the result as a handoff)"),
        kv("Expected deliverables", k.task.expected_deliverables.join(" · ")),
        kv("Approval", `${au.approval}; ${au.locks}; final approval is ${au.final_approval}`),
        kv("Plan context", k.plan ? `plan ${k.plan.number} (${k.plan.status}, revision ${k.plan.revision}): ${Object.keys(k.plan.sections).join(", ")}` : "no plan"),
        kv("Left out to keep it short", k.omitted.join(" · "))),
      h("div", { class: "actions" }, h("a", { class: "button secondary", href: `${base}/${t.id}/package.txt`, download: "", "data-testid": "package-download", text: "Download for a collaborator (.txt)" })),
      bridgeFromTask(b, p, t, d, msg));
  });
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
