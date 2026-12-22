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
// CW-PARALLEL-PREMISE-RESOLUTION-CONTINUITY-01 (PR1–PR18, docs/PREMISE_RESOLUTION_CONTINUITY_ACCEPTANCE.md): hold actions are bound
// to the box that drew them, one transition at a time per rendered conversation, and a reply is believed only after it is checked.
const prViews = new WeakMap();  // PR6: rendered conversation object -> view-local state (never persisted, no global keys)
function prView(conv) {
  let v = prViews.get(conv);
  if (!v) { v = { owners: new Map(), flight: null, locked: new Set(), forms: new Set() }; prViews.set(conv, v); }
  return v;
}
function prVisible(el) {
  if (!el || !el.isConnected) return false;
  for (let x = el; x; x = x.parentElement) if (x.hidden) return false;
  return el.getClientRects().length > 0;
}
function prShownOn(conv, root) { return conv.messages.filter(x => x.hold && x.hold.premises.some(p => p.hold_id === root)).map(x => x.id); }
function prDirty(v, except) { return [...v.forms].some(f => f !== except && f.isConnected && f.dataset.dirty === "1"); }
const prStr = x => typeof x === "string" && x.length > 0;
function prCheckResolve(r, k, p, act) {  // PR7: the reply must describe the exact root that was asked for
  if (!r || typeof r !== "object" || Array.isArray(r)) return "the reply was not a hold record";
  if (r.id !== p.hold_id || r.root_id !== null) return "the reply names a different detail";
  if (r.brand_id !== k.b || r.conversation_id !== k.conv || r.message_id !== p.from_message || r.phrase !== p.phrase)
    return "the reply belongs to another workspace, conversation or reply";
  if (act === "confirm") {
    if (r.resolution !== "confirmed" || !(prStr(r.fact_id) && r.fact_id.startsWith("wf_")) || !prStr(r.confirmed_at) || r.state !== "clear")
      return "the reply does not show a recorded confirmation";
  } else if (r.resolution !== "placeholder" || !prStr(r.placeholder_at) || !["placeholder", "clear"].includes(r.state))
    return "the reply does not show a placeholder";
  return null;
}
function prRootStates(c) {
  const out = new Map();
  for (const x of c.messages || []) for (const p of (x.hold && x.hold.premises) || []) out.set(p.hold_id, p.state);
  return out;
}
function prCheckDiscard(r, k, conv, mid) {  // PR8: only the exact reply changed, and no detail was resolved by it
  if (!r || typeof r !== "object" || !Array.isArray(r.messages)) return "the reply was not a conversation";
  const pj = x => x === null || typeof x === "string";
  if (r.id !== k.conv || r.brand_id !== k.b || !pj(r.project_id) || r.project_id !== k.project) return "the reply belongs to another workspace, conversation or project";
  const byId = new Map();
  for (const x of r.messages) { if (byId.has(x.id)) return "the reply lists a message twice"; byId.set(x.id, x); }
  for (const x of conv.messages) {
    if (!x.hold) continue;
    const y = byId.get(x.id);
    if (!y || !y.hold) return "a reply shown here is missing from the response";
    const was = x.hold.state === "discarded";
    if (x.id === mid) { if (y.hold.state !== "discarded" || !prStr(y.hold.discarded_at) || was) return "the reply is not shown as discarded"; }
    else if ((y.hold.state === "discarded") !== was) return "another reply changed";
  }
  const a = prRootStates(conv), z = prRootStates(r);
  for (const [root, st] of a) if (z.get(root) !== st) return "a held detail changed state";
  return null;
}

