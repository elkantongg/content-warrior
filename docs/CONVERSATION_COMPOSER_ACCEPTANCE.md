# CW-PARALLEL-CONVERSATION-COMPOSER-01 — conversation composer continuity

Status: criteria fixed BEFORE code (this commit). Source only, UNTESTED: no syntax check, test discovery, browser run, CI,
install, probe or inference was executed (task bounds). Fictional fixture data only.

Authority: founder parallel delegation `042fd97`, agency priority `4284f76`; ChatGPT handover entry
CW-PARALLEL-CONVERSATION-COMPOSER-01 (main `dee02f8`, coordination on `1b537d0`). Aligns W1f F2–F5/F9/F11, W1f-C C4,
W1f-D N1–N3, F3-D S4.1, F4-C.3 N9 and the F4-D.3 message/editor boundary.

## Scope
`cw/web/partner.js` `conversationPanel` composer only: Send, read-only scope preview, scope confirmation and outcome,
plus local helpers inside that function. Untouched: shared `scopeChoice` (other callers), `bridgeBox`, offers, retry /
more-context / hold logic, inline editors, moodboard, app.js, server, runtime, schema, AI contracts.

## Server facts this relies on (read, not changed)
- `POST …/scope-preview` returns `interpret_scope`: `{scope, description, ambiguous[], narrowing: bool, mentions[]}`;
  read only, no model call. A narrowing request with no certain reading has `scope: null` and ≥1 `ambiguous` reason.
- `POST …/messages` validates (`message_body`), checks holds/scope gate/conversation scope/delegation and the daily cap,
  then STORES the user row, then may call the model, then `_finish` stores the reply and may import a proposal
  (which can raise after the user row and model call were committed). It returns the full conversation (`get`).
  There is no request key. `CapReached` (HTTP 429) is raised only before the user row is stored.
- `consult_only: true` with `assistance: propose` is refused by the server (422).

## Criteria (pass/fail, fixed now)
- **CC1 ownership.** The composer captures its mount owner (workspace epoch, nav counter, brand, conversation, hash).
  No preview, confirm, send, check or unlock may start, and no settlement may render, clear a draft or call `route()`,
  unless the owner is still current and the composer is attached.
- **CC2 single flight.** One preview or send at a time per composer; Send is disabled while a preview or send is in
  flight; duplicate clicks start nothing.
- **CC3 supersede.** Editing text, mode, task or consultation while a preview is in flight or a scope choice is shown
  discards that preview (generation counter); its late response renders nothing and its confirm/widen/reword controls
  post nothing. A confirm also re-checks the current inputs against the preview snapshot before posting.
- **CC4 preview validation.** A preview without a boolean `narrowing`, or narrowing with neither a usable scope
  (object + non-empty description) nor ≥1 ambiguous reason, is shown as unreadable and nothing is sent. No missing or
  malformed reading is treated as broad. Widening keeps the existing explicit acknowledgement (shared `scopeChoice`).
- **CC5 consultation.** Consultation-only ticked with Structured proposal selected is refused in the UI with an
  explanation; mode is never switched automatically; nothing is sent.
- **CC6 frozen payload.** The exact body is frozen at the explicit send; inputs are read-only until the outcome is known.
  One request per attempt; no automatic retry; no invented idempotency key.
- **CC7 outcome validation.** A success response counts as "stored" only if it is this conversation (id and brand) with
  a messages array containing a NEW user message (id not in the history captured at mount) with exactly the sent words
  and assistance. Anything else is "outcome unknown". Matching text is not claimed as proof that this click caused it.
- **CC8 refusal classification.** Only HTTP 429 (daily cap, raised before storing) is reported as "not stored"; every
  other failure, lost response or malformed success is "outcome unknown: the message may already be stored and an AI
  call may have been made". Text is kept.
- **CC9 explicit check and unlock.** In "unknown", the founder can run a read-only check of the current conversation
  showing new messages since mount (no caller attribution) and/or unlock the composer only after ticking an explicit
  acknowledgement of possible duplicate messages and AI calls. Unlocking never sends; a later Send goes through the
  normal fresh preview/confirmation. Nothing is retransmitted automatically.
