# CW-PARALLEL-PARTNER-CONTEXT-SNAPSHOT-01 — acceptance (source only)

Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-PARTNER-CONTEXT-SNAPSHOT-01 (instruction commit `4bd55ab`, base main `12b374d`).
Authority: founder standing 042fd97/4284f76 and 22 Dec scope clarification. Source-only, fictional fixtures, 0 executions.
State: criteria fixed before source. Not accepted; not merged. Independent of #128–#132 and every other unmerged branch.

## Scope
`cw/web/app.js` only: `brandContext`, `referencesPanel`, their two call sites in `partnerPage` (plus narrowly scoped
brand-detail read-failure handling there), new local `pcs*` helpers. This document; `tests/test_pcs01_browser.py`;
PROGRESS; Claude handover section. Unchanged: every other `partnerPage` flow (selectors, brief, bridge, conversation,
direction, state of play, plan summary), router, `api`, `contextFor`, `noteProject`, guards, state, formatters, other pages,
reference library/assetCard/upload/measurement/wait, backend, schema, AI packages, frozen contracts, CSS, earlier evidence.

## Producer facts (read statically before criteria)
- `GET /api/brands/{b}` → `store.get_brand`: full brand row, JSON fields parsed. Ids `br_`+16 hex. `name` 1–120. Text limits
  (`validation.BRAND_TEXT`): positioning/tone_of_voice/audience 4000, creative_preferences 6000. `palette` ≤24 of
  `{name 1–60, hex #RRGGBB (uppercased), role 0–60}`; `typography` ≤12 of `{role 1–60, family 1–120, notes 0–500}`;
  `content_pillars` ≤12 of `{title 1–120, description 0–1000}`. `version` integer ≥1, `updated_at` ISO text.
- `GET /api/brands/{b}/projects` → `{projects: [...]}` from `store.list_projects`: full project rows (`id` `pr_`+16 hex,
  `brand_id`, `name` 1–160, `creative_direction` ≤6000, `version` ≥1, `updated_at`) + `brief_version`.
- `GET /api/brands/{b}/projects/{p}/assets` → `{assets: [...]}`; rows carry `id` (`as_`+16 hex), `brand_id`, `project_id`,
  `original_filename`; `latest_job` = `{id, state, stage, …}` or null (no scope ids); `thumbnail` separate read (not used here).
  Job states: queued, processing, completed, failed, cancelled.
- In `partnerPage`, the brand detail is consumed only by `brandContext`; no other panel depends on it. `api()` already
  discards a GET whose nav or workspace epoch changed (StaleNavigation); the router shows the session page on 401.

