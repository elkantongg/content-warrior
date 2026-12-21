# CW-PARALLEL-REFERENCE-LIBRARY-CONTINUITY-01 — acceptance (source only)

Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-REFERENCE-LIBRARY-CONTINUITY-01 (instruction commit `659fed8`, base `9b1c5c7`).
Authority: founder standing 042fd97/4284f76 and 22 Dec scope clarification. Source-only, synthetic fixtures, 0 executions.
State: criteria fixed before source. Not accepted; not merged.

## Scope
Only `referencesPage` asset-list consumption/render and its initial wait selection, `assetCard`, and new local `rl*`
helpers in `cw/web/app.js`; this document; `tests/test_rlc01_browser.py`; PROGRESS; Claude handover section.
Unchanged: `uploadHistory` call and argument, `uploadZone`, `assetPage`/`jobPanel`, shared `waitForJob`, `contextFor`,
router, `api`, state, formatters, backend, schema, AI/context contracts, CSS, earlier evidence.

## Producer facts (read statically before criteria)
- `GET /api/brands/{b}/projects/{p}/assets` → `{"assets": [...]}` (`server.h_assets_list`). Rows from `store.list_assets`:
  full `assets` columns (`id`, `brand_id`, `project_id`, `kind`, `original_filename`, `container`, `bytes`, `media` parsed, …),
  `created_at` descending; `latest_job` = `{id, state, stage, stages_done, error, created_at, finished_at}` (no asset/brand/project ids) or null.
- `thumbnail` = first representative frame of the latest *completed* job (`{job_id, name, frame}`) or null; it may belong to an
  older job than `latest_job`.
- Job states: queued, processing, completed, failed, cancelled. Stages: `analysis.STAGES` (7). Frame names `^f[0-9]{6}\.(png|jpg)$`
  (`validation.FRAME_NAME_RE`). IDs `as_`/`jb_` + 16 hex. `bytes > 0` integer. `media` from `media.py` (`display_width`,
  `display_height`, `fps`, `duration_s`, `audio` object or null).
- `h_frame_get` 404s for wrong scope/job/state/name/missing file and 410/withdrawal; an image error does not identify which.

## Criteria (fixed before source)
- **L1 Envelope.** Only `{assets: Array}` or a bare Array is accepted. Anything else, or a failed request (not 401/stale),
  renders an explicit "Library unavailable" panel (`data-testid=ref-library-unavailable`), never the empty-library text.
  Upload zone and upload history still render.
- **L2 Row admission.** A row is shown only if it is an object with a valid unique `as_` id, `brand_id`/`project_id` equal to the
  mounted scope, and a non-empty string `original_filename`. Rejected rows (invalid, duplicate, foreign) expose no label, link,
  image or wait; one notice states how many records could not be shown (`data-testid=ref-library-omitted`), no fake total.
- **L3 Empty vs unreadable.** "No reference videos in this project yet." only for a valid envelope with zero rows. All rows rejected
  → omitted notice, not the empty text.
- **L4 Metadata honesty.** Each media value (size, fps, duration, bytes, audio) is checked independently (positive integer / finite
  positive / finite ≥ 0 / positive safe integer / object-or-null). An invalid or missing value reads "unknown", never 0, "no audio"
  or invented values.
- **L5 Latest status.** `latest_job` null → "Not analysed"; valid (`jb_` id, known state, `stages_done` array of known stages,
  `stage`/`error` string or null) → existing JOB_TEXT; otherwise "Status unavailable" (`data-job-state=unavailable`). No claim of
  scope fields the projection lacks.
- **L6 Thumbnail provenance.** Image only for a valid row with a structurally valid thumbnail (jb_ id, frame-name contract,
  integer frame ≥ 0). If its job differs from the latest job (or latest is absent/unavailable), a label says it is a frame from an
  earlier measured analysis (`data-thumb-prior`). Image error → "Frame image unavailable" placeholder, no retry, no cause
  inferred, only when the mounted page still owns it. No new media request beyond the existing lazy `<img>`.
- **L7 Wait.** At most one `waitForJob`, for the first valid row (producer order) whose valid latest job is queued/processing;
  never for rejected rows or unavailable status. `waitForJob` unchanged.
