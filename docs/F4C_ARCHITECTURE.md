# F4-C Creative moodboards: architecture and product design

**Status: approved with amendments (review of `dd56b63`, session 68). §12 holds the amendments and wins wherever an earlier section differs.** C.1 criteria: `docs/F4C1_ACCEPTANCE.md`. C.2 built (session 70), with its differences from this design: `docs/F4C2_ACCEPTANCE.md`. C.3 built (session 71), awaiting review: `docs/F4C3_ACCEPTANCE.md`. Written in session 67 (2026-12-16) before anything was built. Code was read at `e4c0c3d`. No inference, Resolve contact,
footage access, download or spend. Requirements: P7, P6, P11, D1–D4, D7, CP1–CP10 (`docs/VIDEO_REQUIREMENTS.md`), spec §15–16.
The criteria in §9 become fixed when they are committed before code, after the review.

## Summary
- A moodboard is **a creative position with its evidence**: what we want it to feel and look like, which references say so, *what exactly* to take from
  each one, and what to avoid. A picture without a stated reason is allowed, but it is shown as "no reason given yet".
- **One record** per board, with immutable numbered revisions. Conversation and pages open the same record. Links to directions, shots and cards name a
  revision; nothing is copied between them silently.
- A board is never required, never created automatically, and never blocks another stage.
- Everything a founder does with a board can be built and verified **without a model**. Suggestions, critique and "what this image shows" stay gated.
- Four things in today's image handling must be corrected first (§1.3). The most important: an exported plan can carry the location data of a photo.

## 1. Audit of the current implementation

### 1.1 What exists and is reused
| Part | Where | Relevance |
|---|---|---|
| Uploaded still images (`im_…`) | `board_images`, `planning.inspect_image`, `POST …/board-images` | PNG/JPEG, ≤ 5 MiB, ≤ 8000 px a side, SHA-256, project-scoped, immutable. Used by storyboard cards only |
| Reference video frames | `evidence` rows of type `frame_image`, file route `…/jobs/…/frames/…` | Immutable, time-stamped, tied to asset and analysis job. Already usable by link |
| Measured colour | `evidence` type `shot`, `mean_rgb` | Mean colour of a whole shot. The only measured colour there is |
| Shot annotations | `annotations` (`note`, `keep`, `avoid`) | Founder words on a moment of a reference video |
| Direction | `directions`, one draft and one approved per project | Decided values: type, colours, composition, rhythm, transitions, atmosphere |
| Plan | `plans`, one draft and one approved per project | Treatment, script, cards, shots, schedule. Item ids survive plan revisions |
| Links that detect change | `footage_links` (shot id, digest, withdraw-only) | The pattern for linking a board to a shot |
| Per-revision decisions | `output_decisions` (append-only) | The pattern for approving one exact revision |
| AI proposals | `proposals.py`: item locks, rejected-op memory, scope, stale check, unforgeable provenance | The path any later AI change must use |
| Change history | `direction_revisions`, `plan_revisions`: full immutable snapshots | The versioning pattern |

There is no "concept" record in the code, and none is proposed (§4.3).

### 1.2 The existing atmosphere board
`cw/web/consult.js` already draws a small "board" inside a direction: up to 6 words, up to 6 reference frames, a note, three colours, type. It takes no
uploads, gives no reason per picture, and there is only one per draft direction. It is the direction's **summary**, not a moodboard.
Decision proposed: leave it unchanged. A founder can start a moodboard from it (a labelled copy). Nothing is migrated.

### 1.3 Corrections needed first (found while reading; none is fixed here)
| # | Finding | Why it matters |
|---|---|---|
| A1 | Uploaded photos keep their embedded metadata, and the HTML plan export embeds those bytes unchanged | A phone photo can carry GPS position, device and time into a file sent to a client |
| A2 | The upload requires the authorisation tick, but `board_images` does not record it, nor who made the image | Attribution cannot survive a revision if it was never stored |
| A3 | `boards/` is missing from the start-up scan for unaccounted files and from partial-file clean-up. Image uploads skip the 5 GiB free-space check | Storage figures can be wrong after a crash |
| A4 | The check reads headers only. A picture that cannot be decoded is accepted, and width and height ignore the rotation flag | Broken or sideways pictures on a board |

