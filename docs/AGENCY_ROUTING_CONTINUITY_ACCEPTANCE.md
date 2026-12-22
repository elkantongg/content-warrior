# CW-PARALLEL-AGENCY-ROUTING-CONTINUITY-01 — acceptance (criteria fixed before code)

Status: **source only, UNTESTED.** No test, syntax check, browser, CI, install or inference was run by Claude. Authority:
founder parallel delegation `042fd97`, agency priority `4284f76`, instruction `062578e` (docs/AGENT_HANDOVER.md). Base main
`062578e` (= `dc64326` + instruction). PR #64 and every earlier candidate are excluded.

## Scope
- `cw/web/agency.js`: `routePanel`, `messageRouting`, the free-text entry in `agencySection`, and new strictly local helpers
  next to them. Original blob `4f71656669f8037f799d549a7bb91ff545bcc8c1`. `runsBlock`, app.js, server, API, schema, routing
  keywords, AI suggestion, authority and dependency semantics are unchanged.
- New test source `tests/test_agency_routing_continuity_browser.py` (authored, not executed). Original suites unchanged.

## Contract facts used (read from source at base, not assumed)
- `POST …/agency/suggest` (cw/server.py `h_agency_suggest`, cw/agency.py `suggest`) stores nothing; response carries `text`,
  `conversation_id`, `message_id`, `suggested`, `upstream`, `choosable`, `existing_active_tasks`, `basis`, `ai_suggested`.
- `POST …/agency/requests` (`confirm`): body keys, choices, skip and key are validated before the transaction
  (ValidationError → 422 in `h_agency_confirm`); every Conflict (held reply, key used for a different request, duplicate
  active routing → 409) and every source error is raised inside `Office._tx`, which rolls back. After COMMIT only
  `self.request()` runs, which can raise NotFound (404) or an internal error (500). Same `request_key` + same digest returns
  the existing work request (`replayed`, 200); otherwise one is created (201). So: **409 and 422 are definitive refusals with
  nothing created by that attempt; every other failure (404, 5xx, network, workspace switch, malformed 2xx) is UNKNOWN.**
- `GET …/agency` lists at most 50 recent work requests (`LIMIT`) without `request_key`; it cannot prove which request a key
  created, nor that none exists.
- app.js `api()` throws StaleNavigation for a POST only when the workspace epoch changed.

## Criteria (pass/fail fixed now)
- **RC1 ownership.** A panel snapshots its source (`text`/`conversation_id`/`message_id`/`reply_message_id`), the route
  (`state.nav`) and workspace epoch. A suggestion renders only when the panel is still attached, current, not invalidated,
  and the response passes a shape and identity check (same message/conversation; same words for free text). Stale or
  detached responses and errors change nothing; an invalid suggestion shows an explicit "could not be read, nothing was
  created" message. Clicks on a stale panel do nothing. Editing the overview text invalidates a panel that has no
  unresolved create (it becomes non-actionable with an explicit note); an unresolved panel is kept and states that it uses
  the words it was asked about. Nothing is routed automatically.
- **RC2 choices.** Keyword suggestions stay ticked; AI suggestions, upstream stages, skip boxes and "other" stay unticked;
  final approval is never offered. The founder's ticks/unticks are what is sent. Deterministic vs AI labelling, dependency
  effects and selectors (`route-*`, `data-resp`, `data-skip`, `data-up`, `data-ai`) are unchanged.
- **RC3 create.** On Create the exact body (chosen, skip, source, key) is snapshotted and frozen; choices, Create and Cancel
  are locked while in flight. One request in flight. 409/422 → refusal shown, "nothing was created by this attempt", choices
  unlocked, a fresh key for the next attempt. Any other outcome → UNKNOWN state (`data-route-state=unknown`): visible notice
  that tasks may already exist; choices stay locked; explicit actions only: **Check current work requests** (GET, read-only;
  reports matching recent requests and says the list cannot prove which key created them or that none exists; a failed
  check leaves UNKNOWN), **Retry the same request** (identical frozen body and same key — permitted by the existing replay
  contract), and **Abandon** (enabled only after ticking an acknowledgment that tasks may exist and creating again may
  duplicate them; then a fresh key). No automatic retry, no persistence, no cross-view guarantee. `done()` (re-render) is
  called only on a 2xx whose shape and identity match the request (work-request id, chosen set, source) and only while the
  panel still owns the view; a malformed 2xx is UNKNOWN, never success.
- **RC4 continuity.** During a failed or superseded read or a refused/unknown create, the overview text and the panel's
  choices are kept within the same owner. A panel never acts after its workspace/route changed. No external call or model
  execution is added; the only calls are the existing suggest/requests/agency routes.
- **RC5 tests authored.** Deterministic controlled-response browser cases (fetch held in-page) for: conversation and
  overview entry, stale replacement and route switch, invalid suggestion, text edit, selected vs unselected sent, duplicate
  create, definitive refusal, lost and malformed response with immutable same key, cancel/abandon during unknown, success
  under current ownership. Count recorded below; 0 executed.

## Results
See "Results (source only)" below, filled after implementation.

## Results (source only)
- Commits: criteria `ae379d7` (before code), source `7a5a6a4`, tests `b8e27bb`. Scoped diff: `cw/web/agency.js` (routePanel,
  messageRouting comment, agencySection free-text entry, new local `route*` helpers above routePanel), this document, the new
  test file, PROGRESS and the Claude handover section. `runsBlock`, app.js, server, API, schema unchanged.
- RC1–RC4: implemented as written. RC5: **11 authored methods, 0 executed** (no syntax check, browser, CI or test run).
  No criterion is claimed passed.

## Limits
- UNTESTED. Static review only; JavaScript was not parsed or run.
- When the route or workspace changes while a create is in flight, the panel is gone and the outcome is not shown; the new
  page shows whatever the server holds. No persistence or cross-view tracking of an unknown outcome (out of scope).
- The read-only check matches recent requests by words and chosen set only; the view has no request key, lists at most 50,
  and cannot prove identity or absence. 404 on create is treated as unknown because it can also come after COMMIT.
- A detached panel's stale response is ignored by `isConnected`; the route-switch test cannot observe promise settlement
  directly and asserts only the absence of rendering.
