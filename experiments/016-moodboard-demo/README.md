# 016 Moodboard demonstration (fictional data)

**Not started by Claude. For the founder, after the independent review.** Takes about 10 minutes. Chrome, one made-up workspace, three generated pictures. No AI, Resolve, real footage or real workspace.

It uses its own folder, `~/Movies/CW-DEMO`, its own port and its own empty bridge folder. **Never start this version without `--data-dir`:** it would open and change the real workspace.

## Start
1. Make the demo data. It refuses a folder that already exists:
```bash
python3 experiments/016-moodboard-demo/prepare.py ~/Movies/CW-DEMO
```
2. Start the app. If the port is busy it says so and changes nothing; choose another number:
```bash
python3 -m cw --port 8790 --data-dir ~/Movies/CW-DEMO --bridge-root ~/Movies/CW-DEMO/no-bridge
```
3. Open the printed link in an **incognito window**, so that it does not replace the sign-in of the real app.

Check first: the workspace is called "Halden Clay (fictional)". If not, close the window and press Ctrl-C.

## Look at
| # | Do | Expect |
|---|---|---|
| 1 | Project "Spring", Moodboards, open "Spring glazes (fictional)" | Three generated pictures and a note; revision 2, approved |
| 2 | Drag a picture, write a note, Save | Revision 3; revision 2 stays the approved one |
| 3 | Production | Shot "Hands on clay": linked to revision 1, exploring; revision 2 named apart as latest approved, not linked |
| 4 | Plan, Shot list: "Point to approved revision 2" | The link moves only now |
| 5 | Production again | Linked: approved revision 2 |
| 6 | Plan, Treatment: take a note from the board into Visual direction, then Save | The text enters the open draft; stored only with Save |
| 7 | Creative partner: new conversation, "Moodboard", put the board in, change it there, Save | The same board and its next revision, no copy |
| 8 | With unsaved changes, open another page | The app asks first |

Note anything unclear, slow or surprising.

## Stop
Press Ctrl-C in the terminal of the app. The folder `~/Movies/CW-DEMO` may then be moved to the Bin in Finder.
