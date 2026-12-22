// Content Warrior W1a/W1b/W1c frontend (consultation lives in consult.js). Vanilla JS, no build step.
// Safety rule: data is written with textContent / DOM properties only, never parsed as HTML.
"use strict";

const state = { csrf: null, caps: [], brands: null, nav: 0,
  // W1.5: the active workspace (a brand record). Every page reads only this workspace's records.
  // wsEpoch increments on every switch; any response (GET or mutation) that started under an older
  // epoch is discarded, so a slow reply can never render or navigate into another workspace.
  ws: null, wsPrev: null, wsEpoch: 0, routes: {}, maxWs: 200, formDirty: false, guards: [],
  // W4-A U1: the active project of each workspace (ws -> {id, name}); never applied to another workspace.
  proj: {}, inline: null, drafts: {} };
// W1b C2: every route change increments state.nav. A GET response that arrives after the route
// changed is discarded (StaleNavigation) instead of rendering over the newer page.
class StaleNavigation extends Error {}

// ---------- DOM helper ----------
function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [k, val] of Object.entries(attrs || {})) {
    if (val === null || val === undefined || val === false) continue;
    if (k === "class") el.className = val;
    else if (k === "text") el.textContent = val;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), val);
    else if (k === "value") el.value = val;
    else if (k === "disabled" || k === "required" || k === "selected" || k === "open") el[k] = !!val;
    else el.setAttribute(k, String(val));
  }
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}
const main = () => document.getElementById("main");
function render(...nodes) {
  const m = main(); m.replaceChildren(...nodes.filter(n => n !== null && n !== undefined));
  m.dataset.nav = String(state.nav);  // which route drew this page (browser tests wait for the CURRENT route's render)
  m.focus({ preventScroll: true }); window.scrollTo(0, 0);
}
const HEX = /^#[0-9A-Fa-f]{6}$/;
function chip(hex) { const s = h("span"); if (HEX.test(hex)) s.style.backgroundColor = hex; return s; }
function fmtDate(iso) { if (!iso) return "—"; const d = new Date(iso); return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }); }
function textOr(s, empty) { return s && s.trim() ? h("div", { class: "prose", text: s }) : h("p", { class: "empty", text: empty || "Not recorded yet." }); }

// ---------- API ----------
class ApiError extends Error { constructor(status, msg, data) { super(msg); this.status = status; this.data = data || null; } }
async function api(method, path, body) {
  const nav = state.nav, epoch = state.wsEpoch;
  const opts = { method, credentials: "same-origin", headers: {} };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.headers["X-CW-CSRF"] = state.csrf || "";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  let data = null;
  try { data = await res.json(); } catch (_) { /* empty */ }
  if (epoch !== state.wsEpoch) throw new StaleNavigation();  // W1.5: another workspace is active now
  if (method === "GET" && nav !== state.nav) throw new StaleNavigation();
  if (!res.ok) throw new ApiError(res.status, (data && data.error) || res.statusText, data);
  return data;
}
async function brands(force) {
  if (force || !state.brands) state.brands = (await api("GET", "/api/brands")).brands;
  return state.brands;
}

