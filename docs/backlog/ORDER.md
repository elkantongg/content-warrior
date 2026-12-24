# Reconciliation order for the product heads (issue #148)

Against `main` `2db08dc`. Heads are those in `INVENTORY.md` without PRs 1, 3, 5, 54, 60: 32. **By reading and textual merging only; no head was run or tested.**

Method: TypeScript parser over `cw/web` at each head's merge base and at its head, comparing top-level functions; `git merge-file` of each head's change onto `main`.
"Clean" = no text conflict in any of its `cw/`, `tests/` and acceptance files. It does not mean the head works.
Value is a judgement from each head's stated purpose: **H** founder's typed work or records can be lost, stale or misapplied; **M** better inspection; **L** convenience.

## The order (one row per head; go top to bottom, one head per file at a time)
| Step | PR | File: existing functions changed (new helpers) | Value | On `main` `2db08dc` |
|---|---|---|---|---|
| done | 44 | `app`: `storagePage` (`st*`) | – | In `396369e` (#149); 22 of 24 `st*` units identical, `stBytes`, `stProjects` corrected there |
| done | 45 | `app`: `storagePage` (`st*`) | – | Superseded by `396369e`, which took only its all-project reference count |
| done | 84 | `partner`: `bridgeBox` (`mb*`) | – | Ported in `2db08dc` (#157); 17 of 18 units identical, `bridgeBox` corrected there |
| 1 | 51 | `app`: `projectEditPage` | H | Clean. Open #159 ports a later source (`4eb78d1`): finish that, not this head |
| 1 | 7 | `office`: `workPackageView` (`package*`) | H | Clean. Open #158 ports a later source (`526e4e4`) with `PR_7.md` corrections: finish that, not this head |
| 2 | 112 | `app`: `briefForm`, `briefHistory` (`brf*`) | H | Clean |
| 2 | 116 | `app`: `brandEditPage` (`bpf*`) | H | Clean |
| 2 | 128 | `app`: `settingsPage`, `founderPrefs` (`gn*`) | H | Clean |
| 2 | 124 | `app`: `wsForm`, `createWorkspaceDialog`, `editWorkspaceDialog` (`wi*`) | H | Clean |
| 2 | 120 | `app`: `projectsPage`, `projectPage` (`pe*`) | H | Clean |
| 3 | 76 | `partner`: `conversationPanel` | H | **1 conflict** in `conversationPanel` (changed by #157): redo by hand. Stacked on PR 74 |
| 3 | 80 | `partner`: `offersBlock` (`oc*`) | H | Clean |
| 3 | 92 | `partner`: `holdBox` (`pr*`) | H | Clean |
| 3 | 88 | `partner`: `unreadableBox` (`ur*`) | H | Clean, but **rename first** (below) |
| 4 | 68 | `agency`: `routePanel`, `messageRouting`, `agencySection` (`route*`) | H | Clean |
| 4 | 64 | `agency`: `runsBlock` (`run*`) | H | Clean |
| 4 | 72 | `office`: `taskCard`, `tasksSection` (`ot*`) | H | Clean |
| 5 | 49 | `app`: `referencesPage`, `uploadHistory` (`ur*`) | M | Clean, but **rename** clashes with 88 |
| 5 | 132 | `app`: `referencesPage`, `assetCard` (`rl*`) | M | Clean alone; 1 conflict after 49 |
| 5 | 136 | `app`: `partnerPage`, `brandContext`, `referencesPanel` (`pcs*`) | H | Clean |
| 5 | 36 | `app`: `assetPage` (`mp*`) | M | Clean |
| 6 | 108 | `partner`: `groundingLine` (`gt*`) | M | Clean |
| 6 | 96 | `partner`: `deliverablesBlock`, `statementsBlock` | M | Clean |
| 6 | 100 | `partner`: `contractBlock` (`cd*`) | M | Clean |
| 6 | 104 | `partner`: `runtimeBox`, `eligibilityLine`, `recordsPanel` (`auth*`) | M | Clean |
| 6 | 40 | `app`: `decisionsSection`, `factsSection` (`lin*`) | M | Clean, but **rename** clashes with 28 |
| 6 | 28 | `studio.js` (none of the five files) | M | Clean, but **rename** clashes with 40 |
| 6 | 16 | `overview.js` | M | Clean |
| 6 | 20 | `production.js` | M | Clean |
| 6 | 24 | `footage.js` | M | Clean |
| 6 | 32 | `consult`: `Consult.mount` (one line); `moodlink.js` | M | Clean |
| 7 | 138 | `moodboard.js` | L | Clean. Correct first (`PR_138.md`) |

Steps: 1 finish work in flight; 2 app page writes; 3 conversation; 4 agency and office; 5 reference views; 6 inspection views; 7 usability.
Steps 3 and 4 touch other files than step 2 and can run beside it.

## Real overlaps, by function
| Where | Between | Evidence |
|---|---|---|
| `referencesPage` (`app.js`) | 49 and 132 | 1 text conflict when both are applied |
| `projectEditPage` (`app.js`) | 51 and #159 | 3 conflicts; alternatives, take one |
| `workPackageView`, `packageChangeNote`, `packageChanges` (`office.js`) | 7 and #158 | 4 conflicts; alternatives, take one |
| `conversationPanel` (`partner.js`) | 76 and `main` | 1 conflict |
| `storagePage` (`app.js`), `bridgeBox` (`partner.js`) | 44, 45, 84 and `main` | Already reconciled |

No other two heads change the same existing function in `app.js`, `partner.js`, `agency.js`, `office.js` or `consult.js`.
Applied in turn onto `main` (`app`: 36, 40, 49, 51, 112, 116, 120, 124, 128, 132, 136; `partner`: 80, 88, 92, 96, 100, 104, 108; `office`: 7, 72;
`agency`: 64, 68), the only conflict was at 132.

## Name clashes that a clean merge hides
The scripts are classic scripts sharing one global scope; `index.html` loads `app.js` before `partner.js` and `studio.js`.
| Name | Defined by | Effect if both land unchanged (JavaScript rules, checked with stand-in snippets, not with the heads) |
|---|---|---|
| `urBytes` | 49 `const` in `app.js`; 88 function in `partner.js` | `partner.js` fails to load: "already declared" |
| `urRow` | 49 and 88, both functions | 88's silently replaces 49's |
| `linOwn` | 40 `const` in `app.js`; 28 function in `studio.js` | `studio.js` fails to load |
| `linTime` | 40 and 28, both functions | 28's silently replaces 40's |

## Dependencies
- No head was seen calling a function that only another head defines (search of added call sites).
- Each `-02` head already holds its `-01` draft in history; 76 is the only one whose base branch is another draft (74).
- #159 changes `route`, `confirmDiscard`, `setWorkspace` and `state`. 112, 116 and 128 also register leave or unload guards: after #159, check whether they should use its guard.
- After step 2 starts, later `app.js` heads must be re-merged against the new `main`; the results above are only for `2db08dc`.

## Limits
Text merges say nothing about behaviour. Server code was not reviewed. New test files were not run and pinned test counts were not checked.
Cross-head use of state, DOM ids or CSS classes was not analysed. #158 and #159 are open, not merged.
