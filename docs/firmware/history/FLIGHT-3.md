# Flight 3: open firmware 2.6.1: a course, a home, a turn that begins at once

One page, **at most 30 minutes of the owner**: one sentence, one click, four runs that go on by themselves. Made in session F9 ([log](F9-LOG.md)) from
[flight 2](FLIGHT-2-LOG.md) and brought to 2.6.1 in F10 ([log](F10-LOG.md)): the same four runs, the same minutes. What the firmware does is in
[CONTROL.md](../CONTROL.md#261-what-it-does-differently-f10) (the turn, the dash's wheels) and [the chapter before it](../CONTROL.md#250-what-it-does-differently-f9)
(the course, home, the wall: 2.5.0's, unchanged). A bench session leads it (start prompt at the end of this page and in the
[ledger](../../development/LEDGER.md)); **it rehearses the whole day in the app's demo mode before it calls the owner.** One sentence approves the day, the
write of 2.6.1 and every run below, typed once to the session and once in the app:

> I approve the flight day for <date>

**The file**: `build/bench-day-6/open-firmware-2.6.1-whole-chip.bin`, made by `python firmware/scripts/fill_and_build.py`: 111,428 bytes, SHA-256
`b98c12c5ad35464bad7720dceabb804e931efb4f4411501c00fa724bcbab2f9c`. The way back is 2.4.0 (the ledger has its sum). **The second choice is 2.5.0** (the ledger has its file and
sum too): it flies if the owner says so, with [F9's predictions](F9-LOG.md) and a wait of 1 to 3 s before each turn. Before the day:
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
| 1 | 8 | Lying, switched off, USB in. Write 2.6.1 as on flight 1; switch on, hands off 20 s ("confirmed"); switch off, **USB out**; switch on | the switch, the plug |
| 2 | 2 | Lying: Space twice, a few seconds apart ("stop sent"). The phone films. In the app: the day's sentence, then **Fly the day**, and the arming checklist, once | one sentence, one click, the checklist |
| 3 | 3 | Run 1, **turns** (90 s): 24 turns that cancel out, 12 soft and 12 brisk, side by side, then **come home** | stands it on the tape, lets go |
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
- **A turn begins at once**: in run 1 the body is on its way a quarter of a second after the order, as on flight 2. One sweep, the soft one at 93 to
  120 °/s, the brisk one beside it. **It goes 3 to 5° beyond and comes back within a second**, while the reaction wheels are heard to slow down: that
  is on purpose, the wheels are let down right after the sweep so that the next move finds them ready. In run 1 nothing goes the wrong way before a turn.
- **After a dash a turn may still wait about a second** (runs 2 to 4: 0.7 to 1.4 s in the middle, one in ten about 2 s): its wheels are wound first,
  as fast as the tyre holds, and **the body goes 3 to 5° the wrong way meanwhile** (one in ten 10 to 14°), as the fitted tyre has it; flight 2's small
  wind-ups moved it 0.1°. 2.5.0 waited 2 to 3 s there.
- **Before about one dash in four the reaction wheels change their speed first**, half a second to a second and a half, the robot standing; it may
  twist 2 to 4° meanwhile and puts that right as it rolls. **About one dash in ten ends before its 4 s**, gently and by itself (2.5.0: three in ten).
- **Standing, it may roll a few centimetres, slowly** (5 cm/s): back to its place. After a drive it may make one small sweep: back onto its course.
- **At the wall** (run 4) it arrives at a walk, touches, lets go at once, rolls back 15 cm, stands, turns away. It does not rock there, and SF-21 does not
  end the run.
- **At the end of every run it comes home**: turns its front or its back towards the tape, drives there, turns to the way it began. The app shows home
  and the way back on a small map.

## What is predicted

48 simulated robots play each run with the firmware's own C code in the room rebuilt (`room.py`: 3 m of hard floor, 2.4 m wide, hard walls, a carpet 1 m
wide with a ridge at its edge), **begun crooked by up to 20° and up to 15 cm off**, on **the model fitted to flights 1 and 2** (F10:
[the fit](../../research/data-pack/results/flights-1-2-fit.md), one run held out). Distances and directions are the simulation's truth, which the tape
shows on the day, not the robot's own count. Beside it: 2.5.0 on the same robots, and flight 2 as flown. [The figures](../figures/flight-3-predictions.json);
`python firmware/scripts/decide.py` prints both versions side by side.

| | Predicted for flight 3 (2.6.1) | 2.5.0, the same robots | Flight 2, flown |
|---|---|---|---|
| **Whole runs** | **192 of 192**; on 48 other robots 191 of 192 (one stopped at the wall in run 4) | 187 of 192; 191 of 192 | none of 7 |
| **After the 24 turns of run 1**: direction | **1.0° off in the middle, 3.3° at worst** | 0.7°, 3.8° | 4, 39 and 22° off |
| After the 24 turns: place | **1 cm from the tape, 4 cm at worst** | 1 cm, 5 cm | 0.4 to 0.75 m |
| **Home at the end of run 2** | 2 cm (worst 0.11 m), 1.2° (worst 7°) | 3 cm (0.84 m), 1.3° (7°) | - |
| Home at the end of run 3 | 2 cm (worst 0.42 m), 0.9° (worst 6°) | 2 cm (0.14 m), 0.9° (7°) | - |
| Home at the end of run 4, **after the wall** (60 touches in 48 runs) | 2 cm (worst 0.08 m), 1.1° (worst 9°); on the real floor add a few centimetres for each touch: the tyre slips there | 2 cm (0.55 m), 1.0° (6°) | - |
| Turning law 0, **soft** (the standard) | **moves 0.21 s after it is asked in run 1**; after a dash 0.7 to 1.4 s; all in all 1.9 s; **4.6° beyond, and back**; one movement (1.13 sweeps); arrives 24 times of 25 | moves after 1.1 to 3.0 s; 2.6 s; 1.3° beyond; 1.21 sweeps; 4.4° the wrong way first (2.6.1: 2.2°, and 0.1° in run 1) | law 2: 0.3 s, then 1.4 s; 1.1° beyond; 1.1 sweeps; 18 of 18 |
| Turning law 1, brisk | 0.9 s all in all, 3.1° beyond, one movement, arrives always | 1.8 s, 1.7° beyond | law 0: 1.7 s, 1.1° beyond, 1.6 sweeps |
| Driving law 1, **the dash**, 4 s | 0.99 m, 0.27 m/s at most, heading within 4°; **30 of 432 end by themselves** (wheels spent), on other robots 48 of 432: about 1 in 10 | 93 and 130 of 432: 2 to 3 in 10 | 2.6 m in 12 s, 0.31 m/s, 5° |
| Driving law 2, the run that holds its line, 4 s and into the wall | 0.77 m, 0.29 m/s, within 2°; a walk from 1 m from home on | 0.76 m, 0.28 m/s, 2° | 2.7 m in 12 s, 2.5° |
| **A hard wall** (2.5.0's code, unchanged) | in the room's run 4 all 48 runs are whole after 60 touches; on the open floor, where the wall is met faster, 2 of 48 runs end by the drive wheel's speed stop; F9 on the model before the fit: at a walk 16 of 16 stand and go on, at the full 0.3 m/s 13 and 14 of 16 | the same code | both walls ended the run |
| Reaction wheels | the fastest 79 in a turn and 77 in a dash (the stops: 90 for 1 s) | 77 and 95 | 76 to 79 in turns |

**Smooth as silk** (`silk.py`, from the black boxes at 200 a second; each figure the smaller the smoother). The figures are larger than F9's page had
them: the fitted tyre holds harder, and a turn's and a drive's window now begin where the firmware's own black box begins them, not at the order
(F10-LOG, parts 2 and 4).

| | Predicted for flight 3 (2.6.1) | 2.5.0, the same robots | Flight 2, flown |
|---|---|---|---|
| A turn: jolt, °/s² (peak) | **195 to 286 (497 to 752)** | 200 to 292 (554 to 778) | 327 (875) |
| A turn: largest step of a wheel command, PWM | **441 to 448** | 476 to 490 | 588 |
| A drive's beginning: jolt (peak) | **93 to 100 (260 to 272)** | 98 to 102 (283 to 293) | 134 (489) |
| The last 3 s of a run: jolt (peak) | **94 to 106 (237 to 282)** | 98 to 120 (270 to 294) | 544 (2927) |
| A touch at the wall: jolt (peak) | 397 (1436) | 389 (1390) | both ended the run |
| Standing: sway | 0.20 to 0.26° | 0.21 to 0.26° | 0.29° |
| Standing: the heading wanders in 4 s | 1.5 to 2.4° | 1.5 to 2.8° | 9.0° in the first seconds after the hands let go; 0.8 to 1.0° after that |
| **Wait before a turn moves** | **0.21 s in run 1; 1.10, 0.68 and 1.35 s in runs 2 to 4** (longest 4.0) | 1.06; 2.18, 2.32, 2.95 s (longest 4.6) | 0.3 s |
| Wait before a drive moves | 0.72, 0.55, 0.75 s; one dash in ten 1.6 s | 0.55, 0.53, 0.54 s | 0.7 s |

If a line does worse than predicted, that is the finding: the black box has the moment at 200 a second, and `flight_report.py` prints these tables
again with what was flown, home and silk included. **What only the tape can say**: the direction. The robot's heading is its gyro's alone; in its own
data it will read 1°, whatever is true. **What only the floor can say**: whether the real tyre holds a wind-up at 85 units a second and a let-down
right after a sweep as the fitted one does. If it slips, the gyro eases the wind-up and the turn takes longer; the black box shows it.

**Home after 1, 3 and 5 minutes of roaming** (not in this flight; the button "Come home") is as [F9 found it](F9-LOG.md) with 2.5.0's code, which is
unchanged: 2 to 3 cm, 3 to 6° off while the robot itself says within 3°. It was not made again on the fitted model.

## Start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md and the private ledger, then docs/firmware/history/FLIGHT-3.md, F10-LOG.md (part 4) and F9-LOG.md. You lead
> flight 3 with open firmware 2.6.1. Model: Opus. No forks, subagents or parallel workers. You never change firmware/.
> 1. **Before you call the owner**: run `python firmware/scripts/quick_suite.py` (it must pass); build with `python firmware/scripts/fill_and_build.py` and
>    read out the sum: it must be the ledger's (2.6.1). Then **rehearse the whole day in the app's demo mode** (`.\Start-BalanceControl.ps1 -Demo`, the
>    Simulator page's "Open firmware 2.5.0" and its simulated owner: to the app 2.6.1 is a 2.5.0, the same frames and notes): the day's sentence, "Fly the day", four runs that go on by themselves, each ending with "come home"; once more
>    with a run that breaks off and with a lost link; Space between two runs (the flight stays) and Space in a run (it ends); Enter (nothing). Mend in the
>    app what sticks, run its tests, and only then call him. Tell him in five lines what he will see differently (FLIGHT-3.md has them).
> 2. **With the owner**, after his sentence "I approve the flight day for <date>": the write of 2.6.1 as on flight 1 (set his write tool to the sum, try it on the
>    simulated chip, lock it again afterwards), then the plan's steps 2 to 7. Nobody types to you during a run: Space is the stop. Ask him to stand it on
>    the tape for each run and to keep the phone filming.
> 3. **Afterwards**: for each run ask two things only, one at a time: is the wheel on the tape, and does it point along it? Take the video's last picture
>    of each run if he gives you the file. Run `flight_report.py` on the day's recordings, write the log (docs/firmware/history/FLIGHT-3-LOG.md: every
>    start, each line of the plan's two tables against what was flown, home and silk, **and the wait before each turn, soft beside brisk**), update both
>    ledgers, commit as ED, push with `.\scripts\push.ps1`. If the owner asks for the second choice instead, it is 2.5.0 with the sum in the ledger.
