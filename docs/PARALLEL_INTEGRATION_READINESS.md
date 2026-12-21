# CW-PARALLEL-INTEGRATION-READINESS-01: integration-readiness inventory (static source audit)

Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-INTEGRATION-READINESS-01 (instruction main `b8aaa30`, dispatch issue #53), under founder
direction `7876560` and parallel-development authority `042fd97`. **Static source reading only.** Nothing was merged, cherry-picked,
rebased, executed, syntax-checked, discovered or probed. No integrated result exists. No candidate is accepted. Every branch and PR,
including both storage alternates and all failure evidence, is preserved unchanged.

Method: all 35 remote branches were fetched read-only (all pages) and compared with `git diff`/`git merge-base` against `origin/main`
`b8aaa30`. Test methods were counted from source (`def test_` inside each new file's classes; inherited bases checked for test methods).
Review findings come from ChatGPT's recorded reviews in the handover and are not re-litigated. Dedup: no branch, PR or issue comment
for this task existed before this run.

## 1. Shared baseline fact
`git diff 2d7ad0e origin/main -- cw tests autoeval` is empty: main has changed **no product or test file** since the oldest candidate base.
All 13 areas therefore sit on the same product baseline (main product = s86 amendment 3 state). Every branch is behind main only by
docs commits (2–27).

## 2. Manifest (machine-readable)

```json
{
  "task": "CW-PARALLEL-INTEGRATION-READINESS-01",
  "main": "b8aaa30abe90641113a5d5a44891d527d5976956",
  "inventory_pin_main": {"tests": 1012, "autoeval": 66, "source": "tests/run_regression.py:25, measured s86, not re-measured"},
  "candidates": [
    {"area": "PACKAGE-FRESHNESS", "rec": "HOLD", "branch": "claude/epic-carson-qx463n", "head": "526e4e46acda463a0fe4d47133e0bf26cd7f76a9", "parent": "79c3e38d7bf6f24290e7e18d9f25640464d3c093", "pr": null, "base": "2d7ad0e45b1f37edf3d831017fe31157c5ee6f64", "files": ["cw/web/office.js"], "tests": {"tests/test_package_freshness.py": 7, "tests/test_package_freshness_browser.py": 8}, "methods": 15, "review_count": 14},
    {"area": "VERSIONS-COMPARE", "rec": "INTEGRATE_LAST", "branch": "claude/epic-carson-cadmtq", "head": "aff4bb0d5971b3d63c7c722c1fb8c7dc2a3887da", "parent": "318daa8d0f9c772e0ebc0a650d070f55de00f11a", "pr": null, "base": "0a4b564eb1d579f9365aa94b34dbda7c26471207", "files": ["cw/web/versions.js", "cw/web/app.js"], "tests": {"tests/test_versions_compare_browser.py": 24}, "methods": 24},
    {"area": "PINNED-PART-NAVIGATION", "rec": "CANDIDATE", "branch": "claude/epic-carson-hw7dz3", "head": "4d7c40117a354982f2cfb848d26d234a5155ef54", "parent": "ac74a29d9bca3874086b80c952a7028a2f25534d", "pr": null, "base": "678678f46709e5985c34dce32f0064584073f5d4", "files": ["cw/web/inline.js"], "tests": {"tests/test_parallel_pinned_nav_browser.py": 18}, "methods": 18},
    {"area": "OVERVIEW-DECISION-TRIAGE", "rec": "CANDIDATE", "branch": "claude/epic-carson-ssxsjo", "head": "aa04b87b1f42996b3a9b3e72cfee36411d6b8086", "parent": "b37d9c6745ede5911edeb235084d8dc7cf294fcf", "pr": 16, "base": "079e91c26958e7d78bbff60228bdbc75d7239b27", "files": ["cw/web/overview.js"], "tests": {"tests/test_parallel_overview_triage_browser.py": 8}, "methods": 8},
    {"area": "PRODUCTION-COVERAGE-TRACE", "rec": "CANDIDATE", "branch": "claude/epic-carson-0s9dz4", "head": "bc9f242ba8e995160b2238d7cbce12c81956da8a", "parent": "37c940ac4aabb7da2eea84e4a2ab75a374b7e5ef", "pr": 20, "base": "4b3b42f495dffeb0631d6f8c161252539834a8f3", "files": ["cw/web/production.js"], "tests": {"tests/test_parallel_production_trace_browser.py": 9}, "methods": 9},
    {"area": "TIMELINE-CHECK-TRACE", "rec": "CANDIDATE", "branch": "claude/epic-carson-24gbyz", "head": "cda81e1722a38e9f951cf04acd08ee15f73284e1", "parent": "d5a889b599f649c4949895e25785070275f0e76b", "pr": 24, "base": "1857f48b1a58c5038c5659018f6111fce7948816", "files": ["cw/web/footage.js"], "tests": {"tests/test_parallel_timeline_check_browser.py": 8}, "methods": 8},
    {"area": "STUDIO-OPERATION-LINEAGE", "rec": "CANDIDATE_TEST_DEFECT", "branch": "claude/epic-carson-7vu1e7", "head": "f778fe8d302a1b63c9c54db6ed306f618be2e5d9", "parent": "71fe471cef82eb98812d1509d0b40e5190725ba5", "pr": 28, "base": "5cbe4a8effb8d1a655fae1205dba5e8c6f2d65b8", "files": ["cw/web/studio.js"], "tests": {"tests/test_parallel_studio_lineage_browser.py": 6}, "methods": 6},
    {"area": "DIRECTION-LINK-HISTORY", "rec": "CANDIDATE", "branch": "claude/direction-link-history-02-1797809611", "head": "335743b24aea485eab54bd38f548a98173a58b25", "parent": "8f82051e8cebe186f70a49c9cc9fb6c266130142", "pr": 32, "base": "291d78022ea1d2fee624bd67e883c0f5716ecf80", "files": ["cw/web/moodlink.js", "cw/web/consult.js"], "tests": {"tests/test_parallel_direction_link_history_browser.py": 12}, "methods": 12},
    {"area": "REFERENCE-MEASUREMENT-PROVENANCE", "rec": "CANDIDATE", "branch": "claude/epic-carson-481ivw", "head": "244e65ba413bf168ea20985ff5e2dd90b5b895c6", "parent": "55f65e064624440ed3cd7ee4a0de348efd039e22", "pr": 36, "base": "a709e0bcb32b0619dedba33ad1caef13b4039530", "files": ["cw/web/app.js"], "tests": {"tests/test_parallel_reference_measurement_provenance_browser.py": 6}, "methods": 6},
    {"area": "BRAND-KNOWLEDGE-LINEAGE", "rec": "CANDIDATE", "branch": "claude/epic-carson-x99e7c", "head": "bdb1013d5f97d6599e855626fcd8b7102a7f4904", "parent": "5b30de5491558185c023213a0684ac518b9e930b", "pr": 40, "base": "701c2f6d04d2cf7d250a915bcc3872de563001ad", "files": ["cw/web/app.js"], "tests": {"tests/test_parallel_brand_knowledge_lineage_browser.py": 8}, "methods": 8},
    {"area": "STORAGE-ACCOUNTING", "rec": "FOUNDER_CHOICE", "alternates": [
      {"id": "A", "branch": "claude/epic-carson-10a9ia", "head": "e6d0c35934c6ed2f7565c414b60068f84a820f63", "pr": 44, "methods": 10},
      {"id": "B", "branch": "claude/epic-carson-c699cn", "head": "32d79a021da6ec296c7ce2d5634144cf7ae9a4b7", "pr": 45, "methods": 12}],
      "parent": "0c9ef6a5582a9e961af0cd6edb67ee1c198479c7", "base": "e8bdddc781521c372291c14576290f0efc290829", "files": ["cw/web/app.js"], "tests": {"tests/test_parallel_storage_accounting_browser.py": "10 (A) | 12 (B)"}},
    {"area": "UPLOAD-RECEIPTS", "rec": "CANDIDATE", "branch": "claude/epic-carson-69b9si", "head": "be5ca6fdc3a6f81e7c52eb7870e5fa6774985594", "parent": "17952ca57e3931ce723f8760fa436fea10bff24f", "pr": 49, "base": "bd258e590281432339e7feb6c9f6c2b83f3a2f93", "files": ["cw/web/app.js"], "tests": {"tests/test_parallel_upload_receipts_browser.py": 12}, "methods": 12},
    {"area": "PROJECT-EDIT-GUARD", "rec": "CANDIDATE", "branch": "claude/epic-carson-g0te31", "head": "4eb78d1bdaaab18854fb0695b7d6404ffe4126fa", "parent": "8b2802251f3496638c57d93fc7aa0a6bc5983e40", "pr": null, "base": "787656012d11c87e9c1ff98dfbd221115f8a5eb8", "files": ["cw/web/app.js"], "tests": {"tests/test_parallel_project_edit_guard_browser.py": 17}, "methods": 17}
  ],
  "expected_inventory_tests": {"with_storage_A": 1165, "with_storage_B": 1167, "without_freshness_A": 1150, "without_freshness_B": 1152, "autoeval": 66,
    "basis": "1012 pin + distinct new test methods counted from source; not discovered or executed"},
  "executed": 0
}
```

Every candidate is the latest corrective (-02) head the reviewer named; -01 heads are their ancestors and are not separate candidates.
"HOLD" and "FOUNDER_CHOICE" are not selected automatically.

## 3. Actionable matrix

| # | Area | Requirement / user outcome (from task records) | Product change | Unresolved findings (latest review) |
|---|------|-----------------------------------|----------------|------------------------|
| 1 | Package freshness | Work package shows current, not cached, upstream state; bridge preserved | `office.js` `workPackageView` (+137/−) | **Repeated finding, no further correction authorised:** owner nav/epoch captured at load, not mount; old attached view can dispatch under new nav. PF13 partial validation, PF16 top-level-null identity. Count: 15 methods by source vs 14 in review (`test_z_route_and_workspace_change`). |
| 2 | Versions compare | D.1 compare: exact pair, stale answers dropped, invalid answers fail visibly | `versions.js` (+126); **`app.js` shared:** `ownerWatchers`/`ownerChanged()` added beside `setWorkspace` and called in `setWorkspace` and `route()` | Cancelled nav / replaced option not exercised; same-route test uses `route()` not actual restore; workspace test not full UI switch; shape validator not exhaustive. |
| 3 | Pinned part navigation | D.3 pinned references: exact part beyond list, diagnostics, scoped | `inline.js` (+137) | DOM swap not transactional if swap throws; outer catch checks connected/open not nav/epoch; byte-count not verified. |
| 4 | Overview decision triage | W4-A overview: filter/search decisions, honest truncation | `overview.js` (+151) | Current ID grammar/routes only; not a general malformed validator; same-route redraw resets filters. |
| 5 | Production coverage trace | W4-B coverage filter and declaration history | `production.js` (+97) | `Date.parse` not strict; legacy totals assume valid shape. |
| 6 | Timeline check trace | F4-A N15–N20 plan-to-timeline check provenance | `footage.js` (+76) | Synthetic identity flags not full server snapshots; confirmed labels rely on server booleans. |
| 7 | Studio operation lineage | W3-B F7/F11/F16 op lineage, refusal wording | `studio.js` (+97) | **Static test defect:** L1 dereferences op code on nested lineage `li` (can throw). L6 needs git object `3a63246` (full clone). `linDiffOk` not leaf-exhaustive. |
| 8 | Direction link history | F4-C.3 direction ↔ board link history, read-only | `moodlink.js` (+79), `consult.js:253` (1 line) | Rapid close/reopen coalescing; old rows remain until route replaces; optional relations not exhaustive. |
| 9 | Reference measurement provenance | W1-B analysis provenance per job | `app.js` `assetPage`/`jobPanel` region (old lines ~898–960) | Request attribution not exhaustive; results doc says 7 analyses, test source implies 9 (resource plan). |
| 10 | Brand knowledge lineage | W1a/F2-B decision/fact lineage | `app.js` `brandPage`/`decisionsSection`/`factsSection` (~514–564) | ms truncation in chronology; combined label can say "same"; L4 attribution includes initial GET. |
| 11 | Storage accounting | W1c R5/R6 honest storage totals | `app.js` `storagePage` (~1108–1135), A and B identical region | **Two duplicate executions, both residuals.** A: cross-project IDs only from valid projects; equal-count/different-bytes branch requires complete. B: same equal-count gap; partial sum unlabeled; S11 asserts despite overflow. Path-like names unchecked in both. |
| 12 | Upload receipts | W1b/W1.5 upload receipts matched to assets | `app.js` `referencesPage`/`assetCard` (~806–838) | Bidi controls (U+202E) kept; path-like text not sanitised; non-array assets fail earlier. |
| 13 | Project edit guard | W1a A4/A7, W1.5 W4/W8/W12, W1f F11/R1: no silent loss or duplicate save | `app.js` `projectEditPage` (~689–714) | Prompts and settlement timing untested; uncertain outcome retry only after fresh route (no idempotency); shared guard dialog unchanged. |

All 13 also edit `docs/PROGRESS.md` and `docs/AGENT_HANDOVER.md` on their branches and add one `docs/PARALLEL_*.md`.

## 4. Overlap and conflict classification (without execution)

**True source-level conflicts**
- Storage A vs B: same file region of `app.js`, same new test file name and same `docs/PARALLEL_STORAGE_ACCOUNTING.md`. Mutually exclusive.
- `docs/PROGRESS.md` and `docs/AGENT_HANDOVER.md`: every branch edits both from older bases while main kept changing them. Certain text
  conflicts. Policy needed before any rehearsal: take main's versions and drop branch copies (branch reports stay on their branches).

**Same-file, non-overlapping hunks (textual merge expected clean, semantic check still needed)**
- `cw/web/app.js` touched by 6 areas (storage counted once). Old-line regions: VC 129–137 and 319 (shared); brand 514–564;
  project edit 689–714; upload 806–838; reference 898–960; storage 1108–1135. Nearest pair is upload (ends ~838) and reference
  (starts ~898): about 60 lines apart, no shared context lines.
- `tests/run_regression.py:25` pin: no candidate changes it; the combined change must be one explicit edit after discovery.

**Semantic dependency risk (shared router/owner state)**
- Only VC changes shared code: `ownerChanged()` runs synchronously in `setWorkspace` (after `formDirty=false`, `guards=[]`) and in `route()`
  right after `++state.nav`. Listeners are try/caught and only invalidate the versions comparison. Project edit, freshness, direction,
  pinned and VC each capture `state.nav`/`state.wsEpoch` locally; none depends on another's code. Risk: low but unverified, so VC goes last.
- Project edit guard adds form-local `input`/`change` listeners that keep this form from setting the broad `formDirty` flag; any other page
  is unaffected by source, but the global leave-guard behaviour must be re-run (W1.5 cross-workspace tests).
- Direction history inserts into `Consult.render` at `consult.js:253`, the file corrected by F4-D.4 amendment 3 (`a9b7f0e`, pending
  review, Q12 FAILED). It does not touch the Confirm/409 path.

**Unique-file, no overlap:** office.js, versions.js, inline.js, overview.js, production.js, footage.js, studio.js, moodlink.js each have
exactly one candidate.

**Static guards checked (source, not run):** added lines in all 14 heads contain none of the W1a A10 forbidden patterns (`setTimeout`,
`setInterval`, `Math.random`, `typing`, `fake`, `lorem`, `requestAnimationFrame`, `@keyframes`, `animation:`, `insertAdjacentHTML`).
Whole-file count assertions in new tests (`office.js`, `overview.js`, `moodlink.js`/`consult.js`, `app.js brandLineage(`) count only
strings each candidate alone owns, so combining them should not break them. Inherited bases (`test_f4c3_browser.Base`, `test_f4c2_browser.Base`,
`test_f4d3r_repro_browser.Base`, `test_w1b.Base`) hold no test methods, so counts are not inflated.

## 5. Recommended isolated integration-rehearsal order (proposal)
Lowest risk first; one candidate per step; run that step's targeted group before the next.
1. Timeline check (footage.js) 2. Production trace (production.js) 3. Overview triage (overview.js) 4. Pinned navigation (inline.js)
5. Direction history (moodlink.js + consult.js) 6. Studio lineage (studio.js, after the L1 test defect is resolved or recorded as known)
7. Project edit guard 8. Upload receipts 9. Reference provenance 10. Brand lineage 11. Storage (after founder choice)
12. Versions compare last (shared router hooks). Package freshness: held out unless the founder decides otherwise (unresolved repeated finding).

Value note: project edit guard (silent data loss) and storage/upload honesty are the highest user-trust items, but rehearsal order is
by integration risk, not value.

## 6. Targeted test groups (to be fixed in criteria before any admitted run)
Per step: the new test file(s) plus the existing files for the touched module and borrowed fixtures:
- footage.js → `test_f4a`, `test_f4a_browser`; production.js → `test_w4b`, `test_w4b_browser`, `test_w4b_closeout`;
  overview.js → `test_w4a`, `test_w4a_browser`; inline.js → `test_f4d3`, `test_f4d3_browser`, `test_f4d3r*`, `test_f4d4_flow_browser`;
  consult.js/moodlink.js → `test_f4c3`, `test_f4c3_browser`, `test_f4c_final_browser`, `test_f4d4*`, `test_f4d4c_browser`;
  studio.js → `test_w3b`, `test_w3b_browser`, `test_w3c*`; office.js → `test_w2a*`, `test_w2b*`;
  versions.js + app.js router → `test_f4d1*`, `test_f4d2*`, `test_w1_5`, `test_w1_5_browser`;
  app.js pages → `test_w1a` (A10 static scan, always), `test_w1b`, `test_w1b_browser`, `test_w1c`, `test_w1c_browser`, `test_w1_5*`, `test_w1f`.
- Combined: discovery count must equal the expected inventory in §2 before any pin edit; then the full regression only as a separate
  founder gate (not authorised now).

## 7. Exact blockers for admitted verification
1. **No execution venue.** Mac regression and SUPPLEMENT-02 are BLOCKED; zero Mac use. Browser tests are bound to the macOS Chrome path
   (`tests/harness.py:14`). The `test_f4c3_browser`, `test_f4c2_browser`, `test_f4d3_browser` bases and the project-edit test have no
   Chrome skip, so on Linux they would error, and the others would skip. A skip is not a pass. Using the cloud Chromium would need a
   test-harness change, which needs founder approval.
2. **Q12 evidence-write isolation** is unresolved: targeted runs in the main checkout lost volatile evidence. Any run must use an isolated
   worktree with the evidence-write map (`CW-REGRESSION-EVIDENCE-MAP-02`).
3. **Storage A/B** needs a founder choice (or "neither").
4. **Package freshness** has an unresolved repeated finding with no correction authorised. Founder decides: hold or include as known-limited.
5. **Studio L1** static test defect: it needs a bounded test-only fix or a pre-registered known failure.
6. Media fixtures: W1b-based tests (reference provenance, upload receipts) use ffmpeg-generated media. Reference provenance implies about
   9 analyses (not 7), so plan its resource admission on that.
7. Studio L6 requires main object `3a63246` in local history (no shallow clone).

## 8. Highest-value next concrete bounded step
Not a feature. **Proposed (needs authorisation; this task forbids it):** one source-only integration-rehearsal branch from latest main that
applies the 11 unambiguous candidates in the §5 order, keeps main's PROGRESS/HANDOVER, adds no new code, and records each step's textual
result. It would run no tests and would not change the pin until discovery is admitted. It cannot be verified until blockers 1–2 are
resolved. Blockers 3–5 need founder decisions first. With no venue, a rehearsal adds review load without evidence. So the gating item is
the founder's execution-venue decision (Mac admission with worktree isolation, or an approved cloud-Chromium harness path).

## 9. Gates that remain failed or open
Q12 FAILED; F4-B.1 FAILED; historical regression `c751c2b` 1,071/1,072 FAILED; Mac regression and SUPPLEMENT-02 BLOCKED; F4-E not
authorised; all 13 parallel candidates UNTESTED and not accepted. No merge or release.

## 10. Cost and resources
Included Claude allowance only; $0 additional; no Mac; no execution of any kind; no services. Read-only `git fetch` of the 35 permitted
remote branches. Limitations: line regions come from `git diff -U0` hunk headers, not a merge attempt. "Clean textual merge expected" is
an inference. Test counts are source counts, not discovery.
