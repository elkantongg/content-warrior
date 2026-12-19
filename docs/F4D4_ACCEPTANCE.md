# F4-D.4 Consolidated functional acceptance

Baseline `cbb46e1` (F4-D.3R). Consolidation milestone, not a feature phase. Synthetic data only; no founder workspace, footage, Resolve,
inference, provider, download or install. Frozen AI contracts unchanged. F4-B.1 stays **FAILED**. No F4-E. No full regression in D.4 (§9).

**Status (session 81): criteria preregistered; nothing built or run.** Resource admission was refused three times in session 81 and once in session 82 (memory pressure elevated,
`evidence/f4d4/admission.jsonl`), so only inspection and planning were done (brief §0). Every criterion below is open.

## 0. Resource admission (fixed before any run)
- Admission and supervision: `tests/run_targeted.py` (readings before each file and every 2 s: thermal 0, normal memory pressure, swap ≤ 2 GiB,
  ≥ 20 GiB free, no Resolve/Ollama). The rehearsal runs under the same supervisor (`tests/supervise.py` via a `run_targeted`-style wrapper).
- A refused admission is recorded with its reading and nothing starts. No repeated polling: at most one fresh reading per work checkpoint.
- One intensive operation at a time. Only processes a run started are ended, by exact PID. No application is closed, no restart.
- Founder-reported warmth or stutter stops all execution.

## 1. Consolidated verification matrix
Previously accepted evidence is referenced, not recreated. "Rerun" = run again in D.4 targeted verification.

| Area | Criteria | Status | Evidence | D.4 action |
|---|---|---|---|---|
| D.1 version read model, compare, paging | V1–V5, V13, V18, P1–P2, D1–D8 | Accepted | `docs/F4D1_ACCEPTANCE.md`, `evidence/f4d1/` | Exercised by X (scenario); `test_f4d1` rerun only for the v28 literal |
| D.1R bounded history, request guards | R1–R17 | Accepted | `docs/F4D1R_ACCEPTANCE.md`, `evidence/f4d1r/` | B1 cites; no rerun |
| D.2 restore, impact dry run, fingerprint | V6–V13, V17–V18, E1–E18, S1–S11, P3, F1–F5 | Accepted | `docs/F4D2_ACCEPTANCE.md`, `evidence/f4d2/` | Exercised by X; `test_f4d2` rerun (v28 literal) |
| D.2R exact recovery, bounded impact, outcomes | O/U/C/B/M/A | Accepted | `docs/F4D2R_ACCEPTANCE.md`, `evidence/f4d2r/` | `test_f4d2r`, `test_f4d2r_browser` rerun (receipts, approval UI neighbours) |
| D.3 inline editing, references, `made_in` | V13–V18, E, S1–S25, P4 | Accepted with D.3R adaptations | `docs/F4D3_ACCEPTANCE.md`, `evidence/f4d3/` | `test_f4d3`, `test_f4d3_browser` rerun (inline save body changes) |
| D.3R grants, paging, manifest, races | G1–G6, H1–H5, K1–K7, N1–N2, Q1–Q6, T1–T2 | Accepted; **browser rerun outstanding** | `docs/F4D3R_ACCEPTANCE.md`, `evidence/f4d3r/runs/` | R1–R3 |
| Arch. §5.3 impact "shown before every approval" | — | **Not built** | — | I1–I9 |
| Arch. V17 migration rehearsal on synthetic data | V17 | **Not run** (only H5 v26→v27 in tests) | `docs/F4D3R_ACCEPTANCE.md` H5 | M1–M12 |
| Arch. V18 one full regression | V18 | **Not run** | — | Plan only (§9), separate founder authorisation |
| Inline uncertain-save reconciliation | D.3R Q1–Q2 | Accepted, but inference-based (see §3) | `evidence/f4d3r/` | U1–U11 |

**Outstanding limitations carried (not reopened):** the editing grant is a scope boundary inside the founder session, not authentication; the
grant key lives in process memory; pinned content reaches no model and the pinned-context budget is not a model context contract; `narrower`
lists at most 250 portions; specialist routes not separately probed for a `grant` key; tab close checked only as `beforeunload`; one inline
editor per kind; Chrome only.
**Deferred (not D.4):** brand restoration; moodboard restore beyond C.3 "new revision from any revision"; AI-proposed restores (§4.3, gated);
merge of concurrent editors; UI/UX overhaul; live Resolve; production AI qualification.
**Founder decisions genuinely required:** (1) authorisation of the one consolidated full regression after review of §9 and the D.4 evidence;
(2) any real migration of founder data (stays on v22), separately, after the rehearsal is reviewed. No other decision is needed for D.4.

## 2. Outstanding D.3R verification (R)
| Id | Criterion |
|----|-----------|
| R1 | `test_f4d3r_browser` completes under the supervisor against `cbb46e1` code (the corrected grant order), **before** any D.4 code change; output in `evidence/f4d4/runs/d3r/`. The earlier INCOMPLETE run in `evidence/f4d3r/runs/final/` stays untouched |
| R2 | The 261/261 figure is reported only as "last complete targeted runs at D.3R", never as a final-commit or full regression |
| R3 | H3 amendment review: the failed dev runs (`evidence/f4d3r/runs/dev/test_f4d3r*.txt`) and the fixture distinction (extra plan revisions on another record) remain present and are cited in the results; nothing is rewritten |

## 3. Uncertain-save follow-up (U)
**Finding (inspection of `cw/web/inline.js` `check`, at `cbb46e1`):** Check decides from inference. (a) "Not saved" is reported when revision
base+1 is absent and the record is at base — but a delayed PUT may still be in flight and land afterwards, so the claim is not proven.
(b) "Saved" is reported when revision base+1 has a `saved` event with `made_in` = this conversation and the same content — another save of
identical content from the same conversation (a second tab, or another editor) satisfies this, so another operation can be taken for the
original. The revision check prevents a duplicate revision, but not the false claims.

**Reproductions (fixed before code; must fail at the criteria commit):** `tests/test_f4d4_repro.py` (server part) and
`tests/test_f4d4_repro_browser.py`:
- U-r1 delayed write: the inline PUT is held at the server before its write, the client's answer is lost; Check runs while it is held →
  "Not saved" shown; the held write then lands (revision base+1 with the sent content). Predicted: fails (false definitive failure).
- U-r2 misidentification: the inline PUT's answer is lost and the request never arrives; a second editor/tab in the same conversation saves
  identical content to base+1; Check → "Saved … holds what this editor sent". Predicted: fails (another operation taken for the original).

