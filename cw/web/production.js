"use strict";
// W4-B Production (docs/W4B_ACCEPTANCE.md). One read of GET /production per render; no timer. Footage links are the founder's
// declarations (content never inspected); assembly runs through the Editing studio's build_timeline; renders are the studio's
// verified deliverables. Editing, rendering, technical verification, review, acceptance and delivery are shown separately.
// Uses app.js helpers (h, api, render, pageHead, contextFor, projectQuery, fmtDate, noWorkspace, wsChip, errorBox).

const COVER_TEXT = { covered: "Footage linked", missing: "Missing", stale: "Re-confirm (shot changed)", unavailable: "Not in Resolve project",
  out_of_range: "Range past clip end" };

function prodRid() { const a = new Uint8Array(8); crypto.getRandomValues(a); return "er_" + [...a].map(x => x.toString(16).padStart(2, "0")).join(""); }

async function productionPage(m) {
  const params = new URLSearchParams(m[1] || "");
  const head = pageHead("Project", "Production",
    "From shots and footage to an accepted output. Footage links are your declarations; Resolve holds the timeline; every decision here is yours.");
  const ctx = await contextFor(params);
  if (!ctx.all.length || !curWs()) return noWorkspace(head);
  const { brandId: b, projects, projectId: p } = ctx;
  if (!p) return render(head, h("section", { class: "block" }, h("h2", { text: "No project in this workspace yet" }),
    h("a", { class: "button", href: `#/brand/${b}/projects/new`, text: "Create a project" })));
  const base = `/api/brands/${b}/projects/${p}/production`;
  const d = await api("GET", base);
  const links = d.reference_plan ? await mlShotLinks(b, p, d.reference_plan.id) : [];  // F4-C.3 Y6: read only
  const q = projectQuery(b, p);
  const msg = h("div", { "data-testid": "prod-msg" });
  const act = fn => async e => { e.preventDefault(); msg.replaceChildren(); try { await fn(); route(); } catch (err) { msg.replaceChildren(errorBox(err)); } };

  const projSel = h("select", { id: "prod-project", onchange: e => { location.hash = `#/production?brand=${b}&project=${e.target.value}`; } },
    projects.map(x => h("option", { value: x.id, selected: x.id === p, text: x.name })));
  const selectors = h("div", { class: "selectors" }, h("div", {}, h("span", { class: "label", text: "Workspace" }), wsChip()),
    h("label", {}, h("span", { class: "label", text: "Project" }), projSel),
    h("a", { class: "small", href: `#/overview?${q}`, "data-testid": "prod-overview", text: "Project overview" }),
    h("a", { class: "small", href: `#/editing?${q}`, text: "Editing studio" }));

  // ---- shots and footage
  const t = d.coverage_totals;
  const shots = h("section", { class: "block", "data-testid": "prod-shots" }, h("h2", { text: "Shots and footage" }),
    prodRefLine(d),  // PT1
    h("p", { class: "small", "data-testid": "prod-totals", text: `${t.covered} of ${t.shots} shots have footage linked · ${t.missing} missing · ${t.stale} to re-confirm · ${t.unavailable + t.out_of_range} unusable` }),
    prodTotalsDetail(t),  // PT2
    h("p", { class: "small muted", text: d.footage_label }));
  if (d.shots.length) {
    const opts = d.footage.map(a => h("option", { value: a.asset_id, text: `${a.file || a.asset_id} · ${a.frames ?? "?"} frames @ ${a.fps ?? "?"} fps` }));
    const table = h("table", { class: "sop" }, h("thead", {}, h("tr", {}, ["Shot", "Coverage", "Footage (your link)", "Schedule", ""].map(x => h("th", { scope: "col", text: x })))),
      h("tbody", {}, d.shots.map(s => {
        const asset = h("select", { "aria-label": `Footage for ${s.shot_id}`, "data-testid": `link-asset-${s.shot_id}` }, opts.map(o => o.cloneNode(true)));
        const si = h("input", { type: "number", min: 0, value: s.link ? s.link.src_in : 0, "aria-label": "In frame", "data-testid": `link-in-${s.shot_id}`, class: "num" });
        const so = h("input", { type: "number", min: 1, value: s.link ? s.link.src_out : 50, "aria-label": "Out frame", "data-testid": `link-out-${s.shot_id}`, class: "num" });
        if (s.link) asset.value = s.link.asset_id;
        const form = d.footage.length ? h("form", { class: "inline", onsubmit: act(() => api("POST", `${base}/links`,
          { shot_id: s.shot_id, asset_id: asset.value, src_in: +si.value, src_out: +so.value, replace: !!s.link })) },
          asset, si, so, h("button", { class: "button secondary small", type: "submit", "data-testid": `link-save-${s.shot_id}`, text: s.link ? "Replace link" : "Link footage" }))
          : h("span", { class: "small muted", text: "Import footage in the Editing studio first." });
        const cov = prodCov(s.coverage);  // PC6: own-list lookup; unknown never gets a derived label/class
        return h("tr", { "data-shot": s.shot_id, "data-coverage": cov || "unrecognised" },
          h("th", { scope: "row" }, h("div", { text: s.subject || s.shot_id }), h("div", { class: "small muted", text: `${s.shot_id}${s.scene ? ` · ${s.scene}` : ""}${s.duration_s ? ` · ${s.duration_s}s` : ""}` }),
            links.some(x => x.target.item === s.shot_id) ? h("div", { "data-testid": `shot-boards-${s.shot_id}` }, h("span", { class: "label", text: "Moodboard" }), mlReadOnly(b, links.filter(x => x.target.item === s.shot_id))) : null),
          h("td", {}, h("span", { class: cov ? `tag cov-${cov}` : "tag", text: cov ? COVER_TEXT[cov] : "Unrecognised coverage state" }), s.reason ? h("div", { class: "small muted", text: s.reason }) : null),
          h("td", { class: "small" }, s.link ? `${(s.link.asset && s.link.asset.file) || s.link.asset_id} · frames ${s.link.src_in}–${s.link.src_out}` : "—", h("div", {}, form)),
          h("td", { class: "small", text: s.schedule_tasks.map(x => `${x.title}${x.date ? ` (${x.date})` : ""}${x.done ? " ✓" : ""}`).join("; ") || "—" }),
          h("td", {}, s.link ? h("button", { class: "button secondary small", onclick: act(() => api("POST", `${base}/links/${s.link.id}/withdraw`, { reason: "withdrawn by you" })), text: "Withdraw" }) : null));
      })));
    const flt = prodShotFilter([...table.tBodies[0].rows].map((tr, i) => ({ tr, s: d.shots[i], cov: prodCov(d.shots[i] && d.shots[i].coverage) })));  // PT3–PT8: hides rows only
    shots.append(flt.bar, table, flt.none);
  } else {
    shots.append(h("p", { class: "empty" }, "No shot list yet. ", h("a", { href: `#/plan?${q}`, text: "Plan shots" }), " — or skip straight to renders below."));
  }

  // ---- assembly
  const assembly = h("section", { class: "block", "data-testid": "prod-assembly" }, h("h2", { text: "Assembly (a new Resolve timeline)" }));
  if (!d.binding) {
    assembly.append(h("p", { class: "empty" }, "No Resolve project registered. ", h("a", { href: `#/editing?${q}`, text: "Open the Editing studio" })));
  } else {
    const prev = h("div", { "data-testid": "prod-preview" });
    const name = h("input", { type: "text", id: "assembly-name", value: `assembly-${d.assemblies.length + 1}`, maxlength: 64, "aria-label": "New timeline name" });
    const show = async () => {
      const pv = await api("GET", `${base}/assembly`);
      prev.replaceChildren(h("p", { class: "small", text: pv.note }),
        h("ol", { class: "list small" }, pv.segments.map(s => h("li", { "data-seg": s.shot_id, text: `${s.shot_id}: ${s.asset_id} frames ${s.src_in}–${s.src_out}` }))),
        pv.gaps.length ? h("p", { class: "small", "data-testid": "prod-gaps", text: `Gaps (not filled): ${pv.gaps.map(g => `${g.shot_id} — ${g.reason}`).join("; ")}` }) : null,
        h("form", { class: "inline", onsubmit: act(() => api("POST", `${base}/assembly`, { timeline: name.value, preview_digest: pv.digest, request_id: prodRid() })) },
          name, h("button", { class: "button", type: "submit", "data-testid": "prod-assemble", disabled: !pv.segments.length, text: "Assemble into a new timeline" })));
    };
    assembly.append(h("p", { class: "small muted", text: "Deterministic: script order, then shot order, current links only. The timeline you have selected stays untouched." }),
      h("button", { class: "button secondary", "data-testid": "prod-preview-btn", onclick: e => { e.preventDefault(); show().catch(err => msg.replaceChildren(errorBox(err))); }, text: "Preview assembly" }), prev,
      d.assemblies.length ? h("ul", { class: "list small", "data-testid": "prod-assemblies" }, d.assemblies.map(a => h("li", { "data-assembly": a.id },
        `${a.timeline} · plan ${a.plan_number} rev ${a.plan_revision} · ${a.segments.length} shot${a.segments.length === 1 ? "" : "s"}, ${a.gaps.length} gap${a.gaps.length === 1 ? "" : "s"} · operation ${a.op_id} (${a.op_status}) · ${fmtDate(a.created_at)}`))) : null);
  }

  // ---- outputs
  const specText = x => x.spec ? [x.spec.width ? `${x.spec.width}×${x.spec.height}` : "resolution not declared", `aspect ${x.spec.aspect || "not set"}`,
    `length ${x.spec.target_length_s ?? "not set"} s`].join(", ") : "no specification";
  const offered = d.deliverables.filter(x => x.planned !== false);
  const outputs = h("section", { class: "block", "data-testid": "prod-outputs" }, h("h2", { text: "Renders and outputs" }),
    h("p", { class: "small muted", text: d.stages_note }),
    h("ul", { class: "list small", "data-testid": "prod-intended" }, d.deliverables.map(x => h("li", { "data-deliverable": x.key },
      `${x.label}: ${x.planned === false ? "not planned" : `${specText(x)}. ${x.note}`}${x.current_output ? ` · accepted output ${x.current_output}` : ""}`))),
    h("p", { class: "small muted", text: `${d.framing_label} ${d.delivery_label}` }));
  if (!d.renders.length) outputs.append(h("p", { class: "empty" }, "No verified render yet. Render from the ", h("a", { href: `#/editing?${q}`, text: "Editing studio" }), "."));
  for (const r of d.renders) {
    const tv = r.technical_verification;
    const note = h("input", { type: "text", maxlength: 2000, placeholder: "What should change (required to request changes)", "aria-label": "Review note", "data-testid": `review-note-${r.id}` });
    const ctl = [];
    if (!r.intended && offered.length) {
      const pick = h("select", { "aria-label": "Intended deliverable", "data-testid": `deliverable-${r.id}` }, offered.map(x => h("option", { value: x.key, text: x.label })));
      const framing = h("select", { "aria-label": "Framing (your declaration)", "data-testid": `framing-${r.id}` },
        [["not_declared", "Framing not declared"], ["native", "Native to this format"], ["reframed", "Reframed by you"], ["fit_letterbox", "Fitted / letterboxed"]].map(([v, t]) => h("option", { value: v, text: t })));
      ctl.push(pick, framing, h("button", { class: "button secondary small", "data-testid": `assign-${r.id}`, onclick: act(() => api("POST", `${base}/outputs/${r.id}/assign`, { deliverable: pick.value, framing: framing.value })), text: "Assign" }));
    }
    else if (r.acceptance === "not accepted" && r.review !== "changes requested" && !r.integrity_failed) {
      if (r.review !== "approved") ctl.push(h("button", { class: "button small", "data-testid": `approve-${r.id}`, onclick: act(() => api("POST", `${base}/outputs/${r.id}/review`, { verdict: "approved", note: note.value })), text: "Approve in review" }));
      ctl.push(note, h("button", { class: "button secondary small", "data-testid": `changes-${r.id}`, onclick: act(() => api("POST", `${base}/outputs/${r.id}/review`, { verdict: "changes_requested", note: note.value })), text: "Request changes" }));
      if (r.review === "approved") ctl.push(h("button", { class: "button small", "data-testid": `accept-${r.id}`, onclick: act(() => api("POST", `${base}/outputs/${r.id}/accept`, {})), text: "Accept as final" }));
      if (r.review === "approved" && r.spec_check && r.spec_check.matches === false) ctl.push(h("button", { class: "button secondary small", "data-testid": `accept-exception-${r.id}`, onclick: act(() => api("POST", `${base}/outputs/${r.id}/accept`, { confirm_spec_mismatch: true })), text: `Accept as a specification exception (${r.spec_check.failed_requirements.join(", ")})` }));
    }
    if (r.acceptance !== "not accepted") ctl.push(h("a", { class: "button secondary small", href: `${base}/outputs/${r.id}/download`, download: r.file_name, "data-testid": `download-${r.id}`, text: r.acceptance === "current" ? "Download (accepted)" : "Download (superseded)" }));
    outputs.append(h("article", { class: "card", "data-render": r.id, "data-acceptance": r.acceptance, "data-review": r.review },
      h("h3", { text: r.file_name }),
      h("dl", { class: "kv small" },
        h("dt", { text: "Editing source" }), h("dd", { class: "mono", text: `${r.editing_source.timeline} @ ${r.editing_source.revision.slice(0, 12)}…` }),
        h("dt", { text: "Rendering" }), h("dd", { text: `operation ${r.rendering.op_id} · ${r.rendering.status}` }),
        h("dt", { text: "Technical verification" }), h("dd", { "data-testid": `tv-${r.id}`, text: tv.passed ? `passed · ${tv.width}×${tv.height}, ${tv.frames} frames @ ${tv.fps} fps` : "failed" }),
        h("dt", { text: "Intended deliverable" }), h("dd", { "data-testid": `intended-${r.id}`, text: r.intended ? `${r.intended_label} · ${r.spec_check ? r.spec_check.compliance.replace("_", " ") : ""}${r.spec_check && r.spec_check.failed_requirements.length ? ` (${r.spec_check.failed_requirements.join(", ")})` : ""} · framing ${r.framing.declared.replace("_", " ")} (your declaration)` : "not assigned" }),
        h("dt", { text: "Creative review" }), h("dd", { "data-testid": `review-${r.id}`, text: r.review + (r.review_note ? ` — “${r.review_note}”` : "") }),
        h("dt", { text: "Final acceptance" }), h("dd", { "data-testid": `acceptance-${r.id}`, text: r.acceptance + (r.accepted_at ? ` · ${fmtDate(r.accepted_at)}` : "") + (r.acceptance_basis === "founder_exception" ? " · specification exception" : "") }),
        h("dt", { text: "Delivery" }), h("dd", { "data-testid": `delivery-${r.id}`, text: (r.integrity_failed ? "integrity check failed · " : "") + `${r.delivery.completed} sent completely (receipt not confirmed) · ${r.delivery.interrupted} interrupted · ${r.delivery.outcome_not_recorded + r.delivery.legacy_started} outcome not recorded` + (r.delivery.in_progress ? ` · ${r.delivery.in_progress} in progress` : "") })),
      h("div", { class: "actions" }, ctl)));
  }
  if (d.failed_renders.length) outputs.append(h("h3", { text: "Renders that did not pass" }), h("ul", { class: "list small", "data-testid": "prod-failed" },
    d.failed_renders.map(f => h("li", { text: `${f.op_id} · ${f.status} · ${f.error || ""} · no deliverable` }))));
  const cut = Object.entries(d.truncated || {});
  const trunc = cut.length ? h("p", { class: "notice small", "data-testid": "prod-truncated", text: `Not everything is shown: ${cut.map(([k, n]) => `${k} (${n} in total)`).join(", ")}.` }) : null;

  render(head, selectors, h("p", { class: "small muted", "data-testid": "prod-basis", text: d.basis }), trunc, msg, shots, prodHistory(d), ...await footageSection(b, p), assembly, await timelineCheckSection(b, p), outputs);  // F4-A (footage.js)
}

