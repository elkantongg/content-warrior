# Future AI runtime contract (minimum; documentation only)

**Status: proposed, not implemented** (W1d, session 10). No model, API or credential is connected.
`/api/session` reports `ai_runtime: null`. This defines the least a runtime must satisfy before it
may touch Content Warrior data. Implementing it is an architecture-level change that needs founder
approval.

## 1. Shape
One adapter interface, `propose(task, context) -> Proposal`. Today the only adapter is
`NoRuntime`, which refuses. A runtime never gets database, filesystem or network access. It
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

## 3. Proposal (output)
```
{ task, target: {kind: "plan"|"direction", id, base_revision},
  ops: [{op: "set"|"insert"|"move"|"remove", path, value}],   // same paths as the plan schema
  citations: [{claim, sources: ["evidence:<asset>/<job>/<ref>" | "brief@2.objective" | ...]}],
  runtime: {provider, model, version}, usage: {tokens_in, tokens_out, cost, wall_s} }
```
Proposals are stored in their own table (`proposed → accepted | rejected | expired`). They are
**never written into a plan or direction directly**. The plan schema already prepares for this:
every item has a stable id and `origin` (only `founder` is accepted today), and copied text carries
a `{key, version}` source label.

## 4. Deterministic checks before a proposal is shown
1. The schema is the same validator as a founder save (`cw/planning.py`, `cw/consultation.py`).
2. `base_revision` equals the current revision; otherwise the proposal is stale and is not shown.
3. Every citation resolves inside the scope (F1 type rules apply). Every number in a claim must
   equal the cited value; exp 005 R9 showed that number matching is necessary but not sufficient.
4. Interpretive claims (mood, style, narrative) are labelled `ai_inference` and need founder
   review. They are never labelled `measurement`.

## 5. Founder approval
- The founder accepts selected ops, which produces a new draft revision through the normal save
  path. History records `proposal_accepted` with the proposal id. Accepted items are labelled
  "accepted AI proposal", never as founder-written.
- The runtime has no consequential actions. It cannot approve plans, promote to brand, send,
  publish, spend, render or touch Resolve. It may only return a `request_approval` proposal that
  the founder sees.

## 6. Limits
Each task has a time limit, a token limit, a retry limit (≤ 1) and a cost estimate before it
runs. Spend caps are set at the provider where the provider can enforce them. Cost caps are not
claimed where it cannot. There is a global off switch. Inputs and outputs are logged by hash, with
the full text kept locally.

## 7. Recommended runtime decision (after W1d, from existing evidence)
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
- Until those decisions are made, `NoRuntime` stays and everything remains founder-written.