**Schema v28 (justified, preregistered):** an additive table `edit_receipts` (operation id `eo_` + 16 hex, brand, project, conversation,
kind plan|direction, record id, base revision, outcome `applied`|`fenced`, revision when applied, created_at; immutable and undeletable by
triggers; scoped by foreign keys). Why a schema change: a delayed request can only be fenced by durable state checked inside the writer's
transaction, and "this operation" can only be named by an identity the request carries; content and revision inference cannot do either.
`restore_receipts` cannot be reused without a table rebuild (its CHECKs fix the `ro_` prefix, the kind set and `address` semantics), which is
a larger change than one additive table. An in-memory fence was rejected: a Check after a server restart could no longer confirm an applied
save. Same receipt concept as D.3 restore (applied / fenced / still unknown). Not a job framework. v27 is not redefined.

| Id | Criterion |
|----|-----------|
| U1 | Inline plan and direction saves carry a client-made `operation`; the server writes an `applied` receipt in the same transaction as the revision. A replay of an applied operation is refused 409 naming its revision; no new row |
| U2 | Check of an operation, under the write lock: applied → "Saved revision N" from the receipt only; no receipt → a `fenced` receipt is written and "Not saved; this save can no longer be written" is shown; lock busy → "Still unknown", nothing fenced. A held request that arrives after its fence is refused 409 and the dump is unchanged |
| U3 | U-r2 corrected: identical content saved by another operation at base+1 → Check of the original reports not applied (fenced), the editor is stale, never "Saved" |
| U4 | No automatic resend: exactly one PUT per Save click through lost answers and checks (network log) |
| U5 | No duplicate writes: revision count rises by at most one per applied operation; a second `applied` receipt for one operation is impossible (primary key) |
| U6 | The founder's typed text is intact after unknown, applied, fenced, still-unknown and stale outcomes, including text typed while the Check was pending |
| U7 | Revision conflict (409 stale, D.3 E1 / D.3R Q6) and grant checks (G1–G3) unchanged; an operation never substitutes for a grant; an operation id used with another workspace, project, conversation, record or kind is refused; malformed ids 400; another workspace's Check 404 |
| U8 | Close, navigation and workspace switch while a Save or Check is pending: no "cancelled", "not saved" or "failed" claim is shown or stored; an applied save appears in the thread's saved-here entries; nothing is drawn into a gone editor; no page error |
| U9 | Page saves and API saves without `operation` behave exactly as before (D.3 G4, S1) |
| U10 | Migration v27 → v28 adds only `edit_receipts`, its index and triggers; every pre-existing row equal; a failing migration leaves v27 |
| U11 | The moodboard inline editor's lost-answer path is audited and its finding recorded; it is changed only if the same false claim is reproduced, otherwise left as is (narrow scope) |

## 4. Approval and dependency impact (I)
**Audit (`cbb46e1`):** plan approve (`cw/planning.py` `approve`), direction approve (`cw/consultation.py` `approve`) and board approval
(`cw/moodboards.py` `decide`, kind `approved`) show no dependency impact; the direction dialog states only the supersession. Architecture §5.3
requires impact before every approval. Existing guards (revision, stale sources, deliverables, `holds.check_final`, supersede chain, set-aside)
are kept unchanged.

| Id | Criterion |
|----|-----------|
| I1 | A read-only approval preview for plan, direction and board (dump identical before and after) returns: exact address and revision, content digest, the currently approved version (or none) shown apart from the work being approved, differences from the approved version (counts and the first entries, D.1 compare), blockers the approval would hit, the impact lists and a fingerprint |
| I2 | Impact contents: plan → moodboard links into the plan (state changes), footage links whose shot digests change against the approved plan, assemblies of the superseded plan, pending proposals, conversation references to either plan; direction → plans pinned to it or to the approved direction (become outdated), linked boards, conversation references; board → plan and direction links to the board (state changes). Production pins and stored references are listed, never edited |
| I3 | Approve with the preview's fingerprint: impact recomputed inside the approval transaction; any difference (new revision, new or changed dependent, pin change, new hold, permission change) → 409 "changed since preview" and the dump is unchanged |
| I4 | UI (plan, direction, board): Approve opens the preview; confirm is disabled while the preview loads and is bound to that preview; a 409 shows a fresh preview that needs a fresh confirmation; nothing is approved by closing or ignoring the dialog |
| I5 | Every existing refusal still holds with and without a fingerprint (stale sources, holds, no deliverables, supersede chain, set aside, stale revision). An API approval without a fingerprint keeps today's behaviour (backward compatible; the UI always sends one) — a stated limit, not a bypass |
| I6 | No dependent record is edited and nothing downstream is approved: the dump difference after approval is only the approved record, the superseded record and their history/decision rows |
| I7 | Historical references survive approval: `record_refs` to the earlier revision return their exact pinned parts; superseded content and revision history are byte-identical |
| I8 | Isolation: preview and approve with another workspace's or project's address → 404 |
| I9 | Bounded: impact lists use the D.2R `_Acc` bounds (200 shown, exact totals, running hash, 20,000-row scan limit → 409) |

### Amendment 1 (session 83, before any implementation): I5 approval authority clarified (supersedes the I5 row above)
The review found I5's backward compatibility would let a founder-facing approval skip the confirmed preview by omitting the fingerprint.
**Audit (`423e975`):** founder approvals reach the server only through three HTTP routes: `plan_approve`, `direction_approve` and
`mb_decide` with `kind: "approved"` (called by `plan.js`, `consult.js`, `moodboard.js`). No `cw/` module calls the domain methods
`Planning.approve`, `Consultation.approve` or `Moodboards.decide(kind=approved)` except these handlers. Tests call the routes without a
fingerprint in 17 files and the domain methods directly (board fixtures) in 6.
| Id | Criterion (replaces I5) |
|----|-----------|
| I5a | The three HTTP approval operations **require** `impact_fingerprint`: missing → 400 ("preview the approval first"), malformed → 400, different from the recomputed impact → 409; dump unchanged in each case. No HTTP legacy path |
| I5b | Every existing refusal still holds with a valid fingerprint (stale sources, holds, no deliverables, supersede chain, set aside, stale revision); the preview reports them as blockers and the approve refuses with the existing messages |
| I5c | Legacy compatibility kept only at the domain level, not founder-facing: the domain methods take `fingerprint=None` for test fixtures. A scan test asserts that in `cw/` only the three handlers call them, always with the request's fingerprint. Justification: board fixtures in 6 test files build approved states directly; requiring a preview there tests nothing about authority |
| I5d | Test files that approve over HTTP are adapted through one helper (`tests/harness.py` `approve_via_preview`: preview, then approve with its fingerprint; a refused preview returns its own status). Every adapted file is listed in the results and run in the targeted set; adaptations never change an expected outcome |
| I5e | Withdrawing a board approval, discarding, and `set_aside`/`reopened` are not approvals and keep their current request shape |

