# W4-B End-to-end production — acceptance

**Baseline** `2421840` (W4-A accepted for its fixture-verified scope; U1–U10 pass, regression 316/316; its disclosed limitations
stand). The audit, scope and criteria below were committed **before** any W4-B code. They are not to be changed after results
are seen.

## Audit (session 35; code read against VIDEO_REQUIREMENTS D1–D8, CP7, workflow requirements 1–9)
Each step of a production exists and is verified on its own: plan shot list with stable shot ids carried across plan numbers
(W1d), office tasks (W2-A/B), Resolve binding, imported assets with Resolve import metadata (fps, frames), `build_timeline`
(creates a new timeline only), explicit ops, renders verified with ffprobe/ffmpeg before an immutable `edit_deliverables`
row exists (W3-B), targeted editing proposals (W3-C), a read-only overview (W4-A). The gaps are between them:

| # | Finding (observed in code) | Effect |
|---|---|---|
| B1 | A shot's `assets` is free text. No record links a shot to footage the Resolve project actually holds. | "Which shots have footage?" has no answer in CW. |
| B2 | Missing footage is not derivable: office `footage_capture` reads "no record type in the app yet". | Missing material is found only by the founder's memory. |
| B3 | Assembly from a plan exists only as a hand-typed `build_timeline` segment list; no record says which shot a segment serves. | An assembled timeline cannot be traced back to the plan. |
| B4 | A verified render is a technical fact only. No record says which intended deliverable it is for, whether it passed creative review, whether it is accepted, or whether it was delivered. Overview says "none is accepted unless you decide so" (W4-A G6) — there is no way to decide. | D8 states (editing, rendering, verification, review, acceptance, delivery) are not separable; final approval cannot be recorded. |
| B5 | No stale-approval rule for outputs; no rejection memory for outputs; no notion of a previously accepted output. | An approval could silently carry to a different render or a changed specification. |
| B6 | `…/deliverables/{id}/download` reads the whole file into memory and serves any verified render, accepted or not, with no integrity re-check. | Resource cost; a corrupted or unaccepted file could be handed out as final. |
| B7 | W4-A limitation: the active project survives a restart only if the last route named it. | Reload after *Brand knowledge* shows the first project. |
| B8 | Overview lists (`LIMIT 50`) and state-of-play pending editing proposals (`LIMIT 50`) / reconciliation blockers (`LIMIT 20`) are cut silently. | A pending decision could be hidden without notice. |

## Scope (NOW)
Reuse, do not duplicate: Resolve stays the timeline and renderer; assembly executes through `Editing.execute` (`build_timeline`);
renders are the existing verified `edit_deliverables`; tasks are office tasks; shots are plan shots. **Schema v13** adds only
the founder's production records:
1. `footage_links` — founder declaration: shot (of the reference plan) ↔ imported asset range (src_in/src_out frames). Append
   with withdrawal; one active link per shot. Labelled *founder-declared; CW has not inspected the content*.
2. `production_assemblies` — immutable: reference plan id/number/revision, shot → link → segment mapping, gaps, the
   `build_timeline` op id, the new timeline name, optional office task.
3. `output_decisions` — append-only log per render: `assigned` (intended deliverable + spec digest), `review_approved`,
   `changes_requested` (note required), `accepted` (with editable source identity: Resolve project, timeline, revision, file
   sha256), `delivered`, `integrity_failed`. State is derived; superseded acceptances are derived, never rewritten.
4. `workspace_ui.active_project` (B7).

**Reference plan** = the latest approved plan, else the latest draft (stated in every response). **Intended deliverable** = the
reference plan's planned output `final_export` (its aspect and target length are the spec). With no plan, `final_export` can
still be assigned with spec "not declared" (flexible entry; footage-first and existing-edit scenarios).

Pages: `#/production` (project-scoped, sidebar *Production*), overview production section, state-of-play items
`footage_capture` and `final_approval` and pending entries **only when W4-B records exist** (W2-A A6 fixture stays exact).
Local delivery: `GET …/production/outputs/{ed}/download` streams an **accepted** output in chunks after a fresh sha256 check.

Out of scope: real footage, live Resolve, rendering on real projects, bridge changes, external/phone transfer, AI, W2-C,
W4-C/D, still preview, multiple formats per project (the planning catalogue has one `final_export`; adding variants is a
planning change left for a founder decision).

