// F4-D.1: read-only version browser (docs/F4D1_ACCEPTANCE.md). Functional only; no visual design. Nothing here writes.
"use strict";

function verBase(kind, b, p, id) {
  if (kind === "brand") return `/api/brands/${b}/versions/brand`;
  if (kind === "board") return p ? `/api/brands/${b}/projects/${p}/versions/moodboards/${id}` : `/api/brands/${b}/versions/moodboards/${id}`;
  return `/api/brands/${b}/projects/${p}/versions/${kind}`;
}

function verLabel(e) {
  const r = e.record || {};
  if (e.address.startsWith("plan:")) return `Plan ${r.number} · revision ${e.revision}`;
  if (e.address.startsWith("direction:")) return `Direction ${r.number} · revision ${e.revision}`;
  if (e.address.startsWith("brand:")) return `Version ${e.revision}`;
  return `Revision ${e.revision}`;
}

function verStanding(e) {
  const s = e.standing_now || {}, out = [];
  if (s.record_status) out.push(`record now ${s.record_status}`);
  if (s.board_state_label) out.push(`board now: ${s.board_state_label}`);
  if (s.is_current_work) out.push("current work");
  if (s.is_approved) out.push("approved");
  if (e.inconsistent) out.push("inconsistent history");
  if (e.available === false) out.push(`unavailable: ${e.unavailable_reason}`);
  return out.join(" · ");
}

// Flat, readable lines of a nested value: "path: value". Word changes read "- words" / "+ words".
function verLines(x, at = "", out = []) {
  if (Array.isArray(x) && x.length && x.every(y => y && typeof y === "object" && "op" in y)) {
    out.push(`${at}: ` + x.map(y => y.op === "=" ? `(${y.n} same)` : `${y.op} ${y.words.join(" ")}`).join(" "));
  } else if (x && typeof x === "object" && !Array.isArray(x)) {
    const ks = Object.keys(x);
    if (!ks.length) out.push(`${at}: (none)`);
    ks.forEach(k => verLines(x[k], at ? `${at}.${k}` : k, out));
  } else if (Array.isArray(x) && !x.length) out.push(`${at}: (none)`);
  else out.push(`${at}: ${typeof x === "string" ? x : JSON.stringify(x)}`);
  return out;
}