## 5. Cross-surface synthetic workflow (X)
`tests/test_f4d4_flow_browser.py` (one browser session, real server and routes, real database) plus server checks in `tests/test_f4d4.py`.
Fictional brands only (`tests/fictional.py`), labelled synthetic. No model; founder acts are explicit UI interactions. Each step asserts state
in the database or the API, not clicks.

| Id | Step and what is verified |
|----|-----------|
| X1 | Fictional brand A and project with an approved direction; brand B as a second workspace |
| X2 | Plan with treatment, script, storyboard, shot list and schedule saved on the plan page |
| X3 | Connected moodboard: board links to plan items and the direction, link states current |
| X4 | In a conversation, explicit references pinned to plan revision n (whole and a section) |
| X5 | Two inline editors open (plan section, direction group), independent |
| X6 | Scoped conversational edit saved: revision n+1 with `made_in` = the conversation, saved-here entry shown |
| X7 | The dedicated plan page shows that edit at revision n+1 |
| X8 | A page edit makes revision n+2 with `made_in` = page |
| X9 | The open inline editor with unsaved text is detected stale (409 / Refresh) and keeps its text |
| X10 | Versions view: history and origins (conversation, page, unknown) for revisions n..n+2 |
| X11 | Historical comparison n vs n+2 shows the expected differences only |
| X12 | Selective restore of one section from n into the draft (preview first) |
| X13 | Restore with exact source order (`restore_order`) where requested |
| X14 | Dependency preview shown and founder confirmation sent with its fingerprint |
| X15 | A stale preview (draft changed after preview) and an invalid selection are refused 409/400 with the dump unchanged |
| X16 | The pinned references from X4 still return the exact revision-n content |
| X17 | Withdrawing a picture's permission and deleting another make the affected reference parts unavailable, without changing the pin |
| X18 | Plan approval through the impact preview (I1–I4), fingerprint confirmed |
| X19 | Previously approved plan is superseded with content, history and references intact; no dependent edited |
| X20 | Every brand-A address used above is 404 from brand B, and brand B's pages show none of brand A's records |

## 6. Bounded processing and historical integrity (B)
| Id | Criterion |
|----|-----------|
| B1 | Each established limit is cited with the criterion and evidence that verified it (version paging D.1R; event paging D.2; restore impact D.2R `_Acc`; reference history and saved-here paging D.3R H1–H3; manifest ≤ 64 KiB and exact parts K1–K2; current permissions K5–K6). No limit is changed |
| B2 | During X, every page response stays within its documented limit (asserted, not re-measured for speed); approval previews within I9 |
| B3 | Stated unchanged: the pinned-content budget is not a model context contract; the grant is not authentication; frozen contracts unchanged (`test_f3b`); no pinned content sent to a model (`sent_to_ai: false`) |

## 7. Synthetic migration and backup rehearsal (M)
New script `tests/rehearse_f4d4.py`; evidence `evidence/f4d4/rehearsal/`. `tests/rehearse_v23.py` and `evidence/f4c3/rehearsal.json` are kept
unchanged. Temporary HOME only; the real home folder and founder workspace are never read (asserted by path checks before any write).

| Id | Criterion |
|----|-----------|
| M1 | Old-schema databases are made by genuine old application code exported from git (`git archive` of `cw/` at the last commit of each version) writing synthetic data through that code: v22, v24, v26 and v27. No current-schema database with a changed version marker |
| M2 | Backup per `docs/V23_MIGRATION.md` §1 (database and workspace folder), with a SHA-256 manifest verified before migration |
| M3 | Each of v22, v24, v26, v27 migrates with the current code to the current schema (v28 if U is built) in one start |
| M4 | `PRAGMA integrity_check` = ok and `foreign_key_check` empty after each migration |
| M5 | Every pre-existing row of every pre-existing table equal (ids, content, hashes); row counts equal |
| M6 | Historical plan, direction and board revisions preserved byte-for-byte; moodboard links and their states preserved |
| M7 | Revisions that predate v26 read `made_in` unknown (NULL) |
| M8 | New constraints work after migration: `record_refs` scope trigger, `restore_receipts` and `edit_receipts` immutability, grants and receipts usable |
| M9 | Injected migration failure: the database stays at its old version and byte-identical |
| M10 | Restore from the synthetic backup gives a byte-identical database and workspace folder |
| M11 | Synthetic media and files (pictures, assets) byte-identical after migration and after restore |
| M12 | `docs/V23_MIGRATION.md` separates verified rehearsal behaviour from the proposed founder instructions; the rehearsal authorises no real migration |

## 8. Functional gap audit (G)
| Id | Criterion |
|----|-----------|
| G1 | `docs/FUNCTIONAL_GAP_AUDIT.md` and `docs/F4_READINESS.md` classify F4-D items as implemented and verified offline / implemented but not live-verified / outstanding gap / runtime-dependent / founder decision / future UI/UX |
| G2 | F4-B.1 recorded FAILED; no claim that footage compatibility, audio reliability, render cancellation, live Resolve or production AI qualification passed |
| G3 | A stated judgement whether the accepted F4-D requirements hold as a connected system, with what remains open |

## 9. Consolidated regression plan (P) — separate execution gate, not run in D.4
- **Inventory (at `cbb46e1`):** `tests` suite, 95 test files, 961 test methods (33 browser files; the runner's `SUITES` constant still says 821 and
  is updated to the counted figure before the run); `autoeval` suite, 66 tests. D.4 adds its new files.
- **Measured profile:** last full run (`evidence/f4c_closeout/regression/run.json`): `tests` 1,428 s for 821 tests, `autoeval` 683 s; max swap
  0.42 GB; ending verified. Scaled by 961/821 plus heavier D.x browser files, `tests` is expected at about 28–35 min, above today's 30-minute
  limit.
- **Proposed budget (for founder authorisation, fixed now):** `tests` 45 min, `autoeval` 15 min; stop conditions as `docs/F4B1R1_REGRESSION.md`
  (pressure not normal, thermal > 0, swap > 3 GiB in-run / 2 GiB admission, < 20 GiB free, failed or late reading, Resolve or Ollama, time limit).
