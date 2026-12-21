// Content Warrior F4-C.2 and F4-C.3: moodboards (docs/F4C2_ACCEPTANCE.md, docs/F4C3_ACCEPTANCE.md). Vanilla JS after app.js, consult.js and plan.js (uses h, api, render, pageHead, errorBox,
// dialog, clone, FMT, fmtDate, newItemId, openSourceDialog, creditText, assetBase, contextFor, wsChip, state).
// Safety rule as in app.js: data is written with textContent / DOM properties only.
// The page keeps no record of its own: boards, pictures and permissions come from their routes. Work on screen is discarded only by an explicit choice (L2).
// Pages ask for previews only (L6). Nothing here is suggested, recognised, scored or ranked.
"use strict";

const MB_LANGUAGE = ["composition", "framing", "lighting", "colour", "atmosphere", "texture", "movement", "typography"];
const MB_STANCE = { take: "Take", avoid: "Avoid", unsure: "Unsure" };
const MB_SIZES = { S: "Small", M: "Medium", L: "Large" };
// replaceChildren writes the word "null" for an absent part; this leaves it out, as h() does.
const mbPut = (el, ...kids) => el.replaceChildren(...kids.flat(Infinity).filter(x => x !== null && x !== undefined && x !== false));
const MB_COLOUR = { founder: "Chosen by you", brand: "Brand record", measured: "Measured: mean colour of a reference shot", picked: "Picked by you from a picture, not measured" };
const MB_GONE = { withdrawn: "Permission withdrawn: picture hidden", deleted: "Picture permanently deleted" };
const MB_MAX = 60;
const mbCap = s => s.charAt(0).toUpperCase() + s.slice(1);
const mbPlural = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
const mbCarry = {};  // board id -> items to bring back from an earlier revision (in this page only)

const mbUnload = e => { if (state.leave && state.leave()) e.preventDefault(); };  // registered when a board is opened for editing, so other pages load and leave as before

function mbBase(b, p) { return p ? `/api/brands/${b}/projects/${p}` : `/api/brands/${b}`; }
function mbHash(b, p, extra) { return `#/moodboards?brand=${b}${p ? `&project=${p}` : "&scope=workspace"}${extra || ""}`; }
function mbStateTag(x) {
  const t = x.state === "approved" ? `Approved (revision ${x.approved_revision})` : x.state === "approved_edited_since" ? `Approved at revision ${x.approved_revision}, edited since (now ${x.current_revision})`
    : x.state === "set_aside" ? "Set aside" : `Exploring · revision ${x.current_revision}`;
  return h("span", { class: "tag", "data-testid": "mb-state", "data-state": x.state, text: t });
}
function mbImg(src, alt) {
  const img = h("img", { src, alt, loading: "lazy", draggable: "false" });
  img.addEventListener("error", () => img.replaceWith(h("div", { class: "ph", "data-unavailable": "error", text: "Picture not available" })));
  return img;
}
// A picture in its frame. A crop is only a way of looking: the whole file stays as it is.
function mbFrame(img, crop, w, hh) {
  const box = h("div", { class: "mb-pic" }), c = crop || { x: 0, y: 0, w: 1, h: 1 };
  const shape = (a, b) => { box.style.aspectRatio = `${a * c.w} / ${b * c.h}`; };
  if (w && hh) shape(w, hh); else { shape(16, 9); img.addEventListener("load", () => shape(img.naturalWidth, img.naturalHeight), { once: true }); if (img.naturalWidth) shape(img.naturalWidth, img.naturalHeight); }
  Object.assign(img.style, { width: `${100 / c.w}%`, left: `${-100 * c.x / c.w}%`, top: `${-100 * c.y / c.h}%` });
  box.append(img);
  return box;
}
function mbSwatch(hex) { const s = h("span", { class: "mb-sw", title: hex }); if (HEX.test(hex)) s.style.backgroundColor = hex; return s; }
function mbColourText(c) { return `${c.hex}${c.name ? " " + c.name : ""} · ${MB_COLOUR[c.source.kind]}${c.source.kind === "brand" ? `, version ${c.source.version}` : ""}`; }
function mbEvKey(l) { return `${l.asset_id}/${l.job_id}/${l.ref}`; }

// What an item is called in lists and messages. `V` = a board answer (its pictures and references).
function mbItemName(it, V) {
  if (it.kind === "text") return `“${it.text.slice(0, 40)}${it.text.length > 40 ? "…" : ""}”`;
  if (it.kind === "palette") return `colours ${(it.colours || []).slice(0, 3).map(c => c.hex).join(", ") || "(none yet)"}`;
  if (it.kind === "frame") { const r = V.references[it.link.asset_id]; return `reference frame ${it.link.ref}${r ? " of " + r.file : ""}`; }
  const u = V.images[it.image_id];
  return `picture ${u ? u.original_filename : it.image_id}`;
}
// Source label of a picture item: [label, what is stated, why it cannot be shown]
function mbSource(it, V) {
  if (it.kind === "frame") {
    const r = V.references[it.link.asset_id];
    return ["Measured reference frame", r ? creditText(r.permission) : "", r && !r.available ? (r.permission.state === "withdrawn" ? "withdrawn" : "deleted") : null];
  }
  const u = V.images[it.image_id];
  return u ? [u.label, (u.still ? `frame ${u.still.frame} of ${u.still.file_name}, taken by you · ` : "uploaded by you · ") + creditText(u.permission), u.unavailable_reason] : ["Picture", "", null];
}
function mbPicture(it, V, b, p, make) {
  const [label, , gone] = mbSource(it, V);
  if (gone) return h("div", { class: "ph", "data-unavailable": gone, text: MB_GONE[gone] });
  if (it.kind === "frame") {
    const e = V.evidence[mbEvKey(it.link)];
    if (!e || !e.jpg) return h("div", { class: "ph", text: "Reference frame not available" });
    return mbFrame(make(`${assetBase(b, p, it.link.asset_id)}/jobs/${it.link.job_id}/frames/${e.jpg}`, label), it.crop);
  }
  const u = V.images[it.image_id];
  if (!u.copies.includes("preview")) return h("div", { class: "ph", "data-no-preview": u.id, text: "No preview yet: this picture is from an earlier version. Select it to make one." });
  return mbFrame(make(`${mbBase(b, p)}/board-images/${u.id}?copy=preview`, label), it.crop, u.width, u.height);
}

// ---------- page ----------
async function moodboardsPage(m) {
  const params = new URLSearchParams(m[1] || ""), ctx = await contextFor(params);
  const head = pageHead("Creative exploration", "Moodboards", "Collect what it should feel and look like, and say what exactly to take from it. Optional: nothing waits for a board.");
  if (!ctx.all.length) return noWorkspace(head);
  const { brandId: b, projects, projectId } = ctx, p = params.get("scope") === "workspace" ? null : projectId || null;
  const go = v => { location.hash = mbHash(b, v === "" ? null : v); };
  const selectors = h("div", { class: "selectors" }, h("div", {}, h("span", { class: "label", text: "Workspace" }), wsChip()),
    h("label", {}, h("span", { class: "label", text: "Boards of" }), h("select", { id: "mb-place", onchange: e => go(e.target.value) },
      h("option", { value: "", selected: !p, text: "The whole workspace (no project)" }), projects.map(x => h("option", { value: x.id, selected: x.id === p, text: `Project: ${x.name}` })))));
  const id = params.get("board"), cmp = params.get("compare");
  if (cmp) return render(selectors, await mbComparePage(b, p, cmp));
  if (!id) return render(head, selectors, await mbIndex(b, p));
  const url = `${mbBase(b, p)}/moodboards/${encodeURIComponent(id)}`, rev = params.get("revision");
  const [board, brand] = await Promise.all([api("GET", url + (rev ? `?revision=${encodeURIComponent(rev)}` : "")), api("GET", `/api/brands/${b}`)]);
  const E = new MoodEditor({ b, p, projects, brand, board, ro: !!rev });
  window.addEventListener("beforeunload", mbUnload); state.leave = () => E.dirty ? `the moodboard “${E.work.title || "untitled"}”` : null;
  state.guards.push(() => E.dirty);
  render(selectors, E.root);
}

// CW-PARALLEL-MOODBOARD-PORTFOLIO-01 (docs/MBP01_ACCEPTANCE.md P1–P11): the index shows only rows whose identity, scope and standing match what the list producer
// (cw/moodboards.py list/_head) emits. Search and standing filters are local to the returned rows: producer order, no ranking, no extra request.
const MBP_ID = /^mb_[0-9a-f]{16}$/, MBP_IMG = /^im_[0-9a-f]{16}$/;
const MBP_STANDING = [["all", "Any standing"], ["exploring", "Exploring"], ["approved", "Approved, unchanged since"], ["approved_edited_since", "Approved, edited since"], ["set_aside", "Set aside"]];
const mbpObj = x => !!x && typeof x === "object" && !Array.isArray(x);
const mbpRev = n => Number.isSafeInteger(n) && n >= 1;
const mbpText = (s, max, req) => typeof s === "string" && [...s].length <= max && (!req || s.trim() !== "");
function mbpStanding(x) {
  const c = x.current_revision, a = x.approved_revision;
  if (!mbpRev(c)) return false;
  if (x.state === "exploring") return a === null;
  if (x.state === "approved") return a === c;
  if (x.state === "approved_edited_since") return mbpRev(a) && a < c;
  if (x.state === "set_aside") return a === null || (mbpRev(a) && a <= c);
  return false;
}
// One producer row → a row safe to show, or null. Covers: only well-formed entries become preview URLs; the rest are counted.
function mbpRow(x, b, p) {
  if (!mbpObj(x) || typeof x.id !== "string" || !MBP_ID.test(x.id) || x.brand_id !== b || x.project_id !== (p || null)) return null;
  if (!mbpStanding(x) || !mbpText(x.title, 120, true) || !mbpText(x.intent, 600, false) || !Number.isSafeInteger(x.items) || x.items < 0 || !Array.isArray(x.covers)) return null;
  const d = x.derived_from;
  if (d !== null && !(mbpObj(d) && typeof d.board === "string" && MBP_ID.test(d.board) && mbpRev(d.revision))) return null;
  const head = x.covers.slice(0, 4), covers = head.filter(c => mbpObj(c) && typeof c.image_id === "string" && MBP_IMG.test(c.image_id) && mbpText(c.label, 200, true));
  return { id: x.id, state: x.state, current_revision: x.current_revision, approved_revision: x.approved_revision, title: x.title, intent: x.intent, items: x.items,
    derived_from: d ? { board: d.board, revision: d.revision } : null, covers: covers.map(c => ({ image_id: c.image_id, label: c.label })), badCovers: head.length - covers.length + Math.max(0, x.covers.length - 4) };
}
// The reply → { rows, omitted } or null when the envelope itself is unreadable. Every row sharing a duplicated id is left out (ambiguous).
function mbpRows(reply, b, p) {
  if (!mbpObj(reply) || !Array.isArray(reply.boards)) return null;
  const n = new Map();
  for (const x of reply.boards) if (mbpObj(x) && typeof x.id === "string") n.set(x.id, (n.get(x.id) || 0) + 1);
  const rows = reply.boards.map(x => (mbpObj(x) && n.get(x.id) === 1 ? mbpRow(x, b, p) : null)).filter(Boolean);
  return { rows, omitted: reply.boards.length - rows.length };
}

