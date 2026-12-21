# CW-PARALLEL-PROJECT-ENTRY-CONTINUITY-01 — acceptance (source only)

Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-PROJECT-ENTRY-CONTINUITY-01 (instruction `ad617eb`, base main `4a43aa1`).
Owner Claude. State: SOURCE ONLY / UNTESTED. Criteria below were committed before any source change.

## Audited producer facts (read, not executed)
- `GET /api/brands/{bid}/projects` → `{"projects": [...]}` from `Store.list_projects`: `SELECT p.*, max(brief.version) AS brief_version … WHERE p.brand_id = ? ORDER BY p.updated_at DESC, p.id`. Row fields: `id` (`pr_` + 16 hex), `brand_id`, `name` (1–160), `summary`, `status` ∈ {draft, active, on_hold, complete, archived}, `creative_direction`, `created_at`, `updated_at`, `version` (int ≥ 1, `ALTER TABLE projects ADD COLUMN version … DEFAULT 1`), `brief_version` (int ≥ 1 or `null` when no brief). Unknown brand → 404.
- `GET /api/brands/{bid}/projects/{pid}` → the project row directly (no `brief_version`), 404 when not in scope.
- `GET …/projects/{pid}/briefs` → `{"briefs": [...]}` ordered `version DESC`; versions are 1..n consecutive per `add_brief` (max+1, `UNIQUE(project_id, version)`); each row has `project_id`, `brand_id`, `version`, seven brief text fields, `source = 'founder'`, `created_at`.
- Shared `api()` discards GETs after a route/workspace change (`StaleNavigation`) only at reply time; it does not re-check before the page draws after further awaits, nor before `noteProject`.

## Rules (PE)
- PE1 Validate the whole list response before rendering any actionable link: wrapper is an object with an array `projects`; each row has exact `brand_id` = current workspace, valid unique `id`, non-empty string `name`, recognised `status`, `brief_version` integer ≥ 1 or explicit `null`. Rows that fail are not linked and their text is not shown. If any row fails, the page shows the valid subset marked **partial** with the count withheld. Non-array/malformed wrapper → explicit "could not be read" state, no links.
- PE2 Distinguish three states: no projects (valid empty array), no matches (filter/search hides all valid rows), unreadable (PE1). Only explicit `null` reads "brief not started".
- PE3 Local-only status filter (default all) and name/summary search, with clear-filter action; producer order kept; no persistent state, no extra request, no mutation, no polling. Existing `New project` action, `project-list` test id, `li[data-project]` and link hrefs unchanged.
- PE4 Project detail captures owner (nav, wsEpoch, requested hash, workspace) before the first await and rechecks it immediately before drawing and before `noteProject`; a stale reply draws nothing and does not call `noteProject`.
- PE5 Project detail validates brand identity (`id === bid`) and project identity (`id === pid`, `brand_id === bid`, name, status). Invalid project → explicit error, no `noteProject`, no actionable links.
- PE6 Brief history validated separately: wrapper array; every row `project_id === pid`, `brand_id === bid`, integer version; strictly descending, unique and gapless to 1. Valid empty → "No brief yet." Malformed/foreign/duplicate/gapped/unreadable → "Brief history could not be verified" with no latest/total claimed. Brief failure does not block the page: project metadata, overview, edit and "Work on brief" links stay available (conversation-first entry).
- PE7 No new routes, records, requests or mutations; `noteProject` semantics unchanged and called only for a valid project of the current owner. All text via `textContent`; links built only from validated ids. Work linear in response size.
- PE8 Shared lifecycle edits are out of scope; residual limits are disclosed, not fixed.

## Criteria (fixed before code)
| ID | Criterion |
|----|-----------|
| E1 | Real producer list renders all rows in producer order with links; `brief_version` null → "not started", integer → "vN". |
| E2 | Valid empty list → "No projects in this workspace yet."; filter with zero matches → distinct no-match message + clear action restores all. |
| E3 | Status filter and search reduce visible rows locally; zero additional network requests while filtering (measured via request log). |
| E4 | Malformed wrapper (non-array) → unreadable state, zero project links. |
| E5 | Foreign `brand_id`, duplicate id, missing name, unknown status, invalid `brief_version` (0, "2", 1.5) rows are excluded and their text absent; valid rows shown with a partial notice. |
| E6 | Detail with real producer briefs shows "version n of n" from verified history. |
| E7 | Detail with gapped / duplicate / foreign / unordered / non-array briefs shows unverified-history notice, no "version x of y", project metadata and three entry links remain. |
| E8 | Detail with a project whose id/brand_id mismatches the route → error, no `noteProject` (proj context unchanged), no edit/partner links. |
| E9 | Stale detail reply after workspace switch or navigation to another page (old route still mounted until reply) draws nothing and does not change `state.proj`. |
| E10 | No mutation request issued by either page; `New project` link and `project-list` selector preserved. |

