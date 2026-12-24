"use strict";
// W1f: Creative Partner conversations, per workspace (optional project). docs/VIDEO_REQUIREMENTS.md CP1–CP10.
// Messages are stored server-side; replies come only from a runtime the founder authorised. A test fixture is
// labelled as such and is never presented as AI.

// ---------- W1f-C (C11): safe Markdown for AI replies ----------
// Model output is untrusted. This renderer builds DOM nodes with text content only (never innerHTML), creates only
// the elements listed here with fixed attribute names, and keeps links only when their protocol is http(s) or mailto.
// Raw HTML is shown as text; the one exception is a literal <br>, which becomes a line break.
function safeHref(u) {
  const t = String(u || "").trim();
  if (!/^(https?:\/\/|mailto:)/i.test(t)) return null;
  try { const x = new URL(t); return ["http:", "https:", "mailto:"].includes(x.protocol) ? x.href : null; } catch (e) { return null; }
}
const MD_INLINE = /(`+)([\s\S]*?[^`])\1(?!`)|\*\*([\s\S]+?)\*\*|__([\s\S]+?)__|\*(?!\s)([\s\S]+?)\*|(?<![\w])_(?!\s)([\s\S]+?)_(?![\w])|\[([^\]\n]+)\]\(([^)\s]+)\)|<br\s*\/?>/i;
function mdInline(text, depth = 0) {
  const out = [];
  let s = String(text);
  while (s) {
    const m = depth > 6 ? null : MD_INLINE.exec(s);
    if (!m) { out.push(s); break; }
    if (m.index) out.push(s.slice(0, m.index));
    if (m[2] !== undefined) out.push(h("code", { text: m[2] }));
    else if (m[3] !== undefined || m[4] !== undefined) out.push(h("strong", {}, mdInline(m[3] ?? m[4], depth + 1)));
    else if (m[5] !== undefined || m[6] !== undefined) out.push(h("em", {}, mdInline(m[5] ?? m[6], depth + 1)));
    else if (m[7] !== undefined) {
      const href = safeHref(m[8]);
      out.push(href ? h("a", { href, rel: "noopener noreferrer", target: "_blank" }, mdInline(m[7], depth + 1))
        : `${m[7]} (${m[8]})`);
    } else out.push(h("br"));
    s = s.slice(m.index + m[0].length);
  }
  return out;
}
const MD_LIST = /^(\s*)([-*+•]|\d{1,3}[.)])\s+(.*)$/;
const MD_TSEP = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/;
function mdCells(line) { let t = line.trim(); if (t.startsWith("|")) t = t.slice(1); if (t.endsWith("|")) t = t.slice(0, -1); return t.split("|").map(c => c.trim()); }
function mdList(lines, i, indent) {
  const ordered = /\d/.test(MD_LIST.exec(lines[i])[2]);
  const list = h(ordered ? "ol" : "ul", {});
  let li = null;
  while (i < lines.length) {
    const m = MD_LIST.exec(lines[i]);
    if (m && m[1].length < indent) break;
    if (m && m[1].length > indent + 1 && li) { const [sub, j] = mdList(lines, i, m[1].length); li.append(sub); i = j; continue; }
    if (m && /\d/.test(m[2]) !== ordered) break;  // a list of the other kind starts
    if (m) { li = h("li", {}, mdInline(m[3])); list.append(li); i++; continue; }
    if (li && lines[i].trim() && /^\s{2,}/.test(lines[i])) { li.append(h("br"), ...mdInline(lines[i].trim())); i++; continue; }
    break;
  }
  return [list, i];
}
function markdown(text) {
  const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
  const root = h("div", { class: "prose md", "data-md": "1" });
  let i = 0, para = [];
  const flush = () => { if (para.length) { const p = h("p", {}); para.forEach((l, k) => { if (k) p.append(h("br")); p.append(...mdInline(l)); }); root.append(p); para = []; } };
  while (i < lines.length) {
    const line = lines[i];
    const fence = /^\s*(```|~~~)/.exec(line);
    if (fence) {
      flush(); const body = []; i++;
      while (i < lines.length && !lines[i].trim().startsWith(fence[1])) body.push(lines[i++]);
      i++; root.append(h("pre", { class: "md-code" }, h("code", { text: body.join("\n") }))); continue;
    }
    if (!line.trim()) { flush(); i++; continue; }
    const hd = /^\s*(#{1,6})\s+(.*?)\s*#*\s*$/.exec(line);
    if (hd) { flush(); root.append(h(["h4", "h4", "h5", "h6", "h6", "h6"][hd[1].length - 1], { class: "md-h" }, mdInline(hd[2]))); i++; continue; }
    if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { flush(); root.append(h("hr")); i++; continue; }
    if (line.includes("|") && i + 1 < lines.length && MD_TSEP.test(lines[i + 1])) {
      flush();
      const head = mdCells(line); i += 2;
      const rows = [];
      while (i < lines.length && lines[i].includes("|") && lines[i].trim()) rows.push(mdCells(lines[i++]));
      root.append(h("div", { class: "table-wrap" }, h("table", { class: "md-table" },
        h("thead", {}, h("tr", {}, head.map(c => h("th", {}, mdInline(c))))),
        h("tbody", {}, rows.map(r => h("tr", {}, head.map((_, k) => h("td", {}, mdInline(r[k] || "")))))))));
      continue;
    }
    if (/^\s*>\s?/.test(line)) {
      flush(); const q = [];
      while (i < lines.length && /^\s*>\s?/.test(lines[i])) q.push(lines[i++].replace(/^\s*>\s?/, ""));
      root.append(h("blockquote", {}, [...markdown(q.join("\n")).childNodes])); continue;
    }
    if (MD_LIST.test(line)) { flush(); const [l, j] = mdList(lines, i, MD_LIST.exec(line)[1].length); root.append(l); i = j; continue; }
    para.push(line.trim()); i++;
  }
  flush();
  return root;
}

// ---------- W1f-D (N5): narrow-scope choice ----------
// A narrow-reading request is never sent task-wide silently (the server refuses it, N2). The confirmed scope is the
// primary action. Whole-task sending is secondary, says what it allows, and needs an explicit acknowledgement; the
// server records that choice on the request and warns on the proposal review (N3).
function scopeChoice(pv, on) {
  const ack = h("input", { type: "checkbox", "data-testid": "scope-widen-ack", id: `scope-widen-ack-${Date.now()}` });
  const wide = h("button", { type: "button", class: "secondary", "data-testid": "scope-send-unscoped", disabled: true,
    text: "Send as a whole-task request", onclick: () => { if (ack.checked) on.widen(); } });
  ack.addEventListener("change", () => { wide.disabled = !ack.checked; });
  const widen = h("div", { class: "small", "data-testid": "scope-widen" },
    h("label", { for: ack.id }, ack, " I understand that a whole-task request lets the AI propose changes to any unlocked item in this task, not only what I named."),
    h("div", { class: "actions" }, wide));
  const cancel = h("button", { type: "button", class: "secondary", text: "Cancel", onclick: on.cancel });
  if (pv.scope) return h("div", { class: "notice", "data-testid": "scope-confirm", role: "group", "aria-label": "Confirm the narrow scope" },
    h("p", {}, h("strong", { text: "Interpreted scope: " }), h("span", { "data-testid": "scope-text", text: pv.description })),
    h("p", { class: "small muted", text: "If you confirm, Content Warrior refuses any proposed change outside this scope." }),
    h("div", { class: "actions" }, h("button", { type: "button", "data-testid": "scope-send", text: "Confirm scope and send", onclick: on.scope }), cancel),
    widen);
  return h("div", { class: "notice warn", "data-testid": "scope-ambiguous", role: "group" },
    h("p", {}, h("strong", { text: "Your request sounds narrow, but its scope could not be read with certainty: " }), pv.ambiguous.join("; "), "."),
    h("p", { class: "small muted", text: "Reword it to name the item and what to change (for example “change scene 2's duration to 4 seconds”)." }),
    h("div", { class: "actions" }, h("button", { type: "button", "data-testid": "scope-reword", text: "Reword", onclick: on.reword }), cancel),
    widen);
}

function runtimeBox(R) {
  const lim = R.limits || {};
  return h("div", { class: "runtime", "data-testid": "conv-runtime", "data-mode": R.mode },
    h("p", {}, h("strong", { text: R.label }), R.mode === "test_fixture" ? h("span", { class: "prov prov-rule", text: " test fixture · not AI" }) : null),
    h("p", { class: "small", text: R.detail }),
    h("p", { class: "small muted", "data-testid": "conv-limits",
      text: `Limits: ${lim.timeout_s} s per reply, ${lim.max_output_tokens} output tokens, ${lim.retries} retries, ${lim.daily_request_cap} AI requests per day. Cost: ${R.cost} Data: ${R.data}` }),
    eligibilityLine(R.eligibility),
    R.problem ? h("p", { class: "error small", text: R.problem }) : null);
}

// F3-I: what the recorded decisions allow this runtime to do (fixed rules; nothing is ever switched to another runtime)
function eligibilityLine(E) {
  if (!E) return null;
  const no = k => E.routes[k].allowed ? null : E.routes[k].reason.replace(/; nothing was sent$/, "");
  const talk = no("conversation"), work = no("proposal");
  return h("p", { class: "small", "data-testid": "runtime-eligibility", "data-state": E.state, "data-qualification": E.qualification },
    h("strong", { text: `Status: ${E.text}. ` }),
    E.availability.state === "unavailable" && E.availability.detail ? `Last problem: ${E.availability.detail}. ` : "",
    E.state === "unconfigured" ? "" : `Discussion: ${talk ? `off (${talk})` : "allowed, unverified"}. Proposals and specialist runs: ${work ? `off (${work})` : "allowed"}.`);
}

// F3-I T3: the application's own records, read when the page loads. Never taken from a reply.
function recordsPanel(R) {
  if (!R) return null;
  return h("section", { class: "notice", "data-testid": "records-now" }, h("p", {}, h("strong", { text: "What your records say now" })),
    h("ul", { class: "small" }, R.plans.length ? R.plans.map(x => h("li", { "data-plan-status": x.status, "data-locked": String(x.locked_items),
      text: `Plan ${x.number}: ${x.status}, revision ${x.revision}, ${x.locked_items} of ${x.items} items locked` })) : h("li", { text: "No draft or approved plan." }),
      R.state_of_play.map(x => h("li", { text: x }))),
    h("p", { class: "small muted", text: R.note }));
}

// F3-I T1/T2: what stands behind each sentence. Nothing here says a sentence is true.
function statementsBlock(m) {
  const S = m.statements;
  if (!S || !S.total) return null;
  const n = S.reply.undeclared;
  return h("details", { "data-testid": "msg-statements", "data-total": String(S.total), "data-undeclared": String(S.counts.undeclared) },
    h("summary", { class: "small", text: n ? `AI text, not verified: ${n} of ${S.reply.total} sentences do not say what they rest on` : "AI text, not verified: what each sentence rests on" }),
    h("p", { class: "small muted", text: S.note }),
    h("ul", { class: "small" }, S.units.map(u => h("li", { "data-origin": u.origin, "data-part": u.part }, u.text, h("span", { class: "muted", text: ` · ${S.labels[u.origin]}` })))));
}
function flagText(fl) { return `${fl.length} detail${fl.length === 1 ? "" : "s"} to check (fixed rules; a flag is not a verdict): ${fl.slice(0, 5).map(f => `“${f.specific}” — ${f.label}`).join("; ")}`; }
function deliverablesBlock(m) {
  const c = m.grounding && m.grounding.contract;
  if (!c || c.status !== "valid" || !(c.deliverables || []).length || (m.hold && m.hold.state === "discarded")) return null;
  const checks = Object.fromEntries((m.grounding.deliverable_checks || []).map(x => [x.id, x.flags]));
  return h("div", { "data-testid": "msg-deliverables" }, c.deliverables.map(d => h("article", { class: "notice", "data-deliverable": d.id },
    h("p", {}, h("strong", { text: d.title }), h("span", { class: "small muted", text: " · AI draft, not approved, not saved to any record" })),
    markdown(d.text), (checks[d.id] || []).length ? h("p", { class: "small muted", "data-testid": "deliverable-flags", text: flagText(checks[d.id]) }) : null)));
}