Limits that also matter: images belong to a project, so a workspace conversation without a project has nowhere to put one. HEIC, the usual iPhone format, is
refused. Full-size images are sent to the browser; sixty large photos on one page would use a great deal of memory. An image record can never be
removed.

### 1.4 Frozen parts that constrain the design
- The capability registry holds exactly 31 keys, built partly from `proposals.TASKS`. **Adding a `moodboard` task there changes the registry and invalidates the
  sealed Q2 set.** F4-C must not touch `TASKS`, the registry or contract f3-1.
- Conversation and proposal packages are compared byte for byte by existing tests. A board may enter a package only when the founder attaches it.
- The word rules that suggest office tasks already send "mood" to *treatment*. They stay as they are. No new word rules are added.

## 2. Capability specification

### 2.1 A board
| Part | Content |
|---|---|
| Title and **intent** | One or two sentences: what this board argues for. Optional, and visibly empty when empty |
| **Visual language** | Optional notes, each separately lockable: composition, framing, lighting, colour, atmosphere, texture, movement, typography |
| **Sections** | Founder-named groups ("Opening", "Product close-ups"). Optional; order matters |
| **Items** | Up to 60, ordered, size S/M/L |
| Links | What the board informs (§4.3) |
| State | Exploring · approved at revision N · approved, edited since · set aside |

### 2.2 Items
| Kind | Content | Source rule |
|---|---|---|
| `image` | An uploaded image record | Shows its source label always (§2.3) |
| `frame` | A frame of an analysed reference video, by evidence link | Must be an extracted `frame_image` of this project |
| `still` | One frame of the founder's own registered footage | Made on an explicit click, stored once as an image record with clip, frame number and file hash. Labelled "source frame, not the edit" |
| `palette` | 1–12 colours | Each colour states its source (§2.4) |
| `text` | Words, a line, a question | Founder text |

Every item can carry:
- **Aspects:** what it is about (lighting, framing …). Suggested labels plus free text.
- **Stance:** `take` · `avoid` · `unsure`. "Unsure" is a real answer and stays visible.
- **Reason:** "the low side light, not the styling".
- **Annotations:** up to 20, each on a point or a rectangle of the picture, with its own aspect, stance and words.
- **Crop:** a display rectangle. The stored picture is never changed.
- **Lock**, origin and provenance, exactly as plan items have.

Shot annotations already made on a reference video are shown beside its frames. They are read from their own table, never copied.

### 2.3 Source, uncertainty and permission
Kept with the **picture**, not the board item, so that every board and every revision sees the same truth.

| Field | Values |
|---|---|
| Origin | own work · client supplied · third-party reference · stock · **AI-generated elsewhere** · not known |
| Creator, where it was found, licence note | Founder text. An address is shown as text and **never opened or fetched** |
| Certainty | stated by the founder · not certain · not known |
| May appear in finished work | yes · no · **not known** |
| May be shown outside (exports) | yes · no · **not known** |
| May be sent to an AI service | **no** by default, in every case |

- "Not known" counts as **no** wherever a permission is needed.
- Corrections are added, never overwritten. Each board revision notes which source entry was current when it was saved. **Permission is always judged by the latest
  entry**, also for old revisions and restores: permission withdrawn today is withdrawn everywhere.
- Frames of reference videos take theirs from the video. The stored authorisation covers "internal study", so the other permissions start as not known.
- Existing images are migrated as: origin not known, "confirmed at upload; details were not recorded". Nothing is invented for them.
- D4 labels on every picture: *measured reference frame*, *your upload*, *third-party reference*, *AI-generated (made elsewhere)*, *source frame of your footage*.

