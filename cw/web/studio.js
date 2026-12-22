"use strict";
// W3-B Editing Studio (docs/W3B_ACCEPTANCE.md). Resolve is the authoritative timeline: everything drawn here is the snapshot
// the bridge read from Resolve (stored by CW as evidence), and every change is one explicit founder operation sent against
// the revision on screen. Trim, move and split belong in Resolve's own timeline; here they exist only as an explicit,
// disclosed item replacement. Nothing here is AI.

const ST = { snap: null, sel: null, zoom: 4, playhead: null, task: "", nav: -1, preview: null, banner: null, flash: null };
const OP_TEXT = { place_clip: "Place clip", add_track: "Add track", remove_items: "Remove", trim_item: "Trim (replacement)",
  move_item: "Move (replacement)", split_item: "Split (replacement)", import_assets: "Import media", build_timeline: "Build timeline",
  render: "Render", revert_placement: "Revert placement" };
const BRIDGE_TEXT = { connected: "Connected", not_running: "Bridge not running", stale: "Stale bridge file", unresponsive: "Bridge not answering",
  incompatible: "Incompatible bridge", busy: "Bridge busy" };

// CSP (style-src 'self') blocks inline style attributes, so geometry is set through the CSSOM.
function hs(tag, attrs, ...kids) {
  const css = attrs && attrs.css; if (css) { attrs = Object.assign({}, attrs); delete attrs.css; }
  const el = h(tag, attrs, ...kids);
  if (css) for (const decl of css.split(";")) { const [k, v] = decl.split(":"); if (k && v) el.style.setProperty(k.trim(), v.trim()); }
  return el;
}
function newRid() { const a = new Uint8Array(8); crypto.getRandomValues(a); return "er_" + [...a].map(x => x.toString(16).padStart(2, "0")).join(""); }
function short(rev) { return rev ? rev.slice(0, 10) : "—"; }
function fpsOf(s) { const f = parseFloat(s && s.settings && s.settings.timelineFrameRate); return isFinite(f) ? f : null; }
function tcOf(s, frame) {
  const fps = fpsOf(s); if (!fps || Math.abs(fps - Math.round(fps)) > 1e-6) return `frame ${frame}`;
  const n = Math.round(fps), f = s.start_frame + frame;
  const p = x => String(x).padStart(2, "0");
  return `${p(Math.floor(f / (3600 * n)))}:${p(Math.floor(f / (60 * n)) % 60)}:${p(Math.floor(f / n) % 60)}:${p(f % n)}`;
}
function itemsOf(s) {
  const out = [];
  if (!s) return out;
  for (const [key, tr] of Object.entries(s.tracks)) {
    const ids = (s.item_unique_ids || {})[key] || [];
    tr.items.forEach((d, i) => out.push(Object.assign({ uid: ids[i] }, d)));
  }
  return out;
}
function trackOrder(s) {
  const keys = Object.keys(s.tracks);
  const v = keys.filter(k => k[0] === "V").sort((a, b) => +b.slice(1) - +a.slice(1));
  const a = keys.filter(k => k[0] === "A").sort((x, y) => +x.slice(1) - +y.slice(1));
  return v.concat(a);
}
function groupOf(s, uid) {
  const items = itemsOf(s), it = items.find(x => x.uid === uid);
  if (!it) return [];
  const pos = Object.fromEntries(items.map(x => [`${x.track}@${x.start}`, x.uid]));
  return [uid].concat((Array.isArray(it.linked) ? it.linked : []).map(p => pos[p]).filter(Boolean));
}
function diffSummary(d) {
  if (!d) return "first reading";
  const parts = [];
  const n = o => Object.keys(o || {}).length;
  if (n(d.added)) parts.push(`${n(d.added)} added`);
  if (n(d.removed)) parts.push(`${n(d.removed)} removed`);
  if (n(d.changed)) parts.push(`${n(d.changed)} changed`);
  if (n(d.tracks)) parts.push(`tracks: ${Object.entries(d.tracks).map(([k, v]) => `${k} ${typeof v === "string" ? v : Object.keys(v).join("/")}`).join(", ")}`);
  if (n(d.settings)) parts.push(`settings: ${Object.keys(d.settings).join(", ")}`);
  if (d.markers_changed) parts.push("timeline markers");
  if (d.timeline_replaced) parts.push("the timeline was replaced by another with the same name");
  return parts.join(" · ") || "no covered change";
}
function diffDetail(d) {
  if (!d) return null;
  const rows = [];
  for (const [u, x] of Object.entries(d.changed || {}))
    for (const [k, v] of Object.entries(x.fields)) rows.push(h("li", {}, h("strong", { text: `${x.track} ${x.name}` }), ` ${k}: ${JSON.stringify(v[0])} → ${JSON.stringify(v[1])}`, h("span", { class: "muted small", text: ` (${u})` })));
  for (const [u, x] of Object.entries(d.added || {})) rows.push(h("li", {}, h("strong", { text: `+ ${x.track} ${x.name}` }), ` [${x.start}, ${x.end})`, h("span", { class: "muted small", text: ` (${u})` })));
  for (const [u, x] of Object.entries(d.removed || {})) rows.push(h("li", {}, h("strong", { text: `− ${x.track} ${x.name}` }), ` [${x.start}, ${x.end})`, h("span", { class: "muted small", text: ` (${u})` })));
  return rows.length ? h("ul", { class: "st-diff", "data-testid": "diff-list" }, rows) : null;
}

