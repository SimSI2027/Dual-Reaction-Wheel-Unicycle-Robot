# Flight 6: open firmware 2.9.4: the gyro measured at a wall, drives that set out at once, half turns in one soft movement

**Flown on 2026-12-27: 13 starts, 9 whole runs, 2.9.4 on the robot. [The log](FLIGHT-6-LOG.md) says what was changed on the way** (the belt told 1.0 count from the third run on, no calibration, no part C, three runs of part D). One page, **at most 50 minutes of the owner** (his order of the evening, 2026-12-27; it was 25): [part A](#part-a-292-as-it-is-with-the-tension-wheel) with the firmware
that is on the robot, then part B, which is the flight as F18 planned it (the write, two minutes at a wall, four runs that go on by themselves, two minutes at the wall
again), then [part C](#part-c-294-told-how-much-slack-the-belt-has-left), one run more, then [part D](#part-d-as-long-as-the-battery-is-good), which goes on for as long as the battery is good (the owner, 22:00 that evening). No video, no tape, no questions between runs. Made in sessions F17 and F18 ([F17](F17-LOG.md), [F18](F18-LOG.md)). A bench
session leads it (start prompt at the end). **The app's part is built** (F18; [APP-CHANGES](../APP-CHANGES.md), row 21;
[decision 65](../../development/decisions.md)) and the day was rehearsed in tests and on the screen, not on the robot.

**New since the evening of 2026-12-27: the robot has a temporary tension wheel on the drive belt.** It turns freely, and by hand no lag is felt any more. The firmware does not
know it: it still closes a gap of 8.5 counts. This flight must show whether the wheel helps.

One sentence approves the day: part A, the write of 2.9.4, the calibrations, part B's four runs, part C's belt value and its run, and part D's runs and belt values. It is typed once to the session and once in the app
(typed there once, it holds until midnight):

> I approve the flight day for <date>

**2.9.4**: 119,600 bytes, SHA-256 `c452a39ddf86faf8f1e9c20a7aa0cb796ca7224b2470c7f715f9a0fa333e6e86` (the ledger has the sum that counts on
the day). The way back is 2.9.2, which is on the robot.

## Part A: 2.9.2 as it is, with the tension wheel

Before anything is written. **Flight 5's runs 3, 4 and 5 again, step for step**, so that the only new thing is the tension wheel: out and back (six laps), turns the same way, out and back
once more. "Fly the day" from "Flight 5: out and back" on flies these three by itself; the third only if the battery reads more than 23.8 V after the second. After the minute's test
of the link, at 50 readings a second. No calibration: 2.9.2 has none. About 9 minutes on its wheels, 14 in all. Then the owner changes the battery.

**What is measured**, beside the same three runs of flight 5: the seconds that shake, the swing at 9 to 17 Hz, the catch with the angle at letting go, the wheel's rocking while the robot stands, the
belt's slack, the drive's friction, half and quarter turns, the waits.

**The slack** comes from the black boxes, as `belt.py` measures it, by [`slack.py`](../../research/data-pack/scripts/slack.py): the counts from the motor turning round to the body being pushed. Flight 5's same
three runs give **5 counts** that way (the middle of 23 reversals; drawn again 5 to 6), the old recordings at 200 a second 7, and the firmware's 8.5 was fitted. So part A is held against 5, not
against 7. `belt.py`'s second look, the width that explains the body best, does not work on these boxes (it finds 1 count on flight 5's loose belt) and is not used.

## Part C: 2.9.4, told how much slack the belt has left

After part B, in the same connection, with its calibration: **"Flight 6: out and back" once more**, with the belt's slack on page 6 set to what part A measured. It says whether a firmware that knows
the tight belt drives better than one that closes a gap that is no longer there.

