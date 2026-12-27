# Talking to the office and the meeting room

Design of package B (founder's directive of 2026-12-27). Criteria G4 to G6, G9, G10, G12 to G14 in `docs/office/ACCEPTANCE.md`.

## Where it runs
A private page in the founder's own Claude account (an artifact), opened from the public office page. Checked on 2026-12-27:
- Such a page can ask Claude and keep data. Anthropic's help page: no key, no cost to the owner, each use counts against the plan limits of the person who uses it; storage is part of Pro (100 MB, 25,000 documents). https://support.claude.com/en/articles/9487310-what-are-artifacts-and-how-do-i-use-them
- With usage credits off, a used-up allowance means a refused reply, not a bill. The page says so and keeps the founder's words.
- It is hosted by Anthropic, so it works from any device with the founder's computer off. Only its owner can open it; sharing it would be the founder's own act.

Not possible, and why: chatting inside the public page would need a paid key or a server. The private page cannot read GitHub (its host blocks other addresses) and no connector for GitHub is offered to it.

## What an answer is
Each reply is one run of Claude, asked for one employee only: that employee's role and limits, the founder's standing rules, the office's recorded state, and the earlier talk. Eight opinions are eight runs. No text is written beforehand.
**Limits, said on the page.** In a talk an employee sees the recorded state the public page handed over (with its time) and what was said; it does not open the repository, run anything or change anything. For work with the files there is the bridge: a Claude Code chat addressed to that employee, as before. Outside a reply nobody is "thinking".

## From the public page
The public page opens the private one with a short name after `#`: whom to talk to, and the office's public state packed into letters and digits. Nothing private travels that way, and the private page treats it as data.

## From a meeting to the queue
ACE writes the outcome: decisions, open questions, assignments, next steps, matters for approval. The founder edits, ticks and approves the assignments. One link then opens a filled-in GitHub issue with exactly the approved public text; creating it is the founder's own act on github.com. The office's code (`control.py`, in `cw-watch`) checks it and creates the tasks, each once. Matters for approval stay with the founder. Product tasks are created on hold until the office is accepted.
