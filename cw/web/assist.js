"use strict";
// W3-C targeted editing assistance (docs/W3C_ACCEPTANCE.md). The founder asks for help on chosen clips; Content Warrior prepares
// a context package from Resolve's current timeline, the founder carries it to an AI chat they already use (or writes the
// proposal), pastes the JSON reply back, then approves and executes ONE operation. No AI runs here; nothing executes on its own.
// The Editing studio and the Creative Partner conversation show the same records.

const XA_OPS = { remove_items: "Remove", trim_item: "Trim (replacement)", move_item: "Move (replacement)", split_item: "Split (replacement)" };
const XA_STATUS = { invalid: "invalid", advisory: "advisory only", proposed: "awaiting review", approved: "approved", rejected: "rejected",
  stale: "stale", superseded: "superseded", executing: "executing", executed: "executed", verification_failed: "verification failed",
  failed: "failed", uncertain: "uncertain" };

function xaItems(s) {
  const out = [];
  for (const [key, tr] of Object.entries((s && s.tracks) || {})) {
    const ids = (s.item_unique_ids || {})[key] || [];
    tr.items.forEach((it, i) => out.push(Object.assign({}, it, { uid: ids[i] })));
  }
  return out.sort((a, b) => a.track.localeCompare(b.track) || a.start - b.start);
}

// The request form: chosen clips, instruction and boundaries. `post(body)` sends it (studio or conversation endpoint).
function xaRequestForm(snap, preselect, post, onDone) {
  const items = xaItems(snap);
  const boxes = items.map(it => h("label", { class: "inline small" }, h("input", { type: "checkbox", value: it.uid, "data-scope": it.uid, checked: it.uid === preselect }),
    ` ${it.track} [${it.start}, ${it.end}) ${it.name}`));
  const text = h("textarea", { id: "xa-text", rows: 3, maxlength: 2000, placeholder: "What should change, and why? (e.g. \"cut the slow first shot\")" });
  const ops = Object.entries(XA_OPS).map(([k, t]) => h("label", { class: "inline small" }, h("input", { type: "checkbox", value: k, "data-op": k, checked: k === "remove_items" }), ` ${t}`));
  const ripple = h("input", { type: "checkbox", id: "xa-ripple" });
  const linked = h("input", { type: "checkbox", id: "xa-linked", checked: true });
  const out = h("div", { "data-testid": "xa-request-out" });
  const go = h("button", { type: "button", "data-testid": "xa-prepare", text: "Prepare editing request", onclick: async () => {
    go.disabled = true;
    try {
      const r = await post({ instruction: text.value, scope: boxes.map(b => b.firstChild).filter(x => x.checked).map(x => x.value),
        allowed_ops: ops.map(b => b.firstChild).filter(x => x.checked).map(x => x.value), allow_ripple: ripple.checked, include_linked: linked.checked });
      onDone(r);
    } catch (e) { if (!(e instanceof StaleNavigation)) out.replaceChildren(errorBox(e)); go.disabled = false; }
  } });
  return h("div", { class: "xa-form", "data-testid": "xa-form" },
    h("p", { class: "small muted", text: `Read from Resolve again when you prepare it: the request is made against the timeline as it is then (shown here: revision ${short(snap.revision)}).` }),
    h("span", { class: "label", text: "Clips the request may touch (scope)" }), h("div", { class: "xa-scope", "data-testid": "xa-scope" }, boxes),
    h("label", { class: "inline small" }, linked, " Include each clip's linked items (its audio or video partner)"),
    h("label", { class: "label", for: "xa-text", text: "Instruction" }), text,
    h("span", { class: "label", text: "Operations it may propose" }), h("div", {}, ops),
    h("label", { class: "inline small" }, ripple, " Allow ripple (closing a gap moves later items on every track)"),
    h("div", { class: "actions" }, go), out);
}

function xaPackageBox(pkg) {
  const ta = h("textarea", { readonly: true, rows: 10, class: "mono small", "data-testid": "xa-package" });
  ta.value = pkg;
  return h("div", {}, h("p", { class: "small", text: "Copy this package into an AI chat you already use (manual bridge), or write the proposal yourself. Your chat service's own terms apply; use fictional or non-confidential projects only." }),
    ta, h("button", { type: "button", class: "secondary st-btn", text: "Copy", onclick: () => { ta.select(); navigator.clipboard && navigator.clipboard.writeText(pkg).catch(() => {}); } }));
}

