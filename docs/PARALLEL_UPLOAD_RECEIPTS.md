# CW-PARALLEL-UPLOAD-RECEIPTS-01 — trustworthy reference upload receipts (parallel, UNTESTED)

Parallel package under founder delegation `042fd97`; instruction main `bd258e5` (task written against `591adb8`), issue #46.
Source only, **UNTESTED**. Not a release, not an acceptance, not merged, not a benchmark. Q12, F4-B.1 and historical regression
`c751c2b` 1,071/1,072 remain FAILED; Mac regression and SUPPLEMENT-02 BLOCKED; F4-E not authorised. Fictional data only. No server,
schema, API, store, upload, analysis or route change. Independent of every other unmerged parallel branch (storage `e6d0c35`/`0c9ef6a`,
measurement provenance, brand lineage, direction history, studio, timeline, production, overview, pinned, versions, freshness).

## Audit (main `bd258e5`, before code)
- `referencesPage` already makes one scoped `GET …/assets` and one scoped `GET …/uploads` (with limits) in parallel, then calls
  `uploadHistory(uploads)`. `uploadHistory` drops every `completed` record, titles `receiving` and `failed` together "Uploads that did not
  complete", says "These never became assets. Nothing partial is kept" even while a record is still `receiving`, and prints
  `received_bytes of declared_bytes` as if live.
- `store.list_uploads(b, p, limit=20)`: latest ≤ 20 rows for that brand+project, `ORDER BY created_at DESC`. Fields: `id` (`up_`+16 hex),
  `brand_id`, `project_id`, `original_filename`, `declared_bytes`, `received_bytes` (0 at start; written only at a terminal transition),
  `state` ∈ receiving/completed/failed, `error` (≤ 500 chars), `asset_id`, `created_at`, `finished_at` (UTC ISO, milliseconds, `+00:00`).
- `complete_upload` inserts the asset (with reciprocal `upload_id`, same brand/project, `bytes`) and marks the upload completed with
  `received_bytes = asset.bytes` and `asset_id`, in one transaction. `fail_upload` / `recover_interrupted` mark failed, never completed;
  `asset_id` stays null. The two GETs are separate snapshots: a record can legitimately change between them.
- Accepted W1b B1/B3/B9/B10/B11/B15 and W1.5 W4 evidence is historical; not rerun here.

## Criteria (fixed before code)
- **UR1** Read-only: uses only the `assets` and `uploads` arrays `referencesPage` already fetched. No new request, timer, poll, storage,
  upload/cancel/retry action, deletion or cleanup advice. `uploadZone`, `waitForJob`, `assetCard`, `contextFor`, shared formatters and the
  router are unchanged; helpers are local and adjacent to `uploadHistory`.
- **UR2** Panel always present (`data-testid=upload-history`), titled as recent upload receipts, stating: at most the 20 most recent
  records for this project as returned when the page loaded, in returned order; not all history, not live progress, not analysis outcome.
  Shows returned count, shown count and unreadable count. A valid empty list says so; a missing or non-array list is "could not be read",
  never "none".
- **UR3** Row validity: object; `id` `up_`+16 lowercase hex; `brand_id`/`project_id` equal to the active page scope; `state` one of the
  three; `original_filename` a nonempty string. Raw ids are counted across the whole returned list (including malformed rows) before
  filtering; every row whose id appears more than once is excluded. Excluded rows are counted, never drawn. Unknown state is excluded.
- **UR4** Display cap: at most 20 rows drawn; extra returned rows are not drawn and are flagged as more than the server's documented limit.
- **UR5** States: `receiving` — "Recorded as receiving; not finished when this page loaded. Not a promise of completion; bytes are not
  live progress." No claim about partial data. `failed` — "Recorded as failed" with the existing stored reason as text only (≤ 500
  chars; missing reason stated as not recorded); no retry or cleanup advice; no asset link. `completed` — "Ingest receipt: the file was
  stored as a reference asset. Not analysis and not approval."