### 2.4 Colours
| Source | Check in code |
|---|---|
| Brand palette | Must equal a colour in the brand record at the stated version |
| Measured | Must equal the measured mean colour of the linked shot (the rule directions use today) |
| Picked from a picture | Stores picture and position. Labelled "picked by you"; **not** called measured |
| Founder | Any value |

No "dominant colours" are computed in F4-C. It would be arithmetic, not intelligence, but it invites reading a meaning into it. It can be added later as a
labelled measurement.

### 2.5 Alternatives
- A project can hold many boards at once (limit 30 that are not set aside). That is how several directions are explored, while the direction record keeps its one draft and one approved version.
- **Duplicate as alternative** creates a new board that remembers which board and revision it came from.
- **Compare** shows two to four boards side by side: intent, visual language, colours, items only in one of them. It states differences and ranks nothing.
- **Combine** copies chosen items into another board. Each copy remembers its origin.
- **Set aside** keeps the board and the founder's reason. It can be reopened.

### 2.6 What it deliberately is not
A freeform drawing canvas, a web clipper, image search, image generation, automatic tagging, a "style score", or a template gallery. A layout field is reserved in the
format so that free placement can follow in the later interface work without a new record.

## 3. Interaction and conversation

### 3.1 Where a board can be reached
| Place | What is there |
|---|---|
| **Creative Partner** | "Moodboard" beside the message box: start a new one, or open an existing one. Boards linked to this conversation are listed there and open as an inline panel |
| **Moodboards page** (`#/moodboards`) | All boards of the project or workspace, alternatives, compare |
| **References, asset page** | "Add to a moodboard" on a frame |
| **Consultation** | Boards that inform this direction; "use this colour in the draft" |
| **Planning** | Linked references on a treatment field, card or shot |
| **Production** | Linked references beside each shot, read-only |
| **Project overview** | One entry point among the others, with no order implied |

All of them read and write the same record through the same routes. The inline panel is the same component as the page, not a smaller copy.

### 3.2 In the conversation today, without a model
- Creating, opening and linking a board is **the founder's click**. No text is interpreted. If the founder types "make me a moodboard" and no runtime is
  configured, the message is stored and not sent, as now. The always-present button is the honest way in. No canned reply, no keyword trigger.
- A linked board appears in the conversation with its **current** state. If it changed since, it says so. Messages themselves are never rewritten.
- A conversation never creates a board by itself (CP3). Works in a workspace conversation without a project (founder decision 1).

### 3.3 Examples (tests, not modes)
- **Has a vision:** drops in nine pictures, writes a reason on three, links the board to two shots, leaves. No brief, no direction, no approval.
- **Exploring:** board "Warm and slow", duplicates it as "Cold and precise", compares, combines two items, sets one aside with a reason.
- **After filming:** adds three stills of the real footage to see whether the light matches the approved board. Judging that is the founder's; Content Warrior only places them side by side.
- **Never uses one:** nothing on any page asks for it, and no status calls it missing.

### 3.4 Editing
- Add, edit, remove, move (drag, and Move up/down for the keyboard), regroup, resize, annotate, lock. Changes are held in the page and **saved explicitly** as one
  revision, like plans. Leaving with unsaved changes warns.
- Removing an item removes it from the next revision. It stays in the history and can be brought back.
- Functional interface only. No visual overhaul.

### 3.5 Later, with a qualified model (gated; shown so that the record fits it)
"Give me two other directions from this board", "what do these five pictures have in common?", "this is too glossy". The model would answer in the conversation, or
propose **individual changes** to one board revision. The founder accepts them one by one. Until then none of these appears in the interface, not even as a disabled
button that implies it is nearly there.

## 4. Data, versions and authority

