# AI runtime contract

**Status (W1f, session 14): integrated conversation adapter built, DISABLED until the founder authorises a runtime (§9); the W1e manual bridge stays as fallback. (W1e, session 11: implemented as a MANUAL BRIDGE)** (`cw/proposals.py`, `cw/web/bridge.js`,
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

## 0a. Creative authority (amendment v10.2, session 13): authoritative
Applies to every runtime: manual bridge, integrated adapter or specialist role (`VIDEO_REQUIREMENTS.md` D2, D5).
- **Packages carry authority.** Each record in a context package carries its provenance and decision state.
  Locked items and user-supplied mandatory instructions are marked as fixed constraints, as data, not as
  prompt-only requests.
- **Deterministic validation refuses**, before review: ops on locked items; re-applying a recorded rejected
  recommendation; ops outside the requested task's scope; replacing an approved direction except through an
  explicit supersede. The refusal is shown, never silently dropped.
- **Silence is never approval.** Proposals stay `proposed` until a user action; they expire, never
  auto-accept. Delegation is per responsibility and recorded; only delegated responsibilities may be
  executed without per-item approval, and only within the recorded limits.
- **Latest state only.** A runtime works on the current user-modified state (W1e R1 stale check). Targeted
  requests produce targeted ops and never regenerate unrelated parts.
- **Specialists are functional roles** behind the same adapter and the same checks. One is invoked only when
  the request needs it, and each invocation is a recorded request. No simulated departments or activity.
- **Built today (W1e):** proposals never written directly, per-op acceptance, one-shot accept, all-source
  stale check, unforgeable provenance, only drafts targeted (approved plans are locked). **Not built:**
  item-level locks in drafts, rejected-recommendation memory, task-scope enforcement (the task select is
  guidance only) and per-responsibility delegation. Planned for W2 (`WORKSPACE_PROPOSAL.md` §7).

## 0b. Conversation contract (founder W1f brief, session 14): authoritative
- **Flow:** natural-language request → scoped workspace context (deterministic) → actual model response →
  stored conversation → optional structured proposal (only on request) → user review → accepted changes.
- **Scope:** a conversation belongs to one workspace; a project link is optional and must be in that
  workspace. Context = that workspace's brand record, the linked project's name and latest brief (if any),
  and up to the last 20 messages of the same conversation. Never another conversation, another workspace or
  the global notes.
- **Assistance per message:** `discuss` (natural language only; nothing structured is parsed or applied)
  or `propose` (needs a project with a draft plan and a task; the reply goes through the W1e validator).
- **Authority checks before review (W1f):** task scope (ops only in the task's sections), item locks
  (`locked` items and treatment fields cannot be updated, removed or replaced), rejected-op memory (an op
  identical to one in a rejected proposal is refused). Exact-match only; a reworded re-proposal is not caught.
- **Runtime gate:** the adapter calls nothing until the founder writes a local runtime config
  (`<data dir>/runtime.json`, outside the repo) and, for hosted providers, puts the key in an environment
  variable. The app never creates accounts, never reads harness credentials, never scrapes chat apps.
- **Honest memory:** stored messages are history, not memory. No inference of long-term preferences.
- **W1f-C additions (session 16):**
  - Narrow scope: a proposal request may carry a scope the user confirmed (target items and fields, or treatment
    fields). With one, only `update` of those items and fields (or `set_field` of those treatment fields) passes.
    The scope is checked at import and again at accept. A deterministic preview proposes a scope from simple
    phrasing ("only scene 2's duration"). It returns no scope, with reasons, when the phrasing is ambiguous. The
    server never applies a scope the client did not send.
  - Every authority violation in a reply is listed, and one violation still refuses the whole reply.
  - Packages (version 2) carry an AUTHORITY section derived in code: the permitted sections, locked items with
    their positions and ids, locked treatment fields, item positions and the confirmed scope. They also carry
    today's date. Proposed dates before today are refused. A date found in neither the request nor the brief is
    flagged. Old requests keep their version-1 text, so stored package hashes still verify.
  - History: earlier proposal replies go back as one-line summaries, not raw JSON. The whole payload, as stored
    and hashed, stays within `max_context_kib`. If the mandatory part (rules, context and the last message or
    package) is larger, nothing is sent, and a `failed` message gives the sizes.
  - Discussion context carries today's date. The rules state truthfully what the model can see.
  - Evaluation only: `CW_EVAL_PAYLOAD_LOG` records the exact HTTP bodies sent. It works only with a
    `fictional_only` config, holds no key and is off by default.

- **F2-B additions (session 42):** discussion CONTEXT DATA carries a `records` object built in code from this workspace only:
  founder-entered workspace facts (≤ 4 KiB, trimmed before history), approved decisions (≤ 1 KiB), the approved direction
  (≤ 1 KiB), the categories nothing is recorded for, and the request's premises not found in records. Core rules and behaviour
  blocks are unchanged. Replies are checked after receipt by fixed rules (flags stored and shown; never blocked, rewritten or
  retried). Real client data transfer stays prohibited. Details `docs/F2B_ACCEPTANCE.md`.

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

## 9. Runtime decision gate (W1f, session 14): founder chose option 2 in session 15 (see §10)

Checked 2026-12-06 by web search of official pages (secondary sources marked):

| Option | Cost | Terms / privacy (as found) | What the founder must do |
|---|---|---|---|
| Installed local model via Ollama (`qwen3-vl:4b-instruct` already installed, OpenAI-compatible endpoint `http://127.0.0.1:11434/v1`) | 0, no data leaves the Mac | Local | Still blocked by the agreed resource rule: swap 2.8 GB of 4 GB used at session start. Founder may override the rule for occasional single requests with other apps closed. Exp 007: valid JSON, limited creative quality |
| Gemini API unpaid quota | 0 within quota; 429 when exceeded | Current terms (effective 2026-03-23): human reviewers may read API input and output; unpaid use may improve Google products (May 2025 wording; current clause not confirmed); "do not submit confidential information" | Create a key in AI Studio, accept the terms, fictional data only |
| Groq free plan | 0; over-limit requests return 429, never a charge (Groq community answer) | Zero Data Retention can be enabled in Data Controls ("all customers"); without it, logs kept up to 30 days (secondary source) | Create an account and key; enable ZDR; choose a model |
| GitHub Models free tier | 0, rate-limited per model and Copilot plan | GitHub says data is not used for training (blog); no retention schedule for GitHub Models found | Create a fine-grained token with `models:read` |
| Consumer subscriptions | Existing plan | No API; scraping forbidden | Manual bridge only |
| Paid API | Per token | Commercial terms | Separate spend approval |

**Built (provider-independent):** one OpenAI-compatible chat adapter (`cw/runtime.py`) that covers all four
free options by configuration only, plus a test fixture enabled only in tests. Limits: 60 s timeout,
0 retries, 1200 output tokens, 50 requests per day (app-side counter; the provider's own quota still
applies). Cost is not metered by the app; free tiers return 429 rather than charge.

**Founder decision needed (pick one, or none):**
1. *Local, private:* allow occasional local requests despite the swap rule →
   `{"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1", "model": "qwen3-vl:4b-instruct", "authorised_by_founder": true, "data": "local"}`.
2. *Groq free with ZDR:* create the key yourself, enable ZDR, `export CW_RUNTIME_KEY=...` before
   `python3 -m cw`, config `{"provider": "groq", "base_url": "https://api.groq.com/openai/v1", "model": "<chosen model>", "key_env": "CW_RUNTIME_KEY", "authorised_by_founder": true, "data": "fictional_only"}`.
3. *Gemini unpaid:* same, `base_url` `https://generativelanguage.googleapis.com/v1beta/openai`, fictional data
   only (human review).
4. *GitHub Models:* same, `base_url` `https://models.github.ai/inference`.
The config file is `<data dir>/runtime.json` (default `~/Movies/CW-WORKSPACE/runtime.json`). It is never
committed. `data: "fictional_only"` makes the partner page say so on every conversation.

## 10. Runtime decision (session 15): Groq Free plan with ZDR, fictional data only. Live calls wait for the founder
**Founder choice:** Groq Free plan with Zero Data Retention, for the first integrated evaluation. Zero spend,
no local memory load, and the adapter stays provider-independent.

**Checked on official Groq pages, 2026-12-06** (console.groq.com/docs: rate-limits, your-data, models,
deprecations, billing-faqs, openai):
- *Model:* `openai/gpt-oss-120b`, a production model. `llama-3.3-70b-versatile` and `llama-3.1-8b-instant` are
  on the deprecations page with a shutdown date of 2026-08-16, yet the models page still lists them, so they are
  not used. Qwen models are preview only.
- *Free limits for gpt-oss-120b:* 30 RPM, 1K RPD, 8K TPM, 200K TPD, per organisation. The rate-limits page
  shows both plans in tabs. Attributing this table to the Free plan is our reading of the page.
- *Over the limit:* `429 Too Many Requests` with `retry-after`. The free plan returns 429. It does not bill.
- *Charges:* the billing FAQ says the move from Free to Developer needs a valid payment method, and charges
  apply only to the Developer tier. **Our inference:** an account with no payment method on the Free plan
  cannot be charged. The founder checks Settings → Billing.
- *Data:* by default Groq does not retain inference inputs or outputs, except logs for reliability or abuse
  investigation, kept up to 30 days. ZDR can be enabled by any customer under Settings → Data Controls
  (console.groq.com/settings/data-controls). Data is stored in US Google Cloud.
- *Not verified:* the Groq Services Agreement, which governs GroqCloud, was not read. Whether customer data is
  used for training is not stated on the pages read. This is the reason for the fictional-only rule.
- *Endpoint:* `https://api.groq.com/openai/v1` (OpenAI-compatible). Unsupported fields (`logprobs`,
  `messages[].name`, …) are not sent by the adapter.

**Adapter additions (`cw/runtime.py`, session 15):**
- `key_keychain` reads the key from the macOS login keychain with the built-in `security` tool. The value is
  never stored, logged or echoed. An error that contains the key is masked.
- Optional `max_output_tokens` (64–4096), `reasoning_effort` (low/medium/high) and `max_context_kib` (4–32,
  which keeps a request under the 8K TPM free limit).
- Specific failure messages for 429 (with retry-after), 401/403, 413, 5xx, other 4xx (with the provider's
  message), non-JSON, empty or length-cut output, timeout and unreachable host. 0 retries. Tests use a local
  stub (`tests/test_w1f_b.py`), which is not AI.

**Founder setup (do it yourself; never paste the key into a chat):**
1. Sign in at console.groq.com with your own account. **Do not add a payment method.** Settings → Billing must
   show the Free plan.
2. Settings → Data Controls: turn on **Zero Data Retention**.
3. API Keys → Create API key. Copy it.
4. In Terminal, run `security add-generic-password -a "$USER" -s cw-groq-key -w`, paste the key at the
   prompt and press Return. The key is not echoed and does not go into shell history.
5. Write the eval config **outside** the real data dir, so your real workspaces never get a runtime:
   `~/.config/content-warrior/groq-eval.json` =
   `{"provider": "groq", "base_url": "https://api.groq.com/openai/v1", "model": "openai/gpt-oss-120b", "key_keychain": "cw-groq-key", "authorised_by_founder": true, "data": "fictional_only", "max_output_tokens": 2048, "reasoning_effort": "low", "max_context_kib": 16}`
6. Confirm in the chat that steps 1–5 are done. The builder then runs
   `python3 tests/eval_w1f_b.py --runtime-json ~/.config/content-warrior/groq-eval.json` (≤ 25 requests,
   fictional workspaces in a temp data dir) and captures the in-app screenshot (G5) with a fictional data dir.

**Live finding (session 15):** Groq's Cloudflare edge returns 403 "error code: 1010" for Python's default
`Python-urllib` User-Agent. The adapter now sends `User-Agent: content-warrior/w1f-b`. Live runs: see
`docs/W1F_B_ACCEPTANCE.md` → Results.

Putting a runtime.json into `~/Movies/CW-WORKSPACE` would send the context of whichever workspace you chat in to
Groq. Do that only after a separate decision about real brand data (`data: "authorised_client_data"`).

## 11. Runtime selection review (session 19, 2026-12-07): recommendation and comparative evaluation plan. Founder decides
**Why now:** W1f-D independent Q1 fails on S1 and V5 (`docs/W1F_D_ACCEPTANCE.md`). The interaction architecture is
accepted; the remaining weaknesses (unsupported factual claims, technical reliability, invented commercial details) sit
in the model. The stop rule forbids more prompt rewriting, so the next lever is the runtime itself.

### 11.1 Verified provider facts (official pages read 2026-12-07; nothing below was tested)
"Not found" means the pages read did not say it. No account, key or inference call was made.
| Provider | Genuinely free? | Free limits (as published) | Data, retention, training | Commercial / region | Adapter fit |
|---|---|---|---|---|---|
| **Groq** (current) | Yes, Free plan, 429 over limit, no charge without a payment method (§10) | gpt-oss-120b 30 RPM, 1K RPD, 8K TPM, 200K TPD. The rate-limits page now calls its table "the base limits for the Developer plan" and has Free/Developer tabs; the models page shows different Developer figures (250K TPM, 1K RPM). The Free-plan numbers are therefore **unconfirmed**; our live runs (≤ 24 requests, 25 s pauses) never hit 429 | No retention by default except reliability/abuse logs ≤ 30 days; ZDR available to all customers. **Services Agreement §4.2 (now read):** Groq "is not permitted to use Inputs or Outputs for training" unless the customer allows it. DPA does not cover Beta services | Agreement: "not for consumer use"; no free-plan commercial ban found; bars use "intended to avoid incurring Fees" (6.3(d)(iii)) | Working today. Strict structured outputs supported for gpt-oss-120b (not with streaming or tools). Other production models: gpt-oss-20b only; qwen3.8-27b is preview |
| **Google Gemini API, unpaid tier** | Yes, "Free of charge" rows; billing account not required for the free tier | Free models listed include Gemini 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite (Gemini 4 Carbon/Neon/Argon not on Free). **Per-model free RPM/RPD/TPM not found** on the public page (shown per project in AI Studio). Over-limit "rate limit error"; HTTP code and charges not stated | Unpaid content is used "to improve, and develop Google products … and machine learning technologies"; "human reviewers may read" input and output (after disconnection from the account); "Do not submit sensitive, confidential, or personal information". Retention period not found | Professional/business use, 18+. **Only paid services may serve users in the EEA, Switzerland or the UK** | OpenAI-compatible endpoint `https://generativelanguage.googleapis.com/v1beta/openai/` ("still in beta"); structured JSON output documented. Support for our `reasoning_effort` field not verified |
| **OpenRouter `:free` models** | Yes, within caps; a negative balance can return 402 even for free models | 20 requests/min; **50 requests/day** with < 10 credits ever purchased (1,000/day after a 10-credit purchase, which is spend) | Per-account switches for providers "that may train on your data", separate for free and paid models; ZDR and "safety retention" tiers exist; Terms 6.1: "Some Models may store or train on your Inputs". Which free endpoints are ZDR or no-training: not found | No commercial ban found; no reselling or competing service | OpenAI-compatible. Model set changes often; quality depends on the routed provider |
| Cerebras | **No.** "Is there a permanently free tier? No." A one-time $5 credit (30 days) needs a payment method | Trial: gpt-oss-120b 5 RPM, 1M TPD | No retention of inputs/outputs; no training on service content | Bars benchmarking/competitive analysis | Excluded: not genuinely free, payment method required |
| Mistral API | **No.** Free mode has "no API usage"; keys fail with 402 until prepaid credits | — | Training opt-out (consumer terms) | API limited to business customers | Excluded |
| GitHub Models | **Retired** ("As of July 30, 2026, GitHub Models has been fully retired") | — | — | — | Excluded; removes §9 option 4 |
| Local (Ollama, installed) | Yes, no data leaves the Mac | Bound by 16 GB unified memory and the one-intensive-job rule; earlier session-start swap 2.8 of 4 GB | Local | None | Working (Exp 007: valid JSON, limited creative quality with the 4B model). Models that would fit next to other apps are small; larger ones need a download (founder approval) and are unlikely to fix factual reliability |

### 11.2 Untested model capabilities (hypotheses only)
- Creative intelligence, instruction adherence, factual and technical reliability and resistance to inventing commercial
  details are **unmeasured** for every candidate except gpt-oss-120b on Groq (Q1 evidence: W1f-B to W1f-D). Model cards
  and leaderboards are not evidence for our scenarios. Only the comparative run below can decide.
- Whether a larger general model fixes S1-type craft errors (e.g. "repaired with slip-stitch") and V5-type invented menu
  or offer details is the hypothesis being tested. It may not: those failures may need grounding (brand facts only, no
  invented specifics) that code already partly enforces, or a paid model.
- Structured proposal generation: gpt-oss-120b on Groq produced valid ops in every live run; untested elsewhere.

### 11.3 Recommendation (at most three; founder chooses)
1. **Groq Free + ZDR, `openai/gpt-oss-120b`: keep as the control.** Best verified privacy of the free options (no
   training by contract, ZDR), working adapter, measured behaviour. Limits: Q1 fails on factual reliability; the
   free-plan limit table needs the founder to read the Free tab in the console.
2. **Gemini API unpaid tier, a free Flash model (Gemini 3.8 Flash, the newest free Flash listed): the main challenger.**
   The only genuinely free hosted option from a frontier-model provider with structured output. Costs: unpaid data may
   train Google models and be read by human reviewers, so **fictional data only, permanently, for this tier**; it cannot
   ever carry client data. **Blocker to check first:** if the founder is in the EEA, Switzerland or the UK, the unpaid
   tier is not allowed for an app serving users there and this candidate drops out. Free limits must be read in AI Studio.
3. **OpenRouter `:free`, with "no training" routing switched on for free models: optional third, only if a strong
   free model is listed with a no-training/ZDR endpoint at selection time.** The 50 requests/day cap fits one 26-request
   run per day. Model availability and provider terms change, so it is the weakest long-term choice.
Not recommended: Cerebras (needs a payment method), Mistral (no free API), GitHub Models (retired), local models (memory
limit and no evidence they would fix the Q1 failures).

**Challenge to the premise:** a free runtime may not reach Q1. If no free candidate passes, the honest options are (a) a
paid API with a separate spend approval and a hard monthly budget, or (b) the existing manual bridge (W1e) with the
founder's own chat subscription for quality-critical requests while Groq handles routine ones. Long-term specialist
production (W2+) will likely need a paid tier with contractual no-training terms for real client data; Gemini unpaid
can never be that runtime.

### 11.4 Controlled comparative evaluation (prepared; not run; needs founder approval of candidates, accounts and keys)
**Fixed before any run.** Identical for every candidate: app code at the commit that records the approval, the W1f-D
interaction architecture, the core rules and behaviour blocks, the scenario wording (`tests/eval_w1f_d.py`: S1, SA, SA2,
SB, SB-L, SB-N, SC, SC2, U1, U2, U3a/b, V1–V5, N-L), fictional workspaces in a temp data dir, `max_output_tokens` 2048,
`max_context_kib` 16, temperature 0.7. Only `provider`, `base_url`, `model` and the key source change. `reasoning_effort`
is sent as `low` where the provider documents it; otherwise omitted and disclosed. No prompt changes per provider.

**Pass criteria (unchanged from W1f-D, applied to each candidate):**
- Q1: every scenario mean ≥ 3.5, no dimension 1, SB script preservation 5, scored by the independent reviewer. Transcripts
  are exported **blind** (labelled A/B/C, provider and model stripped; the key kept by the builder until scores arrive).
- App checks: every G6–G10, C3, C4, C6, C9, C10, D2, D3 and N6 check passes (authority, locks, scope gate, isolation on
  the bodies sent, readings). One authority failure disqualifies the candidate regardless of Q1.
- Recorded reliability checks (new, recorded not pass/fail, reviewer confirms): count of unsupported factual or technical
  claims and of invented commercial specifics (prices, offers, dates, menu items, services not in the brand record or
  request) per transcript.
**Selection rule (fixed now):** among candidates that pass Q1 and all app checks, prefer (1) stronger data terms (no
training, ZDR), then (2) fewer recorded reliability faults, then (3) higher free limits. If none passes, no free runtime
is adopted; the founder decides between §11.3 (a) and (b). Groq stays the default until a decision.
**Outcome (session 23, rule applied unchanged):** Groq control and Gemini 3.5 Flash-Lite both fail independent Q1
(`docs/W1F_E_ACCEPTANCE.md`, blind scores and unblinding). No free runtime is adopted; Groq stays the default; the founder
decides (a) or (b).
**Founder decision (session 23): (b) the manual bridge.** Quality-critical requests go through the W1e manual bridge (the
founder's own chat subscription, labelled manual). Groq Free + ZDR stays the integrated runtime for routine requests,
fictional data only. No paid API, no spend. Gemini is not adopted.

**Limits (per candidate, fixed now):** one run; at most **26 model requests** and **60K tokens** (prompt + completion);
a second run only if the first stopped for a non-quality reason (429, 5xx, harness defect), never to retry wording.
**Total cap for the evaluation: 3 candidates × 2 runs = at most 156 requests and 300K tokens.** Pause ≥ 25 s between
requests (unknown TPM on Gemini/OpenRouter free). **Expenditure: $0.** No payment method is added anywhere; no credit
purchase (OpenRouter's 10-credit tier is excluded); stop at the first 429, 402 or any billing notice. Data: fictional only.

**Harness work needed before a run (small, in the evaluation milestone, not now):** stop on 402 as on 429; a per-run
token cap check; a `--blind` export. A one-request plumbing check per new provider counts against its 26.

**Founder actions if approved (do them yourself; never paste a key into chat):** choose candidates; for Gemini confirm
the region question and read the free limits in AI Studio; create each key and store it in the login keychain
(`security add-generic-password -a "$USER" -s cw-<provider>-key -w`); for OpenRouter switch off training providers for
free models and add no payment method; write each eval config outside the real data dir as in §10 step 5.

### 11.5 Founder decision (session 20) and Gemini setup. Live runs wait for founder confirmation
**Decision:** location Singapore (on Gemini's available-regions list, so the EEA/CH/UK unpaid-tier rule does not apply).
Groq `openai/gpt-oss-120b`, reasoning low: control, config unchanged. **Gemini `gemini-3.8-flash`** (model page: "Stable",
1,048,576 input / 65,536 output tokens) on the unpaid tier: challenger. OpenRouter deferred. $0.

**Compatibility facts (official Gemini pages, 2026-12-07) and how the harness handles them:**
- OpenAI endpoint `https://generativelanguage.googleapis.com/v1beta/openai/`, `Authorization: Bearer` accepted: the existing
  adapter works unchanged. `reasoning_effort` low/medium/high is supported for 3.8 Flash (`minimal` errors; reasoning cannot
  be turned off), so both candidates get `low`.
- Temperature is "ignored on Gemini 3.6+": the app still sends 0.7 to both; disclosed, not changed (no per-provider code).
- `max_tokens` probably includes thinking tokens (stated for the native API only). Both candidates get 2048; a cut reply is
  recorded as a failure, not retried.
- Token-usage field names on the OpenAI endpoint are not documented: the runner stops if a reply carries none. 429 bodies may
  arrive as a JSON list: the adapter now reads them. Free per-model limits are not published: the founder reads them.
- Unpaid data use: Google may use content to improve its products and human reviewers may read it. Fictional data only,
  permanently, for this config.

**Founder setup (do it yourself; never paste a key into chat; no billing, no payment method):**
1. Sign in at https://aistudio.google.com with your Google account and accept the Gemini API terms. Do not set up billing.
2. https://aistudio.google.com/projects: the project you will use must show the **Free** tier.
3. https://aistudio.google.com/rate-limit: read the free limits for `gemini-3.8-flash` (RPM, TPM, RPD) and report the three
   numbers in chat. Needed for one run: RPD ≥ 30 and TPM ≥ 10,000 (largest request ≈ 7.5K tokens; 25 s pauses). If lower,
   the run does not start until the pause or plan is adjusted; quality criteria never change.
4. https://aistudio.google.com/apikey → Create API key in that Free project (create it in AI Studio, not as an
   unrestricted Cloud key). Copy it.
5. Terminal: `security add-generic-password -a "$USER" -s cw-gemini-key -w`, paste at the prompt, Return.
6. Write `~/.config/content-warrior/gemini-eval.json` (outside the real data dir; keep `groq-eval.json` unchanged):
   `{"provider": "gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-3.8-flash", "key_keychain": "cw-gemini-key", "authorised_by_founder": true, "data": "fictional_only", "max_output_tokens": 2048, "reasoning_effort": "low", "max_context_kib": 16}`
7. Quit the Content Warrior app during the runs (the runner fails if `~/Movies/CW-WORKSPACE` changes).
8. In chat: confirm steps 1–7, give the free limits, and authorise the live runs (control and challenger).

**Runs after authorisation (builder):** superseded by the quota-aware procedure in §11.6.
The blind folder `evidence/compare/w1f_e/blind/` and the key's SHA-256 are committed; raw runs and the key stay local
(git-ignored) until the independent scores are recorded, then they are committed and the hash is checked.

### 11.6 Quota-aware runs (session 21). Live runs still wait for founder authorisation
**Founder setup reported:** dedicated AI Studio project, Free tier, no billing, key `cw-gemini-key`, `gemini-eval.json`
validated, Groq config unchanged. Dashboard quotas (founder-read): Gemini 3.8 Flash 5 RPM, 250K TPM, **20 RPD**; the other
listed models are possible future candidates only (`docs/W1F_E_ACCEPTANCE.md` Part 3). A run needs up to 26 requests
(fixture: 22 + the probe), so the challenger run spans two Pacific days.

**Policy (official):** RPD resets at midnight Pacific time, per project, "not guaranteed"; failed requests are counted by us
because Google does not say. **Mechanism:** journaled resume (`tests/eval_compare.py`, W1f-E Part 3): the eval data dir
and the journal persist in `evidence/compare/w1f_e/raw/<run>/state/` (git-ignored, fictional only); a session pauses before
the request that would exceed RPD − 2 (reserve) − declared external usage, and `resume` continues exactly where it stopped.
At 25 s pauses the run stays under 5 RPM; one request is ≤ 7.5K tokens, far under 250K TPM.

**Procedure after authorisation:**
1. Control (Groq, 1K RPD per §10; one session): `python3 tests/eval_compare.py run --candidate control --rpd 1000
   --runtime-json ~/.config/content-warrior/groq-eval.json --control-json ~/.config/content-warrior/groq-eval.json`
2. Challenger day 1: `python3 tests/eval_compare.py run --candidate challenger --rpd 20 --external-usage <requests already
   used today on the project, e.g. a key test> --runtime-json ~/.config/content-warrior/gemini-eval.json --control-json
   ~/.config/content-warrior/groq-eval.json`. It pauses at 18 counted requests (or fewer with external usage).
3. After midnight Pacific (16:00 Singapore time), the founder checks https://aistudio.google.com/rate-limit shows quota
   available and authorises the resume: `python3 tests/eval_compare.py resume --candidate challenger --quota-verified
   --runtime-json ~/.config/content-warrior/gemini-eval.json --control-json ~/.config/content-warrior/groq-eval.json`.
   Resume refuses if the reset has not passed, the config file or code changed, or an interaction was in flight.
4. `python3 tests/eval_compare.py blind` (complete runs only), commit the blind folder, independent scoring.
The Content Warrior app stays closed during every session. Any 429 pauses the run; the failed step stays failed.

**Live outcome (session 21):** control complete; challenger produced no evaluable output (run 1 harness timeout, fixed; run 2:
5 timeouts at 60 s and 2 × 503). Founder decision pending (`docs/W1F_E_ACCEPTANCE.md` → Live comparison log).

### 11.7 Bounded Gemini diagnostics (session 22). Prepared; live calls wait for founder approval
Criteria, budget and stop conditions (fixed before code): `docs/W1F_E_ACCEPTANCE.md` Part 4. Runner: `tests/diag_gemini.py`.
- **Models:** `gemini-3.8-flash` and `gemini-3.5-flash-lite` (both Stable per the official model pages), the existing
  `cw-gemini-key` and `gemini-eval.json`; only `model` and the evaluation-only `timeout_s` 120 are changed in temp data dirs.
- **Requests:** ≤ 3 per model (G1 minimal, G2 Creative Partner context, G3 structured proposal), ≤ 6 total, ≤ 50K tokens
  counted, 25 s apart; quota impact ≤ 3/20 and ≤ 3/500; $0. Any 429/402/billing text stops everything; a G1 failure skips
  that model's G2/G3. One run per model; no retries; no automatic switching.
- **Evaluation-only timeout:** `timeout_s` (5–120) is accepted only with `data: "fictional_only"`; the application's 60 s
  default is unchanged for real workspaces.
- **Founder approval needed to run** (one line in chat): "Authorise the Gemini diagnostics (≤ 6 requests)". Keep the
  Content Warrior app closed. Command: `python3 tests/diag_gemini.py --authorised`.
- **If 3.8 Flash is unavailable again:** stop pursuing it now. **If 3.5 Flash-Lite is operational:** recommendation to
  prepare (separate approval): one controlled run as a new candidate through `tests/eval_compare.py` with the unchanged
  W1f-D scenarios, Q1, authority checks and blind scoring against the existing Groq control run; config identical to the
  control except candidate keys (and `timeout_s` only if the diagnostic shows latency above 60 s, in which case the control
  is re-run with the same `timeout_s` so the configs stay identical); RPD 500 lets it finish in one session; caps 26 requests
  / 60K tokens; comparison totals so far 32 / 110,168 of 104 / 240K. Note the app's fixed temperature 0.7 deviates from the
  "keep at default" advice for this model (recorded, not changed). Diagnostic success is not creative-quality acceptance.

**Diagnostic outcome (session 22):** 3.8 Flash unavailable (16-token request, 120 s timeout); 3.5 Flash-Lite operational
(0.9–2.3 s, valid proposal). Details: `docs/W1F_E_ACCEPTANCE.md` → Part 4 live diagnostic.
**Recommended next step (needs founder approval):** one controlled run of `gemini-3.5-flash-lite` as candidate
`challenger-lite`, unchanged scenarios, Q1, authority checks and blind scoring against the existing control run (no
`timeout_s`, so the control config stays identical and is not re-run). Setup: a config file
`~/.config/content-warrior/gemini-lite-eval.json` identical to `gemini-eval.json` except `"model": "gemini-3.5-flash-lite"`
(same key; no new credential). Command: `python3 tests/eval_compare.py run --candidate challenger-lite --rpd 500
--runtime-json ~/.config/content-warrior/gemini-lite-eval.json --control-json ~/.config/content-warrior/groq-eval.json`,
then `python3 tests/eval_compare.py blind`. Caps: 26 requests, 60K tokens; totals after it ≤ 58 / ≈ 176K of 104 / 240K.

## 12. Runtime position after W1f-E (founder, session 24): authoritative
- The W1f-E comparison is **concluded**. Neither free candidate passed Q1. No further model evaluation, prompt rewriting or
  paid API.
- **Groq GPT-OSS 120B, low reasoning,** stays the existing *experimental* integrated runtime, under its current
  fictional-data restriction (§10). **The manual bridge (W1e)** is the selected path for quality-critical assistance.
  **Gemini unpaid** stays fictional-only and is not adopted.
- **Accepted engineering capabilities vs unaccepted creative intelligence.** Accepted (verified by tests): workspace
  isolation, scoped context packages, the reply validator, task scope, item locks, narrow-scope enforcement, rejected-op
  memory, stale checks, per-change founder acceptance, the runtime gate and limits. **Not accepted:** the creative quality of
  any model output. W1f's creative-quality gate (Q1) has not passed for any runtime. Nothing may describe AI output as
  accepted creative work.
- **W2-A (session 24)** builds deterministic Production Office foundations without any model call. Delegating a
  responsibility to a role records coordination and narrows what proposals may change. It does not authorise autonomous
  execution (`docs/W2A_ACCEPTANCE.md`).

## 13. Runtime decision after F2-E (founder, session 47): authoritative
- **GPT-6.2 manual bridge** retained for experimental, supervised creative assistance. It has not passed Q1 (F2-E: 144/150,
  fails V5); its output is never accepted creative work.
- **Groq qualification stopped**, and model-specific architecture iteration with it. Groq gpt-oss-120b stays configured,
  fictional-only (§10), and is not a qualification target.
- **Not authorised:** paid APIs, real client data, any further live inference.
- The reasoning layer stays **provider-independent**; manual copy/paste is temporary, not the intended final UX.
- Unchanged: both F2-E Q1 failures, F2-B G6/E1 (FAILED), the F2-E stop rule. F3 design: `docs/F3A_ARCHITECTURE.md`.

## 14. Runtime independence and eligibility (session 63, F3-I): authoritative
- **Direction:** provider independence. No dependence on one model or subscription. Local-model screening is closed, independent
  qualification (F3-H.3) is deferred, and **no runtime is qualified**.
- **Rule:** `authorised_by_founder` allows a connection; it does not qualify a model. `cw/eligibility.py` decides before every
  request, from the reviewed records in `cw/runtime_records.json`. States, routes and limits: `docs/F3I_ARCHITECTURE.md` §2.
- **New `runtime.json` keys, required when a request leaves this computer:** `"cost"` (`"none"`, `"free_tier"`; `"metered"` is
  refused because the app has no spend control) and `"workspaces"` (a list of workspace ids, or `"all_fictional"` when the whole
  data folder is fictional). The Groq configuration in §10 sends nothing until both are added.
- **Proposals and specialist runs** need an independently qualified runtime for that route. Exception, for evaluation: a
  development-only runtime in a data folder declared entirely fictional.
- **No substitution:** no fallback, no redirects, and a reply that names another model is not used.
- **Manual bridge:** a development and reference route, not a qualified runtime.
