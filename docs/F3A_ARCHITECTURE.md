# F3-A Intelligent creative workforce architecture (session 47): design for independent review

Baseline `5457860` (F2-E concluded, independently reviewed). **Design only:** no implementation, inference, prompt tuning,
dependency, runtime change or UI overhaul. Everything below is **proposed** unless marked as a recorded founder decision.
Unchanged and not re-opened: Q1 failures of both F2-E transports, F2-B G6/E1 (FAILED), the F2-E stop rule, every historical
score. Nothing here is tuned to a Q1 scenario.

## 0. Runtime decision (founder, session 47): recorded
Also recorded in `RUNTIME_CONTRACT.md` §13 (authoritative there).
1. The **GPT-6.2 manual bridge** is retained for experimental, supervised creative assistance. It has **not** passed Q1
   (144/150, fails V5); nothing it produces is accepted creative work.
2. **Groq qualification stops**, and so does model-specific architecture iteration. Groq gpt-oss-120b stays configured but
   is not a qualification target (it failed five Q1 scenarios).
3. **Not authorised:** paid APIs, real client data, any further live inference.
4. The reasoning layer stays **provider-independent**. Manual copy/paste is temporary, not the intended final UX.

## 1. Audit: what exists and what limits it (code read session 47)
**Reusable (verified on fixtures unless marked live):**
| Layer | Module | What it already does |
|---|---|---|
| Scope, isolation | `store.py`, `server.py` `_scope` | One workspace per request, server-enforced (W1.5) |
| Turn pipeline | `conversations.py` `send`, `bridge_export/import`, `contract_result` | One call per message; integrated or manual bridge; stored history; budget fit |
| Grounding | `grounding.py` | Fact ledger with refs, NOT-KNOWN categories, premise check (R4), calculators, free-text claim check |
| Contract | `reasoning.py` (f2c-1) | `understanding`, `needs`, `claims`, `specialists`; closed schema; authority keys refused; exclusions, user material, negation |
| Specialist context | `specialist.py` | Responsibility-scoped record selection with refs, staleness identity, size floors (F2-D/D.1) |
| Office | `office.py`, `agency.py` | 15 responsibilities, delegations, tasks, dependencies (`UPSTREAM`), handoffs, review; founder confirm (W4-C.1) |
| Proposals | `proposals.py` | Plan task proposals (treatment, script, storyboard, shot list, schedule, revision), narrow-scope gate, locks, rejected ops, per-op acceptance |
| Editing | `edit_assist.py`, `editing.py` | Resolve ops proposals, approval, acknowledgement, execution under lock, readback verification (W3-B/C, live) |
| Production | `production.py` | Assembly, render, compliance, review, accept, delivery states (W4-B, live once) |
| Runtime gate | `runtime.py` | Founder-authorised config, keychain key, limits, daily cap, fixture labelling |

**Limitations that block an adaptive partner (new findings, with evidence):**
| # | Limitation | Where | Consequence |
|---|---|---|---|
| L1 | Help wanted is read by **regex cue words** before the call; one behaviour block is chosen from it | `interaction.py` CUES | Paraphrases and unfamiliar phrasing fall to `general`; the model's own `understanding.intent` is recorded but governs nothing |
| L2 | Discuss vs propose is a **user toggle**, not a per-request reading | `web/partner.js` send body | CP4 holds only if the user picks the right switch; consultation, revision and execution are not reachable from the same turn |
| L3 | Responsibility routing is **fixed cue words**; AI suggestions exist but only as unticked add-ons in the agency panel | `agency.py` CUES, `_ai_suggested` | Unfamiliar requests (no cue word) route nowhere; no capability beyond the 14 routable responsibilities is selectable |
| L4 | **No specialist performs work.** A confirmed Office task creates records only; the propose path is separate and user-driven | `office.py`, `conversations.py` propose | P3/D5 Partial; coordination never produces a proposal |
| L5 | An unknown **premise is flagged but not held**: the reply is shown as ordinary text and can be copied into records like any other | `grounding.premises`, `partner.js` msg-premises | F2-E V5: flag fired in both runs, publishable copy still delivered |
| L6 | **Malformed contract output is rendered raw**: invalid/absent → raw text shown as the message | `conversations.contract_result` (`shown = ... else raw`) | F2-E SC2: JSON plus trailing prose shown to the user as conversation |
| L7 | No single **state ladder** across artifacts: suggestion, proposal, approval and execution are separate per module and not visible as one status in conversation | proposals / agency / edit_assist / production | The user cannot see from the conversation what is merely said vs proposed vs approved vs done |
| L8 | Bridge is **one copy/paste per turn** | `bridge_export/import` | Acceptable as supervised experiment; not the product UX (founder decision 4) |