async function studioPage(m) {
  const params = new URLSearchParams(m[1] || "");
  const head = pageHead("Workspace studio", "Editing studio",
    "Resolve's timeline, read through the bridge. Place and remove clips, review what changed in Resolve, render and verify deliverables. Every change is an explicit action of yours against the revision on screen.");
  const ctx = await contextFor(params);
  if (!ctx.all.length || !curWs()) return noWorkspace(head);
  const { brandId, projects, projectId } = ctx;
  if (!projectId) return render(head, h("section", { class: "block" }, h("h2", { text: "No project in this workspace yet" }),
    h("a", { class: "button", href: `#/brand/${brandId}/projects/new`, text: "Create a project" })));
  const base = `/api/brands/${brandId}/projects/${projectId}/editing`;
  const nav = state.nav;
  if (ST.base !== base) { ST.sel = null; ST.preview = null; ST.flash = null; ST.playhead = null; ST.scroll = 0; }
  ST.base = base; ST.nav = nav;
  const shownFlash = ST.flash; ST.flash = null;  // a notice is shown once, on the next render
  const [status, d] = await Promise.all([api("GET", `/api/editing/status?brand=${brandId}&project=${projectId}`), api("GET", base)]);
  ST.snap = d.snapshot;
  const reload = () => route();
  const send = (body) => api("POST", `${base}/ops`, Object.assign({ request_id: newRid() }, ST.task ? { task_id: ST.task } : {}, body));
  const flash = (node) => { ST.flash = node; };

  const projSel = h("select", { id: "studio-project", onchange: e => { location.hash = `#/editing?brand=${brandId}&project=${e.target.value}`; } },
    projects.map(p => h("option", { value: p.id, selected: p.id === projectId, text: p.name })));
  const selectors = h("div", { class: "selectors" }, h("div", {}, h("span", { class: "label", text: "Workspace" }), wsChip()),
    h("label", {}, h("span", { class: "label", text: "Project" }), projSel),
    h("a", { class: "small", href: `#/overview?${projectQuery(brandId, projectId)}`, "data-testid": "studio-overview", text: "Project overview" }),
    h("a", { class: "small", href: `#/production?${projectQuery(brandId, projectId)}`, "data-testid": "studio-production", text: "Production" }));  // W4-B
  const notice = h("div", { class: "notice", role: "note", "data-testid": "studio-notice" }, h("p", {}, h("strong", { text: "Resolve is authoritative. " }), d.notice));

  // ---- bridge status bar
  const pr = status.probe || {};
  const bar = h("section", { class: `bridge-bar bridge-${status.state}`, "data-testid": "bridge-bar", "data-state": status.state },
    h("span", { class: `tag bridge-tag`, "data-testid": "bridge-state", text: BRIDGE_TEXT[status.state] || status.state }),
    h("span", { class: "bridge-detail", "data-testid": "bridge-detail", text: status.detail }),
    status.state === "connected" ? h("span", { class: "small muted", text: ` · open in Resolve: ${pr.current_project || "none"} · instance ${pr.instance}` }) : null,
    status.processes && status.processes.length ? h("span", { class: "small muted", "data-testid": "fuscript-list",
      text: ` · fuscript processes: ${status.processes.map(p => `${p.pid}${p.parent_gone ? " (parent gone)" : ""}`).join(", ")}` }) : null,
    status.instance_change && status.instance_change.previous ? h("span", { class: "tag warn", "data-testid": "instance-change", text: "Bridge restarted" }) : null,
    h("span", { class: "bar-actions" },
      h("button", { type: "button", class: "secondary", text: "Check again", onclick: reload }),
      status.state === "connected" ? h("button", { type: "button", class: "secondary", "data-testid": "stop-bridge", text: "Stop bridge",
        onclick: () => dialog("Stop the bridge", h("p", { text: "Sends the bridge its own stop request. Do this before quitting Resolve; start it again from Workspace > Scripts > cw_bridge_w3b. Content Warrior never ends processes." }),
          "Stop bridge", async () => { const r = await api("POST", "/api/editing/bridge/stop", {}); if (!r.stopped) throw new Error("bridge.json is still present: the bridge did not stop"); reload(); }) }) : null));

  const connected = status.state === "connected";
  if (!d.binding) return render(head, notice, selectors, bar, await registerPanel(base, connected, reload));
  const b = d.binding;
  const identity = h("p", { class: "small muted", "data-testid": "binding" }, `Registered Resolve project: ${b.resolve_name} (${b.bridge_project_id}) · timeline: ${b.timeline || "none yet"} · `,
    connected ? h("button", { type: "button", class: "link", text: "Open this project in Resolve", onclick: async () => { await api("POST", `${base}/open`, {}); reload(); } }) : null);
  if (!b.timeline) return render(head, notice, selectors, bar, identity, await timelinePanel(base, connected, reload, send));

  // ---- banners: reconciliation block, change notices
  const banners = h("div", { "data-testid": "banners" });
  if (d.blocked.length) banners.append(reconcilePanel(base, d.blocked, reload));
  if (d.timeline_replaced) banners.append(h("div", { class: "notice warn", role: "alert", "data-testid": "timeline-replaced" },
    h("p", {}, h("strong", { text: "This is another timeline. " }), `“${b.timeline}” in Resolve was replaced by a timeline with the same name since it was chosen here. You can look at it. Edits and renders are refused until you choose it again.`),
    h("button", { type: "button", "data-testid": "choose-again", disabled: !connected, text: "Choose this timeline",
      onclick: () => dialog("Choose this timeline", h("p", { text: `Edits from the studio will then change the timeline that is named “${b.timeline}” in Resolve now.` }), "Choose",
        async () => { await api("POST", `${base}/timeline`, { timeline: b.timeline }); reload(); }) })));
  if (shownFlash) banners.append(shownFlash);

  // ---- toolbar
  const taskSel = h("select", { id: "studio-task", "data-testid": "studio-task", onchange: e => { ST.task = e.target.value; } },
    h("option", { value: "", text: "No Production Office task" }), d.tasks.map(t => h("option", { value: t.id, selected: ST.task === t.id, text: `${t.title} (${t.status})` })));
  if (!d.tasks.some(t => t.id === ST.task)) ST.task = "";
  const handle = async (fn) => {
    try { const r = await fn(); return r; } catch (e) {
      if (e instanceof StaleNavigation) return;
      const data = e.data || {};
      if (data.stale) { flash(staleBanner(data)); reload(); return; }
      flash(errorBox(e)); reload();
    }
  };
  const after = (o) => { if (o && o.status && o.status !== "done") flash(h("div", { class: "error", role: "alert", "data-testid": "op-outcome", text: `${OP_TEXT[o.op] || o.op}: ${o.status}${o.error ? " — " + o.error : ""}` })); reload(); };
  const rev = () => ST.snap.revision;
  const toolbar = h("div", { class: "studio-toolbar", "data-testid": "studio-toolbar" },
    h("label", {}, h("span", { class: "label", text: "Work for" }), taskSel),
    h("button", { type: "button", class: "secondary", "data-testid": "add-video-track", disabled: !connected, text: "Add video track",
      onclick: () => handle(async () => after(await send({ op: "add_track", args: { kind: "video" }, expected_revision: rev() }))) }),
    h("button", { type: "button", class: "secondary", "data-testid": "add-audio-track", disabled: !connected, text: "Add audio track",
      onclick: () => handle(async () => after(await send({ op: "add_track", args: { kind: "audio" }, expected_revision: rev() }))) }),
    h("button", { type: "button", class: "secondary", "data-testid": "refresh", disabled: !connected, text: "Read Resolve now",
      onclick: () => handle(async () => { const r = await api("POST", `${base}/refresh`, {}); if (r.changed || r.view_text) flash(h("div", {}, r.changed ? externalBanner(r) : null, r.view_text ? h("p", { class: "notice small", role: "status", "data-testid": "view-note", text: r.view_text }) : null)); reload(); }) }),
    h("button", { type: "button", "data-testid": "render-open", disabled: !connected, text: "Render…", onclick: () => renderDialog(send, rev, handle, after) }),
    h("span", { class: "small muted", text: "Resolve is read on \"Read Resolve now\" and before every change (a changed timeline blocks the change and shows what changed)." }));

  const tl = timelineView(d, base, connected, handle);
  const insp = inspector(d, base, connected, send, rev, handle, after);
  const lib = await mediaLibrary(base, connected, send, rev, handle, after);
  const viewer = viewerPanel(d, base, connected, handle);
  render(head, notice, selectors, bar, identity, banners, toolbar,
    h("div", { class: "studio-grid" }, lib, h("div", { class: "studio-center" }, viewer, tl), insp),
    await assistPanel(d, base, connected),  // W3-C (assist.js)
    await timelineCheckSection(brandId, projectId),  // F4-A (footage.js)
    historyPanels(d, base, connected, handle, after));

}

function staleBanner(data) {
  return h("div", { class: "notice warn", role: "alert", "data-testid": "stale-banner" },
    h("p", {}, h("strong", { text: "Not sent: the timeline changed. " }), "Your request named revision ", h("code", { text: short(data.expected) }),
      " but the current revision is ", h("code", { text: short(data.current) }), ". Nothing was changed. Review what changed, then try again on the current timeline."),
    h("p", { class: "small", text: diffSummary(data.diff) }), diffDetail(data.diff));
}
function externalBanner(r) {
  return h("div", { class: "notice", role: "status", "data-testid": "external-banner" },
    h("p", {}, h("strong", { text: "Resolve changed outside the studio. " }), `Revision ${short(r.previous_revision)} → ${short(r.revision)}: ${diffSummary(r.diff)}.`),
    diffDetail(r.diff), h("p", { class: "small muted", text: "Only what the snapshot covers is visible: grades, effects, retime, audio levels and transitions are not." }));
}

