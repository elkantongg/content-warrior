// Content Warrior W1c: interactive creative consultation. Vanilla JS, loaded after app.js (shares its
// helpers: h, api, render, pageHead, errorBox, FMT, evText, svg, assetBase, fmtDate, contextFor).
// Safety rule as in app.js: data is written with textContent / DOM properties only.
// Honesty rules: every value carries its provenance (founder / measurement / rule / built-in option);
// nothing is inferred from measurements; previews are stills built from choices, never edits.
"use strict";

const TRANSITION_TEXT = { hard_cut: "Hard cut", dissolve: "Dissolve", fade_black: "Fade through black", dip_white: "Dip to white", wipe: "Wipe", push: "Push" };
const LAYOUT_TEXT = { centre: "Centred", left: "Left column", right: "Right column", lower_third: "Lower third", top: "Top band" };
const PATTERN_TEXT = { steady: "Steady (equal lengths)", varied: "Varied (short–long–medium)", accelerating: "Accelerating (long → short)", decelerating: "Decelerating (short → long)" };
const KIND_TEXT = { note: "Note", keep: "Keep", avoid: "Avoid" };
const TABS = [["typography", "Typography"], ["colour", "Colour"], ["composition", "Composition"], ["rhythm", "Editing rhythm"],
  ["transitions", "Transitions"], ["atmosphere", "Atmosphere"], ["evidence", "Reference evidence"]];
// Fixed list of fonts that macOS ships. Each is shown only if this browser actually renders it
// (measured), and labelled "built-in option". Nothing is downloaded.
const FONT_CANDIDATES = ["Helvetica Neue", "Avenir Next", "Futura", "Gill Sans", "Optima", "Seravek", "Didot", "Bodoni 72",
  "Baskerville", "Big Caslon", "Iowan Old Style", "Hoefler Text", "Charter", "Georgia", "Palatino", "Times New Roman",
  "American Typewriter", "Rockwell", "Copperplate", "Menlo", "Arial", "Verdana", "Trebuchet MS"];
const consultMemory = {};  // per project: tab, selected reference and shot (in-page only)

// ---------- deterministic rules (also re-computed independently by the tests) ----------
function hexRgb(x) { return [1, 3, 5].map(i => parseInt(x.slice(i, i + 2), 16)); }
function relLum(x) { const [r, g, b] = hexRgb(x).map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; }
function contrast(a, b) { const [l1, l2] = [relLum(a), relLum(b)].sort((x, y) => y - x); return (l1 + 0.05) / (l2 + 0.05); }
function toLab(x) {
  const [r, g, b] = hexRgb(x).map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
  const X = (r * 0.4124564 + g * 0.3575761 + b * 0.1804375) / 0.95047, Y = r * 0.2126729 + g * 0.7151522 + b * 0.0721750,
    Z = (r * 0.0193339 + g * 0.1191920 + b * 0.9503041) / 1.08883;
  const f = t => t > 216 / 24389 ? Math.cbrt(t) : (24389 / 27 * t + 16) / 116;
  return [116 * f(Y) - 16, 500 * (f(X) - f(Y)), 200 * (f(Y) - f(Z))];
}
function deltaE2000(x1, x2) {  // CIEDE2000 (Sharma et al. 2005), kL = kC = kH = 1
  const [L1, a1, b1] = toLab(x1), [L2, a2, b2] = toLab(x2), rad = Math.PI / 180;
  const Cb = (Math.hypot(a1, b1) + Math.hypot(a2, b2)) / 2, G = 0.5 * (1 - Math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)));
  const a1p = (1 + G) * a1, a2p = (1 + G) * a2, C1p = Math.hypot(a1p, b1), C2p = Math.hypot(a2p, b2);
  const hp = (b, a) => { if (b === 0 && a === 0) return 0; const t = Math.atan2(b, a) / rad; return t >= 0 ? t : t + 360; };
  const h1p = hp(b1, a1p), h2p = hp(b2, a2p);
  let dhp = 0;
  if (C1p * C2p !== 0) { dhp = h2p - h1p; if (dhp > 180) dhp -= 360; else if (dhp < -180) dhp += 360; }
  const dLp = L2 - L1, dCp = C2p - C1p, dHp = 2 * Math.sqrt(C1p * C2p) * Math.sin(dhp * rad / 2);
  const Lbp = (L1 + L2) / 2, Cbp = (C1p + C2p) / 2;
  let hbp = h1p + h2p;
  if (C1p * C2p !== 0) hbp = Math.abs(h1p - h2p) > 180 ? (h1p + h2p < 360 ? (h1p + h2p + 360) / 2 : (h1p + h2p - 360) / 2) : (h1p + h2p) / 2;
  const T = 1 - 0.17 * Math.cos((hbp - 30) * rad) + 0.24 * Math.cos(2 * hbp * rad) + 0.32 * Math.cos((3 * hbp + 6) * rad) - 0.20 * Math.cos((4 * hbp - 63) * rad);
  const dTh = 30 * Math.exp(-(((hbp - 275) / 25) ** 2)), Rc = 2 * Math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7));
  const Sl = 1 + 0.015 * (Lbp - 50) ** 2 / Math.sqrt(20 + (Lbp - 50) ** 2), Sc = 1 + 0.045 * Cbp, Sh = 1 + 0.015 * Cbp * T;
  const Rt = -Math.sin(2 * dTh * rad) * Rc;
  return Math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh));
}
// Illustrative target sequence: n shots of the target median, shaped by the pattern, scaled to fill
// the reference's length. Deterministic; it is NOT an edit of any footage.
function targetSequence(median, pattern, total) {
  const n = Math.max(1, Math.min(400, Math.round(total / median)));
  const f = Array.from({ length: n }, (_, i) => pattern === "varied" ? [0.6, 1.4, 1.0][i % 3]
    : pattern === "accelerating" ? (n === 1 ? 1 : 1.5 - i / (n - 1)) : pattern === "decelerating" ? (n === 1 ? 1 : 0.5 + i / (n - 1)) : 1);
  const k = total / f.reduce((a, b) => a + b, 0);
  return f.map(x => x * k);
}
function median(xs) { const s = [...xs].sort((a, b) => a - b); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; }
const fontCache = {};
function fontInstalled(family) {  // measured: does this browser render the family differently from every generic?
  if (family in fontCache) return fontCache[family];
  const c = fontInstalled.ctx || (fontInstalled.ctx = document.createElement("canvas").getContext("2d"));
  const sample = "mmmmmmmmmmlliWWQ@#0123456789 Hamburgefontsiv";
  fontCache[family] = ["monospace", "serif", "sans-serif"].some(g => {
    c.font = `72px ${g}`; const w0 = c.measureText(sample).width;
    c.font = `72px "${family}", ${g}`; return c.measureText(sample).width !== w0;
  });
  return fontCache[family];
}

// ---------- small UI helpers ----------
function prov(kind, detail) {
  const text = { founder: "Founder", measurement: "Measurement", rule: "Rule", builtin: "Built-in option", brand: "Founder · brand record" }[kind];
  return h("span", { class: `prov prov-${kind}`, "data-prov": kind, title: detail || "", text: detail ? `${text} · ${detail}` : text });
}
function rangeInput(id, min, max, step, value, oninput) {
  const el = h("input", { type: "range", id, min, max, step });
  el.value = value; el.addEventListener("input", () => oninput(Number(el.value)));
  return el;
}
function seg(name, options, current, onpick, labels) {
  return h("div", { class: "seg", role: "group", "aria-label": name }, options.map(o => h("button", {
    type: "button", class: o === current ? "on" : "", "data-value": o, "aria-pressed": o === current ? "true" : "false",
    onclick: () => onpick(o), text: labels ? labels[o] : o })));
}
function sw(hex, attrs) { const s = h("span", { class: "sw", ...(attrs || {}) }); s.style.backgroundColor = hex; return s; }
function evLink(b, p, link, text) {
  return h("a", { class: "evlink mono", href: `#/brand/${b}/project/${p}/asset/${link.asset_id}`, "data-link-asset": link.asset_id,
    "data-link-job": link.job_id, "data-link-ref": link.ref, title: `Evidence ${link.ref} · job ${link.job_id}`, text: text || link.ref });
}
function clone(x) { return JSON.parse(JSON.stringify(x)); }
function dialog(title, body, confirmText, onConfirm, canConfirm) {  // canConfirm: whether Confirm may be enabled again after a failure (default: yes)
  const status = h("div", { "aria-live": "polite" });
  const ok = h("button", { type: "button", id: "dialog-confirm", text: confirmText });
  const dlg = h("dialog", { class: "cw-dialog", "data-testid": "dialog" }, h("h3", { text: title }), body, status,
    h("div", { class: "actions" }, ok, h("button", { type: "button", class: "secondary", id: "dialog-cancel", text: "Cancel", onclick: () => dlg.close() })));
  ok.addEventListener("click", async () => {
    ok.disabled = true;
    try { await onConfirm(); dlg.close(); } catch (e) { ok.disabled = canConfirm ? !canConfirm() : false; status.replaceChildren(errorBox(e)); }
  });
  dlg.addEventListener("close", () => dlg.remove());
  document.body.append(dlg); dlg.showModal();
  return { dlg, ok };
}

