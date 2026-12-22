# CW-PARALLEL-REFERENCE-MEASUREMENT-PROVENANCE-01 — reference measurement provenance

Parallel package (founder delegation `042fd97`; issue #33; instruction main `a709e0b`, base main `efa4377`).
**Source only, UNTESTED.** Not accepted, not a release, not a benchmark and not an acceptance gate.
Historical gates unchanged: Q12, F4-B.1 and `c751c2b` 1,071/1,072 FAILED; Mac regression and SUPPLEMENT-02 BLOCKED; F4-E not authorised.

## Problem (audited before code)
`assetPage` (`cw/web/app.js`) shows `jobPanel(jobs[0])` (latest attempt) beside evidence from `view.analysis`, which
`h_asset_get` (`cw/server.py`) takes from the most recent **completed** job. When a later attempt is queued, processing,
failed or cancelled, the page shows the latest attempt's state next to an earlier measurement without saying so. There is
no job identity on the evidence and no job history. Server facts used (read, not changed): `jobs_for_asset` orders
`created_at DESC, rowid DESC`, no cap, scoped by brand/project/asset; `summary` popped; each job carries `id` (`jb_` + 16 hex),
`brand_id`, `project_id`, `asset_id`, `state`, `stages_done`, `stage`, `error`, `cancel_requested` (0/1), `created_at`,
`started_at`, `finished_at`, `analysis_version`, `params`, `resources`. `analysis` is null or `{job_id, summary, evidence}`.
`resources` (`cw/media.py`) may hold `worker_pid`, `worker_returncode`, `worker_group_alive_after` — never displayed.
`error` may contain a worker stderr tail or exception text (paths possible) — never displayed raw in history.

## Rules and criteria (fixed before code)
- **RM1 Displayed source.** Above the evidence, a provenance block names the exact job supplying the displayed analysis:
  job ID, state, analysis version if a string, finished time. Verified only when `analysis.job_id` is a valid `jb_` ID that
  equals exactly one returned job whose `state` is `completed`, whose `asset_id`/`brand_id`/`project_id` equal the route,
  and which is the first completed job in server order (the server's own rule). Otherwise "association could not be
  verified" — never "verified".
- **RM2 Latest attempt.** Separately names the latest returned job (`jobs[0]`) ID and state. If it differs from the
  displayed job and is queued/processing/failed/cancelled, the page says the stored earlier measurement is still shown and
  the latest attempt has not produced the displayed evidence (not a live or new result).
- **RM3 No analysis.** If `analysis` is null: no jobs → "No measurement has been made"; jobs but none completed → "No
  completed measurement is displayed"; a completed job returned while `analysis` is null, or malformed jobs → unavailable/
  inconsistent, never valid.
- **RM4 History.** A native `<details>` (closed by default) lists returned jobs in server order with returned count
  ("N returned by the server"; no invented cap or total). Each row: exact job ID, known state label or neutral "unknown
  state", created/started/finished times or "not recorded", stages done count of 7 and current stage when processing,
  "cancel requested" distinct from state cancelled, analysis version if recorded, markers "shown above" (displayed job) and
  "latest attempt". No selection, switch, rerun, cancel or other control.
- **RM5 Reasons.** Only fixed server phrases are shown verbatim (cancellations, interruption, time/output limit); `analysis
  worker exited N: …` → "analysis worker exited N (details not shown here)"; `result could not be stored: …` → "result
  could not be stored (details not shown here)"; anything else → "reason recorded (not shown here)". No PIDs, paths or
  arguments. The existing latest-job panel is unchanged.
- **RM6 Resources.** Only `wall_s`, `analysis_wall_s`, `worker_cpu_user_s`, `worker_cpu_sys_s`, `worker_peak_rss_mb_os`,
  `worker_peak_rss_self_mb`, `largest_child_peak_rss_mb`, `bytes_written`, each with its unit, only when a finite number
  ≥ 0; zero shown as 0; missing → "not recorded"; invalid → "not usable". Labelled "as recorded at the time; not a limit,
  bound, benchmark or admission reading". No AI interpretation.
- **RM7 Validation.** New provenance only: `jobs` must be an array of objects with valid unique `jb_` IDs and scope equal to
  the route; otherwise history shows "Job history unavailable (response not as expected)" and RM1 is unverified. Legacy
  fields and actions are not newly validated or altered.
- **RM8 No side effects.** No extra network request, media request, timer, storage or polling; opening/closing the
  disclosure sends nothing. Built per render from the already-fetched view; route/project/workspace change re-renders and
  cannot carry prior rows. Literal text only (`h` text nodes).
- **RM9 Preservation.** `jobPanel` gating/payload, `waitForJob`, evidence rendering, shot selectors, integrity, media/viewer
  and upload untouched. Change is confined to `assetPage` placement plus new local helpers next to `jobPanel`.
- **RM10 Verification (authored, not run).** New `tests/test_parallel_reference_measurement_provenance_browser.py`:
  real W1-B server and synthetic upload/analysis (exp 005 fixture `t1_cuts_25.mp4`); additional job rows inserted directly
  into the fictional test database as a labelled store fixture (no worker run for them); pure-model cases on synthetic
  objects. Existing tests and inventory pin 1,012 unchanged.

## Results (source only, UNTESTED)
- Criteria `875957f` before source `61f09ee` (`cw/web/app.js`: `measurementProvenance` + local `mp*` helpers after `jobPanel`;
  one placement in each `assetPage` render branch) and tests `7dee3ae` (5 methods authored in
  `tests/test_parallel_reference_measurement_provenance_browser.py`, 0 executed).
- Runtime: 0 executions — no syntax check, discovery, browser or test run (no independently verified applicable admission).
- No server, schema, API, AI, Resolve, media or upload change; `jobPanel`, `waitForJob` and evidence rendering unchanged.

## Limits and prerequisites
- Discovery would add 5 tests; the inventory pin `tests/run_regression.py` (1,012) is unchanged and must be reconciled only
  at an admitted verification, not silently.
- Running the tests needs Chrome, ffmpeg and an admitted environment; `setUpClass` runs two real synthetic analyses of
  `t1_cuts_25.mp4`. Store-fixture rows are dated 2099 so server order is deterministic; test_c asserts the server's actual
  first completed job rather than assuming it is the new job. Test order a→e is relied on (shared class fixture).
- The history is a snapshot of the view fetched for this render; it updates only when the page re-renders (existing route or
  long poll). `worker_peak_rss_mb_os` is shown as recorded (ru_maxrss scaled by 2^20; platform-dependent meaning); not
  re-interpreted. Unknown error text is withheld, not summarised. RM1 treats a non-first completed `job_id` as unverified
  because the server rule is "first completed in server order".
- Evidence isolation: test runs write only to temp dirs; no `evidence/` files are written by this module.

## Correction -02 (issue #35; ChatGPT review of `55f65e0`) — criteria fixed before code
Continues PR #34 head `55f65e0` on permitted branch `claude/epic-carson-481ivw`; instruction main `2569cc4`. RM1–RM10 and
W1-B unchanged; these clarify them. Scope: new `mp*` helpers in `cw/web/app.js`, this document, the existing parallel test
module, progress and the Claude handover. `STAGE_TEXT`, `JOB_TEXT`, `jobPanel`, `waitForJob`, evidence, media, routes and
app lifecycle are not changed.
- **RC1 Stages.** `stages_done` counts only when it is an array of at most 7 strings, each an own known name of the exact
  analysis contract (`cw/analysis.py` `STAGES`: probe, frame_timestamps, decode_measure, detect_shots, extract_frames, audio,
  evidence) and without duplicates → "N of 7 stages done". Missing/null → "stages not recorded". Anything else (unknown,
  duplicate, wrong type, overlength) → "stage record not usable" (no count).
- **RC2 Current stage.** Shown only for `processing`, via an own-key lookup of the same seven names (labels equal to
  `STAGE_TEXT`, read through `hasOwnProperty`); unknown → "current stage not usable"; missing → "current stage not recorded".
  The raw value is never shown (no paths, arguments or prototype strings).
- **RC3 Engine version.** Shown only when it matches the contract shape `cw-analysis/<n>` optionally followed by
  ` (from <name>/<n>)` (`^cw-analysis\/\d{1,4}( \(from [0-9A-Za-z._-]{1,40}\/\d{1,4}\))?$`, ≤ 80 chars), which admits the actual
  `cw-analysis/1 (from 005-analyze/1)`. Missing/null/empty → "engine version not recorded"; any other value → "engine version
  not usable (not shown)". No raw unknown string appears.
- **RC4 Timestamps.** Valid only for the exact server shape `YYYY-MM-DDTHH:MM:SS.mmm+00:00` (`store.now()`; also accepts
  `Z`/other `±HH:MM` offsets and 0–6 fraction digits) that also parses to a real date whose UTC rendering preserves the
  date fields (no 2026-02-30). Shown as the exact recorded string plus the local human-readable form; missing → "not
  recorded"; anything else → "invalid record". The displayed-source line uses the same rule.
- **RC5 Unknown latest.** Whenever a displayed completed job exists and the latest job is a different job, the page states
  that the evidence comes from an earlier job; for queued/processing/failed/cancelled the RM2 sentence applies; for an
  unknown latest state it says the latest attempt's state is unknown and makes no claim that it succeeded or failed.
- **RC6 Memory units.** The two `…_mb` peak memory rows labelled "MB as recorded (ru_maxrss ÷ 2^20; meaning is
  platform-dependent)"; still no performance, limit or admission claim.
- **RC7 Malformed scope.** Only the new helper validates; a malformed whole view may still fail earlier in legacy
  `assetPage` (reads `view.jobs`/`view.analysis` before the helper). Recorded as a limit, not changed.
- **RC8 Verification (authored, not run).** Per-case setup: each browser case creates its own fictional workspace/project
  and real synthetic upload where needed (no reliance on execution order). Cases: later real completed job distinct from
  the original and returned first-completed (store-fixture rows dated before it), shown ID, nonempty shot image list all
  from that job, exact timestamps/version; failed/cancelled/queued/processing/unknown-state latest with earlier source;
  no jobs (a fictional asset row with no jobs, labelled store fixture); none completed; same-workspace distinct project and
  other workspace switch; pure-helper cases for RC1–RC4/RC6. Request observation uses the existing CDP `Network.enable`
  event stream (`Network.requestWillBeSent`), separating the pre-existing long poll (`/wait`) and media; zero new requests
  attributable to opening/closing the history; no click on rerun/cancel. Where the harness cannot attribute requests, the
  limitation is recorded rather than claimed.

### Correction -02 results (source only, UNTESTED)
- Criteria RC1–RC8 `ee9c60f` before source `fccda54` and tests `54a5fdd`. Runtime: 0 executions (no syntax check,
  discovery, browser or test run; no independently verified admission).
- Source (`cw/web/app.js`, new `mp*` helpers only): local frozen seven-stage map `MP_STAGE`; `mpStagesDone`/`mpStagesText`
  (RC1), `mpStageNow` (RC2), `mpVer` (RC3), `mpTime` (RC4: exact recorded string + local reading; missing vs invalid),
  RC5 sentence for unknown latest state, RC6 memory labels. Removed raw `STAGE_TEXT[j.stage] || j.stage` and raw version
  echo. `STAGE_TEXT`, `JOB_TEXT`, `jobPanel`, `waitForJob`, evidence, media, routes and lifecycle untouched.
- Tests: module now has 6 authored methods (was 5): a failed/cancelled latest, b processing latest, c later real completed
  job, d none completed (real route), e scope switch (same workspace other project; other workspace), f synthetic helper
  cases. Each browser case builds its own fictional workspace and real synthetic analysis (7 analyses of `t1_cuts_25.mp4`
  in total). Inventory pin 1,012 unchanged; discovery would add 6.
- Limits: queued, unknown-state and no-jobs latest are tested only as SYNTHETIC helper renders (the DB CHECK forbids
  unknown states, the real worker would claim a stored queued row, and the store always creates a job on upload). Request
  observation relies on CDP `Network.requestWillBeSent` events delivered before a page macrotask barrier; a request
  initiated later than that barrier would not be attributed — not claimed as proof beyond that. Media and the existing
  long poll are reported separately and only checked for non-GET methods. RC7: malformed whole views may still fail in
  legacy `assetPage` before the helper. The local timestamp reading depends on the viewer's locale; the exact recorded
  string is authoritative.