- **CC10 drafts.** Success clears the textarea/draft only if it still holds the sent words; failures keep the text and
  the per-conversation in-memory draft. A detached or superseded settlement never touches drafts. No new persistence.
- **CC11 bridge interlock.** While a send is in flight or unknown, the composer's bridge export button is disabled
  (local, no bridgeBox change) so the same words cannot be exported while the direct turn is unresolved.
- **CC12 leave guard.** A sending or unknown turn counts as unsaved work for the existing navigation guard.

## Amendment 1 — CW-PARALLEL-CONVERSATION-COMPOSER-02 (fixed BEFORE the corrective code)
Authority: ChatGPT review of PR #74 head `63e8289` (handover main `87fb2d7`). Baseline `63e8289`. Same scope; still
source only, UNTESTED. These criteria replace the named parts of CC4, CC7, CC9, CC11 and CC12; the rest stands.

Server facts read for this amendment: `validation._str` applies Python `str.strip()` before `_clean_text` (controls other
than tab/newline/CR refused, lone surrogates refused) and stores the stripped text. A new user row carries `id`
(`ms_` + 16 hex), `conversation_id`, `brand_id`, `role: user`, `assistance`, `task` (null for discuss), `text`,
`status` `stored` (sent for an AI call) or `not_sent` (no runtime authorised; no call), and `grounding.consult_only: true`
only when consultation-only was asked. `get` returns `id`, `brand_id`, `project_id` and `messages` in created order.
`interpret_scope` returns exactly `{scope, description, ambiguous, narrowing, mentions}`; broad = `narrowing false,
scope null, ambiguous [], description ""`; narrow = `scope {targets}` from `scope_body`, non-empty description, no
ambiguous; ambiguous = `scope null`, `description ""`, ≥1 reason. `scope_body` needs `targets` (1–20), treatment
`{section, field}` with a treatment field, item `{section, id, fields}` with an item id and unique item fields, and the
section must belong to the chosen task (`TASK_SCOPE`).

- **CC13 normalisation.** The composer compares stored words with the sent words after the same leading/trailing
  whitespace removal Python `str.strip()` applies (explicit character list). The textarea keeps the exact raw draft; the
  payload is the raw draft (the server strips). No other equivalence (case, inner whitespace, Unicode normal form) is
  assumed. Residual: a Unicode-version difference in Python's whitespace table is not covered.
- **CC4a full preview shape.** Exactly the five keys with the types above; the three readings must each be internally
  consistent; a narrow scope must pass a local mirror of the `scope_body` shape and the task's sections. Anything else is
  unreadable: no Send, no widen, no confirm. The server's `scope_gate` stays the authority (mirror may drift; disclosed).
- **CC7a observed record.** A response (send or read-only check) is usable only if its `id`, `brand_id` and `project_id`
  equal this conversation's, every message is an object with a distinct `ms_` id, this conversation and brand, a valid
  role, and every id captured at mount is still present. A matching record is a NEW user row with the normalised words,
  the sent assistance, task (null for discuss), consultation flag and status `stored` or `not_sent`. Exactly one match
  is required; zero, several, or any malformed/contradictory row is "outcome unknown". A match is shown as "a matching
  record exists" with its real status (`stored` = sent for an AI reply; `not_sent` = saved, no AI call) and whether a
  later assistant row exists, never as caller attribution or proof of a completed AI reply.
- **CC9a stale controls.** Every unknown/check/show/unlock/acknowledgement control is bound to its attempt number, and
  show additionally to the read generation it came from; a check settles only if its attempt and read generation are
  still current. A retained control from an earlier attempt or read changes nothing (no unlock, no clear, no route).
- **CC11a bridge limit.** The export interlock stays one way: it blocks this composer's export button while a direct send
  is in flight or unknown; it does not stop an export already started, the bridge import, or other views. Claimed as no
  more than that.
- **CC12a navigation honesty.** The shared discard dialog says "nothing has been saved", which is false for a sending or
  unknown turn, and same-workspace navigation uses `state.leave` (owned by moodboard/inline editors). So the composer no
  longer registers sending/unknown in `state.guards` and its unsent-text guard applies only before a send; instead the
  sending and unknown notices state that leaving does not cancel the request, is not warned and drops this notice, and
  that the words stay in this workspace's in-memory draft. Remaining boundary disclosed, no shared change.

