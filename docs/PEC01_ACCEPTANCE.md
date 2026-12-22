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