function holdBox(b, conv, m) {
  const hv = m.hold, v = prView(conv);
  const k = Object.freeze({ nav: state.nav, epoch: state.wsEpoch, hash: location.hash, b, conv: conv.id,
    project: conv.project_id === undefined ? null : conv.project_id, message: m.id });  // PR1: fixed at construction
  let gen = 0;
  const box = h("div", { class: `notice${hv.state === "held" ? " warn" : ""}`, "data-testid": "msg-hold", "data-hold": hv.state, "data-message": m.id });
  const open = hv.premises.filter(p => p.state !== "clear");
  box.append(h("p", { class: "small" }, h("strong", { text: `${HOLD_TEXT[hv.state]}: ` }),
    hv.state === "held" ? `this reply depends on details your records do not describe (${open.map(p => `“${p.phrase}”`).join(", ")}). It is not approved and cannot be used for proposals, routing, editing requests or work packages until you act.`
    : hv.state === "placeholder" ? `contains unconfirmed details kept as placeholders (${open.map(p => `“${p.phrase}”`).join(", ")}). Usable as a draft; final approval and delivery stay refused until they are confirmed.`
    : hv.state === "discarded" ? "you discarded this reply; it is never used again." : "the details it depended on are confirmed."));
  if (!hv.whole_reply && hv.deliverables.length) box.append(h("p", { class: "small muted", "data-testid": "hold-deliverables",
    text: `Held deliverables: ${hv.deliverables.map(d => `${d.id} ${d.title}${d.depends_on.length ? ` (declares ${d.depends_on.join(", ")})` : ""}`).join("; ")}` }));
  if ((hv.flags || []).length) box.append(h("p", { class: "small muted", text: "Flags: " + hv.flags.map(f => `${f.type.replace(/_/g, " ")} ${f.deliverable}/${f.premise}`).join("; ") }));
  const res = h("div", { "data-testid": "hold-result" });
  const live = (ctl, g) => state.nav === k.nav && state.wsEpoch === k.epoch && location.hash === k.hash && state.ws === k.b
    && box.isConnected && prVisible(ctl) && g === gen;  // PR1/PR14
  const say = (cls, text, testid) => res.replaceChildren(h("p", { class: `small ${cls}`, "data-testid": testid, text }));
  const lockedFor = scope => scope.some(s => v.locked.has(s));
  // One founder action: preview, single flight, checked reply, route only after a verified success.
  const act = async (o) => {  // o: {kind, ctl, url, body, scope, check, preview, form}
    if (!live(o.ctl, gen)) return;  // stale, hidden or detached: nothing sent, nothing drawn
    if (v.flight) return say("notice warn", "Another hold action in this conversation is still in progress; nothing was sent.", "hold-busy");
    if (lockedFor(o.scope)) return say("notice warn", "The outcome of an earlier action here is unknown; check what was recorded first. Nothing was sent.", "hold-locked");
    const g = ++gen;
    v.flight = { kind: o.kind, scope: o.scope };
    res.replaceChildren(h("p", { class: "small muted", "data-testid": "hold-preview", text: o.preview }));  // PR4
    let r;
    try { r = await api("POST", o.url, o.body); }
    catch (e) {
      v.flight = null;
      if (e instanceof StaleNavigation) return;
      if (e instanceof ApiError && e.status >= 400 && e.status < 500) {  // PR10: the server refused; nothing was committed
        if (live(o.ctl, g)) res.replaceChildren(errorBox(e));
        return;
      }
      return uncertain(o, g, e instanceof ApiError ? `the server answered ${e.status}` : "the response was lost");
    }
    const bad = o.check(r);
    v.flight = null;
    if (bad) return uncertain(o, g, bad);
    if (!live(o.ctl, g)) return;  // PR9/PR14: re-checked after the await
    if (prDirty(v, o.form)) {  // PR13: never discard another unsaved hold form silently
      res.replaceChildren(h("p", { class: "small notice", "data-testid": "hold-verified", text: o.done(r) + " Another hold form here has unsaved text, so the conversation was not refreshed." }),
        refreshBtn());
      return;
    }
    route();  // PR9/PR16: the existing automatic refresh, after a checked success only
  };
  const refreshBtn = () => {
    const btn = h("button", { type: "button", class: "secondary", "data-testid": "hold-refresh",
      text: prDirty(v, null) ? "Refresh conversation (unsaved text in hold forms will be lost)" : "Refresh conversation" });
    btn.addEventListener("click", () => { if (live(btn, gen)) route(); });
    return btn;
  };
  const uncertain = (o, g, why) => {  // PR11: keep the input, lock this detail, no retry, no route
    for (const s of o.scope) v.locked.add(s);
    box.dataset.locked = "1";
    if (!(state.nav === k.nav && state.wsEpoch === k.epoch && box.isConnected && g === gen)) return;
    const chk = h("button", { type: "button", class: "secondary", "data-testid": "hold-check", text: "Check what was recorded" });
    const out = h("div", { "data-testid": "hold-check-result" });
    chk.addEventListener("click", () => observe(o, chk, out));
    res.replaceChildren(h("p", { class: "small notice warn", role: "alert", "data-testid": "hold-unknown",
      text: `Outcome unknown (${why}). It may or may not have been saved. Your input is kept; this action stays locked and is not retried.` }),
      h("div", { class: "actions" }, chk), out);
  };
  const observe = async (o, chk, out) => {  // PR12: read-only; an observation is not proof of this click
    const g = gen;
    if (!live(chk, g)) return;
    chk.disabled = true;
    try {
      const c = await api("GET", `/api/brands/${k.b}/conversations/${k.conv}`);
      if (!live(chk, g)) return;
      if (!c || c.id !== k.conv || c.brand_id !== k.b || !Array.isArray(c.messages)) throw new Error("the conversation read did not match this conversation");
      const lines = [];
      if (o.kind === "discard") {
        const x = c.messages.filter(y => y.id === k.message);
        lines.push(x.length !== 1 || !x[0].hold ? "This reply's hold was not found in the current read; the outcome stays unknown."
          : x[0].hold.state === "discarded" ? `Observed now: this reply is discarded (${fmtDate(x[0].hold.discarded_at)}).`
          : `Observed now: this reply is not discarded (state: ${x[0].hold.state}). This does not prove the earlier request was not saved.`);
      } else {
        const p = c.messages.flatMap(y => (y.hold && y.hold.premises) || []).find(q => q.hold_id === o.root);
        if (!p) lines.push("The detail was not found in the current read; the outcome stays unknown.");
        else if (p.state === "held") lines.push("Observed now: not resolved. This does not prove the earlier request was not saved.");
        else {
          const how = p.resolution || {};
          lines.push(how.how === "confirmed and recorded" ? `Observed now: confirmed and recorded as fact ${how.fact_id} (${fmtDate(how.at)}).`
            : how.how === "workspace fact" ? `Observed now: clear because an existing workspace fact (${how.fact_id}, ${how.provenance}) matches. That is not a confirmation recorded for this detail.`
            : p.state === "placeholder" ? `Observed now: kept as a placeholder (${fmtDate(how.at)}). Not approved.` : `Observed now: ${p.state}.`);
          if (o.kind === "confirm" && how.how === "confirmed and recorded" && prStr(how.fact_id)) {
            const fs = await api("GET", `/api/brands/${k.b}/facts`);
            if (!live(chk, g)) return;
            const f = ((fs && fs.facts) || []).filter(x => x.id === how.fact_id && x.brand_id === k.b);
            const fz = o.frozen, same = f.length === 1 && f[0].category === fz.category && f[0].subject === fz.subject.trim()
              && f[0].statement === fz.statement.trim() && f[0].provenance === "founder_stated" && f[0].source_note === `confirmed from premise hold ${o.root}`;
            lines.push(f.length !== 1 ? "That fact was not found in the workspace facts read."
              : same ? "That fact's wording and provenance match what you submitted."
              : "That fact differs from what you submitted (it may come from another confirmation).");
          }
        }
      }
      lines.push("Observed now; this cannot prove it came from this click. The action stays locked until you refresh.");
      out.replaceChildren(...lines.map(t => h("p", { class: "small muted", "data-testid": "hold-observed", text: t })), refreshBtn());
    } catch (e) {
      if (e instanceof StaleNavigation || !live(chk, g)) return;
      out.replaceChildren(errorBox(e));
      chk.disabled = false;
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
      const owner = v.owners.get(p.hold_id);
      if (owner !== m.id) { li.append(h("span", { class: "muted", "data-testid": "hold-controls-elsewhere", text: ` · actions for this detail are on reply ${owner}` })); ul.append(li); continue; }
      const form = h("form", { class: "ctx", hidden: true, "data-testid": "confirm-form" });
      const cat = h("select", { name: "category" }, ["offering", "service", "location", "people", "pricing", "schedule", "policy", "other"].map(x => h("option", { value: x, text: x })));
      const subj = h("input", { type: "text", name: "subject", maxlength: 120, value: p.phrase, "aria-label": "Subject" });
      const stmt = h("input", { type: "text", name: "statement", maxlength: 1000, placeholder: `What is true about “${p.phrase}”?`, "aria-label": "Statement" });
      const save = h("button", { type: "submit", "data-testid": "confirm-save", text: "Record as a workspace fact" });
      form.append(cat, subj, stmt, save);
      const cat0 = cat.value;
      form.addEventListener("input", () => { form.dataset.dirty = (stmt.value.trim() || subj.value !== p.phrase || cat.value !== cat0) ? "1" : "0"; });
      form.addEventListener("change", () => form.dispatchEvent(new Event("input")));
      v.forms.add(form);
      state.guards.push(() => form.isConnected && form.dataset.dirty === "1");  // PR13: existing guard list, router unchanged
      form.addEventListener("submit", ev => { ev.preventDefault();
        const frozen = Object.freeze({ action: "confirm", category: cat.value, subject: subj.value, statement: stmt.value });  // PR5
        act({ kind: "confirm", ctl: save, form, root: p.hold_id, frozen, scope: [p.hold_id], url: `/api/brands/${b}/premise-holds/${p.hold_id}/resolve`, body: frozen,
          check: r => prCheckResolve(r, k, p, "confirm"),
          preview: `Recording “${frozen.subject}” as a founder-stated workspace fact and confirming “${p.phrase}” on ${where(p.hold_id)}. Observed in this view, not complete downstream impact. Confirming is not approval.`,
          done: r => `Confirmed and recorded as fact ${r.fact_id}; checked against this detail. Not approval.` }); });
      li.append(" ", h("button", { type: "button", class: "link", "data-testid": "hold-confirm", text: "Confirm and record…", onclick: () => { form.hidden = false; stmt.focus(); } }));
      if (p.state === "held") { const ph = h("button", { type: "button", class: "link", "data-testid": "hold-placeholder", text: "Use as placeholder" });
        ph.addEventListener("click", () => act({ kind: "placeholder", ctl: ph, form: null, root: p.hold_id, scope: [p.hold_id],
          url: `/api/brands/${b}/premise-holds/${p.hold_id}/resolve`, body: { action: "placeholder" }, check: r => prCheckResolve(r, k, p, "placeholder"),
          preview: `Keeping “${p.phrase}” as a placeholder on ${where(p.hold_id)}. Observed in this view, not complete downstream impact. A placeholder is not approval.`,
          done: r => r.state === "clear" ? `Kept as a placeholder; an existing workspace fact already clears “${p.phrase}” (not a new confirmation).` : `Kept as a placeholder; checked. Not approval.` }));
        li.append(" ", ph); }
      li.append(form);
    }
    ul.append(li);
  }
  box.append(ul);
  if (hv.state === "held" || hv.state === "placeholder") {
    const dis = h("button", { type: "button", class: "secondary", "data-testid": "hold-discard", text: "Discard this reply" });
    dis.addEventListener("click", () => act({ kind: "discard", ctl: dis, form: null, scope: [`msg:${m.id}`, ...hv.premises.map(p => p.hold_id)],
      url: `/api/brands/${b}/conversations/${conv.id}/messages/${m.id}/discard`, body: {}, check: r => prCheckDiscard(r, k, conv, m.id),
      preview: `Discarding reply ${m.id} only. Its details stay unresolved on any other reply that shows them. Observed in this view, not complete downstream impact.`,
      done: () => "Discarded; checked that only this reply changed." }));
    box.append(h("div", { class: "actions" }, dis));
  }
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
