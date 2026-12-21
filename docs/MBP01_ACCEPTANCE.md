# CW-PARALLEL-MOODBOARD-PORTFOLIO-01 — moodboard portfolio find/filter (source only)

Authority: `docs/AGENT_HANDOVER.md` entry CW-PARALLEL-MOODBOARD-PORTFOLIO-01 (founder authority 042fd97/4284f76 and 22 Dec clarification). Scope authorisation, not acceptance.
Baseline: main `7d3eda3` (= `28e20ab` + instruction commit). No dependency on #136, #134, #132, #130 or any unmerged branch.
Bounds: source only; 0 test/browser/syntax executions, 0 Mac, $0. Criteria below were committed before any source change.

## Scope
Only `mbIndex` and new index-local `mbp*` helpers in `cw/web/moodboard.js`; new test file `tests/test_mbp01_browser.py`; this document; PROGRESS; Claude handover.
Unchanged: `mbStateTag`, `mbFrame`, `mbImg`, `mbHash`, `mbBase`, editor, detail/history/compare internals, direction/plan links, backend, schema, router/app state, AI contracts.

## Producer facts used (read, not inferred)
- `cw/moodboards.py` `list()` → `{"boards": [...]}` ordered by `created_at, rowid`; each row = `_head()` (`id` = `new_id("mb")` → `mb_` + 16 lowercase hex, `brand_id`, `project_id` (null for workspace), `current_revision`, `approved_revision`, `state` ∈ exploring/approved/approved_edited_since/set_aside, `state_label`, `created_at`, `updated_at`, `derived_from` null or `{board, revision}`) + `title` (≤120, required, nonblank), `intent` (string ≤600, "" when absent), `items` (count), `covers` (≤4 of `{image_id, label, crop}`; `image_id` = `im_` + 16 hex; only available pictures with a preview copy).
- `_standing()`: approved ⇒ approved_revision == current_revision; approved_edited_since ⇒ approved_revision < current_revision; exploring ⇒ approved_revision null; set_aside ⇒ approved_revision null or ≤ current_revision.
- `api()` throws `StaleNavigation` on route/workspace change and `ApiError` (status) otherwise; router handles 401 and stale.

## Criteria (fixed before code)
- **P1 envelope.** A reply that is not a plain object with a `boards` array, a non-JSON reply, or a 404/500 yields a local "list unavailable" state inside the index; the new-board form stays usable. `StaleNavigation` and 401 propagate unchanged.
- **P2 row identity.** A row is shown only if: plain object; `id` matches `^mb_[0-9a-f]{16}$`; `brand_id === b`; `project_id === p` exactly for a project and `=== null` exactly for the workspace scope; the id is unique in the reply (every row sharing a duplicated id is omitted). No card, href, compare choice or preview URL is built for a rejected row.
- **P3 standing.** `state` is one of the four producer states, `current_revision` a safe integer ≥ 1, and `approved_revision` consistent with `_standing()`; otherwise the row is omitted (no approval claim from a malformed shape). Title nonblank string ≤120 code points, intent string ≤600 code points, items safe integer ≥ 0.
- **P4 origin.** `derived_from` must be null or `{board: mb_ id, revision: safe int ≥ 1}`; malformed origin omits the row. The origin title is looked up only among shown rows of this reply; otherwise the existing neutral wording "a workspace board".
- **P5 covers.** `covers` must be an array (else row omitted). A cover entry builds a preview URL only if it is a plain object with `image_id` matching `^im_[0-9a-f]{16}$` and a nonblank string label ≤200 code points; at most the first four entries are considered. Invalid entries are counted in a plain-text placeholder; no URL, no extra request. Permission stays enforced by the existing endpoint.
- **P6 counts.** Distinct messages for: no boards at all (existing "No boards here yet."), list unavailable, all rows unreadable, and filter with no match ("No match is not no boards"). An omitted-row count is shown whenever rows were omitted. The visible count states shown-of-readable.
- **P7 find/filter.** Local search over returned title and intent (case-insensitive substring) and a standing filter: all, exploring, approved (unchanged since), approved edited since, set aside. Producer order preserved; no ranking, sorting, scoring or recommendation wording. A reset control restores all. Set-aside boards keep their own group under "all"; the set-aside filter shows them directly.
- **P8 compare.** Compare uses only selected, currently visible, valid cards; 2–4 as before. When filtering hides a selected board it is deselected and a message says how many were cleared. No automatic compare; the URL is built from validated ids and the same scope.
- **P9 ownership.** The index captures `state.nav` and `state.wsEpoch` before its GET; after it, a mismatch throws `StaleNavigation` (no render). The create success navigates only if the same nav still owns the page.
- **P10 safety.** All text via `textContent`; no `innerHTML`; no timers, storage, retries, background reads, new requests or writes beyond the existing create POST and route memory.
- **P11 preserved.** Existing ids/attributes used by tests (`mb-index`, `#mb-create`, `#mb-new-title`, `#mb-compare`, `[data-compare]`, `.mb-card[data-board]`, "No boards here yet", "Set aside (n)") keep their meaning.

## Authored tests (`tests/test_mbp01_browser.py`, not executed)
Real producer rows (two scopes, all four standings, derived board, covers) vs simulated faults via `Fetch` interception (wrong envelope, non-JSON, 404, 500, duplicate/foreign/null-mismatch ids, inconsistent standing, unsafe covers/markup, late reply after route change). Results: none — 0 executions by bound.

## Results
Not run. Source and tests are UNTESTED.
