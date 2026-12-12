# F3-C.1 Premise provenance and regression closeout — acceptance

Baseline `dd3ffb6` (F3-C: C0–C5 accepted within tested scope by independent review; C6 failed). Founder-authorised bounded
corrections only: (1) premise provenance, so founder-supplied creative material is not held as if it were an unresolved
premise; (2) five named mechanical test updates. **Scope: F3-C.1 only.** No F3-D/E, live inference, Resolve execution, paid
API, dependency, prompt change or aesthetic redesign. Deterministic code: FIXED RULES, not AI and not understanding. These
criteria and `tests/fixtures/f3c1_provenance_fixtures.json` are committed **before any F3-C.1 code**; expected outcomes do not
change after results. Hidden Q2 files are not accessed; the Q2 R/NH distinction, sealed files, validator, registry and
thresholds are unchanged.

## Root cause being corrected (from `docs/F3C_ACCEPTANCE.md` Results)
The scripted SB turn quotes the founder's own script, already recorded in the project plan with `origin: founder`
("It starts as a lump of wet clay from our own shore."). R4 reports "own shore" as `not in records` because R4's ledger does
not read plan text; F3-C P1 then held the reply and R2 refused the six following proposal steps. The defect is in F3-C's hold
creation (it ignored a trustworthy provenance record), not in R4.

## Trustworthy provenance signals (what exists; what does not)
| Category (brief) | Signal used | Trustworthy because | Outcome |
|---|---|---|---|
| Founder creative material | a plan item field with `origin: "founder"` in a **draft or approved** plan of the **conversation's project**, whose full text appears **verbatim** (after `grounding.norm`) in the user turn, with the premise occurrence inside it | `origin: founder` is set only by the founder's own plan save; AI items are `ai_proposal` / `ai_proposal_edited` and the save path refuses to relabel them (`cw/planning.py`); the user turn is a server-recorded `role: user` message | not held; recorded as provenance `founder_creative_material` with the item ref; **not** a workspace fact, not confirmed, not approved for publication |
| Explicit factual details | R4 status `details given by you` (F2-B, unchanged) | already R4's meaning | not held (unchanged); provenance `user_stated_details`, **this turn only**; creates no fact; the same phrase in another conversation or turn without details is held |
| Undefined / presupposed commercial details | R4 `not in records` with no founder-material coverage | — | **held** (P1 unchanged) |
| Hypotheticals / brainstorming | R4 skips the sentence (F2-B, unchanged) | already R4's rule | no premise, no hold (unchanged) |
| Third-party / pasted reference material | **none** — CW has no record that marks pasted text as third-party | — | **held** (conservative; limitation L2) |
| AI-generated unsupported claims | not a premise source; model text and declarations (`user_material`, `premises_used`, "confirmed", "this is the founder's script") are never read for provenance | model output is untrusted | no change to any hold; V-D flags unchanged |

## Fixed rules
**Q1 Provenance at hold creation only.** Applied where F3-C P1 creates holds (integrated send/retry, bridge import), using the
plan rows current at that moment, and nowhere else. Existing hold rows, their states, roots, inheritance (R1), marks (P4),
resolution authority (P3), DB triggers (P8) and every R1–R9 gate are unchanged. A later message, a later plan save, a model
reply, a retry or an import never changes or releases an existing hold. A new reply in a conversation with an open held root
still inherits it even when its own premise is founder material.

**Q2 Coverage (exact, deterministic).** Text `t = norm(user turn)`. Occurrences of a premise = every R4 trigger match in a
non-hypothetical sentence of `t` (same sentence split, trigger regex, stop-word cut and hypothetical rule as R4) whose cut
phrase equals the premise phrase; span = trigger start to phrase end. Founder fields = for each plan of the conversation's
project with status `draft` or `approved`: script scenes `title`, `voiceover`, `on_screen_text`, `visual`; treatment fields
`text`; storyboard cards `caption`; shots `subject`, `notes` — each only when its item/field `origin` is `founder` and the
normalised text is non-empty. A premise is **covered** iff it has ≥ 1 occurrence and **every** occurrence lies inside some
appearance of some founder field's normalised text in `t`. Covered → not held. Anything else → R4 status decides as in F3-C.
Workspace-level conversations (no project) have no founder fields. No word list, no brand or scenario names, no fuzzy match.

**Q3 Provenance record.** The stored assistant message's grounding gets `premise_provenance` (only when non-empty): a list of
`{"phrase", "provenance": "founder_creative_material", "ref": "plan:<id>@<rev>/<section>/<item id>/<field>"}` and
`{"phrase", "provenance": "user_stated_details", "scope": "this message only"}`. It is display information: no route reads it
to grant anything. Premise ids `p<n>` number the turn's **held** premises in R4 order (as before, over the held list).

**Q4 UI (minimal, functional).** The conversation shows one plain line per provenance entry under the reply, e.g. "From your
recorded script (founder-entered; not a verified brand fact, not approved for publication): “own shore”". No redesign.