### 4.1 Records (schema v23)
```
workspace ─┬─ project (optional) ─── moodboard ──── moodboard_revisions   full content, immutable, numbered
           │                            ├────────── moodboard_decisions   approved rN · approval withdrawn · set aside · reopened
           │                            └────────── moodboard_links       board rN ──► conversation | direction | plan item
           └─ image (board_images) ◄── media_sources (append-only: origin, certainty, permissions, withdrawal)
              reference video (assets) ◄──┘
```
| Table | Key points |
|---|---|
| `moodboards` (`mb_`) | workspace, optional project, current revision, `derived_from` (board, revision). Scope can never change. No delete |
| `moodboard_revisions` | board, number, full content, source-entry numbers, action (`created`, `saved`, `restored`, `combined`; later `proposal_accepted`), detail. Immutable |
| `moodboard_decisions` | board, revision, kind, founder's note. Append-only. State is derived from it, never stored twice |
| `moodboard_links` | board, revision, optional item ids, target, **digest of the target when linked**. Withdraw-only |
| `media_sources` | picture or reference video, sequence number, the fields of §2.3. Append-only, latest governs |
| `board_images` (rebuilt) | The one store for still images. `project_id` may be empty (workspace image); adds `made_from` for footage stills. Same ids, same files, no copy |

Migration: one transaction, existing rows kept, following the table rebuilds in v5, v7 and v14. All rows carry the workspace id behind composite foreign keys. Because
such a key is not checked when the project is empty, the workspace key is declared separately, as `conversations` does.
New module `cw/moodboards.py`. The board format has its own version number, and a reader refuses an unknown one.

### 4.2 Versions
- Every save names the revision it started from. A mismatch is refused, the typed work stays on screen, and the page shows what changed. No automatic merge.
- **Restore** writes the old content as a **new** revision. Nothing is rewound. It lists locked items that would change and asks for confirmation.
- Compare any two revisions: added, removed, moved, changed.
- Approval belongs to **one revision**, like output decisions, and unlike directions and plans. Reason: a board is worked on continuously. Locking the whole record and opening a new numbered one
  after each approval would scatter links and history over several ids. The approved content is equally protected, because no revision can change.
  *Confirmed by the review.*
- Edits after approval do not extend the approval. The board reads "approved at 4, edited since (now 6)".

### 4.3 Who is authoritative for what
| Question | The answer lives in |
|---|---|
| What are we reaching for, and which references say so? | **Moodboard** |
| Which exact type, colours, rhythm and aspect did we decide? | **Direction** |
| What will be written, shown and filmed? | **Plan** |
| What was filmed, and what is on the timeline? | Footage links; Resolve |
| Who made this picture, and what may be done with it? | `media_sources` |

A board can express a concept; it does not define one. A concept can exist without any picture, in a conversation, a brief or a treatment. No concept record is built now, and
nothing in the board record assumes there will never be one (§12.5).

**Links**
- A link says "this board revision informs that". It changes neither side. An approved direction or plan stays untouched, because the link is its own row.
- Shown states: current · board changed since · target changed since · target gone · board set aside · source withdrawn. They inform and **block nothing**. They do not enter the plan's
  source pins, so editing a board never makes a plan "outdated".
- A plan item keeps its link through plan revisions. A new direction version does not inherit links; the page offers to carry them over.

**Using board content elsewhere** is always an explicit founder action through the target's normal save:
- a picture or frame on a storyboard card: same image id or evidence link, no copy;
- a colour in the draft direction: kept with its real source. A measured or brand colour stays that; a picked one becomes a founder colour with the label "from moodboard …, revision …";
- a visual-language note in a treatment field: becomes founder text. It carries no source label in F4-C, because the label list belongs to the frozen plan packages.

### 4.4 Authority
| Action | Founder | AI path (gated) |
|---|---|---|
| Create, open, duplicate, combine | yes | no. May only suggest in words |
| Change an unlocked item or note | yes | as a proposal, accepted per change |
| Change a locked item | after unlocking | refused in code |
| Repeat a rejected change | yes | refused (same fingerprint) |
| Approve, set aside, link, withdraw | yes | never |
| State source or permission | yes | never |
| Say what a picture shows | yes | only as an observation (§6.2), never as fact |

