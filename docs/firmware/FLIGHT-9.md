# Flight 9: open firmware 3.1.2: does a weight stop the pull, and do the curves roll

**Not flown yet.** The owner's order F22 (2026-12-28), made in [F22](F22-LOG.md). One page, the new version only; the evening is: write and fly. No Space test, no ritual, no video, no tape,
nothing told by hand. The tension wheel stays. One sentence approves the day, the write of 3.1.2 and every run below; typed once to the session and once in the app:

> I approve the flight day for <date>

**3.1.2**: the sum that counts is in the [ledger](../development/LEDGER.md). The way back is 3.1.1, which is on the robot.

## The runs

"Fly the day" flies them one after the other. Before each the app says its name and **where to start**, aloud and on the screen, and waits until he stands the robot up. Carry it lying or well tipped: held upright it starts.
**Middle** = the middle of the landing's width, at one end, facing along it. **Back right** = the same end, a hand's width from the right-hand wall.

| # | Run | Start | What it answers | Simulated, 32 robots: whole, fell; floor of the middle run (cm ahead, left, right) |
|---|---|---|---|---|
| 1 | **The sprint, without the weight** | middle | is the swerve gone? How big is the pull? | 32, 0; 159, 2, 1 |
| 2 | **The sprint, with the weight** | middle | is the pull smaller? The app says so, and "keep it on" or "take it off" | as run 1, the balance point moved by 2 or 4°: 32, 0 |
| 3 | **Curves** of 45, 30 and 15 cm | back right | does each begin only when it rolls, and end at 90°? | 31, 0; 81, 76, 4 |
| 4 | **Fast curves** of 30 and 15 cm | back right | the same, faster | 32, 0; 72, 61, 3 |
| 5 | **Circles** from 45 cm down to 12 | back right | how tight does it hold? | 29, 2; 103, 85, 17 |
| 6 | **The slalom** | back right | left, right, left, right in one drive | 32, 0; 205, 35, 3 |
| 7 | **The fast eight**, now of 15 cm | back right | two circles in one drive (flight 8's, of 30 cm, met the left wall) | 30, 1; 90, 63, 6 |
| 8 | **Fast turns on the spot** | middle | as good as on flight 8? | 32, 0; 2, 1, 2 |
| 9 | **Spins in a tiny circle** | back right | how many before its wheels are spent? | 29, 2; 78, 39, 4 |
| 10 | **The lab** | middle | does set 1, the hum, win again? | 31, 0; 3, 23, 4 |

A run that breaks off is not flown again and does not end the day. After the ten the circles, the eight, the spins and the sprint go round until the battery no longer arms (23.1 V).

## The weight

- **How heavy**: about **70 g: three AA batteries** taped side by side (or twelve US quarters in a roll). An estimate: nobody has weighed the robot. If it weighs 1.2 kg, that takes its lean from 2.3° to about 0.
- **Where**: flat on the **left side of the body (the belt's side), as far out as it goes, in the middle between front and back**, clear of the belt and of both reaction wheels. Tape it round twice: nothing may come loose.
- **When**: after run 1 the app fetches the black box and then says "Switch off, put the weight on its left side, switch on." It arms nothing until the robot was off; then the day goes on by itself.
- **What to look for**: after every drive the app says "Pull left 8.1". The number is the robot's own; flight 8's drives had 8 to 9. **Less with the weight: keep it on.** Less but still left: a fourth battery next time. "Pull right": too heavy.

## What he will see differently

- **It should stand quieter**, also while it winds up for a turn, and hum softly (the lab's set 1 is its own now).
- **It waits a moment before a drive**: it winds its reaction wheels to the other side first, so that the pull cannot fill them on the way.
- **In curves it is no faster than 0.41 m/s**, and slower when the drive motor nears its limit. The straight sprint is as fast as before.

## What is a gamble

- **Whether the weight helps at all.** The pull is real; that it comes from the lean is likely and not proven. If run 2 pulls as hard as run 1, the wheel or the sensor sits crooked.
- **A start with the weight on**: the robot must find a balance point some 3° from where it believes it. Simulated 143 of 144 starts up to 4° off; never flown.
- **Circles below 30 cm, the eight and the spins**: 1 or 2 falls in 32 simulated, and the model has been too kind before.
- **Some arcs are still not made** in simulation (circles 3 in 10, the eight 1 in 4): the drive then goes straight on.

## The start prompt (Opus, bench mode, a new conversation)

> Flight 9, bench mode. At most 20 minutes of preparation, then the owner. Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/FLIGHT-9.md. Build the app (`.\scripts\build.ps1 -Test`) and rehearse the day once on
> the screen, nobody at the keys: `BalanceControl.exe --screenshots <folder> --shot flight-light`; read its `...-words.txt`: ten runs, each with its starting place, the weight after the first. `python firmware/scripts/fill_and_build.py`
> gives 3.1.2 with the sum in the ledger; set the write tool to that sum and try it on the simulated chip. No quick suite (F22 ran it), no Space test, no video, no tape. Ask him to lay out the weight: three AA batteries and tape. Then he types
> "I approve the flight day for <date>" to you and in the app. Write, read back, wait for "confirmed", plug out. In the app: the open firmware's setting, supervised verification, the start by itself, the flight patterns and the fast data on;
> one click on "Fly the day". Tell him once: the app says where each run starts, and when to switch off for the weight. Ask nothing between runs. To end the day early: "End the flight", which also disarms; in doubt the emergency stop
> first. Afterwards: the black boxes, the export, `flight_report.py`, `jagged.py`, the pull of each run (note 24) without and with the weight, the lab's choice (note 19), the log `docs/firmware/history/FLIGHT-9-LOG.md`, the ledger, commit, push.
