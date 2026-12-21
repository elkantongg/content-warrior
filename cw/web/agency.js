// W4-C integrated agency (docs/W4C_ACCEPTANCE.md). Route a request to the responsibilities YOU choose. Suggestions come from
// fixed word rules on your own words (no AI); upstreams are never pre-chosen; nothing is created until "Create tasks".
// The tasks are ordinary Office tasks. Uses app.js helpers (h, api, errorBox, refHref, fmtDate, StaleNavigation).
"use strict";

const UP_STATUS_TEXT = { satisfied: "already in place", in_progress: "has an active task", not_started: "not started", in_request: "in this request" };
const WR_STATUS_TEXT = { waiting_for_you: "waiting for you", changes_requested: "changes requested", blocked: "blocked",
  in_progress: "in progress", open: "open", done: "done", cancelled: "cancelled" };

function routePanel(b, p, src, done) {
  const box = h("div", { class: "route-panel notice", "data-testid": "route-panel" }, h("p", { class: "small muted", role: "status", text: "Reading your words…" }));
  api("POST", `/api/brands/${b}/projects/${p}/agency/suggest`, src).then(s => {
    const pick = (x, on, extra) => h("label", { class: "route-pick" },
      h("input", { type: "checkbox", value: x.key, "data-resp": x.key, checked: on }), ` ${x.label}`, extra ? h("span", { class: "small muted", text: extra }) : null);
    const ai = s.ai_suggested || [];  // F2-C K9: AI suggestions, never ticked
    const shown = new Set(s.suggested.map(x => x.key).concat(s.upstream.map(x => x.key), ai.map(x => x.key)));
    const others = s.choosable.filter(x => !shown.has(x.key));
    const result = h("div", {});
    const create = h("button", { type: "button", "data-testid": "route-create", text: "Create tasks for the chosen responsibilities" });
    // W4-C.1 F1: one retry key per panel, so a repeated click or a retried request returns the same work request
    const rk = "rk-" + Array.from(crypto.getRandomValues(new Uint8Array(12)), x => x.toString(16).padStart(2, "0")).join("");
    create.addEventListener("click", async () => {
      if (create.disabled) return;
      const chosen = [...box.querySelectorAll("input[data-resp]:checked")].map(i => i.value);
      const skip = [...box.querySelectorAll("input[data-skip]:checked")].map(i => i.value);
      create.disabled = true;
      const { reply_message_id, ...base } = src;  // confirm is unchanged: only the founder's words and choices are sent
      try { done(await api("POST", `/api/brands/${b}/projects/${p}/agency/requests`, { ...base, responsibilities: chosen, skip_upstream: skip, request_key: rk })); }
      catch (e) { if (!(e instanceof StaleNavigation)) { result.replaceChildren(errorBox(e)); create.disabled = false; } }
    });
    box.replaceChildren(...[  // null entries are skipped (replaceChildren would print them)
      h("p", { class: "small muted", "data-testid": "route-basis", "data-keyword": String(s.keyword_used !== false), text: s.basis }),
      s.keyword_used === false ? null : h("h4", { text: s.suggested.length ? "Your words point to" : "No responsibility matched your words. Choose any yourself." }),
      (s.restricted || []).length ? h("p", { class: "small muted", "data-testid": "route-restricted", text: "Not suggested: " + s.restricted.map(x => `${x.key} (${x.why})`).join(", ") }) : null,
      s.suggested.length ? h("div", { "data-testid": "route-suggested" }, s.suggested.map(x => pick(x, true,
        ` · matched “${x.matched.join("”, “")}”${s.existing_active_tasks[x.key] ? ` · already has ${s.existing_active_tasks[x.key].length + ((s.existing_active_more || {})[x.key] || 0)} active task(s)` : ""}`))) : null,
      ai.length ? h("div", { "data-testid": "route-ai" }, h("h4", { text: "AI suggestion (not ticked)" }), h("p", { class: "small muted", text: s.ai_basis }),
        ai.map(x => h("div", { "data-ai": x.key }, pick(x, false, ` · AI suggestion · your words: “${x.reason}”`)))) : null,
      s.upstream.length ? h("div", { "data-testid": "route-upstream" }, h("h4", { text: "Upstream work these rely on (not included unless you tick it)" }),
        s.upstream.map(x => h("div", { "data-up": x.key, "data-up-status": x.status }, x.status === "in_request"
          ? h("span", { class: "small muted", text: `${x.label} · ${UP_STATUS_TEXT[x.status]} (above)` })
          : h("span", {}, pick(x, false, ` · ${UP_STATUS_TEXT[x.status]}${x.detail ? ` · ${x.detail}` : ""}`),
            h("span", { class: "small muted", "data-up-effect": x.key, text: ` · if not ticked: ${upEffect(x)}` }),
            x.usable ? null : h("label", { class: "route-pick small" }, h("input", { type: "checkbox", value: x.key, "data-skip": x.key }),
              " Skip this stage (do not wait for it)"))))) : null,
      others.length ? h("details", { open: !s.suggested.length }, h("summary", { class: "small", text: "Other responsibilities" }),
        h("div", { "data-testid": "route-others" }, others.map(x => pick(x, false)))) : null,
      h("p", { class: "small muted", text: "Each chosen responsibility becomes one Office task with your words as its instruction, held by whoever holds that responsibility now. Final approval stays yours and is never routed." }),
      h("div", { class: "actions" }, create, h("button", { type: "button", class: "secondary", text: "Cancel", onclick: () => box.remove() })), result].filter(x => x));
  }).catch(e => { if (!(e instanceof StaleNavigation)) box.replaceChildren(errorBox(e)); });
  return box;
}

