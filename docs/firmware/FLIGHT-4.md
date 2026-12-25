# Flight 4: open firmware 2.7.0: one thing a run, many times over

One page, **at most 30 minutes of the owner**: one sentence, one click, five runs that go on by themselves. The runs are the owner's
(2026-12-25): each tests one thing many times, first simple, then hard, so that the data has statistics. Made in session F11
([log](F11-LOG.md)) from [flight 3](history/FLIGHT-3-LOG.md); what the firmware does differently is in
[CONTROL.md](CONTROL.md#270-what-it-does-differently-f11). A bench session leads it (start prompt at the end of this page and in the
[ledger](../development/LEDGER.md)); **it builds the app's part first and rehearses the whole day in the app's demo mode before it calls the
owner.** One sentence approves the day, the write of 2.7.0 and every run below, typed once to the session and once in the app:

> I approve the flight day for <date>

**The file**: `build/bench-day-6/open-firmware-2.7.0-whole-chip.bin`, made by `python firmware/scripts/fill_and_build.py`: 114,624 bytes, SHA-256
`47d4fa6b18339f7d95e3159626f6663fe0f9ea44254c091713f46697ba810a56` (commit `9d8bedf`). The way back is 2.6.1, which is on the robot now (the ledger
has its sum). Before the day: `python firmware/scripts/quick_suite.py` passes.

**The floor**: the landing, 3.65 by 1.3 m, hard on all sides. No cushions. **One strip of tape on the middle line, 1.3 m from an end wall, pointing
at that wall**: 65 cm to each side, 2.35 m free behind. Every run begins there, the wheel on the tape, facing that wall. The tape is the starting
mark and nothing more: **no video, nothing measured.** At the end of each run the robot has come home and stands 5 s; the owner says one word,
**"on"** or **"off"** the tape, and the session writes it down. A full battery (the app arms from 23.1 V). **The stop is Space** on the wireless
keyboard: while the robot is armed or running, from any window. Between runs Space does not end the flight; Esc does. Enter does nothing on this day.

| # | Minutes | What | What the owner does |
|---|---|---|---|
| 1 | 8 | Lying, switched off, USB in. Write 2.7.0 as on flight 1; switch on, hands off 20 s ("confirmed"); switch off, **USB out**; switch on | the switch, the plug |
| 2 | 2 | Lying: Space twice, a few seconds apart ("stop sent"). In the app: the day's sentence, then **Fly the day**, and the arming checklist, once | one sentence, one click, the checklist |
| 3 | 4.5 | Run 1, **out and back** (about 215 s): 6 laps. A lap: 83 cm forward by distance, stand 2 s, turn round, 83 cm back to the start, stand 2 s, turn round. Then **come home**, stand 5 s | stands it on the tape, lets go; "on" or "off" |
| 4 | 2 | Run 2, **turns the same way** (70 s): 8 quarter turns left, 8 right, on the spot; **come home**, stand 5 s | the same |
| 5 | 5.5 | Run 3, **out and back, fast** (about 265 s): the same laps at full speed, no pauses, 8 laps; **come home**, stand 5 s | the same |
| 6 | 2 | Run 4, **half and full turns** (75 s): half left, half right, full left, full right, and all four once more, one straight after the other; **come home**, stand 5 s | the same |
| 7 | 3.5 | Run 5, **the wall** (about 140 s): four times straight at the wall 1.3 m ahead, at a walk when it gets there; touch, let go, roll back; **come home** each time; stand 5 s | the same |
| 8 | 1.5 | "The flight is flown." Switch off | the switch |

**Between runs there is nothing to do at the PC.** The app says "Whole. Next: ...", fetches the black box once the robot lies still, arms by itself
and says "Stand it up". **A run that breaks off costs only its own test**: it is not flown again, the flight goes on with the next run. "Fly the
day" says why if it cannot start.

**The laws**: brisk turns (turning law 1) in every run; the dash (driving law 1) in runs 1 and 5, the run that holds its line at full speed
(driving law 2) in run 3. **The laps take turns**: lap 1 turns round to the left and back to the right, lap 2 to the right and back to the left,
and so on, so that a gyro whose scale is a little off adds up neither in the direction nor to one side.

## What he will see differently

- **A drive stops by itself** after 83 cm: it slows with the way that is left and stands, about 2 cm beyond. **On the way it steers back onto its
  line**, not only to its heading.
- **Before a drive it may stand for up to 4 s** while the reaction wheels are heard to slow down: after a half turn they run fast, and a drive that
  began so was cut short. It is not stuck. No drive begins until it faces its course within 2°; a small sweep may come first.
- **A turn leaves the wheels slower** (the let-down after it is heard for up to 3 s), so that the next turn the same way finds room. The body may
  stay 1.5° short of its course for it.
