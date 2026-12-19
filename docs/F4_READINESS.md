# F4 functional readiness (F3-I, session 63)

For the architectural review. Written before F4 started. Purpose: show what can progress while no AI runtime is qualified.
Sources: `docs/VIDEO_REQUIREMENTS.md` (P1–P14, D1–D8, CP1–CP10), `docs/FUNCTIONAL_GAP_AUDIT.md` and the acceptance documents.
"Works" means verified on fictional or synthetic data unless marked live.

**Session 64:** F4-A is approved and built (`docs/F4A_ACCEPTANCE.md`). The F4-B protocol is written, not approved (`docs/F4B_PROTOCOL.md`).
**Session 67:** F4-C has a full architecture proposal (`docs/F4C_ARCHITECTURE.md`), under review, not built.
The other steps are still proposals. The tables below describe the state before F4-A.

## Summary
- **Status at session 84 (F4-D.4 closeout):** F4-C and F4-D (D.1–D.4) built and verified offline on synthetic data by targeted runs (D.4: 384/384
  latest per file; amendment 2 focused runs 62/62, session 85); the full regression (1,006 + 66 tests) ran once at `c751c2b` (session 86): 1,071/1,072, one static-rule failure (`test_w1a` A10, D.4 `setTimeout`), corrected in amendment 3 (targeted 60/60; no second full regression). **F4-B.1 remains FAILED** (`docs/F4B1_RESULTS.md`); S1, S5, live validation and AI qualification stay open. F4-E not started.
- About half of the remaining product work does **not** depend on a model. It depends on building it, or on real material.
- The two largest gaps are different in kind: creative judgement (blocked by qualification) and **proof on real footage** (blocked only
  by the founder supplying files).
- Recommended first F4 step: the real-footage path and moodboards, not another runtime.

## 1. What works today
| Area | Works | Limits |
|---|---|---|
| Workspaces, brand knowledge, facts, decisions | Isolated, versioned | One user |
| Conversation | Workspace and project conversations, authority states, premise holds, offers, both transports | No qualified model answers |
| Planning | Treatment, script, storyboard, shot list, schedule; versions; export; item locks | Founder-written, or proposals from the bridge |
| Reference analysis | Shots, pacing, colour, audio measured with timestamps | No meaning; synthetic clips only |
| Consultation | Typography, colour, composition, rhythm, beside measured evidence | No AI suggestions |
| Production office | Responsibilities, tasks, dependencies, handoffs, review | Coordination only |
| Specialists | Founder-confirmed runs, sequential, proposals or labelled advice | Test fixture and pasted text only |
| Editing | Read the Resolve timeline, place and remove clips, disclosed item replacements; trim, move and split are done in Resolve and read back; conflict detection; manual edits kept (live, synthetic media) | One click per Resolve session; some properties not readable |
| Production | Footage linked to shots, assembly, render, compliance, review, acceptance, local download (live once, synthetic media) | Never run on real footage |

## 2. What is missing or partial
| Gap | Requirement | State | Blocked by |
|---|---|---|---|
| Moodboards | P7 | Missing | Nothing |
| Version browser across plans, proposals, renders | P11 | Missing (the history is stored) | Nothing |
| Inline editing tools in the conversation beyond plan sections | CP8, D3 | Partial | Nothing |
| Footage inspection (duration, frame rate, orientation, audio, usable range) for linked clips | P8, video 1–2 | Partial: links are declarations | Nothing to build it; real files to prove it |
| Real footage to editable output | P8, video 1–2 | Never tested | **Founder footage** |
| Visual sources labelled as illustrative or AI-made | D4 | Partial | Labels: nothing. AI images: a runtime decision |
| Deterministic checks of a cut against the plan (length, missing shots, order) | D6, P8 | Partial | Nothing |
| Reference analysis on real references | P5 | Untested | Founder references |
| Delivery to phone | P12 | Missing | Founder decision (a transfer outside this computer) |
| Content Warrior editing surface over Resolve | P9, D7 | Partial (item-level actions) | Design review |
| Notion | P14 | Not assessed | Founder interest |
| Marketing office | Spec §9 | Not built | Scope decision |
| Creative drafting, direction and critique | P4, P6, P7 | Bridge only | **Intelligence qualification** |
| Meaning of references and footage | P5, P8 | Missing | **Intelligence qualification**, and image input |
| Partner that understands and routes work itself | P1, P3, D5 | Partial | **Intelligence qualification** |
| Edits requested in conversation | P10, D7 | Bridge only | **Intelligence qualification** |
| AI first cut | P8 | Missing | **Intelligence qualification**, and real footage |