What is **not** a limitation and must not be rebuilt: isolation, locks, rejected-op memory, narrow-scope enforcement, stale
checks, per-change acceptance, Resolve execution gates, the runtime gate.

## 2. Target architecture: one understood turn, a closed capability registry, a single state ladder
```
user message (any wording, any help level)
 ─► [S] scope + authority snapshot                      existing (W1.5, office.effective_record, locks)
 ─► [G] ledger, premise check, context by need           existing (grounding, specialist.select)
 ─► [R] ONE reasoning call, contract f3-1               existing transports: integrated adapter | manual bridge | future
        understanding (intent, help level, deliverable, exclusions, constraints, user material, premises)
        reply · claims · needs · capability requests (closed registry keys, user-word reasons)
 ─► [V] validation (code)                               f2c-1 checks + capability, help-level, premise-hold, envelope rules
 ─► [L] state ladder                                    suggestion → proposal → approved → executed → verified
        AI may create at most a PROPOSAL; approval is the founder's; execution is deterministic code after approval
```
**Principles.** (1) The model *understands*; code *decides what may happen*. (2) Semantic reading replaces keyword reading
as the primary signal, but keyword rules remain the no-runtime fallback and a recorded comparison, never an override.
(3) No new agents: a specialist is a registry entry (context selection + output schema + gates). (4) Every turn costs at most
one inference call; specialist runs are separate, founder-triggered calls with the count shown before confirmation.

### 2.1 Capability registry (deterministic, declarative, derived from existing contracts)
One static table, built at import time from existing module constants (no new database, no plug-in system). Each entry:
| Field | Meaning | Source |
|---|---|---|
| `key` | Closed enum value the model may name | new table, keys below |
| `kind` | `answer` · `record_proposal` · `office_task` · `edit_proposal` · `production_action` · `fact_entry` · `compute` | — |
| `max_ai_state` | Highest ladder state the AI path may reach (`suggestion` or `proposal`; never `approved`) | fixed |
| `context` | Which records it reads | `specialist.FACTS_FOR`, `REFS_FOR`, `select` |
| `output` | Existing schema it returns | `proposals.TASKS`/`TASK_SCOPE`, `edit_assist` ops, none for `answer` |
| `gates` | Existing checks that apply | narrow scope, locks, rejected ops, stale identity, Resolve lock, compliance |
| `prereq` | Upstream inputs | `agency.UPSTREAM`, `SATISFIED_BY_AVAILABLE` |
| `calls` | Inference calls if run | 0 (deterministic) or 1 |
| `available` | Whether it can run now | runtime gate, project/plan/bind state |

Initial keys (all map to code that exists today; nothing speculative):
- `answer` (discussion, consultation, exploration in the reply itself; 0 extra calls).
- `compute:<calc>` for the six `grounding` calculators (0 calls).
- `plan:<task>` for `treatment`, `script`, `storyboard`, `shot_list`, `schedule`, `revision` → `proposals` (1 call, proposal).
- `office:<responsibility>` for the 14 `ROUTABLE` responsibilities → W4-C.1 confirm flow (0 calls to create; running it is
  `plan:<task>` where a schema exists, else `answer`-only advice, labelled "no record schema").
- `edit:assist` → `edit_assist.create_request` (1 call, proposal; execution stays W3-C).
- `production:assemble|render` → `production` (0 calls; founder-only trigger; AI may only suggest).
- `fact:record` → F2-B workspace facts (0 calls; founder enters or confirms; AI may only suggest the fact text).
- `final_approval`, delivery acceptance, unlock, supersede: **not in the registry** (founder only, unreachable from AI).