async function mbIndex(b, p) {
  const url = `${mbBase(b, p)}/moodboards`, nav = state.nav, epoch = state.wsEpoch, picked = new Set();
  let got = null, failure = null;
  try { got = mbpRows(await api("GET", url), b, p); } catch (x) { if (x instanceof StaleNavigation || x.status === 401) throw x; failure = x; }
  if (nav !== state.nav || epoch !== state.wsEpoch) throw new StaleNavigation();  // P9: a newer route or workspace owns the page
  const status = h("div", { "aria-live": "polite" });
  const title = h("input", { type: "text", id: "mb-new-title", maxlength: 120, placeholder: "e.g. Warm and slow", "aria-label": "Title of the new board" });
  const create = h("form", { class: "mb-new", onsubmit: async e => {
    e.preventDefault();
    if (!title.value.trim()) { title.focus(); return mbPut(status, errorBox({ message: "Give the board a title. Everything else can stay empty." })); }
    try { const made = await api("POST", url, { content: { title: title.value } }); if (nav === state.nav) location.hash = mbHash(b, p, `&board=${made.id}`); } catch (x) { if (nav === state.nav) mbPut(status, errorBox(x)); }
  } }, title, h("button", { type: "submit", id: "mb-create", text: "New board" }));
  const bar = h("div", { class: "mb-bar" }, create);
  if (!got) return h("div", { "data-testid": "mb-index" }, bar, status,
    h("p", { class: "error", role: "alert", "data-testid": "mb-unavailable", text: `The list of boards could not be read${failure && failure.message ? ` (${String(failure.message).slice(0, 200)})` : ""}. Nothing is shown rather than a guess. You can still start a new board.` }));
  const { rows, omitted } = got, byId = new Map(rows.map(x => [x.id, x]));
  const omittedNote = omitted ? h("p", { class: "small muted", "data-testid": "mb-omitted", text: `${mbPlural(omitted, "board")} in the reply could not be read safely and ${omitted === 1 ? "is" : "are"} not shown.` }) : null;
  if (!rows.length) return h("div", { "data-testid": "mb-index" }, bar, status, omitted
    ? h("p", { class: "empty", "data-testid": "mb-none-readable", text: "No board here could be shown." }) : h("p", { class: "empty", text: "No boards here yet." }), omittedNote);
  const cmp = h("button", { type: "button", class: "secondary", id: "mb-compare", disabled: true, text: "Compare", onclick: () => {
    const ids = [...picked].filter(i => byId.has(i));
    if (ids.length >= 2 && ids.length <= 4) location.hash = mbHash(b, p, `&compare=${ids.join("-")}`);
  } });
  const cmpState = () => { cmp.disabled = picked.size < 2 || picked.size > 4; cmp.textContent = picked.size ? `Compare (${picked.size})` : "Compare"; };
  const card = x => h("li", { class: "mb-card", "data-board": x.id },
    h("a", { href: mbHash(b, p, `&board=${x.id}`), class: "mb-card-open" },
      h("div", { class: "mb-covers" }, x.covers.length ? x.covers.map(c => h("figure", {}, mbFrame(mbImg(`${mbBase(b, p)}/board-images/${c.image_id}?copy=preview`, c.label), { x: 0, y: 0, w: 1, h: 1 }, 4, 3), h("figcaption", { text: c.label })))
        : h("div", { class: "ph", text: x.badCovers ? "Picture entry not readable: nothing shown" : x.items ? "No picture to show" : "Empty board" }),
        x.covers.length && x.badCovers ? h("div", { class: "ph", "data-testid": "mb-bad-covers", text: `${x.badCovers} picture ${x.badCovers === 1 ? "entry" : "entries"} not readable: not shown` }) : null),
      h("strong", { class: "mb-card-title", text: x.title })),
    h("p", { class: "small" }, mbStateTag(x), " ", mbPlural(x.items, "item")),
    x.intent ? h("p", { class: "small", text: x.intent }) : null,
    x.derived_from ? h("p", { class: "small muted", text: `Alternative of ${(byId.get(x.derived_from.board) || { title: "a workspace board" }).title}, revision ${x.derived_from.revision}` }) : null,
    h("label", { class: "inline small" }, h("input", { type: "checkbox", "data-compare": x.id, checked: picked.has(x.id), onchange: e => {
      e.target.checked ? picked.add(x.id) : picked.delete(x.id); cmpState(); } }), " Compare"));
  // P7: local find and standing filter
  const find = h("input", { type: "search", id: "mb-find", maxlength: 120, placeholder: "Title or intent", "aria-label": "Find boards by title or intent" });
  const standing = h("select", { id: "mb-standing", "aria-label": "Standing" }, MBP_STANDING.map(([v, t]) => h("option", { value: v, text: t })));
  const reset = h("button", { type: "button", class: "link", id: "mb-reset", text: "Show all" });
  const count = h("p", { class: "small muted", "data-testid": "mb-count", "aria-live": "polite" }), note = h("p", { class: "small", "data-testid": "mb-hidden-cleared", "aria-live": "polite" });
  const list = h("div", { "data-testid": "mb-list" });
  const draw = () => {
    const q = find.value.trim().toLocaleLowerCase(), st = standing.value;
    const shown = rows.filter(x => (st === "all" || x.state === st) && (!q || x.title.toLocaleLowerCase().includes(q) || x.intent.toLocaleLowerCase().includes(q)));
    const vis = new Set(shown.map(x => x.id)), cleared = [...picked].filter(i => !vis.has(i));
    cleared.forEach(i => picked.delete(i)); cmpState();  // P8: no hidden board stays chosen for comparison
    note.textContent = cleared.length ? `${mbPlural(cleared.length, "board")} no longer shown ${cleared.length === 1 ? "was" : "were"} taken out of the comparison choice.` : "";
    const filtered = !!q || st !== "all";
    count.textContent = filtered ? `Showing ${shown.length} of ${mbPlural(rows.length, "board")}.` : `${mbPlural(rows.length, "board")}.`;
    reset.hidden = !filtered;
    const open = shown.filter(x => x.state !== "set_aside"), aside = shown.filter(x => x.state === "set_aside");
    if (!shown.length) return mbPut(list, h("p", { class: "empty", "data-testid": "mb-no-match", text: `No board matches this search and standing. There are ${mbPlural(rows.length, "board")} here: “Show all” brings them back.` }));
    mbPut(list, open.length ? h("ul", { class: "mb-cards" }, open.map(card)) : st === "set_aside" ? null : h("p", { class: "empty", text: "No board outside “Set aside” matches." }),
      aside.length ? (st === "set_aside" ? h("ul", { class: "mb-cards" }, aside.map(card)) : h("details", { open: filtered }, h("summary", { text: `Set aside (${aside.length})` }), h("ul", { class: "mb-cards" }, aside.map(card)))) : null);
  };
  find.addEventListener("input", draw); standing.addEventListener("change", draw);
  reset.addEventListener("click", () => { find.value = ""; standing.value = "all"; draw(); find.focus(); });
  draw();
  return h("div", { "data-testid": "mb-index" }, h("div", { class: "mb-bar" }, create, rows.length > 1 ? cmp : null, rows.length > 1 ? h("span", { class: "small muted", text: "Choose two to four boards to see them side by side." }) : null), status,
    h("div", { class: "mb-bar", "data-testid": "mb-filter" }, h("label", {}, h("span", { class: "label", text: "Find" }), find), h("label", {}, h("span", { class: "label", text: "Standing" }), standing), reset), count, note, omittedNote, list);
}

// ---------- one board ----------
class MoodEditor {
  constructor(o) {
    Object.assign(this, o);
    this.nav = state.nav; this.imgs = new Map(); this.stages = new Map(); this.sel = null; this.mode = null; this.pending = null; this.busy = false; this.auth = false;
    this.live = h("div", { class: "visually-hidden", "aria-live": "polite", "data-testid": "mb-live" });
    this.bar = h("div", { class: "cs-status", "data-testid": "mb-status" }); this.msg = h("div", { "data-testid": "mb-msg", "aria-live": "polite" });
    this.top = h("section", { class: "mb-top" }); this.tools = h("div", { class: "mb-bar" }); this.panel = h("div", {}); this.canvas = h("div", { class: "mb-canvas", "data-testid": "mb-canvas" });
    this.side = h("aside", { class: "mb-side", "data-testid": "mb-inspector", "aria-label": "Selected item" });
    this.root = h("div", { class: "mb", "data-testid": "mb-root" }, this.bar, this.msg, this.live, this.top, this.tools, this.panel, h("div", { class: "mb-work" }, this.canvas, this.side));
    this.adopt(this.board);
    const back = this.ro ? null : mbCarry[this.board.id];
    if (back) {
      delete mbCarry[this.board.id];
      for (const { it, V } of back) if (this.work.items.length < MB_MAX && !this.work.items.some(x => x.id === it.id)) {
        this.work.items.push({ ...it, section: this.work.sections.some(s => s.id === it.section) ? it.section : null }); this.learn(V); this.sel = it.id;
      }
      mbPut(this.msg, h("div", { class: "notice", "data-testid": "mb-carried", text: back[0].text || "Brought back from an earlier revision. Save the board to keep it." }));
    }
    this.draw();
    if (!this.ro) this.acceptDrops();
  }
  get url() { return `${mbBase(this.b, this.p)}/moodboards/${this.board.id}`; }
  // F4-C.3: inside a conversation the same editor stays while the conversation around it is drawn again; `host` then replaces the address bar.
  get alive() { return this.host ? !!state.inline && state.inline.E === this : this.nav === state.nav; }
  to(p, id) { if (this.host) this.host.show(p, id); else location.hash = mbHash(this.b, p, `&board=${id}`); }
  here(id, rev) { return { href: mbHash(this.b, this.p, `&board=${id}${rev ? `&revision=${rev}` : ""}`), onclick: e => { if (this.host && !e.metaKey && !e.ctrlKey) { e.preventDefault(); this.host.show(this.p, id, rev); } } }; }
  learn(V) { for (const k of ["images", "references", "evidence"]) this.V[k] = { ...this.V[k], ...V[k] }; }
  adopt(board) {  // the stored board becomes what is on screen
    this.board = board; this.base = board.revision; this.work = clone(board.content); this.saved = JSON.stringify(this.payload());
    this.V = { images: { ...(this.V || {}).images, ...board.images }, references: { ...(this.V || {}).references, ...board.references }, evidence: { ...(this.V || {}).evidence, ...board.evidence } };
  }
  payload() {  // what would be stored: an emptied note is no note
    const ct = clone(this.work);
    for (const k of Object.keys(ct.language)) if (!ct.language[k].text.trim() && !ct.language[k].locked) delete ct.language[k];
    ct.language = Object.fromEntries(MB_LANGUAGE.filter(k => ct.language[k]).map(k => [k, ct.language[k]]));
    return ct;
  }
  get dirty() { return !this.ro && (JSON.stringify(this.payload()) !== this.saved || !!(this.pending && this.pending.text)); }
  item(id) { return this.work.items.find(x => x.id === id) || null; }
  savedLock(id) { const x = JSON.parse(this.saved).items.find(i => i.id === id); return !!(x && x.locked); }
  name(it) { return mbItemName(it, this.V); }
  say(t) { this.live.textContent = t; }
  changed() { if (this.saveBtn) this.drawBar(); }
  // Redraws with the focus kept on the same control.
  keep(fn) {
    const was = document.activeElement, k = was && was.dataset ? was.dataset.k : null, text = was && (was.type === "text" || was.type === "textarea"), at = text ? [was.selectionStart, was.selectionEnd] : null;
    fn();
    const el = k && this.root.querySelector(`[data-k="${CSS.escape(k)}"]`);
    if (el && el !== document.activeElement) { el.focus({ preventScroll: true }); if (at && el.setSelectionRange) el.setSelectionRange(...at); }
  }
  draw() { this.drawBar(); this.drawTop(); this.drawTools(); this.drawCanvas(); this.drawSide(); }
  redraw() { const d = this.side.querySelector(".mb-arrange"); if (d) this.more = d.open; this.keep(() => { this.drawCanvas(); this.drawSide(); }); this.changed(); }

  // ----- status
  drawBar() {
    const B = this.board, aside = B.state === "set_aside", d = this.dirty, n = B.revision, btn = (id, text, fn, o) => h("button", { type: "button", id, "data-k": id, text, onclick: fn, ...(o || {}) });
    const left = B.content.items.filter(it => it.kind === "image" ? !(this.V.images[it.image_id] || {}).may_be_exported : it.kind === "frame" ? !this.V.references[it.link.asset_id].available || this.V.references[it.link.asset_id].permission.share !== "yes" : false).length;
    const exp = h("details", { class: "mb-menu" }, h("summary", { "data-k": "mb-export", text: `Export revision ${n}` }), h("div", { class: "mb-menu-in" },
      h("p", { class: "small", "data-testid": "mb-export-note", text: left ? `${mbPlural(left, "picture")} will be left out of the file for revision ${n}: not marked as allowed outside (Source and permission).` : `All pictures of revision ${n} may be shown outside.` }),
      d ? h("p", { class: "small", text: "Your unsaved changes are not part of it." }) : null,
      h("a", { class: "button secondary", id: "mb-export-html", href: `${this.url}/export.html?revision=${n}`, target: "_blank", rel: "noopener", text: "HTML, printable" }), " ",
      h("a", { class: "button secondary", id: "mb-export-json", href: `${this.url}/export.json?revision=${n}`, download: `moodboard-revision-${n}.json`, text: "JSON, without pictures" })));
    const acts = [];
    if (this.ro) {
      acts.push(h("a", { class: "button", id: "mb-to-current", ...this.here(B.id), text: B.is_current ? "Edit this board" : `Open the current revision (${B.current_revision})` }));
      if (!B.is_current && !aside) acts.push(btn("mb-restore", `Restore as revision ${B.current_revision + 1}`, () => this.restore([]), { class: "secondary" }));
      if (!B.is_current) acts.push(h("a", { class: "button secondary", id: "mb-compare-current", href: mbHash(this.b, this.p, `&compare=${B.id}.${n}-${B.id}`), text: "Compare with the current one" }));
    } else {
      this.saveBtn = btn("mb-save", this.busy ? "Saving…" : "Save", () => this.save(), { disabled: !d || this.busy || aside });
      acts.push(this.saveBtn);
      if (aside) acts.push(btn("mb-reopen", "Reopen", () => this.decide("reopened", "Reopen this board", "It can be changed again.")));
      else {
        if (!B.is_approved) acts.push(btn("mb-approve", `Approve revision ${n}`, () => this.decide("approved", `Approve revision ${n}`, "Approval belongs to this revision only. Later changes do not extend it, and you can keep working."), { class: "secondary", disabled: d }));
        acts.push(h("details", { class: "mb-menu" }, h("summary", { "data-k": "mb-more", id: "mb-more", text: "More" }), h("div", { class: "mb-menu-in" },
          btn("mb-duplicate", "Duplicate as alternative", () => this.duplicate(), { class: "link", disabled: d }),
          B.approved_revision ? btn("mb-unapprove", `Withdraw approval of revision ${B.approved_revision}`, () => this.decide("approval_withdrawn", "Withdraw approval", `Revision ${B.approved_revision} is no longer approved. It stays in the history.`, B.approved_revision), { class: "link" }) : null,
          btn("mb-aside", "Set aside", () => this.decide("set_aside", "Set this board aside", "It stays readable and can be reopened. Your reason is kept."), { class: "link", disabled: d }),
          d ? h("p", { class: "small muted", text: "Save first to duplicate, approve or set aside." }) : null)));
      }
    }
    acts.push(btn("mb-history", "History", () => this.history(), { class: "secondary" }), versionsButton("board", this.b, this.p, B.id, this.work.title || "board"), exp);
    const open = [...this.bar.querySelectorAll("details")].map(x => x.open);
    this.keep(() => mbPut(this.bar,
      h("div", { class: "cs-status-text" }, this.host ? h("a", { class: "small", id: "mb-own-page", href: mbHash(this.b, this.p, `&board=${B.id}${this.ro ? `&revision=${n}` : ""}`), text: "Open on its own page" }) : h("a", { class: "small", href: mbHash(this.b, this.p), text: "All boards" }), " ", h("strong", { text: this.ro ? `${this.work.title} · revision ${n}` : this.work.title || "Untitled" }), " ", mbStateTag(B), " ",
        B.approved_revision && B.approved_revision !== n ? h("a", { class: "small", id: "mb-see-approved", ...this.here(B.id, B.approved_revision), text: `See approved revision ${B.approved_revision}` }) : null, " ",
        h("span", { class: "unsaved", "data-testid": "mb-unsaved", text: d ? "Unsaved changes" : "" })),
      h("div", { class: "actions" }, acts)));
    [...this.bar.querySelectorAll("details")].forEach((x, i) => { x.open = !!open[i]; });
  }