- **Quarter turns the same way** (run 2): most in one sweep within 1.5 to 3 s; one that must wind its wheels first goes 3 to 6° the wrong way
  before it sweeps. The model has 7 clean in 10 and is too kind to exactly these turns: on flight 3 it was 1 in 15.
- **A half turn takes about 3.5 s**; one in ten takes 10 to 14 s, because its wheels are wound the wrong way after the drive and it winds them
  first. Half and full turns take 1.5 sweeps each on average.
- **A drive cut short** by spent wheels: it stands, the wheels slow down, it goes on by itself, up to four times.
- **At the wall** (run 5) it arrives at a walk, touches, lets go, rolls back 15 cm, stands, then **comes home by itself**: turns, drives to the
  tape, turns to face the wall again.
- **"Come home" stops at home.** It no longer runs past it, and after a touch on the way it tries again, twice, instead of giving up.
- **A touch from the side** may be answered: it lets go, rolls back or turns back a little, and goes on. This is unproven (see below).

## What is predicted, lap by lap

24 simulated robots play each run with the firmware's own C code on the landing rebuilt (`room.py`, room "flight4"), **set down up to 10 cm off
the tape and up to 10° crooked**. Each figure is **the middle, then 9 runs in 10, then the worst of the 24**. Distances and directions are the
simulation's truth: where the wheel really is, measured from where the hands let go. `python firmware/scripts/flight4.py` prints the tables;
[the figures](figures/flight-4-by-lap.json), and [with the gyro's scale 1.5 % off](figures/flight-4-by-lap-gyro.json).

| Run | Whole | Seconds | Furthest from the middle line, cm (**aim: under 25**) | "Home" at the end, cm from the start |
|---|---|---|---|---|
| 1 out and back | 24 of 24 | 214 | 11, 19, 20 | 1.6, 4.1, 4.5 |
| 2 turns the same way | 24 of 24 | 70 | 6, 10, 13 | 1.4, 2.1, 4.1 |
| 3 out and back, fast | 23 of 24 (one ran out of its 420 s in lap 8) | 267 | 11, 21, **29** | 2.4, 4.1, 5.2 |
| 4 half and full turns | 24 of 24 | 74 | 6, 10, 12 | 1.1, 2.7, 5.6 |
| 5 the wall | 24 of 24 | 141 | 11, 19, **31** | 1.7, 4.4, 5.9 |

Most of the distance from the middle line is where he set it down (up to 10 cm, and 10° crooked over 83 cm is 14 cm more); what the run itself
adds is the column "from its line" below.

**Run 1, out and back** (the dash; 281 drives: each stops 1.9 cm beyond its 83 cm in the middle, 9 in 10 within 4.0, the worst 6.1; a half turn
3.5 s, one in ten 10.7 s; 10 drives in 24 runs were cut by spent wheels and went on):

| After lap | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|
| 1 | 1.4, 4.6, 28 | 0.7, 2.5, 3.5 | 0.4, 1.0, 1.6 |
| 2 | 1.6, 8.9, 35 | 0.9, 2.1, 5.2 | 0.4, 1.0, 1.8 |
| 3 | 1.4, 8.9, 27 | 1.4, 3.0, 3.8 | 0.5, 1.6, 4.0 |
| 4 | 2.3, 9.7, 52 | 1.2, 5.2, 5.4 | 0.9, 2.3, 3.3 |
| 5 | 2.2, 9.1, 29 | 1.7, 4.8, 6.6 | 0.9, 2.5, 3.8 |
| 6 | 2.3, 10.5, 29 | 2.4, 5.7, 5.8 | 1.2, 3.4, 3.6 |

**Where the error starts and how it grows**: the place holds from lap to lap (2 cm in the middle, 1 run in 10 about 10 cm, and that is along the
floor: a drive that was cut short and went on); the direction grows by about 0.3° a lap, sideways by 0.15 cm a lap. With the gyro's scale 1.5 % off
lap 6 ends 2.5 cm from its start (9 in 10: 16), 2.9° off (4.5) and 1.4 cm from its line (2.7).

**Run 3, out and back, fast** (369 drives: 1.8 cm beyond, 9 in 10 within 4.2, the worst 5.9; a half turn 3.5 s, one in ten 14 s; 22 drives cut
by spent wheels; 9 touches of the end wall in 24 runs, by robots that had shifted along the floor):

| After lap | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|
| 1 | 2.6, 6.3, 18 | 0.9, 2.4, 2.5 | 0.5, 1.2, 2.1 |
| 2 | 2.6, 10.8, 92 | 1.1, 2.5, 3.1 | 0.5, 1.1, 4.6 |
| 3 | 2.0, 9.8, 98 | 1.6, 3.7, 5.6 | 0.4, 1.6, 5.0 |
| 4 | 2.6, 7.8, 60 | 1.4, 3.6, 4.9 | 0.9, 2.2, 3.1 |
| 5 | 5.8, 9.1, 118 | 1.8, 4.0, 7.3 | 1.0, 3.3, 5.6 |
| 6 | 4.1, 12.6, 51 | 1.7, 4.8, 7.2 | 1.2, 3.1, 3.9 |
| 7 | 5.2, 11.1, 32 | 2.5, 5.5, 9.3 | 1.2, 3.4, 6.1 |
| 8 | 4.4, 15.1, 36 | 3.0, 4.8, 8.1 | 1.8, 3.4, 6.9 |

The worst column is one robot of 24 whose drives were cut again and again: it shifts up to a metre **along** the floor and comes back; sideways
it stays within 7 cm. With the gyro's scale 1.5 % off lap 8 ends 2.7 cm from its start (9 in 10: 11), 2.7° off (5.4), 1.5 cm from its line (2.8).

**Run 2, turns the same way** (quarter turns: 254 of 360 clean, 71 %; 1.5 s in the middle, 9 in 10 within 2.8; the wrong way first 2.6°, 9 in
10 under 6.1, the worst 16):

| After turn | From its start, cm | Off the direction it should have, ° |
|---|---|---|
| 4 (a full circle left) | 1.2, 4.3, 8.5 | 1.1, 2.8, 3.9 |
| 8 (two circles left) | 1.3, 5.6, 7.7 | 0.9, 2.6, 6.0 |
| 12 (one circle back) | 1.2, 7.2, 8.7 | 1.4, 2.3, 3.0 |
| 16 (as it began) | 1.5, 4.8, 7.9 | 1.1, 2.4, 4.0 |

**This run shows the gyro's scale, which the robot cannot know**: with it 1.5 % off, the direction after turn 8 is 5.1° off in the middle (9 in
10: 8.9°), after turn 16 it is back within 1.1° (2.8°). If the robot visibly faces off the tape's line after the eight left turns and on it again
at the end, that is the gyro's scale, and the notes say by how much the robot thinks it turned.

