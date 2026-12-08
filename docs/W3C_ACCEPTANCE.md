# W3-C Targeted editing assistance — acceptance

**Baseline** `5e33859` (W3-B accepted for its verified engineering scope, founder session 31). These criteria were committed
**before** any W3-C code. They are not to be changed after results are seen.

## Scope (NOW)
Supervised, targeted editing proposals against the latest authoritative Resolve timeline, through the existing W3-B Editing
Studio, bridge v2.3.1 (unchanged), the manual AI bridge pattern (W1e) and the Creative Partner conversation records.
- One proposal = at most **one** executable operation from W3-B's verified set: `remove_items` (with or without ripple),
  `trim_item`, `move_item`, `split_item` (the last three by disclosed item replacement). Anything else is **advisory**.
- Natural-language interpretation happens outside CW (the founder's AI chat, or the founder). CW only validates, records,
  asks for approval and executes deterministically.
- Out of scope: autonomous or integrated AI execution (no runtime call for editing), new runtime evaluation, prompt
  optimisation, still preview, new bridge version, W2-C, W4, any spend, any real client footage.

## Design (decided here; no architecture-level change)
- `cw/edit_assist.py` + schema **v11** (additive): `edit_locks`, `edit_assist_requests`, `edit_proposals`,
  `edit_rejected_ops`. Execution goes through `cw.editing.Editing.execute` (W3-B's gates) with a request id derived from the
  approval, so the W3-B idempotency, stale-revision, confirmation-digest and reconciliation protections apply unchanged.
- Flow: founder selects clips + instruction + boundaries → CW reads Resolve **now** and stores an immutable request with its
  context package → founder carries the package to an AI chat (or writes the proposal) → founder pastes the JSON reply →
  deterministic validation, stored valid or invalid → founder **approves** (fresh Resolve read; ripple/replacement digests) →
  founder **executes** (fresh Resolve read again) → CW verifies the result diff against what was authorised.
- Proposal states: `invalid`, `advisory`, `proposed`, `approved`, `rejected`, `stale`, `superseded`, `executing`, `executed`,
  `verification_failed`, `failed`, `uncertain`. A proposal leaves `executing` once.

## Fixture criteria (FAKE Resolve; prove CW logic only)
| ID | Criterion (pass condition) |
|----|----------------------------|
| C1 | **Context package.** Created from `(brand, project)` only, after a fresh Resolve read (request revision = the revision the bridge returned at creation). Contains: Resolve project and timeline identity, revision, frame rate, tracks with enabled/locked state, every item's unique id, track, start, end, source start, asset id, link partners and readable item state; the confirmed scope (selected + linked, listed separately); the founder instruction fenced as untrusted data; allowed operations and the ripple boundary; CW locks; rejected operations; capabilities and limitations; and an explicit list of **unobservable** properties stated as unknown. It contains no file path, media file name or Resolve clip name. ≤ 64 KiB; a timeline with > 200 items is refused (nothing stored). The package is reproducible from the stored record (sha256 equal). |
| C2 | **Scope.** Empty scope, unknown unique id, or a selection that omits a link partner → 4xx naming the group; nothing stored, no bridge mutation. Allowed operations must be a non-empty subset of the executable set. |
| C3 | **Validation.** Every import is stored (valid or invalid) with raw sha256 and declared source (`manual_ai_bridge` with declared tool, or `founder`). Invalid when: request id mismatch; expected revision ≠ request revision; unknown/missing fields; invalid args (W3-B validator); a target's identity (unique id, track, start, end) differs from the request snapshot; link partners not declared in `linked_items`; any touched unique id outside the scope; operation not allowed; ripple when not allowed; a touched item locked (CW lock or Resolve-locked track, including every item a ripple would shift); the operation's fingerprint was rejected before; declared confirmations ≠ the required set (ripple / replacement). An unsupported operation name or `operation: null` → status `advisory`: approve and execute return 409. |
| C4 | **No automatic execution.** Import performs no bridge mutation (bridge mutation journal and Resolve revision unchanged). Execution requires an explicit approve call and then a separate execute call. |
| C5 | **Approval.** Refreshes from Resolve. Refuses with a diff (status `stale`) when the revision differs; refuses when any target identity differs. Ripple needs the digest of the current ripple impact; replacement needs the digest of the current disclosure; an ineligible replacement is refused even with its digest; wrong digests refused. No refusal sends a mutation. Approval is recorded with time, revision, proposal digest and confirmations. |
| C6 | **Stale execution.** A Resolve edit after proposal creation (or after approval) → approve/execute refused, status `stale`, the diff by unique id and field returned, no mutation. *Refresh* creates a new request with the same instruction, scope and boundaries at the current revision and marks the old proposal `superseded`; a stale or superseded proposal can never be approved or executed. |
| C7 | **Changed identities.** When Resolve issues new unique ids for the same layout (revision hash returns to the same value), approve/execute of a proposal naming the old id is refused; no item is removed or replaced. |
| C8 | **Narrow execution and preservation.** The executed W3-B op's op and args equal the approved proposal's. Post-execution verification (diff of the expected-revision snapshot and the result snapshot) passes only if: removed = the authorised link group(s); added = only the replacement pieces on the group's tracks at the disclosed positions; changed = only ripple-predicted items, at the predicted start, and only in start/end/link-position fields; tracks, settings and markers unchanged. A manual edit made before the request (GUI clip colour on another item) is unchanged after execution. An injected collateral change (fake fault) → `verification_failed` with the unexpected diff, never `executed`. |
| C9 | **Failure and uncertainty.** A bridge failure → `failed` with the error kept. A lost answer → `uncertain`; W3-B's reconciliation gate then blocks every further edit (direct or proposal) until acknowledged. A `failed` or `uncertain` proposal cannot be executed again. |
| C10 | **Idempotency.** Execute repeated sequentially and concurrently (2 threads) → exactly one bridge mutation and one `edit_ops` row; repeats return the same op. |
| C11 | **Rejection.** A rejected proposal cannot be approved or executed; the same operation re-imported later is invalid. |
| C12 | **Locks.** Founder lock/unlock of a timeline item is recorded (history kept). A locked item cannot be targeted by a proposal, and cannot be removed, replaced or ripple-shifted by a direct W3-B op either. |
| C13 | **Workspace isolation.** Every W3-C endpoint called with another workspace's brand → 404, no record and no bridge contact; a conversation in workspace B cannot create an editing request for a project in workspace A. |
| C14 | **Creative Partner.** A project conversation can prepare an editing request (the same `edit_assist_requests` record, `conversation_id` set); the conversation view lists its editing requests and their proposals' live status from the same records. A conversation without a project, or a project without a Resolve binding → 409. No AI runtime is called (works with no runtime configured; no message is sent anywhere). |
| C15 | **Studio and conversation UI** (headless Chrome, FAKE Resolve, real clicks): select clips → prepare request → package shown → paste reply → review card (intent, operation, targets, linked items, expected effects, risks, required confirmations, advisory) → approve with the ripple confirmation → execute → verification shown; a stale proposal shows the changes and a refresh control; reject works; the conversation page lists the editing request and links to the studio. |
| C16 | **Regression.** Full suite passes in one run; failed runs kept with their output. |

## Live verification plan (not run; separate founder approval needed)
See "Live plan" below once written. No Resolve script install or change, footage copy, live mutation or render happens
without that approval.

## Creative quality
Not assessed. No AI proposal quality is claimed by these criteria. Q1 remains unpassed.