const HELP_LABELS = { discuss: "discuss it with you", options: "give you options", draft: "draft it", decide_for_me: "decide for you",
  revise_mine: "revise your own material", execute: "do it now" };
const IX_LABELS = { explore: "exploring a direction with you", collaborate: "thinking it through together", execute: "doing it directly",
  revise: "a targeted revision", advise: "specialist advice", general: "a direct answer" };
function messageItem(m, b, conv) {
  const who = m.role === "user" ? "You" : (m.runtime && m.runtime.mode === "test_fixture" ? "Test fixture (not AI)"
    : m.runtime && m.runtime.provider === "manual_bridge" ? `Creative partner · your own AI chat via the bridge · ${m.runtime.model} (declared, not verified)`
    : `Creative partner · ${m.runtime ? `${m.runtime.provider} · ${m.runtime.model}` : ""}`);
  const li = h("li", { class: `msg msg-${m.role}`, "data-role": m.role, "data-status": m.status, "data-assistance": m.assistance, "data-message": m.id, "data-at": m.created_at },
    h("p", { class: "small muted" }, h("strong", { text: who }), ` · ${fmtDate(m.created_at)} · ${m.assistance === "propose" ? `proposal request (${(m.task || "").replace("_", " ")})` : "discussion"}`),
    m.reply_state === "not_json" ? h("p", { class: "small notice warn", "data-testid": "msg-unchecked",
      text: "Unchecked reply: the format was not followed; claims and capabilities were not checked." }) : null,
    !m.text ? null : UNREADABLE.includes(m.reply_state) ? unreadableBox(b, conv, m)
      : m.role === "assistant" && m.assistance === "propose"
      ? h("details", {}, h("summary", { class: "small", text: "Raw structured reply (validated below)" }), h("pre", { class: "small raw", text: m.text }))
      : m.role === "assistant" ? markdown(m.text) : h("div", { class: "prose", text: m.text }));
  const dblock = m.role === "assistant" && m.status === "ok" ? deliverablesBlock(m) : null;  // F3-I T4
  if (dblock) li.append(dblock);
  if (m.hold) li.append(holdBox(b, conv, m));  // F3-C: premise hold, founder resolution only
  for (const pv of (m.grounding && m.grounding.premise_provenance) || [])  // F3-C.1 Q4: why a detail was not held (display only)
    li.append(h("p", { class: "small muted", "data-testid": "msg-provenance", "data-provenance": pv.provenance,
      text: pv.provenance === "user_stated_details" ? `Details you gave in this message (this message only; not a recorded fact): “${pv.phrase}”`
        : `From your recorded ${pv.provenance === "founder_record_reference" ? "plan field" : "script/plan text"} (founder-entered; not a verified brand fact, not approved for publication): “${pv.phrase}”` }));
  if (m.status === "not_sent") li.append(h("p", { class: "small notice warn", "data-testid": "msg-not-sent", text: !m.error || m.error.startsWith("No AI runtime") ? "Saved, not sent: no AI runtime is authorised." : `Saved, not sent: ${m.error}.` }));
  if (m.status === "failed") li.append(h("p", { class: "error small", role: "alert", text: `No reply: ${m.error}` }));
  if (m.role === "assistant" && m.assistance === "discuss" && m.status === "ok")
    li.append(h("p", { class: "small muted", text: "Discussion only: nothing in this reply changes any record." }));
  const hv = m.help;  // F3-D S8: the checked semantic reading governs; fixed word rules only when no valid contract does
  if (hv && hv.source === "semantic") li.append(h("p", { class: "small muted", "data-testid": "msg-interaction", "data-source": "semantic", "data-level": hv.level || "",
    text: `Help level: ${HELP_LABELS[hv.level] || hv.level} (the AI's reading of your words, checked by fixed rules). Say so in your own words if you want a different kind of help.` }));
  else if (hv && hv.source === "none") li.append(h("p", { class: "small muted", "data-testid": "msg-interaction", "data-source": "none", text: "Help level: not declared by this reply (older contract format)." }));
  else if (hv && hv.source === "keyword") li.append(h("p", { class: "small muted", "data-testid": "msg-interaction", "data-source": "keyword", "data-behaviour": hv.level,
    text: `Help read as: ${IX_LABELS[hv.level] || hv.level}${hv.carried ? " (continuing from earlier)" : ""}. Read by fixed word rules (no checked AI reading for this reply). Say so in your own words if you want a different kind of help.` }));
  const sblock = statementsBlock(m);  // F3-I T1
  if (sblock) li.append(sblock);
  const gline = groundingLine(m);  // F2-B R8: fixed-rule grounding check, shown, never blocking
  if (gline) li.append(gline);
  const cblock = contractBlock(m);  // F2-C K11: the declared contract and its fixed-rule check
  if (cblock) li.append(cblock);
  const offers = offersBlock(b, conv, m);  // F3-D S11/S10: offers and founder-triggered context (nothing is created without a click)
  if (offers) li.append(offers);
  const routing = messageRouting(b, m, conv);  // W4-C (agency.js): route a founder message to chosen responsibilities
  if (routing) li.append(routing);
  if (m.proposal_id && conv.project_id) {
    const slot = h("div", { "data-testid": "conv-proposal" });
    proposalView(b, conv.project_id, `/api/brands/${b}/projects/${conv.project_id}/proposals`, m.proposal_id)
      .then(v => slot.replaceChildren(v)).catch(e => { if (!(e instanceof StaleNavigation)) slot.replaceChildren(errorBox(e)); });
    li.append(slot);
  }
  return li;
}

// ---------- F3-C: premise holds (founder resolution only) and unreadable replies (never shown as conversation) ----------
const UNREADABLE = ["invalid_schema", "envelope_broken"];
const HOLD_TEXT = { held: "Held", placeholder: "Placeholder", discarded: "Discarded", clear: "Confirmed" };
function holdBox(b, conv, m) {
  const hv = m.hold;
  const box = h("div", { class: `notice${hv.state === "held" ? " warn" : ""}`, "data-testid": "msg-hold", "data-hold": hv.state });
  const open = hv.premises.filter(p => p.state !== "clear");
  box.append(h("p", { class: "small" }, h("strong", { text: `${HOLD_TEXT[hv.state]}: ` }),
    hv.state === "held" ? `this reply depends on details your records do not describe (${open.map(p => `“${p.phrase}”`).join(", ")}). It is not approved and cannot be used for proposals, routing, editing requests or work packages until you act.`
    : hv.state === "placeholder" ? `contains unconfirmed details kept as placeholders (${open.map(p => `“${p.phrase}”`).join(", ")}). Usable as a draft; final approval and delivery stay refused until they are confirmed.`
    : hv.state === "discarded" ? "you discarded this reply; it is never used again." : "the details it depended on are confirmed."));
  if (!hv.whole_reply && hv.deliverables.length) box.append(h("p", { class: "small muted", "data-testid": "hold-deliverables",
    text: `Held deliverables: ${hv.deliverables.map(d => `${d.id} ${d.title}${d.depends_on.length ? ` (declares ${d.depends_on.join(", ")})` : ""}`).join("; ")}` }));
  if ((hv.flags || []).length) box.append(h("p", { class: "small muted", text: "Flags: " + hv.flags.map(f => `${f.type.replace(/_/g, " ")} ${f.deliverable}/${f.premise}`).join("; ") }));
  const res = h("div", {});
  const act = async (method, url, body) => {
    try { await api(method, url, body); route(); } catch (e) { if (!(e instanceof StaleNavigation)) res.replaceChildren(errorBox(e)); }
  };
  const ul = h("ul", { class: "small", "data-testid": "hold-premises" });
  for (const p of hv.premises) {
    const li = h("li", { "data-premise": p.hold_id, "data-state": p.state }, `“${p.phrase}” · ${p.state}${p.inherited ? " (from an earlier reply)" : ""}`,
      p.resolution ? h("span", { class: "muted", text: ` · ${p.resolution.how}, ${fmtDate(p.resolution.at)}${p.resolution.fact_id ? ` (fact ${p.resolution.fact_id})` : ""}` }) : null);
    if (hv.state !== "discarded" && p.state !== "clear") {
      const form = h("form", { class: "ctx", hidden: true, "data-testid": "confirm-form" });
      const cat = h("select", { name: "category" }, ["offering", "service", "location", "people", "pricing", "schedule", "policy", "other"].map(k => h("option", { value: k, text: k })));
      const subj = h("input", { type: "text", name: "subject", maxlength: 120, value: p.phrase, "aria-label": "Subject" });
      const stmt = h("input", { type: "text", name: "statement", maxlength: 1000, placeholder: `What is true about “${p.phrase}”?`, "aria-label": "Statement" });
      form.append(cat, subj, stmt, h("button", { type: "submit", "data-testid": "confirm-save", text: "Record as a workspace fact" }));
      form.addEventListener("submit", ev => { ev.preventDefault();
        act("POST", `/api/brands/${b}/premise-holds/${p.hold_id}/resolve`, { action: "confirm", category: cat.value, subject: subj.value, statement: stmt.value }); });
      li.append(" ", h("button", { type: "button", class: "link", "data-testid": "hold-confirm", text: "Confirm and record…", onclick: () => { form.hidden = false; stmt.focus(); } }));
      if (p.state === "held") li.append(" ", h("button", { type: "button", class: "link", "data-testid": "hold-placeholder", text: "Use as placeholder",
        onclick: () => act("POST", `/api/brands/${b}/premise-holds/${p.hold_id}/resolve`, { action: "placeholder" }) }));
      li.append(form);
    }
    ul.append(li);
  }
  box.append(ul);
  if (hv.state === "held" || hv.state === "placeholder") box.append(h("div", { class: "actions" }, h("button", { type: "button", class: "secondary", "data-testid": "hold-discard",
    text: "Discard this reply", onclick: () => act("POST", `/api/brands/${b}/conversations/${conv.id}/messages/${m.id}/discard`, {}) })));
  box.append(h("p", { class: "small muted", text: hv.note }), res);
  return box;
}

