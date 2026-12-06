# W1f acceptance — adaptive conversational Creative Partner

Fixed **before implementation** (session 14, 2026-12-06). Baseline `a80726e` (W1.5). Requirements:
`docs/VIDEO_REQUIREMENTS.md` CP1–CP10 and D1–D3; runtime rules `docs/RUNTIME_CONTRACT.md` §0, §0a, §0b.
Results are added below the criteria after the run; criteria are not changed after results are seen.

**Session 15 note:** in the authoritative roadmap this milestone is **W1f-A** (creative authority and a flexible
workflow). F8 (a real in-app model reply) is carried into **W1f-B** as G5 in `docs/W1F_B_ACCEPTANCE.md`.
The criteria below are unchanged.

## Runtime gate (decided before build)
No runtime and no data transfer is authorised by the founder at the start of this session. Therefore:
- No external inference call is made in this session. Installed local models stay blocked by the resource
  rule (swap 2.8 GB of 4 GB used at session start).
- The adapter is built provider-independent and **disabled until the founder writes a local runtime config**.
- Tests use a **test fixture adapter**, enabled only by an environment variable in the test harness, labelled
  `test_fixture` in every stored message, the API and the UI. Fixture replies are never AI evidence.
- **F8 and every criterion that needs model intelligence are BLOCKED (founder decision)**, not passed.

## Criteria (pass = every listed check holds; one failure fails the criterion)
| # | Criterion | Pass check |
|---|-----------|------------|
| F1 | Regressions | All existing suites (W1a–W1.5) pass in one full run with the W1f suites. |
| F2 | Workspace-specific conversations | Conversations created in workspace X are listed only in X; after a workspace switch in the browser and after a server restart, X's and Y's conversation lists and messages are unchanged and separate. A conversation id from X used under Y's URL returns 404 and changes nothing. |
| F3 | Brainstorm without a plan | In a workspace with **no project and no plan**, a conversation can be created and a message sent and stored; with the fixture runtime a reply is stored and no project, brief, plan, request or proposal row is created. |
| F4 | Different assistance levels | In one project, the same conversation accepts a `discuss` message (natural-language reply, no proposal created even if the reply contains JSON) and a `propose` message for a named task (a validated proposal linked to the reply). A `propose` request without a project or draft plan is refused with a clear 400/409, and nothing is created. |
| F5 | User script and locks preserved | A founder-written scene marked `locked` cannot be changed or removed by a proposal: the import is stored as invalid with a lock error, accept is impossible, and the scene is byte-identical afterwards. A proposal with task `shot_list` that updates a script scene is refused (task scope). A founder save can still lock/unlock (explicit user action). |
| F6 | Rejected proposals not applied | A rejected proposal cannot be accepted (409). Re-importing an identical op from a rejected proposal is refused as a recorded rejection. Plan content unchanged by both. |
| F7 | Selective acceptance updates drafts | Accepting 2 of 3 ops from a conversation proposal creates a new draft revision containing exactly those 2 changes, labelled `ai_proposal`, with the third absent; the stored runtime label is the adapter's (fixture in tests). |
| F8 | One real authorised model response in-app | **BLOCKED** unless the founder authorises a runtime in this session. Never satisfied by a fixture or a manual paste. |
| F9 | No cross-workspace leakage | The context sent to the adapter for a conversation in X contains no name, id or text of workspace Y, and no global founder notes; checked by inspecting the exact payload the adapter receives. Conversation and message routes reject mismatched ids with 404 before reading the body. |
| F10 | Disclosure | `/api/session` and the partner page show the actual runtime status (`not_configured` / configured provider and model / `test_fixture`), limits (timeout, max tokens, daily request cap) and that cost is not metered by the app; the fixture is visibly labelled "test fixture — not AI". |
| F11 | Browser workflows | Headless-Chrome test: start a workspace conversation with no project, send a message, see the stored reply labelled fixture; switch workspace and back; open a project conversation; request a proposal; selectively accept; plus the cross-workspace deep link with unsaved edits shows the unsaved prompt and "Stay" keeps the workspace and the edits. |
| F12 | Bounded resources | Message ≤ 4000 chars; ≤ 200 conversations per workspace; context ≤ 32 KiB with at most the last 20 messages of the same conversation; adapter timeout ≤ 60 s, 0 retries, daily request cap enforced (429 at cap); idle server RSS stays < 80 MB and no background thread or poller is added. |

