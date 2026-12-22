# CW-PARALLEL-STUDIO-OPERATION-LINEAGE-01 — operation lineage in the Editing studio history (parallel, UNTESTED)

Parallel package under founder delegation `042fd97`; instruction `5cbe4a8` (handover entry dated 2026-12-21, base main `3c1f875`), issue #25.
Source only, **UNTESTED**. Not a release, not an acceptance, not merged. Q12, F4-B.1 and historical regression `c751c2b` 1,071/1,072
remain FAILED. Synthetic/fictional data and the FAKE Resolve only. No backend, schema, API, bridge or Resolve change.

## Audit (main `5cbe4a8`, before code)
- `cw/editing.py` `overview`: `ops` = `SELECT * FROM edit_ops … ORDER BY created_at DESC, id LIMIT 100` through `_op_row` (args,
  confirmation, result parsed; `recovery` text added); `revisions` = `edit_revision_log` id/timeline/revision/prev_revision/source/op_id/
  diff/created_at, `ORDER BY id DESC LIMIT 100`; `events` `LIMIT 50`. No totals or completeness indicator are returned.
- `edit_ops.id` is `eo_` + 16 hex (CHECK); `status` ∈ pending/done/refused/failed/cancelled/needs_reconciliation/reconciled;
  `expected_revision`, `result_revision`, `finished_at` nullable. `import_assets`/`render` are "Not a timeline change".
- Refusals (`_finish(…, "refused")`) are recorded without a bridge request ("nothing was sent"), so "Every request sent to Resolve"
  overstates the list (it also contains refused-before-send rows) and ignores the 100-row cap.
- `cw/web/studio.js` `historyPanels` shows when/operation/status/detail/recovery; no op id, no full expected/result revision, no join
  to revision records. Revision history shows 10-char hashes and external diff details only.

## Criteria (fixed before code)
- **OL1** Each operation row keeps its stable `data-op`/`data-status`, cell order, status tag and every recovery control exactly as before.
  A native `<details data-testid=op-lineage>` is appended to the Detail cell; it carries no button, link, input or handler and
  opening/closing it issues no request.
- **OL2** Inside it: op id shown only when it matches `^eo_[0-9a-f]{16}$` (else "unrecognised identifier"); timeline as literal text
  (string ≤200 chars, else "not recorded"); finished time only for a parseable ISO string (else "not finished / not recorded").
- **OL3** Expected revision: exact 64-hex in full; `null`/absent → "not recorded" ("none sent with the request" for `import_assets` and
  `build_timeline`, which take none); any other value → "unrecognised value". Never phrased as refused or sent.
- **OL4** Resulting revision: exact 64-hex in full, `null`/absent → "not recorded", other → "unrecognised value".
- **OL5** Comparison (`data-compare`): `equal` only when both are valid and identical → "expected and resulting revisions are equal (no
  recorded revision change; not proof of no side effect or of an undo)"; `different` when both valid and unequal; `unknown` otherwise.
- **OL6** Linked revision records: only returned revisions whose `op_id` is a valid op id and `===` this op's id (no time, name or prefix
  match). Each shows source label, full from/to revision (64-hex or "none"/"unrecognised value") and the existing `diffSummary`. No raw
  args, confirmation or result JSON, no path or media URL. None returned → "No linked revision record among the returned revisions
  (the list is capped; this does not mean no change happened)".
- **OL7** If the resulting revision is valid and equals `d.snapshot.revision` → "equals the stored snapshot CW last read; not a live
  reading, not a revert or replay authorisation". Nothing else is said about live state.
- **OL8** Revision history: order, source tags, external "What changed" details unchanged; each item gains a native details with full
  revision/prev (validated) and, when present and valid, the op id; external and first-reading records say "no studio operation".
- **OL9** Wording: Operations note says the list shows returned records (count shown, at most 100 newest operations; refused requests
  were never sent); revision history and events headings state returned counts and caps (100 / 50). No "full history" or server total.
- **OL10** Neutral handling: unknown statuses/sources keep their raw value only via `textContent`; labels from own-key lookups; no
  `innerHTML`; no new action, link, filter, fetch, storage or timer. Deliverables, video, download, events and recovery unchanged.

## Focused tests (`tests/test_parallel_studio_lineage_browser.py`, preregistered)
Real endpoint over the FAKE Resolve first (studio build, import, place_clip with exact expected/result hashes and a matching revision;
a GUI edit then a stale `add_track` → refused with an external revision and no op id); then a browser-only `synthetic_state` rewrite
(labelled; not server evidence) for equal hashes, unknown/malformed fields, similar timestamps/prefixes, unknown status and caps.
Asserts: exact full hashes; op_id joins exact only; equal vs different vs unknown; snapshot-equality label; cap wording; recovery and
status unchanged; zero fetches when toggling details; redraw on a different project; no markup from hostile strings. Writes no
evidence files. Pin 1,012 unchanged (new module only).

## Results (source only, UNTESTED)
- Criteria `9ae10f6` before code `58baad7` (`cw/web/studio.js` `historyPanels` plus local `lin*`/`opLineage` helpers only; studioPage,
  timeline view, viewer, render, recovery actions and backend untouched); tests `5e3540f` (`tests/test_parallel_studio_lineage_browser.py`,
  4 methods: 3 real endpoint L1–L3, 1 synthetic L4). **0 executed**: no syntax check, discovery, browser or test run (bounds: default 0
  runtime without separately verified admission). Pin 1,012 unchanged.
- Limits: legacy row text is unchanged, so a non-`external`/`cw_op` source still shows the legacy "first reading" tag beside the new
  validated details; legacy fields (`status.replace`, `diffSummary`) still assume strings/objects; the Detail cell now holds a span plus the
  details element (its textContent includes lineage text). Synthetic L4 values are not internally consistent server snapshots. Cap text
  states the server's fixed limits from `cw/editing.py`; it cannot tell whether a returned list was actually truncated.