function upEffect(x) {  // W4-C.1 F3/F4/F5: what confirming does about an upstream stage that is not in the request
  if (x.usable) return "the existing record is used; no dependency is added";
  if (x.tasks.length) return `the new task waits for ${x.tasks.length + (x.more_tasks || 0)} active task(s)` +
    (x.more_tasks ? ` (only ${x.tasks.length} can be linked; the rest are listed on the request)` : "");
  return "the new task is blocked until it exists or you provide it";
}

function routedNote(b, p, reqs) {  // C8: what a founder message became
  return h("div", { class: "small", "data-testid": "msg-routed" }, reqs.map(r => h("p", { "data-wr": r.id }, "Routed to: ",
    ...r.tasks.flatMap((t, i) => [i ? " · " : "", h("a", { href: refHref(b, p, { kind: "task", id: t.id }), "data-task": t.id,
      text: `${t.title.split(":")[0]} (${t.status.replace("_", " ")})` })]))));
}

function messageRouting(b, m, conv) {  // partner.js: founder messages in a project conversation can be routed
  if (m.role !== "user" || !conv.project_id) return null;
  const p = conv.project_id;
  const mine = (conv.work_requests || []).filter(r => r.message_id === m.id);
  const wrap = h("div", { class: "msg-route" }, mine.length ? routedNote(b, p, mine) : null);
  const btn = h("button", { type: "button", class: "link small", "data-testid": "route-btn", "data-message": m.id, text: "Route to specialists…" });
  btn.addEventListener("click", () => {
    if (wrap.querySelector("[data-testid=route-panel]")) return;
    const i = conv.messages.indexOf(m), nxt = conv.messages[i + 1];  // F2-C K9: the AI reply to this message, if it suggested any
    const rep = nxt && nxt.role === "assistant" && nxt.grounding && nxt.grounding.contract && nxt.grounding.contract.actionable !== false &&
      (nxt.grounding.contract.specialists || []).some(x => x.status === "suggested") ? nxt.id : null;
    const panel = routePanel(b, p, { conversation_id: conv.id, message_id: m.id, ...(rep ? { reply_message_id: rep } : {}) }, () => route());
    wrap.append(panel);
    panel.scrollIntoView({ block: "nearest" });  // the message list scrolls on its own (max-height)
  });
  wrap.append(btn);
  return wrap;
}

