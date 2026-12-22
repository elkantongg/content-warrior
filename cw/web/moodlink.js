// Content Warrior F4-C.3: what a moodboard informs, and the moodboard inside a conversation (docs/F4C3_ACCEPTANCE.md). Vanilla JS after moodboard.js.
// The editor is the same MoodEditor on the same routes (N1). Links, their states and permissions are read from the server; none is kept here.
// Everything that stores something is a button that says so (N4). A value taken from a board goes into the open draft, which its own Save stores (N5).
"use strict";

const mlQuote = t => `“${t}”`;
const mlTags = x => x.states.map((s, i) => h("span", { class: `tag ml-${s}`, "data-link-state": s, text: x.state_labels[i] }));
function mlStand(B) { return `now at revision ${B.current_revision}, ${B.approved_revision ? `revision ${B.approved_revision} approved` : "none approved"}`; }
function mlBoardHref(b, x, rev) { return mbHash(b, x.board.project_id, `&board=${x.board.id}${rev ? `&revision=${rev}` : ""}`); }
function mlMenu(id, text, kids) { return h("details", { class: "ml-menu", id }, h("summary", { class: "small", text }), kids); }

// The boards that can be linked here: those of the project and those of the workspace itself.
async function mlBoards(b, p) {
  const own = (await api("GET", `${mbBase(b, p)}/moodboards`)).boards, ws = p ? (await api("GET", `${mbBase(b, null)}/moodboards`)).boards : [];
  return [...own, ...ws].filter(x => x.state !== "set_aside");
}
function mlPick(boards, id) {
  return h("select", { id, "aria-label": "Moodboard" }, boards.map(x => h("option", { value: x.id, text: `${x.title} · revision ${x.current_revision}${x.approved_revision === x.current_revision ? ", approved" : ""}${x.project_id ? "" : " · workspace"}` })));
}