// ---- CW-PARALLEL-PRODUCTION-COVERAGE-TRACE-01 (docs/PARALLEL_PRODUCTION_COVERAGE_TRACE.md PT1–PT12). Presentation of the one
// production GET only: no requests, timers, storage or mutation controls. Server strings go to textContent only.
const COVER_ORDER = ["covered", "missing", "stale", "unavailable", "out_of_range"];  // cw/production.py COVERAGE
// CW-PARALLEL-PRODUCTION-COVERAGE-TRACE-02 (PC1–PC7): field-specific display; anything else renders as a dash.
const PROD_RX = { shot: /^sh_[0-9a-z]{4,16}$/, asset: /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/, link: /^fl_[0-9a-f]{16}$/, plan: /^pl_[0-9a-f]{16}$/,
  status: /^[a-z_]{1,32}$/ };  // cw/production.py SHOT_RX/ASSET_RX; cw/store.py new_id
const prodId = (kind, v) => typeof v === "string" && PROD_RX[kind].test(v) ? v : null;  // PC1/PC4
const prodInt = v => Number.isSafeInteger(v) && v >= 0 ? String(v) : null;  // PC2
const prodStr = v => typeof v === "string" && v ? v : null;  // PC4/PC7: literal strings only, never coerced
const prodWhen = v => typeof v === "string" && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(v) && !Number.isNaN(Date.parse(v)) ? fmtDate(v) : "—";  // PC3
const prodCov = v => typeof v === "string" && COVER_ORDER.includes(v) ? v : null;  // PC6
const dash = v => v === null ? "—" : v;

