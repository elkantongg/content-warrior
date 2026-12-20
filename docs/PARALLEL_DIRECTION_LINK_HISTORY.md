# CW-PARALLEL-DIRECTION-LINK-HISTORY-01 — moodboard link history of the displayed direction (parallel, UNTESTED)

Parallel package under founder delegation `042fd97`; instruction main `291d780` (base `3a63246`), issue #29.
Source only, **UNTESTED**. Not a release, not an acceptance, not merged. Q12, F4-B.1 and historical regression `c751c2b` 1,071/1,072
remain FAILED; Mac regression and SUPPLEMENT-02 BLOCKED; F4-E not authorised. Synthetic/fictional data only. No backend, schema, API,
frozen-contract, AI, Resolve or media change. Plan-part withdrawn history stays an explicit limitation (out of scope); conversations
already show their history (F4-C.3 Y1) and are not touched.

## Audit (main `291d780`, before code)
- Route `GET …/projects/{p}/moodboard-links` → `ml_list` → `MoodLinks.list(b, p, target)`: `_scope(b, p)`, then
  `brand_id=? AND project_id IS ?`; with `target` it adds `target_id=?` and **includes withdrawn rows**, ordered `created_at, rowid`.
  No cap. Without `target` only active rows.
- `_view` row: `id` (`ml_`+16 hex), `project_id`, `states`/`state_labels` (fixed server vocabulary), `note`, `created_at`, `withdrawn_at`,
  `withdraw_reason` (`renewed at revision N` on renewal, else founder reason or `withdrawn`), `sources_withdrawn` (count of blocked
  sources), `board` {id `mb_`…, project_id (null = workspace), title, pinned `revision`, current/approved revision, state, state_label},
  `target` {kind, id, item, label, label_now}, `production` {revision, approved, standing, label, latest_approved}.
- `cw/web/consult.js` `consultPage` loads `new MoodLinks(b, p, {}).load()` (active-only list of the whole project) and `Consult.mount`
  omits the `direction-moodboards` section when there are no active links and no eligible boards. `this.dir` = draft or approved
  direction; a save keeps its id. `api()` throws `StaleNavigation` for a GET answered after a route change or workspace switch.

## Criteria (fixed before code)
- **DH1** A separate native `<details data-testid=direction-link-history data-direction=<dir id>>` is placed by `Consult.mount` after the
  existing section, present even when that section is omitted (no active links, no eligible boards). It is closed initially and makes
  no request until opened. It is not stored or kept globally; a remount builds a new instance.
- **DH2** Opening it issues exactly one `GET {mbBase(b,p)}/moodboard-links?target=<dir id>` (the existing scoped route, no plan, no other
  request, no media). Closing issues nothing. A `Refresh` button inside issues exactly one such GET. No polling, timers or prefetch.
- **DH3** States, each labelled: `loading` ("Reading link history…", earlier rows cleared), `ok` ("As read at <time>"; not a live view),
  `empty` (valid response with zero rows: "No moodboard has ever been linked to this direction." – only for a valid empty list),
  `failed` (request error: "Link history could not be read" + message; not an empty claim), `unavailable` (response fails validation:
  "The link history returned could not be verified, so none is shown." – not an empty claim). `data-state` carries the state.
- **DH4** Validation, whole response: object with array `links`; every row: own `id` matching `^ml_[0-9a-f]{16}$`; `target.kind ===
  "direction"` and `target.id ===` the displayed direction id exactly; `project_id ===` the page project; `board.id` matching
  `^mb_[0-9a-f]{16}$`, `board.project_id` null or the page project; `board.revision` positive integer; `created_at` ISO string that
  parses; `withdrawn_at` null or ISO+parse; `withdraw_reason`, `note`, `board.title` null or string; `states`/`state_labels` arrays of
  strings of equal length. Any failure → `unavailable` (no partial list, no false empty). Other values are read only when typed
  correctly, otherwise shown as "not recorded".
- **DH5** Rows are split: "Linked now" (no `withdrawn_at`) and "Formerly linked" (withdrawn), each in server order. A row shows the
  board title as literal text (quoted), board id, pinned revision, "linked <created>", note, link-state labels as returned, the pinned
  revision's production standing label, and the board's current standing (current/approved revision, set-aside) labelled separately as
  "board now: …". A withdrawn row also shows "withdrawn <time>" and the literal reason (renewal reason as returned). `sources_withdrawn`
  > 0 shows "permission withdrawn for N source(s)". All text via text nodes; no HTML from data.
