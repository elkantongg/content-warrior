# Docs map
Left out: this map itself and `docs/archive/`.

| File | Holds |
|------|-------|
| `docs/PROGRESS.md` | **Active** milestone, scope, decisions, blockers, next task. The authoritative status. |
| `docs/office/TALK.md` | Permanent conversations with the agents, the boardroom, and how an approved assignment reaches the queue. |
| `docs/office/RECORDS.md` | Public addresses of the office's records, for ChatGPT or any reader without a login. |
| `docs/VIDEO_REQUIREMENTS.md` | **Authoritative** founder product requirements (D1–D8 adaptive delegation, P1–P14), video workflow requirements and the Resolve/CW source-of-truth contract. |
| `docs/CAPABILITIES.md` | Capability registry: what is verified, how, maturity, limits. |
| `docs/WORKSPACE_PROPOSAL.md` | Workspace plan: W1a–W1e and W1.5 built; proposed W2–W4 roadmap (§7). |
| `docs/W1A_ACCEPTANCE.md` | W1a criteria (fixed before build) and results. App run/test: `README.md`. |
| `docs/W1B/C/D/E_ACCEPTANCE.md`, `docs/W1_5_ACCEPTANCE.md`, `docs/W1F_ACCEPTANCE.md`, `docs/W1F_B_ACCEPTANCE.md`, `docs/W1F_C_ACCEPTANCE.md`, `docs/W1F_D_ACCEPTANCE.md`, `docs/W1F_E_ACCEPTANCE.md`, `docs/W2A/W2B/W3A/W3B/W3C/W4A/W4B/W4C_ACCEPTANCE.md`, `docs/F3B_ACCEPTANCE.md`, `docs/F3C_ACCEPTANCE.md`, `docs/F3C1_ACCEPTANCE.md`, `docs/F3D_ACCEPTANCE.md`, `docs/F3D1_ACCEPTANCE.md`, `docs/F3E_ACCEPTANCE.md`, `docs/F3E1_ACCEPTANCE.md`, `docs/F3F_ACCEPTANCE.md`, `docs/F3F1_ACCEPTANCE.md` | W1b–W1e, W1.5, W1f(-A…E), W2-A, W2-B, W3-A, W3-B, W3-C, W4-A, W4-B, W4-C(.1) F3-B (capability registry, f3-1, V-C1–V-C4, ladder) and F3-C (premise holds, reply states, retry), F3-C.1 (premise provenance), F3-D (semantic orchestration), F3-D.1 (restriction integrity), F3-E (specialist execution), F3-E.1 (execution integrity), F3-F (unseen evaluation harness; founder run instructions), F3-F.1 (bridge scope, H11 audit, export verification) criteria (fixed before build) and results. W3A also holds the Resolve operation inventory and integration design; W3B the Editing Studio results (accepted); W3C targeted editing assistance results and its live plan. |
| `docs/F3H1_ACCEPTANCE.md`, `docs/F3H11_ACCEPTANCE.md`, `docs/F3H2A_ACCEPTANCE.md`, `docs/F3H2A1_ACCEPTANCE.md`, `docs/F3H2B_ACCEPTANCE.md`, `docs/F3H_ARCHITECTURE.md`, `docs/F3H_RUNTIME_OPTIONS.md`, `docs/F3H_LOCAL_RUNTIME_FEASIBILITY.md` | F3-H.1 automated evaluation runner (`autoeval/`; criteria J0–J14, rules M1–M14, results), F3-H.1.1 integrity closeout (K0–K12, N1–N16, results), F3-H.2A local smoke test and baseline (B0–B12, PF1–PF4, protocol BP1–BP13, results, reviewer instructions), F3-H.2A.1 resource-efficient feasibility (C0–C12, corrections A1–A7, readiness RG1–RG5, pilots U/S, screen S1–S5), F3-H.2B alternative model screening (D0–D8, `qwen3-vl:4b-instruct` pilot, S5 decision on pilots U/S), runtime options note, architecture, founder setup, limitations and risk register, local M4/16 GB model feasibility. |
| `docs/F3I_ACCEPTANCE.md`, `docs/F3I_ARCHITECTURE.md` | F3-I runtime independence and grounding integrity: rules E1–E10 and T1–T6, criteria I0–I17 (before code), results; runtime audit, eligibility policy, grounding design and its limits. |
| `docs/F4A_ACCEPTANCE.md`, `docs/F4B_PROTOCOL.md` | F4-A footage inspection, gap report and plan-to-timeline check: media audit, rules N1–N20, criteria A0–A20 (before code), results. F4-B real-footage protocol with Amendment 1 (not approved, not run). |
| `docs/F4B1_RESULTS.md` | F4-B.1 live run up to the render boundary: step results (failed at S1), R3 metadata investigation, six findings to resolve before F4-B.2. |
| `docs/F4B1R_ACCEPTANCE.md` | F4-B.1R offline remediation: audit, rules RS/TI/FI/SC, criteria C0–C13 (before code), results, limits, founder actions. |
| `docs/F4B1R1_ACCEPTANCE.md` | F4-B.1R.1 review closeout: findings reproduced, rules RG/OB/BD/SL/LD/MT, criteria V0–V12 (before code), results, limits. Next live driver: `experiments/015-live-validation/`. |
| `docs/F4B1R1_REGRESSION.md` | The one approved offline regression: plan fixed beforehand, start attempts, result, residual concern. Monitor: `tests/run_regression.py`. |
| `docs/F4B_AUDIO_PROTOCOL.md` | S5 timeline sound diagnostic: Stage A and conditional Stage B, readings fixed beforehand (not approved, not run). |
| `docs/F4B0_ACCEPTANCE.md` | F4-B.0 real-footage preflight: inspection rules P1–P8, safety corrections K1–K9, criteria B0–B9 (before code), clip measurements, selection, results. |
| `docs/F4C_ARCHITECTURE.md` | F4-C moodboards, approved with amendments (§12; C.1–C.3 built, C.4–C.5 not): image and data-model audit, capability and interaction design, records, versions, authority, gates, sequence C.1–C.5, proposed criteria M1–M27, founder decisions. |
| `docs/F4C1_ACCEPTANCE.md` | F4-C.1 image foundation and moodboard records: scope, budgets, criteria M1–M11 and S1–S16 (before code), results, changed tests, limits. |
| `docs/F4C1R_ACCEPTANCE.md` | F4-C.1R review closeout: findings reproduced, criteria R1–R9 (before reproduction), results, deciding moments for releasing bytes, limits. |
| `docs/F4C2_ACCEPTANCE.md` | F4-C.2 interactive moodboards: scope, rules L1–L9, budgets, criteria M12–M18 and U1–U15 (before code), results, carried C.1R limits. |
| `docs/F4C3_ACCEPTANCE.md` | F4-C.3 connected moodboards: scope, rules N1–N9, budgets, closeout X1–X6, criteria M19–M27 and Y1–Y13 (before code), results. |
| `docs/F4C_FINAL_ACCEPTANCE.md` | F4-C consolidated acceptance: linked revision authority, bounded test runners, cases A/T/P (before code), first regression (failed), closeout O1–O9 (process ownership), second regression (passed), limits. Demo: `experiments/016-moodboard-demo/`. |
| `docs/F4D1R_ACCEPTANCE.md` | F4-D.1R review closeout: findings, structural measurement method, criteria R1–R17 (before corrections), results. |
| `docs/F4D4_ACCEPTANCE.md` | F4-D.4 consolidated acceptance: verification matrix, criteria R/U/I/X/B/M/G (before code), schema v28 justification, full-regression plan (separate gate), results. |
| `docs/F4D3R_ACCEPTANCE.md` | F4-D.3R closeout: findings F1–F5, editing grants, bounded reference history, pinned-context manifest and budget, historical pinning, editor races; criteria G/H/K/N/Q/T (before code), results. |
| `docs/F4D3_ACCEPTANCE.md` | F4-D.3 inline conversational editing and pinned references: audit, rules (scopes, made_in, record_refs, context boundary, receipts), schema v26, criteria V13–V18, E, S1–S25, P4 (before code), results, limits. |
| `docs/F4D2R_ACCEPTANCE.md` | F4-D.2R review closeout: reproductions R1–R5, corrected semantics, criteria O/U/C/B/M/A (before corrections), amendment 1, results, limits. |
| `docs/F4D2_ACCEPTANCE.md` | F4-D.2 restore of plans and directions: audit, interface, semantics, criteria V6–V13, V17–V18, E1–E18, S1–S11, P3, F1–F5 (before code), results, limits. |
| `docs/F4D1_ACCEPTANCE.md` | F4-D.1 unified version browser: scope, routes, criteria V1–V5, V13, V18, P1–P2, D1–D8 (before code), results. |
| `docs/F4D_ARCHITECTURE.md` | F4-D unified version management and conversational editing: audit of artifacts and revisions, gaps G1–G9, version read model, compare, restore, impact, inline editors, edge cases E1–E18, phases D.1–D.4, proposed criteria V1–V18 and P1–P2, founder decisions F1–F2; §12 binding amendments and decisions (session 75). |
| `docs/V23_MIGRATION.md` | Backup, migration and restoration v22 → v24 (rehearsed on synthetic data; founder data needs separate approval). |
| `docs/F4_READINESS.md` | F4 readiness assessment: what works, what is missing or blocked, dependencies, proposed sequence. Proposal only. |
| `docs/F2A_ARCHITECTURE.md` | F2-A creative intelligence architecture proposal: Q1 root-cause code audit, approaches, plan F2-B–E, criteria E1–E8, runtime/cost/data, founder decisions. |
| `docs/F2B_ACCEPTANCE.md` | F2-B grounding foundation: fixed rules R1–R8 and criteria G1–G11 (before code), results. Evaluation evidence `evidence/f2b/`. |
| `docs/F2C_ACCEPTANCE.md` | F2-C structured reasoning contract (f2c-1) and conversational bridge: fixed rules K1–K11, criteria H1–H13 (before code), results. Evidence `evidence/f2c/`. |
| `docs/F2D_ACCEPTANCE.md` | F2-D context-aware specialist packages and editing context: fixed rules Y1–Y11 (responsibility profiles, staleness, F2-C review corrections), criteria Z1–Z14 (before code), results. Evidence `evidence/f2d/`. |
| `docs/F3A_ARCHITECTURE.md` | F3-A intelligent creative workforce architecture: audit L1–L8, capability registry, contract f3-1, premise hold, malformed-output states, state ladder, F3-B–G plan, Q2 unseen evaluation design, founder decisions. |
| `docs/Q2_AUTHOR_SPEC.md` | Author-facing Q2 hidden-set specification (frozen keys, schemas, counts, rules); validator `tests/q2_validate.py`. |
| `docs/FUNCTIONAL_GAP_AUDIT.md` | Current capability status against the authoritative requirements: verified / partial / missing / blocked. |
| `docs/RUNTIME_CONTRACT.md` | Minimum future AI runtime contract and the recommended runtime decision. |
| `docs/SPECIFICATION.md` | Founding spec v10.0 + v10.1 + v10.2 product vision amendment, verbatim. Reference only. |
| `docs/AGENT_HANDOVER.md` | Retired 2026-12-22: nothing in it is an instruction; points to the archived full record and to current work and rules. |
| `docs/BRAND_ROWS_ACCEPTANCE.md` | Half-filled brand rows are never dropped silently (#193): criteria R1–R7, results, known limits. |
| `docs/BRIEF_REVISION_ACCEPTANCE.md` | Brief revision continuity: criteria before code, static source record, then corrections, runs, QA failure and fix under #161. |
| `docs/BRIEF_SAVED_LINE_ACCEPTANCE.md` | Brief saved-versions line never falls behind the page (#186): criteria SL1–SL4, results, limits. |
| `docs/BRIEF_SAVED_WORDS_ACCEPTANCE.md` | Brief form's words about saved versions (#184): criteria SW1–SW6, results, limit. |
| `docs/COMPOSER_RESEND_ACCEPTANCE.md` | Sending the same words again after a lost answer (#180): defect, repair, criteria R1–R6, limits. |
| `docs/CONVERSATION_COMPOSER_ACCEPTANCE.md` | Conversation composer continuity: criteria CC1 onward, amendment 1, port to `main` under #162 with results and limits. |
| `docs/F2D1_ACCEPTANCE.md` | F2-D.1 context priority closeout: rules V1–V8, criteria X1–X12 (before code), amendment A1, results, limitations. |
| `docs/F2E_EVALUATION_PLAN.md` | F2-E live evaluation plan: fixed scenarios, two transports, scoring, decision rule, and session 46 results (both fail Q1). |
| `docs/F2E_HARNESS_ACCEPTANCE.md` | F2-E evaluation harness: integrated, bridge and blind-export criteria (before code), fixture results, integrity amendment. |
| `docs/F2E_READINESS.md` | F2-E readiness before the live run: Groq facts, path coverage, payload measurements, caps, bridge steps, founder decisions, limitations. |
| `docs/MANUAL_BRIDGE_CONTINUITY_ACCEPTANCE.md` | Manual bridge continuity (#154): server contract, criteria MB1–MB14, amendment, port results, QA correction, limits. |
| `docs/PARALLEL_PACKAGE_FRESHNESS.md` | Fresh work-package view: criteria, a correction round, and issue #155's first execution, results and limits. |
| `docs/PARALLEL_PROJECT_EDIT_GUARD.md` | Project editing without silent loss of typed changes (#156): criteria, dropped draft behaviour, what was run, limits. |
| `docs/PARALLEL_STORAGE_ACCOUNTING.md` | Storage page accounting: audit, criteria, correction, issue #146 carry-over to `main`, run results, known limits. |
| `docs/backlog/INVENTORY.md` | Draft pull request backlog of 2026-12-22: heads to review, shared product files, known points, audit by reading. |
| `docs/backlog/NON_PRODUCT.md` | Reading audit of pull requests 1, 3, 5, 54 and 60 (audits and test tools), with recommendations (#147). |
| `docs/backlog/OFFICE_A4_DESIGN.md` | Design, measured delays, test cases, trial draft (`office_a4_trial/`) and proof of parallel work for office assignment 4 (#199). |
| `docs/backlog/OFFICE_ASSIGNMENTS_4_7.md` | Ready task texts for office assignments 4 to 7 (#199), gaps found on the page, permissions needed. |
| `docs/backlog/OFFICE_ASSIGNMENTS_8_10.md` | Proposed task texts for office assignments 8 to 10 (#199): repair after ECHO's fails, second drill, final evidence. |
| `docs/backlog/office_a8_trial/` | NEO's trial for assignment 8 (#227): defects reproduced, draft repair, design. |
| `docs/backlog/office_230_trial/` | NEO's trial for #230: draft repair on `68f3fd5`, bytes, tests, risks. |
| `docs/backlog/office_last_trial/` | NEO's trial for the last page repair: draft on `8f71d0e`, tests, how to check. A draft, not a verdict. |
| `docs/backlog/OFFICE_BRIEFING_2026-12-30.md` | Founder's briefing of 30 December 2026: results, exact commits, lag, open criteria, founder's checks. |
| `docs/backlog/office_night_2026-12-30/` | The night's independent reviews for #199: acceptance matrix (ECHO), recovery and concurrency (ORION), page (LUNA), operations (PULSE), cost and privacy (GHOST). |
| `docs/backlog/OFFICE_HANDOVER.md` | ACE's handover to the founder of 28 December 2026: state, proof, founder's steps, estimate. |
| `docs/backlog/ORDER.md` | Reconciliation order for the product heads (#148): order by step, overlaps, name clashes, dependencies, limits. |
| `docs/backlog/PRODUCT.md` | Product backlog kept by ACE: ordered items, deferred rows, what waits for the founder, parallel-work assessment. |
| `docs/backlog/PR_138.md` | Reading audit of pull request 138 (moodboard portfolio): user gain, requirement, defects, authored tests, recommendation. |
| `docs/backlog/PR_44_45.md` | Comparison of pull requests 44 and 45 (storage accounting correction), by reading; recommends keeping 44. |
| `docs/backlog/PR_7.md` | Read-only audit of pull request 7 (fresh work-package view): gain, defects, tests, recommendation to correct (#142). |
| `docs/backlog/RELEASE_163_166.md` | Release preparation for held tasks #163 to #166 (#209): state, rules, order, per-task facts, unknowns. |
| `docs/office/ACCEPTANCE.md` | Operational acceptance of the office: founder's criteria, order of work, final completion, approved office, evidence. |
| `docs/office/CHARTER.md` | Development office charter: the two separate organisations, team, flow, limits, approved streams, merging, stopping. |
| `docs/office/CONTEXT.md` | Short project context for agents: who builds what, product, office and status, backlog, tests. |
| `docs/office/DESIGN.md` | Look and behaviour of the office page (`office/board` only, never the product). |
| `docs/office/FOUNDER.md` | Index of what the founder wants: vision, requirements, preferences, constraints, standing decisions, with their sources. |
| `docs/office/GUARD_PROPOSAL.md` | Proposal of 2026-12-25 for office maintenance in the cloud through the cloud guard; it says it waits for the founder. |
| `docs/office/PILOT.md` | Office pilot of 2026-12-22 and later records: criteria, results, cloud test baseline, notices, dashboard and activity record. |
| `experiments/NNN-*/README.md` | Per-experiment hypothesis, criteria (set before the run), results. |

Add a doc only when it holds facts that live nowhere else.