function xaImportBox(xbase, req, done) {
  const reply = h("textarea", { rows: 6, class: "mono small", "data-testid": "xa-reply", placeholder: "Paste the JSON reply here" });
  const src = h("select", { "data-testid": "xa-source" }, h("option", { value: "manual_ai_bridge", text: "Reply from an AI chat (manual bridge)" }), h("option", { value: "founder", text: "Written by me" }));
  const tool = h("input", { "data-testid": "xa-tool", placeholder: "AI tool or model you used (recorded as declared)", maxlength: 200 });
  const out = h("div", {});
  const go = h("button", { type: "button", "data-testid": "xa-import", text: "Import for review", onclick: async () => {
    go.disabled = true;
    try {
      const body = { reply: reply.value, source: src.value };
      if (src.value === "manual_ai_bridge") body.declared_runtime = tool.value;
      await api("POST", `${xbase}/requests/${req.id}/import`, body); done();
    } catch (e) { if (!(e instanceof StaleNavigation)) out.replaceChildren(errorBox(e)); go.disabled = false; }
  } });
  return h("div", { class: "xa-import" }, h("span", { class: "label", text: "Reply" }), reply, h("div", { class: "st-row st-tight" }, src, tool, go),
    h("p", { class: "small muted", text: "Importing only validates and records the reply. Nothing is sent to Resolve until you approve and then execute it." }), out);
}

function xaTargets(xs) { return (xs || []).map(t => `${t.track} [${t.start}, ${t.end}) ${t.unique_id}`).join("; ") || "none"; }

async function xaApprove(xbase, p, done, fail) {
  try { await api("POST", `${xbase}/proposals/${p.id}/approve`, {}); return done(); } catch (e) {
    if (e instanceof StaleNavigation) return;
    const data = e.data || {};
    if (data.stale) return fail(e, data);
    if (data.ripple_impact) {
      const imp = data.ripple_impact;
      const ack = h("input", { type: "checkbox", id: "xa-ripple-ack" });
      const body = h("div", { "data-testid": "xa-ripple-impact" },
        h("p", {}, h("strong", { text: "Ripple removal moves items on other tracks. " }), "Observed in Resolve 21.0.3 (W3-A); the result is verified against this prediction."),
        imp.other_tracks_shifted.length ? h("p", { class: "error", text: `Other tracks that will shift: ${imp.other_tracks_shifted.join(", ")}` }) : null,
        h("ul", { class: "st-diff" }, imp.shifts.map(x => h("li", { text: `${x.track} ${x.name}: ${x.from} → ${x.to}` }))),
        h("label", { class: "inline" }, ack, " I confirm these shifts"));
      const { ok } = dialog("Approve ripple removal", body, "Approve", async () => {
        if (!ack.checked) throw new Error("Confirm the shifts first.");
        await api("POST", `${xbase}/proposals/${p.id}/approve`, { confirm: { ripple: imp.digest } }); done();
      });
      ok.dataset.testid = "xa-approve-confirm";
      return;
    }
    if (data.replacement) {
      const disc = data.replacement;
      const list = xs => h("ul", { class: "st-diff" }, xs.map(x => h("li", { text: x })));
      const body = h("div", { "data-testid": "xa-replacement", "data-eligible": String(disc.eligible) },
        disc.eligible ? h("p", {}, h("strong", { text: "Eligible. " }), disc.identity_change) : h("div", { class: "error", role: "alert" }, h("strong", { text: "Refused: this item cannot be replaced safely." }), list(disc.reasons)),
        h("p", { class: "small", text: `New pieces: ${disc.pieces.map(x => `[${x.start}, ${x.start + x.src_out - x.src_in})`).join("; ")}` }),
        h("p", { class: "small", text: "NOT preserved and not verifiable:" }), list(disc.not_preserved_unverifiable));
      if (!disc.eligible) return fail(new Error("Refused: this item cannot be replaced safely."), data, body);
      const ack = h("input", { type: "checkbox", id: "xa-replace-ack" });
      body.append(h("label", { class: "inline" }, ack, " I approve replacing these items as disclosed"));
      const { ok, dlg } = dialog("Approve item replacement", body, "Approve", async () => {
        if (!ack.checked) throw new Error("Approve the disclosure first.");
        await api("POST", `${xbase}/proposals/${p.id}/approve`, { confirm: { replacement: disc.digest } }); done();
      });
      dlg.classList.add("wide");
      ok.dataset.testid = "xa-approve-confirm";
      return;
    }
    fail(e, data);
  }
}

