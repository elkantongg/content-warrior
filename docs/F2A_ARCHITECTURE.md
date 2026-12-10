# F2-A Creative intelligence architecture (session 41): proposal for founder decision

Baseline `a0c5786`. Design only: no implementation, model call, paid API, installation, new runtime authorisation or
external data transfer. **Founder decisions received (session 42): 1–6 as recommended (structured contract approved as an
architectural exception, repair calls off); real client data transfer prohibited. F2-B built: `docs/F2B_ACCEPTANCE.md`; F2-C built: `docs/F2C_ACCEPTANCE.md`; F2-D built: `docs/F2D_ACCEPTANCE.md`.** The runtime position in `RUNTIME_CONTRACT.md` §12 stays authoritative. Q1 (`W1F_B_ACCEPTANCE.md`,
extended by W1f-C U1–U3 and W1f-D V1–V5) is unchanged and is not re-worded here. Status of everything below: **proposed**.

## 1. Why Q1 has not passed (evidence, then code audit)
**Evidence.** Last two independent scorings: W1f-D Groq failed S1 (idea quality and fit 2) and V5 (3); W1f-E blind: Groq
failed V5 (2.0), Flash-Lite failed S1 (3.0) and V5 (2.0). Every authority, isolation and app check passed in both. The reviewer
classed the remaining faults as unsupported factual claims, technical errors and invented commercial details: model
reliability, not interaction design (W1f-D interaction architecture accepted). Reasoning effort was ruled out (W1f-C medium).
The builder claims inventory (`evidence/compare/w1f_e/unblinded/claims_inventory.md`, not certified) shows the pattern: V5
asks for a caption for "our new winter menu" in a bike-repair workspace whose record has no menu; Groq invented food, Flash-Lite
invented packages and a booking link. S1/SB/V4 faults are invented products, kiln and process facts, an inverted lens
equivalence, an inverted frame-rate/light claim and a likely-wrong platform limit.

**Code audit (session 41; new findings).** What the evidence implies about the architecture, read against the code:
| # | Finding | Where | Consequence |
|---|---|---|---|
| A1 | Grounding is enforced by prompt only. Discussion replies are free text and pass **no** post-generation check; only `propose` replies reach the validator. | `cw/interaction.py` CORE_RULES; `cw/conversations.py` `send`/`_finish` | Breaks the CLAUDE.md rule "enforce in code, never in prompts alone". Every Q1 failure is a discussion reply. |
| A2 | No record of what the workspace knows or does not know. The brand record has no offerings, services, places or facts with provenance; nothing checks a request's premise against records. | `cw/store.py` brands; `conversations.context` | "Our new winter menu" cannot be recognised as an unknown premise; the model fills the gap. |
| A3 | Two rules conflict for missing facts: the execute block says "make a sensible assumption and state it", the core rule says "do not invent facts". | `cw/interaction.py` BLOCKS["execute"] | V5 is an execute reading; the model resolved the conflict toward invention. (Changing the rule is a prompt rewrite and is excluded; §3 resolves it in code.) |
| A4 | Computable technical facts (lens equivalence, frame rate vs light and shutter, spoken-copy timing) are left to the model. | none | SB and V4 technical accuracy 2–3 across runs. |
| A5 | Discussion context is fixed and thin: brand fields, latest brief, ≤ 2 KiB state of play. No directions, plan items, decisions, rejected recommendations or reference evidence, chosen by need. | `conversations.context` | S1 "fit" depends on specifics the model never sees; the 16 KiB Groq budget is spent on rules and history instead. |
| A6 | The founder's quality path (manual bridge, session 23) covers plan/direction proposals and editing operations, **not conversation**, and the bridge has **never been Q1-scored**. | `cw/proposals.py`, `cw/edit_assist.py`; no bridge in `conversations.py` | "Quality-critical assistance" has no path in the primary interface (CP), and its quality is unmeasured. |
| A7 | Specialist routing is fixed cue words; the partner does not understand intent, exclusions or negation ("no music" routes to sound). | `cw/agency.py` CUES | D5 gap; acceptable as a deterministic fallback, not as understanding. |
| A8 | Editing assistance is bridge-only and receives no conversation, brand or plan context. | `cw/edit_assist.py` | Edits are safe but uninformed by creative intent. |