- **The value**: the middle of part A's reversals, rounded to half a count, at least 1. With fewer than 10 reversals, or a middle that moves by more than 4 counts when they are drawn again, it is 2.
- One frame of page 6, RAM only, read back, the robot lying; **set back to 85 (8.5 counts) afterwards**, also read back.
- One run by hand (the pattern's switch, "Arm…", the checklist once more), the fast data at 50 a second as in part B.
- **Left out** if the battery is under 23.8 V, or if part A shows more than 6 counts of slack.

## Part D: as long as the battery is good

Right after part C, 2.9.4 with its calibration, on the same battery (the owner's order, 2026-12-27, 22:00). Only patterns the app has, again and again in this order:

| # | Run | The belt's slack on page 6 |
|---|---|---|
| 1 | Turns the same way | told, as in part C |
| 2 | Out and back | built in (85) |
| 3 | Half and full turns | told |
| 4 | Out and back | told |
| 5 | Turns the same way | built in (85) |

- If part C was left out, all of them fly with 85. Page 6 in RAM only, set while the robot lies disarmed, read back before each run, and back to 85 at the end.
- **It stops** when the app no longer arms (23.1 V), when the owner presses Space and says so, or at 23:40, whichever comes first. A run that ends early is not flown again: the next one follows. After two
  falls in a row the session stops and tells the owner.
- **Few clicks**: "Fly the day" from flight 5's list where it has two or three of these runs in this order (the steps of "Flight 5: out and back" and "Flight 5: turns the same way, once more" are flight 6's), else one run by hand; each needs
  the checklist once. The belt's value is changed while the app fetches the black box. A run that flight 5's list would add out of this order is not flown: the session ends the flight before it.
- **The second calibration comes at the very end, after part D**, by the button "Calibrate the gyro at a wall": after part B's fourth run the session ends the app's flight before the app asks for the wall.
- No questions between runs. At the end one: what looked good, what looked bad?

## Part B: why fly 2.9.4: four things that simulation cannot give

1. **The gyro's scale.** Nobody knows it. Its maker allows 3 %; F11 guessed 1.5 %. The robot's heading is this gyro's alone, so every degree
   of every flight so far is in its units. Two minutes at a wall measure it, and say at once how far flight 5's laps ran askew.
2. **The line.** The owner saw the robot leave its line by some degrees; the data cannot show it. In the model it is the scale together
   with laps that all turn the same way round, and 2.9.4 cures it with or without a calibration. Only his eye, and a gyro that is
   calibrated, can say whether that was it.
3. **The wait before a drive.** Flight 5 waited 91 s, 5 to 12 s at a time, up to 11° off its course. 2.9.4 lets the wheels down inside the
   half turn as far as the drive needs, and sets out at once. Simulated: one drive in five still waits more than a second.
4. **The swing after a start and while it creeps** (9 times a second; flight 5's long catches and its shake). The model does not have it;
   The rule against it (from 2.9.3) was made from the black boxes alone.

## At the wall: the calibration (two minutes, before part B's runs and after them)

Motors off, the robot not armed, the fast data on. The app leads by voice and sends nothing until the end.

1. He holds the robot upright with **one side flat against a wall**. The app says "start".
2. He turns it **three full turns to the left**, on the spot, in his hands, and sets the same side flat against the wall again. The app
   says "and to the right" once it stands still.
3. **Three full turns to the right**, flat against the wall again. The app says what it found ("the gyro reads 1.4 per cent too little"),
   sends the one frame and reads it back in the next run's note 13.

A turn count that is not three, or a robot held more than 10° from upright, and the app asks for that half again. **At the end of the evening, after part D, the
same once more**: the two results must agree within 0.2 %, or the calibration is not good enough to fly by.

## The four runs

Each begins as on flight 5 (raised by hand, one release) and ends with "come home" and five seconds of standing. Three are flown runs, so
that they can be compared; the eighth turns are new and made of turns by 45° only.

| # | Run | On its wheels | What it tells | Flight 5 (2.9.2) |
|---|---|---|---|---|
| 1 | **Turns the same way** (eight quarter turns left, eight right) | 85 s | quarter turns clean and within 1°; what the wheels hold as each turn begins; does it face its start again after every fourth | 21 of 32 clean; the wheels began at 21, 39, 80, 116, 143, 138, 129, 164 of A + B |
| 2 | **Out and back**, six laps of 83 cm | about 205 s | the wait before each drive; whether the legs lie on one line; half turns within 1° | 20 of 25 drives waited over a second, up to 10 s; 232 and 203 s |
| 3 | **Eighth turns** (eight to the left, eight to the right) | 60 s | small turns exact, in one movement | not flown |
| 4 | **Half and full turns** (flight 4's run 4: left, right, a full turn left, a full turn right, twice) | 75 s | half and full turns within 1°; a full turn in how many movements | flight 4: 8 and 0 of 12 half turns done in 3 s |

About 7 minutes on its wheels (423 s simulated); with the write, two calibrations, four starts and the black boxes, under 25 minutes.
If a run ends early, the next one follows; it is not flown again.
**Nothing heavy runs on the PC while it rehearses or flies** (no suite, no build, no browser checks): in F18 five browsers froze the app's
window for more than 300 ms in a rehearsal, and its dead-man ended the run, as it must.
**50 readings a second**, after the minute's test of the link, as on flight 5. **No lost link on purpose and no wall** in this flight.

## What he will see differently

- **It sets out at once.** After a half turn the drive begins within a second, facing its course, where it stood for 5 to 12 s.
- **A half turn looks as on flight 5**: one soft movement of a little over 3 s, about 3° beyond its course and back. The wheels come down
  inside it; they are heard slowing before the turn is over.
- **A quarter turn goes up to 5° beyond and comes back**, in the same movement. **Only a full turn is several movements**, and it may end
  with one small step onto its course.
- **It may rattle a little more in the laps** than on flight 5, while it creeps (simulated: 0.7 % of the laps' seconds for 0.2).
- **With the gyro calibrated a half turn may again go round the other way** (the way its wheels pay for), as on flight 5. If the first
  calibration is refused or not made, it turns as asked, left and right in turn, and the line holds all the same.
- **The laps come back on their line.** If they still drift to one side lap after lap, the scale was not the cause, and that is worth the flight.
- **Out of his hands** nothing is promised: the long roll after a hard start was located, not mended. If the body rattles for a second
  after he lets go, that is the swing; the new rule should make it shorter.

## What is foretold

1,280 simulated flights of these four runs with each version, on robots no choice was made on (131000 on, ten classes of robots and days),
every gyro off by up to 3 %. 2.9.4 is told its gyro's scale to 0.1 %, as after a good calibration; 2.9.2 cannot be told
(`campaign17.py 2.9.2 now --robots 32 --first 131000 --gyro 3 --known 0.1 --patterns laps,turns,half,eighths`, all classes).

| | Flown, flight 5 (2.9.2) | 2.9.2, simulated | 2.9.4, simulated |
|---|---|---|---|
| A drive waits more than a second | 20 of 25 | 66 in 100 | 20 in 100 |
| Out and back, six laps | 232 and 203 s | 231 s | 205 s |
| The last lap beside its line (in truth) | seen, not measured | 20.6 cm | 2.3 cm |
| A quarter turn within 1° (in truth) | not known | 35 in 100 | 76 in 100 |
| An eighth, a half, a full turn within 1° (in truth) | not known | 61, 16, 5 in 100 | 78, 64, 64 in 100 |
| Quarter turns after one the same way, clean | 21 of 32 (all) | 75 in 100 | 86 in 100 |
| Half turns clean; one takes | 23 of 24 done in 3 s; 1.8 s | 53 in 100; 3.2 s | 80 in 100; 3.2 s |
| The catch | 11.8 cm | 3.9 cm | 3.9 cm |
| Runs that are whole | 5 of 5 | 96 in 100 (run 2: 92) | 95 in 100 (run 2: 89) |
| Runs that end in a fall | none of 5 | 0.5 in 100 | 0.2 in 100 |

**What is the calibration's and what the law's.** With the same exact gyro for both, 2.9.2 has 68, 52 and 46 in 100 quarter, half and full
turns within 1° and 2.9.4 has 68, 59 and 60 ([F18's proof](F18-LOG.md#3-the-proof-the-same-gyro-for-every-version-robots-no-choice-was-made-on)):
so most of "within 1°" above is the calibration. The short waits are the law's. The line needs either a calibration or half turns that go left
and right in turn.

"Within 1°" is by the truth, which the simulation has. On the robot it is the gyro's own heading, **and that counts once the gyro is
calibrated**: this is the first flight whose turns can be measured at all. `firmware/scripts/exact.py` measures them as the simulation does.

**The flight has made its point** if the two calibrations agree within 0.2 %; if at most 4 of run 2's 12 drives wait more than a second
(foretold: 2 or 3); and if at least 10 of run 1's 16 quarter turns end within 1° with less than 40 of A + B left in the wheels (foretold: 12). If the laps of run 2 still
leave their line to one side, the model's explanation is wrong, and the two calibrations say by how much.

## The start prompt (Opus, bench mode: `.\bench.ps1`, a new conversation)

> Flight 6, bench mode. The app's part is built (F18). Begin with the rehearsal on the screen: build the app (`.\scripts\build.ps1 -Test`)
> and let it fly the whole day by itself in demo mode, nobody at the keys: `BalanceControl.exe --screenshots <folder> --shot flight-light`,
> then `flightrough-light` (two turns for three at the wall, a fall, a lost link, a low battery); read each `...-words.txt` and look at
> the pictures. Then once by hand (`.\Start-BalanceControl.ps1 -Demo`, the Simulator page's "Open firmware 2.9.4") with Space between runs.
> In the real app the fast data and the open firmware's setting must be on: "Fly the day" refuses without them and says so. Then read
> .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/history/FLIGHT-6.md; `python firmware/scripts/quick_suite.py` passes; `python
> firmware/scripts/fill_and_build.py` gives 2.9.4 with the sum in the ledger; the write tool is set to that sum and tried on the simulated
> chip. Then, with the owner at the robot, he types "I approve the flight day for <date>" to you and in the app: that is the write of 2.9.4,
> the calibration at the wall and the four runs of FLIGHT-6.md. Write, read back, wait for "confirmed", plug out. One click on "Fly the day"
> does it all: the calibration, the four runs, the calibration again. Ask the owner nothing between runs; no video, no tape. Afterwards: the
> black boxes, the export, `python firmware/scripts/flight_report.py` (the table "flown, foretold"), which has the turns' errors, the waits
> before each drive and both calibrations' sums made again (`gyro.py`, `exact.py`), `python docs/research/data-pack/scripts/shake.py` on
> every run, `python docs/research/data-pack/scripts/catch_apart.py` with the new starts, the recordings named in `not_silk.py`'s and
> `web/build.py`'s lists and `python firmware/scripts/not_silk.py --write`, both calibrations' numbers and what they say of flight 5's laps,
> the log `docs/firmware/history/FLIGHT-6-LOG.md`, the ledger, commit, push with `.\scripts\push.ps1`. If a run ends early, it is not flown
> again.
