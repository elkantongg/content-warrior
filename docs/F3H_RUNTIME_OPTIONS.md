# Runtime strategy options (F3-H.2B, session 62)

_Session 63: `qwen3-vl:4b-instruct` **failed** S5, local screening is closed and F3-H.3 is deferred. No option below is selected. The
app's eligibility rules now exist (`docs/F3I_ARCHITECTURE.md`); the grounding gap is partly mitigated. The text below is unchanged._

For the architectural review. Nothing here is implemented, selected or approved for spending. Labels: **[D]** demonstrated in this
project, with its source; **[A]** assumption, not tested here. No prices were looked up for this note.

## What is demonstrated
- **[D] Local models on this Mac (M4, 16 GB).**
  - Two installed models return valid f3-1 contracts under schema-constrained decoding: 5/5 each, n = 5
    (`F3H2A1_ACCEPTANCE.md`, `F3H2B_ACCEPTANCE.md`).
  - Both missed the one required capability and gave wrong frame-rate advice. `qwen2.5-coder:7b` failed independent review;
    `qwen3-vl:4b-instruct` is pending.
  - Both reached memory pressure "warn" with a browser open. An earlier run at a 16,384 context was stopped by its swap limit.
  - Resolve was never open during a pilot.
- **[D] Hosted free runtimes.** Groq `gpt-oss-120b` and Gemini 3.5 Flash-Lite failed independent Q1 (`RUNTIME_CONTRACT.md` §11).
- **[D] Manual bridge (GPT-6.2, founder's subscription).** The best measured quality: 144/150 against 109/150 for Groq in the
  F2-E comparison. It still failed Q1 on one scenario, and it needs the founder to copy and paste.
- **[D] Provider independence exists in part.** The app has one OpenAI-compatible adapter and the bridge; `autoeval` has a
  provider interface with a working Ollama adapter. Authority is enforced in app code, whichever model replies.
- **[D] Grounding gap.** False or undeclared statements in reply text pass the app's checks (`F3H_ARCHITECTURE.md` §6, R1). This
  applies to every option below.

## Options
| | A. Independent local runtime (this Mac) | B. Larger model on separate hardware | C. Provider-independent hybrid |
|---|---|---|---|
| **Shape** | Ollama on loopback, one small model | The same local protocol, on a second machine on the founder's network | Each task goes to local, bridge or an approved API, by declared rules |
| **Cost** | [D] no charge per call; electricity not measured | [A] a hardware purchase plus power and upkeep; not priced | [D] local and bridge add no per-call charge; [A] a paid API is metered and needs a budget |
| **Privacy** | [D] loopback only; the adapter refuses other addresses | [A] data stays on the founder's network. Needs authentication and encryption, and a change to the loopback-only rule | Depends on the route. [D] current rule: fictional data only on hosted runtimes. [A] client data needs a contract with no training and stated retention |
| **Intelligence** | [D] weak on five items per model. [A] other models that fit in 16 GB may be better; none is proven | [A] larger open models should be stronger. [D] size alone is no guarantee: a 120B hosted model failed Q1 | [D] the bridge has the best measured result. [A] a paid frontier API may match it without the copying; not tested |
| **Latency** | [D] medians 14–27 s per reply at an 8,192 context and about 2,600 prompt tokens | [A] depends on the hardware | [D] the bridge takes founder time per turn; [A] APIs are usually faster than local |
| **Working beside Resolve** | [D] pressure "warn" without Resolve. [A] likely worse with Resolve open | [A] best of the three: no model memory on this Mac | [A] good when the demanding work runs elsewhere; the local part has option A's limits |
| **Main risk** | Quality below what creative work needs | Spending before any evidence that a suitable model passes | More complexity; a silent switch to a weaker or costlier provider, which code must prevent |

## Builder's view (for review, not a decision)
1. **Direction: C**, reached in small steps. Keep the app's contract, authority checks and evaluation independent of the provider,
   and treat every model as replaceable. The manual bridge stays the quality route, as already decided.
2. **A has a limited role at most.** Nothing so far supports it for creative direction or technical consultation. A narrow use,
   such as classification or contract regression runs, is an untested idea and would need its own criteria.
3. **Do not buy hardware for B yet.** First show that a specific open model passes the independent review. That test needs a
   separately approved runtime and fictional data only.
4. **Close the grounding gap (R1) before any option carries client work.** A better model lowers the error rate but does not
   detect the errors.

## Questions for the founder or reviewer
- Is an automatic quality route needed soon, or is the manual bridge enough for now?
- If it is needed: what monthly ceiling, and which data terms, would make a paid API acceptable?
- Must creative assistance work while Resolve is open? If so, option A is unlikely to be the main runtime.
