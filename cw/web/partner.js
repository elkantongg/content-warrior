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
// CW-PARALLEL-PREMISE-RESOLUTION-CONTINUITY-01/-02 (PR1–PR18 and amendment 1, docs/PREMISE_RESOLUTION_CONTINUITY_ACCEPTANCE.md): hold
// actions are bound to the box that drew them, one operation at a time per rendered conversation, and a reply is believed only after
// it is checked. Unknown, refused or deferred outcomes lock every hold mutation of the mounted conversation until a deliberate step.
const prViews = new WeakMap();  // PR1′/PR6′: rendered conversation object -> coordinator (view-local, never persisted, no global keys)
function prView(conv, id) {
  let v = prViews.get(conv);
  if (!v || v.id !== id) { v = { id, owners: new Map(), busy: null, lock: null, gen: 0, forms: new Set(), labels: new Set() }; prViews.set(conv, v); }
  return v;
}
function prVisible(el) {
  if (!el || !el.isConnected) return false;
  for (let x = el; x; x = x.parentElement) if (x.hidden) return false;
  return el.getClientRects().length > 0;
}
function prShownOn(conv, root) { return conv.messages.filter(x => x.hold && x.hold.premises.some(p => p.hold_id === root)).map(x => x.id); }
const prStr = x => typeof x === "string" && x.length > 0;
const prObj = x => !!x && typeof x === "object" && !Array.isArray(x);
const prId = (x, pre) => typeof x === "string" && new RegExp(`^${pre}_[0-9a-f]{16}$`).test(x);
const prTs = x => typeof x === "string" && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$/.test(x);
const prSig = p => JSON.stringify([p.hold_id, p.from_message, p.phrase, p.inherited === true, p.state]);
const prScope = (c, k) => prObj(c) && c.id === k.conv && c.brand_id === k.b && Object.prototype.hasOwnProperty.call(c, "project_id")
  && c.project_id === k.project && Array.isArray(c.messages);
