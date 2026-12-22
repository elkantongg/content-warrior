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

## CW-PARALLEL-STORAGE-ACCOUNTING-02 — correction criteria (fixed before code)
Instruction main `591adb8` (review of `0c9ef6a`, issue #43). Continues exact parent `0c9ef6a5582a9e961af0cd6edb67ee1c198479c7` (PR #42) on
`claude/epic-carson-c699cn`; no other unmerged package, no merge. Scope: `storagePage`/adjacent `st*` helpers, this doc, the existing parallel
test module, PROGRESS and Claude handover. SA1–SA12 stay binding except where SC tightens them.
- **SC1 Identity before payload.** Duplicate ids are counted over every object row carrying a string id, *before* name/field filtering. A row
  is shown only if it is an object, its id is valid and occurs exactly once, and its own fields are readable; every row sharing an id with
  another row (valid or malformed) is excluded and counted. Applies to workspaces, projects and references.
- **SC2 References unique across the active workspace.** A reference id is counted across all reference rows of all project rows of the
  active workspace; an id appearing in two projects (or twice) is excluded everywhere and counted, never linked.
- **SC3 Missing ≠ empty.** A missing or non-array `brands`, `projects` (active workspace only) or `assets` list is "could not be read", never
  `[]`: no "No references", no matched zero, no subtotal check. A valid empty list is complete. An array with only unreadable rows says how
  many could not be read, never "No references stored".
- **SC4 Workspace reconciliation.** When `brands` is an array and every row is readable (including a valid empty array), the sum of
  workspace subtotals is compared with global originals and analysis separately (a valid empty list against nonzero globals is "differ").
  Otherwise "not checked", with the reason. Other workspaces (no detail by design) are not reconciled internally.
- **SC5 Active project subtotal.** When the active workspace's `projects` is an array with every row readable, the sum of project
  subtotals is compared with that workspace's own returned originals and analysis (`st-ws-projects-*`); otherwise "not checked". Each
  project's reference check runs only when its `assets` is a fully readable array; otherwise "not checked". No board-image attribution.
- **SC6 Scan cap.** At most the first 200 entries of `unaccounted` are considered or displayed; any extra entries are flagged
  (`data-scan-overflow`) and counted as excluded, not trusted.
- **SC7 Scan states.** `empty` only with a valid timestamp, count 0, bytes 0 and a valid empty list. Invalid/missing timestamp, list or
  count/bytes is `partial` (never "None found"). With all valid: listed valid count > reported count, listed bytes > reported bytes, a
  complete listing (reported count ≤ 200, every entry readable, none excluded) whose count or bytes differ from the reported values, or
  count 0 with bytes ≠ 0 (or vice versa) is `mismatch`, stated plainly with both figures; listed sum of an empty valid list is 0, of an
  unreadable list unknown. No new paths or links; names stay literal text with the existing bounds.
- **SC8 Notice.** `data-testid=no-delete` keeps "Nothing is deleted automatically" and "Deleting references is not built yet"; the legacy
  manual folder-removal sentence is removed and no other cleanup action, instruction or permission is added.
- **SC9 S1 disk assertion.** Free disk is volatile; the test compares the displayed free bytes with the body of the page's own
  `/api/storage` response captured via CDP (`Network.getResponseBody`) if the harness exposes it, else only checks the displayed values
  are exact integers and that the stated reserve margin/deficit equals displayed free − displayed reserve. No equality claimed across two
  independent requests.
- **SC7a (amendment, before code, nothing run).** "or vice versa" in SC7 is withdrawn: a nonzero count with 0 bytes is legitimate (empty
  files are counted by `measure_storage`). Only count 0 with bytes > 0 is impossible on its own.

## CW-PARALLEL-STORAGE-ACCOUNTING-02 — results (source only, UNTESTED)
- Branch `claude/epic-carson-c699cn` descends from exact `0c9ef6a` (PR #42); instruction main `591adb8` read, not merged in. Criteria
  SC1–SC9 `e50a6cdcad1f7fb6b5d00c0bd41e8ffdfd175870`, amendment SC7a `277444957084dedb5458f9516448359670b83cf8` (both before code), source `eb2b88db2192c77295d489ee76b2b7bd04bd429a` (`cw/web/app.js`
  `st*` helpers and the no-delete text only), tests `799856fe02ffd771cb031698ac393d97bc22168f`; report = branch head.
- Source: `stIds`/`stUnique` count ids over every object row before filtering; `stWorkspaces`, `stProjects` separate missing/non-array
  from valid empty and from all-unreadable, reconcile valid empty lists, add the active-workspace project check (`st-ws-projects-*`),
  and count reference ids across all active-workspace projects; `stScan` caps at 200 (`data-scan-overflow`), adds `partial`/`mismatch`
  states; the notice drops the manual folder-removal sentence.
- Tests: 4 new methods (S9–S12; S9–S11 contain 14 subtests); S1 disk compares the page's own CDP-captured response, else internal margin
  arithmetic only; S1 notice and SC5 real check; S7 bad entries moved inside the 200 cap and expects `partial` for its invalid date.
  12 methods authored in the module, **0 executed**: no syntax check, discovery, browser or test run (default zero runtime; no admission
  evidence in this cloud routine). Old accepted tests and inventory pin 1,012 unchanged. Not accepted.
- Limits: (1) If Chrome has evicted the response body, S1 falls back to internal arithmetic without saying so in the result; the fallback
  can mask a capture failure. (2) A reference row excluded for an id clash also hides its legitimate twin; this is the intended
  conservative behaviour, not a correction. (3) Project subtotal checks still compare figures from one DB read only; workspace vs global
  remains two reads. (4) A listed-unreadable scan entry with otherwise consistent totals is `found` with the unreadable count stated.
  (5) Third bar segment styling and all browser behaviour unverified.
