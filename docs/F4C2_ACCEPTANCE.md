# F4-C.2 Interactive moodboards

**Criteria fixed before code (session 70, 2026-12-16).** Design: `docs/F4C_ARCHITECTURE.md` §2–§5 with the amendments in §12. F4-C.1 and C.1R are accepted for offline development at `2b83a1a`.
Fictional workspaces and synthetic pictures only. No Resolve, render, model, network, download, real photo, founder data or migration. A criterion fails if any single case fails. Failed runs are kept and listed under Results.

## Scope
In: moodboard page for a project and for the workspace itself; upload, reuse and reference frames; sections, order, sizes; points, areas and crop; visual language, palettes, take / avoid / unsure; alternatives,
comparison, selective copying between boards; history, restoring, conflicts, approval, locks; source and permission; permanent deletion page; HTML and JSON export of a board.
Out (C.3): conversation panel, links to directions, plans and shots, footage stills, entry points on other pages. Out (gated): everything with AI. **C.2 alone does not complete moodboards.**

## Fixed rules
| # | Rule |
|---|---|
| **L1** | No new table and no schema change. The page holds no second copy of a record: boards, pictures and permissions come from the existing routes and are changed only through them |
| **L2** | Every save names the revision it was made on. Work on screen is never discarded without an explicit choice: not by a conflict, a refusal, a lost connection or a locked part |
| **L3** | Nothing is required to explore: a title is enough. Empty reason, source or intent is shown as such and never as an error. The existing upload confirmation ("I am authorised") stays |
| **L4** | Copied items name board, revision and item they came from. Only the server writes this; a save that invents or changes it is refused |
| **L5** | Comparison states differences. No score, rank, recommendation or "best" |
| **L6** | The page asks for previews only. The original opens only on an explicit click |
| **L7** | A board export judges permission in one moment after the file is finished (C.1R, R7), embeds only checked export copies, and names no file name, place where it was found, licence note or decision note |
| **L8** | A crop is a way of looking, not a removal. An exported picture is whole, with the crop drawn on it, and the file says so |
| **L9** | Deleting permanently is separate from removing from a board and from withdrawing permission. It shows the complete impact first and needs the typed phrase |

## Budgets
- One file at a time is uploaded. One `ffmpeg` at a time, as in C.1. No polling, no timer while nothing is dragged.
- 60-picture board: previews only, under 12 MiB for the whole page including code and records. Changing, moving and resizing items asks for no picture again.
- Export: 32 MiB of embedded pictures at most, as for plans. Tests: one browser, one server, one test file at a time. Before each run: pressure normal, thermal 0, all readings present; otherwise no run.

## Criteria
| # | Pass when |
|---|---|
| **M12** | In the browser: create a board with each item kind, annotate a region, regroup, reorder by pointer **and** by keyboard, save, reload: identical content |
| **M13** | Every picture on screen and in the export shows its source label. Measured, picked, brand and founder colours are told apart; a false "measured" or "brand" colour is refused |
| **M14** | Restore creates revision N+1 equal to the chosen one; no earlier row changes; locked items that would change are named first |
| **M15** | Compare reports exactly the prepared differences between boards and between revisions; no ranking or score in the output |
| **M16** | Duplicate and combine keep origin; editing the copy changes nothing in the source |
| **M17** | Export leaves out pictures without permission, with a labelled gap and the right count; all text is escaped; nothing is loaded from outside |
| **M18** | 60 pictures: the page requests previews only, total under 12 MiB |

| # | Supplementary: pass when |
|---|---|
| **U1 Places** | A board is created, edited and reopened in a workspace **without any project**, and in a project. Neither list shows the boards of the other place. Switching workspace shows nothing of the first one |
| **U2 Pictures in** | Upload by file choice and by dropping a file; several at once with one good and one refused file: the good one is added, the refused one is named with its reason. Reuse of a picture from another project adds a use, no file, and the same permission history |
| **U3 Pointer** | Real pointer drags move an item within a section, into another section and into an empty one; dragging the corner changes the size. A cancelled drag changes nothing |
| **U4 Keyboard** | Without pointer: move earlier and later, change section and size, add a point and an area, remove an item. Focus stays on the moved item and its new position is announced |
| **U5 Two editors** | Two open pages save the same revision: one is stored, the other keeps every typed word, sees what the other one changed, and can (a) save on top as a new revision, (b) keep its work as an alternative board, (c) take the stored one after a warning. Nothing is merged automatically |
| **U6 Failures** | Server stopped, validation refusal, locked part, withdrawn picture: the message names the reason, the work stays, and a later save stores it. Leaving the page or the workspace with unsaved work asks first |
| **U7 Revisions** | An old revision opens read-only and equals its stored content. After a later save, approved and current revision are both shown with their numbers. Approval names the revision on screen; a newer one in between means refused |
| **U8 Locks** | A locked item or note cannot be changed or removed on the page or by direct request; its place in the order may change. Unlocking is its own saved step |
| **U9 Origin** | Combine copies exactly the chosen items, refuses withdrawn or deleted pictures, more than 60 items and an outdated target, and is one transaction. Forged, changed or dropped origin: refused, nothing written |
| **U10 Withdrawal** | After withdrawal the picture is gone from the board, an old revision, the comparison, the cover, the picture chooser and the export, while title, reason and history stay. Undone by a new entry only |
| **U11 Deletion** | The page lists every board, revision, plan, card, use and file of a prepared case exactly as the server does. Without the phrase nothing can be sent; an impact that changed meanwhile is shown again and nothing is deleted. Afterwards every place shows "permanently deleted" |
| **U12 Export privacy** | Pictures and a reference frame with synthetic GPS, device, XMP and comment data: none of these values and none of the L7 fields occurs in HTML, JSON or the decoded pictures. Copies pass the C.1 check. A withdrawal while the export is made: refused. An old or approved revision can be exported and says which it is |
| **U13 Isolation** | Every new route with ids of another workspace or project: 404, nothing changed. A comparison or copy can never name a board of another workspace |
| **U14 Honest labels** | Markup in every text field is shown as text in page and export. "Not known" is never shown as a fact or a yes. Uploader and creator stay apart |
| **U15 Untouched** | Registry 31 keys, f3-1 and package fixtures unchanged; schema 23; no process other than `ffmpeg`, the test server and the test browser; no request to another host. `tests/test_f4c1.py` and `tests/test_f4c1r.py` pass without a loosened criterion |

