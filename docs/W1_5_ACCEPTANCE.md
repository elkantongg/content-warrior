# W1.5 acceptance criteria — independent creative workspaces

Fixed **before implementation** (session 12). Results are appended below the line after the run;
the criteria above it are not edited after results are seen.

Baseline: `3facdcf` (W1e). The founder's prompt named `af17192` (W1d) as the reviewed baseline; W1e was
built on top of it and is kept. Scope: one founder, many workspaces. **This is single-user workspace
isolation, not multi-user security.** There are no accounts, no authentication between users, and
nothing here protects one person's data from another person who can open the app.

## Architecture decision (made before code, from the existing data model)
- **A workspace is an existing brand record.** Every creative table (projects, briefs, decisions,
  uploads, assets, jobs, evidence, directions, annotations, plans, board images, AI requests,
  proposals) already carries `brand_id` with composite foreign keys and immutability triggers, and
  every API route is already nested under `/api/brands/{id}`. A second "workspace" table would
  duplicate that scope. Schema v6 adds only: workspace colour and icon columns on `brands`, and two
  small UI-state tables (active/previous workspace, last route per workspace).
- **Global vs workspace data.** Global (application) settings: session, storage quota and view,
  active/previous workspace, global founder notes. Creative knowledge is per workspace only. The
  existing "founder preferences" become **global founder notes**: shown only on a global Settings
  page, never in a workspace page, never in an AI context package, never merged into brand
  preferences.
- **Removed cross-workspace endpoint:** `GET /api/projects` (all projects of all brands).

## Criteria
Each is pass/fail. "Fictional" data only. Tests: `tests/test_w1_5.py` (server),
`tests/test_w1_5_browser.py` (headless Chrome, real clicks via `tests/cdp.py`).

| # | Criterion | Pass when |
|---|-----------|-----------|
| W1 | Four fictional workspaces can be created | Four created through the rail's create dialog in the browser (real clicks); each appears in the rail and in `GET /api/brands`. None of the four example names is hard-coded in `cw/` (grep). |
| W2 | Custom names, colours and icons persist | Name, colour (`#RRGGBB`) and icon (from the fixed icon set) set at creation and changed by rename are returned identically after a server restart; invalid colour/icon → 400 and nothing stored. A rename records a brand revision. |
| W3 | Independent brand knowledge | Brand fields written in workspace A never appear in B's brand, partner, consultation or planning responses, nor in B's AI context package. |
| W4 | Independent projects and references | B's project list, asset list and storage links contain none of A's ids; A's asset video/frames/evidence are 404 under B's id. |
| W5 | Consultation and plans workspace-specific | A's directions and plans are absent from B's consultation/planning responses; creating, saving or approving with A's direction/plan id under B → 404 and nothing changes (row counts unchanged). |
| W6 | Switching updates the entire context | After a rail click: rail active marker, sidebar workspace header, `body[data-workspace]`, page content, project selector and every in-page link refer only to the new workspace (no id of the old workspace in `#main` or `#nav` HTML). |
| W7 | Mismatched ids rejected by the backend | For **every** route in `ROUTES` that takes a brand and a project (and asset/job/plan/direction/proposal ids), calling it with workspace B and an id belonging to A → 404 (never 200/201/500), for GET and mutating methods; DB row counts identical before/after. |
| W8 | Stale responses cannot render | With a request for workspace A held open (DevTools `Fetch` interception), switching to B and then releasing A's response leaves B's page intact: no A id, name or asset in the DOM, and the hash is not moved back to A (also for a mutating response). |
| W9 | Survives restart | Active workspace, previous workspace and each workspace's last route are restored after a server restart and a fresh browser profile/session: the app opens in the last active workspace at its last route. "Return to previous workspace" restores the previous one at its saved route. |
| W10 | Existing data intact | A schema-v5 database populated by the W1e fixture flow (brands, projects, briefs, media, evidence, directions, plans, proposals) migrates to v6 with every pre-existing row and its content identical (per-table row hash), and each existing brand becomes a workspace with a colour. |
| W11 | Regressions pass | All W1a–W1e test files pass in one full run. Any changed assertion is listed with its reason (contract change) in the results; no test is deleted. |
| W12 | Real browser click-through | Creating, renaming and switching workspaces, returning to the previous one, and the unsaved-work guard (cancel keeps the edit, confirm discards and switches) are done with real mouse clicks/typing in headless Chrome. |
| W13 | Future AI isolation defined | `docs/RUNTIME_CONTRACT.md` states that every AI request is scoped to exactly one workspace and one project or conversation, what an "independent creative partner" means, and what may be shared (inference only). The existing package builder includes no global founder notes and no other workspace (tested). |
| W14 | Real screenshots | At least 6 screenshots of the real app with fictional data in `evidence/w1_5/screenshots/`, captured by script. |
| W15 | Bounded resources | With 4 workspaces: server idle RSS ≤ 60 MB, idle CPU ≤ 1 %; a workspace switch (click → new page rendered) median ≤ 500 ms over 10 switches; `GET /api/brands` ≤ 20 ms median with 50 workspaces; workspace count capped (≤ 200) with a clear 409. |

