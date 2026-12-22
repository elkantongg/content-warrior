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
    sec.append(tlProvenance(d), tlShots(d), read, out);  // parallel TC1–TC9: read-only, rebuilt by each draw
  }
}

// CW-PARALLEL-TIMELINE-CHECK-TRACE-01 (docs/PARALLEL_TIMELINE_CHECK_TRACE.md TC1–TC10; TRACE-02 TC11–TC14): what was compared, shot by shot. Read-only.
// Only own-property allowlists, typed values and literal text; anything else is shown as unavailable or unknown.
const TL_HEX64 = /^[0-9a-f]{64}$/, TL_SHOT = /^sh_[0-9a-z]{4,16}$/, TL_PLAN_ID = /^pl_[0-9a-f]{16}$/;
// TRACE-02 TC12: a display bound for the opaque Resolve timeline id, not a grammar: 1–200 characters, no path separator or control character.
const TL_UID_BAD = /[\/\\\u0000-\u001f\u007f]/;
const TL_PLAN_STATUS = { draft: "draft", approved: "approved", superseded: "superseded" };
const TL_FROM = { assembly: "the assembly", link: "its current footage link" };
const TL_TRACE = { found: "found", missing: "missing", untraceable: "untraceable" };
const TL_RESULT = { matches: "matches", differs: "differs", unknown: "unknown" };
function tlPick(map, v) { return typeof v === "string" && Object.prototype.hasOwnProperty.call(map, v) ? v : "unknown"; }
function tlInt(v, min) { return Number.isSafeInteger(v) && v >= min ? v : null; }
function tlSecs(v) { return typeof v === "number" && Number.isFinite(v) && v >= 0 ? `${v.toFixed(2)} s` : "—"; }
function tlText(v) { return typeof v === "string" && v.length && v.length <= 200 ? v : null; }
function tlUid(v) { return tlText(v) !== null && !TL_UID_BAD.test(v) ? v : null; }
// TRACE-02 TC14: the reading is of the timeline chosen in the studio and matches its own revision.
function tlEstablished(id) { return id.snapshot_verified === true && id.chosen_timeline === true; }

function tlProvenance(d) {
  const pl = d.plan && typeof d.plan === "object" ? d.plan : {}, id = d.identity && typeof d.identity === "object" ? d.identity : {};
  const rd = d.read && typeof d.read === "object" ? d.read : {};
  const num = tlInt(pl.number, 1), prev = tlInt(pl.revision, 1), st = tlPick(TL_PLAN_STATUS, pl.status);
  const live = rd.live === true ? "live" : rd.live === false ? "stored" : "unknown";
  const ver = id.snapshot_verified === true ? "verified" : id.snapshot_verified === false ? "not_verified" : "unavailable";
  const chosen = id.chosen_timeline === true ? "chosen" : id.chosen_timeline === false ? "replaced" : "unknown";
  const same = id.same_timeline_as_assembly === true ? "same" : id.same_timeline_as_assembly === false ? "different"
    : id.same_timeline_as_assembly === null ? "not_established" : "unknown";
  const est = tlEstablished(id) ? "established" : "not_established";
  const row = (k, v, attr) => h("tr", attr || {}, h("th", { scope: "row", text: k }), h("td", { text: v }));
  return h("table", { class: "small", "data-testid": "tl-provenance", "data-read": live, "data-verified": ver, "data-chosen": chosen, "data-same-assembly": same,
      "data-identity": est },
    h("caption", { class: "muted", text: "What was compared (read-only)" }),
    h("tbody", {},
      row("Plan id", typeof pl.id === "string" && TL_PLAN_ID.test(pl.id) ? pl.id : "unavailable"),
      row("Plan", `plan ${num ?? "unavailable"}, revision ${prev ?? "unavailable"}, ${st === "unknown" ? "unrecognised status" : TL_PLAN_STATUS[st]}`, { "data-plan-status": st }),
      row("Timeline revision", typeof d.revision === "string" && TL_HEX64.test(d.revision) ? d.revision : "unavailable"),
      row("Resolve timeline id", tlUid(id.timeline_unique_id) ?? "unavailable"),
      row("Assembly revision", typeof id.assembly_revision === "string" && TL_HEX64.test(id.assembly_revision) ? id.assembly_revision
        : id.assembly_revision === null ? "none recorded" : "unavailable"),
      row("Reading", { live: "live read from Resolve", stored: "stored reading (Resolve may have changed since)", unknown: "unknown" }[live]),
      row("Reading checked against its revision", { verified: "verified", not_verified: "not verified", unavailable: "unavailable" }[ver]),
      row("Timeline chosen in the studio", { chosen: "this timeline", replaced: "replaced since it was chosen", unknown: "unknown" }[chosen]),
      row("Same timeline as the assembly", { same: "same", different: "different timeline with the same name", not_established: "cannot be established",
        unknown: "unknown" }[same]),
      row("Identity of the compared timeline", est === "established" ? "established: a verified reading of the timeline chosen in the studio"
        : "not established: matches below are unconfirmed", { "data-identity-row": est })));
}

