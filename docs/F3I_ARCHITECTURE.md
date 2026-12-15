# F3-I Runtime independence audit, eligibility policy and grounding design

Session 63. Criteria and results: `docs/F3I_ACCEPTANCE.md`. "App" means `cw/`. "Evaluation" means `autoeval/` and the `tests/eval_*`
harnesses, which the app never imports.

## 1. Application runtime audit (state at `302d119`; the last column is what F3-I changed)
| Area | What the app has | Independent of the provider? | Gap found → F3-I |
|---|---|---|---|
| Provider abstraction | One adapter, `cw/runtime.py`: OpenAI-compatible `POST …/chat/completions`, non-streaming, text only. Plus a test fixture (NOT AI) | Yes, within that protocol: address and model are configuration. A provider with another protocol, and image input, need new code | None needed now. No second adapter was added |
| Manual bridge | `proposals.py`, `conversations.bridge_*`, `edit_assist.py`, specialist-run packages. The founder carries text; replies are bound to a turn and revision | Yes. The tool used is declared, never verified | Not labelled as unqualified → now labelled a development and reference route |
| Integrated hosted runtime | The same adapter with an `https` address. Groq and Gemini have been used, with fictional data | Yes | "Fictional data only" was a label, not a rule: any workspace could be sent → E8 |
| Model-specific code | None in `cw/`. Temperature is fixed at 0.7 and `reasoning_effort` is optional | Yes | Prompts were tuned against earlier models; how they work on another model is unknown without evaluation |
| Configuration | `<data dir>/runtime.json`, read once at start; unknown keys refused; `authorised_by_founder` required | Yes | No cost or workspace declaration → `cost`, `workspaces` |
| Credentials | Environment variable or macOS keychain; never stored, logged or echoed | Yes | The HTTP client followed redirects carrying the key header, and a proxy setting applied to local addresses → E9 |
| Context preparation | Deterministic, one workspace, byte caps: `grounding.select_context`, `conversations.context`, `_fit`, `proposals.build` | Yes; only `max_context_kib` varies | None |
| Capability execution | `capabilities.py` (31 frozen keys). A model can only offer; the founder confirms | Yes | None |
| Grounding and validation | `reasoning.validate`, `grounding.check_reply`, `holds.py`, `proposals.validate_reply` | Yes: the same checks on both transports | §3 |
| Cost controls | Ledger with 50 calls a day across workspaces, 0 retries, token caps. No money is metered | Yes | A paid runtime could be configured with nothing but the general flag → E7 |
| Runtime selection | One configured runtime; no automatic choice | Yes | No notion of eligibility: any configured model could do any work → E2–E6. The model named in a reply was ignored → E9 |
| Specialist execution | `runs.py`: founder-confirmed batches through either transport | Yes | Same eligibility gap → `runtime_not_eligible` |
| Failure behaviour | Specific messages; failed replies stored; nothing retried; no fallback existed | Yes | Availability was not shown → a separate availability fact |

**Where independence does not exist yet**
- Only the OpenAI-compatible chat protocol. No images, streaming, tool calls or provider-native structured output in the app.
- Constrained decoding (the f3-1 schema through Ollama `format`) exists only in `autoeval/`. The app asks for the contract in
  words. The local pilots' "5/5 valid contracts" therefore say nothing about the app's own adapter.
- The app cannot confirm a model's identity beyond the name a provider returns. `autoeval/` checks a digest; the app does not.
- One runtime at a time. Choosing a runtime per task (option C in `F3H_RUNTIME_OPTIONS.md`) is not built.

**Application support versus evaluation-only**
| | App | Evaluation only |
|---|---|---|
| OpenAI-compatible adapter | `cw/runtime.py` | — |
| Ollama native API, digest lock, schema decoding, resource limits, invocation ledger | — | `autoeval/providers.py`, `eval_f3h.py`, `host.py` |
| Synthetic provider / test fixture | fixture, behind a test-only environment variable | `SyntheticProvider` |
| Official paid API adapters | — | interface only, refused |

They are not merged. An evaluation harness must be able to distrust the app.

## 2. Eligibility policy
`cw/eligibility.py` (rules), `cw/runtime_records.json` (decisions), enforced in `Runtime.complete`.

| State | Meaning | Discussion | Proposals and specialist runs |
|---|---|---|---|
| `unconfigured` | No authorised runtime | kept, not sent | kept, not sent |
| `unavailable` | Key missing, or the last call could not be answered | not sent if the key is missing; otherwise a new attempt is the founder's click | same |
| `configured_unqualified` | No record, or a lapsed qualification | allowed, labelled | refused |
| `public_screening_rejected` | Failed independent review | refused | refused |
| `development_only` | Recorded founder decision; also the test fixture | allowed, labelled | only in a data folder declared entirely fictional |
| `independently_qualified` | Reviewed record for this exact model, configuration and route | allowed | only the routes in its scope |

Today's records: two rejected (`qwen2.5-coder:7b`, `qwen3-vl:4b-instruct`), three development-only (Groq `gpt-oss-120b`, Gemini
`3.5-flash-lite` and `3.8-flash`), **none qualified**.

