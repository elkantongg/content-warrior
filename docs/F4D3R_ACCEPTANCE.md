# F4-D.3R Conversational editing and reference integrity closeout: acceptance

Baseline `2686fe2` (D.3 built). D.3 criteria (`6d5c5c7`) and their recorded results in `docs/F4D3_ACCEPTANCE.md` stay as fixed; D.2R criteria are
unchanged. This document adds **supplementary criteria, fixed before any reproduction or correction**, for the five review findings. Design:
`docs/F4D_ARCHITECTURE.md` §12. Synthetic and fictional data only. No founder data, real migration, Resolve, render, inference, download,
installation, full regression, consolidated regression, sealed Q2 access or migration rehearsal. No frozen AI contract change (f2c-1, f3-1, the
31-key registry, package formats). F4-D.4 is not started.

## Findings to reproduce (against `2686fe2`, before corrections)
| # | Suspected finding | Reproduction (fixed now; kept whatever the outcome) |
|---|---|---|
| F1 | Scope is optional and client-supplied. A save tagged `made_in` = conversation, opened under a narrow scope, can drop or widen the scope and is then accepted as a whole-record save. | Server: open a plan editor scoped to one scene (as the UI does), then PUT with `made_in` = the conversation and (a) no scope, (b) `{"section": "shots"}`, each changing another section. Reproduced if either is 200. |
| F2 | `RecordRefs.list()` resolves every reference row (withdrawn and renewed included) on each conversation load; "saved here" stops at 200 per kind with no continuation. | (a) Count `_view` calls of one `list()` with 5 active and 200 withdrawn rows. Reproduced if > 5 + a fixed page. (b) 250 plan revisions saved in one conversation: reproduced if the 50 oldest cannot be reached by any request. |
| F3 | The pinned context returns every pinned part in full (2.91 MB measured), returns content whose digest does not verify, and filters permissions by substring. | (a) Context size with 20 whole references to 200-item plans. (b) A pinned revision whose stored row is changed (raw SQL, test only) is still returned under `pinned`. (c) A picture id written only in a scene's founder text (not on any card) appears in `permissions_now`. Each reproduced separately. |
| F4 | The pin chooser lists the latest 50 versions only. | Browser: 60 revisions; reproduced if revision 1 cannot be chosen. |
| F5 | Inline editor request races and uncertain saves. | Browser with held responses: (a) save answer lost after the revision was written: reproduced if the editor says "Not saved"; (b) Refresh during a pending save whose answer then arrives: reproduced if the editor ends stale, or claims "up to date" at an older base; (c) Reload (or Refresh of a clean editor) whose answer arrives after new typing: reproduced if the typed text is lost; (d) a stale Refresh answer that arrives after a newer save: reproduced if it changes the editor's base or state. |

A finding that does not reproduce is recorded with its evidence, and nothing is changed for it.

## Rules (decided before code)

**G. Editing grants (F1).** The simplest server-validated binding, with no new table and no new login:
- G-a `GET /api/brands/{b}/conversations/{cv}/edit-grant?kind=&record=&scope=` returns a grant for one editing operation. It writes nothing. It is
  refused (404) unless the conversation is of this workspace and has a project, and the record is of that project; 409 unless the record is a
  draft and the scope exists in its current revision.
- G-b A grant is `g1.<payload>.<mac>`: `payload` = canonical JSON {workspace, project, conversation, kind, record, scope, revision}, `mac` =
  HMAC-SHA-256 under a random key made when the server process starts (never stored, never sent). A restart invalidates grants: the editor is
  told to reopen and keeps its text.
- G-c A plan or direction save whose `made_in` is a conversation **requires** a grant (409 without). The grant must verify and name the same
  workspace, project, conversation, kind, record and the submitted base `revision`. The body's `scope` must equal the grant's scope exactly
  (absent = whole, and only a whole grant allows it). Anything else is 409 and nothing is written. A grant given without that conversation
  `made_in` is refused too.
