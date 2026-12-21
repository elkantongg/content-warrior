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
// ---------- CW-PARALLEL-OFFER-CONTINUITY-01/02 (docs/OFFER_CONTINUITY_ACCEPTANCE.md OC1–OC13, R1–R12): offers and founder-selected context ----------
// Local to offersBlock. The server stays the authority (offer binding, holds, eligibility, scope gate, consult control); these helpers
// only keep one founder choice per reply coherent, refuse to act on stale or malformed answers and never retry on their own.
// R3: mirrors of proposals.TASK_SCOPE / ITEM_FIELDS / MAX_SCOPE_TARGETS and planning.TREATMENT_FIELDS (shape checks only; they can
// drift from the server, which re-checks everything).
const OC_TASK_SCOPE = { treatment: ["treatment"], script: ["scenes"], storyboard: ["cards"], shot_list: ["shots"], schedule: ["tasks"],
  revision: ["treatment", "scenes", "cards", "shots", "tasks"] };
const OC_ITEM_FIELDS = { scenes: ["title", "voiceover", "on_screen_text", "visual", "duration_s"], cards: ["scene", "caption", "frame"],
  shots: ["scene", "framing", "movement", "subject", "duration_s", "assets", "notes"], tasks: ["title", "date", "depends_on", "footage", "done"] };
const OC_TREATMENT = ["objective", "key_message", "audience", "visual_direction", "pacing", "typography", "colour", "constraints"];
const OC_MAX_TARGETS = 20, OC_WORD = { scenes: "scene", cards: "card", shots: "shot", tasks: "task" };
const OC_ITEM_ID = /^[a-z]{2}_[0-9a-z_]{1,40}$/, OC_MS = /^ms_[0-9a-f]{16}$/, OC_BT = /^bt_[0-9a-f]{16}$/, OC_SHA = /^[0-9a-f]{64}$/;
const ocObj = x => !!x && typeof x === "object" && !Array.isArray(x);
const ocKeys = (x, ks) => ocObj(x) && Object.keys(x).length === ks.length && ks.every(k => Object.prototype.hasOwnProperty.call(x, k));
const ocStrs = a => Array.isArray(a) && a.every(x => typeof x === "string");
const ocSame = (a, b) => Array.isArray(a) && Array.isArray(b) && a.length === b.length && a.every((x, i) => x === b[i]);
function ocOwner(b, conv) {  // R1: taken once, when the block is built, from what this view rendered
  return Object.freeze({ nav: state.nav, epoch: state.wsEpoch, ws: state.ws, b, conv: conv.id, project: conv.project_id ?? null, hash: location.hash });
}
function ocLive(o, box, el) {  // R1: the same route, workspace and hash, and the acting control attached inside this block
  return o.nav === state.nav && o.epoch === state.wsEpoch && state.ws === o.ws && o.ws === o.b && location.hash === o.hash
    && !!box && box.isConnected && !!el && el.isConnected && box.contains(el);
}
function ocPreview(pv, task) {  // R3: the whole interpret_scope shape, internally consistent; null when it cannot be relied on
  if (!ocKeys(pv, ["scope", "description", "ambiguous", "narrowing", "mentions"]) || typeof pv.narrowing !== "boolean"
    || typeof pv.description !== "string" || !ocStrs(pv.ambiguous) || !ocStrs(pv.mentions)) return null;
  if (!pv.narrowing) return pv.scope === null && pv.description === "" && !pv.ambiguous.length && !pv.mentions.length ? { kind: "none" } : null;
  if (pv.scope === null) return pv.description === "" && pv.ambiguous.length > 0 && pv.ambiguous.every(r => r.trim()) ? { kind: "ambiguous" } : null;
  if (pv.ambiguous.length || !pv.description.startsWith("Only ") || !ocKeys(pv.scope, ["targets"])) return null;
  const ts = pv.scope.targets, allowed = OC_TASK_SCOPE[task] || [];
  if (!Array.isArray(ts) || !ts.length || ts.length > OC_MAX_TARGETS) return null;
  const seen = new Set(), secs = new Set();
  for (const t of ts) {
    if (!ocObj(t) || !allowed.includes(t.section)) return null;
    let key;
    if (t.section === "treatment") {
      if (!ocKeys(t, ["section", "field"]) || !OC_TREATMENT.includes(t.field)) return null;
      key = "treatment:" + t.field;
    } else {
      const ok = OC_ITEM_FIELDS[t.section];
      if (!ok || !ocKeys(t, ["section", "id", "fields"]) || typeof t.id !== "string" || !OC_ITEM_ID.test(t.id) || !ocStrs(t.fields)
        || !t.fields.length || new Set(t.fields).size !== t.fields.length || !t.fields.every(x => ok.includes(x))) return null;
      key = t.section + ":" + t.id;
    }
    if (seen.has(key)) return null;
    seen.add(key); secs.add(t.section);
  }
  if (secs.size !== 1) return null;  // interpret_scope proposes one item section, or treatment fields only
  const sec = [...secs][0], rx = new RegExp(`^${OC_WORD[sec]} [1-9][0-9]*$`);
  if (sec === "treatment" ? pv.mentions.length !== 0 : pv.mentions.length !== ts.length || !pv.mentions.every(x => rx.test(x))) return null;
  return { kind: "scope" };
}
const OC_ROLE = ["user", "assistant"], OC_ASSIST = ["discuss", "propose"], OC_STATUS = ["stored", "not_sent", "ok", "failed"];
function ocConv(res, o, before) {  // R4: this conversation exactly, canonical unique rows, and every row this view showed
  if (!ocObj(res) || res.id !== o.conv || res.brand_id !== o.b || (res.project_id ?? null) !== o.project || !Array.isArray(res.messages)) return null;
  const ids = new Set();
  for (const x of res.messages) {
    if (!ocObj(x) || typeof x.id !== "string" || !OC_MS.test(x.id) || ids.has(x.id) || !OC_ROLE.includes(x.role) || !OC_ASSIST.includes(x.assistance)
      || !OC_STATUS.includes(x.status) || typeof x.text !== "string" || x.conversation_id !== o.conv || x.brand_id !== o.b) return null;
    ids.add(x.id);
  }
  for (const id of before) if (!ids.has(id)) return null;
  const rows = res.messages;
  return { rows, fresh: rows.filter(x => !before.has(x.id)), byId: id => rows.find(x => x.id === id) || null };
}
const ocOfferRow = (x, f) => x.role === "user" && x.text === f.text && x.assistance === "propose" && x.task === f.task
  && (x.status === "stored" || x.status === "not_sent") && ocObj(x.grounding) && ocKeys(x.grounding.offer, ["reply_message_id", "key"])
  && x.grounding.offer.reply_message_id === f.reply && x.grounding.offer.key === f.key;