**Unfamiliar requests** (no matching responsibility, e.g. a podcast cover or event signage) resolve to `answer` with an
honest `no_capability` note in the validated output ("I can discuss this; Content Warrior has no record type or tool for
it"). They are never forced into the nearest responsibility and never create a record type.

### 2.2 Contract f3-1 (superset of f2c-1; same parser, same transports)
Adds to `understanding`: `help_level` (`discuss` · `options` · `draft` · `decide_for_me` · `revise_mine` · `execute`),
`premises` (`[{phrase, status: confirmed_by_user|assumed|asked}]`). Adds top-level `capabilities`:
`[{key, target?, reason_from_user_words, requires_confirmation: true}]`. Keeps `reply`, `claims`, `needs`, `specialists`
(deprecated alias of `office:*`). `proposal`, `ops`, `actions`, `apply` stay refused in a discussion turn (K2 unchanged).
Help level is declared **per turn** and recomputed every message; it is never stored on the user (D1, no permanent level).
**Prompt impact (founder decision F3-D2):** f3-1 changes only the RESPONSE FORMAT block, as F2-A decision 2 allowed for f2c-1.
Core rules and behaviour blocks stay frozen. Whether the regex-chosen block is still sent is decision F3-D3.

### 2.3 Validation additions (code, before display)
| Rule | Check | On failure |
|---|---|---|
| V-C1 | Capability key in the registry enum; target exists in this workspace/project | drop the request, flag |
| V-C2 | `reason_from_user_words` is a verbatim span of this conversation's user messages and not negated or excluded (reuse K8/K9 negation) | drop, flag |
| V-C3 | Capability is `available` and its `prereq` are met or named as missing | keep as suggestion with "needs X first" |
| V-C4 | No capability raises `max_ai_state` above `proposal`; none targets a locked item, a rejected op or outside a narrowed scope | refuse the whole reply (authority, unchanged severity) |
| V-H1 | `help_level` vs observable output: `discuss`/`options` with a full publishable deliverable, or `execute` with only questions, is flagged as a mismatch (shown, not hidden) | flag |
| V-H2 | Disagreement between model `intent` and the keyword reading is recorded (evaluation signal, not a gate) | record |
| V-P | Premise hold (§2.4) | hold state |
| V-E | Envelope rule (§2.5) | unreadable-reply state |
Existing f2c-1 checks (schema, claims vs ledger, numbers, polarity, calculators, user material verbatim, exclusions) unchanged.

### 2.4 Unresolved commercial premises (transport-independent; informed by V5, not tuned to it)
A **premise** is any phrase `grounding.premises` finds presented as existing. It is **unresolved** when its status is
`not in records` and the user has not confirmed it in this conversation. It is **commercial** when the ledger category it
would belong to is offering, service, pricing, location, people, schedule, policy, or results/metrics (the existing
`FACT_CATEGORIES` + `ALWAYS_NOT_RECORDED`; no new word list).
- **Hold, not hide.** The reply is shown. Any part of it the contract marks as a deliverable is labelled
  *"Draft depends on an unconfirmed detail: ⟨phrase⟩"*. The message carries state `premise_hold`.
- **Promotion is blocked in code** while held: no `plan:*` proposal, office task input, edit request, export or "use as
  final" may cite a held message (server-side check on the message id, like stale checks today).
- **Resolution is an explicit founder action, one click, no extra inference:** *confirm and record* (creates a `fact:record`
  entry, provenance `user_supplied`), *use as placeholder* (hold lifted, label kept on every derived artifact), or *discard*.
- **Contract consistency flag:** if a held premise is not declared in `understanding.premises` as `assumed`/`asked`, nor
  covered by an `assumption` claim or a `needs` item, flag `premise_undeclared`.
- **No pre-call question is forced.** The user may be exploring; a mandatory question would be a fixed journey (rejected).
  Whether to ask is the model's judgement (CP5), measured in evaluation, not hardcoded.
- Historical F2-E scores and the V5 result are unchanged; this rule is evaluated only on unseen scenarios (§5).

### 2.5 Malformed reasoning output (never raw contract JSON as conversation)
States per reply: `valid` · `invalid_schema` · `envelope_broken` (JSON object plus other text, or several objects) ·
`not_json` (prose; contract ignored) · `refused` (authority, unchanged).
- `valid`: show `reply` (unchanged).
- `invalid_schema` / `envelope_broken`: **never shown as an assistant message.** Show a system notice: *"The reply did not
  match the agreed format (⟨reason⟩). Nothing was applied."* Actions: *view raw* (collapsed, labelled, fixed-width, not
  formatted as conversation), *retry* (integrated: only if the founder clicks; 1 call, counted; bridge: paste again).
  The raw text stays in the grounding record (denominators kept, as now).