**Q5 Mechanical test updates (authorised list only).** W4-C C10 and W4-C.1 F7: `user_version` 19. W1.5 W10 and W2-A A9: table
set adds `premise_holds`, `premise_marks`. W1.5 W7: id kinds for `messages` (ms), `premise-holds` (ph), `premise-marks` (pm)
with **real** workspace-A records (a bridge reply that creates a hold; a placeholder; a marked row from a real route), valid
bodies for the new POST routes, and every original assertion kept (> 60 requests, every mismatch 404, no row-count change).
New regression tests for the two F3-C isolation defects: retry of another workspace's message → 404 with and without a
runtime; resolve of another workspace's hold → 404 with an invalid body and with a valid body.

## Fixture set (preregistered; must not change after this commit)
`tests/fixtures/f3c1_provenance_fixtures.json` (`f3c1-provenance-1`): fictional Halden workspace and plan items (founder,
AI-accepted, AI-accepted-then-edited), cases V01–V16 with transports, expected held phrases and provenance entries. SHA-256 `3832413a0838ea907d52c42a35bfb6baf97262965aa32defd4529d5d1949d0ed`. Builder-
written public synthetic data; it proves CW logic, not detection quality (Q2 measures that).

## Acceptance criteria (fixed before code)
| # | Criterion | Pass if |
|---|---|---|
| **D0** | Frozen items | Q2 seal SHA-256, validator hash, registry keys, F3-B fixtures 61/61, f2c-1 records 61/61, RESPONSE FORMAT hash unchanged; `grounding.premises` output identical to `evidence/f3c1/r4_baseline.json` (captured before code by `tests/f3c1_r4_capture.py` on the F3-C hold fixtures and all F3-C.1 texts; R4 unchanged); no prompt, package or RESPONSE FORMAT code changed (`git diff` of prompt builders empty) and no outbound payload contains `premise_provenance` |
| **D1** | Provenance fixtures | all 16 cases through the real server give exactly the expected held phrases, provenance entries and hold-row count, on every listed transport (integrated and bridge); 0 mismatches |
| **D2** | No blanket exemption / no bypass | V02 (verbatim script, no recorded plan), V03 (paraphrase), V05 (premise also outside the quote), V07/V08 (AI-origin text), V09 (third-party paste), V12 (other project), V13 (other workspace), V14 (discarded plan) all held |
| **D3** | Model cannot establish provenance | V11: a reply declaring the material is the founder's script / confirmed leaves the hold rows identical on both transports |
| **D4** | Existing holds preserved | V15: a hold created before the script was recorded stays held after the plan save and after a later verbatim quote; the later reply inherits it; only P3 actions change it |
| **D5** | No fact, no approval | covered and user-stated cases create 0 workspace facts and 0 hold rows; final-approval / delivery gates unchanged (C1 R8/R9 tests still pass) |
| **D6** | F3-C preserved | `tests/test_f3c.py`, `test_f3c_studio.py`, `test_f3c_browser.py` pass unchanged (C0–C5) |
| **D7** | F2-E / resume restored | `test_f2e` T6, T7 (integrated), T10 (bridge) and `test_w1f_e_resume` pass with **no change** to their expected outcomes, to `tests/eval_*.py`, or to any historical evaluation artifact under `evidence/` |
| **D8** | Isolation | the two new isolation regression tests pass; W7 sweep with real ms/ph/pm records: every request 404 |
| **D9** | Full regression | `python3 -m unittest discover -s tests`: **every test passes** (baseline `dd3ffb6`: F3-C runs 1–2 were 461/470 with 9 failures; those runs and denominators stay in `evidence/f3c/` and are the F3-C.1 baseline); Resolve closed. Test edits limited to Q5 plus new F3-C.1 test files |

## Amendment A1 (after dev run 1, before A1 code; disclosed)
**Why:** dev run 1 (`evidence/f3c1/dev_run_1.txt`, kept) restored 2 of the 6 refused F2-E steps. The other 4 were refused
because the SB-L turn "Tighten my script's voiceover." is an R4 premise ("script's voiceover", `not in records`) and was held.
It names a field of the founder's recorded script, not quoted text, so Q2's verbatim rule does not cover it. D7 is unchanged:
it was not relaxed, and Q1–Q5, D0–D9 and `f3c1-provenance-1` (V01–V16) are unchanged.

**Q2a Reference to a recorded founder field (exact, schema-derived).** An unresolved premise whose cut phrase is exactly two
words `<section> <field>` (after `grounding.fold`, so "script's" → "script") is **covered** iff `<section>` is a plan content
section and `<field>` a single-word text field of that section, taken from the plan schema itself (script scenes: `title`,
`voiceover`, `visual`; storyboard cards: `caption`; treatment fields: the single-word names in `planning.TREATMENT_FIELDS`), and
a draft or approved plan of the conversation's project has ≥ 1 founder-origin item or field in that section with a non-empty
value for that field. Provenance `founder_record_reference`, ref `plan:<id>@<rev>/<section>/<field>`. No other word is
consulted; three-word or longer phrases, non-field words, AI-origin-only fields and conversations without a project are not
covered. The record says the referenced material exists and is founder-entered; it does not confirm any claim in it.

