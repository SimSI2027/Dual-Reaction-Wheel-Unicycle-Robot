# Flight 3: open firmware 2.5.0: a course, a home, smooth as silk

One page, **at most 30 minutes of the owner**: one sentence, one click, four runs that go on by themselves. Made in session F9 ([log](F9-LOG.md)) from
[flight 2](history/FLIGHT-2-LOG.md); what the firmware does is in [CONTROL.md](CONTROL.md#250-what-it-does-differently-f9). A bench session leads it (start
prompt at the end of this page and in the [ledger](../development/LEDGER.md)); **it rehearses the whole day in the app's demo mode before it calls the
owner.** One sentence approves the day, the write of 2.5.0 and every run below, typed once to the session and once in the app:

> I approve the flight day for <date>

**The file**: `build/bench-day-6/open-firmware-2.5.0-whole-chip.bin`, made by `python firmware/scripts/fill_and_build.py`: 108,372 bytes, SHA-256
`22d92c51a862f836dcba3b595b029f71f039c036a469d34a799088c020df9130`. The way back is 2.4.0 (the ledger has its sum). Before the day:
`python firmware/scripts/quick_suite.py` passes.

**The floor**: the room as it is: about 3 m of hard floor, walls, the carpet beside it. No cushions. **Every run begins at the same place: the middle of
the hard floor, facing along it**, with at least 1 m free ahead and behind for runs 1 to 3. **A strip of tape on the floor** there, about half a metre
long, along the way the robot faces: the wheel stands on it at the start. **The phone films from above or from a chair behind**, the tape in the picture,
all four runs in one video. Nothing is measured by hand: at the end of each run the wheel is on the tape or beside it, and along it or across it, and the
video shows by how much (half a metre of tape: 5° off is 4 cm at its end). A full battery (the app arms from 23.1 V).
**The stop is Space** on the wireless keyboard: while the robot is armed or running, from any window. Between runs Space no longer ends the flight; Esc
does. Enter does nothing on this day.

| # | Minutes | What | What the owner does |
|---|---|---|---|
| 1 | 8 | Lying, switched off, USB in. Write 2.5.0 as on flight 1; switch on, hands off 20 s ("confirmed"); switch off, **USB out**; switch on | the switch, the plug |
| 2 | 2 | Lying: Space twice, a few seconds apart ("stop sent"). The phone films. In the app: the day's sentence, then **Fly the day**, and the arming checklist, once | one sentence, one click, the checklist |
| 3 | 3 | Run 1, **turns** (90 s): 24 turns that cancel out, 12 soft and 12 brisk, then **come home** | stands it on the tape, lets go |
| 4 | 3 | Run 2, **there and back** (90 s): 4 s out and back, a quarter turn, out and back, a turn back; out with the run, round, out again; **come home** | picks it up, stands it on the tape, lets go |
| 5 | 3 | Run 3, **the square** (85 s): four sides of 4 s with a quarter turn after each, then half a quarter turn and a side into the open; **come home** | the same |
| 6 | 4 | Run 4, **roam and the wall** (95 s), **facing the wall 1.5 m ahead**: straight at it, at a walk when it gets there; touch, let go, roll back; round, a roam of 45 s; **come home** | the same, facing the wall |
| 7 | 2 | "The flight is flown." Switch off. The video goes to the session; it runs `flight_report.py` | the switch |

**Between runs there is nothing to do at the PC.** The app says "Whole. Next: ...", fetches the black box once the robot lies still, arms by itself and
says "Stand it up". He stands it on the tape and lets go; the robot takes the first moment it can be caught in. A run that breaks off is flown once more,
then skipped. "Fly the day" says why if it cannot start.

## What he will see differently

- **After the hands let go it stays where it is**, facing as he held it: no creep of up to 19° in the first seconds. If the catch turned it, one soft
  sweep puts it back.
- **A turn takes its time**: the reaction wheels spin up first, 1.4 to 2.9 s, while the body stands; then one sweep, slower than flight 2's (at most
  96 °/s), and it stays. Flight 2's turns began at once. Law 1, the brisk turn, is in run 1 beside it for comparison.
- **Standing, it may roll a few centimetres, slowly** (5 cm/s): back to its place. After a drive it may make one small sweep: back onto its course.
- **About one drive in three ends before its 4 s**, gently and by itself: the reaction wheels were spent by steering back onto its line. The run goes on.
- **At the wall** (run 4) it arrives at a walk, touches, lets go at once, rolls back 15 cm, stands, turns away. It does not rock there, and SF-21 does not
  end the run.
- **At the end of every run it comes home**: turns its front or its back towards the tape, drives there, turns to the way it began. The app shows home
  and the way back on a small map.

## What is predicted

48 simulated robots play each run with the firmware's own C code in the room rebuilt (`room.py`: 3 m of hard floor, 2.4 m wide, hard walls, a carpet 1 m
wide with a ridge at its edge), **begun crooked by up to 20° and up to 15 cm off**. Distances and directions are the simulation's truth, which the tape
shows on the day, not the robot's own count. Flight 2 is beside it; where 2.4.0 played the same runs in the same room, that is said.
[The figures](figures/flight-3-predictions.json).