- **Execution:** `python3 tests/run_regression.py run evidence/f4d4/regression` — sequential (`tests`, then `autoeval`), one suite at a time,
  nothing else intensive, no retry; one run only; a stop ends the run and is reported with its denominator.
- **Evidence:** a new folder, never overwritten; readings, per-test admission logs, outputs, summaries and `run.json` kept; failed or stopped runs
  kept; explicit `git add` of paths only (see memory note on evidence overwrites).
- **Process ownership:** the supervisor ends only the suite's own process tree by PID, verifies the ending (F4-C closeout O1–O9), and spares any
  founder application; browser profiles and temporary servers are the suite's own and are removed.
- **Gate:** run only after independent review of this plan and the D.4 targeted evidence, and only on the founder's explicit authorisation.

## 10. Tests and runs (fixed before code)
Order once admitted, one file at a time: (1) R1 at the criteria commit; (2) reproductions `test_f4d4_repro`, `test_f4d4_repro_browser` at
the criteria commit (failed runs kept in `evidence/f4d4/runs/repro/`); (3) corrections; (4) dev runs (`runs/dev/`); (5) final runs (`runs/final/`):
`test_f4d4`, `test_f4d4_browser` (U and I in the browser), `test_f4d4_flow_browser` (X), `test_f4d3r`, `test_f4d3r_browser`, `test_f4d3`,
`test_f4d3_browser`, `test_f4d2r`, `test_f4d2r_browser`, `test_f4c3`, `test_f4c3_browser` (board approval), `test_w1_5` (route sweep), `test_f3b`
(frozen contracts), and the files whose schema literal changes; (6) the rehearsal under a fresh admission. Every failed, incomplete and passing
run is kept with its denominator. Nothing unexecuted is reported as passed.

## Results
None yet. Admission refused at session start and before this commit (`evidence/f4d4/admission.jsonl`): memory pressure 2 (elevated), thermal 0,
swap 0.41 GB, free 218 GB.

**Admission record (reconciled, session 82).** Session 81 took **three** readings, all refused for elevated memory pressure: (1) at session
start, not written as its own line — its values (pressure 2, thermal 0, swap 413,859,840, free 218,581,991,424) are quoted inside the
`purpose` text of the first `admission.jsonl` line; (2) before the criteria commit `e347497` (first line); (3) after that commit (second line,
committed in `30fa1ad`). The status line above said "twice" because it was written before reading (3). Session 82 took one reading at resume
(third line): refused, pressure 2, thermal 0, swap 0.41 GB, free 218 GB. Per the resume brief, execution stopped there; nothing else was run,
built or preregistered (the I5 clarification is still to be preregistered before implementation).

### Amendment 2 (session 85, before any correction): supplementary closeout criteria
Fixed before reproduction or code, after inspection of `4d130b5`. Every earlier criterion, result and failed run stands unchanged.

**Inspection findings (to be reproduced, not assumed).** (a) `cw/approval.py` binds revision, differences, blockers and dependents, but no
permission state: the picture uploads and reference links the approved artifact uses (plan cards and treatment references, direction evidence and
frame links, board images and frames) are not in the fingerprint, although the refusal message names "permissions". (b) `_sections` compares
plan items by id only; a section whose items were only reordered reports no difference, while the comparison view (`versions.items_diff`)
reports them as `moved`. (c) `tests/run_regression.py` `LIMIT_S["tests"]` is 30 min; the §9 proposal is 45 min (not authorised). (d) 135 tracked
historical evidence files differ in the working tree because test files rewrite their own evidence when run.