function prodRefLine(d) {  // PT1: exact reference plan identity; no plan is distinct
  const rp = d.reference_plan;
  if (!rp || typeof rp !== "object") return h("p", { class: "small muted", "data-testid": "prod-ref-none", text: `No reference plan. ${dash(prodStr(d.reference_note))}` });
  const pid = prodId("plan", rp.id);
  const why = rp.status === "approved" ? "the latest approved plan is the reference; a newer draft, if any, is not used"
    : rp.status === "draft" ? "no approved plan exists, so the latest draft is the reference" : "status as stored";
  return h("p", { class: "small muted", "data-testid": "prod-ref-plan", ...(pid ? { "data-plan": pid } : {}),
    text: `Reference plan ${dash(prodInt(rp.number))} · id ${dash(pid)} · revision ${dash(prodInt(rp.revision))} · ${dash(prodId("status", rp.status))}: ${why}. ${dash(prodStr(d.reference_note))}` });
}

function prodTotalsDetail(t) {  // PT2: the server's own totals over every reference-plan shot, never the filtered subset
  return h("p", { class: "small muted", "data-testid": "prod-totals-detail",
    text: `Server totals for all ${dash(prodInt(t.shots))} reference-plan shots: ${COVER_ORDER.map(k => `${COVER_TEXT[k]} ${dash(prodInt(t[k]))}`).join(" · ")}` });
}