function agencySection(b, p, A) {  // overview.js: read-only agency state plus the free-text entry (no conversation needed)
  const link = (ref, text, attrs) => h("a", Object.assign({ href: refHref(b, p, ref), text }, attrs || {}));
  const text = h("textarea", { id: "wr-text", rows: 2, maxlength: 2000, placeholder: "What do you need? In your own words." });
  const slot = h("div", {});
  const ask = h("button", { type: "button", class: "secondary", "data-testid": "wr-suggest", text: "Suggest responsibilities" });
  ask.addEventListener("click", () => slot.replaceChildren(routePanel(b, p, { text: text.value }, () => route())));
  const reqs = A.requests.length ? h("ul", { class: "list small", "data-testid": "ag-requests" }, A.requests.map(r => h("li", { "data-wr": r.id, "data-wr-status": r.status },
    h("span", { class: `tag wr-${r.status}`, text: WR_STATUS_TEXT[r.status] }), ` “${r.text.length > 140 ? r.text.slice(0, 139) + "…" : r.text}”`,
    r.conversation ? h("span", {}, " · from ", link({ kind: "conversation", id: r.conversation.id }, r.conversation.title || "a conversation")) : " · from the overview",
    h("ul", {}, r.tasks.map(t => h("li", {}, link({ kind: "task", id: t.id }, t.label, { "data-task": t.id }),
      ` · ${t.status.replace("_", " ")} · held by ${t.holder}`, t.blocked ? ` · blocked: ${t.blocked_by.concat(t.missing.map(x => `missing ${x}`)).join(", ")}` : ""))),
    r.upstream.length ? h("p", { class: "muted", text: "Upstream: " + r.upstream.map(u => `${u.label} ${UP_STATUS_TEXT[u.status]}`).join(" · ") }) : null,
    (r.notes || []).length ? h("ul", { class: "muted", "data-testid": "wr-notes" }, r.notes.map(n => h("li", { text: n }))) : null)))
    : h("p", { class: "empty", text: "No work requests yet." });
  const inv = A.involved.length ? h("table", { class: "sop", "data-testid": "ag-involved" },
    h("thead", {}, h("tr", {}, ["Responsibility", "Held by", "Tasks", "Blockers"].map(t => h("th", { scope: "col", text: t })))),
    h("tbody", {}, A.involved.map(r => h("tr", { "data-resp": r.key }, h("th", { scope: "row", text: r.label }),
      h("td", { class: "small", text: `${r.holder.assignee_label} (${r.holder.mode})` }),
      h("td", { class: "small", text: Object.entries(r.groups).filter(([, v]) => v.length).map(([g, v]) => `${v.length} ${g.replace("_", " ")}`).join(", ") || "none" }),
      h("td", { class: "small", text: r.groups.blocked.flatMap(t => t.reasons.map(x => `${t.title}: ${x}`)).join(" · ") || "—" })))))
    : h("p", { class: "empty", text: "No responsibility is involved yet." });
  return h("section", { class: "block", "data-testid": "ov-agency" }, h("h2", { text: "Agency" }),
    h("p", { class: "small muted", text: A.basis }),
    h("h3", { text: "Work requests" }), A.truncated ? h("p", { class: "notice small", text: `Showing ${A.requests.length} of ${A.requests_total} work requests.` }) : null, reqs,
    h("h3", { text: "Responsibilities involved" }), inv,
    h("p", { class: "small muted", "data-testid": "ag-not-involved", text: `${A.not_involved} other responsibilities are not involved in this project. ${A.notice}` }),
    h("h3", { text: "New work request" }), h("label", { class: "label", for: "wr-text", text: "Request" }), text, h("div", { class: "actions" }, ask), slot,
    runsBlock(b, p, A));
}

