# Functional gap audit (session 40, after W4-C.1; baseline for the next milestone decision)

Against the authoritative requirements in `docs/VIDEO_REQUIREMENTS.md` (P1–P14, D1–D8, CP1–CP10, video workflow 1–9), which
map to the founding spec (`docs/SPECIFICATION.md`). Status reflects verified evidence only, per the milestone acceptance docs.
**Verified** = passes its criteria in its stated scope (fixture data unless marked live). **Partial** = some intended capability
verified, a material part not. **Missing** = not built. **Blocked** = needs a founder decision, input or authorised runtime.
Most “partial” rows share one cause: no creative reasoning passes Q1 (`docs/W1F_D_ACCEPTANCE.md`, `RUNTIME_CONTRACT.md` §11.4).
The P-table status column in `VIDEO_REQUIREMENTS.md` predates W2–W4; this audit supersedes it as the current reading.

## Product requirements (P1–P14)
| ID | Requirement | Status | Verified | Gap |
|----|-------------|--------|----------|-----|
| P1 | Brand-aware conversational partner that coordinates the workforce | Partial / Blocked | Real replies via Groq (W1f-B–D, live); scoped context; manual bridge | Q1 fails; the partner does not route or coordinate work (W4-C routing is fixed rules + founder choice) |
| P2 | Persistent, isolated brand knowledge | Verified | W1a, W1.5 server-enforced workspace isolation | Fixture data only |
| P3 | Specialist collaboration coordinated by the primary AI | Partial / Blocked | Delegations, tasks, handoffs, work packages, review (W2-A/B); work requests (W4-C/C.1) | No specialist performs work; AI coordination needs the runtime (Q1) |
| P4 | Project recommendations; selectable deliverables | Partial | Deliverable selection (W1d); separate landscape/vertical (W4-B) | AI recommendations blocked (Q1) |
| P5 | Reference analysis with timestamped evidence | Partial / Blocked | Deterministic measurement (exp 005, W1b) | Semantic analysis blocked (Q1); real references not supplied (founder blocker 2) |
| P6 | Interactive visual consultation | Partial | Measured evidence, live stills (W1c) | AI interpretation blocked; examples from real footage untested |
| P7 | Pre-production documents | Partial | Founder-written treatment, script, storyboard, shot list, schedule; versioned, exportable (W1d); reviewable proposals (W1f) | AI drafting quality unproven (Q1); **moodboards missing** |
| P8 | Autonomous editing into an editable first cut | Partial | Deterministic assembly into a Resolve timeline (W4-B, live once, synthetic media) | AI editing missing; real footage untested |
| P9 | Direct manipulation of timeline/canvas | Partial | Resolve GUI edits read back and preserved (W3-B, live) | CW-native manipulation surface missing (deferred by decision) |
| P10 | Conversational revisions preserving manual edits | Partial | Targeted programmatic revisions with conflict detection (W3-B/C, live) | Conversational AI revision blocked (Q1) |
| P11 | Version history, non-destructive editing | Partial | Immutable records and revision hashes; F4-D.1–D.4 (synthetic data, offline): version browser and comparison for plans, directions, boards and brands; selective restore of plans and directions with impact preview and receipts; pinned conversation references; inline conversational editing with grants and save receipts; approval previews with dependency impact (`docs/F4D4_ACCEPTANCE.md` §G) | Brand restore (F1, not built); not live-verified on founder data; no merge of concurrent edits; board saves have no receipts |
| P12 | Full HD downloads to computer and phone | Partial | 1920×1080/1080×1920 render, compliance, local download with sha256 (W4-B, live once) | Phone delivery missing |
| P13 | Virtual office showing genuine state | Verified (fixtures) | Office, state of play, Agency view (W2-A/B, W4-A, W4-C/C.1) | Fixture data; W4-C/C.1 accepted (session 41) |
| P14 | Optional Notion integration | Missing | — | Not assessed (optional) |

## Adaptive delegation (D1–D8)
| ID | Status | Verified | Gap |
|----|--------|----------|-----|
| D1 Adaptive entry, no wizard | Partial | Stages enterable, skippable (incl. W4-C.1 skip upstream); no user level | Working out goal and state per request needs AI |
| D2 Decision authority in code | Verified | Provenance/state, locks, rejected ops, narrow-scope refusal (W1f-A/D, W2, W3-B) | — |
| D3 Conversation-first, one record | Partial | Conversation and pages edit the same records; routing from a message (W4-C) | Partner quality (Q1); few inline tools |
| D4 Visual consultation with labelled sources | Partial | Measured and user-supplied sources labelled (W1c) | Illustrative examples and AI proposals limited |
| D5 Adaptive specialists | Partial / Blocked | Founder-confirmed fixed-rule routing, scope per task (W4-C.1) | The partner choosing responsibilities itself needs AI |
| D6 Verified production | Partial | Playable output + editable project + compliance (W4-B, live once, synthetic) | Real footage; requirement checks beyond format |
| D7 Direct manipulation then AI revision | Partial | Manual edits preserved under programmatic revision (W3-B/C) | AI revision blocked |
| D8 Founder's final approval | Verified | Separate render/review/accept/delivery states; final approval never routed (W4-B, W4-C) | Phone delivery (P12) |

