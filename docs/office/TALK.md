# Talking to the office and the meeting room

Design of package B (founder's directive of 2026-12-27). Criteria G4 to G6, G9, G10, G12 to G14 and G18 in `docs/office/ACCEPTANCE.md`. Code: `office/talk/` (page), `control.py` (hand-over). Look: the founder's picture of the meeting room.

## Where it runs
A private page in the founder's own Claude account (an artifact), opened by "Open conversation" and "Start meeting" on the public office page. Checked on 2026-12-27:
- Such a page can ask Claude and keep data. Anthropic's help page: no key, no cost to the owner, each use counts against the plan limits of the person who uses it; storage is part of Pro (100 MB, 25,000 documents). https://support.claude.com/en/articles/9487310-what-are-artifacts-and-how-do-i-use-them
- What happens at the end of the allowance is not stated there for such pages. The interface has an error for it (`rate_limited`); the page shows it, keeps the founder's words and tries nothing again by itself. That no bill follows rests on usage credits being off, as for the whole office.
- It is hosted by Anthropic, so it works from any device with the founder's computer off. Its store may be read and written by the owner alone. Sharing it would be the founder's own act.
- Claude asks the owner once whether the page may use Claude. Only the founder can allow that.

Not possible, and why: chatting inside the public page would need a paid key or a server. The private page cannot read GitHub (its host blocks other addresses) and no connector for GitHub is offered to it.

## What an answer is
Each reply is one run of Claude, asked for one employee only: that employee's role, the founder's standing rules, the office's recorded state, and the earlier conversation. Eight opinions are eight runs. No text is written beforehand.
**Limits, said on the page.** In a talk an employee sees the recorded state that the public page handed over (with its age) and what was said; it does not open the repository, run anything or change anything. For work with the files there is the bridge: a Claude Code chat addressed to that employee. Outside a reply nobody is "thinking". All eight are the same model with different tasks, so agreement between them is no independent proof.
**Memory.** One talk per employee and all meetings are kept. When a conversation grows beyond about 40,000 characters, Claude writes a note of its older part; the newest part stays word for word. A private talk is not told to others. Decisions of earlier meetings are known in every room.

## Who speaks
| The founder writes | Who answers |
|---|---|
| a message in a talk | that employee only |
| `@NAME`, one or several | those, in that order, also when "everyone" stands beside it |
| `@everyone`, or without a name a wish for the opinion of all of them (recognised by its words; `@everyone` is certain) | all eight, ACE last |
| no name | ACE, who may ask up to four colleagues by `@NAME` |

A colleague may ask another one by `@NAME`. Nobody speaks more than twice in a round, a round has at most ten replies, and ACE closes it when two or more others have spoken. Typing `@` opens the list of names.

## Never twice, never lost
A message has its number before it is sent. It is stored first, then answered; the same number is never stored or asked a second time, whatever is pressed or reloaded and in however many tabs. One window at a time answers a round. After a failure or a reload the page says who has not answered and waits for "Go on".
Whatever ends after a pause belongs to the room where it began, also when the founder is in another room by then. Another device changes only what it is about: rooms, rounds and outcomes are separate records, and only named fields are written. Something counts as kept or approved on the page only after the store confirmed it. Words not yet sent and changes to an outcome stay in this browser, also over a reload. A tab that the browser duplicated counts as another one.

## From the public page
The address of the private page carries a short name (whom to talk to) and the office's public state packed into letters and digits. Nothing private travels that way. The private page treats it as data and sends nothing by itself. Anybody could make such a link, so the agents are told that this state came with the link and cannot be checked; a time that cannot be right is dropped.

## From a meeting to the queue
1. "End meeting" (in a talk: "Write outcome") lets ACE write decisions, open questions, next steps, matters for approval and assignments. A new message opens the meeting again.
2. The founder edits, ticks and approves the assignments once. Until then no link exists. Matters for approval stand apart and have no tick box. That ACE sorts a matter there rests on its instruction, not on code; the founder's reading of each assignment, the charter and the gate stand behind it.
3. One link opens GitHub's form with exactly the approved text; pressing Create there is the founder's own act. A very long list becomes two or more links. A later outcome of the same room leaves the earlier link in place, and ACE is told what was handed over already.
4. The issue is a task of the queue. The cloud run that claims it lets `control.py` check the text and create the tasks, each once, also after a second hand-over or a run that stopped halfway. No model decides there. Only an issue that the founder created on github.com counts, not one written through an app (as with `CW-APPROVE`, an agent that holds the founder's own login could not be told apart). GitHub names there who created the issue, not who edited it later: a line added afterwards to an issue of the founder would pass. Such tasks still meet every limit of the queue and the gate. Text of another shape creates nothing and blocks the task, which tells the founder.
5. Streams under `on_hold` in `office.json` (now `product` and `backlog`) are created on hold until the founder accepts the office.

## Different from the picture, on purpose
- A new meeting is called by its date until ACE names it in the outcome.
- ACE's green ring moves to whoever is speaking. The composer stays in sight while scrolling.
- "Private rooms" is an extra page behind the arrow: all talks and earlier meetings.
- The page has no link back into an open office tab; it opens in its own tab.

## Changing it
Files are published from `office/talk` to the same artifact, by a session of the founder's account. Its address stands in `office/board/page.js`. A newer version keeps everything that was said.