**What must materially change.** (1) Grounding and claims move from prompt to code: a per-request record of known facts and
unknowns, a premise check before generation, and a claim check after it, for discussion replies too. (2) Computable facts are
computed. (3) Context is selected by need. (4) The quality path reaches conversation, and its quality is measured. (5) Model
capability stays a binding variable: two free models failed different items under identical architecture, so code can reduce
invented and wrong claims but cannot by itself make a weak model's ideas good. The plan therefore ends in a capability decision,
not in more iteration. Excluded: prompt re-wording, re-running a failed configuration unchanged, changing Q1 or its scenarios.

## 2. Approaches compared
| | A. Manual bridge only (extended to conversation) | B. Integrated inference only | C. Hybrid reasoning (recommended) |
|---|---|---|---|
| Reasoning | Founder's own frontier chat model | Groq gpt-oss-120b low (or a paid API, not authorised) | Deterministic understanding, grounding and validation layer; one reasoning call through either transport |
| Q1 evidence | None (never scored) | Fails (W1f-B…E) | Untested; same layer for both transports makes them comparable |
| Conversation-first (CP) | Poor: copy/paste every turn | Good | Integrated for routine turns; bridge for quality-critical turns with the same contract |
| Real client data | Under the founder's chat-service settings (founder decision §8 (b), open since W1e) | Groq: fictional only (§10) | Unchanged per transport; nothing new authorised |
| Cost | $0 marginal; founder time per turn | $0 (Free plan, 429 not charge) | $0 on current transports |
| Latency | Minutes (human) | ~1.1 s median (W1f-E control) | Integrated + deterministic stages (target ≤ 50 ms) |
| Reuse | W1e package/import/validator | `cw/runtime.py`, interaction reading | Both, plus W4-C confirm flow and existing validators |
Also rejected: persona agents per department (decorative, multiplies calls, no evidence: spec and §0a "functional roles");
an automatic understanding pre-call per message (doubles calls against 8K TPM; adopt only if F2-E shows the single call
misreads intent); embedding retrieval (workspace records are small and typed; deterministic selection suffices); local models
(memory rule, exp 005–007); fine-tuning (no data, spend).

## 3. Recommended architecture: one reasoning turn, deterministic on both sides
```
request ─► [D1 scope + authority + interaction reading]   existing (W1.5, W1f-D, W4-C.1)
        ─► [D2 context selection by need]                 new, deterministic
        ─► [D3 fact ledger + premise check]               new, deterministic
             └ unknown premise ─► ask ONE question, or labelled assumptions if the user said "no questions"
        ─► [R  one reasoning call, structured contract]    integrated adapter OR manual bridge (same package, same reply schema)
        ─► [D4 validation]                                 schema, claims vs ledger, calculators, user material, authority
        ─► shown with labels; proposals/routing through the existing founder gates; nothing applied on its own
```
- **D2 context selection.** By reading and task: execute/revise get the target artifact and its locks; advise gets the
  plan item and the measured evidence it concerns; explore/collaborate get brand, brief, approved direction, rejected
  recommendations and the state of play. Every record carries a ref (`brand@v3.audience`, `plan@r7.scene:s2`,
  `evidence:R1/E0012`), reusing the W1e package refs. Budget fixed per transport (16 KiB Groq; 96 KiB bridge, as today).
- **D3 fact ledger.** The selected records as a KNOWN list with refs, plus a NOT KNOWN list: commercial categories the
  record does not state (offerings, prices, locations, people, results, dates, platform rules). Premise check: noun phrases
  the request presents as existing ("our new winter menu", "my studio", "the launch date") are matched against the ledger;
  an unmatched premise is reported before any call. This is context data, not a rule change, so A3 is resolved without
  re-wording a prompt: the model is shown that the menu is not known. Optional founder-entered workspace facts (offerings,
  locations, services) with provenance close the most frequent gap (founder decision 3).