- G-d A successful granted save returns `edit_grant`: a new grant for the new revision with the same scope. Refresh and reload get a new grant.
- G-e Page saves (`made_in` "page" or absent) stay founder whole-record saves (unchanged). **Boundary, documented not engineered:** a client
  that drops both the grant and the conversation tag is making a page save with the founder's own session; the session is the authority, as on
  the page. Grants narrow conversation operations; they do not authenticate a second actor. No AI, bridge, proposal or specialist path reads or
  issues grants or calls these saves (checked by source scan).
- G-f Moodboards are edited whole in conversations (F4-C.3 accepted); their `made_in` stays provenance only. No board scope exists to bind.

**H. Bounded reference history (F2).**
- H-a `GET .../record-refs` returns all **active** references (at most 20, each resolved), plus the first page of withdrawn or renewed
  references (newest first) and the first page of "saved here" entries, each with an opaque `next` cursor or `null`.
- H-b `GET .../record-refs?part=history&before=<cursor>&limit=<1-50>` and `?part=saved&before=<cursor>&limit=<1-100>` page further. Order is
  stable: history by row id descending; saved-here by (created_at, kind, row id) descending across plan, direction and board revisions. Cursors
  are validated (400 when malformed); a page never repeats or skips a row (checked against the full set).
- H-c Processing is bounded: a request resolves at most 20 + limit snapshots, and its SQL steps (SQLite progress handler) stay within 1.5× when
  the withdrawn history grows from 50 to 2,000 rows and the saved history from 50 to 1,000 per kind.
- H-d Schema **v27, additive only, required for H-c**: indexes `record_refs_conversation(conversation_id, id)` and partial indexes on
  `made_in, created_at, id` of the three revision tables `WHERE made_in IS NOT NULL`. No table, column, row or trigger changes. Without them each
  page scans whole tables. Migration v26 → v27 is tested on a database written by the `2686fe2` code itself.
- H-e Rows stay immutable; renewal links (`renews`) are shown on each entry. Moodboard references and links are untouched.

**K. Pinned context integrity and bounds (F3).** No model receives any of it; `sent_to_ai: false` stays.
- K-a `GET .../pinned-context` is a **manifest** with no content: for each active reference its id, kind, exact address, scope, label, stored
  digest, whether the digest verifies, states, `newer_exists`, current pointers, the byte size of its pinned part, `trusted`, and availability of
  the pictures and evidence references that belong to the part.
- K-b `GET .../pinned-context/{rr}` returns the pinned part, or with `portion=` a narrower part (`section:`, `item:`, `field:` within a whole or
  section plan reference; `group:` within a whole direction reference; an `item:` within a section reference). The pinned digest is verified on
  the whole pinned part first, then the portion is cut from it, never from a later revision.
- K-c Budget: 64 KiB of canonical JSON per returned content. A larger part is not truncated: the answer is 200 with `outcome: "too_large"`,
  its size and the budget, and the list of narrower portions (at most 250). The manifest is bounded by 20 references and holds no content.
- K-d Untrusted content: a reference whose digest does not verify, or whose revision is inconsistent in the history, is `trusted: false`. Its
  content is not returned as context (`outcome: "unverified"`). `diagnostic=1` returns it under `diagnostic_content`, labelled "not verified; not
  context", and never under `content`.
- K-e Permissions by structure: pictures and references are taken from the fields that hold them in the pinned part (card `image`,
  `treatment.references`; direction group links as `consultation`/`versions.links_in`; `evidence_links`), never by text search. Founder text that
  mentions an id adds nothing; text is returned exactly as written.
