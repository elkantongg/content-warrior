// W4-A project overview (docs/W4A_ACCEPTANCE.md U2–U7). One read of GET /overview; read-only: no decision control here,
// every decision links to the page that owns it. Uses app.js helpers (h, api, render, pageHead, contextFor, refHref,
// projectQuery, fmtDate, noWorkspace, wsChip) and office.js stateChips.
"use strict";

const ENTRY_HREF = { partner: "#/partner", brief: "#/partner", references: "#/references", consultation: "#/consult", moodboards: "#/moodboards",
  plan: "#/plan", office: "#/office", editing: "#/editing", production: "#/production" };

async function overviewPage(m) {
  const params = new URLSearchParams(m[1] || "");
  const head = pageHead("Project", "Project overview",
    "Where this project stands, what waits for you and how its records connect. Composed from stored records; reading it changes nothing.");
  const ctx = await contextFor(params);
  if (!ctx.all.length || !curWs()) return noWorkspace(head);
  const { brandId: b, projects, projectId: p } = ctx;
  if (!p) return render(head, h("section", { class: "block" }, h("h2", { text: "No project in this workspace yet" }),
    h("a", { class: "button", href: `#/brand/${b}/projects/new`, text: "Create a project" })));
  const d = await api("GET", `/api/brands/${b}/projects/${p}/overview`);
  const q = projectQuery(b, p);
  const s = d.state;
  const projSel = h("select", { id: "overview-project", onchange: e => { location.hash = `#/overview?brand=${b}&project=${e.target.value}`; } },
    projects.map(x => h("option", { value: x.id, selected: x.id === p, text: x.name })));
  const selectors = h("div", { class: "selectors" }, h("div", {}, h("span", { class: "label", text: "Workspace" }), wsChip()),
    h("label", {}, h("span", { class: "label", text: "Project" }), projSel),
    h("a", { class: "small", href: `#/brand/${b}/project/${p}`, text: "Project record" }));

  const link = (ref, text, attrs) => { const href = refHref(b, p, ref); return href ? h("a", Object.assign({ href, text }, attrs || {})) : h("span", { text }); };
  const pending = h("section", { class: "block", "data-testid": "ov-pending" }, h("h2", { text: "Waiting for you" }),
    s.pending.length ? h("ul", { class: "list" }, s.pending.map(x => h("li", { "data-pending": x.kind }, link(x.ref, x.label, { "data-ref": x.ref.id || "" }))))
      : h("p", { class: "empty", text: "Nothing waits for your decision." }),
    h("h3", { text: "Blockers and missing information" }),
    s.missing.length ? h("ul", { class: "list", "data-testid": "ov-missing" }, s.missing.map(x => h("li", {}, link(x.ref, x.label), h("span", { class: "small muted", text: ` · for ${x.for}` }))))
      : h("p", { class: "empty", text: "Nothing is blocked by missing information." }),
    h("p", { class: "small muted", text: "Decisions are made on the page each link opens, with the controls that page already has." }));

  const progress = h("section", { class: "block", "data-testid": "ov-progress" }, h("h2", { text: "Progress" }),
    h("table", { class: "sop" }, h("thead", {}, h("tr", {}, ["Decision or deliverable", "State", "Detail"].map(t => h("th", { scope: "col", text: t })))),
      h("tbody", {}, s.items.map(it => h("tr", { "data-item": it.key }, h("th", { scope: "row", text: it.label }),
        h("td", {}, h("div", { class: "sop-states" }, stateChips(it.states))), h("td", { class: "small", text: it.detail || "" }))))),
    h("p", { class: "small muted", text: "No stage is required before another. Start from whatever you already have." }));

  const ed = d.editing;
  const editing = h("section", { class: "block", "data-testid": "ov-editing" }, h("h2", { text: "Editing (Resolve is authoritative)" }),
    !ed.bound ? h("p", { class: "empty" }, "No Resolve project registered. ", h("a", { href: `#/editing?${q}`, text: "Open the Editing studio" }))
      : h("div", {}, h("dl", { class: "kv" },
        h("dt", { text: "Resolve project" }), h("dd", { text: ed.resolve_name }),
        h("dt", { text: "Timeline" }), h("dd", { "data-testid": "ov-timeline", text: ed.timeline || "none chosen" }),
        h("dt", { text: "Last revision read" }), h("dd", { class: "mono small", text: ed.revision ? `${ed.revision.revision.slice(0, 12)}… · ${fmtDate(ed.revision.created_at)}` : "—" }),
        h("dt", { text: "Verified renders" }), h("dd", { "data-testid": "ov-renders", text: ed.renders.length ? ed.renders.map(r => r.file_name).join(" · ") : "none" }),
        h("dt", { text: "Needs reconciliation" }), h("dd", { text: ed.reconciliation.length ? ed.reconciliation.map(r => `${r.id} (${r.op})`).join(" · ") : "nothing" })),
        h("a", { class: "button secondary", href: `#/editing?${q}`, "data-testid": "ov-open-studio", text: "Open the Editing studio" })));

  const P = d.production, cv = P.coverage;  // W4-B: summary only; decisions on the Production page
  const production = h("section", { class: "block", "data-testid": "ov-production" }, h("h2", { text: "Production" }),
    h("p", { class: "small", "data-testid": "ov-coverage", text: cv.shots ? `${cv.covered} of ${cv.shots} shots have footage linked (your declarations) · ${cv.missing} missing · ${cv.stale} to re-confirm` : "No shot list to measure footage against." }),
    h("p", { class: "small", "data-testid": "ov-output", text: P.current_output ? `Accepted output: render ${P.current_output}` : "No output accepted yet." }),
    P.renders.length ? h("ul", { class: "list small" }, P.renders.map(r => h("li", { "data-render": r.id, text: `${r.file_name} · review ${r.review} · ${r.acceptance}${r.deliveries ? ` · ${r.deliveries} downloads` : ""}` }))) : null,
    h("a", { class: "button secondary", href: `#/production?${q}`, "data-testid": "ov-open-production", text: "Open Production" }));
  const cut = Object.entries(d.truncated || {}).filter(([k]) => k !== "state");
  const truncNote = (cut.length || (d.truncated || {}).state) ? h("p", { class: "notice small", "data-testid": "ov-truncated",
    text: "Not everything is shown: " + cut.map(([k, v]) => `${k.replace("_", " ")} ${v.shown} of ${v.total}`).concat((d.truncated.state || [])).join("; ") + "." }) : null;

  const R = d.relationships;
  const rel = h("section", { class: "block", "data-testid": "ov-relationships" }, h("h2", { text: "How the records connect" }));
  if (R.plan) {
    const pl = R.plan;
    rel.append(h("h3", { text: `Plan ${pl.number} (${pl.status}, revision ${pl.revision})` }), h("ul", { class: "list small", "data-testid": "ov-plan" },
      h("li", {}, "Pinned brief: ", pl.brief ? link({ kind: "brief" }, `version ${pl.brief.version}`) : "none"),
      h("li", {}, "Pinned direction: ", pl.direction ? link({ kind: "direction", id: pl.direction.id }, `direction ${pl.direction.number}`) : "none (planned without one)"),
      ...pl.planned_outputs.map(o => h("li", { "data-output": o.key }, `${o.label}: ${o.note}`)),
      h("li", {}, link({ kind: "plan", id: pl.id }, "Open the plan"))));
  }
  rel.append(h("h3", { text: "Production tasks → editing work" }), R.tasks.length ? h("ul", { class: "list small", "data-testid": "ov-tasks" }, R.tasks.map(t =>
    h("li", { "data-task": t.id }, link({ kind: "task", id: t.id }, `${t.title}`), ` · ${t.status.replace("_", " ")}`,
      t.ops.length ? ` · studio operations: ${t.ops.map(o => `${o.op} (${o.status})`).join(", ")}` : "",
      t.renders.length ? ` · renders: ${t.renders.map(r => r.file_name).join(", ")}` : ""))) : h("p", { class: "empty", text: "No production tasks." }));
  rel.append(h("h3", { text: "Editing requests → proposals → operations" }), R.editing_requests.length ? h("ul", { class: "list small", "data-testid": "ov-requests" }, R.editing_requests.map(r =>
    h("li", { "data-request": r.id }, `“${r.instruction}”`,
      r.conversation_id ? h("span", {}, " · from ", link({ kind: "conversation", id: r.conversation_id }, r.conversation_title || "a conversation")) : " · from the studio",
      ...r.proposals.map(x => h("span", {}, " · ", h("a", { href: `#/editing?${q}`, "data-proposal": x.id, "data-status": x.status, text: `${x.id} ${x.status.replace("_", " ")}` }),
        x.op_id ? ` → operation ${x.op_id}` : ""))))) : h("p", { class: "empty", text: "No editing requests." }));

  const convs = h("section", { class: "block", "data-testid": "ov-conversations" }, h("h2", { text: "Conversations" }),
    d.conversations.length ? h("ul", { class: "list small" }, d.conversations.map(c => h("li", { "data-conv": c.id },
      link({ kind: "conversation", id: c.id }, c.title), ` · ${c.messages} message${c.messages === 1 ? "" : "s"} · ${fmtDate(c.updated_at)}`)))
      : h("p", { class: "empty" }, "No conversation about this project yet. ", h("a", { href: `#/partner?${q}`, text: "Start one" })));

  const entry = h("section", { class: "block", "data-testid": "ov-entry" }, h("h2", { text: "Start or continue anywhere" }),
    h("ul", { class: "list" }, d.entry_points.map(e => h("li", { "data-entry": e.key }, h("a", { href: `${ENTRY_HREF[e.key]}?${q}`, text: e.label }),
      h("span", { class: "small muted", text: ` · ${e.hint}` })))));

  render(head, selectors, h("p", { class: "small muted", "data-testid": "ov-basis", text: d.basis }), truncNote,
    h("div", { class: "grid-2" }, h("div", {}, pending, agencySection(b, p, d.agency), progress), h("div", {}, editing, production, mlOverview(b, p, d.moodboards), rel, convs, entry)));
}
