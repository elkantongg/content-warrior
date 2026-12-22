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

# CW-PARALLEL-STORAGE-ACCOUNTING-02 — single bounded correction (source only, UNTESTED)

Issue #43; instruction main `591adb86720c08ae9c10d4e966ce29ab865d210f`; same delegation `042fd97`. Parent: exact report
`0c9ef6a5582a9e961af0cd6edb67ee1c198479c7` (PR #42, base `e8bdddc`), continued linearly on `claude/epic-carson-10a9ia`; no other
unmerged package integrated. Scope: `storagePage` and adjacent `st*` helpers in `cw/web/app.js`, this document, the existing parallel test
module, progress and the Claude handover. No API, schema, store, media, CSS, admission, route or shared helper change. SA1–SA12 stand; the
rules below tighten them and are fixed before code.

## Correction criteria (fixed before code)
- **SB1 List states.** Every list (`brands`, a project's `projects`, a project's `assets`, the scan list) is one of: *unknown* (missing,
  null or not an array), *empty* (a valid empty array), *complete* (every row readable and unambiguous) or *incomplete* (some rows not
  shown). "No references stored" appears only for a valid empty `brands` array. A sum over an unknown or incomplete list is never shown as
  a matched figure or as zero.
- **SB2 Global reconciliation.** When `brands` is complete or empty, the workspace subtotals (an empty list sums to 0) are compared with the
  global originals and analysis separately; if unknown or incomplete, the comparison is stated as unchecked with the reason.
- **SB3 Ambiguity before validation.** Duplicate ids are counted over the raw rows (any row carrying that id string, whatever its other
  fields) before name or payload validation; every row with a duplicated id is excluded and counted. Reference ids must be unique across all
  projects of the active workspace: an id repeated in two projects is excluded in both (no two conflicting links).
- **SB4 Active-workspace subtotal.** When the active workspace's `projects` list is complete (or a valid empty list), the sum of its project
  originals and analysis is compared with that workspace's returned subtotal, separately; unknown/incomplete is stated as unchecked. A
  project whose `assets` is unknown says its references could not be read and shows no match. No board-image attribution.
- **SB5 Scan list cap.** At most the first 200 entries of the supplied list are considered; any entries beyond 200 are never shown and are
  flagged with their count as exceeding the reported cap. Unreadable entries within the first 200 are counted separately.
- **SB6 Scan field states.** Missing/invalid `scanned_at`, list, count and bytes are each named. "None found" only when the timestamp is
  valid, count 0, bytes 0 and the list a valid empty array; an invalid timestamp with 0/0/[] says the measurement is incomplete.
- **SB7 Scan contradictions.** Flag `data-scan-check="mismatch"` when: readable listed entries exceed the reported count; listed bytes exceed
  reported bytes; the list is complete (all readable, no overflow) with count ≤ 200 but listed count ≠ count; or listed count equals the
  reported count and listed bytes ≠ reported bytes. A listed sum over a list with unreadable/overflow entries is labelled "readable listed
  entries only"; an unknown list gives an unknown listed sum, distinct from a valid empty 0. No new path, link or scan; existing bounded
  `area/name` text (analysis names may contain one `/` as the server emits) only.
- **SB8 Notice.** `data-testid=no-delete` stays: no automatic deletion and deletion not built; the manual folder-removal suggestion is
  removed and no cleanup action, instruction or permission replaces it.
- **SB9 Unchanged.** Global quota/disk separation, one GET, no timer/storage/mutation/admission claim; existing selectors and order of
  well-formed rows and exact totals kept.
- **SB10 Verification honesty.** S1 compares the displayed disk figures with the same response the browser received (CDP
  `Network.getResponseBody` for the observed `/api/storage` request) and never with a second, separately read GET; if the body cannot be
  captured the test fails rather than falling back to a volatile comparison.

## Correction results (source only, UNTESTED)
- Branch `claude/epic-carson-10a9ia`, linear on parent `0c9ef6a`; compare `0c9ef6a...` this branch head. Criteria SB1–SB10 `adcbef77ae68bd26e60fafec3367e447ef9d9f2e` before
  source `1188bafa5037ed8bafa34cf7308c4841623ab75a` and `51b50a66fb141ef1a416ce7bcb4abfeec81fae95` (`cw/web/app.js` only: `stUnique` replaced by `stRows` with raw-id ambiguity and list states; new
  `stUnchecked`; `stWorkspaces`, `stProjects`, `stScan` rewritten; notice reworded); tests `a083015fd2d7c9850dff2d5011a18da06ef4ac7c`; report = branch head.
  Handover taken from instruction main `591adb8` with only the Claude section changed.
- Second source commit, made before tests were written: overflow beyond 200 entries is itself a contradiction (`mismatch`, per SB5
  "flagged"), and an incomplete readable list without contradiction is `unchecked`, not `consistent` (SB7 wording "labelled").
- 10 test methods authored (`Real` S1–S3; `Synthetic` S4–S10; S1/S2/S3/S7 strengthened, S9–S10 new), **0 executed**: no syntax check,
  discovery, browser or test run (default 0 runtime; no admission evidence in this cloud routine). Old accepted tests and pin 1,012 unchanged.
- Limits: (1) S1 now reads the body through CDP `Network.getResponseBody`; whether the harness's Chrome retains the body at that moment is
  unverified — the test fails, it does not fall back. (2) Request attribution unchanged from -01 (tolerates existing `PUT
  /api/workspace-state` and other navigation GETs). (3) The workspace, project and reference comparisons still use figures read in separate DB
  connections; a "differ" can be legitimate concurrency and is worded so. (4) The scan treats >200 supplied entries as a contradiction; the
  server never sends more than 200, so this only guards malformed input. (5) `test_w1c_browser` asserts only "Nothing is deleted automatically",
  which the reworded notice keeps. (6) Visual appearance of new warning lines unverified. Not accepted; no further correction on these findings
  without founder decision.

# Issue #146 — carried onto current main, one item from PR 45 (not accepted)

The "UNTESTED" and "0 executed" statements above describe the source branches as they were written. Branch `claude/cw-task-146` from main
`6868a34`: product, test and this acceptance file from draft PR 44 (`e6d0c35934c6ed2f7565c414b60068f84a820f63`, diff from `e8bdddc`).
From draft PR 45 (`32d79a021da6ec296c7ce2d5634144cf7ae9a4b7`) only one item (`docs/backlog/PR_44_45.md`, difference 1): reference ids are
counted over **all** project rows of the active workspace, including rows that are not shown, as SB3 states. New test S11 (hidden by
unreadable name, invalid id, duplicated project id). No test taken from PR 44 was changed.

One further product line, from neither PR: PR 44's S9 failed here and in `cw-tests` at `24ac196` because a matched 500-byte figure read
"0 KB (500 bytes)", which its "never a matched zero" assertion rejects. The local helper `stBytes` now writes "under 1 KB" for 1-1023
bytes, so a nonzero exact figure never reads as zero there. `bytesText` is unchanged. New test S12.

## Run results (cloud Linux, Chrome for Testing 159, Python 3.13, fixtures from `make_fixtures.py`)
Local runner: the harness Chrome path pointed at the installed Chrome, `PYTHONPATH=office/ci` (substitute Mac resource readings).
- S11 without the carried-over line: FAILED, 3 of 3 cases (the shared id was linked). With it: passed.
- At `24ac196` (before the `stBytes` line): new module 11 run, S9 FAILED (4 subtests locally); `cw-tests` part 3 failed on it.
- With the line: new module 12/12. S12 without it: FAILED.
- `tests.test_w1_5` 7/7, `tests.test_w1d` 7/7. `tests.test_w1c` 11 run, 1 failure; `tests.test_w1c_browser` 5 run, 1 failure and 1 error;
  all three are listed in `office/ci/known_linux.json`.

## Known limits
- The stat tiles and the workspace, project and reference rows still use `kb`/`bytesText` as before and can read "0 KB" for 1-511 bytes.
- Not run on a Mac. No visual check of the page, the striped bar segment or the warning lines.
- The full suite was not run locally.
- Malformed responses are synthetic and passed to the page helper; the real server does not produce them.
- A reference in a hidden project row is not listed; the page reports the hidden project row and the excluded reference, not which ids.
- S11 does not cover an id shared with a project row that is not an object (such a row has no readable `assets`).
- PR 45's other differences (contradiction headline, "No projects listed" line) were not carried over.
- The -01 limits (3), (4), (6) and -02 limits (2), (3), (4), (6) still apply.