- **UR6** Bytes: declared and received accepted only as nonnegative safe integers; otherwise "unknown", never 0. Exact bytes shown with
  the human-readable size. `received > declared` flagged. For `receiving`, received is labelled as recorded at last write, not progress.
- **UR7** Timestamps: started and finished shown only when the strict store shape `YYYY-MM-DDTHH:MM:SS.mmm+00:00` with a real calendar
  date; otherwise "unknown". `finished_at` present on `receiving`, or `finished_at` earlier than `created_at`, is flagged.
- **UR8** Completed link: exactly one existing scoped link `#/brand/{b}/project/{p}/asset/{a}` only when: the upload is completed;
  `asset_id` is `as_`+16 hex; exactly one returned asset row has that id (asset ids counted across all raw asset rows); that asset has the
  same brand/project as the page and `upload_id` equal to this upload id; no other returned upload claims that asset id and no other asset
  claims this upload id; `received_bytes` equals asset `bytes` (both valid). Otherwise no link and the reason is stated (asset not in the
  returned library, inconsistent association, byte mismatch); the two GETs are separate snapshots, so this is labelled, not corrected.
  `failed`/`receiving` rows carrying an `asset_id` are flagged inconsistent, never linked.
- **UR9** Text only: every value written with `textContent`; names, errors and ids with HTML stay literal. No raw paths beyond the
  stored fields; ids shown as text.
- **UR10** Existing contracts: `data-testid=upload-history` and `data-upload-state` on each drawn row are kept; library cards, links and
  route behaviour unchanged. Valid receiving/failed rows remain visible.

## Verification authored (not executed)
`tests/test_parallel_upload_receipts_browser.py`, on the F4-C.1/storage harness (real server subprocess, headless Chrome, fictional
workspaces A and B). Upload and asset rows are a deterministic STORE FIXTURE (rows written directly; a synthetic 16-byte file; no real
upload or analysis executed). Malformed responses are SYNTHETIC: built in the test and passed to the page helper in memory, never served.

## Results (source only, UNTESTED)
- Branch `claude/epic-carson-n2me0h` from exact main `bd258e5` (instruction commit). Criteria `59b1da51862387d204222300d36a41df3aea5510` before source
  `b1a8eec157720966783b18be8450bbc4964f78b2` (`cw/web/app.js`: `referencesPage` passes the already-fetched assets and scope to `uploadHistory`; local `ur*` helpers
  adjacent), tests `c8e6469448c8076b3fc5b28e62142b50520e673c`; report = branch head.
- 8 test methods authored (`Real` R1–R2, `Synthetic` S1–S6), **0 executed**: no syntax check, discovery, browser or test run (default 0
  runtime; no admission evidence in this cloud routine). Existing tests and inventory pin 1,012 unchanged. Not accepted.
- Limits: (1) R1 compares the panel with a second GET after rendering; that equality holds only because the store-fixture rows are static,
  not as a same-response capture. (2) R1's "no new request on interaction" filter ignores non-API GETs; it cannot prove no incidental GET.
  (3) Failed-reason text is the existing stored error, shown as before (now capped at 500 chars); it is not reworded or sanitised beyond
  text-only rendering. (4) The panel is now always present (also for an empty or all-completed list) and the title changed from "Uploads that
  did not complete"; no existing test asserts the old title or absence. (5) Visual appearance unverified. (6) `urTime` accepts only the
  store's `+00:00` millisecond shape. (7) `referencesPage` itself still uses `assets.length`; a non-array assets response fails there as
  before (outside scope); the receipt helper's non-array handling is reachable only in memory.

