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
  const tri = ovTriage(b, p, s);
  const pending = h("section", { class: "block", "data-testid": "ov-pending" }, h("h2", { text: "Waiting for you" }),
    tri.controls, tri.decisions,
    h("h3", { text: "Blockers and missing information" }), tri.blockers,
    h("p", { class: "small muted", text: "Decisions are made on the page each link opens, with the controls that page already has." }));

  const progress = h("section", { class: "block", "data-testid": "ov-progress" }, h("h2", { text: "Progress" }), tri.stateFilter,
    h("table", { class: "sop" }, h("thead", {}, h("tr", {}, ["Decision or deliverable", "State", "Detail", "Record"].map(t => h("th", { scope: "col", text: t })))),
      h("tbody", {}, tri.rows)), tri.progressNone,
    h("p", { class: "small muted", text: "No stage is required before another. Start from whatever you already have." }));
  tri.apply();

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

// CW-PARALLEL-OVERVIEW-DECISION-TRIAGE-01 (docs/PARALLEL_OVERVIEW_DECISION_TRIAGE.md OT1–OT12): local, read-only triage of the rows this
// one overview read returned. Filters only hide rows; nothing is ranked, resolved, fetched or written. Server truncation sentinels stay
// visible and are never counted as records. State lives in this render's DOM only, so a project/workspace/route change resets it.
const OV_CATEGORY_TEXT = { direction_draft: "Creative direction draft", plan_draft: "Plan draft", plan_outdated: "Plan to re-pin",
  suggested_date: "Suggested date", proposal: "AI proposal", task_review: "Task handoff review", edit_proposal: "Editing proposal",
  output_decision: "Output decision", task: "Production task", edit_op: "Editing operation", production: "Production footage" };
// Correction 02 (OC2–OC4): own-key lookups only, so inherited names (constructor, toString, __proto__) stay literal, unknown text.
// Supported ref kinds = those refHref maps; true = an id is required.
const OV_REF_KINDS = { brief: false, direction: false, plan: false, proposal: false, task: true, edit_proposal: false, edit_op: false,
  asset: true, conversation: true, production: false };
const OV_ID_RE = /^[A-Za-z0-9_-]{1,128}$/;

function ovOwn(table, key) {
  return typeof key === "string" && Object.prototype.hasOwnProperty.call(table, key) && typeof table[key] === "string" ? table[key] : null;
}

function ovCategory(kind) {
  if (typeof kind !== "string" || !kind) return { key: "n:", text: "Uncategorised" };
  return { key: `k:${kind}`, text: ovOwn(OV_CATEGORY_TEXT, kind) || `Other (${kind})` };
}

function ovRecordHref(b, p, rec) {  // OT9/OC4: only a supported target refHref already knows; never an invented one
  if (!rec || typeof rec !== "object" || Array.isArray(rec) || typeof rec.kind !== "string") return null;
  if (!Object.prototype.hasOwnProperty.call(OV_REF_KINDS, rec.kind)) return null;
  const hasId = rec.id !== undefined && rec.id !== null;
  if (hasId && (typeof rec.id !== "string" || !OV_ID_RE.test(rec.id))) return null;
  if (OV_REF_KINDS[rec.kind] === true && !hasId) return null;
  const href = refHref(b, p, rec);
  return typeof href === "string" && href.startsWith("#/") && href.length > 2 ? href : null;
}

function ovLink(b, p, ref, text, attrs) {  // decisions/blockers: unsupported or malformed refs stay literal text
  const href = ovRecordHref(b, p, ref);
  return href ? h("a", Object.assign({ href, text }, attrs || {})) : h("span", { text });
}

function ovStates(states) {
  return Array.isArray(states) ? states.map(x => String(x)) : [];
}

function ovStateChips(states) {  // OC3: like stateChips, but unknown states keep literal text and no derived class
  return states.length ? states.map(x => {
    const known = ovOwn(OFFICE_STATE_TEXT, x);
    return h("span", { class: known ? `tag sop-${x}` : "tag", "data-state": x, text: known || x });
  }) : h("span", { class: "small muted", text: "not tracked" });
}

function ovTriageList(rows, kindOf, forOf, rowEl, o) {
  const real = rows.filter(x => !x.truncated), sentinels = rows.length - real.length, cats = [];
  for (const x of real) { const c = ovCategory(kindOf(x)); if (!cats.some(y => y.key === c.key)) cats.push(c); }
  const sel = h("select", { "data-testid": o.catId, "aria-label": o.catLabel },
    h("option", { value: "*", text: "All categories" }), cats.map(c => h("option", { value: c.key, text: c.text })));
  const entries = rows.map(x => {
    const c = ovCategory(kindOf(x)), li = rowEl(x);
    li.append(h("span", { class: "small muted", "data-category": c.key, text: ` · ${c.text}` }));
    if (x.truncated) li.setAttribute("data-truncated", "1");
    return { x, c, li, hay: [x.label, forOf(x), c.text].filter(v => typeof v === "string").join("\n").toLowerCase() };
  });
  const count = h("p", { class: "small muted", "data-testid": o.countId, "aria-live": "polite" });
  const none = h("p", { class: "empty", "data-testid": o.noneId, hidden: true, text: o.noneText });
  const onlySent = !real.length && sentinels ? h("p", { class: "notice small", "data-testid": o.onlyId,
    text: "Only notices of items this read did not return were received; this does not mean nothing waits." }) : null;
  const list = rows.length ? h("ul", Object.assign({ class: "list" }, o.listAttrs), entries.map(e => e.li)) : h("p", { class: "empty", text: o.emptyText });
  const apply = q => {
    let n = 0;
    for (const e of entries) {
      const show = !!e.x.truncated || ((sel.value === "*" || sel.value === e.c.key) && (!q || e.hay.includes(q)));
      e.li.hidden = !show;
      if (show && !e.x.truncated) n++;
    }
    count.textContent = `Showing ${n} of ${real.length} returned ${o.noun}` +
      (sentinels ? ` · ${sentinels} notice${sentinels === 1 ? "" : "s"} of items not returned, always shown` : "") + ".";
    none.hidden = !(real.length && !n);
  };
  return { sel, box: h("div", { "data-testid": o.boxId }, h("label", {}, h("span", { class: "label", text: o.catLabel }), sel), count, list, none, onlySent), apply };
}

