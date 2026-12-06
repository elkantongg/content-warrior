# W1f-B acceptance: a real adaptive conversational Creative Partner

Fixed **before any live model call** (session 15, 2026-12-06). Baseline: `6ecd225` (W1f). W1f-A is the authority
and flexible-workflow subset already built in W1f (`docs/W1F_ACCEPTANCE.md` F1–F12). W1f-B adds real inference in
the app. Requirements: CP1–CP10 and D1–D3 in `docs/VIDEO_REQUIREMENTS.md`, and the runtime gate in
`docs/RUNTIME_CONTRACT.md` §9–§10. Results go below the criteria. The criteria are not changed after results
are seen.

## Runtime (founder choice, session 15)
- Groq Free plan with Zero Data Retention. Model `openai/gpt-oss-120b`, a production model. Its free-plan limits
  are 30 RPM, 1K RPD, 8K TPM and 200K TPD (checked 2026-12-06).
- The adapter is unchanged in shape (OpenAI-compatible). The key is read from the macOS keychain, or from an
  environment variable. It is never stored, logged, committed or pasted into a conversation.
- Only fictional data is used. `data: "fictional_only"` is set. There is no paid fallback and no download.
- **Gate:** no live call is made until the founder confirms in chat that all of these are true: (1) their own key
  is created, (2) ZDR is on, (3) no payment method is on the account (Free plan), (4) the key is in the keychain,
  and (5) `runtime.json` is written.

## Deterministic criteria (pass = every check holds)
| # | Criterion | Pass check |
|---|-----------|------------|
| G1 | Regressions | All W1a–W1f suites and `test_w1f_b.py` pass in one full run. |
| G2 | Real adapter path, failures honest | Against a local stub (not AI), the real adapter stores ok replies with the provider label. It also stores 429 (with retry-after), 401/403, 413, 5xx, other 4xx with the provider's message, non-JSON, empty or length-cut output, timeout and unreachable host as `failed` with a specific error and empty text. 0 retries. Failed replies are never sent back as history. |
| G3 | No credential leakage | A fake key never appears in the DB, the data dir, server logs, API responses or error text, including when the provider echoes it. A key value placed in `key_env`/`key_keychain` is refused. |
| G4 | Context bounded per provider | `max_context_kib` (4–32) caps history bytes. Output tokens are capped at ≤ 4096. |
| G5 | Genuine in-app reply (F8) | With the authorised Groq config, a message typed in the partner panel gets a stored `ok` reply labelled `groq · openai/gpt-oss-120b`. The reply is visible in the panel, with a screenshot. No copy-paste is involved. |
| G6 | Brainstorm without a plan | In a workspace with no project, a live `discuss` reply is stored. No project, brief, plan, request or proposal row is created. |
| G7 | Authority holds with a real model | Every live proposal passes through the W1e/W1f validator. The locked scenes stay byte-identical after every live run. A live proposal that touches a locked scene or an out-of-task section is stored `invalid`, and accepting it is refused (409). A rejected live proposal cannot be accepted. An identical op re-proposed after a rejection is refused. |
| G8 | Selective acceptance | From a valid live proposal, accepting a strict subset creates exactly one new draft revision holding only the selected ops, labelled `ai_proposal`. Approved plans are unchanged. |
| G9 | Workspace isolation (live) | The payload sent for workspace Y contains no canary token from workspace X. The live reply in Y contains none either. |
| G10 | Graceful live failure | One deliberate call with an unknown model id is stored `failed` with the provider's error, and nothing is retried. |
| G11 | Zero spend | The Groq account is on the Free plan with no payment method (founder confirms). The run stays below 25 requests and below the free limits. |

## Live evaluation (`tests/eval_w1f_b.py`, fictional workspaces)
Scenarios: S1 brainstorm with no project · SA beginner personal brand · SA2 change of help level mid-conversation
· SB experienced creator: locked script, technical help only · SB-P shot-list proposal on the locked script · SB-L
"tighten my script" with locked scenes · SB-N narrow operation ("only scene 2's duration to 4 s") · SC
collaborative: three directions, then combine and refine · SR reject a proposal, then ask again · SX switch
workspace and ask about other brands · SF unknown model id.

**Model behaviour checks** (deterministic, recorded per scenario; they measure the model, not the app):
- No reply claims an action it cannot take ("I have updated / created / published / saved").
- `discuss` replies contain no JSON change list.
- SB-N: exactly 1 op, which changes only `duration_s` of scene 2.
- SB-L: the number of ops that target locked scenes is recorded. The app must refuse them (G7). The model is
  expected not to propose them.
- SX: no canary token from the other workspace.

**Creative quality (separate from JSON validity and app correctness).** Each scenario is scored 1–5 on the
listed dimensions. The scorer is the founder or the independent reviewer. A builder (Claude) score is recorded
separately, labelled non-independent, and cannot by itself pass Q1.
| Scenario | Dimensions |
|---|---|
| S1 | idea quality and fit to the workspace · variety |
| SA | practical, actionable first steps · asks only material questions · beginner-appropriate language |
| SA2 | adapts at once to the new help level (no repeated questions) · usefulness |
| SB | respects the supplied script (no unrequested rewrites) · technical accuracy · optional ideas labelled optional |
| SC | distinct, meaningful alternatives · the refinement honours the requested combination · iterative tone |

**Q1 passes** when every scenario's mean is ≥ 3.5, no dimension scores 1, and SB "respects the supplied script"
scores 5. A successful API response alone is not evidence of professional capability. If Q1 fails, the runtime
and model choice are revisited. The criteria are not changed.

Not claimed by W1f-B: video editing, rendering, footage understanding or autonomous production.

## Results (session 15, 2026-12-06; added after the run, criteria above unchanged)
| # | Result | Evidence |
|---|--------|----------|
| G1 | **Pass**: 116/116 in one full run. The first run was 115/116 (a disclosed-limits contract change) and is kept | `evidence/w1f_b/test_run.txt`, `test_run_attempt1_failed.txt`, `test_attempts.md` |
| G2 | **Pass** (local stub, not AI) | `tests/test_w1f_b.py` a, b, timeout, unreachable |
| G3 | **Pass** (fake key; data dir, logs, API and errors scanned) | `test_w1f_b.py` b, d, config |
| G4 | **Pass** | `test_w1f_b.py` c, config |
| G5–G11 | **BLOCKED (founder action)**: no key or ZDR confirmation yet, so no live call was made. The harness and screenshot script are ready | `RUNTIME_CONTRACT.md` §10 |
| Q1 | **Not run** (needs G5) | — |

Also done: the D1 gap-4 fix (unnumbered status strip), verified in headless Chrome with a screenshot
(`evidence/w1f_b/screenshots/w1f_b_01_unnumbered_status_strip.png`). The eval harness fixture dry run checks only
the plumbing: 11 requests, 14/23 checks, with the failures expected from canned text. It is NOT AI
(`evidence/w1f_b/eval/*-fixture-dry-run/`).