  // ----- title, intent, visual language
  drawTop() {
    const W = this.work, ro = this.ro;
    if (ro) return mbPut(this.top,
      h("div", { class: "notice", "data-testid": "mb-readonly", text: `Revision ${this.board.revision}, saved ${fmtDate(this.board.saved_at)}. Read only. Pictures follow today's permissions, also here.` }),
      h("h1", { text: W.title }), textOr(W.intent, "No intent written."),
      ...MB_LANGUAGE.filter(k => W.language[k]).map(k => h("p", { "data-language": k }, h("strong", { text: mbCap(k) + ": " }), h("span", { class: "pre", text: W.language[k].text }))));
    const note = k => {
      const x = W.language[k];
      return h("div", { class: "mb-note", "data-language": k }, h("label", { class: "label", for: `mb-lang-${k}`, text: mbCap(k) }),
        h("textarea", { id: `mb-lang-${k}`, "data-k": `lang-${k}`, rows: 2, maxlength: 1000, disabled: !!x.locked, value: x.text, oninput: e => { x.text = e.target.value; this.changed(); } }),
        this.lockButton(`lang-${k}`, x, () => !!((JSON.parse(this.saved).language[k] || {}).locked), () => this.keep(() => this.drawTop())));
    };
    const rest = MB_LANGUAGE.filter(k => !W.language[k]);
    mbPut(this.top,
      h("input", { type: "text", id: "mb-title", class: "mb-title", "data-k": "title", maxlength: 120, value: W.title, "aria-label": "Title", oninput: e => { W.title = e.target.value; this.changed(); } }),
      h("textarea", { id: "mb-intent", "data-k": "intent", rows: 2, maxlength: 600, value: W.intent, "aria-label": "Intent", placeholder: "What does this board argue for? (optional)", oninput: e => { W.intent = e.target.value; this.changed(); } }),
      h("div", { class: "mb-notes" }, MB_LANGUAGE.filter(k => W.language[k]).map(note)),
      rest.length ? h("p", { class: "mb-chips small" }, "Visual language: ", rest.map(k => h("button", { type: "button", class: "mb-chip", "data-add-language": k, "data-k": `add-${k}`, text: "+ " + mbCap(k), onclick: () => {
        W.language[k] = { text: "" }; this.drawTop(); this.top.querySelector(`#mb-lang-${k}`).focus(); } }))) : "");
  }
  // A lock protects stored words, so taking it off is a saved step of its own (U8).
  lockButton(key, x, stored, redraw) {
    return h("button", { type: "button", class: "link small", "data-lock": key, "data-k": `lock-${key}`, text: !x.locked ? "Lock" : stored() ? "Unlock (saves the board)" : "Unlock", onclick: async () => {
      if (!x.locked) { x.locked = true; redraw(); return this.changed(); }
      delete x.locked;
      if (!stored()) { redraw(); return this.changed(); }
      if (!(await this.save())) x.locked = true;
      redraw(); this.changed();
    } });
  }

  // ----- adding
  drawTools() {
    if (this.ro || this.board.state === "set_aside") return mbPut(this.tools);
    const b = (id, text, fn) => h("button", { type: "button", class: "secondary", id, "data-k": id, text, onclick: fn });
    mbPut(this.tools, b("mb-add-upload", "Add pictures", () => this.uploadPanel([])), b("mb-add-library", "Reuse a picture", () => this.libraryPanel()),
      this.p ? [b("mb-add-frame", "Reference frame", () => this.framePanel()), b("mb-add-still", "Still from footage", () => this.stillPanel())] : "",
      b("mb-add-palette", "Colours", () => this.add({ kind: "palette", text: "", colours: [] })), b("mb-add-text", "Words", () => this.add({ kind: "text", text: "" })),
      b("mb-add-section", "Section", () => {
        if (this.work.sections.length >= 20) return this.note({ message: "A board has at most 20 sections." });
        const s = { id: newItemId("ms"), name: `Section ${this.work.sections.length + 1}` };
        this.work.sections.push(s); this.redraw();
        const el = this.canvas.querySelector(`[data-group="${s.id}"] input`); el.focus(); el.select();
      }), h("span", { class: "small muted", text: "You can also drop picture files onto the board." }));
  }
  note(e) { if (!(e instanceof StaleNavigation)) mbPut(this.msg, errorBox(e)); }
  add(it, section) {
    if (this.work.items.length >= MB_MAX) { this.note({ message: `A board holds at most ${MB_MAX} items; nothing was added.` }); return false; }
    if (section && !this.work.sections.some(s => s.id === section)) section = null;
    const at = section !== undefined ? section : this.sel && this.item(this.sel) ? this.item(this.sel).section : null;
    const x = { id: newItemId("mi"), kind: it.kind, section: at, size: "M", text: it.text || "", aspects: [], stance: null, reason: "", origin: "founder", ...it };
    if (it.kind === "image" || it.kind === "frame") Object.assign(x, { crop: null, annotations: [] });
    this.work.items.push(x);
    if (it.kind === "palette" || it.kind === "text") { this.select(x.id); const f = this.side.querySelector("textarea, input"); if (f) f.focus(); } else this.redraw();
    this.changed();
    return true;
  }
  acceptDrops() {
    const files = e => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
    this.canvas.addEventListener("dragover", e => { if (files(e)) { e.preventDefault(); this.canvas.classList.add("mb-drop"); } });
    this.canvas.addEventListener("dragleave", e => { if (!this.canvas.contains(e.relatedTarget)) this.canvas.classList.remove("mb-drop"); });
    this.canvas.addEventListener("drop", e => {
      if (!files(e)) return;
      e.preventDefault(); this.canvas.classList.remove("mb-drop");
      const g = e.target.closest && e.target.closest("[data-group]");
      if (this.board.state !== "set_aside") this.uploadPanel([...e.dataTransfer.files], g && g.dataset.group ? g.dataset.group : null);
    });
  }
  uploadPanel(files, section) {
    const close = () => mbPut(this.panel);
    const pick = h("input", { type: "file", id: "mb-files", multiple: "multiple", accept: "image/png,image/jpeg", onchange: () => { files = [...pick.files]; show(); } });
    const auth = h("input", { type: "checkbox", id: "mb-auth", onchange: () => { this.auth = auth.checked; } }); auth.checked = this.auth;
    const origin = h("select", { id: "mb-origin" }, [["not_known", "Not stated"], ["own_work", "Own work"], ["client_supplied", "Supplied by the client"], ["third_party", "Third-party reference"], ["stock", "Stock"], ["ai_generated", "AI-generated elsewhere"]].map(([v, t]) => h("option", { value: v, text: t })));
    const out = h("ul", { class: "small", "data-testid": "mb-upload-results", "aria-live": "polite" }), chosen = h("p", { class: "small", "data-testid": "mb-chosen" });
    const show = () => { chosen.textContent = files.length ? `${mbPlural(files.length, "file")}: ${files.map(f => f.name).join(", ")}` : "No file chosen."; };
    const go = h("button", { type: "button", id: "mb-upload", text: "Add to the board", onclick: async () => {
      if (!files.length) return mbPut(out, h("li", {}, errorBox({ message: "Choose one or more PNG or JPEG pictures first." })));
      if (!auth.checked) return mbPut(out, h("li", {}, errorBox({ message: "Confirm that you are authorised to use these pictures." })));
      go.disabled = true; mbPut(out);
      const failed = [];
      for (const f of files) {  // one after the other: the app handles one picture at a time
        const li = h("li", { "data-file": f.name, text: `${f.name}: adding…` }); out.append(li);
        try {
          if (this.work.items.length >= MB_MAX) throw new Error(`the board already holds ${MB_MAX} items`);
          const res = await fetch(`${mbBase(this.b, this.p)}/board-images`, { method: "POST", credentials: "same-origin", body: f,
            headers: { "Content-Type": "application/octet-stream", "X-CW-CSRF": state.csrf, "X-CW-Filename": encodeURIComponent(f.name), "X-CW-Authorisation": "confirmed" } });
          let u = await res.json().catch(() => ({}));
          if (!res.ok) throw new Error(u.error || res.statusText);
          if (!this.alive) return;
          let more = "";
          if (res.status === 201 && origin.value !== "not_known") {
            try { u = (await api("POST", `${mbBase(this.b, this.p)}/board-images/${u.id}/source`, { base: u.permission.seq, origin: origin.value })).image; } catch (x) { more = ` Its origin was not stored: ${x.message}`; }
          }
          this.V.images[u.id] = u;
          this.add({ kind: "image", image_id: u.id }, section);
          li.textContent = `${f.name}: ${res.status === 200 ? "already in this workspace, used here too" : "added"}.${more}`; li.dataset.result = "ok";
        } catch (x) { failed.push(f); li.textContent = `${f.name}: not added. ${x.message}`; li.dataset.result = "refused"; }
      }
      files = failed; go.disabled = false; show();
      if (!failed.length) chosen.textContent = "All files are on the board. Save the board to keep them there.";
    } });
    show();
    mbPut(this.panel, h("section", { class: "block mb-panel", "data-testid": "mb-upload-panel" }, h("h3", { text: "Add pictures" }),
      h("p", { class: "hint", text: "PNG or JPEG, up to 5 MB each. Kept in this workspace. They stay out of exports until you allow each one." }), pick, chosen,
      h("label", {}, h("span", { class: "label", text: "Where are they from? (optional, for all of them)" }), origin),
      h("label", { class: "inline" }, auth, " I am authorised to use these pictures"), h("div", { class: "actions" }, go, h("button", { type: "button", class: "secondary", id: "mb-panel-close", text: "Close", onclick: close })), out));
  }
  async libraryPanel() {
    let all;
    try { all = (await api("GET", `${mbBase(this.b, this.p)}/board-images/library`)).images; } catch (e) { return this.note(e); }
    const out = h("div", { "aria-live": "polite" }), list = h("ul", { class: "mb-lib" });
    const where = u => u.here ? "used here" : u.project_id ? `from ${(this.projects.find(x => x.id === u.project_id) || { name: "another project" }).name}` : "from the workspace";
    let shown = 0;
    const more = h("button", { type: "button", class: "secondary", text: "Show more", onclick: () => page() });
    const page = () => {
      for (const u of all.slice(shown, shown + 24)) list.append(h("li", { "data-library": u.id }, h("button", { type: "button", class: "mb-lib-pick", "aria-label": `Add ${u.original_filename}`, onclick: async () => {
        try {
          const x = u.here ? u : await api("POST", `${mbBase(this.b, this.p)}/board-images/reuse`, { image_id: u.id });
          this.V.images[x.id] = x;
          if (this.add({ kind: "image", image_id: x.id })) mbPut(out, h("p", { class: "small", text: `${u.original_filename} is on the board. Its permission history stays the same one.` }));
        } catch (e) { mbPut(out, errorBox(e)); }
      } }, u.copies.includes("preview") ? mbFrame(mbImg(`${mbBase(this.b, u.project_id)}/board-images/${u.id}?copy=preview`, u.label), null, u.width, u.height) : h("div", { class: "ph", text: "No preview yet" })),
        h("span", { class: "small", text: u.label }), h("span", { class: "small muted", text: `${u.original_filename} · ${where(u)}` })));
      shown += 24; more.hidden = shown >= all.length;
    };
    page();
    mbPut(this.panel, h("section", { class: "block mb-panel", "data-testid": "mb-library" }, h("h3", { text: "Pictures of this workspace" }), out, all.length ? list : h("p", { class: "empty", text: "No pictures yet." }), more,
      h("button", { type: "button", class: "secondary", id: "mb-panel-close", text: "Close", onclick: () => mbPut(this.panel) })));
  }
  async references() {
    if (this.refs) return this.refs;
    const out = [];
    for (const a of (await api("GET", `${mbBase(this.b, this.p)}/assets`)).assets) {
      const x = await api("GET", assetBase(this.b, this.p, a.id));
      if (!x.analysis) continue;
      const perm = (await api("GET", `${assetBase(this.b, this.p, a.id)}/source`)).permission;
      if (perm.state !== "active") continue;
      const ev = x.analysis.evidence;
      out.push({ id: a.id, file: a.original_filename, job: x.analysis.job_id, perm, frames: ev.filter(e => e.type === "frame_image" && !e.value.error), shots: ev.filter(e => e.type === "shot") });
    }
    return this.refs = out;
  }
  async framePanel() {
    let R;
    try { R = await this.references(); } catch (e) { return this.note(e); }
    mbPut(this.panel, h("section", { class: "block mb-panel", "data-testid": "mb-frames" }, h("h3", { text: "Frames of your reference videos" }),
      R.length ? R.map(r => h("div", {}, h("p", { class: "small", text: r.file }), h("ul", { class: "mb-lib" }, r.frames.map(f => h("li", {}, h("button", { type: "button", class: "mb-lib-pick", "data-frame": f.ref, "aria-label": `Add frame ${f.ref} of ${r.file}`, onclick: () => {
        const link = { asset_id: r.id, job_id: r.job, ref: f.ref };
        this.V.references[r.id] = { available: true, permission: r.perm, file: r.file }; this.V.evidence[mbEvKey(link)] = { type: "frame_image", t_start: f.t_start, jpg: f.value.jpg };
        this.add({ kind: "frame", link });
      } }, mbFrame(mbImg(`${assetBase(this.b, this.p, r.id)}/jobs/${r.job}/frames/${f.value.jpg}`, "Measured reference frame"))), h("span", { class: "small", text: `Measured reference frame · ${f.t_start.toFixed(2)} s` }))))))
        : h("p", { class: "empty", text: "No analysed reference video in this project." }),
      h("button", { type: "button", class: "secondary", id: "mb-panel-close", text: "Close", onclick: () => mbPut(this.panel) })));
  }