function unreadableBox(b, conv, m) {
  const box = h("div", { class: "notice warn", "data-testid": "msg-unreadable", "data-state": m.reply_state }, h("p", { class: "small", text: m.text }));
  const pre = h("pre", { class: "small raw", "data-testid": "raw-text" });
  const det = h("details", { "data-testid": "raw-details" }, h("summary", { class: "small", text: "View raw (exactly as received; not conversation, nothing applied)" }), pre);
  det.addEventListener("toggle", async () => {
    if (!det.open || pre.dataset.loaded) return;
    try { const r = await api("GET", `/api/brands/${b}/conversations/${conv.id}/messages/${m.id}/raw`); pre.textContent = r.raw; pre.dataset.loaded = "1"; }
    catch (e) { if (!(e instanceof StaleNavigation)) det.append(errorBox(e)); }
  });
  box.append(det);
  const res = h("div", {});
  if (m.runtime && m.runtime.provider === "manual_bridge") box.append(h("p", { class: "small muted", text: "Bridge: this turn stays open. Paste the reply again in the bridge box." }));
  else if (conv.messages[conv.messages.length - 1].id === m.id) {
    const btn = h("button", { type: "button", class: "secondary", "data-testid": "msg-retry", text: "Retry (1 AI call, counted)" });
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      try { await api("POST", `/api/brands/${b}/conversations/${conv.id}/messages/${m.id}/retry`, {}); route(); }
      catch (e) { if (!(e instanceof StaleNavigation)) { res.replaceChildren(errorBox(e)); btn.disabled = false; } }
    });
    box.append(h("div", { class: "actions" }, btn));
  }
  box.append(res);
  return box;
}

function groundingLine(m) {
  const g = m.grounding;
  if (m.role === "user") {
    const un = g && (g.premises || []).filter(p => p.status === "not in records");
    return un && un.length ? h("p", { class: "small muted", "data-testid": "msg-premises",
      text: `Grounding check (fixed rules, not AI): your records do not describe ${un.map(p => `“${p.phrase}”`).join(", ")}. Add it under Workspace facts, or give the details in your message.` }) : null;
  }
  if (m.assistance !== "discuss" || m.status !== "ok" || UNREADABLE.includes(m.reply_state)) return null;
  if (!g) return h("p", { class: "small muted", "data-testid": "msg-grounding", "data-state": "not_checked", text: "Grounding check: not checked (reply stored before this check existed)." });
  const n = g.flag_count || 0;
  const shown = (g.flags || []).slice(0, 5).map(f => `“${f.specific}” — ${f.label}`);
  return h("p", { class: "small muted", "data-testid": "msg-grounding", "data-flags": String(n),
    text: n ? `Grounding check (fixed rules, not AI; a flag is not a verdict): ${n} specific${n === 1 ? "" : "s"} not found in your records or messages: ${shown.join("; ")}${n > 5 ? `; and ${n - 5} more` : ""}.`
      : "Grounding check (fixed rules, not AI): no unrecorded specifics found. This does not verify the reply." });
}

const CLAIM_KIND = { workspace_fact: "recorded fact", technical: "technical", creative: "creative idea", assumption: "assumption" };
function contractBlock(m) {
  const c = m.grounding && m.grounding.contract;
  if (!c || m.role !== "assistant" || UNREADABLE.includes(m.reply_state)) return null;
  const box = h("div", { class: "small", "data-testid": "msg-contract", "data-contract": c.status, "data-flags": String((c.flags || []).length) });
  if (c.status === "refused") return box.appendChild(h("p", { class: "error small", text: `Contract check (fixed rules, not AI): reply refused — ${c.errors.join("; ")}` })) && box;
  if (c.status !== "valid") {
    box.append(h("p", { class: "small notice warn", text: c.status === "absent" ? "Not a structured reply: free-text checks only. No flag does not mean verified."
      : `Structured reply invalid (${c.errors.join("; ")}): shown as received, free-text checks only. No flag does not mean verified.` }));
    if (c.bridge_note) box.append(h("p", { class: "small muted", "data-testid": "msg-bridge-note", "data-binding": c.binding || "", text: "Bridge: " + c.bridge_note }));
    return box;
  }
  const fl = c.flags || [];
  box.append(h("p", { class: "small muted", "data-testid": "msg-contract-line",
    text: `Contract check (fixed rules, not AI; a flag is not a verdict and no flag does not mean verified): ${fl.length} flag${fl.length === 1 ? "" : "s"}` +
      (fl.length ? ": " + fl.slice(0, 5).map(f => `${f.type.replace(/_/g, " ")} — ${f.why}`).join("; ") + (fl.length > 5 ? `; and ${fl.length - 5} more` : "") : ".") }));
  if ((c.notes || []).length) box.append(h("p", { class: "small muted", text: "Note: " + c.notes.join("; ") }));
  if ((c.claims || []).length) box.append(h("details", {}, h("summary", { class: "small", text: `Claims declared by the reply (${c.claims.length})` }),
    h("ul", { class: "small", "data-testid": "msg-claims" }, c.claims.map(x => h("li", { "data-kind": x.kind },
      h("span", { class: "tag", text: CLAIM_KIND[x.kind] }), ` ${x.text}`, h("span", { class: "muted", text: ` · ${x.source ? x.source + " · " : ""}${x.check}` }))))));
  if ((c.needs || []).length) box.append(h("div", { "data-testid": "msg-needs" }, h("p", { class: "small", text: "Open questions:" }),
    h("ul", { class: "small" }, c.needs.map(n => h("li", { text: n })))));
  const sp = (c.specialists || []).filter(x => x.status === "dropped");
  if (sp.length) box.append(h("p", { class: "small muted", text: "AI specialist suggestions not offered: " + sp.map(x => `${x.key} (${x.why})`).join(", ") }));
  return box;
}

// ---------- F3-D: offers from one turn (S11) and founder-triggered additional context (S10) ----------
function offersBlock(b, conv, m) {
  const c = m.grounding && m.grounding.contract;
  if (!c || m.role !== "assistant" || c.status !== "valid" || c.version !== "f3-1" || c.actionable === false || UNREADABLE.includes(m.reply_state)) return null;
  const held = m.hold && ["held", "discarded"].includes(m.hold.state);
  const caps = c.capabilities || [];
  const box = h("div", { class: "small", "data-testid": "msg-offers" });
  const i = conv.messages.indexOf(m), user = conv.messages.slice(0, i).reverse().find(x => x.role === "user");
  const kept = caps.filter(x => x.status === "offered" || x.status === "needs_first");
  if (kept.length) box.append(h("p", { class: "small", text: held ? "Offers (not usable while this reply is held):" : "Offered (nothing is created unless you choose it):" }),
    h("ul", {}, kept.map(x => {
      const li = h("li", { "data-offer": x.key, "data-status": x.status }, `${x.key}${x.target ? ` · ${x.target}` : ""} · your words: “${x.reason}”`,
        x.status === "needs_first" ? h("span", { class: "muted", text: ` · needs first: ${(x.needs || []).join(", ")}` }) : null);
      const gate = conv.runtime.eligibility.routes.proposal;  // F3-I E6: no button for work this runtime may not do
      if (!held && x.status === "offered" && x.key.startsWith("plan:") && conv.draft && user && conv.runtime.integrated && !gate.allowed) {
        li.append(h("span", { class: "muted", "data-testid": "offer-not-eligible", text: ` · not available here: ${gate.reason.replace(/; nothing was sent$/, "")}` }));
      } else if (!held && x.status === "offered" && x.key.startsWith("plan:") && conv.draft && user) {
        const btn = h("button", { type: "button", class: "link small", "data-testid": "offer-propose", "data-offer": x.key, text: " Prepare this structured proposal (1 AI call)" });
        const res = h("span", {});
        btn.addEventListener("click", async () => {
          btn.disabled = true;
          const body = { text: user.text, assistance: "propose", task: x.key.slice(5), offer: { reply_message_id: m.id, key: x.key } };
          try {
            const pv = await api("POST", `/api/brands/${b}/conversations/${conv.id}/scope-preview`, { text: user.text, task: body.task });
            const go = async extra => { await api("POST", `/api/brands/${b}/conversations/${conv.id}/messages`, { ...body, ...extra }); route(); };
            if (!pv.narrowing) return await go({});
            res.replaceChildren(scopeChoice(pv, { scope: () => go({ scope: pv.scope }), widen: () => go({ widen: { confirmed: true } }),
              reword: () => res.replaceChildren(), cancel: () => { res.replaceChildren(); btn.disabled = false; } }));
          } catch (e) { if (!(e instanceof StaleNavigation)) { res.replaceChildren(errorBox(e)); btn.disabled = false; } }
        });
        li.append(btn, res);
      } else if (x.key.startsWith("office:")) li.append(h("span", { class: "muted", text: " · listed, not ticked, under “Route to specialists…” on your message" }));
      return li;
    })));
  const drop = caps.filter(x => x.status === "dropped");
  if (drop.length) box.append(h("p", { class: "small muted", "data-testid": "msg-not-offered",
    text: "Not offered: " + drop.map(x => `${x.key} (${RESTRICT_TEXT[x.code] || x.code}${x.sources ? `; found by ${x.sources.join(" and ")}` : ""})`).join(", ") }));
  const req = c.context_requests || [];
  const latest = conv.messages[conv.messages.length - 1] === m;
  if (req.length && latest && !held) {
    const integrated = !(m.runtime && m.runtime.provider === "manual_bridge");
    const picks = req.map(r => h("label", { class: "small" }, h("input", { type: "checkbox", value: r, checked: true, "data-ref": r }), ` ${r} `));
    const res = h("div", {});
    const btn = h("button", { type: "button", class: "secondary", "data-testid": "more-context", text: integrated ? "Send again with these records (1 AI call)" : "Prepare a bridge package with these records" });
    btn.addEventListener("click", async () => {
      const refs = picks.map(p => p.querySelector("input")).filter(x => x.checked).map(x => x.value);
      if (!refs.length) return;
      btn.disabled = true;
      try {
        if (integrated) { await api("POST", `/api/brands/${b}/conversations/${conv.id}/messages/${m.id}/more-context`, { refs }); route(); }
        else { const t = await api("POST", `/api/brands/${b}/conversations/${conv.id}/bridge`, { text: user.text, refs });
          res.replaceChildren(h("p", { class: "small muted", text: `Bridge package ${t.turn.id} prepared (${t.turn.package_bytes} bytes); reload to copy it from the bridge box.` })); }
      } catch (e) { if (!(e instanceof StaleNavigation)) { res.replaceChildren(errorBox(e)); btn.disabled = false; } }
    });
    box.append(h("div", { "data-testid": "msg-more-context" }, h("p", { class: "small", text: "The reply asks for plan records it was only given as an index. Send them only if you want to:" }), ...picks, btn, res));
  }
  return box.childNodes.length ? box : null;
}
const RESTRICT_TEXT = { consultation_only: "consultation only", restricted_exclusion: "you excluded or declined it", excluded_target: "you asked to leave that item alone",
  outside_requested_scope: "outside what you asked to change", reason_negated: "negated in your words", excluded: "you excluded it",
  reason_not_user_words: "not in your words", unknown_key: "not a Content Warrior capability", unknown_target: "unknown record",
  duplicate: "already offered", unknown_deliverable: "unknown deliverable", held_deliverable: "it cites a held deliverable" };

