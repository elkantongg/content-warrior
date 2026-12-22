// W4-C integrated agency (docs/W4C_ACCEPTANCE.md). Route a request to the responsibilities YOU choose. Suggestions come from
// fixed word rules on your own words (no AI); upstreams are never pre-chosen; nothing is created until "Create tasks".
// The tasks are ordinary Office tasks. Uses app.js helpers (h, api, errorBox, refHref, fmtDate, StaleNavigation).
"use strict";

const UP_STATUS_TEXT = { satisfied: "already in place", in_progress: "has an active task", not_started: "not started", in_request: "in this request" };
const WR_STATUS_TEXT = { waiting_for_you: "waiting for you", changes_requested: "changes requested", blocked: "blocked",
  in_progress: "in progress", open: "open", done: "done", cancelled: "cancelled" };

// CW-PARALLEL-AGENCY-ROUTING-CONTINUITY-01/-02 (docs/AGENCY_ROUTING_CONTINUITY_ACCEPTANCE.md RC1-RC4, RC6-RC10): local helpers for routePanel.
const routeNorm = t => String(t == null ? "" : t).split(/\s+/).filter(Boolean).join(" ");
const routeKey = () => "rk-" + Array.from(crypto.getRandomValues(new Uint8Array(12)), x => x.toString(16).padStart(2, "0")).join("");
const ROUTE_RESP = /^[a-z][a-z_]{0,63}$/;
const ROUTE_TASK = /^ot_[0-9a-f]{16}$/;
const routeStr = x => typeof x === "string";
const routeStrs = a => Array.isArray(a) && a.every(routeStr);
const routeSet = a => [...a].sort().join(",");
function routeSameSource(r, src) {  // RC7/RC8: exact conversation/message identity (null for free text without a conversation)
  const cid = src.conversation_id == null ? null : src.conversation_id, mid = src.message_id == null ? null : src.message_id;
  return r.conversation_id === cid && r.message_id === mid;
}
function routeSuggestOk(s, src, words) {  // RC7: shape and identity of everything that renders, before anything renders
  if (!s || typeof s !== "object" || !routeStr(s.basis) || !routeStr(s.text)) return false;
  if (!routeSameSource(s, src) || routeNorm(s.text) !== routeNorm(words)) return false;
  if (!(s.keyword_used == null || typeof s.keyword_used === "boolean")) return false;
  if (!Array.isArray(s.choosable) || !s.choosable.length) return false;
  const ok = new Set();
  for (const x of s.choosable) {
    if (!x || !routeStr(x.key) || !ROUTE_RESP.test(x.key) || x.key === "final_approval" || !routeStr(x.label) || ok.has(x.key)) return false;
    ok.add(x.key);
  }
  const group = (a, f) => Array.isArray(a) && new Set(a.map(x => x && x.key)).size === a.length &&
    a.every(x => x && ok.has(x.key) && x.key !== "final_approval" && routeStr(x.label) && f(x));
  if (!group(s.suggested, x => routeStrs(x.matched))) return false;
  if (!group(s.upstream, x => Object.prototype.hasOwnProperty.call(UP_STATUS_TEXT, x.status) && routeStrs(x.tasks) &&
      (x.detail == null || routeStr(x.detail)) && (x.more_tasks == null || Number.isInteger(x.more_tasks)))) return false;
  const ai = s.ai_suggested == null ? [] : s.ai_suggested;
  if (!group(ai, x => x.reason == null || routeStr(x.reason)) || (ai.length && !routeStr(s.ai_basis))) return false;
  const ex = s.existing_active_tasks, more = s.existing_active_more == null ? {} : s.existing_active_more;
  if (!ex || typeof ex !== "object" || Array.isArray(ex) || !Object.entries(ex).every(([k, v]) => ok.has(k) && routeStrs(v))) return false;
  if (typeof more !== "object" || Array.isArray(more) || !Object.entries(more).every(([k, v]) => ok.has(k) && Number.isInteger(v))) return false;
  return s.restricted == null || (Array.isArray(s.restricted) && s.restricted.every(x => x && routeStr(x.key) && routeStr(x.why)));
}
function routeCreatedOk(r, body, src, words) {  // RC8: a 2xx counts as success only when it describes this request
  if (!r || typeof r !== "object" || !routeStr(r.id) || !/^wr_[0-9a-f]{16}$/.test(r.id)) return false;
  if (!routeStr(r.text) || routeNorm(r.text) !== routeNorm(words)) return false;
  if (!routeStrs(r.chosen) || routeSet(r.chosen) !== routeSet(body.responsibilities) || new Set(r.chosen).size !== r.chosen.length) return false;
  if (!routeStrs(r.skipped) || routeSet(r.skipped) !== routeSet(body.skip_upstream)) return false;
  if (!(r.replayed == null || r.replayed === true)) return false;
  if (!Array.isArray(r.tasks) || r.tasks.length !== body.responsibilities.length) return false;
  const seen = new Set();
  for (const t of r.tasks) {
    if (!t || !routeStr(t.id) || !ROUTE_TASK.test(t.id) || !body.responsibilities.includes(t.responsibility) || seen.has(t.responsibility)) return false;
    seen.add(t.responsibility);
  }
  const conv = r.conversation;
  if (src.conversation_id == null) return conv === null;
  return !!conv && typeof conv === "object" && conv.id === src.conversation_id &&
    conv.message_id === (src.message_id == null ? null : src.message_id);
}
const ROUTE_UNRESOLVED = new Set(["creating", "unknown"]);