  // ----- the board
  // F4-C.3: one frame of inspected footage. The app does not say what it shows; the founder names the frame and confirms the right to use it.
  async stillPanel() {
    const base = `${mbBase(this.b, this.p)}/production`;
    let F;
    try { F = (await api("GET", `${base}/footage`)).files; } catch (e) { return this.note(e); }
    const auth = h("input", { type: "checkbox", id: "mb-still-auth" }), out = h("div", { "aria-live": "polite", "data-testid": "mb-still-result" });
    const row = f => {
      const t = (f.inspection || {}).timing || {}, n = h("input", { type: "number", min: 0, step: 1, value: 0, class: "num", "data-still-frame": f.ref, "aria-label": `Frame number in ${f.file_name}` });
      const act = fn => async e => { const b = e.currentTarget; b.disabled = true; mbPut(out, h("p", { class: "small muted", text: "Working…" })); try { await fn(); } catch (x) { if (!(x instanceof StaleNavigation)) mbPut(out, errorBox(x)); } b.disabled = false; };
      return h("li", { "data-still-file": f.ref, "data-state": f.state }, h("span", { text: f.file_name }), " ", f.state === "inspected" ? [n, t.complete ? h("span", { class: "small muted", text: ` of 0 to ${t.packets - 1} ` }) : " ",
        h("button", { type: "button", class: "secondary small", "data-take-still": f.ref, text: "Take this frame", onclick: act(async () => {
          if (!auth.checked) throw new Error("Confirm that you are authorised to use this footage.");
          const u = await api("POST", `${mbBase(this.b, this.p)}/board-images/stills`, { source: f.source, ref: f.ref, frame: n.value === "" ? null : Number(n.value), clip_sha256: f.inspection.identity.sha256, authorised: true });
          if (!this.alive) return;
          this.V.images[u.id] = u;
          if (this.add({ kind: "image", image_id: u.id })) mbPut(out, h("p", { class: "small", text: `Frame ${u.still.frame} of ${u.still.file_name} is on the board. It stays out of exports until you allow it. Save the board to keep it there.` }));
        }) })]
        : [h("span", { class: "small muted", text: ` ${f.reason || f.state} ` }), ["not_inspected", "changed", "stale"].includes(f.state) ? h("button", { type: "button", class: "secondary small", "data-inspect-still": f.ref, text: "Inspect the file", onclick: act(async () => {
          await api("POST", `${base}/footage/inspect`, { source: f.source, ref: f.ref }); if (this.alive) await this.stillPanel(); }) }) : null]);
    };
    mbPut(this.panel, h("section", { class: "block mb-panel", "data-testid": "mb-stills" }, h("h3", { text: "A still from your footage" }),
      h("p", { class: "hint", text: "Takes one frame of the source file, by its number. It shows the source, not the edit. The clip itself is not changed." }),
      F.length ? [h("label", { class: "inline" }, auth, " I am authorised to use this footage"), h("ul", { class: "ml-stills" }, F.map(row))] : h("p", { class: "empty", text: "No footage in this project." }), out,
      h("button", { type: "button", class: "secondary", id: "mb-panel-close", text: "Close", onclick: () => mbPut(this.panel) })));
  }

  groups() { return [{ id: null, name: null }, ...this.work.sections].map(s => ({ ...s, items: this.work.items.filter(it => it.section === s.id) })); }
  drawCanvas() {
    const ro = this.ro, S = this.work.sections;
    mbPut(this.canvas, ...this.groups().map(g => {
      if (g.id === null && !g.items.length && S.length && ro) return null;
      const i = S.findIndex(s => s.id === g.id), locked = g.items.some(it => it.locked);
      const move = d => { S.splice(i + d, 0, S.splice(i, 1)[0]); this.redraw(); this.say(`${S[i + d].name} is now section ${i + d + 1} of ${S.length}`); };
      return h("section", { class: "mb-group", "data-group": g.id || "", "aria-label": g.name || "Without section" },
        g.id === null ? null : ro ? h("h2", { text: g.name }) : h("div", { class: "mb-group-head" },
          h("input", { type: "text", class: "mb-section-name", "data-k": `sec-${g.id}`, maxlength: 80, value: g.name, "aria-label": "Section name", oninput: e => { S[i].name = e.target.value; this.changed(); } }),
          h("button", { type: "button", class: "link small", "data-k": `up-${g.id}`, disabled: i === 0, "aria-label": `Move section ${g.name} up`, text: "Up", onclick: () => move(-1) }),
          h("button", { type: "button", class: "link small", "data-k": `down-${g.id}`, disabled: i === S.length - 1, "aria-label": `Move section ${g.name} down`, text: "Down", onclick: () => move(1) }),
          h("button", { type: "button", class: "link small", "data-remove-section": g.id, disabled: locked, title: locked ? "It holds a locked item" : "Its items stay on the board", text: "Remove section", onclick: () => {
            g.items.forEach(it => { it.section = null; }); S.splice(i, 1); this.redraw(); } })),
        g.items.length ? h("ul", { class: "mb-grid" }, g.items.map(it => this.tile(it))) : h("p", { class: "mb-empty small" + (g.id === null && S.length ? " thin" : ""), text: ro ? "Empty" : g.id ? "Drop items here" : S.length ? "Without section" : "Empty board. Add pictures, frames, colours or words, in any order." }));
    }).filter(Boolean));
  }
  img(map, id, src, alt) {  // one element per item: moving or changing an item never asks for its picture again
    const k = `${id} ${src}`;
    if (!map.has(k)) map.set(k, mbImg(src, alt));
    return map.get(k);
  }
  tile(it) {
    const ro = this.ro, V = this.V, n = this.work.items.indexOf(it) + 1, pic = it.kind === "image" || it.kind === "frame", name = this.name(it);
    let body;
    if (pic) {
      body = mbPicture(it, V, this.b, this.p, (src, alt) => this.img(this.imgs, it.id, src, alt));
      if (body.classList.contains("mb-pic")) it.annotations.forEach((a, i) => { const m = this.mark(a.area, i + 1, it.crop); if (m) body.append(m); });
    } else if (it.kind === "palette") body = h("div", { class: "mb-pal" }, it.colours.length ? it.colours.map(c => mbSwatch(c.hex)) : h("span", { class: "empty", text: "No colours yet" }));
    else body = h("div", { class: "mb-words", text: it.text || "No words yet" });
    const open = h("button", { type: "button", class: "mb-open", "data-k": `open-${it.id}`, "aria-pressed": this.sel === it.id ? "true" : "false", "aria-label": `Select ${name}`, onclick: e => { if (this.dragged && e.detail) { this.dragged = false; return; } this.select(this.sel === it.id ? null : it.id); } }, body);
    const el = h("li", { class: `mb-tile size-${it.size}${this.sel === it.id ? " on" : ""}${it.stance ? " st-" + it.stance : ""}`, "data-item": it.id, "data-kind": it.kind }, open,
      pic ? h("p", { class: "mb-src small", "data-source-label": "", text: mbSource(it, V)[0] }) : it.kind === "palette" ? h("p", { class: "mb-src small", text: [...new Set(it.colours.map(c => MB_COLOUR[c.source.kind]))].join(" · ") }) : null,
      it.kind === "palette" && it.text ? h("p", { class: "small", text: it.text }) : null,
      it.stance || it.locked || it.copied_from ? h("p", { class: "small" }, it.stance ? h("span", { class: `mb-stance ${it.stance}`, text: MB_STANCE[it.stance] }) : null, it.locked ? h("span", { class: "tag", text: "Locked" }) : null, it.copied_from ? h("span", { class: "muted", title: `From board ${it.copied_from.board}, revision ${it.copied_from.revision}`, "data-copied": it.copied_from.board, text: " Copied" }) : null) : null,
      it.reason ? h("p", { class: "mb-reason small", text: it.reason }) : null);
    if (!ro && this.board.state !== "set_aside") {
      const handle = h("button", { type: "button", class: "drag mb-handle", "data-k": `move-${it.id}`, "aria-label": `Move ${name}, item ${n} of ${this.work.items.length}. Arrow keys or drag`, onkeydown: e => {
        const d = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[e.key];
        if (d) { e.preventDefault(); this.step(it.id, d); } } }, "⠿");
      const grip = h("button", { type: "button", class: "mb-grip", "data-k": `size-${it.id}`, disabled: !!it.locked, "aria-label": `Size of ${name}: ${MB_SIZES[it.size]}. Arrow keys or drag`, onkeydown: e => {
        const d = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[e.key];
        if (d) { e.preventDefault(); this.resize(it, d); } } }, "◢");
      handle.addEventListener("pointerdown", e => this.drag(e, it, el));
      open.addEventListener("pointerdown", e => { if (e.pointerType === "mouse") this.drag(e, it, el); });
      grip.addEventListener("pointerdown", e => this.dragSize(e, it, el));
      el.append(handle, grip);
    }
    return el;
  }
  mark(a, n, crop) {  // a point or an area, in the part of the picture that is shown
    const c = crop || { x: 0, y: 0, w: 1, h: 1 }, x0 = Math.max(a.x, c.x), y0 = Math.max(a.y, c.y), x1 = Math.min(a.x + (a.w || 0), c.x + c.w), y1 = Math.min(a.y + (a.h || 0), c.y + c.h);
    if (x1 < x0 || y1 < y0) return null;
    const m = h("span", { class: "mb-mark" + (a.w ? "" : " pt"), "data-mark": n }, h("b", { text: n }));
    Object.assign(m.style, { left: `${100 * (x0 - c.x) / c.w}%`, top: `${100 * (y0 - c.y) / c.h}%` });
    if (a.w) Object.assign(m.style, { width: `${100 * (x1 - x0) / c.w}%`, height: `${100 * (y1 - y0) / c.h}%` });
    return m;
  }
  select(id) { if (this.pending && this.pending.text && this.sel !== id) return this.note({ message: "Finish the note you are writing first: add it or cancel it." }); this.sel = id; this.mode = null; this.pending = null; this.redraw(); }