## Criteria (fixed before source)
- **P1 Owner.** Each panel captures `{ws, epoch, nav, hash}` (`pcsOwner`) before its read; after the await and before
  building, a mismatch throws StaleNavigation (the router's existing discard). No obsolete sidebar is built.
- **P2 Brand read isolation.** A failed brand-detail GET (non-401, non-stale: 404/500/non-JSON) makes only the brand
  context panel "unavailable"; conversation, brief, bridge, direction, state of play and references still render.
  401 and StaleNavigation propagate unchanged. Projects GET behaviour is unchanged.
- **P3 Brand identity.** The brand snapshot is used only if it is a plain object whose `id` equals the captured workspace and
  matches `br_`+16 hex. Otherwise the panel shows a generic "unavailable" state with no text, name or link from the reply.
- **P4 Field states.** Each text field shows its value (string within producer limit and non-blank), "Not recorded"
  (empty/blank string only), or "Unreadable" (missing, non-string, over limit). Invalid data is never shown as Not recorded.
- **P5 Palette.** Swatches are named: each valid item shows chip, name, exact hex and role (if any). Invalid items are not
  drawn; a count of omitted items is shown. Non-array / over-limit palette is Unreadable. No anonymous swatches.
- **P6 Typography/pillars.** Shown compactly (role · family; pillar titles) only from valid items, omitted count, same states.
- **P7 Version.** `Brand profile version N · updated <date>` only when version is a positive integer and `updated_at` parses;
  otherwise omitted (not invented). No freshness/authority claim.
- **P8 Project direction.** Separate section with the project's name and record link, only when the selected project row is
  a plain object with exact `id`, `brand_id` equal to the workspace, valid name, unique id in the list. Direction value uses
  P4 states. Duplicate/foreign/invalid → "Project context unavailable", no text/link. No project selected → explicit
  "No project selected" line. No cross-workspace fallback; nothing saved or applied.
- **P9 Disclosure.** Panel states it is a founder-recorded snapshot from this page load, not the model input and not evidence
  of what the partner currently understands.
- **P10 References envelope.** Only a plain object with an Array `assets` is accepted. Failure (non-401/stale), non-JSON,
  bare array or other shape → local "Reference list unavailable" with a link to the project's full library; never the
  empty text. Genuine empty array → "No reference videos for this project yet."
- **P11 References rows.** A row is valid only if a plain object with `as_`+16-hex id unique in the list, `brand_id`/
  `project_id` equal to the captured scope and a non-blank string `original_filename` (≤1024 chars). Rejected rows expose
  no label or link. First four valid rows in producer order with exact asset links. Status: null → "Not analysed",
  primitive known state → `JOB_TEXT`, anything else → "Status unknown"; thumbnail never used. Counts: valid shown, omitted
  count only if >0. Copy says statuses are a list snapshot.
- **P12 No new requests.** Same GETs as before (brand, projects, assets); no new request, write, poll, timer, storage,
  media or model call. Existing `data-testid=partner-references`/`open-references` kept.
- **P13 Safe text.** Only `textContent` via `h()`; hrefs built from validated ids only.

## Tests (authored only; 0 executed)
`tests/test_pcs01_browser.py`. Real producer facts for brands/projects/genuine empty assets; malformed replies SIMULATED via
CDP Fetch at Request stage and labelled. No upload, analysis, inference or real customer content.

## Results (source only; 0 executions)
Commits: criteria `1b6dcdd` → source `2a5d6ee` → tests (authored) next commit. Every criterion is **UNTESTED**; nothing was run
(no test, syntax check, parse, browser or CI). 10 authored test methods (a–j), 4 with subTests.
- Built: `pcsOwner/pcsCheck` (P1), `pcsRead` local failure, 401/stale propagate (P2/P10), brand identity (P3), field
  states value/empty/unreadable (P4), named palette + omitted count (P5), typography/pillars (P6), version line (P7), exact
  unique scoped project section or none/unavailable (P8), disclosure (P9), references envelope/row admission/status/counts
  (P10–P11), same three GETs, no new request (P12), text-only DOM (P13).
- Limits: owner check compares nav/epoch/workspace/shownHash; render ownership of the whole partner page stays with the
  existing router/`api()` mechanism (no shared change). A mismatch where nav is unchanged leaves the previous page in place
  (router discards StaleNavigation). Project list failure still fails the page (unchanged flow). Selected-project choice
  (`pickProject`/`noteProject`) unchanged; a foreign/duplicate row is only withheld from the sidebar. Asset statuses ignore
  thumbnails and stages; filename length bound 1024 is a display bound, not a producer rule. Positive asset rows are
  simulated only. Test f (401) leaves the browser on the session page until the next navigation (setUp settles away).
- Not claimed: runtime behaviour, acceptance, merge, model-input semantics.

## Amendment 1 — CW-PARALLEL-PARTNER-CONTEXT-SNAPSHOT-02 (criteria fixed before source)
Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-PARTNER-CONTEXT-SNAPSHOT-02 (instruction `28e20ab`), base #134 `af6506e` + main
`4bd55ab`. One bounded correction; source only; 0 executions. Scope unchanged from P1–P13 (sidebar helpers, their call sites and
narrowly scoped partnerPage read/ownership checks). These criteria amend P1, P4–P8, P11 and the tests; nothing else is relaxed.

Producer facts added: text is stored by `validation._str` stripped, valid Unicode (no lone surrogates), no control characters
except tab/LF/CR, length in Python code points; an absent optional text is stored as `""`. Palette `{name, hex, role}`, hex
uppercased; typography `{role, family, notes}`, pillar `{title, description}` (optional keys stored as `""`). `store.now()` =
`YYYY-MM-DDTHH:MM:SS.mmm+00:00`. Upload filename: `validation.upload_filename` ≤255 code points, no tab/LF/CR. Asset list
`latest_job` = `{id jb_+16hex, state, stage, stages_done, error, created_at, finished_at}`; `stages_done` grows in
`analysis.STAGES` order; `stage` is `starting` → next stage → `storing` while processing (written together with stages_done),
NULL when queued or completed; a restart marks processing jobs failed with their stage kept; queued cancel → cancelled, stage NULL.
The worker can miss a stage line (unparsed output, or exit before the last lines are read), so a stage may be absent.

- **Q1 Owner (amends P1).** `pcsOwner()` is captured once at partner entry, before the brand-list await, and records
  `ws, epoch, nav, shownHash` **and actual `location.hash`**. `pcsCheck` compares all five. Checks: after the brand-list await,
  after the parallel brand/projects await (before `noteProject` or any sidebar work), in `referencesPanel` before the scoped GET
  and after it, in `brandContext`, and immediately before the final render. Both helpers receive this original owner; no helper
  captures a fresh one.
- **Q2 Selected project (amends P8).** `pcsProject(projects, projectId, owner)` is computed once after the projects read:
  the list must be an array; exactly one plain-object row with that exact `pr_`+16 hex id; `brand_id === owner.ws`; valid name
  (Q3, 1–160). Its result is passed to both helpers. If invalid, `referencesPanel` builds no scoped URI, makes no GET and shows
  no link, only a local "reference list unavailable for this project selection" state; the context shows "Project context
  unavailable". No selection → brand-only snapshot, line "No project selected." (no authority wording), no references panel.
  `pickProject`/`noteProject` and other partner consumers are unchanged and may still use an unverified row (limit, disclosed).
- **Q3 Text (amends P4).** A text value is shown only if it is a string of valid Unicode (no lone surrogate), with no control
  character other than tab/LF/CR, length ≤ max in **code points**, and not whitespace-only. `""` → "Not recorded". Anything else
  (missing, non-string, whitespace-only, invalid Unicode/control, over limit) → "Unreadable". No coercion. Leading/trailing
  whitespace is not rejected (JS and Python whitespace sets differ; disclosed).
- **Q4 Lists (amends P5/P6).** Palette item: object, name Q3 1–60, hex `^#[0-9A-F]{6}$` (canonical uppercase), role Q3 0–60
  string (missing/null rejected: producer always writes `""`). Typography: role 1–60, family 1–120 (notes not displayed, not
  checked). Pillar: title 1–120 (description not displayed, not checked). Unknown keys ignored. Non-array/over-limit list →
  Unreadable. A non-empty list with no valid item → Unreadable with the omitted count, never a value.
- **Q5 Version (amends P7).** Brand version line only if `Number.isSafeInteger(version) && version ≥ 1` and `updated_at`
  matches the exact `store.now()` format and is a real calendar instant (UTC round-trip). Project version line only for a safe
  positive integer. Otherwise omitted. No freshness or authority claim.
- **Q6 Wording.** Unavailable brand: "Brand context could not be read for this page." — no link, no claim that other tools work.
  Brand record link only after verified identity (P3). Disclosure P9 kept.
- **Q7 Job status (amends P11).** `latest_job` null → "Not analysed". Otherwise a known status only if: plain object; `id`
  `^jb_[0-9a-f]{16}$`; `state` primitive in JOB_TEXT; `stages_done` an array of STAGES names in strictly increasing STAGES order
  (gaps allowed, duplicates not); `stage` key present and: queued → null with empty stages_done; processing → exactly the
  expected next (`starting` if none done, the STAGES successor of the last done, `storing` after the last); completed → null;
  failed/cancelled → the expected next, or null only with empty stages_done. Anything else → "Status unknown". No thumbnail,
  frame, wait or media read.
- **Q8 Counts (amends P11).** Shown = min(4, readable). Copy "Showing S of R readable references" and, separately,
  "K records could not be shown". Genuine `[]` → empty text; non-empty with no readable row → "No readable references in this
  list" + omitted count; failure → unavailable. Button "Open references" (or "Add reference videos" for genuine empty). No
  invented totals.
- **Q9 Filename (amends P11).** `original_filename` Q3 1–255 code points and no tab/LF/CR.
- **Q10 Requests unchanged.** Same GETs (none new); a reference GET is skipped only for an invalid selected project. 401 and
  StaleNavigation propagate; other failures stay local.
- **Q11 Tests (authored only).** a: baseline route-memory PUT `/api/workspace-state` allowed with exact body
  `{active, route, project}` and expected count, every other non-GET forbidden; forbidden request substrings
  `/frames/`, `/thumbnail`, `/wait`, `/runtime`, `/consult`, `/model` matched on the full URL. i: valid full latest_job vs
  malformed partial/progress, 5 readable (4 shown) + 6 omitted, all-rejected and genuine empty. Brand: Unicode/control/
  code-point boundaries, optional structure, malformed timestamps/versions, all-invalid list. Invalid selected project: no assets
  GET and no asset links. Late brand and late reference replies across distinct project/workspace routes with exact mounted nav;
  a late reply is only claimed when the held request reached interception.

### Amendment 1 results (source only; 0 executions)
Commits: criteria `d9cbf5b` → source `a57fc2d` → tests `7b3ec4f`. Every Q criterion is **UNTESTED**; nothing was run
(no test, syntax check, parse, browser or CI). 16 authored methods (a–n incl. i2, i3), 6 with subTests.
- Built: owner with actual `location.hash` captured at partner entry, checked after both awaits, in both helpers before/after
  the scoped GET and before render (Q1); one verified selected project for both panels, no URI/GET/link when invalid (Q2);
  code-point/Unicode/control text states with exact `""` empty (Q3); canonical palette/typography/pillar items, all-invalid
  list Unreadable (Q4); exact `store.now()` timestamp and safe-integer version (Q5); local wording without claims (Q6);
  producer-shaped `latest_job` with ordered stage subsequence and stage consistency (Q7); shown/readable/omitted counts (Q8);
  255-code-point filename (Q9); no new requests (Q10).
- Limits: `pickProject`/`noteProject`, the project selector, brief, bridge, conversation, direction and state-of-play panels still
  use the unverified selected row (unchanged, outside scope); a full-page malformed-project test asserts only the sidebar.
  A hash change whose `hashchange` route has not yet run makes the current partner render throw StaleNavigation and leave the
  previous page until the router renders the new route; if a confirm-discard dialog is then cancelled (`replaceState` back)
  the partner page is not redrawn (edge case, not addressed). Leading/trailing whitespace is not rejected. Typography notes and
  pillar descriptions are not validated (not displayed). Job status ignores `error`, timestamps and thumbnails; the stage
  consistency rules follow `media.py`/`store.py` as read statically. Positive asset rows and job projections are simulated
  only. Test a expects exactly one route-memory PUT (assumes the previous remembered key differs); test n skips if the
  browser cancels the held request; test n adds a second fictional project to workspace A (runs after a–m alphabetically).
- Not claimed: runtime behaviour, acceptance, merge, full partner isolation, model-input semantics.