function ovTriage(b, p, s) {
  const link = (ref, text, attrs) => ovLink(b, p, ref, text, attrs);
  const dec = ovTriageList(s.pending, x => x.kind, () => null,
    x => h("li", { "data-pending": x.kind }, link(x.ref, x.label, { "data-ref": (x.ref && typeof x.ref.id === "string" && x.ref.id) || "" })),
    { catId: "ov-decision-cat", catLabel: "Decision category", countId: "ov-decision-count", noneId: "ov-decision-nomatch", onlyId: "ov-decision-only-omitted",
      boxId: "ov-decisions", noun: "decisions", listAttrs: {}, emptyText: "Nothing waits for your decision.",
      noneText: "No returned decision matches these filters. Clear them to see every decision." });
  const blk = ovTriageList(s.missing, x => x.ref && x.ref.kind, x => x.for,
    x => h("li", {}, link(x.ref, x.label), h("span", { class: "small muted", text: ` · for ${x.for}` })),
    { catId: "ov-blocker-cat", catLabel: "Blocker category", countId: "ov-blocker-count", noneId: "ov-blocker-nomatch", onlyId: "ov-blocker-only-omitted",
      boxId: "ov-blockers", noun: "blockers", listAttrs: { "data-testid": "ov-missing" }, emptyText: "Nothing is blocked by missing information.",
      noneText: "No returned blocker matches these filters. Clear them to see every blocker." });

  const present = new Set(), order = Object.keys(OFFICE_STATE_TEXT);
  let untracked = false;
  const itemStates = s.items.map(it => ovStates(it.states));
  for (const st of itemStates) { if (!st.length) untracked = true; st.forEach(x => present.add(x)); }
  const states = order.filter(x => present.has(x)).concat([...present].filter(x => !order.includes(x)));
  const stSel = h("select", { "data-testid": "ov-progress-state", "aria-label": "Show items in state" },
    h("option", { value: "*", text: "All states" }), states.map(x => h("option", { value: `s:${x}`, text: ovOwn(OFFICE_STATE_TEXT, x) || x })),
    untracked ? h("option", { value: "n:", text: "not tracked" }) : null);
  const rows = s.items.map((it, i) => {
    const href = ovRecordHref(b, p, it.record), sts = itemStates[i];
    const tr = h("tr", { "data-item": it.key, "data-states": sts.join(" ") }, h("th", { scope: "row", text: it.label }),
      h("td", {}, h("div", { class: "sop-states" }, ovStateChips(sts))), h("td", { class: "small", text: it.detail || "" }),
      h("td", { class: "small" }, href ? h("a", { href, "data-testid": "ov-item-link", text: "Open record" })
        : h("span", { class: "muted", "data-link": "unavailable", text: "no direct link" })));
    return { it, sts, tr };
  });
  const pCount = h("p", { class: "small muted", "data-testid": "ov-progress-count", "aria-live": "polite" });
  const progressNone = h("p", { class: "empty", "data-testid": "ov-progress-nomatch", hidden: true, text: "No item is in this state." });
  const applyProgress = () => {
    let n = 0;
    for (const r of rows) {
      const v = stSel.value, show = v === "*" || (v === "n:" ? !r.sts.length : r.sts.includes(v.slice(2)));
      r.tr.hidden = !show;
      if (show) n++;
    }
    pCount.textContent = `Showing ${n} of ${rows.length} items.`;
    progressNone.hidden = !(rows.length && !n);
  };

  const search = h("input", { type: "search", "data-testid": "ov-triage-search", "aria-label": "Search decisions and blockers",
    placeholder: "Search decisions and blockers" });
  const apply = () => { const q = search.value.trim().toLowerCase(); dec.apply(q); blk.apply(q); applyProgress(); };
  search.addEventListener("input", apply);
  dec.sel.addEventListener("change", apply);
  blk.sel.addEventListener("change", apply);
  stSel.addEventListener("change", apply);
  const reset = h("button", { type: "button", class: "secondary", "data-testid": "ov-triage-reset", text: "Clear filters",
    onclick: () => { search.value = ""; dec.sel.value = "*"; blk.sel.value = "*"; stSel.value = "*"; apply(); } });
  const controls = h("div", { class: "selectors", "data-testid": "ov-triage" },
    h("label", {}, h("span", { class: "label", text: "Search" }), search), reset,
    h("p", { class: "small muted", text: "Searches only the decisions and blockers this read returned; items it did not return are not searched." }));
  return { controls, decisions: dec.box, blockers: blk.box, stateFilter: h("div", {}, h("label", {}, h("span", { class: "label", text: "State" }), stSel), pCount),
    rows: rows.map(r => r.tr), progressNone, apply };
}