function xaProposalCard(xbase, p, reload, connected) {
  const x = p.parsed || {};
  const op = x.operation;
  const out = h("div", { "data-testid": "xa-card-out" });
  const fail = (e, data, extra) => out.replaceChildren(errorBox(e), data && data.diff ? diffDetail(data.diff) : null, extra || null);
  const act = (name) => async () => { try { await api("POST", `${xbase}/proposals/${p.id}/${name}`, {}); reload(); } catch (e) { if (!(e instanceof StaleNavigation)) fail(e, e.data); } };
  const btn = (label, tid, fn, cls) => h("button", { type: "button", class: cls || "secondary st-btn", "data-testid": tid, disabled: !connected, text: label, onclick: fn });
  const v = p.verification;
  return h("article", { class: `xa-card xa-${p.status}`, "data-proposal": p.id, "data-status": p.status },
    h("p", {}, h("span", { class: `tag xa-tag-${p.status}`, "data-testid": "xa-status", text: XA_STATUS[p.status] || p.status }), " ",
      h("span", { class: "small muted", text: `${p.label} · ${fmtDate(p.created_at)} · request ${p.request.id}` })),
    h("p", { class: "small", text: p.status_text }),
    p.status_detail ? h("p", { class: "small muted", text: p.status_detail }) : null,
    x.intent ? h("p", {}, h("strong", { text: "Intent: " }), x.intent) : null,
    h("table", { class: "et-kv small", "data-testid": "xa-review" },
      h("tr", {}, h("th", { text: "Operation" }), h("td", { text: op ? `${XA_OPS[op.op] || op.op + " (not supported)"} ${JSON.stringify(op.args)}` : "none (advisory)" })),
      h("tr", {}, h("th", { text: "Targets" }), h("td", { text: xaTargets(x.targets) })),
      h("tr", {}, h("th", { text: "Linked items" }), h("td", { text: xaTargets(x.linked_items) })),
      h("tr", {}, h("th", { text: "Expected effects" }), h("td", { text: x.expected_effects || "—" })),
      h("tr", {}, h("th", { text: "Risks" }), h("td", { text: (x.risks || []).join(" · ") || "—" })),
      h("tr", {}, h("th", { text: "Needs your confirmation" }), h("td", { text: (x.confirmations || []).join(", ") || "approval only" })),
      h("tr", {}, h("th", { text: "Advisory (never executed)" }), h("td", { text: (x.advisory || []).join(" · ") || "—" })),
      h("tr", {}, h("th", { text: "Scope you chose" }), h("td", { text: `${p.request.scope.all.length} item(s); ${p.request.boundaries.allowed_ops.join(", ")}; ripple ${p.request.boundaries.allow_ripple ? "allowed" : "not allowed"}` }))),
    p.errors && p.errors.length ? h("div", { class: "error", role: "alert", "data-testid": "xa-errors" }, p.errors.map(e => h("p", { text: e }))) : null,
    p.warnings && p.warnings.length ? h("p", { class: "small error-text", text: p.warnings.join(" · ") }) : null,
    p.behind_latest ? h("p", { class: "small error-text", "data-testid": "xa-behind", text: "The timeline has changed since this request: approving or executing will be refused. Refresh to prepare a new request." }) : null,
    v ? h("div", { "data-testid": "xa-verification", "data-passed": String(v.passed) }, h("p", { class: v.passed ? "small" : "error", text: v.passed
      ? `Verified: removed ${v.summary.removed.length}, added ${v.summary.added.length}, moved ${v.summary.changed.length} as authorised; nothing else changed.`
      : `Verification failed: ${v.problems.join("; ")}` })) : null,
    h("div", { class: "st-row st-tight" },
      p.status === "proposed" ? btn("Approve…", "xa-approve", () => xaApprove(xbase, p, reload, fail), "st-btn") : null,
      p.status === "approved" ? btn("Execute in Resolve", "xa-execute", act("execute"), "st-btn") : null,
      ["proposed", "approved"].includes(p.status) ? btn("Reject", "xa-reject", act("reject")) : null,
      ["proposed", "approved", "stale"].includes(p.status) ? btn("Refresh request", "xa-refresh", act("refresh")) : null,
      p.status === "verification_failed" && !p.acknowledged_at ? btn("I have reviewed these changes: acknowledge", "xa-ack", act("acknowledge"), "st-btn") : null),
    p.status === "verification_failed" && !p.acknowledged_at ? h("p", { class: "error", "data-testid": "xa-vf-block", text: "Further assisted edits are blocked until you acknowledge this result. Resolve keeps the changes shown; nothing is undone automatically." }) : null,
    out);
}

