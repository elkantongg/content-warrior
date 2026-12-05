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
Run 2026-12-06 (session 10). Built and checked by the builder; **not independently reviewed, not
founder-accepted.** Fictional brands and synthetic media only. Real-world validation stays blocked
(PROGRESS blocker 2).

**Full suite: 69/69 in three consecutive runs** (`evidence/w1d/test_run.txt`). W1d adds 7 server tests (`tests/test_w1d.py`)
and 1 click-through test covering the whole workflow (`tests/test_w1d_browser.py`). Every failed
attempt is kept in `evidence/w1d/test_attempts.md`: one real **harness** defect (undrained server
stderr blocked the server after ~530 requests) and three test-side mistakes.

| # | Result | Evidence |
|---|--------|----------|
| F1 | **Pass. Finding confirmed.** Consultation links were checked for existence only. Each use now checks the evidence type: a shot, a pacing record or a frame without an extracted image as a frame, and a shot or frame as the rhythm reference, are each rejected (400, DB unchanged). Plan storyboard images need `frame_image`; treatment references need shot, frame or pacing (a `hard_cut` → 400) | `test_f1_*`, `test_b_lifecycle` |
| F2 | **Pass. Finding confirmed.** Before the fix, `transitions.preferred = [{}]` hashed an unhashable value: `TypeError` → 500. Kinds are now checked before hashing, and `_enum` accepts strings only. Fuzz: 1472 mutations of a direction save and a plan save; 1407 rejected (400/404/409) with the DB unchanged each time; 65 valid edits saved (e.g. free text replaced by `"x"`; the criterion's "DB unchanged" wording applies to rejections, recorded in the attempts file); 0 server errors; no traceback in the server log | `test_f2_*`, `test_z_*` |
| F3 | **Pass.** The limitation is documented in `CAPABILITIES.md` (C6) and in the consultation preview label ("compatibility with a render is not checked"). No rendering engine was built | `cw/web/consult.js` (`data-testid=render-limit`) |
| D1 | **Pass** with **one contract change** in `tests/test_w1a.py`: A9/A12 expect the `deliverables` capability to be `available` and labelled "Production planning" (API `/api/planning/options`). A10's no-HTML-injection checks now include `plan.js`. Harness change: server output is drained continuously | full suite |
| D2 | **Pass.** Six deliverables ticked in the UI, plus aspect, length and notes for the final export; saved, reloaded, identical in the page and the API. Both planned outputs read "Planned output · not produced (production is not built)" in the page, the API (`status: planned`), the partner page and the export | browser `test_a`, `test_b_lifecycle` |
| D3 | **Pass.** Entered in the UI and returned exactly by the API: treatment (a copy from another source, a founder edit, a field cleared to unfilled), 3 scenes with all fields, 3 cards (reference frame, uploaded PNG, labelled placeholder) with scenes and captions, 3 shots with all fields, 2 tasks with date, dependency, footage and completion | browser `test_a` |
| D4 | **Pass.** A new plan pins brand v1, brief v1 and direction 1. Treatment fields copied from founder records carry `{key, version}`. After a brand edit, a new brief and a new approved direction, the old plans' pins and content are unchanged. Copied text that was edited but still labelled → 400 | `test_b_lifecycle` |
| D5 | **Pass.** Real pointer drags reorder scenes, cards and shots. Move down activated by keyboard (focus + Enter) reorders scenes, and focus follows the moved item. The saved order equals the shown order after reload | browser `test_a` |
| D6 | **Pass.** Script 10.35 s (2 estimated, 1 not), shots 4.25 s, per-scene totals: the page `data-cs`, the API and an independent Python sum agree exactly (centiseconds). Unestimated items are counted, never summed as 0 | both |
| D7 | **Pass.** Every evidence link in the page resolves to existing evidence of the same brand and project. Another brand's frame, another project's shot, or another brand's uploaded image → 404 with the DB unchanged | both |
| D8 | **Pass.** A draft with every artifact is identical (API JSON) after a server restart; the page re-renders the saved order after reload | `test_b_lifecycle`, browser `test_a` |
| D9 | **Pass.** A save or discard on an approved plan → 409. Six direct SQL UPDATE/DELETE statements on `plans`/`plan_revisions` are refused by triggers. A new plan while one is approved → 409 (explicit revision needed). Revision 2's approval supersedes plan 1, which stays readable, reopens read-only in the page and can seed a new draft | both |
| D10 | **Pass.** A brand edit → `outdated: brand version 1 → version 2`. A new brief version and a newly approved direction are each flagged. Content, pins, revision and status are unchanged. Approving an outdated draft → 409 until re-pinned; the re-pin is recorded in history. Copied fields whose source changed are flagged in the page | both |
| D11 | **Pass.** Plan GET/PUT/approve/export/revisions under the wrong brand or project → 404; another brand's image → 404; stale revision → 409; DB unchanged | `test_c_*`, `test_b_lifecycle` |
| D12 | **Pass.** The JSON export's plan content, deliverables and sources equal the API record. The HTML export contains every scene, treatment text, shot, source label, total and planned-output label, has no `<script>`, has a strict CSP and embeds 2 images (frame + upload). It was opened from the page's link in Chrome (screenshot 10, `evidence/w1d/export_sample.html`). Printing is left to the browser's Print command and was **not** exercised by a test | both |
| D13 | **Pass.** One Chrome run: partner → plan → deliverables → treatment → script → storyboard (with upload) → shots → schedule → link evidence → save → reload → approve (dialog) → export → revision → approve → reopen plan 1 → (setup: brand and brief changed via API) → outdated banner → the partner page shows the plan state, counts, durations and outdated tag. The only API calls are assertions and the labelled setup | browser `test_a` |
| D14 | **Pass.** 13 real screenshots in `evidence/w1d/screenshots/` | — |
| D15 | **Measured** (`evidence/w1d/resources.json`): server RSS 26.0 MB idle / 32.2 MB after the tour; idle CPU 0.4 % (10 s); planning API median 6.8 ms (max 9.9, n = 20); page JS heap 4.7 MB; HTML export 24 KB, JSON 11 KB; plan body 4.2 KB of the 64 KiB limit. Bounds: ≤ 200 items per section, ≤ 30 treatment links, images ≤ 5 MiB, PNG/JPEG only, ≤ 8000 px, counted in the quota (`test_d_*`). No timers added | — |
| D16 | **Pass.** `origin: "ai"` → 400. The planning page has no "suggest", "AI-written", "AI-generated", "rendered" or produced claims (only "not produced" / "does not produce"). The export says "Nothing is AI-generated". `ai_runtime` stays null | both |

**Open:**
- No independent review.
- No real references or footage.
- Plans are bounded by the 64 KiB request limit.
- Select and date controls are set by script in the click-through test.
- Board images cannot be deleted.
- The runtime decision is pending (`docs/RUNTIME_CONTRACT.md` §7).