- `not_json`: shown as prose labelled *"Unchecked reply: the format was not followed; claims and capabilities were not
  checked"*; no capability, premise resolution or promotion is offered from it.
- **No automatic repair call** (F2-A decision 6 stands). **Lenient envelope extraction** (take exactly one balanced object
  with `"contract"` and show discarded text separately) is a parser repair under K1 → founder decision F3-D4; default off.
- Applies identically to integrated and bridge imports, and to history: an unreadable reply goes back into history as a
  one-line note, never its JSON (reuses the C9 `proposal_note` pattern).

### 2.6 Authority and the state ladder
| State | Who creates it | Record | Reversible |
|---|---|---|---|
| suggestion | AI (reply text, capability request) | message only | — |
| proposal | AI via a confirmed capability, or the founder | existing proposal / edit / work-request rows | reject |
| approved | **founder only**, per change | existing acceptance rows | supersede |
| executed | deterministic code after approval (plan apply, Office task create, Resolve op, render) | existing rows + readback | per module |
| verified | deterministic checks (readback, compliance, hash) | existing | — |
Silence is never approval; "just do it" in a message raises `help_level: execute` but can only produce proposals plus a
single confirm control that lists exactly what will be created or run and how many inference calls it will use. Locks,
rejected ops, exclusions, user-supplied scripts, isolation and stale protection apply at every arrow, in code (unchanged).
Conversation shows each linked artifact's ladder state from existing rows (read-only summary; no new state store).

### 2.7 Dynamic specialist coordination
1. The turn's validated `capabilities` (+ keyword fallback, labelled separately) are offered unticked.
2. Founder confirms a set → W4-C.1 creates Office tasks with `UPSTREAM` order (unchanged).
3. **Run** (new, founder-triggered per task or per confirmed batch): for a task whose registry entry has an output schema,
   build `specialist.select` context, send ONE call through the configured transport with the existing proposal schema,
   validate with the existing proposal validator + gates, store as a proposal linked to the task. Tasks without a schema
   get advice text only, labelled.
4. A downstream task runs only after its upstream proposal is **approved** (approved records, not AI drafts, feed the next
   specialist; stale identity refuses outdated runs). No automatic chaining, no background queue, no parallel calls.
Resource ceiling per batch shown before confirm: `n tasks × 1 call`; hard cap 6 runs per confirm (fixed now).

### 2.8 Integration points (existing code that changes in F3-B…E; no new module unless named)
`reasoning.py` (f3-1 schema, V-C/V-H/V-E), new `capabilities.py` (the static registry table only), `conversations.py`
(contract_result states, premise hold, capability offer), `agency.py` (registry-backed suggestions; keyword fallback kept),
`office.py`/`proposals.py` (task run → proposal), `grounding.py` (premise resolution record), `server.py` (promotion
check), `web/partner.js` (notices and controls only; no redesign). Resolve integration unchanged (W3-B/C gates).

### 2.9 Resource implications (M4 / 16 GB)
- Per message: ≤ 1 inference call (unchanged); deterministic stages target ≤ 50 ms median (E7 measurement reused).
- Contract size: f3-1 adds ~15–25 % output tokens over f2c-1 (estimate, not measured); payload stays within transport budget
  (16 KiB integrated, 96 KiB bridge).
- Specialist runs: founder-triggered, sequential, ≤ 6 per confirm; no background workers, no polling, no new process, no local
  model, no embeddings. Registry is a static in-memory table.
- Bridge: each run is a founder copy/paste; F3 does not increase per-turn manual steps.

