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

**Session 83 results (partial; the final targeted set was still running at commit time).** Admission passed at resume and before the final set
(`admission.jsonl`). R1 `test_f4d3r_browser` 8/8 (`runs/d3r/`). Reproductions at `56f7f43` failed as predicted (`runs/repro/`,
`repro_at_56f7f43/`); after corrections `test_f4d4_repro` 3/3, `test_f4d4_repro_browser` 3/3, `test_f4d4` 16/16, `test_f4d4_browser` 4/4,
`test_f4d4_flow_browser` 1/1 (X1–X20, `x_flow.json`). Rehearsal M1–M12: 4/4 on the fifth run (four harness-failure runs kept;
`rehearsal/v22…v27.json`, `docs/V23_MIGRATION.md`). Final set (`runs/final/`, first runs kept): failed **only through test adaptation defects, no
product defect found**: `test_f4c3` (Y12 table list lacked `edit_receipts`), `test_f4c3_browser` (board `decide` helper not adapted), `test_w1_5`
(adapted a site that runs the old W1e server, which has no preview route; reverted), `test_w2a`, `test_w4c` (table lists), `test_f4a` (helper
returned the body, not a status pair; same fix applied before their runs to `test_w4b`, `test_w4b_closeout`). Each is corrected; **the corrected
files have not been rerun yet**. Passed in the final set: all others completed before the commit. Not yet run: `test_w4b_closeout` and the four
W-series browser files (running). Limits: board saves have no receipts (honest "outcome unknown" only); domain-level `fingerprint=None` path for
fixtures; `tests/capture_w1c_evidence.py` not adapted. R2: 261/261 stays "last complete targeted runs at D.3R". R3: D.3R dev runs remain in
`evidence/f4d3r/runs/dev/`. Full regression not run (separate gate).