## Reliability corrections in scope
- R1 Cross-workspace deep link bypassed the unsaved-work prompt (W1.5 limitation) → F11.
- R2 Proposal summary vs ops: the summary is the model's own text; the app shows a deterministic op summary
  beside it and warns when the summary names a number found in no op or claim (heuristic, not proof).
- R3 Proposals required a project and a plan for any AI help → conversations need neither (F3); proposals
  still target a draft plan, by design.
- R4 Granular authority: task scope, item locks, rejected-op memory (F5, F6).

Deterministic checks verify structure, scope and authority. They do not verify creative quality or
semantic accuracy.

## Results (session 14, 2026-12-06; added after the run, criteria above unchanged)
Final run: **108/108 in one full run** (`evidence/w1f/test_run.txt`; 96 earlier + 9 W1f server + 3 W1f browser).
The first full run had 3 errors (`evidence/w1f/test_run_attempt1_failed.txt`); all attempts are in
`evidence/w1f/test_attempts.md`. State: executed and technically validated by the builder, with the test
fixture only. Not independently reviewed, not founder-accepted.

| # | Result | Evidence |
|---|--------|----------|
| F1 | **Pass** (one run, not three) with 7 documented contract changes to earlier tests (below) | `test_run.txt` |
| F2 | **Pass** | `test_w1f.py` f2_f9, f2_restart; browser test_a |
| F3 | **Pass** (fixture reply) | f3; browser test_a, screenshot 01 |
| F4 | **Pass** (fixture reply) | f4_f7; browser test_b |
| F5 | **Pass** | f5 |
| F6 | **Pass** | f6 |
| F7 | **Pass** (fixture reply) | f4_f7, `evidence/w1f/f7_selective_accept.json`; browser test_b, screenshots 02–03 |
| F8 | **BLOCKED (founder decision)**: no runtime or data transfer authorised; no external or local inference was run | `RUNTIME_CONTRACT.md` §9 |
| F9 | **Pass** (payload inspected; route sweep 404 incl. conversation routes) | f2_f9; `test_w1_5` w7 |
| F10 | **Pass** | no-runtime test; screenshots; sidebar |
| F11 | **Pass** | `test_w1f_browser.py`, 5 screenshots in `evidence/w1f/screenshots/` |
| F12 | **Pass**: message 4000, context ≤ 32 KiB / ≤ 20 messages, 429 at the daily cap, idle RSS 34 MB, 0.0 % idle CPU, no thread or poller added | f12, daily_cap |

Intelligence criteria (creative usefulness, Scenario A/B/C quality, clarifying-question judgement) were **not
tested**: they need a real model (F8). Fixture replies prove plumbing only.

**Contract changes to earlier tests (each marked "W1f contract change" in the test):**
1. `ai_runtime` in `/api/session` is now the integrated runtime's status (`not_configured` by default); the
   bridge moved to `manual_bridge`.
2. W1e replies spanning sections now use task `revision` (task scope enforced).
3. W1e helper ops carry the request id; one cleanup reject removed (rejected ops are remembered).
4. Schema version 7 in the migration tests; new v7 tables must be empty after migration.
5. The W1.5 route sweep includes the conversation routes.
6. Capability text and sidebar text updated.
7. W1d: a plan can start without an approved direction (R5 below).

**Extra correction found during build (R5, D1/Scenario B):** plan creation required an approved creative
direction, a mandatory consultation stage contradicting D1 (the session-13 status line said it was optional;
it was not). The gate is removed; the plan pins "none" and re-pinning links a later direction.
