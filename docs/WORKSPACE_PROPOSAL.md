# Proposal — first functional brand-aware creative workspace (W1)

**Status (session 13, 2026-12-06): founder amendment v10.2 (adaptive creative delegation and user control,
`docs/VIDEO_REQUIREMENTS.md` D1–D8) is authoritative. The roadmap after W1.5 is in §7 (proposed). Nothing
new is built; W1.5 still awaits review.**

**Status (session 12, 2026-12-06): W1e built. W1.5 (independent creative workspaces) built and
builder-validated (`docs/W1_5_ACCEPTANCE.md`); stop for review.** W1.5 makes the app workspace-first:
one founder, many independent workspaces, each one a brand record with everything scoped to it, switched
from a rail. This is authoritative (see `docs/VIDEO_REQUIREMENTS.md`, "Workspace-first architecture").
Multi-user accounts are superseded and deferred.

**Status (session 10, 2026-12-06): W1a BUILT and accepted as a narrow foundation; W1b BUILT and
conditionally accepted; W1c BUILT and conditionally accepted; W1d BUILT (builder-validated,
awaiting independent review); W1e PROPOSED.** Reconciled with the reviewed
roadmap: W1d is creative deliverable *planning*, not immediate Resolve or static-render
integration, and every AI function stays conditional on an authorised runtime (C2). Where older
text below says otherwise, §5 wins. Original status: the independent reviewer
provisionally supported the architecture (local browser app, Python backend, SQLite, lightweight
frontend, provider-independent runtime). The founder authorised that bounded architecture and the
`~/Movies/CW-WORKSPACE` data location for W1a. **W1b needs a new independent review first.**
Original status line: PROPOSED, not implemented (2026-12-05, session 6). It covers P1, P2, P4, P5 and P6 in `docs/VIDEO_REQUIREMENTS.md`. Nothing
here is built. Building it is an architecture-level change, so it needs founder approval.

## 1. What it is
A local, single-founder workspace where a client's brand knowledge, reference videos and their
measured evidence, consultation views and deliverable choices live together. The founder reaches
it through a conversation and through direct views. It is designed to be useful **today without
AI** (deterministic measurement, structured brand records, verified production) and to gain AI
interpretation through one provider-independent adapter once the runtime is decided (C2).

**Challenge to the brief:** a "conversational interface" with no authorised AI runtime is a
command interface. Building it first would be decorative (P13 forbids fake activity). This
proposal therefore builds the conversation layer **last**, as a shell tested against a labelled
fake runtime, and never presents deterministic output as AI judgement.

## 2. Architecture (simplest that fits; no new installs, no spend)
- **One local Python 3.13 process** on loopback (127.0.0.1) with a per-launch token. It uses the
  stdlib HTTP server pattern already hardened in the bridge (C4: token before body, body limits,
  socket timeouts). Plain HTML/JS pages, no build step, no framework. A framework would need
  install approval and is not requested.
- **State:** SQLite (installed) is authoritative for clients, brand facts, assets, evidence,
  decisions and jobs. Files live under `~/Movies/CW-WORKSPACE/<client_id>/`, inside the Resolve
  sandbox's readable area, so assets can go to the bridge without copying. Conversations are
  stored but are **never** the source of state (CLAUDE.md).
- **Code layout:** promote verified experiment code into a package (`cw/`) unchanged in behaviour,
  with its tests: `analysis/` ← exp 005 `analyze.py`, `report.py` · `bridge/` ← exp 004 `client.py`,
  `publish.py`, `verify_export.py` · `render_static/` ← exp 001 · `runtime/` ← exp 007
  `session.py` (bounded session, stop rules, verified unload).
- **Not included:** multi-user, client logins, hosting, phone delivery, Notion, multi-agent
  orchestration, a native timeline editor (Resolve stays authoritative).

## 3. Components
Labels used throughout the UI and the data: `measurement` (deterministic tool) · `rule`
(deterministic code applying a stated rule) · `founder` (founder-entered or approved) ·
`ai_inference` (model output, unverified until reviewed) · `verified_execution` (output checked by
`verify_export`). Every record carries one label, its source and a timestamp.

