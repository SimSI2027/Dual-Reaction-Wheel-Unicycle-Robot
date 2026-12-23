# F4 log: cable-free runs, the loosened tests, the twist fitted again

Running log of session F4 (2026-12-21 and 22), newest entry last. Clean-room mode. No robot, no flashing, no release. The order, in short: (1) housekeeping:
the project's rules, the CoS decisions into `firmware/QUESTIONS.md`, Q59's rule built; (2) the tests that S25 loosened, each restored where the firmware can meet it;
(3) cable-free data: heading and a compact frame over Bluetooth, the app shows and records it and keeps the balance point; (4) the twist fitted again with cable and
robot apart, Q58, and 2.0.4 if it is a real gain; (5) BENCH-DAY-8. Decisions numbered CD-35 on (CD-34 was S25's last), questions from Q61.

Rule of the session (owner): minimal testing, proven with data and simulation. Runs are made without the USB cable from now on; the balance point is fixed.

## Step 1: housekeeping

- `.claude/CLAUDE.md`, on the owner's order: 2.0.3 is on the robot and stays (bench day 7); runs are made without the USB cable (USB only to write firmware, the plug changed only
  with the switch off); the balance point is a fixed property of the robot.
- `firmware/QUESTIONS.md`: the CoS decisions of bench day 7 are in. **Q56** answered (mostly the cable; the owner's decision to run without it). **Q58** decided for now (1 s drives
  until fixed; step 4 below). **Q59** decided (below). **Q60** decided: a known gap, the rule stays, turns are steps of 90°. **Q61**, new: the balance point is a fixed property of the robot.
- **Q59's rule built** (`docs/research/data-pack/scripts/refit.py`): one combined score = the geometric mean of the five errors after the fit, each as a
  share of what it was before, over **all held-out runs of the sessions in use taken together**. Below 1 − band "better", above 1 + band "worse",
  in between "the same". The votes run by run and the 3 % for each error by itself are gone. `refit.md` and `refit.json` carry the score.