async function versionsDialog(kind, b, p, id, title) {
  // D.1R: requests are guarded. Each kind of request (page, view, comparison) has its own sequence; only the latest answer of a kind is
  // drawn, and its error only while it is the latest. One older-page request at a time. Nothing is drawn after the dialog closed.
  const base = verBase(kind, b, p, id), entries = [], seen = new Set();
  let alive = true, next = null, paging = false, vseq = 0, cseq = 0;
  const listMsg = h("div", { "aria-live": "polite" }), viewMsg = h("div", { "aria-live": "polite" }), cmpMsg = h("div", { "aria-live": "polite" });
  const list = h("ol", { class: "list", "data-testid": "ver-list" }), viewBody = h("div", {}), view = h("section", { "data-testid": "ver-view" }, viewMsg, viewBody);
  const selA = h("select", { id: "ver-a", "aria-label": "Compare from" }), selB = h("select", { id: "ver-b", "aria-label": "Compare to" });
  const more = h("button", { type: "button", class: "secondary", id: "ver-older", text: "Older versions", hidden: true });
  const head = h("p", { class: "small", "data-testid": "ver-pointers" });
  const shown = (box, e) => { if (!(e instanceof StaleNavigation)) box.replaceChildren(errorBox(e)); };
  const evText = ev => `${ev.action}${ev.status_then ? " (" + ev.status_then + ")" : ""}${ev.changed_fields ? ": " + ev.changed_fields.join(", ") : ""}${ev.detail ? " · " + ev.detail : ""} · ${fmtDate(ev.at)}`;
  const show = async (address) => {
    const my = ++vseq;
    try {
      const x = await api("GET", `${base}/at?address=${encodeURIComponent(address)}`);
      if (!alive || my !== vseq) return;
      viewMsg.replaceChildren();
      const pics = Object.values((x.permissions_now || {}).pictures || {}), refs = Object.values((x.permissions_now || {}).references || {});
      viewBody.replaceChildren(h("h4", { text: `${verLabel(x)} (read only)` }),
        x.warning ? h("p", { class: "error", text: x.warning }) : null, x.note ? h("p", { class: "notice", text: x.note }) : null,
        pics.length || refs.length ? h("ul", { class: "small", "data-testid": "ver-permissions" },
          pics.map(u => h("li", { "data-picture": u.id, "data-available": u.available ? "yes" : "no", text: u.available ? `Picture ${u.id}: available (${u.label || "no label"})` : `Picture ${u.id}: not shown, ${u.unavailable_reason}` })),
          refs.map(u => h("li", { "data-reference": u.key, "data-available": u.available ? "yes" : "no", text: u.available ? `Reference ${u.key}: available` : `Reference ${u.key}: not shown, ${u.unavailable_reason}` }))) : null,
        x.content ? h("pre", { class: "small", "data-testid": "ver-content", text: verLines(x.content).join("\n") }) : null);
    } catch (e) { if (alive && my === vseq) shown(viewMsg, e); }
  };
  const allEvents = (e, ul, btn) => async () => {  // every event of one revision, page by page, one request at a time
    if (btn.disabled) return;
    btn.disabled = true;
    try {
      const got = [];
      let after = null;
      do {
        const pg = await api("GET", `${base}/events?address=${encodeURIComponent(e.address)}${after !== null ? `&after=${after}` : ""}`);
        if (!alive) return;
        got.push(...pg.events); after = pg.next_after;
      } while (after !== null);
      ul.replaceChildren(...got.map(ev => h("li", { "data-event": ev.address, text: evText(ev) })));
      btn.remove();
    } catch (x) { if (alive) shown(listMsg, x); btn.disabled = false; }
  };
  const paint = () => {
    list.replaceChildren(...entries.map(e => {
      const ul = h("ul", { class: "small" }, e.events.map(ev => h("li", { "data-event": ev.address, text: evText(ev) })));
      const extra = e.events_total > e.events.length ? h("button", { type: "button", class: "link small", "data-all-events": e.address, text: `Show all ${e.events_total} events` }) : null;
      if (extra) extra.addEventListener("click", allEvents(e, ul, extra));
      return h("li", { "data-address": e.address },
        h("span", {}, h("strong", { text: verLabel(e) }), ` · ${verStanding(e)} · ${fmtDate(e.created_at)}`), ul, extra,
        h("button", { type: "button", class: "link", "data-view": e.address, text: "View", onclick: () => show(e.address) }));
    }));
    for (const s of [selA, selB]) {
      const keep = s.value;
      s.replaceChildren(...entries.filter(e => e.available !== false && !e.inconsistent).map(e => h("option", { value: e.address, text: verLabel(e) })));
      if (keep) s.value = keep;
    }
    more.hidden = next === null;
  };
  const load = async () => {
    if (paging || !alive) return;
    paging = true; more.disabled = true;
    try {
      const pg = await api("GET", base + (next !== null ? `?before=${next}` : ""));
      if (!alive) return;
      listMsg.replaceChildren();
      for (const e of pg.entries) if (!seen.has(e.address)) { seen.add(e.address); entries.push(e); }
      next = pg.next_before;
      head.textContent = `Current work: ${pg.pointers.current_work || "none"} · Approved: ${pg.pointers.approved || "none"} · ${pg.total} versions`;
      paint();
    } catch (e) { if (alive) shown(listMsg, e); }
    finally { paging = false; more.disabled = false; }
  };
  more.addEventListener("click", load);
  const result = h("div", {}), diff = h("section", { "data-testid": "ver-diff" }, cmpMsg, result);
  const cmp = h("button", { type: "button", id: "ver-compare", text: "Compare", onclick: async () => {
    const my = ++cseq;
    try {
      const d = await api("GET", `${base}/compare?a=${encodeURIComponent(selA.value)}&b=${encodeURIComponent(selB.value)}`);
      if (!alive || my !== cseq) return;
      cmpMsg.replaceChildren();
      const lines = verLines(d.differences).filter(l => !l.endsWith(": (none)") && !l.endsWith(": null"));
      result.replaceChildren(h("h4", { text: `Differences from ${d.a} to ${d.b}` }), h("pre", { class: "small", text: lines.length ? lines.join("\n") : "No differences." }));
    } catch (e) { if (alive && my === cseq) shown(cmpMsg, e); }
  } });
  const dlg = h("dialog", { class: "cw-dialog wide", "data-testid": "versions" }, h("h3", { text: `Versions: ${title}` }),
    h("p", { class: "small muted", text: "Read only. Every revision and every approval, supersession or discard is kept. Pictures are shown by today's permission." }),
    head, listMsg, list, more, h("div", { class: "actions" }, selA, selB, cmp), diff, view,
    h("form", { method: "dialog" }, h("button", { type: "submit", text: "Close" })));
  dlg.addEventListener("close", () => { alive = false; dlg.remove(); });
  document.body.append(dlg); dlg.showModal();
  await load();
  if (alive && entries.length > 1) { selA.value = entries[1].address; selB.value = entries[0].address; }
  return dlg;
}

function versionsButton(kind, b, p, id, title) {
  return h("button", { type: "button", class: "secondary", "data-versions": kind, text: "Versions", onclick: () => versionsDialog(kind, b, p, id, title) });
}
