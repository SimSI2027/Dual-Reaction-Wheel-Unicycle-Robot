# Flight 9: open firmware 3.2.0: the algorithm against the old law, then the day with the winner

**Not flown yet.** The owner's order F23 (2026-12-28), made in [F23](F23-LOG.md); the algorithm itself: [ALGORITHM.md](../ALGORITHM.md). One page, the new version only; the evening is: write and fly. No Space test, no
ritual, no video, no tape, nothing told by hand. The tension wheel stays. One sentence approves the day, the write of 3.2.0 and every run below; typed once to the session and once in the app:

> I approve the flight day for <date>

**3.2.0**: the sum that counts is in the [ledger](../development/LEDGER.md). The way back is 3.1.1, which is on the robot. **After switch-on 3.2.0 is the old law** (set 1, as 3.1.2); the algorithm flies only once the lab chose it.

## The runs

"Fly the day" flies them one after the other. Before each the app says its name and **where to start**, aloud and on the screen, and waits until he stands the robot up. Carry it lying or well tipped: held upright it starts.
**Middle** = the middle of the landing's width, at one end, facing along it. **Back right** = the same end, a hand's width from the right-hand wall.

Simulated: 32 robots on the model F23 fitted, the old law (set 1) beside the algorithm (set 2): runs whole and fallen of 32, and the floor the middle run takes (cm ahead, left, right).

| # | Run | Start | What it answers | Old law: whole, fell | Algorithm: whole, fell | Floor |
|---|---|---|---|---|---|---|
| 1 | **The lab, the pairs** (4 to 5 min) | middle | which law stands, turns and drives better: new, old, old, new, eight pairs. It says "Set 2", "Set 1" as each begins and at the end "The lab keeps set N"; how sure that is stands on the screen | 32, 0 (both in one run) | | 3, 25, 7 |
| 2 | **The lab, the winner's numbers** (4 min) | middle | if the algorithm won: is it better with a number 15 % larger or smaller? It keeps what is | 32, 0 | | 2, 2, 2 |
| 3 | **The sprint, without the weight** | middle | how fast, how straight, how big the pull | 30, 1 | 32, 0 | 161, 2, 1 |
| 4 | **The sprint, with the weight** | middle | is the pull smaller? The app says so, and "keep it on" or "take it off" | as run 3 | as run 3 | as run 3 |
| 5 | **Curves** of 45, 30 and 15 cm | back right | does each begin as it rolls and end at 90°? | 32, 0 | 32, 0 | 88, 91, 7 |
| 6 | **Circles** from 45 cm down to 12 | back right, a foot from the wall | are they whole now that the wheels set out wound for them? How tight? | 32, 0 | 31, 1 | 118, 90, 34 |
| 7 | **The slalom** | back right | left, right, left, right in one drive | 31, 1 | 32, 0 | 220, 33, 2 |
| 8 | **The fast eight**, of 15 cm | back right, a foot from the wall | two circles in one drive | 32, 0 | 32, 0 | 72, 63, 31 |
| 9 | **Spins in a tiny circle** | back right, a foot from the wall | how far before its wheels are spent? Calculated: into the second turn, not ten | 32, 0 | 32, 0 | 89, 33, 28 |

A run that breaks off is not flown again and does not end the day. After the nine the circles, the eight, the spins and the sprint go round until the battery no longer arms (23.1 V).
**The circles, the eight and the spins also pass the start by 25 to 40 cm on the right**: for those three the app says "back right, a foot from the wall".

## What the lab does, and what he will hear

- **Run 1** flies sixteen slots of 4 s of standing, a quarter turn and 21 cm of driving: one of each pair under the old law, one under the algorithm (without the hum in half the pairs, with it in the other half).
  A new set whose guard strikes, or that is worse by 3 points after two pairs, is dropped and the run gets shorter. **The robot keeps the winner until power-off** and tells how far it led and how sure that is (on the screen)
  (one slot scatters by 1.9 points: a lead under 2 is chance).