| Id | Criterion |
|----|-----------|
| B2a | `test_f4d4_flow_browser` additionally asserts, on the responses it already reads: version history entries ≤ the requested `limit` and ≤ `PAGE_MAX`, events per entry ≤ `EVENTS_PER_ENTRY`; pinned-context manifest ≤ 64 KiB; each pinned part's `json_size` ≤ `CONTEXT_BUDGET`; restore and approval preview impact lists shown ≤ `SHOWN_MAX` with `total` ≥ shown. X1–X20 assertions unchanged |
| I4a | Direction dialog (`#/consult`): preview ready; a material change after it (a conversation reference to the draft); Confirm → 409 shown, a fresh preview with a new fingerprint; the direction stays draft after a wait; exactly one approve request was sent; a second Confirm approves |
| I4b | Board dialog: the same with a material change (a new link from the board); stays unapproved after a wait; one request; a second Confirm approves |
| I3-r | Reproductions at this commit (`tests/test_f4d4s_repro.py`, predicted to FAIL): preview, then withdraw permission of (a) a plan card's uploaded picture, (b) a board item's picture, (c) a direction evidence link's source; approval with the preview's fingerprint is accepted |
| I3a | After correction: the preview shows and binds `permissions_now` of the artifact being approved (pictures and references, as `versions.refs_of` and the D.1R availability fields); each I3-r change → 409 "changed since the preview", dump unchanged; a fresh preview reports the withdrawn item and a fresh confirmation approves (approval still not blocked by permissions: unchanged rule) |
| I1-r | Reproduction (predicted to FAIL): a draft whose scenes differ from the approved plan only in order → the preview's scenes difference shows nothing |
| I1a | After correction: each plan section reports `moved` (ids outside the longest kept order, `versions._steady`, the comparison view's semantics) and shown entries name them; order-only differences are visible; existing counts unchanged |
| P1 | The 30/45-minute mismatch is documented; the change is prepared as an unapplied patch (`evidence/f4d4/regression_budget.patch`), not applied, not run |
| E1 | The 135 modified evidence files are classified read-only (by folder, kind and whether only volatile values differ) into `evidence/f4d4/integrity/modified_evidence.json`; nothing deleted, reverted or staged; committed evidence unchanged |
| E2 | A proposed isolation mechanism for future regression output, the simplest that needs no test-framework redesign, documented with its limits; not implemented |

Runs: reproductions at the amendment commit; then focused files `test_f4d4s_repro`, `test_f4d4`, `test_f4d4_browser`, `test_f4d4_flow_browser`;
materially affected: `test_f4c3_browser` (board approval UI), `test_w1c_browser`, `test_w1d_browser` (direction dialog), `test_f4c2_browser`. Each
under the supervisor after a fresh admission. Failed runs kept.

### Results (sessions 83–84; synthetic data only, offline, Chrome; targeted runs, not a full regression)
**Admission and resources.** Readings in `evidence/f4d4/admission.jsonl`: refused ×3 (s81) and ×1 (s82), all memory pressure 2; admitted at
s83 resume, before the s83 final set and before the s84 rerun (pressure 1, thermal 0, swap 0.41 GB, free ≥ 218 GB). Supervisor readings every 2 s
(`runs/*/readings.jsonl`): final set and rerun max pressure 1, thermal 0, max swap 413,859,840 B, min free 218,159,222,784 B. No stop, no breach.

**Denominators (every run kept; outputs never overwritten).**
| Run | Folder | Result |
|---|---|---|
| R1 D.3R browser rerun, at `cbb46e1`-equivalent code | `runs/d3r/` | 8/8 |
| Reproductions at `56f7f43` (before correction) | `runs/repro/`, `repro_at_56f7f43/` | server: run 1 errors (harness, kept), run 2 3/3 FAIL as predicted; browser 2/2 FAIL as predicted; board U11-r: run 1 load error (module name), run 2 FAIL as predicted |
| Dev runs | `runs/dev/` | `test_f4d4` 16/16 on run 3 (runs 1–2 failed, kept); `test_f4d4_browser` 4/4 on run 2 (two failed runs kept); flow 1/1 on runs 3–4 (two failed); repro 3/3, repro browser 3/3 |
| Rehearsal | `runs/rehearsal/` | 4/4 on run 5 (runs 1–4 failed in the rehearsal script, kept) |
| Final targeted set (s83) | `runs/final/` | 36 files, **374/384**; 10 failures in 6 files, all test-adaptation defects (below) |
| Rerun of the 6 corrected files (s84) | `runs/rerun/` | **90/90** |
| Latest run of each final-set file | | **384/384** (no product code changed between the final set and the rerun; only those six test files) |

**Final-set failures (test adaptation defects, none in product code):** `test_f4c3` Y12 and `test_w2a` A9, `test_w4c` C10 compared table lists
without the new empty `edit_receipts` table (also added in `test_w1_5` W10, not reached before its failure); `test_f4c3_browser` board `decide`
helper still approved without the preview (I5d site missed); `test_w1_5` W10 had been adapted at a site that runs the old W1e server, which has no
preview route (reverted to the plain approve; correct there); `test_f4a` passed `self.call` (returns the body only) to `approve_via_preview`
(same defect fixed in `test_w4b` and `test_w4b_closeout` before they ran; both passed).

**Criteria outcomes.**
| Criteria | Outcome | Evidence |
|---|---|---|
| R1 | Pass | `runs/d3r/test_f4d3r_browser.txt` |
| R2 | Pass: 261/261 is cited only as "last complete targeted runs at D.3R" | this file, PROGRESS |
| R3 | Pass: D.3R failed dev runs and fixture distinction untouched | `evidence/f4d3r/runs/dev/` (unchanged in git) |
| U-r1, U-r2, U11-r | Failed as predicted before correction; pass after | `runs/repro/`, `runs/final/test_f4d4_repro*.txt` |
| U1–U3, U5, U7, U9, U10 | Pass | `test_f4d4` (u1_u5, u2 fence/busy, u3, u7, u9, u10 from a v27 database written by `cbb46e1` code; Http u2_u7) |
| U4, U6, U8 | Pass | `test_f4d4_browser` u4_u6, u8 |
| U11 | Reproduced, then changed: a lost board answer says "outcome unknown"; boards have no receipts | `test_f4d4_browser` u11 |
| I1–I3, I6, I7, I9 | Pass | `test_f4d4` i1_i6_i7, i2 ×2, i3, i9 |
| I4 | Pass for the plan dialog including the 409 re-preview; direction and board dialogs wait for the ready preview (`test_w1c_browser`, `test_w1d_browser`, `test_f4c2_browser`), their 409 path is not separately exercised in a browser | `test_f4d4_browser` i4 |
| I5a–I5e (amendment 1) | Pass; 17 files adapted through `approve_via_preview` | `test_f4d4` i5a_i8, i5b, i5c scan |
| I8 | Pass | i5a_i8, X20 |
| X1–X20 | Pass in one browser session | `test_f4d4_flow_browser`, `evidence/f4d4/x_flow.json` |
| B1 | Pass (citations): version paging D.1R; events D.2; restore impact `_Acc` D.2R; reference history and saved-here paging D.3R H1–H3; manifest ≤ 64 KiB and parts K1–K2; approval impact uses the same `_Acc` (I9) | the cited acceptance docs |
| B2 | **Partial:** approval previews bounded (I9); X does not separately assert each page response's limit | — |
| B3 | Pass: frozen contracts unchanged (`test_f3b` 8/8); `sent_to_ai: false` and the context boundary unchanged (`test_f4d3` 24/24) | `runs/final/` |
| M1–M11 | Pass for v22, v24, v26, v27 → v28 | `evidence/f4d4/rehearsal/v*.json` |
| M12 | Pass: verified behaviour separated from proposed instructions | `docs/V23_MIGRATION.md` |
| G1–G3 | Pass | `docs/FUNCTIONAL_GAP_AUDIT.md` (F4-D consolidated reading), `docs/F4_READINESS.md` |

**Migration rehearsal (M).** Each old database was written by that version's own code (`b60a88a` v22, `2a0446d` v24, `2686fe2` v26, `cbb46e1`
v27) through its own routes. Backup manifest verified; injected failure left the database at its version, byte-identical; migration to v28 with
integrity ok and no foreign-key faults; every old row equal by column name (sign-in tables as a superset); pre-v26 `made_in` NULL; picture served
byte-identical; new triggers refuse; receipts usable; restore byte-identical and the old version runs on it. Rehearsal-script corrections (kept
as failed runs 1–4): machine PATH for picture checks, comparison by column name, sign-in tables, served-bytes comparison, the process lock file.

**Evidence integrity check (s84).** Every file under `evidence/f4d4/` is new or appended in D.4; no earlier D.4 output was replaced
(`test_w4b_closeout.txt` was committed while still being written and is now complete). Outside `evidence/f4d4/`, 135 tracked historical evidence
files differ in the working tree because targeted test files rewrite their own evidence when run (known behaviour, memory note). They are **not
staged**: the committed historical evidence is unchanged in git. Untracked strays (`evidence/f2c/-c`, `evidence/f3f/q2_runs.json`,
`evidence/f3f1/dev*.txt`) predate D.4 and are left alone.

