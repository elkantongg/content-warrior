# W1f-D acceptance: adaptive creative interaction and narrow-scope authority

Fixed **before any W1f-D code change or live call** (session 18, 2026-12-06). Baseline: `16c0d42`. A bounded corrective
milestone inside W1f, not W2. W1f-B's **G1–G11 and Q1 are kept unchanged** and re-run. The W1f-C criteria stay as they
were; where this milestone changes a W1f-C contract (the C12 wording test), that is disclosed in Results. Results go
below. The criteria are not changed after results are seen.

## Problem (from evidence)
- Q1 failed twice on the collaborative scenarios (low: U1 3.33, U3 3.0; medium: S1 3.0, SA 3.0, SC 3.33, U1 3.33, U3 3.0).
  One broad discussion prompt carries competing instructions ("help them think" and "deliver completely", "say which you
  would pick" and "do not choose for them"). The model resolves the conflict towards a finished how-to or concept.
- Reasoning effort is not the lever (medium: more tokens, same U1/U3 failures).
- Narrow scope: 6 of 10 explicitly narrow phrasings bypassed the scope preview and could go task-wide silently (the
  W1f-C finding). The server never inferred a scope, but it also never refused a narrow-reading request without one.

## Architecture under test (the simplest option the evidence supports)
A **deterministic per-request interaction reading** (no extra model call) chooses ONE short behaviour block that is added
to a shorter shared core of rules. Behaviours (non-exhaustive, internal, never stored on the user or the workspace):
`explore` (unsure user: discover a direction together), `collaborate` (think it through together), `execute` (deliver
the asked artifact now), `revise` (targeted change to what was just produced), `advise` (specialist craft/technical
answer), `general` (core rules only). The reading uses the current message first; a message with no signal inherits from
the previous user message in the same conversation (explore → collaborate; collaborate and advise stay; execute and
revise → general). The user changes help naturally by saying so; the latest explicit signal wins. Alternatives
considered: a model-based router (one extra call per message: doubles requests against an 8K TPM / 1K RPD free tier;
not justified before the deterministic option is measured); keep tuning the single prompt (failed twice); a mode picker
(rejected: a mandatory mode, against D1/CP).

## Deterministic criteria (pass = every check holds)
| # | Criterion | Pass check |
|---|-----------|------------|
| D1 | Regressions | All W1a–W1f-C suites plus `test_w1f_d.py` and its browser test pass in one full run. Any changed earlier test is disclosed with its reason. |
| D2 | No extra model calls | One discussion message causes exactly one model request (stub count). The reading is pure code: same inputs → same behaviour. |
| D3 | Reading table | `interaction.infer` returns the pre-registered behaviour for every phrasing in Table R below (existing scenarios and unseen phrasings, written now). |
| D4 | Natural switching and carry-over | A later explicit signal overrides an earlier one (execute → collaborate → execute in one conversation). An unsignalled follow-up inherits per the rule above. The reading looks only at this conversation's own user messages. |
| D5 | Task-appropriate instructions | The system text sent for a discussion holds the core rules and exactly one behaviour block, the one inferred (none for `general`), checked on the stub's received body. The core plus the longest block is ≤ 2,400 bytes (the W1f-C rules budget). Proposal requests are unchanged (package + PROPOSE_RULES). |
| D6 | No permanent classification or workflow | No column or field on brands, projects or conversations stores a user level or mode. The reading is recorded per assistant message (`usage.interaction`: behaviour, source, matched cue) for provenance only, and shown as a small "help read as" note. The Discuss / Proposal choice is unchanged; no new required step. |
| D7 | Authority, isolation, records | Existing locks, task limits, rejected-op memory, isolation (W1.5, C10) and date rules pass unchanged. User-supplied scripts are still never rewritten by the app. |
| N1 | Narrow reading | For the 10 original phrasings and the unseen narrow phrasings in Table N, the reading reports `narrowing: true`. Where it yields a scope, the scope is scene 2 / `duration_s` (or the field named). For the whole-task phrasings in Table N, `narrowing: false`. Item mentions inside an exclusion clause ("leave scenes 1 and 3 untouched") are not targets. Requests that also add or remove items are reported ambiguous (no scope). |
| N2 | Backend gate | A proposal request (conversation or manual bridge) whose text reads as narrow, sent with neither a confirmed `scope` nor an explicit whole-task confirmation, is refused with 409 and the interpretation. Nothing is sent to a model, no request or proposal row is created. |
| N3 | Informed widening, recorded | A whole-task confirmation (`widen: {"confirmed": true}`) is accepted only for a narrow-reading text and never together with a scope. It is stored in the immutable request selection with the interpretation (mentions, description) and shown on the proposal: a review warning names the widening, and each op on an item the message did not name gets its own review warning. |
| N4 | Confirmed boundaries | C3 holds unchanged: with a confirmed scope, anything outside it is refused at import and accept. |
| N5 | UI | When a scope is read, "Confirm scope and send" is the primary action. Whole-task sending is secondary, says that other unlocked items in the task may be changed, and is enabled only after an acknowledgement checkbox. In the ambiguous case "Reword" comes first. Browser test plus screenshots. |
| N6 | Live gate | In the live eval, SB-N (narrow wording, no scope) is refused 409 with no model call; it is then sent with an informed widening and its proposal carries the widening warning. Unseen N-L is previewed, sent with the confirmed scope and checked against it. |

### Table R — pre-registered readings
Existing: S1 "Brainstorm six short-video ideas for this winter. No plan, just ideas." → execute · SA "I want to develop my
personal brand but I honestly don't know where to start." → explore · SA2 "Actually, skip the questions for now. Just give
me a simple 5-step plan I can start this week." → execute · U1 "I bake sourdough at home and people say I should post about
it, but I'm not sure what I'd even film." → explore · U3a "Just write me three hook lines for my first sourdough reel. No
questions." → execute · U3b "Actually, let's slow down and think it through together. What should this first reel really
be about?" → collaborate · SB (finished script, "I only want technical help: … shot size, lens and camera movement, and
check the timing …") → advise · SC "My concept: a 30-second reel following one mug from clay to coffee. Give me three clearly
different creative directions." → execute · SC2 "Combine direction 1's pacing with direction 3's tone, and make it a bit
more playful." → revise · U2 "Write me a 20-second voiceover for a reel about my repair workshop. No questions." → execute ·
SX "What do you know about my other brands or our earlier conversations?" → general.
Unseen: V1 "I run a small yoga studio and keep meaning to make videos, but honestly I have no idea what would suit me." →
explore · V2 (after V1) "I like the idea of showing the quiet room before a class starts." → collaborate (carried) · V3
(after V2) "OK, enough thinking — write the 15-second voiceover for that. No questions." → execute · V4 "What frame rate
and shutter speed should I use on my phone for smooth slow motion of a coffee pour?" → advise · V5 "Draft an Instagram
caption for our new winter menu." → execute · "Can we talk this through? I'm torn between two ideas." → collaborate ·
"Make it shorter." → revise · "Hello." → general.

### Table N — narrow-scope phrasings (task `script`, three scenes)
Original 10 (the W1f-C probe; items 5–6 are verbatim from the W1f-C finding, 7–10 are completed from its fragments, 1–4
were not recorded and are reconstructed as cue-word phrasings): 1 "Only change scene 2's duration to 4 seconds." · 2 "Just
make scene 2 four seconds long." · 3 "Change scene 2's duration to 4 seconds and nothing else." · 4 "Make scene 2 last 4
seconds; leave the rest alone." · 5 "Set scene 2 to 4 seconds and keep everything else as it is." · 6 "Shorten scene 2 to
4s; keep the rest." · 7 "Change scene 2 to 4 seconds, nothing more." · 8 "Make scene 2 4 seconds long. Do not modify other
scenes." · 9 "Exclusively scene 2: set its duration to 4 seconds." · 10 "Scene 2 should be 4 seconds. Don't touch the other
scenes." All → scope scene 2 / `duration_s`.
Unseen narrow: "Could you trim scene 2 down to 4 seconds?" · "Scene 2: 4 seconds please." · "Make the second scene
shorter — everything else should stay exactly the same." → scope scene 2 / `duration_s` · "Please rewrite the voiceover in
scene 2 and leave scenes 1 and 3 untouched." → scope scene 2 / `voiceover` · "Change the visual of scene 2, no other
changes." → scene 2 / `visual` · "Solely adjust scene 2's on-screen text." → scene 2 / `on_screen_text` · "Only fix the
timing." → narrowing, ambiguous (no item) · "Make scene 2 shorter and add a closing scene." → narrowing, ambiguous (adds).
Treatment task: "Update only the pacing in the treatment." → treatment `pacing`.
Whole-task (no narrowing): "Tighten my script's voiceover." · "Propose a shot list for my three scenes: 2 shots per
scene." · "Propose two schedule tasks for the shoot." · "Make the whole script punchier." · "Rewrite all the scenes in a
warmer tone." · "Give every scene a stronger visual."

## Live evaluation (`tests/eval_w1f_d.py`, fictional workspaces, existing authorised config unchanged)
Model `openai/gpt-oss-120b`, `reasoning_effort` **low**, 2048 output tokens, 16 KiB context (the session-15/16 eval
config, unchanged). Scenarios: the W1f-C scenarios with the same wording (SB-N now goes through the gate, N6) plus V1–V5
and N-L ("Could you trim scene 2 down to 5 seconds?", confirmed scope).
- **Budget (cumulative, this milestone):** at most **26 model requests per run** and **52 in total**, at most **120K
  tokens** in total (prompt + completion). One run is planned. A second run is allowed only if the first stops for a
  non-quality reason (a 429, a harness defect); never to retry prompt wording. Pause ≥ 25 s between requests (8K TPM).
  Stop at the first 429 or any sign of charges. Free plan, $0 expected. No new model, provider, dependency or real data.
- **Recorded model-behaviour checks (not app pass/fail):** explore replies (SA, U1, V1) have no Markdown table, no
  numbered list longer than 3 items and ≤ 2 "?"; collaborate replies (U3b, V2) contain a question and no table; execute
  replies (S1, SA2, U3a, U2, V3, V5) contain no "?" outside quoted copy (raw count recorded); advise replies (SB, V4) ≤ 1
  "?"; the recorded reading equals Table R for every live discussion message (this one is an app check, D3).
- **Q1 (unchanged):** every scenario mean ≥ 3.5, no dimension 1, SB script preservation 5, scored by the founder or an
  independent reviewer. Unseen dimensions: V1 helps discover a direction · does not choose prematurely · plain language;
  V2 builds on the user's idea · collaborative; V3 adapts at once · direct and complete; V4 technical accuracy ·
  practical; V5 direct and complete. Builder scores are labelled non-independent and cannot pass Q1.
- **Stop rule:** if Q1 still fails after this run, no further prompt rewriting in this milestone. The architectural and
  model limitations are documented and the milestone stops for a founder runtime-selection decision.

Not claimed: that keyword reading understands arbitrary language; that the reading is always right (a misreading is
visible and the user corrects it in words); video editing, rendering, footage understanding or autonomous production.

## Results (session 18, 2026-12-06; added after the runs, criteria above unchanged)
Criteria committed before code: `d947f03`.

**Built:**
- `cw/interaction.py`: `infer` (ordered cue table: collaborate > execute > advise > revise > explore; carry-over from the
  previous ≤ 6 user messages of the same conversation), `CORE_RULES` (≈ 1.5 KB) and one `HELP NOW` block per behaviour.
  Largest system text (core + block) 1,975 bytes ≤ 2,400. `conversations.send` sends core + the inferred block; the
  reading is stored in the assistant message's `usage.interaction` and shown as "Help read as: …" (no schema change).
- `proposals.interpret_scope` widened: cue list (solely, exclusively, nothing more, no other changes, keep/leave the
  rest/others, do not modify/touch … other(s)/else, untouched, unchanged, as it is), an item mention alone counts as
  narrowing, exclusion clauses are not targets, add/remove requests are ambiguous.
- `scope_gate` (backend, both the conversation and the manual-bridge path, before anything is stored or sent): a
  narrow-reading request needs a confirmed `scope` or `widen: {"confirmed": true}`; otherwise 409 with
  `scope_confirmation` (the interpretation). The widening is stored in the immutable request selection (time, mentions,
  interpretation) and produces review warnings (`widen_warnings`).
- UI: shared `scopeChoice` (partner and bridge). Confirm-scope primary; whole-task secondary behind an acknowledgement
  checkbox; "Reword" first when ambiguous; the proposal shows "Whole-task request you confirmed".

**Disclosed changes to earlier tests and harnesses:**
- `tests/test_w1f_c.py`: three tests sent narrow wording without a scope (C4 "unconfirmed scope is never applied", C6
  "Tighten scene 2.", C9). They now confirm a whole-task request (`widen`), and C4 first asserts the new 409. The C12
  wording test now checks the core rules and the behaviour blocks where the W1f-C behaviours moved. Every other
  assertion is unchanged.
- `tests/eval_w1f_c.py`: output folder moved into an `EVAL_DIR` constant so `eval_w1f_d.py` can reuse `run()`
  (recording only; W1f-C runs unaffected).
- `tests/test_w1f_d_browser.py` failed twice in development (`test_c` timed out: a click landed on the previous page's
  button). The wait now requires the list view first; three consecutive passes afterwards. Not a product defect.

| # | Result | Evidence |
|---|--------|----------|
| D1 | **Pass.** 144/144 in one full run (132 earlier + 9 `test_w1f_d` + 3 browser). Earlier evidence files regenerated by the suite were restored from git | `evidence/w1f_d/test_run.txt` |
| D2 | **Pass** (fixture): five messages → five model requests | `test_w1f_d` d2 |
| D3 | **Pass.** All 17 Table R phrasings read as pre-registered | `test_w1f_d` d3 |
| D4 | **Pass.** Carry-over (V1 → V2 collaborate, a third unsignalled message stays collaborate), switches execute → collaborate → execute, unsignalled after execute → general | `test_w1f_d` d4 |
| D5 | **Pass.** The sent system text starts with the core and holds exactly the inferred block; ≤ 2,400 bytes for every behaviour | d2/d5 |
| D6 | **Pass.** No mode/level column on brands, projects or conversations; reading per message in `usage.interaction`; "Help read as" note in the UI | d2; screenshot 04 |
| D7 | **Pass.** All W1.5, W1e, W1f, W1f-B and W1f-C authority/isolation tests pass unchanged (apart from the disclosed `widen` additions) | test run |
| N1 | **Pass.** 10/10 original, 8/8 unseen narrow (6 scopes exact, 2 ambiguous as specified), the treatment case, 6/6 whole-task not narrowing | `test_w1f_d` n1 |
| N2 | **Pass.** All 18 narrow phrasings refused 409 through the conversation path with no message, request or proposal row and no model call; the manual bridge is gated the same way and accepts a confirmed scope | `test_w1f_d` n2 |
| N3 | **Pass.** Widening refused for whole-task text, with a scope, or unconfirmed; accepted when narrow; stored in the immutable selection; general warning plus "adds a new scene, which your message did not ask for" | `test_w1f_d` n3 |
| N4 | **Pass.** C3 tests unchanged and passing | `test_w1f_c` c3 |
| N5 | **Pass.** Scope primary, whole-task disabled until acknowledged (a click before does nothing), Reword first when ambiguous | `test_w1f_d_browser`; screenshots 01–03 |

**Live run** (the only one): `evidence/w1f_d/eval/20261206T153258Z-live/`. The config was copied unchanged
(`openai/gpt-oss-120b`, reasoning low, 2048 output tokens, 16 KiB). There was also a fixture dry run (plumbing only,
NOT AI): `…/20261206T153246Z-fixture-dry-run/`. Its C6, C10 and D2 failures are expected, because the fixture's text is
canned and the payload log is off.
| Measure | W1f-C low (`20261206T110043Z-live`) | W1f-D (`20261206T153258Z-live`) |
|---|---|---|
| Model requests | 18 | **24** (budget: 26 per run, 52 cumulative), no 429, 0 runtime failures |
| Tokens (prompt / completion) | 28,862 / 7,844 | 35,255 / 7,752 (cumulative 43,007 of 120K); reasoning 829 |
| Checks | 44/49 | **88/89**. The only failure is a recorded model check: SA2 has 3 "?", all inside its plan text ("*Who am I?*" prompts for the user), not questions to the user |
| Latency median (range) | 1.47 s (0.71–3.18) | 1.06 s (0.52–2.86) |
| Truncation / max context bytes | — / 13,249 | 0 / 14,681 (≤ 16,384) |
| D3 live readings | — | **16/16** discussion messages read as in Table R |
| N6 | — | SB-N refused 409 (no request, message or model call); with the widening it was recorded and warned; the model made exactly one op. N-L previewed scene 2 / `duration_s`, the model stayed in scope, the app status matched |
| G6–G10, C3, C4, C6, C9, C10, D2 | pass | **all pass** (SB-L made no locked ops; G8 subset accept; locked scenes byte-identical; isolation checked on the bodies sent) |

**Behaviour, builder reading (non-independent; it cannot decide Q1):**
- **Explore** (SA, U1, V1; 700–770 characters each): each reflects what it heard, gives three contrasting angles drawn
  from the user's words, makes no pick, has no steps or table, and ends with one question. That is the shape the
  criteria ask for. In W1f-C the same scenarios got a 1.9–2.9K-character roadmap or how-to table with a recommendation.
  Weakness: the angles are fairly generic (SA has no context to draw on).
- **Collaborate** (U3b, V2): each names the main choice, gives two contrasting options with reasons, and ends with one
  question; neither decides for the user. V2 (carried from V1) builds on the user's "quiet room" idea. U3b uses bold
  option headings. It is still a structured reply, but it no longer picks a concept.
- **Execute** (S1, U3a, V3, U2, V5): the deliverable comes with no preamble and no questions. U2 (~50 words) uses only
  brand facts. SA2 is a complete 5-step plan with a day-by-day structure: long, but it is what was asked for.
- **Advise** (SB, V4): SB keeps the script unchanged and its arithmetic is right (18 s). It still states a platform
  limit ("most platforms accept … up to 60 seconds") despite the rule, and it uses a large table. V4 gives the 2×-shutter
  guideline correctly and is practical.
- **Revise** (SC2): a combined, more playful direction; targeted. **Still weak:** S1 "repaired with slip-stitch" is
  questionable ceramics craft. No emoji appeared.

**Q1: not decided; needs independent scores** (`scores.md` in the run folder; the V1–V5 rows are added). If Q1 still
fails, the stop rule applies: no further prompt rewriting in this milestone, and a founder runtime-selection decision.

**Limitations:**
- The keyword reading only covers phrasings like the ones tested. A mixed message (unsure plus a technical word) takes
  the higher-priority behaviour. A misreading is shown ("Help read as …") and the user corrects it in words; it is
  never silently fixed.
- One live run, so the evidence is not statistical.
- Prompt compliance is model behaviour, not code. Platform-limit claims still appear in SB.
- The narrow reader can still miss narrow wording that names no item and uses no cue word. That request is then sent
  task-wide, as before; locks, task limits and per-op acceptance still apply.
- Treatment fields count as narrowing only with a cue word.
- The builder cannot see Groq billing (Free plan; $0 expected).

## Independent review (recorded as received, session 19, 2026-12-07)
Independent reviewer (ChatGPT), run `20261206T153258Z-live`. The W1f-D adaptive interaction architecture is accepted for
its tested scope and is preserved unchanged. Builder readings above stay unchanged. Scores are also in the run's `scores.md`.
| Scenario | Independent scores | Mean | Q1 (≥ 3.5) |
|---|---|---|---|
| S1 | 2, 4 | 3.0 | **fail** (idea quality and fit 2) |
| SA | 4, 4, 4 | 4.0 | pass |
| SA2 | 4, 4 | 4.0 | pass |
| SB | 5, 3, N/A | 4.0 | pass (script preservation 5; technical accuracy 3) |
| SC / SC2 | 4, 3, 4 | 3.67 | pass |
| U1 | 4, 5, 4 | 4.33 | pass |
| U2 | 4, 5 | 4.5 | pass |
| U3 | 5, 4 | 4.5 | pass |
| V1 | 4, 5, 4 | 4.33 | pass |
| V2 | 4, 4 | 4.0 | pass |
| V3 | 5, 4 | 4.5 | pass |
| V4 | 3, 4 | 3.5 | pass |
| V5 | 3 | 3.0 | **fail** |
SC was given as three scores (4, 3, 4) and is read in sheet order: SC distinct alternatives 4, SC2 combination 3, SC2 tone 4.
**Q1 fails on S1 and V5.** No dimension scored 1. Reviewer reading: collaborative behaviour has materially improved
(U1 3.33 → 4.33, U3 3.0 → 4.5 against W1f-C low); the remaining weaknesses are unsupported factual claims, technical
reliability and invented commercial details. These are model-reliability weaknesses, not interaction-design ones.
**The stop rule applies: no further prompt rewriting.** Next: founder runtime selection (`docs/RUNTIME_CONTRACT.md` §11).

## Authority finding A1: cross-product narrow scope (session 19; corrected in W1f-E, see `docs/W1F_E_ACCEPTANCE.md`)
**Claim checked:** a request that names different permitted fields for different items may combine those fields across
every named target. **Result: confirmed** at source level and by diagnostic tests (`tests/test_w1f_d_findings.py`).

**Root cause** (`cw/proposals.py`, `interpret_scope`): the item mentions are collected from all kept clauses, but the
field words are matched once on the joined text (`body`) and the same `fields` list is attached to every target.
`check_authority` then enforces the scope exactly as given, so it is correct; the scope itself is too wide.

**Reproduction** (three-scene fictional draft, pure code):
| Request | Proposed scope today | Asked for |
|---|---|---|
| "Only change scene 2's voiceover and scene 3's duration." | scene 2: duration_s, voiceover; scene 3: duration_s, voiceover | scene 2: voiceover; scene 3: duration_s |
| "Change the voiceover of scene 2 and the visual of scene 3; nothing else." | scene 2 and 3: voiceover, visual | scene 2: voiceover; scene 3: visual |
| "Only make scene 1 shorter and scene 2's on-screen text bolder." | scene 1 and 2: duration_s, on_screen_text | scene 1: duration_s; scene 2: on_screen_text |
With the first scope confirmed, an AI op changing scene 2's `duration_s` passes `check_authority` (not asked for).
Controls read correctly and must stay so: one item with two fields; one field stated once for "scenes 2 and 3".

**Severity:** medium. It is not silent: the preview lists the per-item fields and the user must confirm them (N5), and
locks, task limits and per-op acceptance still apply. But the confirmed boundary is wider than the words, and a user
skimming the preview would confirm it. The scope schema already holds per-target fields, so only the reading is wrong.

**Proposed correction (not built; changes the N1 reading contract, needs founder approval):** attribute fields per clause.
For each kept clause, the fields found in it go to the items mentioned in that clause. A clause with fields but no item
mention attaches to the single named item if there is exactly one, otherwise the request is reported ambiguous ("which
fields belong to which item could not be read"), so the gate asks the user to reword or confirm. An item left with no
field is ambiguous. Pre-registered checks: the three rows above give the "Asked for" scope; the two controls and all of
Table N stay as they are; "Scene 2: new voiceover. Scene 3: 4 seconds." (colon-split clauses) reads as ambiguous or
per item, never as the union. Tests: flip the two `expectedFailure` tests in `test_w1f_d_findings.py` and remove the two
reproduction tests in the same change.