const ocOfferReply = (x, f) => x.role === "assistant" && x.assistance === "propose" && x.task === f.task && (x.status === "ok" || x.status === "failed");
const ocCtxRow = (x, f) => x.role === "assistant" && x.assistance === "discuss" && x.task === null && (x.status === "ok" || x.status === "failed")
  && ocObj(x.usage) && x.usage.more_context_of === f.reply && ocSame(x.usage.more_context_refs, f.refs) && x.usage.retry_of === undefined;
const ocBridgeRow = (x, f) => x.role === "user" && x.text === f.text && x.assistance === "discuss" && x.status === "stored" && ocObj(x.grounding)
  && typeof x.grounding.bridge_turn === "string" && OC_BT.test(x.grounding.bridge_turn) && ocSame(x.grounding.more_context_refs, f.refs)
  && !!x.grounding.consult_only === f.consult;
function ocOfferOutcome(cv, f) {  // R5: null when the answer does not describe exactly this offer
  const users = cv.fresh.filter(y => y.role === "user"), asst = cv.fresh.filter(y => y.role === "assistant");
  if (users.length !== 1 || !ocOfferRow(users[0], f)) return null;
  const u = users[0];
  if (u.status === "not_sent") return asst.length ? null : { status: "not_sent", u };
  if (asst.length > 1 || (asst.length && (!ocOfferReply(asst[0], f) || cv.rows.indexOf(asst[0]) < cv.rows.indexOf(u)))) return null;
  return { status: "stored", u };
}
function ocCtxOutcome(cv, f, user) {  // R6: the same message again; zero or one matching reply; its consult fact kept
  if (cv.fresh.some(y => y.role === "user")) return null;
  const u = cv.byId(user.id);
  if (!u || u.role !== "user" || !!(u.grounding && u.grounding.consult_only) !== f.consult) return null;
  if (cv.fresh.length > 1 || (cv.fresh.length === 1 && !ocCtxRow(cv.fresh[0], f))) return null;
  return { replies: cv.fresh.length };
}
function ocTurn(t, pkg, o, before, tid) {  // R7/R8: a new open turn of this conversation, the exact id asked for, a whole package
  return ocObj(t) && typeof t.id === "string" && OC_BT.test(t.id) && (tid === undefined || t.id === tid) && t.conversation_id === o.conv
    && t.brand_id === o.b && t.status === "open" && t.reply_message_id == null && Array.isArray(t.imports) && !t.imports.length
    && typeof t.user_message_id === "string" && OC_MS.test(t.user_message_id) && !before.has(t.user_message_id)
    && typeof t.package === "string" && t.package.length > 0 && t.package === pkg && t.package_bytes === new TextEncoder().encode(pkg).length
    && typeof t.package_sha256 === "string" && OC_SHA.test(t.package_sha256);
}
async function ocSha(s) {  // R7: this browser's own SHA-256 of the package, or null when it cannot compute one here
  try {
    if (!(window.crypto && crypto.subtle)) return null;
    const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
    return [...new Uint8Array(d)].map(x => x.toString(16).padStart(2, "0")).join("");
  } catch { return null; }
}
function ocPackage(t, note, hashed) {  // read-only package in this panel; the bridge box cannot add a reply for this turn
  const pkg = h("textarea", { rows: 8, readonly: true, "data-testid": "oc-bridge-package" }); pkg.value = t.package;
  return h("div", { class: "notice", "data-testid": "oc-bridge", "data-turn": t.id, "data-hash": hashed ? "checked" : "not-checked" },
    h("p", { class: "small muted", text: `${note} Bridge package ${t.id} (${t.package_bytes} bytes; SHA-256 ${hashed ? "checked in this browser" : "not checked: this browser could not compute it"}). Copy it into an AI chat you already use; nothing was sent anywhere. Adding that chat's reply to this package is not available from this panel, and reloading the page does not show this package again.` }),
    pkg, h("div", { class: "actions" }, h("button", { type: "button", class: "secondary", "data-testid": "oc-bridge-copy", text: "Copy package",
      onclick: () => navigator.clipboard && navigator.clipboard.writeText(t.package) })));
}
const ocKind = f => f.kind === "offer" ? "the structured proposal request" : f.kind === "context" ? "the request with these records" : "the bridge package";
function ocDesc(x) { return `${x.role === "user" ? "your message" : "a reply"} ${x.id} · ${x.status}${x.created_at ? ` · ${fmtDate(x.created_at)}` : ""}`; }