### 3.1 Persistent brand knowledge (P2): buildable now
- Records per client: brand profile (palette hex, typefaces, tone words, audiences, do/don't),
  brand assets (guides, logos, approved footage) with sha256, and a **decision log** (approved or
  rejected choices: who, when, why, link to evidence).
- **Isolation in code:** every query and file path is resolved from an explicit `client_id`, and
  the data access layer refuses cross-client reads. Tests prove that a request for client A cannot
  return B's records or files, including via path traversal.
- Provenance: AI may only *propose* brand facts (`ai_inference`, pending). They become `founder`
  facts only through an explicit founder approval action.
- Deterministic extraction: palette from logo/image files via FFmpeg (labelled `measurement`).
  PDF brand guides cannot be read yet (no poppler/Ghostscript, so it needs install approval).
  Until then, entry is manual or plain-text/HTML.

### 3.2 Primary conversational interface (P1): shell buildable, AI blocked
- One chat per client project. The founder's messages are routed to (a) **deterministic commands**
  (e.g. "analyse reference X", "show pacing", "list approved colours"), which run now, or (b) the
  AI runtime, which is **blocked**.
- **Runtime adapter (provider-independent):** `respond(context, messages, images) →
  {text, claims[{statement, cited_ids, label}]}`. Context holds only records from the active
  client, each with an id. Implementations: `NoRuntime` (answers "AI runtime not configured",
  the default), `OllamaRuntime` (reuses exp 007 `session.py`, only if the founder accepts a
  resource criterion), and later hosted adapters (each needs spend and data-terms approval).
- **Grounding check (deterministic, after every AI response):** cited ids must exist in the
  supplied context and the client scope; numbers must match the cited record (exp 005 lesson:
  necessary, not sufficient); uncited claims are shown as `ai_inference, unsupported`. Failed
  checks are shown, never hidden.
- **Permissions in code:** the model can only *propose* actions from an allowlist. Renders,
  publication, brand-fact approval and any external call need a founder click, enforced in the
  server, not the prompt. Each call has a timeout, token cap, retry cap and spend counter. The
  server never switches provider silently.

### 3.3 Reference video uploads and evidence-backed analysis (P5): measurement now, semantics blocked
- Browser upload into the client's `references/` inbox. Treated as untrusted: size and duration
  caps, ffprobe validation with a timeout, sha256, read-only originals, and the source of
  authorisation recorded (founder confirms they may analyse it).
- Analysis = exp 005 (C5) unchanged: cuts, pacing, per-shot colour, loudness, silence and
  frame-exact extraction. Every result is stored as an evidence record (id, source timestamp,
  frame index, value, `measurement`). The existing HTML evidence report is kept.
- Every output lists what is not measured: motion, typography, objects/faces, speech, music
  structure, narrative, style/brand fit. Semantic interpretation of frames is **blocked** (C2).

### 3.4 Interactive visual consultation (P6): measured views now, interpretation blocked
- A reference view: shot strip (thumbnail per shot at its timestamps), pacing chart, per-shot
  colour swatches, loudness curve. Clicking any element opens the exact frame and its evidence id.
- **Brand comparison by rule:** reference palette against the brand palette (colour distance),
  and reference shot length against a founder-entered target. Labelled `rule`, with no taste
  claims.
- **Founder annotations** pinned to timestamps (`founder`). They become the brand's taste record
  and are later used as AI context.
- **Blocked or unmeasured:** typography, composition, transition type and mood. The view shows
  them as "not measured", never as a guess.

### 3.5 Creative recommendations and deliverable selection (P4): selection now, AI recommendations blocked
*Superseded in part by §5 (session 8): W1d plans deliverables; it does not execute Resolve or
static renders. Execution through the bridge/C1 is a later, separately approved increment.*
- **Deliverable catalogue = only what is verified:** 1920×1080 MP4 and 1080×1920 MP4 (fit or
  letterbox, labelled; not a reframe), an editable Resolve project (C3/C4), and static PNG/PDF
  (C1). Each item shows its evidence and limits from `CAPABILITIES.md`.
- The founder selects deliverables, which creates job specs. Execution goes only through the
  existing bridge (`needs_reconciliation`, journal, staging, `verify_export`, `publish`) after a
  founder click. Results are labelled `verified_execution` only when verification passes.
- **Recommendations:** `rule` recommendations from measured facts are allowed (e.g. "reference
  median shot 1.1 s; the brand target is 2–3 s"). Creative recommendations (concept, edit
  approach, which deliverables suit the brief) are `ai_inference` and **blocked**.

## 4. Blocked by the unresolved AI runtime (C2)
| Function | Without runtime | Blocked |
|---|---|---|
| Brand knowledge | Full manual records, isolation, decision log, palette extraction | AI extraction from guides; fact proposals |
| Conversation | Deterministic commands, history, runtime adapter and grounding checker (tested with a labelled fake) | Any real conversational understanding (P1) |
| Reference analysis | All C5 measurements, evidence records, report | Semantic description, style, narrative (P5-semantic) |
| Consultation | Measured views, rule comparisons, founder annotations | Typography, composition and mood interpretation (P6) |
| Recommendations / deliverables | Verified catalogue, selection, bridge execution, rule recommendations | Creative recommendations (P4-AI), pre-production docs (P7), conversational revisions (P10) |

## 5. Build order (each increment has pass criteria fixed before it is built)
Reviewed scope changes for W1a (session 7): the founder put the **app shell and navigation first**,
with the creative partner as the primary page from the start. It shows brief capture plus an
honest "AI unavailable" notice and a disabled composer, never fake replies. **Experiment code is
not promoted into `cw/` yet**: each piece (exp 005 analysis, bridge, exp 007 session) moves in
with the increment that needs it (W1b, W1d and the runtime decision), together with its tests.
Founder preferences, brand identity and project creative direction are kept as separate records.

1. **W1a: DONE (builder-validated, 15/15; see `docs/W1A_ACCEPTANCE.md`).** App shell and
   navigation driven by the capability list, brand store (all P2 fields), decision log with
   locking, projects, versioned briefs, isolation and security tests, fictional data. Provenance
   in W1a is `founder` only, because there is no AI or measurement input yet.
2. **W1b: BUILT (session 8; builder-validated, 45/45 tests; see `docs/W1B_ACCEPTANCE.md`).**
   Browser upload (file picker and drop) with authorisation confirmation, streaming storage with
   SHA-256, exp 005 analysis promoted to `cw/analysis.py` (parity-tested), one bounded job at a
   time with real stage progress, cancel and restart recovery, and the visual reference view.
   Fixture-based verification only; no real references yet.
3. **W1c: BUILT (session 9; builder-validated; see `docs/W1C_ACCEPTANCE.md`).** Interactive
   consultation across typography, colour, composition, rhythm, transitions and atmosphere with
   live still previews; every measured value is checked against its evidence record
   automatically; persistent, versioned, approvable creative directions; founder annotations;
   explicit promotion into brand knowledge. Plus Part 1 reliability corrections (workspace lock,
   ingest vs full decode, playback notice, quota and storage view). Fixture-based only.
4. **W1d: BUILT (session 10; builder-validated; see `docs/W1D_ACCEPTANCE.md`).** Production
   planning: deliverable selection (with aspect/length for video outputs, which stay *planned
   outputs*) and one versioned planning document (treatment, script, storyboard, shot list,
   schedule) linked to the approved direction and reference evidence. **Source-of-truth contract:**
   - brand, briefs and directions stay authoritative and are never written by a plan;
   - a plan pins their versions and is flagged "potentially outdated" when they change, never
     rewritten;
   - copied text carries its source and version;
   - approved plans are locked, and revisions supersede them explicitly.

   No Resolve or render integration. Execution through the bridge/C1 is a later increment with its
   own approval. The future AI runtime may only add proposals (`docs/RUNTIME_CONTRACT.md`).
5. **W1e** conversation shell, `NoRuntime`, adapter contract and grounding checker, tested only
   against a scripted fake runtime, labelled as a fake. **Conditional:** any real AI function
   (here or in W1c/W1d) waits for an authorised runtime decision (C2, PROGRESS blocker 1).

Real AI interpretation starts only after the founder's runtime decision. It is then evaluated
against pre-registered criteria, reusing the exp 006/007 suites.

## 6. Risks and open questions for review
- **Usefulness without AI** is the main risk: W1a–W1d must justify themselves on deterministic
  value alone. If the reviewer judges they don't, the runtime decision comes first.
- **No real material yet:** no founder footage and no authorised real references. Evidence
  quality on real adverts (assumption 2b) is untested, and C5 degrades under compression.
- **Local-only:** client access, phone download (P12) and hosting are external publication and
  out of scope.
- **Stdlib server limits** (single process, no websockets): acceptable for one local user. Revisit
  only with evidence.
- **Founder decisions needed:** approve this architecture (local loopback app, SQLite, the
  `cw/` package promotion); the data location; whether W1e should wait for the runtime decision.

## 7. Roadmap after W1.5

**Position at session 63 (F3-I).** The table below keeps the founder's milestones; its State column dates from session 24. Since then
W2-A/B, W3-A/B/C and W4-A/B/C were built (see their acceptance documents), then the F2 and F3 reasoning and evaluation work.
| Stage | State |
|---|---|
| F3-B to F3-F.1 | Built and verified offline: contract, holds, orchestration, specialist runs, evaluation harness |
| F3-G manual evaluation | Suspended, preserved; resumable from a checkout of `302d119` |
| F3-H.1 to F3-H.2B | Done. Both local candidates failed review; local screening closed |
| F3-H.3 independent qualification | Deferred: no eligible candidate |
| F3-I runtime independence and grounding | Built; awaiting independent review |
| F4 functional completion | **Proposed, not approved:** F4-A to F4-F in `docs/F4_READINESS.md`. Only F4-F needs a qualified model |

**Authoritative roadmap (founder, session 15). It replaces the session-13 W2–W4 naming below and the numbering
from the separate product-vision session:**
| Milestone | Scope | State |
|---|---|---|
| W1a–W1d | Application foundation | Built |
| W1.5 | Independent creative workspaces | Built, conditionally accepted |
| W1e | Manual AI proposal bridge | Built |
| W1f-A | Creative authority and flexible workflow: task scope, item locks, rejected-op memory, no hidden stages, unnumbered status | Built (W1f, `W1F_ACCEPTANCE.md`), plus the flow strip fix in session 15 |
| W1f-B | Real adaptive conversational Creative Partner: real in-app inference (Groq Free + ZDR, fictional data) | Adapter, tests and eval harness built. Live run waits for the founder's key confirmation (`W1F_B_ACCEPTANCE.md`) |
| W2 | Autonomous production office: delegation records, state of play, specialist coordination | **W2-A (session 24): deterministic foundations only** (bounded founder amendment: infrastructure may progress independently of runtime quality acceptance; autonomous AI execution stays unauthorised; `W2A_ACCEPTANCE.md`). Later W2 phases need a new review |
| W3 | Integrated direct-manipulation editing studio over the authoritative Resolve timeline (`VIDEO_REQUIREMENTS.md`, architecture decision) | Not started |
| W4 | Complete creative agency ecosystem | Not started |

W1f-A and W1f-B are logical phases inside W1f, not separate infrastructure projects. The text below is the
session-13 proposal, kept for its reasoning. Where its milestone names differ from the table, the table wins.
Its "W2 decision authority" work is partly done in W1f-A. Its "W3 conversation-first partner" work is W1f-B
plus CP8 inline editors. Its "W4 production and direct editing" work is now W2/W3.

### Session-13 proposal (superseded naming)
Reconciled with amendment v10.2 (D1–D8). Every milestone keeps workspace isolation (`RUNTIME_CONTRACT.md`
§0), zero additional spend unless approved, criteria fixed before build, and the existing verified
capabilities and limitations. Milestone names W2–W4 are not the W2–W4 criterion ids in
`docs/W1_5_ACCEPTANCE.md`.

- **W1e (built, manual bridge): conformance gaps to close.** The task select is guidance only, so a proposal
  can touch items outside the requested task (conflicts with D2 "do not widen a narrow task"). Rejected ops
  are not remembered, so the same recommendation can be re-imported and accepted unknowingly. Both are fixed
  in W2, not in W1e.
- **W1f (session 14, ACTIVE, founder-directed): adaptive conversational Creative Partner.** Supersedes the
  order below: the founder put conversation first. Scope: per-workspace conversations (optional project),
  a provider-independent runtime adapter behind a founder-authorisation gate, natural-language answers
  without a plan, optional structured proposals through the W1e validator, and the authority subset that a
  conversation needs now (task-scope enforcement, item locks, rejected-op memory). Criteria:
  `docs/W1F_ACCEPTANCE.md`. The rest of W2 (delegation records, state of play) and W3 (inline tools, CP8)
  stay planned.
- **W2: decision authority and adaptive project state (deterministic, no AI runtime needed).** Why first:
  D2 is the precondition for delegating any work to AI, and it can be built and tested at zero spend.
  - One decision-authority model per workspace and project: provenance (user-supplied, AI proposal,
    delegated), state (proposed, approved, locked, rejected, superseded) and per-responsibility delegation
    (e.g. script locked by the user, B-roll delegated, sound collaborative, final approval retained).
  - Server enforcement: writes to locked items refused; proposals touching locked, rejected or out-of-task
    items fail validation; nothing is accepted without an explicit user action; unlock and supersede are
    explicit and recorded.
  - A deterministic "state of play" per project (decided, available, missing, delegated, locked) that the
    partner and pages both read. The flow strip becomes status, not a sequence (D1).
  - Fixed pass criteria include Scenario B (locked script plus technical task: no ideation stage required,
    script unchanged) and a rejected-proposal re-import test.
- **W3: conversation-first Creative Partner (conditional on a runtime decision, C2).** Per-workspace
  conversation records (scoped as §0 requires); requests bring the right artifact into the conversation;
  inline edits of script, storyboard cards and locations write the same records the pages use (D3); several
  proposals compared and combined per item; visuals labelled measured / illustrative / user / AI (D4);
  specialists invoked only when needed and recorded as real work (D5). Works through the manual bridge
  until an integrated adapter is approved; it does not imply one.
- **W4: production execution and direct editing (needs real footage and an architecture decision).** Footage
  understanding and gap reporting; assembly into an editable project through the bridge; targeted AI
  revisions on the latest user-modified state (D7); verified 1080p export, with editing, rendering,
  verification and delivery kept separate (D6, D8). Prerequisites: founder footage (assumption 1c), the
  D7 vs source-of-truth decision (`VIDEO_REQUIREMENTS.md`), and approval for any phone delivery (external
  transfer). Expected to split into smaller milestones once scoped.

Not in any of these without separate approval: multi-user accounts, hosting, new AI runtimes or downloads,
paid APIs, autonomous production, a full editing studio.