- **R reasoning contract** (one call, JSON, shared by both transports):
  `{understanding: {intent, deliverable, exclusions[], constraints[], user_material[]}, needs[], reply,
   claims: [{text, kind: workspace_fact|technical|creative|assumption, source: ref|calc|null}],
   specialists: [{responsibility, reason_from_user_words}], proposal?: ops}`.
  The W1f-D core rules and behaviour blocks stay frozen; the only addition is the output schema (founder decision 2).
- **D4 validation** (code, before display): schema and closed enums; `workspace_fact` claims must cite a ledger ref and every
  number must equal the cited value (the W1e §4 measurement rule, reused); `technical` claims with computable quantities are
  recomputed by calculators (crop-factor equivalence, 180° shutter and frame rate, spoken-copy duration at the stored
  words-per-second, aspect/resolution) and mismatches flagged; uncited specifics (numbers, units, dates, capitalised names
  absent from the package — the inventory script made code) are flagged; an unknown premise may appear only as `assumption`;
  `user_material` must be preserved verbatim (existing lock/script checks); `exclusions` are checked against the reply's
  routed responsibilities and proposal ops. Authority failures still refuse the whole reply (unchanged). Claim flags are
  shown, not hidden; by default there is **no** automatic repair call (founder decision 6).
- **Specialists without decorative agents.** A specialist is a responsibility-scoped context selection plus an existing
  output schema (plan ops, direction, edit_assist ops), invoked only when a confirmed Office task runs. The reasoning turn may
  suggest responsibilities from the closed `ROUTABLE` enum with reasons quoted from the user's words; code validates the enum,
  never routes final approval, and shows them beside the fixed-rule suggestions, unticked, labelled "AI suggestion". Confirm
  stays the W4-C.1 flow. Fixed rules remain the fallback when no runtime is set.
- **Adaptive, not mandatory.** No new stage, mode or level. The reading still comes from the user's words; the premise
  question is skipped when the user said "no questions" (labelled assumptions instead).
- **Editing assistance** gets the same D2 selection (direction, plan scene intent, locks) in its package; execution gates
  (W3-B/C) unchanged.
- **Uncertainty is explicit.** Every displayed claim is sourced, computed, creative or assumption; `needs` are shown as open
  questions; nothing is presented as fact without a ref.

## 4. Bounded implementation plan (each phase: criteria committed before code; stop for review)
| Phase | Builds | Model calls | Done when |
|---|---|---|---|
| F2-B Grounding foundation | D2 selection, D3 ledger and premise check, calculators, uncited-specifics check applied to existing discussion replies (flags only); optional workspace facts (if approved) | none | E1–E4, E7 pass on fixtures and the stored W1f-E replies |
| F2-C Reasoning contract | Contract schema, D4 validator, labelled rendering, conversation bridge (export package / import reply as a labelled assistant message), AI responsibility suggestions into the W4-C confirm flow | none (fixture runtime) | E5, E6 pass; full regression |
| F2-D Specialist packs and editing context | Per-responsibility selections and schemas for existing task types; D2 context in edit_assist packages | none | E6, E8 pass; full regression |
| F2-E Live evaluation (needs authorisation) | Q1 unchanged on the integrated runtime, and on the bridge with the founder's chat; blind; independent scores | ≤ 26 requests / 60K tokens per run (§11.4 caps) | Pre-registered rule §5 applied unchanged |
Stop rule fixed now: if F2-E fails Q1 on the integrated runtime, no further architecture iteration on that model; the
founder decides between the bridge for quality-critical work and a paid runtime (§11.3 (a)).

