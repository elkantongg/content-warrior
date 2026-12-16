# F4-C.3 Connected creative workflow

**Criteria fixed before code (session 71, 2026-12-16).** Design: `docs/F4C_ARCHITECTURE.md` §3, §4.3–§5, §9, §12.5. F4-C.2 is substantially accepted at `47f71d9`, with six corrections to make first.
Fictional workspaces, synthetic pictures and synthetic clips only. No Resolve, render, model, network, download, real footage, founder data, backup or migration of founder data. A criterion fails if any single case fails.
Failed runs are kept and listed under Results.

## Scope
In: the six corrections; the board editor inside a conversation; links from a board revision to a conversation, a direction, a treatment field, a storyboard card and a shot; their states; taking a picture, colour or note into an
existing draft; read-only views in Production and Project overview; "Add to a moodboard" on a reference frame; a still from source footage.
Out: attaching a board to an AI package (packages never contain a board yet), suggestions, picture understanding (C.4, C.5, gated); visual overhaul; moving records between workspaces.

## Fixed rules
| # | Rule |
|---|---|
| **N1** | One record. The conversation shows the same editor on the same routes. No second copy of a board, a permission or a link state is stored |
| **N2** | A link is its own row: board, board revision, target, what the target was at that moment. It changes neither side and can only be withdrawn. A newer board revision never moves a link; the founder can renew it, which withdraws the old row and adds one |
| **N3** | Link states are worked out at reading, never stored, and block nothing |
| **N4** | Creating, opening, linking, adopting and taking a still happen on a click that says so. No text is interpreted |
| **N5** | Adopting changes no draft by itself. The server checks the saved board revision and today's permission and answers with the value; the target's own save stores it |
| **N6** | **Historical placeholder**: the same item id with the same reference as in the revision before (or in the revision a board is duplicated or kept from). It may stay after a withdrawal, hidden. **Everything else is a new placement** and needs a source that is not withdrawn or deleted |
| **N7** | A still follows its clip: when the clip's source is withdrawn or deleted in this workspace, the still is hidden too; an explicit "no" on the clip also holds for the still. It is one picture record with its own entries, not a second history of the clip |
| **N8** | Schema v24 only adds two tables (links, stills). No existing table or row changes |
| **N9** | Unsaved work on a board or in a message is never lost by posting, reloading the conversation inside the app, a conflict or a decision made elsewhere. Leaving asks first |

## Budgets
- Still: one `ffmpeg`, at most 30 s, 1 GiB, frame number below 4500, clip inspected before and unchanged since. One media operation at a time; pressure normal and thermal 0 before and during, or refused.
- The limit on previews is 2 MiB each, so a 60-picture board is guaranteed only under 120 MiB; what is measured is reported beside it and not as a guarantee.
- Reading links: no file opened, no process. No polling and no timer.
- Tests: targeted files only, one at a time. Before each: pressure 1, thermal 0, all readings present; otherwise no run. **No full regression.**

## Closeout criteria
| # | Pass when |
|---|---|
| **X1 Locks at restore** | Restoring a revision in which a locked item or note is the same but **not locked** is refused until exactly these ids are confirmed; the answer says for each whether it is changed, removed or only unlocked, and the page shows it. Unlocking through a normal save stays possible |
| **X2 Decisions during editing** | While revision N is being changed, another page saves N+1. Withdrawing the approval, or any decision that answers with another revision, keeps the base at N. The next save is refused with the conflict shown and N+1 stays untouched. The same for "save mine on top" when N+2 came in between, for unlocking, and for work typed while a save is on its way |
| **X3 Permission** | After a withdrawal (picture and reference), each of these is refused and writes nothing: the same picture as a second item, in another item, as the source of another picked colour; the same frame again; the same measured colour again in another palette; a removed item brought back; selective copying of a palette with a measured or picked colour; duplicating into a project. Each of these is allowed: saving other changes while the placeholder stays, renaming a kept colour, restoring, duplicating in the same place (hidden there as well) |
| **X4 Origin** | An item copied from another board, removed, and later saved again under its id without its origin: refused. With another origin: refused. With its origin: stored. Also when several revisions lie between, and when own work is kept as an alternative board |
| **X5 Export summary** | With unsaved changes the page counts left-out pictures of the saved revision and names that revision; it equals the count in the exported file. It is right again after saving and for an old revision |
| **X6 Sixty demanding pictures** | 60 different detailed pictures with previews as near the limit as the encoder gives: page works, previews only, none asked for twice. Reported apart: bytes measured, guaranteed bound, decoded size. The C.2 figure (1.7 MiB) is labelled as a measurement of simple pictures |