## Creative Partner (CP1–CP10)
Verified: CP1 (start without artifacts), CP2 (two scopes), CP3 (no unnecessary artifacts; W4-C C3), CP6 (authority states),
CP7 (user material preserved), CP9 (scoped memory), CP10 (runtime gate). **Partial:** CP4 (modes exist; quality fails Q1),
CP5 (material questions only; SA scores fail Q1), CP8 (one record; since F4-D.3 the draft plan and direction are also edited inline in project conversations, whole or scoped, with pinned versions (`docs/F4D3_ACCEPTANCE.md`); not in workspace conversations; no typography or colour
previews).

## Video workflow (1–9)
Verified: 3 originals never modified, 4 pipeline (live, synthetic), 5 manual edits survive (live), 6 both Full HD outputs with
fit/reframe declared, 7 verified deliverables only, 8 honest labelling, 9 project isolation. **Partial:** 1 real footage →
editable output (synthetic only). **Blocked:** 2 heterogeneous real footage (exp 004 rerun needs founder footage, blocker 3).

## F4-D consolidated reading (session 83, F4-D.4 G1–G3)
| Class | Items |
|---|---|
| Implemented and verified offline (synthetic data) | Version browser and compare (D.1/D.1R); plan and direction restore with preview, impact, fingerprint and receipts (D.2/D.2R); pinned references, inline editing, grants, bounded history (D.3/D.3R); inline save receipts and approval impact previews (D.4); the connected X1–X20 workflow in one browser session; migration v22/v24/v26/v27 → v28 rehearsal |
| Implemented, not live-verified | All of the above on the founder's real workspace (stays v22; migration not authorised); browsers other than Chrome |
| Outstanding gaps | Brand restore (F1); board saves without receipts (honest "outcome unknown" only); concurrent-edit merging; two editors of one kind per conversation; inline editing in workspace conversations |
| Runtime-dependent | Any AI use of pinned records or approval impact (no model reads them; contract change needs founder approval); conversational AI revision (Q1) |
| Founder decisions | Review of the amendment 3 correction (A10 fixed, targeted 60/60) and the Q12 evidence loss; whether to commit the binary patch; worktree removal; any second full regression; real migration; F4-E start |
| Future UI/UX | Presentation of previews, histories and receipts (functionality before aesthetics) |

**Judgement (G3):** the accepted F4-D requirements hold as a connected system on synthetic data, offline, in Chrome: one workflow crosses direction,
plan, board, conversation references, inline editing, the plan page, history, comparison, selective restore, approval and workspace isolation without
a mock (`evidence/f4d4/x_flow.json`). The full regression ran once (s86): 1,071/1,072, one failure and not live verification. **F4-B.1 remains FAILED**;
footage compatibility, audio reliability, render cancellation, live Resolve and production AI qualification are not claimed.

## What blocks the most
1. **Creative reasoning (Q1 unpassed)** blocks or limits P1, P3–P8, P10, D1, D3, D5, D7, CP4, CP5. Founder decision
   (session 23): manual bridge for quality-critical work, Groq for routine. A genuine AI reasoning milestone is the largest
   functional gap; it needs an authorised runtime and data terms.
2. **Real material:** references (P5), footage (P8, video 1–2).
3. **Missing builds not blocked by AI:** moodboards (P7), version restore (P11, D.2), phone delivery (P12), Notion (P14, optional).

Not implemented here: this audit proposes no milestone. The founder chooses the next one.

**Session 41:** creative reasoning chosen as the next gap; architecture proposal and Q1 root-cause audit in
`docs/F2A_ARCHITECTURE.md` (design only; statuses above unchanged).

**Session 42 (F2-B):** workspace facts with provenance, a fact ledger, premise check and a fixed-rule reply grounding check are
built (fixtures). The free-text check misses most lower-case invented specifics (E1 failed); statuses above unchanged.

**Session 44 (F2-D):** specialist work packages and editing-assistance requests now carry the records each responsibility relies
on (facts by category, not-known list, rejected changes, locks, constraints, quoted founder material, measured references,
authorship marks), with stale refusal when those records change (fixtures). P3/D5 stay Partial / Blocked: no specialist performs
work and no reasoning passes Q1.
**Session 45 (F2-D.1):** oversized projects keep relevant facts, rejected changes, decisions and plan items together down to
floors; authority, locks, exclusions, founder instructions and in-scope material are never cut; essential overflow is refused
with an explanation (fixtures). Ref bookkeeping is internal, not AI-facing. Status unchanged.
**Session 64 (F4-A):** P8 and video requirements 1–2: linked footage can now be inspected technically, a gap report joins it with the
plan, and D6 gains plan-to-timeline checks (synthetic media, FAKE Resolve). P8, D6 and video 1 stay Partial and video 2 stays
Blocked until the real-footage run (`docs/F4B_PROTOCOL.md`).
**Session 47 (F3-A):** runtime decision recorded (`RUNTIME_CONTRACT.md` §13); F3 architecture proposed in
`docs/F3A_ARCHITECTURE.md` (design only; statuses above unchanged).
