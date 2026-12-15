"use strict";
// F4-A (docs/F4A_ACCEPTANCE.md): footage check, gap report and timeline check. Shown on Production; the timeline check also in the
// Editing studio. Reading a page starts nothing: an inspection and a Resolve read each need their own click. No timer.
// Uses app.js helpers (h, api, route, fmtDate, errorBox, StaleNavigation).

const GAP_TEXT = { no_footage: "No footage", source_missing: "File missing", source_changed: "File changed", link_conflict: "Check the link",
  not_inspected: "Not inspected", unreadable: "Cannot be read", range_outside_source: "Range past clip end", range_too_short: "Range too short",
  format_review: "Format needs review", unconfirmed: "Confirm the file", unknown: "Cannot be judged", compatible: "Technically compatible" };
const FILE_TEXT = { inspected: "Inspected", not_inspected: "Not inspected", changed: "File changed", stale: "Inspect again", missing: "File missing",
  unreadable: "Cannot be read", too_large: "Too large" };
const RATE_TEXT = { constant_measured: "constant (all timestamps)", constant_in_sample: "constant in the part that was read", variable_measured: "variable",
  variable_indicated: "possibly variable", inconclusive: "could not be established", unknown: "not established" };
const BASIS_TEXT = { measured: "measured", calculated: "calculated", inferred: "indication", unavailable: "not available" };
const PROP_ROWS = [["container", "Container"], ["major_brand", "File brand"], ["video_codec", "Video codec"], ["video_profile", "Profile"], ["pixel_format", "Pixel format"],
  ["duration_s", "Duration (s)"], ["video_duration_s", "Video duration (s)"], ["frame_count", "Frames"], ["container_width", "Container width"], ["container_height", "Container height"],
  ["sample_width", "Sample description width"], ["sample_height", "Sample description height"], ["coded_width", "Coded width"], ["coded_height", "Coded height"],
  ["width", "Stream width"], ["height", "Stream height"], ["clean_aperture", "Clean aperture"], ["contradictions", "Contradictions"],
  ["rotation", "Rotation (°)"], ["pixel_aspect", "Pixel shape"], ["display_width", "Shown width"], ["display_height", "Shown height"], ["orientation", "Orientation"],
  ["nominal_frame_rate", "Nominal rate (fps)"], ["average_frame_rate", "Average rate (fps)"], ["video_streams", "Video streams"], ["audio_streams", "Audio streams"],
  ["audio_codec", "Audio codec"], ["audio_sample_rate", "Sample rate (Hz)"], ["audio_channels", "Channels"], ["audio_layout", "Channel layout"],
  ["color_primaries", "Colour primaries"], ["color_transfer", "Colour transfer"], ["color_space", "Colour matrix"], ["color_range", "Colour range"], ["bit_depth", "Bit depth"],
  ["hdr", "HDR"], ["dolby_vision", "Dolby Vision"], ["bytes", "Size (bytes)"], ["sha256", "SHA-256"]];

function footAct(fn) {  // an error stays beside the button that caused it
  return async e => {
    const btn = e.currentTarget, row = btn.parentElement; btn.disabled = true;
    row.querySelectorAll(".error").forEach(x => x.remove());
    try { await fn(); route(); } catch (err) { if (err instanceof StaleNavigation) return; btn.disabled = false; row.append(errorBox(err)); }
  };
}

function fileSummary(f) {
  const P = f.inspection && f.inspection.properties;
  if (!P || f.state !== "inspected") return f.reason || "";
  const v = k => P[k].value, t = f.inspection.timing || {};
  return [`${v("display_width") ?? v("width")}×${v("display_height") ?? v("height")} ${v("orientation") || "shape unknown"}`, v("duration_s") == null ? "duration unknown" : `${(+v("duration_s")).toFixed(2)} s`,
    `${v("average_frame_rate") ?? "?"} fps, rate ${RATE_TEXT[t.state] || "not established"}`, v("video_codec"), v("audio_streams") ? `sound ${v("audio_sample_rate") ?? "?"} Hz, ${v("audio_channels") ?? "?"} ch` : "no sound"].join(" · ");
}