## Non-goals (unchanged from the founder's instruction)
No multi-user accounts, registration, passwords, hosting, paid services, downloads, AI runtime,
simulated departments, native timeline editor or database duplication. Marketing office and editing
studio appear only as honestly labelled "not yet available" sections inside each workspace.

---
## Results
Run: session 12, `evidence/w1_5/test_run.txt`: **96/96 in one full run** (W1a–W1e plus W1.5). Failed attempts
are in `evidence/w1_5/test_attempts.md` (6 entries; 2 real defects and 1 ordering finding fixed).
State: executed and technically validated by the builder. Fictional workspaces and synthetic media only.
Not independently reviewed and not founder-accepted.

| # | Result | Evidence |
|---|--------|----------|
| W1 | PASS: four workspaces created by real clicks in the rail dialog. No example name appears in `cw/`. | `test_a_create_four_workspaces`, `test_w13_examples_not_hardcoded` |
| W2 | PASS: name, colour and icon round-trip through restart. Bad colour or icon → 400 with nothing stored. Rename recorded in the revisions. | `test_w2_w9_*`, `test_c_rename_recolour_reicon` |
| W3 | PASS: nothing of A's brand appears in B's 12 responses or B's AI package. | `test_w3_w4_w5_w13_*` |
| W4 | PASS: no A ids in B's lists. A's video, frames, evidence and board image are 404 under B. Storage shows A as totals only. | same, `test_w4_media_*` |
| W5 | PASS: A's directions and plans are absent from B. Mutations with A's ids under B → 404, row counts unchanged. | `test_w7_*` |
| W6 | PASS: after 10 switches, the rail marker, header, `body[data-workspace]`, page and nav hold no other workspace's ids, projects or positioning. Same in 6 sections. | `test_b_switching_*` |
| W7 | PASS after one fix: 76 requests over every scoped route (A's project under B, and B's project with A's child ids) → all 404. First run: 5 non-404 (400/409) ordering findings, fixed. | `evidence/w1_5/w7_route_sweep.json`, attempts §5 |
| W8 | PASS: an intercepted GET for A, released after switching to B, renders nothing. An intercepted brief save for A, released after switching, does not navigate back and is saved in A only. | `test_e_stale_*` |
| W9 | PASS: after a server restart and a fresh browser profile, the app opens in the last workspace on its last route, with the same "previous" workspace. UI state is equal over the API. | `test_z_restart_*`, `test_w2_w9_*` |
| W10 | PASS: a v5 DB written by the real W1e server (`3facdcf`, run from `git archive`) migrates to v6. Every pre-existing table's row hash is identical, files are unchanged, and both brands become workspaces with distinct colours. | `test_w10_v5_data_intact`, `evidence/w1_5/w10_migration.json` |
| W11 | PASS: all W1a–W1e files pass. Changed assertions (contract changes): W1a A9 (two unavailable capabilities); W1b browser (brand select → rail clicks); W1c R5/R6 and storage view (detail per workspace); W1e v4→v6. No test deleted. | attempts §1–3 |
| W12 | PASS: create, rename, colour, icon, switch, previous, and the unsaved guard (Stay keeps the text; Discard switches and saves nothing), all with real clicks and typing. | browser suite |
| W13 | PASS: RUNTIME_CONTRACT §0 written. Packages contain no global notes and no other workspace. | `test_w3_w4_w5_w13_*` |
| W14 | PASS: 11 screenshots of the real app with fictional data. | `evidence/w1_5/screenshots/` |
| W15 | PASS: idle RSS 36.9 MB with 4 workspaces (33.1 MB with 200). Idle CPU 0.5 %. Switch median 164.7 ms (click to rendered, from the test process). `GET /api/brands` median 1.49 ms with 50 workspaces. The 201st workspace → 409. Page heap 2.1 MB. | `resources_server.json`, `resources_browser.json` |

**Limitations:** single run, not three (W1c–W1e ran three). Switch timing includes DevTools overhead. There
is no workspace delete, archive or merge. "Unsaved" covers form edits and the consultation and plan editors,
not every input outside a form. A deep link that names another workspace switches to it without the
unsaved prompt, because the browser has already changed the URL. Rail order is alphabetical. This is not
multi-user security.