async function registerPanel(base, connected, reload) {
  const sec = h("section", { class: "block", "data-testid": "register-panel" }, h("h2", { text: "Register a Resolve project" }),
    h("p", { class: "muted", text: "This project is not connected to Resolve yet. A registration is permanent: one Resolve project belongs to one Content Warrior project in one workspace. Only projects the bridge created are listed." }));
  if (!connected) { sec.append(h("p", { class: "empty", text: "Start the bridge in Resolve (Workspace > Scripts > cw_bridge_w3b) to register a project." })); return sec; }
  const reg = await api("GET", `${base}/registry`);
  const pick = h("select", { id: "reg-project" }, reg.projects.map(p => h("option", { value: p.bridge_project_id, text: `${p.name} (${p.bridge_project_id})` })));
  if (reg.projects.length) sec.append(h("div", { class: "st-row" }, h("label", {}, h("span", { class: "label", text: "Unregistered bridge projects" }), pick),
    h("button", { type: "button", "data-testid": "register-existing", text: "Register this project",
      onclick: () => dialog("Register Resolve project", h("p", { text: `Register ${pick.selectedOptions[0].text} to this project? This cannot be undone.` }), "Register",
        async () => { await api("POST", `${base}/bind`, { bridge_project_id: pick.value }); reload(); }) })));
  const label = h("input", { id: "reg-label", value: "film-" + new Date().toISOString().slice(0, 10), maxlength: 40 });
  const fps = h("select", { id: "reg-fps" }, ["24", "25", "30"].map(f => h("option", { value: f, selected: f === "25", text: f })));
  const size = h("select", { id: "reg-size" }, h("option", { value: "1920x1080", text: "1920×1080" }), h("option", { value: "1080x1920", text: "1080×1920" }));
  sec.append(h("h3", { text: "Or create a new Resolve project" }), h("div", { class: "st-row" },
    h("label", {}, h("span", { class: "label", text: "Name (CW-W3B- is added)" }), label), h("label", {}, h("span", { class: "label", text: "Frame rate" }), fps),
    h("label", {}, h("span", { class: "label", text: "Resolution" }), size),
    h("button", { type: "button", "data-testid": "register-create", text: "Create and register",
      onclick: () => dialog("Create a Resolve project", h("p", { text: `Creates CW-W3B-${label.value} in Resolve and registers it to this project.` }), "Create",
        async () => { const [w, hh] = size.value.split("x").map(Number); await api("POST", `${base}/bind`, { create: { label: label.value, fps: fps.value, width: w, height: hh }, request_id: newRid() }); reload(); }) })));
  return sec;
}

async function timelinePanel(base, connected, reload, send) {
  const sec = h("section", { class: "block", "data-testid": "timeline-panel" }, h("h2", { text: "Choose the timeline" }));
  if (!connected) { sec.append(h("p", { class: "empty", text: "Start the bridge to choose a timeline." })); return sec; }
  let tls = [];
  try { tls = await api("GET", `${base}/timelines`).then(r => r.timelines); } catch (e) { if (e instanceof StaleNavigation) throw e; sec.append(errorBox(e)); }
  if (tls.length) {
    const pick = h("select", { id: "tl-pick" }, tls.map(t => h("option", { value: t.name, text: t.name })));
    sec.append(h("div", { class: "st-row" }, pick, h("button", { type: "button", "data-testid": "use-timeline", text: "Use this timeline",
      onclick: async () => { try { await api("POST", `${base}/timeline`, { timeline: pick.value }); reload(); } catch (e) { sec.append(errorBox(e)); } } })));
  }
  const media = await api("GET", `${base}/media`);
  sec.append(h("h3", { text: "Or build the first timeline from imported media" }));
  sec.append(importList(media, send, reload));
  if (media.assets.length) {
    const name = h("input", { id: "et-name", value: "main", maxlength: 40 });
    const checks = media.assets.map(a => h("label", { class: "inline" }, h("input", { type: "checkbox", value: a.asset_id, checked: true }), ` ${a.file.split("/").pop()} (frames 0–${Math.min(50, parseInt(a.frames) || 50)})`));
    sec.append(h("div", { class: "st-row" }, h("label", {}, h("span", { class: "label", text: "Timeline name" }), name), ...checks,
      h("button", { type: "button", "data-testid": "build-timeline", text: "Build timeline", onclick: async () => {
        const segs = checks.map(c => c.querySelector("input")).filter(i => i.checked).map(i => { const a = media.assets.find(x => x.asset_id === i.value); return { asset_id: a.asset_id, src_in: 0, src_out: Math.min(50, parseInt(a.frames) || 50) }; });
        try { await send({ op: "build_timeline", args: { timeline: name.value, segments: segs } }); reload(); } catch (e) { sec.append(errorBox(e)); } } })));
  }
  return sec;
}

function importList(media, send, reload) {
  const todo = media.files.filter(f => !f.imported);
  if (!media.files.length) return h("p", { class: "empty small", "data-testid": "media-empty", text: `No media files in this workspace's bridge folder (${media.folder}). Copy synthetic or authorised clips there to import them.` });
  if (!todo.length) return h("p", { class: "small muted", text: "Every file in this workspace's bridge folder is imported." });
  return h("ul", { class: "st-plain st-imports", "data-testid": "import-list" }, todo.map(f => h("li", {}, h("span", { text: `${f.file} · ${(f.bytes / 1e6).toFixed(1)} MB ` }),
    h("button", { type: "button", class: "secondary st-btn", "data-import": f.file, text: "Import into Resolve",
      onclick: async (e) => { e.target.disabled = true; try { await send({ op: "import_assets", args: { files: [f.file] } }); } catch (err) { e.target.after(errorBox(err)); return; } reload(); } }))));
}

async function mediaLibrary(base, connected, send, rev, handle, after) {
  const sec = h("section", { class: "studio-panel media-lib", "data-testid": "media-library" }, h("p", { class: "kicker", text: "Media library" }));
  if (!connected) { sec.append(h("p", { class: "empty small", text: "Read from the bridge registry when the bridge is connected." })); return sec; }
  let media;
  try { media = await api("GET", `${base}/media`); } catch (e) { if (e instanceof StaleNavigation) throw e; sec.append(errorBox(e)); return sec; }
  sec.append(h("ul", { class: "st-plain st-assets" }, media.assets.map(a => h("li", { "data-asset": a.asset_id },
    h("strong", { text: a.file.split("/").pop() }), h("span", { class: "small muted", text: ` ${a.fps} fps · ${a.frames} frames · ${a.has_audio ? "audio" : "no audio"}` }),
    h("div", { class: "st-row st-tight" },
      h("button", { type: "button", class: "secondary st-btn", "data-place": a.asset_id, text: "Place…", onclick: () => placeDialog(a, send, rev, handle, after) }),
      h("button", { type: "button", class: "link small", text: "Source frame", onclick: () => { ST.preview = { kind: "source", asset: a.asset_id, frame: 0, file: a.file.split("/").pop() }; route(); } }))))));
  sec.append(importList(media, send, () => route()));
  return sec;
}