- **The band is 7 %, measured.** The made-up robot of `test_refit.py` was recorded again and fitted again six times with other noise, with the
  wandering twist and without it (twelve fits, each from the model that the first fit left):

  | Same robot, six seeds | combined score | the old rule said |
  |---|---|---|
  | without the wander | 1.025, 0.960, 0.999, 1.009, 0.954, 0.961 | worse, better, same, same, worse, better |
  | with the wander | 0.963, 0.993, 0.980, 0.990, 0.980, 1.004 | same, worse, same, worse, same, worse |
  | another robot (the test's first fit) | 0.461 without, 0.520 with | better, better |

  Mean 0.985, standard deviation 0.022: 0.93 is 2.5 standard deviations below the mean, 1.07 nearly 4 above (a fit to a session describes that session's
  held-out runs a little better, so the mean is below 1). A real change of the robot is far outside. What the rule cannot see: a gain in one
  measure alone below about 30 % (the fifth root of it must pass 0.93). That is what the CoS decided, and step 4 reports the single measures beside the score.
- **`test_refit.py`**: the made-up robot has its wandering twist back (S25 had taken it out because the old verdict tripped on it; one of the loosened
  tests of step 2), and the second session must now come out as "the same", not merely "not better". Run: pass, 4 min 30 s. First fit "better", score 0.520;
  second fit "the same", score 0.963; every number found within its tolerance as before (roll balance 3.71 for 3.40, within 0.4).
- Checks run for this step: `firmware/scripts/test_refit.py` (pass). Nothing else in this step touches code that runs.

## Step 3: cable-free data

Done before step 2: the tune of step 4 decides which loosened tests can be restored, and the fast data is in every build from here on.

**What a run without the cable had**: the status line, 5 a second, whole wheel speeds, no heading, no motor command (`2026-12-21-d`). What the analysis takes from USB:
heading, both angles at 0.01°, the three wheels, the three commands, 200 a second.

**CD-35, the fast data** (specification PR-19 to PR-21, `firmware/core/fast_data.c`, from version 2.0.4):

- Frames of 13 bytes between the status lines, start byte with its top bit set (no byte of a status line has it), CRC-8 at the end. A data frame every 4 ticks
  (50 a second) or every 8 (25): roll and pitch at 0.01°, the heading at 0.01° modulo 163.84°, the three wheels as **means of the encoder counts since the frame before**
  (quarters; nothing of the way is lost between two frames, and finer than USB's whole numbers), the three commands as means. A state frame once a second and at
  every change of mode: tick, mode, reason, battery, the whole heading, the balance point in use, late sensor readings.
- **Asked for without a new frame**: command `60` (show page 5) a second time within 1 s while page 5 is shown steps off → 50 → 25 → off. It ends with key 8,
  command `61`, 3 s without a valid frame (SF-6's time) and every reset. **Why not a frame of its own**: the list of frames the app may send is the owner's
  ("adding a frame needs the owner's explicit approval"), and this session cannot ask. `60` is on the list since 2026-12-16. Question **Q62** asks whether a later
  version may have its own command.
- **The 1.x interface is untouched.** A single `60` does what it did. The status line keeps its form and rate and is always sent whole (a line that is due goes
  before any waiting frame). No app before F4 sends `60` twice within a second: it sends one per settings round (after four page turns, each read back) and one per
  turn if page 5 is not shown, and waits 2 s for the answer. If one did, it would see garbled lines, stop the run by its own rule, and its page turns after the run
  (key 8) would end the fast data.
- The tick makes the frames, the main loop sends them (at most four in one transfer); 12 may wait, then the newest is dropped and the next frame's count shows the gap.

**The rate reached, on the emulated chip** (`tests/target/test_target.py`, part `fast_data`; the linked program, both reaction wheels at −110, the drive wheel at −20,
both angles negative: the longest status lines a run can have, 50 bytes):

| Asked for | Frames a second | Bytes a second | Of 9600 baud | Lost in 10 s |
|---|---|---|---|---|
| 50 | 50.0 | 913 | 95 % | none |
| 25 | 25.0 | 588 | 61 % | none |

**50 a second is reached, with 5 % of the link to spare. That is the chip's side only**: whether the robot's Bluetooth module and the PC's Bluetooth stack carry
95 % load without loss cannot be simulated. Bench day 8 measures it lying down before the first run; the app steps down to 25 by itself (below). The baud rate stays
9600: the module's setting is not the firmware's to change (Q62).

**Does it carry what the analysis needs?** `firmware/scripts/test_fast_data.py` plays bench day 6's test pattern on six simulated robots with the fast data on and
reads the same run twice, from the USB frames and from the fast data, with the data pack's reader (`prep/fast_frames.py`):

| | USB, 200 a second | Fast data, 50 a second | 25 a second (robot 0) |
|---|---|---|---|
| frames missing | – | none of 6,235 to 7,986 a run | none of 3,289 |
| heading through 360° to 400° of turns | reference | within 0.000° | within 0.000° |
| wheel peak, six robots | 71, 62, 59, 60, 52, 55 | 71.0, 62.8, 60.0, 60.2, 51.8, 55.0 | 71.0 |
| rocking sideways, last 60 s | 0.058 to 0.314° | the same to 0.001° | the same |
| rocking front to back | 0.186 to 0.453° | the same to 0.001° | the same |

Also compared and within their tolerances: A + B per 10 s against the raw encoder counts (0.05), the commands' means, the way driven, the drive's top speed, each turn's
time (within one frame), mode, reason, balance point and battery of the state frames. The wheel peak differs by up to 1 because USB cuts to whole numbers and a frame
carries the mean of four ticks. **What the fast data does not carry: the three gyro rates.** The refit takes the turn rate from the gyro; from fast data it has to come from the heading's change
from frame to frame (0.01° in 20 ms: steps of 0.5 °/s, to be averaged). That reader is not built in this step; step 4 says what was done about it.

**Time and size** (`budget.py`, emulated chip): the firmware grows from 41,960 to 43,592 bytes, RAM from 4,304 to 4,556. A balancing tick with the fast data on and 32 bytes
of commands in every tick: see the checks below (limit 2.0 ms). The main loop locks the tick out for 519 instructions (14 µs; was 393).

**CD-36, the app** (ordinary work on `main`; nothing private was needed):

- **Decoder** (`UnicycleStatusDecoder`, `UnicycleFastData`): byte by byte; a frame may lie across two notifications of 20 bytes; the robot's tick and the whole heading
  are put together as the Python reader does (shared vectors in `protocol/test-vectors.json`, checked from both sides: the firmware's host tests make them, the app's
  tests read them). **A damaged frame is not a garbled status line** and does not count for the "garbled lines" stop; a status line that was hit itself still does.
  Without fast data a byte with its top bit set is line noise as before.
- **The rules stay on the status line.** Fast frames feed the heading on the Dashboard and the Telemetry page, the recording (`fd`, `fs`) and the counters. They never
  count as telemetry being alive.
- **Asking** (`SafetyController.FastData.cs`): only while armed, only for a firmware from 2.0.4 on whose version was read in this connection, only with the open
  firmware switch **and** the new experimental switch "Fast data without the cable" (off by default). One pair of `60`, 0.2 to 0.7 s apart; never a single `60`
  less than 1.5 s after another (the turn flow waits instead); at most five pairs per arming. More than 4 % of the frames missing or damaged in 4 s, or a garbled
  status line: down to 25, then off for the connection. Nothing of this stops, disarms or blocks a start.
- **Armed and not started the app was silent; with the switch on it now sends the released stick once a second**, or the firmware would end the fast data after 3 s.
  The released stick may be sent at any time (rules of the unicycle). No frame, limit or way to arm is added.
- **Recording and export**: every frame is a line; a run with fast data is exported at 50 rows a second in the data pack's columns (gyro empty, `t` by the robot's own
  ticks, `source` `fast`). The notifications stay in a sanitised export only where the checksum proves a frame.
- **The balance point is kept forever** (`BalancePointStore`: the 12 hours are gone; Q61).
- **The test pattern counts a turn only if the robot made it** (bench day 7, run 2): held back by the app's own gate → asked again within the step; refused by the
  robot → the run ends and does not count.
- The simulated robot of the demo has the fast data too (version 204).

**The data pack's tools**: `prep/import_session.py` takes runs of `source` `fast` (50 or 25 rows a second, steps by the robot's count, a lost frame leaves a gap of
whole rows, the index checked against the rows); `scripts/compare_firmware.py` reads them (speeds cut to whole numbers as USB has them; a USB run beside one is read
as the fast data would have carried it); `scripts/pattern_steps.py` takes them with their heading. `firmware/scripts/test_export_chain.py` sends a simulated run
through the reader, the app's export and the importer, whole and with four frames lost: the pack's rows are the simulation's frames.

**Not proven, and bench day 8's first measurement**: the real Bluetooth link at 95 % load; the app's display on the robot.

**Checks run for this step**, all by hand, one after the other, on this PC:

| Check | Result |
|---|---|
| `host_tests.py --sanitize` | all passed (the reader takes 583 of 583 frames, and the 9 shared with the app's tests; R8: 33 spoiled exports refused) |
| `tests/target/test_target.py` (emulated chip) | 123 checks, 0 failed; fast data 50.0 frames and 913 bytes a second (95 % of 9600 baud), 25.0 and 588 (61 %), none lost in 10 s, the status line whole |
| `test_rules.py`, `test_power.py --cuts 20`, `fuzz.py` | 25 faults, 20 cut updates, 3 fuzz jobs: 0 failed |
| `budget.py` | the longest tick, balancing with 32 bytes of commands and the fast data at 50 a second: 61,144 instructions, **1.70 ms of 2.0** (1.65 without the fast data); longest lock 519 instructions (14 µs); firmware 43,592 bytes, stack 1,292 |
| `delay_proof.py` (run again, the sources changed), `delay_budget.py --check`, `delay_proof.py --check` | no fall up to 10 ms; the proof is of these sources |
| `test_fill_and_build.py` | all passed (it failed first, as it must: the delay proof was of the sources before this step) |
| `test_bench_day.py --robots 1` | 0 failed |
| `test_fast_data.py --runs 6` | 6 patterns at 50 a second and one at 25: no frame missing, heading within 0.000° through 360 to 400° of turns, wheel peaks within 1 of USB's |
| `test_export_chain.py --must` | pass: 2.x, 1.x, and the run without the cable (whole, and with four frames lost) |
| `docs/research/data-pack/scripts/test_compare_firmware.py` | 9 of 9 |
| toolkit: `pytest -q`, `ruff check toolkit` | 619 passed; clean |
| app: `dotnet build`, `dotnet test` | 0 warnings; 1,139 of 1,139 (28 new) |

`BUDGET.md` is written anew by `budget.py`. Its row for reading the sensor counts 896 instructions fewer than S25's report although that code did not change; the
count includes the waits on the emulated bus. Not looked into further: every row is well inside the limit either way.

## Step 4: the twist with cable and robot apart, Q58, and which firmware

Done before step 2, because what step 2 can restore depends on the firmware that comes out of this one.

### The twist (Q56), judged as Q59 says

`docs/research/data-pack/scripts/twist.py`, result in `results/twist.md` (and `.json`).

- **With the cable** (bench day 6's three runs with 2.0.2, bench day 7's two with 2.0.3; 200 rows a second, heading recorded): the push about the vertical that each
  window of 2 s needs, with the tyre as `turning.py` adopted it, averaged over 10 s. Four runs give the numbers, `-e-01` is held out. Per run its mean is +9, +10, +41,
  -38 (and -10 in the one held out); **what the four share is +7 ± 10 deg/s2: no steady twist.** What is left is 45 deg/s2 large (sd), changes sign within a run and lasts
  about 18 s: in bench day 7's runs 0.76 to 0.84 of it is still there 10 s later, in bench day 6's 0.29 or less.
- **Without the cable** (bench day 7's `-d-00`, Bluetooth, five lines a second, no heading): both reaction wheels together within 1 of zero for the whole last minute,
  wheel peak 7 there. With the cable, `-e-01` had +9 to +36 in the same minute; `-e-00` had -12 to -69 for its first 110 s and came to rest near zero after that.
- **CD-37, the model**: the steady twist of +20 (spread 12) and the twist that wanders (5 deg/s2 standing, 15 more per count a tick of rolling) were the cable's. A bench
  robot without a cable has a steady twist of 0 (spread 10, a guess that covers the ± 10 above; one robot was measured) and no wander; with the cable it keeps the wander
  and gets the slow twist as pushes about the vertical, one a second (`test_pattern.py`: `bench_robot(number, cable)`, `cable_pushes`, `ROBOT_TWIST`, `CABLE`).
  `pattern_steps.py --cable` compares with those. **`monte_carlo.py`'s robots are left as they were** (twist -35 to +45, with the wander): the acceptance campaign stays
  as hard as a robot with a cable, and no limit of it moves.
- **Judged on the two runs no number came from** (`-e-01` with the cable, `-d-00` without), five things the twist shows itself in, each the real run against the middle
  of 40 simulated robots with this firmware, read at five lines a second:

  | | error of the model as it was | as it is now | share |
  |---|---|---|---|
  | Both wheels together, first stand | 8.0 | 7.2 | 0.90 |
  | Both wheels together, last minute | 7.5 | 3.6 | 0.49 |
  | Wheel peak, last 50 s | 20.4 | 9.7 | 0.48 |
  | Left turns, s | 7.0 | 6.0 | 0.86 |
  | Rocking sideways, last minute, deg | 0.07 | 0.07 | 0.98 |

  **Combined score 0.71: better** (the band is 0.93 to 1.07). No single measure got worse.
- How much of that is the wander: on 20 cable-free bench robots the last minute has both wheels together at 2.8 with the wander and 1.4 without (the run: 0.7), the wheel
  peak 14 and 9 (the run: 7).
- **A mistake of mine on the way, found and put right**: my first runs of these comparisons skipped the campaign's preparation (`delay_proof.prepare`: the drive with its
  belt, the robot as measured), so they were of other robots; 8 of 40 did not even make the pattern. `twist.py` prepares as `pattern_steps.py` does; all 40 make it,
  with and without the cable. No number in this log is from the wrong runs.
- **Not shown**: the twist without a cable while the wheel rolls or the robot turns (no heading without the cable until the fast data), and it is one run. Simulated
  turns take 9 s where that run's took 6 to 8: the floor grips the real robot less in a turn than the model says, or the model's turn is too careful.

**Simulated against the real runs, after the fit** (`results/pattern-bd7-no-cable.md`: the pattern's last 60 s, 40 cable-free robots, this firmware's law):

| | 1.0.0 on the robot | 2.0.3 on the robot, no cable (one run) | simulated, no cable: middle (5 to 95 %) | before the fit |
|---|---|---|---|---|
| Wheel peak | 29 | 11 | **14 (9 to 19)** | 20 (15 to 48) |
| Rocking sideways | 0.153° | 0.06° | **0.10° (0.07 to 0.23)** | 0.09° (0.06 to 0.19) |
| Rocking front to back | 0.275° | 0.17° | **0.17° (0.14 to 0.33)** | 0.17° (0.13 to 0.33) |

The simulated robot without a cable beats the real 1.0.0 on all three, as the one real run did, and the real run now lies inside the simulated range on two of three
(sideways it is calmer than 95 % of the simulated robots).

### Q58, drives of 2 s: the cause is found, the remedy is held back

`soak.py`, 200 robots, 20 minutes each, a drive of 2 s every minute (the campaign runs 48 for 10): **47 stopped** (37 by the drive wheel's rule, 5 by a reaction wheel's
speed, 5 by lean), 45 of them in the drive or within four seconds of it. One stress taken away at a time:

| The soak without | stopped of 200 |
|---|---|
| nothing taken away | 47 |
| the gyro's drift | 46 |
| the balance point's creep | 46 |
| the front-to-back push 4 s before the drive | 37 |
| **the drive motor answering 10 to 30 % more weakly as it warms** | **2** |

**The cause is the warm drive motor.** The law finds out when a reaction wheel's motor answers more weakly and makes up for it ([CONTROL.md](../CONTROL.md), "Weak motors": up to 1.6 times); for the drive
motor it has nothing of the kind. How it goes wrong, from the traces: the wheel is slow to get going, the speed and place the drive asks for run ahead of it, and both
ask the body to lean more; it leans 2° where 0.4° belongs to that speed, and the wheel then has to run to 25 or 30 counts a tick to catch that. Above 25 for half a
second the rule stops it; at 18 to 20 the tyre lets go about the vertical and the body spins.

What was tried on the law, each on the same 200 robots:

| Change | stopped | and |
|---|---|---|
| the speed asked for eases into its goal | 39 | |
| also: driving, the way lost is not made up for (the place leaks away in 1 s) | 30 to 32 | the usual drive now holds the 8 asked for (middle of 100 drives: 8.0, was 12 to 19 at 2 s) |
| also: a drive waits until the wheel has come to rest (it may still be on its way back from a push) | 27 | |
| also: the speed asked for never more than 2 counts ahead of the wheel | 23 | one drive in ten does not get going at all |
| the lean the drive may ask for bounded to 1° | 180 | the same terms brake it: without them it runs off |
| **every command to the drive motor 1.2 times as large** (nothing else changed) | **4** | 1.1 times: 16; 1.3: 9; 1.4: 29 |

So the law as it is sits at the weak edge of what it bears: it holds from about 0.8 to 1.25 times the motor it was made for, and a warm motor is 0.7 to 0.9.
**CD-38: none of this goes into 2.0.4.**

- 1.2 times is the middle of the robot's life, not of the band: a cold robot then sits at 1.2, a tenth from the upper edge. On 200 cold robots it passes
  (`monte_carlo.py`, the late sensor up to 10 ms, the test pattern), but a front-to-back push leans it further (95 %: 3.3°, was 2.4; worst 5.4°, was 3.9) and the
  worst turn error doubles (28°, was 13).
- The model's drive is not the robot's closely enough to decide a fifth of loop gain on it. In bench day 7's two runs with the cable the 1 s drives moved the wheel by
  20 to 30 counts in the end and 67 to 260 at most; eight simulated bench robots move 40 to 1,800 (middle 500). The real drive is at the slow end of the model's.
- A fixed factor is the wrong tool where the motor changes: the law should learn the drive motor's strength as it does the reaction wheels'. A first estimate, speed
  against command while the motor drives the wheel, **does not read true**: on simulated robots, whose strength is 1, it says 0.4 to 1.3 (belt, load, friction); on the
  real recordings 0.81 to 0.89. Not built.
- The proven thing is 2.0.3's law, three patterns of three, and bench day 8 is to tell whether it beats 1.0.0 without the cable. A drive loop changed by a fifth
  would be another firmware on trial in the same three runs.

**What Q58 needs from the robot** (not asked for on bench day 8; the CoS decision stands, drives of 1 s): one recorded drive of 2 s cold and one after ten minutes of
running, over the fast data. They show whether the real wheel runs past 8 at all, and how much weaker the warm drive answers. Until then: `SPEED_TOP` 8, drives of 1 s,
the soak red (5 of 48 stopped, 4 allowed).

### CD-39: 2.0.4 is built, and it is 2.0.3's control law

"If it gives a real gain, build 2.0.4; otherwise keep 2.0.3." The twist fit changes the model, not the firmware, and Q58's remedy is held back: **the control law gains
nothing and is not touched.** What 2.0.4 has is step 3's fast data, and that is the gain: without it a run without the cable has five lines a second and no heading
(bench day 7's run 1), and the three cable-free patterns of bench day 8 could not be judged on heading, turns or the twist. 2.0.3 stays the way back.

- **The motor commands of 2.0.4 are 2.0.3's, tick for tick**: the test pattern on 20 simulated robots, 647,818 ticks, 2.0.3's sources (commit `83d3873`) against these:
  the same three commands, wheel readings and motor switch in every tick. With the fast data switched on (10 robots, 319,357 ticks, 76,747 frames sent) the commands
  are the same as with it off.
- `FW_VERSION` 204. The app takes a 2.0.4 as it took 2.0.3 (its gains are 2.0.3's; a version it has no entry for reads as the newest known).

### CD-40: a wheel's way was lost in the fast data's rounding (found by the campaign, repaired)

The first campaign failed in `test_fast_data.py`: robot 0 at 25 frames a second, the way driven forward and back, 189 counts over USB, 202 from the fast data. The
frames were whole; the firmware rounded each frame's mean by itself. At 25 a second a code of the drive wheel is two counts, so a wheel that creeps one count a frame
was told as a whole code, or as nothing, frame after frame, and always the same way. Step 3's check passed because its simulated robots happened to creep less; the
bench robot without a cable (CD-37) creeps differently, and the error showed.

**Repaired in `fast_data.c`**: what a code cannot say stays in the sum for the next frame (`carried`). The codes of a stretch add up to the wheel's way to within half
a code, at both rates and for all three wheels. The specification says so (02-protocol, under the data frame's table), `test_fast.c` has a test that fails without
it (41 frames with one count each: 41 counts told as 82 before, within one count now), and `test_fast_data.py` passes at both rates. The frame's layout and every decoder stay as
they were. Both proofs of CD-39 were repeated after it, with the same result, and the whole campaign was run again from its start.

## Step 2: the tests S25 loosened

2.0.4's law is 2.0.3's, so each test is asked what 2.0.3's law can meet. Each was run with its former demand.

| Test | S25 made it | Its former demand, run now | F4 |
|---|---|---|---|
| **M6**, drive held 3 s | the wheel reaches 7 (was 10) on 8 plants of 9 | reaches 7 on **9 of 9**, forward and back. Reaches 10 on 8 of 9 forward and 5 of 9 back, and those by running past the 8 it holds | **Restored in part: 7 on all 9 plants.** 10 stays out: the firmware holds 8 (CD-33), and that stays until Q58 is settled (above) |
| **M2**, front-to-back push that leans it 3° | three seeds a plant, 1 of 27 may be lost (was one seed, none lost) | plant 0, seed 0, is lost at 930 °/s2 (stopped by the drive wheel's rule after 5.1 s): the former demand fails on the first plant | **Kept**, with S25's reason: the push that leans this stiffer law 3° is near what the drive motor can catch at all. 1 of 27 is lost today too |
| **Heading hold**, `heading_hold.py`, lost from | 75° (was 20°) | of 200 robots 101 end more than 20° off after five minutes of pushes, 14 more than 75°; the rare robots 59° and 45° | **Kept.** A push that sends the wheel off turns the body 25 to 45° at once on the model's floor. Those robots still carry the cable's twist; what a rolling robot does without a cable, bench day 8's heading will show |
| **The fit test**, `test_refit.py` | the twist's wander left out | | **Restored in step 1** (the wander is back; the verdict is Q59's) |
| **Soak**, `soak.py --stops 4` | 4 stops by the drive wheel's rule allowed in 48 | 5 of 48 stopped | **Stays red**, not loosened further. Cause found (above); it turns green when the drive learns its motor's strength, or by the owner's decision on Q58 |

`08-acceptance.md` (M2, M6), `acceptance.py` and `heading_hold.py` say so where the demand is written.

## The acceptance campaign by hand, before the build

All on the final sources (version 204, CD-40 in), one after the other on this PC, no parallel workers. The first pass was stopped at its two failures (the status
line's test still expected version 203; CD-40) and begun again after both were mended.

| Check | Result |
|---|---|
| `delay_proof.py` (full; the proof belongs to these sources), `--check`, `delay_budget.py --check` | good: 20 seeds of 5 robots each, up to 10 ms, no fall; computed delay 4.3 ms expected, 6.0 at worst, 8.1 with margin |
| `host_tests.py --sanitize` (the C tests under the sanitizers, the model's acceptance tests, the replays) | ALL PASSED; M6 with its restored demand, the new carry test |
| `design_control.py --check` | the margins hold |
| `monte_carlo.py --runs 200 --least 0.985` | 199 of 200 good. With the older drive model (reported only): 180 of 200 |
| `fault_campaign.py --runs 200` | 0 wrong |
| `sensitivity.py --quick`, `bench_day_runs.py --runs 60`, `delay_proof.py --quick`, `hand_starts.py --quick` | the proven tolerances hold; every run of the plan inside its limits; no fall and no firmware stop up to 10 ms; no start that the checks take ends in a fall |
| `test_compare_firmware.py --must`, `test_export_chain.py --must`, `test_refit.py` | ok |
| `test_pattern.py` | 20 of 20 robots made the whole pattern; 120 of 120 quarter turns within 5° |
| `test_fast_data.py --runs 6` | ok at 50 and at 25 a second: no frame missing, the heading as over USB, the way driven within 4 counts |
| `twist.py --robots 40` | score 0.71, better; `test_pattern.py` has the numbers it finds |
| `rare_robots.py` | 3 of 3 repaired ones stand |
| **`soak.py --runs 48 --minutes 10 --stops 4`** | **red, as since S25: 43 of 48 good, 5 stopped (4 allowed), four by the drive wheel's rule. Q58, above** |
| `build_target.py`, `test_target.py` | 123 checks on the linked programs, 0 failed. Fast data at 50 a second: 50.0 frames and 913 bytes a second, 95 % of 9600 baud; at 25: 588 bytes, 61 % |
| `budget.py` | longest tick 62,046 instructions, **1.72 ms of 2.0** (balancing, 32 bytes of commands a tick, fast data at 50 a second); firmware 43,624 bytes of a slot's 112,128; stack 1,292 |
| `test_rules.py`, `test_power.py --cuts 20`, `fuzz.py --jobs 1` | 25 faults, 0 failed; 20 updates cut, 0 wrong; 3 jobs, 0 failed |
| `test_sensor_delay.py`, `test_sensor_filter.py`, `test_push_runner.py`, `test_fill_and_build.py` | ALL PASSED |
| `test_bench_day.py --robots 1` | 0 failed |
| toolkit: `pytest`, `ruff check toolkit` | 619 passed; clean |
| The app's tests | not run again: 1139 of 1139 at step 3, and neither the app nor `protocol/` changed since |

The budget's other rows moved by some 900 instructions against step 3 (the sensor read: 17,483 instead of 16,587). They were 17,483 before step 3 too: that number
follows where the linker puts the code, not what F4 changed.

## The build

`fill_and_build.py`: **GO as far as the PC can tell.** On the emulated chip, the sensor 8.1 ms late, it confirmed itself lying down, stood 20 s, took a push (lean
1.3° at most), drove 0.20 m forward, stopped.

| | Bytes | SHA-256 |
|---|---|---|
| **2.0.4 for the whole chip**, `build/bench-day-6/open-firmware-2.0.4-whole-chip.bin` | **81,024** | **`c8705674537bc05fbaa31d6115703768aa82c9d1dcd25e37c8c7ee4208853d3e`** |
| 2.0.3, on the robot, the way back | 79,360 | `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab` |

Built twice: the same file both times. The sum holds for the commit of this step; a later change under `firmware/` changes it. Nothing was written to a robot, and
nothing is released.

## Step 5: the plan for bench day 8

[BENCH-DAY-8](../BENCH-DAY-8.md): one write over USB (the owner's approval on the day), the plug out with the switch off, then the link read lying down, then the test
pattern three times without the cable, recorded over Bluetooth. No balance-point holds, drives of 1 s only, no new frame. What is new and the owner's to decide on
the day is the switch "Fast data without the cable" (Q62). The page's table of what is good has, beside 1.0.0 and bench day 7's cable-free run, what 40 simulated
bench robots without a cable do; their heading swings by 4.6° in the forward drive (8.9° at 95 %) and moves 1.1° in the last 60 s (2.8° at 95 %).

**What the day measures that no simulation can**: the data rate through the real Bluetooth module (95 % of 9600 baud is asked of it), and the robot's own twist
while it rolls and turns.

## After the push: CI, the demo page, and the campaign on Linux

Pushed with `push.ps1` (privacy scan: 5 commits, 4,198 lines, nothing found, the owner's own words searched for too). The app's tests before it: 1139 of 1139.

- **CI of the push: green.**
- **The demo page's workflow failed, and that was F4's doing**: `web/build.py` builds the firmware's core for the browser from its own list of sources, and the list
  lacked step 3's `fast_data.c` (`fast_init`, `fast_tick` undefined at the link). No check on this PC builds the page, so it showed only after the push. **Mended**:
  the file is in the list; the page builds here again, `web/check.py` (every step of a run of 60 s is the same as the firmware's own robot) and `web/check.mjs --alone`
  (10 of 10 robots stand, drive, turn and take a push) pass. The page that was published stayed the one before, since it is published only if every check passed;
  with the fix pushed (one more commit, privacy scan clean) the page's workflow is green again, and CI too.
- **The campaign on Linux, run by hand on the pushed commit** (as `campaign.yml` asks after a change under `firmware/`): red in exactly the two places that may be.
  **M9's full turn** on the nominal floor, 2.43° with the seeds 0 to 19, limit 2, under gcc and clang: the known gap of Q60, the same number as in S25, and the only
  failed test of the host and model group there (M6 with its restored demand, M2 and the new carry test pass). **The soak**: Q58. Monte Carlo 199 of 200 (older drive
  model 182), faults 0 wrong, the test pattern, the fast data's check, the firmware on the emulated chip and its small campaigns, the import and the automatic fit: pass.

Next time: after a new file under `firmware/core`, look for every list of the firmware's sources (`host_tests.py`, `fwcore.py`, the target's build, `web/build.py`).
