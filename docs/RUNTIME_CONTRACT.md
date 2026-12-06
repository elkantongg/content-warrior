# AI runtime contract

**Status (W1e, session 11): implemented as a MANUAL BRIDGE** (`cw/proposals.py`, `cw/web/bridge.js`,
schema v5). No model or API is connected. `/api/session` reports
`ai_runtime: {mode: "manual_bridge", integrated: false, model_connected: false}`. The rules below are
enforced in code. Sections 1–6 are the original W1d contract; the W1e notes say what changed.

## 0. Workspace scope (W1.5, session 12): authoritative
Content Warrior serves one founder with many independent creative workspaces. A workspace is a brand
record and everything scoped to it (projects, briefs, decisions, references, evidence, annotations,
directions, plans, AI requests and proposals).
- **Every AI request is scoped to exactly one workspace** and, inside it, to exactly one project (today)
  or one conversation (future). The scope is fixed by deterministic code from `(brand_id, project_id)`
  before anything is built, and the server rejects ids from another workspace with 404 before reading
  a request body (`Handler._scope`).
- **An independent creative partner** means independent context, instructions, memory and creative
  identity per workspace. It is **not** a separate or continuously running model. Shared inference
  (one provider, one adapter, one local model) is allowed. Context, instructions and memory are never
  shared.
- **Never in a workspace's context:** another workspace's records, the global founder notes, application
  settings (session, storage, UI state), and anything learned in another workspace. Preferences from one
  workspace are never applied to another automatically. Global notes never override workspace
  preferences. Moving knowledge between workspaces would be an explicit founder action (not built).
- **Future conversation history, long-term memory and specialist-department knowledge** must be stored
  with `brand_id` (and `project_id` or a conversation id), behind the same composite foreign keys and
  scoped queries as today's tables. They must be retrieved only through the scoped package builder and
  labelled with their provenance. Nothing of this kind exists yet. There are no simulated conversations,
  staff or memories.
- **Limits of this isolation:** it separates creative contexts for one person. It is not authentication
  or security between users. Multi-user accounts and hosting are deferred.
- Tested (`tests/test_w1_5.py`): packages contain no other workspace's name or ids and no global notes.
  76 mismatched-id requests across every scoped route are all rejected with 404, and nothing changes.

## 1. Shape
One adapter interface, `propose(task, context) -> Proposal`. *W1e:* the only path is the manual bridge.
The app builds the package, the founder carries it to an AI chat and pastes the reply back, and the app
validates and stores it. An integrated adapter would replace the carrying step only; validation and
acceptance stay the same. A runtime never gets database, filesystem or network access. It
receives a context object and returns JSON.

## 2. Scoped context (built by deterministic code, never by the model)
- Exactly one brand and one project, read from the DB by `(brand_id, project_id)`.
- Records carry their versions: brand @version, latest brief @version, approved direction @id,
  plan @revision, annotations (active only), and only the evidence records the task needs, by
  `asset/job/ref` with measured values.
- Media: only frames that have already been extracted (`frame_image`), and only when the founder
  has authorised that task. Nothing goes to a hosted provider without a per-task founder flag.
- Founder text, brief text and evidence values are marked as untrusted data, never as
  instructions. The context never contains credentials, file paths or other brands' records.

*W1e:* the founder chooses the sections (brand, brief, direction, annotations) and up to 3 analysed
references. The plan draft is always included. References are labelled `Reference N`, and evidence is cited
as `R1/E0012`. Filenames and DB ids are never included, apart from the draft's own item ids. The package is
capped at 96 KiB and is stored with one hash per section.

## 3. Proposal (output)
```
{ task, target: {kind: "plan"|"direction", id, base_revision},
  ops: [{op: "set"|"insert"|"move"|"remove", path, value}],   // same paths as the plan schema
  citations: [{claim, sources: ["evidence:<asset>/<job>/<ref>" | "brief@2.objective" | ...]}],
  runtime: {provider, model, version}, usage: {tokens_in, tokens_out, cost, wall_s} }
```
*W1e (as built):* the ops are `set_field`, `add`, `update` and `remove`, addressed by item id rather than path.
New items use short refs that other new items can reference. There are no `move` ops: the founder reorders in
the plan. Claims are `measurement` or `creative`. `runtime` is the tool the founder declares (recorded, not
verified). No usage or cost is recorded, because nothing runs in the app.
Proposals are stored in their own table (`proposed → accepted | rejected | expired`). They are
**never written into a plan or direction directly**. The plan schema already prepares for this:
every item has a stable id and `origin` (only `founder` is accepted today), and copied text carries
a `{key, version}` source label.

## 4. Deterministic checks before a proposal is shown
1. The schema is the same validator as a founder save (`cw/planning.py`, `cw/consultation.py`).
2. Stale check (W1e R1): the request's context is rebuilt from the current DB with the same selection. Any
   section whose hash differs makes the proposal stale, at import and again at accept. This covers brand,
   brief, direction, references, annotations and plan revision, not only the target revision.
3. Every citation resolves inside the scope (F1 type rules apply). Every number in a claim must
   equal the cited value; exp 005 R9 showed that number matching is necessary but not sufficient.
4. *W1e R2:* `measurement` claims must cite evidence from the package. Every number in them must equal a
   cited value (within the written precision), and they are shown as "meaning not verified". `creative`
   claims may contain any number, for example a target that differs from a measurement, and are shown as
   "not a fact". An op whose text contains measured-footage wording plus a number gets a review warning
   (a heuristic, not proof).