function routePanel(b, p, src0, done, words0) {
  const src = Object.freeze({ ...src0 });  // RC1: the request origin is fixed for the life of this panel
  const words = words0 != null ? words0 : src.text;  // RC7/RC8: the words this panel asked about (a message's own words, or free text)
  const owner = { nav: state.nav, ws: state.wsEpoch };
  const box = h("div", { class: "route-panel notice", "data-testid": "route-panel", "data-route-state": "reading" },
    h("p", { class: "small muted", role: "status", text: "Reading your words…" }));
  let phase = "reading", gen = 0;  // RC10: gen changes on every transition; a control acts only for the generation that rendered it
  const setPhase = x => { phase = x; gen++; box.dataset.routeState = x; };
  // RC1/RC4: this panel acts only while it is attached, its route and workspace are still current and it was not invalidated
  const current = () => box.isConnected && phase !== "stale" && state.nav === owner.nav && state.wsEpoch === owner.ws;
  const closeBtn = () => h("button", { type: "button", class: "secondary", "data-testid": "route-close", text: "Close",
    onclick: () => { if (!ROUTE_UNRESOLVED.has(phase)) box.remove(); } });
  box.cwUnresolved = () => ROUTE_UNRESOLVED.has(phase);
  let staleNote = null, latestWords = null;
  // RC9: the overview words differ from the words this panel asked about (only the overview reports edits)
  const wordsChanged = () => latestWords !== null && routeNorm(latestWords) !== routeNorm(src.text);
  const goStale = (...lead) => {
    setPhase("stale");
    box.replaceChildren(...lead, h("p", { class: "small muted", "data-testid": "route-stale",
      text: "Your words changed, so these responsibilities no longer apply. Your new words are kept; choose “Suggest responsibilities” again." }), closeBtn());
  };
  const dropStaleNote = () => { if (staleNote) { staleNote.remove(); staleNote = null; } };  // words are back to the asked words
  box.cwInvalidate = now => {  // RC1/RC9: the overview words changed after this panel was asked for
    latestWords = now == null ? "" : String(now);
    if (ROUTE_UNRESOLVED.has(phase)) {  // an unresolved create is never discarded by an edit
      if (!staleNote) {
        staleNote = h("p", { class: "small", "data-testid": "route-words-changed",
          text: `Your words changed. The pending request still uses the words you asked about: “${src.text}”. Resolve it first; if your words still differ then, you will be asked for a fresh suggestion.` });
        box.prepend(staleNote);
      }
      return;
    }
    if (phase !== "stale") goStale();
  };
  box.cwNotice = msg => {
    const n = box.querySelector("[data-testid=route-pending-note]") || h("p", { class: "small", "data-testid": "route-pending-note" });
    n.textContent = msg; box.prepend(n);
  };
  api("POST", `/api/brands/${b}/projects/${p}/agency/suggest`, src).then(s => {
    if (!current()) return;  // RC1: a superseded, detached or invalidated panel never renders
    if (!routeSuggestOk(s, src, words)) {
      setPhase("failed");
      box.replaceChildren(h("p", { class: "small", role: "alert", "data-testid": "route-invalid",
        text: "The suggestion could not be read (unexpected response). Nothing was created. Close this and ask again." }), closeBtn());
      return;
    }
    const pick = (x, on, extra) => h("label", { class: "route-pick" },
      h("input", { type: "checkbox", value: x.key, "data-resp": x.key, checked: on }), ` ${x.label}`, extra ? h("span", { class: "small muted", text: extra }) : null);
    const ai = s.ai_suggested || [];  // F2-C K9: AI suggestions, never ticked
    const shown = new Set(s.suggested.map(x => x.key).concat(s.upstream.map(x => x.key), ai.map(x => x.key)));
    const others = s.choosable.filter(x => !shown.has(x.key));
    const result = h("div", { "data-testid": "route-result" });
    const create = h("button", { type: "button", "data-testid": "route-create", text: "Create tasks for the chosen responsibilities" });
    const cancel = h("button", { type: "button", class: "secondary", "data-testid": "route-cancel", text: "Cancel",
      onclick: () => { if (!ROUTE_UNRESOLVED.has(phase)) box.remove(); } });  // RC3: never discards an unresolved create
    // W4-C.1 F1: one retry key per attempt; the same key with the same body returns the same work request (replay)
    let key = routeKey(), attempt = null, uncertain = false, inflight = false;
    const lock = on => {
      box.querySelectorAll("input[data-resp], input[data-skip]").forEach(i => { i.disabled = on; });
      create.disabled = on; cancel.disabled = on;
    };
    const { reply_message_id, ...base } = src;  // confirm is unchanged: only the founder's words and choices are sent
    const url = `/api/brands/${b}/projects/${p}/agency/requests`;
    async function send(retryGen) {
      if (inflight || !current()) return;  // RC3: one request in flight; stale clicks do nothing
      if (retryGen == null) {  // Create: only from a resolved, actionable panel, never over an unresolved attempt
        if (attempt || !(phase === "ready" || phase === "refused")) return;
        const chosen = [...box.querySelectorAll("input[data-resp]:checked")].map(i => i.value);
        const skip = [...box.querySelectorAll("input[data-skip]:checked")].map(i => i.value);
        attempt = Object.freeze({ ...base, responsibilities: Object.freeze(chosen), skip_upstream: Object.freeze(skip), request_key: key });
        uncertain = false;
      } else if (!attempt || phase !== "unknown" || retryGen !== gen) return;  // RC10: retry only from the control of this unknown state
      const body = attempt, replay = uncertain;  // RC6: a replay of an attempt whose outcome is unknown
      inflight = true; lock(true); setPhase("creating");
      const myGen = gen;
      result.replaceChildren(h("p", { class: "small muted", role: "status", "data-testid": "route-creating", text: "Creating tasks…" }));
      let out, err = null;
      try { out = await api("POST", url, body); } catch (e) { err = e; }
      inflight = false;
      if (!current() || attempt !== body || gen !== myGen) return;  // RC4/RC10: another view or state owns the page now (see limits)
      if (!err) {
        if (routeCreatedOk(out, body, src, words)) {
          setPhase("created"); attempt = null; uncertain = false;
          result.replaceChildren(h("p", { class: "small", "data-testid": "route-created", "data-wr": out.id,
            text: out.replayed ? "This request was already recorded; showing it." : "Tasks created." }));
          done(out);
          return;
        }
        return unknown("the reply did not describe this request");
      }
      const refusal = err instanceof ApiError && (err.status === 409 || err.status === 422);  // contract: before commit or rolled back
      if (refusal && !replay) {  // RC6: definitive only for the first send of this attempt
        attempt = null; key = routeKey();
        if (wordsChanged()) {  // RC9: never a fresh key for the old words
          goStale(errorBox(err), h("p", { class: "small muted", "data-testid": "route-refused", text: "Refused. Nothing was created by this attempt." }));
          return;
        }
        setPhase("refused"); lock(false); dropStaleNote();
        result.replaceChildren(errorBox(err), h("p", { class: "small muted", "data-testid": "route-refused",
          text: "Refused. Nothing was created by this attempt. Your choices are kept." }));
        return;
      }
      if (refusal) return unknown(`the retry was refused (${err.status}: ${err.message}). That settles the retry only: the server ` +
        "checks the message and its AI reply before it looks up the retry key, so the original attempt may still have created tasks", true);
      unknown(err instanceof ApiError ? `the server answered ${err.status}` : "no answer was received");
    }
    function unknown(why, replayRefused) {  // RC3/RC6: never claim success or that nothing happened
      uncertain = true; setPhase("unknown"); lock(true);
      const myGen = gen, myAttempt = attempt;
      const mine = () => current() && phase === "unknown" && gen === myGen && attempt === myAttempt && !inflight;  // RC10
      const check = h("button", { type: "button", class: "secondary", "data-testid": "route-check", text: "Check current work requests" });
      const retry = h("button", { type: "button", "data-testid": "route-retry", text: "Retry the same request" });
      const ack = h("input", { type: "checkbox", "data-testid": "route-abandon-ack" });
      const abandon = h("button", { type: "button", class: "secondary", "data-testid": "route-abandon", text: "Abandon this attempt", disabled: true });
      const found = h("div", { class: "small", "data-testid": "route-check-result" });
      let checkSeq = 0;
      ack.addEventListener("change", () => { abandon.disabled = !ack.checked; });
      retry.addEventListener("click", () => { if (mine()) send(myGen); });
      check.addEventListener("click", async () => {
        if (!mine() || check.disabled) return;
        const seq = ++checkSeq;
        const still = () => mine() && seq === checkSeq;  // RC10: a superseded check never changes the panel
        check.disabled = true; found.replaceChildren(h("span", { class: "muted", text: "Checking…" }));
        try {
          const A = await api("GET", `/api/brands/${b}/projects/${p}/agency`);
          if (!still()) return;
          if (!A || !Array.isArray(A.requests)) throw new Error("unexpected response");
          const want = routeSet(myAttempt.responsibilities);
          const hits = A.requests.filter(r => r && routeStrs(r.chosen) && routeSet(r.chosen) === want && routeNorm(r.text) === routeNorm(words) &&
            (src.message_id ? !!r.conversation && r.conversation.id === src.conversation_id && r.conversation.message_id === src.message_id
              : (src.conversation_id ? !!r.conversation && r.conversation.id === src.conversation_id && r.conversation.message_id == null
                : r.conversation == null)));
          found.replaceChildren(h("p", { "data-testid": "route-check-hits", "data-count": String(hits.length), text: hits.length
            ? `${hits.length} recent work request(s) match these words and choices: ${hits.map(r => r.id).join(", ")}. The list does not record request keys, so it cannot prove which one this attempt created.`
            : `No matching request among the ${A.requests.length} most recent${A.truncated ? ` of ${A.requests_total}` : ""}. This does not prove nothing was created.` }),
            h("p", { class: "muted", text: "The outcome stays unknown. Retry uses the same key; if the original request exists and its message can still be routed, the server returns it." }));
        } catch (e) {
          if (e instanceof StaleNavigation || !still()) return;
          found.replaceChildren(h("p", { role: "alert", "data-testid": "route-check-failed", text: `Check failed (${e.message}). The outcome is still unknown.` }));
        } finally { if (still()) check.disabled = false; }
      });
      abandon.addEventListener("click", () => {
        if (!ack.checked || !mine()) return;
        attempt = null; uncertain = false; key = routeKey();
        const warn = h("p", { class: "small muted", "data-testid": "route-abandoned",
          text: "Previous attempt abandoned. It may already have created tasks; creating again may duplicate them." });
        if (wordsChanged()) { goStale(warn); return; }  // RC9: no fresh key for the old words
        setPhase("ready"); lock(false); dropStaleNote();
        result.replaceChildren(warn);
      });
      result.replaceChildren(h("div", { class: "notice", role: "alert", "data-testid": "route-unknown", "data-replay-refused": replayRefused ? "true" : null },
        h("p", { text: `Not confirmed (${why}). Tasks may already have been created. Your choices are locked to this request.` }),
        h("div", { class: "actions" }, check, retry), found,
        h("label", { class: "small" }, ack, " I understand tasks from this attempt may already exist, and creating again may duplicate them."),
        h("div", { class: "actions" }, abandon)));
    }
    create.addEventListener("click", () => send(null));
    setPhase("ready");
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
      h("div", { class: "actions" }, create, cancel), result].filter(x => x));
  }).catch(e => {  // RC1/RC4: a stale error changes nothing; a current one keeps the panel closable (nothing was created)
    if (e instanceof StaleNavigation || !current()) return;
    setPhase("failed");
    box.replaceChildren(errorBox(e), h("p", { class: "small muted", "data-testid": "route-read-failed", text: "Nothing was created." }), closeBtn());
  });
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
    if (!wrap.isConnected || wrap.querySelector("[data-testid=route-panel]")) return;  // RC10: no request from a detached entry; one panel per message
    const i = conv.messages.indexOf(m), nxt = conv.messages[i + 1];  // F2-C K9: the AI reply to this message, if it suggested any
    const rep = nxt && nxt.role === "assistant" && nxt.grounding && nxt.grounding.contract && nxt.grounding.contract.actionable !== false &&
      (nxt.grounding.contract.specialists || []).some(x => x.status === "suggested") ? nxt.id : null;
    const panel = routePanel(b, p, { conversation_id: conv.id, message_id: m.id, ...(rep ? { reply_message_id: rep } : {}) }, () => route(), m.text);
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
  ask.addEventListener("click", () => {  // RC1/RC3: an unresolved create is never replaced by a new suggestion
    if (!ask.isConnected) return;  // RC10: a detached overview entry makes no request
    const cur = slot.querySelector("[data-testid=route-panel]");
    if (cur && cur.cwUnresolved && cur.cwUnresolved()) { cur.cwNotice("Resolve the pending request below before asking again."); return; }
    slot.replaceChildren(routePanel(b, p, { text: text.value }, () => route()));
  });
  text.addEventListener("input", () => {  // RC1: changed words invalidate a panel built from the old words
    const cur = slot.querySelector("[data-testid=route-panel]");
    if (cur && cur.cwInvalidate) cur.cwInvalidate(text.value);
  });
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
const RUN_CODE_TEXT = { approved_upstream: "approved upstream work", founder_records: "your existing records", run_without: "you chose to run without it" };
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
  const picks = tasks.length ? h("div", {}, tasks.map(t => {
    const cb = h("input", { type: "checkbox", value: t.id, "data-run-task": t.id });
    cb.addEventListener("change", () => { const i = order.indexOf(t.id); if (cb.checked && i < 0) order.push(t.id); if (!cb.checked && i >= 0) order.splice(i, 1); out.replaceChildren(); });
    return h("label", { class: "route-pick" }, cb, ` ${t.label} · ${t.status.replace("_", " ")}`);
  })) : h("p", { class: "empty", text: "No tasks to run yet." });
  const preview = h("button", { type: "button", class: "secondary", "data-testid": "runs-preview-btn", text: "Preview runs" });
  async function show() {
    let pv;
    try { pv = await api("POST", `${base}/preview`, { transport: transport.value, task_ids: order }); }
    catch (e) { if (!(e instanceof StaleNavigation)) out.replaceChildren(errorBox(e)); return; }
    const rows = pv.runs.map((r, i) => h("li", { "data-run-row": r.task_id, "data-refused": r.refused ? r.refused.code : "" },
      `${i + 1}. ${r.label} · ${r.kind === "proposal" ? "proposal" : "advice only"} · `,
      h("strong", { text: r.refused ? `refused: ${r.refused.reason}` : "ready" }),
      r.dependencies.length ? h("ul", {}, r.dependencies.map(d => h("li", { "data-dep": d.task_id },
        `depends on ${d.label} (${d.status.replace("_", " ")}): ${d.satisfied_by ? "satisfied by " + RUN_CODE_TEXT[d.satisfied_by] : d.code.replace(/_/g, " ")}`,
        d.satisfied_by ? null : h("button", { type: "button", class: "link small", "data-run-without": d.task_id, text: " Run without it",
          onclick: async () => { try { await api("POST", `/api/brands/${b}/projects/${p}/office/tasks/${r.task_id}/run-without`, { upstream_task_id: d.task_id }); show(); }
            catch (e) { if (!(e instanceof StaleNavigation)) out.append(errorBox(e)); } } })))) : null,
      r.missing_info.length ? h("p", { class: "small muted", text: "Missing information (not a dependency): " + r.missing_info.join(", ") }) : null,
      r.premise_marks.length ? h("p", { class: "small muted", text: "Contains unconfirmed details (placeholders): " + r.premise_marks.map(m => m.detail).join(", ") }) : null));
    // F3-E.1 R6: one key per preview, so a repeated click or a retried request returns the same batch
    const rk = "rk-" + Array.from(crypto.getRandomValues(new Uint8Array(12)), x => x.toString(16).padStart(2, "0")).join("");
    const go = h("button", { type: "button", "data-testid": "runs-confirm", disabled: !pv.eligible,
      text: `Confirm ${pv.runs.length} run${pv.runs.length === 1 ? "" : "s"} (${pv.calls} AI call${pv.calls === 1 ? "" : "s"})` });
    go.addEventListener("click", async () => {
      if (go.disabled) return;
      go.disabled = true;
      try { await api("POST", base, { transport: pv.transport, task_ids: order, preview_digest: pv.digest, expected_calls: pv.calls, request_key: rk }); out.replaceChildren(); load(); }
      catch (e) { if (!(e instanceof StaleNavigation)) { out.append(errorBox(e)); } }
    });
    out.replaceChildren(h("ol", { class: "list small" }, rows), pv.refused ? h("p", { class: "notice small", text: pv.refused.reason }) : null,
      h("p", { class: "small", "data-testid": "runs-calls", "data-calls": String(pv.calls), "data-packages": String(pv.packages), text: pv.note }),
      h("div", { class: "actions" }, go));
  }
  preview.addEventListener("click", () => { if (order.length) show(); else out.replaceChildren(h("p", { class: "small muted", text: "Tick at least one task." })); });
  function runView(bt, r) {
    const parts = [h("strong", { text: `${r.position}. ${r.label}` }), ` · ${r.kind === "proposal" ? "proposal" : "advice"} · `,
      h("span", { "data-run-state": r.state, text: r.state.replace("_", " ") }), r.reason ? ` · ${r.reason}` : ""];
    if (r.proposal) parts.push(" · ", h("a", { href: refHref(b, p, { kind: "proposal", id: r.proposal.id }), "data-run-proposal": r.proposal.id,
      text: `proposal ${r.proposal.status} (review and accept it yourself)` }));
    if (r.advice) parts.push(h("p", { class: "small muted", text: r.advice_label }), h("blockquote", { "data-run-advice": r.id, text: r.advice }),
      (r.text_flags || []).length ? h("p", { class: "small muted", "data-run-flags": r.id, text: flagText(r.text_flags) }) : null);
    if (r.premise_marks.length) parts.push(h("p", { class: "small muted", text: "Placeholders carried: " + r.premise_marks.map(m => m.detail).join(", ") }));
    if (r.package) {
      const paste = h("textarea", { rows: 3, "data-run-paste": r.id, placeholder: "Paste the reply here" });
      const tool = h("input", { type: "text", "data-run-tool": r.id, placeholder: "AI tool or model you used" });
      const imp = h("button", { type: "button", "data-run-import": r.id, text: "Import reply" });
      imp.addEventListener("click", async () => { try { await api("POST", `${base}/import`, { run_id: r.id, text: paste.value, declared_runtime: tool.value }); load(); }
        catch (e) { if (!(e instanceof StaleNavigation)) imp.after(errorBox(e)); } });
      parts.push(h("details", {}, h("summary", { class: "small", text: "Package to copy" }), h("textarea", { rows: 6, readonly: true, "data-run-package": r.id, value: r.package })),
        paste, tool, imp);
    }
    return h("li", { "data-run": r.id }, ...parts);
  }
  async function load() {
    let d;
    try { d = await api("GET", base); } catch (e) { if (!(e instanceof StaleNavigation)) results.replaceChildren(errorBox(e)); return; }
    if (d.runtime_gate.allowed && !transport.dataset.set) { transport.value = "integrated"; } else if (!transport.dataset.set) transport.value = "bridge";
    results.replaceChildren(...(d.batches.length ? d.batches.map(bt => {
      const next = bt.transport === "bridge" && bt.status === "awaiting_reply" && !bt.runs.some(r => r.state === "awaiting_reply") && bt.runs.some(r => r.state === "queued")
        ? h("button", { type: "button", class: "secondary", "data-run-next": bt.id, text: "Prepare the next package",
            onclick: async () => { try { await api("POST", `${base}/next`, { batch_id: bt.id }); load(); } catch (e) { if (!(e instanceof StaleNavigation)) results.prepend(errorBox(e)); } } })
        : null;
      return h("div", { "data-batch": bt.id, "data-batch-status": bt.status },
        h("p", { class: "small", text: `${bt.transport} batch · ${bt.status.replace("_", " ")} · ${bt.calls_made} of ${bt.calls_previewed} AI calls made` }),
        h("ol", { class: "list small" }, bt.runs.map(r => runView(bt, r))), next);
    }) : [h("p", { class: "empty", text: "No runs yet." })]));
  }
  transport.addEventListener("change", () => { transport.dataset.set = "1"; out.replaceChildren(); });
  load();
  box.append(h("h3", { text: "Specialist runs" }),
    h("p", { class: "small muted", text: "Tick tasks in the order to run them (at most 6). Preview shows dependencies and how many AI calls will be made; nothing runs until you confirm. Results are proposals or labelled advice; you accept them yourself." }),
    picks, h("label", { class: "label", text: "Transport" }), transport, h("div", { class: "actions" }, preview), out, results);
  return box;
}
