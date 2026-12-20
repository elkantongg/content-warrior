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

# CW-PARALLEL-STUDIO-OPERATION-LINEAGE-02 — bounded correction (source only, UNTESTED)
Instruction `3a63246` (issue #27), continuing exact `71fe471` (PR #26). OL1–OL10 stand except where OL13 replaces the inaccurate OL9 refusal
sentence. Scope: `historyPanels` and local `lin*` helpers in `cw/web/studio.js`, the lineage test module, this doc, PROGRESS, Claude handover.

## Audit (before code)
- `cw/editing.py` `_outcome`: any non-200/non-ok bridge answer that is not 500 or uncertain is recorded `refused` **after** the request was
  sent (W3-B F7: a GUI edit then `add_track` → bridge 409 revision mismatch → `refused` op, refresh logs an `external` revision). Refusals
  "nothing was sent" exist too (`BridgeDown`, render admission). CW's own stale preflight (`expected_revision` older than CW's latest,
  ~l.951) raises before `_insert`: no op row and no bridge request (F7 asserts the request count and journal unchanged).
- `observe`: the first reading of a timeline is stored `initial` even when an operation made it (e.g. `build_timeline`), so a valid op id
  with source `initial` is legitimate. `external` rows carry no op id. Other sources are not produced by the server.
- LINEAGE-01 `real_project` placed on track 2 without adding V2 (Studio.studio builds V1/A1 only). W3-B F16 places on V1 at frame 150
  (free after the 0–100 build).

## Criteria (fixed before code)
- **OL11** Status cell: a known status (pending/done/refused/failed/cancelled/needs_reconciliation/reconciled, own-key) keeps its exact
  tag text, `op-<status>` class and `data-status`. Any other value: class `op-unknown`, tag text the literal string if it is a string of
  ≤40 chars, else "unknown status"; `data-status` the literal string or "unknown". Recovery gating and payloads unchanged.
- **OL12** Lineage adds "Recorded status" with: a status alone does not show whether the request reached Resolve or what it changed;
  `refused` adds "refused before sending or by Resolve's bridge; the record alone does not say which". Never inferred from error text.
- **OL13** Operations note: "<n> operation record(s) returned, newest first. The server returns at most 100, so older records may be
  omitted; no total is given." plus the OL12 status/transmission sentence; no "never sent". Revision/event notes: "may be omitted" (100/50).
  An empty returned list says "None returned. This is the returned list, not proof that none ever existed."
- **OL14** Revision source: own-key `cw_op`/`external`/`initial` keep exact tag text and `src-<source>` class; anything else gets tag
  "source not recorded", class `src-unknown`, `data-source` literal string ≤40 chars or "unknown"; never "first reading".
- **OL15** Revision record "Operation": valid op id → the id; none with `external`/`initial` → "no studio operation"; none with `cw_op` →
  "not recorded"; none with unknown source → "not recorded (source unknown)"; anything else → "unrecognised identifier". Operation lineage
  joins only on exact valid `op_id`, independent of source. Linked rows show the source label or "source not recorded" (no `String()`).
- **OL16** Diff summary in revision lines and linked rows: `initial` source → "first reading"; a diff whose `added`/`removed`/`changed`/
  `tracks`/`settings` are absent or plain objects with the shapes `diffSummary`/`diffDetail` read → the existing `diffSummary` text; null
  or absent otherwise → "no diff recorded"; anything else → "diff not recognised". The external "What changed" details render only for
  such a valid diff; `diffSummary`/`diffDetail` themselves are unchanged.
- **OL17** Times shown in lineage only when a string ≤64 matching ISO `YYYY-MM-DDTHH:MM:SS(.fraction)?(Z|±HH:MM)?` and `Date.parse` is
  finite. Timeline labels (lineage and revision line): string ≤200 else "not recorded". Operation name: own-key `OP_TEXT` label, else the
  literal string, else "unknown operation".
- **OL18** No new request, control, link, storage, timer or shared-helper change; disclosure stays native `<details>`.

## Focused tests (preregistered, authored only)
L1 real: V1 placement at free frame 150 (F16 args) with exact pre/post revisions, recorded link, `done`, Revert placement shown and the
snapshot-equality label while the result is current. L2 real: same placement, then a CW stale preflight with the old revision (409, no
op row, bridge count unchanged), then a GUI edit and a bridge-refused `add_track` (409, `refused` op, external revision without op id,
journal unchanged); placement no longer current → no Revert, no snapshot label; refused row says before-or-by-bridge. L3 real: details
open/close state and zero fetch/bridge requests. L4 real: same-workspace project switch, then `switchWorkspace(B)` and B project: rows
scoped. L5 synthetic (labelled browser-only rewrite): exact join vs equal/prefix/unrelated; unknown/inherited/non-string source/status;
malformed timestamps and nested diff; empty lists and 100/50 caps; failed/pending/cancelled/reconciled/needs_reconciliation/render rows
with recovery controls asserted present/absent by the unchanged gating, never clicked. L6 static: new helpers contain no `api(`, `fetch`,
`onclick`, `setTimeout`, `localStorage` or `innerHTML`, and `diffSummary`/`diffDetail` are byte-identical to main `3a63246`.

## Results LINEAGE-02 (source only, UNTESTED)
- Criteria OL11–OL18 `3c3e655dd0cd7d43581400331dc79e3e6da255ba` before code `7f2eec6074725912bb19a165833c24b9be170332` (`historyPanels`
  and local `lin*` helpers only; `diffSummary`/`diffDetail`/`short`, studioPage, recovery handlers/payloads and backend unchanged); tests
  `a50e55dfae569b1d27c7d9760b9f99509c6db384` (module rewritten: 6 methods — L1–L4 real endpoint, L5 synthetic, L6 static in a separate
  class that needs no Chrome). **0 executed**: no syntax check, discovery, browser or test run (bounds). Pin 1,012 unchanged.
- Untested expectations to confirm on first isolated run: the fake bridge's journal does not grow on a revision-mismatch refusal (L2); a
  `build_timeline` first reading may carry its op id (L1 accepts either); the in-page `api` wrapper persists across `switchWorkspace` (L4).
- Limits: events rows (`e.kind.replace`, `JSON.stringify`) and fmtDate on legacy `created_at` are not hardened (outside OL scope); the
  recorded status cannot say whether a refusal happened before or after sending, so the page says so instead of guessing; synthetic L5
  rows are not internally consistent server snapshots (`blocked` stays real); caps are the server's fixed limits, truncation is not detectable.
- Future isolated evidence prerequisites: Chrome + FAKE Resolve per `tests/w3b_fixture.py`, verified admission, separate approval; run
  this module alone, keep failed runs.