Code enforces this at the route and in the schema, not in the page. Silence is never approval.

### 4.5 Isolation
Every query carries the workspace, and the project where there is one. Ids of another workspace give 404 before the body is read. A workspace board may be copied into
a project of the same workspace, explicitly. A board, its pictures and its sources never cross workspaces. Moving them would be a separate, future founder action.

## 5. Edge cases and failures
| Case | Behaviour |
|---|---|
| Two tabs edit one board | Second save refused; nothing lost on screen |
| Same save sent twice | The second names an old revision and is refused; no double revision |
| Same picture uploaded twice | Recognised by hash in the same **workspace**: one picture, one permission history, also across its projects (§12.2). Never across workspaces |
| Upload breaks off, or the app stops mid-way | No record; the partial file is cleaned at start |
| Picture cannot be decoded, is renamed, or is HEIC | Refused with the reason and what to do |
| Very large picture | Existing limits. Pages use a preview of at most 640 px |
| Rotation flag | Preview and stored width and height follow what is seen |
| Crop or annotation outside the picture | Refused |
| File missing on disk | The item stays with "file missing". Never replaced silently |
| Source withdrawn | Picture hidden on all boards, revisions, cards and exports; title, reason and history stay. Links say so |
| Restoring a revision with a withdrawn picture | Allowed; the picture stays withdrawn |
| Permission not known, export wanted | The picture is left out, with a labelled gap and a count |
| Analysis of a reference run again | Links stay on the earlier run's frames, which are kept |
| Footage clip replaced after a still was taken | The still keeps its stored file hash and says the clip has changed |
| Linked shot removed from the plan | "Target gone"; the link stays in the history |
| Approval races with a save | Approval names its revision; a newer one means refused |
| Founder text that looks like an instruction, or HTML | Stored and shown as text only; fenced as data in any later package |
| Board with pictures only | Valid. Shown as "no reasons given yet", never as an error |
| Board over the limit (60 items, 256 KiB) | Refused with the numbers; nothing cut silently |
| Database from the previous version | Migrated in one transaction, or left as it was |

## 6. What depends on an AI runtime

### 6.1 Dependency table
| Capability | Needs | State |
|---|---|---|
| Records, revisions, annotations, alternatives, compare, links, sources, export | Nothing | **Can be built and verified offline** |
| Frames from reference videos | An analysed reference | Works on synthetic clips |
| Footage stills | `ffmpeg` (installed) and registered footage | Buildable with synthetic clips. Real footage needs its own approval. Needs no Resolve contact, but the clip must be registered |
| Does it help on a real project? | Founder's own use | Founder only |
| Text-only suggestions for a board | A qualified runtime, or the labelled bridge; a decision on the registry and contract | **Gated** |
| Understanding a picture | All of the above, an adapter with image input, per-picture permission, a qualified multimodal model, new evaluation data | **Gated.** Today's adapter is text only |
| Finding or generating pictures | Network or a paid service, rights questions | Not proposed |

No runtime is qualified. `qwen3-vl:4b-instruct` can take pictures but was **rejected** in review (S5 FAIL) and may not be used for this. Hosted inference stays disabled; RC1–RC7 in
`docs/F3I_ARCHITECTURE.md` §4 stay open. F4-C closes none of them.

### 6.2 What the record keeps ready, without building it
- Items already have `origin` and `provenance`; only an acceptance path can set an AI origin. Until that path exists, the server refuses any AI origin on a board.
- A future **observation** ("soft light from the left") gets its own append-only table: the picture, the region, the model and configuration, whether the model **received the
  picture** or only text, and "not verified". It is shown beside the item, never written into it. Accepting one turns it into an item note with AI provenance.
- A future package would carry a board's text, colours, source *type* and revision. Never file names, addresses, creators or another board. Pictures only with the "may be sent to an AI service"
  permission **and** a confirmation for that one request.
- A text-only model must never be shown as having looked at a picture.
- Creative quality of suggestions needs its own evaluation, designed before it is run. Passing fixtures would prove plumbing, not taste.

