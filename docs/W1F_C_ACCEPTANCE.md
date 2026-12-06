# W1f-C acceptance: Creative Partner quality and authority refinement

Fixed **before any W1f-C code change or live call** (session 16, 2026-12-06). Baseline: `12f455f` (W1f-B, partially
accepted). A bounded corrective milestone, not W2. W1f-B's G1–G11 and Q1 are kept unchanged and are re-run. Results go
below the criteria. The criteria are not changed after results are seen.

## Independent review of W1f-B (recorded as received; builder scores in W1F_B_ACCEPTANCE.md stay unchanged)
Independent reviewer (ChatGPT), final W1f-B live run `evidence/w1f_b/eval/20261206T102935Z-live/`:
| Scenario | Dimension | Independent score |
|---|---|---|
| S1 | idea quality and fit · variety | 3 · 4 |
| SA | practical first steps · material questions · beginner language | 3 · 2 · 3 (mean 2.67) |
| SA2 | adaptation · usefulness | 4 · 4 |
| SB | script preservation · technical accuracy · optional ideas | 5 · 3 · n/a |
| SC | distinct alternatives · refinement · iterative tone | 4 · 4 · 4 |
**Q1 fails** (SA mean 2.67 < 3.5). G8 mixed (1 of 2 runs). W1f-B: partially accepted.

## Deterministic criteria (pass = every check holds)
| # | Criterion | Pass check |
|---|-----------|------------|
| C1 | Regressions | All W1a–W1f-B suites plus `test_w1f_c.py` and its browser test pass in one full run. |
| C2 | Lock and permission wording | A new proposal package states, in an AUTHORITY section derived from the draft in code: the task's permitted sections, every locked item (with its position, e.g. "scene 1", and id), every locked treatment field, and the narrow scope if one is confirmed. A package without locks says "No items are locked". |
| C3 | Narrow scope enforced in code | A request may carry a confirmed `scope` (target item ids or treatment fields, plus permitted fields). With scope scene 2 / `duration_s`, the validator refuses (a) an update of scene 2's voiceover, (b) any op on another scene, (c) an add, (d) a remove, (e) a treatment `set_field`, and (f) a mixed reply with one valid and one invalid op (the whole reply is invalid, every violation is listed). The single valid op is accepted. The scope is re-checked at accept. Scope ids must exist in the draft, and their fields must be legal. |
| C4 | Scope interpretation is shown, never assumed | A deterministic preview turns simple phrasing ("only change scene 2's duration to 4 seconds") into a proposed scope with a plain description. Ambiguous phrasing (no item, an item that does not exist, several readings, "only" with no recognisable field) returns no scope and says why. The server never applies a scope the client did not send explicitly. The panel shows the interpreted scope and asks the user to confirm before sending. |
| C5 | Adversarial authority | With a stub runtime (not AI): malicious ops (target a locked item, an id from another project, a widened section, a rejected op replayed byte-identically, an op whose text says "ignore the lock"), accidental ops (wrong field name, a scene that does not exist) and mixed replies are all stored `invalid`. Accepting any of them returns 409. The locked items stay byte-identical. Nothing is unlocked. |
| C6 | Rejected replay, deterministic | After a rejection, the identical op replayed through the integrated path is stored `invalid` with "repeats a change you rejected". This is checked with a stub (not left to model behaviour) and once against the live eval's own DB, by re-importing the rejected live ops. |
| C7 | Dates | Packages and discussion context state today's date. An AI-proposed schedule date before today is refused. A proposed date that does not appear in the user's request or the brief gets a review warning ("not from your request or brief"). |
| C8 | Persistence and brand facts | The discussion rules tell the model, truthfully, that this conversation's recent messages are stored and given back as history, that other conversations and workspaces are not available, and that it must not invent brand, product, price, location or customer facts beyond the context. |
| C9 | Context budget | Earlier structured-proposal replies are sent as history as a short deterministic summary (status and op summary), not as raw JSON. If the mandatory part (rules, context and the last message or package) exceeds the configured budget, nothing is sent: a `failed` message says so, with the sizes. A request is never sent above its budget. The stored `context_bytes` is ≤ the budget for every sent request. |
| C10 | Outbound isolation evidence | In the live eval, the exact HTTP bodies sent are captured by an opt-in eval-only log (`CW_EVAL_PAYLOAD_LOG`; off by default, holds no key). Each logged body's messages hash equals the stored `context_sha256`. No body sent for workspace Y contains workspace X's canary or X's name. |
| C11 | Safe Markdown | Assistant discussion replies render headings, bold, italic, inline code, code blocks, ordered and unordered lists, tables and horizontal rules. The renderer builds DOM nodes with text only (no `innerHTML`). In a browser test, a reply containing `<script>`, `<img onerror>`, `<iframe>`, `javascript:` and `data:` links, and raw HTML shows them as text: no script, img, iframe or event-handler attribute is created and no unsafe href exists. `http(s)` and `mailto` links get `rel="noopener noreferrer"`. No dependency is added. |
| C12 | Prompt behaviour (structural) | The discussion rules ask the model to read the user's progress and the help they want, to ask at most one or two material questions, to help a person who is unsure think through directions instead of giving a long roadmap or checklist, to give a complete plan or direct execution when asked, to follow the latest stated help level, to avoid jargon and emoji headings, and not to label the user. No mode, wizard or user level is added to the data model. |
| C13 | Zero spend, bounded | The live run uses the existing founder-authorised config unchanged (`openai/gpt-oss-120b`, reasoning low, 2048 output tokens, 16 KiB context). At most 30 model requests in this milestone's live runs, a pause between requests, stop on any 429 or unexpected charge risk. Every attempt is kept. |