**Run 4, half and full turns** (3.6 s in the middle, 9 in 10 within 9.0; 1.5 sweeps a turn; all 168 arrived):

| After turn | From its start, cm | Off its direction, ° |
|---|---|---|
| 1 half left | 1.0, 3.0, 5.3 | 1.3, 2.5, 3.4 |
| 2 half right | 1.2, 2.7, 2.8 | 0.8, 2.4, 2.9 |
| 3 full left | 1.8, 3.1, 3.5 | 1.7, 2.5, 4.2 |
| 4 full right | 2.0, 3.1, 11.7 | 0.9, 2.6, 3.2 |
| 5 half left | 2.1, 3.9, 13.3 | 1.4, 2.6, 3.1 |
| 6 half right | 2.0, 4.2, 12.7 | 1.2, 3.1, 3.3 |
| 7 full left | 1.9, 6.8, 13.2 | 0.8, 2.8, 3.6 |
| 8 full right | 1.9, 6.8, 13.9 | 1.3, 3.0, 3.8 |

**Run 5, the wall** (146 touches in 24 runs; 23 drives cut by spent wheels):

| Back at the tape after wall | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|
| 1 | 0.7, 2.2, 53 | 0.8, 1.8, 2.8 | 0.4, 1.1, 2.3 |
| 2 | 1.2, 3.2, 15 | 1.2, 4.0, 5.1 | 0.7, 1.4, 2.6 |
| 3 | 1.3, 3.2, 10 | 1.0, 2.9, 3.2 | 0.8, 1.9, 3.1 |
| 4 | 1.7, 3.6, 5.9 | 1.5, 3.1, 4.0 | 0.9, 2.4, 4.2 |

On the real floor add a few centimetres for each touch: the tyre slips at a wall, and the robot's count does not know by how much.