## Criteria
| # | Pass when |
|---|---|
| **M19** | One board edited in the conversation, then on its page, then in the conversation: one record, revisions N+1, N+2, N+3, no copy |
| **M20** | A board is started from a workspace conversation with no project, brief, direction or plan |
| **M21** | With no board, every existing page and route works; nothing calls a board missing; plan and direction approval behave as before |
| **M22** | With no board attached, conversation and proposal packages are byte-identical to before, also when boards and links exist. Registry is 31 keys; f3-1 fixtures unchanged |
| **M23** | Typing "make a moodboard", with and without the test fixture, creates no board and no link |
| **M24** | All link states (current · board changed since · target changed since · target superseded · target gone · board set aside · source withdrawn) are produced and shown correctly; none blocks a save or an approval; an approved direction's row is byte-identical after linking |
| **M25** | A picture used on a card keeps the same image id; a colour used in a direction keeps its real source |
| **M26** | Still: one `ffmpeg` call per click for a new frame, none for a frame already taken; label and file hash stored; a changed or missing clip is reported. Synthetic clip; no Resolve contact |
| **M27** | No model call, no outside request and no background work during the whole board test set (measured) |

| # | Supplementary: pass when |
|---|---|
| **Y1 Conversation references** | A conversation keeps the revision it was linked at and still opens that one after later saves, and says what is current and approved. Messages are unchanged. A renewed or withdrawn reference stays in the history of the conversation |
| **Y2 Unsaved work** | With unsaved board changes and a half-written message: posting a message keeps the board changes; opening another conversation, page or workspace asks; staying keeps both; a conflict inside the conversation offers the same three ways as the page. The half-written message comes back after visiting the board page |
| **Y3 Link rules** | Linking needs an existing board revision and an existing target of the same workspace; a project board cannot be linked to another project; a workspace board can be linked to a project's records. The same link twice is refused. Changing or deleting a row by direct SQL is refused; withdrawing happens once |
| **Y4 Versions** | A link on a card, shot or field is still shown in the next plan version, with "changed since" when its content differs. A new direction shows no link of the old one and offers to carry it over, which makes a new row |
| **Y5 Adoption** | From a saved revision only. Picture from a workspace board: a use in the project, same picture, no file. Measured stays measured with its shot; brand stays brand while the record still has it; picked and own colours become founder colours naming board and revision. A note becomes founder text without source label. Withdrawn or deleted source: refused by the server, also when the draft save is sent directly. Approved directions and plans are not changed |
| **Y6 Production and overview** | Production shows for each shot the linked board at its approved revision, or the linked one labelled "exploring", with no control to change anything. Overview has one entry point. Neither read writes |
| **Y7 Frame to board** | "Add to a moodboard" opens the chosen board with the frame on it, unsaved; nothing is stored before Save |
| **Y8 Still: right frame** | The stored picture is frame N (checked by its synthetic content), also the first and last one, and upright for a rotated clip. Without private metadata in any copy |
| **Y9 Still: refusals** | Not inspected, changed, missing, withdrawn, HDR, frame beyond the end or the limit, time or memory over the bound, another media operation, no authorisation: refused with the reason, no row, no file, no process left |
| **Y10 Still: permission** | N7 in pages, cards and exports; export only after an explicit yes on the still itself |
| **Y11 Isolation** | Every new route with ids of another workspace or project: 404 and nothing changed |
| **Y12 Migration** | v23 (synthetic) to v24: every existing row identical, foreign keys clean; a failed migration leaves v23 |
| **Y13 Honest labels** | A still says "Source frame, not the edit". Markup in titles and notes is text. Nothing is called suggested, recognised or matching |

## Results
Not run yet.