function offersBlock(b, conv, m) {
  const c = m.grounding && m.grounding.contract;
  if (!c || m.role !== "assistant" || c.status !== "valid" || c.version !== "f3-1" || c.actionable === false || UNREADABLE.includes(m.reply_state)) return null;
  const held = m.hold && ["held", "discarded"].includes(m.hold.state);
  const caps = c.capabilities || [];
  const box = h("div", { class: "small", "data-testid": "msg-offers" });
  const i = conv.messages.indexOf(m), user = conv.messages.slice(0, i).reverse().find(x => x.role === "user");
  const before = new Set(conv.messages.map(x => x.id));  // what this view showed (R4–R7 compare against it)
  const consult = !!(user && user.grounding && user.grounding.consult_only);
  const own = ocOwner(b, conv);  // R1
  // OC2: one founder choice at a time for this reply, across its plan offers and its context control
  const L = { phase: "idle", gen: 0, rd: 0, ctl: [] };
  const sync = () => { const off = L.phase !== "idle"; for (const el of L.ctl) el.disabled = off; box.dataset.ocPhase = L.phase; };
  const reg = el => { L.ctl.push(el); return el; };
  const free = () => { L.phase = "idle"; sync(); };
  const begin = el => {  // R1/R2: readiness first; a stale, detached or busy control starts and freezes nothing
    if (L.phase !== "idle" || !ocLive(own, box, el)) return null;
    L.phase = "busy"; L.gen += 1; L.rd += 1; sync(); return { gen: L.gen };
  };
  const live = (t, el) => t.gen === L.gen && ocLive(own, box, el);
  const conversation = () => api("GET", `/api/brands/${b}/conversations/${conv.id}`);
  // OC10–OC12, R9: an outcome Content Warrior cannot confirm stays visible; inspection is read-only; a repeat needs fresh consent
  const uncertain = (t, res, f, e, repeat) => {
    L.phase = "uncertain"; sync();
    const what = f.kind === "bridge" ? "It may already be stored (no AI call is made on this route)."
      : "It may already be stored, and the AI may already have been called.";
    const out = h("div", { class: "notice warn", "data-testid": "oc-uncertain", "data-kind": f.kind, role: "alert" },
      h("p", {}, h("strong", { text: `Not confirmed: ${ocKind(f)}. ` }), e ? `${e.message || String(e)}. ` : "The answer did not match this request. ", what,
        " Nothing is sent again automatically."));
    const look = h("button", { type: "button", class: "secondary", "data-testid": "oc-inspect", text: "Check what was recorded (read only)" });
    const seen = h("div", { "data-testid": "oc-inspection" });
    look.addEventListener("click", async () => {
      if (look.disabled || L.phase !== "uncertain" || !live(t, look)) return;
      const rd = ++L.rd;  // R9: earlier results and acknowledgement are void from here
      const cur = () => rd === L.rd && L.phase === "uncertain" && live(t, look);
      look.disabled = true;
      seen.replaceChildren(h("p", { class: "small muted", "data-testid": "oc-reading", text: "Reading the conversation as stored…" }));
      let d;
      try { d = await conversation(); }
      catch (err) { if (!(err instanceof StaleNavigation) && cur()) { seen.replaceChildren(errorBox(err)); look.disabled = false; } return; }
      if (!cur()) return;
      const cv = ocConv(d, own, before);
      if (!cv) { seen.replaceChildren(h("p", { class: "error small", "data-testid": "oc-read-malformed", text: "The conversation could not be read reliably; nothing is assumed." })); look.disabled = false; return; }
      const match = cv.fresh.filter(x => f.kind === "offer" ? ocOfferRow(x, f) : f.kind === "context" ? ocCtxRow(x, f) : ocBridgeRow(x, f));
      const rows = [h("p", { class: "small", "data-testid": "oc-observed", "data-new": cv.fresh.length, "data-match": match.length,
        text: `Since this view was drawn: ${cv.fresh.length} new record${cv.fresh.length === 1 ? "" : "s"}, ${match.length} matching this choice. A match may not be from this click, and a stored message is not an AI reply.` }),
        ...match.map(x => h("p", { class: "small muted", "data-testid": "oc-observed-row", text: ocDesc(x) }))];
      const bt = f.kind === "bridge" && match.length === 1 ? match[0].grounding.bridge_turn : null;
      if (bt) {  // R8: the one matching turn named in the conversation (GET of that known id only)
        let tr = null;
        try { tr = await api("GET", `/api/brands/${b}/conversations/${conv.id}/bridge/${encodeURIComponent(bt)}`); }
        catch (err) { if (err instanceof StaleNavigation || !cur()) return; rows.push(errorBox(err)); }
        if (!cur()) return;
        if (tr) {
          const ok = ocTurn(tr, tr.package, own, before, bt) && tr.user_message_id === match[0].id;
          const dig = ok ? await ocSha(tr.package) : null;
          if (!cur()) return;
          if (ok && (dig === null || dig === tr.package_sha256)) rows.push(ocPackage(tr, "Recorded since this view was drawn (it may not be from this click).", dig !== null));
          else rows.push(h("p", { class: "small error", "data-testid": "oc-bridge-unconfirmed", text: "The matching bridge turn could not be confirmed; its package is not shown." }));
        }
      }
      const ack = h("input", { type: "checkbox", "data-testid": "oc-repeat-ack" });
      const again = h("button", { type: "button", class: "secondary", "data-testid": "oc-repeat", disabled: true,
        text: f.kind === "bridge" ? "Prepare again" : "Send again (1 AI call)" });
      ack.addEventListener("change", () => { again.disabled = !(ack.checked && cur()); });
      again.addEventListener("click", () => {
        if (!ack.checked || !cur() || !live(t, again)) return;
        L.phase = "idle"; repeat(again, f);  // OC12/R2: the exact frozen choice, through the full guarded path
      });
      rows.push(h("label", { class: "small" }, ack, ` I understand that repeating may create a duplicate ${f.kind === "bridge" ? "message and package" : "message, records and AI call"}.`),
        h("div", { class: "actions" }, again),
        h("button", { type: "button", class: "link small", "data-testid": "oc-show-conversation", text: "Show the conversation as stored",
          onclick: () => { if (cur()) route(); } }));
      seen.replaceChildren(...rows);
      look.disabled = false;
    });
    if (res !== undefined) out.append(h("p", { class: "small muted", text: "An answer arrived but did not describe this request in this conversation." }));
    out.append(h("div", { class: "actions" }, look), seen);
    return out;
  };
  const settleErr = (t, slot, f, e, repeat) => {  // OC10: only a 429 on an integrated route is known to be refused before storing
    if (e instanceof StaleNavigation || !live(t, slot)) return;
    if (e instanceof ApiError && e.status === 429 && f.kind !== "bridge") { slot.replaceChildren(errorBox(e)); free(); return; }
    slot.replaceChildren(uncertain(t, undefined, f, e, repeat));
  };
  const checkStored = (t, turn, f) => {  // R7: an explicit read-only check of the message stored with this package
    const out = h("div", { "data-testid": "oc-bridge-check" });
    const btn = h("button", { type: "button", class: "link small", "data-testid": "oc-bridge-check-btn", text: "Check the stored message for this package (read only)" });
    btn.addEventListener("click", async () => {
      if (btn.disabled || L.phase !== "done" || !live(t, btn)) return;
      const rd = ++L.rd, cur = () => rd === L.rd && L.phase === "done" && live(t, btn);
      btn.disabled = true;
      out.replaceChildren(h("p", { class: "small muted", text: "Reading the conversation as stored…" }));
      let d;
      try { d = await conversation(); }
      catch (err) { if (!(err instanceof StaleNavigation) && cur()) { out.replaceChildren(errorBox(err)); btn.disabled = false; } return; }
      if (!cur()) return;
      const cv = ocConv(d, own, before), row = cv && cv.byId(turn.user_message_id);
      const ok = !!row && cv.fresh.includes(row) && ocBridgeRow(row, f) && row.grounding.bridge_turn === turn.id;
      out.replaceChildren(h("p", { class: ok ? "small" : "small error", "data-testid": "oc-bridge-check-result", "data-ok": ok ? "1" : "0",
        text: ok ? `Stored message ${row.id} names this package, your words and these records${f.consult ? " (consultation only)" : ""}. This is not an AI reply.`
          : "The stored message for this package could not be confirmed; do not rely on the package above until it is." }));
      btn.disabled = false;
    });
    return h("div", {}, btn, out);
  };
  const kept = caps.filter(x => x.status === "offered" || x.status === "needs_first");
  if (kept.length) box.append(h("p", { class: "small", text: held ? "Offers (not usable while this reply is held):" : "Offered (nothing is created unless you choose it):" }),
    h("ul", {}, kept.map(x => {
      const li = h("li", { "data-offer": x.key, "data-status": x.status }, `${x.key}${x.target ? ` · ${x.target}` : ""} · your words: “${x.reason}”`,
        x.status === "needs_first" ? h("span", { class: "muted", text: ` · needs first: ${(x.needs || []).join(", ")}` }) : null);
      const gate = conv.runtime.eligibility.routes.proposal;  // F3-I E6: no button for work this runtime may not do
      if (!held && x.status === "offered" && x.key.startsWith("plan:") && conv.draft && user && conv.runtime.integrated && !gate.allowed) {
        li.append(h("span", { class: "muted", "data-testid": "offer-not-eligible", text: ` · not available here: ${gate.reason.replace(/; nothing was sent$/, "")}` }));
      } else if (!held && x.status === "offered" && x.key.startsWith("plan:") && conv.draft && user) {
        const btn = reg(h("button", { type: "button", class: "link small", "data-testid": "offer-propose", "data-offer": x.key, text: " Prepare this structured proposal (1 AI call)" }));
        const res = h("span", { "data-testid": "offer-result", "data-offer": x.key });
        const f = Object.freeze({ kind: "offer", reply: m.id, key: x.key, task: x.key.slice(5), text: user.text, consult });  // OC5, rendered view
        const body = { text: f.text, assistance: "propose", task: f.task, offer: { reply_message_id: f.reply, key: f.key } };
        const run = async el => {
          const t = begin(el);
          if (!t) return;
          res.replaceChildren(h("span", { class: "muted", "data-testid": "offer-pending", text: " · reading the scope of your words…" }));
          let pv;
          try { pv = await api("POST", `/api/brands/${b}/conversations/${conv.id}/scope-preview`, { text: f.text, task: f.task }); }
          catch (e) {  // the preview stores nothing: any failure here frees the block
            if (e instanceof StaleNavigation || !live(t, res)) return;
            res.replaceChildren(errorBox(e)); free(); return;
          }
          if (!live(t, res)) return;
          const kind = ocPreview(pv, f.task);
          if (!kind) { res.replaceChildren(h("p", { class: "error small", "data-testid": "offer-preview-invalid", role: "alert",
            text: "The scope of your words could not be read reliably, so nothing was sent (not even as a whole-task request)." })); free(); return; }
          const go = async extra => {  // OC4: each confirmation fires once, from the current attempt only
            if (L.phase !== "confirm" || !live(t, res)) return;
            L.phase = "sending"; sync();
            res.replaceChildren(h("span", { class: "muted", "data-testid": "offer-sending", text: " · sending…" }));
            let out;
            try { out = await api("POST", `/api/brands/${b}/conversations/${conv.id}/messages`, { ...body, ...extra }); }
            catch (e) { settleErr(t, res, f, e, run); return; }
            if (!live(t, res)) return;
            const cv = ocConv(out, own, before), oc = cv && ocOfferOutcome(cv, f);
            if (oc && oc.status === "stored") { L.phase = "done"; sync(); route(); return; }  // R5: the server's records are drawn again
            if (oc) { L.phase = "done"; sync(); res.replaceChildren(h("p", { class: "small notice warn", "data-testid": "offer-not-sent",
              text: `Your request was stored but not sent, so no AI call was made${oc.u.error ? `: ${oc.u.error}` : "."}` }),
              h("button", { type: "button", class: "link small", text: "Show the conversation as stored", onclick: () => { if (L.phase === "done" && live(t, res)) route(); } })); return; }
            res.replaceChildren(uncertain(t, out, f, null, run));
          };
          L.phase = "confirm"; sync();
          if (kind.kind === "none") return await go({});
          const back = note => { if (L.phase !== "confirm" || !live(t, res)) return; res.replaceChildren(...(note ? [note] : [])); free(); };
          res.replaceChildren(scopeChoice(pv, { scope: () => go({ scope: pv.scope }), widen: () => go({ widen: { confirmed: true } }),
            reword: () => back(h("p", { class: "small muted", "data-testid": "offer-reword-note",
              text: "An offer is confirmed with the exact words it answered, so it cannot be reworded here. Write a new message naming the item and the change; its reply can offer this again. Nothing was sent." })),
            cancel: () => back(null) }));
        };
        btn.addEventListener("click", () => run(btn));
        li.append(btn, res);
      } else if (x.key.startsWith("office:")) li.append(h("span", { class: "muted", text: " · listed, not ticked, under “Route to specialists…” on your message" }));
      return li;
    })));
  const drop = caps.filter(x => x.status === "dropped");
  if (drop.length) box.append(h("p", { class: "small muted", "data-testid": "msg-not-offered",
    text: "Not offered: " + drop.map(x => `${x.key} (${RESTRICT_TEXT[x.code] || x.code}${x.sources ? `; found by ${x.sources.join(" and ")}` : ""})`).join(", ") }));
  const req = c.context_requests || [];
  const latest = conv.messages[conv.messages.length - 1] === m;
  if (req.length && latest && !held && user) {
    const integrated = !(m.runtime && m.runtime.provider === "manual_bridge");
    const boxes = req.map(r => reg(h("input", { type: "checkbox", value: r, checked: true, "data-ref": r })));
    const picks = req.map((r, k) => h("label", { class: "small" }, boxes[k], ` ${r} `));
    const res = h("div", { "data-testid": "more-context-result" });
    const btn = reg(h("button", { type: "button", class: "secondary", "data-testid": "more-context", text: integrated ? "Send again with these records (1 AI call)" : "Prepare a bridge package with these records" }));
    const run = async (el, prior) => {  // R2: readiness first; a fresh click reads the current ticks, a repeat reuses its frozen choice
      const t = begin(el);
      if (!t) return;
      let f = prior || null;
      if (!f) {
        const refs = boxes.filter(x => x.checked).map(x => x.value);
        if (!refs.length || !refs.every(r => req.includes(r)) || new Set(refs).size !== refs.length) {
          res.replaceChildren(h("p", { class: "small muted", "data-testid": "more-context-none", text: "Tick at least one record; nothing was sent." })); free(); return;
        }
        f = Object.freeze({ kind: integrated ? "context" : "bridge", reply: m.id, text: user.text, consult, refs: Object.freeze(refs.slice()) });
      }
      res.replaceChildren(h("span", { class: "muted", "data-testid": "more-context-pending", text: integrated ? "Sending…" : "Preparing…" }));
      let out;
      try {
        out = integrated ? await api("POST", `/api/brands/${b}/conversations/${conv.id}/messages/${m.id}/more-context`, { refs: f.refs.slice() })
          : await api("POST", `/api/brands/${b}/conversations/${conv.id}/bridge`, { text: f.text, refs: f.refs.slice() });
      } catch (e) { settleErr(t, res, f, e, run); return; }
      if (!live(t, res)) return;
      if (integrated) {  // R6: the same message once more; no new user row; zero or one reply naming this request; consult kept
        const cv = ocConv(out, own, before), oc = cv && ocCtxOutcome(cv, f, user);
        if (oc && oc.replies === 1) { L.phase = "done"; sync(); route(); return; }
        if (oc) { L.phase = "done"; sync(); res.replaceChildren(h("p", { class: "small notice warn", "data-testid": "more-context-no-reply",
          text: "The server answered and recorded no new reply. This does not show whether the AI was called. Nothing is sent again automatically." }),
          h("button", { type: "button", class: "link small", text: "Show the conversation as stored", onclick: () => { if (L.phase === "done" && live(t, res)) route(); } })); return; }
        res.replaceChildren(uncertain(t, out, f, null, run)); return;
      }
      if (ocKeys(out, ["turn", "package"]) && ocTurn(out.turn, out.package, own, before)) {  // R7
        const dig = await ocSha(out.package);
        if (!live(t, res)) return;
        if (dig === null || dig === out.turn.package_sha256) {
          L.phase = "done"; sync(); res.replaceChildren(ocPackage(out.turn, "Prepared.", dig !== null), checkStored(t, out.turn, f)); return;
        }
      }
      res.replaceChildren(uncertain(t, out, f, null, run));
    };
    btn.addEventListener("click", () => run(btn));
    box.append(h("div", { "data-testid": "msg-more-context" }, h("p", { class: "small", text: "The reply asks for plan records it was only given as an index. Send them only if you want to:" }),
      consult ? h("p", { class: "small muted", "data-testid": "more-context-consult", text: "Your “consultation only” choice on that message stays in force: these records inform the reply, they do not widen it." }) : null,
      ...picks, btn, res));
  }
  sync();
  return box.childNodes.length ? box : null;
}
const RESTRICT_TEXT = { consultation_only: "consultation only", restricted_exclusion: "you excluded or declined it", excluded_target: "you asked to leave that item alone",
  outside_requested_scope: "outside what you asked to change", reason_negated: "negated in your words", excluded: "you excluded it",
  reason_not_user_words: "not in your words", unknown_key: "not a Content Warrior capability", unknown_target: "unknown record",
  duplicate: "already offered", unknown_deliverable: "unknown deliverable", held_deliverable: "it cites a held deliverable" };

