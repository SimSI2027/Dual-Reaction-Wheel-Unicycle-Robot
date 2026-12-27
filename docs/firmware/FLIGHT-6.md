# Flight 6: open firmware 2.9.3: the gyro measured at a wall, drives that set out at once, turns that end exact

**Not flown yet.** One page, **at most 25 minutes of the owner**: one sentence, two minutes at a wall, one click, four runs that go on by
themselves, two minutes at the wall again. No video, no tape, no questions between runs. Made in session F17 ([log](F17-LOG.md)). A bench
session leads it (start prompt at the end). **The app's part is not built yet**: the calibration by voice, the frame for the scale and the run
of eighth turns ([APP-CHANGES](APP-CHANGES.md), row 21; the ledger's "OPUS NEXT").

One sentence approves the day, the write of 2.9.3, the calibration and every run below, typed once to the session and once in the app:

> I approve the flight day for <date>

**2.9.3**: 119,808 bytes, SHA-256 `30ddc1e783b81c151347fc6d79431fa9767d7aaff778d61a96650fe34a9e90fb` (the ledger has the sum that counts on
the day). The way back is 2.9.2, which is on the robot.

## Why fly: four things that simulation cannot give

1. **The gyro's scale.** Nobody knows it. Its maker allows 3 %; F11 guessed 1.5 %. The robot's heading is this gyro's alone, so every degree
   of every flight so far is in its units. Two minutes at a wall measure it, and say at once how far flight 5's laps ran askew.
2. **The line.** The owner saw the robot leave its line by some degrees; the data cannot show it. In the model it is the scale together
   with laps that all turn the same way round, and 2.9.3 cures it with or without a calibration. Only his eye, and a gyro that is
   calibrated, can say whether that was it.
3. **The wait before a drive.** Flight 5 waited 91 s, 5 to 12 s at a time, up to 11° off its course. 2.9.3 lets the wheels down inside the
   half turn and sets out at once. Simulated: one drive in five still waits more than a second.
4. **The swing after a start and while it creeps** (9 times a second; flight 5's long catches and its shake). The model does not have it;
   2.9.3's rule against it was made from the black boxes alone.

## At the wall: the calibration (two minutes, before the runs and after them)

Motors off, the robot not armed, the fast data on. The app leads by voice and sends nothing until the end.

1. He holds the robot upright with **one side flat against a wall**. The app says "start".
2. He turns it **three full turns to the left**, on the spot, in his hands, and sets the same side flat against the wall again. The app
   says "and to the right" once it stands still.
3. **Three full turns to the right**, flat against the wall again. The app says what it found ("the gyro reads 1.4 per cent too little"),
   sends the one frame and reads it back in the next run's note 13.

A turn count that is not three, or a robot held more than 10° from upright, and the app asks for that half again. **After the fourth run the
same once more**: the two results must agree within 0.2 %, or the calibration is not good enough to fly by.

## The four runs

Each begins as on flight 5 (raised by hand, one release) and ends with "come home" and five seconds of standing. Three are flown runs, so
that they can be compared; the eighth turns are new and made of turns by 45° only.

| # | Run | On its wheels | What it tells | Flight 5 (2.9.2) |
|---|---|---|---|---|
| 1 | **Turns the same way** (eight quarter turns left, eight right) | 90 s | quarter turns clean and within 1°; what the wheels hold as each turn begins; does it face its start again after every fourth | 21 of 32 clean; the wheels began at 21, 39, 80, 116, 143, 138, 129, 164 of A + B |
| 2 | **Out and back**, six laps of 83 cm | about 200 s | the wait before each drive; whether the legs lie on one line; half turns within 1° | 91 s of waiting, 5 to 12 s each; about 260 s |
| 3 | **Eighth turns** (eight to the left, eight to the right) | 65 s | small turns exact, in one movement | not flown |
| 4 | **Half and full turns** (flight 4's run 4: left, right, a full turn left, a full turn right, twice) | 85 s | half and full turns within 1°; a full turn in how many movements | flight 4: 8 and 0 of 12 half turns done in 3 s |

About 7.3 minutes on its wheels (438 s simulated); with the write, two calibrations, four starts and the black boxes, under 25 minutes.
**50 readings a second**, after the minute's test of the link, as on flight 5. **No lost link on purpose and no wall** in this flight.

## What he will see differently

- **It sets out at once.** After a half turn the drive begins within a second, facing its course, where it stood for 5 to 12 s.
- **A half turn takes longer**: about 5 s where it took 3. The wheels come down inside it; they are heard slowing before the turn is over.
- **A turn goes a little beyond and comes back**: up to 8° beyond, then back onto its course in the same movement, and sometimes one small
  step after that. It no longer swings back first.
- **With the gyro calibrated a half turn may again go round the other way** (the way its wheels pay for), as on flight 5. If the first
  calibration is refused or not made, it turns as asked, left and right in turn, and the line holds all the same.
- **The laps come back on their line.** If they still drift to one side lap after lap, the scale was not the cause, and that is worth the flight.
- **Out of his hands** nothing is promised: the long roll after a hard start was located, not mended. If the body rattles for a second
  after he lets go, that is the swing; the new rule should make it shorter.

## What is foretold (2,560 simulated flights of each version on robots no choice was made on; [F17's log](F17-LOG.md), parts 8 and 9)

| | Flown, flight 5 (2.9.2) | 2.9.2, simulated | 2.9.3, simulated |
|---|---|---|---|
| A drive waits more than a second | most of them, 5 to 12 s | 50 in 100 (out and back: 66) | 18 in 100 (22) |
| Out and back, six laps | about 260 s | 231 s | 202 s |
| The last lap beside its line (in truth) | seen, not measured | 20.6 cm | 1.9 cm |
| A quarter turn within 1°; clean after one the same way | 21 of 32 clean | 33 in 100; 75 | 73 in 100; 77 |
| An eighth, a half, a full turn within 1° | not known | 61, 17, 5 in 100 | 82, 61, 57 in 100 |
| A half turn takes | 3 s | 3.3 s | 4.9 s |
| The catch | 11.8 cm | 3.9 cm | 3.9 cm |
| Runs that end in a fall | none of 5 | 2.7 in 100 | 2.5 in 100 |

"Within 1°" is by the truth, which the simulation has. On the robot it is the gyro's own heading, **and that counts once the gyro is
calibrated**: this is the first flight whose turns can be measured at all.

**The flight has made its point** if the two calibrations agree within 0.2 %; if at most 4 of run 2's 12 drives wait more than a second
(foretold: 2 or 3); and if at least 10 of run 1's 16 quarter turns end within 1° with less than 40 of A + B left in the wheels (foretold: 12). If the laps of run 2 still
leave their line to one side, the model's explanation is wrong, and the two calibrations say by how much.

## The start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Flight 6, bench mode. The app's part must be built first (the ledger's "OPUS NEXT", row 21 of docs/firmware/APP-CHANGES.md); if it is
> not, build it before you call the owner. Begin with the rehearsal on the screen: build the app (`.\scripts\build.ps1 -Test`) and rehearse
> the whole day twice in demo mode (`.\Start-BalanceControl.ps1 -Demo`, the Simulator page's "Open firmware 2.9.3"): the calibration, the
> four runs, the calibration; once clean and once with a calibration that is refused (two turns for three) and Space between runs. Then read
> .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/FLIGHT-6.md; `python firmware/scripts/quick_suite.py` passes; `python
> firmware/scripts/fill_and_build.py` gives 2.9.3 with the sum in the ledger; the write tool is set to that sum and tried on the simulated
> chip. Then, with the owner at the robot, he types "I approve the flight day for <date>" to you and in the app: that is the write of 2.9.3,
> the calibration at the wall and the four runs of FLIGHT-6.md. Write, read back, wait for "confirmed", plug out. The calibration; one click
> on "Fly the day"; after the fourth run the calibration again. Ask the owner nothing between runs; no video, no tape. Afterwards: the black
> boxes, the export, `python firmware/scripts/flight_report.py` (the table "flown, foretold"), the turns' errors from the fast data with the
> calibrated scale, the waits before each drive, `python docs/research/data-pack/scripts/shake.py` on every run, `python
> docs/research/data-pack/scripts/catch_apart.py` with the new starts, `python firmware/scripts/not_silk.py --write`, both calibrations'
> numbers and what they say of flight 5's laps, the log `docs/firmware/history/FLIGHT-6-LOG.md`, the ledger, commit, push with
> `.\scripts\push.ps1`. If a run ends early, it is not flown again.