**Limits.** Board saves have no receipts (honest "outcome unknown" only); the domain-level `fingerprint=None` path stays for fixtures (scanned,
I5c); `tests/capture_w1c_evidence.py` not adapted (not a test); B2 partial; I4 409 path browser-tested for plans only; Chrome only; not run on
founder data. v28 is accepted for synthetic development only.

**Regression inventory for review (counted by discovery, s84):** `tests` 998 tests in 100 files (36 browser files), `autoeval` 66; the runner's
`SUITES` constant updated from 821 to 998 (the only change to `tests/run_regression.py`). Scaling the last full run (1,428 s for 821) gives about
29 min before the heavier D.x browser files; the proposed 45/15-minute budget (§9) remains **not authorised**. Not run.

**Outstanding blockers:** none for D.4 review. Founder decisions: full-regression authorisation and budget; real migration (founder data stays
v22). **F4-B.1 remains FAILED**; S1, S5, live validation and AI qualification stay open. F4-E not started.

### Amendment 2 results (session 85; synthetic data, offline, Chrome; focused runs, not a full regression)
**Admission and resources.** Fresh readings before the reproductions, the dev runs and the final focused set (`admission.jsonl`): pressure 1,
thermal 0. Supervisor readings across `runs/s85_repro/`, `runs/s85_dev/`, `runs/s85_final/`: max pressure 1, thermal 0, max swap 413,859,840 B,
min free 217,693,941,760 B. No stop, no breach.

**Reproductions at `5679079` (before correction):** run 1 (`runs/s85_repro/test_f4d4s_repro.txt`) 2 errors (the `ready_plan` helper lives in
`Approvals`, not `Base`; harness) and 2 failures as predicted; run 2 (`_run2`) **4/4 FAIL as predicted**: I3-r (a) plan card picture, (b) board
picture, (c) direction evidence source withdrawn after the preview — approval accepted with the old fingerprint; I1-r — scenes reversed, preview
showed `{added 0, removed 0, changed 0}` and no entry.