## 5. Evaluation criteria (fixed now; thresholds may not change after results)
| ID | Criterion | Measure | Pass |
|---|---|---|---|
| E1 | Invented-specific detection on existing evidence ($0) | Run D4's uncited-specifics and premise checks over the stored W1f-E replies; compare with the inventory's IC and FE items (builder classification, disclosed as uncertified) | ≥ 80 % of IC items flagged (by the reply check or the request's premise check), and the one FE item whose numbers can be recomputed from free text (SB lens equivalence) flagged. Direction errors such as the V4 frame-rate/light inversion are not detectable in free text and are not counted; the structured contract targets them and only F2-E can measure that |
| E2 | False flags | Same checks over replies the reviewer scored ≥ 4 on every dimension | Flags on ≤ 10 % of those replies' claims; every false flag listed |
| E3 | Premise check | 20 pre-registered requests naming absent entities and 20 naming present ones, across 4 fixture workspaces, written before code | ≥ 18/20 detected, ≤ 2/20 false |
| E4 | Calculators | Unit tests against hand-checked values | Exact |
| E5 | Contract | Schema, enum, ref resolution, number equality, verbatim user material; authority suite unchanged | All pass; no existing test weakened |
| E6 | Specialist suggestions | Enum-only, final approval never, unticked, labelled, confirm unchanged; negation fixtures ("no music") excluded | All pass |
| E7 | Resources | Deterministic stages per message; payload size | ≤ 50 ms median on fixtures; ≤ 1 model call per message; payload ≤ transport budget |
| E8 | Isolation | Canary across workspaces in selected context and bridge packages | 0 leaks |
| Q1 | Creative quality (unchanged) | Independent, blind, same scenarios and wording | As defined; plus recorded IC/FE counts per transcript (recorded, not pass/fail) |
E1–E8 prove CW logic. Only Q1 can show creative quality; no E-criterion substitutes for it.

## 6. Runtime requirements
- JSON object output (schema enforcement preferred) — **not verified for Groq gpt-oss-120b or any provider in this
  session; check official docs before F2-C, without a call.** The bridge relies on the founder's chat returning JSON, as W1e.
- Context: the integrated payload must fit 16 KiB (`max_context_kib`) under the 8K TPM Free limit; D2 makes room by sending
  only needed records.
- Tokens (from W1f-E control, 24 requests): mean ~1,460 in / ~310 out per request, max payload 14,499 bytes. The claims list
  adds output; estimate +30–60 % output tokens (not measured). One call per message; no background calls.
- Latency target: integrated ≤ 3 s median end to end (control median 1.08 s).
- No local model, no new process, no polling; deterministic stages run in the request.

## 7. Cost and data implications
- F2-B–D: $0, no data leaves the machine.
- F2-E integrated: $0 on Groq Free (429, not a charge), fictional workspaces only. Bridge run: $0 marginal; founder time for
  ~24 round trips (not measured; W1e A4 is the only round trip so far); data under the founder's chat-service settings,
  fictional workspaces only.
- **Real use is still blocked by data terms, not by this architecture:** Groq stays fictional-only (§10); the bridge's use
  with client brand text is the open W1e decision §8 (b); a paid runtime needs spend, cap and no-training terms. The
  architecture is transport-independent, so any of these is a configuration change.

## 8. Founder decisions needed
1. Adopt the hybrid architecture (§3) as the F2 direction (architecture-level change).
2. Whether adding the output schema to the request, with core rules and behaviour blocks frozen, is compatible with the
   session-19 stop rule on prompt rewriting. If not, F2-C drops the structured contract and D4 checks free text only.
3. Optional founder-entered workspace facts (offerings, locations, services) with provenance (schema change).
4. A conversation path for the manual bridge (A6).
5. Later, authorise F2-E: one integrated run and one bridge run, caps as §11.4.
6. Automatic repair call on validation failure: off (recommended; flags shown) or ≤ 1 per message (+1 inference).
7. Unchanged and still open: which transport may ever carry real client data (W1e §8 (b), §11.3 (a)).
Next milestone if approved: F2-B. Do not begin it before review.