  // ----- order, sections, size
  place(id, section, before) {
    const I = this.work.items, it = this.item(id);
    if (it.locked && it.section !== section) return this.note({ message: "This item is locked, so it stays in its section. Its place there can change." });
    const was = JSON.stringify(I.map(x => [x.id, x.section]));
    I.splice(I.indexOf(it), 1); it.section = section;
    const last = I.reduce((n, x, i) => x.section === section ? i : n, -1);
    I.splice(before ? I.findIndex(x => x.id === before) : last < 0 ? I.length : last + 1, 0, it);
    if (JSON.stringify(I.map(x => [x.id, x.section])) === was) return;
    this.redraw(); this.announce(it);
  }
  announce(it) {
    const g = this.groups().find(x => x.id === it.section);
    this.say(`${this.name(it)}: position ${g.items.indexOf(it) + 1} of ${g.items.length}${g.name ? " in " + g.name : ""}`);
  }
  step(id, d) {
    const it = this.item(id), g = this.groups().find(x => x.id === it.section).items, i = g.indexOf(it), j = i + d;
    if (j < 0 || j >= g.length) return this.say(`${this.name(it)} is already ${d < 0 ? "first" : "last"} here. Change its section in the panel.`);
    const after = d > 0 ? g[j + 1] : g[j];
    this.place(id, it.section, after ? after.id : null);
  }
  resize(it, d) {
    const k = Object.keys(MB_SIZES), i = Math.min(2, Math.max(0, k.indexOf(it.size) + d));
    if (it.locked || k[i] === it.size) return;
    it.size = k[i]; this.redraw(); this.say(`${this.name(it)}: ${MB_SIZES[it.size]}`);
  }
  drag(e, it, el) {
    if (e.button !== 0) return;
    const x0 = e.clientX, y0 = e.clientY, target = e.currentTarget;
    let on = false, spot = null, y = y0;
    this.dragged = false;
    const clear = () => this.canvas.querySelectorAll(".drop-before, .drop-end").forEach(x => x.classList.remove("drop-before", "drop-end"));
    const find = ev => {
      const gs = [...this.canvas.querySelectorAll("[data-group]")].filter(g => !it.locked || (g.dataset.group || null) === it.section);
      let g = null, best = Infinity;
      for (const x of gs) { const r = x.getBoundingClientRect(), d = ev.clientY < r.top ? r.top - ev.clientY : ev.clientY > r.bottom ? ev.clientY - r.bottom : 0; if (d < best) { best = d; g = x; } }
      if (!g) return null;
      const tiles = [...g.querySelectorAll(".mb-tile")].filter(t => t !== el);
      const before = tiles.find(t => { const r = t.getBoundingClientRect(); return ev.clientY < r.top || (ev.clientY <= r.bottom && ev.clientX < r.left + r.width / 2); });
      return { g, section: g.dataset.group || null, before: before || null };
    };
    const show = ev => { clear(); spot = find(ev); if (spot) (spot.before || spot.g).classList.add(spot.before ? "drop-before" : "drop-end"); };
    const scroll = () => { if (y < 70) window.scrollBy(0, -24); else if (y > innerHeight - 70) window.scrollBy(0, 24); };  // near an edge, with each move of the pointer; the wheel works too
    const move = ev => {
      y = ev.clientY;
      if (!on) { if (Math.hypot(ev.clientX - x0, ev.clientY - y0) < 6) return; on = true; target.setPointerCapture(e.pointerId); el.classList.add("dragging"); }
      scroll();
      show(ev);
    };
    const end = ev => {
      window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", end); window.removeEventListener("pointercancel", end); window.removeEventListener("keydown", esc, true);
      clear(); el.classList.remove("dragging");
      if (!on) return;
      on = false; this.dragged = true;  // the click that ends a drag selects nothing; the next press clears this
      if (ev.type === "pointerup") { spot = find(ev); if (spot) this.place(it.id, spot.section, spot.before && spot.before.dataset.item); } else this.say("Move cancelled");
    };
    const esc = ev => { if (ev.key === "Escape" && on) { ev.preventDefault(); end(ev); } };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", end); window.addEventListener("pointercancel", end); window.addEventListener("keydown", esc, true);
  }
  dragSize(e, it, el) {
    if (e.button !== 0 || it.locked) return;
    e.preventDefault();
    const grid = el.parentElement, col = grid.getBoundingClientRect().width / 6, left = el.getBoundingClientRect().left, t = e.currentTarget, was = it.size;
    t.setPointerCapture(e.pointerId);
    const size = ev => { const w = (ev.clientX - left) / col; return w < 1.5 ? "S" : w < 2.5 ? "M" : "L"; };
    const move = ev => { el.classList.remove("size-S", "size-M", "size-L"); el.classList.add("size-" + size(ev)); };
    const end = ev => {
      t.removeEventListener("pointermove", move); t.removeEventListener("pointerup", end); t.removeEventListener("pointercancel", end);
      if (ev.type === "pointerup") it.size = size(ev);
      if (it.size !== was) this.say(`${this.name(it)}: ${MB_SIZES[it.size]}`);
      this.redraw();
    };
    t.addEventListener("pointermove", move); t.addEventListener("pointerup", end); t.addEventListener("pointercancel", end);
  }

  // ----- the selected item
  drawSide() {
    const it = this.sel && this.item(this.sel);
    if (!it) { this.sel = null; return mbPut(this.side, h("p", { class: "muted small", text: this.work.items.length ? "Select an item to say what to take from it, mark a part, or change it." : "" })); }
    const off = this.ro || !!it.locked || this.board.state === "set_aside", pic = it.kind === "image" || it.kind === "frame", V = this.V, again = () => this.redraw(), k = s => `${s}-${it.id}`;
    const out = [h("h3", { text: mbCap(this.name(it)) })];
    if (it.locked) out.push(h("p", { class: "small", text: "Locked: nothing here can change." }));
    if (pic) out.push(this.stage(it, off), this.sourceLine(it));
    if (it.kind === "palette") out.push(this.paletteForm(it, off));
    if (it.kind === "text") out.push(h("textarea", { id: "mb-text", "data-k": k("text"), rows: 4, maxlength: 2000, disabled: off, value: it.text, "aria-label": "Words", placeholder: "Words, a line, a question", oninput: e => { it.text = e.target.value; this.retile(it); } }));
    out.push(h("div", { class: "seg", role: "group", "aria-label": "What to do with it" }, Object.entries(MB_STANCE).map(([s, t]) => h("button", { type: "button", "data-stance": s, "data-k": k(s), class: it.stance === s ? "on" : "", disabled: off, "aria-pressed": it.stance === s ? "true" : "false", text: t,
      onclick: () => { it.stance = it.stance === s ? null : s; again(); } }))),
      h("label", {}, h("span", { class: "label", text: "Why, and what exactly" }), h("textarea", { id: "mb-reason", "data-k": k("reason"), rows: 2, maxlength: 1000, disabled: off, value: it.reason, placeholder: "No reason given yet", oninput: e => { it.reason = e.target.value; this.retile(it); } })));
    if (pic) out.push(this.notes(it, off));
    const own = it.aspects.filter(a => !MB_LANGUAGE.includes(a));
    const toggle = a => { it.aspects = it.aspects.includes(a) ? it.aspects.filter(x => x !== a) : it.aspects.length < 8 ? [...it.aspects, a] : it.aspects; again(); };
    out.push(h("details", { class: "mb-arrange", open: this.more, ontoggle: e => { this.more = e.target.open; } }, h("summary", { id: "mb-arrange", text: "About, section, size, lock" }),
      h("p", { class: "mb-chips" }, [...MB_LANGUAGE, ...own].map(a => h("button", { type: "button", class: "mb-chip" + (it.aspects.includes(a) ? " on" : ""), "data-aspect": a, "data-k": k("as-" + a), disabled: off, "aria-pressed": it.aspects.includes(a) ? "true" : "false", text: a, onclick: () => toggle(a) }))),
      off ? null : h("input", { type: "text", id: "mb-aspect", "data-k": k("aspect"), maxlength: 40, placeholder: "Another topic, then Enter", "aria-label": "Another topic", onkeydown: e => { const t = e.target.value.trim(); if (e.key === "Enter") { e.preventDefault(); if (t && !it.aspects.includes(t)) toggle(t); } } }),
      h("label", {}, h("span", { class: "label", text: "Section" }), h("select", { id: "mb-section", "data-k": k("section"), disabled: off, onchange: e => this.place(it.id, e.target.value || null, null) },
        h("option", { value: "", selected: !it.section, text: "None" }), this.work.sections.map(s => h("option", { value: s.id, selected: s.id === it.section, text: s.name })))),
      h("label", {}, h("span", { class: "label", text: "Size" }), h("select", { id: "mb-size", "data-k": k("sizesel"), disabled: off, onchange: e => { it.size = e.target.value; again(); } }, Object.entries(MB_SIZES).map(([v, t]) => h("option", { value: v, selected: v === it.size, text: t })))),
      this.ro || this.board.state === "set_aside" ? null : h("p", {}, h("button", { type: "button", class: "secondary small", id: "mb-earlier", "data-k": k("earlier"), text: "Move earlier", onclick: () => this.step(it.id, -1) }), " ", h("button", { type: "button", class: "secondary small", id: "mb-later", "data-k": k("later"), text: "Move later", onclick: () => this.step(it.id, 1) })),
      this.ro || this.board.state === "set_aside" ? null : this.lockButton(it.id, it, () => this.savedLock(it.id), again)));
    if (it.copied_from) out.push(h("p", { class: "small muted", "data-testid": "mb-origin" }, "Copied from ", h("a", { href: mbHash(this.b, this.p, `&board=${it.copied_from.board}&revision=${it.copied_from.revision}`), text: `another board, revision ${it.copied_from.revision}` })));
    if (this.ro) { if (!this.board.is_current && (it.kind === "text" || it.kind === "palette" || !mbSource(it, V)[2])) out.push(h("button", { type: "button", class: "secondary", id: "mb-bring-back", text: "Bring this item back", onclick: () => {
      const { locked, ...x } = clone(it); (mbCarry[this.board.id] = mbCarry[this.board.id] || []).push({ it: x, V }); this.to(this.p, this.board.id); } })); }
    else out.push(h("button", { type: "button", class: "link small", id: "mb-remove", disabled: off, text: "Remove from this board", onclick: () => {
      const I = this.work.items, i = I.indexOf(it); I.splice(i, 1); this.sel = null; this.pending = null; this.redraw(); this.say(`${this.name(it)} removed. It stays in the history of saved revisions.`);
      const next = I[Math.min(i, I.length - 1)], f = next && this.canvas.querySelector(`[data-item="${next.id}"] .mb-open`); if (f) f.focus(); } }));
    mbPut(this.side, ...out.filter(Boolean));
  }
  retile(it) { const old = this.canvas.querySelector(`[data-item="${it.id}"]`); if (old) old.replaceWith(this.tile(it)); this.changed(); }