// ---------- CW-PARALLEL-MANUAL-BRIDGE-CONTINUITY-01 (docs/MANUAL_BRIDGE_CONTINUITY_ACCEPTANCE.md MB1–MB14) ----------
// Local helpers for bridgeBox only. They read existing scoped routes; the server stays the authority for binding,
// freshness, replay, holds and refusal. Nothing here retries, sends to another service or copies without a click.
const MB_BT = /^bt_[0-9a-f]{16}$/, MB_MS = /^ms_[0-9a-f]{16}$/, MB_SHA = /^[0-9a-f]{64}$/;
const MB_ADDED = "Reply returned.";
const MB_PRECOMMIT = [400, 404];  // export also 409 (refs gone, rolled back); import 409 stores a refused receipt
function mbBytes(s) { return new TextEncoder().encode(s).length; }
async function mbSha(s) {  // null when this browser cannot compute it: then nothing is shown as checked
  if (!(window.crypto && crypto.subtle && crypto.subtle.digest)) return null;
  try { const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)); return [...new Uint8Array(d)].map(x => x.toString(16).padStart(2, "0")).join(""); }
  catch (_) { return null; }
}
function mbOwner(b, conv) { return Object.freeze({ nav: state.nav, epoch: state.wsEpoch, b, cid: conv.id, project: conv.project_id || null, hash: location.hash }); }
function mbLive(own, node) { return node.isConnected && state.nav === own.nav && state.wsEpoch === own.epoch && location.hash === own.hash; }
// MB4/MB7: a turn row is accepted only with this exact scope and a package that matches its stored bytes and SHA-256.
async function mbTurnCheck(t, own, want) {
  if (!t || typeof t !== "object") return "no turn in the response";
  if (!MB_BT.test(t.id || "") || (want.id && t.id !== want.id)) return "the turn id is not the one asked for";
  if (t.brand_id !== own.b || t.conversation_id !== own.cid) return "the turn belongs to another workspace or conversation";
  if (!MB_MS.test(t.user_message_id || "") || (want.user && t.user_message_id !== want.user)) return "the turn is not bound to the expected message";
  if (want.newUser && want.known.has(t.user_message_id)) return "the bound message was already in this conversation";
  if (!["open", "answered"].includes(t.status) || (want.open && t.status !== "open")) return "unexpected turn status";
  if (t.status === "answered" ? !MB_MS.test(t.reply_message_id || "") : t.reply_message_id != null) return "turn status and reply id disagree";
  if (typeof t.revision !== "string" || t.revision.length !== 16 || typeof t.created_at !== "string") return "the turn record is incomplete";
  if (!mbReceiptsOk(t.imports)) return "the receipt list is missing or malformed";
  if (typeof t.package !== "string" || !t.package || mbBytes(t.package) !== t.package_bytes) return "the package size does not match";
  if (!MB_SHA.test(t.package_sha256 || "")) return "the package has no stored hash";
  const got = await mbSha(t.package);
  if (got === null) return "this browser cannot check the package hash, so it is not shown";
  if (got !== t.package_sha256) return "the package does not match its stored hash";
  return null;
}
function mbConvCheck(c, own) {  // MB9: the conversation shape returned by an import
  if (!c || c.id !== own.cid || c.brand_id !== own.b || (c.project_id || null) !== own.project || !Array.isArray(c.messages)) return false;
  const ids = c.messages.map(m => m && m.id);
  return ids.every(i => MB_MS.test(i || "")) && new Set(ids).size === ids.length
    && c.messages.every(m => ["user", "assistant"].includes(m.role) && m.conversation_id === own.cid && m.brand_id === own.b);
}
function mbTurns(conv) {  // MB6: the rendered conversation only; newest first; at most 10 distinct canonical ids
  const seen = new Set(), out = [];
  for (const m of [...(conv.messages || [])].reverse()) {
    const g = m && m.role === "user" && m.grounding, tid = g && g.bridge_turn;
    if (!g || typeof tid !== "string" || !MB_BT.test(tid) || !MB_MS.test(m.id || "") || seen.has(tid)) continue;
    seen.add(tid); out.push({ tid, user: m.id, text: String(m.text || ""), at: m.created_at, consult: g.consult_only === true,
      refs: Array.isArray(g.more_context_refs) ? g.more_context_refs.filter(r => typeof r === "string").slice(0, 10) : [] });
    if (out.length === 10) break;
  }
  return out;
}
function mbReceipts(t) {
  if (!t.imports.length) return h("p", { class: "small muted", "data-testid": "bridge-receipts", text: "No reply has been added to this turn yet." });
  return h("ul", { class: "small", "data-testid": "bridge-receipts" }, t.imports.slice(-10).map(r => h("li", { "data-outcome": r.outcome,
    text: `${fmtDate(r.created_at)} · ${r.outcome === "refused" ? "refused" : "accepted"}${r.reason ? `: ${r.reason}` : ""} · ${r.raw_bytes} bytes · tool (declared): ${r.declared_runtime}` })));
}
function mbState(t) {
  if (t.status === "answered") return `Answered: reply ${t.reply_message_id} was added. This turn takes no further replies.`;
  const note = t.imports.some(r => r.outcome === "accepted");
  return `Open${note ? " — a reply was recorded as a note or unreadable notice, so the turn is still unanswered" : ""}. Open does not mean fresh: a newer message, changed records or 24 hours make it stale, and the server checks that when you add a reply.`;
}

// MB7a (amendment 1): every receipt is well formed, or the whole read is unconfirmed.
const MB_BI = /^bi_[0-9a-f]{16}$/;
function mbReceiptsOk(list) {
  if (!Array.isArray(list)) return false;
  const ids = new Set();
  for (const r of list) {
    if (!r || typeof r !== "object" || !MB_BI.test(r.id || "") || ids.has(r.id)) return false;
    ids.add(r.id);
    if (!["accepted", "refused"].includes(r.outcome)) return false;
    if (!(r.reason === null || typeof r.reason === "string") || (r.outcome === "refused" && !r.reason)) return false;
    if (!MB_SHA.test(r.raw_sha256 || "") || !Number.isInteger(r.raw_bytes) || r.raw_bytes < 1) return false;
    if (typeof r.declared_runtime !== "string" || !r.declared_runtime.trim() || r.declared_runtime.length > 200 || typeof r.created_at !== "string") return false;
  }
  return true;
}
// MB9a: the one new assistant row a 201 may carry for this turn, bound to its original user row and package hash.
function mbCandidate(c, own, t, known) {
  if (!mbConvCheck(c, own)) return { why: "the response is not this conversation" };
  const ui = c.messages.findIndex(m => m.id === t.user_message_id), u = c.messages[ui];
  if (!u || u.role !== "user" || !u.grounding || u.grounding.bridge_turn !== t.id) return { why: "the original message for this turn is not in the response" };
  const fresh = c.messages.filter((m, i) => i > ui && !known.has(m.id) && m.role === "assistant" && m.runtime && m.runtime.provider === "manual_bridge"
    && m.runtime.turn === t.id && m.context_sha256 === t.package_sha256);
  return fresh.length === 1 ? { m: fresh[0] } : { why: `${fresh.length} new replies bound to this turn and package were found (expected one)` };
}
// MB5a: every matching new prepared row in the validated conversation (not the 10-cap list); at most 10 listed.
function mbObserved(c, frozen, known) {
  const all = c.messages.filter(m => m.role === "user" && !known.has(m.id) && m.grounding && MB_BT.test(m.grounding.bridge_turn || "")
    && m.text === frozen.text && (m.grounding.consult_only === true) === frozen.consult).reverse();
  return { n: all.length, items: all.slice(0, 10).map(m => ({ tid: m.grounding.bridge_turn, user: m.id })) };
}

// T6 (docs/CONVERSATION_COMPOSER_ACCEPTANCE.md): one unresolved direct send per workspace and conversation, kept in page
// memory so that a redraw, a return or a workspace switch cannot offer the same words again. Phases: sending, unknown,
// and (answered while the conversation was not on screen) stored or refused, applied when it is next drawn.
const CC_TURNS = new Map(), CC_ATTEMPTS = new Map();