- **If the old law wins, that is an answer too**: the day goes on with it, run 2 tunes nothing and ends early, and the model's drive is too slow (ALGORITHM.md, chapter 11).
- **The guard**: if the robot shakes or leans under the algorithm, the old law takes it back within a quarter of a second; the screen shows "the old law took it back". Three times in a run and the old law keeps it.
- **After the switch-off for the weight** the app tells the kept set and the numbers run 2 tuned again by itself, at the beginning of every run: runs 4 to 9 fly what the lab kept.

## The weight

- **How heavy**: about **70 g: three AA batteries** taped side by side (or twelve US quarters in a roll). An estimate: nobody has weighed the robot.
- **Where**: flat on the **left side of the body (the belt's side), as far out as it goes, in the middle between front and back**, clear of the belt and of both reaction wheels. Taped round twice.
- **When**: after run 3 the app fetches the black box and then says "Switch off, put the weight on its left side, switch on." It arms nothing until the robot was off; then the day goes on by itself.
- **What to look for**: after every drive the app says "Pull left 8.1". Flight 8's drives had 8 to 9. **Less with the weight: keep it on.** "Pull right": too heavy.

## What is a gamble

- **The algorithm itself.** The drive has play: inside it the motor answers in 15 ms, beyond it in 80 (ALGORITHM.md, chapter 3). The law is computed for the middle and is stable on both by the mathematics. Simulated on
  F23's model with that play, **on which the old law stands about as the robot did on flight 8** (20 jagged seconds in 100; flown 25), the algorithm has none, tips a little faster while it stands (3.4 for 2.4 °/s) and the lab
  keeps it in 30 robots of 32; without the play 1 for 6, with a drive that is quick throughout 2 to 4 for 12 to 25. **On a third world, the model before F23, it is as rough as the old law** (31 jagged seconds in 100 for 31), the guard takes it back in half the
  runs, it falls more often in the eight and the spins (3 of 32 each for 1), and the lab keeps the old law in 27 of 32. Which is the robot, only run 1 says. Nothing of it has flown.
- **Grabbed or lifted under the algorithm, the motors go off later** (simulated: up to 4.5 s; the old law 2.9 s). Lay it down or switch it off; do not hold it.
- **The circles with their new set-out** (from a run's second circle on, the wheels set out wound for it): simulated they turn 350 to 356° of 360 where 3.1.2 turned 286; a run's first circle is as it was.
- **A start with the weight on** and **whether the weight helps at all**: as F22 left them, never flown.

## The start prompt (Opus, bench mode, a new conversation)

> Flight 9, bench mode. At most 20 minutes of preparation, then the owner. Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/FLIGHT-9.md. Build the app (`.\scripts\build.ps1 -Test`) and rehearse the day once on
> the screen, nobody at the keys: `BalanceControl.exe --screenshots <folder> --shot flight-light`; read its `...-words.txt`: nine runs, each with its starting place, the two labs first, the weight after the third. `python firmware/scripts/fill_and_build.py`
> gives 3.2.0 with the sum in the ledger; set the write tool to that sum and try it on the simulated chip. No quick suite (F23 ran it), no Space test, no video, no tape. Ask him to lay out the weight: three AA batteries and tape. Then he types
> "I approve the flight day for <date>" to you and in the app. Write, read back, wait for "confirmed", plug out. In the app: the open firmware's setting, supervised verification, the start by itself, the flight patterns and the fast data on;
> one click on "Fly the day". Tell him once: the app says where each run starts, the first two runs are the lab and take four minutes each, and it says when to switch off for the weight. Ask nothing between runs. To end the day early:
> "End the flight", which also disarms; in doubt the emergency stop first. Afterwards: the black boxes, the export, `flight_report.py`, `jagged.py` for the seconds under each set, the lab's pairs (notes 26, 27, 19), every "took back"
> (note 25), the tuning (note 28), the pull of each run (note 24) without and with the weight, the arcs' angles beside `python algorithm/planner.py`; then `python scripts/verify_algorithm.py` with the new recordings in the data pack: does the
> model predict this flight? The log `docs/firmware/history/FLIGHT-9-LOG.md`, the ledger, commit, push.
