# Look and behaviour of the office page

Owner: LUNA. Applies to `office/board` only, never to the product. References: for the page, the founder's two pictures of 2026-12-27 (the office page and the meeting room), "follow exactly"; for the room, our own isometric room, which the founder asked to keep as it is.

**Idea.** A dark, quiet page in one column with thin rules between its parts, and in it an architect's model of a real studio: birch floor, plaster walls, daylight. At night (dark setting) the same room with the lamps on. The page itself is always dark, as in the picture.

**Order of the page**
| Part | Holds |
|---|---|
| Title | "Content Warrior", "The Office". No badges, no counters |
| Needs your attention | One line with the number, opens. Only what is the founder's: a decision, a block, the office switched off. What the office repairs itself is not here |
| Room | The people. A press on a plate or a person opens the panel at the right (20 to 25% of the width; below the room on a phone): name, purpose, status, last working time. Close or Escape shuts it |
| Replay | A slider over the recorded entries. "Viewing now", or "Return to live" while it replays |
| Happening Now | Objective, what it is and what it is for, the part of each person recorded on it; others apart with their own number ("On other work"); who rests, latest accomplishment, age of the reading. Without an objective: the true reason |
| Talk to Agent, Call a meeting | Two cards |
| Work History | Daily, weekly, monthly in Singapore time. What, what for, who, when; proof folded beneath |
| Office Roadmap | Folded: next, queued, on hold |
| How to read the office | Meaning of the states; places, alerts and kept chats folded |

Different from the picture, on purpose: the record's real times and words stand where the picture has samples; states the picture does not name (testing, waiting, completed, quota-limited, stalled) are explained too, because the office records them.

**Rules**
1. A position, pose, lamp or paper always stands for a record. Decoration never moves. Nobody moves without a new record or a replay: when only time passes or GitHub cannot be read, people stay where they were seen last and only outline, screen and plate change.
2. Colour means state and is always written out too. Green at work, amber reviewing, blue waiting, red blocked, grey resting; unknown is a dashed grey ring. Amber also marks what waits for the founder and a replay.
3. Uncertain is drawn as uncertain: dashed outline, never a normal person.
4. Each person keeps one shape: hair, clothes and one object of the trade on the desk. Recognisable without reading.
5. Name plates are real buttons over the drawing, so keyboard and screen readers reach everybody. The drawing itself is hidden from screen readers; the briefing and the panel say the same in words.
6. Replay is always marked: dashed frame, amber text, "not live", one press back. The briefing stays live meanwhile and says so; an open panel says "As of now, not of the replay".
7. No decorative gradients, glass, glow or emoji. One typeface of the system, small round corners as in the picture, thin lines.
8. Plain words. No motion for people who ask the system for less.

**Means.** One SVG drawn by `scene.js`, no library, no 3D. Frames are drawn only while somebody walks; typing is a two-step CSS movement; everything stops when the page is hidden or the room is out of sight.

**Where people stand**
| State | Place |
|---|---|
| working, testing, reviewing | own desk, screen and lamp on, hands move |
| waiting | round table; at the founder's desk when the office waits for the founder |
| blocked | founder's desk |
| quota-limited | under the clock |
| unknown (`unverified`), stalled | where seen last, dashed outline; own desk when the page is opened then |
| completed, idle | own desk, screen off, when at work in the last day; otherwise the lounge |

A handover is two records in a row of one run with different names: the first person walks to the second and back. Several in one reading are walked one after another. A day without work moves a person from desk to lounge without a walk, at the next record.
