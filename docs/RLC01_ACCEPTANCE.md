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
