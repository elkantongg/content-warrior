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
    h("h3", { text: "New work request" }), h("label", { class: "label", for: "wr-text", text: "Request" }), text, h("div", { class: "actions" }, ask), slot);
}