async function assistPanel(d, base, connected) {
  const xbase = `${base}/assist`;
  const ov = await api("GET", xbase);
  const reload = () => route();
  const box = h("section", { class: "block", "data-testid": "xa-panel" }, h("h2", { text: "Editing assistance" }),
    h("p", { class: "small muted", text: "Ask for a targeted change on clips you choose. You carry the package to an AI chat (or write the change yourself), import the reply, then approve and execute one operation. Nothing runs on its own; Resolve is read again before approval and before execution." }));
  if (ov.locks.length) box.append(h("p", { class: "small", "data-testid": "xa-locks", text: `Locked by you: ${ov.locks.map(l => `${l.unique_id}${l.label ? ` (${l.label})` : ""}`).join(", ")}` }));
  const open = ST.xaOpen;
  box.append(h("details", { open: !!ST.xaForm }, h("summary", { "data-testid": "xa-new", text: "New editing request", onclick: () => { ST.xaForm = true; } }),
    xaRequestForm(d.snapshot, ST.sel, body => api("POST", `${xbase}/requests`, body), r => { ST.xaOpen = r.id; ST.xaForm = false; reload(); })));
  const props = await Promise.all(ov.proposals.slice(0, 12).map(p => api("GET", `${xbase}/proposals/${p.id}`)));
  for (const r of ov.requests.slice(0, 8)) {
    const mine = props.filter(p => p.request_id === r.id);
    const sec = h("article", { class: "xa-request", "data-request": r.id },
      h("h3", { text: `Request ${r.id}` }),
      h("p", { class: "small muted", text: `${fmtDate(r.created_at)} · revision ${short(r.revision)} · ${r.scope.all.length} item(s) in scope${r.conversation_id ? " · from a Creative Partner conversation" : ""}${r.refreshed_from ? ` · refreshed from ${r.refreshed_from}` : ""}` }),
      h("p", { class: "small", text: r.instruction }));
    const pk = h("details", { open: open === r.id }, h("summary", { text: "Context package and reply" }));
    pk.addEventListener("toggle", async () => {
      if (!pk.open || pk.dataset.loaded) return;
      pk.dataset.loaded = "1";
      try { const full = await api("GET", `${xbase}/requests/${r.id}`); pk.append(xaPackageBox(full.package), xaImportBox(xbase, r, () => { ST.xaOpen = null; reload(); })); }
      catch (e) { if (!(e instanceof StaleNavigation)) pk.append(errorBox(e)); }
    });
    if (open === r.id) queueMicrotask(() => pk.dispatchEvent(new Event("toggle")));
    sec.append(pk, ...mine.map(p => xaProposalCard(xbase, p, reload, connected)));
    box.append(sec);
  }
  return box;
}

// ---- Creative Partner conversation (C14): the same records, prepared from the conversation
async function conversationEditing(b, conv) {
  const ed = conv.editing;
  const studio = `#/editing?brand=${b}&project=${conv.project_id}`;
  const box = h("section", { class: "xa-conv", "data-testid": "conv-editing" }, h("h3", { text: "Editing assistance" }));
  if (!ed.bound || !ed.timeline) {
    box.append(h("p", { class: "small muted", text: "This project has no Resolve timeline registered yet. " }, h("a", { href: studio, text: "Open the Editing studio" })));
    return box;
  }
  const ov = await api("GET", `/api/brands/${b}/projects/${conv.project_id}/editing`);
  box.append(h("p", { class: "small muted", text: "Prepare a targeted editing request from this conversation. Review, approval and execution happen in the Editing studio, on the same records." }),
    h("details", {}, h("summary", { "data-testid": "conv-xa-new", text: "New editing request" }),
      xaRequestForm(ov.snapshot, null, body => api("POST", `/api/brands/${b}/conversations/${conv.id}/edit-requests`, body), () => route())));
  const list = h("ul", { class: "small", "data-testid": "conv-xa-list" }, ed.requests.map(r => h("li", { "data-request": r.id },
    `${r.instruction.slice(0, 80)} · `, ...ed.proposals.filter(p => p.request_id === r.id).map(p => h("span", { class: "tag", "data-status": p.status, text: XA_STATUS[p.status] || p.status })),
    " ", h("a", { href: studio, "data-testid": "conv-xa-open", text: "Review in the Editing studio" }))));
  if (ed.requests.length) box.append(list);
  return box;
}