## Residual limits carried over from C.1R (recorded, no remediation here)
- The time limit covers work on a new picture, not the re-check of stored copies at export (at most 32 MiB per export).
- Waiting uploads are held in memory (5 MiB each, at most 32 requests). The decoder's memory is sampled, not capped; one that ends within 50 ms is not measured.
- Free space can change between the last check and the moment of storing.
- Table-based and grey colour profiles are dropped. No real camera file was tried. A picture that decodes but shows damage is accepted.
- Delivered bytes cannot be recalled. Stops were simulated, not produced by cutting power.

## Results
Session 70, 2026-12-16. **M12–M18 and U1–U15: pass**, on synthetic pictures and fictional workspaces. Awaiting independent review.

| Criteria | Where shown |
|---|---|
| M12, M13, U2 (upload), U3 | `test_f4c2_browser.Build.test_m12_every_kind` (real mouse, keys, file input and file drop); within one section: `Sixty` |
| M14, U7, U8 | `Keep.test_u7_u8_m14_revisions_locks`, `test_f4c2` |
| M15, M16, U9 | `Compare`, `test_f4c2` |
| M17, U12, U13, U15 | `test_f4c2`; `evidence/f4c2/u12_private_data.json`, `u13_isolation.json`, `u15_processes.json`. Every browser class also fails on a request to another host |
| M18 | `Sixty`; `evidence/f4c2/m18_sixty.json`: 60 picture requests, all previews, 1.7 MiB for the whole page (limit 12); none again after moving, resizing and saving; no request in 2 idle seconds |
| U1, U4, U14 | `Build` |
| U5, U6 | `Keep` (two open pages; server stopped and started; leaving the page, the workspace and the browser page) |
| U2 (reuse), U10, U11 | `Permission` |

**Tests:** 25 new (14 server, 11 browser); 28 targeted files, **243/243** in their last run. Every run in order, with the readings before it: `evidence/f4c2/targeted_runs.txt`. No full regression.
After the last page change the files that open a page in the browser were run again; server-only files were not, as no server code changed after their run.
Screenshots: `evidence/f4c2/screenshots/`.

### Failed runs (kept in `evidence/f4c2/`)
| Run | Result | Cause |
|---|---|---|
| Rehearsal attempt 1 | stopped | The documented version check could not open a database whose journal was in use. Procedure corrected |
| Server run 1 | 13/14 | Test: the marker "found" also matches the word "founder" |
| Browser run 1 | 5/11 | Test: the prepared reference had no analysis summary; three failures were only consequences of an earlier one |
| Browser run 2 | 0 run | Test: the preparation tried to change a finished job, which the database refuses |
| Browser runs 3, 4 | 8/11, 0/3 | Tests: preparation still incomplete, one wrong expectation of a size (0.05 instead of 0.1), one text compared after capitalisation, one restore case that changed nothing locked. **Page:** a fast change right after opening "About, section, size, lock" closed it and lost the focus |
| Browser runs 5, 6, 7 | 10/11, 4/5, 0/1 | Test: drag ends lay outside the window or under the fixed bar. The test now checks both ends first |
| `test_w1a` | 13/15 | Contract: a new section in the navigation. **Page:** timers and animation frames, which A10 forbids. Removed, rule unchanged |
| `test_w1c_browser` | 4/5 | **Page:** the added section pushed Storage and Global settings out of the window. Sidebar entries are now closer together and the sidebar scrolls |
| `test_w1b_browser` | 4/5, three times | **Page:** a leave warning was registered on every page and changed the timing of reloads. The unchanged version passed. Now registered only when a board is opened for editing |

Seen on screenshots and corrected: the word "null" in the deletion dialog; the move handle covering words on text items.

### Changed existing tests
- `test_w1a`: "Moodboards" added to the expected navigation; `moodboard.js` added to the files checked for unsafe markup. No rule loosened.
- `test_f4c1`: the helper that prepares a reference accepts an optional analysis summary. No check changed.

### Differences from the design
- Copying items between boards is stored as a `saved` revision with a description, not as its own action "combined": the list of actions is fixed in schema v23, which L1 does not allow to change.
- Boards in comparison and copying belong to the same place. A workspace board enters a project as an alternative (duplicate).
- The page scrolls near the window's edge only while the pointer moves (no animation frames); the wheel works during a drag.

### Limits
- One browser (Chrome), mouse and keyboard; no touch, screen reader or Safari. Lists were set by script in the tests. No real photo and no founder data.
- Restoring names locked parts whose **content** changes. If only the lock itself is absent in the old revision, it is removed without being named.
- Visual-language notes cannot be copied between boards selectively. Permission is set per picture, not for several at once. Undo is the revision history only.
- Nothing typed is stored before Save: a crash of the browser loses it.
- Exports state file-free source labels; file names, licence notes and places found are left out on purpose, so they are not a licence record.
- C.3 is not built: no conversation, no links to directions, plans or shots, no footage stills. **Moodboards are not complete.**