// F4-D.4 I1-I4: every approval opens its read-only preview first. Confirm stays disabled until the preview has loaded and is bound to that preview's
// fingerprint; if what the approval affects changed meanwhile, the server refuses (409), a fresh preview is shown and needs a fresh confirmation.
function approvalView(pv) {
  const li = x => h("li", { class: "small mono", text: Object.entries(x).filter(([k]) => k !== "state_changes").map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join(" · ") });
  const lists = Object.entries(pv.impact).filter(([, x]) => x && typeof x === "object" && "total" in x).map(([k, x]) =>
    h("div", { "data-impact": k }, h("p", { class: "small", text: `${k.replace(/_/g, " ")}: ${x.total}${"state_changes_total" in x ? ` (${x.state_changes_total} change standing)` : ""}${x.total > x.shown.length ? `, first ${x.shown.length} shown` : ""}` }),
      x.shown.length ? h("ul", {}, x.shown.map(li)) : null));
  const d = pv.differences || {};
  return h("div", {},
    h("p", { "data-approval-artifact": pv.artifact.address, text: `Approving exactly ${pv.artifact.address} (revision ${pv.artifact.revision}).` }),
    h("p", { "data-approval-approved-now": pv.approved_now ? pv.approved_now.address : "", class: "small", text: pv.approved_now ? `Approved now: ${pv.approved_now.address} — ${pv.approved_now.after}.` : "Nothing is approved now." }),
    h("details", { "data-approval-differences": "" }, h("summary", { text: "Differences from what is approved now" }), h("pre", { class: "small", text: JSON.stringify(d, null, 1) })),
    (() => {  // F4-D.4 I3a: today's permissions of the pictures and references this artifact uses (bound by the fingerprint)
      const pm = pv.permissions_now || { pictures: {}, references: {} };
      const all = [...Object.values(pm.pictures), ...Object.values(pm.references)], off = all.filter(x => !x.available);
      return h("p", { class: "small", "data-approval-permissions": `${all.length}/${off.length}`, text: all.length ? `Pictures and references used: ${all.length}; unavailable now: ${off.length}` +
        (off.length ? ` (${off.map(x => `${x.id || x.key}: ${x.unavailable_reason}`).join("; ")})` : "") + "." : "Uses no pictures or references." });
    })(),
    pv.blockers.length ? h("div", { class: "error", "data-approval-blockers": pv.blockers.length }, pv.blockers.map(x => h("p", { text: x.message }))) : null,
    h("div", { "data-approval-impact": "" }, h("p", { class: "small", text: "Dependents (listed, never edited; nothing downstream is approved):" }), ...lists),
    h("p", { class: "small muted", text: pv.note }));
}
function approvalDialog(title, previewUrl, approve, extra) {
  const box = h("div", { "data-testid": "approval-preview" }, h("p", { class: "small muted", text: "Loading what this approval affects…" }));
  const S = { fp: null, can: false };
  // F4-D.4 amendment 3: Confirm is enabled only for a loaded, approvable, fingerprinted preview, never by the generic error path. Any 409 refusal
  // loads a fresh preview that needs a fresh click; a refresh that fails or is blocked leaves Confirm disabled. Nothing is retried.
  const ready = () => !!S.fp && S.can && box.dataset.state === "ready";
  const D = dialog(title, h("div", {}, box, extra || null), "Approve", async () => {
    if (!ready()) throw new Error("The preview has not loaded or cannot be approved; nothing was approved.");
    try { await approve(S.fp); }
    catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        const fresh = await refresh();
        throw new Error(`${e.message} ${fresh ? "A new preview is shown; confirm it to approve." : "The new preview could not be loaded; nothing was approved. Close this and open the approval again."}`);
      }
      throw e;
    }
  }, ready);
  D.ok.disabled = true;
  const load = async () => {
    S.fp = null; S.can = false; D.ok.disabled = true; box.dataset.state = "loading";
    const pv = await api("GET", previewUrl);
    if (!D.dlg.isConnected) return;
    box.replaceChildren(approvalView(pv)); box.dataset.fingerprint = pv.fingerprint; box.dataset.state = "ready";
    S.fp = pv.fingerprint; S.can = pv.can_approve; D.ok.disabled = !pv.can_approve;
  };
  const refresh = () => load().then(() => true, e => { if (D.dlg.isConnected) { box.dataset.state = "failed"; box.replaceChildren(errorBox(e)); } return false; });
  refresh();
  return D;
}

// ---------- page ----------
async function consultPage(m) {
  const params = new URLSearchParams(m[1] || "");
  const ctx = await contextFor(params);
  const head = pageHead("Creative consultation", "Creative direction",
    "Choose typography, colour, composition, rhythm, transitions and atmosphere for this project, and see each choice in a live preview, beside the measured evidence from your references.");
  if (!ctx.all.length) return noWorkspace(head);
  const { all, brandId: b, projects, projectId: p } = ctx;
  const go = (bb, pp) => { location.hash = `#/consult?brand=${bb}${pp ? `&project=${pp}` : ""}`; };
  const selectors = h("div", { class: "selectors" },
    h("div", {}, h("span", { class: "label", text: "Workspace" }), wsChip()),
    h("label", {}, h("span", { class: "label", text: "Project" }), h("select", { id: "cs-project", disabled: !projects.length, onchange: e => go(b, e.target.value) },
      projects.length ? projects.map(x => h("option", { value: x.id, selected: x.id === p, text: x.name })) : h("option", { text: "No projects yet" }))));
  if (!p) return render(head, selectors, h("section", { class: "block" }, h("h2", { text: "No project in this workspace yet" }),
    h("a", { class: "button", href: `#/brand/${b}/projects/new`, text: "Create a project" })));
  const [data, planning] = await Promise.all([api("GET", `/api/brands/${b}/projects/${p}/consultation`), api("GET", `/api/brands/${b}/projects/${p}/planning`)]);
  const C = new Consult(b, p, data);
  if (C.dir) C.links = await new MoodLinks(b, p, {}).load();
  state.guards.push(() => C.dirty);  // W1.5: unsaved consultation edits block a silent workspace switch
  render(head, selectors, flowStrip(b, p, data, "consult", planning.plans), C.root);
  C.mount();
}

function flowStrip(b, p, data, here, plans) {
  const draft = data.directions.find(d => d.status === "draft"), appr = data.directions.find(d => d.status === "approved");
  const measured = data.references.filter(r => r.job_id).length;
  const steps = [
    ["brief", "Project brief", data.brief ? `Version ${data.brief.version} saved` : "Not written yet", `#/partner?brand=${b}&project=${p}`],
    ["refs", "Reference analysis", data.references.length ? `${measured} of ${data.references.length} measured` : "No references yet", `#/references?brand=${b}&project=${p}`],
    ["consult", "Visual consultation", draft ? `Draft ${draft.number} · revision ${draft.revision}` : "No open draft", `#/consult?brand=${b}&project=${p}`],
    ["approved", "Approved direction", appr ? `Direction ${appr.number} · ${fmtDate(appr.approved_at)}` : "None approved yet", `#/consult?brand=${b}&project=${p}`],
  ];
  const pd = (plans || []).find(x => x.status === "draft"), pa = (plans || []).find(x => x.status === "approved");  // W1d
  steps.push(["plan", "Production plan", pa ? `Plan ${pa.number} approved${pa.outdated.length ? " · potentially outdated" : ""}${pd ? ` · draft ${pd.number} open` : ""}`
    : pd ? `Draft plan ${pd.number} · revision ${pd.revision}` : "No plan yet", `#/plan?brand=${b}&project=${p}`]);
  // W1f-A (D1): status of independent areas, not a numbered sequence. Any area can be opened, skipped or revisited.
  return h("ul", { class: "flow", "data-testid": "flow", "aria-label": "Project status — any order, every area optional" }, steps.map(([k, label, st, href]) => {
    const done = (k === "brief" && data.brief) || (k === "refs" && measured) || ((k === "approved" || k === "consult") && appr) || (k === "plan" && pa);
    return h("li", { class: [k === here ? "here" : "", done ? "done" : ""].join(" ").trim() },
      h("a", { href, "data-step": k }, h("span", { class: "flow-n", "aria-hidden": "true", text: done ? "✓" : "" }), h("span", { class: "flow-label", text: label }), h("span", { class: "flow-state", text: st })));
  }));
}

class Consult {
  constructor(b, p, data) {
    this.b = b; this.p = p; this.data = data;
    this.brand = data.brand;
    this.draft = data.directions.find(d => d.status === "draft") || null;
    this.approved = data.directions.find(d => d.status === "approved") || null;
    this.dir = this.draft || this.approved;
    this.editable = !!this.draft;
    this.work = this.dir ? clone(this.dir.choices) : null;
    this.note = this.dir ? this.dir.note : "";
    this.extra = this.dir ? clone(this.dir.evidence_links) : [];
    this.dirty = false;
    this.mem = consultMemory[p] || (consultMemory[p] = { tab: "typography", asset: null, shot: 0 });
    this.refs = data.references.filter(r => r.job_id);
    if (!this.refs.some(r => r.asset_id === this.mem.asset)) this.mem.asset = this.refs[0] ? this.refs[0].asset_id : null;
    this.views = {};  // asset_id -> GET asset view (evidence), loaded on demand
    this.painters = [];
    this.root = h("div", { class: "consult" });
  }
  async view(assetId) {
    if (!assetId) return null;
    if (!this.views[assetId]) this.views[assetId] = await api("GET", assetBase(this.b, this.p, assetId));
    return this.views[assetId];
  }
  refData(v) {  // evidence of a completed analysis, indexed
    if (!v || !v.analysis) return null;
    const ev = v.analysis.evidence, by = t => ev.filter(e => e.type === t);
    const frames = Object.fromEntries(by("frame_image").map(e => [e.value.frame, e]));
    return { v, job: v.analysis.job_id, shots: by("shot"), pacing: by("pacing")[0], cuts: by("hard_cut"), gradual: by("gradual_transition"),
      frames, frameOf: s => frames[s.value.representative_frame], url: name => `${assetBase(this.b, this.p, v.asset.id)}/jobs/${v.analysis.job_id}/frames/${name}` };
  }
  frameLink(R, s) { const fi = R.frameOf(s); return fi ? { asset_id: R.v.asset.id, job_id: R.job, ref: fi.ref } : null; }
  async frameUrlFor(link) {  // a stored frame link -> image URL (loads that reference's evidence if needed)
    if (!link) return null;
    try {
      const R = this.refData(await this.view(link.asset_id));
      const fi = R && R.job === link.job_id ? Object.values(R.frames).find(e => e.ref === link.ref) : null;
      return fi ? R.url(fi.value.jpg) : null;
    } catch (_) { return null; }
  }