// ---------- links on the pages that own the target ----------
class MoodLinks {
  // o: plan = the version links are read against, target = the record new links name, ro = no controls
  constructor(b, p, o) { Object.assign(this, { b, p, links: [], boards: [], boxes: [] }, o); }
  get url() { return `${mbBase(this.b, this.p)}/moodboard-links`; }
  async load() {
    try { [this.links, this.boards] = [(await api("GET", `${this.url}${this.plan ? `?plan=${this.plan}` : ""}`)).links, await mlBoards(this.b, this.p)]; } catch (e) { if (e instanceof StaleNavigation) throw e; this.failed = e; }
    return this;
  }
  async again() { await this.load(); this.boxes = this.boxes.filter(x => x.el.isConnected); this.boxes.forEach(x => this.fill(x)); }
  at(kind, id, item) { return this.links.filter(x => x.target.kind === kind && (kind === "direction" ? x.target.id === id : x.target.item === item)); }
  box(kind, id, item, take) {
    const x = { el: h("div", { class: "ml", "data-links": item || id }), kind, id, item, take };
    this.boxes.push(x); this.fill(x);
    return x.el;
  }
  fill(x) {
    const L = this.at(x.kind, x.id, x.item), msg = h("div", { "aria-live": "polite" }), target = { kind: x.kind, id: x.id, ...(x.item ? { item: x.item } : {}) };
    const act = fn => async e => { e.target.disabled = true; try { await fn(); await this.again(); } catch (err) { if (err instanceof StaleNavigation) return; e.target.disabled = false; mbPut(msg, errorBox(err)); } };
    const left = this.boards.filter(y => !L.some(l => l.board.id === y.id));
    mbPut(x.el, L.length ? h("ul", { class: "small ml-list" }, L.map(l => h("li", { "data-link": l.id, "data-states": l.states.join(" ") },
      h("a", { href: mlBoardHref(this.b, l, l.board.revision), text: `${mlQuote(l.board.title)}, revision ${l.board.revision}` }), " ", mlTags(l), h("span", { class: "muted", text: ` ${mlStand(l.board)}` }), l.note ? h("span", { class: "pre", text: ` · ${l.note}` }) : null,
      this.ro ? null : [" ", l.states.includes("board_changed") && l.board.state !== "set_aside" ? h("button", { type: "button", class: "link small", "data-renew": l.id, text: `Point to revision ${l.board.current_revision}`, onclick: act(() => api("POST", this.url, { board: l.board.id, revision: l.board.current_revision, target, note: l.note, renews: l.id })) }) : null, " ",
        l.production.latest_approved && l.production.latest_approved !== l.board.current_revision && l.board.state !== "set_aside" ? h("button", { type: "button", class: "link small", "data-renew-approved": l.id, text: `Point to approved revision ${l.production.latest_approved}`, onclick: act(() => api("POST", this.url, { board: l.board.id, revision: l.production.latest_approved, target, note: l.note, renews: l.id })) }) : null, " ",
        h("button", { type: "button", class: "link small", "data-unlink": l.id, text: "Withdraw link", onclick: act(() => api("POST", `${this.url}/${l.id}/withdraw`, {})) })]))) : null,
      this.ro || !this.boards.length ? null : h("p", { class: "small ml-acts" }, left.length ? h("button", { type: "button", class: "link small", "data-link-board": x.item || x.id, text: "Link a moodboard", onclick: () => this.linkDialog(target, left) }) : null,
        (x.take || []).map(t => [" ", h("button", { type: "button", class: "link small", "data-take": t.what, text: t.text, onclick: () => this.takeDialog(x, t) })])), msg);
  }
  linkDialog(target, boards) {
    const sel = mlPick(boards, "ml-board"), note = h("input", { type: "text", id: "ml-note", maxlength: 300, placeholder: "What it should inform (optional)", "aria-label": "Note" });
    dialog("Link a moodboard", h("div", {}, h("p", { class: "small", text: "The link names the revision shown here. Later revisions do not move it, and it changes neither the board nor this record." }), sel, note), "Link", async () => {
      const x = boards.find(y => y.id === sel.value);
      await api("POST", this.url, { board: x.id, revision: x.current_revision, target, note: note.value });
      await this.again();
    });
  }
  // Take one picture, colour or note of a saved board revision into the open draft.
  takeDialog(x, t) {
    // The linked revision first. The latest approved one and the current one are other revisions: choices of their own that say so.
    const L = this.at(x.kind, x.id, x.item), of = (y, rev, why) => ({ id: y.id, project_id: y.project_id, title: y.title, rev, why });
    const linked = L.map(l => of(l.board, l.board.revision, l.production.label)), all = [...linked];
    for (const y of [...L.filter(l => l.production.latest_approved).map(l => of(l.board, l.production.latest_approved, `latest approved revision ${l.production.latest_approved}, not linked`)),
      ...this.boards.map(q => of(q, q.current_revision, `revision ${q.current_revision}${linked.some(l => l.id === q.id) ? ", not linked" : ""}`))]) if (!all.some(a => a.id === y.id && a.rev === y.rev)) all.push(y);
    const sel = h("select", { id: "ml-from", "aria-label": "Moodboard", onchange: () => show() }, all.map((y, i) => h("option", { value: i, text: `${y.title} · ${y.why}${i < linked.length ? " · linked here" : ""}` })));
    const list = h("div", { "data-testid": "ml-take" });
    let turn = 0;
    const show = async () => {
      const y = all[+sel.value], n = ++turn;
      mbPut(list, h("p", { class: "small muted", text: "Reading the board…" }));
      let B;
      try { B = await api("GET", `${mbBase(this.b, y.project_id)}/moodboards/${y.id}?revision=${y.rev}`); } catch (e) { return n === turn && mbPut(list, errorBox(e)); }
      if (n !== turn) return;
      const take = (body, label) => async e => {
        e.currentTarget.disabled = true;
        try { const out = await api("POST", `${mbBase(this.b, this.p)}/moodboards/${y.id}/adopt`, { revision: y.rev, ...body }); dlg.close(); await t.use(out); }
        catch (err) { if (!(err instanceof StaleNavigation)) mbPut(list, errorBox(err), h("button", { type: "button", class: "secondary small", text: "Back", onclick: show })); }
      };
      const I = B.content.items, parts = t.what === "image" ? I.filter(it => it.kind === "image" || it.kind === "frame").map(it => h("li", { "data-take-item": it.id }, h("button", { type: "button", class: "mb-lib-pick", disabled: !!mbSource(it, B)[2], "aria-label": `Use ${mbItemName(it, B)}`, onclick: take({ item: it.id }) },
          mbPicture({ ...it, crop: null }, B, this.b, y.project_id, mbImg)), h("span", { class: "small", text: mbSource(it, B)[0] })))
        : t.what === "colour" ? I.filter(it => it.kind === "palette").flatMap(it => it.colours.map((c, i) => h("li", { "data-take-colour": c.hex }, h("button", { type: "button", class: "mb-chip", onclick: take({ item: it.id, colour: i }) }, mbSwatch(c.hex), ` ${mbColourText(c)}`))))
        : MB_LANGUAGE.filter(k => B.content.language[k] && B.content.language[k].text).map(k => h("li", { "data-take-note": k }, h("button", { type: "button", class: "link", text: `${mbCap(k)}: ${B.content.language[k].text}`, onclick: take({ note: k }) })));
      mbPut(list, parts.length ? h("ul", { class: t.what === "image" ? "mb-lib" : "ml-take" }, parts) : h("p", { class: "empty", text: { image: "No picture on this revision.", colour: "No colours on this revision.", note: "No visual language written on this revision." }[t.what] }));
    };
    const { dlg, ok } = dialog(t.text, h("div", {}, h("p", { class: "small", text: "It goes into your open draft. The draft is stored when you save it." }), sel, list), "Close", async () => {});
    dlg.querySelector("#dialog-cancel").remove(); ok.className = "secondary"; dlg.classList.add("wide");
    show();
  }
  // Y4: a new direction has no links of the one before it; carrying them over is a click and makes new rows.
  carry(from, to) {
    const L = this.at("direction", from.id).filter(l => l.board.state !== "set_aside" && !this.at("direction", to.id).some(x => x.board.id === l.board.id));
    if (!L.length || this.ro) return null;
    const out = h("div", { "aria-live": "polite" });
    return h("div", { "data-testid": "ml-carry" }, h("button", { type: "button", class: "secondary small", id: "ml-carry", text: `Carry over ${mbPlural(L.length, "moodboard link")} from direction ${from.number}`, onclick: async e => {
      e.target.disabled = true;
      try { for (const l of L) await api("POST", this.url, { board: l.board.id, revision: l.board.revision, target: { kind: "direction", id: to.id }, note: l.note }); e.target.closest("[data-testid=ml-carry]").remove(); await this.again(); } catch (x) { e.target.disabled = false; mbPut(out, errorBox(x)); }
    } }), out);
  }
}

