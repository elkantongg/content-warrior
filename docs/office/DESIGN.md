# Look and behaviour of the office page

Owner: LUNA. Applies to `office/board` only, never to the product. Reference: the founder's video of 2026-12-24 (an isometric room with people at desks, name plates, a live and a replay view, cards and an activity list). Taken from it: room, plates, walking to a colleague, live and replay. Not copied: its look and layout.

**Idea.** An architect's model of a real studio: birch floor, plaster walls, daylight, ink on paper. At night (dark setting) the same room with the lamps on.

**Rules**
1. A position, pose, lamp or paper always stands for a record. Decoration never moves. Nobody moves without a new record or a replay: when only time passes or GitHub cannot be read, people stay where they were seen last and only outline, screen and plate change.
2. Colour means state and is always written out too. Green at work, blue waiting, ochre unsure or limited, red blocked. The founder's own colour is brick; nothing else uses it.
3. Uncertain is drawn as uncertain: dashed outline, never a normal person.
4. Each person keeps one shape: hair, clothes and one object of the trade on the desk. Recognisable without reading.
5. Name plates are real buttons over the drawing, so keyboard and screen readers reach everybody. The drawing itself is hidden from screen readers; the cards say the same in words.
6. Replay is always marked: dashed frame, brick text, "not live". Banner, cards and panels stay live meanwhile and say so.
7. No gradients, glass, glow, floating cards or emoji. One typeface of the system, straight edges, thin lines.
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