- **L8 Search and filter.** Local filename search (labelled input `#ref-search`) and status filter (`#ref-filter`) with counts for
  all/queued/processing/measured/failed/cancelled/not analysed/status unavailable (states with zero rows omitted except All).
  Producer order kept; matching by `hidden` only; "No references match" (`data-testid=ref-library-nomatch`) distinct from empty.
  Ephemeral: no storage, no network, no wait restart, no re-render; images already loaded are not refetched.
- **L9 Ownership.** Render-time owner = nav, wsEpoch, hash. Filter and image-error handlers act only when owner still current
  and node connected; otherwise no-op. Shared route re-render (e.g. job change) resets local filters — disclosed, not changed.
- **L10 Preserved selectors.** `data-testid=ref-library`, `.ref-card[data-asset]`, `.ref-name`, `.tag.job-*` with `data-job-state`,
  `.ref-thumb`, `.empty-thumb`, card href, `refs-to-consult`, upload selectors and `upload-history` unchanged.
- **L11 Tests.** One fictional module, 0 executions. Simulated envelopes/rows are injected via CDP Fetch response fulfilment on the
  assets GET only and labelled simulated; real synthetic rows come from the existing producer. Request counts asserted from
  CDP Network events.

## Results (source only; 0 executions)
- Commits: criteria `bc5983c`, source `3fdac7f` (`cw/web/app.js` only: `referencesPage` list read/render/wait choice, `assetCard`,
  new `rl*` helpers), tests `39b01e6` (`tests/test_rlc01_browser.py`, 10 methods + 1 subTest loop over 4 envelopes). None executed;
  no syntax/parse check run. No criterion is claimed as passed.
- Limits: `uploadHistory` still receives `r.uploads` unchecked (excluded scope). A shared route re-render (job change, workspace
  switch) resets search/filter. Hiding uses inline `display:none` because `.ref-card` sets `display:block` (no CSS change).
  Rejecting every copy of a duplicated id is conservative. Thumbnail image errors give no cause (404 and withdrawal look alike).
  `projectPage` summary still reads `r.assets` unchecked (outside scope). The stale test relies on the shared epoch/nav discard
  in `api`. Tests use simulated list replies for all rows; no real uploaded row is exercised.

## Amendment 1 — CW-PARALLEL-REFERENCE-LIBRARY-CONTINUITY-02 (criteria fixed before source; source only, 0 executions)
Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-REFERENCE-LIBRARY-CONTINUITY-02 (instruction `12b374d`), base #130 `04f82e2` + main `12b374d`.
Same scope as above. One correction; then park. Supersedes L1, L5, L6, L7, L9 and L11 where they conflict.

Producer transitions (read statically: `store.create_job/start_job/job_stage_done/request_cancel/finish_job/complete_job`,
`store` restart recovery, `media.Runner._process`, `analysis.STAGES`, `server.h_assets_list`, `analysis` frame names):
queued = `stages_done []`, `stage null`. `start_job` → processing, `stage "starting"`, `[]`. Each `stage_done` appends the
next `STAGES` item in order (runner admits only known stages, in sequence) and sets `stage` to the next stage, or `"storing"`
after the seventh. completed → `stage null` (the runner may not have recorded every stage line). failed/cancelled come from
processing (stage kept) or, for cancelled before start, from queued (`stage null`). Pre-start quota/disk failures come after
`start_job`. Thumbnail names are `analysis` `f%06d.jpg` of the integer frame `k`; the frame route admits `png|jpg`.
`list_assets` and the thumbnail lookup are separate reads (not atomic).

- **A1 Envelope.** Only an object with an `assets` Array is a library. A bare Array (including `[]`), any other value, or a
  failed read (not stale/401) is unavailable, with a fixed generic message (no producer text).
- **A2 Job admission.** `latest_job` must be null (Not analysed) or an object with a `jb_` id, a string known `state`,
  `stages_done` an Array of strings that is an exact ordered prefix of `STAGES` (so unique, ≤ 7), `stage` string or null
  and `error` string or null, and consistent: queued ⇔ `[]` + null; processing ⇒ stage = expected(n) (`starting` for 0,
  `STAGES[n]` for n < 7, `storing` for 7); completed ⇒ null; failed/cancelled ⇒ null or expected(n). Missing or anything else
  → Status unavailable: no progress, no measured claim, no wait. Checks use `typeof` first; nothing is coerced.