// E1/E2: one box per workspace and conversation, kept for as long as this app page is open. A redraw or a return shows the
// same nodes again, so what was pasted, what is locked and what is still in flight are not rebuilt from nothing.
const MB_KEPT = new Map();
function bridgeBox(b, conv, text, done) {  // F2-C K10: package out to your own AI chat, JSON reply back in (no model is called here)
  const key = `${b}/${conv.id}`;
  let kept = MB_KEPT.get(key);
  if (!kept) MB_KEPT.set(key, kept = mbBox(b, conv, done));
  if (!kept.node.isConnected) { kept.attach(conv, text); return kept.node; }
  // This conversation is on screen and being redrawn: its box stays there until the new page is drawn, then moves into it.
  const slot = h("div", {}), nav = state.nav;
  new MutationObserver((_, o) => {
    if (slot.isConnected) { o.disconnect(); kept.attach(conv, text); slot.replaceWith(kept.node); }
    else if (state.nav !== nav) o.disconnect();  // a newer draw owns the page
  }).observe(main(), { childList: true });
  return slot;
}
function bridgeHold(b, conv, on) { const k = MB_KEPT.get(`${b}/${conv.id}`); if (k) k.hold(on); }  // T6
function mbBox(b, conv, done) {
  let own, text, drafts = null;  // MB1: the owner is rebound only by attach, always to this workspace and conversation
  const ids = () => new Set((conv.messages || []).map(m => m && m.id));
  const out = h("div", { class: "notice", "data-testid": "bridge-box", "data-phase": "idle" });
  const panel = h("div", { "data-testid": "bridge-panel" });
  const status = h("div", { role: "status", "data-testid": "bridge-status" });
  const start = h("button", { type: "button", class: "secondary", "data-testid": "bridge-export", text: "Use my own AI chat (bridge)…" });
  const role = h("p", { class: "small muted", "data-testid": "bridge-role", text: "Development and reference route: the AI tool you use is declared by you, not verified, and not qualified. Use fictional or non-confidential data unless authorised." });
  const nav = h("p", { class: "small muted", "data-testid": "bridge-kept", text: "What you type or paste here is kept only while this app page stays open: reloading or closing it loses anything not recorded. Prepared turns stay recorded and can be reopened below." });
  let busy = false, attempt = 0, off = false, held = false;
  const setStart = v => { off = v; start.disabled = off || held; };  // T6: a held direct send and this box's own lock both apply
  const hold = on => { held = on; setStart(off); start.title = on ? "Waiting for the outcome of the message sent directly" : ""; };
  const live = () => mbLive(own, out);
  const phase = p => { out.dataset.phase = p; };
  const begin = () => { if (busy || !live()) return 0; busy = true; return ++attempt; };  // MB2
  const end = a => { if (a === attempt) busy = false; };
  const mine = a => a === attempt;  // a settled call is recorded in this box even while it is off screen; requests still need live()
  const cur = node => node.isConnected && live();  // MB1a: a control acts only while its own nodes are the ones shown
  const say = (a, ...n) => { if (mine(a)) status.replaceChildren(...n); };
  const forms = new Map();  // turn id -> its reply form: text, lock and outcome stay with that turn
  const notice = h("div", { "data-testid": "bridge-notice" });
  const refresh = guard => {  // MB12: a fresh node each time; only an explicit click, only while its own view is live
    const btn = h("button", { type: "button", class: "secondary", "data-testid": "bridge-refresh", text: "Show it in the conversation",
      onclick: () => { if (!busy && btn.isConnected && live() && guard()) done(); } });
    return btn;
  };

  // MB7/MB8–MB11: one verified turn, its receipts and (if open) the reply form
  function showTurn(t, how) {
    const pkg = h("textarea", { rows: 8, readonly: true, "data-testid": "bridge-package" }); pkg.value = t.package;
    const copied = h("span", { class: "small muted", "data-testid": "bridge-copied" });
    const copy = h("button", { type: "button", class: "secondary", "data-testid": "bridge-copy", text: "Copy package", onclick: () => {  // MB13a
      if (busy || !cur(copy) || !(navigator.clipboard && navigator.clipboard.writeText)) return;
      navigator.clipboard.writeText(t.package).then(() => { if (cur(copied)) copied.textContent = " Copied (by your click only)."; }, () => { if (cur(copied)) copied.textContent = " Copy failed; select the text instead."; });
    } });
    const head = h("p", { class: "small muted", "data-testid": "bridge-turn-head", "data-turn": t.id, "data-status": t.status,
      text: `${how} · Turn ${t.id} · ${t.package_bytes} bytes · size and SHA-256 checked in this browser against the stored record. A package is prepared text, not an AI action: nothing was sent anywhere. Your chat service's own data settings apply.` });
    const parts = [head, h("p", { class: "small", "data-testid": "bridge-turn-state", text: mbState(t) }), mbReceipts(t),
      pkg, h("div", { class: "actions" }, copy, copied)];
    const f = forms.get(t.id);
    if (t.status === "open") { if (!f) forms.set(t.id, importForm(t)); parts.push(forms.get(t.id).node); }
    else if (f && f.unrecorded()) { f.close(); parts.push(f.node); }  // E1: text the turn does not hold stays visible
    notice.replaceChildren();
    panel.replaceChildren(...parts);
  }

  function importForm(t) {
    const reply = h("textarea", { rows: 6, "data-testid": "bridge-reply", placeholder: "Paste the AI chat's JSON reply here." });
    const tool = h("input", { type: "text", maxlength: 200, "data-testid": "bridge-tool", placeholder: "AI tool or model you used (recorded as declared)" });
    const ack = h("input", { type: "checkbox", "data-testid": "bridge-ack" });  // F2-D Y7: plain text is a note unless acknowledged
    const ackLabel = h("label", { class: "small" }, ack, " If the reply is plain text (not the JSON format): I confirm it answers this package. Without this it is kept as an unverified note.");
    const imp = h("button", { type: "button", "data-testid": "bridge-import", text: "Add the reply" });
    const note = h("div", {}), added = h("div", {}), readOut = h("div", {});  // MB9b: the candidate stays visible beside the read
    const res = h("div", { "data-testid": "bridge-import-result" }, note, added, readOut);
    const form = h("div", { "data-testid": "bridge-import-form" }, reply, tool, ackLabel, h("div", { class: "actions" }, imp), res);
    let frozen = null, locked = false, readGen = 0, cand = null, known = null, recorded = null;
    const returned = new Set();  // replies earlier attempts from this form brought back: never a later attempt's candidate
    const here = () => cur(form);
    const fbegin = () => (here() ? begin() : 0);
    const fok = (a, g) => mine(a) && g === readGen;  // MB1b
    const bound = (node, g) => node.isConnected && g === readGen && here();
    const lock = on => { locked = on; imp.disabled = on; reply.readOnly = on; tool.readOnly = on; ack.disabled = on; };
    const checkBtn = (label, why) => {  // read only; acts only for the state it was drawn in
      const g0 = readGen;
      const btn = h("button", { type: "button", class: "secondary", "data-testid": "bridge-check-btn", text: label, onclick: () => { if (bound(btn, g0)) run(why); } });
      return h("div", { class: "actions" }, btn);
    };
    const run = async why => {  // MB10/MB11: explicit read of the known turn only
      const a = fbegin(); if (!a) return;
      const g = ++readGen; phase("reading");
      readOut.replaceChildren(h("p", { class: "small muted", role: "status", text: "Reading this turn (read only)…" }));
      const abandoned = () => { phase("uncertain"); readOut.replaceChildren(h("p", { class: "small", "data-testid": "bridge-read-failed", text: "The read was not completed because the page was drawn again or you moved away while it ran; the outcome is still unknown. Adding stays locked." }), checkBtn("Check again (read only)", why)); };
      const sha = frozen ? await mbSha(frozen.raw) : null;
      if (!fok(a, g) || !here()) { end(a); if (fok(a, g)) abandoned(); return; }  // MB1b: nothing requested after the owner changed during the digest
      let tr, bad;
      try { tr = await api("GET", `/api/brands/${own.b}/conversations/${own.cid}/bridge/${t.id}`); bad = await mbTurnCheck(tr, own, { id: t.id, user: t.user_message_id }); }
      catch (e) {
        end(a); if (!fok(a, g)) return;
        if (e instanceof StaleNavigation) return abandoned();
        { phase("uncertain"); readOut.replaceChildren(errorBox(e), h("p", { class: "small", "data-testid": "bridge-read-failed", text: "The read failed; the outcome is still unknown. Adding stays locked. Nothing was retried." }), checkBtn("Check again (read only)", why)); }
        return;
      }
      end(a); if (!fok(a, g)) return;
      if (bad) { phase("uncertain"); return readOut.replaceChildren(h("p", { class: "small error", "data-testid": "bridge-check-bad", text: `The turn could not be confirmed (${bad}). Outcome unknown; adding stays locked.` }), checkBtn("Check again (read only)", why)); }
      const match = frozen && sha ? tr.imports.filter(r => r.raw_sha256 === sha && r.raw_bytes === mbBytes(frozen.raw) && r.declared_runtime === frozen.tool.trim()) : [];
      const acc = match.filter(r => r.outcome === "accepted");
      // MB9b: with a 201 candidate the read must bind to it; otherwise this is observed history only
      const verdict = !cand ? "observed" : tr.status === "answered" ? (tr.reply_message_id === cand ? "answered-this" : "mismatch") : (acc.length ? "note-this" : "unknown");
      const say2 = { "answered-this": ` The turn was answered by message ${cand}, the reply returned for your Add.`, "note-this": ` Message ${cand} was recorded with an accepted receipt matching your reply, as a note or unreadable notice; the turn is still open.`,
        mismatch: ` The turn was answered by ${tr.reply_message_id}, not by message ${cand} returned for your Add. Outcome unclear; adding stays locked.`, unknown: ` No accepted receipt matching your reply was found for message ${cand}. Outcome unclear; adding stays locked.`, observed: "" }[verdict];
      const unlockable = locked && tr.status === "open" && verdict !== "unknown";  // MB10a/MB11a
      if (acc.length && verdict !== "unknown" && verdict !== "mismatch") { recorded = frozen.raw; const n = res.querySelector("[data-testid=bridge-closed]"); if (n) n.remove(); }
      phase(tr.status === "answered" ? "answered" : verdict === "unknown" ? "uncertain" : "checked");
      readOut.replaceChildren(h("p", { class: "small", "data-testid": "bridge-check", "data-status": tr.status, "data-matches": String(match.length), "data-verdict": verdict,
        text: `${why} Observed now: ${mbState(tr)} ${match.length} receipt${match.length === 1 ? "" : "s"} match the reply you pasted (same SHA-256, size and declared tool)${sha || !frozen ? "" : " — not checked, this browser cannot compute SHA-256"}.${say2} A matching receipt is observed history, not proof that it came from your click.` }),
        mbReceipts(tr), tr.status === "answered" ? refresh(here) : unlockable ? again(g) : checkBtn("Check again (read only)", why));
      if (verdict === "note-this") readOut.append(refresh(here));  // the form is still in use: redraw only on request
      // a reply confirmed as the answer shows in the thread at once, as before; this kept box is drawn again with it
      if (why === MB_ADDED && verdict === "answered-this" && here()) done();
    };
    const again = g => {  // MB11a: only for the latest successful verified read of this view showing the turn open
      const c = h("input", { type: "checkbox", "data-testid": "bridge-repeat-ack" });
      const btn = h("button", { type: "button", class: "secondary", "data-testid": "bridge-repeat", disabled: true, text: "Unlock for a new attempt",
        onclick: () => { if (c.checked && locked && !busy && bound(btn, g)) { lock(false); frozen = null; cand = null; readGen++; readOut.replaceChildren(h("p", { class: "small muted", text: "Unlocked. Adding again may record another receipt or another reply." })); } } });
      c.addEventListener("change", () => { btn.disabled = !(c.checked && bound(btn, g)); });
      return h("div", { class: "small", "data-testid": "bridge-repeat-box" }, h("label", {}, c, " I understand the earlier attempt may already be recorded and another attempt may add a duplicate receipt or reply."), h("div", { class: "actions" }, btn));
    };
    imp.addEventListener("click", async () => {
      if (locked || !here()) return;
      const a = fbegin(); if (!a) return;
      frozen = Object.freeze({ raw: reply.value, tool: tool.value, ack: ack.checked });  // MB8
      known = new Set([...ids(), ...returned]); cand = null; const g = ++readGen; lock(true); phase("importing");
      note.replaceChildren(h("p", { class: "small muted", role: "status", text: "Adding the reply… (no model is called)" })); added.replaceChildren(); readOut.replaceChildren();
      let c;
      try { c = await api("POST", `/api/brands/${own.b}/conversations/${own.cid}/bridge/${t.id}/reply`, { raw: frozen.raw, declared_runtime: frozen.tool, ...(frozen.ack ? { acknowledge_unbound: true } : {}) }); }
      catch (e) {
        end(a); if (!fok(a, g)) return;  // E3: a StaleNavigation here (workspace switched) leaves the outcome unknown
        if (e instanceof ApiError && MB_PRECOMMIT.includes(e.status)) { lock(false); phase("open"); return note.replaceChildren(errorBox(e), h("p", { class: "small muted", text: "Nothing was recorded. Your reply is kept here." })); }
        if (e instanceof ApiError && e.status === 409) {  // MB10a: a refused receipt was stored; stays locked until a verified read
          phase("refused");
          note.replaceChildren(h("p", { class: "small error", "data-testid": "bridge-refused", text: `Refused: ${e.message}` }));
          return readOut.replaceChildren(h("p", { class: "small muted", text: "Adding is locked. Read the turn first; a new attempt needs your acknowledgement and is decided by the server." }), checkBtn("Show the stored receipt (read only)", "Refused attempt."));
        }
        phase("uncertain");
        note.replaceChildren(e instanceof StaleNavigation ? "" : errorBox(e), h("p", { class: "small", "data-testid": "bridge-import-unknown", text: "The outcome is unknown: the reply may or may not be recorded. Nothing was retried; your reply is kept." }));
        return readOut.replaceChildren(checkBtn("Check this turn (read only)", "After an unknown outcome."));
      }
      end(a); if (!fok(a, g)) return;
      const r = mbCandidate(c, own, t, known);
      if (!r.m) {
        phase("uncertain");
        note.replaceChildren(h("p", { class: "small", "data-testid": "bridge-import-unknown", text: `The server answered, but ${r.why}. Outcome unknown; nothing was retried.` }));
        return readOut.replaceChildren(checkBtn("Check this turn (read only)", "After an unclear response."));
      }
      returned.add(r.m.id); cand = r.m.id;
      note.replaceChildren();
      added.replaceChildren(h("p", { class: "small", "data-testid": "bridge-import-added", "data-reply": r.m.id, text: `The server returned new message ${r.m.id} for this turn and package. Whether it answered the turn or was kept as a note is read below.` }));
      if (here()) return run(MB_ADDED);
      phase("uncertain"); readOut.replaceChildren(checkBtn("Check this turn (read only)", MB_ADDED));
    });
    return { node: form,
      unrecorded: () => !!reply.value && reply.value !== recorded,
      close: () => { imp.disabled = true; if (!res.querySelector("[data-testid=bridge-closed]")) res.append(h("p", { class: "small", "data-testid": "bridge-closed", text: "This turn is answered, so nothing more can be added to it. Your pasted text was not confirmed as recorded and is kept here to copy." })); } };
  }

  async function reopen(item) {  // MB7: explicit, read only, the selected known turn
    const a = begin(); if (!a) return;
    phase("reading"); notice.replaceChildren(h("p", { class: "small muted", role: "status", text: `Reading turn ${item.tid} (read only)…` }));  // E1: what is shown stays
    let t, bad;
    try { t = await api("GET", `/api/brands/${own.b}/conversations/${own.cid}/bridge/${item.tid}`); bad = await mbTurnCheck(t, own, { id: item.tid, user: item.user }); }
    catch (e) { end(a); if (mine(a)) { phase("idle"); notice.replaceChildren(e instanceof StaleNavigation ? h("p", { class: "small", text: "The turn was not read: the page was drawn again or you moved away while it was being read. Choose it again." }) : errorBox(e)); } return; }
    end(a); if (!mine(a)) return;
    if (bad) { phase("idle"); return notice.replaceChildren(h("p", { class: "small error", "data-testid": "bridge-reopen-bad", text: `Not shown: ${bad}.` })); }
    phase(t.status); showTurn(t, "Reopened");
  }

  // MB3–MB5: prepare a new package
  let exportLocked = false, exportFrozen = null, exportGen = 0, exportRead = 0;
  const earlier = () => {  // MB5a: a package already on screen is not the uncertain attempt's
    const hd = panel.querySelector("[data-testid=bridge-turn-head]");
    if (hd && !panel.querySelector("[data-testid=bridge-earlier]")) panel.prepend(h("p", { class: "small notice", "data-testid": "bridge-earlier", "data-turn": hd.dataset.turn,
      text: `The package below is an earlier, separately verified turn (${hd.dataset.turn}). It is not the result of the uncertain attempt above.` }));
  };
  start.addEventListener("click", async () => {
    if (exportLocked || CC_TURNS.has(`${b}/${conv.id}`)) return;
    if (!text.value.trim()) { if (live()) status.replaceChildren(h("p", { class: "small error", text: "Write your message first." })); return; }
    const a = begin(); if (!a) return;
    const co = document.getElementById("conv-consult");
    exportFrozen = Object.freeze({ text: text.value, consult: !!(co && co.checked), known: ids() });
    const eg = ++exportGen; setStart(true); exportRead++; phase("exporting");
    say(a, h("p", { class: "small muted", role: "status", text: "Preparing the package… (no model is called)" }));
    let t, bad;
    try { t = await api("POST", `/api/brands/${own.b}/conversations/${own.cid}/bridge`, { text: exportFrozen.text, ...(exportFrozen.consult ? { consult_only: true } : {}) });
      bad = await mbTurnCheck(t && t.turn, own, { open: true, newUser: true, known: exportFrozen.known }); if (!bad && t.package !== t.turn.package) bad = "the package fields disagree"; }
    catch (e) {
      end(a); if (!mine(a)) return;  // E3: a StaleNavigation here (workspace switched) leaves the outcome unknown
      if (e instanceof ApiError && [...MB_PRECOMMIT, 409].includes(e.status)) { setStart(false); phase("idle"); return say(a, errorBox(e), h("p", { class: "small muted", text: "Nothing was prepared. Your words are kept." })); }
      exportLocked = true; phase("uncertain"); earlier();
      return say(a, e instanceof StaleNavigation ? "" : errorBox(e), exportUnknown(eg));
    }
    end(a); if (!mine(a)) return;
    if (bad) { exportLocked = true; phase("uncertain"); earlier(); return say(a, h("p", { class: "small error", "data-testid": "bridge-export-bad", text: `The response could not be confirmed (${bad}).` }), exportUnknown(eg)); }
    for (const d of [state.drafts, drafts]) if (d && d[own.cid] === exportFrozen.text) delete d[own.cid];  // MB3
    if (text.value === exportFrozen.text) text.value = "";
    setStart(false); phase("open");
    say(a, h("p", { class: "small muted", text: "Package prepared and recorded with your message. To see it in the thread, use the button below." }), refresh(() => true));
    showTurn(t.turn, "Prepared now");
  });
  function exportUnknown(eg) {  // MB5/MB5a: explicit read-only check for this attempt only, then deliberate repeat only
    const res = h("div", { "data-testid": "bridge-export-check" });
    const current = node => eg === exportGen && exportLocked && node.isConnected && live();
    const check = h("button", { type: "button", class: "secondary", "data-testid": "bridge-export-check-btn", text: "Check this conversation (read only)", onclick: async () => {
      if (!current(check)) return;
      const a = begin(); if (!a) return;
      const g = ++exportRead; res.replaceChildren(h("p", { class: "small muted", role: "status", text: "Reading this conversation…" }));
      let c;
      try { c = await api("GET", `/api/brands/${own.b}/conversations/${own.cid}`); }
      catch (e) { end(a); if (mine(a) && g === exportRead) res.replaceChildren(e instanceof StaleNavigation ? "" : errorBox(e), h("p", { class: "small", "data-testid": "bridge-export-read-failed", text: "The read failed; the outcome is still unknown and preparing stays locked. You can check again." })); return; }
      end(a); if (!mine(a) || g !== exportRead) return;
      if (!mbConvCheck(c, own)) return res.replaceChildren(h("p", { class: "small error", "data-testid": "bridge-export-read-failed", text: "The conversation could not be confirmed. Outcome unknown; preparing stays locked. You can check again." }));
      const seen = mbObserved(c, exportFrozen, exportFrozen.known);
      res.replaceChildren(h("p", { class: "small", "data-testid": "bridge-export-observed", "data-count": String(seen.n),
        text: seen.n ? `Observed ${seen.n} new prepared turn${seen.n === 1 ? "" : "s"} with your exact words${seen.n > 10 ? ` (the 10 most recent are listed; ${seen.n - 10} more not listed)` : ""}. Observed, not proof it came from this click; no package or receipt is attributed to it. Reopen one to check its package.` : "No new prepared turn with your exact words is in this conversation now. That does not prove nothing was stored." }),
        ...seen.items.map(x => h("button", { type: "button", class: "link", "data-testid": "bridge-export-observed-turn", "data-turn": x.tid, text: `Reopen ${x.tid}`, onclick: () => reopen(x) })), repeat(g));
    } });
    const repeat = g => {  // only after a successful validated read of this attempt
      const c = h("input", { type: "checkbox", "data-testid": "bridge-export-repeat-ack" });
      const btn = h("button", { type: "button", class: "secondary", "data-testid": "bridge-export-repeat", disabled: true, text: "Allow preparing again",
        onclick: () => { if (c.checked && g === exportRead && !busy && current(btn)) { exportLocked = false; setStart(false); res.replaceChildren(h("p", { class: "small muted", text: "Unlocked. Preparing again records another message and turn if the first one was stored." })); } } });
      c.addEventListener("change", () => { btn.disabled = !(c.checked && g === exportRead && current(btn)); });
      return h("div", { class: "small" }, h("label", {}, c, " I understand the first attempt may already be recorded; preparing again may add a duplicate message and turn."), h("div", { class: "actions" }, btn));
    };
    return h("div", {}, h("p", { class: "small", "data-testid": "bridge-export-unknown", text: "Outcome unknown: a message and package may have been recorded. Your words are kept; nothing was retried." }), h("div", { class: "actions" }, check), res);
  }

  const list = h("div", {});
  const drawList = () => { const turns = mbTurns(conv), was = !!list.querySelector("details[open]");
    list.replaceChildren(...(turns.length ? [h("details", { "data-testid": "bridge-turns", open: was }, h("summary", { class: "small", text: `Reopen a prepared package (${turns.length} most recent)` }),
    h("ul", { class: "small" }, turns.map(x => h("li", { "data-turn": x.tid },
      h("button", { type: "button", class: "link", "data-testid": "bridge-reopen", "data-turn": x.tid, text: `“${x.text.slice(0, 60)}${x.text.length > 60 ? "…" : ""}”`, onclick: () => reopen(x) }),
      h("span", { class: "muted", text: ` · ${fmtDate(x.at)}${x.consult ? " · consultation only" : ""}${x.refs.length ? ` · records asked for: ${x.refs.join(", ")}` : ""}` })))),
    h("p", { class: "small muted", text: "Reading a turn does not change it. Whether a reply is still accepted is decided when you add it." }))] : [])); };
  out.append(start, role, nav, status, list, notice, panel);
  function attach(c, box) {  // the same box drawn again on its own conversation, with the thread just read
    conv = c; text = box; own = mbOwner(b, conv);
    // E1: the app empties its drafts on a workspace switch; give this conversation's unsent request back to it
    if (state.drafts[conv.id] === undefined && drafts && drafts !== state.drafts && drafts[conv.id]) state.drafts[conv.id] = drafts[conv.id];
    drafts = state.drafts;
    text.value = drafts[conv.id] || "";
    drawList();
  }
  return { node: out, attach, hold };
}