### 6.3 The registry question (for the review; needed only before C.4)
1. Wait until the Q2 evaluation is finished or retired, then version the registry and contract (f3-2) with a board capability. **Decided by the review.**
2. A separate board-only proposal route outside the registry. Sooner, but the partner could not offer it by itself, and two paths would need joining later.

## 7. Resources and security
- Two derived copies per picture (preview and export), made once at upload by `ffmpeg` with a time limit, through the existing gate that allows one media operation at a time. No background work, no polling.
- Exports embed the export copy without metadata, never the original and not the small preview. The original stays untouched on disk. This also corrects A1 for plan exports.
- Pictures are served only by scoped id. The existing content policy stays: nothing is loaded from outside.
- Quota and the free-space reserve apply to pictures too. Previews are counted.
- Board export: one HTML file and JSON, on request, within the existing 32 MiB embedding limit, with source labels, stances, revision and state.

## 8. Implementation sequence
Each step has its criteria committed before code, targeted tests only, and a stop for review. One full regression at the end of C.3, with its own approval.

| Step | Content | Model |
|---|---|---|
| **C.1 Pictures and records** | Corrections A1–A4; `media_sources`; schema v23; boards, revisions, decisions; routes | No |
| **C.2 Working with boards** | Board page, annotations, sections, palettes, alternatives, compare, combine, history, restore, export | No |
| **C.3 Connected workflow** | Conversation panel, links and their states, use on cards and in the direction draft, production and overview views, footage stills | No |
| **C.4 Text suggestions** | Per-change proposals on one revision | **Gated** (§6.3, qualification) |
| **C.5 Picture understanding** | Observations, image input | **Gated** (separate architecture review) |

Conversation access is in C.3 and not later, so C.1–C.3 are **one milestone**. C.2 alone would be the disconnected gallery the brief warns against, and should not be accepted as "moodboards done".

## 9. Proposed acceptance criteria
All on fictional data and synthetic pictures. A criterion fails if any single case fails.

**C.1**
| # | Pass when |
|---|---|
| M1 | A v22 database with images, plans and cards migrates: same image ids, hashes and file bytes; all plan and direction content identical; a forced failure leaves v22 unchanged |
| M2 | A picture with synthetic GPS, device, XMP and comment data: 0 of those values in the preview, the plan export or the board export. The original on disk is byte-identical |
| M3 | Rotated pictures (8 flag values): preview and stored size match the expected orientation, 8/8 |
| M4 | Undecodable, cut-off, renamed, oversized, HEIC and SVG files: all refused, no row, no file left. Duplicate: one record |
| M5 | A source correction adds a row; history is unchanged; withdrawal hides the picture in **every** route that serves or embeds it, old revisions included |
| M6 | "Not known" is treated as no for export, finished work and AI in every combination (full table) |
| M7 | Revisions, decisions and sources: direct SQL update or delete refused for every table |
| M8 | Stale save, repeated save, stale approval: refused, 0 rows written |
| M9 | Every new route with ids of another workspace, and of another project: 404, no change, 100 % of routes |
| M10 | A forged AI origin, a provenance or a changed scope in a founder save: refused |
| M11 | Crash between file and record: next start reports or cleans it; storage totals equal the files on disk |

**C.2**
| # | Pass when |
|---|---|
| M12 | In the browser: create a board with each item kind, annotate a region, regroup, reorder by pointer **and** by keyboard, save, reload: identical content |
| M13 | Every picture on screen and in the export shows its source label. Measured, picked, brand and founder colours are told apart; a false "measured" or "brand" colour is refused |
| M14 | Restore creates revision N+1 equal to the chosen one; no earlier row changes; locked items that would change are named first |
| M15 | Compare reports exactly the prepared differences between boards and between revisions; no ranking or score in the output |
| M16 | Duplicate and combine keep origin; editing the copy changes nothing in the source |
| M17 | Export leaves out pictures without permission, with a labelled gap and the right count; all text is escaped; nothing is loaded from outside |
| M18 | 60 pictures: the page requests previews only, total under 12 MiB |

