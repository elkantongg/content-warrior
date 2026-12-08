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
