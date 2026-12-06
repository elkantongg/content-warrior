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