  async mount() {
    if (!this.dir) return this.root.replaceChildren(this.startPanel());
    this.status = h("div", { class: "cs-status", "data-testid": "direction-status" });
    this.stage = new Stage(this);
    this.panel = h("div", { class: "cs-panel", "data-testid": "panel" });
    this.tabs = h("div", { class: "cs-tabs", role: "tablist" }, TABS.map(([k, label]) => h("button", { type: "button", role: "tab", "data-tab": k, text: label, onclick: () => this.showTab(k) })));
    const left = h("div", { class: "cs-left" }, this.stage.el);
    const links = this.links;  // F4-C.3: moodboards that inform this direction, read before the page is drawn
    const before = this.draft && this.approved && this.approved.id !== this.draft.id ? this.approved : null;
    this.boards = links.links.length || links.boards.length ? h("section", { class: "ml-block", "data-testid": "direction-moodboards" }, h("span", { class: "label", text: "Moodboards for this direction" }), before ? links.carry(before, this.draft) : null, links.box("direction", this.dir.id)) : null;
    this.root.replaceChildren(this.status, this.boards || "", mlDirHistory(this.b, this.p, this.dir), h("div", { class: "cs-grid" }, left, h("div", { class: "cs-right" }, this.tabs, this.panel)));
    this.paintStatus();
    this.stage.paint();
    await this.showTab(this.mem.tab);
  }
  startPanel() {
    const st = h("div", { "aria-live": "polite" });
    const t = this.brand.typography, pal = this.brand.palette, br = this.data.brief;
    return h("section", { class: "block start", "data-testid": "start-direction" },
      h("h2", { text: "No creative direction for this project yet" }),
      h("p", { class: "lede", text: "A draft starts from what you have already recorded. Nothing is suggested or generated." }),
      h("ul", { class: "small" },
        h("li", { text: `Typography: ${t.length ? t.map(x => `${x.role}: ${x.family}`).join(" · ") : "none recorded, so Georgia is used as a starting value"} (brand record)` }),
        h("li", {}, `Colours: ${pal.length ? "background, text and accent picked from your palette by the role names you gave them" : "none recorded; neutral starting values"} `, pal.length ? h("span", { class: "strip inline" }, pal.map(x => chip(x.hex))) : null),
        h("li", { text: `Headline and supporting text: ${br ? "the key message and objective of brief version " + br.version : "the project name and summary"}` })),
      h("div", { class: "actions" }, h("button", { type: "button", id: "start-draft", text: "Start a draft from brand records", onclick: async e => {
        e.target.disabled = true;
        try { await api("POST", `/api/brands/${this.b}/projects/${this.p}/consultation/directions`, { from: "brand_records" }); route(); }
        catch (err) { e.target.disabled = false; st.replaceChildren(errorBox(err)); }
      } })), st);
  }
  change(mutator) {
    if (!this.editable) return;
    mutator(this.work); this.dirty = true; this.paint();
  }
  paint() { this.stage.paint(); this.paintStatus(); this.painters.forEach(f => f()); }
  paintStatus() {
    const d = this.dir, st = this.status;
    const msg = h("div", { "aria-live": "polite", class: "cs-msg" });
    const saveBtn = h("button", { type: "button", id: "save-draft", disabled: !this.dirty, text: "Save draft", onclick: () => this.save(msg) });
    const left = h("div", { class: "cs-status-text" },
      h("span", { class: "kicker", text: d.status === "draft" ? "Working draft" : "In force" }),
      h("strong", { text: `Direction ${d.number}` }), " ",
      h("span", { class: `tag ${d.status}`, "data-dir-status": d.status, text: d.status }), " ",
      h("span", { class: "small muted", "data-testid": "revision", text: d.status === "draft" ? `revision ${d.revision} · saved ${fmtDate(d.updated_at)}` : `approved ${fmtDate(d.approved_at)}` }),
      this.dirty ? h("span", { class: "unsaved", "data-testid": "unsaved", text: " · unsaved changes" }) : null,
      this.draft && this.approved ? h("span", { class: "small muted", text: ` · Direction ${this.approved.number} stays approved until this draft is approved` }) : null);
    const acts = this.editable ? [saveBtn,
      h("button", { type: "button", id: "approve-direction", class: "secondary", disabled: this.dirty, title: this.dirty ? "Save your changes first" : "", text: "Approve…", onclick: () => this.approveDialog() }),
      h("button", { type: "button", id: "discard-draft", class: "link", text: "Discard draft", onclick: () => this.discardDialog() })]
      : [h("button", { type: "button", id: "new-draft", text: "Start a new draft from this direction", onclick: async () => {
          try { await api("POST", `/api/brands/${this.b}/projects/${this.p}/consultation/directions`, { from: "approved" }); route(); } catch (e) { msg.replaceChildren(errorBox(e)); }
        } }),
        h("button", { type: "button", id: "promote", class: "secondary", text: "Promote to brand…", onclick: () => this.promoteDialog() })];
    st.replaceChildren(left, h("div", { class: "actions" }, ...acts,
      h("button", { type: "button", class: "link", id: "show-history", text: "History", onclick: () => this.historyDialog() }),
      versionsButton("direction", this.b, this.p, null, "creative directions")), msg);
    if (this.host) this.host.dirtied();  // F4-D.3: the conversation editor's head shows the same state
  }
  async save(msg) {
    const btn = document.getElementById("save-draft"); if (btn) btn.disabled = true;
    try {
      const d = await api("PUT", `/api/brands/${this.b}/projects/${this.p}/consultation/directions/${this.dir.id}`,
        { revision: this.dir.revision, choices: this.work, note: this.note, evidence_links: this.extra, made_in: "page" });  // F4-D.3
      this.dir = this.draft = d; this.work = clone(d.choices); this.extra = clone(d.evidence_links); this.dirty = false;
      this.paint(); this.status.querySelector(".cs-msg").replaceChildren(h("div", { class: "ok", "data-testid": "saved", text: `Saved as revision ${d.revision}.` }));
    } catch (e) {  // keep the founder's edits on the page; say why it failed
      if (btn) btn.disabled = false;
      msg.replaceChildren(errorBox(e.status === 409 ? new Error(`Not saved: ${e.message}. Your edits are still on this page.`) : new Error(`Not saved: ${e.message}. Your edits are still on this page.`)));
    }
  }
  approveDialog() {  // F4-D.4 I4: through the approval preview
    const url = `/api/brands/${this.b}/projects/${this.p}/consultation/directions/${this.dir.id}`;
    approvalDialog(`Approve direction ${this.dir.number}?`, `${url}/approval-preview?revision=${this.dir.revision}`, async fp => {
      await api("POST", `${url}/approve`, { revision: this.dir.revision, impact_fingerprint: fp });
      route();
    }, h("div", {}, h("p", { class: "small", text: "It becomes this project's approved creative direction and is locked. Later changes need a new draft, which supersedes it only when you approve that draft." }),
      h("p", { class: "small muted", text: "Approving does not change the brand record. Promotion to brand knowledge is a separate step." })));
  }

