# Talking to the office and the boardroom

Decision of the founder, 2026-12-27: talks and meetings may take place in Claude itself. Criteria G4 to G6, G9, G10, G12 to G14 and G19 in `ACCEPTANCE.md`. Rules: `.claude/skills/office/SKILL.md` (one employee) and `.claude/skills/meeting/SKILL.md` (boardroom).

## Where
Nine permanent cloud conversations of Claude Code in the founder's own account: one for each employee and the boardroom. "Open conversation" and "Start meeting" on the office page open them; the addresses stand in `office/board/page.js`. They are apart from technical and checking sessions, which nobody reaches from the page.
- They run on Anthropic's machines, also from the phone, with the founder's computer off. No extra cost: they use the plan's allowance, and usage credits are off.
- A conversation stays; its machine does not. After a pause a fresh machine is made and the repository is read anew, so nothing needed later is kept in a file there. (Claude Code documentation, "Claude Code on the web")
- An address opens for the founder alone as long as the conversation is not shared. Sharing is the founder's own act and should not be done with these.

## What an answer is
**One employee.** The conversation is that employee, with its role file, the founder's standing rules, the office's records and the code, reading only.
**Boardroom.** The conversation itself is ACE. Every other employee answers from a separate run of its own agent type (`.claude/agents`), without having seen the others' answers in the first pass; ACE hands the words on unchanged. The same runs are continued, so an employee remembers what it said; when one is lost it is started anew and told what was said. For a reply to a colleague ACE delivers the colleague's words. All eight are the same model with different tasks, so agreement is no independent proof.
**Limits.** That ACE changes no word, and that nobody changes anything from a talk or a meeting, rests on their instructions (NEO's runs have tools for writing); the runs themselves can be opened in the conversation. A question to all is seven runs or more and takes a few minutes and a visible part of the 5-hour allowance. The list of agents that Claude shows when `@` is typed is Claude's own; a plain `@NEO` works without it. An employee's talk and the boardroom do not know each other's words.

## From a meeting to the queue
"End the meeting" gives decisions, open questions, assignments, next steps and matters for approval. The founder names the assignments approved; ACE adds exactly those with `control.py add`, once for each title. Their text is public, and nothing else of the conversation is. Tasks of a stream under `on_hold` in `office.json` are created on hold, whoever adds them. That ACE waits for the approval rests on its instruction; the charter, the limits of the queue and the gate stand behind it.

## What was replaced
A private page of our own (#201: `office/talk` and the hand-over `CW-OUTCOME`) did the same with stand-in answers in its tests; it was never used for a genuine talk. Claude's own conversations need no page, store or permission, and their agents can read the repository. The code is in the history at `a715a5c`.