function prodShotFilter(rows) {  // PT3–PT8: rows = existing [data-shot] rows in server order; only `hidden` changes
  const hay = rows.map(r => (r.s && typeof r.s === "object" ? [r.s.shot_id, r.s.subject, r.s.scene] : []).map(prodStr).filter(Boolean).join("\n").toLowerCase());
  const sel = h("select", { "aria-label": "Show shots by coverage", "data-testid": "prod-cov-filter" },
    h("option", { value: "", text: "All shots" }), h("option", { value: "attention", text: "Needs attention (not footage linked)" }),
    COVER_ORDER.map(k => h("option", { value: k, text: COVER_TEXT[k] })));
  const q = h("input", { type: "search", maxlength: 200, placeholder: "Shot id, subject or scene", "aria-label": "Search returned shots by id, subject or scene", "data-testid": "prod-shot-search" });
  const count = h("span", { class: "small", "aria-live": "polite", "data-testid": "prod-shot-count" });
  const none = h("p", { class: "small", "data-testid": "prod-shot-nomatch", hidden: true, text: "No returned shot matches this filter. Reset to show every shot." });
  const apply = () => {
    const f = sel.value, s = q.value.trim().toLowerCase();
    let n = 0;
    rows.forEach((r, i) => {
      const cov = r.cov;  // known state or null (PC6): null shows under All and Needs attention only
      const show = (!f || (f === "attention" ? cov !== "covered" : cov !== null && cov === f)) && (!s || hay[i].includes(s));
      r.tr.hidden = !show;
      if (show) n++;
    });
    count.textContent = `Showing ${n} of ${rows.length} returned shots`;
    none.hidden = n > 0;
  };
  sel.addEventListener("change", apply);
  q.addEventListener("input", apply);
  const reset = h("button", { type: "button", class: "button secondary small", "data-testid": "prod-shot-reset", onclick: () => { sel.value = ""; q.value = ""; apply(); }, text: "Reset" });
  apply();
  return { none, bar: h("div", { class: "selectors", "data-testid": "prod-shot-filter" },
    h("label", {}, h("span", { class: "label", text: "Coverage" }), sel), h("label", {}, h("span", { class: "label", text: "Search" }), q), reset,
    count, h("span", { class: "small muted", text: "Searches only the shots returned for this page." })) };
}

