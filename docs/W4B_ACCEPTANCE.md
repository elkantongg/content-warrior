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
