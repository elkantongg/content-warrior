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
Not run yet.