## 3. What can be built and tested without choosing a model
Each has exact expected results, so it can be verified offline:
1. Footage inspection and a gap report (which shots have no usable clip). The tools already exist (`ffprobe`, experiment 005).
2. Plan-to-timeline checks: planned and actual length, missing, extra or reordered shots.
3. Moodboards made of founder uploads, reference stills and colours, each with its source label and version.
4. A version browser with compare and restore-as-new-draft.
5. Inline record editors in the conversation, writing the same records as the pages.
6. Broader editing operations through the Resolve bridge, with the same conflict rules.
7. Specialist handoff quality: complete packages, missing inputs, history. This is independent of who does the work.

Still needs a qualified model: whether a script, a shot list, a cut or a critique is **good**.

## 4. Dependencies
```
brand + facts ──► brief/direction ──► plan (script · storyboard · shots · schedule) ──► footage links ──► assembly ──► Resolve timeline
                        ▲                         ▲              │                          ▲               │              │
                    moodboard (new)          proposals (AI       └─ plan-to-timeline        └ footage       │      manual and targeted edits
                        ▲                    or bridge)             checks (new) ◄──────────── inspection ──┘              │
                 references + stills                                                         (new)            render ─► review ─► delivery
```
- **Planning to production:** the shot list is the join. A shot needs an id, duration and orientation that footage can be checked against.
- **Production to editing:** Resolve holds the only timeline. Content Warrior stores revisions and evidence, never a copy to replay.
- **Specialists to everything:** a specialist reads an approved upstream record and returns a proposal. Better records help any model
  later, so work on records is not wasted.
- **Conversation to everything:** the same records. No step requires an earlier one (D1).

## 5. Recommended sequence (for review)
| Step | Content | Needs | Model |
|---|---|---|---|
| **F4-A** | Footage inspection, gap report, plan-to-timeline checks | Approval; 3–5 real clips to prove it (synthetic clips to build it) | No |
| **F4-B** | Real-footage run: ingest → assemble → manual edits → targeted revision → render → review | Founder clips and one Resolve session | No |
| **F4-C** | Moodboards with labelled sources; linked to direction and shots | Approval | No |
| **F4-D** | Version browser and inline conversation editors — built D.1–D.4, verified offline on synthetic data (session 84 closeout); full regression 1,071/1,072 (s86, one failure) | Approval | No |
| **F4-E** | Editing surface over Resolve | Design review after F4-B shows what is slow in practice | No |
| **F4-F** | Creative intelligence: drafting, critique, AI first cut | A qualified runtime, data terms, probably f3-2 | **Yes** |

Why this order: F4-A and F4-B test the riskiest untested assumption, that the pipeline survives real phone and camera files. They also
produce the material any later AI editing evaluation needs. F4-F can start at any time a runtime qualifies, because nothing before it
assumes a model.

**What would change this:** if the founder needs help with creative drafting sooner than production, the question becomes which paid
runtime to evaluate and with what budget, not what to build.

## 6. Questions for the review
1. Can the founder supply 3–5 real clips (mixed phone and camera) that may be used for testing?
2. Is phone delivery wanted in F4? It means moving files off this computer.
3. Should the bridge stay the only route for creative drafting through F4-A to F4-E?