Evidence plan: `tests/test_pec01_browser.py` (authored, fictional data). E1, E2 (empty), E6 use the real local producer;
E4, E5, E7, E8 use simulated responses via CDP `Fetch.fulfillRequest` and are labelled simulated; E9 pauses the real
request. Execution is not authorised in this task: 0 runs.

## Results (SOURCE ONLY / UNTESTED)
- Source: `cw/web/app.js` `projectsPage`, `projectPage` and `pe*` helpers only. Tests: `tests/test_pec01_browser.py`, 9 methods
  (E1+E10, E2+E3, E2 empty, E4, E5, E6, E7 with 5 subtests, E8, E9). Executed: 0 (no syntax/parse, browser, CI). No criterion is claimed met.
- Real-producer vs simulated: E1/E2/E3/E6/E9/E10 real local server; E4/E5/E7/E8 simulated by `Fetch.fulfillRequest`.
- Residual limits (PE8, shared code not edited): `route()` sets `state.shownHash` before the page loads, so an owner match on the same hash
  re-entered (same-hash redraw) is indistinguishable; `api()` 404 on project/brand still goes to the shared error page; a failed brands refresh
  still uses the shared error path; `noteProject` and the overview/partner pages do their own (unchanged) validation; E9 only covers a workspace
  switch, not every navigation; filter has no keyboard shortcut and is not remembered across visits by design (no persistent state).
- Project detail no longer throws when a brief history is unreadable (non-401 errors are shown as unverified), which changes the previous
  behaviour of showing the shared error page for that case.

## Amendment 1 — CW-PARALLEL-PROJECT-ENTRY-CONTINUITY-02 (preregistered before any source change)
Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-PROJECT-ENTRY-CONTINUITY-02 (instruction `8ec762f`), starting source #118
`222063f`. One bounded correction; then park. Original PE1–PE8 / E1–E10 and their (untested) results above are kept unchanged
except where explicitly superseded here.

### Additional audited facts (read, not executed)
- `api()` returns `null` for a 2xx reply whose body is empty or not JSON (`res.json()` failure is swallowed); `data.error` on `null` throws.
- Project row columns are all `NOT NULL`: `summary`, `creative_direction` may be `''` (genuine blank); `created_at`/`updated_at` are
  `now()` ISO-8601 UTC strings with milliseconds and `+00:00`; `version` integer ≥ 1. Brand row: `id` `br_`+16 hex, `name` 1–120.
- Brief rows: seven text fields `NOT NULL DEFAULT ''`, `source = 'founder'`, `created_at` as above, `version` integer.
- The existing `route()` calls `rememberRoute(hash)` after every successful page, which may issue `PUT /api/workspace-state`
  (deduplicated by `lastSaved`). This is existing route persistence, not a product mutation by these pages.

### Rules (PE9–PE15)
- PE9 Response checks are total and null-safe: no property is read from a reply before it is proven a non-array object.
  `null`/broken JSON/non-object on any of the three detail requests or the list request is a distinct unreadable state.
- PE10 A project row is valid only with the full producer shape: exact `id` pattern, `brand_id` = scope, `name` non-blank string
  ≤ 160, `status` recognised, `summary` and `creative_direction` strings (blank allowed), `created_at`/`updated_at` parseable
  ISO-8601 strings with `created_at` ≤ `updated_at`, `version` integer ≥ 1; list rows also need `brief_version` integer ≥ 1 or explicit
  `null`. Invalid detail → "could not be verified", no `noteProject`, no actionable project links. Blank text is shown as genuinely
  blank only after the type is proven; dates render only when valid.
- PE11 Brand metadata used (`id` exact, `name` non-blank string ≤ 120) is validated; invalid brand → unverifiable page, no `noteProject`.
- PE12 Each brief row requires exact scope, integer version, all seven fields strings, `source === 'founder'`, valid `created_at`;
  sequence strictly descending, unique, gapless to 1. The page states "Latest returned: version n (n versions returned)", never
  "of n" as an absolute total, and discloses that the returned history is what this reply contained, not a freshness guarantee.