**Corrections (`cw/approval.py`, `cw/web/consult.js`).** Previews of plans, directions and boards carry `permissions_now` for the pictures and
references the artifact uses (`versions.refs_of`, D.1R availability fields); it is shown in the dialog (`data-approval-permissions`) and bound by
the fingerprint. A withdrawal or deletion after the preview refuses the approval (409); permissions still do not block approval (unchanged rule).
Plan section differences add `moved` (ids outside the longest kept order, `versions._steady`, identical to the comparison view's `items_diff`) with
named entries. One existing assertion adapted: `test_f4d4` I1 scenes counts gain `"moved": 0`.

**Final focused and affected runs (`runs/s85_final/`): 62/62** — `test_f4d4s_repro` 6/6, `test_f4d4` 16/16, `test_f4d4_repro` 3/3,
`test_f4d4_browser` 6/6, `test_f4d4_flow_browser` 1/1, `test_f4c3_browser` 13/13, `test_w1c_browser` 5/5, `test_w1d_browser` 1/1,
`test_f4c2_browser` 11/11. Dev runs kept (`runs/s85_dev/`: one I4a error, the direction GET route does not exist, read from the list instead).

| Criterion | Outcome | Evidence |
|---|---|---|
| B2a | Pass: history 10 entries ≤ 50 ≤ `PAGE_MAX` 100, max 3 events ≤ 20; manifest 2,670 B ≤ 64 KiB; parts 2,015/366/269 B ≤ `CONTEXT_BUDGET`; 11 restore and approval impact lists, shown ≤ 200 and total ≥ shown. X1–X20 unchanged and passing | `s85_rewrites/x_flow.json` (`B2a`) |
| I4a | Pass: direction dialog 409 after a new reference, fresh preview (new fingerprint), still draft after 1.5 s, one approve request; second Confirm approves (two requests in all) | `s85_i4a_direction_dialog.json` |
| I4b | Pass: board dialog 409 after the picture was withdrawn, fresh preview shows `1/1` unavailable, not approved after 1.5 s, one request; second Confirm approves | `s85_i4b_board_dialog.json` |
| I3-r / I3a | Reproduced (4/4 FAIL), corrected; fresh preview reports `withdrawn`, fresh confirmation approves | `test_f4d4s_repro`, `s85_i3a_permissions.json` |
| I1-r / I1a | Reproduced, corrected; one moved scene reported `moved: 1`, named, equal to `items_diff` | `s85_i1a_moved.json` |
| P1 | Pass: `LIMIT_S["tests"]` is 30 min; the 45-min change is `evidence/f4d4/regression_budget.patch`, checked with `git apply --check`, **not applied, not run** | patch file |
| E1 | Pass: 135 files classified read-only — 82 screenshots re-captured, 19 JSON with only volatile values, 32 JSON with content or structure differences, 2 text outputs; nothing deleted, reverted or staged. The s85 runs rewrote 7 tracked D.4 files; their committed s83 versions are kept, the s85 copies are new files in `s85_rewrites/` | `integrity/modified_evidence.json` |
| E2 | Proposed (below), not implemented | — |

**E2 proposal: isolate regression output with a git worktree.** Run the full regression from a detached worktree of the commit under test
(`git worktree add --detach ../cw-regression-<sha> <sha>`), with the supervisor's output folder in the main checkout. Every test that writes to
`REPO/evidence/...` then writes into the worktree, so the committed evidence and the founder's working tree cannot be touched; the worktree's
`git status` lists exactly what the run rewrote, for review; it is removed afterwards with `git worktree remove`. No test changes. Limits: the
worktree needs its own copy of untracked inputs the tests read (none known; to be checked before use), about the repository's size on disk, and
browser profiles and temporary servers stay as they are. The 135 existing modifications stay unstaged until the founder decides whether to keep
any of them.

**Regression inventory for review (s85, counted by discovery):** `tests` **1,006** tests (100 test files plus `test_f4d4s_repro`; +6 repro and
+2 I4 tests), `autoeval` 66. `SUITES` updated to 1,006. Main-suite time limit 30 min in code, 45 min proposed (patch, not applied). Full regression
**not run**, not authorised.

**Remaining limits.** Board saves have no receipts; domain-level `fingerprint=None` path for fixtures; `capture_w1c_evidence.py` not adapted;
Chrome only; synthetic data only. **F4-B.1 remains FAILED.** F4-E not started.

### Consolidated full regression (session 86; founder-authorised; synthetic data, offline, Chrome)
**Authorisation:** the 45-minute main-suite budget, an isolated worktree and one monitored run. The budget patch was applied alone and pushed
first (`c751c2b`, `LIMIT_S` tests 2,700 s, autoeval 900 s; thresholds unchanged). **Tested commit: `c751c2b`** (= `3d74f44` + budget).

**Isolation (E2).** Detached worktree `../cw-regression-c751c2b` at `c751c2b`. Discovery there: `tests` 1,006, `autoeval` 66, no load errors
(`full_regression/discovery.json`). The only untracked test inputs are the five gitignored synthetic exp 005 fixtures (`test_w1b`,
`test_w1b_analysis`); they were copied unchanged (`copied_inputs_sha256.txt`). Nothing else was copied. Every test uses temporary data
directories; no discovered test resolves to the founder workspace or footage. Supervisor output went to the new folder
`evidence/f4d4/full_regression/run/`. Free disk after creation 203 GiB.

**Run (`python3 tests/run_regression.py run …/run`, once, no retry).** Admission before each suite passed (pressure 1, thermal 0, swap 0.39 GiB,
203 GiB free). 2,312 readings in all: max pressure 1, thermal 0, max swap 413,859,840 B, min free 217,624,600,576 B; no stop, no late reading.

| Suite | Expected | Run | Passed | Failed | Errors | Skipped | Time / limit | Ending |
|---|---|---|---|---|---|---|---|---|
| `tests` | 1,006 | 1,006 | **1,005** | 1 | 0 | 0 | 1,782 s / 2,700 s | verified, nothing left |
| `autoeval` | 66 | 66 | **66** | 0 | 0 | 0 | 718 s / 900 s | verified, nothing left |
| **Total** | **1,072** | 1,072 | **1,071** | **1** | 0 | 0 | | supervisor exit 2 |

**Result: FAILED (1,071/1,072).** The failure is not counted as passed.

**Failure, investigated and classified (not corrected; no implementation authorised).** `test_w1a.Workflow.test_a10_no_fake_ai_or_simulated_activity`:
static scan finds `setTimeout` in `cw/web/consult.js:137` (`approvalDialog` 409 recovery, `setTimeout(() => { D.ok.disabled = !S.can; }, 0)`),
introduced at `304877d` (F4-D.4). The W1a A10 / W1c K16 rule allows a one-shot `setTimeout` only on a line marked `// founder-started preview`.
**Class: genuine regression by F4-D.4 code against a standing rule**, deterministic, not environmental; missed because `test_w1a` was in no
D.4 targeted set. Behaviour is not simulated activity (it re-enables Confirm after the dialog's own error path), but the rule is violated as
written. Fix options for the founder: re-enable without a timer (e.g. after the dialog's error handler returns), or an explicit rule amendment.
Either requires authorisation and a targeted rerun of `test_w1a`, `test_f4d4_browser`, `test_f4d4_flow_browser`.

**Evidence integrity.** The main checkout's evidence tree (1,633 files) and its 147 pre-existing local changes are byte-identical before and after
(sha256). The worktree run rewrote 147 tracked evidence files (82 screenshots) and created one untracked file (`evidence/f2c/child`); 140 of them are
the same files already modified in the main checkout. Preserved in `full_regression/worktree/`: status, diffstat, per-file hashes, text diff
(`changes_text.patch`, no PNG) and the untracked file; the full binary diff (`changes.binary.patch`, 81 MB, verified reversible) stays local,
uncommitted. **The worktree is kept, not removed**: removing it requires `--force` on a dirty tree, which needs founder review.

**Limits.** Offline regression only; synthetic data; Chrome only. It does not establish live video compatibility or production AI qualification.
**F4-B.1 remains FAILED.** F4-E not started.

### Amendment 3 (session 86, before any correction): corrective closure of the regression failure
Founder-authorised after independent review of `3395fc8`. Scope: the A10 violation and the approval dialog's error handling only. W1a A10 and W1c K16
are **not** amended. No second full regression, no F4-E, no migration, no inference, no frozen-contract or Q2 change. Synthetic data, offline, Chrome.

**Finding under review (from code reading, to be reproduced).** `dialog()` re-enables Confirm unconditionally on any error. In `approvalDialog`, a 409
refresh that fails (`load()` throws) leaves `S.fp = null`, the box still `loading` and Confirm **enabled** by the generic handler; only the removed
`setTimeout` ever corrected the state, and only on a successful refresh. A refusal that is a 409 with another message (e.g. the board was set aside
after the preview) takes the generic path: no refresh, Confirm enabled on a preview that no longer holds.

**Criteria (fixed before code; tests `tests/test_f4d4c_browser.py`, run at `3395fc8`-equivalent code first, failures kept in `evidence/f4d4/runs/s86_repro/`):**

| # | Criterion | Check |
|---|---|---|
| Q1 | `cw/web/consult.js` has no `setTimeout`, `setInterval`, `requestAnimationFrame` or `queueMicrotask` in the approval dialog; the count of `// founder-started preview` lines stays 1; `test_w1a` unchanged and A10 passes | static test + `test_w1a` |
| Q2 | Confirm is disabled while the first preview loads, and while a 409 refresh loads | browser, held GET |
| Q3 | A failed first preview: state `failed`, Confirm disabled, no approval request | browser, `net` |
| Q4 (repro) | A failed 409 refresh: state `failed`, Confirm disabled, no fingerprint held, exactly one approval request in 1.5 s, not approved | browser, `net` on the refresh |
| Q5 (repro) | Any 409 refusal refreshes the preview; a refresh that cannot be approved (blocker) leaves Confirm disabled; one request in 1.5 s, not approved | browser, board set aside after the preview |
| Q6 | A successful 409 refresh needs a fresh explicit confirmation: new fingerprint, nothing approved and one request in 1.5 s; a second click approves | existing I4, I4a, I4b (unchanged) |
| Q7 | No automatic retry anywhere: approval requests equal explicit clicks in Q4–Q6 and Q9 | request counts from Chrome's network log |
| Q8 | Closing the dialog during a refresh: dialog gone, no new dialog, no page error, no further request, board not approved, state unchanged after the held answer arrives | browser |
| Q9 | A non-409 failure (network) with a valid preview: Confirm enabled again only because the shown preview is ready, approvable and fingerprinted; nothing is sent until the next explicit click | browser |
| Q10 | Targeted runs pass: `test_w1a`, `test_f4d4_browser`, `test_f4d4_flow_browser`, `test_f4d4c_browser`, `test_f4c3_browser`, `test_w1c_browser`, `test_w1d_browser`, `test_f4c2_browser` (dialog users); every run kept | `tests/run_targeted.py` |
| Q11 | Regression worktree evidence recoverable without the worktree: the binary patch applied to `c751c2b` in a temporary index reproduces every changed file's sha256; the text patch applies; the untracked copy matches; the worktree is not removed | script output kept |
| Q12 | Main checkout's pre-existing evidence modifications byte-identical before and after this work | sha256 lists |

`SUITES` is updated to the new discovered count (inventory only). Failing reproduction runs are kept and not counted as passed.

**Amendment 3 status (session 86): stopped at admission.** Criteria committed (`da4aeab`); reproduction tests written (`tests/test_f4d4c_browser.py`,
Q1–Q5, Q8, Q9), **not run**. The admission before the reproductions was refused: Ollama is running (PIDs 1089, 1190; a founder application, not
ended), pressure 1, thermal 0, swap 0.0 GiB, 214 GiB free (`admission.jsonl`). No test ran, `cw/web/consult.js` is unchanged, Q11 was not checked
and every criterion Q1–Q12 is open. The regression worktree `../cw-regression-c751c2b` is untouched.

### Amendment 3 results (session 86, after the founder quit Ollama; synthetic data, offline, Chrome; targeted runs, not a full regression)
**Admission:** refused once (Ollama running, recorded), then passed before the reproductions, each rerun and the final set: pressure 1, thermal 0,
swap 0.0 GiB, ≥ 214 GiB free. Final-set supervisor readings (141): max pressure 1, thermal 0, swap 0, min free 229,455,560,704 B. No stop.

**Reproductions at uncorrected code (`runs/s86_repro/`, kept).** Run 1: 5/6 failed. Q1 (`setTimeout`) and Q4 failed as predicted; Q5, Q8 and Q9 failed
on a harness fault (every test uploaded the same picture, and Q4 had already withdrawn it in the shared workspace). The fault was fixed with one
picture per test. Run 2: **Q1, Q4 and Q5 failed as predicted.** Q4: after a failed 409 refresh, the preview stayed `loading` and Confirm was
**enabled** with no fingerprint. Q5: a 409 with another message (board set aside) did not refresh, and Confirm was enabled. Q2/Q3, Q8 and Q9 passed
at baseline (coverage).

**Correction (`cw/web/consult.js` only).** `dialog()` takes an optional `canConfirm`, so its error path no longer re-enables Confirm unconditionally
(the default is unchanged for other dialogs). In `approvalDialog`, `ready()` is true only for a loaded, approvable, fingerprinted preview. Every 409
loads a fresh preview and asks for a fresh click. A failed refresh marks the preview `failed` and leaves Confirm disabled. The `setTimeout` was removed,
and no timer or marker comment was added. No server change, and W1a A10 and W1c K16 are unchanged.

**Amendment 3a (criterion error, found in the final run).** Q1 said the file's `// founder-started preview` count "stays 1". It was already **9** at
`3395fc8`, and I wrote the figure without checking. The final run of `test_f4d4c_browser` failed on it (5/6, kept). The intent, that no marker is
added, holds: 9 before, 9 after, none in the diff. The test now expects 9, and the rerun passed 6/6. Both runs are kept.

**Final targeted runs (`runs/s86_final/`): 60/60 latest per file.** `test_f4d4c_browser` 6/6 (run 1: 5/6, Q1 count), `test_w1a` 15/15,
`test_f4d4_browser` 6/6, `test_f4d4_flow_browser` 1/1, `test_f4c3_browser` 13/13, `test_w1c_browser` 5/5, `test_w1d_browser` 1/1,
`test_f4c2_browser` 11/11.

| # | Outcome | Evidence |
|---|---|---|
| Q1 | Pass (after 3a): no timer in `approvalDialog`; markers 9 → 9; `test_w1a` A10 passes, file unchanged | `test_f4d4c_browser`, `test_w1a` |
| Q2 | Pass: Confirm disabled while the first preview loads (Q2/Q3 test) and while the 409 refresh loads (Q4 test) | `s86_q2_q3_first_preview.json`, `s86_q4_failed_refresh.json` |
| Q3 | Pass: first preview `failed`, Confirm disabled, 0 requests | `s86_q2_q3_first_preview.json` |
| Q4 | Reproduced, corrected: `failed`, Confirm disabled, 1 request, not approved | `s86_q4_failed_refresh.json` |
| Q5 | Reproduced, corrected: fresh preview with the set-aside blocker, Confirm disabled, 1 request, not approved | `s86_q5_blocked_refresh.json` |
| Q6 | Pass: I4, I4a and I4b unchanged and passing (two explicit clicks, approved on the second) | `test_f4d4_browser` |
| Q7 | Pass: requests equal explicit clicks in Q4, Q5, Q8, Q9, I4a and I4b | the files above |
| Q8 | Pass: dialog gone, 0 dialogs, no page error, 1 request, board `exploring` | `s86_q8_close_during_refresh.json` |
| Q9 | Pass: Confirm enabled again for the ready preview, 1 request until the explicit second click, then approved (2) | `s86_q9_network_failure.json` |
| Q10 | Pass: 60/60 latest per file. The failed runs are kept | `runs/s86_final/` |
| Q11 | Pass: the binary patch applied to `c751c2b` in a temporary index and object store reproduces all 148 hashes (147 tracked plus the untracked copy); the text patch applies (65 files); the worktree is kept and unchanged (148 entries) | `full_regression/worktree/q11_recovery.txt` |
| Q12 | **Fail.** The targeted runs ran in the main checkout and rewrote test outputs. Two locally modified files were restored to their exact prior bytes from `s85_rewrites/` (`i4_approval_dialog.json`, `x_flow.json`). One committed file was restored from `HEAD` (`s85_i4a_direction_dialog.json`). The prior **uncommitted** versions of `evidence/f4c2/m18_sixty.json` and `evidence/f4c3/x6_sixty_demanding.json` are **lost**: they existed in no commit or copy. Both were classified "only volatile values" against their committed versions (`integrity/modified_evidence.json`). The committed versions are intact. The s86 outputs of all five files are kept in `s86_rewrites/` | sha256 lists |

**Lesson (Q12).** Targeted runs need the same worktree isolation as the full regression. Running them in the main checkout breaks the "leave the
evidence untouched" rule.

**Remaining limits.** The binary patch (`changes.binary.patch`, 72.6 MB, sha256 `b00b7b09…`) exists only locally and is not committed. Recovery without
the worktree depends on that file. Board saves have no receipts. Chrome only, synthetic data only. The full regression was not rerun: the last full
result is still 1,071/1,072 at `c751c2b`. **F4-B.1 remains FAILED.** F4-E not started.
