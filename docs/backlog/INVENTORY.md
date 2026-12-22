# Draft PR backlog, 2026-12-22

Made from git, not from the PR descriptions. "Contained in" means every commit of the older PR is in the newer branch (`git merge-base --is-ancestor`), so the
older PR holds nothing the newer one lacks in its history. Nothing has been closed, merged or accepted.

67 drafts: 30 contained in a later one, 37 heads to review.

## Heads to review

| PR | Subject | Contains | Commit | + lines | Files (without PROGRESS and handover) |
|---|---|---|---|---|---|
| 1 | CW-STATIC-CLOSEOUT-01: static remediation design and Linux coverage ma | – | `0dbfb8feb8` | 1359 | `cloudreg/check_cloudreg.py`, `cloudreg/linux_resources.py`, `cloudreg/linux_supervise.py`, `cloudreg/run_linux.py`, `docs/CLOUD_SUPPLEMENT_ACCEPTANCE.md`, `evidence/cloud_supplement/run0_no_time_binary.txt`, `evidence/cloud_supplement/run1_unit.txt`, `evidence/cloud_supplement/run2_supervised_a.txt`, `evidence/cloud_supplement/run3_supervised_b.txt`, `evidence/cloud_supplement/run4_smoke_unit.txt`, `evidence/cloud_s |
| 3 | CW-REGRESSION-EVIDENCE-MAP-01: static evidence-write map and isolation | – | `7d27c0e0fc` | 70 | `docs/REGRESSION_EVIDENCE_MAP.md` |
| 5 | CW-REGRESSION-EVIDENCE-MAP-02 | – | `14746598eb` | 171 | `docs/REGRESSION_EVIDENCE_MAP_02.md` |
| 7 | PACKAGE-FRESHNESS-01: fresh work-package view | – | `79c3e38d7b` | 246 | `cw/web/office.js`, `docs/PARALLEL_PACKAGE_FRESHNESS.md`, `tests/test_package_freshness.py` |
| 16 | OVERVIEW-DECISION-TRIAGE-02 | 14 | `aa04b87b1f` | 735 | `cw/web/overview.js`, `docs/PARALLEL_OVERVIEW_DECISION_TRIAGE.md`, `tests/test_parallel_overview_triage_browser.py` |
| 20 | PRODUCTION-COVERAGE-TRACE-02 | 18 | `bc9f242ba8` | 696 | `cw/web/production.js`, `docs/PARALLEL_PRODUCTION_COVERAGE_TRACE.md`, `tests/test_parallel_production_trace_browser.py` |
| 24 | TIMELINE-CHECK-TRACE-02 | 22 | `cda81e1722` | 602 | `cw/web/footage.js`, `docs/PARALLEL_TIMELINE_CHECK_TRACE.md`, `tests/test_parallel_timeline_check_browser.py` |
| 28 | STUDIO-OPERATION-LINEAGE-02 | 26 | `f778fe8d30` | 603 | `cw/web/studio.js`, `docs/PARALLEL_STUDIO_OPERATION_LINEAGE.md`, `tests/test_parallel_studio_lineage_browser.py` |
| 32 | DIRECTION-LINK-HISTORY-02 | 30 | `335743b24a` | 648 | `cw/web/consult.js`, `cw/web/moodlink.js`, `docs/PARALLEL_DIRECTION_LINK_HISTORY.md`, `tests/test_parallel_direction_link_history_browser.py` |
| 36 | REFERENCE-MEASUREMENT-PROVENANCE-02 | 34 | `244e65ba41` | 717 | `cw/web/app.js`, `docs/PARALLEL_REFERENCE_MEASUREMENT_PROVENANCE.md`, `tests/test_parallel_reference_measurement_provenance_browser.py` |
| 40 | BRAND-KNOWLEDGE-LINEAGE-02 | 38 | `bdb1013d5f` | 711 | `cw/web/app.js`, `docs/PARALLEL_BRAND_KNOWLEDGE_LINEAGE.md`, `tests/test_parallel_brand_knowledge_lineage_browser.py` |
| 44 | STORAGE-ACCOUNTING-02 | 42 | `e6d0c35934` | 771 | `cw/web/app.js`, `docs/PARALLEL_STORAGE_ACCOUNTING.md`, `tests/test_parallel_storage_accounting_browser.py` |
| 45 | STORAGE-ACCOUNTING-02 | 42 | `32d79a021d` | 790 | `cw/web/app.js`, `docs/PARALLEL_STORAGE_ACCOUNTING.md`, `tests/test_parallel_storage_accounting_browser.py` |
| 49 | UPLOAD-RECEIPTS-02 | 47 | `be5ca6fdc3` | 511 | `cw/web/app.js`, `docs/PARALLEL_UPLOAD_RECEIPTS.md`, `tests/test_parallel_upload_receipts_browser.py` |
| 51 | PROJECT-EDIT-GUARD-01 | – | `8b2802251f` | 397 | `cw/web/app.js`, `docs/PARALLEL_PROJECT_EDIT_GUARD.md`, `tests/test_parallel_project_edit_guard_browser.py` |
| 54 | INTEGRATION-READINESS-01 | – | `d3a62b12c7` | 167 | `docs/PARALLEL_INTEGRATION_READINESS.md` |
| 60 | CW-CLOUD-INTEGRATION-HARNESS-02 | 56, 58 | `200aafd3db` | 754 | `cloudharness/admission.py`, `cloudharness/run_cloud.py`, `cloudharness/test_cloud_admission.py`, `docs/CLOUD_INTEGRATION_HARNESS_ACCEPTANCE.md` |
| 64 | SPECIALIST-RUN-CONTINUITY-02 | 62 | `4babb3b340` | 1039 | `cw/web/agency.js`, `docs/SPECIALIST_RUN_CONTINUITY_ACCEPTANCE.md`, `tests/test_runs_continuity_browser.py` |
| 68 | AGENCY-ROUTING-CONTINUITY-02 | 66 | `b21e0d60d0` | 903 | `cw/web/agency.js`, `docs/AGENCY_ROUTING_CONTINUITY_ACCEPTANCE.md`, `tests/test_agency_routing_continuity_browser.py` |
| 72 | OFFICE-TASK-CONTINUITY-02 | 70 | `16c73ca603` | 1049 | `cw/web/office.js`, `docs/OFFICE_TASK_CONTINUITY_ACCEPTANCE.md`, `tests/test_office_task_continuity_browser.py` |
| 76 | CONVERSATION-COMPOSER-02 | 74 | `74331c56dd` | 417 | `cw/web/partner.js`, `docs/CONVERSATION_COMPOSER_ACCEPTANCE.md`, `tests/test_conversation_composer_browser.py` |
| 80 | OFFER-CONTINUITY-02 | 78 | `c6cbe8805a` | 985 | `cw/web/partner.js`, `docs/OFFER_CONTINUITY_ACCEPTANCE.md`, `tests/test_offer_continuity_browser.py` |
| 84 | MANUAL-BRIDGE-CONTINUITY-02 | 82 | `8cae535b90` | 886 | `cw/web/partner.js`, `docs/MANUAL_BRIDGE_CONTINUITY_ACCEPTANCE.md`, `tests/test_manual_bridge_continuity_browser.py` |
| 88 | UNREADABLE-REPLY-RECOVERY-02 | 86 | `188725e145` | 784 | `cw/web/partner.js`, `docs/UNREADABLE_REPLY_RECOVERY_ACCEPTANCE.md`, `tests/test_unreadable_reply_recovery_browser.py` |
| 92 | PREMISE-RESOLUTION-CONTINUITY-02 | 90 | `62e8ded230` | 915 | `cw/web/partner.js`, `docs/PREMISE_RESOLUTION_CONTINUITY_ACCEPTANCE.md`, `tests/test_premise_resolution_continuity_browser.py` |
| 96 | DELIVERABLE-EVIDENCE-VIEW-02 | 94 | `b9c39961a9` | 510 | `cw/web/partner.js`, `docs/F3I_DELIVERABLE_EVIDENCE_ACCEPTANCE.md`, `tests/test_f3i_deliverable_evidence_browser.py` |
| 100 | CONTRACT-DECISION-INSPECTION-02 | 98 | `4e6ffdb3af` | 711 | `cw/web/partner.js`, `docs/F2C_CONTRACT_DECISION_ACCEPTANCE.md`, `tests/test_f2c_contract_decision_browser.py` |
| 104 | CURRENT-AUTHORITY-VIEW-02 | 102 | `d3aad91230` | 862 | `cw/web/partner.js`, `docs/F3I_CURRENT_AUTHORITY_ACCEPTANCE.md`, `tests/test_f3i_authority_browser.py` |
| 108 | GROUNDING-TRACE-VIEW-02 | 106 | `6a5ac56f8c` | 654 | `cw/web/partner.js`, `docs/F2B_GROUNDING_TRACE_ACCEPTANCE.md`, `tests/test_f2b_trace_browser.py` |
| 112 | BRIEF-REVISION-CONTINUITY-02 | 110 | `784c97020c` | 918 | `cw/web/app.js`, `docs/BRIEF_REVISION_ACCEPTANCE.md`, `tests/test_brief_revision_browser.py` |
| 116 | BRAND-PROFILE-CONTINUITY-02 | 114 | `e5fc98b360` | 872 | `cw/web/app.js`, `docs/BRAND_PROFILE_ACCEPTANCE.md`, `tests/test_brand_profile_browser.py` |
| 120 | PROJECT-ENTRY-CONTINUITY-02 | 118 | `0d012b6a17` | 822 | `cw/web/app.js`, `docs/PEC01_ACCEPTANCE.md`, `tests/test_pec01_browser.py`, `tests/test_pec02_browser.py` |
| 124 | WORKSPACE-IDENTITY-CONTINUITY-02 | 122 | `e5ff0ff1a5` | 997 | `cw/web/app.js`, `docs/WIC01_ACCEPTANCE.md`, `tests/test_wic01_browser.py`, `tests/test_wic02_browser.py` |
| 128 | GLOBAL-NOTES-CONTINUITY-02 | 126 | `41fd1d41bd` | 958 | `cw/web/app.js`, `docs/GNC01_ACCEPTANCE.md`, `tests/test_gnc01_browser.py`, `tests/test_gnc02_browser.py` |
| 132 | REFERENCE-LIBRARY-CONTINUITY-02 | 130 | `1ae885926f` | 732 | `cw/web/app.js`, `docs/RLC01_ACCEPTANCE.md`, `tests/test_rlc01_browser.py` |
| 136 | PARTNER-CONTEXT-SNAPSHOT-02 | 134 | `bc93c95d33` | 745 | `cw/web/app.js`, `docs/PCS01_ACCEPTANCE.md`, `tests/test_pcs01_browser.py` |
| 138 | MOODBOARD-PORTFOLIO-01 | – | `48b2a5d54e` | 374 | `cw/web/moodboard.js`, `docs/MBP01_ACCEPTANCE.md`, `tests/test_mbp01_browser.py` |

## Product files changed by more than one head

| File | Heads |
|---|---|
| `cw/web/app.js` | 36, 40, 44, 45, 49, 51, 112, 116, 120, 124, 128, 132, 136 |
| `cw/web/partner.js` | 76, 80, 84, 88, 92, 96, 100, 104, 108 |
| `cw/web/office.js` | 7, 72 |
| `cw/web/agency.js` | 64, 68 |

## Known points
- 44 and 45 are two attempts at the same storage correction. One must be chosen.
- 56 combined ten candidates; 58 and 60 build on it and add a cloud test harness. The harness was never run and `cw-tests` now covers that need.
- Every head merges into main of 2026-12-22 without a text conflict, except 44 and 116 (handover document only). Heads were checked one at a time, not together.

## Audited by reading (nothing here has been tested)
| PR | Recommendation | Report |
|---|---|---|
| 44, 45 | Keep 44, carry over 45's reference count over all project rows | `PR_44_45.md` |
| 138 | Correct, then test | `PR_138.md` |
| 7 | Correct, then test: reopening loses typed bridge work | `PR_7.md` |