function prRelabel(v) { for (const f of v.labels) f(); }
function prCheckResolve(r, k, p, act) {  // PR7′: total; null only for the exact transition asked for
  try {
    if (!prObj(r)) return "the reply was not a hold record";
    if (!prId(r.id, "ph") || r.id !== p.hold_id || r.root_id !== null) return "the reply names a different detail";
    if (r.brand_id !== k.b || r.conversation_id !== k.conv || r.message_id !== p.from_message || r.phrase !== p.phrase)
      return "the reply belongs to another workspace, conversation, origin reply or wording";
    if (act === "confirm") {
      if (!["held", "placeholder"].includes(p.state)) return "this detail was not open for confirmation";
      if (r.resolution !== "confirmed" || !prId(r.fact_id, "wf") || !prTs(r.confirmed_at) || r.state !== "clear")
        return "the reply does not show a recorded confirmation";
    } else {
      if (p.state !== "held") return "this detail was not open for a placeholder";
      if (r.resolution !== "placeholder" || !prTs(r.placeholder_at) || r.fact_id !== null || r.confirmed_at !== null
        || !["placeholder", "clear"].includes(r.state)) return "the reply does not show a placeholder";
    }
    return null;
  } catch (_) { return "the reply could not be checked"; }
}
function prCheckDiscard(r, k, conv, mid) {  // PR8′: total; only the exact reply changed and nothing was resolved by it
  try {
    if (!prObj(r) || !Array.isArray(r.messages)) return "the reply was not a conversation";
    if (!prScope(r, k)) return "the reply belongs to another workspace, conversation or project";
    if (r.messages.length !== conv.messages.length) return "the conversation's replies changed";
    const seen = new Set();
    let target = false;
    for (let i = 0; i < conv.messages.length; i++) {
      const x = conv.messages[i], y = r.messages[i];
      if (!prObj(y) || !prId(y.id, "ms") || seen.has(y.id)) return "the reply lists a malformed or repeated message";
      seen.add(y.id);
      if (y.id !== x.id || y.role !== x.role) return "the conversation's replies changed";
      const xh = prObj(x.hold) ? x.hold : null, yh = y.hold == null ? null : y.hold;
      if (!xh !== !yh) return "a reply's hold appeared or disappeared";
      if (!xh) continue;
      if (!prObj(yh) || !Array.isArray(yh.premises) || !Array.isArray(xh.premises)) return "a reply's hold is malformed";
      const was = xh.state === "discarded", now = yh.state === "discarded";
      if (x.id === mid) { target = true; if (was || !now || !prTs(yh.discarded_at)) return "the reply is not shown as discarded"; }
      else if (was !== now) return "another reply changed";
      if (yh.premises.length !== xh.premises.length || xh.premises.some((p, j) => !prObj(yh.premises[j]) || prSig(p) !== prSig(yh.premises[j])))
        return "a held detail changed";
    }
    return target ? null : "the discarded reply is missing from the response";
  } catch (_) { return "the reply could not be checked"; }
}
function prReadRoot(c, conv, root, p) {  // PR12′: every appearance agrees with the rendered binding, or nothing is claimed
  try {
    const at = [];
    for (const y of c.messages) {
      if (!prObj(y)) return null;
      const ps = prObj(y.hold) && Array.isArray(y.hold.premises) ? y.hold.premises : [];
      for (const q of ps) if (prObj(q) && q.hold_id === root) at.push([y.id, q]);
    }
    if (!at.length || prShownOn(conv, root).some(id => !at.some(([mid]) => mid === id))) return null;
    const sig = q => JSON.stringify([q.phrase, q.from_message, q.state, q.resolution === undefined ? null : q.resolution]);
    const s0 = sig(at[0][1]);
    if (at.some(([, q]) => sig(q) !== s0) || at[0][1].phrase !== p.phrase || at[0][1].from_message !== p.from_message) return null;
    return at[0][1];
  } catch (_) { return null; }
}
function prFactMatch(fs, k, root, fz, fid) {  // PR12′: the one observed fact against the frozen submission; nothing else is shown
  try {
    if (!prObj(fs) || !Array.isArray(fs.facts)) return "The facts read was malformed; the fact stays unverified.";
    const f = fs.facts.filter(x => prObj(x) && x.id === fid);
    if (f.length !== 1) return "That fact was not found exactly once in the workspace facts read.";
    const x = f[0];
    return x.brand_id === k.b && x.status === "active" && x.provenance === "founder_stated" && x.source_note === `confirmed from premise hold ${root}`
      && x.category === fz.category && x.subject === fz.subject.trim() && x.statement === fz.statement.trim()
      ? "That fact's category, wording, founder-stated provenance and source note match what you submitted."
      : "That fact differs from what you submitted or is not an active founder-stated record for this detail.";
  } catch (_) { return "The facts read could not be checked; the fact stays unverified."; }
}
const PR_LOCK = { unknown: "Hold actions here are locked: an earlier action's outcome is unknown",
  refused: "Hold actions here are locked after a refusal until it is checked",
  deferred: "Hold actions here are locked: a verified change is waiting for a deliberate refresh" };

