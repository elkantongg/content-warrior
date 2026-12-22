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

# CW-PARALLEL-AGENCY-ROUTING-CONTINUITY-02 — corrective criteria (fixed before code)

Status: **source only, UNTESTED.** Instruction: main `2ed2608` (docs/AGENT_HANDOVER.md, ChatGPT review of -01 findings 1–4).
Baseline: PR #66 head `7997fce`; same scope as -01 (routePanel, messageRouting, free-text entry, adjacent local `route*`
helpers, this document, the focused test file, PROGRESS, Claude handover). One correction only.

## Additional contract facts (read from source at `7997fce`)
- `confirm` validates body shape (`_choice`, `_skip`, `request_key`) before the transaction; inside `run`, `_source` (404/422)
  and the held-reply check (409) run **before** the `request_key` lookup. A same-key replay of an attempt that may already have
  committed can therefore be refused (409/422) or get 404 although the original request exists (e.g. the AI reply became held
  after the original commit). A replay's refusal settles only that replay, not the original.
- Suggest echoes `text` (stripped words), `conversation_id`/`message_id` (null for free text). `choosable` is every routable
  responsibility (final approval excluded). Rendered nested data: `suggested[].matched`, `ai_suggested[].reason`, `ai_basis`,
  `upstream[].label/status/detail/usable/tasks/more_tasks`, `existing_active_tasks[key]`, `existing_active_more[key]`,
  `restricted[].key/why`.
- A created/replayed work request echoes `text`, `chosen` (canonical order), `skipped`, `conversation` (`{id, title,
  message_id}` or null) and `tasks` (one Office task per chosen responsibility, `{id: ot_…, responsibility, …}`). Office tasks
  are never deleted, so every chosen responsibility has exactly one linked task. No request key is returned.

## Criteria (pass/fail fixed now)
- **RC6 replay refusal.** A 409/422 is a definitive refusal only for the FIRST send of an attempt. For an explicit same-key
  retry of an attempt whose outcome is unknown, 409/422 (and every other failure) keeps the frozen body, the same key, locked
  choices and the visible UNKNOWN state, and says that the refusal settles the retry only, not the original attempt. Check,
  same-key retry and acknowledged abandon remain the only ways out. No automatic replay, clear or new key. Initial refusal
  behaviour is unchanged.
- **RC7 suggestion validation.** Before rendering: exact `conversation_id`/`message_id` (free text: `message_id` null,
  `conversation_id` equal to the panel's, null when none); words equal after whitespace collapse to the asked words (free
  text) or the message's own words (conversation entry); `choosable` non-empty, unique, well-formed keys, no final approval;
  every key in `suggested`, `upstream`, `ai_suggested` is in `choosable`, unique within its group, never final approval;
  every rendered nested field has the type that is rendered (strings, string arrays, known upstream status, arrays of
  existing task ids, numeric counts). Otherwise "could not be read, nothing was created". Keyword/AI/upstream/skip
  semantics and selectors unchanged.
- **RC8 success validation.** `done()` only when the 2xx is a `wr_…` request whose words match (as RC7), `chosen` equals the
  sent set, `skipped` equals the sent skip set, conversation identity matches exactly (message entry: id and message id;
  free text in a conversation: id and null message; overview: null), `tasks` has exactly one well-formed `ot_…` task per chosen
  responsibility and no other, and `replayed`, if present, is `true`. Anything else stays UNKNOWN. The view never claims the
  response proves the key or that nothing else exists.
- **RC9 words changed through resolution.** While creating/unknown, the frozen original words and an explicit notice are
  kept. When a refusal or abandon resolves after the overview words changed, the panel does not unlock old choices or issue
  a fresh key for the old words: it becomes non-actionable, keeps the founder's new textarea input, asks for a fresh
  suggestion, and (for abandon) keeps the warning that the abandoned attempt may have created tasks. Unchanged words keep the
  -01 behaviour.
- **RC10 settlement guards.** Every send, retry, check, abandon and close acts only while the panel is current, in the
  required phase, and for the same attempt and generation that rendered its control; a superseded check (by retry, abandon
  or a later state) never changes the panel. A detached conversation or overview entry makes no request. No new API,
  persistence, global guard, timer, polling or model call.
- **RC11 tests authored.** Controlled-response cases for: first refusal vs lost-then-replay refusal (real commit with
  injected loss, then an injected 409 labelled as standing for the server's hold-before-key order); wrong free-text words,
  skips, conversation identity, task set; malformed/dangerous suggestion shapes; stale words on refusal and on abandon
  (replacing the -01 expectation that created with old words); delayed check superseded by retry and by abandon; stale entry.
  0 executed.

## Results -02 (source only)
- Commits: criteria `a0c5a75` (before code), source `5976f81`, tests `312ef90`. Branch `claude/epic-carson-t8p9b3` from PR #66 head
  `7997fce`; no other candidate merged or cherry-picked. Scoped diff: `cw/web/agency.js` (local `route*` helpers, routePanel,
  messageRouting entry guard and words, overview entry guard and edit reporting), this document, the test file, PROGRESS, the
  Claude handover section. `runsBlock`, app.js, server, API, schema, routing keywords, AI suggestion, authority unchanged.
- RC6–RC10 implemented as written. RC11: **6 new methods (17 authored in total), 0 executed**; the -01 expectation in
  `test_rc3_cancel_and_abandon_during_unknown` (Create with old words after an edit) is replaced by the RC9 expectation, noted in
  the test. No criterion is claimed passed; JavaScript and Python were not parsed or run.

## Limits -02
- UNTESTED, static only. The replay-refusal case uses an injected 409 standing for a source fact (check order in `confirm`); no
  real held-reply fixture was built.
- RC7/RC8 compare words after whitespace collapse only (server returns stripped words); case differences are treated as
  foreign. Valid responsibility keys are those in the same response's `choosable` (the client holds no fixed list), so a
  response that is internally consistent but wrong about routable keys is not detectable here; the server still validates
  every create.
- RC8 relies on Office tasks never being deleted (exactly one task per chosen responsibility); if that ever changes, a real
  replay would show UNKNOWN (safe side) rather than success.
- Only the overview reports word edits; a conversation message is immutable. On success the page re-renders (`done`), so the
  overview textarea is reset as before -02.