- **DH6** The only link per row opens the pinned revision through the existing `mlBoardHref(b, row, row.board.revision)` (board's own page
  enforces permission). No image, thumbnail, media fetch, relink, renew, adopt/take, carry or withdraw control inside the history.
- **DH7** Staleness: each read has a turn number; close, refresh and a new open advance it. A success or error from an older turn, or
  arriving after the element left the document, after a route change (`state.nav`) or workspace switch (`state.wsEpoch`), is
  discarded silently. `StaleNavigation` is never shown as an error.
- **DH8** Scope: rows of a predecessor/other direction, other project or workspace are never shown (server scope plus DH4). A new
  direction does not show the old direction's rows.
- **DH9** Existing behaviour unchanged: `MoodLinks`, `mlReadOnly`, active filtering, chooser, take, carry, approval, draft, dirty
  handling, navigation and `C.dir` construction are untouched; existing selectors keep their meaning. Code: one local helper
  `mlDirHistory` in `cw/web/moodlink.js` and one placement line in `Consult.mount`.
- **DH10** Authored tests (`tests/test_parallel_direction_link_history_browser.py`, on the F4-C.3 browser harness, fictional data):
  H1 real route: link, renew (explicit), withdraw; history shows old pinned row with reason/time and the active row; direction row
  unchanged before/after; exact one GET per open/refresh, none on close. H2 available with no active links and no eligible boards;
  genuine empty. H3 a new direction does not inherit history; same-workspace other project and other workspace show none of these rows.
  H4 controlled synthetic responses (labelled) for failed/unavailable/malformed identity/hostile text; stale success and stale error
  after close/reopen and refresh overlap discarded. H5 no history controls, exact pinned href, no media requests, active controls
  intact. H6 static guard on scope of change. Existing tests and pin 1,012 preserved. Not executed in this package.

## Results (source only, UNTESTED)
- Commits on `claude/epic-carson-2uen9r` from instruction main `291d780`: criteria `95b902ed21f9695a02a3061d6400ff5b798a871e` before source
  `f970dbc7add781cb2c5169e10dc590911b0a4167` (`cw/web/moodlink.js` +61: `mlDirHistory` and local `dh*` helpers; `cw/web/consult.js` one
  placement in `Consult.mount`), tests `295a8dbdadea2245d98e367b96244dae3295cc3f`; this report is the branch head.
- Authored 7 methods: H1 (real route: link, explicit renewal, withdrawal; exact GET counts on open/refresh/close; pinned href; literal
  text; direction row unchanged), H2 (own App: no boards, section omitted, genuine empty), H3 (own App: new direction, other project,
  other workspace), H4 ×3 (SYNTHETIC in-page stub: failed vs unavailable incl. wrong identity/project/time/id/states/board; literal
  hostile text, permission/set-aside labels, only Refresh, no media; stale success/error after close/reopen, refresh overlap,
  navigation), H6 static. **0 executed**: no syntax check, discovery, browser or test run (bounds: 0 runtime without admission).
  Existing tests unchanged; pin 1,012 unchanged.