// ---------- Workspaces (W1.5) ----------
// A workspace is one brand record and everything scoped to it. The rail switches between them; the
// server enforces the scope on every request (ids of another workspace are 404).
const WS_COLORS = ["#3D5A80", "#B5523B", "#2E7D5B", "#7A4E9E", "#C08A1E", "#1F7A8C", "#A23B6B", "#4F5D2F", "#5B5F66", "#1C1B18"];
const WS_ICONS = {
  monogram: null,
  spark: ["M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2z"],
  chart: ["M4 20h16", "M7 16v-5", "M12 16V7", "M17 16v-8"],
  quote: ["M6 7h5v5c0 3-2 5-5 6", "M14 7h5v5c0 3-2 5-5 6"],
  bag: ["M5 8h14l-1 12H6z", "M9 8V6a3 3 0 0 1 6 0v2"],
  camera: ["M4 8h4l2-2h4l2 2h4v11H4z", "M12 16.5a3 3 0 1 0 0-6 3 3 0 0 0 0 6z"],
  person: ["M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z", "M4 21c1-4 4-6 8-6s7 2 8 6"],
  bolt: ["M13 3L5 14h6l-1 7 8-11h-6z"],
  leaf: ["M5 19C5 10 11 5 20 5c0 9-5 15-14 15z", "M5 19l7-7"],
  globe: ["M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z", "M3 12h18", "M12 3c3 3 3 15 0 18", "M12 3c-3 3-3 15 0 18"],
};
const wsOf = id => (state.brands || []).find(b => b.id === id) || null;
const curWs = () => wsOf(state.ws);
function initials(name) {
  const w = String(name || "?").trim().split(/\s+/).filter(Boolean);
  const chars = w.length > 1 ? [Array.from(w[0])[0], Array.from(w[1])[0]] : Array.from(w[0] || "?").slice(0, 2);
  return chars.join("").toUpperCase();
}
function lightColour(hex) { if (!HEX.test(hex)) return false; const n = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)); return (0.299 * n[0] + 0.587 * n[1] + 0.114 * n[2]) > 160; }
function wsGlyph(icon, name) {
  const paths = WS_ICONS[icon];
  if (!paths) return h("span", { class: "ws-mono", "aria-hidden": "true", text: initials(name) });
  return svg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true" }, ...paths.map(d => svg("path", { d })));
}
function wsTile(ws, attrs) {
  const t = h("button", { type: "button", class: "ws-tile" + (lightColour(ws.ws_color) ? " dark-ink" : ""), ...attrs },
    wsGlyph(ws.ws_icon, ws.name), h("span", { class: "visually-hidden", text: ws.name }));
  if (HEX.test(ws.ws_color)) t.style.backgroundColor = ws.ws_color;
  return t;
}
function railIcon(paths) { return svg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true" }, ...paths.map(d => svg("path", { d }))); }
function renderRail() {
  const rail = document.getElementById("rail");
  if (!rail || !state.brands) return;
  const prev = state.wsPrev && state.wsPrev !== state.ws ? wsOf(state.wsPrev) : null;
  rail.replaceChildren(
    h("div", { class: "ws-list", role: "list" }, state.brands.map(ws => h("div", { role: "listitem" }, wsTile(ws, {
      "data-ws": ws.id, title: ws.name, "aria-label": `Workspace: ${ws.name}`, "aria-current": ws.id === state.ws ? "true" : "false",
      onclick: () => switchWorkspace(ws.id) })))),
    h("div", { class: "rail-sep" }),
    h("button", { type: "button", class: "rail-btn", id: "ws-create", title: "New workspace", "aria-label": "New workspace",
      disabled: state.brands.length >= state.maxWs, onclick: createWorkspaceDialog }, "+"),
    h("div", { class: "rail-foot" },
      prev ? h("button", { type: "button", class: "rail-btn", id: "ws-previous", title: `Return to previous workspace: ${prev.name}`,
        "aria-label": `Return to previous workspace: ${prev.name}`, onclick: () => switchWorkspace(prev.id) }, railIcon(["M9 14L4 9l5-5", "M4 9h11a5 5 0 0 1 0 10h-3"])) : null));
}
function applyWorkspace() {
  const ws = curWs();
  document.body.dataset.workspace = ws ? ws.id : "";
  document.documentElement.style.setProperty("--ws", ws && HEX.test(ws.ws_color) ? ws.ws_color : "#B9B2A4");
  const head = document.getElementById("ws-head");
  if (head) head.replaceChildren(...(ws ? [h("p", { class: "ws-kicker", text: "Workspace" }),
    h("p", { class: "ws-name", "data-testid": "ws-name", text: ws.name }),
    h("button", { type: "button", id: "ws-edit", onclick: () => editWorkspaceDialog(ws.id), text: "Rename, colour, icon" })]
    : [h("p", { class: "ws-kicker", text: "No workspace yet" })]));
  renderRail();
}
function setWorkspace(id) {
  if (id === state.ws) return;
  if (state.ws) state.wsPrev = state.ws;
  state.ws = id; state.wsEpoch++; state.formDirty = false; state.guards = []; state.leave = null;
  state.inline = null; state.editors = []; state.drafts = {};  // F4-C.3; F4-D.3: record editors too: the board in a conversation and half-written messages belong to one workspace
  applyWorkspace();
}
function isDirty() { return state.formDirty || state.guards.some(g => { try { return g(); } catch (_) { return false; } }); }
function confirmDiscard(leaving) {
  return new Promise(res => {
    let ok = false;
    const ws = curWs(), names = !leaving && typeof inlineDirtyNames === "function" ? inlineDirtyNames() : [];  // F4-D.3: name each dirty editor
    const d = dialog("Unsaved changes", h("p", { "data-testid": "unsaved-warning", text: `You have unsaved edits in ${leaving || (names.length ? names.join("; ") : (ws ? ws.name : "this workspace"))}. ${leaving ? "Leaving" : "Switching"} discards them; nothing has been saved. Stay to save them first.` }),
      leaving ? "Discard and leave" : "Discard and switch", async () => { ok = true; });
    d.dlg.querySelector("#dialog-cancel").textContent = "Stay";
    d.dlg.addEventListener("close", () => res(ok));
  });
}
function goHash(dest) { if (location.hash === dest) route(); else location.hash = dest; }
async function switchWorkspace(id, dest) {
  if (!wsOf(id) || (id === state.ws && !dest)) return;
  if (id !== state.ws && isDirty() && !(await confirmDiscard())) return;
  setWorkspace(id);
  goHash(dest || state.routes[id] || "#/partner");
}
let lastSaved = "";
function rememberRoute(hash) {  // last route per workspace, stored server-side (survives restart)
  const ws = state.ws;
  if (!ws) return;
  const clean = hash.replace(/&saved=\d+/, "");
  if (!/^#\/[A-Za-z0-9_/?=&.\-]{0,298}$/.test(clean) || (clean.match(/br_[0-9a-f]{16}/g) || []).some(b => b !== ws)) return;
  state.routes[ws] = clean;
  const pr = state.proj[ws] && state.proj[ws].id;  // W4-B P10a: the active project is remembered server-side too
  if (lastSaved === ws + clean + (pr || "")) return;
  lastSaved = ws + clean + (pr || "");
  fetch("/api/workspace-state", { method: "PUT", credentials: "same-origin", headers: { "Content-Type": "application/json", "X-CW-CSRF": state.csrf || "" },
    body: JSON.stringify(Object.assign({ active: ws, route: clean }, pr ? { project: pr } : {})) }).catch(() => { lastSaved = ""; });
}
function wsForm(ws) {
  let color = ws.ws_color, icon = ws.ws_icon;
  const name = h("input", { type: "text", id: "ws-name-input", maxlength: 120, required: true, value: ws.name, placeholder: "e.g. a client, a channel or a content line" });
  const hex = h("input", { type: "text", id: "ws-color-input", maxlength: 7, value: color, class: "mono", "aria-label": "Colour (hex)" });
  const preview = h("div", { class: "ws-preview" });
  const paint = () => {
    preview.replaceChildren(wsTile({ name: name.value || "?", ws_color: color, ws_icon: icon }, { tabindex: "-1", "aria-hidden": "true" }));
    sw.forEach(b => b.setAttribute("aria-pressed", b.dataset.color === color ? "true" : "false"));
    ic.forEach(b => b.setAttribute("aria-pressed", b.dataset.icon === icon ? "true" : "false"));
  };
  const sw = WS_COLORS.map(c => { const b = h("button", { type: "button", class: "swatch", "data-color": c, "aria-label": `Colour ${c}`, onclick: () => { color = c; hex.value = c; paint(); } }); b.style.backgroundColor = c; return b; });
  const ic = Object.keys(WS_ICONS).map(k => h("button", { type: "button", class: "icon-opt", "data-icon": k, "aria-label": `Icon ${k}`, title: k,
    onclick: () => { icon = k; paint(); } }, wsGlyph(k, name.value || "Aa")));
  hex.addEventListener("input", () => { if (HEX.test(hex.value)) { color = hex.value.toUpperCase(); paint(); } });
  name.addEventListener("input", paint);
  paint();
  const el = h("div", { class: "ws-form" },
    h("label", { class: "label", for: "ws-name-input", text: "Name" }), name,
    h("span", { class: "label", text: "Colour" }), h("div", { class: "swatches" }, sw, hex),
    h("span", { class: "label", text: "Icon" }), h("div", { class: "icons" }, ic),
    h("span", { class: "label", text: "Preview" }), preview);
  return { el, read: () => ({ name: name.value, ws_color: HEX.test(hex.value) ? hex.value.toUpperCase() : color, ws_icon: icon }) };
}
async function createWorkspaceDialog() {
  if (isDirty() && !(await confirmDiscard())) return;
  const f = wsForm({ name: "", ws_color: WS_COLORS[(state.brands || []).length % WS_COLORS.length], ws_icon: "monogram" });
  const d = dialog("New workspace", h("div", {}, h("p", { class: "small muted", text: "An independent workspace: its own brand knowledge, projects, references, consultation and plans. Nothing is shared with other workspaces." }), f.el),
    "Create workspace", async () => {
      const created = await api("POST", "/api/brands", f.read());
      await brands(true);
      state.formDirty = false; state.guards = [];
      switchWorkspace(created.id, "#/partner");
    });
  d.dlg.dataset.testid = "ws-dialog";
  d.dlg.querySelector("#ws-name-input").focus();
}
async function editWorkspaceDialog(id) {
  const ws = await api("GET", `/api/brands/${id}`);
  const f = wsForm(ws);
  dialog("Workspace identity", h("div", {}, h("p", { class: "small muted", text: "Renaming records a brand revision. Colour and icon only identify the workspace." }), f.el),
    "Save", async () => {
      try { await api("PUT", `/api/brands/${id}`, { version: ws.version, ...f.read() }); }
      catch (e) { if (e.status === 409) throw new Error("This workspace changed elsewhere since you opened it; nothing was overwritten. Close and try again."); throw e; }
      await brands(true); applyWorkspace(); route();
    }).dlg.dataset.testid = "ws-dialog";
}
function wsChip() {
  const ws = curWs();
  return h("span", { class: "ws-chip", "data-testid": "ctx-workspace", "data-ws": ws ? ws.id : "" }, h("span", { class: "ws-dot" }), ws ? ws.name : "—");
}
function noWorkspace(head) {
  return render(head, h("section", { class: "block" }, h("h2", { text: "Create your first workspace" }),
    h("p", { class: "muted", text: "Each workspace is an independent creative agency: its own brand knowledge, projects, references, consultation and plans." }),
    h("button", { type: "button", onclick: createWorkspaceDialog, text: "New workspace" })));
}

// ---------- Navigation (rendered from the server's capability list) ----------
const ROUTE_OF = { partner: "#/partner", brands: "#/brands", projects: "#/projects",
  references: "#/references", moodboards: "#/moodboards", consultation: "#/consult", deliverables: "#/plan", office: "#/office", marketing: "#/marketing", editing: "#/editing",
  production: "#/production" };  // W4-B
const STATUS_TEXT = { available: "Available", partial: "Conversations + manual AI bridge", unavailable: "Not yet available" };
const STATUS_TEXT_BY_KEY = { editing: { partial: "Resolve bridge · partial" }, production: { partial: "Fixture-verified · partial" } };  // W3-B, W4-B
// W4-A U1: modules that work on one project carry the workspace's active project in their sidebar link.
const PROJECT_SCOPED = new Set(["partner", "references", "moodboards", "consultation", "deliverables", "office", "editing", "production"]);
function navHref(key) {
  const base = ROUTE_OF[key], pr = state.ws && state.proj[state.ws];
  return pr && PROJECT_SCOPED.has(key) ? `${base}?brand=${state.ws}&project=${pr.id}` : base;
}
function projectQuery(b, p) { return `brand=${b}&project=${p}`; }
// W4-A U2/U7: where a pending decision or blocker is decided. Links only: the owning page holds the control.
function refHref(b, p, ref) {
  const q = projectQuery(b, p);
  if (!ref) return null;
  return { brief: `#/partner?${q}`, direction: `#/consult?${q}`, plan: `#/plan?${q}${ref.id ? `&plan=${ref.id}` : ""}`,
    proposal: `#/partner?${q}`, task: `#/office?${q}&task=${ref.id}`, edit_proposal: `#/editing?${q}`, edit_op: `#/editing?${q}`,
    asset: `#/brand/${b}/project/${p}/asset/${ref.id}`, conversation: `#/partner?${q}&conv=${ref.id}`,
    production: `#/production?${q}` }[ref.kind] || null;  // W4-B
}
function noteProject(b, project) {  // a page showed `project` of workspace `b`: it becomes that workspace's active project
  if (!b || b !== state.ws || !project) return;
  state.proj[b] = { id: project.id, name: project.name };
  document.querySelectorAll("#nav a[data-cap]").forEach(a => { a.setAttribute("href", navHref(a.dataset.cap)); });
  renderProjectContext();
}
function renderProjectContext() {
  const box = document.getElementById("proj-ctx");
  if (!box) return;
  const pr = state.ws && state.proj[state.ws];
  box.replaceChildren(...(pr && pr.name ? [h("p", { class: "ws-kicker", text: "Project" }),
    h("p", { class: "proj-name", "data-testid": "proj-ctx-name", "data-project": pr.id, text: pr.name }),
    h("a", { href: `#/overview?${projectQuery(state.ws, pr.id)}`, "data-testid": "proj-ctx-overview", text: "Project overview" })] : []));
}
function renderNav(activeKey) {
  const nav = document.getElementById("nav");
  renderProjectContext();
  nav.replaceChildren(...state.caps.map(c => h("a", {
    href: navHref(c.key), "data-cap": c.key, "data-status": c.status,
    class: [c.status === "unavailable" ? "unavailable" : "", c.key === "partner" ? "primary" : "",
      c.key === activeKey ? "active" : ""].join(" ").trim(),
    "aria-current": c.key === activeKey ? "page" : null,
    title: c.detail,
  }, h("span", { class: "nav-label", text: c.label }), h("span", { class: "nav-status", text: (STATUS_TEXT_BY_KEY[c.key] || {})[c.status] || STATUS_TEXT[c.status] }))));
}

function pageHead(kicker, title, lede, ...actions) {
  return h("header", { class: "page-head" },
    h("div", {}, h("p", { class: "kicker", text: kicker }), h("h1", { text: title }), lede ? h("p", { class: "lede", text: lede }) : null),
    actions.length ? h("div", { class: "actions" }, ...actions) : null);
}
function errorBox(e) { return h("div", { class: "error", role: "alert", text: e.message || String(e) }); }

// ---------- Router ----------
const routes = [
  [/^#\/partner(?:\?(.*))?$/, "partner", partnerPage],
  [/^#\/brands$/, "brands", brandsPage],
  [/^#\/brands\/new$/, "brands", m => brandEditPage(null)],
  [/^#\/brand\/(br_[0-9a-f]{16})$/, "brands", m => brandPage(m[1])],
  [/^#\/brand\/(br_[0-9a-f]{16})\/edit$/, "brands", m => brandEditPage(m[1])],
  [/^#\/brand\/(br_[0-9a-f]{16})\/projects\/new$/, "projects", m => projectEditPage(m[1], null)],
  [/^#\/brand\/(br_[0-9a-f]{16})\/project\/(pr_[0-9a-f]{16})$/, "projects", m => projectPage(m[1], m[2])],
  [/^#\/brand\/(br_[0-9a-f]{16})\/project\/(pr_[0-9a-f]{16})\/edit$/, "projects", m => projectEditPage(m[1], m[2])],
  [/^#\/projects$/, "projects", projectsPage],
  [/^#\/references(?:\?(.*))?$/, "references", referencesPage],
  [/^#\/brand\/(br_[0-9a-f]{16})\/project\/(pr_[0-9a-f]{16})\/asset\/(as_[0-9a-f]{16})$/, "references", m => assetPage(m[1], m[2], m[3])],
  [/^#\/consult(?:\?(.*))?$/, "consultation", m => consultPage(m)],
  [/^#\/moodboards(?:\?(.*))?$/, "moodboards", m => moodboardsPage(m)],  // F4-C.2 (moodboard.js)
  [/^#\/storage$/, "storage", () => storagePage()],
  [/^#\/plan(?:\?(.*))?$/, "deliverables", m => planPage(m)],
  [/^#\/(deliverables)$/, "deliverables", () => { location.hash = "#/plan"; }],
  [/^#\/office(?:\?(.*))?$/, "office", m => officePage(m)],  // W2-A (office.js)
  [/^#\/settings$/, "settings", () => settingsPage()],
  [/^#\/marketing$/, "marketing", () => unavailablePage("marketing")],
  [/^#\/editing(?:\?(.*))?$/, "editing", m => studioPage(m)],  // W3-B (studio.js)
  [/^#\/overview(?:\?(.*))?$/, "projects", m => overviewPage(m)],  // W4-A (overview.js)
  [/^#\/production(?:\?(.*))?$/, "production", m => productionPage(m)],  // W4-B (production.js)
];
async function route() {
  const hash = location.hash || "#/partner";
  // W1f R1: a deep link into ANOTHER workspace asks before discarding unsaved edits (W1.5 skipped this prompt).
  const named = (hash.match(/br_[0-9a-f]{16}/) || [])[0];
  if (named && named !== state.ws && wsOf(named) && isDirty()) {
    const back = state.shownHash;
    if (!(await confirmDiscard())) {
      if (back) history.replaceState(null, "", back);  // stay: same workspace, same page, edits untouched
      return;
    }
  } else if (state.leave && hash !== state.shownHash) {  // F4-C.2 U6: a page that holds unsaved work also asks inside its workspace
    const what = state.leave(), back = state.shownHash;
    if (what && !(await confirmDiscard(what))) { history.replaceState(null, "", back); return; }
  }
  state.leave = null;
  const nav = ++state.nav;
  if (hash !== state.shownHash) { state.inline = null; state.editors = []; }
  state.shownHash = hash;
  state.formDirty = false; state.guards = [];
  if (state.inline || (state.editors || []).length) mlHold();  // F4-C.3; F4-D.3: the conversation is drawn again around the board that is open in it
  // W1.5: a route that names a workspace (deep link, in-page link) makes that workspace active.
  if (named && named !== state.ws) {
    if (!wsOf(named)) { try { await brands(true); } catch (_) { /* handled by the page */ } }
    if (nav !== state.nav) return;
    if (wsOf(named)) setWorkspace(named);
  }
  applyWorkspace();
  main().classList.toggle("studio-wide", /^#\/(editing|moodboards)/.test(hash));  // W3-B: the editing studio uses the full width
  for (const [rx, key, fn] of routes) {
    const m = hash.match(rx);
    if (m) {
      renderNav(key || m[1]);
      try { await fn(m); if (nav === state.nav && key !== "settings" && key !== "storage") rememberRoute(hash); } catch (e) {
        if (e instanceof StaleNavigation || nav !== state.nav) return;  // a newer route owns the page
        if (e.status === 401) return sessionPage(); render(pageHead("Error", "Something went wrong"), errorBox(e)); }
      return;
    }
  }
  location.hash = "#/partner";
}

function sessionPage() {
  document.getElementById("nav").replaceChildren();
  document.getElementById("rail").replaceChildren();
  render(pageHead("Session", "Open the launch link", "For your protection, this workspace only opens through the single-use link printed in the terminal when the app starts. Restart the app to get a new link."));
}

// ---------- Creative partner (primary workspace) ----------
async function partnerPage(m) {
  const params = new URLSearchParams(m[1] || "");
  const all = await brands(true);
  const head = pageHead("Primary workspace", "Creative partner",
    "Talk to this workspace's creative partner: brainstorm, ask for guidance, or request a structured proposal for a project. No brief, project or plan is required to start.");
  const R = state.runtime || { mode: "not_configured" };
  const notice = R.mode === "not_configured" ? h("div", { class: "notice", role: "note", "data-testid": "ai-unavailable" },
    h("p", {}, h("strong", { text: "No AI runtime is authorised. " }),
      "Your messages are saved in this workspace's conversation but are not sent to any model until you authorise a runtime (see docs/RUNTIME_CONTRACT.md §9). The manual bridge below still works: you carry a context package to an AI chat you already use and paste its reply back.")) : null;
  if (!all.length || !curWs()) return noWorkspace(head);
  const brandId = state.ws;  // W1.5: always the active workspace
  const [brand, projects] = await Promise.all([api("GET", `/api/brands/${brandId}`), api("GET", `/api/brands/${brandId}/projects`).then(r => r.projects)]);
  const projectId = pickProject(brandId, projects, params);
  noteProject(brandId, projects.find(p => p.id === projectId));
  const go = (b, p) => { location.hash = `#/partner?brand=${b}${p ? `&project=${p}` : ""}`; };

  const projSel = h("select", { id: "ctx-project", disabled: !projects.length, onchange: e => go(brandId, e.target.value) },
    projects.length ? projects.map(p => h("option", { value: p.id, selected: p.id === projectId, text: p.name })) : h("option", { text: "No projects yet" }));
  const selectors = h("div", { class: "selectors" },
    h("div", {}, h("span", { class: "label", text: "Workspace" }), wsChip()),
    h("label", {}, h("span", { class: "label", text: "Project" }), projSel));

  let left;
  if (!projectId) {
    left = h("section", { class: "block" }, h("h2", { text: "No project in this workspace yet" }),
      h("a", { class: "button", href: `#/brand/${brandId}/projects/new`, text: "Create a project" }));
  } else {
    const project = projects.find(p => p.id === projectId);
    const briefs = (await api("GET", `/api/brands/${brandId}/projects/${projectId}/briefs`)).briefs;
    left = h("div", {}, briefForm(brandId, project, briefs), briefHistory(briefs));
  }
  const composer = projectId ? await bridgePanel(brandId, projectId) : null;  // W1e: manual AI bridge (fallback)
  const talk = await conversationPanel(brandId, projectId ? projects.find(p => p.id === projectId) : null, params.get("conv"));  // W1f

  const refs = projectId ? await referencesPanel(brandId, projectId) : null;
  const dir = projectId ? await directionPanel(brandId, projectId) : null;  // W1c: brief -> references -> consultation -> direction
  const sop = projectId ? await partnerStatePanel(brandId, projectId) : null;  // W2-A: deterministic state of play (office.js)
  render(head, notice, selectors, talk, dir ? dir.strip : null, h("div", { class: "grid-2" }, h("div", {}, composer, left),
    h("div", {}, sop, dir ? dir.panel : null, dir ? planSummary(brandId, projectId, dir.planning) : null, refs, brandContext(brand, projects.find(p => p.id === projectId)))));
}

const BRIEF_FIELDS = [
  ["objective", "Objective", "What should this work achieve?"],
  ["audience", "Audience for this project", "Who is this specific piece for?"],
  ["key_message", "Key message", "The one thing the audience should take away."],
  ["deliverables", "Deliverables wanted", "Formats, lengths, aspect ratios."],
  ["constraints", "Constraints", "Budget, mandatories, legal, things to avoid."],
  ["timeline", "Timeline", "Key dates."],
  ["notes", "Notes", "Anything else, including references you have in mind."],
];
function briefForm(brandId, project, briefs) {
  const latest = briefs[0] || {};
  const status = h("div", { "aria-live": "polite" });
  const inputs = {};
  const fields = BRIEF_FIELDS.map(([k, label, hint]) => {
    inputs[k] = k === "timeline" ? h("input", { type: "text", id: `brief-${k}`, maxlength: 500, value: latest[k] || "" })
      : h("textarea", { id: `brief-${k}`, maxlength: 6000, value: latest[k] || "" });
    return h("div", { class: "field" }, h("label", { class: "label", for: `brief-${k}`, text: label }), inputs[k], h("div", { class: "hint", text: hint }));
  });
  let pending = false;  // W1b C3: one request at a time; the server also rejects a repeat (base_version)
  const save = h("button", { type: "submit", id: "brief-save", text: briefs.length ? `Save as version ${briefs.length + 1}` : "Save brief" });
  const form = h("form", { id: "brief-form", onsubmit: async e => {
    e.preventDefault();
    if (pending) return;
    pending = true; save.disabled = true;
    const body = { base_version: latest.version || 0 }; for (const k in inputs) body[k] = inputs[k].value;
    try {
      const saved = await api("POST", `/api/brands/${brandId}/projects/${project.id}/briefs`, body);
      location.hash = `#/partner?brand=${brandId}&project=${project.id}&saved=${saved.version}`;
    } catch (err) {
      pending = false; save.disabled = false;
      status.replaceChildren(errorBox(err.status === 409 ? new Error("This brief was already saved or changed elsewhere, so nothing was added. Reload to see the latest version.") : err));
    }
  } }, ...fields, status,
    h("div", { class: "actions" }, save,
      h("span", { class: "small muted", text: briefs.length ? `Current: version ${latest.version}, saved ${fmtDate(latest.created_at)}` : "No brief saved yet." })));
  if (new URLSearchParams((location.hash.split("?")[1]) || "").get("saved")) status.replaceChildren(h("div", { class: "ok", text: `Brief version ${latest.version} saved.` }));
  return h("section", { class: "block" }, h("p", { class: "kicker", text: "Project brief" }), h("h2", { text: project.name }), form);
}
function briefHistory(briefs) {
  if (briefs.length < 2) return null;
  return h("section", { class: "block" }, h("h3", { text: "Earlier versions" }),
    briefs.slice(1).map(b => h("details", { class: "version" },
      h("summary", { text: `Version ${b.version} · ${fmtDate(b.created_at)}` }),
      h("dl", {}, BRIEF_FIELDS.filter(([k]) => b[k]).map(([k, label]) => [h("dt", { class: "label", text: label }), h("dd", { class: "prose", text: b[k] })])))));
}
function brandContext(brand, project) {
  const dl = h("dl", {},
    h("dt", { text: "Positioning" }), h("dd", { text: brand.positioning || "Not recorded" }),
    h("dt", { text: "Tone of voice" }), h("dd", { text: brand.tone_of_voice || "Not recorded" }),
    h("dt", { text: "Palette" }), h("dd", {}, brand.palette.length ? h("div", { class: "strip" }, brand.palette.map(p => chip(p.hex))) : "Not recorded"),
    project ? [h("dt", { text: "Project creative direction" }), h("dd", { text: project.creative_direction || "Not recorded" })] : null);
  return h("aside", { class: "context" }, h("section", { class: "block" },
    h("p", { class: "kicker", text: "Brand context · founder-entered" }), h("h2", {}, h("a", { href: `#/brand/${brand.id}`, text: brand.name })), dl,
    project ? h("p", { class: "small", style: null }, h("a", { href: `#/brand/${brand.id}/project/${project.id}`, text: "Open project record" })) : null));
}

// ---------- Brand knowledge ----------
async function brandsPage() {  // W1.5: brand knowledge of the active workspace only
  await brands(true);
  if (!curWs()) return noWorkspace(pageHead("Persistent knowledge", "Brand knowledge"));
  return brandPage(state.ws);
}
async function settingsPage() {  // W1.5: genuinely global settings, apart from every workspace
  const nav = state.nav, hash = state.shownHash, epoch = state.wsEpoch;
  let prefs = null, failure = null;
  try { prefs = gnRow(await api("GET", "/api/founder-preferences")); if (!prefs) failure = "The server reply did not have the expected shape."; }
  catch (e) { if (e instanceof StaleNavigation || e.status === 401) throw e; failure = e.message || String(e); }  // GNC01 G1: failure is not an empty note
  if (nav !== state.nav || hash !== state.shownHash || location.hash !== hash || epoch !== state.wsEpoch) return;  // GNC02 H1: a newer route or a pending leave owns the page
  render(pageHead("Application", "Global settings", "Settings that belong to the application, not to a workspace. Nothing here is applied to any workspace's creative work or AI context."),
    prefs ? founderPrefs(prefs, { nav, hash, epoch }) : gnUnavailable(failure),
    h("section", { class: "block" }, h("h2", { text: "Storage" }), h("p", {}, h("a", { href: "#/storage", text: "Open the storage view" }))),
    h("section", { class: "block" }, h("h2", { text: "Scope of this app" }),
      h("p", { class: "muted small", text: "One founder, many independent workspaces. There are no user accounts: workspace isolation separates creative contexts; it is not security between people." })));
}

// ---------- Global founder notes continuity (CW-PARALLEL-GLOBAL-NOTES-CONTINUITY-01, docs/GNC01_ACCEPTANCE.md) ----------
// Producer: GET/PUT /api/founder-preferences (cw/server.py h_prefs_*, cw/store.py *_founder_prefs, cw/validation.py founder_prefs).
// PUT has no compare-and-swap or version; the pre-save read below narrows, but cannot close, the race with another writer.
const GN_FIELDS = [["working_style", "Working style", 4000], ["taste_notes", "Taste notes", 6000], ["review_preferences", "Review preferences", 4000]];
const GN_KEYS = GN_FIELDS.map(f => f[0]);
const GN_WS = "[\\t\\n\\x0b\\x0c\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]";  // Python str.strip() whitespace
const GN_TRIM = new RegExp(`^${GN_WS}+|${GN_WS}+$`, "g");
const GN_LONE = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/;
const GN_CTRL = /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/;
const GN_TS = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})\.(\d{3})\+00:00$/;  // store.now(): isoformat(timespec="milliseconds"), UTC
function gnTs(s) {
  const m = typeof s === "string" && s.match(GN_TS);
  if (!m) return false;
  const [y, mo, d, hh, mi, ss, ms] = m.slice(1).map(Number), t = new Date(Date.UTC(y, mo - 1, d, hh, mi, ss, ms));
  return t.getUTCFullYear() === y && t.getUTCMonth() === mo - 1 && t.getUTCDate() === d && t.getUTCHours() === hh && t.getUTCMinutes() === mi && t.getUTCSeconds() === ss;
}
function gnNorm(k, raw, max) {  // conservative mirror of validation._str: returns { value } or { error }; never changes the raw text
  if (typeof raw !== "string") return { error: "must be text" };
  if (GN_LONE.test(raw)) return { error: "contains invalid Unicode" };
  const value = raw.replace(GN_TRIM, "");
  if (GN_CTRL.test(value)) return { error: "contains control characters that cannot be stored" };
  const n = [...value].length;
  if (n > max) return { error: `is ${n} characters; the limit is ${max}` };
  return { value };
}
function gnRow(d) {  // exact producer shape: three canonical strings + updated_at (null only for the never-written empty row)
  if (!d || typeof d !== "object" || Array.isArray(d)) return null;
  const keys = Object.keys(d).sort(), want = [...GN_KEYS, "updated_at"].sort();
  if (keys.length !== want.length || keys.some((k, i) => k !== want[i])) return null;
  for (const [k, , max] of GN_FIELDS) { const r = gnNorm(k, d[k], max); if (r.error || r.value !== d[k]) return null; }
  if (d.updated_at === null) { if (GN_KEYS.some(k => d[k] !== "")) return null; }
  else if (!gnTs(d.updated_at)) return null;
  return Object.freeze(Object.fromEntries([...GN_KEYS, "updated_at"].map(k => [k, d[k]])));
}
function gnSame(a, b) { return GN_KEYS.every(k => a[k] === b[k]); }
function gnUnavailable(why) {
  return h("section", { class: "block", "data-testid": "global-notes" }, h("p", { class: "kicker", text: "Global · not applied to any workspace" }), h("h2", { text: "Founder notes" }),
    h("div", { class: "error", role: "alert", "data-testid": "gn-unavailable", text: `Founder notes are unavailable: ${why} Nothing is shown or editable, so an empty form cannot overwrite your notes. Reload the page to try again.` }));
}
function gnCompare(rows) {  // read-only side-by-side; labels say what each column is, never who wrote it
  return h("div", { "data-testid": "gn-compare" }, h("table", { class: "small" },
    h("thead", {}, h("tr", {}, h("th", { text: "Field" }), rows.map(([label]) => h("th", { text: label })))),
    h("tbody", {}, GN_FIELDS.map(([k, label]) => h("tr", {}, h("th", { text: label }),
      rows.map(([, row]) => h("td", { "data-field": k }, row ? h("pre", { class: "prose", text: row[k] === "" ? "(empty)" : row[k] }) : "(unavailable)")))))));
}
// GNC02 H8: a textarea reports LF only, so stored CR/CRLF is compared as LF.
function gnTa(s) { return s.replace(/\r\n?/g, "\n"); }
// GNC02 H6: producer timestamps share one fixed UTC format, so string order is time order. null = never written.
function gnLater(a, b) { return a !== null && (b === null || a > b); }
function gnBefore(a, b) { return b !== null && (a === null || a < b); }
function gnErrBody(d) { return !!d && typeof d === "object" && !Array.isArray(d) && Object.keys(d).length === 1 && typeof d.error === "string"; }  // GNC02 H7
function founderPrefs(prefs, owner) {
  const G = { loaded: prefs, seen: prefs.updated_at, busy: false, attempt: null, unknown: null, conflict: null, held: null, inputs: {}, errs: {},
    owner: owner || { nav: state.nav, hash: state.shownHash, epoch: state.wsEpoch } };
  const status = h("div", { "aria-live": "polite", "data-testid": "gn-status" });
  const save = h("button", { type: "submit", class: "secondary", text: "Save founder preferences" });
  const check = h("button", { type: "button", class: "secondary", "data-testid": "gn-check", hidden: "hidden", onclick: () => gnCheck(G) });
  check.textContent = "Check stored notes";
  const reload = h("button", { type: "button", class: "secondary", "data-testid": "gn-reload", hidden: "hidden", onclick: () => gnReload(G) });
  reload.textContent = "Discard draft and load stored notes";
  const form = h("form", { onsubmit: e => { e.preventDefault(); gnSave(G); } }, h("div", { class: "cols" }, GN_FIELDS.map(([k, label]) => {
    G.inputs[k] = h("textarea", { id: `pref-${k}`, value: gnTa(prefs[k]), oninput: () => gnField(G, k) });
    G.errs[k] = h("p", { class: "small", "data-testid": `gn-field-${k}`, "aria-live": "polite" });
    return h("div", { class: "field" }, h("label", { class: "label", for: `pref-${k}`, text: label }), G.inputs[k], G.errs[k]);
  })), status, h("div", { class: "actions" }, save, check, reload));
  Object.assign(G, { form, status, save, check, reload });
  if (gnRoute(G)) {  // GNC02 H3: composed with any earlier guard; never replaces or clears another
    const prev = state.leave;
    state.leave = () => gnLeave(G) || (typeof prev === "function" ? prev() : null);
    state.guards.push(() => !!gnLeave(G));
  }
  const cr = GN_KEYS.some(k => prefs[k] !== gnTa(prefs[k]));
  return h("section", { class: "block", style: null, "data-testid": "global-notes", onpointerdown: () => gnResume(G), onfocusin: () => gnResume(G) },
    h("p", { class: "kicker", text: "Global · not applied to any workspace" }), h("h2", { text: "Founder notes" }),
    h("p", { class: "muted small", text: "Personal notes on how you work. Stored apart from every workspace; they never override a workspace's creative preferences and are never sent in an AI context package." }),
    h("p", { class: "muted small", "data-testid": "gn-caveat", text: "Saving first re-reads the stored notes and stops if they changed since this page loaded. The server has no version check, so a write from another tab between that read and the save cannot be excluded." }),
    cr ? h("p", { class: "muted small", "data-testid": "gn-cr", text: "Some stored notes use carriage-return line breaks. The editor shows them as plain line breaks, and saving stores plain line breaks." }) : null, form);
}
// GNC02 H1: route = nav/shownHash/epoch unchanged; live = route + exact form mounted; owned = live + location.hash unchanged.
// Live but not owned = suspended while the shared leave confirmation is open.
function gnRoute(G) { const o = G.owner; return state.nav === o.nav && state.shownHash === o.hash && state.wsEpoch === o.epoch; }
function gnLive(G) { return gnRoute(G) && !!G.form && G.form.isConnected && main().contains(G.form); }
function gnOwns(G) { return gnLive(G) && location.hash === G.owner.hash; }
function gnRaw(G) { return Object.freeze(Object.fromEntries(GN_KEYS.map(k => [k, G.inputs[k].value]))); }
function gnDirty(G) { return GN_KEYS.some(k => G.inputs[k].value !== gnTa(G.loaded[k])); }
function gnLeave(G) {  // GNC02 H3: read-only; nothing once the form is stale
  if (!gnLive(G)) return null;
  if (G.attempt || G.unknown) return "the global founder notes (a save was already sent and this page has not confirmed its outcome; leaving neither undoes nor confirms it)";
  return G.busy || G.held || gnDirty(G) ? "the global founder notes" : null;
}
function gnSettle(G, fn) {  // GNC02 H2: show now if owned, hold while suspended, drop if stale; no timer or polling
  if (!gnLive(G)) return;
  if (gnOwns(G)) { G.held = null; fn(); } else G.held = fn;
}
function gnResume(G) { if (G.held && gnOwns(G)) { const fn = G.held; G.held = null; fn(); } }  // deliberate interaction after Stay
function gnField(G, k) {  // bounded feedback; the raw text is never altered
  if (!gnOwns(G)) return;
  const max = GN_FIELDS.find(f => f[0] === k)[2], r = gnNorm(k, G.inputs[k].value, max);
  G.errs[k].className = r.error ? "small error" : "small muted";
  G.errs[k].textContent = r.error ? `Cannot be saved: this field ${r.error}.` : (r.value !== G.inputs[k].value ? "Leading and trailing spaces and blank lines will be removed when saved." : "");
}
function gnFreeze(G, on) {
  G.busy = on;
  for (const k of GN_KEYS) G.inputs[k].readOnly = on;
  G.save.disabled = on || !!G.unknown || !!G.conflict; G.check.disabled = on; G.reload.disabled = on;
  G.check.hidden = !(G.unknown || G.conflict); G.reload.hidden = !(G.unknown || G.conflict);
}
function gnSay(G, cls, text, ...extra) { if (gnOwns(G)) G.status.replaceChildren(h("div", { class: cls, role: cls === "error" ? "alert" : null, text }), ...extra); }
function gnSee(G, row) { if (row && gnLater(row.updated_at, G.seen)) G.seen = row.updated_at; }
async function gnRead() {  // one GET; { row } or { why }; StaleNavigation propagates
  try { const row = gnRow(await api("GET", "/api/founder-preferences")); return row ? { row } : { why: "unexpected reply" }; }
  catch (e) { if (e instanceof StaleNavigation) throw e; return { why: e.message || String(e) }; }
}
async function gnSave(G) {
  if (G.busy || !gnOwns(G)) return;  // one attempt at a time; programmatic submits included
  if (G.unknown) return gnSay(G, "error", "The previous save has an unknown outcome and is not sent again. Use “Check stored notes” first.");
  if (G.conflict) return gnSay(G, "error", "Save is blocked: the stored notes changed or could not be verified. Use “Check stored notes” or “Discard draft and load stored notes”.");
  const raw = gnRaw(G), expected = {}, bad = [];
  for (const [k, label, max] of GN_FIELDS) { const r = gnNorm(k, raw[k], max); gnField(G, k); if (r.error) bad.push(label); else expected[k] = r.value; }
  if (bad.length) return gnSay(G, "error", `Nothing was sent. Fix: ${bad.join(", ")}.`);
  Object.freeze(expected);
  if (GN_KEYS.every(k => expected[k] === gnTa(G.loaded[k]))) return gnSay(G, "muted small", "Nothing was sent: there is no change from the notes this page loaded (after the server's whitespace trimming). This does not show whether the stored notes changed since.");
  const base = G.loaded;
  gnFreeze(G, true); gnSay(G, "muted small", "Checking the stored notes before saving…");
  let pre;
  try { pre = await gnRead(); } catch (_) { return; }  // stale: a newer route owns the page
  if (!gnOwns(G)) {  // GNC02 H2: never PUT after losing ownership during the pre-save read
    return gnSettle(G, () => { gnFreeze(G, false); gnSay(G, "muted small", "No PUT was sent: you started leaving this page while the stored notes were being checked. Your draft is kept; save again if you still want to."); });
  }
  const cur = pre.row || null; gnSee(G, cur);
  if (!cur || cur.updated_at !== base.updated_at || !gnSame(cur, base)) {  // GNC02 H5: terminal block, no PUT, nothing adopted
    G.conflict = { base, cur, expected, raw }; gnFreeze(G, false);
    return gnSay(G, "error", `${cur ? "No PUT was sent: the stored notes changed after this page loaded." : `No PUT was sent: the stored notes could not be checked (${pre.why}).`} Save stays blocked. Your draft is kept and nothing was merged or overwritten.`,
      gnCompare([["Opened", base], ["Stored now", cur], ["Attempted save", expected], ["Draft when you pressed Save", raw]]));
  }
  G.attempt = { raw, expected, base };
  gnSay(G, "muted small", "Saving…");
  let reply = null, err = null;
  try { reply = await api("PUT", "/api/founder-preferences", raw); } catch (e) { err = e; }
  G.attempt = null;
  if (err instanceof ApiError && err.status === 400 && gnErrBody(err.data)) {  // GNC02 H7: every 400 on this route is raised before the write
    return gnSettle(G, () => { gnFreeze(G, false); gnSay(G, "error", `Not saved: the server refused the notes (${err.message}). Your draft is kept.`); });
  }
  const got = err ? null : gnRow(reply);
  if (err || !got || !gnLater(got.updated_at, base.updated_at) || gnBefore(got.updated_at, G.seen) || !gnSame(got, expected)) {
    G.unknown = { raw, expected, base }; gnSee(G, got);
    return gnSettle(G, () => { gnFreeze(G, false);
      gnSay(G, "error", err ? `Outcome unknown: the save may or may not have been stored (${err.message || err}). It will not be sent again automatically. Use “Check stored notes”.`
        : "Outcome unknown: the server's reply does not confirm this save (unexpected, older or different notes). It will not be sent again automatically. Use “Check stored notes”.",
        got ? gnCompare([["Attempted save", expected], ["Server reply", got]]) : null); });
  }
  gnSee(G, got);
  gnSettle(G, () => { gnAdopt(G, got, raw);
    gnSay(G, "ok", `Founder preferences saved. Stored at ${fmtDate(got.updated_at)}.${GN_KEYS.some(k => raw[k] !== got[k]) ? " Surrounding whitespace was removed by the server." : ""}`); });
}
function gnAdopt(G, row, raw) {  // a verified row becomes the new base; the textarea shows it only where the draft is unchanged since the attempt
  G.loaded = row; G.unknown = null; G.conflict = null;
  for (const k of GN_KEYS) { if (G.inputs[k].value === raw[k]) G.inputs[k].value = gnTa(row[k]); gnField(G, k); }
  gnFreeze(G, false);
}
async function gnCheck(G) {  // explicit, read-only, one GET per click; equality is reported, never attribution
  if (G.busy || !(G.unknown || G.conflict) || !gnOwns(G)) return;
  const u = G.unknown, c = G.conflict;
  gnFreeze(G, true); gnSay(G, "muted small", "Reading the stored notes…");
  let r;
  try { r = await gnRead(); } catch (_) { return; }
  const cur = r.row || null, older = !!cur && gnBefore(cur.updated_at, G.seen);  // GNC02 H6: earlier than notes already seen here
  if (!older) gnSee(G, cur);
  const why = !cur ? `the stored notes could not be read (${r.why})` : older ? "the reply is older than notes already seen on this page and is not trusted" : null;
  if (c) {  // GNC02 H5: only an exact match with the opened base lifts the block; nothing is adopted
    if (cur && !older && cur.updated_at === c.base.updated_at && gnSame(cur, c.base)) {
      G.conflict = null;
      return gnSettle(G, () => { gnFreeze(G, false); gnSay(G, "muted small", "The stored notes match the version this page opened, so Save is available again. Nothing was adopted or sent; saving checks again first."); });
    }
    return gnSettle(G, () => { gnFreeze(G, false);
      gnSay(G, "error", `Save stays blocked: ${why || "the stored notes still differ from the version this page opened"}. Nothing was sent or adopted. “Discard draft and load stored notes” continues from the stored notes.`,
        gnCompare([["Opened", c.base], ["Stored now", older ? null : cur], ["Attempted save", c.expected], ["Draft when you pressed Save", c.raw]])); });
  }
  if (cur && !older && gnLater(cur.updated_at, u.base.updated_at) && gnSame(cur, u.expected)) {
    return gnSettle(G, () => { gnAdopt(G, cur, u.raw); gnSay(G, "ok", "The stored notes now equal your attempted save. This shows equality only, not which write stored them."); });
  }
  gnSettle(G, () => { gnFreeze(G, false);
    gnSay(G, "error", `${why ? why[0].toUpperCase() + why.slice(1) : "The stored notes differ from your attempted save or are not later than the version this page opened"}. The outcome of that attempt is still unknown and it is not sent again. Your text is kept.`,
      cur && !older ? gnCompare([["Opened", u.base], ["Stored now", cur], ["Attempted save", u.expected], ["Your text at this check", gnRaw(G)]]) : null); });
}
async function gnReload(G) {  // GNC02 H4: one guarded action; the raw draft never becomes the base
  if (G.busy || !gnOwns(G)) return;
  const raw = gnRaw(G), u = G.unknown, c = G.conflict, what = gnLeave(G);
  gnFreeze(G, true);
  const ok = !what || await confirmDiscard(what);
  if (!gnLive(G)) return;
  if (!ok || !gnOwns(G) || G.unknown !== u || G.conflict !== c || GN_KEYS.some(k => G.inputs[k].value !== raw[k])) return gnSettle(G, () => gnFreeze(G, false));
  route();  // same hash: the existing route draws the page again with one GET
}

async function brandPage(id) {
  const [b, decisions, projects, revisions, facts] = await Promise.all([
    api("GET", `/api/brands/${id}`), api("GET", `/api/brands/${id}/decisions`).then(r => r.decisions),
    api("GET", `/api/brands/${id}/projects`).then(r => r.projects), api("GET", `/api/brands/${id}/revisions`).then(r => r.revisions),
    api("GET", `/api/brands/${id}/facts`).then(r => r.facts)]);
  const sec = (title, ...body) => h("section", { class: "block" }, h("h3", { text: title }), ...body);
  render(
    pageHead("Brand knowledge · this workspace · founder-entered", b.name, b.description || null,
      h("a", { class: "button secondary", href: `#/partner?brand=${b.id}`, text: "Open in partner" }),
      h("a", { class: "button", href: `#/brand/${b.id}/edit`, text: "Edit brand" })),
    h("p", { class: "meta", text: `Version ${b.version} · last edited ${fmtDate(b.updated_at)} · created ${fmtDate(b.created_at)}` }),
    h("div", { class: "cols" },
      sec("Brand story", textOr(b.story)),
      sec("Mission and values", textOr(b.mission, "No mission recorded."), b.values.length ? h("ul", {}, b.values.map(x => h("li", { text: x }))) : null),
      sec("Target audience", textOr(b.audience)),
      sec("Positioning", textOr(b.positioning)),
      sec("Tone of voice", textOr(b.tone_of_voice)),
      sec("Creative preferences", textOr(b.creative_preferences))),
    sec("Colour palette", b.palette.length ? h("div", { class: "swatches" }, b.palette.map(p => h("div", { class: "swatch" },
      (() => { const c = h("div", { class: "chip", role: "img", "aria-label": `${p.name} ${p.hex}` }); c.style.backgroundColor = p.hex; return c; })(),
      h("div", { class: "name", text: p.name }), h("div", { class: "hex", text: `${p.hex}${p.role ? " · " + p.role : ""}` })))) : textOr("")),
    sec("Typography", b.typography.length ? b.typography.map(t => h("div", { class: "typo" },
      (() => { const s = h("div", { class: "sample", text: "Aa" }); s.style.fontFamily = `"${t.family.replace(/["\\]/g, "")}", var(--serif)`; return s; })(),
      h("div", {}, h("span", { class: "label", text: t.role }), h("div", { text: t.family }), t.notes ? h("div", { class: "small muted", text: t.notes }) : null)))
      .concat(h("p", { class: "hint", text: "Samples use the typeface only if it is installed on this Mac; otherwise a fallback is shown." })) : textOr("")),
    sec("Content pillars", b.content_pillars.length ? h("ul", { class: "list" }, b.content_pillars.map(p => h("li", {}, h("div", {}, h("strong", { text: p.title }), p.description ? h("div", { class: "small muted", text: p.description }) : null)))) : textOr("")),
    decisionsSection(b, decisions),
    factsSection(b, facts),
    sec("Projects", projects.length ? h("ul", { class: "list" }, projects.map(p => h("li", {},
      h("a", { href: `#/brand/${b.id}/project/${p.id}`, text: p.name }), h("span", { class: "tag", text: p.status.replace("_", " ") })))) : h("p", { class: "empty", text: "No projects yet." }),
      h("div", { class: "actions" }, h("a", { class: "button secondary", href: `#/brand/${b.id}/projects/new`, text: "New project" }))),
    sec("Revision history", revisions.length ? h("ul", { class: "list" }, revisions.map(r => h("li", {},
      h("span", { text: `Version ${r.replaced_version} replaced: ${r.changed_fields.join(", ")}` }), h("span", { class: "meta", text: fmtDate(r.created_at) }))))
      : h("p", { class: "empty", text: "No edits since creation." }), h("p", { class: "hint", text: "Previous values of every edit are kept." }),
      h("div", { class: "actions" }, versionsButton("brand", b.id, null, null, b.name))));
}

function decisionsSection(b, decisions) {
  const status = h("div", { "aria-live": "polite" });
  const refresh = () => route();
  const act = async (fn) => { try { await fn(); refresh(); } catch (e) { status.replaceChildren(errorBox(e)); } };
  const items = decisions.length ? decisions.slice().reverse().map(d => h("article", { class: "decision", "data-decision": d.id },
    h("header", {}, h("h3", { text: d.title }), h("span", { class: `tag ${d.status}`, text: d.status })),
    h("div", { class: "prose", text: d.decision }), d.rationale ? h("p", { class: "small muted prose", text: `Why: ${d.rationale}` }) : null,
    h("p", { class: "meta", text: d.status === "approved" ? `Approved ${fmtDate(d.approved_at)} · locked` : d.status === "superseded" ? `Superseded ${fmtDate(d.updated_at)}` : `Recorded ${fmtDate(d.created_at)}` }),
    d.status === "proposed" ? h("div", { class: "actions" },
      h("button", { type: "button", onclick: () => act(() => api("POST", `/api/brands/${b.id}/decisions/${d.id}/transition`, { action: "approve" })), text: "Approve" }),
      h("button", { type: "button", class: "secondary", onclick: () => act(() => api("POST", `/api/brands/${b.id}/decisions/${d.id}/transition`, { action: "withdraw" })), text: "Withdraw" })) : null,
    d.status === "approved" ? h("div", { class: "actions" }, h("button", { type: "button", class: "link", onclick: () => { supersedes.value = d.id; formTitle.textContent = `Supersede “${d.title}”`; approveBox.checked = true; approveBox.disabled = true; title.focus(); }, text: "Supersede with a new decision" })) : null))
    : [h("p", { class: "empty", text: "No decisions recorded." })];
  const title = h("input", { type: "text", id: "dec-title", maxlength: 200 });
  const text = h("textarea", { id: "dec-text", maxlength: 4000 });
  const why = h("textarea", { id: "dec-why", maxlength: 4000 });
  const supersedes = h("input", { type: "hidden", value: "" });
  const approveBox = h("input", { type: "checkbox", id: "dec-approve" });
  const formTitle = h("h3", { text: "Record a decision" });
  const form = h("form", { id: "decision-form", onsubmit: e => { e.preventDefault(); act(() => api("POST", `/api/brands/${b.id}/decisions`, {
    title: title.value, decision: text.value, rationale: why.value, status: approveBox.checked ? "approved" : "proposed",
    ...(supersedes.value ? { supersedes: supersedes.value } : {}) })); } },
    formTitle, supersedes,
    h("div", { class: "field" }, h("label", { class: "label", for: "dec-title", text: "Title" }), title),
    h("div", { class: "field" }, h("label", { class: "label", for: "dec-text", text: "Decision" }), text),
    h("div", { class: "field" }, h("label", { class: "label", for: "dec-why", text: "Rationale" }), why),
    h("label", { class: "small" }, approveBox, " Record as approved now (approved decisions are locked; they change only by being superseded)"),
    status, h("div", { class: "actions" }, h("button", { type: "submit", class: "secondary", text: "Record decision" })));
  return h("section", { class: "block" }, h("h3", { text: "Approved brand decisions" }), ...items, h("details", { class: "version" }, h("summary", { text: "Record a decision" }), form));
}

// F2-B R1/R8: workspace facts entered by the founder (user-supplied provenance only). Text is immutable: correct = supersede.
const FACT_CATS = ["offering", "service", "location", "people", "pricing", "schedule", "policy", "other"];
function factsSection(b, facts) {
  const status = h("div", { "aria-live": "polite" });
  const act = async (fn) => { try { await fn(); route(); } catch (e) { status.replaceChildren(errorBox(e)); } };
  const active = facts.filter(f => f.status === "active"), retired = facts.filter(f => f.status !== "active");
  const corrects = h("input", { type: "hidden", value: "" });
  const cat = h("select", { id: "fact-category" }, FACT_CATS.map(c => h("option", { value: c, text: c })));
  const subject = h("input", { type: "text", id: "fact-subject", maxlength: 120 });
  const statement = h("textarea", { id: "fact-statement", maxlength: 1000 });
  const prov = h("select", { id: "fact-provenance" }, h("option", { value: "founder_stated", text: "stated by me" }), h("option", { value: "client_supplied", text: "supplied by the client" }));
  const note = h("input", { type: "text", id: "fact-source", maxlength: 300, placeholder: "Where it comes from (optional)" });
  const formTitle = h("h3", { text: "Record a fact" });
  const row = f => h("li", { "data-fact": f.id, "data-status": f.status },
    h("div", {}, h("strong", { text: f.subject }), h("span", { class: "tag", text: f.category }), h("div", { class: "prose", text: f.statement }),
      h("div", { class: "meta", text: `${f.provenance === "client_supplied" ? "Supplied by the client" : "Stated by you"}${f.source_note ? ` · ${f.source_note}` : ""} · ${fmtDate(f.created_at)}${f.status !== "active" ? ` · retired ${fmtDate(f.retired_at)}` : ""}` })),
    f.status === "active" ? h("div", { class: "actions" },
      h("button", { type: "button", class: "link", text: "Correct", onclick: () => { corrects.value = f.id; formTitle.textContent = `Correct “${f.subject}”`; cat.value = f.category; subject.value = f.subject; statement.value = f.statement; subject.focus(); } }),
      h("button", { type: "button", class: "link", text: "Retire", onclick: () => act(() => api("POST", `/api/brands/${b.id}/facts/${f.id}/retire`, {})) })) : null);
  const form = h("form", { id: "fact-form", onsubmit: e => { e.preventDefault(); act(() => api("POST", `/api/brands/${b.id}/facts`, {
    category: cat.value, subject: subject.value, statement: statement.value, provenance: prov.value, source_note: note.value,
    ...(corrects.value ? { supersedes: corrects.value } : {}) })); } },
    formTitle, corrects,
    h("div", { class: "field" }, h("label", { class: "label", for: "fact-category", text: "Category" }), cat),
    h("div", { class: "field" }, h("label", { class: "label", for: "fact-subject", text: "Subject" }), subject),
    h("div", { class: "field" }, h("label", { class: "label", for: "fact-statement", text: "Fact" }), statement),
    h("div", { class: "field" }, h("label", { class: "label", for: "fact-provenance", text: "Source" }), prov, note),
    status, h("div", { class: "actions" }, h("button", { type: "submit", class: "secondary", text: "Record fact" })));
  return h("section", { class: "block", "data-testid": "workspace-facts" }, h("h3", { text: "Workspace facts" }),
    h("p", { class: "small muted", text: "What this business actually offers, where and how. The Creative Partner receives these as records and Content Warrior's fixed-rule grounding check compares replies against them. Only you can add facts; AI never does." }),
    active.length ? h("ul", { class: "list" }, active.map(row)) : h("p", { class: "empty", text: "No facts recorded." }),
    retired.length ? h("details", {}, h("summary", { class: "small", text: `${retired.length} retired` }), h("ul", { class: "list" }, retired.map(row))) : null,
    h("details", { class: "version" }, h("summary", { text: "Record a fact" }), form));
}

// ---------- Brand edit / create ----------
const TEXT_FIELDS = [
  ["name", "Brand name", 120, "input"], ["description", "Short description", 2000, "textarea"],
  ["story", "Brand story", 10000, "textarea"], ["mission", "Mission", 4000, "textarea"],
  ["audience", "Target audience", 4000, "textarea"], ["positioning", "Positioning", 4000, "textarea"],
  ["tone_of_voice", "Tone of voice", 4000, "textarea"], ["creative_preferences", "Creative preferences (this brand)", 6000, "textarea"],
];
function listEditor(kind, items, makeRow, blank, max) {
  const wrap = h("div", { "data-list": kind });
  const add = h("button", { type: "button", class: "secondary", text: "Add", onclick: () => { if (wrap.children.length < max) wrap.append(makeRow(blank())); } });
  items.forEach(it => wrap.append(makeRow(it)));
  return { el: h("div", {}, wrap, h("div", { class: "actions" }, add, h("span", { class: "hint", text: `Up to ${max}.` }))), wrap };
}
const removeBtn = () => h("button", { type: "button", class: "secondary", text: "Remove", onclick: e => e.target.closest(".row").remove() });
function paletteRow(p) {
  const hex = h("input", { type: "text", value: p.hex || "#", maxlength: 7, "data-k": "hex", placeholder: "#RRGGBB" });
  const picker = h("input", { type: "color", value: HEX.test(p.hex) ? p.hex : "#000000", "aria-label": "Pick colour", oninput: e => { hex.value = e.target.value.toUpperCase(); } });
  hex.addEventListener("input", () => { if (HEX.test(hex.value)) picker.value = hex.value; });
  return h("div", { class: "row palette" }, picker, hex, h("input", { type: "text", value: p.name || "", maxlength: 60, "data-k": "name", placeholder: "Name" }),
    h("input", { type: "text", value: p.role || "", maxlength: 60, "data-k": "role", placeholder: "Role (e.g. primary, accent)" }), removeBtn());
}
function typeRow(t) {
  return h("div", { class: "row type" }, h("input", { type: "text", value: t.role || "", maxlength: 60, "data-k": "role", placeholder: "Role (e.g. headline)" }),
    h("input", { type: "text", value: t.family || "", maxlength: 120, "data-k": "family", placeholder: "Typeface" }),
    h("input", { type: "text", value: t.notes || "", maxlength: 500, "data-k": "notes", placeholder: "Notes" }), removeBtn());
}
function pillarRow(p) {
  return h("div", { class: "row pillar" }, h("input", { type: "text", value: p.title || "", maxlength: 120, "data-k": "title", placeholder: "Pillar" }),
    h("input", { type: "text", value: p.description || "", maxlength: 1000, "data-k": "description", placeholder: "What it covers" }), removeBtn());
}
function valueRow(v) { return h("div", { class: "row value" }, h("input", { type: "text", value: typeof v === "string" ? v : "", maxlength: 200, "data-k": "value", placeholder: "Value" }), removeBtn()); }
function readRows(wrap) {
  return [...wrap.children].map(row => { const o = {}; row.querySelectorAll("[data-k]").forEach(i => { o[i.dataset.k] = i.value; }); return o; });
}

async function brandEditPage(id) {
  const b = id ? await api("GET", `/api/brands/${id}`) : { name: "", values: [], palette: [], typography: [], content_pillars: [] };
  const inputs = {};
  const text = TEXT_FIELDS.map(([k, label, max, kind]) => {
    inputs[k] = kind === "input" ? h("input", { type: "text", id: `f-${k}`, maxlength: max, value: b[k] || "", required: k === "name" })
      : h("textarea", { id: `f-${k}`, maxlength: max, value: b[k] || "" });
    return h("div", { class: "field" }, h("label", { class: "label", for: `f-${k}`, text: label }), inputs[k]);
  });
  const values = listEditor("values", b.values, valueRow, () => "", 20);
  const palette = listEditor("palette", b.palette, paletteRow, () => ({ hex: "#" }), 24);
  const typo = listEditor("typography", b.typography, typeRow, () => ({}), 12);
  const pillars = listEditor("content_pillars", b.content_pillars, pillarRow, () => ({}), 12);
  const status = h("div", { "aria-live": "polite" });
  const form = h("form", { id: "brand-form", onsubmit: async e => {
    e.preventDefault();
    const body = {}; for (const k in inputs) body[k] = inputs[k].value;
    body.values = readRows(values.wrap).map(o => o.value).filter(x => x.trim());
    body.palette = readRows(palette.wrap).filter(o => o.name.trim() || o.hex.trim() !== "#").map(o => ({ ...o, hex: o.hex.trim() }));
    body.typography = readRows(typo.wrap).filter(o => o.role.trim() || o.family.trim());
    body.content_pillars = readRows(pillars.wrap).filter(o => o.title.trim());
    try {
      if (id) { body.version = b.version; await api("PUT", `/api/brands/${id}`, body); location.hash = `#/brand/${id}`; }
      else { const created = await api("POST", "/api/brands", body); location.hash = `#/brand/${created.id}`; }
    } catch (err) {
      status.replaceChildren(errorBox(err.status === 409 ? new Error("This brand was changed elsewhere since you opened it. Your edits were not saved and nothing was overwritten. Copy anything you need, then reload.") : err));
    }
  } },
    h("fieldset", {}, h("legend", { text: "Identity" }), ...text.slice(0, 3)),
    h("fieldset", {}, h("legend", { text: "Mission and values" }), text[3], h("span", { class: "label", text: "Values" }), values.el),
    h("fieldset", {}, h("legend", { text: "Audience and positioning" }), text[4], text[5]),
    h("fieldset", {}, h("legend", { text: "Colour palette" }), palette.el),
    h("fieldset", {}, h("legend", { text: "Typography preferences" }), typo.el),
    h("fieldset", {}, h("legend", { text: "Voice and preferences" }), text[6], text[7]),
    h("fieldset", {}, h("legend", { text: "Content pillars" }), pillars.el),
    status,
    h("div", { class: "actions" }, h("button", { type: "submit", text: id ? "Save changes" : "Create brand" }),
      h("a", { class: "button secondary", href: id ? `#/brand/${id}` : "#/brands", text: "Cancel" }),
      id ? h("span", { class: "small muted", text: `Editing version ${b.version}. Previous values are kept in the revision history. Approved decisions are managed on the brand page.` }) : null));
  render(pageHead("Brand knowledge", id ? `Edit ${b.name}` : "New brand", id ? null : "Record what you know now; everything can be edited later."), form);
}

// ---------- Projects ----------
async function projectsPage() {  // W1.5: this workspace's projects only
  await brands(true);
  const head = pageHead("Work", "Projects", "Projects of this workspace. A project's creative direction stays with the project, never with the brand.");
  if (!curWs()) return noWorkspace(head);
  const b = curWs();
  const ps = (await api("GET", `/api/brands/${b.id}/projects`)).projects;
  head.append(h("div", { class: "actions" }, h("a", { class: "button", href: `#/brand/${b.id}/projects/new`, text: "New project" })));
  render(head, h("section", { class: "block", "data-brand": b.id },
    ps.length ? h("ul", { class: "list", "data-testid": "project-list" }, ps.map(p => h("li", { "data-project": p.id },
      h("a", { href: `#/brand/${b.id}/project/${p.id}`, text: p.name }),
      h("span", { class: "meta" }, h("span", { class: "tag", text: p.status.replace("_", " ") }), ` brief ${p.brief_version ? "v" + p.brief_version : "not started"}`))))
      : h("p", { class: "empty", text: "No projects in this workspace yet." })));
}

async function projectPage(bid, pid) {
  const [b, p, briefs] = await Promise.all([api("GET", `/api/brands/${bid}`), api("GET", `/api/brands/${bid}/projects/${pid}`),
    api("GET", `/api/brands/${bid}/projects/${pid}/briefs`).then(r => r.briefs)]);
  const latest = briefs[0];
  noteProject(bid, p);
  render(pageHead(`Project · ${b.name}`, p.name, p.summary || null,
      h("a", { class: "button secondary", href: `#/overview?${projectQuery(bid, pid)}`, "data-testid": "open-overview", text: "Project overview" }),
      h("a", { class: "button secondary", href: `#/brand/${bid}/project/${pid}/edit`, text: "Edit project" }),
      h("a", { class: "button", href: `#/partner?brand=${bid}&project=${pid}`, text: "Work on brief" })),
    h("p", { class: "meta" }, h("span", { class: "tag", text: p.status.replace("_", " ") }), ` · created ${fmtDate(p.created_at)} · updated ${fmtDate(p.updated_at)}`),
    h("div", { class: "grid-2" },
      h("section", { class: "block" }, h("p", { class: "kicker", text: latest ? `Brief · version ${latest.version} of ${briefs.length}` : "Brief" }),
        latest ? h("dl", {}, BRIEF_FIELDS.map(([k, label]) => [h("dt", { class: "label", text: label }), h("dd", {}, textOr(latest[k], "—"))])) : h("p", { class: "empty", text: "No brief yet." })),
      h("section", { class: "block" }, h("p", { class: "kicker", text: "Project creative direction" }), textOr(p.creative_direction, "No direction recorded."),
        h("p", { class: "hint", text: "Specific to this project. The brand record is not changed by it." }))));
}

async function projectEditPage(bid, pid) {
  const b = await api("GET", `/api/brands/${bid}`);
  const p = pid ? await api("GET", `/api/brands/${bid}/projects/${pid}`) : { name: "", summary: "", status: "draft", creative_direction: "" };
  const name = h("input", { type: "text", id: "p-name", maxlength: 160, value: p.name, required: true });
  const summary = h("textarea", { id: "p-summary", maxlength: 2000, value: p.summary });
  const dir = h("textarea", { id: "p-direction", maxlength: 6000, value: p.creative_direction });
  const st = h("select", { id: "p-status" }, ["draft", "active", "on_hold", "complete", "archived"].map(s => h("option", { value: s, selected: s === p.status, text: s.replace("_", " ") })));
  const status = h("div", { "aria-live": "polite" });
  const form = h("form", { id: "project-form", onsubmit: async e => {
    e.preventDefault();
    const body = { name: name.value, summary: summary.value, creative_direction: dir.value, status: st.value };
    try {
      const saved = pid ? await api("PUT", `/api/brands/${bid}/projects/${pid}`, { ...body, version: p.version }) : await api("POST", `/api/brands/${bid}/projects`, body);
      location.hash = `#/brand/${bid}/project/${saved.id}`;
    } catch (err) {
      status.replaceChildren(errorBox(err.status === 409 ? new Error("This project was changed elsewhere since you opened it. Nothing was overwritten. Copy anything you need, then reload.") : err));
    }
  } },
    h("div", { class: "field" }, h("label", { class: "label", for: "p-name", text: "Project name" }), name),
    h("div", { class: "field" }, h("label", { class: "label", for: "p-summary", text: "Summary" }), summary),
    h("div", { class: "field" }, h("label", { class: "label", for: "p-status", text: "Status" }), st),
    h("div", { class: "field" }, h("label", { class: "label", for: "p-direction", text: "Project creative direction" }), dir,
      h("div", { class: "hint", text: "Direction for this project only. Brand-wide preferences belong on the brand record." })),
    status, h("div", { class: "actions" }, h("button", { type: "submit", text: pid ? "Save project" : "Create project" }),
      h("a", { class: "button secondary", href: pid ? `#/brand/${bid}/project/${pid}` : `#/brand/${bid}`, text: "Cancel" })));
  render(pageHead(`Project · ${b.name}`, pid ? `Edit ${p.name}` : "New project"), form);
}

// ---------- Honest unavailable sections ----------
function unavailablePage(key) {
  const c = state.caps.find(x => x.key === key);
  render(pageHead("Not yet available", c.label), h("div", { class: "notice", role: "note", "data-testid": "unavailable" },
    h("p", {}, h("strong", { text: "This section does not work yet. " }), c.detail),
    h("p", { text: "Nothing here is simulated. It will appear only when it is built and verified." })));
}

// ---------- References (W1b): upload, deterministic measurement, visual inspection ----------
// Every number shown here is a deterministic measurement copied from an evidence record. Elements
// that display a measurement carry data-ev (evidence ref), data-path and data-fmt, so tests can
// check the text against the API evidence.
const FMT = {
  s3: v => `${Number(v).toFixed(3)} s`,
  tc: v => { const t = Math.max(0, Number(v)); const m = Math.floor(t / 60); const s = t - m * 60; return `${String(m).padStart(2, "0")}:${s.toFixed(3).padStart(6, "0")}`; },
  f1: v => Number(v).toFixed(1),
  f2: v => Number(v).toFixed(2),
  db: v => v === null || v === undefined ? "not measured" : `${Number(v).toFixed(1)} dBFS`,
  lufs: v => v === null || v === undefined ? "not measurable" : `${Number(v).toFixed(1)} LUFS`,
  int: v => String(Math.round(Number(v))),
  hex: v => "#" + v.map(c => Math.max(0, Math.min(255, Math.round(Number(c)))).toString(16).padStart(2, "0")).join("").toUpperCase(),
  rgb: v => v.map(c => Number(c).toFixed(1)).join(" / "),
  pm: v => `${Number(v).toFixed(1)} / min`,
};
function evText(tag, ev, path, fmt, attrs) {
  let val = ev; for (const k of path.split(".")) val = val == null ? val : val[k];
  return h(tag, { ...(attrs || {}), "data-ev": ev.ref, "data-path": path, "data-fmt": fmt, text: FMT[fmt](val) });
}
function bytesText(n) { return n >= 2 ** 30 ? `${(n / 2 ** 30).toFixed(2)} GB` : n >= 2 ** 20 ? `${(n / 2 ** 20).toFixed(1)} MB` : `${Math.round(n / 1024)} KB`; }
const SVG_NS = "http://www.w3.org/2000/svg";
function svg(tag, attrs, ...kids) { const el = document.createElementNS(SVG_NS, tag); for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, String(v)); kids.forEach(k => el.append(k)); return el; }
const assetBase = (b, p, a) => `/api/brands/${b}/projects/${p}/assets/${a}`;
const JOB_TEXT = { queued: "Queued", processing: "Processing", completed: "Measured", failed: "Failed", cancelled: "Cancelled" };
const STAGE_TEXT = { probe: "Read metadata", frame_timestamps: "Frame timestamps", decode_measure: "Decode and measure frames",
  detect_shots: "Detect shot boundaries", extract_frames: "Extract representative frames", audio: "Measure audio", evidence: "Write evidence" };

// W4-A U1: the project named in the route if it is this workspace's, else the workspace's active project, else its first.
function pickProject(brandId, projects, params) {
  const named = params.get("project"), act = state.proj[brandId];
  if (projects.some(p => p.id === named)) return named;
  if (act && projects.some(p => p.id === act.id)) return act.id;
  return projects[0] && projects[0].id;
}
async function contextFor(params) {
  const all = await brands(true);
  if (!all.length || !curWs()) return { all: [] };
  const brandId = state.ws;  // W1.5: the active workspace (a brand named in the route was made active)
  const projects = (await api("GET", `/api/brands/${brandId}/projects`)).projects;
  const projectId = pickProject(brandId, projects, params);
  noteProject(brandId, projects.find(p => p.id === projectId));
  return { all, brandId, projects, projectId };
}

async function referencesPanel(brandId, projectId) {
  const assets = (await api("GET", `/api/brands/${brandId}/projects/${projectId}/assets`)).assets;
  return h("section", { class: "block refs-panel", "data-testid": "partner-references" },
    h("p", { class: "kicker", text: "References · this project" }),
    assets.length ? h("div", { class: "ref-mini" }, assets.slice(0, 4).map(a => h("a", { href: `#/brand/${brandId}/project/${projectId}/asset/${a.id}`, class: "ref-mini-item" },
      h("span", { class: "ref-name", text: a.original_filename }), h("span", { class: `tag job-${a.latest_job ? a.latest_job.state : "none"}`, text: a.latest_job ? JOB_TEXT[a.latest_job.state] : "Not analysed" }))))
      : h("p", { class: "empty", text: "No reference videos for this project yet." }),
    h("a", { class: "button secondary", href: `#/references?brand=${brandId}&project=${projectId}`, "data-testid": "open-references",
      text: assets.length ? `Open references (${assets.length})` : "Add reference videos" }));
}

async function referencesPage(m) {
  const params = new URLSearchParams(m[1] || "");
  const ctx = await contextFor(params);
  const head = pageHead("Reference intelligence", "References",
    "Reference videos you are authorised to analyse, kept per brand and project. Shots, pacing, colour and audio are measured deterministically; nothing here is AI interpretation.");
  if (!ctx.all.length) return noWorkspace(head);
  const { all, brandId, projects, projectId } = ctx;
  const go = (b, p) => { location.hash = `#/references?brand=${b}${p ? `&project=${p}` : ""}`; };
  const selectors = h("div", { class: "selectors" },
    h("div", {}, h("span", { class: "label", text: "Workspace" }), wsChip()),
    h("label", {}, h("span", { class: "label", text: "Project" }), h("select", { id: "ref-project", disabled: !projects.length, onchange: e => go(brandId, e.target.value) },
      projects.length ? projects.map(p => h("option", { value: p.id, selected: p.id === projectId, text: p.name })) : h("option", { text: "No projects yet" }))));
  if (!projectId) return render(head, selectors, h("section", { class: "block" }, h("h2", { text: "No project in this workspace yet" }),
    h("a", { class: "button", href: `#/brand/${brandId}/projects/new`, text: "Create a project" })));
  const [assets, uploads, lim] = await Promise.all([
    api("GET", `/api/brands/${brandId}/projects/${projectId}/assets`).then(r => r.assets),
    api("GET", `/api/brands/${brandId}/projects/${projectId}/uploads`).then(r => r.uploads),
    api("GET", "/api/references/limits")]);
  const brandName = all.find(b => b.id === brandId).name, projName = projects.find(p => p.id === projectId).name;
  head.append(h("div", { class: "actions" }, h("a", { class: "button secondary", href: `#/consult?brand=${brandId}&project=${projectId}`,
    "data-testid": "refs-to-consult", text: "Continue to visual consultation" })));
  render(head, selectors, uploadZone(brandId, projectId, brandName, projName, lim),
    h("section", { class: "block" }, h("h2", { text: "Library" }),
      assets.length ? h("div", { class: "ref-grid", "data-testid": "ref-library" }, assets.map(a => assetCard(brandId, projectId, a)))
        : h("p", { class: "empty", text: "No reference videos in this project yet." })),
    uploadHistory(uploads));
  const active = assets.find(a => a.latest_job && ["queued", "processing"].includes(a.latest_job.state));
  if (active) waitForJob(brandId, projectId, active.latest_job);
}
// Re-render when the server reports a real change in the job (long poll; no timers in the page).
function waitForJob(b, p, job) {
  const since = `${job.state}:${job.stages_done.length}`;
  api("GET", `/api/brands/${b}/projects/${p}/jobs/${job.id}/wait?since=${encodeURIComponent(since)}`)
    .then(r => { if (r.changed) route(); else waitForJob(b, p, r.job); })
    .catch(e => { if (!(e instanceof StaleNavigation)) route(); });
}

function assetCard(b, p, a) {
  const j = a.latest_job, md = a.media;
  return h("a", { class: "ref-card", href: `#/brand/${b}/project/${p}/asset/${a.id}`, "data-asset": a.id },
    a.thumbnail ? h("img", { class: "ref-thumb", src: `${assetBase(b, p, a.id)}/jobs/${a.thumbnail.job_id}/frames/${a.thumbnail.name}`,
      alt: `Frame ${a.thumbnail.frame} of ${a.original_filename}`, loading: "lazy" }) : h("div", { class: "ref-thumb empty-thumb", text: j ? JOB_TEXT[j.state] : "Not analysed" }),
    h("div", { class: "ref-card-head" }, h("span", { class: "ref-name", text: a.original_filename }),
      h("span", { class: `tag job-${j ? j.state : "none"}`, "data-job-state": j ? j.state : "none", text: j ? JOB_TEXT[j.state] : "Not analysed" })),
    h("p", { class: "meta", text: `${md.display_width}×${md.display_height} · ${md.fps} fps · ${FMT.tc(md.duration_s)} · ${bytesText(a.bytes)}${md.audio ? " · audio" : " · no audio"}` }),
    j && j.state === "processing" ? h("p", { class: "small muted", text: `${j.stages_done.length} of 7 stages done · now: ${STAGE_TEXT[j.stage] || j.stage}` }) : null,
    j && j.state === "failed" ? h("p", { class: "small error-text", text: j.error }) : null);
}

function uploadHistory(uploads) {
  const failed = uploads.filter(u => u.state !== "completed");
  if (!failed.length) return null;
  return h("section", { class: "block", "data-testid": "upload-history" }, h("h3", { text: "Uploads that did not complete" }),
    h("p", { class: "hint", text: "These never became assets. Nothing partial is kept; upload the file again if you still need it." }),
    h("ul", { class: "list" }, failed.map(u => h("li", { "data-upload-state": u.state },
      h("div", {}, h("strong", { text: u.original_filename }), h("div", { class: "small muted", text: u.state === "receiving" ? "Receiving now" : `Failed: ${u.error}` })),
      h("span", { class: "meta", text: `${bytesText(u.received_bytes)} of ${bytesText(u.declared_bytes)} · ${fmtDate(u.created_at)}` })))));
}

function uploadZone(brandId, projectId, brandName, projName, lim) {
  const L = lim.limits;
  const status = h("div", { "aria-live": "polite", "data-testid": "upload-status" });
  const auth = h("input", { type: "checkbox", id: "ref-authorised" });
  const file = h("input", { type: "file", id: "ref-file", accept: ".mp4,.mov,video/mp4,video/quicktime", class: "visually-hidden" });
  const bar = h("progress", { max: 100, value: 0, hidden: "hidden", id: "ref-progress" });
  const zone = h("label", { class: "dropzone", for: "ref-file", "data-testid": "dropzone" },
    h("strong", { text: "Drop a reference video here" }), h("span", { class: "muted", text: " or choose a file" }),
    h("span", { class: "hint", text: `MP4 or MOV · up to ${bytesText(L.max_upload_bytes)} · ${L.max_duration_s / 60} min · ${L.max_side_px} px per side · ${L.max_fps} fps` }));
  let busy = false;
  const send = f => {
    if (busy) return;
    if (!auth.checked) { status.replaceChildren(errorBox(new Error("Confirm that you are authorised to analyse this material first. Nothing was uploaded."))); return; }
    if (!f) return;
    if (f.size > L.max_upload_bytes) { status.replaceChildren(errorBox(new Error(`This file is ${bytesText(f.size)}; the limit is ${bytesText(L.max_upload_bytes)}. Nothing was uploaded.`))); return; }
    busy = true; zone.classList.add("busy"); bar.hidden = false; bar.value = 0;
    status.replaceChildren(h("p", { class: "small", text: `Sending ${f.name}…` }));
    const epoch = state.wsEpoch;  // W1.5: a finished upload never navigates into a workspace that is no longer active
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/brands/${brandId}/projects/${projectId}/assets`);
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.setRequestHeader("X-CW-CSRF", state.csrf || "");
    xhr.setRequestHeader("X-CW-Filename", encodeURIComponent(f.name));
    xhr.setRequestHeader("X-CW-Authorisation", "confirmed");
    xhr.upload.onprogress = e => { if (e.lengthComputable) { bar.value = Math.round(e.loaded / e.total * 100); status.replaceChildren(h("p", { class: "small", text: `${bytesText(e.loaded)} of ${bytesText(e.total)} sent (bytes transferred, not a timer)` })); } };
    xhr.onload = () => {
      busy = false; zone.classList.remove("busy");
      if (epoch !== state.wsEpoch) return;
      let data = null; try { data = JSON.parse(xhr.responseText); } catch (_) { /* empty */ }
      if (xhr.status === 201) { location.hash = `#/brand/${brandId}/project/${projectId}/asset/${data.asset.id}`; return; }
      bar.hidden = true;
      status.replaceChildren(errorBox(new Error(`Upload rejected (${xhr.status}): ${(data && data.error) || xhr.statusText}. No asset was created.`)));
      file.value = "";
    };
    xhr.onerror = () => { busy = false; zone.classList.remove("busy"); bar.hidden = true; status.replaceChildren(errorBox(new Error("The upload was interrupted. No asset was created."))); };
    xhr.send(f);
  };
  // Clear the input after every attempt, so choosing the same file again (e.g. after ticking the
  // authorisation box) fires a new change event.
  file.addEventListener("change", () => { const f = file.files[0]; file.value = ""; send(f); });
  zone.addEventListener("dragover", e => { e.preventDefault(); zone.classList.add("over"); });
  zone.addEventListener("dragleave", () => zone.classList.remove("over"));
  zone.addEventListener("drop", e => { e.preventDefault(); zone.classList.remove("over"); send(e.dataTransfer && e.dataTransfer.files[0]); });
  return h("section", { class: "block upload" }, h("p", { class: "kicker", text: `Add to ${brandName} · ${projName}` }), zone, file, bar,
    h("label", { class: "small auth" }, auth, " ", lim.authorisation_text.replace("The founder confirmed they are", "I am")),
    h("p", { class: "hint", text: "The file stays on this Mac. It is stored unmodified under a server-generated name; the original filename is kept only as a label. Analysis starts automatically after upload, one job at a time." }),
    status);
}

// ----- Asset view -----
async function assetPage(b, p, a) {
  const [brand, project, view] = await Promise.all([api("GET", `/api/brands/${b}`), api("GET", `/api/brands/${b}/projects/${p}`), api("GET", assetBase(b, p, a))]);
  const asset = view.asset, md = asset.media, latest = view.jobs[0];
  const head = pageHead(`References · ${brand.name} · ${project.name}`, asset.original_filename, null,
    h("a", { class: "button secondary", href: `#/references?brand=${b}&project=${p}`, text: "Back to library" }));
  const video = h("video", { id: "ref-video", controls: "controls", preload: "auto", playsinline: "playsinline", src: `${assetBase(b, p, a)}/video` });
  const guard = playbackGuard(video, md);  // W1c R4: an unsupported codec is disclosed, never a silent black box
  const jobBox = jobPanel(b, p, a, view.jobs);
  const metaBox = metadataPanel(asset, view.analysis, view.integrity);
  if (!view.analysis) {
    render(head, h("div", { class: "asset-top" }, h("div", { class: "player" }, video, guard), h("div", {}, jobBox, metaBox)), limitationsPanel(null));
    if (latest && ["queued", "processing"].includes(latest.state)) waitForJob(b, p, latest);
    return;
  }
  const A = view.analysis, ev = A.evidence, S = A.summary;
  const shots = ev.filter(e => e.type === "shot");
  const byType = t => ev.filter(e => e.type === t);
  const frameImg = Object.fromEntries(byType("frame_image").map(e => [e.value.frame, e]));
  const cutAt = Object.fromEntries(byType("hard_cut").map(e => [e.frames[1], e]));
  const fps = md.fps || 25, half = 0.5 / fps, total = S.duration_s;
  const frameUrl = name => `${assetBase(b, p, a)}/jobs/${A.job_id}/frames/${name}`;
  const seek = t => { video.currentTime = Math.min(total, t + half); };

  const detail = h("section", { class: "block shot-detail", id: "shot-detail", "data-testid": "shot-detail" });
  const select = (i, doSeek) => {
    const s = shots[i];
    document.querySelectorAll("[data-shot-index]").forEach(el => el.classList.toggle("selected", Number(el.dataset.shotIndex) === i));
    if (doSeek) seek(s.t_start);
    detail.replaceChildren(...shotDetail(s, i, frameImg[s.value.representative_frame], cutAt[s.value.start_frame], frameUrl, fi => mlFrameToBoard(b, p, a, A.job_id, fi, asset.original_filename)));
  };
  const timeline = shotTimeline(shots, byType, total, (i) => select(i, true), video);
  const grid = h("div", { class: "shot-grid", "data-testid": "shot-grid" }, shots.map((s, i) => {
    const fi = frameImg[s.value.representative_frame];
    return h("button", { type: "button", class: "shot-card", "data-shot-index": i, "data-t-start": s.t_start, onclick: () => select(i, true) },
      fi ? h("img", { src: frameUrl(fi.value.jpg), alt: `Representative frame of ${s.value.id}`, loading: "lazy", "data-frame": fi.value.frame }) : h("div", { class: "noframe", text: "No frame extracted (limit)" }),
      h("span", { class: "shot-swatch", style: null, "data-hex": FMT.hex(s.value.mean_rgb) }),
      h("span", { class: "shot-cap" }, h("strong", { text: `${i + 1}` }), " ", evText("span", s, "t_start", "tc", {}), " · ", evText("span", s, "value.duration_s", "s3", {})));
  }));
  grid.querySelectorAll(".shot-swatch").forEach(el => { el.style.backgroundColor = el.dataset.hex; });
  render(head,
    h("div", { class: "asset-top" }, h("div", { class: "player" }, video, guard, timeline), h("div", {}, jobBox, metaBox)),
    h("section", { class: "block" }, h("div", { class: "section-head" }, h("h2", { text: "Shots" }),
      h("span", { class: "small muted", text: `${shots.length} detected · click a shot to seek the video to its first frame` })), grid),
    h("div", { class: "grid-2 wide-left" }, detail, colourPanel(shots)),
    pacingPanel(byType("pacing")[0], shots, i => select(i, true)),
    audioPanel(byType("audio_summary")[0], byType("audio_absent")[0], byType("audio_silence"), S, total, seek),
    limitationsPanel(A));
  select(0, false);
}

function jobPanel(b, p, a, jobs) {
  const j = jobs[0];
  const status = h("div", { "aria-live": "polite" });
  const act = async (method, path) => { try { await api(method, path, {}); route(); } catch (e) { status.replaceChildren(errorBox(e)); } };
  if (!j) return h("section", { class: "block" }, h("p", { text: "Not analysed." }));
  const stages = Object.keys(STAGE_TEXT);
  const active = ["queued", "processing"].includes(j.state);
  return h("section", { class: "block job", "data-testid": "job", "data-job-state": j.state },
    h("div", { class: "section-head" }, h("p", { class: "kicker", text: "Measurement job" }), h("span", { class: `tag job-${j.state}`, text: JOB_TEXT[j.state] })),
    j.state === "processing" || j.state === "failed" || j.state === "cancelled" || j.state === "queued" ? h("ol", { class: "stages" }, stages.map(s => h("li", {
      class: j.stages_done.includes(s) ? "done" : (j.state === "processing" && j.stage === s ? "current" : ""), text: STAGE_TEXT[s] }))) : null,
    j.state === "processing" ? h("p", { class: "small muted", text: `${j.stages_done.length} of ${stages.length} stages completed (reported by the analysis process)` }) : null,
    j.state === "queued" ? h("p", { class: "small muted", text: "Waiting: one analysis runs at a time." }) : null,
    j.error ? h("p", { class: "small error-text", "data-testid": "job-error", text: j.error }) : null,
    j.state === "completed" ? h("p", { class: "small muted", text: `Finished ${fmtDate(j.finished_at)} · ${j.resources ? j.resources.wall_s.toFixed(1) + " s" : ""}` }) : null,
    h("div", { class: "actions" },
      active ? h("button", { type: "button", class: "secondary", id: "job-cancel", onclick: () => act("POST", `/api/brands/${b}/projects/${p}/jobs/${j.id}/cancel`), text: "Cancel analysis" })
        : h("button", { type: "button", class: "secondary", id: "job-rerun", onclick: () => act("POST", `${assetBase(b, p, a)}/analyse`), text: j.state === "completed" ? "Measure again" : "Start a new analysis" })),
    status);
}

function metadataPanel(asset, A, integ) {
  const md = asset.media;
  const row = (k, v, attrs) => [h("dt", { text: k }), h("dd", attrs || {}, v)];
  return h("section", { class: "block meta-panel", "data-testid": "metadata" }, h("p", { class: "kicker", text: "Source file · measured" }),
    h("dl", { class: "kv" },
      row("Original filename", asset.original_filename),
      row("Resolution", `${md.width}×${md.height} coded${md.rotation ? ` · displayed ${md.display_width}×${md.display_height}` : ""}`),
      row("Rotation metadata", `${md.rotation}°`, { "data-testid": "rotation" }),
      row("Frame rate", `${md.fps} fps avg (${md.avg_frame_rate}; r ${md.r_frame_rate})`),
      row("Duration", FMT.tc(md.duration_s)),
      A ? row("Frames decoded", String(A.summary.frame_count)) : null,
      row("Video", `${md.video_codec}${md.profile ? " " + md.profile : ""} · ${md.pix_fmt || ""}${md.hdr_transfer ? " · HDR transfer (colour unverified)" : ""}`),
      row("Audio", md.audio ? `${md.audio.codec} · ${md.audio.channels} ch · ${md.audio.sample_rate} Hz` : "No audio stream"),
      row("Container", `${asset.container.toUpperCase()} · ${bytesText(asset.bytes)}`),
      row("SHA-256", h("span", { class: "mono small", title: asset.sha256, text: asset.sha256.slice(0, 16) + "…" })),
      row("Authorisation", `${asset.authorisation} ${fmtDate(asset.authorised_at)}`),
      integ ? row("Ingest validation", h("span", { "data-testid": "ingest-state", title: integ.ingest.scope, text: `Passed: ${integ.ingest.checks.join("; ")}. Not a full decode.` })) : null,
      integ ? row("Complete decode", h("span", { "data-testid": "full-decode-state", "data-state": integ.full_decode.state,
        text: integ.full_decode.state === "verified" ? `Verified by the analysis: ${integ.full_decode.frames_decoded} frames decoded, no decoder errors`
          : integ.full_decode.state === "problems" ? `Problems: ${integ.full_decode.problems.join("; ")}` : "Not run yet (the analysis decodes every frame)" })) : null));
}

function shotTimeline(shots, byType, total, onPick, video) {
  const lane = h("div", { class: "tl-shots", "data-testid": "timeline" }, shots.map((s, i) => {
    const seg = h("button", { type: "button", class: "tl-seg", "data-shot-index": i, "data-t-start": s.t_start,
      title: `${s.value.id} · ${FMT.tc(s.t_start)} · ${FMT.s3(s.value.duration_s)}`, onclick: () => onPick(i) });
    seg.style.width = `${(s.value.duration_s / total) * 100}%`;
    seg.style.backgroundColor = FMT.hex(s.value.mean_rgb);
    if (s.value.starts_with === "gradual") seg.classList.add("after-gradual");
    return seg;
  }));
  const marks = h("div", { class: "tl-marks" });
  const place = (cls, t0, t1, title) => { const m = h("span", { class: cls, title }); m.style.left = `${(t0 / total) * 100}%`; m.style.width = `${Math.max(0.3, ((t1 - t0) / total) * 100)}%`; marks.append(m); };
  byType("hard_cut").filter(e => e.uncertainty).forEach(e => place("mk-low", e.t_end, e.t_end, `Low-margin cut at ${FMT.tc(e.t_end)}: ${e.uncertainty}`));
  byType("gradual_transition").forEach(e => place("mk-grad", e.t_start, e.t_end, `Gradual transition ${FMT.tc(e.t_start)}–${FMT.tc(e.t_end)} (low confidence; type not determined)`));
  byType("transient_flash").forEach(e => place("mk-flash", e.t_start, e.t_end, "Transient flash (in-shot event, not a cut)"));
  byType("black_interval").forEach(e => place("mk-black", e.t_start, e.t_end, "Black frames"));
  const head = h("span", { class: "tl-head" });
  const move = () => { head.style.left = `${Math.min(100, (video.currentTime / total) * 100)}%`; };
  video.addEventListener("timeupdate", move); video.addEventListener("seeked", move);
  const legend = h("p", { class: "hint tl-legend", text: "Segment width = measured shot length; colour = measured mean colour. Dashed = low-margin cut, hatched = gradual transition (low confidence), tick = flash, dark = black frames." });
  return h("div", { class: "timeline" }, h("div", { class: "tl-track" }, lane, marks, head), legend);
}

function shotDetail(s, i, fi, cut, frameUrl, toBoard) {
  const v = s.value;
  const sw = h("div", { class: "big-swatch", role: "img", "aria-label": `Mean colour ${FMT.hex(v.mean_rgb)}` }); sw.style.backgroundColor = FMT.hex(v.mean_rgb);
  const openFrame = () => {
    const dlg = h("dialog", { class: "frame-dialog", "data-testid": "frame-dialog" },
      h("img", { src: frameUrl(fi.value.png), alt: `Full-resolution frame ${fi.value.frame}`, id: "frame-full" }),
      h("p", { class: "small", text: `Frame ${fi.value.frame} · ${FMT.tc(fi.value.pts)} · lossless PNG extracted from the uploaded file (evidence ${fi.ref})` }),
      h("form", { method: "dialog" }, h("button", { type: "submit", text: "Close" })));
    dlg.addEventListener("close", () => dlg.remove());
    document.body.append(dlg); dlg.showModal();
  };
  const boundary = v.starts_with === "file_start" ? "Start of file" : v.starts_with === "gradual" ? "After a gradual transition (boundary placed at its midpoint; low confidence)"
    : cut ? `Hard cut · score ${cut.value.score.toFixed(3)} · margin ×${cut.value.margin.toFixed(2)}${cut.uncertainty ? " · LOW MARGIN: " + cut.uncertainty : ""}` : "Hard cut";
  return [
    h("div", { class: "section-head" }, h("p", { class: "kicker", text: `Selected shot ${i + 1} · evidence ${s.ref}` }), h("span", { class: "small muted", text: v.id }),
      fi && toBoard ? h("button", { type: "button", class: "secondary small", id: "frame-to-board", text: "Add this frame to a moodboard…", onclick: () => toBoard(fi) }) : null),
    h("div", { class: "detail-grid" },
      fi ? h("button", { type: "button", class: "frame-btn", id: "open-frame", onclick: openFrame, title: "Inspect the full-resolution frame" },
        h("img", { src: frameUrl(fi.value.jpg), alt: `Representative frame ${fi.value.frame}`, "data-frame": fi.value.frame }),
        h("span", { class: "small", text: `Representative frame ${fi.value.frame} · ${FMT.tc(fi.value.pts)} · click to inspect` })) : h("p", { class: "empty", text: "No frame extracted for this shot (extraction limit)." }),
      h("dl", { class: "kv" },
        h("dt", { text: "Starts" }), h("dd", {}, evText("span", s, "t_start", "tc"), ` (frame ${v.start_frame})`),
        h("dt", { text: "Ends" }), h("dd", {}, evText("span", s, "t_end", "tc"), ` (frame ${v.end_frame} is its last)`),
        h("dt", { text: "Duration" }), h("dd", {}, evText("span", s, "value.duration_s", "s3")),
        h("dt", { text: "Boundary" }), h("dd", { text: boundary }),
        h("dt", { text: "Mean colour" }), h("dd", { class: "swatch-row" }, sw, evText("span", s, "value.mean_rgb", "hex", { class: "mono" }), h("span", { class: "small muted" }, " RGB ", evText("span", s, "value.mean_rgb", "rgb"))),
        h("dt", { text: "Mean luma" }), h("dd", {}, evText("span", s, "value.mean_luma", "f1"), h("span", { class: "small muted" }, " (frame range ", evText("span", s, "value.frame_luma_min", "f1"), "–", evText("span", s, "value.frame_luma_max", "f1"), ", 0–255)")),
        h("dt", { text: "Method" }), h("dd", { class: "small muted", text: s.method }))),
  ];
}

function colourPanel(shots) {
  return h("section", { class: "block", "data-testid": "colour" }, h("h3", { text: "Measured colour by shot" }),
    h("p", { class: "hint", text: "Mean decoded RGB of each shot's interior frames (SDR decode). A measurement, not a colour grade or a judgement of mood." }),
    h("div", { class: "colour-strip" }, shots.map((s, i) => {
      const c = h("div", { class: "colour-cell", "data-shot-index": i }); const chipEl = h("span", { class: "chip" }); chipEl.style.backgroundColor = FMT.hex(s.value.mean_rgb);
      c.append(chipEl, evText("span", s, "value.mean_rgb", "hex", { class: "mono small" }), h("span", { class: "small muted" }, "luma ", evText("span", s, "value.mean_luma", "f1")));
      return c;
    })));
}

function pacingPanel(pe, shots, onPick) {
  if (!pe) return null;
  const P = pe.value, W = 720, H = 140, max = Math.max(...shots.map(s => s.value.duration_s));
  const bw = W / shots.length;
  const chart = svg("svg", { viewBox: `0 0 ${W} ${H + 18}`, class: "pace-chart", role: "img", "aria-label": "Shot durations in order" },
    ...shots.map((s, i) => { const hgt = Math.max(1, (s.value.duration_s / max) * H); const r = svg("rect", { x: i * bw + 1, y: H - hgt, width: Math.max(1, bw - 2), height: hgt, fill: FMT.hex(s.value.mean_rgb), stroke: "#1C1B18", "stroke-width": 0.5, "data-shot-index": i });
      r.addEventListener("click", () => onPick(i)); r.append(svg("title", {}, document.createTextNode(`Shot ${i + 1}: ${FMT.s3(s.value.duration_s)}`))); return r; }),
    svg("line", { x1: 0, x2: W, y1: H - (P.mean_s / max) * H, y2: H - (P.mean_s / max) * H, stroke: "#8A3B22", "stroke-dasharray": "4 3" }),
    svg("text", { x: 2, y: H + 14, "font-size": 11, fill: "#6E6A61" }, document.createTextNode("shot 1")),
    svg("text", { x: W - 2, y: H + 14, "font-size": 11, fill: "#6E6A61", "text-anchor": "end" }, document.createTextNode(`shot ${shots.length}`)));
  const histMax = Math.max(1, ...Object.values(P.length_histogram));
  const hist = h("div", { class: "hist" }, Object.entries(P.length_histogram).map(([k, n]) => {
    const bar = h("span", { class: "hist-bar" }); bar.style.height = `${(n / histMax) * 60}px`;
    return h("div", { class: "hist-col" }, h("span", { class: "small", "data-ev": pe.ref, "data-path": `value.length_histogram.${k}`, "data-fmt": "int", text: String(n) }), bar, h("span", { class: "small muted", text: k }));
  }));
  const stat = (label, path, fmt) => h("div", { class: "stat" }, h("span", { class: "label", text: label }), evText("span", pe, path, fmt, { class: "stat-v" }));
  return h("section", { class: "block", "data-testid": "pacing" }, h("div", { class: "section-head" }, h("h3", { text: "Pacing" }), h("span", { class: "small muted", text: `evidence ${pe.ref} · ${pe.uncertainty}` })),
    h("div", { class: "stats" }, stat("Shots", "value.shots", "int"), stat("Cuts", "value.cuts", "int"), stat("Cuts per minute", "value.cuts_per_min", "pm"),
      stat("Mean shot", "value.mean_s", "s3"), stat("Median shot", "value.median_s", "s3"), stat("Shortest", "value.min_s", "s3"), stat("Longest", "value.max_s", "s3"), stat("Std. deviation", "value.stdev_s", "s3")),
    h("div", { class: "pace-row" }, h("div", {}, h("p", { class: "label", text: "Shot lengths in order (dashed line = mean; click a bar to seek)" }), chart),
      h("div", {}, h("p", { class: "label", text: "Shot-length distribution" }), hist)));
}

function audioPanel(sum, absent, silences, S, total, seek) {
  if (absent || !sum) return h("section", { class: "block", "data-testid": "audio" }, h("h3", { text: "Audio" }),
    h("p", { "data-testid": "audio-absent", text: "No audio stream in this file (ffprobe). Nothing was measured." }));
  const W = 720, H = 90, pts = S.audio_envelope.points, lo = -60;
  const y = d => H - ((Math.max(lo, d) - lo) / -lo) * H;
  const path = pts.map((q, k) => `${k ? "L" : "M"}${((q[0] / total) * W).toFixed(1)},${y(q[1]).toFixed(1)}`).join(" ");
  const env = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "audio-env", role: "img", "aria-label": "Audio level over time" },
    ...silences.map(e => svg("rect", { x: (e.t_start / total) * W, y: 0, width: Math.max(1, ((e.t_end - e.t_start) / total) * W), height: H, fill: "#D9D3C7" })),
    svg("path", { d: path, fill: "none", stroke: "#1C1B18", "stroke-width": 1.2 }));
  env.addEventListener("click", e => { const r = env.getBoundingClientRect(); seek(((e.clientX - r.left) / r.width) * total); });
  return h("section", { class: "block", "data-testid": "audio" }, h("div", { class: "section-head" }, h("h3", { text: "Audio" }), h("span", { class: "small muted", text: `evidence ${sum.ref} · ${sum.method}` })),
    h("div", { class: "stats" },
      h("div", { class: "stat" }, h("span", { class: "label", text: "Integrated loudness (EBU R128)" }), evText("span", sum, "value.integrated_lufs", "lufs", { class: "stat-v" })),
      h("div", { class: "stat" }, h("span", { class: "label", text: "Overall RMS level" }), evText("span", sum, "value.overall_rms_dbfs", "db", { class: "stat-v" })),
      h("div", { class: "stat" }, h("span", { class: "label", text: "Silent intervals (< −50 dBFS, ≥ 0.3 s)" }), h("span", { class: "stat-v", text: String(sum.value.silence_intervals_s.length) }))),
    env, h("p", { class: "hint", text: `Line: maximum 100 ms RMS per ${S.audio_envelope.bucket_s} s bucket (mono downmix, 16 kHz), −60 to 0 dBFS. Shaded: silence. Click to seek. True peak, short-term loudness, music, speech and beats are not measured.` }),
    silences.length ? h("ul", { class: "list" }, silences.map(e => h("li", {}, h("span", {}, "Silence ", evText("span", e, "t_start", "tc"), " – ", evText("span", e, "t_end", "tc")), h("span", { class: "meta", text: e.ref })))) : null);
}

function limitationsPanel(A) {
  const fixed = [
    "Every value on this page is a deterministic measurement computed from the uploaded file. None of it is creative interpretation or AI judgement.",
    "Shot-detection accuracy is only verified on synthetic test fixtures (experiment 005). It is untested on real adverts and drops under heavy compression (14/16 cuts with 2 false at 480p CRF 40).",
  ];
  if (!A) return h("section", { class: "block limits", "data-testid": "limitations" }, h("h3", { text: "What is measured" }), h("ul", {}, fixed.map(t => h("li", { text: t }))));
  const S = A.summary;
  const caps = Object.entries(S.capabilities);
  const v = (S.metadata.video || {});
  return h("section", { class: "block limits", "data-testid": "limitations" }, h("h3", { text: "Limits of these measurements" }),
    h("ul", {}, fixed.map(t => h("li", { text: t })),
      v.hdr_transfer ? h("li", { text: "This file uses an HDR transfer. Colour values come from an SDR decode without tone mapping and are unverified." }) : null,
      S.low_margin_cuts.length ? h("li", { text: `${S.low_margin_cuts.length} cut(s) have a low detection margin and may be false or a strong in-shot change (dashed on the timeline).` }) : null,
      S.warnings.map(w => h("li", { class: "warn", text: `Decoder/analysis warning: ${w}` }))),
    h("div", { class: "cap-cols" },
      h("div", {}, h("p", { class: "label", text: "Measured" }), h("ul", { class: "small" }, caps.filter(([, s]) => !s.startsWith("not_measured")).map(([k, s]) => h("li", {}, h("strong", { text: k.replace(/_/g, " ") }), ` — ${s}`)))),
      h("div", {}, h("p", { class: "label", text: "Not measured" }), h("ul", { class: "small", "data-testid": "not-measured" }, caps.filter(([, s]) => s.startsWith("not_measured")).map(([k, s]) => h("li", {}, h("strong", { text: k.replace(/_/g, " ") }), ` — ${s.replace("not_measured", "not measured")}`))))),
    h("p", { class: "hint", text: `Analysis ${S.version} · job ${A.job_id} · parameters frozen in experiment 005 (calibrated on a synthetic development file).` }));
}

// ---------- Storage (W1c R6): visibility only; nothing is deleted ----------
async function storagePage() {
  const s = await api("GET", `/api/storage${state.ws ? "?workspace=" + state.ws : ""}`);
  const pct = s.quota_bytes ? Math.min(100, (s.usage.total / s.quota_bytes) * 100) : 0;
  const bar = h("div", { class: "quota", role: "img", "aria-label": `${pct.toFixed(1)} % of the quota used` }, h("span", { class: "q-orig" }), h("span", { class: "q-ana" }));
  bar.children[0].style.width = `${(s.usage.originals / s.quota_bytes) * 100}%`;
  bar.children[1].style.width = `${(s.usage.analysis / s.quota_bytes) * 100}%`;
  const kb = n => bytesText(n);
  render(pageHead("Workspace", "Storage", "What the reference library uses on this Mac. Counted from the database; the folders were measured once when the app started."),
    h("section", { class: "block", "data-testid": "storage" },
      h("div", { class: "stats" },
        h("div", { class: "stat" }, h("span", { class: "label", text: "Used of quota" }), h("span", { class: "stat-v", "data-testid": "storage-total", text: `${kb(s.usage.total)} of ${kb(s.quota_bytes)}` })),
        h("div", { class: "stat" }, h("span", { class: "label", text: "Original videos" }), h("span", { class: "stat-v", text: kb(s.usage.originals) })),
        h("div", { class: "stat" }, h("span", { class: "label", text: "Analysis outputs (frames, data)" }), h("span", { class: "stat-v", text: kb(s.usage.analysis) })),
        h("div", { class: "stat" }, h("span", { class: "label", text: "Free disk (reserve)" }), h("span", { class: "stat-v", text: `${kb(s.disk_free_bytes)} (${kb(s.disk_reserve_bytes)})` }))),
      bar, h("p", { class: "hint", text: `Dark: originals · light: analysis outputs. An upload or analysis that could exceed the quota or the free-disk reserve is refused before it starts (each analysis may write up to ${kb(s.max_job_output_bytes)}).` }),
      h("p", { class: "notice small", "data-testid": "no-delete", text: "Nothing is deleted automatically. Deleting references is not built yet; to free space, stop the app and remove folders yourself only after a backup." })),
    h("section", { class: "block" }, h("h2", { text: "By workspace" }),
      h("p", { class: "hint", text: "Project and reference detail is shown for the active workspace only; other workspaces show totals." }),
      s.brands.length ? s.brands.map(b => h("div", { class: "st-brand", "data-storage-ws": b.id }, h("h3", {}, b.name, h("span", { class: "meta", text: `  ${kb(b.original_bytes + b.analysis_bytes)}${b.id === state.ws ? " · active workspace" : ""}` })),
        b.projects.map(p => h("div", { class: "st-project" }, h("p", { class: "label", text: `${p.name} · ${kb(p.original_bytes)} originals · ${kb(p.analysis_bytes)} analysis` }),
          h("ul", { class: "list" }, p.assets.map(a => h("li", { "data-storage-asset": a.asset_id }, h("a", { href: `#/brand/${b.id}/project/${p.id}/asset/${a.asset_id}`, text: a.original_filename }),
            h("span", { class: "meta", text: `${kb(a.original_bytes)} original · ${kb(a.analysis_bytes)} analysis · ${a.completed_jobs} completed of ${a.jobs} job(s)` })))))))) : h("p", { class: "empty", text: "No references stored." })),
    h("section", { class: "block", "data-testid": "unaccounted" }, h("h2", { text: "On disk without a record" }),
      s.scan && s.scan.unaccounted_count ? [h("p", { text: `${s.scan.unaccounted_count} item(s), ${kb(s.scan.unaccounted_bytes)}, found at startup (${fmtDate(s.scan.scanned_at)}). They are left untouched.` }),
        h("ul", { class: "list small" }, s.scan.unaccounted.map(o => h("li", {}, h("span", { class: "mono", text: `${o.area}/${o.name}` }), h("span", { class: "meta", text: kb(o.bytes) }))))]
        : h("p", { class: "empty", text: `None found at startup${s.scan ? " (" + fmtDate(s.scan.scanned_at) + ")" : ""}.` })));
}
// W1c R4: an image that fails to load says so instead of showing a broken icon.
document.addEventListener("error", e => {
  const t = e.target;
  if (t instanceof HTMLImageElement && t.getAttribute("src") && !t.classList.contains("stage-img")) {
    t.replaceWith(h("span", { class: "img-failed", "data-testid": "img-failed", text: "Frame could not be loaded" }));
  }
}, true);

// ---------- Boot ----------
async function boot() {
  try {
    const s = await api("GET", "/api/session");
    state.csrf = s.csrf;
    state.runtime = s.ai_runtime;  // W1f: the actual runtime status, shown in the sidebar and on the partner page
    const side = document.querySelector("[data-testid=runtime-sidebar]");
    if (side) { side.textContent = s.ai_runtime.mode === "not_configured" ? "none authorised · no model connected · manual bridge available" : `${s.ai_runtime.label} · ${s.ai_runtime.eligibility.text}`; side.dataset.mode = s.ai_runtime.mode; }
    state.caps = (await api("GET", "/api/capabilities")).capabilities;
    await brands(true);
    const ws = await api("GET", "/api/workspace-state");
    state.routes = ws.last_routes || {}; state.maxWs = ws.max_workspaces || 200;
    // W4-A U1: a remembered route that names a project restores that workspace's active project (checked again on use)
    for (const [b, r] of Object.entries(state.routes)) { const m = r.match(/pr_[0-9a-f]{16}/); if (m) state.proj[b] = { id: m[0], name: "" }; }
    // W4-B P10a: the server-side active project wins (kept even when the last route named no project)
    for (const [b, pid] of Object.entries(ws.active_projects || {})) state.proj[b] = { id: pid, name: "" };
    state.ws = wsOf(ws.active) ? ws.active : (state.brands[0] ? state.brands[0].id : null);
    state.wsPrev = wsOf(ws.previous) ? ws.previous : null;
    if (state.ws && state.proj[state.ws] && !state.proj[state.ws].name) {  // W4-B P10a: name the restored project (one read)
      const pr = (await api("GET", `/api/brands/${state.ws}/projects`)).projects.find(x => x.id === state.proj[state.ws].id);
      if (pr) state.proj[state.ws].name = pr.name; else delete state.proj[state.ws];
    }
    // reopen where the founder left off: the last route of the last active workspace
    if (state.ws && ["", "#", "#/", "#/partner"].includes(location.hash) && state.routes[state.ws]) history.replaceState(null, "", state.routes[state.ws]);
  } catch (e) {
    if (e.status === 401) return sessionPage();
    return render(errorBox(e));
  }
  window.addEventListener("hashchange", route);
  // W1.5: an edit inside a form marks unsaved work; a workspace switch then asks first.
  document.getElementById("main").addEventListener("input", e => { if (e.target.closest("form")) state.formDirty = true; });
  route();
}
boot();
