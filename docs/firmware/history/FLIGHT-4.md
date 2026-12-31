# Flight 4: open firmware 2.9.0: one thing a run, many times over

**Flown on 2026-12-26: 6 starts, 6 whole runs. [The log](FLIGHT-4-LOG.md) lays every lap beside the tables below.** One thing was not as this page has it: there is no tape
on the floor, and nobody asks the owner for one again.

One page, **about 30 minutes of the owner**: one sentence, one click, five runs that go on by themselves. The runs are the owner's
(2026-12-25): each tests one thing many times, first simple, then hard, so that the data has statistics. Made in session F11
([log](F11-LOG.md)) from [flight 3](FLIGHT-3-LOG.md) for 2.7.0; F12 foretold it again on a better model ([log](F12-LOG.md)).
**F13 chose 2.9.0 for it by the owner's rule** ([log](F13-LOG.md); what it does differently:
[CONTROL.md](../CONTROL.md#290-what-it-does-differently-f13)): on robots no choice was made on it keeps 149 runs of 160 whole where 2.7.0 keeps 123,
and 8 quarter turns in 10 are clean where 2.7.0 has 6. A bench session leads it (start prompt at the end of this page and in the
[ledger](../../development/LEDGER.md)); **it builds the app's part first and rehearses the whole day in the app's demo mode before it calls the
owner.** One sentence approves the day, the write of 2.9.0 and every run below, typed once to the session and once in the app:

> I approve the flight day for <date>

**The file**: `build/bench-day-6/open-firmware-2.9.0-whole-chip.bin`, made by `python firmware/scripts/fill_and_build.py`: 116,732 bytes, SHA-256
`15a4dc75a3ac52a4010382fe7a720332257f9f6c7ad2297becd9b7a1f556fb55` (commit `13b74c1`). The way back is 2.6.1, which is on the robot now (the ledger
has its sum). Before the day: `python firmware/scripts/quick_suite.py` passes.

**The floor**: the landing, 3.65 by 1.3 m, hard on all sides. No cushions. **One strip of tape on the middle line, 1.3 m from an end wall, pointing
at that wall**: 65 cm to each side, 2.35 m free behind. Every run begins there, the wheel on the tape, facing that wall. The tape is the starting
mark and nothing more: **no video, nothing measured.** At the end of each run the robot has come home and stands 5 s; the owner says one word,
**"on"** or **"off"** the tape, and the session writes it down. A full battery (the app arms from 23.1 V). **The stop is Space** on the wireless
keyboard: while the robot is armed or running, from any window. Between runs Space does not end the flight; Esc does. Enter does nothing on this day.

| # | Minutes | What | What the owner does |
|---|---|---|---|
| 1 | 8 | Lying, switched off, USB in. Write 2.9.0 as on flight 1; switch on, hands off 20 s ("confirmed"); switch off, **USB out**; switch on | the switch, the plug |
| 2 | 3 | Lying: Space twice, a few seconds apart ("stop sent"). In the app: the day's sentence, then **Fly the day**, and the arming checklist, once. **Then the robot lies for one more minute**: the app tests the link at 50 readings a second. Clean: the day is flown at 50; if not, at 25 | one sentence, one click, the checklist; hands off for a minute |
| 3 | 4.5 | Run 1, **out and back** (about 245 s): 6 laps. A lap: 83 cm forward by distance, stand 2 s, turn round, 83 cm back to the start, stand 2 s, turn round. Then **come home**, stand 5 s | stands it on the tape, lets go; "on" or "off" |
| 4 | 2 | Run 2, **turns the same way** (85 s): 8 quarter turns left, 8 right, on the spot; **come home**, stand 5 s | the same |
| 5 | 4 | Run 3, **out and back, fast** (about 215 s): the same laps at full speed, no pauses, **6 laps** (the owner, 2026-12-26; foretold with 8: compare the first six); **come home**, stand 5 s | the same |
| 6 | 2 | Run 4, **half and full turns** (85 s): half left, half right, full left, full right, and all four once more, one straight after the other; **come home**, stand 5 s | the same |
| 7 | 3.5 | Run 5, **the wall** (about 145 s): four times straight at the wall 1.3 m ahead, at a walk when it gets there; touch, let go, roll back; **come home** each time; stand 5 s | the same |
| 8 | 2 | With the battery above 23.8 V: **run 2 once more** (the owner, 2026-12-26: second turns are what we trust least) | the same |
| 9 | 1.5 | "The flight is flown." Switch off | the switch |

**Between runs there is nothing to do at the PC.** The app says "Whole. On or off the tape? Next: ...", fetches the black box once the robot lies still, arms by itself
and says "Stand it up". **A run that breaks off costs only its own test**: it is not flown again, the flight goes on with the next run. "Fly the
day" says why if it cannot start.

**The laws**: brisk turns (turning law 1) in every run; the dash (driving law 1) in runs 1 and 5, the run that holds its line at full speed
(driving law 2) in run 3. **The laps take turns**: lap 1 turns round to the left and back to the right, lap 2 to the right and back to the left,
and so on, so that a gyro whose scale is a little off adds up neither in the direction nor to one side.

## What he will see differently

- **Out of his hands it rolls less**: 2 to 3 cm to and fro where 2.6.1 rolled 7. The firmware no longer takes the angle the body passes while he
  raises it for its balance point. Sideways nothing changes: the reaction wheels are heard at about half their speed for a second.
- **After a turn it stands.** The firmware knows the sensor's misfit and learns the rest from its own first turns (within two): the reaction wheels
  no longer run apart after a turn, and the robot stays on its place within a centimetre.
- **A turn is brisker and ends softer**: the sweep is planned at what a sweep cost on flight 3, it stops over a third of a second, and it goes less
  often the wrong way first.
- **A turn leaves the wheels slower still** (the let-down after it is heard for up to 3 s), so that the next turn the same way finds room.
- **A drive stops by itself** after 83 cm: it slows with the way that is left and stands, about 2 cm beyond. **On the way it steers back onto its
  line**, not only to its heading.
- **Before a drive it may stand for up to 4 s** while the reaction wheels are heard to slow down. It is not stuck. No drive begins until it faces
  its course within 2°; a small sweep may come first.
- **Quarter turns the same way** (run 2): 8 in 10 in one sweep within 1.2 to 2.5 s; one that must wind its wheels first goes 3 to 6° the wrong way
  before it sweeps. The model is still kinder to exactly these turns than flight 3 was.
- **A half turn takes about 4 s**; one in ten takes 10 to 17 s, because its wheels are wound the wrong way after the drive and it winds them
  first. Half and full turns take 1.5 to 1.8 sweeps each on average.
- **A drive cut short** by spent wheels: it stands, the wheels slow down, it goes on by itself, up to four times.
- **At the wall** (run 5) it arrives at a walk, touches, lets go, rolls back 15 cm, stands, then **comes home by itself**: turns, drives to the
  tape, turns to face the wall again. Nothing was changed there.
- **"Come home" stops at home**, and after a touch on the way it tries again, twice, instead of giving up.
- **A touch from the side** may be answered: it lets go, rolls back or turns back a little, and goes on. This is unproven (see below).

## What is predicted, lap by lap (F13)

24 simulated robots play each run with 2.9.0's own C code on the landing rebuilt (`room.py`, room "flight4"), **set down up to 10 cm off the tape
and up to 10° crooked**. The model is F12's (every robot's sensor has the misfit of flights 1 to 3, at 0.35 to 1.5 times flight 3's size) and, new
in F13 ([its log](F13-LOG.md)): **hands like his** (the robot lies 20° back, is tipped up at 25 °/s, is started while it still comes up and let go
2° to one side; [the finding](../../research/data-pack/results/hands.md)) and **a tyre that holds less while it slides in a sweep**, as flight 3's
sweeps cost ([the finding](../../research/data-pack/results/sweep-cost.md)). **2.9.0 keeps 116 of 120 runs whole; 2.7.0, on the same robots with the
same hands, 92.** Three of 2.9.0's four are starts that did not hold: the model's hands let go more than 4° to one side in one start of thirty, and
its catch costs a tenth more wheel than the flown ones; none of his 15 starts with 2.4.0 and later failed.

Each figure is **the middle, then 9 runs in 10, then the worst** of the runs still going. Distances and directions are the simulation's truth,
measured from where the hands let go. `python firmware/scripts/flight4.py` prints the tables; [the figures](../figures/flight-4-by-lap.json),
[2.7.0's on the same model](../figures/flight-4-by-lap-2.7.0.json), and what F12 foretold for [2.7.0](../figures/flight-4-by-lap-2.7.0-f12.json) and
[2.8.0](../figures/flight-4-by-lap-2.8.0.json) on its model.

| Run | Whole, 2.9.0 | Ended by | 2.7.0 on the same robots | Seconds | Walls touched in 24 runs | Furthest from the middle line, cm | "Home" at the end, cm from the start |
|---|---|---|---|---|---|---|---|
| 1 out and back | **24 of 24** | - | 13 of 24 | 243 | 4 (2.7.0: 12) | 10, 21, 22 | 2.4, 4.0, 6.5 |
| 2 turns the same way | **23 of 24** | 1 by a start that did not hold | 23 of 24 | 83 | 0 (2.7.0: 1) | 7.0, 15, 30 | 2.3, 3.2, 6.4 |
| 3 out and back, fast | **22 of 24** | 1 by a start that did not hold; 1 by a fall | 13 of 24 | 283 | 14 (2.7.0: 62) | 12, 26, 36 | 2.9, 5.0, 15 |
| 4 half and full turns | **23 of 24** | 1 by a start that did not hold | 21 of 24 | 83 | 0 (2.7.0: 18) | 7.4, 11, 15 | 1.3, 2.9, 3.6 |
| 5 the wall | **24 of 24** | - | 22 of 24 | 144 | 130 (2.7.0: 117) | 11, 20, 32 | 2.2, 4.3, 216 |

**Run 1, out and back** (278 drives: each stops 1.6 cm beyond its way in the middle, 9 in 10 within 3.7, the worst 15.2; 259 of 264 half and full turns arrived, 4.3 s in the middle, one in ten 17 s; 14 drives cut by spent wheels):

| After lap | Runs still going, of 24 | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|---|
| 1 | 24 | 2.7, 8.9, 13 | 0.9, 2.2, 3.9 | 1.1, 4.2, 7.3 |
| 2 | 24 | 2.4, 8.3, 43 | 0.8, 2.6, 4.2 | 0.5, 2.7, 8.3 |
| 3 | 24 | 3.0, 7.5, 91 | 1.6, 3.8, 6.0 | 0.9, 3.5, 5.6 |
| 4 | 24 | 2.7, 10, 46 | 2.2, 6.3, 8.2 | 1.5, 3.5, 9.0 |
| 5 | 24 | 2.8, 41, 91 | 2.0, 4.6, 9.6 | 1.4, 4.6, 5.9 |
| 6 | 24 | 3.7, 15, 52 | 3.1, 7.8, 13 | 2.0, 6.3, 11 |

**Run 2, turns the same way** (quarter turns: **273 of 345 clean, 79 %**; 1.2 s in the middle, 9 in 10 within 2.52; the wrong way first 0.33°, 9 in 10 under 4.35; 0 drives cut by spent wheels):

| After turn | Runs still going, of 24 | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|---|
| 1 | 23 | 1.6, 5.3, 11 | 1.3, 1.8, 3.0 | 0.9, 3.0, 6.7 |
| 2 | 23 | 1.8, 7.5, 14 | 1.2, 2.2, 3.2 | 1.0, 4.5, 11 |
| 3 | 23 | 2.3, 9.2, 15 | 1.0, 3.1, 3.5 | 1.5, 6.7, 14 |
| 4 | 23 | 2.7, 6.8, 9.8 | 1.8, 2.4, 3.1 | 1.9, 4.1, 9.3 |
| 5 | 23 | 3.0, 7.1, 8.6 | 1.4, 2.3, 2.5 | 2.3, 4.9, 7.3 |
| 6 | 23 | 2.8, 7.6, 14 | 1.1, 2.9, 3.1 | 1.4, 3.3, 11 |
| 7 | 23 | 3.3, 7.8, 15 | 1.2, 2.4, 4.1 | 1.9, 3.4, 15 |
| 8 | 23 | 2.9, 6.4, 9.3 | 1.3, 2.9, 4.0 | 2.1, 3.3, 9.3 |
| 9 | 23 | 2.9, 8.8, 23 | 1.1, 2.9, 4.0 | 1.7, 3.5, 22 |
| 10 | 23 | 3.1, 8.7, 25 | 1.0, 2.1, 4.0 | 1.7, 5.0, 23 |
| 11 | 23 | 3.4, 9.6, 27 | 0.9, 1.9, 4.3 | 1.9, 6.4, 25 |
| 12 | 23 | 3.4, 8.4, 27 | 1.0, 3.4, 4.9 | 2.0, 5.7, 26 |
| 13 | 23 | 3.4, 8.7, 28 | 1.3, 2.9, 4.5 | 2.4, 5.7, 26 |
| 14 | 23 | 3.7, 9.0, 28 | 0.9, 2.3, 5.1 | 2.3, 6.8, 26 |
| 15 | 23 | 3.8, 9.9, 29 | 1.4, 3.5, 4.6 | 2.3, 7.4, 27 |
| 16 | 23 | 3.8, 8.6, 27 | 1.1, 3.4, 4.7 | 2.3, 7.2, 26 |

**Run 3, out and back, fast** (344 drives: each stops 1.6 cm beyond its way in the middle, 9 in 10 within 3.9, the worst 7.3; 321 of 340 half and full turns arrived, 4.0 s in the middle, one in ten 17 s; 25 drives cut by spent wheels):

| After lap | Runs still going, of 24 | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|---|
| 1 | 23 | 3.0, 16, 110 | 1.4, 2.5, 2.6 | 1.0, 3.1, 8.5 |
| 2 | 23 | 3.5, 15, 104 | 1.1, 4.3, 5.3 | 1.6, 5.5, 12 |
| 3 | 23 | 4.0, 39, 154 | 1.2, 3.4, 7.5 | 1.0, 3.6, 7.8 |
| 4 | 23 | 3.9, 47, 185 | 1.9, 4.7, 9.8 | 1.4, 2.8, 9.1 |
| 5 | 23 | 4.0, 51, 228 | 2.4, 5.2, 10 | 1.3, 3.9, 4.9 |
| 6 | 22 | 4.4, 35, 83 | 2.2, 5.8, 13 | 1.8, 4.4, 11 |
| 7 | 22 | 5.5, 34, 100 | 2.2, 7.8, 15 | 1.6, 6.5, 9.3 |
| 8 | 22 | 4.6, 43, 88 | 3.2, 9.6, 15 | 2.8, 5.6, 17 |

**Run 4, half and full turns** (161 of 161 half and full turns arrived, 3.9 s in the middle, one in ten 9 s; 0 drives cut by spent wheels):

| After turn | Runs still going, of 24 | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|---|
| 1 | 23 | 1.6, 4.7, 11 | 1.5, 2.5, 3.5 | 1.1, 1.9, 4.3 |
| 2 | 23 | 2.1, 6.8, 24 | 1.1, 2.2, 2.7 | 1.5, 4.5, 7.1 |
| 3 | 23 | 2.8, 8.5, 33 | 1.1, 2.4, 3.9 | 1.5, 4.5, 11 |
| 4 | 23 | 4.5, 9.8, 32 | 1.5, 2.4, 3.1 | 1.4, 3.7, 11 |
| 5 | 23 | 4.5, 17, 30 | 1.5, 2.5, 3.2 | 1.6, 4.1, 11 |
| 6 | 23 | 5.9, 10, 31 | 1.4, 2.7, 3.4 | 1.6, 5.6, 10 |
| 7 | 23 | 5.8, 12, 20 | 1.5, 3.4, 4.7 | 1.4, 5.2, 7.8 |
| 8 | 23 | 5.7, 11, 23 | 1.7, 3.3, 5.3 | 0.9, 7.0, 11 |

**Run 5, the wall** (26 drives cut by spent wheels):

| Back at the tape after wall | Runs still going, of 24 | From its start, cm | Off its direction, ° | From its line, cm |
|---|---|---|---|---|
| 1 | 24 | 1.8, 3.5, 81 | 0.7, 2.2, 3.0 | 0.4, 1.3, 2.1 |
| 2 | 24 | 2.1, 3.3, 142 | 0.8, 2.7, 4.0 | 0.9, 2.0, 2.9 |
| 3 | 24 | 2.1, 3.2, 165 | 1.7, 3.1, 5.0 | 0.8, 2.6, 3.8 |
| 4 | 24 | 2.2, 4.8, 218 | 1.5, 4.0, 5.0 | 1.1, 3.3, 4.2 |

**With the gyro's scale 1.5 % off** ([the figures](../figures/flight-4-by-lap-gyro.json)): whole 22, 23, 21, 23, 23 of 24 in the five runs; quarter turns in run 2: 269 of 345 clean.

**What the day will show about the model**, each one a figure it can be wrong in:

1. **What a turn leaves.** `python firmware/scripts/restless.py <the day's recordings>`: in the calm half seconds after turns the believed roll is
   **near nothing** (0.04° after a quarter turn in the model; 2.7.0 left +1.4 % of the turn, flights 1 to 3 flew +3.2, +0.6 and +1.7 %). A percent
   or more would mean the learning does not work on the real sensor. Note 11 says what the filter learnt, 2 s after each start.
2. **All five runs are whole**, and no wall is touched in runs 2 and 4. A run that ends by the drive wheel's speed stop (reason 5) or a fall
   (reason 1) after the robot has left the middle line would mean the model is too kind to 2.9.0.
3. **Run 2: eight quarter turns in ten are clean.** Flight 3 (2.6.1) flew 4 in 10, and 1 of 13 of the second ones the same way.
4. **Out of the hands** (`restless.py --beginning`): the drive wheel goes 300 to 400 counts to and fro in the first 3 s (flight 3: 1032), each
   reaction wheel reaches about 45 as before.
5. **A brisk quarter sweep costs 77 of A + B** (`sweep_cost.py`), as on flight 3; the law now plans with that.
6. **The start's shake** (`jolt_by_frequency.py`): the pitch at 12.5 Hz in the first seconds was 0.26° on flight 3 (2.6.1) and 0.05° on flight 2
   (2.4.0). The model does not have it at that size, so this one is a question, not a forecast.

**What the model still cannot foretell**: the second turn the same way (2.6.1: 43 % clean in the model, 1 of 13 flown); the start's shake; what
his hands do in the first second (the model's are gone once a wheel turns); the drive wheel's rocking in a stand (1.3 counts a tick simulated, 2.1
flown). **Not proven at all**: that the filter learns the misfit on the real sensor as it does on the flights' data replayed; where a drive by
distance stops on the real floor; that the line's steering holds a line there; the answer to a touch from the side (in the model it saves no run).

**After the day** `python firmware/scripts/flight4.py --flown <the day's recordings>` prints every leg as the robot itself counted it (the drive's
length and its distance beside its line from note 9, home from note 8, walls and touches from notes 2 and 10), and `flight_report.py` the turns by
the wheels' room. **What only the owner's word can say**: on or off the tape; the robot's own place and direction are its count, not the truth.

## What the app needs first

**Built on 2026-12-26** ([decision 62](../../development/decisions.md)), with three things the owner added that day: 50 readings a second after a link test, lost data that ends no run, and run 2 once more; the rule is in `.claude/CLAUDE.md`, "Open firmware 2.7.0". 2.9.0 has
2.7.0's frames and no new one; it reads as "2.7.0 or later".

1. **The frame `79 78 65 hi lo`** (drive by distance; [PR-25](../../firmware-spec/02-protocol.md)): signed quarter turns of the drive wheel, 1 to 40
   either way; flight 4 sends `79 78 65 00 10` (16: 83 cm) and `79 78 65 00 20` (32: 1.66 m, the wall run). Only as a step of a flight pattern, in a
   supervised run, the stick released, after a 2.7.0 was read in the same connection. The step is over when flag 16384 has been seen and is off
   again; if it is never seen, the frame is asked again after 1 s, five times at most.
2. **Turns by ±180° and ±360°** in a flight pattern (command `10`, as the ±15, 45 and 90° it has).
3. **Flight 4's five patterns**, as `motion.FLIGHT4` has them (each begins with 6 s of standing and the laws, and no turn or drive is asked while it rolls):
   - *out and back*: laws (1, 1); 6 laps of [drive 16; stand 2 s; turn; drive 16; stand 2 s; turn back]; odd laps turn +180° then −180°, even laps −180° then +180°; come home; stand 5 s.
   - *turns the same way*: laws (1, 1); 8 turns of +90°, 8 of −90°; come home; stand 5 s.
   - *out and back, fast*: laws (1, 2); 6 such laps without the stands (`motion.FLIGHT4` has 8: the forecast's first six are the ones to compare); come home; stand 5 s.
   - *half and full turns*: laws (1, 1); +180, −180, +360, −360, and the four once more; come home; stand 5 s.
   - *the wall*: laws (1, 1); 4 times [drive 32; stand 1 s; come home; stand 2 s]; stand 3 s.
4. **Notes 9 (gone) and 10 (held)** recorded with the fast data and shown in words; flag 16384 means "home or a drive by distance".
5. **A run that breaks off is not flown again** on this day; the flight goes on.
6. **No video**: nothing in the app, the checklist or the conductor's words asks for one. At the end of each run the session asks for the one
   word and logs it.
7. **The simulator** knows command `65`, the two notes and turns of 180° and 360°, so that the day can be rehearsed in demo mode.
8. **Note 11** (2.8.0 on; [the notes' table](../../firmware-spec/02-protocol.md)) recorded with the fast data and shown in words: what the filter has learnt of the
   sensor's misfit, in hundredths of a per cent of a turn. Nothing in the app decides by it.

## Start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md and the private ledger, then docs/firmware/history/FLIGHT-4.md, F11-LOG.md (parts 5 and 8 to 10), F13-LOG.md and
> row 16 of APP-CHANGES.md. You lead flight 4 with open firmware 2.9.0. Model: Opus. No forks, subagents or parallel workers. You never change firmware/.
> 1. **The app first**: build what FLIGHT-4.md lists under "What the app needs first" (the frame `79 78 65 hi lo` in `SafetyController`'s whitelist
>    exactly as CLAUDE.md bounds it, turns of ±180° and ±360° in a flight pattern, the five patterns as `motion.FLIGHT4` has them, notes 9 and 10,
>    no second try of a run that broke off, no video anywhere, the simulator's part, note 11 in words), with tests; `SourceGuardTests` and `SafetyWiringTests` stay green.
> 2. **Before you call the owner**: `python firmware/scripts/quick_suite.py` passes; build with `python firmware/scripts/fill_and_build.py` and read
>    out the sum: it must be the ledger's (2.9.0). Then **rehearse the whole day in the app's demo mode** (`.\Start-BalanceControl.ps1 -Demo`): the
>    day's sentence, "Fly the day", five runs that go on by themselves, each ending with "come home" and 5 s of standing; once more with a run that
>    breaks off (the flight goes on, the run is not flown again) and with a lost link; Space between two runs (the flight stays) and in a run (it
>    ends); Enter (nothing). Mend what sticks, run the app's tests, and only then call him. Tell him in five lines what he will see differently.
> 3. **With the owner**, after his sentence "I approve the flight day for <date>": the write of 2.9.0 as on flight 1 (set his write tool to the sum,
>    try it on the simulated chip, lock it again afterwards), then the plan's steps 2 to 8. The tape: on the middle line, 1.3 m from an end wall,
>    pointing at it. Nobody types to you during a run: Space is the stop. **No video; do not ask for one.** At the end of each run ask one thing:
>    "on or off the tape?", and log his word with the run.
> 4. **Afterwards**: `flight_report.py` and `flight4.py --flown` on the day's recordings; write the log (docs/firmware/history/FLIGHT-4-LOG.md:
>    every start, **each lap against the plan's tables**, the turns by the wheels' room, his five words, what the notes say of touches, **and the plan's six figures: `restless.py` (what a turn leaves, against "near nothing"; `--beginning` for the catch), `sweep_cost.py`, `jolt_by_frequency.py`**), update both
>    ledgers, commit as ED, push with `.\scripts\push.ps1`.
