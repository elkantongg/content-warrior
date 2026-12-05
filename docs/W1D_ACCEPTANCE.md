# W1d acceptance criteria: creative production planning

**Status: criteria fixed before implementation** (2026-12-06, session 10, baseline `c79a856`).
They will not be changed after results are seen. Results go in §Results, and failed attempts are
kept in `evidence/w1d/test_attempts.md`. W1c was conditionally accepted by the founder.

**Test material.** Fictional brands (`tests/fictional.py`), synthetic exp 005 fixtures and small
generated images only. No real references or footage exist. Real-world validation stays blocked
(PROGRESS blocker 2).

**Scope.** Targeted corrections of three review findings (Part 1). A project-specific production
plan: deliverable selection plus one connected planning document (treatment, script, storyboard,
shot list, schedule), versioned draft → approved → superseded, with pinned source versions,
staleness flags, export and creative-partner integration. A concise future AI runtime contract
(documentation only). **Non-goals:** AI or generated content, suggestions, autonomous editing,
Resolve, a timeline editor, rendering, PDF libraries, hosting, spend, installs, downloads,
generic project management (no users, assignees, notifications, Gantt engine).

## Definitions
- *Source records*: the brand record (versioned), the latest project brief (versioned), the
  project's approved creative direction (immutable; identified by id and number), the founder's
  annotations and the measured reference evidence.
- *Copied field*: a plan field whose text was copied deterministically from a source record. It
  carries `source = {kind, field, version or direction id}` and is shown as "Copied from …". It is
  accepted only if its text equals the source value at the current version **or** it is carried
  over unchanged from the plan's previous saved revision. Editing the text drops the label (it
  becomes founder text). Any other labelled text is rejected (400).
- *Unfilled*: an empty creative field; shown as "Not filled in", never filled with placeholder
  prose.
- *Potentially outdated*: a plan whose pinned brand version, brief version or approved direction
  differs from the current one. Computed on read; the plan itself is never changed.
- *Rejected*: 4xx JSON error and a DB dump identical before and after.
- *Click-through*: headless Google Chrome over the DevTools protocol (`tests/cdp.py`), real DOM
  clicks and key input against the real server process.

## Part 1: review findings (each checked, result recorded either way)
| # | Finding | Pass | Fail |
|---|---------|------|------|
| F1 | Evidence existence checks do not establish fitness for use | Each evidence link is checked against the type its use requires: consultation `composition.frame` and `atmosphere.frames` → `frame_image` with an extracted image; `rhythm.reference` → `pacing`; reference colours → `shot` (existing); plan storyboard images → `frame_image` with an image; plan treatment references → `shot`, `frame_image` or `pacing`. A link of the wrong type is rejected (400) with the DB unchanged. Regression test per role | A wrong-type link is accepted |
| F2 | Malformed nested consultation input may cause unexpected errors | A deterministic fuzz test replaces every nested value of a valid direction save and a valid plan save, one at a time, with each of `null`, `[]`, `{}`, `[{}]`, `[[]]`, `"x"`, `true`, `1e999`, `-1`; every response is 400/404/409 (never 500), the server log has no traceback, and the DB is unchanged | Any 500 or traceback |
| F3 | Preview behaviour does not establish rendering compatibility | Documented in `CAPABILITIES.md` and shown in the consultation preview label: previews are browser stills; fonts, colour management and layout may differ in Resolve or an export. No rendering engine is built | Undocumented |

## Part 2: W1d demonstrations (the 16 required)
| # | Demonstration | Pass | Fail |
|---|---------------|------|------|
| D1 | Existing tests pass | All W1a–W1c tests pass; contract changes (the `deliverables` navigation item becomes available) are listed in the results | Any regression |
| D2 | Select and save deliverables | Click-through selects deliverables among the 7 (treatment, script, storyboard, shot list, schedule, editable video project, final video export), saves, reloads: the same set is shown and returned by the API. Editable video project and final export are labelled "Planned output · not produced (production is not built)" in the page, the API (`status: planned`) and the export | Selection lost, or any output shown as produced |
| D3 | Editable artifacts | In one click-through: treatment fields, ≥ 2 script scenes (voiceover, on-screen text, visual, duration), ≥ 2 storyboard cards (one with a real reference frame, one labelled empty placeholder, one uploaded image), ≥ 2 shots (all fields), ≥ 2 schedule tasks (date, dependency, footage, done) are created and edited through the UI and saved; the API returns exactly the entered values | Any field not stored |
| D4 | Source versions preserved | A plan stores the brand version, brief version and approved direction id/number it was created from; copied fields carry their source label; these are unchanged after later brand/brief/direction changes | Pinned values change |
| D5 | Reordering | Scenes and storyboard cards reorder by drag-and-drop in the browser (real pointer events via CDP) and by the accessible Move up / Move down buttons (keyboard-focusable); the saved order equals the shown order after reload | Order not saved or not equal |
| D6 | Durations | Script total, shot total and per-scene shot totals equal an independent Python sum (exact to 0.01 s; computed in centiseconds); unestimated items are counted and shown as such, never as 0 | Any mismatch |
| D7 | Evidence links | Every reference link in a plan names existing evidence of the same brand and project with the required type (F1); every link in the page and the export resolves to that evidence; another project's or brand's evidence or image → 400/404, DB unchanged | Broken or foreign link accepted |
| D8 | Restart survival | A draft (all artifacts) and an approved plan are identical (API JSON) after a server restart and the page renders them | Any difference |
| D9 | No silent overwrite | Saving over an approved plan → 409; a DB trigger refuses a direct UPDATE of an approved plan's content; approving while another plan is approved needs explicit supersession; earlier approved versions stay readable and can seed a new draft | Approved content changes |
| D10 | Outdated flag | Changing the brand, adding a brief version, or approving a new direction marks existing plans `outdated` with the changed source named (pinned vs current), in the API and the page; the plan content and pins are unchanged. Approving an outdated draft is refused (409) until the founder re-pins its sources, which is recorded in history | Silent modification or missing flag |
| D11 | Cross-brand and stale requests | Brand A's plan, image or evidence under brand B or another project → 404; stale `revision` → 409; DB unchanged | Any accepted |
| D12 | Export | JSON and HTML export of a saved plan version contain exactly the saved content (checked field by field against the API), source labels, the pinned versions, the outdated state and the "planned, not produced" labels; the HTML has no script and prints via the browser | Export differs from saved content |
| D13 | Click-through of the workflow | One Chrome run: partner → plan workspace → deliverables → treatment (copy from source + edit) → script → storyboard → shots → schedule → save → reload → approve → new revision → reopen the earlier version → export; the partner page shows the plan state | API shortcuts for UI steps |
| D14 | Screenshots | Real screenshots of the running app with fictional data: deliverables, treatment, script, storyboard, shot list, schedule, outdated warning, version history, export, partner view | Mock-ups |
| D15 | Bounded resources | Measured: server RSS idle, planning API latency, page JS heap after the tour, export size. Targets (reported, not gates): RSS < 100 MB, API median < 50 ms, heap < 50 MB. Plan document bounded (≤ 200 scenes/cards/shots/tasks; body ≤ the existing request limit); image uploads ≤ 5 MiB, PNG/JPEG only, counted in the workspace quota. No polling timers added | Unmeasured or unbounded |
| D16 | No simulated AI or false status | Static and API checks: no item origin other than `founder` or a copied source is accepted (an `origin: "ai"` item → 400); the planning page and export contain no "generated", "AI-written", "suggested" or produced/rendered claims; the AI runtime remains "none configured" | Any simulated AI output or false production status |

## Results
_Not yet run._