**C.3**
| # | Pass when |
|---|---|
| M19 | One board edited in the conversation, then on its page, then in the conversation: one record, consecutive revisions, no copy |
| M20 | A board is started from a workspace conversation with no project, brief, direction or plan |
| M21 | With no board, every existing page and route works; nothing calls a board missing; plan and direction approval behave as before |
| M22 | **With no board attached, conversation and proposal packages are byte-identical to before.** Registry is 31 keys; f3-1 fixtures unchanged |
| M23 | Typing "make a moodboard", with and without the test fixture, creates no board |
| M24 | All link states of §4.3 are produced and shown correctly; none blocks a save or an approval; an approved direction's row is byte-identical after linking |
| M25 | A picture used on a card keeps the same image id; a colour used in a direction keeps its real source |
| M26 | Footage still: one `ffmpeg` call per click, label and file hash stored, a changed clip is reported. Synthetic clip; no Resolve contact |
| M27 | No model call, no outside request and no background work during the whole board test set (measured, not assumed) |

**Founder check after C.3 (not a test):** one real board with the founder's own pictures. Does it say something the direction page could not? If not, revise the design before C.4.

## 10. Risks and challenges
- **Three places describe "the look"** (board, direction, treatment). §4.3 separates them, but the founder will feel the overlap first. The founder check is there for it.
- **Reasons may stay empty**, and the board becomes a gallery after all. The design shows missing reasons and never forces them. That is a nudge, not a solution.
- **Source fields are work.** One choice (origin) is asked at upload, for a whole batch; the rest is optional and honestly "not known".
- **Permissions are the founder's statements.** Content Warrior cannot check copyright, and must not appear to.
- Removing a picture from all boards does not recall exports that were already sent.
- Seen while reading, outside F4-C: permissions would newly apply to pictures in **plan** exports too. Existing plans with unrecorded permission would export with gaps. **Decided: no exception.** Unknown means not exported, old plans included (§12.1).

## 11. Founder decisions (all decided in session 68: 1 yes · 2 yes, separately confirmed, after the impact is shown · 3 yes, left out unless explicitly permitted)
| # | Decision | Recommendation |
|---|---|---|
| 1 | May a board exist in a workspace **without a project**? | **Yes.** Otherwise a brainstorm needs a project first, against CP1. Cost: the image table is rebuilt once |
| 2 | May a picture's file be **permanently deleted**? Today nothing can be. Withdrawal hides it but keeps the file | **Yes**, as a separate, confirmed founder action that keeps the record and its hash. It cannot be undone |
| 3 | Third-party pictures in boards shown to clients | **Left out unless you allow that picture.** Safe by default, one click to change |

Not needed now: any runtime, spend, installation or real footage. For the reviewer: approval per revision (§4.2), the registry question (§6.3), plan exports (§10).

## 12. Amendments from the review (session 68)

### 12.1 Privacy and export
- **Unknown means no.** A picture or reference frame leaves in an export only when the latest entry of its permission history says it may be shown outside. This holds for plans made
  before this rule. Left-out pictures show a labelled gap with the reason and are counted.
- **Inside and outside are different.** Inside the app (this computer, signed in) the founder sees the original. Every file made to be passed on holds only the **export copy**.
- Three files per picture: the **original** (never changed), a **preview** (≤ 640 px, for pages) and an **export copy** (≤ 2560 px, near-transparent quality). The numbers are stored with each copy,
  so larger export sizes can be added later without a new record.
- Copies are rebuilt from an allow-list: only the parts needed to decode the picture are written. Everything else (EXIF, GPS, XMP, IPTC, comments, embedded thumbnails, extra images, data after the end) is not copied. The
  finished bytes are checked again before they are stored **and** when they are put into an export.
- The picture inside an export says nothing about the original's file name.
- **Files already exported cannot be recalled**, and may still contain location data. Content Warrior does not know where they are.

