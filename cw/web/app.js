// Content Warrior W1a frontend. Vanilla JS, no build step.
// Safety rule: data is written with textContent / DOM properties only, never parsed as HTML.
"use strict";

const state = { csrf: null, caps: [], brands: null };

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
function render(...nodes) { const m = main(); m.replaceChildren(...nodes); m.focus({ preventScroll: true }); window.scrollTo(0, 0); }
const HEX = /^#[0-9A-Fa-f]{6}$/;
function chip(hex) { const s = h("span"); if (HEX.test(hex)) s.style.backgroundColor = hex; return s; }
function fmtDate(iso) { if (!iso) return "—"; const d = new Date(iso); return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }); }
function textOr(s, empty) { return s && s.trim() ? h("div", { class: "prose", text: s }) : h("p", { class: "empty", text: empty || "Not recorded yet." }); }

// ---------- API ----------
class ApiError extends Error { constructor(status, msg) { super(msg); this.status = status; } }
async function api(method, path, body) {
  const opts = { method, credentials: "same-origin", headers: {} };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.headers["X-CW-CSRF"] = state.csrf || "";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  let data = null;
  try { data = await res.json(); } catch (_) { /* empty */ }
  if (!res.ok) throw new ApiError(res.status, (data && data.error) || res.statusText);
  return data;
}
async function brands(force) {
  if (force || !state.brands) state.brands = (await api("GET", "/api/brands")).brands;
  return state.brands;
}

// ---------- Navigation (rendered from the server's capability list) ----------
const ROUTE_OF = { partner: "#/partner", brands: "#/brands", projects: "#/projects",
  references: "#/references", consultation: "#/consultation", deliverables: "#/deliverables" };