## Tests (authored, not executed)
`tests/test_conversation_composer_browser.py`: deterministic held / injected responses via a page-level `fetch` wrapper
around the real fictional fixture server. Injected outcomes are labelled as injected; server facts come from the API.

## Results (source only, UNTESTED)
Criteria `382dd74` before source `935d5bf`; tests `02bd0f5` (10 authored methods, 0 executed). No syntax check, discovery,
browser, CI or existing test re-run; no criterion is claimed as passed. Existing W1f-C/W1f-D/F3-D browser tests were not
re-run against the change.

## Limitations (static)
- The scope preview contract cannot bind a draft revision; the server's own `scope_gate` re-check stays the authority.
- Matching words in a new user message are not proof that this click stored it (no request key in the API); a message
  added in another tab with identical words would read as "found".
- Only 429 is classified as not stored. A 422/409 raised by `message_body` or the pre-store gates is also pre-commit, but
  the same statuses can come from the proposal import after the user row is stored, so they are shown as unknown.
- A settlement after the view was replaced touches nothing, so the per-conversation in-memory draft may still hold the
  sent words when the founder returns; the leave guard (CC12) warns before leaving while sending or unknown.
- The bridge interlock covers this composer's export button only; the bridge reply import, offers, retry, more-context,
  inline editors and other views are not coordinated. The bridge `done` callback now routes only if this view is live.
- Unknown state lives in the mounted view only; any rerender or navigation drops it (disclosed, no persistence added).
- `scopeChoice` widening ids still use `Date.now()` (shared, untouched).

## Amendment 1 results (source only, UNTESTED)
Baseline PR #74 head `63e8289`; criteria `8e0a69f` before source `615d221`; tests `b1e3dab` (10 new methods, 20 authored in
total, 0 executed). No syntax check, discovery, browser, CI or re-run of existing tests; no criterion is claimed as passed.
Scope: `conversationPanel` composer and its local helpers, this document, the composer test file, PROGRESS and the Claude
handover section. `scopeChoice`, `bridgeBox`, offers/retry/inline editors, app.js router, server, schema and AI contracts
untouched.

Test notes: cases 11, 15, 16, 17 and 19 use only real fixture-server responses; 12 (not_sent), 13 and 14 use INJECTED bodies
(13 and 12 are built from a real readback, then altered); `__cc.done` in the fetch wrapper records when a held real request
actually resolved (case 19). Case 15 asserts the sent scope and the stored user row only, not the reply or proposal outcome.

## Amendment 1 limitations (static)
- CC13 mirrors Python's whitespace table as of current CPython; a different Unicode version may differ at the edges.
  Words the server refuses (controls, surrogates) produce an error, not a match.
- CC4a mirrors `scope_body`, `TASK_SCOPE`, `ITEM_FIELDS` and `TREATMENT_FIELDS` in the page; a server change there would
  make the page refuse readings it could accept (fails safe) until the mirror is updated. `scope_gate` stays the authority.
- CC7a requires every message id seen at mount to remain; a legitimate server deletion would read as "unknown" (safe side).
  An identical message from another tab still reads as "a matching record exists" (no request key; no attribution claimed).
  The not_sent case is tested only by injection; no real no-runtime server is started in this file.