function placeDialog(a, send, rev, handle, after) {
  const s = ST.snap, frames = parseInt(a.frames) || 0;
  const tracks = trackOrder(s).filter(k => k[0] === "V").map(k => +k.slice(1)).sort((x, y) => x - y);
  const endOf = t => Math.max(0, ...itemsOf(s).filter(x => x.track === `V${t}` || x.track === `A${t}`).map(x => x.end));
  const f = { src_in: h("input", { type: "number", id: "pl-in", value: 0, min: 0 }), src_out: h("input", { type: "number", id: "pl-out", value: Math.min(frames || 25, 25), min: 1 }),
    track: h("select", { id: "pl-track" }, tracks.map(t => h("option", { value: t, text: `track ${t}` }))),
    record: h("input", { type: "number", id: "pl-rec", value: endOf(1), min: 0 }),
    media: h("select", { id: "pl-media" }, ["both", "video", "audio"].map(m => h("option", { value: m, text: m === "both" ? (a.has_audio ? "video + audio (linked)" : "video (no audio in clip)") : `${m} only` }))) };
  f.track.addEventListener("change", () => { f.record.value = endOf(+f.track.value); });
  dialog(`Place ${a.file.split("/").pop()}`, h("div", { class: "st-form" },
    h("label", {}, h("span", { class: "label", text: `Source in (frame, of ${frames})` }), f.src_in), h("label", {}, h("span", { class: "label", text: "Source out (exclusive)" }), f.src_out),
    h("label", {}, h("span", { class: "label", text: "Track" }), f.track), h("label", {}, h("span", { class: "label", text: "Timeline frame" }), f.record),
    h("label", {}, h("span", { class: "label", text: "Media" }), f.media),
    h("p", { class: "small muted", text: "Placement never overwrites: a range that overlaps an existing item, or a locked track, is refused and nothing changes." })),
  "Place", async () => {
    const o = await send({ op: "place_clip", expected_revision: rev(), args: { asset_id: a.asset_id, src_in: +f.src_in.value, src_out: +f.src_out.value, track: +f.track.value, record_frame: +f.record.value, media: f.media.value } });
    after(o);
  }).dlg.addEventListener("close", () => {});
}

function timelineView(d, base, connected, handle) {
  const s = d.snapshot, z = ST.zoom;
  const len = Math.max(s.length, 1), width = Math.ceil((len + 50) * z);
  const fps = Math.round(fpsOf(s) || 25);
  const ruler = hs("div", { class: "et-ruler", css: `width:${width}px`, "data-testid": "et-ruler", title: "Click to move Resolve's playhead here",
    onclick: e => { const r = e.currentTarget.getBoundingClientRect(); setPlayhead(base, Math.max(0, Math.min(len, Math.round((e.clientX - r.left) / z))), handle); } });
  const step = z * fps >= 60 ? 1 : z * fps * 5 >= 60 ? 5 : z * fps * 10 >= 60 ? 10 : 30;
  for (let sec = 0; sec * fps <= len + 50; sec += step) ruler.append(hs("span", { class: "tick", css: `left:${sec * fps * z}px`, text: tcOf(s, sec * fps).slice(3, 8) }));
  const rows = trackOrder(s).map(key => {
    const tr = s.tracks[key];
    const lane = hs("div", { class: "et-lane", "data-track": key, css: `width:${width}px` });
    for (const g of tr.gaps || []) lane.append(hs("div", { class: "et-gap", css: `left:${g[0] * z}px;width:${(g[1] - g[0]) * z}px`, title: `gap [${g[0]}, ${g[1]})` }));
    const ids = (s.item_unique_ids || {})[key] || [];
    tr.items.forEach((it, i) => {
      const uid = ids[i];
      const group = ST.sel ? groupOf(s, ST.sel) : [];
      const el = hs("button", { type: "button", class: ["et-item", key[0] === "A" ? "audio" : "video", uid === ST.sel ? "selected" : "", group.includes(uid) && uid !== ST.sel ? "linked" : "", it.enabled === false ? "disabled-item" : ""].join(" ").trim(),
        "data-uid": uid, "data-track": key, "data-start": it.start, "data-end": it.end, css: `left:${it.start * z}px;width:${Math.max(2, (it.end - it.start) * z)}px`,
        title: `${it.name} · ${key} [${it.start}, ${it.end}) · source ${it.source_start}–${it.source_end}`,
        onclick: () => { ST.sel = uid; route(); } }, h("span", { class: "et-name", text: it.name }));
      if (it.clip_color) el.dataset.color = it.clip_color;
      if (it.markers && Object.keys(it.markers).length) el.append(h("span", { class: "et-marker", title: "item marker", text: "◆" }));
      lane.append(el);
    });
    return h("div", { class: "tl-row", "data-track": key },
      h("div", { class: "et-head" }, h("strong", { text: key }), h("span", { class: "small muted", text: ` ${tr.name || ""}` }),
        tr.locked ? h("span", { class: "tag", text: "locked" }) : null, tr.enabled === false ? h("span", { class: "tag", text: "off" }) : null), lane);
  });
  const ph = ST.playhead != null ? hs("div", { class: "et-playhead", "data-testid": "et-playhead", css: `left:${ST.playhead * z}px` }) : null;
  const scroller = hs("div", { class: "et-scroll", "data-testid": "et-scroll" }, h("div", { class: "et-canvas", css: `width:${width}px` }, ruler, ...rows.map(r => r.lastChild), ph));
  const heads = h("div", { class: "et-heads" }, h("div", { class: "et-head et-ruler-head", text: "" }), ...rows.map(r => r.firstChild));
  rows.forEach((r, i) => { heads.children[i + 1].dataset.track = r.dataset.track; });
  const zoomTo = (nz, anchorFrame) => { const sc = document.querySelector(".et-scroll"); const keep = anchorFrame != null ? anchorFrame : sc ? sc.scrollLeft / ST.zoom : 0; ST.zoom = Math.max(0.25, Math.min(40, nz)); ST.scroll = keep * ST.zoom; route(); };
  const edges = [...new Set(itemsOf(s).flatMap(x => [x.start, x.end]))].sort((a, b) => a - b);
  const go = f => setPlayhead(base, Math.max(0, Math.min(len, f)), handle);
  const controls = h("div", { class: "et-controls", "data-testid": "et-controls" },
    h("span", { class: "small", "data-testid": "playhead-readout", text: ST.playhead != null ? `Playhead ${tcOf(s, ST.playhead)} (frame ${ST.playhead})` : "Playhead: unknown" }),
    h("button", { type: "button", class: "secondary st-btn", disabled: !connected, text: "|◀", title: "Start", onclick: () => go(0) }),
    h("button", { type: "button", class: "secondary st-btn", disabled: !connected, text: "◀◀", title: "Previous edit point", "data-testid": "prev-edit", onclick: () => go([...edges].reverse().find(e => e < (ST.playhead || 0)) || 0) }),
    h("button", { type: "button", class: "secondary st-btn", disabled: !connected, text: "−1s", onclick: () => go((ST.playhead || 0) - fps) }),
    h("button", { type: "button", class: "secondary st-btn", disabled: !connected, text: "−1", "data-testid": "step-back", onclick: () => go((ST.playhead || 0) - 1) }),
    h("button", { type: "button", class: "secondary st-btn", disabled: !connected, text: "+1", "data-testid": "step-fwd", onclick: () => go((ST.playhead || 0) + 1) }),
    h("button", { type: "button", class: "secondary st-btn", disabled: !connected, text: "+1s", onclick: () => go((ST.playhead || 0) + fps) }),
    h("button", { type: "button", class: "secondary st-btn", disabled: !connected, text: "▶▶", title: "Next edit point", "data-testid": "next-edit", onclick: () => go(edges.find(e => e > (ST.playhead || 0)) ?? len) }),
    h("button", { type: "button", class: "secondary st-btn", disabled: !connected, text: "▶|", title: "End", onclick: () => go(len) }),
    h("span", { class: "spacer" }),
    h("span", { class: "small muted", "data-testid": "zoom-readout", text: `${z} px/frame` }),
    h("button", { type: "button", class: "secondary st-btn", "data-testid": "zoom-out", text: "−", title: "Zoom out", onclick: () => zoomTo(ST.zoom / 2) }),
    h("button", { type: "button", class: "secondary st-btn", "data-testid": "zoom-in", text: "+", title: "Zoom in", onclick: () => zoomTo(ST.zoom * 2, ST.playhead) }),
    h("button", { type: "button", class: "secondary st-btn", "data-testid": "zoom-fit", text: "Fit", onclick: () => { const w = (document.querySelector(".et-scroll") || {}).clientWidth || 800; ST.scroll = 0; ST.zoom = Math.max(0.25, Math.min(40, Math.floor(w / (len + 50) * 100) / 100)); route(); } }));
  const sec = h("section", { class: "studio-panel et-timeline", "data-testid": "timeline", "data-revision": s.revision, "data-items": itemsOf(s).length, "data-tracks": trackOrder(s).length },
    h("div", { class: "et-title" }, h("p", { class: "kicker", text: `Timeline · ${s.name}` }),
      h("span", { class: "small muted", "data-testid": "revision", text: `revision ${short(s.revision)} · ${s.length} frames · ${fpsOf(s)} fps · ${s.settings.timelineResolutionWidth}×${s.settings.timelineResolutionHeight}` })),
    controls, h("div", { class: "et-body" }, heads, scroller),
    h("p", { class: "small muted", text: "Drawn from the snapshot Resolve returned for this revision. Trim, move and split by dragging belong in Resolve's own timeline; the studio reads the result back." }));
  queueMicrotask(() => { const sc = document.querySelector(".et-scroll"); if (sc && ST.scroll != null) sc.scrollLeft = ST.scroll; if (sc) sc.addEventListener("scroll", () => { ST.scroll = sc.scrollLeft; }); });
  if (ST.playhead == null && connected) api("GET", `${base}/playhead`).then(r => { if (r.frame != null) { ST.playhead = r.frame; route(); } }).catch(() => { ST.playhead = null; });
  return sec;
}