function prodHistory(d) {  // PT9: read-only declaration history; no controls, links, media names or media
  const rec = x => x && typeof x === "object" && !Array.isArray(x) ? x : {};
  const orph = Array.isArray(d.orphaned_links) ? d.orphaned_links.map(rec) : [];
  const wd = Array.isArray(d.withdrawn_links) ? d.withdrawn_links.map(rec) : [];
  const raw = d.truncated && typeof d.truncated === "object" && Object.prototype.hasOwnProperty.call(d.truncated, "withdrawn_links") ? d.truncated.withdrawn_links : undefined;
  const tw = raw === undefined ? wd.length : (Number.isSafeInteger(raw) && raw >= wd.length ? raw : null);  // PC5: null = unavailable, never invented
  const core = x => `Shot ${dash(prodId("shot", x.shot_id))} · link ${dash(prodId("link", x.id))} · asset ${dash(prodId("asset", x.asset_id))} · frames ${dash(prodInt(x.src_in))}–${dash(prodInt(x.src_out))} · declared ${prodWhen(x.created_at)}`;
  const list = (tid, rows, line, empty) => rows.length
    ? h("ul", { class: "list small", "data-testid": tid }, rows.map(x => h("li", { ...(prodId("link", x.id) ? { "data-link": x.id } : {}), text: line(x) })))
    : h("p", { class: "empty", "data-testid": `${tid}-empty`, text: empty });
  return h("section", { class: "block", "data-testid": "prod-history" }, h("h2", { text: "Footage declaration history (read only)" }),
    h("p", { class: "small muted", text: "Where earlier footage links went when plans changed. Shown from stored records only; nothing here can be changed from this list." }),
    h("h3", { text: "Active links whose shot is not in the current reference plan" }),
    h("p", { class: "small muted", "data-testid": "prod-orphaned-count",
      text: `${orph.length} returned. These links are not withdrawn but are not in coverage or assembly. The server reads at most 1,000 active links, so this list is not claimed to be complete.` }),
    list("prod-orphaned", orph, x => `${core(x)} · declared against plan ${dash(prodId("plan", x.plan_id))}`, "No active links outside the reference plan were returned."),
    h("h3", { text: "Withdrawn links (history only)" }),
    h("p", { class: "small muted", "data-testid": "prod-withdrawn-count",
      text: tw === null ? `Showing ${wd.length} returned withdrawn links; the total is unavailable.`
        : `Showing ${wd.length} of ${tw} withdrawn links, most recent withdrawal first.${tw > wd.length ? " The rest are not shown." : ""}` }),
    list("prod-withdrawn", wd, x => `${core(x)} · withdrawn ${prodWhen(x.withdrawn_at)}${prodStr(x.withdraw_reason) ? ` · reason: ${x.withdraw_reason}` : ""}`,
      "No withdrawn links were returned."));
}
