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
  render(head, notice, selectors, h("div", { class: "office-grid" },
    h("div", {}, sopSection(d.state), tasksSection(brandId, projectId, d, reload)),
    h("div", {}, pendingSection(d.state, brandId, projectId), delegationsSection(brandId, projectId, d, reload))));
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

function refLink(b, p, r) {
  const map = { plan: `#/plan?brand=${b}&project=${p}`, direction: `#/consult?brand=${b}&project=${p}`, proposal: `#/partner?brand=${b}&project=${p}`,
    task: null, brief: `#/partner?brand=${b}&project=${p}` };
  return map[r.kind] || null;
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
function delegationsSection(b, p, d, reload) {
  const opt = d.options, sec = h("section", { class: "block", "data-testid": "office-delegations" });
  const respLabel = Object.fromEntries(opt.responsibilities.map(r => [r.key, r.label]));
  const msg = h("div", {});
  const rows = d.delegations.map(x => {
    const act = async (path, body) => { try { await api("POST", `/api/brands/${b}/delegations/${x.id}/${path}`, body); reload(); } catch (e) { msg.replaceChildren(errorBox(e)); } };
    const hist = h("details", { class: "small" }, h("summary", { text: `History (${x.version} version${x.version > 1 ? "s" : ""})` }),
      h("div", { "data-history": x.id }, h("p", { class: "muted", text: "Loading…" })));
    hist.addEventListener("toggle", async () => {
      if (!hist.open) return;
      const full = await api("GET", `/api/brands/${b}/delegations/${x.id}`);
      hist.querySelector("[data-history]").replaceChildren(h("ol", {}, full.history.map(r => h("li", {},
        `v${r.version} · ${r.action} · ${fmtDate(r.created_at)} · ${MODE_TEXT[r.snapshot.mode]} · ${r.snapshot.assignee_kind === "founder" ? "you" : r.snapshot.assignee}`))));
    });
    return h("li", { class: "dlg", "data-delegation": x.id, "data-status": x.status },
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
      h("p", { class: "small muted", text: `Approval: ${x.approval === "deliverable" ? "you review the delivered work" : "you approve each change"} · recorded ${fmtDate(x.created_at)}` }),
      x.status === "active" ? h("div", { class: "actions" },
        x.mode !== "retained" ? h("button", { type: "button", class: "secondary", "data-reclaim": x.id, text: "Reclaim", onclick: () => act("reclaim", { version: x.version }) }) : null,
        h("button", { type: "button", class: "secondary", "data-end": x.id, text: "End record", onclick: () => act("end", { version: x.version }) })) : null,
      hist);
  });
  // record a responsibility
  const resp = h("select", { id: "dlg-resp" }, opt.responsibilities.map(r => h("option", { value: r.key, text: r.label })));
  const level = h("select", { id: "dlg-level" }, h("option", { value: "project", text: "This project" }), h("option", { value: "workspace", text: "Whole workspace" }));
  const mode = h("select", { id: "dlg-mode" }, opt.modes.map(k => h("option", { value: k, text: MODE_TEXT[k] })));
  mode.value = "delegated";
  const kind = h("select", { id: "dlg-kind" }, h("option", { value: "role", text: "A functional role (coordination only)" }), h("option", { value: "collaborator", text: "A person (collaborator)" }));
  const role = h("select", { id: "dlg-role" }, opt.roles.map(r => h("option", { value: r.key, text: r.label })));
  const person = h("input", { type: "text", id: "dlg-person", maxlength: 120, placeholder: "Name of the person" });
  const ops = Object.fromEntries(opt.operations.map(o => [o, h("input", { type: "checkbox", "data-op": o })]));
  const opsRow = h("div", { class: "chk-row", id: "dlg-ops" }, opt.operations.map(o => h("label", { class: "inline" }, ops[o], ` ${o}`)));
  const approval = h("select", { id: "dlg-approval" }, h("option", { value: "each_change", text: "I approve each change" }), h("option", { value: "deliverable", text: "I review the delivered work (people only)" }));
  const task = h("input", { type: "text", id: "dlg-task", maxlength: 1000, placeholder: "What is delegated, in your words" });
  const deliv = h("input", { type: "text", id: "dlg-deliv", maxlength: 600, placeholder: "Expected deliverables, separated by ;" });
  const sync = () => {
    const r = opt.responsibilities.find(x => x.key === resp.value);
    const retained = mode.value === "retained" || r.founder_only;
    if (r.founder_only) mode.value = "retained";
    [kind, role, person, approval].forEach(el => { el.disabled = retained; });
    role.hidden = kind.value !== "role"; person.hidden = kind.value !== "collaborator";
    opsRow.querySelectorAll("input").forEach(c => { c.disabled = retained || !r.plan_section; if (c.disabled) c.checked = false; });
    if (kind.value === "role") approval.value = "each_change";
  };
  [resp, mode, kind].forEach(el => el.addEventListener("change", sync));
  sync();
  const save = h("button", { type: "button", id: "dlg-save", text: "Record" });
  save.addEventListener("click", async () => {
    const body = { responsibility: resp.value, mode: mode.value, task: task.value,
      deliverables: deliv.value.split(";").map(x => x.trim()).filter(Boolean), operations: opt.operations.filter(o => ops[o].checked) };
    if (level.value === "project") body.project_id = p;
    if (mode.value !== "retained") Object.assign(body, { assignee_kind: kind.value, assignee: kind.value === "role" ? role.value : person.value, approval: approval.value });
    try { await api("POST", `/api/brands/${b}/delegations`, body); reload(); } catch (e) { msg.replaceChildren(errorBox(e)); }
  });
  sec.append(h("h2", { text: "Responsibilities" }),
    h("p", { class: "small muted", text: "No record means you hold it. Final approval always stays with you." }),
    rows.length ? h("ol", { class: "pl-items" }, rows) : h("p", { class: "empty", "data-testid": "dlg-none", text: "No responsibility recorded yet: you hold all of them." }),
    msg,
    h("details", { class: "dlg-form", "data-testid": "dlg-form" }, h("summary", { text: "Record who holds a responsibility" }),
      h("div", { class: "form-grid" },
        h("label", {}, h("span", { class: "label", text: "Responsibility" }), resp), h("label", {}, h("span", { class: "label", text: "For" }), level),
        h("label", {}, h("span", { class: "label", text: "Mode" }), mode), h("label", {}, h("span", { class: "label", text: "Held by" }), kind, role, person),
        h("div", {}, h("span", { class: "label", text: "May propose (plan items only)" }), opsRow),
        h("label", {}, h("span", { class: "label", text: "Approval" }), approval),
        h("label", {}, h("span", { class: "label", text: "Task" }), task), h("label", {}, h("span", { class: "label", text: "Deliverables" }), deliv)),
      h("div", { class: "actions" }, save)));
  return sec;
}

// ---------- production tasks ----------
function tasksSection(b, p, d, reload) {
  const opt = d.options, sec = h("section", { class: "block", "data-testid": "office-tasks" });
  const base = `/api/brands/${b}/projects/${p}/office/tasks`;
  const msg = h("div", {});
  const cards = d.tasks.map(t => taskCard(b, p, base, t, d.records, msg, reload));
  // new task
  const resp = h("select", { id: "ot-resp" }, opt.responsibilities.map(r => h("option", { value: r.key, text: r.label })));
  const title = h("input", { type: "text", id: "ot-title", maxlength: 160, placeholder: "What needs doing" });
  const desc = h("textarea", { id: "ot-desc", rows: 2, maxlength: 2000, placeholder: "Notes (optional)" });
  const deps = d.tasks.filter(t => t.status !== "cancelled").map(t => [t.id, h("input", { type: "checkbox", "data-dep": t.id }), t.title]);
  const std = ["brief", "direction", "plan"].map(k => [k, h("input", { type: "checkbox", "data-input": k })]);
  const info = h("input", { type: "text", id: "ot-info", maxlength: 400, placeholder: "Information needed from you, separated by ; (e.g. Shoot date; Location)" });
  const deliv = h("input", { type: "text", id: "ot-deliv", maxlength: 600, placeholder: "Expected deliverables, separated by ;" });
  const add = h("button", { type: "button", id: "ot-add", text: "Add task" });
  add.addEventListener("click", async () => {
    const inputs = std.filter(([, c]) => c.checked).map(([k]) => ({ kind: k }))
      .concat(info.value.split(";").map(x => x.trim()).filter(Boolean).map(label => ({ kind: "info", label })))
      .concat(deps.filter(([, c]) => c.checked).map(([id]) => ({ kind: "task", id })));
    try {
      await api("POST", base, { responsibility: resp.value, title: title.value, description: desc.value, inputs,
        depends_on: deps.filter(([, c]) => c.checked).map(([id]) => id), deliverables: deliv.value.split(";").map(x => x.trim()).filter(Boolean) });
      reload();
    } catch (e) { msg.replaceChildren(errorBox(e)); }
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

function taskCard(b, p, base, t, records, msg, reload) {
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
    handoff = h("details", { "data-testid": "ot-handoff" }, h("summary", { class: "small", text: t.status === "handed_off" ? "Record a refreshed handoff (current revisions)" : founder ? "Or hand off with deliverables" : "Hand off for your review" }),
      picks.length ? h("div", { class: "chk-row" }, picks.map(([r, c]) => h("label", { class: "inline" }, c, ` ${r.label}`))) :
        h("p", { class: "small muted", text: "This project has no records to hand off yet." }),
      h("div", { class: "actions" }, h("button", { type: "button", "data-act": "handoff", text: "Record handoff",
        onclick: () => act("handoff", { deliverables: picks.filter(([, c]) => c.checked).map(([r]) => ({ kind: r.kind, id: r.id })), note: note.value }) })));
  }
  if (t.status === "handed_off") acts.append(
    h("button", { type: "button", "data-act": "approve", text: "Approve", onclick: () => act("approve", { note: note.value }) }),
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
    t.dependencies.length ? h("p", { class: "small" }, h("span", { class: "label", text: "After " }),
      t.dependencies.map(x => `${x.title} (${TASK_STATUS_TEXT[x.status].toLowerCase()})`).join(" · ")) : null,
    inputs,
    t.deliverables.length ? h("p", { class: "small" }, h("span", { class: "label", text: "Deliverables " }), t.deliverables.join(" · ")) : null,
    t.handoff ? h("p", { class: "small", "data-testid": "ot-handoff-refs" }, h("span", { class: "label", text: "Handed off " }),
      t.handoff.deliverables.map(r => r.label).join(" · ") + (t.handoff.note ? ` — “${t.handoff.note}”` : "")) : null,
    t.review_note ? h("p", { class: "small" }, h("span", { class: "label", text: "Your review " }), t.review_note) : null,
    ["in_progress", "handed_off"].includes(t.status) ? note : null, acts, handoff, events);
}

// ---------- compact state of play for the Creative Partner page ----------
async function partnerStatePanel(b, p) {
  let s;
  try { s = await api("GET", `/api/brands/${b}/projects/${p}/office/state`); } catch (e) { if (e instanceof StaleNavigation) throw e; return null; }  // a newer route owns the page
  const keys = ["brief", "creative_direction", "plan", "script", "schedule"];
  return h("section", { class: "block", "data-testid": "partner-sop" }, h("h2", { text: "State of play" }),
    h("dl", { class: "kv" }, s.items.filter(i => keys.includes(i.key)).map(i => [h("dt", { text: i.label }), h("dd", {}, stateChips(i.states))])),
    h("p", { class: "small", text: s.pending.length ? `${s.pending.length} decision${s.pending.length > 1 ? "s" : ""} wait for you.` : "Nothing waits for your decision." }),
    h("a", { class: "button secondary", href: `#/office?brand=${b}&project=${p}`, "data-testid": "open-office", text: "Open the production office" }));
}
