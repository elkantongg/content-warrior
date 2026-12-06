# W1f acceptance — adaptive conversational Creative Partner

Fixed **before implementation** (session 14, 2026-12-06). Baseline `a80726e` (W1.5). Requirements:
`docs/VIDEO_REQUIREMENTS.md` CP1–CP10 and D1–D3; runtime rules `docs/RUNTIME_CONTRACT.md` §0, §0a, §0b.
Results are added below the criteria after the run; criteria are not changed after results are seen.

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