  discardDialog() {
    dialog(`Discard draft ${this.dir.number}?`, h("p", { text: "The draft is closed and kept in history. Nothing else changes." }), "Discard draft", async () => {
      await api("POST", `/api/brands/${this.b}/projects/${this.p}/consultation/directions/${this.dir.id}/discard`, { revision: this.dir.revision });
      route();
    });
  }
  async historyDialog() {
    const all = this.data.directions;
    const body = h("div", { class: "history" });
    for (const d of all) {
      const revs = (await api("GET", `/api/brands/${this.b}/projects/${this.p}/consultation/directions/${d.id}/revisions`)).revisions;
      body.append(h("section", { class: "block" }, h("h3", {}, `Direction ${d.number} `, h("span", { class: `tag ${d.status}`, text: d.status })),
        h("ul", { class: "list" }, revs.map(r => h("li", {}, h("span", {}, h("strong", { text: r.action }), ` · revision ${r.revision}${r.detail ? " · " + r.detail : ""}`),
          h("span", { class: "meta", text: fmtDate(r.created_at) }))))));
    }
    const dlg = h("dialog", { class: "cw-dialog wide", "data-testid": "history" }, h("h3", { text: "Direction history" }),
      h("p", { class: "small muted", text: "Every save, approval, supersession and promotion is kept and cannot be edited." }), body,
      h("form", { method: "dialog" }, h("button", { type: "submit", text: "Close" })));
    dlg.addEventListener("close", () => dlg.remove()); document.body.append(dlg); dlg.showModal();
  }
  promoteDialog() {
    const d = this.dir, ch = d.choices, brand = this.brand;
    let item = "typography";
    const confirmBox = h("input", { type: "checkbox", id: "promote-confirm" });
    const preview = h("div", { class: "promote-preview" });
    const show = () => {
      const t = ch.typography;
      preview.replaceChildren(item === "typography" ? h("dl", { class: "kv" },
        h("dt", { text: "Now" }), h("dd", { text: brand.typography.map(x => `${x.role}: ${x.family}`).join(" · ") || "none" }),
        h("dt", { text: "After" }), h("dd", { text: `Headline: ${t.headline.family} · Body: ${t.body.family}` }))
        : item === "palette" ? h("div", {}, h("p", { class: "small", text: "Adds the direction's background, text and accent colours to the brand palette (colours already in it are skipped)." }),
          h("div", { class: "strip" }, ["background", "text", "accent"].map(r => chip(ch.colour[r]))))
          : h("p", { class: "small", text: "Appends one line summarising this direction's rhythm, transitions, composition and atmosphere words to the brand's creative preferences." }));
    };
    const picker = h("div", { class: "seg" }, [["typography", "Typography"], ["palette", "Colours"], ["preference_note", "Rhythm & style note"]].map(([k, label]) =>
      h("button", { type: "button", "data-item": k, text: label, onclick: e => { item = k; picker.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === e.target)); show(); } })));
    picker.firstChild.classList.add("on"); show();
    const { ok } = dialog("Promote to permanent brand knowledge", h("div", {},
      h("p", { text: `This changes the brand record of ${brand.name}, not only this project. The previous value is kept in the brand's revision history, and a brand decision records where it came from.` }),
      picker, preview, h("label", { class: "small auth" }, confirmBox, " I approve changing the permanent brand record.")),
      "Promote to brand", async () => {
        if (!confirmBox.checked) throw new Error("Tick the approval box first. Nothing was changed.");
        await api("POST", `/api/brands/${this.b}/projects/${this.p}/consultation/promote`, { direction_id: d.id, item, brand_version: brand.version, confirm: "promote-to-brand" });
        route();
      });
    ok.id = "promote-submit";
  }

  async showTab(k) {
    this.mem.tab = k; this.painters = [];
    this.tabs.querySelectorAll("[data-tab]").forEach(t => { const on = t.dataset.tab === k; t.classList.toggle("on", on); t.setAttribute("aria-selected", on ? "true" : "false"); });
    const fn = { typography: () => this.typographyPanel(), colour: () => this.colourPanel(), composition: () => this.compositionPanel(),
      rhythm: () => this.rhythmPanel(), transitions: () => this.transitionsPanel(), atmosphere: () => this.atmospherePanel(), evidence: () => this.evidencePanel() }[k];
    const nav = state.nav;
    let content;
    try { content = await fn(); } catch (e) { if (nav !== state.nav) return; content = errorBox(e); }
    if (nav !== state.nav || this.mem.tab !== k) return;
    this.panel.replaceChildren(content);
    if (!this.editable) this.panel.querySelectorAll("input, select, textarea, .seg button, .pick").forEach(x => { if (!x.classList.contains("view-only-ok")) x.disabled = true; });
    if (!this.editable) this.panel.prepend(h("p", { class: "notice small", text: "Approved directions are locked. Start a new draft to change anything; it supersedes this one only when you approve it." }));
    this.painters.forEach(f => f());
  }
  async currentRef() { return this.refData(await this.view(this.mem.asset)); }
  refPicker(onchange) {
    if (!this.refs.length) return h("p", { class: "empty", text: "No measured reference in this project yet. Add one under References; measured colours, frames and pacing then appear here." });
    return h("label", { class: "ref-pick" }, h("span", { class: "label", text: "Reference" }),
      h("select", { id: "cs-ref", class: "view-only-ok", onchange: e => { this.mem.asset = e.target.value; this.mem.shot = 0; onchange ? onchange() : this.showTab(this.mem.tab); } },
        this.refs.map(r => h("option", { value: r.asset_id, selected: r.asset_id === this.mem.asset, text: r.original_filename }))));
  }

  // ----- Typography
  typographyPanel() {
    const t = this.work.typography;
    const brandFams = this.brand.typography.map(x => x.family);
    const fams = [...new Set([...brandFams, ...FONT_CANDIDATES])];
    const famSelect = (role) => {
      const s = t[role];
      const sel = h("select", { id: `ty-${role}-family`, onchange: e => this.change(w => { w.typography[role].family = e.target.value; w.typography[role].source = brandFams.includes(e.target.value) ? "brand" : "founder"; }) },
        h("optgroup", { label: "Brand typography (founder records)" }, brandFams.map(f => h("option", { value: f, selected: f === s.family, text: `${f}${fontInstalled(f) ? "" : " — not installed"}` }))),
        h("optgroup", { label: "Installed on this Mac (built-in options, detected)" }, FONT_CANDIDATES.filter(f => !brandFams.includes(f) && fontInstalled(f)).map(f => h("option", { value: f, selected: f === s.family, text: f }))));
      if (!fams.includes(s.family)) sel.prepend(h("option", { value: s.family, selected: true, text: `${s.family}${fontInstalled(s.family) ? "" : " — not installed"}` }));
      return sel;
    };
    const styleControls = (role, label) => {
      const s = t[role], out = h("output", { class: "small mono" });
      const read = () => { const x = this.work.typography[role]; out.textContent = `${x.weight} · ${x.size_px}px · ${x.tracking_em.toFixed(2)}em · ${x.leading.toFixed(2)}`; };
      this.painters.push(read);
      return h("fieldset", { class: "ty-role" }, h("legend", { text: label }),
        h("label", { class: "field" }, h("span", { class: "label", text: "Family" }), famSelect(role)),
        h("div", { class: "ty-grid" },
          h("label", {}, h("span", { class: "label", text: "Weight" }), h("select", { id: `ty-${role}-weight`, onchange: e => this.change(w => { w.typography[role].weight = Number(e.target.value); }) },
            [100, 200, 300, 400, 500, 600, 700, 800, 900].map(x => h("option", { value: x, selected: x === s.weight, text: String(x) })))),
          h("label", {}, h("span", { class: "label", text: "Size (px at 1280 wide)" }), rangeInput(`ty-${role}-size`, 8, 200, 1, s.size_px, val => this.change(w => { w.typography[role].size_px = val; }))),
          h("label", {}, h("span", { class: "label", text: "Tracking (em)" }), rangeInput(`ty-${role}-tracking`, -0.1, 0.5, 0.01, s.tracking_em, val => this.change(w => { w.typography[role].tracking_em = val; }))),
          h("label", {}, h("span", { class: "label", text: "Leading" }), rangeInput(`ty-${role}-leading`, 0.8, 2.5, 0.05, s.leading, val => this.change(w => { w.typography[role].leading = val; }))),
          h("label", {}, h("span", { class: "label", text: "Case" }), seg("Case", ["none", "upper", "lower"], s.case, val => { this.change(w => { w.typography[role].case = val; }); this.showTab("typography"); }, { none: "As typed", upper: "UPPER", lower: "lower" }))),
        out);
    };
    // Visual hierarchy: the same choices at four levels of a layout.
    const scale = h("div", { class: "hier", "data-testid": "hierarchy" });
    const weights = h("div", { class: "weights" });
    this.painters.push(() => {
      const w = this.work.typography, c = this.work.colour;
      const lvl = (txt, st, px, cls) => { const e = h("div", { class: cls, text: txt }); applyType(e, st, px); return e; };
      scale.style.backgroundColor = c.background; scale.style.color = c.text;
      scale.replaceChildren(lvl(w.headline_text || "Headline", w.headline, w.headline.size_px * 0.6, "h-1"),
        lvl("Subheading in the headline face", { ...w.headline, size_px: 0 }, Math.max(14, w.headline.size_px * 0.32), "h-2"),
        lvl(w.body_text || "Supporting text", w.body, w.body.size_px, "h-3"),
        lvl("Caption · credit · date", { ...w.body, weight: Math.max(100, w.body.weight - 100) }, Math.max(10, w.body.size_px * 0.72), "h-4"));
      weights.replaceChildren(...[300, 400, 600, 800].map(x => { const e = h("span", { text: `${x} Aa` }); applyType(e, { ...w.headline, weight: x, case: "none", tracking_em: 0 }, 22); return e; }));
    });
    return h("div", {},
      h("div", { class: "panel-head" }, h("h2", { text: "Typography" }), prov("founder")),
      h("p", { class: "hint", text: "Fonts are rendered by this browser from what is installed on this Mac; nothing is downloaded. A family that is not installed is marked, and the preview states its fallback." }),
      h("label", { class: "field" }, h("span", { class: "label", text: "Headline text" }), h("input", { type: "text", id: "ty-headline-text", maxlength: 140, value: t.headline_text, oninput: e => this.change(w => { w.typography.headline_text = e.target.value; }) })),
      h("label", { class: "field" }, h("span", { class: "label", text: "Supporting text" }), h("textarea", { id: "ty-body-text", maxlength: 500, value: t.body_text, oninput: e => this.change(w => { w.typography.body_text = e.target.value; }) })),
      styleControls("headline", "Headline"), styleControls("body", "Supporting text"),
      h("h3", { text: "Hierarchy" }), h("p", { class: "hint", text: "Your two faces at headline, subheading, body and caption sizes, on your background and text colours." }), scale,
      h("p", { class: "label", text: "Headline face across weights (the browser synthesises weights a family does not have)" }), weights);
  }

  // ----- Colour
  async colourPanel() {
    const R = await this.currentRef();
    let role = this.mem.colourRole || "background";
    const roles = h("div", { class: "roles", "data-testid": "colour-roles" });
    const paintRoles = () => {
      const c = this.work.colour;
      roles.replaceChildren(...["background", "text", "accent"].map(r => h("button", { type: "button", class: `role ${r === role ? "on" : ""}`, "data-role": r, onclick: () => { role = this.mem.colourRole = r; paintRoles(); } },
        sw(c[r]), h("span", { class: "role-name", text: r }), h("span", { class: "mono small", text: c[r] }), h("span", { class: "small muted", text: c.sources[r].label }))));
    };
    this.painters.push(paintRoles);
    const assign = (hex, source) => this.change(w => { w.colour[role] = hex; w.colour.sources[role] = source; });
    const brandSw = this.brand.palette.map(x => h("button", { type: "button", class: "pick", "data-hex": x.hex, "data-source": "brand", title: `${x.name}${x.role ? " · " + x.role : ""}`,
      onclick: () => assign(x.hex, { kind: "brand", label: `${x.name} (brand palette)`, link: null }) }, sw(x.hex), h("span", { class: "small", text: x.name }), h("span", { class: "mono small muted", text: x.hex })));
    const refSw = R ? R.shots.map((s, i) => {
      const hex = FMT.hex(s.value.mean_rgb);
      return h("button", { type: "button", class: "pick", "data-hex": hex, "data-source": "reference", onclick: () => assign(hex, { kind: "reference", label: `Shot ${i + 1} mean colour (measured)`, link: { asset_id: R.v.asset.id, job_id: R.job, ref: s.ref } }) },
        sw(hex), h("span", { class: "small", text: `Shot ${i + 1}` }), evText("span", s, "value.mean_rgb", "hex", { class: "mono small", "data-job": R.job }));
    }) : [];
    // Founder alternative palettes
    const alts = h("div", { class: "alts" });
    const paintAlts = () => alts.replaceChildren(...this.work.colour.alternatives.map((a, ai) => h("div", { class: "alt" },
      h("div", { class: "alt-head" }, h("strong", { text: a.name }), prov("founder"),
        this.editable ? h("button", { type: "button", class: "link", text: "Remove", onclick: () => { this.change(w => { w.colour.alternatives.splice(ai, 1); }); paintAlts(); } }) : null),
      h("div", { class: "pick-row" }, a.colours.map(hex => h("button", { type: "button", class: "pick", "data-hex": hex, "data-source": "alternative",
        onclick: () => assign(hex, { kind: "alternative", label: `${a.name} (your alternative palette)`, link: null }) }, sw(hex), h("span", { class: "mono small", text: hex })))))));
    paintAlts();
    const newName = h("input", { type: "text", id: "alt-name", maxlength: 60, placeholder: "Palette name" });
    const newCols = h("div", { class: "pick-row", id: "alt-colours" });
    const picker = h("input", { type: "color", id: "alt-picker", value: this.work.colour.accent });
    const hexIn = h("input", { type: "text", id: "alt-hex", maxlength: 7, placeholder: "#RRGGBB", class: "hex-in" });
    picker.addEventListener("input", () => { hexIn.value = picker.value.toUpperCase(); });
    let pending = [];
    const altMsg = h("div", { "aria-live": "polite" });
    const addColour = () => {
      const x = (hexIn.value || picker.value).toUpperCase();
      if (!HEX.test(x)) return altMsg.replaceChildren(errorBox(new Error("Enter a colour as #RRGGBB.")));
      if (pending.length >= 8) return altMsg.replaceChildren(errorBox(new Error("A palette holds at most 8 colours.")));
      pending.push(x); altMsg.replaceChildren(); newCols.replaceChildren(...pending.map(c => sw(c, { title: c }))); hexIn.value = "";
    };
    const savePalette = () => {
      const name = newName.value.trim();
      if (!name || !pending.length) return altMsg.replaceChildren(errorBox(new Error("Give the palette a name and at least one colour.")));
      if (this.work.colour.alternatives.length >= 6) return altMsg.replaceChildren(errorBox(new Error("At most 6 alternative palettes.")));
      this.change(w => { w.colour.alternatives.push({ name, colours: pending }); });
      pending = []; newName.value = ""; newCols.replaceChildren(); paintAlts();
    };
    // Rules: contrast and brand-vs-reference distance
    const rules = h("div", { class: "rules", "data-testid": "contrast" });
    this.painters.push(() => {
      const c = this.work.colour;
      const row = (label, a, bg) => { const r = contrast(a, bg); return h("div", { class: "rule-row" }, sw(a), h("span", { text: label }),
        h("strong", { "data-rule": "contrast", "data-a": a, "data-b": bg, text: `${r.toFixed(2)}:1` }),
        h("span", { class: "small muted", text: r >= 7 ? "meets AAA for body text" : r >= 4.5 ? "meets AA for body text" : r >= 3 ? "AA for large text only" : "below AA" })); };
      rules.replaceChildren(row("Text on background", c.text, c.background), row("Accent on background", c.accent, c.background),
        h("p", { class: "small", style: null }, prov("rule", "WCAG 2 contrast ratio")));
    });
    const compare = R && this.brand.palette.length ? h("table", { class: "compare", "data-testid": "colour-compare" },
      h("thead", {}, h("tr", {}, ["Shot", "Measured", "Nearest brand colour", "ΔE2000", "Evidence"].map(x => h("th", { text: x })))),
      h("tbody", {}, R.shots.map((s, i) => {
        const hex = FMT.hex(s.value.mean_rgb);
        const best = this.brand.palette.map(x => [x, deltaE2000(hex, x.hex)]).sort((a, z) => a[1] - z[1])[0];
        return h("tr", {}, h("td", { text: String(i + 1) }), h("td", {}, sw(hex), " ", evText("span", s, "value.mean_rgb", "hex", { class: "mono small", "data-job": R.job })),
          h("td", {}, sw(best[0].hex), " ", h("span", { class: "small", text: best[0].name })),
          h("td", { class: "mono", "data-rule": "de2000", "data-a": hex, "data-b": best[0].hex, text: best[1].toFixed(1) }),
          h("td", {}, evLink(this.b, this.p, { asset_id: R.v.asset.id, job_id: R.job, ref: s.ref })));
      }))) : null;
    return h("div", {},
      h("div", { class: "panel-head" }, h("h2", { text: "Colour" }), prov("founder")),
      h("p", { class: "hint", text: "Pick a role, then click any colour to assign it. The preview updates at once." }), roles, rules,
      this.editable && this.links.boards.length ? h("p", {}, h("button", { type: "button", class: "secondary small", id: "colour-from-board", text: "Use a colour from a moodboard…", onclick: () => this.links.takeDialog({ kind: "direction", id: this.dir.id },
        { what: "colour", text: "Use a colour from a moodboard", use: out => { assign(out.colour.hex, out.colour.source); } }) })) : null,
      h("h3", {}, "Brand palette ", prov("brand")), this.brand.palette.length ? h("div", { class: "pick-row" }, brandSw) : h("p", { class: "empty", text: "No brand palette recorded." }),
      h("h3", {}, "Measured in the reference ", prov("measurement", "mean colour per shot")), this.refPicker(),
      refSw.length ? h("div", { class: "pick-row", "data-testid": "ref-swatches" }, refSw) : null,
      R ? h("p", { class: "hint", text: "Mean decoded RGB of each shot (exp 005 measurement). It describes the pixels, not a grade, a mood or a style." }) : null,
      h("h3", {}, "Your alternative palettes ", prov("founder")), alts,
      this.editable ? h("div", { class: "alt-new" }, newName, h("div", { class: "alt-add" }, picker, hexIn, h("button", { type: "button", class: "secondary", id: "alt-add-colour", text: "Add colour", onclick: addColour }),
        h("button", { type: "button", id: "alt-save", text: "Save palette", onclick: savePalette })), newCols, altMsg) : null,
      compare ? [h("h3", {}, "Brand colours against measured reference colours ", prov("rule", "CIEDE2000 colour difference")),
        h("p", { class: "hint", text: "ΔE2000 below about 2 is hard to tell apart; above about 10 is clearly different. A distance, not a judgement of fit." }), compare] : null);
  }

  // ----- Composition
  async compositionPanel() {
    const R = await this.currentRef();
    const m = this.work.composition;
    const minis = h("div", { class: "minis", "data-testid": "layouts" }, Object.keys(LAYOUT_TEXT).map(k => {
      const mini = h("button", { type: "button", class: `mini pick ${m.layout === k ? "on" : ""}`, "data-layout": k, onclick: () => { this.change(w => { w.composition.layout = k; }); minis.querySelectorAll(".mini").forEach(x => x.classList.toggle("on", x.dataset.layout === k)); } },
        h("span", { class: "mini-frame", "data-layout": k }, h("span", { class: "mini-text" })), h("span", { class: "small", text: LAYOUT_TEXT[k] }));
      return mini;
    }));
    this.painters.push(() => minis.querySelectorAll(".mini-frame").forEach(f => { f.style.backgroundColor = this.work.colour.background; f.firstChild.style.backgroundColor = this.work.colour.text; f.style.aspectRatio = this.work.composition.aspect.replace(":", " / "); }));
    const frames = R ? h("div", { class: "frame-pick", "data-testid": "frame-pick" }, R.shots.map((s, i) => {
      const fi = R.frameOf(s); if (!fi) return null;
      const link = this.frameLink(R, s);
      const on = m.frame && m.frame.ref === link.ref && m.frame.job_id === link.job_id;
      return h("button", { type: "button", class: `pick fp ${on ? "on" : ""}`, "data-frame-ref": fi.ref, onclick: () => { this.change(w => { w.composition.frame = link; }); this.showTab("composition"); } },
        h("img", { src: R.url(fi.value.jpg), alt: `Shot ${i + 1} representative frame ${fi.value.frame}`, loading: "lazy" }), h("span", { class: "small", text: `Shot ${i + 1} · frame ${fi.value.frame}` }));
    })) : null;
    return h("div", {},
      h("div", { class: "panel-head" }, h("h2", { text: "Composition and framing" }), prov("founder")),
      h("p", { class: "hint", text: "The preview is a still built from a real reference frame and your choices. It is not a video transformation; no footage is reframed or edited. Framing and composition are not inferred from the reference." }),
      h("p", { class: "label", text: "Aspect ratio" }), seg("Aspect ratio", ["16:9", "9:16", "1:1", "4:5"], m.aspect, val => { this.change(w => { w.composition.aspect = val; }); this.showTab("composition"); }),
      h("p", { class: "label", text: "Layout and alignment (built-in options)" }), minis,
      h("p", { class: "label", text: "Frame behind the text" }), this.refPicker(),
      frames || h("p", { class: "empty", text: "No reference frames: the preview uses your background colour." }),
      m.frame ? h("button", { type: "button", class: "link", id: "clear-frame", text: "Use background colour only", onclick: () => { this.change(w => { w.composition.frame = null; }); this.showTab("composition"); } }) : null,
      h("div", { class: "ty-grid" },
        h("label", {}, h("span", { class: "label", text: "Framing: crop in" }), rangeInput("cp-scale", 1, 2.5, 0.05, m.scale, val => this.change(w => { w.composition.scale = val; }))),
        h("label", {}, h("span", { class: "label", text: "Crop centre, horizontal %" }), rangeInput("cp-fx", 0, 100, 1, m.focus_x, val => this.change(w => { w.composition.focus_x = val; }))),
        h("label", {}, h("span", { class: "label", text: "Crop centre, vertical %" }), rangeInput("cp-fy", 0, 100, 1, m.focus_y, val => this.change(w => { w.composition.focus_y = val; }))),
        h("label", { class: "check" }, h("input", { type: "checkbox", id: "cp-grid", checked: m.grid || null, onchange: e => this.change(w => { w.composition.grid = e.target.checked; }) }), " Show thirds grid and safe area")));
  }

  // ----- Editing rhythm
  async rhythmPanel() {
    const R = await this.currentRef();
    const r = this.work.rhythm;
    const W = 640;
    const vis = h("div", { class: "rhythm", "data-testid": "rhythm" });
    const cmp = h("div", { class: "rules", "data-testid": "rhythm-compare" });
    const player = h("div", { class: "seq-player", "data-testid": "seq-player" });
    const seqCap = h("p", { class: "small muted" });
    const noTarget = h("p", { class: "hint", "data-testid": "no-target", text: "No target set yet. Moving the slider sets one." });
    let timer = null;
    const stop = () => { if (timer) clearTimeout(timer); timer = null; };  // founder-started preview
    const play = (durs, label) => {
      stop();
      if (!R) return;
      const imgs = R.shots.map(s => R.frameOf(s)).filter(Boolean);
      if (!imgs.length) return;
      let i = 0, t = 0;
      const img = h("img", { alt: "" }); player.replaceChildren(img, h("span", { class: "seq-label", text: label }));
      const step = () => {
        if (i >= durs.length || t >= 30) { player.append(h("span", { class: "seq-end", text: t >= 30 ? "Stopped after 30 s." : "End of sequence." })); timer = null; return; }
        const fi = imgs[i % imgs.length]; img.src = R.url(fi.value.jpg); img.alt = `Frame ${fi.value.frame} shown for ${durs[i].toFixed(2)} s`;
        player.dataset.index = String(i); t += durs[i];
        timer = setTimeout(step, Math.max(40, durs[i] * 1000)); i += 1;  // founder-started preview
      };
      step();
    };
    this.painters.push(() => {
      const w = this.work.rhythm;
      if (!R) { vis.replaceChildren(h("p", { class: "empty", text: "No measured reference: the illustrative sequence uses a 30 s length." })); }
      const shots = R ? R.shots : [];
      const total = R ? R.shots.reduce((a, s) => a + s.value.duration_s, 0) : 30;
      const lane = (durs, colours, cls, label, provEl, attrs) => {
        let x = 0;
        const g = svg("svg", { viewBox: `0 0 ${W} 34`, class: `lane ${cls}`, role: "img", "aria-label": label, ...(attrs || {}) },
          ...durs.map((d, i) => { const wd = (d / total) * W; const rct = svg("rect", { x: x.toFixed(2), y: 2, width: Math.max(0.5, wd - 1).toFixed(2), height: 30, fill: colours(i), "data-i": i }); x += wd; return rct; }));
        return h("div", { class: "lane-row" }, h("div", { class: "lane-label" }, h("strong", { text: label }), provEl), g);
      };
      const rows = [];
      if (R) rows.push(lane(shots.map(s => s.value.duration_s), i => FMT.hex(shots[i].value.mean_rgb), "measured", `Reference · ${shots.length} shots`, prov("measurement", R.pacing ? R.pacing.ref : "shots"), { "data-total": total.toFixed(3) }));
      let seq = null;
      if (w.target_median_s) {
        seq = targetSequence(w.target_median_s, w.pattern, total);
        rows.push(lane(seq, i => (i % 2 ? this.work.colour.accent : this.work.colour.background), "target", `Your target · ${seq.length} shots (illustrative)`, prov("founder"), { "data-shots": seq.length }));
      }
      const ticks = h("div", { class: "lane-axis small muted" }, h("span", { text: "0 s" }), h("span", { text: `${total.toFixed(1)} s — same time scale for both rows` }));
      vis.replaceChildren(...rows, ticks);
      const items = [];
      if (R && R.pacing) {
        const P = R.pacing;
        items.push(h("div", { class: "rule-row" }, h("span", { text: "Measured median shot" }), evText("strong", P, "value.median_s", "s3", { "data-job": R.job }), evLink(this.b, this.p, { asset_id: R.v.asset.id, job_id: R.job, ref: P.ref })));
        items.push(h("div", { class: "rule-row" }, h("span", { text: "Measured cuts per minute" }), evText("strong", P, "value.cuts_per_min", "pm", { "data-job": R.job }), prov("measurement")));
      }
      if (w.target_median_s) {
        items.push(h("div", { class: "rule-row" }, h("span", { text: "Your target median" }), h("strong", { "data-testid": "target-median", text: `${w.target_median_s.toFixed(2)} s` }), prov("founder")));
        items.push(h("div", { class: "rule-row" }, h("span", { text: "Illustrative sequence median" }), h("strong", { "data-rule": "seq-median", text: `${median(seq).toFixed(3)} s` }), prov("rule", "scaled to fill the reference length")));
        if (R && R.pacing) {
          const ratio = w.target_median_s / R.pacing.value.median_s;
          items.push(h("div", { class: "rule-row" }, h("span", { text: "Target ÷ measured median" }),
            h("strong", { "data-rule": "ratio", "data-num": w.target_median_s, "data-den": R.pacing.value.median_s, text: `${ratio.toFixed(2)}×` }),
            h("span", { class: "small muted", text: ratio > 1.05 ? "longer shots than the reference" : ratio < 0.95 ? "shorter shots than the reference" : "about the same shot length" }), prov("rule", "ratio of medians")));
        }
      } else items.push(h("p", { class: "empty", text: "Set a target median shot length to compare." }));
      cmp.replaceChildren(...items);
      noTarget.hidden = !!w.target_median_s;
      seqCap.textContent = "Still frames from the reference, shown for the listed durations. This is a timing preview; the footage has not been edited.";
    });
    return h("div", {},
      h("div", { class: "panel-head" }, h("h2", { text: "Editing rhythm" }), prov("founder")),
      h("p", { class: "hint", text: "Your target pacing beside the measured shot lengths of a reference. The target row is an illustrative sequence built from your numbers, not an edit." }),
      this.refPicker(),
      h("div", { class: "ty-grid" },
        h("label", {}, h("span", { class: "label", text: "Target median shot length (s)" }), rangeInput("rh-median", 0.2, 10, 0.1, r.target_median_s || 2, val => this.change(w => { w.rhythm.target_median_s = val; }))),
        h("label", {}, h("span", { class: "label", text: "Pattern" }), h("select", { id: "rh-pattern", onchange: e => this.change(w => { w.rhythm.pattern = e.target.value; }) },
          Object.entries(PATTERN_TEXT).map(([k, label]) => h("option", { value: k, selected: k === r.pattern, text: label }))))),
      noTarget,
      R && R.pacing ? h("label", { class: "check" }, h("input", { type: "checkbox", id: "rh-use-ref", checked: (r.reference && r.reference.ref === R.pacing.ref) || null,
        onchange: e => this.change(w => { w.rhythm.reference = e.target.checked ? { asset_id: R.v.asset.id, job_id: R.job, ref: R.pacing.ref } : null; }) }), " Record this reference's pacing as the rhythm reference (evidence link)") : null,
      vis, cmp,
      R ? h("div", { class: "seq" }, h("div", { class: "actions" },
        h("button", { type: "button", class: "secondary view-only-ok", id: "play-target", text: "Play at your target", onclick: () => this.work.rhythm.target_median_s && play(targetSequence(this.work.rhythm.target_median_s, this.work.rhythm.pattern, R.shots.reduce((a, s) => a + s.value.duration_s, 0)), "Your target (illustrative)") }),
        h("button", { type: "button", class: "secondary view-only-ok", id: "play-measured", text: "Play at measured lengths", onclick: () => play(R.shots.map(s => s.value.duration_s), "Measured shot lengths") }),
        h("button", { type: "button", class: "link view-only-ok", text: "Stop", onclick: stop })), player, seqCap) : null);
  }

  // ----- Transitions
  async transitionsPanel() {
    const R = await this.currentRef();
    const tr = this.work.transitions;
    let A = null, B = null;
    if (R && R.shots.length > 1) { const a = R.frameOf(R.shots[0]), b2 = R.frameOf(R.shots[1]); if (a && b2) { A = R.url(a.value.jpg); B = R.url(b2.value.jpg); } }
    const tiles = h("div", { class: "tx-grid", "data-testid": "transitions" }, Object.keys(TRANSITION_TEXT).map(k => {
      const layer = (cls, src, colour) => { const d = h("div", { class: `tx-layer ${cls}` }); if (src) d.append(h("img", { src, alt: "" })); else d.style.backgroundColor = colour; return d; };
      const tile = h("div", { class: "tx-tile", "data-kind": k },
        layer("tx-a", A, this.work.colour.background), layer("tx-b", B, this.work.colour.accent), h("div", { class: "tx-layer tx-k" }));
      const state = tr.preferred.includes(k) ? "prefer" : tr.avoid.includes(k) ? "avoid" : "none";
      return h("div", { class: `tx ${state}`, "data-kind": k }, tile,
        h("div", { class: "tx-head" }, h("strong", { text: TRANSITION_TEXT[k] }), h("button", { type: "button", class: "link view-only-ok", "data-play": k, text: "Play", onclick: () => playTransition(tile, k, this.work.transitions.duration_s) })),
        seg(`${TRANSITION_TEXT[k]} preference`, ["prefer", "none", "avoid"], state, val => {
          this.change(w => { const t = w.transitions; t.preferred = t.preferred.filter(x => x !== k); t.avoid = t.avoid.filter(x => x !== k); if (val === "prefer") t.preferred.push(k); if (val === "avoid") t.avoid.push(k); });
          this.showTab("transitions");
        }, { prefer: "Prefer", none: "—", avoid: "Avoid" }));
    }));
    const tooMany = tr.preferred.length > 3;
    const det = R ? h("div", { class: "detected", "data-testid": "detected-transitions" },
      h("div", { class: "rule-row" }, h("span", { text: "Hard cuts detected" }), h("strong", { text: String(R.cuts.length) }), prov("measurement", "exp 005 cut detector")),
      h("div", { class: "rule-row" }, h("span", { text: "Gradual transitions detected" }), h("strong", { text: String(R.gradual.length) }), prov("measurement", "type not determined")),
      R.gradual.length ? h("ul", { class: "list small" }, R.gradual.map(g => h("li", {}, h("span", {}, evText("span", g, "t_start", "tc", { "data-job": R.job }), " – ", evText("span", g, "t_end", "tc", { "data-job": R.job }), " gradual (low confidence)"),
        evLink(this.b, this.p, { asset_id: R.v.asset.id, job_id: R.job, ref: g.ref })))) : null,
      h("p", { class: "hint", text: "The detector finds hard cuts and gradual changes. It does not tell a dissolve from a fade, wipe or push, so those kinds are never reported as detected." })) : h("p", { class: "empty", text: "No measured reference." });
    return h("div", {},
      h("div", { class: "panel-head" }, h("h2", { text: "Transitions" }), prov("founder")),
      h("h3", {}, "Your preferences ", prov("founder")),
      h("p", { class: "hint", text: "Press Play to see each built-in transition between two reference frames (or two of your colours). Up to three preferred." }),
      h("label", {}, h("span", { class: "label", text: "Preview duration (s)" }), rangeInput("tx-duration", 0, 3, 0.1, tr.duration_s, val => this.change(w => { w.transitions.duration_s = val; }))),
      tooMany ? errorBox(new Error("At most three preferred transitions can be saved.")) : null,
      tiles,
      h("h3", {}, "Detected in the reference ", prov("measurement")), this.refPicker(), det);
  }

  // ----- Atmosphere
  async atmospherePanel() {
    const R = await this.currentRef();
    const at = this.work.atmosphere;
    const words = h("div", { class: "words", "data-testid": "atmo-words" });
    const paintWords = () => words.replaceChildren(...this.work.atmosphere.words.map((x, i) => h("span", { class: "word" }, x,
      this.editable ? h("button", { type: "button", class: "link", "aria-label": `Remove ${x}`, text: "×", onclick: () => { this.change(w => { w.atmosphere.words.splice(i, 1); }); paintWords(); } }) : null)));
    paintWords();
    const wordIn = h("input", { type: "text", id: "atmo-word", maxlength: 40, placeholder: "A word you choose, e.g. unhurried" });
    const addWord = () => { const x = wordIn.value.trim(); if (!x || this.work.atmosphere.words.length >= 6) return; this.change(w => { w.atmosphere.words.push(x); }); wordIn.value = ""; paintWords(); };
    wordIn.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); addWord(); } });
    const board = h("div", { class: "board", "data-testid": "atmo-board" });
    this.painters.push(async () => {
      const w = this.work, c = w.colour;
      const urls = await Promise.all(w.atmosphere.frames.map(l => this.frameUrlFor(l)));
      const head = h("div", { class: "board-type", text: w.typography.headline_text || "Headline" }); applyType(head, w.typography.headline, 30);
      board.style.backgroundColor = c.background; board.style.color = c.text;
      board.replaceChildren(h("div", { class: "board-frames" }, urls.length ? urls.map(u => u ? h("img", { src: u, alt: "Chosen reference frame" }) : h("span", { class: "img-failed", text: "Frame could not be loaded" }))
        : h("span", { class: "small", text: "No frames chosen yet." })),
        head, h("div", { class: "board-pal" }, ["background", "text", "accent"].map(r => sw(c[r], { title: r }))),
        h("div", { class: "board-words" }, w.atmosphere.words.map(x => h("span", { text: x }))));
    });
    const picks = R ? h("div", { class: "frame-pick" }, R.shots.map((s, i) => {
      const fi = R.frameOf(s); if (!fi) return null;
      const link = this.frameLink(R, s);
      const on = at.frames.some(f => f.ref === link.ref && f.job_id === link.job_id);
      return h("button", { type: "button", class: `pick fp ${on ? "on" : ""}`, "data-frame-ref": fi.ref, onclick: () => {
        this.change(w => { const fr = w.atmosphere.frames; const k = fr.findIndex(f => f.ref === link.ref && f.job_id === link.job_id); if (k >= 0) fr.splice(k, 1); else if (fr.length < 6) fr.push(link); });
        this.showTab("atmosphere"); } }, h("img", { src: R.url(fi.value.jpg), alt: `Shot ${i + 1}`, loading: "lazy" }), h("span", { class: "small", text: `Shot ${i + 1}` }));
    })) : null;
    return h("div", {},
      h("div", { class: "panel-head" }, h("h2", { text: "Overall atmosphere" }), prov("founder")),
      h("p", { class: "hint", text: "A board assembled from your own words, chosen frames, colours and type. Nothing here is inferred from the footage: the app does not judge mood or style." }),
      board,
      h("p", { class: "label", text: "Your words (up to 6)" }), words,
      this.editable ? h("div", { class: "alt-add" }, wordIn, h("button", { type: "button", class: "secondary", id: "atmo-add", text: "Add", onclick: addWord })) : null,
      h("label", { class: "field" }, h("span", { class: "label", text: "Atmosphere note" }), h("textarea", { id: "atmo-note", maxlength: 1000, value: at.note, oninput: e => this.change(w => { w.atmosphere.note = e.target.value; }) })),
      h("p", { class: "label", text: "Frames for the board (up to 6; click to toggle)" }), this.refPicker(), picks || h("p", { class: "empty", text: "No measured reference." }),
      h("label", { class: "field" }, h("span", { class: "label", text: "Direction note (kept with the direction)" }), h("textarea", { id: "dir-note", maxlength: 2000, value: this.note, oninput: e => { if (!this.editable) return; this.note = e.target.value; this.dirty = true; this.paintStatus(); } })));
  }

  // ----- Reference evidence and annotations
  async evidencePanel() {
    const R = await this.currentRef();
    if (!R) return h("div", {}, h("div", { class: "panel-head" }, h("h2", { text: "Reference evidence" })), this.refPicker());
    const v = R.v, md = v.asset.media;
    const video = h("video", { id: "cs-video", controls: "controls", preload: "metadata", playsinline: "playsinline", src: `${assetBase(this.b, this.p, v.asset.id)}/video`, class: "view-only-ok" });
    const guard = playbackGuard(video, md);
    const fps = md.fps || 25, half = 0.5 / fps;
    const seek = t => { video.currentTime = t + half; };
    const detail = h("div", { class: "shot-detail", "data-testid": "cs-shot-detail" });
    const list = h("ul", { class: "list annotations", "data-testid": "annotations" });
    const annMsg = h("div", { "aria-live": "polite" });
    let anns = this.data.annotations.filter(a => a.asset_id === v.asset.id);
    const paintAnns = () => list.replaceChildren(...(anns.length ? anns.map(a => h("li", { "data-annotation": a.id, class: a.retracted_at ? "retracted" : "" },
      h("button", { type: "button", class: "link view-only-ok ann-seek", "data-t": a.t_s, onclick: () => seek(a.t_s), text: FMT.tc(a.t_s) }),
      h("span", { class: `tag kind-${a.kind}`, text: KIND_TEXT[a.kind] }), h("span", { class: "ann-text", text: a.text }),
      h("span", { class: "meta" }, prov("founder"), a.shot_ref ? " · " : "", a.shot_ref ? evLink(this.b, this.p, { asset_id: a.asset_id, job_id: a.job_id, ref: a.shot_ref }) : null,
        a.retracted_at ? " · retracted" : h("button", { type: "button", class: "link view-only-ok", text: "Retract", onclick: async () => {
          try { const r = await api("POST", `${assetBase(this.b, this.p, a.asset_id)}/annotations/${a.id}/retract`, {}); anns = anns.map(x => x.id === r.id ? r : x); this.data.annotations = this.data.annotations.map(x => x.id === r.id ? r : x); paintAnns(); }
          catch (e) { annMsg.replaceChildren(errorBox(e)); } } }))))
      : [h("li", { class: "empty", text: "No annotations on this reference yet." })]));
    paintAnns();
    const select = i => {
      this.mem.shot = i;
      const s = R.shots[i], fi = R.frameOf(s), val = s.value;
      document.querySelectorAll(".cs-shots [data-shot-index]").forEach(el => el.classList.toggle("selected", Number(el.dataset.shotIndex) === i));
      const hex = FMT.hex(val.mean_rgb);
      const near = this.brand.palette.map(x => [x, deltaE2000(hex, x.hex)]).sort((a, z) => a[1] - z[1])[0];
      const tgt = this.work.rhythm.target_median_s;
      const kind = h("select", { id: "ann-kind", class: "view-only-ok" }, Object.entries(KIND_TEXT).map(([k, label]) => h("option", { value: k, text: label })));
      const text = h("textarea", { id: "ann-text", class: "view-only-ok", maxlength: 2000, placeholder: "What you want to keep, avoid or remember about this moment" });
      const linked = this.extra.some(l => l.ref === s.ref && l.job_id === R.job);
      detail.replaceChildren(
        h("div", { class: "section-head" }, h("p", { class: "kicker", text: `Shot ${i + 1} · evidence ${s.ref}` }), evLink(this.b, this.p, { asset_id: v.asset.id, job_id: R.job, ref: s.ref }, "Open in reference view")),
        h("div", { class: "detail-grid" },
          fi ? h("img", { src: R.url(fi.value.jpg), alt: `Representative frame ${fi.value.frame}`, class: "detail-frame" }) : h("p", { class: "empty", text: "No frame extracted for this shot." }),
          h("dl", { class: "kv" },
            h("dt", { text: "Starts" }), h("dd", {}, evText("span", s, "t_start", "tc", { "data-job": R.job }), " ", prov("measurement")),
            h("dt", { text: "Duration" }), h("dd", {}, evText("span", s, "value.duration_s", "s3", { "data-job": R.job })),
            tgt ? [h("dt", { text: "Against your target" }), h("dd", {}, h("span", { "data-rule": "ratio", "data-num": val.duration_s, "data-den": tgt, text: `${(val.duration_s / tgt).toFixed(2)}×` }), " of your target median ", prov("rule"))] : null,
            h("dt", { text: "Mean colour" }), h("dd", {}, sw(hex), " ", evText("span", s, "value.mean_rgb", "hex", { class: "mono", "data-job": R.job })),
            near ? [h("dt", { text: "Nearest brand colour" }), h("dd", {}, sw(near[0].hex), ` ${near[0].name} · ΔE2000 `, h("span", { "data-rule": "de2000", "data-a": hex, "data-b": near[0].hex, text: near[1].toFixed(1) }), " ", prov("rule"))] : null)),
        this.editable ? h("label", { class: "check" }, h("input", { type: "checkbox", id: "link-shot", checked: linked || null, onchange: e => {
          this.change(w => {}); if (e.target.checked) this.extra.push({ asset_id: v.asset.id, job_id: R.job, ref: s.ref }); else this.extra = this.extra.filter(l => !(l.ref === s.ref && l.job_id === R.job));
          this.dirty = true; this.paintStatus(); } }), " Link this shot to the direction as evidence") : null,
        h("div", { class: "ann-form" }, h("p", { class: "label", text: "Annotate this shot (founder)" }),
          h("div", { class: "ann-row" }, kind, h("span", { class: "small muted", id: "ann-time", text: "at the video position within the shot" })), text,
          h("button", { type: "button", id: "ann-save", class: "view-only-ok", text: "Save annotation", onclick: async e => {
            const t = Math.min(s.t_end, Math.max(s.t_start, video.currentTime || s.t_start));
            e.target.disabled = true;
            try {
              const a = await api("POST", `${assetBase(this.b, this.p, v.asset.id)}/annotations`, { job_id: R.job, shot_ref: s.ref, t_s: Math.round(t * 1000) / 1000, kind: kind.value, text: text.value });
              anns = [...anns, a].sort((x, y) => x.t_s - y.t_s); this.data.annotations.push(a); paintAnns(); text.value = "";
              annMsg.replaceChildren(h("div", { class: "ok", text: `Annotation saved at ${FMT.tc(a.t_s)}.` }));
            } catch (err) { annMsg.replaceChildren(errorBox(err)); }
            e.target.disabled = false;
          } }), annMsg));
    };
    const strip = h("div", { class: "cs-shots shot-grid" }, R.shots.map((s, i) => {
      const fi = R.frameOf(s);
      return h("button", { type: "button", class: "shot-card view-only-ok", "data-shot-index": i, onclick: () => { select(i); seek(s.t_start); } },
        fi ? h("img", { src: R.url(fi.value.jpg), alt: `Shot ${i + 1}`, loading: "lazy" }) : h("div", { class: "noframe", text: "No frame" }),
        h("span", { class: "shot-cap" }, h("strong", { text: String(i + 1) }), " ", evText("span", s, "t_start", "tc", { "data-job": R.job })));
    }));
    const out = h("div", {},
      h("div", { class: "panel-head" }, h("h2", { text: "Reference evidence" }), prov("measurement")),
      this.refPicker(), h("div", { class: "player small-player" }, video), guard, strip, detail,
      h("h3", {}, "Annotations on this reference ", prov("founder")), list);
    select(Math.min(this.mem.shot || 0, R.shots.length - 1));
    return out;
  }
}