async function setPlayhead(base, frame, handle) {
  await handle(async () => {
    const r = await api("POST", `${base}/playhead`, { frame });
    ST.playhead = r.match ? frame : null;
    if (!r.match) throw new Error(`Resolve's playhead reads ${r.read_back}, not ${r.requested}`);
    route();
  });
}

function viewerPanel(d, base, connected, handle) {
  const s = d.snapshot, pv = ST.preview;
  const sec = h("section", { class: "studio-panel viewer", "data-testid": "viewer" }, h("p", { class: "kicker", text: "Preview" }),
    h("p", { class: "small", "data-testid": "viewer-note" }, h("strong", { text: "Live preview is Resolve's own viewer. " }),
      "Moving the playhead here moves it in Resolve. The studio draws no composite of its own."));
  if (pv && pv.kind === "source") {
    sec.append(h("figure", { class: "preview-figure", "data-testid": "source-preview" },
      h("img", { src: `${base}/source-frame?asset=${encodeURIComponent(pv.asset)}&frame=${pv.frame}`, alt: `Source frame ${pv.frame} of ${pv.file}` }),
      h("figcaption", { class: "small", "data-testid": "source-label", text: `Source media frame ${pv.frame} of ${pv.file}${pv.approx ? " (frame mapping approximate: clip rate differs)" : ""}. Not the edited timeline: no grade, effects, transform, composite or audio.` })));
  } else if (pv && pv.kind === "still") {
    sec.append(h("figure", { class: "preview-figure", "data-testid": "still-preview" }, h("img", { src: `${base}/stills/${pv.name}`, alt: pv.label }), h("figcaption", { class: "small", text: pv.label })));
  }
  sec.append(h("div", { class: "st-row st-tight" }, h("button", { type: "button", class: "secondary st-btn", "data-testid": "still-btn",
    disabled: !connected || !d.still_export_verified, title: d.still_export_verified ? "" : "Awaiting live verification (W3-B L9)",
    text: d.still_export_verified ? "Resolve still at playhead" : "Resolve still: not live-verified yet",
    onclick: () => handle(async () => { const r = await api("POST", `${base}/still`, { frame: ST.playhead || 0 }); if (!r.name) throw new Error("Resolve wrote no still"); ST.preview = { kind: "still", name: r.name, label: r.label }; route(); }) })));
  return sec;
}

function inspector(d, base, connected, send, rev, handle, after) {
  const s = d.snapshot;
  const sec = h("section", { class: "studio-panel inspector", "data-testid": "inspector" }, h("p", { class: "kicker", text: "Inspector" }));
  const it = itemsOf(s).find(x => x.uid === ST.sel);
  if (!it) { sec.append(h("p", { class: "empty small", text: "Select a clip in the timeline." })); return sec; }
  const group = groupOf(s, it.uid);
  const props = Object.entries(it.properties || {});
  const fpsTl = fpsOf(s);
  const row = (k, v) => h("tr", {}, h("th", { text: k }), h("td", { text: v }));
  sec.append(h("h3", { "data-testid": "insp-name", text: it.name }),
    h("table", { class: "et-kv small", "data-testid": "insp-table" },
      row("Track", it.track), row("Timeline", `[${it.start}, ${it.end}) · ${tcOf(s, it.start)} – ${tcOf(s, it.end)}`), row("Duration", `${it.duration} frames`),
      row("Source range", `${it.source_start} – ${it.source_end}`), row("Asset", it.asset_id ? `${it.asset_id} · ${(it.file || "").split("/").pop()}` : "not a registered asset"),
      row("Enabled", String(it.enabled)), row("Clip colour", it.clip_color || "none"), row("Linked", Array.isArray(it.linked) ? (it.linked.join(", ") || "none") : String(it.linked)),
      row("Item markers", String(Object.keys(it.markers || {}).length)), row("Item state", JSON.stringify(it.state)), row("Unique id", it.uid)),
    props.length ? h("details", {}, h("summary", { class: "small", text: `Properties (${props.length})` }), h("table", { class: "et-kv small" }, props.map(([k, v]) => row(k, JSON.stringify(v))))) : null);
  const srcFrame = () => {
    const inside = ST.playhead != null && ST.playhead >= it.start && ST.playhead < it.end;
    return { frame: it.source_start + (inside ? ST.playhead - it.start : 0), approx: false };
  };
  sec.append(h("div", { class: "st-row st-tight" },
    h("button", { type: "button", class: "secondary st-btn", disabled: !connected, text: "Show in Resolve viewer", onclick: () => setPlayhead(base, it.start, handle) }),
    it.asset_id ? h("button", { type: "button", class: "secondary st-btn", "data-testid": "insp-source", text: "Source frame", onclick: () => { const f = srcFrame(); ST.preview = { kind: "source", asset: it.asset_id, frame: f.frame, file: (it.file || "").split("/").pop() }; route(); } }) : null));
  const locked = (d.locks || []).includes(it.uid);  // W3-C: a CW lock protects the item from every edit path
  sec.append(h("div", { class: "st-row st-tight" }, locked ? h("span", { class: "tag", "data-testid": "insp-locked", text: "locked by you" }) : null,
    h("button", { type: "button", class: "secondary st-btn", "data-testid": "insp-lock", text: locked ? "Unlock" : "Lock (no removal, replacement or ripple move)",
      onclick: () => handle(async () => { await api("POST", `${base}/locks`, { unique_id: it.uid, locked: !locked }); route(); }) })));
  sec.append(h("h3", { text: "Remove" }), h("p", { class: "small muted", text: group.length > 1 ? `Removes the whole link group (${group.length} items: video and its audio).` : "Removes this item." }),
    h("div", { class: "st-row st-tight" },
      h("button", { type: "button", class: "secondary", "data-testid": "remove-gap", disabled: !connected, text: "Remove, leave gap", onclick: () => removeFlow(base, group, false, send, rev, handle, after) }),
      h("button", { type: "button", class: "secondary", "data-testid": "remove-ripple", disabled: !connected, text: "Ripple remove…", onclick: () => removeFlow(base, group, true, send, rev, handle, after) })));
  const opSel = h("select", { id: "rp-op" }, h("option", { value: "trim_item", text: "Trim to a new range" }), h("option", { value: "move_item", text: "Move to a new start" }), h("option", { value: "split_item", text: "Split at a frame" }));
  const a1 = h("input", { type: "number", id: "rp-a", value: it.start }), a2 = h("input", { type: "number", id: "rp-b", value: it.end });
  const l1 = h("span", { class: "label", text: "New start" }), l2 = h("span", { class: "label", text: "New end (exclusive)" });
  const sync = () => { const op = opSel.value; l1.textContent = op === "split_item" ? "Split at timeline frame" : "New start"; a2.parentElement.hidden = op !== "trim_item"; if (op === "split_item") a1.value = Math.floor((it.start + it.end) / 2); };
  opSel.addEventListener("change", sync);
  const b2 = h("label", {}, l2, a2);
  sec.append(h("h3", { text: "Explicit item replacement" }),
    h("p", { class: "small muted", text: "Resolve's API cannot trim, move or split an existing item. Do that in Resolve's timeline (read back here), or replace eligible items explicitly: they are deleted and placed again, with new identities. Grades, effects, retime, audio levels and transitions are not carried and cannot be checked." }),
    h("div", { class: "st-form" }, h("label", {}, h("span", { class: "label", text: "Operation" }), opSel), h("label", {}, l1, a1), b2),
    h("button", { type: "button", "data-testid": "replace-review", disabled: !connected, text: "Review replacement…", onclick: () => replaceFlow(base, it, opSel.value, +a1.value, +a2.value, send, rev, handle, after) }));
  queueMicrotask(sync);
  return sec;
}

