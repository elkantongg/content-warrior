# CW-CLOUD-INTEGRATION-HARNESS-01: isolated cloud verification harness compatibility package (source only, UNTESTED)

Instruction: `docs/AGENT_HANDOVER.md` § CW-CLOUD-INTEGRATION-HARNESS-01 at main `52b4a2491ac957f8179c9ed5ffaedc94537c9692` (dispatch issue #57).
Founder authority recorded there: design/preregistration and authoring only, $0 additional cost, zero Mac, zero execution, no merge.
Branch `claude/epic-carson-cx36l4` from immutable rehearsal receipt `c2ee0aaed0490595a3d0ba51a4b5bacee82b705f`
(source `84210688bef6126811989a7ed9b2b8453d8f7672`, draft PR #56). Dedup: no branch, PR or receipt for this task existed before this run.

**Nothing is executed in this package**: no tests, discovery, syntax check, CI, install, download, browser, ffmpeg, resource probe or inference.

## 1. Immutable references (fixed before authoring)
- Candidate manifest and criteria map: PR #54 exact head `d3a62b12c76ed943b1c6422b9395a4d9afae969f`, `docs/PARALLEL_INTEGRATION_READINESS.md`
  §2 (candidate heads/bases), §6 (targeted test groups), §7 (blockers). Per-candidate criteria stay on their immutable candidate branches as
  listed there; they are referenced, not copied (stale coordination docs are not imported).
- Integrated product/tests: `c2ee0aa` (`docs/PARALLEL_INTEGRATION_REHEARSAL.md`). Original pin `tests/run_regression.py` SUITES (1012, 66).
  Projected static inventory 1,134 main + 66 autoeval (not discovered).
- Lessons only (not accepted code, not resumed): CW-CLOUD-SUPPLEMENT-01 report `69bd2b319ab81e3e00884fb00c307b223d8f90c4`, ChatGPT review
  `9370434`, SUPPLEMENT-02 admission BLOCKED `8a2c256b46b136321232234a22a7a9c1aa0b799a` (`docs/CLOUD_SUPPLEMENT_ACCEPTANCE.md` §7 there).

## 2. Design rules (H1–H14)
- **H1 Separate path.** All new code lives in `cloudharness/` (outside `tests/` and `autoeval/`, so it is not in either discovery root and
  cannot change the 1,012/66 pin or the 1,134 projection). No original file under `cw/`, `tests/`, `autoeval/`, `evidence/`, `experiments/`
  changes.
- **H2 Explicit opt-in.** Nothing runs on import. The entrypoint requires `CW_CLOUD_HARNESS=1` *and* a signed-off admission record file *and*
  the module constant `EXECUTION_AUTHORISED`, which this package ships as `False`. Any one missing → refusal. Flipping it needs a separately
  approved commit.
- **H3 Default refusal.** Every admission check returns a named refusal unless a positive, well-formed, finite reading proves the condition.
  Unknown, unreadable, `None`, NaN, ±inf, negative, zero-where-impossible, bool-as-number, string numerals and inconsistent readings refuse.
- **H4 Entitlement.** $0 incremental cost needs an independently verified entitlement record (who verified, when, source, `overage_possible`
  false, finite included allowance ≥ planned budget). It cannot be inferred from the environment; absent → refuse (SUPPLEMENT-02 lesson).
- **H5 Whole-job ceilings.** CPU (cores), memory (bytes, aggregate for all descendants), storage (bytes across *every* write root: evidence,
  scratch, temp, browser profiles, checkout) and wall time must each come from an *enforcing* source (named mechanism, enforced = true, finite
  limit) ≤ the plan cap. A sampled stop or `df` sanity floor is not enforcement; host `df` is never a ceiling.
- **H6 Trusted browser.** The browser is a regular, non-symlink, executable ELF file at an absolute path, not under any write root, whose
  SHA-256 and reported version equal a pinned trust record. Missing, symlink, non-ELF (e.g. the macOS path), hash or version mismatch → refuse.
  No fallback to `tests/harness.py:14` Mac Chrome and no PATH search.
- **H7 Platform.** Only `linux` with `/proc` start ticks and `os.pidfd_open` available. Other platforms refuse; no Linux/Mac equivalence claim.
  Thermal is recorded as `unavailable` (non-equivalent); a zero/fake thermal value is refused, never substituted.
- **H8 Evidence isolation.** A fresh, empty, absolute evidence root and fresh scratch/temp/profile roots, all created by the run, pairwise
  non-overlapping, none inside the original checkout's `evidence/`, `tests/`, `cw/`, `autoeval/`, none a symlink or containing a symlink
  component, and every write target resolved under its root (no `..` escape). Q12 lesson: the original checkout is never a write root.
- **H9 Fixture provenance.** Each fixture has a manifest entry (relative path, SHA-256, generator, generator version, ground-truth hash). Files
  are generated in fresh storage only; any missing/extra/mismatched file refuses. Real/client media are never fixtures.
- **H10 Process identity (prior finding 2).** Identity = (pid, full `/proc/<pid>/stat` start tick, boot id) and signalling only via a pidfd
  opened while that identity matched; same-second or same-pid different-tick processes are foreign and spared. No ps whole-second identity,
  no check-then-kill by pid.
- **H11 Watchdog (prior finding 2).** Child success requires a final acknowledgement from a live watchdog; watchdog death, lost/late ack or
  guard write failure → run outcome `failed_closed`, never success, even if the child exited 0.
- **H12 Strict summary (prior finding 3).** Accept only exact expected == discovered == run, with expected bound to a declared inventory
  digest, and zero failures, errors, skips, expected failures, unexpected successes, load errors, exit 0, verified ending. Malformed/missing
  fields → recorded refusal, never an exception. A non-clean suite stops every later suite.
- **H13 No automatic execution or fallback.** No subprocess, browser, network or filesystem write outside the fresh roots happens in admission;
  the run plan is data. Refusal never falls back to Mac, to the original harness, to skipping, or to a smaller suite counted as coverage.
- **H14 Adapter binding.** If (later) admitted, the browser path is bound by setting `harness.CHROME` in the child process before `cdp` is
  imported (both read the module attribute). Original harness files stay byte-identical. Tests that cannot faithfully run (listed in §4) make
  the run BLOCKED, not skipped.

## 3. Source-review criteria (fixed before authoring; reviewed statically by ChatGPT, nothing executed here)
| # | Criterion |
|---|-----------|
| C0 | This criteria commit precedes every `cloudharness/` file. |
| C1 | `git diff c2ee0aa <head> -- cw tests autoeval evidence experiments` is empty (original blobs byte-identical, pin 1012/66 unchanged). |
| C2 | No file under `.github/`, no install/requirements, no host configuration, no new service. |
| C3 | `EXECUTION_AUTHORISED = False`; entrypoint refuses with opt-in unset, with opt-in set but no admission record, and with all present. |
| C4 | Each H3–H12 condition maps to a named refusal code in `cloudharness/admission.py` and at least one authored synthetic test. |
| C5 | Authored tests cover: unset/invalid metrics (None, NaN, inf, negative, zero, bool, string); missing quota/entitlement and overage possible; sampled-not-enforced ceilings; untrusted/missing/symlink/non-ELF/Mac browser, hash/version mismatch; unsupported platform; evidence overlap, symlink, `..` escape, non-empty root, root inside checkout; fixture missing/extra/hash mismatch; identity same-second/different tick; watchdog death and missing ack; strict summary cases; preservation (original paths unchanged, no fallback); and that admission performs no subprocess or write. |
| C6 | Authored tests use only stdlib and synthetic temp inputs, never a real browser, ffmpeg, real suite or network, and never signal a real pid. |
| C7 | The doc states which real suites cannot faithfully run and the fixture/FFmpeg prerequisites. |
| C8 | Receipt records exact SHAs, changed paths, blob invariance, limitations and **0 executed tests**. |

## 4. Real suites that cannot faithfully run under the cloud adapter (static, from repo evidence)
- `cw.resources` admission tests and `tests/supervise.py` / `tests/check_supervisor.py` / `tests/run_regression.py` readings are macOS
  (`memory_pressure`, thermal level, swap via `sysctl`/`vm_stat`). Under Linux they are a separate contract, not the Mac gate; their Mac
  results are not reproduced by this adapter.
- `test_f4c_final` needs the supervisor in-process (SUPPLEMENT-01 §4 finding); not covered by this adapter → BLOCKED until classified.
- Browser suites (31 files incl. 6 new parallel browser tests) depend on Chrome via `harness.CHROME`; `test_f4c3_browser`, `test_f4c2_browser`,
  `test_f4d3_browser` and project-edit have no skip and would error without H14 binding; others would skip, which H12 refuses.
- Studio L1 static test defect, freshness and storage A/B are held and not in any plan.
- Fixtures: W1b-based and F4-A/F4-C media tests generate media with ffmpeg (`test_f4a`, `test_f4b1r`, `test_f4c1`, `test_f4c1r`, `test_f4c2`,
  `test_f4c3`, reference provenance ~9 analyses, upload receipts). A trusted ffmpeg binary record (same rule as H6) and H9 manifest are
  prerequisites; F4-B.0 real-footage tests need founder media and cannot run in cloud.
- `test_w3b*` lineage L6 needs git object `3a63246` (full clone).

## 5. Results (receipt; static only, 0 tests executed)
Commits: criteria `8b69c04cd536c64c9e2d458c452dfdcfad6cea45` → source + authored tests `3be83d637ed5855f8b24ba11731620c8169832e1` → this receipt.
Changed paths: `docs/CLOUD_INTEGRATION_HARNESS_ACCEPTANCE.md`, `cloudharness/admission.py`, `cloudharness/run_cloud.py`,
`cloudharness/test_cloud_admission.py`, `docs/PROGRESS.md`, `docs/AGENT_HANDOVER.md` (Claude section).

| # | Static result (author's reading; not verified by execution) |
|---|---|
| C0 | Met: `8b69c04` precedes the first `cloudharness/` commit. |
| C1 | Met: `git diff --stat c2ee0aa 3be83d6 -- cw tests autoeval evidence experiments .github` empty. Pin 1012/66 unchanged. |
| C2 | Met: no `.github/`, requirements, install, host config or service. |
| C3 | Authored: `EXECUTION_AUTHORISED = False`; `decide` adds `entry:execution_not_authorised` whatever else passes; `main` returns 2. |
| C4 | Authored: refusal codes for H3 metric, H4 entitlement, H5 ceiling, H6 browser, H7 platform, H8 roots/write targets, H9 fixtures, H10 identity, H11 run outcome, H12 summary/suites. |
| C5 | Authored: 49 test methods in 13 classes (`test_cloud_admission.py`) covering every listed case. **Not run**; may contain defects. |
| C6 | Authored: stdlib + temp dirs; stand-in "browser" is header bytes never executed; process/write guard test patches `subprocess`, `os.kill`, `open`. |
| C7 | Met: §4. |
| C8 | Met by this section. |

**Limitations.** Nothing executed: no syntax check, discovery or test run, so authored code and tests are unverified. The contract checks
*supplied* readings; it does not measure them, enforce ceilings, create cgroups/tmpfs, open pidfds or run a watchdog: those mechanisms
(H5, H10, H11 enforcement) remain unimplemented and are prerequisites for any runner. `child_bootstrap` (H14) is not called and assumes
`tests/` on `sys.path` in a future child. The real-suite runner, inventory digest binding to discovery, trusted ffmpeg record and fixture
generator are not written. Entitlement/no-overage remains unestablished (SUPPLEMENT-02 finding stands). No Linux/Mac equivalence. Held:
freshness, storage A/B, Studio. Q12, F4-B.1, historical regression FAILED; second Mac regression and SUPPLEMENT-02 BLOCKED; no F4-E, no merge.

## 6. CW-CLOUD-INTEGRATION-HARNESS-02: one bounded source-only correction (criteria fixed before source)
Instruction: `docs/AGENT_HANDOVER.md` § CW-CLOUD-INTEGRATION-HARNESS-02 at main `246d074c8889f0a26801df0d25458715ef36d713` (dispatch #59),
answering the ChatGPT review of PR #58 head `7f7acebbb322d3f225b7e835b446c63a2ef0f01e`. Branch `claude/epic-carson-hn76pj` from that exact
head (main product not merged). Scope: the three `cloudharness/` files and this document only. Execution stays disabled; no runner, no
fallback, **0 tests, syntax checks or discovery executed**. Dedup: no claim, branch or PR for -02 existed before this run.

| # | Correction criterion (static review; authored tests named in receipt) |
|---|---|
| R0 | This criteria commit precedes every `cloudharness/` change; C1/C2 still hold against `c2ee0aa` (original cw/tests/autoeval/evidence/experiments/.github blobs unchanged). |
| R1 | `decide`: when opt-in is unset or execution is not authorised, it returns named refusals **without opening, stat-ing or parsing** the supplied record path. Only opt-in + authorised (tests only) reads it, size-capped. |
| R2 | Null, non-object, oversize, undecodable or deeply nested record → named refusal (`record:missing` / `entry:admission_record_unreadable`), never admission. Any unexpected exception inside an admission check becomes `<area>:check_error`; `decide`, `admit`, `summary_refusals`, `suites_outcome` never raise on malformed input. |
| R3 | Blank/whitespace `approval_ref` refuses. Numbers: bool, str, NaN, ±inf, ints/floats above a fixed bound (`MAX_NUMBER`) refuse without overflow; integer-only fields refuse floats. |
| R4 | Fixed plan schema: `caps` and `ceilings` have exactly the four ceiling keys; `metric_maxima` exactly `REQUIRED_METRICS`; `readings` exactly `REQUIRED_METRICS` + `thermal`; extra/missing keys refuse. Mechanisms are normalised and must be in a per-ceiling allowlist. Storage `covers` must be a list of strings equal to the full declared write coverage (`evidence`, `scratch`, `temp`, `profiles`, `checkout`, `fixtures`); nested/unhashable values refuse without raising. |
| R5 | Schema validity is separated from trust: `schema_refusals` checks shape; `admit` additionally returns `trust:entitlement_unverified` and `trust:enforcement_unverified` because no independent verifier exists. A schema-valid self-described record therefore never admits. **BLOCKED** prerequisite: an independently verifiable entitlement and enforcement proof source (not created here). |
| R6 | Browser path: absolute, no `..`, no symlink in any component, realpath equal to path, regular, executable, not group/other-writable (file or parent), not inside any write root by canonical comparison, Mac path refused canonically; trust record needs 64-char lowercase hex SHA-256 and non-empty version; reported version must be an equal string; I/O errors → `browser:unreadable`. Documented as a stand-in check, not binary signing trust, and with no TOCTOU guarantee. |
| R7 | Roots: exact key set; missing path components, I/O errors and unreadable dirs refuse (symlink-component check fails closed); overlap uses canonical paths and (st_dev, st_ino) to catch aliases; checkout compared canonically. `write_target_ok` never raises. |
| R8 | Fixtures: root canonical (absolute, no `..`, no symlink component, directory, not group/other-writable), outside checkout and every write root, and `fixtures` in storage `covers`. Entries have exactly the six keys; path a unique canonical relative POSIX path; both digests 64-char lowercase hex; generator/version must be in a supplied immutable allowlist (shipped empty → `unknown_provenance`, BLOCKED until a generator exists). Symlinks or non-regular files anywhere under the root, undeclared files, missing or mismatched files refuse; files are opened without following symlinks; I/O errors refuse. No media generated. |
| R9 | Identity: both tuples validated symmetrically: pid int > 0, start tick int ≥ 0, boot id non-empty str; bool/float never equal ints. |
| R10 | `run_outcome` passes only on an exact `int` 0 exit (0.0, False, "0" fail). Its watchdog/ack booleans are supplied values, documented as not evidence of a real watchdog. |
| R11 | Summary: expected digest must be 64-char lowercase hex and equal the summary's; exit exact int 0; unknown summary keys refuse. `suites_outcome` validates the plan (non-empty list of (unique non-empty suite, positive int, hex digest)) and binds it to `EXPECTED_PLAN_DIGEST` (shipped `None` → `plan:unbound`, BLOCKED until a discovered immutable inventory is approved); malformed plan or extra summaries → every suite not started. |
| R12 | Authored stdlib synthetic tests for each finding above, the disabled path performing no read/process/write, and preservation; existing assertions changed only where the contract changed. Expected counts recorded; 0 executed. |

### 6.1 Results (receipt; static only, 0 tests executed)
Commits on `claude/epic-carson-hn76pj` (parent `7f7acebbb322d3f225b7e835b446c63a2ef0f01e`): criteria `5fff228a8264388d562a3801f2d1323335757f86`
→ source + authored tests `93eb2bcecb69478392a2aaa3a00b5e05dc926f52` → this receipt. Changed paths: `cloudharness/admission.py`,
`cloudharness/run_cloud.py`, `cloudharness/test_cloud_admission.py`, this document, `docs/PROGRESS.md`, `docs/AGENT_HANDOVER.md` (Claude section).
`git diff c2ee0aa <head> -- cw tests autoeval evidence experiments .github` empty (original blobs and pin 1012/66 unchanged).

| # | Static result (author's reading; not verified by execution) |
|---|---|
| R0 | Met: `5fff228` precedes `93eb2bc`; C1/C2 hold. |
| R1 | Authored: `decide` returns before any open/stat/parse unless opt-in and `authorised is True`; test `test_disabled_path_does_not_inspect_record`. |
| R2 | Authored: `_load_record` (1 MiB cap, catches all decode/nesting errors), `admit(None)` → `record:missing`, `_guard` → `<area>:check_error`, `decide`/`suites_outcome` wrapped. |
| R3 | Authored: `finite_number` with `MAX_NUMBER` (no float conversion of ints), `nonblank(approval_ref)`, `strict_int`. |
| R4 | Authored: exact-key schemas, `MECHANISMS` allowlist (normalised), `STORAGE_COVERAGE` incl. checkout/fixtures. |
| R5 | Authored; **BLOCKED** for real admission: `admit` always appends `TRUST_UNVERIFIED`. Prerequisite: an independently verifiable entitlement/enforcement proof source. |
| R6 | Authored: canonical browser checks, `browser:unreadable`, `O_NOFOLLOW`. Stand-in only; no signing trust, no TOCTOU guarantee. |
| R7 | Authored: `canonical_dir`, fail-closed `_symlink_component`, inode overlap, `write_target_ok` never raises. Bind-mount aliases with distinct inodes are not detectable here. |
| R8 | Authored; generator provenance **BLOCKED** (`FIXTURE_GENERATORS = {}`) until a fixture generator exists. |
| R9–R10 | Authored: symmetric strict identity; exact `int` 0 exit; booleans documented as not evidence. |
| R11 | Authored; plan binding **BLOCKED** (`EXPECTED_PLAN_DIGEST = None`) until a discovered immutable inventory is approved. |
| R12 | Authored: 68 test methods in 13 classes (was 49). **Not run**; may contain defects. Changed contract assertions: valid record now = schema-valid + trust refusals; metrics need three PSI keys; mechanism names; fixture escape code; summary digests 64-hex; `suites_outcome` takes an expected plan digest. |

**Limitations.** Nothing executed (no syntax check, discovery or test), so the correction and its tests are unverified. Still no runner,
cgroup/tmpfs/pidfd/watchdog enforcement, entitlement verifier, fixture generator, trusted ffmpeg record or discovered inventory. Execution
disabled. Q12, F4-B.1 and historical regression FAILED; second Mac regression and SUPPLEMENT-02 BLOCKED; no F4-E, no merge.