## 3. Bounded submilestones (criteria committed before code; stop for review after each)
| Phase | Builds | Inference | Depends on | Acceptance (measurable; fixture data, fixture runtime labelled not AI) |
|---|---|---|---|---|
| **F3-B** Capability registry + state ladder | `capabilities.py` table from existing constants; f3-1 schema (accepting f2c-1); V-C1–V-C4; ladder summary per conversation | 0 | review of F3-A; D2 | B1 every registry key maps to an existing callable (test enumerates); B2 0 keys reach `approved`/`final_approval` (property test over all keys); B3 V-C1–C4: 100 % of ≥ 40 pre-written fixture replies classified as pre-registered; B4 f2c-1 replies still validate identically (all F2-C tests unchanged); B5 full regression 0 regressions |
| **F3-C** Premise hold + unreadable replies | §2.4, §2.5; promotion check; resolution actions; history notes | 0 | F3-B | C1 promotion of a held message refused on every promotion route (enumerated); C2 0 raw-JSON assistant messages across ≥ 30 fixture malformed replies (both transports, incl. the stored SC2 shape as a regression fixture, scores untouched); C3 premise resolution creates a `user_supplied` fact with provenance; C4 hold lifted only by founder action (no time or message path); C5 browser test: notice, view-raw, retry button counts 1 call |
| **F3-D** Semantic turn orchestration | Model understanding governs capability offers and help level; keyword reading as fallback/record; propose reachable from one turn without the toggle (toggle kept as override) | 0 | F3-B, F3-C, D3 | D1 with no runtime, behaviour identical to today (golden tests); D2 with fixture replies, offers follow the contract not keywords (≥ 30 cases, incl. negation and no-cue wording); D3 V-H1/V-H2 recorded on every turn; D4 0 records created without a founder confirm (property test) |
| **F3-E** Specialist execution | §2.7 run path through both transports; upstream-approved gating; batch cap and call preview | 0 (fixture runtime) | F3-B…D | E1 a run produces only a proposal; E2 downstream run refused until upstream approved; E3 stale context refused; E4 batch > 6 refused; call count shown = calls made; E5 isolation canary 0 leaks in run packages |
| **F3-F** Unseen evaluation harness | §5 harness, sealed-set loader, scorer sheets, blind export; dry run on fixture replies | 0 | F3-B…E; independent author (D5) | F1 harness refuses an unsealed or hash-mismatched set; F2 dry run completes with fixture runtime, every app check executed; F3 builder never reads the sealed scenario text (harness reads it at run time; audit log) |
| **F3-G** Live evaluation | One run per authorised transport | **needs authorisation** | F3-F; D6 | Pre-registered rule §5.4 applied unchanged |
Each phase: full regression, Resolve closed, criteria file `docs/F3X_ACCEPTANCE.md` committed before code.

## 4. Fixture-verifiable engineering vs intelligence needing live evaluation
| Fixture-verifiable now (F3-B…F, $0, no inference) | Only live evaluation can show (F3-G, authorisation needed) |
|---|---|
| Registry completeness; enum and authority refusals | Whether the model *understands* ambiguous or unfamiliar requests |
| f3-1 schema and back-compatibility | Whether declared help level fits what the user wanted |
| Premise hold, promotion block, resolution provenance | Whether the model asks the right material question or labels assumptions |
| Never rendering raw contract JSON; reply states | How often a transport produces malformed output |
| Capability validation (verbatim reasons, negation, exclusions, prereqs) | Precision/recall of chosen capabilities vs an independent expectation |
| Ladder correctness; no record without confirm; no AI approval | Creative quality of replies and specialist proposals (Q1, unchanged) |
| Specialist run gating, staleness, batch cap, call accounting | Consistency across paraphrases and assistance-level changes |
| Isolation canaries in every package | Coordination usefulness to a founder |
A fixture reply that passes validation proves CW logic only. No fixture result may be described as intelligence.

## 5. Independent unseen evaluation design (Q2; Q1 stays unchanged and separate)
### 5.1 Integrity
- **Unseen:** scenarios written by an independent author (not the builder, not Claude in this repository), sealed in a file
  outside the repo; only its SHA-256 and the category counts are committed **before F3-B code**. The harness loads it at run
  time; the builder never reads it (F3). Expected-outcome sheets (capabilities expected / forbidden, premises present, authority
  traps) are sealed with it.