  stage(it, off) {
    const V = this.V, u = V.images[it.image_id], ro = this.ro;
    let body = mbPicture({ ...it, crop: null }, V, this.b, this.p, (src, alt) => this.img(this.stages, it.id, src, alt));
    if (!body.classList.contains("mb-pic")) {
      if (!ro && it.kind === "image" && u && u.available && !u.copies.includes("preview")) return h("div", {}, body, h("button", { type: "button", class: "secondary", id: "mb-make-copies", text: "Make a preview", onclick: async e => {
        e.target.disabled = true; try { V.images[u.id] = await api("POST", `${mbBase(this.b, this.p)}/board-images/${u.id}/copies`, {}); this.redraw(); } catch (x) { e.target.disabled = false; this.note(x); } } }));
      return body;
    }
    body.classList.add("mb-stage");
    it.annotations.forEach((a, i) => body.append(this.mark(a.area, i + 1)));
    if (this.pending && this.pending.area) body.append(this.mark(this.pending.area, "?"));
    if (it.crop) { const c = h("span", { class: "mb-crop", "data-testid": "mb-crop" }); Object.assign(c.style, { left: `${100 * it.crop.x}%`, top: `${100 * it.crop.y}%`, width: `${100 * it.crop.w}%`, height: `${100 * it.crop.h}%` }); body.append(c); }
    if (off) return body;
    const start = (mode, hint) => { this.mode = this.mode === mode ? null : mode; this.redraw(); const p = this.side.querySelector(".mb-pen"); if (p) { p.focus(); this.say(hint); } };
    const b = (id, mode, text, hint) => h("button", { type: "button", class: "secondary small", id, "data-k": `${id}-${it.id}`, "aria-pressed": this.mode === mode ? "true" : "false", text, onclick: () => start(mode, hint) });
    if (this.mode) body.append(this.pen(it));
    const keys = "Arrow keys move the cross, Shift and arrow keys open an area, Enter confirms, Escape cancels.";
    return h("div", {}, body, this.mode ? h("p", { class: "small", "data-testid": "mb-mode", text: `${this.mode === "pick" ? "Click the colour." : this.mode === "crop" ? "Drag over the part to show." : "Click a point or drag over an area."} ${keys}` }) : null,
      h("div", { class: "mb-stage-tools" }, b("mb-annotate", "note", "Mark a part", keys), b("mb-crop-start", "crop", "Show only a part", keys), it.kind === "image" ? b("mb-pick", "pick", "Pick a colour", keys) : null,
        it.crop ? h("button", { type: "button", class: "secondary small", id: "mb-crop-off", text: "Show all of it", onclick: () => { it.crop = null; this.redraw(); } }) : null));
  }
  // The layer that takes a point or an area, with the pointer or the keyboard.
  pen(it) {
    const r4 = x => Math.round(Math.min(1, Math.max(0, x)) * 1e4) / 1e4;
    let a = { x: 0.5, y: 0.5 }, from = null;
    const box = h("span", { class: "mb-penbox" }), pen = h("div", { class: "mb-pen", tabindex: "0", role: "application", "aria-label": "Mark on the picture" }, box);
    const draw = () => { Object.assign(box.style, { left: `${100 * a.x}%`, top: `${100 * a.y}%`, width: `${100 * (a.w || 0)}%`, height: `${100 * (a.h || 0)}%` }); box.classList.toggle("pt", !a.w); };
    const at = e => { const r = pen.getBoundingClientRect(); return { x: r4((e.clientX - r.left) / r.width), y: r4((e.clientY - r.top) / r.height), px: e.clientX, py: e.clientY }; };
    const span = (p, q) => Math.hypot(p.px - q.px, p.py - q.py) < 6 || this.mode === "pick" ? { x: q.x, y: q.y }
      : { x: Math.min(p.x, q.x), y: Math.min(p.y, q.y), w: Math.max(0.005, r4(Math.abs(p.x - q.x))), h: Math.max(0.005, r4(Math.abs(p.y - q.y))) };
    pen.addEventListener("pointerdown", e => { if (e.button !== 0) return; e.preventDefault(); pen.setPointerCapture(e.pointerId); from = at(e); a = { x: from.x, y: from.y }; draw(); });
    pen.addEventListener("pointermove", e => { if (from) { a = span(from, at(e)); draw(); } });
    pen.addEventListener("pointercancel", () => { from = null; });
    pen.addEventListener("pointerup", e => { if (from) { a = span(from, at(e)); from = null; this.marked(it, a); } });
    pen.addEventListener("keydown", e => {
      const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (e.key === "Escape") { e.preventDefault(); this.mode = null; this.pending = null; return this.redraw(); }
      if (e.key === "Enter") { e.preventDefault(); return this.marked(it, a); }
      if (!d) return;
      e.preventDefault();
      if (e.shiftKey && this.mode !== "pick") { const w = r4((a.w || 0) + 0.05 * d[0]), hh = r4((a.h || 0) + 0.05 * d[1]); a = { x: a.x, y: a.y, w: w || (hh ? 0.05 : 0), h: hh || (w ? 0.05 : 0) }; if (!a.w) a = { x: a.x, y: a.y }; }
      else { a.x = r4(a.x + 0.02 * d[0]); a.y = r4(a.y + 0.02 * d[1]); }
      if (a.w) { a.w = r4(Math.min(a.w, 1 - a.x)); a.h = r4(Math.min(a.h, 1 - a.y)); }
      draw(); this.say(`${Math.round(a.x * 100)} % from the left, ${Math.round(a.y * 100)} % from the top${a.w ? `, ${Math.round(a.w * 100)} by ${Math.round(a.h * 100)} %` : ""}`);
    });
    draw();
    return pen;
  }
  marked(it, a) {
    if (a.w) { a.w = Math.min(a.w, 1 - a.x); a.h = Math.min(a.h, 1 - a.y); if (a.w < 0.001 || a.h < 0.001) { delete a.w; delete a.h; } }
    const mode = this.mode;
    if (mode === "crop") { if (!a.w) return this.say("Drag over an area, or open one with Shift and the arrow keys."); it.crop = a; this.mode = null; return this.redraw(); }
    if (mode === "pick") return this.pickColour(it, a);
    this.mode = null;
    if (mode.startsWith("again:")) { it.annotations.find(x => x.id === mode.slice(6)).area = a; return this.redraw(); }
    this.pending = { area: a, text: "", aspect: "", stance: null };
    this.redraw(); this.side.querySelector("#mb-note-text").focus();
  }
  pickColour(it, a) {
    const img = this.side.querySelector(".mb-stage img");
    if (!img || !img.complete || !img.naturalWidth) return this.note({ message: "The picture is not loaded yet." });
    const c = document.createElement("canvas"); c.width = img.naturalWidth; c.height = img.naturalHeight;
    const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(img, 0, 0);
    const d = g.getImageData(Math.min(c.width - 1, Math.floor(a.x * c.width)), Math.min(c.height - 1, Math.floor(a.y * c.height)), 1, 1).data;
    const col = { hex: FMT.hex([d[0], d[1], d[2]]), name: "", source: { kind: "picked", image_id: it.image_id, x: a.x, y: a.y } };
    const free = x => x && x.kind === "palette" && !x.locked && x.colours.length < 12;
    let pal = this.item(this.palette);
    if (!free(pal)) pal = this.work.items.filter(free).pop();
    if (pal) { pal.colours.push(col); this.palette = pal.id; } else {
      if (this.work.items.length >= MB_MAX) return this.note({ message: `A board holds at most ${MB_MAX} items.` });
      pal = { id: newItemId("mi"), kind: "palette", section: it.section, size: "M", text: "", aspects: [], stance: null, reason: "", origin: "founder", colours: [col] };
      this.work.items.splice(this.work.items.indexOf(it) + 1, 0, pal); this.palette = pal.id;
    }
    this.redraw(); this.say(`${col.hex} picked`); mbPut(this.msg, h("p", { class: "small", "data-testid": "mb-picked" }, mbSwatch(col.hex), ` ${col.hex} picked and put on ${pal.text ? `“${pal.text}”` : "the colours of this board"}. Picked by you, not measured.`));
  }
  notes(it, off) {
    const st = (cur, fn, key) => h("select", { "aria-label": "What to do with this part", "data-k": key, disabled: off, onchange: e => fn(e.target.value || null) }, h("option", { value: "", selected: !cur, text: "—" }), Object.entries(MB_STANCE).map(([v, t]) => h("option", { value: v, selected: v === cur, text: t })));
    const P = this.pending;
    const done = () => { if (!P.text.trim()) return this.side.querySelector("#mb-note-text").focus(); it.annotations.push({ id: newItemId("mn"), area: P.area, aspect: P.aspect, stance: P.stance, text: P.text }); this.pending = null; this.redraw(); this.say("Note added"); const f = this.side.querySelector("#mb-annotate"); if (f) f.focus(); };
    return h("div", { class: "mb-annos" }, it.annotations.length ? h("ol", {}, it.annotations.map((a, i) => h("li", { "data-annotation": a.id },
      h("textarea", { rows: 2, maxlength: 1000, "data-k": `note-${a.id}`, disabled: off, value: a.text, "aria-label": `Note ${i + 1}`, oninput: e => { a.text = e.target.value; this.changed(); } }),
      h("div", { class: "mb-row" }, st(a.stance, v => { a.stance = v; this.changed(); }, `nst-${a.id}`), h("input", { type: "text", maxlength: 40, "data-k": `nas-${a.id}`, disabled: off, value: a.aspect, placeholder: "topic", "aria-label": `Topic of note ${i + 1}`, oninput: e => { a.aspect = e.target.value; this.changed(); } }),
        off ? null : h("button", { type: "button", class: "link small", "data-again": a.id, text: "Mark again", onclick: () => { this.mode = `again:${a.id}`; this.redraw(); this.side.querySelector(".mb-pen").focus(); } }),
        off ? null : h("button", { type: "button", class: "link small", "data-remove-note": a.id, text: "Remove note", onclick: () => { it.annotations.splice(i, 1); this.redraw(); } }))))) : null,
      P ? h("div", { class: "mb-pending", "data-testid": "mb-pending" }, h("textarea", { id: "mb-note-text", "data-k": "pending", rows: 2, maxlength: 1000, value: P.text, placeholder: "What about this part?", "aria-label": "New note", oninput: e => { P.text = e.target.value; this.changed(); } }),
        h("div", { class: "mb-row" }, st(P.stance, v => { P.stance = v; }, "pst"), h("input", { type: "text", maxlength: 40, value: P.aspect, placeholder: "topic", "aria-label": "Topic of the new note", oninput: e => { P.aspect = e.target.value; } }),
          h("button", { type: "button", id: "mb-note-add", class: "small", text: "Add note", onclick: done }), h("button", { type: "button", class: "link small", id: "mb-note-cancel", text: "Cancel", onclick: () => { this.pending = null; this.redraw(); } }))) : null,
      it.kind === "frame" ? this.frameNotes(it) : null);
  }
  frameNotes(it) {  // notes already made on the reference video: read from their own record, never copied
    const box = h("div", { "data-testid": "mb-frame-notes" }), id = it.link.asset_id;
    this.annos = this.annos || {};
    (this.annos[id] = this.annos[id] || api("GET", `${assetBase(this.b, this.p, id)}/annotations`)).then(r => {
      const L = r.annotations.filter(a => !a.retracted_at);
      if (L.length) mbPut(box, h("p", { class: "label", text: "Your notes on this reference video" }), h("ul", { class: "small" }, L.slice(0, 20).map(a => h("li", { text: `${a.t_s.toFixed(2)} s · ${a.kind === "note" ? "" : mbCap(a.kind) + ": "}${a.text}` }))));
    }).catch(() => { delete this.annos[id]; });
    return box;
  }
  sourceLine(it) {
    const V = this.V, [label, stated, gone] = mbSource(it, V), img = it.kind === "image", u = V.images[it.image_id], url = img ? `${mbBase(this.b, this.p)}/board-images/${it.image_id}` : assetBase(this.b, this.p, it.link.asset_id);
    const out = img ? u.may_be_exported : !gone && V.references[it.link.asset_id].permission.share === "yes";
    const del = img && gone !== "deleted" ? h("p", {}, h("button", { type: "button", class: "link small", id: "mb-delete", text: "Delete this picture permanently…", onclick: () => { const d = document.querySelector(".cw-dialog"); if (d) d.close(); this.deletePicture(it.image_id); } })) : null;
    return h("div", { class: "mb-source small", "data-testid": "mb-source" }, h("p", {}, h("strong", { "data-source-label": "", text: label }), " · ", stated, " · ", gone ? MB_GONE[gone] : out ? "shown in exports" : "left out of exports"),
      gone === "deleted" ? null : h("p", {}, h("button", { type: "button", class: "link small", id: "mb-source-edit", "data-k": "source-edit", text: "Source and permission", onclick: () => openSourceDialog(url, img, (x, perm) => {
        if (img) V.images[it.image_id] = x; else { V.references[it.link.asset_id] = { ...V.references[it.link.asset_id], permission: perm, available: perm.state === "active" }; this.refs = null; }
        this.redraw(); this.drawBar();
      }, del).catch(e => this.note(e)) }), img && !gone ? [" · ", h("a", { href: url, target: "_blank", rel: "noopener", text: "Open the original" })] : null));
  }
  paletteForm(it, off) {
    this.palette = it.id;
    const add = c => { if (it.colours.length >= 12) return this.note({ message: "A palette holds at most 12 colours." }); it.colours.push(c); this.redraw(); };
    const hex = h("input", { type: "text", id: "mb-hex", "data-k": `hex-${it.id}`, class: "hex-in mono", maxlength: 7, placeholder: "#RRGGBB", "aria-label": "Colour (hex)" }), wheel = h("input", { type: "color", id: "mb-wheel", value: "#B5533C", "aria-label": "Choose a colour", oninput: () => { hex.value = wheel.value.toUpperCase(); } });
    const own = () => { const x = hex.value.trim().toUpperCase(); if (!HEX.test(x)) return this.note({ message: "Write the colour as #RRGGBB." }); hex.value = ""; add({ hex: x, name: "", source: { kind: "founder" } }); };
    hex.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); own(); } });
    const shots = h("div", { class: "mb-chips" });
    return h("div", {}, h("input", { type: "text", "data-k": `pname-${it.id}`, maxlength: 2000, disabled: off, value: it.text, placeholder: "Name of these colours (optional)", "aria-label": "Name of these colours", oninput: e => { it.text = e.target.value; this.retile(it); } }),
      it.colours.length ? h("ul", { class: "mb-colours" }, it.colours.map((c, i) => h("li", { "data-colour": c.source.kind }, mbSwatch(c.hex), h("span", { class: "mono small", text: c.hex }),
        h("input", { type: "text", "data-k": `cname-${it.id}-${i}`, maxlength: 60, disabled: off, value: c.name, placeholder: "name", "aria-label": `Name of ${c.hex}`, oninput: e => { c.name = e.target.value; this.changed(); } }),
        h("span", { class: "small muted", text: mbColourText({ ...c, name: "" }).split(" · ").slice(1).join(" · ") }), off ? null : h("button", { type: "button", class: "link small", "aria-label": `Remove ${c.hex}`, text: "Remove", onclick: () => { it.colours.splice(i, 1); this.redraw(); } })))) : h("p", { class: "empty small", text: "No colours yet." }),
      off ? null : [h("div", { class: "mb-row" }, wheel, hex, h("button", { type: "button", class: "secondary small", id: "mb-add-colour", text: "Add", onclick: own })),
        this.brand.palette.length ? h("div", {}, h("span", { class: "label", text: `Brand record, version ${this.brand.version}` }), h("div", { class: "mb-chips" }, this.brand.palette.map(q => h("button", { type: "button", class: "mb-chip", "data-brand-colour": q.hex, onclick: () => add({ hex: q.hex, name: (q.name || "").slice(0, 60), source: { kind: "brand", version: this.brand.version } }) }, mbSwatch(q.hex), ` ${q.name || q.hex}`)))) : null,
        this.p ? h("div", {}, h("button", { type: "button", class: "link small", id: "mb-measured", text: "Measured colours of your references", onclick: async () => {
          try {
            const R = await this.references();
            mbPut(shots, ...(R.some(r => r.shots.length) ? R.flatMap(r => r.shots.map(s => { const x = FMT.hex(s.value.mean_rgb); return h("button", { type: "button", class: "mb-chip", "data-shot": s.ref, title: r.file, onclick: () => add({ hex: x, name: "", source: { kind: "measured", link: { asset_id: r.id, job_id: r.job, ref: s.ref } } }) }, mbSwatch(x), ` ${s.ref}`); })) : [h("p", { class: "small empty", text: "No measured shots in this project." })]));
          } catch (e) { this.note(e); }
        } }), shots) : null,
        h("p", { class: "hint", text: "To pick a colour from a picture, select the picture and use “Pick a colour”." })]);
  }

  // ----- saving
  problem() {
    const W = this.work;
    if (!W.title.trim()) return ["Give the board a title.", null];
    if (W.sections.some(s => !s.name.trim())) return ["Give every section a name, or remove it.", null];
    for (const it of W.items) {
      if (it.kind === "text" && !it.text.trim()) return ["These words are still empty. Write something or remove the item.", it];
      if (it.kind === "palette" && !it.colours.length) return ["This palette has no colours yet. Add one or remove the item.", it];
      if ((it.annotations || []).some(a => !a.text.trim())) return ["A note on this picture is empty. Write something or remove the note.", it];
    }
    if (this.pending && this.pending.text) return ["Add or cancel the note you are writing first.", null];
    return null;
  }
  async save(base) {
    if (this.busy) return false;
    const bad = this.problem();
    if (bad) { if (bad[1]) this.select(bad[1].id); this.note({ message: `Not saved. ${bad[0]}` }); return false; }
    const sent = this.payload();
    this.busy = true; this.drawBar();
    try {
      const out = await api("PUT", this.url, { revision: base || this.base, content: sent, made_in: this.host ? this.host.conv : "page" });  // F4-D.3
      if (!this.alive) return true;
      const typed = JSON.stringify(this.payload()) === JSON.stringify(sent) ? null : this.work;  // typed while the save was on its way: keep it
      this.adopt(out);
      if (typed) this.work = typed;
      this.busy = false; mbPut(this.msg, h("p", { class: "small", "data-testid": "mb-saved", text: `Saved as revision ${out.revision}.` }));
      if (this.host) this.host.saved();
      this.drawBar(); if (!typed) this.keep(() => { this.drawTop(); this.drawTools(); this.drawCanvas(); this.drawSide(); });
      return true;
    } catch (e) {
      this.busy = false;
      if (e instanceof StaleNavigation) return false;
      this.drawBar(); await this.saveFailed(e);
      return false;
    }
  }
  async saveFailed(e) {
    // F4-D.4 U11: only a refusal (4xx) proves nothing was written; a lost answer or a server error leaves the outcome unknown
    const unknown = !e.status || e.status >= 500;
    const kept = h("p", { class: "small", "data-testid": "mb-kept", "data-mb-outcome": unknown ? "unknown" : "not_saved", text: unknown
      ? "Outcome unknown: the save may or may not have been written. All your work is still on this page. Nothing is resent by itself; if it was written, saving again is refused and shows what changed."
      : "Nothing was saved. All your work is still on this page." });
    const alt = () => h("button", { type: "button", class: "secondary", id: "mb-keep-alternative", text: "Keep mine as an alternative board", onclick: () => this.keepAlternative() });
    if (!e.status) return mbPut(this.msg, h("div", { class: "error", role: "alert" }, h("p", { text: "Content Warrior did not answer. Is it still running?" }), kept, h("p", { class: "small", text: "Start it again if needed, then save again. If you are asked to open the launch link, open it in another tab and keep this one." })));
    if (e.status !== 409) return mbPut(this.msg, h("div", { class: "error", role: "alert" }, h("p", { text: e.message }), kept));
    let now = null, cmp = null;
    try {
      now = await api("GET", this.url);
      if (now.current_revision !== this.base) cmp = await api("GET", `${mbBase(this.b, this.p)}/moodboards/compare?boards=${this.board.id}.${this.base}-${this.board.id}.${now.current_revision}`);
    } catch (_) { /* the plain message below still holds */ }
    if (!this.alive) return;
    if (!cmp) return mbPut(this.msg, h("div", { class: "error", role: "alert" }, h("p", { text: e.message }), kept, now && now.state === "set_aside" ? alt() : null));
    const mine = this.ownChanges(), D = cmp.differences.items, theirs = new Set([...D.added, ...D.removed, ...D.moved, ...D.changed.map(x => x.id)]), both = mine.filter(id => theirs.has(id));
    this.learn(now);
    const name = id => { for (const V of [cmp.sides[1], cmp.sides[0]]) { const it = V.content.items.find(x => x.id === id); if (it) return mbItemName(it, V); } return id; };
    mbPut(this.msg, h("div", { class: "notice warn", role: "alert", "data-testid": "mb-conflict" },
      h("p", {}, h("strong", { text: `Revision ${now.current_revision} was saved elsewhere while you worked on revision ${this.base}. ` }), "Nothing of yours was saved, and all of it is still on this page. Nothing is merged for you."),
      h("p", { class: "label", text: "What changed there" }), mbDiffList(cmp),
      both.length ? h("p", { class: "small", "data-testid": "mb-both", text: `You also changed: ${both.map(name).join("; ")}` }) : null,
      h("div", { class: "actions" },
        h("button", { type: "button", id: "mb-save-on-top", text: `Save mine as revision ${now.current_revision + 1}`, title: "Their revision stays in the history", onclick: async () => { const b0 = this.base; if (!(await this.save(now.current_revision))) this.base = b0; } }), alt(),
        h("button", { type: "button", class: "secondary", id: "mb-take-theirs", text: `Take revision ${now.current_revision} instead`, onclick: () => dialog("Discard your unsaved work?", h("p", { text: `Your changes on this page are lost. Revision ${now.current_revision} is shown instead.` }), "Discard mine", async () => {
          this.adopt(now); this.pending = null; mbPut(this.msg); this.draw(); }) })),
      h("p", { class: "small muted", text: `Saving yours on top replaces what is listed above on the board; revision ${now.current_revision} stays in the history.` })));
  }
  ownChanges() {
    const a = new Map(JSON.parse(this.saved).items.map(x => [x.id, JSON.stringify(x)])), b = new Map(this.payload().items.map(x => [x.id, JSON.stringify(x)]));
    return [...new Set([...a.keys(), ...b.keys()])].filter(id => a.get(id) !== b.get(id));
  }
  keepAlternative() {
    const t = h("input", { type: "text", id: "mb-alt-title", maxlength: 120, value: `${this.work.title.slice(0, 100)} (alternative)`, "aria-label": "Title" });
    dialog("Keep your work as an alternative board", h("div", {}, h("p", { class: "small", text: "Your version becomes a new board that remembers where it came from. The stored board is not changed." }), t), "Create board", async () => {
      const bad = this.problem(); if (bad) throw new Error(bad[0]);
      const x = await api("POST", `${mbBase(this.b, this.p)}/moodboards`, { content: { ...this.payload(), title: t.value }, from: { board: this.board.id, revision: this.base } });
      this.saved = JSON.stringify(this.payload()); this.pending = null;
      this.to(this.p, x.id);
    });
  }

  // ----- decisions, history
  decide(kind, title, text, revision) {
    const note = h("textarea", { id: "mb-decision-note", rows: 2, maxlength: 1000, placeholder: kind === "set_aside" ? "Why? (optional)" : "Note (optional)", "aria-label": "Note" });
    if (kind === "approved") {  // F4-D.4 I4: through the approval preview
      const n = revision || this.base;
      return approvalDialog(title, `${this.url}/approval-preview?revision=${n}`, async fp => {
        const out = await api("POST", `${this.url}/decisions`, { kind, revision: n, note: note.value, impact_fingerprint: fp });
        if (!this.alive) return;
        mbPut(this.msg); this.decided(out); this.draw();
      }, h("div", {}, h("p", { text }), note));
    }
    dialog(title, h("div", {}, h("p", { text }), note), title.split(" ")[0] === "Approve" ? "Approve" : title, async () => {
      const out = await api("POST", `${this.url}/decisions`, { kind, revision: revision || this.base, note: note.value });
      if (!this.alive) return;
      mbPut(this.msg); this.decided(out); this.draw();
    });
  }
  // F4-C.3 X2: an answer about another revision than the one being worked on never becomes the base of unsaved work. Only the standing is taken over;
  // the next save still names the old revision and is refused with the differences shown.
  decided(out) {
    if (out.revision === this.base) { this.board = { ...this.board, ...out, content: this.board.content }; return this.learn(out); }
    if (!this.dirty) { this.adopt(out); return mbPut(this.msg, h("p", { class: "small", "data-testid": "mb-moved-on", text: `Revision ${out.revision} was saved elsewhere meanwhile and is shown now.` })); }
    for (const k of ["state", "state_label", "current_revision", "approved_revision", "updated_at"]) this.board[k] = out[k];
    this.board.is_current = false; this.board.is_approved = out.approved_revision === this.base;
    mbPut(this.msg, h("p", { class: "notice", "data-testid": "mb-behind", text: `Revision ${out.current_revision} was saved elsewhere meanwhile. Your unsaved work is still based on revision ${this.base}; saving shows what changed.` }));
  }
  duplicate() {
    const t = h("input", { type: "text", id: "mb-dup-title", maxlength: 120, value: `${this.work.title.slice(0, 100)} (alternative)`, "aria-label": "Title" });
    const to = this.p ? null : h("select", { id: "mb-dup-place" }, h("option", { value: "", text: "The whole workspace" }), this.projects.map(x => h("option", { value: x.id, text: `Project: ${x.name}` })));
    dialog("Duplicate as alternative", h("div", {}, h("p", { class: "small", text: `A new board from revision ${this.base}. Changing it does not change this one.` }), h("label", {}, h("span", { class: "label", text: "Title" }), t), to ? h("label", {}, h("span", { class: "label", text: "Put it in" }), to) : null), "Duplicate", async () => {
      const x = await api("POST", `${this.url}/duplicate`, { revision: this.base, title: t.value, ...(to && to.value ? { project_id: to.value } : {}) });
      this.to(x.project_id, x.id);
    });
  }
  async history() {
    if (this.panel.querySelector("[data-testid=mb-history-list]")) return mbPut(this.panel);
    let H;
    try { H = await api("GET", `${this.url}/history`); } catch (e) { return this.note(e); }
    const ACT = { created: "Created", duplicated: "Duplicated", saved: "Saved", restored: "Restored" }, DEC = { approved: "approved", approval_withdrawn: "approval withdrawn", set_aside: "board set aside", reopened: "board reopened" };
    const title = x => x.detail.replace(/mb_[0-9a-f]{16}/g, "another board");
    mbPut(this.panel, h("section", { class: "block mb-panel", "data-testid": "mb-history-list" }, h("h3", { text: "History" }), h("ul", { class: "mb-revs" }, H.revisions.map(x => h("li", { "data-revision": x.revision },
      h("strong", { text: `Revision ${x.revision}` }), ` ${ACT[x.action]} ${fmtDate(x.created_at)}${x.detail ? " · " + title(x) : ""} `, x.revision === H.current_revision ? h("span", { class: "tag", text: "Current" }) : null, x.revision === H.approved_revision ? h("span", { class: "tag", text: "Approved" }) : null, " ",
      h("a", { ...this.here(this.board.id, x.revision), text: "Open" }), x.revision !== H.current_revision ? [" · ", h("a", { href: mbHash(this.b, this.p, `&compare=${this.board.id}.${x.revision}-${this.board.id}`), text: "Compare with current" })] : null,
      H.decisions.filter(d => d.revision === x.revision).map(d => h("p", { class: "small muted", text: `${fmtDate(d.created_at)}: ${DEC[d.kind]}${d.note ? ` (“${d.note}”)` : ""}` }))))),
      h("button", { type: "button", class: "secondary", id: "mb-panel-close", text: "Close", onclick: () => mbPut(this.panel) })));
  }
  async restore(confirm) {
    try {
      await api("POST", `${this.url}/restore`, { revision: this.board.current_revision, from: this.board.revision, confirm_locked: confirm });
      this.to(this.p, this.board.id);
    } catch (e) {
      if (!(e.data && e.data.locked_changes && e.data.locked_changes.length)) return this.note(e);
      const L = e.data.locked_changes;
      dialog("This changes locked parts", h("div", {}, h("p", { text: "Restoring this revision would change these locked parts:" }), h("ul", { "data-testid": "mb-locked-changes" }, L.map(x => h("li", { "data-locked": x.id, "data-change": x.change,
        text: `${x.part === "language" ? `${mbCap(x.id)}: ${x.text}` : x.text} (${{ changed: "its content changes", removed: "it is removed", unlocked: "same content, but no longer locked" }[x.change]})` })))), "Restore anyway", () => this.restore(L.map(x => x.id)));
    }
  }

  // ----- permanent deletion (L9): complete impact first, typed phrase, its own dialog
  async deletePicture(iid) {
    const url = `${mbBase(this.b, this.p)}/board-images/${iid}/deletion`, where = p => p ? `project ${(this.projects.find(x => x.id === p) || { name: p }).name}` : "the workspace itself";
    let D;
    const body = h("div", { "data-testid": "mb-deletion" }), phrase = h("input", { type: "text", id: "mb-delete-phrase", autocomplete: "off", spellcheck: "false", "aria-label": "Confirmation phrase" });
    const revs = r => `revision${r.length > 1 ? "s" : ""} ${r.join(", ")}`;
    const list = (title, key, L, f) => h("div", { "data-impact": key, "data-count": L.length }, h("p", { class: "label", text: `${title} (${L.length})` }), L.length ? h("ul", { class: "small" }, L.map(x => h("li", { "data-id": x.id || x.name, text: f(x) }))) : h("p", { class: "small muted", text: "None" }));
    const show = () => {
      const I = D.impact;
      mbPut(body, h("p", {}, h("strong", { text: "This cannot be undone. " }), "The picture disappears from everything listed here. Titles, reasons and notes stay."),
        list("Moodboards", "boards", I.boards, x => `${x.title} (${where(x.project_id)}): ${revs(x.revisions)}${x.in_current ? ", shown now" : ", only in earlier revisions"}`),
        list("Production plans", "plans", I.plans, x => `Plan ${x.number} (${x.status}, ${where(x.project_id)}): ${revs(x.revisions)}${x.cards_now.length ? `, on ${mbPlural(x.cards_now.length, "card")} now` : ""}`),
        list("Storyboard cards, also earlier ones", "cards", I.cards, x => `Card ${x.id} of plan ${(I.plans.find(y => y.id === x.plan) || { number: "?" }).number}: ${revs(x.revisions)}`),
        list("Places it was added to", "uses", I.uses, x => `${x.original_filename}, ${where(x.project_id)}`),
        list(`Files removed from this computer, ${bytesText(I.bytes)}`, "files", I.files, x => `${x.kind === "export" ? "export copy" : x.kind}: ${x.name}, ${x.bytes} bytes`),
        h("p", { class: "small", text: D.limits }), this.dirty ? h("p", { class: "small", text: "Unsaved changes on this page are not part of the list." }) : null,
        h("label", {}, h("span", { class: "label", text: `Type ${D.confirm_phrase} to delete the picture` }), phrase));
    };
    try { D = await api("GET", url); } catch (e) { return this.note(e); }
    if (D.deleted) { await this.refresh(iid); return; }
    show();
    const { dlg, ok } = dialog("Delete this picture permanently", body, "Delete permanently", async () => {
      try { await api("POST", url, { confirm: phrase.value, code: D.code }); } catch (e) {
        if (e.status === 409) { D = await api("GET", url); phrase.value = ""; show(); }
        throw e;
      } finally { Promise.resolve().then(() => Promise.resolve()).then(check); }
      await this.refresh(iid);
    });
    const check = () => { ok.disabled = phrase.value !== D.confirm_phrase; };
    dlg.classList.add("wide"); phrase.addEventListener("input", check); check();
  }
  async refresh(iid) { this.V.images[iid] = (await api("GET", `${mbBase(this.b, this.p)}/board-images/${iid}/record`)).image; if (this.alive) { this.redraw(); this.drawBar(); } }
}