- **A3 Text bounds.** Progress text only for admitted processing jobs, with known stage labels. A failed job's error shows
  only on an admitted row, cut to 300 characters. Rejected rows and envelopes show no producer text.
- **A4 Thumbnail.** Admitted only if `job_id` is `jb_`, `frame` is an integer 0–999999 and `name` equals
  `f` + six-digit frame + `.jpg|.png`. Supplied but not admitted → "Frame reference unreadable" (`data-thumb=invalid`),
  absent → existing placeholder (`data-thumb=none`). Relation to the admitted latest job:
  same id and latest completed → current (`data-thumb=current`, no label); distinct id and latest admitted but not completed →
  earlier completed analysis according to this listing (`data-thumb=prior`); latest unavailable → frame from a completed
  analysis whose recency is unknown (`data-thumb=unknown`); same id with non-completed latest, distinct id with completed
  latest, or latest null with a thumbnail → contradictory (`data-thumb=conflict`), no image, no frame request. Image only
  for current/prior/unknown. No claim of file presence or current authority; image error → "Frame image unavailable", no
  retry, no cause, only while owned.
- **A5 Ownership.** Owner (nav, wsEpoch, ws, shownHash, location hash) captured on entry, before `contextFor`. Re-checked after
  `contextFor`, after the list/uploads/limits read, immediately before render and before the initial wait; a superseded view
  throws `StaleNavigation` (the router's silent path) and draws or waits on nothing. Handlers (search, filter, image error)
  act only while the owner is current, the node is connected and `main` was drawn by the owner's nav.
- **A6 Wait.** At most one initial `waitForJob`, for the first admitted queued/processing row, only after the A5 re-check.
  Filtering never starts, restarts or cancels it. `waitForJob` itself is unchanged (its shared re-route resets filters).
- **A7 Network.** Filtering issues no JSON, list, job or mutation request and no re-render. Lazy images that were hidden may
  load when first shown; that is not claimed as zero network.
- **A8 Tests (authored only).** Rewritten module, per-method fresh page navigation and interception; held waits are released
  only after the page has moved to a different settled route, with Fetch disabled first; unrelated paused requests continued.
  Search cleared by select-all + Backspace key events. Workspace switch uses an explicit B deep link. Positive rows remain
  simulated (no safe synthetic producer row without upload/analysis); genuine empty comes from the real producer.

### Amendment 1 results (source only; 0 executions)
- Commits: criteria `1b4ef71` before source `0433840` (`cw/web/app.js` referencesPage owner checks, `rl*` helpers, `rlLibrary`,
  `assetCard` only), tests `ddb40cf` (`tests/test_rlc01_browser.py` rewritten: 12 authored methods, one with a 7-case subTest loop;
  0 executed; no syntax/parse/CI/browser run). No criterion is claimed as passed. Not accepted; not merged.
- Request expectations authored: real empty = 1 assets GET, 0 waits; rejected/malformed rows = 0 waits, 0 frame requests;
  legitimate active = exactly 1 wait for the first admitted active row; filtering = 0 non-frame requests, same `main` nav;
  frame image = exactly 1 request per admitted visible image, 0 for invalid/conflict rows; late replies = no render, nav unchanged.
- Limits: positive rows are simulated only (no synthetic producer row without upload/analysis). List and thumbnail reads are not
  atomic: "earlier" is per this listing, and a race can show a newer completed frame as prior or a valid row as conflict. A valid
  frame reference proves neither file presence nor current authority. `completed` with fewer than 7 recorded stages is admitted
  (runner may miss trailing stage lines). Lazy images hidden by a filter may load when shown. Shared rerender (waitForJob,
  workspace switch) still resets search/filter; `waitForJob`, `uploadHistory`, `projectPage`/`referencesPanel` (unchecked
  `r.assets`) are unchanged and out of scope. Backspace via CDP `rawKeyDown` and lazy-image timing in tests are unverified.
  One corrective iteration used; park after review.