async function removeFlow(base, group, ripple, send, rev, handle, after) {
  const args = { unique_ids: group, ripple };
  if (!ripple) return handle(async () => after(await send({ op: "remove_items", args, expected_revision: rev() })));
  await handle(async () => {
    const pf = await api("POST", `${base}/preflight`, { op: "remove_items", args, expected_revision: rev() });
    const imp = pf.ripple_impact;
    const ack = h("input", { type: "checkbox", id: "ripple-ack" });
    const body = h("div", { "data-testid": "ripple-impact" },
      h("p", {}, h("strong", { text: "A ripple removal is a timeline-wide edit. " }), `Every item on every track after the removed range moves left. Observed in Resolve 21.0.3 (W3-A live run); the result reports what actually moved.`),
      imp.other_tracks_shifted.length ? h("p", { class: "error", "data-testid": "other-tracks", text: `Other tracks that will shift: ${imp.other_tracks_shifted.join(", ")}` }) : h("p", { class: "small", text: "No other track has items after the removed range." }),
      h("ul", { class: "st-diff" }, imp.shifts.map(x => h("li", { text: `${x.track} ${x.name}: ${x.from} → ${x.to}` }))),
      imp.unobserved.length ? h("p", { class: "small error-text", text: `Behaviour not observed for items that straddle the removed range: ${imp.unobserved.map(x => `${x.track} ${x.name}`).join(", ")}. Resolve decides.` }) : null,
      h("label", { class: "inline" }, ack, " I confirm these shifts on every listed track"));
    const { ok } = dialog("Ripple remove", body, "Ripple remove", async () => {
      if (!ack.checked) throw new Error("Confirm the cross-track shifts first.");
      after(await send({ op: "remove_items", args, expected_revision: imp.revision, confirm: { ripple: imp.digest } }));
    });
    ok.dataset.testid = "ripple-confirm";
  });
}

async function replaceFlow(base, it, op, a, b, send, rev, handle, after) {
  const args = op === "trim_item" ? { unique_id: it.uid, new_start: a, new_end: b } : op === "move_item" ? { unique_id: it.uid, new_start: a } : { unique_id: it.uid, at: a };
  await handle(async () => {
    const disc = (await api("POST", `${base}/preflight`, { op, args, expected_revision: rev() })).replacement;
    const list = (xs) => h("ul", { class: "st-diff" }, xs.map(x => h("li", { text: x })));
    const body = h("div", { "data-testid": "replacement-disclosure", "data-eligible": String(disc.eligible) },
      disc.eligible ? h("p", {}, h("strong", { text: "Eligible. " }), disc.identity_change)
        : h("div", { class: "error", role: "alert", "data-testid": "replacement-refused" }, h("strong", { text: "Refused: this item cannot be replaced safely." }), list(disc.reasons)),
      h("p", { class: "small", text: `Link group: ${disc.group.map(g => `${g.track} ${g.name}`).join(", ")}` }),
      h("p", { class: "small", text: `New pieces: ${disc.pieces.map(p => `[${p.start}, ${p.start + p.src_out - p.src_in}) from source ${p.src_in}–${p.src_out}`).join("; ")}` }),
      h("p", { class: "small", text: "Copied and read back:" }), list(disc.copied_and_read_back),
      h("p", { class: "small", text: "NOT preserved and not verifiable (the API cannot see them):" }), list(disc.not_preserved_unverifiable));
    if (!disc.eligible) {
      const dlg = h("dialog", { class: "cw-dialog wide", "data-testid": "dialog" }, h("h3", { text: "Item replacement refused" }), body,
        h("form", { method: "dialog" }, h("button", { type: "submit", id: "dialog-cancel", text: "Close" })));
      dlg.addEventListener("close", () => dlg.remove()); document.body.append(dlg); dlg.showModal();
      return;
    }
    const ack = h("input", { type: "checkbox", id: "replace-ack" });
    body.append(h("label", { class: "inline" }, ack, " I approve replacing these items as disclosed"));
    const { ok, dlg } = dialog("Approve item replacement", body, "Replace items", async () => {
      if (!ack.checked) throw new Error("Approve the disclosure first.");
      after(await send({ op, args, expected_revision: disc.revision, confirm: { replacement: disc.digest } }));
    });
    dlg.classList.add("wide");
    ok.dataset.testid = "replace-confirm";
  });
}

function renderDialog(send, rev, handle, after) {
  const preset = h("select", { id: "rd-size" }, h("option", { value: "1920x1080", text: "1920×1080" }), h("option", { value: "1080x1920", text: "1080×1920 (fit/letterbox, not reframed)" }), h("option", { value: "1280x720", text: "1280×720" }), h("option", { value: "320x320", text: "320×320 (test)" }));
  const name = h("input", { id: "rd-name", value: `${ST.snap.name}-${short(ST.snap.revision).slice(0, 6)}`, maxlength: 60 });
  const maxs = h("input", { type: "number", id: "rd-max", value: 600, min: 5, max: 1800 });
  dialog("Render this revision", h("div", { class: "st-form" }, h("label", {}, h("span", { class: "label", text: "Size" }), preset), h("label", {}, h("span", { class: "label", text: "Output name" }), name),
    h("label", {}, h("span", { class: "label", text: "Stop after (seconds)" }), maxs),
    h("p", { class: "small muted", text: `Resolve renders revision ${short(ST.snap.revision)} to a staging folder. Only a completed render whose file passes verification (size, frame rate, frame count, H.264, audio, clean decode) becomes a deliverable. A failed or cancelled render never does.` })),
  "Render", async () => {
    const [w, hh] = preset.value.split("x").map(Number);
    after(await send({ op: "render", expected_revision: rev(), args: { output_name: name.value, width: w, height: hh, max_seconds: +maxs.value } }));
  });
}

