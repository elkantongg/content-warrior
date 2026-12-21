# CW-PARALLEL-STORAGE-ACCOUNTING-01 — honest storage accounting on the Storage page (parallel, UNTESTED)

Parallel package under founder delegation `042fd97`; instruction main `e8bdddc` (task written against `ccd6ca0`), issue #41.
Source only, **UNTESTED**. Not a release, not an acceptance, not merged, not a benchmark. Q12, F4-B.1 and historical regression
`c751c2b` 1,071/1,072 remain FAILED; Mac regression and SUPPLEMENT-02 BLOCKED; F4-E not authorised. Fictional data only. No server,
schema, API, quota, admission, scan, deletion or media change. Independent of every other unmerged parallel branch.

## Audit (main `e8bdddc`, before code)
- `storagePage` (`cw/web/app.js`) makes one `GET /api/storage?workspace={ws}` and draws: "Used of quota" (`usage.total`), originals,
  analysis, free disk (reserve), a two-segment bar (originals, analysis) and the legend "Dark: originals · light: analysis outputs".
- `store.bytes_in` returns `originals + analysis + board_images = total`, where `board_images` is every `picture_files` row in state
  `present` (F4-C.1 originals and copies). The page omits `board_images`: nonzero moodboard pictures count against the quota and the total
  but are invisible in the breakdown and the bar. The lede says "What the reference library uses".
- `h_storage` reads `storage_breakdown()` and `workspace_bytes()` in separate connections: the per-workspace list and the global figures
  can differ under concurrent writes; no atomic snapshot is claimed. Per-workspace figures are originals + analysis only (assets), no
  board images, and no per-workspace quota exists. Project/asset detail is returned for the requested workspace only (W1.5).
- `scan` is `media.measure_storage` at startup: `scanned_at` (UTC ISO, milliseconds), `unaccounted` (first 200 items: `area` ∈
  boards/media/analysis, `name`, `bytes`), `unaccounted_count`, `unaccounted_bytes`. It is not live, not part of the quota, and nothing is
  deleted. Actual admission (`media.Space`) also counts held and temporary space and other guards at job start.

## Criteria (fixed before code)
- **SA1** One fetch only: the page uses the response it already loaded. No new request, timer, poll, storage, scan, download, delete,
  rescan or other action. Pure local helpers next to `storagePage`; no shared formatter or other function changed.
- **SA2** Every byte/count field is accepted only as a nonnegative safe integer; anything else (missing, negative, fractional, string,
  NaN, Infinity, > 2^53−1) is "unknown", never shown as 0 and never drawn. A valid 0 is shown as 0.
- **SA3** Global usage shows three parts — original videos, analysis outputs, moodboard picture files (originals and copies) — each with
  human-readable size and exact bytes, and states whether they add up to the reported total. If a part or the total is unknown, or the
  sum differs from the total, no bar is drawn and the mismatch is stated with both figures; no part or "other" category is invented.
- **SA4** Bar: drawn only when the three parts reconcile and the quota is a positive valid integer. Three labelled segments
  (`data-st-part`), widths proportional to the larger of quota and usage; `role=img` with an `aria-label` giving each part and the quota
  in text; a text legend with values. Zero quota, unknown quota or unknown usage → no bar and a stated reason.
- **SA5** Quota line: used of quota, remaining or excess (over quota) in exact bytes; over quota is stated plainly.
- **SA6** Disk: current reported free disk and reserve shown separately from the quota, with the margin above the reserve or the deficit
  below it, and the recorded per-analysis output cap. Stated as reported when the page loaded, not a guarantee of admission and not
  permission to run or delete; admission also counts held and temporary space when a job starts.
- **SA7** By workspace: labelled "original videos + analysis only; moodboard pictures are not broken down by workspace; not a
  per-workspace quota". Each valid row (`br_`+16 hex, unique, string name) shows its subtotal; invalid or duplicate rows are not shown and
  counted. Sum of valid workspace subtotals is compared with global originals and analysis separately; a difference is labelled as two
  separately read figures, with no correction.
- **SA8** Detail only for the active workspace: projects/references render only under the row whose validated id equals the validated
  `state.ws`. Other rows never render project or reference data, even if a malformed response includes it. Project (`pr_`+16 hex) and
  reference (`as_`+16 hex) ids must be valid and unique; only valid ones get the existing `data-storage-asset` and the exact scoped link
  `#/brand/{b}/project/{p}/asset/{a}`; invalid rows are counted, not linked. Project subtotals are checked against their references.
- **SA9** Startup scan: exact recorded `scanned_at` (strict `YYYY-MM-DDTHH:MM:SS.mmm+00:00`, valid calendar date) plus local display,
  labelled "measured once at startup; not a live scan; not part of the quota". Missing scan, malformed scan and valid empty scan are
  distinct. Count reported vs listed (list capped at 200), bytes reported vs listed. Only valid entries (known area, bounded string name,
  valid bytes) are listed as literal text; never a link, path or extra data.
- **SA10** Existing selectors and text kept: `data-testid=storage`, `storage-total`, `no-delete` (notice text unchanged),
  `unaccounted`, `data-storage-ws`, `data-storage-asset`, existing order of workspaces, projects and references. No new cleanup advice.
- **SA11** All values are written with `textContent`; injected HTML in names stays text.
- **SA12** Unparseable response (not an object) shows a stated error, not a partial page with zeros.

## Verification authored (not executed)
`tests/test_parallel_storage_accounting_browser.py`, on the F4-C.2/F4-C.1 harness (real server subprocess, headless Chrome, fictional
workspaces A and B). Board pictures come from the real HTTP upload route with synthetic PNG bytes; references are the F4-C.1
`App.reference` store fixture (rows + one synthetic frame file; no video analysed). One `unknown.bin` in `boards/` before server start
gives a real startup scan. Synthetic malformed responses are built in the test and passed to the page helper in memory, never served.

## Results (source only, UNTESTED)
- Branch `claude/epic-carson-1mnxe0` from exact main `e8bdddc` (instruction commit). Criteria `6052475149df95b5b8faa2217bb155ef1e9fb7c8` before source `d311feb39acb96f8dfdaea6b0fc84a86316852ce` (`cw/web/app.js`:
  `storagePage` now fetches once and draws `storageView`; local `st*` helpers adjacent), tests `bfb64c0dd625f1f00385b421d7daf77528b9f832`; report = branch head.
- 8 test methods authored (`Real` S1–S3, `Synthetic` S4–S8), **0 executed**: no syntax check, discovery, browser or test run (default 0 runtime;
  no admission evidence in this cloud routine). Existing tests and inventory pin 1,012 unchanged. Not accepted.
- Limits: (1) `test_w1c_browser.test_d_storage_view` counts `[data-storage-asset]` against every asset in the response; it still holds for
  well-formed responses only, by design (invalid rows are no longer drawn). (2) The third bar segment's stripe is set from JS (no CSS change in
  scope); visual appearance unverified. (3) S1 request attribution counts one `/api/storage` GET and tolerates the existing `PUT
  /api/workspace-state` route bookkeeping plus other GETs the app makes on navigation; it cannot prove no incidental GET. (4) Workspace
  subtotal checks compare figures read in separate DB connections; a "differ" label can be legitimate concurrency and is worded so. (5) The
  existing no-delete notice is kept verbatim, including its existing "remove folders yourself only after a backup" sentence; no new cleanup
  advice was added. Whether to reword it is a founder/reviewer decision. (6) `stTime` accepts only the store's `+00:00` millisecond shape.