| | Predicted for flight 3 | Flight 2, flown |
|---|---|---|
| **Whole runs** | **191 of 192**: turns 48 of 48, there and back 48, the square 48, roam and the wall 47 (one stopped for its drive wheel's speed, at a wall). 2.4.0 in the same room: 140 of 192 | none of 7 |
| **After the 24 turns of run 1**: direction | **1.0° off in the middle, 5.8° at worst** (2.4.0, simulated: 17°, worst 102°) | 4, 39 and 22° off |
| After the 24 turns: place | **1 cm from the tape, 5 cm at worst** (2.4.0, simulated: 0.5 m) | 0.4 to 0.75 m |
| **Home at the end of run 2** | 3 cm (worst 0.23 m), 1.4° (worst 7°) | - |
| Home at the end of run 3 | 2 cm (worst 1.39 m: 1 robot in 48 gives up on the way), 1.0° (worst 7°) | - |
| Home at the end of run 4, **after the wall** (61 touches in 48 runs) | 2 cm (worst 0.68 m), 1.5° (worst 10°); on the real floor add a few centimetres for each touch: the tyre slips there | - |
| **Home after 1, 3 and 5 minutes** of roaming (not in this flight; the button "Come home") | 2, 3 and 3 cm (9 in 10 within 5; worst 5, 7 and 5); direction **5°, 3° and 6° off** (9 in 10 within 9, 9 and 12; worst 11, 18 and 19) while the robot itself says within 3°; after 3 minutes and more about 1 in 9 gives up, mostly within 12 cm, 1 in 72 far out | - |
| Turning law 0, **soft** (the standard) | begins 1.4 to 2.9 s after it is asked, then 2.5 s; 1.3° beyond; one movement (1.1 sweeps); arrives 19 times of 20. The model has it creep 5° the wrong way while it winds up; it said 3 to 4° of 2.4.0, and the robot did 0.1° | law 2: 1.4 s, 1.1° beyond, 1.1 sweeps, 18 of 18 |
| Turning law 1, brisk | 2.1 s, 1.3° beyond, one movement, arrives always | law 0: 1.7 s, 1.1° beyond, 1.6 sweeps |
| Driving law 1, **the dash**, 4 s | 0.83 m, 0.26 m/s at most, heading within 4°; 3 in 10 end by themselves (wheels spent) | 2.6 m in 12 s, 0.31 m/s, 5° |
| Driving law 2, the run that holds its line, 4 s and into the wall | 0.81 m, 0.28 m/s, within 2°; a walk from 1 m from home on | 2.7 m in 12 s, 2.5° |
| **A hard wall** | at a walk 16 of 16 stand and go on; at the full 0.3 m/s 13 and 14 of 16 (2.4.0: 8; 5 and 3) | both walls ended the run |
| Reaction wheels | the fastest in a run: 71 in the middle, 9 in 10 under 77, 85 at most (the stops: 90 for 1 s) | 76 to 79 in turns |

**Smooth as silk** (`silk.py`, from the black boxes at 200 a second; each figure the smaller the smoother):

| | Predicted for flight 3 | 2.4.0 in the same room, simulated | Flight 2, flown |
|---|---|---|---|
| A turn: jolt, °/s² (peak) | **58 to 112 (147 to 348)** | 103 to 346 (321 to 943) | 327 (875) |
| A turn: largest step of a wheel command, PWM | **364 to 413** | 392 to 532 | 588 |
| A drive's beginning: jolt (peak) | **81 to 89 (240 to 274)** | 91 to 97 (298 to 332) | 134 (489) |
| The last 3 s of a run: jolt (peak) | **86 to 107 (252 to 270)** | 193 to 334 (924 to 2905) | 544 (2927) |
| A touch at the wall: jolt (peak) | 464 (1502) | 958 (3425) | both ended the run |
| Standing: sway | 0.20 to 0.30° | 0.20° | 0.29° |
| Standing: the heading wanders in 4 s | 3.0 to 6.1° (the model said 2.4° of 2.4.0) | 2.4° | **9.0°** |
| Wait before a turn moves | **1.4 to 2.9 s** (slower: the wind-up) | 0.2 to 1.7 s | 0.3 s |
| Wait before a drive moves | 0.5 s | 0.5 to 0.65 s | 0.7 s |

If a line does worse than predicted, that is the finding: the black box has the moment at 200 a second, and `flight_report.py` prints these tables
again with what was flown, home and silk included. **What only the tape can say**: the direction. The robot's heading is its gyro's alone; in its own
data it will read 1°, whatever is true.

## Start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md and the private ledger, then docs/firmware/FLIGHT-3.md and F9-LOG.md. You lead flight 3. Model: Opus.
> No forks, subagents or parallel workers. You never change firmware/.
> 1. **Before you call the owner**: run `python firmware/scripts/quick_suite.py` (it must pass); build with `python firmware/scripts/fill_and_build.py` and
>    read out the sum: it must be the ledger's. Then **rehearse the whole day in the app's demo mode** (`.\Start-BalanceControl.ps1 -Demo`, the Simulator
>    page's 2.5.0 and its simulated owner): the day's sentence, "Fly the day", four runs that go on by themselves, each ending with "come home"; once more
>    with a run that breaks off and with a lost link; Space between two runs (the flight stays) and Space in a run (it ends); Enter (nothing). Mend in the
>    app what sticks, run its tests, and only then call him. Tell him in five lines what he will see differently (FLIGHT-3.md has them).
> 2. **With the owner**, after his sentence "I approve the flight day for <date>": the write as on flight 1 (set his write tool to the sum, try it on the
>    simulated chip, lock it again afterwards), then the plan's steps 2 to 7. Nobody types to you during a run: Space is the stop. Ask him to stand it on
>    the tape for each run and to keep the phone filming.
> 3. **Afterwards**: for each run ask two things only, one at a time: is the wheel on the tape, and does it point along it? Take the video's last picture
>    of each run if he gives you the file. Run `flight_report.py` on the day's recordings, write the log (docs/firmware/history/FLIGHT-3-LOG.md: every
>    start, each line of the plan's two tables against what was flown, home and silk), update both ledgers, commit as ED, push with `.\scripts\push.ps1`.