// F3-E specialist runs (docs/F3E_ACCEPTANCE.md X1-X14): nothing runs until you preview and confirm; one call per run, in your order.
// Continuity (docs/SPECIALIST_RUN_CONTINUITY_ACCEPTANCE.md C1-C4): only the latest still-current preview can be confirmed, with the
// order and transport it was made for; one confirm/import/next in flight; an unknown confirm outcome is disclosed, checked read-only
// and retried only explicitly with the same key; unsent bridge replies survive re-renders of this block (memory only).
const RUN_CODE_TEXT = { approved_upstream: "approved upstream work", founder_records: "your existing records", run_without: "you chose to run without it" };
function runUnknown(e) { return !(e instanceof ApiError) || !e.status || e.status >= 500; }  // C2c: the request may have been applied
function runsBlock(b, p, A) {
  const base = `/api/brands/${b}/projects/${p}/specialist-runs`;
  const tasks = [], seen = new Set();
  A.requests.forEach(r => r.tasks.forEach(t => { if (!seen.has(t.id)) { seen.add(t.id); tasks.push(t); } }));
  const order = [];  // the founder's click order is the run order
  const box = h("div", { "data-testid": "runs" });
  const out = h("div", { "data-testid": "runs-preview" });
  const results = h("div", { "data-testid": "runs-results" });
  const transport = h("select", { "data-testid": "runs-transport" }, h("option", { value: "integrated", text: "Integrated runtime" }),
    h("option", { value: "bridge", text: "Manual bridge (you paste)" }));
  let mounted = false;                    // C1b/C3a: once shown, a detached block (another route, project or brand) renders nothing
  const live = () => { if (box.isConnected) mounted = true; return box.isConnected || !mounted; };
  const cur = (attr, id) => results.querySelector(`[${attr}="${CSS.escape(id)}"]`);  // the control as currently rendered
  let pvSeq = 0, loadSeq = 0, confirming = false;
  const drafts = new Map();               // C3b: run id -> {text, tool}; this block instance only, never stored
  const importing = new Set(), nexting = new Set();  // C4a: single-flight per run / per batch
  const boxes = [];
  function invalidate() { pvSeq++; out.replaceChildren(); }  // C1d
  function lock(on) {                     // C2a: inputs frozen while a confirm is in flight
    confirming = on;
    boxes.forEach(cb => { cb.disabled = on; }); transport.disabled = on; preview.disabled = on;
  }
  const picks = tasks.length ? h("div", {}, tasks.map(t => {
    const cb = h("input", { type: "checkbox", value: t.id, "data-run-task": t.id });
    boxes.push(cb);
    cb.addEventListener("change", () => { const i = order.indexOf(t.id); if (cb.checked && i < 0) order.push(t.id); if (!cb.checked && i >= 0) order.splice(i, 1); invalidate(); });
    return h("label", { class: "route-pick" }, cb, ` ${t.label} · ${t.status.replace("_", " ")}`);
  })) : h("p", { class: "empty", text: "No tasks to run yet." });
  const preview = h("button", { type: "button", class: "secondary", "data-testid": "runs-preview-btn", text: "Preview runs" });
  async function show() {
    if (confirming) return;
    const seq = ++pvSeq, snap = { transport: transport.value, task_ids: order.slice() };  // C1a
    const mine = () => seq === pvSeq && live();
    let pv;
    try { pv = await api("POST", `${base}/preview`, snap); }
    catch (e) { if (mine() && !(e instanceof StaleNavigation)) out.replaceChildren(errorBox(e)); return; }
    if (!mine()) return;                  // C1b: a newer preview or an input change owns the panel
    if (pv.transport !== snap.transport || pv.runs.length !== snap.task_ids.length || pv.runs.some((r, i) => r.task_id !== snap.task_ids[i])) {
      out.replaceChildren(errorBox(new Error("The preview does not match the tasks or transport you chose; nothing can be confirmed. Preview again.")));
      return;                             // C1c
    }
    const rows = pv.runs.map((r, i) => h("li", { "data-run-row": r.task_id, "data-refused": r.refused ? r.refused.code : "" },
      `${i + 1}. ${r.label} · ${r.kind === "proposal" ? "proposal" : "advice only"} · `,
      h("strong", { text: r.refused ? `refused: ${r.refused.reason}` : "ready" }),
      r.dependencies.length ? h("ul", {}, r.dependencies.map(d => h("li", { "data-dep": d.task_id },
        `depends on ${d.label} (${d.status.replace("_", " ")}): ${d.satisfied_by ? "satisfied by " + RUN_CODE_TEXT[d.satisfied_by] : d.code.replace(/_/g, " ")}`,
        d.satisfied_by ? null : h("button", { type: "button", class: "link small", "data-run-without": d.task_id, text: " Run without it",
          onclick: async ev => {
            const btn = ev.currentTarget; if (btn.disabled || !mine()) return; btn.disabled = true;
            try { await api("POST", `/api/brands/${b}/projects/${p}/office/tasks/${r.task_id}/run-without`, { upstream_task_id: d.task_id }); if (mine()) show(); }
            catch (e) { btn.disabled = false; if (mine() && !(e instanceof StaleNavigation)) out.append(errorBox(e)); } } })))) : null,
      r.missing_info.length ? h("p", { class: "small muted", text: "Missing information (not a dependency): " + r.missing_info.join(", ") }) : null,
      r.premise_marks.length ? h("p", { class: "small muted", text: "Contains unconfirmed details (placeholders): " + r.premise_marks.map(m => m.detail).join(", ") }) : null));
    // F3-E.1 R6: one key per preview, so a repeated click or an explicit retry returns the same batch
    const rk = "rk-" + Array.from(crypto.getRandomValues(new Uint8Array(12)), x => x.toString(16).padStart(2, "0")).join("");
    const body = { transport: pv.transport, task_ids: snap.task_ids, preview_digest: pv.digest, expected_calls: pv.calls, request_key: rk };  // C1c
    const status = h("div", { "data-testid": "runs-confirm-status" });
    const go = h("button", { type: "button", "data-testid": "runs-confirm", disabled: !pv.eligible,
      text: `Confirm ${pv.runs.length} run${pv.runs.length === 1 ? "" : "s"} (${pv.calls} AI call${pv.calls === 1 ? "" : "s"})` });
    async function send() {               // the only path that posts a batch; always the same body and key for this preview
      if (confirming || !mine()) return;
      go.disabled = true; lock(true); status.replaceChildren();
      try {
        await api("POST", base, body);
        lock(false); if (!live()) return;
        invalidate(); load();             // C2d (also covers a replayed batch)
      } catch (e) {
        lock(false);
        if (e instanceof StaleNavigation || !live()) return;
        if (!runUnknown(e)) { status.replaceChildren(errorBox(e), h("p", { class: "small muted", text: "Nothing was created. Preview again for a new attempt." })); return; }  // C2b
        const check = h("button", { type: "button", class: "secondary", "data-testid": "runs-check", text: "Check results (read-only)" });
        check.addEventListener("click", async () => {  // C2c: GET only; the retry is offered after the check, never automatically
          check.disabled = true;
          await load();
          if (!mine()) return;
          const retry = h("button", { type: "button", "data-testid": "runs-retry", text: "Retry with the same request key" });
          retry.addEventListener("click", () => { retry.disabled = true; send(); });
          status.replaceChildren(h("p", { class: "notice small", "data-testid": "runs-unknown", text: "Checked. If the batch is listed below it was created; retrying with the same key returns it without new AI calls. If it is not listed, a retry may run it now if the preview is still current." }),
            h("div", { class: "actions" }, retry));
        });
        status.replaceChildren(h("p", { class: "notice small", "data-testid": "runs-unknown",
          text: `The confirm did not get a clear answer (${e.message || "network error"}). The batch may or may not have been created, so AI calls or packages may or may not exist. Nothing was retried.` }),
          h("div", { class: "actions" }, check));
      }
    }
    go.addEventListener("click", () => { if (!go.disabled) send(); });
    out.replaceChildren(h("ol", { class: "list small" }, rows), pv.refused ? h("p", { class: "notice small", text: pv.refused.reason }) : null,
      h("p", { class: "small", "data-testid": "runs-calls", "data-calls": String(pv.calls), "data-packages": String(pv.packages), text: pv.note }),
      h("div", { class: "actions" }, go), status);
  }
  preview.addEventListener("click", () => { if (confirming) return; if (order.length) show(); else { invalidate(); out.replaceChildren(h("p", { class: "small muted", text: "Tick at least one task." })); } });
  function runView(bt, r) {
    const parts = [h("strong", { text: `${r.position}. ${r.label}` }), ` · ${r.kind === "proposal" ? "proposal" : "advice"} · `,
      h("span", { "data-run-state": r.state, text: r.state.replace("_", " ") }), r.reason ? ` · ${r.reason}` : ""];
    if (r.proposal) parts.push(" · ", h("a", { href: refHref(b, p, { kind: "proposal", id: r.proposal.id }), "data-run-proposal": r.proposal.id,
      text: `proposal ${r.proposal.status} (review and accept it yourself)` }));
    if (r.advice) parts.push(h("p", { class: "small muted", text: r.advice_label }), h("blockquote", { "data-run-advice": r.id, text: r.advice }),
      (r.text_flags || []).length ? h("p", { class: "small muted", "data-run-flags": r.id, text: flagText(r.text_flags) }) : null);
    if (r.premise_marks.length) parts.push(h("p", { class: "small muted", text: "Placeholders carried: " + r.premise_marks.map(m => m.detail).join(", ") }));
    if (r.package) {
      const dr = drafts.get(r.id) || { text: "", tool: "" };  // C3b: restore what the founder typed before this re-render
      const paste = h("textarea", { rows: 3, "data-run-paste": r.id, placeholder: "Paste the reply here", value: dr.text });
      const tool = h("input", { type: "text", "data-run-tool": r.id, placeholder: "AI tool or model you used", value: dr.tool });
      const keep = () => { if (paste.value || tool.value) drafts.set(r.id, { text: paste.value, tool: tool.value }); else drafts.delete(r.id); };
      paste.addEventListener("input", keep); tool.addEventListener("input", keep);
      const err = h("div", { "data-run-import-error": r.id });
      const imp = h("button", { type: "button", "data-run-import": r.id, text: "Import reply", disabled: importing.has(r.id) });
      imp.addEventListener("click", async () => {
        if (importing.has(r.id)) return;  // C4a
        importing.add(r.id); imp.disabled = true; err.replaceChildren();
        try {
          await api("POST", `${base}/import`, { run_id: r.id, text: paste.value, declared_runtime: tool.value });
          importing.delete(r.id); drafts.delete(r.id);  // C3c: an imported reply is never kept as a draft
          if (live()) load();
        } catch (e) {
          importing.delete(r.id);         // C4b: the draft stays; one error per run, on the row as rendered now
          if (!live() || e instanceof StaleNavigation) return;
          const b2 = cur("data-run-import", r.id), e2 = cur("data-run-import-error", r.id);
          if (b2) b2.disabled = false;
          if (e2) e2.replaceChildren(errorBox(e));
        }
      });
      parts.push(h("details", {}, h("summary", { class: "small", text: "Package to copy" }), h("textarea", { rows: 6, readonly: true, "data-run-package": r.id, value: r.package })),
        paste, tool, imp, err);
    }
    return h("li", { "data-run": r.id }, ...parts);
  }
  async function load() {
    const seq = ++loadSeq;
    let d;
    try { d = await api("GET", base); }
    catch (e) { if (seq === loadSeq && live() && !(e instanceof StaleNavigation)) results.replaceChildren(errorBox(e)); return; }
    if (seq !== loadSeq || !live()) return;  // C3a: a newer load owns the results
    if (!transport.dataset.set) {
      const want = d.runtime_gate.allowed ? "integrated" : "bridge";
      if (transport.value !== want) { transport.value = want; if (!confirming) invalidate(); }  // C1d
    }
    const offered = new Set();
    d.batches.forEach(bt => bt.runs.forEach(r => { if (r.package) offered.add(r.id); }));
    [...drafts.keys()].forEach(id => { if (!offered.has(id)) drafts.delete(id); });  // C3c
    results.replaceChildren(...(d.batches.length ? d.batches.map(bt => {
      const next = bt.transport === "bridge" && bt.status === "awaiting_reply" && !bt.runs.some(r => r.state === "awaiting_reply") && bt.runs.some(r => r.state === "queued")
        ? h("button", { type: "button", class: "secondary", "data-run-next": bt.id, text: "Prepare the next package", disabled: nexting.has(bt.id),
            onclick: async ev => {
              const btn = ev.currentTarget;
              if (nexting.has(bt.id)) return;  // C4a
              nexting.add(bt.id); btn.disabled = true;
              try { await api("POST", `${base}/next`, { batch_id: bt.id }); nexting.delete(bt.id); if (live()) load(); }
              catch (e) {
                nexting.delete(bt.id); btn.disabled = false;
                if (!live() || e instanceof StaleNavigation) return;
                const b2 = cur("data-run-next", bt.id); if (b2) b2.disabled = false;
                results.prepend(errorBox(e));
              } } })
        : null;
      return h("div", { "data-batch": bt.id, "data-batch-status": bt.status },
        h("p", { class: "small", text: `${bt.transport} batch · ${bt.status.replace("_", " ")} · ${bt.calls_made} of ${bt.calls_previewed} AI calls made` }),
        h("ol", { class: "list small" }, bt.runs.map(r => runView(bt, r))), next);
    }) : [h("p", { class: "empty", text: "No runs yet." })]));
  }
  transport.addEventListener("change", () => { transport.dataset.set = "1"; invalidate(); });
  load();
  box.append(h("h3", { text: "Specialist runs" }),
    h("p", { class: "small muted", text: "Tick tasks in the order to run them (at most 6). Preview shows dependencies and how many AI calls will be made; nothing runs until you confirm. Results are proposals or labelled advice; you accept them yourself." }),
    picks, h("label", { class: "label", text: "Transport" }), transport, h("div", { class: "actions" }, preview), out, results);
  return box;
}