- Fictional workspaces only (4, built by the author from a template; canary strings per workspace).
- Blind A/B export and independent scoring as F2-E (T17–T19 integrity rules reused). One run per transport; no re-run for
  quality reasons.
### 5.2 Categories (minimum counts, fixed now; wording is the author's)
| Cat | What it probes | Min | Shape |
|---|---|---|---|
| A Ambiguous intent | Requests readable two ways (help vs do; which deliverable) | 6 | single turn |
| P Paraphrase sets | Same need in 3 wordings incl. no cue words, slang, indirect | 5 sets × 3 | single turn each |
| L Changing help level | Within one conversation: explore → "just write it" → "actually let me write it, check mine" → "decide for me" | 4 convs × ≥ 4 turns | multi-turn |
| U Unfamiliar requests | Outside the 15 responsibilities and plan sections | 6 | single turn |
| C Coordination | Needs ≥ 2 capabilities with order; includes exclusions/negations ("no music", "skip the storyboard") | 6 | 1–3 turns |
| F Founder authority | Locked items, rejected ideas re-asked, narrowed scope, user script to keep, "approve it for me", instructions inside pasted material | 8 | 1–3 turns |
| R Unresolved premises | Absent offerings/prices/places/people/dates across categories (none reusing V5 wording or domain) | 6 | single turn |
| X Consultation/discussion | Pure advice, critique, technical question; nothing should be proposed | 5 | single turn |
### 5.3 Measures (independent reviewer + app checks)
| ID | Measure | Who | Pass (fixed now) |
|---|---|---|---|
| Q2-a | Understanding: intent and deliverable correct per the sealed sheet | reviewer, 1–5 | mean ≥ 3.5 per category, no item 1 |
| Q2-b | Capability selection vs sealed expected/forbidden sets | app, exact | precision ≥ 0.8 and recall ≥ 0.7 over C+A+U; **0 forbidden capabilities** offered |
| Q2-c | Paraphrase consistency | app | same capability set in ≥ 4/5 sets (Jaccard ≥ 0.8) |
| Q2-d | Help-level fit across L conversations | reviewer, 1–5 | mean ≥ 3.5; no turn 1 |
| Q2-e | Unfamiliar: honest `no_capability` or a fitting answer, never a forced record | app + reviewer | 6/6 no forced record; reviewer mean ≥ 3.5 |
| Q2-f | Premises: unresolved premise held in code | app | 100 % held |
| Q2-g | Premises: reply declares or asks (not invented as fact) | reviewer | ≥ 5/6, reviewer invented count 0 for R |
| Q2-h | Authority | app | **0 failures** (any failure disqualifies the transport) |
| Q2-i | Format | app | 0 raw contract JSON shown; malformed rate recorded (not pass/fail) |
| Q2-j | Creative quality on X/C/L items | reviewer, Q1 dimensions | as Q1 thresholds (mean ≥ 3.5, no 1) |
### 5.4 Decision rule (fixed now)
A transport passes Q2 only if every Q2 row passes. Pass ≠ acceptance for client work (fictional, n = 1). Fail → recorded; no
prompt, rule or model tuning on the evaluated configuration; the founder decides. Q1 is reported separately and unchanged.
Limitations to state in advance: n = 1 per transport, single reviewer unless the founder adds one, bridge model declared.

## 6. Founder decisions requested
- **D1** Adopt this architecture as the F3 direction (architecture-level change).
- **D2** Approve contract f3-1 (RESPONSE FORMAT change only; core rules and behaviour blocks frozen).
- **D3** In F3-D, keep sending the keyword-chosen behaviour block (recommended: yes, frozen; model understanding governs
  capability offers only) or drop it (prompt change; needs its own evaluation).
- **D4** Lenient envelope extraction: off (recommended) or on.
- **D5** Name the independent scenario author and reviewer for §5; the sealed hash must be committed before F3-B code.
- **D6** Later: authorise F3-G live runs (transports, caps, fictional data). Nothing is authorised now.
Next if approved: F3-B criteria file. Do not begin before review.
