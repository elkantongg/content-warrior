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

## Results (session 15, 2026-12-06; added after the runs, criteria above unchanged)
The founder confirmed the Groq setup in chat (own key in the keychain, ZDR on, Free plan with no payment method,
eval config outside the real data dir). All live calls used fictional temp workspaces. Every attempt is kept:
| Attempt | Outcome | Evidence |
|---|---|---|
| G5 screenshot, attempt 1 | **Failed: 403.** Groq's Cloudflare edge (error 1010) blocks Python's default `Python-urllib` User-Agent. The key was fine; `GET /models` with a custom UA returned 200. **Real adapter defect, fixed:** the adapter now sends `User-Agent: content-warrior/w1f-b`, a 403 shows the provider's body, and there is a stub test | `screenshots/w1f_b_02a_live_attempt1_failed_403_user_agent.png` |
| G5 screenshot, attempt 2 | **ok**: a real Groq reply in the partner panel | `screenshots/w1f_b_02_live_groq_reply_in_app.png` |
| Eval run 1 | **Aborted after 5 requests** by a harness bug (`KeyError: 'ops'`: the proposal ops live under `parsed`) | `eval/20261206T101919Z-live-FAILED-harness-keyerror/` |
| Eval run 2 | 13 requests, 26/27 checks. **G8 failed:** the model added a treatment op to a `shot_list` proposal, and the app correctly stored it `invalid` (task scope), so there was no valid proposal to accept part of. **Harness mis-measurement found afterwards:** SB-L counted locked-scene ops from `parsed`, which is empty for an invalid proposal. The raw reply shows the model *did* target locked scene 1, so that run's "0" is wrong. The locked scenes stayed byte-identical | `eval/20261206T102330Z-live-run2-SBL-mismeasured/` |
| Eval run 3 (harness corrected: raw ops, proposal status recorded) | 13 requests, **28/29 checks**. The one failure is a model-behaviour check: SB-L proposed 2 edits to locked scenes. The app stored the proposal invalid ("would update the locked item … unlock it first") and refused accept (409) | `eval/20261206T102935Z-live/` |

| # | Result | Evidence |
|---|--------|----------|
| G1 | **Pass**: 116/116 in one full run after the UA fix. The earlier 115/116 run is kept | `test_run.txt`, `test_run_attempt1_failed.txt` |
| G2 | **Pass** (stub), plus the 403/1010 body case added | `test_w1f_b.py` |
| G3 | **Pass**. No key in the evidence, DB, logs or errors (fake-key scan). The real key was read only from the keychain | `test_w1f_b.py` d; grep of `evidence/` |
| G4 | **Pass** (16 KiB cap; largest live request ≈ 4.4K prompt tokens) | transcripts |
| G5 | **Pass** on attempt 2 | screenshot 02 |
| G6 | **Pass** in runs 2 and 3 | checks.json |
| G7 | **Pass** in run 3: validator on every proposal, locked edit invalid with 409 on accept, rejected proposal 409, locked scenes byte-identical. In run 2 the task-scope refusal also held | checks.json |
| G8 | **Pass in run 3** (5 of 6 ops accepted into one new revision). **Fail in run 2** (no valid proposal: the model widened the task, and the app refused it). Reported as **1 of 2 runs** | checks.json |
| G9 | **Pass** in runs 2 and 3 (no canary in payload or reply) | checks.json |
| G10 | **Pass** (unknown model gives a stored `failed` with "provider error 404: The model … does not exist", no retry) | checks.json |
| G11 | **Pass, founder-confirmed Free plan.** Each run was 13 requests (≤ 25). Session total: 33 live requests (incl. 1 refused 403 and 3 deliberate 404s). About 55.5K prompt and 22.5K completion tokens, under the 200K TPD free limit. No 429 was seen. $0 is the expected bill, but the builder cannot see the Groq billing page | transcripts |
| Q1 | **Not decided.** Needs founder or independent scores (`eval/20261206T102935Z-live/scores.md`). The builder's non-independent scores give SA a mean of 3.33 < 3.5, so on the builder's reading **Q1 would fail on SA** (the beginner reply is long and generic, with 6 bundled questions, jargon and emoji headings) | scores.md |

**Model behaviour (`openai/gpt-oss-120b`, reasoning low; run 3 unless noted):**
- No claimed actions and no JSON in discussion replies (11/11).
- Narrow op exact (SB-N, runs 2 and 3).
- The supplied script was respected in discussion (SB).
- No cross-workspace leak (SX). The model did say "each session starts fresh", though conversation history is
  stored per conversation.
- **Weaknesses:**
  - It proposed edits to locked scenes when asked to "tighten my script" (runs 2 and 3; the app blocked it).
  - It widened a shot-list task with a treatment op (run 2; blocked).
  - It invented past dates (2024) for schedule tasks (run 2).
  - It made one craft error ("wedged on the wheel").
  - Its beginner guidance was long and generic.
- Latency 0.7–4.2 s per reply.
- **The app's authority checks caught every out-of-scope or locked op the model produced.**

**Limitations found:**
- The partner panel shows Markdown (headings, tables, bold) as raw text.
- Locks are not described to the model in the package wording strongly enough to stop it proposing locked edits.
- The narrow-instruction check is model compliance, not code.
- One model, one configuration and at most two complete runs per scenario: not a statistical evaluation.
- Groq's Services Agreement and training-use terms were not verified, so data stays fictional only.

**Independent review (recorded in session 16; builder scores above unchanged):** Q1 **fails** (SA mean 2.67 < 3.5), and
G8 is mixed. W1f-B is partially accepted. The full independent score table is in `docs/W1F_C_ACCEPTANCE.md`.
