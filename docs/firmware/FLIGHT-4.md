# Flight 4: open firmware 2.7.0: one thing a run, many times over

One page, **at most 30 minutes of the owner**: one sentence, one click, five runs that go on by themselves. The runs are the owner's
(2026-12-25): each tests one thing many times, first simple, then hard, so that the data has statistics. Made in session F11
([log](F11-LOG.md)) from [flight 3](history/FLIGHT-3-LOG.md); what the firmware does differently is in
[CONTROL.md](CONTROL.md#270-what-it-does-differently-f11). **F12 foretold it again on a better model** ([log](F12-LOG.md)): 2.7.0 stays, and
the predictions below are harder on it than F11's were. A bench session leads it (start prompt at the end of this page and in the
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

- **After a turn it creeps** (the better model, F12): the reaction wheels are heard to run apart for a second or two, and the robot rolls 3 to
  5 cm off its place and part of the way back. After half turns this adds up: in runs 1, 3 and 4 it may reach a wall, and a run may end there.
  That is the sensor's misfit as flights 1 to 3 showed it, not a fault of the day.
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

## What is predicted, lap by lap, on the better model (F12)

24 simulated robots play each run with 2.7.0's own C code on the landing rebuilt (`room.py`, room "flight4"), **set down up to 10 cm off the tape
and up to 10° crooked**. New in F12 ([its log](F12-LOG.md), [the finding](../research/data-pack/results/restless.md)): **their sensor has the misfit
that flights 1 to 3 show.** After every turn the firmware believes a lean that is not there (1.4 % of the turn: about 1.3° after a quarter turn,
fading in seconds), runs its reaction wheels apart on it and rolls 3 to 5 cm off its place. F11's tables, on the model without it, had 24 of 24
whole in four of the five runs. **The better model has 2.7.0 lose about a quarter of them (89 of 120 whole)**: after half turns it creeps off its
place, the creep adds up over the laps, it meets a wall, and the drive wheel's speed stop or a fall ends the run.

Each figure is **the middle, then 9 runs in 10, then the worst** of the runs still going. Distances and directions are the simulation's truth,
measured from where the hands let go. `python firmware/scripts/flight4.py --version 2.7.0` prints the tables;
[the figures](figures/flight-4-by-lap.json), and [those of the candidate 2.8.0](figures/flight-4-by-lap-2.8.0.json), which did not fly.

| Run | Whole, 2.7.0 | Ended by | The candidate 2.8.0 on the same robots | Seconds | Walls touched in 24 runs | Furthest from the middle line, cm | "Home" at the end, cm from the start |
|---|---|---|---|---|---|---|---|
| 1 out and back | **12 of 24** | 12 by the drive wheel's speed stop | 23 of 24 | 223 | 33 (the candidate: 0) | 21, 37, 55 | 1.6, 3.8, 5.0 |
| 2 turns the same way | **22 of 24** | 2 by a fall | 24 of 24 | 93 | 28 (the candidate: 0) | 18, 56, 57 | 3.9, 9.4, 56 |
| 3 out and back, fast | **15 of 24** | 1 by a fall; 5 by the drive wheel's speed stop; 3 by out of its 420 s | 23 of 24 | 325 | 112 (the candidate: 6) | 20, 28, 39 | 4.1, 37, 90 |
| 4 half and full turns | **17 of 24** | 6 by a fall; 1 by the drive wheel's speed stop | 24 of 24 | 97 | 33 (the candidate: 0) | 26, 55, 56 | 2.6, 5.0, 14 |
| 5 the wall | **23 of 24** | 1 by a fall | 24 of 24 | 144 | 111 (the candidate: 124) | 11, 19, 32 | 1.6, 3.9, 4.2 |

**Run 1, out and back** (186 drives: each stops 2.45 cm beyond its 83 cm in the middle, 9 in 10 within 11.2, the worst 39.7; 150 of 194 half and full turns arrived, 6.3 s in the middle, one in ten 21 s; 19 drives cut by spent wheels):

| After lap | Runs still going, of 24 | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|---|
| 1 | 23 | 14, 26, 77 | 1.0, 2.0, 4.4 | 2.4, 7.2, 9.2 |
| 2 | 20 | 7.1, 37, 38 | 1.2, 3.0, 4.3 | 2.1, 13, 25 |
| 3 | 17 | 13, 86, 93 | 0.8, 2.8, 5.1 | 3.0, 8.9, 11 |
| 4 | 16 | 6.3, 75, 97 | 1.5, 4.0, 6.2 | 2.1, 8.0, 11 |
| 5 | 13 | 10, 93, 95 | 1.1, 2.8, 6.4 | 3.1, 10, 11 |
| 6 | 13 | 11, 62, 85 | 1.3, 4.9, 5.6 | 2.0, 11, 31 |

**Run 2, turns the same way** (quarter turns: **183 of 360 clean, 50 %**; 1.9 s in the middle, 9 in 10 within 4.3; the wrong way first 2.7°, 9 in 10 under 11; 4 drives cut by spent wheels):

| After turn | Runs still going, of 24 | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|---|
| 1 | 24 | 5.5, 9.1, 16 | 1.4, 2.5, 4.0 | 5.3, 9.1, 16 |
| 2 | 24 | 6.0, 9.1, 24 | 1.2, 2.6, 4.5 | 5.5, 9.1, 23 |
| 3 | 24 | 6.0, 9.3, 22 | 1.3, 2.7, 3.4 | 5.1, 9.3, 21 |
| 4 | 24 | 6.5, 11, 22 | 0.8, 3.4, 4.8 | 5.7, 9.9, 21 |
| 5 | 24 | 6.9, 16, 26 | 1.1, 3.2, 4.5 | 6.7, 12, 23 |
| 6 | 24 | 6.1, 18, 27 | 1.1, 3.1, 4.5 | 5.8, 12, 23 |
| 7 | 24 | 6.2, 17, 27 | 1.6, 3.2, 5.7 | 5.1, 11, 23 |
| 8 | 24 | 7.2, 18, 26 | 1.4, 2.9, 4.9 | 5.6, 12, 24 |
| 9 | 24 | 8.9, 27, 35 | 1.0, 2.4, 4.1 | 8.2, 20, 32 |
| 10 | 24 | 10, 28, 54 | 1.1, 3.1, 3.8 | 9.6, 24, 54 |
| 11 | 24 | 11, 35, 55 | 1.3, 2.4, 2.7 | 11, 28, 54 |
| 12 | 24 | 10, 38, 54 | 1.2, 2.3, 2.9 | 7.4, 30, 54 |
| 13 | 24 | 9.7, 42, 53 | 1.4, 2.2, 2.8 | 8.2, 33, 53 |
| 14 | 24 | 11, 39, 53 | 1.3, 2.3, 2.4 | 10, 33, 53 |
| 15 | 24 | 11, 41, 54 | 0.9, 2.3, 3.5 | 10, 38, 54 |
| 16 | 24 | 11, 41, 55 | 1.2, 2.5, 3.4 | 9.7, 36, 54 |

**Run 3, out and back, fast** (313 drives: each stops 2.6 cm beyond its 83 cm in the middle, 9 in 10 within 14.3, the worst 38.8; 290 of 323 half and full turns arrived, 9.0 s in the middle, one in ten 20 s; 46 drives cut by spent wheels):

| After lap | Runs still going, of 24 | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|---|
| 1 | 24 | 11, 33, 88 | 0.9, 2.3, 2.5 | 4.0, 10, 11 |
| 2 | 23 | 16, 33, 122 | 1.4, 2.5, 2.8 | 3.0, 13, 14 |
| 3 | 23 | 16, 74, 107 | 1.6, 3.2, 3.2 | 4.0, 12, 21 |
| 4 | 22 | 12, 86, 175 | 1.7, 3.8, 4.7 | 4.6, 8.1, 12 |
| 5 | 20 | 41, 120, 154 | 1.6, 5.8, 7.3 | 5.3, 16, 28 |
| 6 | 19 | 24, 119, 139 | 1.1, 6.0, 7.1 | 4.4, 12, 23 |
| 7 | 19 | 31, 154, 180 | 2.2, 5.4, 7.2 | 3.6, 20, 22 |
| 8 | 17 | 24, 157, 190 | 1.2, 7.1, 7.1 | 4.5, 12, 13 |

**Run 4, half and full turns** (165 of 169 half and full turns arrived, 5.9 s in the middle, one in ten 13 s; 1 drives cut by spent wheels):

| After turn | Runs still going, of 24 | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|---|
| 1 | 24 | 5.8, 17, 22 | 1.1, 2.5, 3.1 | 2.5, 9.8, 16 |
| 2 | 24 | 5.2, 15, 26 | 1.3, 2.7, 3.0 | 2.1, 12, 24 |
| 3 | 24 | 8.7, 29, 32 | 0.9, 3.6, 5.2 | 3.9, 11, 24 |
| 4 | 24 | 14, 43, 56 | 1.1, 1.9, 3.0 | 3.2, 16, 37 |
| 5 | 24 | 17, 62, 64 | 1.2, 3.8, 4.2 | 4.2, 20, 53 |
| 6 | 24 | 20, 63, 95 | 0.9, 3.4, 3.8 | 4.7, 21, 53 |
| 7 | 22 | 28, 96, 124 | 1.1, 3.8, 4.5 | 12, 33, 49 |
| 8 | 21 | 30, 111, 120 | 0.9, 2.4, 4.0 | 11, 30, 52 |

**Run 5, the wall** (29 drives cut by spent wheels):

| Back at the tape after wall | Runs still going, of 24 | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|---|
| 1 | 23 | 1.1, 2.4, 2.8 | 0.8, 2.1, 4.0 | 0.4, 1.0, 1.1 |
| 2 | 23 | 1.3, 3.1, 22 | 1.3, 2.5, 5.0 | 0.7, 1.4, 4.5 |
| 3 | 23 | 1.1, 3.1, 3.3 | 1.1, 3.5, 4.7 | 0.7, 1.8, 3.0 |
| 4 | 23 | 1.6, 3.1, 4.1 | 2.0, 4.4, 7.6 | 1.1, 2.3, 4.1 |

**With the gyro's scale 1.5 % off** ([the figures](figures/flight-4-by-lap-gyro.json)): whole 15, 24, 13, 18, 22 of 24 in the five runs; quarter turns in run 2: 152 of 360 clean.

**What the day will show about the model**, each one a figure it can be wrong in:

1. **What a turn leaves.** `python firmware/scripts/restless.py <the day's recordings>`: in the calm half seconds after turns the believed roll is
   **+1.4 % of the turn** and the reaction wheels are apart by +65 % of it (simulated with 2.7.0; flown before: +3.2, +0.6 and +1.7 % on the three
   days). Near nothing would mean the misfit is not the sensor's but something of those days.
2. **Runs 1, 3 and 4 break off more often than runs 2 and 5**, by the drive wheel's speed stop (reason 5) or a fall (reason 1), after the robot has
   left the middle line. Five whole runs and no wall touched would mean the better model is too hard on 2.7.0.
3. **Run 2: one quarter turn in two is clean** (F11's model said 7 in 10), and the robot leaves its place by about 5 cm in the middle, up to half
   a metre in one run in ten.
4. **If runs break off as foretold**, the candidate 2.8.0 is the answer that is ready: it knows the misfit and learns the rest, and on the same
   simulated robots it keeps 118 of 120 runs whole. It was not chosen for this flight by the owner's rule (its stand is not clearly calmer on
   robots it never saw; [F12's log, part 6](F12-LOG.md#6-the-decision)). Its file is made from commit `1dab46e`: 115,664 bytes, SHA-256
   `aeaafd0889298394cfcdd42a1088e446495174f7eed7bdaa1ab267d463a45256`. **Writing it needs the owner's word and a plan that names it; this plan
   names 2.7.0.**

**What the model still cannot foretell**: the jolt (about 210 °/s² foretold in a turn, 388 and 512 flown: not explained by the misfit); the first
seconds after the hands (the hands are not in the model); the drive wheel's rocking in a stand (1.3 counts a tick simulated, 2.1 flown). **Not
proven at all**: where a drive by distance stops on the real floor; that the line's steering holds a line there; the answer to a touch from the
side (in the model it saves no run).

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

> Read .claude/CLAUDE.md, docs/development/LEDGER.md and the private ledger, then docs/firmware/FLIGHT-4.md, F11-LOG.md (parts 5 and 8 to 10), F12-LOG.md (parts 1 and 6) and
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
>    every start, **each lap against the plan's tables**, the turns by the wheels' room, his five words, what the notes say of touches, **and `restless.py` on the day's recordings: what a turn leaves, against the plan's +1.4 %**), update both
>    ledgers, commit as ED, push with `.\scripts\push.ps1`.