**To qualify a runtime later:** an independent review passes it for named routes; a reviewed commit adds a record with the evidence
and the configuration fingerprint the interface shows. Changing the model, address, limits, adapter version or any prompt text
lapses it.

**New `runtime.json` keys (the founder's approval):** `cost` (`none` | `free_tier` | `metered`) and `workspaces` (a list of
workspace ids, or `"all_fictional"`). Needed only when a request leaves this computer. Existing hosted configurations send nothing
until both are added. This also applies to the old live harnesses, if they are ever authorised again.

**What this cannot do**
- A declared cost is the founder's word. The app does not know a provider's price.
- A loopback address can hide a tunnel to somewhere else. Only Ollama's cloud-backed tags are recognised.
- "All fictional" is a declaration. The app cannot tell fictional data from real data.
- A provider can return the right name for the wrong model. A missing name is recorded as unknown, not refused.
- A renamed copy of a rejected model is treated as unqualified, so it can still be used for discussion.

## 3. Grounding (risk R1)
### What was actually missing
The register said reply text is not checked. That was too broad. Two fixed-rule checks already read undeclared text: F2-B R5 (prices,
dates, names, places) and F2-C K6 (offerings and possessions not declared as claims). The real gaps were:
1. Statements with no such specific, including anything about the state of the project ("the plan is locked"), raised nothing.
2. A reply that declared nothing looked the same as a clean one.
3. Deliverable text, proposal text and specialist advice were not checked. Deliverable text was not even shown in the conversation.
4. Nothing showed the true project state beside a reply.

### The seven kinds of information
| Kind | Where it comes from | How it is shown |
|---|---|---|
| Verified application facts | The database, read when the page loads (`provenance.records_now`) | "What your records say now". The only authority |
| User-provided statements | The founder's messages; workspace facts with provenance | Existing labels; `user_statement` when a reply repeats a whole sentence |
| Model-generated factual assertions | Claims declared as workspace facts, or flagged text | `model_assertion`: at most a word match, never verification |
| Computed technical values | `grounding.technical_checks` run on that sentence | `computed_value`: covers the calculation only |
| Creative suggestions | Declared creative claims | `creative_suggestion` |
| Assumptions and unresolved premises | Declared assumptions; premise holds (F3-C) | `assumption`; the hold box |
| Unverified external knowledge | Technical claims that no calculator checked | `external_unverified` |
| Anything else | — | `undeclared`, the default |

This works without changing f3-1: the contract already carries claim kinds, and the default needs no model output. It is computed when
a conversation is read, so it also covers old replies, and nothing is stored or migrated.

### What is enforced, and what is not
- **Enforced:** every sentence gets an origin; no model text is called verified; the record panel never takes a reply as input; no
  reply changes any record; a claim must cover most of a sentence, with the same numbers, to speak for it.
- **Not enforced, and not claimed:** whether a sentence is true. "The plan is locked" is shown as undeclared or asserted, next to
  a panel that says otherwise. The app does not detect the contradiction. The reader does.
- The origin is what the model declared. A model can declare a fact as a creative idea. The old `disguised_fact` check catches only some
  of those.
- Word overlap decides whether a claim covers a sentence. A claim with the opposite meaning in the same words still "covers" it. The
  result is then an unverified assertion, never a verified one.
- The frozen free-text check has false negatives. Found here: a price such as "£30" passes when the bare number 30 appears anywhere in
  the records. It is not changed, because earlier results depend on it.
- An earlier AI reply goes back to the model as conversation history without an "unverified" mark. Adding one changes the evaluated
  context, so it belongs in a new contract version.

### What complete grounding would need (deferred)
1. A contract version (f3-2) in which each sentence carries its claim, including claims about project state with a record reference,
   so that state claims can be compared with records by code.
2. A qualified model to fill it in, or a qualified checker with its own measured error rate. Neither exists.
3. New evaluation data for both. The frozen Q2 set measures f3-1.

## 4. Mandatory closeout before relevant production use (architectural review, session 64)
F3-I's core implementation is accepted. These risks remain open. F4-A does not work on them. Each must be closed, or accepted in
writing by the founder, before the use named in the last column.

| # | Open risk | Today | Must be closed before |
|---|---|---|---|
| RC1 | A cost declaration does not guarantee zero billing | Founder's word; `metered` is refused | Any hosted runtime is enabled again |
| RC2 | Historical fictional-only provider restrictions need stronger enforcement | `workspaces` is declared; nothing ties a provider to fictional data | Any hosted runtime is enabled again |
| RC3 | Permission to transfer a workspace is a declaration | List in `runtime.json` | Real workspace data leaves this computer |
| RC4 | The app does not authenticate the model's identity | Compares the returned name only | A qualified record is relied on |
| RC5 | Whether arbitrary prose is true is unresolved | Origins and records are shown; the reader decides | AI text is used without founder reading |
| RC6 | Earlier unverified AI text can re-enter the context | Sent back as history without a mark; needs f3-2 | Quality-critical integrated work |
| RC7 | The numeric grounding check has known false negatives | "£30" passes when a bare 30 is in the records | The check is relied on for prices or figures |

Integrated hosted inference stays disabled until then. `runtime.json` is the founder's file and was not changed.