**What the model cannot foretell, said plainly** ([F11's log, part 10](F11-LOG.md#10-how-well-the-model-foretold-flight-3-and-what-is-not-proven)):
it foretold flight 3's clean turns by the wheels' room well (41 % flown, 43 % simulated) and was **too kind to the second turn the same way**
(25 % where 7 % flew), **twice too low in jolt**, and its stand is 2.7 times calmer than the robot's. So: expect fewer clean turns in run 2 than
7 in 10, more of them than flight 3's 1 in 15; no figure for jolt is given here. **Not proven at all**: where a drive by distance stops on the real
floor; that the line's steering holds a line there; the answer to a touch from the side (in the model it saves no run).

**After the day** `python firmware/scripts/flight4.py --flown <the day's recordings>` prints every leg as the robot itself counted it (the drive's
length and its distance beside its line from note 9, home from note 8, walls and touches from notes 2 and 10), and `flight_report.py` the turns by
the wheels' room. **What only the owner's word can say**: on or off the tape; the robot's own place and direction are its count, not the truth.

## What the app needs first

Not built: the bench session builds it before the day (ordinary app work; the rule is in `.claude/CLAUDE.md`, "Open firmware 2.7.0").

1. **The frame `79 78 65 hi lo`** (drive by distance; [PR-25](../firmware-spec/02-protocol.md)): signed quarter turns of the drive wheel, 1 to 40
   either way; flight 4 sends `79 78 65 00 10` (16: 83 cm) and `79 78 65 00 20` (32: 1.66 m, the wall run). Only as a step of a flight pattern, in a
   supervised run, the stick released, after a 2.7.0 was read in the same connection. The step is over when flag 16384 has been seen and is off
   again; if it is never seen, the frame is asked again after 1 s, five times at most.
2. **Turns by ±180° and ±360°** in a flight pattern (command `10`, as the ±15, 45 and 90° it has).
3. **Flight 4's five patterns**, as `motion.FLIGHT4` has them (each begins with 6 s of standing and the laws, and no turn or drive is asked while it rolls):
   - *out and back*: laws (1, 1); 6 laps of [drive 16; stand 2 s; turn; drive 16; stand 2 s; turn back]; odd laps turn +180° then −180°, even laps −180° then +180°; come home; stand 5 s.
   - *turns the same way*: laws (1, 1); 8 turns of +90°, 8 of −90°; come home; stand 5 s.
   - *out and back, fast*: laws (1, 2); 8 such laps without the stands; come home; stand 5 s.
   - *half and full turns*: laws (1, 1); +180, −180, +360, −360, and the four once more; come home; stand 5 s.
   - *the wall*: laws (1, 1); 4 times [drive 32; stand 1 s; come home; stand 2 s]; stand 3 s.
4. **Notes 9 (gone) and 10 (held)** recorded with the fast data and shown in words; flag 16384 means "home or a drive by distance".
5. **A run that breaks off is not flown again** on this day; the flight goes on.
6. **No video**: nothing in the app, the checklist or the conductor's words asks for one. At the end of each run the session asks for the one
   word and logs it.
7. **The simulator** knows command `65`, the two notes and turns of 180° and 360°, so that the day can be rehearsed in demo mode.

## Start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md and the private ledger, then docs/firmware/FLIGHT-4.md, F11-LOG.md (parts 5 and 8 to 10) and
> row 16 of APP-CHANGES.md. You lead flight 4 with open firmware 2.7.0. Model: Opus. No forks, subagents or parallel workers. You never change firmware/.
> 1. **The app first**: build what FLIGHT-4.md lists under "What the app needs first" (the frame `79 78 65 hi lo` in `SafetyController`'s whitelist
>    exactly as CLAUDE.md bounds it, turns of ±180° and ±360° in a flight pattern, the five patterns as `motion.FLIGHT4` has them, notes 9 and 10,
>    no second try of a run that broke off, no video anywhere, the simulator's part), with tests; `SourceGuardTests` and `SafetyWiringTests` stay green.
> 2. **Before you call the owner**: `python firmware/scripts/quick_suite.py` passes; build with `python firmware/scripts/fill_and_build.py` and read
>    out the sum: it must be the ledger's (2.7.0). Then **rehearse the whole day in the app's demo mode** (`.\Start-BalanceControl.ps1 -Demo`): the
>    day's sentence, "Fly the day", five runs that go on by themselves, each ending with "come home" and 5 s of standing; once more with a run that
>    breaks off (the flight goes on, the run is not flown again) and with a lost link; Space between two runs (the flight stays) and in a run (it
>    ends); Enter (nothing). Mend what sticks, run the app's tests, and only then call him. Tell him in five lines what he will see differently.
> 3. **With the owner**, after his sentence "I approve the flight day for <date>": the write of 2.7.0 as on flight 1 (set his write tool to the sum,
>    try it on the simulated chip, lock it again afterwards), then the plan's steps 2 to 8. The tape: on the middle line, 1.3 m from an end wall,
>    pointing at it. Nobody types to you during a run: Space is the stop. **No video; do not ask for one.** At the end of each run ask one thing:
>    "on or off the tape?", and log his word with the run.
> 4. **Afterwards**: `flight_report.py` and `flight4.py --flown` on the day's recordings; write the log (docs/firmware/history/FLIGHT-4-LOG.md:
>    every start, **each lap against the plan's tables**, the turns by the wheels' room, his five words, what the notes say of touches), update both
>    ledgers, commit as ED, push with `.\scripts\push.ps1`.