// ---------- comparison: differences only (L5) ----------
const MB_FIELD = { text: "words", aspects: "topics", stance: "stance", reason: "reason", annotations: "notes", crop: "shown part", size: "size", locked: "lock", colours: "colours", section: "section", copied_from: "origin", image_id: "picture", link: "frame", kind: "kind", origin: "origin" };
function mbPart(k) { return k.startsWith("language.") ? `visual language: ${k.slice(9)}` : k; }
function mbDiffList(cmp) {
  const D = cmp.differences, I = D.items, [A, B] = cmp.sides, name = (id, V) => mbItemName(V.content.items.find(x => x.id === id), V), rows = [];
  if (D.parts.length) rows.push(["parts", `Different: ${D.parts.map(mbPart).join(", ")}`]);
  if (D.kind === "revisions") {
    if (I.added.length) rows.push(["added", `Added: ${I.added.map(x => name(x, B)).join("; ")}`]);
    if (I.removed.length) rows.push(["removed", `Removed: ${I.removed.map(x => name(x, A)).join("; ")}`]);
    if (I.moved.length) rows.push(["moved", `Moved: ${I.moved.map(x => name(x, B)).join("; ")}`]);
    for (const c of I.changed) rows.push(["changed", `Changed: ${name(c.id, B)} (${c.fields.map(f => MB_FIELD[f] || f).join(", ")})`]);
  } else {
    rows.push(["shared", I.shared.length ? `On more than one board: ${I.shared.map(x => { const i = x.findIndex(y => y.length); return name(x[i][0], cmp.sides[i]); }).join("; ")}` : "No item is on more than one board"]);
    I.only.forEach((x, i) => rows.push([`only-${i}`, `Only on “${cmp.sides[i].content.title}”: ${x.length ? mbPlural(x.length, "item") : "nothing"}`]));
  }
  if (D.colours.everywhere.length) rows.push(["colours", `Colours everywhere: ${D.colours.everywhere.join(", ")}`]);
  D.colours.only.forEach((x, i) => { if (x.length) rows.push([`colours-${i}`, `Colours only in ${D.kind === "revisions" ? `revision ${cmp.sides[i].revision}` : `“${cmp.sides[i].content.title}”`}: ${x.join(", ")}`]); });
  return h("ul", { class: "small", "data-testid": "mb-differences" }, rows.length ? rows.map(([k, t]) => h("li", { "data-diff": k, text: t })) : h("li", { "data-diff": "none", text: "No difference" }));
}
async function mbComparePage(b, p, spec) {
  const url = `${mbBase(b, p)}/moodboards`, cmp = await api("GET", `${url}/compare?boards=${encodeURIComponent(spec)}`), S = cmp.sides, D = cmp.differences, boards = D.kind === "boards";
  const chosen = { side: null, ids: new Set() }, status = h("div", { "aria-live": "polite", "data-testid": "mb-copy-status" }), bar = h("div", { class: "mb-bar" });
  const label = (it, i) => {
    if (boards) { const x = D.items.shared.find(x => x[i].includes(it.id)); return x ? `Also on ${x.map((y, j) => j !== i && y.length ? `“${S[j].content.title}”` : null).filter(Boolean).join(", ") || "this board twice"}` : "Only here"; }
    const t = [i ? D.items.added.includes(it.id) && "Added" : D.items.removed.includes(it.id) && "Removed later", D.items.moved.includes(it.id) && "Moved", D.items.changed.some(c => c.id === it.id) && "Changed"].filter(Boolean);
    return t.join(" · ");
  };
  const drawBar = () => {
    if (!boards) return;
    if (!chosen.ids.size) return mbPut(bar, h("span", { class: "small muted", text: "Tick items to copy them to another of these boards." }));
    const to = S.filter((x, i) => i !== chosen.side && x.id !== S[chosen.side].id && x.is_current && x.state !== "set_aside"), sel = h("select", { id: "mb-copy-to", "aria-label": "Copy to" }, to.map(x => h("option", { value: x.id, text: x.content.title })));
    const go = h("button", { type: "button", id: "mb-copy", disabled: !to.length, text: `Copy ${mbPlural(chosen.ids.size, "item")}`, onclick: async () => {
      const t = to.find(x => x.id === sel.value), from = S[chosen.side];
      go.disabled = true;
      try {
        const out = await api("POST", `${url}/${t.id}/combine`, { revision: t.revision, from: { board: from.id, revision: from.revision }, items: from.content.items.map(x => x.id).filter(x => chosen.ids.has(x)) });
        mbPut(status, h("p", { class: "small" }, `Copied to “${t.content.title}”, now revision ${out.revision}. “${from.content.title}” is unchanged. `, h("a", { href: mbHash(b, p, `&board=${t.id}`), id: "mb-copied-open", text: "Open it" })));
        t.revision = out.revision; chosen.ids.clear(); document.querySelectorAll("[data-copy-item]").forEach(x => { x.checked = false; }); drawBar();
      } catch (e) { go.disabled = false; mbPut(status, errorBox(e)); }
    } });
    mbPut(bar, go, h("span", { class: "small", text: " from " }), h("strong", { text: S[chosen.side].content.title }), h("span", { class: "small", text: " to " }), to.length ? sel : h("span", { class: "small", text: "no other board here that can be changed" }));
  };
  const side = (x, i) => {
    const ct = x.content, lang = MB_LANGUAGE.filter(k => ct.language[k] && ct.language[k].text);
    return h("section", { class: "mb-col", "data-side": i }, h("h2", {}, h("a", { href: mbHash(b, p, `&board=${x.id}${x.is_current ? "" : `&revision=${x.revision}`}`), text: ct.title })),
      h("p", { class: "small" }, boards ? mbStateTag(x) : h("span", { class: "tag", text: `Revision ${x.revision}${x.is_current ? ", current" : ""}${x.is_approved ? ", approved" : ""}` })), textOr(ct.intent, "No intent written."),
      lang.length ? h("dl", { class: "small" }, lang.map(k => [h("dt", { text: mbCap(k) }), h("dd", { class: "pre", text: ct.language[k].text })])) : h("p", { class: "small empty", text: "No visual language written." }),
      h("ul", { class: "mb-grid mb-small" }, ct.items.map(it => {
        const pic = it.kind === "image" || it.kind === "frame", box = boards ? h("input", { type: "checkbox", "data-copy-item": it.id, "aria-label": `Choose ${mbItemName(it, x)}`, onchange: e => {
          if (chosen.side !== i) { chosen.ids.clear(); chosen.side = i; document.querySelectorAll(`[data-copy-item]`).forEach(y => { if (y !== e.target) y.checked = false; }); }
          e.target.checked ? chosen.ids.add(it.id) : chosen.ids.delete(it.id); drawBar(); } }) : null;
        return h("li", { class: `mb-tile size-L${it.stance ? " st-" + it.stance : ""}`, "data-item": it.id }, pic ? mbPicture(it, x, b, p, mbImg) : it.kind === "palette" ? h("div", { class: "mb-pal" }, it.colours.map(c => mbSwatch(c.hex))) : h("div", { class: "mb-words", text: it.text }),
          pic ? h("p", { class: "mb-src small", "data-source-label": "", text: mbSource(it, x)[0] }) : null, it.kind === "palette" ? it.colours.map(c => h("p", { class: "small", text: mbColourText(c) })) : null,
          it.stance ? h("span", { class: `mb-stance ${it.stance}`, text: MB_STANCE[it.stance] }) : null, it.reason ? h("p", { class: "small", text: it.reason }) : null, h("p", { class: "small muted" }, box, box ? " " : "", h("span", { "data-where": "", text: label(it, i) })));
      })));
  };
  drawBar();
  const cols = h("div", { class: "mb-cols" }, S.map(side)); cols.style.setProperty("--n", S.length);
  return h("div", { "data-testid": "mb-compare-page" }, h("p", {}, h("a", { href: mbHash(b, p), text: "All boards" })), h("h1", { text: boards ? "Side by side" : `${S[1].content.title}: revisions ${S[0].revision} and ${S[1].revision}` }),
    h("p", { class: "small muted", text: "Differences only. Nothing is scored or recommended." }), mbDiffList(cmp), bar, status, cols);
}