function applyType(el, s, px) {
  const installed = fontInstalled(s.family);
  el.style.fontFamily = `"${s.family}", serif`;
  el.style.fontWeight = String(s.weight);
  el.style.letterSpacing = `${s.tracking_em}em`;
  el.style.lineHeight = String(s.leading);
  el.style.textTransform = { none: "none", upper: "uppercase", lower: "lowercase" }[s.case] || "none";
  el.style.fontSize = px ? `${px}px` : `calc(${s.size_px} / 1280 * 100cqw)`;
  el.dataset.fontInstalled = installed ? "yes" : "no";
}

function playTransition(tile, kind, dur) {  // founder-started preview: a single, finite Web Animation
  const a = tile.querySelector(".tx-a"), b = tile.querySelector(".tx-b"), k = tile.querySelector(".tx-k");
  [a, b, k].forEach(x => { x.getAnimations().forEach(an => an.cancel()); x.style.cssText = x.style.backgroundColor ? `background-color:${x.style.backgroundColor}` : ""; });
  const ms = Math.max(1, dur * 1000), opt = { duration: ms, fill: "forwards", easing: "linear" };
  b.style.opacity = "0"; k.style.opacity = "0";
  tile.dataset.played = kind;
  if (kind === "hard_cut") { b.style.opacity = "1"; return; }
  if (kind === "dissolve") b.animate([{ opacity: 0 }, { opacity: 1 }], opt);  // founder-started preview
  if (kind === "fade_black" || kind === "dip_white") {
    k.style.backgroundColor = kind === "fade_black" ? "#000" : "#fff";
    k.animate([{ opacity: 0 }, { opacity: 1 }, { opacity: 0 }], opt);  // founder-started preview
    b.animate([{ opacity: 0 }, { opacity: 0, offset: 0.5 }, { opacity: 1, offset: 0.5 }, { opacity: 1 }], opt);  // founder-started preview
  }
  if (kind === "wipe") { b.style.opacity = "1"; b.animate([{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0 0 0)" }], opt); }  // founder-started preview
  if (kind === "push") {
    b.style.opacity = "1";
    a.animate([{ transform: "translateX(0)" }, { transform: "translateX(-100%)" }], opt);  // founder-started preview
    b.animate([{ transform: "translateX(100%)" }, { transform: "translateX(0)" }], opt);  // founder-started preview
  }
}

// ---------- the live preview ("stage") ----------
class Stage {
  constructor(C) {
    this.C = C;
    this.img = h("img", { class: "stage-img", alt: "" });
    this.head = h("div", { class: "stage-head", "data-testid": "preview-headline" });
    this.rule = h("span", { class: "stage-rule" });
    this.label = h("span", { class: "stage-label", text: C.brand.name.replace(/\s*\(fictional\)\s*$/i, "") });
    this.body = h("div", { class: "stage-body", "data-testid": "preview-body" });
    this.text = h("div", { class: "stage-text" }, this.label, this.head, this.rule, this.body);
    this.frame = h("div", { class: "stage", id: "preview-stage", "data-testid": "preview-stage" }, this.img,
      h("div", { class: "stage-grid" }, h("i"), h("i"), h("i"), h("i")), h("div", { class: "stage-safe" }), this.text);
    this.disclose = h("ul", { class: "stage-notes small", "data-testid": "preview-notes" });
    this.el = h("section", { class: "stage-wrap" }, h("div", { class: "section-head" }, h("p", { class: "kicker", text: "Live preview" }), prov("rule", "built from your choices")),
      this.frame, this.disclose,
      h("p", { class: "hint", text: "A still preview of your choices in this browser. It is not a render and not a video transformation; no footage has been edited. Fonts, colour management and layout may look different in Resolve or in an exported video: compatibility with a render is not checked.", "data-testid": "render-limit" }));
    this.frameKey = null;
  }
  async paint() {
    const w = this.C.work, f = this.frame, t = w.typography, c = w.colour, m = w.composition;
    f.style.aspectRatio = m.aspect.replace(":", " / ");
    f.style.backgroundColor = c.background;
    f.style.setProperty("--stage-bg", c.background);
    f.dataset.layout = m.layout; f.dataset.aspect = m.aspect; f.classList.toggle("show-grid", m.grid);
    this.head.textContent = t.headline_text || " "; this.body.textContent = t.body_text || "";
    applyType(this.head, t.headline); applyType(this.body, t.body);
    this.head.style.color = c.text; this.body.style.color = c.text;
    this.rule.style.backgroundColor = c.accent; this.label.style.backgroundColor = c.accent; this.label.style.color = c.background;
    this.img.style.objectPosition = `${m.focus_x}% ${m.focus_y}%`;
    this.img.style.transformOrigin = `${m.focus_x}% ${m.focus_y}%`;
    this.img.style.transform = `scale(${m.scale})`;
    const key = m.frame ? `${m.frame.job_id}/${m.frame.ref}` : null;
    let frameNote = "No reference frame chosen: background colour only.";
    if (key !== this.frameKey) {
      this.frameKey = key;
      const url = await this.C.frameUrlFor(m.frame);
      if (this.frameKey !== key) return;
      if (url) { this.img.src = url; this.img.hidden = false; } else { this.img.removeAttribute("src"); this.img.hidden = true; }
      if (m.frame && !url) frameNote = "The chosen reference frame could not be loaded.";
    }
    if (m.frame && !this.img.hidden) frameNote = `Frame: evidence ${m.frame.ref} (asset ${m.frame.asset_id.slice(0, 9)}…), cropped ×${m.scale.toFixed(2)} around ${m.focus_x}% / ${m.focus_y}% in this preview only.`;
    const fontNote = (role, s) => fontInstalled(s.family) ? `${role}: ${s.family} ${s.weight} (installed)` : `${role}: ${s.family} is not installed on this Mac; the preview shows the browser's default serif instead.`;
    this.disclose.replaceChildren(h("li", { "data-testid": "font-note-headline", text: fontNote("Headline", t.headline) }), h("li", { "data-testid": "font-note-body", text: fontNote("Supporting text", t.body) }),
      h("li", { text: `${m.aspect} · ${LAYOUT_TEXT[m.layout]} · contrast ${contrast(c.text, c.background).toFixed(2)}:1` }), h("li", { text: frameNote }));
  }
}

// ---------- creative partner: approved direction and evidence ----------
async function directionPanel(b, p) {
  const [data, planning] = await Promise.all([api("GET", `/api/brands/${b}/projects/${p}/consultation`), api("GET", `/api/brands/${b}/projects/${p}/planning`)]);
  const appr = data.directions.find(d => d.status === "approved"), draft = data.directions.find(d => d.status === "draft");
  const head = h("p", { class: "kicker", text: "Creative direction · this project" });
  const open = h("a", { class: "button secondary", href: `#/consult?brand=${b}&project=${p}`, "data-testid": "open-consultation", text: appr || draft ? "Open consultation" : "Start visual consultation" });
  if (!appr) return { planning, strip: flowStrip(b, p, data, null, planning.plans), panel: h("section", { class: "block", "data-testid": "partner-direction" }, head,
    h("p", { class: "empty", text: draft ? `Draft ${draft.number} is open (revision ${draft.revision}); nothing is approved yet.` : "No creative direction yet." }), open) };
  return { planning, strip: flowStrip(b, p, data, null, planning.plans), panel: h("section", { class: "block", "data-testid": "partner-direction" }, head, directionSummary(appr, b, p),
    draft ? h("p", { class: "small muted", text: `Draft ${draft.number} is open and will supersede this only when approved.` }) : null, open) };
}

function directionSummary(d, b, p) {
  const ch = d.choices, t = ch.typography, c = ch.colour, r = ch.rhythm, tr = ch.transitions;
  const sample = h("div", { class: "sum-type", text: t.headline_text || "Headline" }); applyType(sample, t.headline, 24);
  sample.style.backgroundColor = c.background; sample.style.color = c.text; sample.style.borderLeft = `6px solid ${c.accent}`;
  return h("div", { class: "dir-summary", "data-testid": "direction-summary", "data-direction": d.id },
    h("div", { class: "section-head" }, h("strong", { text: `Direction ${d.number}` }), h("span", { class: `tag ${d.status}`, text: d.status }),
      h("span", { class: "small muted", text: d.approved_at ? `approved ${fmtDate(d.approved_at)}` : "" }), prov("founder")),
    sample,
    h("dl", { class: "kv small" },
      h("dt", { text: "Type" }), h("dd", { text: `${t.headline.family} ${t.headline.weight} / ${t.body.family} ${t.body.weight}` }),
      h("dt", { text: "Colour" }), h("dd", {}, ["background", "text", "accent"].map(k => [sw(c[k], { title: `${k} ${c[k]}` }), " "])),
      h("dt", { text: "Frame" }), h("dd", { text: `${ch.composition.aspect} · ${LAYOUT_TEXT[ch.composition.layout]}` }),
      h("dt", { text: "Rhythm" }), h("dd", { text: r.target_median_s ? `median ${r.target_median_s.toFixed(1)} s · ${r.pattern}` : "no target" }),
      h("dt", { text: "Transitions" }), h("dd", { text: [tr.preferred.length ? "prefer " + tr.preferred.map(x => TRANSITION_TEXT[x]).join(", ") : "", tr.avoid.length ? "avoid " + tr.avoid.map(x => TRANSITION_TEXT[x]).join(", ") : ""].filter(Boolean).join(" · ") || "no preference" }),
      h("dt", { text: "Atmosphere" }), h("dd", { text: ch.atmosphere.words.join(" · ") || "—" }),
      h("dt", { text: "Evidence" }), h("dd", { "data-testid": "direction-evidence" }, d.evidence_links.length ? d.evidence_links.map(l => [evLink(b, p, l), " "]) : "none linked")),
    d.note ? h("p", { class: "prose small", text: d.note }) : null);
}

// ---------- R4: honest playback failure ----------
const CODEC_MIME = { h264: 'video/mp4; codecs="avc1.640028"', hevc: 'video/mp4; codecs="hvc1.1.6.L93.B0"', mpeg4: 'video/mp4; codecs="mp4v.20.9"',
  vp9: 'video/mp4; codecs="vp09.00.10.08"', av1: 'video/mp4; codecs="av01.0.05M.08"', prores: 'video/quicktime; codecs="apch"' };
function playbackGuard(video, md) {
  const note = h("div", { class: "notice playback-note", role: "status", "data-testid": "playback-unsupported", hidden: "hidden" });
  const show = why => {
    note.hidden = false; video.classList.add("unplayable");
    note.replaceChildren(h("p", {}, h("strong", { text: "This browser cannot play this file. " }),
      `Video codec: ${md.video_codec}${md.profile ? " " + md.profile : ""}. ${why} The stored original, its measurements and the extracted frames are unaffected; open the file in a desktop player to watch it.`));
  };
  const mime = CODEC_MIME[md.video_codec];
  if (!mime || video.canPlayType(mime) === "") show("The browser reports no support for this codec.");
  video.addEventListener("error", () => { const e = video.error; show(e ? `Playback error ${e.code}${e.message ? ": " + e.message : ""}.` : "Playback failed."); });
  return note;
}
