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

// CW-PARALLEL-UNREADABLE-REPLY-RECOVERY-01/-02 (docs/UNREADABLE_REPLY_RECOVERY_ACCEPTANCE.md UR1–UR20, amendment 1): raw evidence only on
// request and drawn only when it matches the hash recorded with the rendered message (fail closed); the one counted retry is never repeated
// automatically and an uncertain outcome stays locked. The server stays the sole authority on eligibility, cap, holds and counting.
const UR_HEX = /^[0-9a-f]{64}$/;
const UR_MID = /^ms_[0-9a-f]{16}$/;
const UR_PRECALL = [400, 404, 409, 429];  // documented as raised before the model call (conversations.retry, server); a proxy can mimic them
const UR_LOCAL = "This notice and the lock exist only in this view and are lost when you navigate; on a fresh view the server alone decides whether a retry is allowed.";
function urOwner(b, conv, m) {
  return Object.freeze({ nav: state.nav, epoch: state.wsEpoch, hash: location.hash, b, cid: conv.id, pid: conv.project_id || null, mid: m.id });
}
function urLive(o, node) {  // UR1/UR15: attached and still the same page, workspace and route
  return !!node && node.isConnected && o.nav === state.nav && o.epoch === state.wsEpoch && o.hash === location.hash;
}
function urBytes(s) { return new TextEncoder().encode(s).length; }
async function urDigest(s) {  // UR4′: null when the browser offers no digest; then nothing is drawn
  try {
    if (!(window.crypto && crypto.subtle)) return null;
    const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
    return [...new Uint8Array(buf)].map(x => x.toString(16).padStart(2, "0")).join("");
  } catch (e) { return null; }
}
function urProvider(x) { return x && x.runtime && typeof x.runtime.provider === "string" ? x.runtime.provider : ""; }
function urTransport(x) { return urProvider(x) === "manual_bridge" ? "bridge" : "integrated"; }
function urIntegrated(x) { const p = urProvider(x); return !!p && p !== "manual_bridge"; }
function urHash(x) {  // the full-original hash kept in the rendered message (GET conversation drops only the raw text)
  const c = x && x.grounding && x.grounding.contract, s = c && c.raw_sha256;
  return typeof s === "string" && UR_HEX.test(s) ? s : null;
}
function urRawCheck(r, m, recorded) {  // UR3′
  if (!recorded) return "this message shows no recorded hash to compare with";
  if (!r || typeof r !== "object") return "the response is not a raw record";
  if (r.message_id !== m.id) return "it belongs to another message";
  if (r.reply_state !== m.reply_state) return "its reply state differs from this message";
  if (r.transport !== urTransport(m)) return "its transport differs from this message";
  if (typeof r.raw !== "string") return "it has no raw text";
  if (!Number.isInteger(r.stored_bytes) || r.stored_bytes !== urBytes(r.raw)) return "its stated size does not match the text received";
  if (typeof r.raw_sha256 !== "string" || !UR_HEX.test(r.raw_sha256)) return "it has no valid hash";
  if (r.raw_sha256 !== recorded) return "its hash differs from the hash recorded with this message";
  return null;
}
function urConsult(x) { return !!(x && x.grounding && x.grounding.consult_only === true); }
function urRow(x) {
  return Object.freeze({ id: x.id, role: x.role, text: x.text, status: x.status, reply_state: x.reply_state, transport: urTransport(x), hash: urHash(x) });
}
function urSnapshot(o, conv, m) {  // UR8′: frozen before any POST from the rendered conversation; anything missing refuses locally
  const msgs = Array.isArray(conv.messages) ? conv.messages : [];
  const i = msgs.findIndex(x => x && x.id === m.id);
  if (conv.id !== o.cid || (conv.project_id || null) !== o.pid || i < 0 || i !== msgs.length - 1) return { error: "this reply is no longer the latest in the rendered conversation" };
  if (m.role !== "assistant" || !urIntegrated(m)) return { error: "this reply shows no integrated runtime" };
  if (!urHash(m)) return { error: "this reply shows no recorded hash of its original" };
  const u = msgs.slice(0, i).reverse().find(x => x && x.role === "user");
  if (!u || typeof u.id !== "string" || typeof u.text !== "string") return { error: "your original message is not visible in this view" };
  return { snap: Object.freeze({ ids: Object.freeze(msgs.map(x => x.id)), old: urRow(m),
    user: Object.freeze({ id: u.id, text: u.text, consult: urConsult(u) }) }) };
}
function urConvCheck(d, o, snap, readOnly) {  // UR9′ (201) / UR13′ (read-only): exact scope, frozen rows unchanged, linked rows only
  if (!d || typeof d !== "object" || d.id !== o.cid || d.brand_id !== o.b || (d.project_id || null) !== o.pid || !Array.isArray(d.messages))
    return { error: "the response is not this conversation in this workspace and project" };
  const ms = d.messages;
  if (ms.some(x => !x || typeof x !== "object" || typeof x.id !== "string" || !UR_MID.test(x.id) || x.conversation_id !== o.cid || x.brand_id !== o.b))
    return { error: "a message is malformed or belongs to another conversation or workspace" };
  const ids = ms.map(x => x.id);
  if (new Set(ids).size !== ids.length) return { error: "message identities are repeated" };
  const pos = new Map(ids.map((x, k) => [x, k]));
  if (snap.ids.some(x => !pos.has(x))) return { error: "earlier messages are missing" };
  for (let k = 1; k < snap.ids.length; k++) if (pos.get(snap.ids[k - 1]) > pos.get(snap.ids[k])) return { error: "earlier messages changed order" };
  const now = urRow(ms[pos.get(snap.old.id)]);
  if (["role", "text", "status", "reply_state", "transport", "hash"].some(k => now[k] !== snap.old[k])) return { error: "the original unreadable reply changed" };
  const u = ms[pos.get(snap.user.id)];
  if (u.role !== "user" || u.text !== snap.user.text || urConsult(u) !== snap.user.consult) return { error: "your original message changed" };
  const frozen = new Set(snap.ids), at = pos.get(snap.old.id);
  const fresh = ms.filter(x => !frozen.has(x.id));
  const linked = fresh.filter(x => pos.get(x.id) > at && x.role === "assistant" && x.usage && x.usage.retry_of === snap.old.id && urIntegrated(x));
  if (!readOnly) {
    if (fresh.some(x => x.role !== "assistant")) return { error: "a new message of yours appeared; a retry adds none" };
    if (fresh.length === 1 && (linked.length !== 1 || pos.get(fresh[0].id) !== ms.length - 1))
      return { error: "the new row is not one integrated reply linked to this retry at the end of the conversation" };
  }
  return { fresh, linked, other: fresh.length - linked.length };
}
function urClass(x) {  // UR10: what the stored record says, nothing more
  if (x.status === "not_sent") return "saved, not sent: no call was made for it";
  if (x.status === "failed") return `no reply: ${x.error || "failed"}. Whether a call was counted is decided by the server's ledger`;
  if (x.status !== "ok") return `a reply with status “${x.status}” (not interpreted here)`;
  if (x.hold && x.hold.state === "held") return "a reply was stored and is held until you act on its details; not approved";
  if (UNREADABLE.includes(x.reply_state)) return "the new reply also did not match the agreed format; nothing was applied";
  if (x.reply_state === "not_json") return "an unchecked reply was stored (format not followed); not approved";
  return "a reply was stored for you to review; nothing is approved";
}

