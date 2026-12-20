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