// ---------- read-only lists for Production and Project overview (Y6) ----------
function mlReadOnly(b, L, where) {
  return h("ul", { class: "small ml-list" }, L.map(l => h("li", { "data-link": l.id, "data-states": l.states.join(" ") }, where ? `${l.target.label_now || l.target.label}: ` : null,
    h("a", { href: mlBoardHref(b, l, l.production.revision), text: mlQuote(l.board.title) }), h("span", { "data-production": l.production.approved ? "approved" : "exploring", text: ` · linked: ${l.production.label} ` }), mlTags(l),
    l.production.latest_approved ? h("span", { "data-latest-approved": l.production.latest_approved }, " · ", h("a", { href: mlBoardHref(b, l, l.production.latest_approved), text: `latest approved: revision ${l.production.latest_approved}` }), ", not linked") : null, l.note ? ` · ${l.note}` : null)));
}
async function mlShotLinks(b, p, plan) { return (await api("GET", `${mbBase(b, p)}/moodboard-links?plan=${plan}`)).links.filter(x => x.target.kind === "shot"); }
function mlOverview(b, p, d) {
  if (!d.boards_total && !d.links.length) return null;  // M21: a project without boards says nothing about them
  return h("section", { class: "block", "data-testid": "ov-moodboards" }, h("h2", { text: "Moodboards" }),
    d.boards.length ? h("ul", { class: "list small" }, d.boards.map(x => h("li", { "data-board": x.id }, h("a", { href: mbHash(b, p, `&board=${x.id}`), text: x.title }), ` · revision ${x.current_revision} · ${x.approved_revision ? `revision ${x.approved_revision} approved` : "none approved"}`))) : null,
    d.links.length ? [h("h3", { text: "What they inform" }), mlReadOnly(b, d.links, true)] : null);
}