## 5. Founder approval
- The founder accepts selected ops, which produces a new draft revision through the normal save
  path. History records `proposal_accepted` with the proposal id. Accepted items are labelled
  "accepted AI proposal", never as founder-written.
  *W1e:* items carry `origin: ai_proposal | ai_proposal_edited` and `provenance {proposal_id, op}`.
  The server re-attaches provenance on every save, and a save can neither forge nor strip it.
  Accepting is one-shot, and the trigger and status check refuse a second accept. Only drafts are
  targets.
- The runtime has no consequential actions. It cannot approve plans, promote to brand, send,
  publish, spend, render or touch Resolve. It may only return a `request_approval` proposal that
  the founder sees.

## 6. Limits
Each task has a time limit, a token limit, a retry limit (≤ 1) and a cost estimate before it
runs. Spend caps are set at the provider where the provider can enforce them. Cost caps are not
claimed where it cannot. There is a global off switch. Inputs and outputs are logged by hash, with
the full text kept locally.

*W1e (manual bridge):* nothing runs in the app, so there is no time, token or cost meter. The bounds are:
package ≤ 96 KiB, reply ≤ 512 KiB, ≤ 200 ops, ≤ 50 claims, ≤ 3 references (≤ 80 shots each). Raw replies
are stored locally with SHA-256, and every import is kept, valid or invalid.

## 7. Runtime decision (W1e, session 11): manual bridge now

Bounded investigation (official pages checked 2026-12-06 by web search; figures marked unverified were not
confirmed on an official page in this session):

| Option | Cost | Terms / privacy | Status |
|---|---|---|---|
| Installed local models (`qwen3-vl:4b-instruct`, `qwen3-vl:4b`, `qwen2.5-coder:7b`) | 0 | Local | **Blocked by the agreed resource rule.** At session start: 3.0 GB of 4 GB swap used, ~0.1 GB free pages. Exp 007 stopped at +1 GB swap growth. Exp 005 R9: 7B misread numbers |
| Gemini API free tier | 0 within quota | Unpaid use may be used to improve Google products, and human reviewers may read inputs/outputs; Google says not to send confidential data (official terms). Paid tier excludes this | Needs a founder-created key and acceptance of those terms. Fictional data only |
| Groq free tier | 0; over-limit requests get 429, not a charge | Retention up to 30 days; zero-data-retention option in console (Groq docs page; details not re-verified) | Needs a founder-created account/key |
| GitHub Models free tier | 0, rate-limited per model and Copilot plan | Prompt data terms **not verified** this session | Needs a founder token |
| Consumer subscriptions (Claude Pro/Max, ChatGPT) | Existing plan | Claude consumer terms: training is an opt-in/out setting; 30-day retention if off, 5 years if on. No API access. ChatGPT terms not verified | **Usable only by hand** (the manual bridge). No scraping, no harness credentials |
| Paid hosted API | Per token | Commercial terms, no training by default | Separate founder approval (spend, cap, data policy) |

**Decision taken for W1e:** the manual bridge. It works today at zero additional cost, uses the strongest
models the founder already pays for, and moves data only when the founder pastes it. Every rule here is
provider-independent, so a later integrated adapter changes only the transport.

**Limits of the bridge:** it is not autonomous. Each round trip costs founder time (copy, paste, declare
the tool). The declared tool is not verified. The chat service's own retention and training settings
apply to whatever is pasted.

**Genuine-model evidence (A4):** one round trip with fictional data, where the reply was written by the
development assistant of the build session (Claude Opus 5.5) from the exported package. It imported,
validated and was accepted through the UI (`evidence/w1e/a4/`). A founder-run exchange is still
**blocked** (the founder must do it).

## 8. Next decision for the founder
1. Run one real exchange with your own AI chat on the fictional project (or a non-confidential one).
   This unblocks A4.
2. Choose whether client brand text may go into your chat service, and with which training or retention
   setting.
3. Choose whether to add an integrated free-tier adapter (Gemini or Groq key, fictional data only) or a capped
   paid API. Either is a small adapter behind the same validation.

## 7a. Earlier recommendation (after W1d, from existing evidence)
- **Evidence:**
  - Exp 005 R9: the local 7B coder model misread numbers.
  - Exp 006: the `qwen3-vl:4b` thinking build was slow and only 62.5 % accurate.
  - Exp 007: the non-thinking 4B model was fast and valid (28/28 JSON, no invented claims), but
    it could not coexist with ordinary apps in 16 GB under the agreed swap rule.
  - No local run has tested script or treatment quality.
- **What W1d needs first** is text reasoning over records that are already structured: briefs,
  directions, measured values and plan sections. Vision is secondary, because frames and
  measurements already exist.
- **Recommendation:** a capped hosted API, text-only first.
  - Only founder records and measured values are sent; no client media.
  - A provider with no-training and short-retention terms, and a hard monthly cap set at the
    provider.
  - Evaluated against pre-registered suites (exp 006/007 Suite B plus a new treatment/script
    proposal suite with founder-blind scoring) before any use on client work.
  - Sending frames to the provider would be a second, separate decision.
- **Why not more local models:** another download and benchmark (e.g. `qwen3-vl:2b-instruct`) is
  cheap in money but the evidence predicts a lower capability ceiling for creative writing, and
  memory pressure is the binding constraint on this Mac.
- **Founder decisions needed:** spend approval, a cap value, an acceptable data-handling policy
  for client brand text, and whether to remove the two installed 4B models (≈ 6.6 GB).
- (Superseded in W1e by §7: the manual bridge is the zero-spend path.)