function reconcilePanel(base, blocked, reload) {
  const out = h("div", { "data-testid": "reconcile-out" });
  return h("section", { class: "notice warn", role: "alert", "data-testid": "reconcile-panel" },
    h("p", {}, h("strong", { text: "Editing is locked: an operation's outcome is uncertain. " }), `${blocked.length} operation(s) need reconciliation. Nothing more is sent until you inspect Resolve's current state and acknowledge it.`),
    h("button", { type: "button", "data-testid": "reconcile-inspect", text: "Inspect", onclick: async () => {
      try {
        const r = await api("GET", `${base}/reconcile`);
        out.replaceChildren(h("p", { class: "small", text: `Bridge flag: ${r.bridge_flag ? r.bridge_flag.why : "none"} · current revision ${short(r.current_revision)} · state digest ${short(r.state_digest)}` }),
          ...r.uncertain_ops.map(o => h("div", { class: "small" }, h("strong", { text: `${OP_TEXT[o.op] || o.op} (${o.request_id}): ` }), o.error || "",
            o.since_pre_snapshot ? h("p", { text: `Since its pre-operation snapshot: ${diffSummary(o.since_pre_snapshot)}` }) : null, diffDetail(o.since_pre_snapshot))),
          h("button", { type: "button", "data-testid": "reconcile-ack", text: "I have reviewed Resolve's state: acknowledge", onclick: async () => {
            try { await api("POST", `${base}/reconcile`, { state_digest: r.state_digest }); reload(); } catch (e) { out.append(errorBox(e)); } } }));
      } catch (e) { out.replaceChildren(errorBox(e)); }
    } }), out);
}

// CW-PARALLEL-STUDIO-OPERATION-LINEAGE-01 (docs/PARALLEL_STUDIO_OPERATION_LINEAGE.md OL1–OL10): read-only lineage of returned
// records. Nothing here sends a request, replays, reverts or claims a live reading; values are validated and shown as text only.
const LIN_OP_RX = /^eo_[0-9a-f]{16}$/, LIN_REV_RX = /^[0-9a-f]{64}$/;
const LIN_NO_EXPECTED = { import_assets: true, build_timeline: true };
const LIN_SRC = { cw_op: "studio operation", external: "changed in Resolve", initial: "first reading" };
// LINEAGE-02 (OL11–OL17): known statuses keep their exact legacy text/class; anything else stays neutral and is never derived into a class.
const LIN_STATUS = { pending: 1, done: 1, refused: 1, failed: 1, cancelled: 1, needs_reconciliation: 1, reconciled: 1 };
const LIN_NO_OP = { external: true, initial: true };
const LIN_ISO_RX = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,9})?(Z|[+-]\d{2}:\d{2})?$/;
const LIN_STATUS_NOTE = "A recorded status alone does not show whether the request reached Resolve or what it changed.";
function linPlain(x) { return !!x && typeof x === "object" && !Array.isArray(x); }
function linLit(x, n, none) { return typeof x === "string" && x.length <= n ? x : none; }
function linStatusKey(x) { return linOwn(LIN_STATUS, x) ? x : null; }
function linStatusText(x) { return linStatusKey(x) ? x.replace("_", " ") : linLit(x, 40, "unknown status"); }
function linSrcKey(x) { return linOwn(LIN_SRC, x) ? x : null; }
function linDiffOk(d) {
  if (!linPlain(d)) return false;
  for (const k of ["added", "removed", "changed", "tracks", "settings"]) if (d[k] !== undefined && d[k] !== null && !linPlain(d[k])) return false;
  for (const k of ["added", "removed"]) for (const x of Object.values(d[k] || {})) if (!linPlain(x)) return false;
  for (const x of Object.values(d.changed || {})) if (!linPlain(x) || !linPlain(x.fields)) return false;
  for (const v of Object.values(d.tracks || {})) if (typeof v !== "string" && !linPlain(v)) return false;
  return true;
}
const LIN_CMP = { equal: "expected and resulting revisions are equal (no recorded revision change; not proof of no side effect or of an undo)",
  different: "expected and resulting revisions differ (the recorded timeline revision changed)",
  unknown: "cannot be compared (a revision is not recorded or not recognised)" };
const LIN_EMPTY = "None returned. This is the returned list, not proof that none ever existed.";
function linOwn(map, k) { return typeof k === "string" && Object.prototype.hasOwnProperty.call(map, k) ? map[k] : null; }
function linOpId(x) { return typeof x === "string" && LIN_OP_RX.test(x); }
function linRev(x) { return typeof x === "string" && LIN_REV_RX.test(x); }
function linRevText(x, none) { return linRev(x) ? x : x === null || x === undefined ? none : "unrecognised value"; }
function linTime(x, none) { return typeof x === "string" && x.length <= 64 && LIN_ISO_RX.test(x) && isFinite(Date.parse(x)) ? `${fmtDate(x)} (${x})` : none; }
function linDiff(x, source) {
  if (source === "initial") return "first reading";
  if (x === null || x === undefined) return "no diff recorded";
  return linDiffOk(x) ? diffSummary(x) : "diff not recognised";
}
function linKv(label, value, attrs) { return h("li", attrs || {}, h("strong", { text: `${label}: ` }), h("code", { text: value })); }
function linRecOp(r) {
  if (linOpId(r.op_id)) return r.op_id;
  if (r.op_id === null || r.op_id === undefined)
    return linOwn(LIN_NO_OP, r.source) ? "no studio operation" : r.source === "cw_op" ? "not recorded" : "not recorded (source unknown)";
  return "unrecognised identifier";
}
function opLineage(o, revisions, cur) {
  const id = linOpId(o.id) ? o.id : null, exp = o.expected_revision, res = o.result_revision;
  const expText = linRev(exp) ? exp : exp === null || exp === undefined
    ? (linOwn(LIN_NO_EXPECTED, o.op) ? "not recorded (none sent with this operation)" : "not recorded") : "unrecognised value";
  const cmp = linRev(exp) && linRev(res) ? (exp === res ? "equal" : "different") : "unknown";
  const linked = id ? revisions.filter(r => r && typeof r === "object" && linOpId(r.op_id) && r.op_id === id) : [];
  return h("details", { "data-testid": "op-lineage", "data-compare": cmp, "data-linked": String(linked.length) },
    h("summary", { text: "Lineage" }),
    h("ul", { class: "st-plain" },
      linKv("Operation id", id || "unrecognised identifier", { "data-k": "op-id" }),
      linKv("Timeline", linLit(o.timeline, 200, "not recorded"), { "data-k": "timeline" }),
      h("li", { "data-k": "status" }, h("strong", { text: "Recorded status: " }), h("code", { text: linStatusText(o.status) }),
        h("span", { text: ` — ${LIN_STATUS_NOTE}${o.status === "refused" ? " Refused before sending or by Resolve's bridge; the record alone does not say which." : ""}` })),
      linKv("Expected revision", expText, { "data-k": "expected" }),
      linKv("Resulting revision", linRevText(res, "not recorded"), { "data-k": "result" }),
      linKv("Finished", linTime(o.finished_at, "not finished or not recorded"), { "data-k": "finished" }),
      h("li", { "data-k": "compare", text: LIN_CMP[cmp] }),
      linRev(res) && linRev(cur) && res === cur
        ? h("li", { "data-k": "snapshot", text: "The resulting revision equals the stored snapshot CW last read; this is not a live reading, not a revert and not a replay authorisation." }) : null),
    linked.length
      ? h("ul", { class: "st-plain", "data-testid": "op-linked" }, linked.map(r => h("li", { "data-rev-op": r.op_id },
          h("span", { text: `${linOwn(LIN_SRC, r.source) || "source not recorded"} · ` }), h("code", { text: linRevText(r.prev_revision, "none") }), " → ",
          h("code", { text: linRevText(r.revision, "none") }), h("span", { text: ` · ${linDiff(r.diff, r.source)}` }))))
      : h("p", { "data-testid": "op-linked-none", text: "No linked revision record among the returned revisions (the list is capped; this does not mean no change happened)." }));
}