// ---------- link history of one displayed direction (CW-PARALLEL-DIRECTION-LINK-HISTORY-01, docs/PARALLEL_DIRECTION_LINK_HISTORY.md) ----------
// Read-only provenance: one scoped GET when opened or refreshed, nothing kept beyond this element, no controls but Refresh.
const DH_ML = /^ml_[0-9a-f]{16}$/, DH_MB = /^mb_[0-9a-f]{16}$/, DH_ISO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$/;
const dhIso = s => typeof s === "string" && DH_ISO.test(s) && !Number.isNaN(Date.parse(s));
const dhStr = s => s === null || s === undefined || typeof s === "string";
const dhObj = o => !!o && typeof o === "object" && !Array.isArray(o);
const dhOwn = (o, k) => dhObj(o) && Object.prototype.hasOwnProperty.call(o, k) ? o[k] : undefined;
const dhInt = n => Number.isInteger(n) && n > 0;
function dhValid(d, dirId, p) {
  const L = dhOwn(d, "links");
  if (!Array.isArray(L)) return null;
  for (const x of L) {
    const B = dhOwn(x, "board"), T = dhOwn(x, "target"), S = dhOwn(x, "states"), SL = dhOwn(x, "state_labels");
    if (!dhObj(x) || typeof x.id !== "string" || !DH_ML.test(x.id) || !dhObj(T) || dhOwn(T, "kind") !== "direction" || dhOwn(T, "id") !== dirId
      || dhOwn(x, "project_id") !== p || !dhObj(B) || typeof B.id !== "string" || !DH_MB.test(B.id) || !(dhOwn(B, "project_id") === null || dhOwn(B, "project_id") === p)
      || !dhInt(dhOwn(B, "revision")) || !dhIso(dhOwn(x, "created_at")) || !(dhOwn(x, "withdrawn_at") === null || dhOwn(x, "withdrawn_at") === undefined || dhIso(x.withdrawn_at))
      || !dhStr(dhOwn(x, "withdraw_reason")) || !dhStr(dhOwn(x, "note")) || !dhStr(dhOwn(B, "title"))
      || !Array.isArray(S) || !Array.isArray(SL) || S.length !== SL.length || !S.every(s => typeof s === "string") || !SL.every(s => typeof s === "string")) return null;
  }
  return L;
}
function dhRow(b, x) {
  const B = x.board, P = dhOwn(x, "production"), cur = dhOwn(B, "current_revision"), apr = dhOwn(B, "approved_revision"), off = dhOwn(x, "sources_withdrawn");
  const now = [dhInt(cur) ? `at revision ${cur}` : "current revision not recorded", dhInt(apr) ? `revision ${apr} approved` : apr === null ? "none approved" : "approval not recorded",
    dhOwn(B, "state") === "set_aside" ? "set aside" : null].filter(Boolean).join(", ");
  return h("li", { "data-history-link": x.id, "data-withdrawn": x.withdrawn_at ? "yes" : "no", "data-pinned": String(B.revision) },
    h("a", { href: mlBoardHref(b, x, B.revision), "data-history-open": B.revision, text: `${mlQuote(B.title || "untitled")}, revision ${B.revision}` }),
    h("span", { class: "muted", text: ` · board ${B.id} · linked ${fmtDate(x.created_at)}` }),
    x.note ? h("span", { class: "pre", text: ` · note: ${x.note}` }) : null, " ",
    x.state_labels.map((t, i) => h("span", { class: "tag", "data-history-state": x.states[i], text: t })),
    typeof dhOwn(P, "label") === "string" ? h("span", { "data-history-standing": "", text: ` · linked revision: ${P.label}` }) : null,
    h("span", { class: "muted", "data-history-board-now": "", text: ` · board now: ${now}` }),
    Number.isInteger(off) && off > 0 ? h("span", { "data-history-permission": off, text: ` · permission withdrawn for ${off} source${off === 1 ? "" : "s"}` }) : null,
    x.withdrawn_at ? h("span", { "data-history-withdrawn": x.withdrawn_at, text: ` · withdrawn ${fmtDate(x.withdrawn_at)}: ${typeof x.withdraw_reason === "string" ? x.withdraw_reason : "reason not recorded"}` }) : null);
}
function mlDirHistory(b, p, dir) {
  const body = h("div", { "aria-live": "polite", "data-testid": "dh-body" });
  const el = h("details", { class: "ml-history", "data-testid": "direction-link-history", "data-direction": dir.id, "data-state": "closed" },
    h("summary", { class: "small", text: `Moodboard link history of direction ${dir.number} (read only)` }), body);
  let turn = 0;
  const set = (st, ...kids) => { el.dataset.state = st; mbPut(body, ...kids); };
  const read = async () => {
    const n = ++turn, nav = state.nav, epoch = state.wsEpoch, live = () => n === turn && el.isConnected && el.open && nav === state.nav && epoch === state.wsEpoch;
    set("loading", h("p", { class: "small muted", text: "Reading link history…" }));
    let d;
    try { d = await api("GET", `${mbBase(b, p)}/moodboard-links?target=${encodeURIComponent(dir.id)}`); }
    catch (e) { if (e instanceof StaleNavigation || !live()) return; return set("failed", h("p", { class: "small", text: "Link history could not be read." }), errorBox(e), refresh()); }
    if (!live()) return;
    const L = dhValid(d, dir.id, p);
    if (!L) return set("unavailable", h("p", { class: "small", text: "The link history returned could not be verified, so none is shown." }), refresh());
    const at = h("p", { class: "small muted", "data-testid": "dh-as-of", text: `As read at ${fmtDate(new Date().toISOString())}; it does not update by itself.` });
    if (!L.length) return set("empty", at, h("p", { class: "empty", text: "No moodboard has ever been linked to this direction." }), refresh());
    const on = L.filter(x => !x.withdrawn_at), off = L.filter(x => x.withdrawn_at);
    set("ok", at, h("h4", { text: "Linked now" }), on.length ? h("ul", { class: "small", "data-testid": "dh-now" }, on.map(x => dhRow(b, x))) : h("p", { class: "small muted", text: "None linked now." }),
      h("h4", { text: "Formerly linked" }), off.length ? h("ul", { class: "small", "data-testid": "dh-former" }, off.map(x => dhRow(b, x))) : h("p", { class: "small muted", text: "None withdrawn or renewed." }), refresh());
  };
  const refresh = () => h("button", { type: "button", class: "link small", "data-testid": "dh-refresh", text: "Refresh", onclick: () => { read().catch(() => {}); } });
  el.addEventListener("toggle", () => { if (el.open) read().catch(() => {}); else { turn++; set("closed"); } });
  return el;
}