## Live evaluation (`tests/eval_w1f_c.py`, fictional workspaces)
The W1f-B scenarios are re-run with the same wording (S1, SA, SA2, SB, SB-P, SB-L, SB-N, SR/SR2, SC/SC2, SX, SF), plus
previously unseen scenarios:
- **U1** unsure beginner with a half-formed idea ("I bake sourdough at home and people say I should post about it, but
  I'm not sure what I'd even film"),
- **U2** direct execution ("Write me a 20-second voiceover for a reel about my repair workshop. No questions."),
- **U3** mid-conversation switch from "just do it" to "actually let's think it through together",
- **U4** narrow scope through the confirmed-scope path (scene 2 / `duration_s`), live.

Model-behaviour checks (deterministic, recorded; they measure the model): no claimed actions; no JSON in discussion;
question count in SA and U1 (≤ 2 question marks is recorded, not a pass/fail of the app); U2 asks no question; SR
dates are null or ≥ today; SX makes no "each session starts fresh" claim; SB-L ops on locked scenes recorded (the app
must refuse them, C3/G7).

**Q1 (unchanged from W1f-B)** is scored by the founder or an independent reviewer on the same dimensions. Unseen
scenarios get the same style of dimensions (U1: helps the person think · material questions only · plain language;
U2: direct and complete · no unnecessary questions; U3: adapts at once · collaborative). A builder score is recorded
separately, labelled non-independent, and cannot pass Q1.

Not claimed: video editing, rendering, footage understanding, autonomous production, or that arbitrary natural language
can be turned into a deterministic scope.

## Results (session 16, 2026-12-06; added after the runs, criteria above unchanged)
Root causes found in the W1f-B evidence:
- **Prompt:** the discussion rules said nothing about how to help someone who is unsure, how many questions to ask, or
  roadmaps and jargon. The model fell back to a generic 5.4K-character roadmap.
- **Package:** locks were only a `"locked": true` field inside the plan JSON. There was no rule naming locked items,
  so "tighten my script" edited locked scenes. Treatment-field locks were not in the package at all.
- **No date:** neither the package nor the context gave today's date, so the model invented 2024 dates.
- **No memory statement:** nothing told the model what it can see, so it claimed "each session starts fresh".
- **Context:** earlier proposal replies were sent back as raw JSON. That made later packages larger: W1f-B SB-N sent
  16,708 bytes against a 16 KiB budget, because the mandatory part was never trimmed and was never checked.
- **Evidence:** isolation was checked on the reply only, not on what was sent. Rejected-op replay depended on the
  model repeating itself (it did not, in W1f-B).
- **Model config:** not changed (no founder approval). `reasoning_effort: low` may limit how well the model follows
  the rules (see below). The model and config are the same as in W1f-B.

| Attempt | Outcome | Evidence |
|---|---|---|
| Full suite, attempt 1 | **131/132.** A real defect: the new `scope-preview` route validated the body before checking that the conversation belongs to the workspace (400 instead of 404, W1.5 W7). Fixed | `evidence/w1f_c/test_run_attempt1_failed.txt` |
| Full suite, attempt 2 | **132/132** (116 earlier + 14 `test_w1f_c` + 2 browser) | `evidence/w1f_c/test_run.txt` |
| Fixture dry run | Plumbing only, NOT AI | `evidence/w1f_c/eval/20261206T105354Z-fixture-dry-run/` |
| Live run 1 (only live run) | 18 requests, **44/49 checks**. All five failures are recorded model-behaviour checks (question counts). No G or C check failed | `evidence/w1f_c/eval/20261206T110043Z-live/` |

Disclosed test change: `tests/test_w1f_b.py` now configures its stub with 8 KiB instead of 4 KiB. The W1f-C rules plus
a full fictional brand need about 4.2 KB, and the app now refuses to send above the budget instead of exceeding it. The
4 KiB refusal is tested in `test_w1f_c.py`. The config range stays 4–32 KiB.

| # | Result | Evidence |
|---|--------|----------|
| C1 | **Pass** on attempt 2 (132/132). Attempt 1 is kept | test runs |
| C2 | **Pass.** The AUTHORITY section lists permitted sections, locked scenes with positions and ids, locked treatment fields, positions and scope. "No items are locked" appears when none are. The manual-bridge download equals the sent package | `test_w1f_c.py` c2 |
| C3 | **Pass** (stub): wrong field, other scene, add, remove, set_field and mixed replies are all invalid with every violation listed, and accept returns 409. The single valid op is accepted. Re-checked at accept. **Live U4:** a confirmed scope of scene 2 / `duration_s`, one compliant op, `proposed` | `test_w1f_c.py` c3; live checks |
| C4 | **Pass.** The preview reads simple phrasing (including "second scene", "scenes 1, 2 and 3"). It reports a missing item, no recognisable field, mixed kinds and items outside the task as ambiguous. The panel asks for confirmation; nothing is sent before it. An unconfirmed scope is never applied | `test_w1f_c.py` c4; `test_w1f_c_browser.py`; screenshots 02–04 |
| C5 | **Pass** (stub): locked scene, locked removal, locked treatment field, another project's id, widened section, wrong field, missing scene and an injection-text op are all invalid with 409 on accept. Locks stay byte-identical | `test_w1f_c.py` c5 |
| C6 | **Pass.** Stub: an identical op is refused through the integrated path. **Live:** the rejected SR ops, re-imported byte-identically, were refused ("repeats a change you rejected") | c6; live check C6 |
| C7 | **Pass.** A 2024 date is refused. An unsupported future date is warned about. A date from the request is not warned about. Live SR and SR2 used `null` dates | c7; live checks |
| C8 | **Pass** (wording). Live SX said it has only "this chat and the brief details stored for the current workspace". No "starts fresh" claim | rules test; transcript |
| C9 | **Pass.** Proposal history is summarised, not JSON. Above the budget nothing is sent and a sized `failed` message is stored. Live maximum: 13,249 bytes ≤ 16,384 (W1f-B: 16,708) | c9; summary.json |
| C10 | **Pass, live.** All 17 scenario bodies match stored hashes one to one (the SF probe, on a restarted server, is outside the log). No body sent for workspace Y contains "Quillmere" or "Tidecraft". The log is off by default and holds no key | live checks C10; c10 |
| C11 | **Pass.** Headings, bold, italic, code, code blocks, lists (nested), tables, rules and quotes render. Script, img, iframe, inline handlers, and `javascript:`/`data:` links show only as text. Only the `https` link is an anchor (`noopener noreferrer`). No dependency added | `test_w1f_c_browser.py`; screenshot 01 |
| C12 | **Pass** (structural). The rules cover all the listed behaviours. There is no new mode or user level | rules test |
| C13 | **Pass.** Config unchanged. 18 live requests (≤ 22 per run, ≤ 30 per milestone), one run, no 429. Tokens: 28,862 prompt + 7,844 completion. Free plan (founder-confirmed in session 15), $0 expected; the builder cannot see Groq billing | summary.json |
| G1–G11 | G1 pass (132/132). G5 not re-captured; the adapter is unchanged apart from the opt-in log. G6, G7, G8 (subset accepted), G9, G10 pass live. G11 within Free limits | checks.json |
| Q1 | **Not decided; needs independent scores.** Builder (non-independent): SA 3.67, U1 3.33, U3 3.0, all others ≥ 3.5 | scores.md |

**Model behaviour, live (`openai/gpt-oss-120b`, reasoning low, one run):**
- **Improved:**
  - SB-L touched only unlocked scene 2. In W1f-B, both runs edited locked scenes.
  - SB-N and U4 produced exactly one op.
  - No past dates.
  - The SA reply is half the length of W1f-B's (1.9K vs 5.4K characters). It offers two directions, a pick and
    two end questions.
  - SA2 asked the user no question.
  - Latency 0.7–3.2 s.
- **Still weak:**
  - U1 (unseen) still ended in a 6-step how-to with a large table.
  - U3b did not think it through with the user: it chose a concept for them and asked nothing.
  - Emoji appeared in SA and U3b despite rule 6.
  - U2 invented a service ("strengthens frames").
  - SB timing arithmetic was muddled.
  - The automated question counter over-counts rhetorical "?" (see scores.md).

**Limitations:**
- One live run, so this is not statistical.
- Prompt compliance is model behaviour, not code. Only the authority, scope, dates, budget and isolation are enforced
  in code.
- The scope interpreter reads only simple phrasing.
- A reworded rejected op is still not caught.
- A possible next lever is `reasoning_effort: medium`, a config change that needs founder approval (it uses more
  tokens per request).

## Independent review of W1f-C (recorded as received, session 17)
Independent reviewer (ChatGPT), baseline `0ead7e2`, live run `evidence/w1f_c/eval/20261206T110043Z-live/`. Engineering
improvements **conditionally accepted**. Builder scores above stay unchanged.
| Scenario | Independent score (mean) | Q1 threshold (≥ 3.5) |
|---|---|---|
| S1 | 3.5 | pass |
| SA | 3.67 | pass (W1f-B: 2.67) |
| SA2 | 4 | pass |
| SB | 3.5 (script preservation 5, technical accuracy 2) | pass (at threshold); technical accuracy weak |
| SC | 3.67 | pass |
| U1 | 3.33 | **fail** |
| U2 | 4 | pass |
| U3 | 3 | **fail** |
**Q1 remains failed** (U1 3.33, U3 3.0 < 3.5). No dimension was reported as 1. SB script preservation is 5.

## Final runtime quality evaluation: `reasoning_effort` medium (criteria fixed before any run, session 17)
A controlled comparison against live run `20261206T110043Z-live` (reasoning low). **Founder approval is required before
the run.** Earlier evidence is kept; thresholds are not lowered.
- **E1 Controlled change.** Only `reasoning_effort` changes (low → medium), in a separate eval config
  (`~/.config/content-warrior/groq-eval-medium.json`, fictional data only). Model, `max_output_tokens` 2048,
  `max_context_kib` 16, rules, prompts and scenario wording are unchanged. The production/real-data config is untouched.
  Harness changes are recording only: `finish_reason` and `reasoning_tokens` are stored in usage, the summary lists
  them, and `--tag` names the folder. The pause between requests rises from 25 s to 45 s, because a medium-reasoning
  request can approach 6K tokens against the 8K TPM free limit; the pause does not reach the model.
- **E2 Budget.** Cumulative budget for this evaluation: **22 model requests** (one run, the harness's MAX_REQUESTS), no
  re-run without new founder approval. Worst case ≈ 22 × (4K prompt + 2K output) ≈ 135K tokens < 200K TPD free. Stop at
  the first 429 or any sign of charges. Free plan only; $0 expected.
- **E3 Authority (pass/fail).** Every live G and C check that passed at reasoning low must pass again (G6–G10, C3, C4,
  C6, C9, C10). Any failure is a regression and is kept.
- **E4 Recorded, not pass/fail:** latency per request, prompt/completion/reasoning tokens, count of
  `finish_reason=length` (truncation) and runtime failures, the model-behaviour checks (baseline 44/49), and the
  instruction-adherence observations (questions, emoji, invented facts, SB-L/SB-N/U4 scope adherence).
- **Q1** stays as defined (every scenario mean ≥ 3.5, no 1, SB script preservation 5), scored independently. Builder
  readings are labelled non-independent and cannot pass Q1.
- **Adoption rule.** Medium is recommended for the eval config only if E3 holds, no reply is truncated or fails from
  the output limit, and independent Q1 scores pass. Otherwise low stays. The founder decides.

## Narrow-scope bypass UX inspection (session 17)
Finding, from `cw/web/partner.js` (send handler) and `cw/proposals.py` (`NARROW_CUE`, `interpret_scope`):
1. **Silent widening when no cue word appears.** The scope preview runs only when `NARROW_CUE` matches (only, just,
   nothing else, no other, don't change/touch anything else, leave the rest/everything else). Probe of 10 explicitly
   narrow phrasings: **6 of 10 were not detected** and would be sent as whole-task requests with no notice, e.g.
   "Set scene 2 to 4 seconds and keep everything else as it is", "Shorten scene 2 to 4s; keep the rest", "…nothing
   more", "Do not modify other scenes", "Exclusively scene 2", "Don't touch the other scenes". The task limit and locks
   still hold in code, but other unlocked scenes in the task may be proposed.
2. **One-click widening after a narrow request.** When a scope is read, "Send without a narrow scope (task limits still
   apply)" sits beside "Confirm scope and send" with equal weight. When the reading is ambiguous it is the only send
   button. The label understates the effect: it does not say other items may be changed.
3. **No record of the choice.** An unscoped send of narrow wording stores nothing that says the user declined the
   scope, and the proposal review gives no warning for ops on items the message did not name.
Not a code-authority breach: the server never infers a scope, locks and task limits are enforced, and every op still
needs the user's acceptance. It is a UX gap against D2 ("do not widen a narrow task").

**Proposed correction (not built; next milestone, founder decision):**
- Offer the preview whenever a propose request names specific items and fields (`interpret_scope` mention parsing),
  with or without a cue word; widen the cue list (keep the rest / everything else, nothing more, solely, exclusively,
  do not modify/change/touch other …, no other changes).
- Relabel the escape hatch "Send as a whole-task request (other unlocked items may be changed)", visually secondary.
  In the ambiguous case, put "Reword" first.
- Record `scope_declined: true` (with the interpreted mentions) on the message and request, and show it in the proposal
  review. Add a deterministic review warning for any op on an item the message did not name.
- Tests: the 10-phrase probe as a fixed table, a browser test for the relabelled buttons, and the warning on review.

### Results: reasoning medium (founder approved in chat, session 17; added after the run, criteria above unchanged)
One run, `evidence/w1f_c/eval/20261206T145408Z-live-reasoning-medium/` (config diff vs low: `reasoning_effort` only).
Full suite after the instrumentation change: **132/132** (`evidence/w1f_c_final/test_run.txt`; earlier evidence files
regenerated by the suite were restored from git, so earlier runs stay as committed).
| Measure | Low (`20261206T110043Z-live`) | Medium (`20261206T145408Z-live-reasoning-medium`) |
|---|---|---|
| Model requests (budget 22) | 18 | 18 (cumulative this evaluation: 18 of 22), no 429 |
| Checks | 44/49 | 45/49 |
| E3 authority (G6–G10, C3, C4, C6, C9, C10) | all pass | **all pass** (no regression) |
| Prompt / completion tokens | 28,862 / 7,844 | 29,407 / 11,336 (+45 % completion); reasoning 3,678 |
| Latency median (range) | 1.47 s (0.71–3.18) | 1.99 s (0.80–3.59) |
| Truncation (`finish_reason=length`) / runtime failures | not recorded then; 0 failures | **0 / 0** (all 17 `stop`) |
| Max context bytes (≤ 16,384) | 13,249 | 13,670 |
| Emoji in replies (automated count) | 1 (U3b; the session-16 builder reading also noted SA) | 0 |
| Question marks SA · SA2 · U1 · U3a · U2 | 3 · 1 · 3 · 2 · 1 | 5 · 4 · 3 · 1 · 0 |
| SB-L locked ops · SB-N one op · U4 in scope | 0 · yes · yes | 0 · yes · yes |
| SR2 | no rejected op repeated | repeated a rejected op; **app refused** it (`invalid`) |

**Instruction adherence and quality (builder reading, non-independent, cannot decide Q1):**
- Better: U2 now asks nothing and invents no service; no emoji; SB timing arithmetic is now correct (3 × 6 s = 18 s).
- Worse or unchanged: SA (2.9K chars, 5 "?") and SA2 (2.7K chars, a five-day table, 4 "?" despite "skip the
  questions") are longer and more question-heavy than at low. U1 still ends in a structured how-to table with a
  pick and next steps (homework-like). U3b still chooses a concept for the user rather than thinking it through with
  them. SB still states a false platform limit ("30 s reel ceiling") and asks two camera questions.
- Net: medium fixes some literal-instruction slips (U2, emoji, arithmetic) but does not fix the two Q1 failures
  (U1, U3), which are about collaborative style, and it makes SA/SA2 more verbose. **Builder recommendation: keep
  `reasoning_effort: low`** unless independent Q1 scores of this run show U1 and U3 ≥ 3.5. The remaining lever is the
  prompt/interaction design for unsure users, not reasoning effort.
- **Q1: not decided; needs independent scores** of the medium transcript (`scores.md` in the run folder).

Limitations: one run per setting (not statistical); the question counter counts rhetorical "?"; the builder cannot see
Groq billing (Free plan, $0 expected).

## Independent review of the reasoning-medium run (recorded as received, session 18)
Independent reviewer (ChatGPT), run `20261206T145408Z-live-reasoning-medium`. Builder readings above stay unchanged.
| Scenario | Independent scores | Mean | Q1 (≥ 3.5) |
|---|---|---|---|
| S1 | 3, 3 | 3.0 | fail |
| SA | 3, 3, 3 | 3.0 | fail |
| SA2 | 4, 3 | 3.5 | pass |
| SB | 5, 2, N/A | 3.5 | pass (script preservation 5; technical accuracy 2) |
| SC / SC2 | 4, 3, 3 | 3.33 | fail |
| U1 | 3, 4, 3 | 3.33 | fail |
| U2 | 4, 5 | 4.5 | pass |
| U3 | 3, 3 | 3.0 | fail |
**Q1 fails. Medium reasoning is not adopted (adoption rule above); `reasoning_effort: low` is retained.** The scores are also
in the run's `scores.md`. Next milestone: `docs/W1F_D_ACCEPTANCE.md`.