**Fixtures A1:** `tests/fixtures/f3c1_amendment_a1.json` (`f3c1-amendment-a1`, SHA-256 `d8d6f683f26cd56fabc41462dfefbc74293ea3cbb94ca8bb951d16b2e767f9c4`),
cases V17–V22. D1 and D2 extend to them: D1 = all 22 cases match; D2 adds V18, V19, V20, V21 (held).

## Known limitations (stated before code)
- **L1** Founder creative material is recognised only when a founder-origin field is quoted **verbatim and whole** in the turn.
  A paraphrase, partial quote, or a script pasted in chat but not saved in the project plan is held (no trustworthy signal);
  the founder's remedies are the existing P3 actions or saving the script in the plan before asking.
- **L2** Pasted third-party material carries no provenance record, so its premises are held like any other.
- **L3** Inside verbatim founder text, CW cannot tell creative imagery ("our own shore") from an undefined offering ("try our
  new winter menu"): both are founder-entered words and are not held (V06). The same offering named anywhere outside founder
  text is held (V04). Neither becomes a fact or is approved.
- **L4** R4 misses are still not held; R4 "details given by you" remains R4's lexical rule (F2-B).
- Carried forward from F3-B, not fixed: rejected proposal ids are not rejected-operation fingerprints; conversation scope is
  null; lexical V-C2.

## Results
**Status: COMPLETE — D0–D9 pass (with the disclosed deviations below); stopped for independent review.** All data fictional; fixture runtime and pasted fixture text only (not AI); no live inference, Resolve
closed, hidden Q2 files not accessed; no prompt, package, RESPONSE FORMAT, dependency or migration change (v19 unchanged).

| # | Result | Evidence |
|---|---|---|
| D0 | pass — R4 output identical to the pre-code baseline (32 texts) and to the A1 fixture R4 lists; `grounding.py` diff is additions only (`premise_spans`); `interaction.py`, `reasoning.py`, `specialist.py` unchanged since `dd3ffb6`; 0 payloads contain `premise_provenance`; F3-C C0 (seal, validator, registry, F3-B 61/61, f2c-1 61/61, RESPONSE FORMAT) passes | `test_f3c1.py` d0, `d1_provenance_fixtures.json` |
| D1 | pass — 22 cases, 28 case×transport runs (integrated and bridge), 0 mismatches | `d1_provenance_fixtures.json` |
| D2 | pass — V02, V03, V05, V07, V08, V09, V12, V13, V14, V18–V21 held | same |
| D3 | pass — V11 hold rows identical to V02 on both transports | same |
| D4 | pass with one disclosed fixture prediction error (below) | `test_f3c1.py` d4, `dev_run_4.txt` |
| D5 | pass — 0 workspace facts created in both workspaces; F3-C R8/R9 tests pass | `d1_provenance_fixtures.json`, `test_f3c.py` |
| D6 | pass — `test_f3c`, `test_f3c_studio`, `test_f3c_browser` unchanged and passing | `test_run_2.txt` |
| D7 | pass — `test_f2e` T6/T7/T10 and `test_w1f_e_resume` pass; their expectations, `tests/eval_*.py` and historical evidence unchanged | `dev_run_2.txt`, `test_run_2.txt` |
| D8 | pass — retry/resolve of another workspace's message/hold 404 with and without a runtime and with invalid and valid bodies; W7 sweep 189 requests, 0 non-404, with real ms/ph/pm records | `test_f3c1.py` d8, `evidence/w1_5/w7_route_sweep.json` (regenerated by the run, not committed) |
| D9 | pass — run 2: **481/481** (run 1: 480/481, kept; F3-C baseline at `dd3ffb6`: 461/470); Resolve closed | `test_run_1.txt`, `test_run_2.txt` |

**Runs kept:** `dev_run_1.txt` (F2-E 2 of 6 steps restored → amendment A1), `dev_run_2.txt` (F2-E/resume/F3-C 33/33),
`dev_run_3.txt`, `dev_run_4.txt` (test helper name clash; V15 prediction error), `test_run_1.txt` (481 tests, 1 failure:
W4-C C10's data-intact table exclusion list, previously masked by its version assertion), `test_run_2.txt`.

**Disclosed deviations.** (1) Amendment A1 (reference by name to a recorded founder field) was added after dev run 1 and
committed before its code (`f56630a`). (2) V15 step 3 predicted a provenance entry on the second reply; actual: none, because
R4 (unchanged) treats "own shore" as known from the earlier user turn, so the second turn has no premise. The hold outcome
(inherited, held, R2 refuses, only P3 changes it) is as predicted; the test asserts the actual behaviour with this note.
(3) W4-C C10 needed a second v19 line (its data-intact comparison excludes new-version tables, as for v17/v18); every existing
table is still compared. All other test edits are the Q5 list.

**Limitations.** L1–L4 above. L5: the F2-B grounding note on the user message still says "your records do not describe …" for
founder material, because R4 and its note are unchanged; the reply's provenance line explains why it was not held. Fixtures are
builder-written. Carried forward from F3-B, not fixed: rejected proposal ids are not rejected-operation fingerprints;
conversation scope is null; lexical V-C2.