function tlShots(d) {
  const wrap = h("div", { "data-testid": "tl-shots-block" }, h("h3", { text: "Shot by shot" }),
    h("p", { class: "small muted", text: "Clips are matched to shots by inference. The comparison is technical: not a judgement of quality and not an approval." }));
  if (!Array.isArray(d.shots)) return wrap.append(h("p", { class: "empty", "data-testid": "tl-shots-none", "data-why": "unavailable", text: "Shot detail is not available in this report." })), wrap;
  if (!d.shots.length) return wrap.append(h("p", { class: "empty", "data-testid": "tl-shots-none", "data-why": "zero", text: "The plan has no shots to compare." })), wrap;
  const id = d.identity && typeof d.identity === "object" ? d.identity : {}, sure = tlEstablished(id);
  wrap.append(h("table", { class: "small", "data-testid": "tl-shots" },
    h("thead", {}, h("tr", {}, ["Shot", "Planned", "Measured", "Clips matched", "Expected from", "Trace", "Matching", "Comparison"].map(t => h("th", { scope: "col", text: t })))),
    h("tbody", {}, d.shots.map(s => {
      s = s && typeof s === "object" ? s : {};
      const sid = typeof s.shot_id === "string" && TL_SHOT.test(s.shot_id) ? s.shot_id : null, sub = tlText(s.subject);
      const from = s.expected_from === null ? "none" : tlPick(TL_FROM, s.expected_from), tr = tlPick(TL_TRACE, s.trace), res = tlPick(TL_RESULT, s.result);
      const amb = s.ambiguous === true ? "ambiguous" : s.ambiguous === false ? "inferred" : "unknown", n = tlInt(s.on_timeline, 0);
      // TRACE-02 TC13: a plain technical match needs every fact behind it; the server value is kept as data-server-result.
      const basis = from === "assembly" ? id.same_timeline_as_assembly === true : from === "link" ? id.same_timeline_as_assembly !== false : false;
      const confirmed = sid !== null && tr === "found" && amb === "inferred" && sure && basis;
      const shown = res === "matches" && !confirmed ? "matches_unconfirmed" : res;
      return h("tr", { "data-shot": sid, "data-trace": tr, "data-from": from, "data-matching": amb, "data-result": shown, "data-server-result": res },
        h("td", { text: sid ? (sub ? `${sid} · ${sub}` : sid) : "—" }), h("td", { text: tlSecs(s.planned_s) }), h("td", { text: tlSecs(s.actual_s) }),
        h("td", { text: n === null ? "—" : String(n) }),
        h("td", { text: from === "none" ? "nothing linked (cannot be traced)" : from === "unknown" ? "unknown" : TL_FROM[from] }),
        h("td", { text: tr }), h("td", { text: { ambiguous: "ambiguous: fits another shot too", inferred: "inferred", unknown: "unknown" }[amb] }),
        h("td", { text: shown === "matches_unconfirmed" ? "matches (unconfirmed)" : TL_RESULT[res] }));
    }))));
  return wrap;
}