function fileDetails(f) {
  const ins = f.inspection;
  if (!ins || !ins.properties) return null;
  const t = ins.timing || {};
  const cell = x => x.value === null ? "—" : String(x.value);
  return h("details", { "data-testid": `foot-details-${f.ref}` }, h("summary", { class: "small", text: f.state === "inspected" ? "All properties" : "Earlier properties (no longer confirmed)" }),
    h("table", { class: "et-kv small" }, h("tbody", {}, PROP_ROWS.filter(([k]) => ins.properties[k]).map(([k, label]) => h("tr", { "data-prop": k, "data-basis": ins.properties[k].basis },
      h("th", { scope: "row", text: label }), h("td", { text: cell(ins.properties[k]) }), h("td", { class: "muted", text: `${BASIS_TEXT[ins.properties[k].basis]}: ${ins.properties[k].source}` }))),
    h("tr", { "data-prop": "frame_rate_state", "data-basis": t.basis }, h("th", { scope: "row", text: "Frame rate is" }), h("td", { text: RATE_TEXT[t.state] || "—" }),
      h("td", { class: "muted", text: `${BASIS_TEXT[t.basis] || ""}: ${t.skipped || `${t.packets} timestamps${t.median_interval_ms ? `, ${t.min_interval_ms}–${t.max_interval_ms} ms apart` : ""}`}` })))),
    (t.rates || []).length ? h("ul", { class: "list small", "data-testid": `foot-rates-${f.ref}` }, t.rates.map(r => h("li", { text: `${r.fps} fps: ${r.method} (${r.limit})` })),
      h("li", { text: `${t.one_rate ? "All agree within 0.1 %." : `Not one number: ${t.rate_range[0]}–${t.rate_range[1]} fps, depending on the method.`} ${t.rate_note}` })) : null,
    h("p", { class: "small muted", text: `Inspected ${fmtDate(ins.created_at)} · ${ins.inspector} · source: ${f.source === "upload" ? "uploaded reference" : "studio media folder"}` }));
}

async function footageSection(b, p) {
  const base = `/api/brands/${b}/projects/${p}/production`;
  const d = await api("GET", `${base}/footage`);
  const inspect = f => h("div", {}, h("button", { class: "button secondary small", type: "button", "data-testid": `inspect-${f.ref}`, onclick: footAct(() => api("POST", `${base}/footage/inspect`, { source: f.source, ref: f.ref })), text: f.unconfirmed ? "Confirm file" : "Inspect file" }));
  const files = h("section", { class: "block", "data-testid": "foot-files" }, h("h2", { text: "Footage check" }), h("p", { class: "small muted", text: d.notice }),
    d.files.length ? h("table", { class: "sop" }, h("thead", {}, h("tr", {}, ["File", "State", "Technical facts", ""].map(x => h("th", { scope: "col", text: x })))),
      h("tbody", {}, d.files.map(f => h("tr", { "data-file": f.ref, "data-state": f.state },
        h("th", { scope: "row" }, h("div", { text: f.file_name }), h("div", { class: "small muted", text: f.source === "upload" ? "uploaded reference" : f.imported_as ? "in Resolve" : "in the media folder" })),
        h("td", {}, h("span", { class: `tag foot-${f.state}`, text: f.unconfirmed ? "Confirm the file" : FILE_TEXT[f.state] })),
        h("td", { class: "small" }, fileSummary(f), fileDetails(f)),
        h("td", {}, f.state === "missing" || f.state === "too_large" || f.state === "inspected" || f.state === "unreadable" ? null : inspect(f))))))
      : h("p", { class: "empty", text: "No footage yet. Put clips in this workspace's media folder (shown in the Editing studio) or upload a reference. No plan is needed to check a file." }),
    d.files_total > d.files.length ? h("p", { class: "notice small", text: `${d.files_total - d.files.length} more files not shown.` }) : null);
  const r = d.report, n = r.totals;
  const gap = h("section", { class: "block", "data-testid": "foot-gaps" }, h("h2", { text: "Gap report" }));
  if (!r.available) gap.append(h("p", { class: "empty", text: r.reason }));
  else {
    gap.append(h("p", { class: "small", "data-testid": "gap-totals", text: Object.keys(GAP_TEXT).filter(k => n[k]).map(k => `${n[k]} ${GAP_TEXT[k].toLowerCase()}`).join(" · ") || "The plan has no shots yet." }),
      h("p", { class: "small muted", text: `Plan ${r.plan.number} (${r.plan.status}). ${r.note}` }));
    if (r.shots.length) gap.append(h("table", { class: "sop" }, h("thead", {}, h("tr", {}, ["Shot", "Result", "Why"].map(x => h("th", { scope: "col", text: x })))),
      h("tbody", {}, r.shots.map(s => h("tr", { "data-gap-shot": s.shot_id, "data-status": s.status },
        h("th", { scope: "row" }, h("div", { text: s.subject || s.shot_id }), h("div", { class: "small muted", text: `${s.shot_id} · planned ${s.planned_s === null ? "length not set" : `${s.planned_s} s`}` })),
        h("td", {}, h("span", { class: `tag gap-${s.status}`, text: GAP_TEXT[s.status] })),
        h("td", { class: "small" }, s.selected ? h("div", { class: "muted", text: `${s.file ? s.file.ref : ""} frames ${s.selected.src_in}–${s.selected.src_out}${s.selected.seconds === null ? "" : ` (${s.selected.seconds.toFixed(2)} s)`}` }) : null,
          s.findings.length ? h("ul", { class: "list small" }, s.findings.map(f => h("li", { "data-finding": f.status, text: f.text }))) : "The declared checks passed."))))));
  }
  return [files, gap];
}