### 12.2 One picture, one permission history
Decision: identity is **the content (SHA-256) within one workspace**.
```
picture (workspace, hash) ── files: original · preview · export copy
   │                      └─ permission history (append-only, latest governs)
   ├─ use: project A  (im_…)  ◄── cards, boards
   ├─ use: project B  (im_…)
   └─ use: workspace  (im_…)
```
- Existing `im_…` ids become **uses** of a picture. They keep working unchanged in plans.
- Using a picture in another project, or moving a board from the workspace into a project, adds a use. It copies neither file nor permissions.
- Uploading the same file again finds the same picture, so a restriction cannot be shaken off by uploading twice. Old duplicates in one workspace are joined at migration.
- Reference videos follow the same rule by their hash: withdrawing one withdraws its frames in every project of the workspace.
- Two workspaces holding the same file hold two unrelated pictures. Neither can learn about the other.
- **Limit:** a re-saved, cropped or resized version is a different file and is not recognised.

### 12.3 Three different acts
| Act | Effect | Undo |
|---|---|---|
| Remove from a board | Next revision lacks the item | Bring it back from the history |
| Withdraw permission | Not served, not exported, anywhere in the workspace. The file stays | A new permission entry |
| Delete permanently | Original and copies are removed from disk. Record, hash, history and a tombstone stay | None. The same file cannot be added to this workspace again |

- **Deletion** first shows every board, revision, card, use and file concerned, with a code for exactly that list. Confirming needs the phrase and the code. If the list changed in between, it is refused and shown again.
- **Crash-safe:** the decision is stored first, and from that moment the picture is gone for every route. Then files are removed, then the deletion is marked finished. An interrupted deletion is finished at the next start. Repeating
  a request gives the same answer and changes nothing. "Recoverable" means the *operation*, not the picture.
- Only file names recorded for that picture are removed. The founder's own file, source footage and other pictures are never touched.
- **Limits of revocation:** exports already made, Time Machine or disk snapshots, and a page that is open right now can still hold the picture. Pictures are served with "do not store", so a reload does not bring it back. Copies a browser kept for up to
  one hour under the earlier version are outside control. The bytes are unlinked, not overwritten.

### 12.4 Safe handling
- Order: one image operation at a time → media gate → **fresh reading** → start. Any thermal pressure, raised memory pressure or missing reading stops it, also while it runs.
- Bounds: 5 MiB file, 8000 px a side, 50 million pixels, 20 s, 1 GiB memory (sampled), output sizes. Anything that does not decode completely is refused.
- The decoder receives a rebuilt file without metadata. Rotation is read by our own code and applied explicitly.
- Colour: the numeric part of an RGB profile is carried over in a new profile without text. Other profiles are dropped, and the record says so.
- F4-C.1R: parsing counts as work too. It starts after admission, under the same time limit. Readings and free space are checked again before storing.
- Space is reserved before work starts, for the file and its copies together, against the quota and the free-space reserve. Video uploads use the same book.
- A picture that decodes but shows damage cannot be detected by software.

### 12.5 Creative architecture
- Every answer about a board gives **both** the current revision and the approved one. *Replaced in session 72 (`docs/F4C_FINAL_ACCEPTANCE.md` R1):* Production names the revision the link names, with its own standing; the latest approved one is shown apart as not linked.
- A later link from a conversation stores the board **and its revision**, so an old conversation still shows what was discussed (C.3).
- Approving a newer revision supersedes the older approval. Both stay recorded.
- Future moodboard intelligence needs a versioned registry and contract. The 31 keys, f3-1 and the sealed sets stay as they are.
- For C.2 and C.3 the requirements stay: direct manipulation, alternatives, revision-aware conversations, connected workflow. **Moodboards are not done until C.1–C.3 are built and validated.**
- Moved from C.1 to C.2: the board export (M2, M17). Moved from C.2 to C.1, server side only: restore and duplicate, because withdrawn pictures must not return through them.