- PE13 List states are distinct: unreadable (wrapper), all-invalid ("none of the n returned entries could be verified", zero links),
  partial ("showing k verified of n returned; m not shown"), empty (valid `[]`), no matches (filter). The count label always says
  "verified" when partial; no total is claimed beyond what was returned.
- PE14 Ownership: owner captured before the first await; every local await is followed by an owner check that throws
  `StaleNavigation` when lost, including on error paths (errors of a lost owner become `StaleNavigation`, never the shared error page).
  No render or `noteProject` without a current owner.
- PE15 No shared lifecycle changes (`route`, `api`, `noteProject`, `rememberRoute`, guards unchanged).

### E10 clarification (supersedes E10 wording; original kept above)
E10′ The pages add no product mutation. Recorded request log for a project-list or project-detail visit equals exactly the expected
route behaviour: list = `GET /api/brands` + `GET /api/brands/{bid}/projects` (+ at most one existing `PUT /api/workspace-state`);
detail = `GET /api/brands/{bid}`, `GET …/projects/{pid}`, `GET …/projects/{pid}/briefs` (+ at most one existing
`PUT /api/workspace-state`). Any other method/endpoint fails. Filtering/search/clear issue zero requests.

### Criteria (F1–F12, fixed before code)
| ID | Criterion |
|----|-----------|
| F1 | List reply `null` (empty 200 body), broken JSON, HTTP 500 → `pe-unreadable`, zero project links, no shared error page. |
| F2 | Detail project reply `null`/broken JSON → `pe-project-invalid`; `state.proj` unchanged; no edit/partner links. |
| F3 | Project rows missing or wrong-typed `summary`, `creative_direction`, `created_at`, `updated_at`, `version`, or unparseable date → excluded from list (partial) and detail invalid. |
| F4 | Genuine blank `summary`/`creative_direction` from the real producer → valid; shown as "No direction recorded." without fabricating data. |
| F5 | Brief rows missing a field, wrong-typed field, wrong `source`, bad `created_at` → `pe-brief-unverified`; incomplete/gapped/foreign as E7. |
| F6 | Valid real history shows "Latest returned: version 2" and "2 versions returned", never "of 2". |
| F7 | All-invalid list → `pe-allinvalid` with returned count, no links, no "No projects" claim. |
| F8 | Partial list count reads "k verified of n returned"; filter count reads "x of k verified shown"; clear restores k. |
| F9 | Brand reply with wrong id or missing/blank name → `pe-project-invalid`, no `noteProject`. |
| F10 | Delayed real success on detail after same-workspace navigation (old route still connected until reply) → no render, `state.proj` unchanged; new route mounted exactly. |
| F11 | Delayed simulated 500 on detail after same-workspace navigation and after workspace switch → no shared error page, no render, `state.proj` unchanged. |
| F12 | E10′ exact request log for list and detail visits; zero requests while filtering. |

Evidence plan: `tests/test_pec02_browser.py` (authored, fictional data, separate fixture dir, Fetch interception disabled in
`finally`). Real producer: F4, F6, F8 (counts with real rows), F10, F12. Simulated: F1–F3, F5, F7, F9, F11. Execution not authorised: 0 runs.

### Amendment 1 results (SOURCE ONLY / UNTESTED)
- Criteria `968b95c` before source `c9ddd46`; tests `8b72506`. Source: `projectsPage`, `projectPage` and `pe*` helpers in `cw/web/app.js` only.
- Tests: `tests/test_pec02_browser.py`, 12 methods (F1 3 subtests, F2 2, F3 9, F5 5, F9 2, F11 2). Executed: 0, including syntax
  and parse. No criterion is claimed met. Real producer vs simulated as listed in the evidence plan; F8 uses real rows in a simulated wrapper.
- Superseded wording: the PEC01 E6 assertion "version 2 of 2" in `tests/test_pec01_browser.py` (unchanged, kept) now conflicts
  with PE12/F6 and would fail if run; F6 replaces it.
- Remaining limits (shared code not edited, PE15): a same-hash re-entry is a new `route()` call that increments `nav`, so the old
  invocation is rejected by `nav`; the only unguarded window is `route()`'s own pre-navigation confirm prompt, which is shared code.
  `brands(true)` failure on the list page while still owner goes to the shared error page. A returned brief history is verified for
  internal consistency only; it cannot prove that no newer version exists (no extra request is permitted). `fmtDate` locale output and
  the timestamp regex accept any valid offset, not only `+00:00`. `noteProject`, overview and partner pages keep their own validation.