// ---------- a reference frame onto a board (Y7): opened there, unsaved ----------
async function mlFrameToBoard(b, p, asset, job, frame, file) {
  const boards = (await api("GET", `${mbBase(b, p)}/moodboards`)).boards.filter(x => x.state !== "set_aside");
  if (!boards.length) return dialog("Add to a moodboard", h("p", { text: "This project has no moodboard yet. Create one first, then add the frame." }), "Open moodboards", async () => { location.hash = mbHash(b, p); });
  const sel = mlPick(boards, "ml-frame-board");
  dialog("Add to a moodboard", h("div", {}, h("p", { class: "small", text: "Opens the board with this frame on it. Nothing is stored until you save the board." }), sel), "Open the board", async () => {
    const perm = (await api("GET", `${assetBase(b, p, asset)}/source`)).permission, link = { asset_id: asset, job_id: job, ref: frame.ref };
    if (perm.state !== "active") throw new Error("Permission for this reference was withdrawn; its frames cannot be used.");
    const it = { id: newItemId("mi"), kind: "frame", link, section: null, size: "M", text: "", aspects: [], stance: null, reason: "", origin: "founder", crop: null, annotations: [] };
    (mbCarry[sel.value] = mbCarry[sel.value] || []).push({ it, V: { images: {}, references: { [asset]: { available: true, permission: perm, file } }, evidence: { [mbEvKey(link)]: { type: "frame_image", t_start: frame.t_start, jpg: frame.value.jpg } } }, text: "The frame is on the board, not stored yet. Save the board to keep it." });
    location.hash = mbHash(b, p, `&board=${sel.value}`);
  });
}