## CW-PARALLEL-UPLOAD-RECEIPTS-02 — single bounded correction (issue #48; criteria fixed before code)
Authority `042fd97`; instruction `d1b16e9` (main on `228a165`). Branch `claude/epic-carson-69b9si` from exact report parent `17952ca` (PR #47);
no other branch integrated; instruction copied, main not merged. Dedup before work: no open PR, branch or commit for RECEIPTS-02 found.
Same scope as UR1: `referencesPage` call, `uploadHistory` and adjacent `ur*` helpers only. Supersedes UR2/UR3/UR4/UR5 (completed text)/UR8
where they conflict; UR1, UR6, UR7, UR9, UR10 kept.
- **RC1** Completed text split: a completed row whose link gate passes says "Ingest receipt: recorded completed and matched to the reference
  asset below. Not analysis and not approval." When the gate fails it says "Recorded as completed, but the receipt could not be matched to a
  reference asset in this page's snapshots" plus the reason; never "the file was stored", never "failed". Snapshot caveat kept.
- **RC2** Scope first: `uploadHistory` validates `b`/`p` as primitive strings `br_`/`pr_`+16 lowercase hex. Malformed scope fails closed:
  no rows, no ids, no href; panel states the scope could not be confirmed (`data-ur-list=scope`).
- **RC3** Link gate (all required): state completed; `id`/`asset_id` primitive strings of canonical shape; exactly one upload row (raw, whole
  array) claims the asset id; exactly one asset row (raw) has that id and exactly one asset row claims this upload id; asset `id`, `upload_id`,
  `brand_id`, `project_id` strictly equal (strings) to the upload and page scope; `declared_bytes`, `received_bytes`, asset `bytes` all safe
  integers > 0 and equal; `created_at` and `finished_at` valid with finish ≥ start; `error` null/absent. Each failing condition is named
  (unknown, zero, mismatch, invalid time, conflicting error). No new measurement or approval asserted.
- **RC4** Failed and receiving never link; unknown vs valid 0 preserved (UR6). A completed row's own declared/received unknown, zero or
  mismatch is also flagged on the row.
- **RC5** Raw bound: the first 20 raw slots are the candidate rows (strictly the returned order). Raw slots 21+ are never drawn even when
  earlier slots are unreadable. Upload id, upload→asset and asset→upload counts are taken over the entire supplied arrays (including
  malformed and over-cap rows); a duplicate beyond the cap still excludes / unlinks. Counters: returned, in first 20, shown, unreadable
  within first 20, over-cap; all shown explicitly including 0 on a valid empty list (`data-ur-*` attributes).
- **RC6** Text bounds: `original_filename` drawn at ≤ 200 chars with control characters replaced; stored failure reason ≤ 500 chars, control
  characters replaced (existing reason kept, no new error data). Literal text only.
- **RC7** No new request, timer, storage, action, route or backend change; existing selectors (`upload-history`, `data-upload-state`,
  `data-upload-id`, `data-ur-*`) and returned order kept.
- **Tests authored (RC-T):** R1/R2 kept with real fixture scope; S1–S6 updated to canonical `br_`/`pr_` ids; new cases: malformed/coerced scope
  and ids, declared/received/asset unknown, zero and mismatch, missing/foreign/duplicate association (never categorical completion or link),
  missing/impossible terminal times and conflicting error, valid record still linkable; raw overflow with unreadable early row and duplicate
  beyond cap; exact zero counters; receiving/failed received 0 vs unknown; literal name/error with control chars; no new request.

### Results RC (source only, UNTESTED)
- Criteria `f5245020f6b0e227ef0e18c297e2ee55960223a8` before source `a5ba752e619312add3fb1c8d295bb2a06b3cb742` (`cw/web/app.js` `ur*` helpers and `uploadHistory` only);
  tests `de74c7c941daf58f7cd46afe3fa123bbdddff061`; report = branch head.
- 12 methods authored (R1–R2, S1–S10; S7–S10 new; S1/S2/S5 extended), **0 executed**: no syntax check, discovery, browser or test run
  (default 0 runtime; no admission in this cloud routine). Existing tests and inventory pin 1,012 unchanged. Not accepted.
- Limits: (1) R1 second-GET equality still relies on static fixture rows, not a same-response capture. (2) Control-character replacement
  covers C0/C1 only; bidi controls (e.g. U+202E) are not replaced. (3) Snapshot divergence between the two GETs is labelled, not resolved.
  (4) `referencesPage` still uses `assets.length` (non-array assets fails there, outside scope). (5) Appearance unverified. (6) Counter line
  is now always shown with explicit zeros; title/hint wording changed. Single correction used; any residual finding needs founder direction.