async function conversationPanel(b, project, convId) {
  const base = `/api/brands/${b}/conversations`;
  const box = h("section", { class: "block conversation", "data-testid": "conversation", "data-ws": b });
  const list = await api("GET", base);
  box.append(h("h2", { text: "Creative partner conversation" }), runtimeBox(list.runtime));
  const go = id => { const q = new URLSearchParams(location.hash.split("?")[1] || ""); q.set("brand", b); if (project) q.set("project", project.id); if (id) q.set("conv", id); else q.delete("conv"); location.hash = `#/partner?${q}`; };
  const create = async pid => { try { const c = await api("POST", base, pid ? { project_id: pid } : {}); go(c.id); } catch (e) { box.append(errorBox(e)); } };
  const starters = h("div", { class: "actions" },
    h("button", { type: "button", class: "secondary", id: "conv-new-ws", text: "New workspace conversation", onclick: () => create(null) }),
    project ? h("button", { type: "button", class: "secondary", id: "conv-new-project", text: `New conversation about ${project.name}`, onclick: () => create(project.id) }) : null);
  const items = list.conversations;
  box.append(h("ul", { class: "small conv-list", "data-testid": "conv-list" }, items.length ? items.slice(0, 30).map(c => h("li", { "data-conv": c.id, "data-project": c.project_id || "" },
    h("button", { type: "button", class: c.id === convId ? "link current" : "link", text: c.title, onclick: () => go(c.id) }),
    h("span", { class: "muted", text: ` · ${c.project_name ? `project: ${c.project_name}` : "workspace"} · ${c.message_count} messages` }))) :
    h("li", { class: "muted", text: "No conversations in this workspace yet." })), starters);
  const cur = items.find(c => c.id === convId);
  if (!cur) return box;

  const conv = await api("GET", `${base}/${cur.id}`);
  const thread = h("ol", { class: "msgs", "data-testid": "conv-messages", "data-conv": conv.id }, conv.messages.map(m => messageItem(m, b, conv)));
  const text = h("textarea", { id: "conv-text", rows: 3, maxlength: 4000, value: state.drafts[conv.id] || "", placeholder: "Brainstorm, ask for guidance, or describe the change you want.",
    oninput: () => { state.drafts[conv.id] = text.value; } });  // F4-C.3 N9: kept while this app page is open, per conversation
  const mood = await mlConversation(b, conv);
  mood.place(thread);
  const recs = await ieConversation(b, conv);  // F4-D.3 (inline.js): plan and direction editors, pinned references, "saved here"
  recs.place(thread);
  const modeDiscuss = h("input", { type: "radio", name: "conv-mode", id: "conv-mode-discuss", value: "discuss", checked: true });
  const modePropose = h("input", { type: "radio", name: "conv-mode", id: "conv-mode-propose", value: "propose", disabled: !conv.draft });
  const task = h("select", { id: "conv-task", disabled: !conv.draft },
    ["revision", "treatment", "script", "storyboard", "shot_list", "schedule"].map(k => h("option", { value: k, text: k.replace("_", " ") })));
  const result = h("div", {});
  const consult = h("input", { type: "checkbox", id: "conv-consult", "data-testid": "conv-consult" });  // F3-D S4.1: explicit founder control
  const send = h("button", { type: "button", id: "conv-send", text: "Send" });
  // an unsent message counts as unsaved work; CC12a: only before a send (the shared dialog says "nothing has been saved")
  const ccKey = `${b}/${conv.id}`;
  state.guards.push(() => { const r = CC_TURNS.get(ccKey); return text.value.trim() !== "" && !(r && text.value === r.snap.text); });
  // CW-PARALLEL-CONVERSATION-COMPOSER-01 (docs/CONVERSATION_COMPOSER_ACCEPTANCE.md CC1–CC12): the composer belongs to this
  // mounted view; one preview or send at a time; the exact words are frozen at the explicit send; an unclear outcome is
  // shown as unknown (the message may already be stored and an AI call made) and is never retransmitted automatically.
  const ccOwner = { epoch: state.wsEpoch, nav: state.nav, brand: b, conv: conv.id, hash: location.hash };
  let ccPrior = new Set((conv.messages || []).map(m => m.id));  // renewed by a read at each unlock (CC7a)
  const cc = { phase: "idle", gen: 0, snap: null, read: 0 };  // CC9a: read generations; attempts are counted per conversation
  const bridge = bridgeBox(b, conv, text, () => route());  // the box is kept across draws, so this must not be bound to this one
  const ccCurrent = () => ccOwner.epoch === state.wsEpoch && ccOwner.nav === state.nav && location.hash === ccOwner.hash;
  const ccLive = () => ccCurrent() && box.isConnected;
  // T3: is this conversation the one the founder is on now (whichever draw of it)?
  const ccOnScreen = () => state.ws === b && location.hash.startsWith("#/partner?") && new URLSearchParams(location.hash.split("?")[1]).get("conv") === conv.id;
  const ccSnap = () => Object.freeze({ text: text.value, propose: modePropose.checked, task: task.value, consult: consult.checked });
  const ccSame = s => !!s && text.value === s.text && modePropose.checked === s.propose && task.value === s.task && consult.checked === s.consult;
  const ccFreeze = on => {  // CC6/CC11: inputs and the bridge export of these words wait for the outcome
    text.readOnly = on; modeDiscuss.disabled = on; modePropose.disabled = on || !conv.draft; task.disabled = on || !conv.draft;
    consult.disabled = on; send.disabled = on;
    bridgeHold(b, conv, on);
  };
  const ccLeaveNote = "Leaving this page does not cancel the request and is not warned about. This notice and your words are kept for this conversation until the app page is reloaded or closed.";  // CC12a, T6
  const ccEdited = () => {  // CC3: a changed message or choice discards the shown or pending scope reading
    if ((cc.phase === "previewing" || cc.phase === "confirming") && !ccSame(cc.snap)) {
      cc.gen++; cc.phase = "idle"; cc.snap = null; send.disabled = false;
      result.replaceChildren(h("p", { class: "small muted", role: "status", "data-testid": "cc-superseded",
        text: "Your message or choices changed, so the earlier scope reading was discarded. Nothing was sent. Press Send to check again." }));
    }
  };
  text.addEventListener("input", ccEdited);
  for (const el of [modeDiscuss, modePropose, task, consult]) el.addEventListener("change", ccEdited);
  // CC4a: a local mirror of proposals.scope_body / TASK_SCOPE shape; the server's scope_gate stays the authority
  const CC_ITEM = { scenes: ["title", "voiceover", "on_screen_text", "visual", "duration_s"], cards: ["scene", "caption", "frame"],
    shots: ["scene", "framing", "movement", "subject", "duration_s", "assets", "notes"], tasks: ["title", "date", "depends_on", "footage", "done"] };
  const CC_TREAT = ["objective", "key_message", "audience", "visual_direction", "pacing", "typography", "colour", "constraints"];
  const CC_TASK = { treatment: ["treatment"], script: ["scenes"], storyboard: ["cards"], shot_list: ["shots"], schedule: ["tasks"],
    revision: ["treatment", "scenes", "cards", "shots", "tasks"] };
  const ccObj = x => !!x && typeof x === "object" && !Array.isArray(x);
  const ccKeys = (x, ks) => ccObj(x) && Object.keys(x).length === ks.length && ks.every(k => Object.prototype.hasOwnProperty.call(x, k));
  const ccStrs = a => Array.isArray(a) && a.every(x => typeof x === "string" && x.trim() !== "");
  const ccScopeOk = (sc, tk) => {
    if (!ccKeys(sc, ["targets"]) || !Array.isArray(sc.targets) || !sc.targets.length || sc.targets.length > 20 || !CC_TASK[tk]) return false;
    const seen = new Set();
    for (const t of sc.targets) {
      if (!ccObj(t) || !CC_TASK[tk].includes(t.section)) return false;
      let key;
      if (t.section === "treatment") {
        if (!ccKeys(t, ["section", "field"]) || !CC_TREAT.includes(t.field)) return false;
        key = `treatment:${t.field}`;
      } else {
        if (!ccKeys(t, ["section", "id", "fields"]) || typeof t.id !== "string" || !/^[a-z]{2}_[0-9a-z_]{1,40}$/.test(t.id)) return false;
        if (!Array.isArray(t.fields) || !t.fields.length || new Set(t.fields).size !== t.fields.length || !t.fields.every(f => CC_ITEM[t.section].includes(f))) return false;
        key = `${t.section}:${t.id}`;
      }
      if (seen.has(key)) return false;
      seen.add(key);
    }
    return true;
  };
  const ccPv = (pv, tk) => {  // CC4/CC4a: the real interpret_scope shape; nothing unreadable or contradictory counts as broad
    if (!ccKeys(pv, ["scope", "description", "ambiguous", "narrowing", "mentions"])) return null;
    if (typeof pv.narrowing !== "boolean" || typeof pv.description !== "string" || !Array.isArray(pv.ambiguous) || !Array.isArray(pv.mentions)
      || !pv.mentions.every(x => typeof x === "string")) return null;
    if (!pv.narrowing) return pv.scope === null && !pv.ambiguous.length && pv.description === "" ? "broad" : null;
    if (pv.scope === null) return pv.description === "" && pv.ambiguous.length && ccStrs(pv.ambiguous) ? "ambiguous" : null;
    return !pv.ambiguous.length && pv.description.trim() !== "" && ccScopeOk(pv.scope, tk) ? "scope" : null;
  };
  // CC13: the server stores Python str.strip() of the words (validation._str); the same characters are removed here only
  // for comparison. The textarea and the payload keep the exact raw draft.
  const CC_WS = "\t\n\x0b\x0c\r\x1c\x1d\x1e\x1f \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000";
  const ccStrip = t => { let a = 0, z = t.length; while (a < z && CC_WS.includes(t[a])) a++; while (z > a && CC_WS.includes(t[z - 1])) z--; return t.slice(a, z); };
  const ccNew = (r, prior) => {  // CC7a: messages not in the history the send was made from (no caller attribution)
    if (!ccObj(r) || r.id !== conv.id || r.brand_id !== conv.brand_id || (r.project_id ?? null) !== (conv.project_id ?? null) || !Array.isArray(r.messages)) return null;
    const ids = new Set();
    for (const m of r.messages) {
      if (!ccObj(m) || typeof m.id !== "string" || !/^ms_[0-9a-f]{16}$/.test(m.id) || ids.has(m.id)) return null;
      if (m.conversation_id !== conv.id || m.brand_id !== conv.brand_id || (m.role !== "user" && m.role !== "assistant")) return null;
      ids.add(m.id);
    }
    for (const id of prior) if (!ids.has(id)) return null;  // contradicts the history captured at send
    return r.messages.filter(m => !prior.has(m.id));
  };
  // CC7a: exactly one new user row with these normalised words, assistance, task, consultation flag and a real user status
  const ccMine = (fresh, s) => {
    const want = ccStrip(s.text), a = s.propose ? "propose" : "discuss", tk = s.propose ? s.task : null, co = !s.propose && s.consult;
    const hits = fresh.filter(m => m.role === "user" && m.text === want && m.assistance === a && (m.task ?? null) === tk
      && (m.status === "stored" || m.status === "not_sent") && ((ccObj(m.grounding) && m.grounding.consult_only === true) === co));
    return hits.length === 1 ? hits[0] : null;
  };
  const ccStatus = m => m.status === "not_sent" ? "saved, not sent for an AI reply (no AI runtime call)" : "stored and sent for an AI reply";
  const ccAfter = (r, m) => { const i = r.messages.indexOf(m); const n = i >= 0 ? r.messages.slice(i + 1).find(x => x.role === "assistant") : null;
    return n ? `A later assistant row exists (${n.status || "no status"}); this is not proof that it answers this message.` : "No later assistant row is stored as of this read."; };
  const ccUnknown = rec => {  // CC8/CC9/CC9a: keep the words and the uncertainty until the founder decides
    const s = rec.snap;
    cc.phase = "unknown"; send.disabled = true; bridgeHold(b, conv, true);
    const cur = () => ccLive() && CC_TURNS.get(ccKey) === rec && rec.phase === "unknown";
    const out = h("div", {});
    const ack = h("input", { type: "checkbox", "data-testid": "cc-unlock-ack" });
    const unlock = h("button", { type: "button", class: "secondary", "data-testid": "cc-unlock", disabled: true, text: "Unlock the message to edit or send again",
      onclick: async () => { if (!cur() || cc.phase !== "unknown" || !ack.checked) return;
        // CC7a: the lost message may be stored by now, so the next send is judged against the history as it is now
        const rg = ++cc.read; cc.phase = "checking"; unlock.disabled = true;
        let r = null;
        try { r = await api("GET", `${base}/${conv.id}`); }
        catch (e) { if (e instanceof StaleNavigation) return; }
        if (!cur() || cc.read !== rg || cc.phase !== "checking") return;
        if (!ack.checked) { cc.phase = "unknown"; return; }  // withdrawn while reading: stay locked
        if (!ccNew(r, rec.prior)) {
          cc.phase = "unknown"; unlock.disabled = !ack.checked;
          return out.replaceChildren(h("p", { class: "small error", "data-testid": "cc-unlock-failed",
            text: "The conversation could not be read, so the message stays locked and nothing was sent. Try unlocking again." }));
        }
        ccPrior = new Set(r.messages.map(m => m.id));
        CC_TURNS.delete(ccKey); cc.phase = "idle"; cc.snap = null; ccFreeze(false);
        result.replaceChildren(h("p", { class: "small muted", "data-testid": "cc-unlocked",
          text: "Unlocked. Nothing was sent again. Sending now is a new message: it goes through the scope check again and may duplicate the earlier one." })); } });
    ack.addEventListener("change", () => { if (cur()) unlock.disabled = !ack.checked; });
    const check = h("button", { type: "button", class: "secondary", "data-testid": "cc-check", text: "Check this conversation now (read only)" });
    check.addEventListener("click", async () => {
      if (!cur() || cc.phase !== "unknown") return;
      const rg = ++cc.read; cc.phase = "checking"; check.disabled = true;
      const fresh_read = () => cur() && cc.read === rg && cc.phase === "checking";
      out.replaceChildren(h("p", { class: "small muted", role: "status", text: "Reading the conversation…" }));
      let r;
      try { r = await api("GET", `${base}/${conv.id}`); }
      catch (e) { if (e instanceof StaleNavigation || !fresh_read()) return;
        cc.phase = "unknown"; check.disabled = false; out.replaceChildren(h("p", { class: "small error", "data-testid": "cc-check-failed", text: "The check failed; the outcome is still unknown." }), errorBox(e)); return; }
      if (!fresh_read()) return;
      cc.phase = "unknown"; check.disabled = false;
      const fresh = ccNew(r, rec.prior);
      if (!fresh) return out.replaceChildren(h("p", { class: "small error", "data-testid": "cc-check-unreadable", text: "The conversation could not be read as this conversation (identity, ids or earlier history did not match); the outcome is still unknown." }));
      const mine = ccMine(fresh, s);
      out.replaceChildren(
        h("p", { class: "small", "data-testid": "cc-check-result", "data-found": mine ? "yes" : "no", "data-status": mine ? mine.status : "",
          text: mine ? `A matching record exists (${mine.id}): ${ccStatus(mine)}. This shows it exists, not that this click stored it. ${ccAfter(r, mine)}`
            : "No single new message matching your words, mode, task and consultation choice is stored as of this read. A request still in progress could store it later." }),
        h("ul", { class: "small muted", "data-testid": "cc-check-new" }, fresh.length ? fresh.slice(0, 10).map(m =>
          h("li", { text: `${m.role} · ${m.status || ""} · ${String(m.text || m.error || "").slice(0, 80)}` })) : h("li", { text: "No new messages since the message was sent." })),
        mine ? h("div", { class: "actions" }, h("button", { type: "button", "data-testid": "cc-show", text: "Show the updated conversation",
          onclick: () => { if (!cur() || cc.read !== rg || cc.phase !== "unknown") return; CC_TURNS.delete(ccKey); cc.phase = "idle";
            ccDropSent(s); bridgeHold(b, conv, false); route(); } })) : null);
    });
    result.replaceChildren(h("div", { class: "notice warn", "data-testid": "cc-unknown", role: "alert", "data-attempt": String(rec.attempt) },
      h("p", {}, h("strong", { text: "Outcome unknown. " }), "Your message may already be stored and an AI call may have been made (it counts against the daily limit). Your words are kept and nothing will be sent again automatically."),
      rec.why ? h("p", { class: "small muted", text: rec.why }) : null,
      h("p", { class: "small muted", "data-testid": "cc-sent-words", text: `Sent words: “${s.text}”` }),
      h("p", { class: "small muted", "data-testid": "cc-leave-note", text: ccLeaveNote }),
      h("div", { class: "actions" }, check), out,
      h("label", { class: "small" }, ack, " I understand that sending again may store a duplicate message and make another AI call."),
      h("div", { class: "actions" }, unlock)));
  };
  // CC10: clear only words that are still exactly the ones sent
  const ccDropSent = s => {
    if (state.drafts[conv.id] === s.text) state.drafts[conv.id] = "";
    if (text.value === s.text) text.value = "";
  };
  const ccRefused = rec => {  // CC8: the daily cap is checked before anything is stored
    CC_TURNS.delete(ccKey); cc.phase = "idle"; cc.snap = null; ccFreeze(false);
    result.replaceChildren(h("p", { class: "small", "data-testid": "cc-not-stored", text: "Not stored and not sent." }), errorBox(rec.error));
  };
  const ccShow = rec => {  // T6: this draw of the conversation takes over an unresolved or finished send
    if (rec.phase === "unknown") return ccUnknown(rec);
    if (rec.phase === "refused") return ccRefused(rec);
    if (rec.phase === "stored") {
      CC_TURNS.delete(ccKey); ccDropSent(rec.snap);
      return result.replaceChildren(h("p", { class: "small muted", role: "status", "data-testid": "cc-stored-earlier", text: "The message you sent before leaving is stored." }));
    }
    send.disabled = true; bridgeHold(b, conv, true);
    result.replaceChildren(h("p", { class: "small muted", role: "status", "data-testid": "cc-sending",
      text: `A message from this conversation is still being sent: “${rec.snap.text}”. Send is available once its outcome is known. ${ccLeaveNote}` }));
  };
  const post = async (s, body) => {  // CC6: one request for this frozen payload
    if (!ccLive() || !ccSame(s) || CC_TURNS.has(ccKey)) return;
    const frozen = JSON.parse(JSON.stringify(body));
    cc.gen++; cc.read++; cc.phase = "sending"; cc.snap = s;
    CC_ATTEMPTS.set(ccKey, (CC_ATTEMPTS.get(ccKey) || 0) + 1);
    const rec = { phase: "sending", snap: s, prior: ccPrior, attempt: CC_ATTEMPTS.get(ccKey), show: () => { if (ccCurrent()) ccShow(rec); } };
    CC_TURNS.set(ccKey, rec); ccFreeze(true);
    result.replaceChildren(h("p", { class: "small muted", role: "status", "data-testid": "cc-sending", text: (list.runtime.integrated ? "Waiting for the reply… " : "Saving… ") + ccLeaveNote }));
    // T3: the answer is recorded here first; a page is touched only if this conversation is the one on screen
    const unknown = why => { rec.phase = "unknown"; rec.why = why; if (ccOnScreen()) rec.show(); };
    let r;
    try { r = await api("POST", `${base}/${conv.id}/messages`, frozen); }
    catch (e) {
      if (e instanceof StaleNavigation) return unknown("The workspace was switched while the message was being sent, so the reply was not read.");
      if (e instanceof ApiError && e.status === 429) { rec.phase = "refused"; rec.error = e; if (ccOnScreen()) rec.show(); return; }
      return unknown(e instanceof ApiError ? `The server answered ${e.status}: ${e.message}` : "The reply was lost before it arrived.");
    }
    const fresh = ccNew(r, rec.prior);
    if (!fresh || !ccMine(fresh, s)) return unknown("The reply did not show exactly one new matching message in this conversation.");
    rec.phase = "stored";
    if (!ccOnScreen()) return;
    CC_TURNS.delete(ccKey); ccDropSent(s);
    route();
  };
  // W1f-C (C4): a narrowing request ("only scene 2's duration") is read deterministically and SHOWN for confirmation.
  // Only a scope the user confirms is sent; the server enforces it at import and accept.
  send.addEventListener("click", async () => {
    if (!ccLive() || cc.phase === "previewing" || cc.phase === "sending" || cc.phase === "unknown" || cc.phase === "checking") return;  // CC2
    if (CC_TURNS.has(ccKey)) return;  // T6
    const s = ccSnap();
    const body = { text: s.text, assistance: s.propose ? "propose" : "discuss" };
    if (s.propose && s.consult) {  // CC5 (F3-D S4.1): never ignored and never switched automatically
      cc.gen++; cc.phase = "idle";
      return result.replaceChildren(h("p", { class: "small error", "data-testid": "cc-consult-propose",
        text: "Consultation only applies to a discussion message. Choose Discuss, or untick Consultation only to request a proposal. Nothing was sent." }));
    }
    if (!s.propose) { cc.gen++; return post(s, s.consult ? { ...body, consult_only: true } : body); }
    body.task = s.task;
    const g = ++cc.gen; cc.phase = "previewing"; cc.snap = s; send.disabled = true;
    result.replaceChildren(h("p", { class: "small muted", role: "status", text: "Reading the scope of your request (no AI call)…" }));
    let pv;
    try { pv = await api("POST", `${base}/${conv.id}/scope-preview`, { text: s.text, task: s.task }); }
    catch (e) { if (e instanceof StaleNavigation || !ccLive() || g !== cc.gen) return;
      cc.phase = "idle"; send.disabled = false; result.replaceChildren(errorBox(e)); return; }
    if (!ccLive() || g !== cc.gen) return;  // CC3: superseded or detached
    send.disabled = false;
    const kind = ccPv(pv, s.task);
    if (!kind) { cc.phase = "idle"; return result.replaceChildren(h("p", { class: "small error", "data-testid": "cc-preview-unreadable",
      text: "The scope reading could not be read, so nothing was sent. Reword the request or try Send again." })); }
    if (kind === "broad") { cc.phase = "idle"; return post(s, body); }
    cc.phase = "confirming";
    const ok = () => ccLive() && g === cc.gen && cc.phase === "confirming" && ccSame(s);
    result.replaceChildren(scopeChoice(pv, {
      scope: () => { if (ok()) post(s, { ...body, scope: pv.scope }); else ccEdited(); },
      widen: () => { if (ok()) post(s, { ...body, widen: { confirmed: true } }); else ccEdited(); },
      reword: () => { if (g !== cc.gen) return; cc.gen++; cc.phase = "idle"; result.replaceChildren(); text.focus(); },
      cancel: () => { if (g !== cc.gen) return; cc.gen++; cc.phase = "idle"; result.replaceChildren(); } }));
  });
  box.append(h("h3", { "data-testid": "conv-title", text: `${conv.title}${conv.project_name ? ` · project: ${conv.project_name}` : " · workspace conversation"}` }),
    h("p", { class: "small muted", text: "History of this conversation only. It is not long-term memory, and nothing from other workspaces or conversations is included." }),
    recordsPanel(conv.records_now), thread,
    h("label", { class: "label", for: "conv-text", text: "Message" }), text,
    h("div", { class: "ctx" },
      h("label", {}, modeDiscuss, " Discuss / brainstorm (no changes)"),
      h("label", {}, modePropose, " Structured proposal for the draft plan: "), task),
    h("label", { class: "small" }, consult, " Consultation only: talk it through; offer nothing to create (applies to this message, with either transport)"),
    conv.project_id ? (conv.draft ? h("p", { class: "small muted", text: `Proposals change draft plan ${conv.draft.number} only, within the chosen task. Locked items and changes you rejected are refused. You review and accept each change.` })
      : h("p", { class: "small muted", "data-testid": "conv-no-draft", text: "This project has no draft plan, so proposals are off. Discussion works without one." }))
      : h("p", { class: "small muted", text: "Workspace conversation: discussion only. Open a project conversation for structured proposals." }),
    h("div", { class: "actions" }, send, mood.button, ...recs.buttons), result, mood.el, recs.el, bridge);
  if (conv.editing) box.append(await conversationEditing(b, conv));  // W3-C (assist.js): the same editing records as the studio
  const kept = CC_TURNS.get(ccKey);
  bridgeHold(b, conv, false);
  if (kept) {
    // E1/T2: a workspace switch empties the app's drafts; the sent words come back with the uncertainty
    if (kept.phase !== "stored" && state.drafts[conv.id] === undefined) state.drafts[conv.id] = text.value = kept.snap.text;
    kept.show = () => { if (ccCurrent()) ccShow(kept); };
    ccShow(kept);
  }
  return box;
}