function historyPanels(d, base, connected, handle, after) {
  const cur = d.snapshot.revision;
  const revList = Array.isArray(d.revisions) ? d.revisions : [];
  const ops = h("table", { class: "ops-table small", "data-testid": "op-history" }, h("tr", {}, ["When", "Operation", "Status", "Detail", "Recovery"].map(t => h("th", { text: t }))),
    d.ops.map(o => {
      const pending = o.status === "pending";
      const detail = [o.error || "", o.result && o.result.ripple_check ? (o.result.ripple_check.matches_prediction ? "observed shift = prediction" : "observed shift differs from prediction") : "",
        o.result && o.result.identity_changed ? `ids ${o.result.identity_changed.old.length}→${o.result.identity_changed.new.length} (new identities)` : "",
        o.result && o.result.revert_check ? (o.result.revert_check.restored ? "timeline restored to the earlier revision" : "timeline NOT restored to the earlier revision") : "",
        o.result && o.result.verification ? `verification: ${Object.values(o.result.verification.checks || {}).every(Boolean) ? "passed" : "failed"}` : "",
        o.result && o.result.view_text || "",
        o.task_id ? `task ${o.task_id}` : ""].filter(Boolean).join(" · ");
      const sk = linStatusKey(o.status);
      return h("tr", { "data-op": o.id, "data-status": sk || linLit(o.status, 40, "unknown") }, h("td", { text: fmtDate(o.created_at) }),
        h("td", { text: linOwn(OP_TEXT, o.op) || linLit(o.op, 60, "unknown operation") }),
        h("td", {}, h("span", { class: `tag op-${sk || "unknown"}`, text: linStatusText(o.status) })), h("td", {}, h("span", { text: detail }), opLineage(o, revList, cur)),
        h("td", {}, h("span", { class: "muted", text: o.recovery }),
          o.op === "place_clip" && o.status === "done" && o.result_revision === cur && connected ? h("button", { type: "button", class: "secondary st-btn", "data-testid": "revert", text: "Revert placement",
            onclick: () => handle(async () => after(await api("POST", `${base}/ops`, { request_id: newRid(), op: "revert_placement", args: { op_id: o.id }, expected_revision: cur }))) }) : null,
          o.status === "needs_reconciliation" && /outcome unknown/.test(o.error || "") && connected ? h("button", { type: "button", class: "secondary st-btn", text: "Check outcome (resend identical request)",
            onclick: () => handle(async () => { const r = await api("POST", `${base}/ops/${o.id}/resend`, {}); ST.flash = h("p", { class: "notice small", role: "status", "data-testid": "outcome-text", text: r.text }); route(); }) }) : null,
          pending && o.op === "render" ? h("button", { type: "button", class: "secondary st-btn", "data-testid": "render-check", text: "Check render progress", onclick: () => route() }) : null,
          pending && o.op === "render" ? h("button", { type: "button", class: "secondary st-btn", "data-testid": "render-cancel", text: "Cancel render",
            onclick: () => handle(async () => { await api("POST", `${base}/ops/${o.id}/cancel`, {}); route(); }) }) : null));
    }));
  const revs = h("ul", { class: "st-plain st-revs small", "data-testid": "revision-history" }, revList.map(r => h("li", { "data-source": linSrcKey(r.source) || linLit(r.source, 40, "unknown") },
    h("span", { class: `tag src-${linSrcKey(r.source) || "unknown"}`, text: linOwn(LIN_SRC, r.source) || "source not recorded" }),
    ` ${fmtDate(r.created_at)} · ${linLit(r.timeline, 200, "timeline not recorded")} · ${short(linRev(r.prev_revision) ? r.prev_revision : null)} → ${short(linRev(r.revision) ? r.revision : null)} · ${linDiff(r.diff, r.source)}`,
    r.source === "external" && linDiffOk(r.diff) ? h("details", {}, h("summary", { text: "What changed" }), diffDetail(r.diff)) : null,
    h("details", { "data-testid": "rev-lineage" }, h("summary", { text: "Revision record" }), h("ul", { class: "st-plain" },
      linKv("From", linRevText(r.prev_revision, "none"), { "data-k": "from" }), linKv("To", linRevText(r.revision, "none"), { "data-k": "to" }),
      linKv("Operation", linRecOp(r), { "data-k": "op" }))))));
  const dels = h("div", { "data-testid": "deliverables" }, d.deliverables.length ? d.deliverables.map(x => h("article", { class: "st-deliv", "data-deliverable": x.id },
    h("h3", { text: x.file_name }), h("p", { class: "small muted", text: `${fmtDate(x.created_at)} · revision ${short(x.revision)} · ${(x.bytes / 1e6).toFixed(2)} MB · sha256 ${x.sha256.slice(0, 16)}…${x.task_id ? ` · task ${x.task_id}` : ""}` }),
    h("p", { class: "small", text: `Verified: ${x.verification.width}×${x.verification.height}, ${x.verification.fps} fps, ${x.verification.frames} frames (expected ${x.verification.expected.frames}), ${x.verification.codec}, audio streams ${x.verification.audio_streams}, clean decode ${x.verification.checks.decode_clean}` }),
    h("div", { class: "small-player" }, h("video", { controls: true, preload: "metadata", src: `${base}/deliverables/${x.id}/video` })),
    h("a", { class: "button secondary", href: `${base}/deliverables/${x.id}/download`, download: x.file_name, text: "Download" })))
    : h("p", { class: "empty small", text: "No verified deliverables yet. Failed or cancelled renders never appear here." }));
  const evs = h("ul", { class: "st-plain small", "data-testid": "events" }, d.events.map(e => h("li", { text: `${fmtDate(e.created_at)} · ${e.kind.replace("_", " ")} · ${e.actor} · ${JSON.stringify(e.detail).slice(0, 160)}` })));
  return h("div", { class: "studio-history" },
    h("section", { class: "block" }, h("h2", { text: "Operations" }), h("p", { class: "small muted", "data-testid": "op-history-note", text: `${d.ops.length} operation record(s) returned, newest first. The server returns at most 100, so older records may be omitted; no total is given. ${LIN_STATUS_NOTE} "Refused" covers requests CW stopped before sending and refusals returned by Resolve's bridge. Outcomes are never rewritten; an uncertain one is reconciled, not erased.` }),
      d.ops.length ? null : h("p", { class: "empty small", "data-testid": "op-history-empty", text: LIN_EMPTY }), ops),
    h("section", { class: "block" }, h("h2", { text: "Deliverables" }), dels),
    h("section", { class: "block" }, h("h2", { text: "Revision history" }), h("p", { class: "small muted", "data-testid": "revision-history-note", text: `${revList.length} revision record(s) returned, newest first. The server returns at most 100, so older records may be omitted; no total is given.` }),
      revList.length ? null : h("p", { class: "empty small", "data-testid": "revision-history-empty", text: LIN_EMPTY }), revs),
    h("section", { class: "block" }, h("h2", { text: "Studio events" }), h("p", { class: "small muted", "data-testid": "events-note", text: `${d.events.length} event(s) returned, newest first. The server returns at most 50, so older events may be omitted; no total is given.` }),
      d.events.length ? null : h("p", { class: "empty small", "data-testid": "events-empty", text: LIN_EMPTY }), evs));
}