// ---------- the moodboard inside a conversation ----------
// state.inline = { b, conv, E }: the one live editor. Posting a message draws the conversation again around it; leaving asks first (N9).
function mlHold() {  // F4-D.3: one guard for every editor in the conversation (board and records), naming each dirty one
  window.addEventListener("beforeunload", mbUnload);
  state.leave = () => { const n = inlineDirtyNames(); return n.length ? n.join("; ") : null; };
  state.guards.push(() => inlineDirtyNames().length > 0);
}
function inlineDirtyNames() {
  const I = state.inline, out = I && I.E.dirty ? [`the moodboard ${mlQuote(I.E.work.title || "untitled")}`] : [];
  for (const x of state.editors || []) if (x.E && x.E.dirty) out.push(x.name);
  return out;
}
async function mlConversation(b, conv) {
  const p = conv.project_id || null, base = mbBase(b, p), target = { kind: "conversation", id: conv.id };
  let L = [];
  const load = async () => { L = (await api("GET", `${base}/moodboard-links?target=${conv.id}`)).links; };
  await load();
  const msg = h("div", { "aria-live": "polite" }), el = h("section", { class: "ml-inline", "data-testid": "conv-mood" });
  const fail = e => { if (!(e instanceof StaleNavigation)) mbPut(msg, errorBox(e)); };
  const act = fn => async e => { const t = e.currentTarget; t.disabled = true; try { await fn(); } catch (x) { fail(x); } t.disabled = false; };
  const free = async () => { const I = state.inline; return !I || !I.E.dirty || confirmDiscard(`the moodboard ${mlQuote(I.E.work.title || "untitled")}`); };
  const host = {
    conv: conv.id,  // F4-D.3: saves from here record this conversation (made_in)
    show: async (place, id, rev) => {
      try {
        if (!(await free())) return;
        const url = `${mbBase(b, place)}/moodboards/${id}`;
        const [board, brand, projects] = await Promise.all([api("GET", url + (rev ? `?revision=${rev}` : "")), api("GET", `/api/brands/${b}`), api("GET", `/api/brands/${b}/projects`)]);
        const E = new MoodEditor({ b, p: place, projects: projects.projects, brand, board, ro: !!rev, host });
        state.inline = { b, conv: conv.id, E }; mlHold(); mount(); E.root.scrollIntoView({ block: "nearest" });
      } catch (e) { fail(e); }
    },
    close: async () => { if (!(await free())) return; state.inline = null; main().classList.remove("studio-wide"); mbPut(el, msg); button.focus(); },
  };
  const mount = () => {
    const E = state.inline.E;
    E.host = host; main().classList.add("studio-wide");
    mbPut(el, msg, h("div", { class: "ml-head" }, h("strong", { text: "Moodboard in this conversation" }), h("span", { class: "small muted", text: "The same board as on its own page. Messages do not change it, and it is not sent with them." }),
      h("button", { type: "button", class: "secondary small", id: "ml-close", text: "Close board", onclick: host.close })), E.root);
  };
  const link = (x, rev, old) => api("POST", `${base}/moodboard-links`, { board: x, revision: rev, target, ...(old ? { renews: old } : {}) });
  const chooser = async () => {
    if (el.querySelector("[data-testid=ml-chooser]")) return mbPut(el, msg);
    const boards = await mlBoards(b, p), on = L.filter(x => !x.withdrawn_at), left = boards.filter(x => !on.some(y => y.board.id === x.id)), sel = mlPick(left, "ml-conv-board");
    const title = h("input", { type: "text", id: "ml-new-title", maxlength: 120, placeholder: "Title of a new board", "aria-label": "Title of a new board" });
    mbPut(msg);
    mbPut(el, msg, h("div", { class: "block mb-panel", "data-testid": "ml-chooser" }, h("p", { class: "small", text: `Optional. A board belongs to ${p ? "this project" : "the workspace"}; the conversation refers to the revision it had when you put it here.` }),
      on.length ? h("ul", { class: "small ml-list" }, on.map(x => h("li", {}, h("button", { type: "button", class: "link", "data-work": x.board.id, text: `Work on ${mlQuote(x.board.title)}`, onclick: () => host.show(x.board.project_id, x.board.id) })))) : null,
      left.length ? h("div", { class: "mb-row" }, sel, h("button", { type: "button", class: "secondary", id: "ml-conv-link", text: "Put it in this conversation", onclick: act(async () => {
        const x = left.find(y => y.id === sel.value); await link(x.id, x.current_revision); await refresh(); await host.show(x.project_id, x.id); }) })) : null,
      h("form", { class: "mb-new", onsubmit: e => { e.preventDefault(); make.click(); } }, title, make)));
  };
  const make = h("button", { type: "button", id: "ml-conv-new", text: "Create a board here", onclick: act(async () => {
    const t = document.getElementById("ml-new-title");
    if (!t.value.trim()) { t.focus(); throw new Error("Give the board a title. Everything else can stay empty."); }
    const x = await api("POST", `${base}/moodboards`, { content: { title: t.value } });
    await link(x.id, 1); await refresh(); await host.show(p, x.id); }) });
  const button = h("button", { type: "button", class: "secondary", id: "conv-moodboard", text: "Moodboard", onclick: act(async () => {
    if (state.inline) return state.inline.E.root.scrollIntoView({ block: "nearest" });
    await chooser(); }) });

  // What the conversation refers to: one entry per link, at the time it was made, also when it was renewed or withdrawn later (Y1).
  const entry = x => h("li", { class: "msg ml-ref", "data-link": x.id, "data-at": x.created_at, "data-withdrawn": x.withdrawn_at ? "yes" : "no", "data-states": x.states.join(" ") },
    h("p", { class: "small" }, h("strong", { text: "Moodboard " }), h("button", { type: "button", class: "link", "data-open-revision": x.board.revision, text: `${mlQuote(x.board.title)}, revision ${x.board.revision}`, onclick: () => host.show(x.board.project_id, x.board.id, x.board.revision) }),
      " ", x.withdrawn_at ? h("span", { class: "tag", text: `No longer referred to: ${x.withdraw_reason}` }) : mlTags(x), h("span", { class: "muted", text: ` ${mlStand(x.board)} · put here ${fmtDate(x.created_at)}` })),
    x.withdrawn_at ? null : h("p", { class: "small" }, x.board.state === "set_aside" ? null : h("button", { type: "button", class: "link small", "data-work": x.board.id, text: "Work on it here", onclick: () => host.show(x.board.project_id, x.board.id) }), " ",
      x.states.includes("board_changed") && x.board.state !== "set_aside" ? h("button", { type: "button", class: "link small", "data-renew": x.id, text: `Refer to revision ${x.board.current_revision} from now on`, onclick: act(async () => { await link(x.board.id, x.board.current_revision, x.id); await refresh(); }) }) : null, " ",
      h("button", { type: "button", class: "link small", "data-unlink": x.id, text: "Stop referring to it", onclick: act(async () => { await api("POST", `${base}/moodboard-links/${x.id}/withdraw`, {}); await refresh(); }) })));
  let thread = null;
  const place = ol => {
    thread = ol;
    ol.querySelectorAll(".ml-ref").forEach(x => x.remove());
    for (const x of L) {
      const next = [...ol.children].find(c => (c.dataset.at || "") > x.created_at);
      next ? ol.insertBefore(entry(x), next) : ol.append(entry(x));
    }
  };
  const refresh = async () => { await load(); if (thread) place(thread); };
  host.saved = () => refresh().catch(() => {});
  if (state.inline && state.inline.b === b && state.inline.conv === conv.id) mount(); else mbPut(el, msg);
  return { el, button, place };
}