function holdBox(b, conv, m) {
  const hv = m.hold;
  const k = Object.freeze({ nav: state.nav, epoch: state.wsEpoch, hash: location.hash, b, conv: conv.id, project: conv.project_id, message: m.id });
  const v = prView(conv, `${k.nav}|${k.epoch}|${k.hash}|${k.b}`);  // PR1′: fixed at construction
  const box = h("div", { class: `notice${hv.state === "held" ? " warn" : ""}`, "data-testid": "msg-hold", "data-hold": hv.state, "data-message": m.id });
  const open = hv.premises.filter(p => p.state !== "clear");
  box.append(h("p", { class: "small" }, h("strong", { text: `${HOLD_TEXT[hv.state]}: ` }),
    hv.state === "held" ? `this reply depends on details your records do not describe (${open.map(p => `“${p.phrase}”`).join(", ")}). It is not approved and cannot be used for proposals, routing, editing requests or work packages until you act.`
    : hv.state === "placeholder" ? `contains unconfirmed details kept as placeholders (${open.map(p => `“${p.phrase}”`).join(", ")}). Usable as a draft; final approval and delivery stay refused until they are confirmed.`
    : hv.state === "discarded" ? "you discarded this reply; it is never used again." : "the details it depended on are confirmed."));
  if (!hv.whole_reply && hv.deliverables.length) box.append(h("p", { class: "small muted", "data-testid": "hold-deliverables",
    text: `Held deliverables: ${hv.deliverables.map(d => `${d.id} ${d.title}${d.depends_on.length ? ` (declares ${d.depends_on.join(", ")})` : ""}`).join("; ")}` }));
  if ((hv.flags || []).length) box.append(h("p", { class: "small muted", text: "Flags: " + hv.flags.map(f => `${f.type.replace(/_/g, " ")} ${f.deliverable}/${f.premise}`).join("; ") }));
  const res = h("div", { "data-testid": "hold-result" });  // PR6′: durable status (preview, unknown, refusal, verified, check, refresh)
  const note = h("div", { "data-testid": "hold-note" });    // PR6′: transient busy/locked notices only; never erases res
  const owner = () => state.nav === k.nav && state.wsEpoch === k.epoch && location.hash === k.hash && state.ws === k.b
    && prViews.get(conv) === v && box.isConnected;
  const inBox = (ctl, root) => {
    if (!ctl || !ctl.isConnected || !box.contains(ctl)) return false;
    if (!root) return true;
    const li = ctl.closest("[data-premise]");
    return !!li && li.dataset.premise === root;
  };
  const canStart = (ctl, root) => owner() && inBox(ctl, root) && prVisible(ctl);  // PR1′/PR14′ before start
  const still = (ctl, root, g) => owner() && inBox(ctl, root) && g === v.gen;      // PR1′/PR14′ after every await
  const tell = (text, testid) => note.replaceChildren(h("p", { class: "small notice warn", role: "status", "data-testid": testid, text }));
  const busyText = () => `Another hold operation in this conversation (${v.busy.kind}, reply ${v.busy.message}) is still in progress; nothing was sent.`;
  const gate = () => {
    if (v.busy) { tell(busyText(), "hold-busy"); return false; }
    if (v.lock) { tell(`${PR_LOCK[v.lock.kind]} (reply ${v.lock.message}); use Check or Refresh there. Nothing was sent.`, "hold-locked"); return false; }
    return true;
  };
  const unsaved = except => [...v.forms].filter(f => f !== except && f.form.isConnected && f.unsaved()).map(f => `“${f.phrase}”`);
  const refreshBtn = token => {  // PR11′/PR13′/PR14′: deliberate, names the loss, only for its own lock and when idle
    const btn = h("button", { type: "button", class: "secondary", "data-testid": "hold-refresh" });
    const label = () => { const ds = unsaved(null); btn.textContent = ds.length ? `Refresh conversation (unsaved text for ${ds.join(", ")} will be lost)` : "Refresh conversation"; };
    label(); v.labels.add(label);
    btn.addEventListener("click", () => {
      if (!canStart(btn) || v.lock !== token) return;
      if (v.busy) return tell(busyText(), "hold-busy");
      v.busy = { kind: "refresh", message: m.id }; ++v.gen;
      route();
    });
    return btn;
  };
  // One founder action: preview, shared single flight, checked reply, route only after a verified success with nothing to lose.
  const act = async o => {  // o: {kind, ctl, root, p, rec, frozen, inputs, url, body, check, preview, done}
    if (!canStart(o.ctl, o.root) || !gate()) return;
    note.replaceChildren();
    v.busy = { kind: o.kind, message: m.id };
    const g = ++v.gen;
    for (const i of o.inputs) i.disabled = true;  // PR13′: the submitted form cannot change during flight
    res.replaceChildren(h("p", { class: "small muted", "data-testid": "hold-preview", text: o.preview }));  // PR4
    let out;
    try {
      const r = await api("POST", o.url, o.body);
      const bad = o.check(r);
      out = bad ? { unknown: bad } : { ok: r };
    } catch (e) {
      if (e instanceof StaleNavigation) out = { stale: true };
      else if (e instanceof ApiError && [400, 404, 409, 422].includes(e.status) && prObj(e.data) && prStr(e.data.error)) out = { refused: e };
      else out = { unknown: e instanceof ApiError ? `the server or a proxy answered ${e.status} without a documented refusal` : "the response was lost" };
    } finally {
      if (g === v.gen) v.busy = null;
      for (const i of o.inputs) i.disabled = false;
    }
    if (out.stale || !owner() || g !== v.gen) return;  // superseded: nothing drawn or routed
    const changed = o.rec ? JSON.stringify(o.rec.raw()) !== JSON.stringify(o.frozen) : false;
    if (out.ok && o.rec) o.rec.saved = o.frozen;
    const lose = unsaved(o.rec);
    if (out.ok && !changed && !lose.length && inBox(o.ctl, o.root)) { v.busy = { kind: "refresh", message: m.id }; ++v.gen; return route(); }  // PR9/PR16
    const token = { kind: out.ok ? "deferred" : out.refused ? "refused" : "unknown", message: m.id };
    v.lock = token;  // PR10′/PR11′/PR13′: every hold mutation of this mounted conversation
    box.dataset.locked = "1";
    prRelabel(v);
    if (!inBox(o.ctl, o.root)) return;
    const chkOut = h("div", { "data-testid": "hold-check-result" });
    const chk = h("button", { type: "button", class: "secondary", "data-testid": "hold-check", text: "Check what was recorded" });
    chk.addEventListener("click", () => observe(o, token, chk, chkOut));
    if (out.ok) {
      const why = [changed ? "this form changed after you sent it" : null, lose.length ? `other hold forms have unsaved text (${lose.join(", ")})` : null].filter(Boolean).join("; ");
      res.replaceChildren(h("p", { class: "small notice", "data-testid": "hold-verified",
        text: `${o.done(out.ok)} The conversation was not refreshed because ${why}. Other hold actions here are locked until you refresh.` }),
        h("div", { class: "actions" }, refreshBtn(token)));
    } else if (out.refused) {
      res.replaceChildren(errorBox(out.refused), h("p", { class: "small notice warn", "data-testid": "hold-refused",
        text: `The server answered ${out.refused.status} with the refusal above; documented refusals save nothing, but a proxy or late error cannot be fully ruled out. Your input is kept. Hold actions here stay locked until a check shows nothing changed, or you refresh.` }),
        h("div", { class: "actions" }, chk, refreshBtn(token)), chkOut);
    } else {
      res.replaceChildren(h("p", { class: "small notice warn", role: "alert", "data-testid": "hold-unknown",
        text: `Outcome unknown (${out.unknown}). It may or may not have been saved. Your input is kept; hold actions here stay locked and nothing is retried.` }),
        h("div", { class: "actions" }, chk, refreshBtn(token)), chkOut);
    }
  };
  const observe = async (o, token, chk, out) => {  // PR12′: read-only, shared slot; an observation is not proof of this click
    if (!canStart(chk) || v.lock !== token) return;
    if (v.busy) return tell(busyText(), "hold-busy");
    note.replaceChildren();
    v.busy = { kind: "check", message: m.id };
    const g = ++v.gen;
    chk.disabled = true;
    const lines = [];
    let unchanged = false;
    try {
      const c = await api("GET", `/api/brands/${k.b}/conversations/${k.conv}`);
      if (!still(chk, null, g) || v.lock !== token) return;
      if (!prScope(c, k)) throw new Error("the conversation read did not match this workspace, conversation and project");
      if (o.kind === "discard") {
        const ids = q => prObj(q) && prObj(q.hold) && Array.isArray(q.hold.premises) ? q.hold.premises.map(p => prObj(p) ? p.hold_id : "?").join() : null;
        const x = c.messages.filter(y => prObj(y) && y.id === k.message);
        if (x.length !== 1 || ids(x[0]) === null || ids(x[0]) !== ids(m)) lines.push("This reply's hold was missing or changed in the current read; the outcome stays unknown.");
        else if (x[0].hold.state === "discarded") lines.push(`Observed now: this reply is discarded (${fmtDate(x[0].hold.discarded_at)}).`);
        else {
          unchanged = x[0].hold.state === hv.state;
          lines.push(`Observed now: this reply is not discarded (state: ${x[0].hold.state}). This does not prove the earlier request was not saved.`);
        }
      } else {
        const q = prReadRoot(c, conv, o.root, o.p);
        if (!q) lines.push("The detail was missing, moved or shown inconsistently in the current read; the outcome stays unknown.");
        else {
          const how = prObj(q.resolution) ? q.resolution : {};
          unchanged = q.state === o.p.state && JSON.stringify(q.resolution ?? null) === JSON.stringify(o.p.resolution ?? null);
          lines.push(q.state === "held" ? "Observed now: not resolved. This does not prove the earlier request was not saved."
            : how.how === "confirmed and recorded" ? `Observed now: confirmed and recorded as fact ${how.fact_id} (${fmtDate(how.at)}). Not approval.`
            : how.how === "workspace fact" ? `Observed now: clear because an existing workspace fact (${how.fact_id}, ${how.provenance}) matches. That is not a confirmation recorded for this detail.`
            : q.state === "placeholder" ? `Observed now: kept as a placeholder (${fmtDate(how.at)}). Not approved.` : `Observed now: ${q.state}.`);
          if (o.kind === "confirm" && how.how === "confirmed and recorded" && !unchanged) {
            if (!prId(how.fact_id, "wf")) lines.push("The observed fact id is not in the expected form; the fact stays unverified.");
            else {
              const fs = await api("GET", `/api/brands/${k.b}/facts`);
              if (!still(chk, null, g) || v.lock !== token) return;
              lines.push(prFactMatch(fs, k, o.root, o.frozen, how.fact_id));
            }
          }
        }
      }
      if (token.kind === "refused" && unchanged) {  // PR10′: the only unlock without a refresh
        v.lock = null;
        delete box.dataset.locked;
        lines.push("Observed unchanged after the server's refusal, so hold actions here are unlocked. Your input is kept; correct it and send again if you wish. This is an observation, not proof.");
      } else lines.push("Observed now; this cannot prove it came from this click. Hold actions here stay locked until you refresh.");
      out.replaceChildren(...lines.map(t => h("p", { class: "small muted", "data-testid": "hold-observed", text: t })));
      chk.disabled = v.lock !== token;
    } catch (e) {
      if (e instanceof StaleNavigation || !still(chk, null, g)) return;
      out.replaceChildren(errorBox(e));
      chk.disabled = false;  // a failed read may be repeated
    } finally {
      if (g === v.gen) v.busy = null;
    }
  };
  const where = root => { const ids = prShownOn(conv, root); return `${ids.length} repl${ids.length === 1 ? "y" : "ies"} shown here (${ids.join(", ")})`; };
  const ul = h("ul", { class: "small", "data-testid": "hold-premises" });
  for (const p of hv.premises) {
    const li = h("li", { "data-premise": p.hold_id, "data-state": p.state, "data-inherited": p.inherited ? "1" : "0" }, `“${p.phrase}” · ${p.state}${p.inherited ? " (from an earlier reply)" : ""}`,
      p.resolution ? h("span", { class: "muted", text: ` · ${p.resolution.how}, ${fmtDate(p.resolution.at)}${p.resolution.fact_id ? ` (fact ${p.resolution.fact_id})` : ""}` }) : null,
      h("span", { class: "muted", "data-testid": "hold-origin", "data-from": p.from_message || "",
        text: p.inherited ? ` · first held on reply ${p.from_message}` : " · this reply's own detail" }));  // PR2
    if (hv.state !== "discarded" && p.state !== "clear") {
      if (!v.owners.has(p.hold_id)) v.owners.set(p.hold_id, m.id);  // PR3: first eligible box in render order
      const ctlOwner = v.owners.get(p.hold_id);
      if (ctlOwner !== m.id) { li.append(h("span", { class: "muted", "data-testid": "hold-controls-elsewhere", text: ` · actions for this detail are on reply ${ctlOwner}` })); ul.append(li); continue; }
      const form = h("form", { class: "ctx", hidden: true, "data-testid": "confirm-form" });
      const cat = h("select", { name: "category" }, ["offering", "service", "location", "people", "pricing", "schedule", "policy", "other"].map(x => h("option", { value: x, text: x })));
      const subj = h("input", { type: "text", name: "subject", maxlength: 120, value: p.phrase, "aria-label": "Subject" });
      const stmt = h("input", { type: "text", name: "statement", maxlength: 1000, placeholder: `What is true about “${p.phrase}”?`, "aria-label": "Statement" });
      const save = h("button", { type: "submit", "data-testid": "confirm-save", text: "Record as a workspace fact" });
      form.append(cat, subj, stmt, save);
      const cat0 = cat.value;
      const rec = { form, phrase: p.phrase, saved: null, raw: () => ({ category: cat.value, subject: subj.value, statement: stmt.value }) };
      rec.dirty = () => stmt.value !== "" || subj.value !== p.phrase || cat.value !== cat0;  // PR13′: raw values, no trim
      rec.unsaved = () => rec.dirty() && !(rec.saved && JSON.stringify(rec.raw()) === JSON.stringify(rec.saved));
      const onEdit = () => { form.dataset.dirty = rec.unsaved() ? "1" : "0"; prRelabel(v); };
      form.addEventListener("input", onEdit);
      form.addEventListener("change", onEdit);
      v.forms.add(rec);
      state.guards.push(() => form.isConnected && rec.unsaved());  // PR13: existing guard list, router unchanged
      form.addEventListener("submit", ev => { ev.preventDefault();
        const frozen = Object.freeze(rec.raw());  // PR5/PR13′: exact raw values at click
        act({ kind: "confirm", ctl: save, root: p.hold_id, p, rec, frozen, inputs: [cat, subj, stmt, save],
          url: `/api/brands/${b}/premise-holds/${p.hold_id}/resolve`, body: Object.freeze({ action: "confirm", ...frozen }),
          check: r => prCheckResolve(r, k, p, "confirm"),
          preview: `Recording “${frozen.subject}” as a founder-stated workspace fact and confirming “${p.phrase}” on ${where(p.hold_id)}. Observed in this view, not complete downstream impact. Confirming is not approval.`,
          done: r => `Confirmed and recorded as fact ${r.fact_id}; the reply was checked against this detail. Not approval.` }); });
      const reveal = h("button", { type: "button", class: "link", "data-testid": "hold-confirm", text: "Confirm and record…" });
      reveal.addEventListener("click", () => { if (!canStart(reveal, p.hold_id)) return; form.hidden = false; stmt.focus(); });  // PR14′
      li.append(" ", reveal);
      if (p.state === "held") { const ph = h("button", { type: "button", class: "link", "data-testid": "hold-placeholder", text: "Use as placeholder" });
        ph.addEventListener("click", () => act({ kind: "placeholder", ctl: ph, root: p.hold_id, p, rec: null, frozen: null, inputs: [ph],
          url: `/api/brands/${b}/premise-holds/${p.hold_id}/resolve`, body: { action: "placeholder" }, check: r => prCheckResolve(r, k, p, "placeholder"),
          preview: `Keeping “${p.phrase}” as a placeholder on ${where(p.hold_id)}. Observed in this view, not complete downstream impact. A placeholder is not approval.`,
          done: r => r.state === "clear" ? `Kept as a placeholder; an existing workspace fact already clears “${p.phrase}” (not a new confirmation).` : "Kept as a placeholder; checked. Not approval." }));
        li.append(" ", ph); }
      li.append(form);
    }
    ul.append(li);
  }
  box.append(ul);
  if (hv.state === "held" || hv.state === "placeholder") {
    const dis = h("button", { type: "button", class: "secondary", "data-testid": "hold-discard", text: "Discard this reply" });
    dis.addEventListener("click", () => act({ kind: "discard", ctl: dis, root: null, p: null, rec: null, frozen: null, inputs: [dis],
      url: `/api/brands/${b}/conversations/${conv.id}/messages/${m.id}/discard`, body: {}, check: r => prCheckDiscard(r, k, conv, m.id),
      preview: `Discarding reply ${m.id} only. Its details stay unresolved on any other reply that shows them. Observed in this view, not complete downstream impact.`,
      done: () => "Discarded; checked that only this reply changed." }));
    box.append(h("div", { class: "actions" }, dis));
  }
  box.append(h("p", { class: "small muted", text: hv.note }), note, res);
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