- Limits / untested expectations: behaviour, CSS appearance and harness compatibility (B2/B3 `Base`, `br.events`, CDP microtask timing
  of the stub's plain response object) are unverified. A reopened history re-reads (earlier rows cleared on close) rather than showing
  the previous read. H1 creates links by API (fixture), not by GUI. DH9 non-interference of active controls rests on unchanged code and
  the static guard, not on an executed check. Plan-part withdrawn history remains out of scope. Later evidence needs an independently
  admitted run of this module plus the F4-C.3/final browser modules, with outputs preserved.

## CW-PARALLEL-DIRECTION-LINK-HISTORY-02 — one bounded correction (criteria fixed before code)
Instruction main `efa4377` (review of PR #30 head `8f82051`), issue #31. Continues `8f82051` on a new permitted branch (the session's named
branch already held main `efa4377`, so continuing `8f82051` there would need a force-push, which is forbidden). Source only, **UNTESTED**.
DH1–DH10 stand except where tightened below. Scope: `mlDirHistory`/`dh*` in `cw/web/moodlink.js`, this module, its test file, progress and
the Claude handover. No `app.js`, route, server, schema, API, active link, approval or other consult change.
- **DR1 Owner.** At creation the history records its owner: `state.nav`, `state.wsEpoch`, `state.ws`, the brand, project and direction
  id. It is owned only while attached, `state.nav`/`state.wsEpoch` unchanged, `state.ws` is the brand and `main().dataset.nav` equals the
  owner nav (a route change increments `state.nav` before the new page is drawn, so the old page is still attached in that gap). Not owned
  at open or Refresh → no request and no rows (state `superseded`, "This page is being replaced; nothing was read."). Not owned at
  settlement → the answer is discarded. `route()`/`app.js`/shared lifecycle untouched.
- **DR2 Open state.** Every `toggle` event advances the turn; when the details is open it starts one read, otherwise it shows `closed`. A
  close and reopen that the browser reports as one coalesced `toggle` still starts a new turn, so the earlier pending read can never
  settle into the view. Closing sends nothing.
- **DR3 Refresh while loading.** The `loading` state clears earlier rows and keeps an enabled `Refresh`; each real click sends exactly one
  scoped GET (if owned) and only the latest turn may update the view.
- **DR4 No silent hang.** Unexpected errors in building the view become `unavailable` ("could not be shown") and are logged with
  `console.error`; nothing leaves the view in `loading` after its own turn settled. `StaleNavigation` and stale turns stay silent.
- **DR5 Required keys (actual `_view`).** Each row must have own keys `id` (`ml_`…, unique in the response), `project_id` (= page project),
  `created_at` (ISO), `withdrawn_at` (null or ISO), `withdraw_reason`, `note` (each null or string; missing is invalid), `states`/
  `state_labels` (string arrays of equal length), `target` {own `kind` = "direction", own `id` = displayed direction}, `board` {own `id`
  (`mb_`…), own `project_id` (null or page project), own `title` (null or string), own `revision` (positive integer)}. Any failure →
  `unavailable`. A row with unknown withdrawal is never shown as linked now.
- **DR6 Optional values.** `sources_withdrawn`, `production`, `board.current_revision`/`approved_revision`/`state` are shown only when
  correctly typed, otherwise "not recorded"; never inferred. Pinned standing is labelled "linked revision: …" (or "standing of the linked
  revision not recorded"). Board facts are under "board now: …". When the board's approved revision (or `production.latest_approved`) is
  another revision than the pinned one, the row says "revision N approved — another revision, not linked here". Nothing in the history
  claims a currently active or approved direction.
- **DR7 Tests (authored).** H1 adds exact server ids/timestamps/pins/approval standing, a later approved revision labelled not linked
  here, active controls still present and no mutating control in history. H2/H3 assert the displayed direction id and an empty `links`
  array from the server for that scope. Synthetic: missing `withdrawn_at`/`note`/`withdraw_reason`/`board.title`, duplicate ids,
  malformed optional values (neutral), Refresh clicked during loading (newest success wins, stale error discarded), close/reopen in both
  settlement orders for success and error, and a held route GET that keeps the old page attached: no history request on open or Refresh
  from it, then the new page's own read. No settled-promise rejection is used as evidence.

### Results -02 (source only, UNTESTED)
- Branch `claude/direction-link-history-02-1797809611` continuing `8f82051` (no merge/rebase/force-push): criteria DR1–DR7 `75f008ff8032bf51440608bf0dec163a1ae79e09` before source
  `d36f142ed4435d5fd517acdd37580c5733b592c4` (`cw/web/moodlink.js` only: owner capture, toggle turns, Refresh in loading, render catch with
  `console.error`, own-key validation with duplicate ids, neutral optional values, "another revision, not linked here"), tests
  `521c3cb579a55c05d692864f28a1af3801de43b5`; this report is the branch head. `consult.js`/`app.js` unchanged since `8f82051`.
- Authored 12 methods (was 7): H1 strengthened (later approved revision 3, exact server ids/pins/withdrawal times/created dates, active
  `[data-unlink]` present, no mutating control in history), H2/H3 server-empty prerequisites and exact direction identity, H4 ×3 (settled
  rejection removed), DR5, DR6, DR3, DR2 (four close/reopen cycles, both orders, success and error), DR1 (held route GET, old page attached,
  late answer, Refresh and reopen during the gap → `superseded`, zero history requests, then the new page's own scoped read), H6 static
  (owner check precedes the GET, `console.error` present). **0 executed**: no syntax check, discovery, browser or test run. Pin 1,012
  unchanged; existing tests unchanged.
- Limits: behaviour, harness compatibility (stub hold of route GETs, `B2.save` producing revision 3 with a changed title, approval via
  `approve_via_preview` returning 201 on board decisions, microtask settlement before the next CDP evaluation) unverified. DR2 relies on
  Chrome firing one `toggle` per coalesced close/reopen (observed in the spec, not run here). Owner check uses `main().dataset.nav`, set
  by `render()` before `Consult.mount`. A superseded old page shows a notice until replaced. Later evidence needs an independently admitted
  run of this module plus F4-C.3/final browser modules, outputs preserved.