- K-f Unavailable pictures and references are listed as such (today's permission); bytes are never served.
- K-g `rr_get` (one reference) returns the view without content; "Show pinned content" uses K-b.

**N. Historical pinning (F4).** The chooser pages versions with the Versions route `before` cursor ("Show older versions"), appends options
without duplicates, keeps the selected option, and reloads parts only for the selected address with a sequence guard. Its text says a pinned
version is historical and read-only.

**Q. Inline editor coordination (F5).** No job framework.
- Q-a Per editor one operation at a time: Refresh and Reload are refused while a save is pending (button disabled; message), and Save while a
  Refresh/Reload is pending. Close during a pending save asks, as today, and nothing is drawn afterwards.
- Q-b A Refresh or Reload answer older than the editor's base is ignored. A Reload answer is applied only if no edit happened since it was
  requested (an edit counter); otherwise the editor becomes stale and keeps the new text.
- Q-c Save outcomes: an HTTP 4xx answer is a definitive refusal (409 stale handled as today). A network failure, an unreadable answer or a 5xx is
  **uncertain**: the editor says the outcome is unknown, disables Save and offers "Check outcome".
- Q-d Check outcome reads `versions/{kind}/at?address=<kind>:<id>@<base+1>` (the entry now carries `made_in` per event, read only). Applied when
  that revision exists, was saved in this conversation, and its content equals what was sent; then the editor adopts it. Not applied when it does
  not exist and the record is still at the base: Save is allowed again (and the server's revision check still refuses a duplicate). Otherwise the
  editor is stale with its text kept. Nothing is resent automatically.
- Q-e Multiple editors keep independent state; the restore receipt mechanism is unchanged.

## Criteria (pass/fail fixed before code)
| # | Pass when |
|---|---|
| G1 | F1 bodies (no scope; broader scope; other scope) with a scoped grant are 409 and the database is byte-identical |
| G2 | A conversation-tagged save without a grant, with a malformed grant, a grant with a changed payload or mac, a grant of another conversation, record, kind, project or workspace, or a grant for another base revision is refused (404 only where the address itself is of another scope; else 409); nothing written |
| G3 | A whole grant allows a whole save; scoped grants allow every D.3 S2 in-scope save; the returned `edit_grant` names the new revision and allows the next save, the old grant no longer does |
| G4 | Page saves without grant (made_in "page" or absent) behave as at `2686fe2` (D.3 S1, V14 page steps) |
| G5 | Grant issue writes nothing (bytes and `total_changes`); 409 for a non-draft record or an absent item; 404 for workspace conversations and other scopes |
| G6 | Source scan: no module outside `server.py`, `recordrefs.py`, `planning.py`, `consultation.py` mentions `edit_grant`/`edit-grant`; bridge, proposal and specialist routes reject unknown keys `grant` |
| H1 | First page holds every active reference; `_view` calls per request ≤ 20 + limit (instrumented) |
| H2 | Paging history and saved-here to the end returns every row exactly once in the stated order (checked against SQL), with 2,000 withdrawn references and 250 plan, 120 direction and 120 board saved revisions |
| H3 | SQLite steps per first-page request grow ≤ 1.5× between the small and large histories of H-c; query plans use the v27 indexes |
| H4 | Malformed cursors and limits are 400; another conversation's cursor reveals nothing of it |
| H5 | Migration v26 → v27 on a database written by `2686fe2` code: every row of every table equal, only the five indexes added, failure leaves v26 |
| K1 | Manifest of 20 whole references to 200-item plans holds no content, is ≤ 64 KiB, and is built in ≤ 1 s |
| K2 | A part over 64 KiB returns `too_large` with narrower portions; each listed portion is retrievable within budget and equals the slice of the pinned revision; nothing is truncated |
| K3 | Exact retrieval: content equals the pinned revision's part byte for byte after later saves, approval and supersession |
| K4 | A changed stored row (digest mismatch) and an inconsistent revision give `trusted: false`, `outcome: "unverified"`, no `content`; `diagnostic=1` gives it labelled |
| K5 | Identifier collisions: an id in founder text only, a picture id that is a prefix of another, a reference key contained in another, are not listed; the card picture and treatment and direction links of the part are |
| K6 | Withdrawn and deleted pictures and blocked evidence are listed unavailable; no byte route |
| K7 | `sent_to_ai: false`; `Conversations.context()` output and frozen contract tests (`test_f3b`, D.3 S11) unchanged |
| N1 | Browser: with 60 revisions, "Show older versions" makes revision 1 choosable; the selected option is unchanged after loading older; no duplicate option; parts of revision 1 match it |
| N2 | Browser: a slow parts answer for a previously selected version does not replace the parts of the current one |
| Q1 | Reproductions F5 (a)–(d) pass after correction: (a) "Outcome unknown", then Check reports "saved" with the revision; one PUT only |
| Q2 | Lost before write: Check reports not applied, Save works once, no duplicate revision |
| Q3 | Refresh while saving is refused; Refresh while typing keeps the typed text; a reload answer after typing does not replace it |
| Q4 | Close and workspace switch during pending operations draw nothing and raise no page error |
| Q5 | Two editors keep independent unsaved work through a save, a refresh and an uncertain save in the other |
| Q6 | A 409 refusal still marks stale and keeps the text (D.3 E1 unchanged) |
| T1 | All D.3 server and browser tests (`test_f4d3`, `test_f4d3_browser`) pass, with documented adaptations for grants and the manifest |
| T2 | Materially affected files pass in their last runs: `test_f4d2r`, `test_f4d2r_browser` (receipts), `test_f4d1` (versions entry), `test_f4c3_browser` (board inline), `test_w1_5` (route sweep), `test_f3b` (frozen contracts), and the files whose schema literal changes |

## Tests and runs (fixed before code)
- Reproductions: `tests/test_f4d3r_repro.py` (server) and `tests/test_f4d3r_repro_browser.py` (browser), run against `2686fe2` code before any
  correction; failed runs kept in `evidence/f4d3r/runs/repro/`.
- New: `tests/test_f4d3r.py`, `tests/test_f4d3r_browser.py`.
- Every run through `tests/run_targeted.py` (supervisor; readings every 2 s; thermal 0, normal pressure, swap ≤ 2 GiB admission, ≥ 20 GiB free).
  Output in `evidence/f4d3r/runs/`, never overwritten. Failed runs and denominators kept. No full or consolidated regression; no rehearsal.

## Amendment 1 (after the reproductions, before any correction code; criteria otherwise unchanged)
- H-d index: `record_refs_conversation` is on `(conversation_id)` alone, not `(conversation_id, id)`. Reference ids are random text, so an index
  ending in `id` cannot serve "row id descending" (H-b); SQLite orders entries of an index on `(conversation_id)` by rowid, which is the stated
  order. v27 therefore adds **four** indexes (H-d lists four); "the five indexes" in H5 was a counting error and H5 is judged against the four.
- K-b: within a treatment (`section:treatment`) reference, `references` is also a narrower portion (the treatment's evidence list), next to its fields.

## Amendment 2 (before frontend correction code; resolves a conflict between Q-a and Q1(d))
Q-a refused Save while a Refresh is pending, but Q1 requires reproduction F5(d) (a Save made while a Refresh is pending, whose stale answer then
arrives) to pass. Resolved: Save **is allowed** while a Refresh (a read) is pending, and that Refresh's answer is then ignored (Q-b, an answer
requested before the latest save or older than the base). Save stays refused while a Reload or Check is pending, and Refresh, Reload and Check stay
refused while a Save is pending.

## Amendment 3 (after a failed H3 dev run, before the index change; criteria unchanged)
Dev run `evidence/f4d3r/runs/dev/test_f4d3r.txt` failed H3: the first page of a conversation took 187 → 2,320 (later 324) progress steps ×100
from 50 to 2,000 withdrawn references. Cause: the **active** references are read with `withdrawn_at IS NULL`, and the index on
`(conversation_id)` alone (amendment 1) visits every row of the conversation, withdrawn ones included. The first measurement also grew the
pinned record's own chain (2,000 revisions of the same plan); the harness now puts the extra plan revisions on another record, because chain
length is a separate D.1 cost and not the history this criterion measures. That harness change is recorded here, not hidden.
Correction: `record_refs_conversation` is replaced by two partial indexes, `record_refs_active (conversation_id) WHERE withdrawn_at IS NULL`
and `record_refs_history (conversation_id) WHERE withdrawn_at IS NOT NULL` (both kept in rowid order, as H-b needs). v27 therefore adds
**five** indexes; H5 is judged against these five. Still indexes only: no table, column, trigger or data change. The failed run stays kept.
Correction to this amendment (found when the migration failed with "index record_refs_active already exists", before any run with it): v26
already has the unique partial index `record_refs_active (conversation_id, kind, record_id, scope) WHERE withdrawn_at IS NULL`, which serves the
active read once the plain conversation index no longer competes for it. v27 therefore adds only `record_refs_history`, and stays at **four**
indexes (`record_refs_history` and the three `*_revisions_made_in`); H5 is judged against these four.

## Results
_Not run yet._