## Criteria (fixture / FAKE Resolve; prove CW logic only)
| ID | Criterion (pass condition) |
|----|----------------------------|
| P1 | **Traceability.** For a project journey, `GET …/production` returns: shot → active footage link → asset (with Resolve import metadata from CW's own `import_assets` records) ; assembly → plan id/number/revision → segment per shot → `edit_ops` id (op `build_timeline`, status done) → timeline; render → deliverable → every decision in order; schedule tasks naming each shot; office tasks linked to assemblies/ops/renders. Every id shown exists in its table for this brand and project. |
| P2 | **Missing footage, no invented understanding.** Coverage per shot of the reference plan is exactly one of `covered`, `missing` (no link), `stale` (shot changed since linking: digest of scene/framing/movement/subject/duration differs), `unavailable` (asset not imported into this binding per CW records), `out_of_range` (src_out > Resolve's frame count for the asset). Totals equal the shot list. No response field asserts that footage content matches a shot; each link carries the founder-declared label. The production module decodes no media (source guard: no ffmpeg/ffprobe/subprocess). |
| P3 | **Supervised assembly.** Preview is deterministic (same records → same `digest`), orders segments by script scene order then shot order, uses only `covered` shots and lists every other shot as a gap with its reason. Assemble requires `{timeline, preview_digest}`; a digest that no longer matches → 409 with the new preview and nothing sent; an existing timeline name → refused; zero segments → refused. Success creates exactly one `build_timeline` op through `Editing.execute` and one assembly record. A second assembly after a link change goes to a new timeline; the first assembly record, op and timeline remain. |
| P4 | **Distinct states.** Out-of-order transitions are refused (409): review before assignment, acceptance before an approved review, delivery before acceptance. A render op that failed verification has no deliverable and cannot be assigned (404). The production response lists, per render, separate fields for editing source (timeline, revision), rendering (op status), technical verification (checks), intended deliverable, creative review, acceptance and deliveries. |
| P5 | **Stale approvals.** An approved review is bound to its render id and the spec digest at review. After the approved reference plan changes the `final_export` spec, the review is reported `stale` and acceptance is refused (409) until a new review. An approval of render R1 never applies to render R2. A footage link becomes `stale` when its shot changes (P2) and is excluded from assembly. |
| P6 | **Rejected deliverables.** `changes_requested` (note required) on render R for deliverable D is final for (R, D): later review approval or acceptance of R for D → 409; a new render can be assigned, reviewed and accepted. The rejection and its note stay listed. |
| P7 | **Preservation.** Accepting R2 for D while R1 is accepted reports R1 `superseded`; R1's decisions, deliverable row and file remain unchanged (sha256 equal) and downloadable, labelled superseded. `output_decisions`, `production_assemblies` and `footage_links` (except setting `withdrawn_at` once) reject UPDATE/DELETE by trigger. Each acceptance records the Resolve project, timeline and revision of its render (editable source identity). |
| P8 | **Local delivery.** Download of an accepted (current or superseded) output returns the exact bytes (sha256 equal) as an attachment, streamed in bounded chunks (no whole-file read; source guard), and appends one `delivered` decision. Unaccepted render → 409. A file whose sha256 no longer matches → 409, nothing sent, one `integrity_failed` decision recorded, and acceptance of that render is refused too. No external or network transfer code exists in the module (source guard). |
| P9 | **Authority and isolation.** Every production endpoint for another workspace's project, or a render/link/assembly id of another project → 404. A footage link to an asset not imported into this project's binding → 409. Decisions are founder-only (no AI path, no runtime import; source guard). Locked plan items and existing W3-C gates are untouched (W3-C tests unchanged and passing). |
| P10 | **Integration corrections.** (a) After visiting project P then a non-project page (*Brand knowledge*), a full reload shows P in the project context and sidebar links (server-side `active_project`); a project of another workspace is never stored for it (validated). (b) Overview lists and state-of-play pending/blocker lists report `truncated` counts when cut, and a visible "N more not shown" entry; nothing is cut silently (fixture with > limit items). |
| P11 | **Journeys** (FAKE Resolve, synthetic media). J1 plan-first full journey (plan → links → assembly → render → assign → review → accept → deliver); J2 footage-first with no plan; J3 missing footage reported and assembled as gaps; J4 manual revision in Resolve (FAKE GUI edit) → re-render → new review; J5 stale approval; J6 failed verification (render fails verification; tampered accepted file); J7 rejected deliverable; J8 prior accepted output preserved; J9 cross-workspace refusal. Plus one headless-Chrome journey with real clicks on `#/production` (link footage, assemble, assign, review, accept, download link). |
| P12 | **Resources.** No timer or polling in `production.js` (source guard); one production read per page render; every production query bounded with truncation disclosed; sha256 read in chunks; all test servers and bridges started by tests are stopped (process check before/after the suite). |
| P13 | **Regression.** Full suite passes in one run; failed runs kept; every change to an existing test disclosed. |
| P14 | **Real verification plan** for independent review is written (bounded: one project, synthetic or founder-chosen footage only after approval, one render), not run. |

## Real production verification plan (P14; for independent review; NOT run)
Bounded to one project, one Resolve project, one render, on this Mac. Each step needs the founder's approval before it runs;
nothing is sent off the machine. Q1 stays unpassed: this checks the workflow, not creative quality.
- **Inputs (founder decision first):** either the three synthetic fixtures already used in W3-B/W3-C (default), or at most three
  short clips the founder chooses and copies into `~/Movies/CW-W3B/media/<workspace>/` themself. No ingestion of anything else.
- **Bridge:** the installed `cw_bridge_w3b.py` v2.3.1, unchanged. One Scripts-menu click.
- **Steps and pass conditions** (one attempt each; failures kept):
  - R1 register a new `CW-W4B-` Resolve project from a fictional CW project; import the clips; the production page lists them
    with Resolve's frame counts equal to `ffprobe` of the same files.
  - R2 approved plan with three shots; link two, leave one missing; coverage reads 2 covered / 1 missing.
  - R3 the founder selects `main` (built first, as in W3-B), then assembles `assembly-1` from the production page: a new timeline
    exists in Resolve with the two segments in order and the expected frame count; `main` is unchanged (snapshot revision equal
    before/after). This is the first live use of `build_timeline` beside a selected timeline.
  - R4 one manual edit in Resolve's GUI on `assembly-1`; the studio reads the new revision.
  - R5 one 1920×1080 render of `assembly-1`; W3-B verification passes; the production page shows it with its revision.
  - R6 assign, approve, accept; download once; downloaded sha256 equals the recorded sha256; a `delivered` record exists.
  - R7 preservation: other Resolve projects' list and the W3-B/W3-C test projects unchanged (hash check as in W3-C live).
- **Resources:** one Resolve session; no concurrent heavy job; stop only processes started for the run, by PID.
- **Out:** no external transfer, no phone delivery, no AI, no bridge change, no second render.

## Results (session 35; FAKE Resolve; synthetic media; fixture-tested logic only)
Built: schema **v13** (`footage_links`, `production_assemblies`, `output_decisions`, `workspace_ui.active_project`);
`cw/production.py`; production routes in `cw/server.py`; `cw/web/production.js` (`#/production`, sidebar *Production*);
production summary and truncation disclosure in the overview; `footage_capture`/`final_approval` in the state of play when
W4-B records exist; chunked attachment streaming (`_send_file`, also used by the W3-B download). No model call, no bridge
change, no dependency, $0.

| ID | Result | Evidence |
|----|--------|----------|
| P1 | Pass | `test_j1_plan_first_full_journey` (shot → link → asset; assembly → plan → op → timeline; render → decisions; schedule task per shot; ids checked in their tables) |
| P2 | Pass | `test_j1…`, `test_j3_coverage_states` (all five states; founder-declared label; no content claim), `test_source_guards` |
| P3 | Pass | `test_j1…` (deterministic preview, wrong digest → 409 with preview and no op sent, existing name refused, one `build_timeline` op, selected timeline untouched), `test_j3…` (zero segments refused) |
| P4 | Pass | `test_j1…` (review/accept/download before their prerequisite → 409; separate stage fields), `test_j6…` (failed render: no deliverable, 404) |
| P5 | Pass | `test_j5_stale_review_after_spec_change`, `test_j4_j8…` (R1 approval never applies to R2), `test_j3…` (stale link excluded) |
| P6 | Pass | `test_j7_rejected_render_stays_rejected` |
| P7 | Pass | `test_j4_j8_revision_and_preservation` (superseded R1 unchanged and downloadable; triggers refuse UPDATE/DELETE; editable source recorded) |
| P8 | Pass | `test_j1…` (exact bytes, attachment, `delivered`), `test_j6…` (tampered file → 409, nothing sent, `integrity_failed`; acceptance refused), `test_source_guards` |
| P9 | Pass | `test_j9_cross_workspace_refusal`; W1.5 W7 route sweep covers the new routes; W3-C tests unchanged and passing |
| P10 | Pass | (a) `test_w4b_browser` step 5 and `test_j9…` (other workspace's project → 404); (b) `test_p10b_truncation_disclosed` |
| P11 | Pass | J1–J9 above; `test_w4b_browser` (real clicks: link, preview, assemble, assign, approve, accept, download link; screenshots `evidence/w4b/screenshots/`) |
| P12 | Pass | `test_source_guards` (no timer, one read per render, bounded queries, chunked download); process list after the suite shows no test server or browser left (only PID 25058, untouched, and unrelated apps) |
| P13 | Pass | full regression **327/327** in one run (`evidence/w4b/test_run_2.txt`) |
| P14 | Written, not run | "Real production verification plan" above |

**Failed attempts kept** (`evidence/w4b/`): `test_w4b_run_1` (an `fl_` id prefix missing from validation → 400 instead of 404;
the source guard caught one unbounded query in `assemble`, now a keyed `LIMIT 1` lookup); `test_w4b_run_2` (that guard);
`test_run_1` full regression 323/327 (four expected contract changes, below).

**Disclosed changes to existing behaviour and tests:**
- `Editing.execute` no longer refuses `build_timeline` when a timeline is selected: it creates a new timeline beside it, the
  selected timeline stays selected and is not observed as the new one. The bridge already refused existing names. **Live
  behaviour of a second timeline creation is not verified** (plan step R3).
- The W3-B deliverable download now streams in chunks instead of reading the whole file.
- Office state of play gains a `truncated` list; pending/missing lists say "N more … not shown" when cut; the Partner context
  says "(+N more)". `footage_capture` and `final_approval` gain states only when W4-B records exist (W2-A A6 unchanged).
- Tests changed (contract changes, each commented in place): schema version 12 → 13 in `test_w1_5`, `test_w1e`, `test_w2a`;
  new tables in `test_w1_5` W10 and `test_w2a` A9; capability list in `test_w1a` A9 (*Production*); W1.5 W7 route-sweep id kinds
  (`links`, `outputs`); W4-A entry points 7 → 8 (`test_w4a` U5, `test_w4a_browser`).
- Test harness: `fake_live.load` closes the bridge file it reads (ResourceWarning seen in the run).

**Limitations.** One intended deliverable (`final_export`) per project: separate landscape/vertical outputs need a planning
catalogue change (founder decision). Coverage uses the latest approved plan, else the latest draft; the specification only the
latest approved plan. Assembly places video+audio of each segment as `build_timeline` does; no transitions, sound or graphics.
The render step remains in the Editing studio. Download is a browser download on this Mac; no phone delivery. Builder-verified
on fixtures only; Q1 unpassed.

## Corrective closeout and deliverable formats (session 36) — supplementary criteria (committed before the fix)
Independent review of `6404b1c`: architecture aligned, fixture results acknowledged, live approval withheld. **Founder decision:**
landscape (1920×1080, 16:9) and vertical (1080×1920, 9:16) are separate intended deliverables of one project; either or both may
be requested, neither is forced; each has its own specification, review, rejection, acceptance, supersession and delivery
history; fit/letterbox is distinguished from genuine reframing and CW never claims automatic reframing; existing `final_export`
records are preserved through a compatible migration; unknown specifications are not inferred.
P1–P14 above are unchanged and keep their results. The criteria below are added; where one narrows a P criterion's wording
(S6 for P8's single `delivered` record) the P text is kept and the change is disclosed with the results.

**Defined before testing.** Duration tolerance: a render complies with a declared `target_length_s` when
|measured duration − target| ≤ **0.5 s** (covers frame rounding and container/audio padding; anything larger is a different
cut). Resolution complies only on exact width × height equality. Aspect complies on exact ratio equality.

| ID | Criterion (pass condition) |
|----|----------------------------|
| S1 | **Formats.** The plan catalogue gains `final_landscape` (1920×1080, 16:9) and `final_vertical` (1080×1920, 9:16) planned outputs; a plan may select either, both or neither; an aspect other than the format's own is refused. `final_export` stays selectable and is reported "format not declared". With no approved plan, either format can be assigned with its format's resolution and aspect as the only declared requirements. |
| S2 | **Compatible migration (schema v14).** Every v13 `output_decisions` row survives unchanged (all columns, same ids) and the table stays append-only. A v13 `final_export` render keeps its derived review and acceptance state (its spec digest is unchanged, so no spurious `stale`); no resolution is inferred for `final_export` (reported "not declared"). A v13 `delivered` row is reported as "download started (v13 record; transfer outcome not recorded)", never as completed; new `delivered` rows are refused. |
| S3 | **Specification check (defect 1).** Resolution, aspect and duration are each reported `pass`, `fail`, `not declared` or `not measured`. Compliance is `compliant` (every declared requirement passes, at least one declared), `non_compliant` (any declared requirement fails or is not measured) or `no_specification`. A render with the right aspect but the wrong resolution, or outside the duration tolerance, is `non_compliant` and acceptance is refused (409) without explicit confirmation. A confirmed acceptance is recorded as `founder_exception` with the failed requirements; a compliant one as `compliant`. |
| S4 | **Framing.** Assignment records the founder's framing declaration (`native`, `reframed`, `fit_letterbox`, `not_declared`; default `not_declared`) labelled founder-declared. No field says CW reframed or detected framing; the module has no crop/scale/reframe code (source guard). |
| S5 | **Independent format histories (defect 4).** A render is assigned to one deliverable. Review, stale review, rejection, acceptance and supersession are derived per deliverable. Accepting vertical V leaves landscape L `current`; rejecting L leaves V's review intact; changing the landscape specification makes landscape reviews `stale` and leaves vertical reviews `approved`; current outputs are reported per deliverable. |
| S6 | **Delivery states (defect 2).** `download_started` is recorded after the integrity check and before any byte is sent; `download_completed` only after the server wrote every byte and flushed (labelled "server-side transfer complete; client receipt not confirmed"); `download_interrupted` (with bytes sent) when the client disconnects mid-transfer. A start without an outcome is reported "outcome not recorded"; at startup each such start gains a system `download_interrupted`. No field claims client receipt. |
| S7 | **Verified handle (defect 3).** The file is opened once without following symlinks; a size different from the recorded bytes is refused before hashing; sha256 is computed from that handle and the same handle is streamed (one hash pass, bounded chunks). Replacing the path after verification does not change the bytes served. An in-place change detected by file identity (inode, size, mtime_ns, ctime_ns) before the final chunk withholds the final chunk, closes the connection and records `download_interrupted` and `integrity_failed`. |
| S8 | **No hashing under the write lock (defect 5).** Accept and download hash outside the SQLite write transaction; acceptance state and file identity are re-checked inside the transaction before anything is recorded (a decision during a hash is not blocked for its duration). |
| S9 | **Concurrency and recovery (defect 5).** Concurrent accepts of two renders for one deliverable leave exactly one `current` and the later records `supersedes` the earlier; concurrent accepts of one render record one acceptance. Assembly re-checks the preview digest under the bridge lock right before sending (a link change between check and send → 409, nothing sent). A replay of a completed `build_timeline` request whose assembly record is missing (stop between the op and the record) creates the record once; replays never duplicate it. |
| S10 | **Regression and evidence.** Each defect is reproduced by a failing test on `6404b1c` before the fix (output kept); full suite passes in one run; failed runs kept; every existing-test change disclosed. |

### Amended real verification plan (closeout; replaces R1–R7 above for execution; NOT run)
The original R1–R7 stay above as written. Execution follows this amended plan only, after independent review. One attempt per
step; failures kept; Q1 stays unpassed (workflow only, not creative quality).
- **Three separate founder approvals, each asked for and granted on its own:** (A) **fixture copy**: the three synthetic
  W3-B fixtures (ffmpeg test patterns) copied into `~/Movies/CW-W3B/media/<workspace>/`; no founder footage, no real footage;
  (B) **live mutations**: one new isolated Resolve project `CW-W4B-<id>`, its imports, timeline `main`, the assembly timeline,
  one manual GUI edit; (C) **rendering**: exactly one landscape 1920×1080 render of the assembly. No step of B runs on A's
  approval, and no render runs on B's.
- **Bridge:** installed `cw_bridge_w3b.py` v2.3.1, unchanged. It has **no read-only operation that lists Resolve projects**
  (known since W3-C live). CW therefore does not claim that other Resolve projects are preserved.
- AR1 (A, B) register `CW-W4B-` from a fictional CW project with a `final_landscape` plan (target 4 s); import the three
  synthetic clips; the production page lists them with Resolve's frame counts equal to `ffprobe` of the copied files.
- AR2 approved plan with three shots; link two, leave one missing; coverage 2 covered / 1 missing.
- AR3 (B) build `main` and select it; read its snapshot revision and `list_timelines`; assemble `assembly-1` from the production
  page. **Pass:** `list_timelines` returns both `main` and `assembly-1` (second timeline created, first live use of
  `build_timeline` beside a selected timeline); `assembly-1` holds the two segments in shot order with the expected frame count;
  `main` re-read has the same revision as before; the selected timeline is still `main` until the founder chooses otherwise.
- AR4 (B) one manual GUI edit on `assembly-1`; the studio reads a new revision.
- AR5 (C) one 1920×1080 render of `assembly-1`; W3-B verification passes; production page shows its revision.
- AR6 assign to `final_landscape` (framing `native`), approve, accept: spec check `compliant` (resolution, aspect, duration
  within 0.5 s) or the specific failed requirement shown; download once; downloaded sha256 equals the recorded sha256;
  `download_started` then `download_completed` recorded (server-side transfer; receipt by the browser is the founder's
  observation, recorded as such).
- AR7 preservation, split by who can verify it: **CW-verified** — CW's own records outside the new project unchanged (hash
  check of the W3-B/W3-C/W4-B rows as in W3-C live); `main` unchanged (AR3). **Founder-verified (read-only)** — before AR1 the
  founder opens Resolve's Project Manager and notes (or screenshots) the project names and count; after AR6 the founder
  compares and states the result; CW records it as a founder observation, not a machine check. Nothing in CW opens, saves or
  closes another Resolve project for this check.
- **Formats on fixtures only:** vertical output, both-format independence, supersession and rejection across formats stay
  fixture-verified (S5); no vertical render live.
- **Resources:** one Resolve session; no concurrent heavy job; bridges and servers started for the run stopped by PID; PID
  25058 and its parent untouched. **Out:** real footage, external transfer, phone delivery, AI, bridge change, second render.

### Closeout results (session 36; FAKE Resolve; synthetic media; fixture-tested logic only)
Reproduction before the fix: `tests/test_w4b_closeout.py` on `6404b1c`, 12 of 13 fail (S9 concurrent accepts was already
serialised: positive control) — `evidence/w4b_closeout/reproduction_before_fix.txt`, committed with the criteria in `39977b2`.

| ID | Result | Evidence |
|----|--------|----------|
| S1 | Pass | `test_s1_plan_formats` (either/both formats; wrong aspect refused; fixed resolutions; final_export unplanned) |
| S2 | Pass | `test_s2_v13_records_preserved` (rows identical; triggers kept; new `delivered` refused; v13 review not stale; legacy delivery "outcome not recorded") |
| S3 | Pass | `test_s3_duration_outside_tolerance_is_not_compliant`, `test_s3_resolution_checked_not_only_aspect`; `test_w4b` J5 |
| S4 | Pass | `test_s5…` (framing declaration recorded and labelled; no reframing claim); source guards unchanged |
| S5 | Pass | `test_s5_formats_have_independent_histories` (stale, rejection, acceptance, supersession per deliverable) |
| S6 | Pass | `test_s6_nothing_recorded_as_delivered_before_transfer` (start/complete/interrupt; startup recovery; HTTP) |
| S7 | Pass | `test_s7_substituted_path…`, `test_s7_in_place_change…`, `test_s7_size_mismatch…` |
| S8 | Pass | `test_s8_accept_hashes_outside_the_write_transaction` |
| S9 | Pass | `test_s9_concurrent_accepts…`, `test_s9_assembly_digest_rechecked…`, `test_s9_assembly_record_recovered_on_replay` |
| S10 | Pass | full regression **340/340** in one run (`evidence/w4b_closeout/test_run_3.txt`); runs 1 and 2 kept |

**Failed runs kept:** `test_run_1` 339/340 — W1d browser expected two planned-output tags; the catalogue now has four (contract
change, test updated). `test_run_2` 339/340 — W1b `test_z_reload_and_restart`: the server exited −6 (SIGABRT) on SIGINT;
not reproduced in 3 isolated runs or in run 3; root cause **not established** (no link to this change shown, none ruled out).
P1–P14 results stand; P8's single `delivered` record is now two records (S6).

**Changes:** schema **v14** (output_decisions rebuilt: keys `final_landscape`/`final_vertical`, kinds `download_started`/
`download_completed`/`download_interrupted`; v13 rows copied unchanged); planning catalogue + `FORMATS`; `cw/production.py`
(per-deliverable specs, currents and derivation; `_check` with requirements and compliance; framing; verified handle,
`stream_delivery`, `recover`; accept/download hash outside the write lock; assembly authority hook and replay recovery);
`h_prod_download` streams the handle; startup `recover()`; production page (deliverable and framing choice, exception
acceptance, delivery outcomes); plan page (fixed format size). No bridge change, no dependency, no model call, $0.

**Disclosed test changes:** `test_w4b` J1 (P8 kinds → start + completion; bounded wait for the post-transfer record), J2
(`intended` → `deliverables`), J5 (4 s render against the new 6 s target is now a founder exception); schema 13 → 14 in
`test_w1_5`, `test_w1e`, `test_w2a`; `test_w1d_browser` planned-output tags 2 → 4. Closeout test fixes after the reproduction
run: S1 separate project for the refused case; S5 case-insensitive label check; S6 clears the in-process active marker to
simulate a stopped process; S7 swap no longer chmods the held file; S2 inserts the decisions' parent rows.

**Limitations:** one deliverable per render; in-transfer change detection uses size and mtime (a writer restoring mtime is not
caught mid-transfer); W3-B's own render download still streams by path without an integrity check (unchanged, not a delivery);
download hashing is one full read per download; vertical/landscape independence is fixture-only; Q1 unpassed.

## Staged live verification (session 37)
Independent review of `ae7f005`: S1–S10 accepted for their fixture-verified scope. **Open readiness limitations (not
resolved, no evidence of resolution):** (1) the unexplained SIGABRT on W1b server shutdown (`evidence/w4b_closeout/test_run_2.txt`);
(2) a residual final-chunk integrity race: identity is checked before each chunk is read, so a change made between that check
and the read of the last chunk is not caught during that transfer; (3) assembly recovery after a changed plan: a replayed
request whose preview digest no longer matches is refused (409), so a `build_timeline` op that finished before a stop is left
without its assembly record when the links or plan changed in between.

**Approval A (fixture copy only) — done.** `experiments/011-production-live/run_live.py phase_a`, run `run-20261209-130715`: run-scoped CW
data dir; one fictional workspace; F1, F3, F6 (synthetic) copied into `~/Movies/CW-W3B/media/<workspace>/`; copies' sha256
equal the sources'; no other file under the bridge media folder changed (names and sizes); CW server stopped by its PID. The
bridge and Resolve were not contacted (Resolve 73690 and bridge 73707 were already running; untouched). **Pass.**
Approvals B (live mutations) and C (one landscape render) are not granted; AR1–AR7 not started. Founder read-only Project
Manager check: in progress before any project is created.
**Founder read-only baseline (founder observation, not a machine check):** Project Manager screenshot 13:35 SGT, 9 Dec 2026:
15 projects containing 13 timelines, all names recorded by the founder; open project `CW-W3B-w3c`; nothing opened, renamed or
deleted. **Plan discrepancy found before approval B:** bridge v2.3.1 only creates projects named `CW-W3B-…` (fixed prefix);
with the bridge unchanged, the new project will be `CW-W3B-w4b-<id>`, not `CW-W4B-…` as AR1 says. Disclosed in the approval B
request. As in W3-C live, creating a project through the bridge saves the open project (`CW-W3B-w3c`) unchanged.
**Approval B (live mutations AR1–AR4, founder session 37) — phase_b1 run `run-20261209-130715`** (installed bridge v2.3.1,
sha equal to the committed source; Resolve 21.0.3.7; one attempt each; driver dry-run on the FAKE first, not evidence):
- AR1 **pass**: new project `CW-W3B-w4b-a6f353` (naming deviation from AR1's `CW-W4B-`, disclosed above); F1/F3/F6 imported;
  Resolve's frame counts 100/120/50 equal `ffprobe` nb_frames of the copies (container header, no decoding).
- AR2 **pass**: approved plan (3 shots, `final_landscape` 4 s); two links, coverage 2 covered / 1 missing.
- AR3 **pass**: `main` built and selected; `assembly-1` created beside it (first live `build_timeline` beside a selected
  timeline); `list_timelines` = `assembly-1`, `main`; `assembly-1` V1 = F1 50 frames then F6 50 frames, length 100; `main`
  revision unchanged; selected timeline still `main`; bridge journal grew by exactly the expected entries; nothing pending
  reconciliation; CW server stopped by its PID. Re-save of the open `CW-W3B-w3c` on project creation: acknowledged by the founder.
- AR4 **pass** (phase_b2): the founder opened `assembly-1` and set clip 1 on V1 to Orange (one GUI edit); CW selected
  `assembly-1` and read a new revision (`b433a6…` → `4a80cf…`); `main` revision unchanged (`5a739f…`).
- AR7 CW-verified **pass**: outside the new project nothing changed — bridge registry projects/assets and journal (only the new
  project, its 3 assets and 4 journal entries added), bridge snapshot/staging/cancel files, other workspaces' media, both
  Scripts folders. Nothing pending reconciliation; CW server stopped by its PID. Founder-verified part: the founder's
  Project Manager after-check reports "16 projects, as expected" (15 original + `CW-W3B-w4b-a6f353`); founder observation, not a
  machine check; the founder then clarified (approval C message): the screenshot comparison shows 16 projects and 15 timelines, all 15 original
  names with their individual timeline counts matching the baseline, the new project with two timelines — a founder-observed
  screenshot comparison, not machine verification. Approval C (render, AR5–AR6) not granted.

**Approval C (one render, founder session 37) — phase_c1, same run:**
- AR5 **pass**: exactly one 1920×1080 render of `assembly-1` at the revision read after the GUI edit (`ed_376709b4ae023a84`);
  W3-B technical verification ran once and passed (all nine checks; 1920×1080, 25 fps, 100 frames, 4.075 s); bridge journal +1.
- AR6 assignment **pass**: assigned to `final_landscape`, framing `native` (founder-declared); spec check `compliant`
  (resolution 1920×1080 pass, aspect 16:9 pass, duration 4.075 s vs 4 s within 0.5 s pass). Creative review, acceptance and the
  download are the founder's, in the Production page (CW server PID 18943, session-owned, stopped after AR6).
**Phase_c2 (after the founder's review, acceptance and one download, same run):**
- Founder decisions in the Production page (Chrome): `review_approved` (founder), then `accepted` — basis `compliant`,
  supersedes nothing, sha256 `df7708e4…f113`, editable source `CW-W3B-w4b-a6f353` / `assembly-1` @ `4a80cf…`.
- AR6 **pass**: one download by the founder to `~/Downloads/w4b_assembly1_landscape.mp4`; 368 910 bytes; sha256 equal to the
  recorded one; records `download_started` then `download_completed` (server-side; the founder confirmed the file in Finder —
  founder observation); delivery 1 started / 1 completed / 0 interrupted / 0 outcome not recorded.
- AR7 CW-verified final **pass**: no pre-existing entry changed; added only the new project, its 3 assets, 5 journal entries
  (project, import, `main`, `assembly-1`, render) and one bridge staging file (`staging/<request>/w4b_assembly1_landscape.mp4`,
  the bridge's staging-only render output, kept by the bridge). Founder-verified Project Manager comparison was done before
  the render (above); the render touched only the new project per the bridge records.
- **Result: AR1–AR7 pass, one attempt each** (AR5–AR6 landscape only; vertical stays fixture-only). Q1 unpassed.

**Observed during the run (not fixed; recorded for review):**
- Chrome consumed a single-use launch link with an early request (page preloading suspected, not proven): the server log
  shows two `/launch` requests for one code; the second was refused. A third link worked when pasted and opened at once.
- In the narrow in-app browser pane the sidebar is cut off below *Editing studio*, so *Production* is unreachable there
  (layout defect; the page itself works by link or URL).
- The session's CW server (PID 18943) exited 0 on SIGINT: one clean data point; the W1b SIGABRT stays open and unexplained.

**Regression after the live run** (no change under `cw/` or `tests/` since `ae7f005`, which passed 340/340): run 1 338/340
(two W1c browser video-seek timeouts), run 2 339/340 (W1a headless-Chrome `--dump-dom` 60 s timeout); load average ≈ 3.6 with
Resolve open. The two failing modules pass in isolation (20/20, `evidence/w4b_live/targeted_rerun.txt`). **The full suite did
not pass in one run in this session**; the failures are browser-harness timeouts in areas unchanged since 340/340 — inferred
load-related, not demonstrated.

## Final regression closeout (session 38)
Review of `78258a2`: AR1–AR7 live evidence accepted for its verified scope; final regression acceptance pending.

**Investigation of the post-live failures (logs `evidence/w4b_live/test_run_1.txt`, `test_run_2.txt`; read before any run):**
- Run 1, W1c `test_a_complete_consultation_workflow`: `cdp.wait` timed out (30 s) at `test_w1c_browser.py:197`, waiting for
  `#cs-video.currentTime` to reach the clicked shot's start (3.8 s; the page seeks to start + half a frame, inside the 0.05 s
  tolerance). The last value was "not within tolerance"; the log records no currentTime, readyState or network state, so
  whether the seek was never applied or the media load stalled cannot be told. `test_b_promotion_dialog…` then failed at
  line 373 waiting for `#promote`, which exists only after test_a's approval: a **cascade** of test_a, not a second defect.
  The same two tests passed in run 2 and in isolation.
- Run 2, W1a `test_a12_browser_renders_real_data_safely`: a headless Chrome `--dump-dom --virtual-time-budget=4000` process
  did not exit within the harness's 60 s `subprocess` timeout. Passed in run 1 and in isolation.
- Common factors observed, not shown to be causes: both are headless-Chrome waits; Resolve 21 (with the bridge) was open;
  load average ≈ 3.6; `softwareupdated` was active at the run 2 check. No code under `cw/` or `tests/` changed since the
  340/340 run (`git diff ae7f005`). **Root cause not established**; neither failure has been reproduced.
- Action: no timeout increase, no assertion change. One controlled run with Resolve closed by the founder follows.

**Usability issues recorded for W4-D (not fixed):** (1) the sidebar is cut off in a short/narrow window, below *Editing
studio*, with no scroll, so *Production* cannot be reached from it; (2) a single-use launch link can be used up by an early
browser request (two `/launch` requests for one code in the server log; Chrome preloading suspected), after which the founder
sees only "launch code invalid" and needs a new link from `--new-link`.

**Controlled full regression (founder quit Resolve first; its bridge 73707 exited with it):** load average 1.47 before, no
other heavy job; **340/340 in one run** (361 s, `evidence/w4b_final/test_run_1.txt`); no code, timeout or assertion change.
Process check before/after (`evidence/w4b_final/processes_*.txt`): no CW test server or headless test Chrome left; only the
pre-existing PID 25058 and its parent (untouched) and an unrelated VS Code helper matching `--headless`. The two earlier
browser timeouts did not recur; their cause stays **unestablished** (Resolve-open load is consistent with them but not shown).
Failed runs kept: `evidence/w4b_live/test_run_1.txt` (338/340), `test_run_2.txt` (339/340), `evidence/w4b_closeout/test_run_1–2`.
Open readiness limitations unchanged: W1b SIGABRT on shutdown, final-chunk integrity race, assembly recovery after a changed
plan; W4-D usability items above.