async function timelineCheckSection(b, p) {
  const base = `/api/brands/${b}/projects/${p}/production/timeline-check`;
  const sec = h("section", { class: "block", "data-testid": "tl-check" });
  draw(await api("GET", base));
  return sec;

  function draw(d) {
    const out = h("div", {});
    const run = (fn) => async e => {  // keeps the live reading on screen instead of reloading the stored one
      const btn = e.currentTarget; btn.disabled = true; out.replaceChildren();
      try { draw(await fn()); } catch (err) { if (err instanceof StaleNavigation) return; btn.disabled = false; out.replaceChildren(errorBox(err)); }
    };
    const read = h("button", { class: "button secondary", type: "button", "data-testid": "tl-read", onclick: run(() => api("POST", base, {})), text: "Read Resolve and compare" });
    sec.dataset.result = d.available ? d.result : "unavailable";
    sec.replaceChildren(h("h2", { text: "Timeline check" }), h("p", { class: "small muted", text: "Compares the plan with the timeline chosen in the Editing studio. Reads only; nothing is changed." }));
    if (!d.available) return sec.append(h("p", { class: "empty", "data-testid": "tl-reason", text: d.reason }), d.timeline ? read : "", out);
    const c = d.counts;
    sec.append(h("p", { "data-testid": "tl-summary" }, h("strong", { text: d.result === "matches" ? "No open differences. " : d.result === "incomplete" ? "No differences found, but not everything could be checked. " : `${c.open} difference${c.open === 1 ? "" : "s"} to look at. ` }),
        `${c.intended ? `${c.intended} marked as intended. ` : ""}${c.unknown ? `${c.unknown} unknown.` : ""}`),
      h("p", { class: "small muted", "data-testid": "tl-read-state", text: `${d.timeline} · revision ${d.revision.slice(0, 10)} · plan ${d.plan.number} (${d.plan.status}). ${d.read.text} (${fmtDate(d.read.at)})` }),
      h("p", { class: "small muted", text: `${d.assembly ? `Assembled by Content Warrior from plan ${d.assembly.plan_number}; ${d.assembly.unchanged_since ? "unchanged since" : "edited since"}. ` : "Not assembled by Content Warrior: shots are compared with their footage links. "}Changes read: ${d.history.changed_in_resolve} made in Resolve, ${d.history.studio_operations} from the studio. ${d.note}` }));
    if (d.discrepancies.length) sec.append(h("ul", { class: "list", "data-testid": "tl-diffs" }, d.discrepancies.map(x => h("li", { "data-kind": x.kind, "data-intended": String(!!x.intended) },
      x.text, " ", x.intended ? h("span", { class: "tag", text: "intended" }) : null, " ",
      h("span", { class: "small muted", text: x.since === "later" ? "changed after assembly " : x.since === "assembly" ? "already so when assembled " : "" }),
      x.uncertain && !x.intended ? null : h("button", { class: "link", type: "button", "data-testid": `tl-mark-${x.kind}`, onclick: run(() => api("POST", `${base}/marks`, { digest: x.digest, intended: !x.intended, revision: d.revision })), text: x.intended ? "Not intended after all" : "This is intended" })))));
    if (d.unknown.length) sec.append(h("h3", { text: "Could not be checked" }), h("ul", { class: "list small", "data-testid": "tl-unknown" }, d.unknown.map(x => h("li", { "data-unknown": x.what, text: x.text }))));
    if (d.notes.length) sec.append(h("ul", { class: "list small muted", "data-testid": "tl-notes" }, d.notes.map(x => h("li", { text: x.text }))));
    sec.append(h("p", { class: "small muted", "data-testid": "tl-not-compared", text: `Never compared, so check these in Resolve: ${d.not_compared.join(", ")}.` }));
    const cut = Object.entries(d.truncated);
    if (cut.length) sec.append(h("p", { class: "notice small", text: `Not everything is shown: ${cut.map(([k, n]) => `${k} (${n} in total)`).join(", ")}.` }));
    sec.append(read, out);
  }
}