- CC12a: while sending or unknown, cross-workspace switching and same-workspace navigation are NOT warned by the composer
  (the shared dialog's "nothing has been saved" would be false and `state.leave` belongs to other editors). The words stay
  in the per-conversation in-memory draft within the workspace; a workspace switch clears that draft (existing behaviour).
  A truthful navigation warning needs a shared router/dialog change: remaining boundary, not done.
- CC11a: one-way, this composer's export button only; an export already started, the bridge import and other views are not
  coordinated.

## Task #162 — port onto `main` (after PR 157). Criteria fixed BEFORE the port and BEFORE any run
Source: PR 76, commit `74331c56dd01828f68132f8cf95b46788b4c8ddd` (stacked on PR 74), never executed. Its "Results" and
"not executed" statements above describe that draft, not this branch. Requirements: D3, CP1, CP2, CP9. Synthetic data only.
No server, stored-data or approval change.

- **T1.** A browser test driving the real page makes a send fail and finds the typed message.
- **T2.** A send whose answer is lost is called uncertain and is not repeated by itself. This also holds when the answer is
  lost because the founder switched workspace or left the conversation while it ran.
- **T3.** A late answer changes nothing after the founder has moved to another conversation or workspace: no page content,
  no route, no draft. It is only remembered, in page memory, for the conversation it belongs to and applied on return.
- **T4.** The browser tests of PR 157 (`tests/test_manual_bridge_continuity_browser.py`) pass unchanged.
- **T5 (PR 157 kept).** A redraw of, or return to, the same conversation keeps the composer editable for newer words,
  keeps them, and clears only words that are still exactly the ones sent. The kept bridge box is unchanged apart from T6.
- **T6 one unresolved send per conversation.** While a send is in flight or uncertain, no view of that conversation
  (redrawn or returned to) offers Send or bridge export, and the sent words are shown. This replaces the parts of CC9,
  CC10, CC11a and CC12a that said unknown state lives only in the mounted view.
- **Evidence.** Each corrected defect has a test that fails without the correction. The full suite, run module by module
  as `cw-tests` runs it, shows no unexpected failure.

## Task #162 results
Where run: a cloud Linux machine, headless Chrome for Testing 159, `office/ci/sitecustomize.py` substitutes. Not run: a real
Mac, a real AI runtime, a real `not_sent` server, `cw-tests` on a pull request (none opened). Synthetic data only.

First runs, before any correction:
- The draft's 20 browser cases on its own commit `74331c56`: 20/20 passed.
- The same source merged onto `main` by hand only where the text conflicted: its 20 cases passed; PR 157's 38 browser cases
  ran with 3 errors (`test_e1_newer_words_survive_a_send_finishing_after_redraw`, `..._after_return`,
  `test_e1_sent_words_are_cleared_after_a_redraw`): after a redraw or return the thread never showed the sent message.

Corrections and the test that fails without each (cases 21-29 run against that hand merge: 7 failed, 21 and 27 passed):
| Defect | Test |
|---|---|
| A late answer after a redraw or return was dropped (the 3 errors above) | the 3 PR 157 cases |
| Answer lost while away: on return the words were offered again, not called uncertain | 22 |
| Workspace switch during a send: the same | 23 |
| Redraw during a send: Send and bridge export offered again for the same words | 24 |
| Stored while away: the sent words stayed in the box, ready to send again | 25 |
| Refused (daily cap) while away: never said | 26 |
| The kept bridge box's "Show it in the conversation" stopped working after a redraw (introduced by the draft) | 28 |
| Ending a direct send re-enabled the bridge export that the bridge itself had locked (introduced by the draft) | 29 |

Cases 21 (real server refusal of a control character; words kept) and 27 (another conversation untouched) test T1 and T3;
they are not corrections. No existing test was edited.

## Task #162 limits
- The kept send is page memory only: a reload or close loses it and the unsent draft, without a warning.
- "A late answer changes nothing" (T3) means no page, route or draft changes while elsewhere. On return to that conversation,
  words that were stored are removed from its box, so they cannot be sent twice.
- After a workspace switch the reply is not read (`api()` discards it), so the send is called uncertain even if it succeeded.
- No request key exists in the API: another tab, or a second browser, is not coordinated, and "a matching record exists"
  is not proof of which click stored it.
- A bridge export already running does not block Send (one-way, CC11a). Offers, retry and more-context send their own
  requests and are not covered.
- Only 429 is called "not stored"; other refusals made before storing are shown as uncertain.
- The page-side copy of the scope shape (CC4a) must follow any change in `cw/proposals.py`.

## Task #162 full suite
All modules of `control.py select --all`, run one at a time through `office/ci/run.py` in ten parts on the branch code:
1188 run, 0 skipped, 2 unexpected failures (the listed known Linux failures aside):
`test_w1b.W1b.test_z_no_server_errors_logged` (media worker `ChildProcessError` in the server log) and
`test_f4c2_browser.Sixty.test_m18_previews_only` (93 picture requests for 60 pictures). Both modules were then re-run once
on the branch and once on `main`: 26/26 passed both times. Neither exercises the conversation composer by reading; they are
taken as intermittent, with the cause not established. The first run keeps its two failures.
