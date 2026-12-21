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
// Continuity (docs/SPECIALIST_RUN_CONTINUITY_ACCEPTANCE.md C1-C4, K1-K9): only the latest still-current preview can be confirmed,
// with the order and transport it was made for; one confirm/import/next/run-without in flight; an unknown confirm outcome stays
// visible with its key until a successful read-only check allows an explicit same-key retry, or the founder explicitly abandons it;
// unsent bridge replies survive re-renders of this block (memory only).
const RUN_CODE_TEXT = { approved_upstream: "approved upstream work", founder_records: "your existing records", run_without: "you chose to run without it" };
const RUN_PRECOMMIT = "nothing was created or sent";  // K4: cw/runs.py confirm() refusals raised inside the rolled-back transaction
function runUnknown(e) {                 // K4: only a definitive pre-commit refusal is known; everything else may have been applied
  return !(e instanceof ApiError) || e.status !== 409 || !String(e.message || "").includes(RUN_PRECOMMIT);
}
let RUNS_GEN = 0;                        // K6: a newer Specialist runs block supersedes an older one that was never shown
function runShape(d) { return !!d && typeof d.id === "string" && Array.isArray(d.runs); }  // K4/K8: a 2xx without this is unknown
function runsBlock(b, p, A) {
  const base = `/api/brands/${b}/projects/${p}/specialist-runs`;
  const tasks = [], seen = new Set();
  A.requests.forEach(r => r.tasks.forEach(t => { if (!seen.has(t.id)) { seen.add(t.id); tasks.push(t); } }));
  const order = [];  // the founder's click order is the run order
  const box = h("div", { "data-testid": "runs" });
  const out = h("div", { "data-testid": "runs-preview" });
  const cstat = h("div", { "data-testid": "runs-confirm-status" });  // K3: outside the preview, so an input change cannot wipe it
  const note = h("div", { "data-testid": "runs-note" });             // K8: accurate status after a success whose refresh failed
  const results = h("div", { "data-testid": "runs-results" });
  const transport = h("select", { "data-testid": "runs-transport" }, h("option", { value: "integrated", text: "Integrated runtime" }),
    h("option", { value: "bridge", text: "Manual bridge (you paste)" }));
  const nav0 = state.nav, ep0 = state.wsEpoch, gen = ++RUNS_GEN;
  box.dataset.runsGen = String(gen);
  let mounted = false;                    // K6: route/workspace owner, and this block (not a newer one) is the one shown
  const live = () => {
    if (state.nav !== nav0 || state.wsEpoch !== ep0) return false;
    if (box.isConnected) { mounted = true; return true; }
    return !mounted && ![...document.querySelectorAll('[data-testid="runs"]')].some(x => Number(x.dataset.runsGen) > gen);
  };
  const cur = (attr, id) => results.querySelector(`[${attr}="${CSS.escape(id)}"]`);  // the control as currently rendered
  let pvSeq = 0, loadSeq = 0, pending = null, depBusy = false, curGo = null, curPv = null;
  const drafts = new Map();               // C3b: run id -> {text, tool}; this block instance only, never stored
  const importing = new Set(), nexting = new Set();  // C4a: single-flight per run / per batch
  const impUnknown = new Set(), nextUnknown = new Set();  // K8: outcome not known until a successful read-only check
  const boxes = [];
  let tval = transport.value;             // K5: the transport the current inputs were made with
  const frozen = () => !!pending || depBusy;
  function sync() {                       // K3/K5: every input follows the current state, never a stale button
    const f = frozen();
    boxes.forEach(cb => { cb.disabled = f; }); transport.disabled = f; preview.disabled = f;
    if (curGo) curGo.disabled = f || !curPv || !curPv.eligible || curGo.dataset.spent === "1";
    out.querySelectorAll("[data-run-without]").forEach(x => { x.disabled = f; });
  }
  function invalidate() {                 // C1d; K3: never while a confirm is unresolved
    if (pending) return false;
    pvSeq++; curGo = null; curPv = null; out.replaceChildren(); cstat.replaceChildren(); return true;
  }
  const picks = tasks.length ? h("div", {}, tasks.map(t => {
    const cb = h("input", { type: "checkbox", value: t.id, "data-run-task": t.id });
    boxes.push(cb);
    cb.addEventListener("change", () => {
      if (frozen()) { cb.checked = order.includes(t.id); return; }  // K3: a stale control cannot change the inputs
      const i = order.indexOf(t.id); if (cb.checked && i < 0) order.push(t.id); if (!cb.checked && i >= 0) order.splice(i, 1); invalidate();
    });
    return h("label", { class: "route-pick" }, cb, ` ${t.label} · ${t.status.replace("_", " ")}`);
  })) : h("p", { class: "empty", text: "No tasks to run yet." });
  const preview = h("button", { type: "button", class: "secondary", "data-testid": "runs-preview-btn", text: "Preview runs" });
  const sameInputs = snap => transport.value === snap.transport && order.length === snap.task_ids.length && order.every((x, i) => x === snap.task_ids[i]);
  function unknownNotice(msg, checked) {  // K2/K3: the attempt, its key and the only ways forward
    const q = pending;
    const parts = [h("p", { class: "notice small", "data-testid": "runs-unknown", "data-request-key": q.key, text: msg })];
    const check = h("button", { type: "button", class: "secondary", "data-testid": "runs-check", text: checked ? "Check again (read-only)" : "Check results (read-only)" });
    check.addEventListener("click", async () => {
      if (pending !== q || q.phase !== "unknown" || !live()) return;
      q.phase = "checking"; check.disabled = true;
      const ok = await load();            // K2: true only for a successful GET that rendered as the latest, owner still live
      if (pending !== q || !live()) return;
      q.phase = "unknown";
      if (!ok) { unknownNotice("The check did not complete, so the outcome is still unknown. Nothing was retried.", false); return; }
      unknownNotice("Checked. The list shows at most the 20 most recent batches and no request keys, so it cannot prove which batch belongs to this confirm or that none was created. Retrying with the same key returns the existing batch without new AI calls if it was created, runs it now if it was not and the preview is still current, or is refused if stale.", true);
    });
    const acts = [check];
    if (checked) {
      const retry = h("button", { type: "button", "data-testid": "runs-retry", text: "Retry with the same request key" });
      retry.addEventListener("click", () => { if (pending === q && q.phase === "unknown") { retry.disabled = true; send(q); } });
      acts.push(retry);
    }
    const ack = h("input", { type: "checkbox", "data-testid": "runs-abandon-ack" });
    const quit = h("button", { type: "button", class: "link small", "data-testid": "runs-abandon", text: "Abandon this attempt", disabled: true });
    ack.addEventListener("change", () => { quit.disabled = !ack.checked; });
    quit.addEventListener("click", () => {  // K3: explicit, acknowledged; the earlier work may still exist
      if (!ack.checked || pending !== q || q.phase !== "unknown") return;
      pending = null; sync(); invalidate();
      cstat.replaceChildren(h("p", { class: "small muted", "data-testid": "runs-abandoned", text: "Attempt abandoned. The earlier confirm may still have created a batch; a new confirm may run these tasks again." }));
    });
    cstat.replaceChildren(...parts, h("div", { class: "actions" }, ...acts),
      h("label", { class: "small" }, ack, " I understand the earlier confirm may have run, and a new confirm may run the tasks again."), quit);
  }
  async function send(q) {                // the only path that posts a batch; always the same body and key for this preview (K1)
    if (!live() || (pending && pending !== q)) return;
    pending = q; q.phase = "sending"; q.tok = {}; const tok = q.tok;
    if (q.go) q.go.disabled = true; sync(); note.replaceChildren();
    let d, err = null;
    try { d = await api("POST", base, q.body); } catch (e) { err = e; }
    if (pending !== q || q.tok !== tok) return;  // K1: settles only its own attempt
    if (err instanceof StaleNavigation || !live()) return;  // K6: another view owns the page; the server stays authoritative
    if (!err && runShape(d)) {
      pending = null; sync(); invalidate();  // C2d (also covers a replayed batch)
      const msg = `Confirmed: batch ${d.id}${d.replayed ? " (returned by the same request key; no new AI calls)" : ""}.`;
      cstat.replaceChildren(h("p", { class: "small", "data-testid": "runs-confirmed", text: msg }));
      if (!(await load())) refreshNote(msg);
      return;
    }
    if (err && !runUnknown(err)) {          // K4: definitive pre-commit refusal; the preview is spent
      pending = null; if (q.go) q.go.dataset.spent = "1"; sync();
      cstat.replaceChildren(errorBox(err), h("p", { class: "small muted", text: "Nothing was created. Preview again for a new attempt." }));
      return;
    }
    q.phase = "unknown"; sync();
    const why = err ? (err.message || "network error") : "the answer was not in the expected form";
    unknownNotice(`The confirm did not get a clear answer (${why}). The batch may or may not have been created, so AI calls or packages may or may not exist. Nothing was retried.`, false);
  }
  function refreshNote(msg) {             // K8: the action succeeded; only the read-only refresh failed
    if (!live()) return;
    const again = h("button", { type: "button", class: "secondary", "data-testid": "runs-refresh", text: "Refresh results (read-only)" });
    again.addEventListener("click", async () => { again.disabled = true; if (await load()) note.replaceChildren(); else again.disabled = false; });
    note.replaceChildren(h("p", { class: "notice small", "data-testid": "runs-refresh-failed", text: `${msg} Refreshing the results failed, so the list below may be out of date. Nothing was repeated.` }), again);
  }
  async function show() {
    if (frozen() || !live()) return;
    const seq = ++pvSeq, snap = { transport: transport.value, task_ids: order.slice() };  // C1a
    const mine = () => seq === pvSeq && live() && sameInputs(snap);  // K6: the actual inputs, not only the sequence
    let pv;
    try { pv = await api("POST", `${base}/preview`, snap); }
    catch (e) { if (mine() && !pending && !(e instanceof StaleNavigation)) out.replaceChildren(errorBox(e)); return; }
    if (!mine() || pending) return;       // C1b: a newer preview, an input change or an unresolved confirm owns the panel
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
          onclick: async () => {
            if (frozen() || !mine()) return;  // K5: one run-without at a time, never during a confirm
            depBusy = true; sync();
            let err = null;
            try { await api("POST", `/api/brands/${b}/projects/${p}/office/tasks/${r.task_id}/run-without`, { upstream_task_id: d.task_id }); }
            catch (e) { err = e; }
            depBusy = false; sync();
            if (!live() || err instanceof StaleNavigation) return;
            if (err) { if (mine()) out.append(errorBox(err)); return; }
            if (mine()) show(); else invalidate();  // the old digest no longer matches the dependencies
          } })))) : null,
      r.missing_info.length ? h("p", { class: "small muted", text: "Missing information (not a dependency): " + r.missing_info.join(", ") }) : null,
      r.premise_marks.length ? h("p", { class: "small muted", text: "Contains unconfirmed details (placeholders): " + r.premise_marks.map(m => m.detail).join(", ") }) : null));
    // F3-E.1 R6: one key per preview, so a repeated click or an explicit retry returns the same batch
    const rk = "rk-" + Array.from(crypto.getRandomValues(new Uint8Array(12)), x => x.toString(16).padStart(2, "0")).join("");
    const body = Object.freeze({ transport: pv.transport, task_ids: Object.freeze(snap.task_ids.slice()), preview_digest: pv.digest, expected_calls: pv.calls, request_key: rk });  // C1c, K1
    const go = h("button", { type: "button", "data-testid": "runs-confirm", disabled: !pv.eligible,
      text: `Confirm ${pv.runs.length} run${pv.runs.length === 1 ? "" : "s"} (${pv.calls} AI call${pv.calls === 1 ? "" : "s"})` });
    const q = { body, key: rk, phase: null, go };
    go.addEventListener("click", () => { if (!go.disabled && !frozen() && mine() && go.dataset.spent !== "1") send(q); });
    curGo = go; curPv = pv; cstat.replaceChildren();
    out.replaceChildren(h("ol", { class: "list small" }, rows), pv.refused ? h("p", { class: "notice small", text: pv.refused.reason }) : null,
      h("p", { class: "small", "data-testid": "runs-calls", "data-calls": String(pv.calls), "data-packages": String(pv.packages), text: pv.note }),
      h("div", { class: "actions" }, go));
    sync();
  }
  preview.addEventListener("click", () => { if (frozen() || !live()) return; if (order.length) show(); else { invalidate(); out.replaceChildren(h("p", { class: "small muted", text: "Tick at least one task." })); } });
  function checkBtn(attr, id) {           // K8: a read-only check for an unknown import / next outcome
    const c = h("button", { type: "button", class: "secondary small", [attr]: id, text: "Check current results (read-only)" });
    c.addEventListener("click", async () => { c.disabled = true; if (!(await load()) && c.isConnected) c.disabled = false; });
    return c;
  }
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
      const held = importing.has(r.id) || impUnknown.has(r.id);  // K7: the submitted fields stay as sent until the outcome is known
      const paste = h("textarea", { rows: 3, "data-run-paste": r.id, placeholder: "Paste the reply here", value: dr.text });
      const tool = h("input", { type: "text", "data-run-tool": r.id, placeholder: "AI tool or model you used", value: dr.tool });
      paste.readOnly = held; tool.readOnly = held;
      const keep = () => { if (importing.has(r.id) || impUnknown.has(r.id)) return; if (paste.value || tool.value) drafts.set(r.id, { text: paste.value, tool: tool.value }); else drafts.delete(r.id); };
      paste.addEventListener("input", keep); tool.addEventListener("input", keep);
      const err = h("div", { "data-run-import-error": r.id },
        impUnknown.has(r.id) ? [h("p", { class: "notice small", text: "The import did not get a clear answer; the reply may or may not have been stored. Check current results; nothing was retried." }), checkBtn("data-run-import-check", r.id)] : null);
      const imp = h("button", { type: "button", "data-run-import": r.id, text: "Import reply", disabled: held });
      imp.addEventListener("click", async () => {
        if (importing.has(r.id) || impUnknown.has(r.id) || !live()) return;  // C4a, K8
        const sent = { text: paste.value, tool: tool.value };
        if (sent.text || sent.tool) drafts.set(r.id, sent);
        importing.add(r.id); imp.disabled = true; paste.readOnly = true; tool.readOnly = true; err.replaceChildren();
        let d, e = null;
        try { d = await api("POST", `${base}/import`, { run_id: r.id, text: sent.text, declared_runtime: sent.tool }); } catch (x) { e = x; }
        importing.delete(r.id);
        if (!live() || e instanceof StaleNavigation) return;
        const b2 = () => cur("data-run-import", r.id), e2 = () => cur("data-run-import-error", r.id);
        const unfreeze = () => { const x = b2(); if (x) x.disabled = false; ["data-run-paste", "data-run-tool"].forEach(a => { const f = cur(a, r.id); if (f) f.readOnly = false; }); };
        if (!e && runShape(d)) {          // K8: stored and valid; an imported reply is never kept as a draft (C3c)
          drafts.delete(r.id);
          if (!(await load())) refreshNote(`The reply for run ${r.id} was imported.`);
          return;
        }
        if (e instanceof ApiError && e.status === 409 && /stored as invalid/.test(e.message || "")) {  // K8: stored, but invalid
          drafts.delete(r.id);
          const ok = await load();
          note.replaceChildren(errorBox(e), h("p", { class: "small muted", "data-testid": "runs-import-invalid", text: `The reply for run ${r.id} was stored as invalid; it is not a draft any more.${ok ? "" : " Refreshing the results failed."}` }));
          return;
        }
        if (e instanceof ApiError && e.status >= 400 && e.status < 500) {  // K8: refused inside a rolled-back transaction; draft kept
          unfreeze(); const x = e2(); if (x) x.replaceChildren(errorBox(e)); return;
        }
        impUnknown.add(r.id);             // K8: network, 5xx or malformed answer: unknown until a successful check lists the run
        const x = e2(); if (x) x.replaceChildren(h("p", { class: "notice small", text: `The import did not get a clear answer (${e ? e.message || "network error" : "unexpected answer"}); the reply may or may not have been stored. Check current results; nothing was retried.` }), checkBtn("data-run-import-check", r.id));
      });
      parts.push(h("details", {}, h("summary", { class: "small", text: "Package to copy" }), h("textarea", { rows: 6, readonly: true, "data-run-package": r.id, value: r.package })),
        paste, tool, imp, err);
    }
    return h("li", { "data-run": r.id }, ...parts);
  }
  async function load() {                 // resolves true only when this GET succeeded and rendered as the latest (K2)
    if (!live()) return false;
    const seq = ++loadSeq;
    let d;
    try { d = await api("GET", base); }
    catch (e) { if (seq === loadSeq && live() && !(e instanceof StaleNavigation)) results.replaceChildren(errorBox(e)); return false; }
    if (seq !== loadSeq || !live() || !d || !Array.isArray(d.batches)) return false;  // C3a: a newer load owns the results
    if (!transport.dataset.set && !frozen()) {  // K5: the default never moves under an unresolved confirm or a pending run-without
      const want = d.runtime_gate && d.runtime_gate.allowed ? "integrated" : "bridge";
      if (transport.value !== want) { transport.value = tval = want; invalidate(); }  // C1d
    }
    const listed = new Map();
    d.batches.forEach(bt => bt.runs.forEach(r => listed.set(r.id, r)));
    [...drafts.keys()].forEach(id => {    // K7: only a run positively listed without a package loses its draft
      const r = listed.get(id); if (r && !r.package && !importing.has(id)) drafts.delete(id);
    });
    [...impUnknown].forEach(id => { if (listed.has(id)) { impUnknown.delete(id); if (!listed.get(id).package) drafts.delete(id); } });
    [...nextUnknown].forEach(id => { if (d.batches.some(bt => bt.id === id)) nextUnknown.delete(id); });
    results.replaceChildren(...(d.batches.length ? d.batches.map(bt => {
      const next = bt.transport === "bridge" && bt.status === "awaiting_reply" && !bt.runs.some(r => r.state === "awaiting_reply") && bt.runs.some(r => r.state === "queued")
        ? h("button", { type: "button", class: "secondary", "data-run-next": bt.id, text: "Prepare the next package", disabled: nexting.has(bt.id) || nextUnknown.has(bt.id),
            onclick: async ev => {
              const btn = ev.currentTarget;
              if (nexting.has(bt.id) || nextUnknown.has(bt.id) || !live()) return;  // C4a, K8
              nexting.add(bt.id); btn.disabled = true;
              let r2, e = null;
              try { r2 = await api("POST", `${base}/next`, { batch_id: bt.id }); } catch (x) { e = x; }
              nexting.delete(bt.id);
              if (!live() || e instanceof StaleNavigation) return;
              if (!e && runShape(r2)) { if (!(await load())) refreshNote(`The next package for batch ${bt.id} was prepared.`); return; }
              if (e instanceof ApiError && e.status >= 400 && e.status < 500) {  // refused inside a rolled-back transaction
                const b2 = cur("data-run-next", bt.id); if (b2) b2.disabled = false;
                note.replaceChildren(errorBox(e)); return;
              }
              nextUnknown.add(bt.id);
              note.replaceChildren(h("p", { class: "notice small", "data-testid": "runs-next-unknown", text: `Preparing the next package did not get a clear answer (${e ? e.message || "network error" : "unexpected answer"}); it may or may not have been prepared. Check current results; nothing was retried.` }),
                checkBtn("data-run-next-check", bt.id));
            } })
        : null;
      return h("div", { "data-batch": bt.id, "data-batch-status": bt.status },
        h("p", { class: "small", text: `${bt.transport} batch · ${bt.status.replace("_", " ")} · ${bt.calls_made} of ${bt.calls_previewed} AI calls made` }),
        h("ol", { class: "list small" }, bt.runs.map(r => runView(bt, r))), next);
    }) : [h("p", { class: "empty", text: "No runs yet." })]));
    return true;
  }
  transport.addEventListener("change", () => {
    if (frozen()) { transport.value = tval; return; }  // K3/K5: a stale control cannot change the inputs
    tval = transport.value; transport.dataset.set = "1"; invalidate();
  });
  load();
  box.append(h("h3", { text: "Specialist runs" }),
    h("p", { class: "small muted", text: "Tick tasks in the order to run them (at most 6). Preview shows dependencies and how many AI calls will be made; nothing runs until you confirm. Results are proposals or labelled advice; you accept them yourself." }),
    picks, h("label", { class: "label", text: "Transport" }), transport, h("div", { class: "actions" }, preview), out, cstat, note, results);
  return box;
}