function bridgeBox(b, conv, text, done) {  // F2-C K10: package out to your own AI chat, JSON reply back in (no model is called here)
  const out = h("div", { class: "notice", "data-testid": "bridge-box" });
  const start = h("button", { type: "button", class: "secondary", "data-testid": "bridge-export", text: "Use my own AI chat (bridge)…" });
  const role = h("p", { class: "small muted", "data-testid": "bridge-role", text: "Development and reference route: the AI tool you use is declared by you, not verified, and not qualified." });
  start.addEventListener("click", async () => {
    if (!text.value.trim()) return out.replaceChildren(h("p", { class: "small error", text: "Write your message first." }));
    let t;
    const co = document.getElementById("conv-consult");
    try { t = await api("POST", `/api/brands/${b}/conversations/${conv.id}/bridge`, { text: text.value, ...(co && co.checked ? { consult_only: true } : {}) }); }
    catch (e) { if (!(e instanceof StaleNavigation)) out.replaceChildren(errorBox(e)); return; }
    text.value = ""; delete state.drafts[conv.id];
    const pkg = h("textarea", { rows: 8, readonly: true, "data-testid": "bridge-package" }); pkg.value = t.package;
    const reply = h("textarea", { rows: 6, "data-testid": "bridge-reply", placeholder: "Paste the AI chat's JSON reply here." });
    const tool = h("input", { type: "text", maxlength: 200, "data-testid": "bridge-tool", placeholder: "AI tool or model you used (recorded as declared)" });
    const res = h("div", {});
    const ack = h("input", { type: "checkbox", "data-testid": "bridge-ack" });  // F2-D Y7: plain text is a note unless acknowledged
    const ackLabel = h("label", { class: "small" }, ack, " If the reply is plain text (not the JSON format): I confirm it answers this package. Without this it is kept as an unverified note.");
    const imp = h("button", { type: "button", "data-testid": "bridge-import", text: "Add the reply" });
    imp.addEventListener("click", async () => {
      try { await api("POST", `/api/brands/${b}/conversations/${conv.id}/bridge/${t.turn.id}/reply`, { raw: reply.value, declared_runtime: tool.value, ...(ack.checked ? { acknowledge_unbound: true } : {}) }); done(); }
      catch (e) { if (!(e instanceof StaleNavigation)) res.replaceChildren(errorBox(e)); }
    });
    out.replaceChildren(h("p", { class: "small muted", text: `Turn ${t.turn.id} · ${t.turn.package_bytes} bytes. Copy the package into an AI chat you already use. Its reply is bound to this message and these records: a newer message, changed records or 24 hours make it stale. Your chat service's own data settings apply; use fictional or non-confidential data unless authorised.` }),
      pkg, h("div", { class: "actions" }, h("button", { type: "button", class: "secondary", text: "Copy package", onclick: () => navigator.clipboard && navigator.clipboard.writeText(t.package) })),
      reply, tool, ackLabel, h("div", { class: "actions" }, imp), res);
  });
  out.append(start, role);
  return out;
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
  state.guards.push(() => text.value.trim() !== "");  // an unsent message counts as unsaved work
  const post = async body => {
    send.disabled = true; result.replaceChildren(h("p", { class: "small muted", role: "status", text: list.runtime.integrated ? "Waiting for the reply…" : "Saving…" }));
    try { await api("POST", `${base}/${conv.id}/messages`, body); if (text.value === body.text) text.value = ""; state.drafts[conv.id] = text.value; route(); }
    catch (e) { if (!(e instanceof StaleNavigation)) { result.replaceChildren(errorBox(e)); send.disabled = false; } }
  };
  // W1f-C (C4): a narrowing request ("only scene 2's duration") is read deterministically and SHOWN for confirmation.
  // Only a scope the user confirms is sent; the server enforces it at import and accept.
  send.addEventListener("click", async () => {
    const propose = modePropose.checked;
    const body = { text: text.value, assistance: propose ? "propose" : "discuss" };
    if (!propose) return post(consult.checked ? { ...body, consult_only: true } : body);
    body.task = task.value;
    let pv;
    try { pv = await api("POST", `${base}/${conv.id}/scope-preview`, { text: text.value, task: task.value }); }
    catch (e) { if (!(e instanceof StaleNavigation)) result.replaceChildren(errorBox(e)); return; }
    if (!pv.narrowing) return post(body);
    result.replaceChildren(scopeChoice(pv, {
      scope: () => post({ ...body, scope: pv.scope }),
      widen: () => post({ ...body, widen: { confirmed: true } }),
      reword: () => { result.replaceChildren(); text.focus(); },
      cancel: () => result.replaceChildren() }));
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
    h("div", { class: "actions" }, send, mood.button, ...recs.buttons), result, mood.el, recs.el, bridgeBox(b, conv, text, () => route()));
  if (conv.editing) box.append(await conversationEditing(b, conv));  // W3-C (assist.js): the same editing records as the studio
  return box;
}