function unreadableBox(b, conv, m) {
  const o = urOwner(b, conv, m), recorded = urHash(m);
  const box = h("div", { class: "notice warn", "data-testid": "msg-unreadable", "data-state": m.reply_state }, h("p", { class: "small", text: m.text }));
  let fly = false;  // UR17: one request of this box at a time (raw read, retry, read-only check)
  // ----- raw evidence (UR2, UR3′, UR4′, UR5, UR6′): opened by you, drawn only when its hash matches the recorded one; text only
  const pre = h("pre", { class: "small raw", "data-testid": "raw-text" });
  const rstat = h("p", { class: "small muted", "data-testid": "raw-status" });
  const again = h("button", { type: "button", class: "link", hidden: true, "data-testid": "raw-again", text: "Read again (read only)" });
  const det = h("details", { "data-testid": "raw-details" }, h("summary", { class: "small", text: "View raw (exactly as received; not conversation, nothing applied)" }),
    rstat, again, pre);
  let rgen = 0;
  const meta = r => `Message ${o.mid} · state ${m.reply_state} · transport ${urTransport(m)}`
    + (r && typeof r === "object" && Number.isInteger(r.stored_bytes) ? ` · ${r.stored_bytes} bytes stated` : "");
  const unconfirmed = text => { rstat.textContent = text; again.dataset.gen = String(rgen); again.hidden = false; };
  const read = async () => {
    if (!det.open || pre.dataset.loaded || !urLive(o, det)) return;
    if (fly) return unconfirmed("Another request of this reply is in progress; nothing was read. Use Read again when it has finished.");
    fly = true;
    const g = rgen, stale = () => g !== rgen || !det.open;
    again.hidden = true;
    rstat.textContent = "Reading the stored raw reply…";
    let r = null, err = null, bad = null, digest = null;
    try {
      try { r = await api("GET", `/api/brands/${o.b}/conversations/${o.cid}/messages/${o.mid}/raw`); } catch (e) { err = e; }
      if (!err && urLive(o, det) && !stale()) { bad = urRawCheck(r, m, recorded); if (!bad) digest = await urDigest(r.raw); }
    } finally { fly = false; }
    if (err instanceof StaleNavigation || !urLive(o, det)) return;
    if (stale()) {  // closed, or closed and reopened (also when the toggle events coalesce): discarded, never drawn
      rstat.textContent = "The earlier read was discarded because the panel was closed meanwhile. Nothing of it is shown.";
      if (det.open) unconfirmed(rstat.textContent); else again.hidden = true;
      return;
    }
    if (err) return unconfirmed(`Could not read the raw reply: ${err.message || err}. Nothing is shown. ${meta(null)}.`);
    if (bad) return unconfirmed(`Raw evidence unconfirmed: ${bad}. Nothing of it is shown. ${meta(r)}.`);
    if (digest === null) return unconfirmed(`Raw evidence not verified: this browser could not compute its hash, so nothing of it is shown. ${meta(r)}.`);
    if (digest !== recorded) return unconfirmed("Raw evidence not verified: the text received does not match the hash recorded with this message. It may be "
      + `truncated at the stored limit of 65,536 characters, or altered; the two cannot be told apart here, so nothing of it is shown. ${meta(r)}.`);
    pre.textContent = r.raw;
    pre.dataset.loaded = "1";
    pre.dataset.verified = "match";
    again.hidden = true;
    rstat.textContent = `${meta(r)} · the stored text matches the hash recorded with this message (the full original).`;
  };
  det.addEventListener("toggle", () => { rgen++; if (det.open) read(); else again.hidden = true; });
  again.addEventListener("click", () => {
    if (again.hidden || !det.open || again.dataset.gen !== String(rgen) || !urLive(o, again)) return;
    read();
  });
  box.append(det);
  const res = h("div", { "data-testid": "retry-status" });
  if (m.runtime && m.runtime.provider === "manual_bridge") box.append(h("p", { class: "small muted", text: "Bridge: this turn stays open. Paste the reply again in the bridge box." }));
  else if (conv.messages[conv.messages.length - 1].id === m.id) {
    // ----- the one counted retry (UR7, UR8′, UR9′, UR10, UR11, UR12′, UR13′, UR14′)
    const btn = h("button", { type: "button", class: "secondary", "data-testid": "msg-retry", text: "Retry (1 AI call, counted)" });
    let used = false, shown = false, snap = null, sgen = 0;
    const say = (text, ...controls) => { if (urLive(o, res)) { sgen++; res.replaceChildren(h("p", { class: "small", text }), ...controls); } };
    const showBtn = () => {  // created inside say's arguments, so it belongs to the generation say is about to start
      const g = sgen + 1;
      const s = h("button", { type: "button", class: "link", "data-testid": "retry-show", text: "Show in conversation" });
      s.addEventListener("click", () => { if (shown || fly || g !== sgen || !urLive(o, s)) return; shown = true; s.disabled = true; route(); });
      return s;
    };
    const checkBtn = () => {
      const c = h("button", { type: "button", class: "secondary", "data-testid": "retry-check", text: "Check this conversation (read only)" });
      c.addEventListener("click", async () => {
        if (fly || !snap || !urLive(o, c)) return;
        fly = true; c.disabled = true;
        let d = null, err = null;
        try { try { d = await api("GET", `/api/brands/${o.b}/conversations/${o.cid}`); } catch (e) { err = e; } } finally { fly = false; }
        if (err instanceof StaleNavigation || !urLive(o, c)) return;
        c.disabled = false;
        if (err) { say(`The check failed: ${err.message || err}. Nothing changed; the outcome stays unknown and Retry stays locked in this view. ${UR_LOCAL}`, c); return; }
        const v = urConvCheck(d, o, snap, true);
        if (v.error) { say(`The check could not be confirmed: ${v.error}. The outcome stays unknown and Retry stays locked in this view. ${UR_LOCAL}`, c); return; }
        const extra = v.other ? ` ${v.other} other new message(s) appeared since; only replies linked to this retry are reported.` : "";
        if (!v.linked.length) say(`Checked: no linked retry reply observed.${extra} This does not prove that no call was made; the outcome stays unknown and Retry stays locked in this view. ${UR_LOCAL}`, c, showBtn());
        else if (v.linked.length === 1) say(`Checked: one linked retry reply observed — ${urClass(v.linked[0])}.${extra} ${UR_LOCAL}`, showBtn());
        else say(`Checked: ${v.linked.length} linked retry replies observed (more than one).${extra} Open the conversation to see them. ${UR_LOCAL}`, showBtn());
      });
      return c;
    };
    const uncertain = why => say(`${why}. One counted call may have been used. Retry stays locked in this view and nothing is sent again automatically. ${UR_LOCAL}`, checkBtn());
    btn.addEventListener("click", async () => {
      if (fly || used || !urLive(o, btn)) return;
      const s0 = urSnapshot(o, conv, m);
      used = true; btn.disabled = true;
      if (s0.error) { say(`Not sent: ${s0.error}. No call was made from this view. Refresh the conversation to see the server's current view.`); return; }
      snap = s0.snap;
      fly = true;
      say("Sending one counted retry…");
      let d = null, err = null;
      try { try { d = await api("POST", `/api/brands/${o.b}/conversations/${o.cid}/messages/${o.mid}/retry`, {}); } catch (e) { err = e; } } finally { fly = false; }
      if (err instanceof StaleNavigation || !urLive(o, btn)) return;
      if (err) {
        if (err instanceof ApiError && UR_PRECALL.includes(err.status) && err.data && typeof err.data.error === "string")
          say(`The server answered ${err.status}: ${err.message}. By its documented contract this status is raised before any call is made, but an error `
            + `from a proxy or intermediary cannot be told apart here. Retry stays locked in this view and nothing is sent again automatically. ${UR_LOCAL}`, checkBtn());
        else uncertain(`The outcome is unknown (${err.message || err})`);
        return;
      }
      const v = urConvCheck(d, o, snap, false);
      if (v.error) uncertain(`The response could not be confirmed: ${v.error}`);
      else if (!v.fresh.length) uncertain("No new reply was recorded in the response; the call may or may not have been made");
      else if (v.fresh.length !== 1) uncertain("The response shows more than one new row, not exactly one reply linked to this retry");
      else say(`Retry recorded: ${urClass(v.linked[0])}. ${UR_LOCAL}`, showBtn());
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