const STATUS_TEXT = { available: "Available", partial: "Briefs only · AI unavailable", unavailable: "Not yet available" };
function renderNav(activeKey) {
  const nav = document.getElementById("nav");
  nav.replaceChildren(...state.caps.map(c => h("a", {
    href: ROUTE_OF[c.key], "data-cap": c.key, "data-status": c.status,
    class: [c.status === "unavailable" ? "unavailable" : "", c.key === "partner" ? "primary" : "",
      c.key === activeKey ? "active" : ""].join(" ").trim(),
    "aria-current": c.key === activeKey ? "page" : null,
    title: c.detail,
  }, h("span", { class: "nav-label", text: c.label }), h("span", { class: "nav-status", text: STATUS_TEXT[c.status] }))));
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
  [/^#\/(references|consultation|deliverables)$/, null, m => unavailablePage(m[1])],
];
async function route() {
  const hash = location.hash || "#/partner";
  for (const [rx, key, fn] of routes) {
    const m = hash.match(rx);
    if (m) {
      renderNav(key || m[1]);
      try { await fn(m); } catch (e) { if (e.status === 401) return sessionPage(); render(pageHead("Error", "Something went wrong"), errorBox(e)); }
      return;
    }
  }
  location.hash = "#/partner";
}

function sessionPage() {
  document.getElementById("nav").replaceChildren();
  render(pageHead("Session", "Open the launch link", "For your protection, this workspace only opens through the single-use link printed in the terminal when the app starts. Restart the app to get a new link."));
}

// ---------- Creative partner (primary workspace) ----------
async function partnerPage(m) {
  const params = new URLSearchParams(m[1] || "");
  const all = await brands(true);
  const head = pageHead("Primary workspace", "Creative partner",
    "Set the brand and project, then write or refine the project brief. Every saved brief is kept as a version.");
  const notice = h("div", { class: "notice", role: "note", "data-testid": "ai-unavailable" },
    h("p", {}, h("strong", { text: "Conversational AI is unavailable. " }),
      "No authorised AI runtime is configured, so this partner cannot reply, suggest or generate anything yet. Everything on this page is what you entered."));
  if (!all.length) {
    return render(head, notice, h("section", { class: "block" }, h("h2", { text: "Start with a brand" }),
      h("p", { class: "muted", text: "A brief belongs to a project, and a project belongs to a brand." }),
      h("a", { class: "button", href: "#/brands/new", text: "Create a brand" })));
  }
  const brandId = all.some(b => b.id === params.get("brand")) ? params.get("brand") : all[0].id;
  const [brand, projects] = await Promise.all([api("GET", `/api/brands/${brandId}`), api("GET", `/api/brands/${brandId}/projects`).then(r => r.projects)]);
  const projectId = projects.some(p => p.id === params.get("project")) ? params.get("project") : (projects[0] && projects[0].id);
  const go = (b, p) => { location.hash = `#/partner?brand=${b}${p ? `&project=${p}` : ""}`; };

  const brandSel = h("select", { id: "ctx-brand", onchange: e => go(e.target.value) },
    all.map(b => h("option", { value: b.id, selected: b.id === brandId, text: b.name })));
  const projSel = h("select", { id: "ctx-project", disabled: !projects.length, onchange: e => go(brandId, e.target.value) },
    projects.length ? projects.map(p => h("option", { value: p.id, selected: p.id === projectId, text: p.name })) : h("option", { text: "No projects yet" }));
  const selectors = h("div", { class: "selectors" },
    h("label", {}, h("span", { class: "label", text: "Brand" }), brandSel),
    h("label", {}, h("span", { class: "label", text: "Project" }), projSel));

  let left;
  if (!projectId) {
    left = h("section", { class: "block" }, h("h2", { text: "No project for this brand yet" }),
      h("a", { class: "button", href: `#/brand/${brandId}/projects/new`, text: "Create a project" }));
  } else {
    const project = projects.find(p => p.id === projectId);
    const briefs = (await api("GET", `/api/brands/${brandId}/projects/${projectId}/briefs`)).briefs;
    left = h("div", {}, briefForm(brandId, project, briefs), briefHistory(briefs));
  }
  const composer = h("div", { class: "composer", "aria-disabled": "true" },
    h("label", { class: "label", for: "partner-message", text: "Conversation" }),
    h("textarea", { id: "partner-message", disabled: true, placeholder: "Unavailable: no AI runtime is configured. Nothing typed here would be answered." }),
    h("div", { class: "actions" }, h("button", { type: "button", disabled: true, text: "Send" }),
      h("span", { class: "small muted", text: "Disabled until an AI runtime is authorised and verified." })));

  render(head, notice, selectors, h("div", { class: "grid-2" }, h("div", {}, left, composer), brandContext(brand, projects.find(p => p.id === projectId))));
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
  const form = h("form", { id: "brief-form", onsubmit: async e => {
    e.preventDefault();
    const body = {}; for (const k in inputs) body[k] = inputs[k].value;
    try {
      const saved = await api("POST", `/api/brands/${brandId}/projects/${project.id}/briefs`, body);
      location.hash = `#/partner?brand=${brandId}&project=${project.id}&saved=${saved.version}`;
    } catch (err) { status.replaceChildren(errorBox(err)); }
  } }, ...fields, status,
    h("div", { class: "actions" }, h("button", { type: "submit", text: briefs.length ? `Save as version ${briefs.length + 1}` : "Save brief" }),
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
async function brandsPage() {
  const [all, prefs] = await Promise.all([brands(true), api("GET", "/api/founder-preferences")]);
  const cards = all.length ? h("div", { class: "cards" }, all.map(b => h("a", { class: "card", href: `#/brand/${b.id}`, "data-brand": b.id },
    h("h2", { text: b.name }), h("p", { class: "muted small", text: b.description || "No description yet." }),
    h("div", { class: "strip" }, b.palette.length ? b.palette.map(p => chip(p.hex)) : chip("")),
    h("p", { class: "meta", text: `${b.project_count} project${b.project_count === 1 ? "" : "s"} · version ${b.version} · updated ${fmtDate(b.updated_at)}` }))))
    : h("p", { class: "empty", text: "No brands yet." });
  render(pageHead("Persistent knowledge", "Brand knowledge", "Each brand's identity is kept separately and never shared with another brand.",
    h("a", { class: "button", href: "#/brands/new", text: "New brand" })), cards, founderPrefs(prefs));
}
function founderPrefs(prefs) {
  const fields = [["working_style", "Working style"], ["taste_notes", "Taste notes"], ["review_preferences", "Review preferences"]];
  const inputs = {}; const status = h("div", { "aria-live": "polite" });
  const form = h("form", { onsubmit: async e => {
    e.preventDefault(); const body = {}; for (const k in inputs) body[k] = inputs[k].value;
    try { await api("PUT", "/api/founder-preferences", body); status.replaceChildren(h("div", { class: "ok", text: "Founder preferences saved." })); }
    catch (err) { status.replaceChildren(errorBox(err)); }
  } }, h("div", { class: "cols" }, fields.map(([k, label]) => {
    inputs[k] = h("textarea", { id: `pref-${k}`, value: prefs[k] || "" });
    return h("div", { class: "field" }, h("label", { class: "label", for: `pref-${k}`, text: label }), inputs[k]);
  })), status, h("div", { class: "actions" }, h("button", { type: "submit", class: "secondary", text: "Save founder preferences" })));
  return h("section", { class: "block", style: null }, h("p", { class: "kicker", text: "Yours, not a brand's" }), h("h2", { text: "Founder preferences" }),
    h("p", { class: "muted small", text: "How you like to work, across every brand. Stored apart from brand records and project direction." }), form);
}

async function brandPage(id) {
  const [b, decisions, projects, revisions] = await Promise.all([
    api("GET", `/api/brands/${id}`), api("GET", `/api/brands/${id}/decisions`).then(r => r.decisions),
    api("GET", `/api/brands/${id}/projects`).then(r => r.projects), api("GET", `/api/brands/${id}/revisions`).then(r => r.revisions)]);
  const sec = (title, ...body) => h("section", { class: "block" }, h("h3", { text: title }), ...body);
  render(
    pageHead("Brand knowledge · founder-entered", b.name, b.description || null,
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
    sec("Projects", projects.length ? h("ul", { class: "list" }, projects.map(p => h("li", {},
      h("a", { href: `#/brand/${b.id}/project/${p.id}`, text: p.name }), h("span", { class: "tag", text: p.status.replace("_", " ") })))) : h("p", { class: "empty", text: "No projects yet." }),
      h("div", { class: "actions" }, h("a", { class: "button secondary", href: `#/brand/${b.id}/projects/new`, text: "New project" }))),
    sec("Revision history", revisions.length ? h("ul", { class: "list" }, revisions.map(r => h("li", {},
      h("span", { text: `Version ${r.replaced_version} replaced: ${r.changed_fields.join(", ")}` }), h("span", { class: "meta", text: fmtDate(r.created_at) }))))
      : h("p", { class: "empty", text: "No edits since creation." }), h("p", { class: "hint", text: "Previous values of every edit are kept." })));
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
async function projectsPage() {
  const [all, bl] = await Promise.all([api("GET", "/api/projects").then(r => r.projects), brands(true)]);
  const groups = bl.map(b => h("section", { class: "block", "data-brand": b.id }, h("h2", {}, h("a", { href: `#/brand/${b.id}`, text: b.name })),
    (() => { const ps = all.filter(p => p.brand_id === b.id); return ps.length ? h("ul", { class: "list" }, ps.map(p => h("li", {},
      h("a", { href: `#/brand/${b.id}/project/${p.id}`, text: p.name }),
      h("span", { class: "meta" }, h("span", { class: "tag", text: p.status.replace("_", " ") }), ` brief ${p.brief_version ? "v" + p.brief_version : "not started"}`)))) : h("p", { class: "empty", text: "No projects." }); })(),
    h("div", { class: "actions" }, h("a", { class: "button secondary", href: `#/brand/${b.id}/projects/new`, text: `New project for ${b.name}` }))));
  render(pageHead("Work", "Projects", "Projects belong to exactly one brand. A project's creative direction stays with the project, never with the brand."),
    bl.length ? groups : h("p", { class: "empty" }, "Create a brand first. ", h("a", { href: "#/brands/new", text: "New brand" })));
}

async function projectPage(bid, pid) {
  const [b, p, briefs] = await Promise.all([api("GET", `/api/brands/${bid}`), api("GET", `/api/brands/${bid}/projects/${pid}`),
    api("GET", `/api/brands/${bid}/projects/${pid}/briefs`).then(r => r.briefs)]);
  const latest = briefs[0];
  render(pageHead(`Project · ${b.name}`, p.name, p.summary || null,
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
      const saved = pid ? await api("PUT", `/api/brands/${bid}/projects/${pid}`, body) : await api("POST", `/api/brands/${bid}/projects`, body);
      location.hash = `#/brand/${bid}/project/${saved.id}`;
    } catch (err) { status.replaceChildren(errorBox(err)); }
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

// ---------- Boot ----------
async function boot() {
  try {
    const s = await api("GET", "/api/session");
    state.csrf = s.csrf;
    state.caps = (await api("GET", "/api/capabilities")).capabilities;
  } catch (e) {
    if (e.status === 401) return sessionPage();
    return render(errorBox(e));
  }
  window.addEventListener("hashchange", route);
  route();
}
boot();
