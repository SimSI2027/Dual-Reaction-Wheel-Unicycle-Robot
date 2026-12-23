# S21 log: as little measuring as possible before 2.0.0

Running log of session S21 (2026-12-19 and 20), newest entry last. Clean-room mode. No robot, no flashing, no release. The order: 2.0.0 GO at the next bench session, with the least possible measuring by the user, who works alone.

"CoS decision" = decided by this session for the owner, under the order's rule: no limit and no safety rule is loosened without simulation proof.

## Step 1: how exact must the measured values be? (done)

`python firmware/scripts/sensitivity.py`: the simulated robot is as big as the real one was measured, the firmware is told something else. 20 seeds x 5 robots for each step, on both drive models; the ends of the proven tolerances, all together,
with 20 seeds x 10 robots. Each robot stands, is pushed both ways, drives 2 s; then it is thrown over, and what counts is how soon the motors go off. Numbers: [sensitivity.json](../figures/sensitivity.json), [sensitivity-corners.json](../figures/sensitivity-corners.json).

**Wheel radius and counts per wheel turn reach the firmware only as their quotient**, the way per count, and only in one place: the attitude filter takes the drive wheel's push out of the accelerometer. The sensor's height is used in one place too
(the body's own swing sideways). No balance gain and no stop rule knows them.

| Value | Told wrong by | What happens |
|---|---|---|
| Way per count (radius / counts) | x 0 to x 1.5 | nothing |
| | x 2 to x 3 | no fall; one reaction wheel peak 3 units higher, seen once, at the edge of chance |
| | x 5 | no fall; front to back it sways nearly twice as much, its own angles are up to 2 degrees wrong while driving |
| | x 0.5 **and** the sensor 10 ms late | no fall; angles while driving 0.3 to 0.5 degrees worse on the older drive model |
| Sensor height | x 0.5 to x 3 | nothing |
| | x 0 | no fall; after a fall the motors go off 10 ms later |
| Sensor delay, on top of what the recordings contain | 1 to 4 ms | nothing |
| | 5 to 10 ms | no fall, no wrong stop. Creeping worse: from 6 ms on a stop comes 10 ms later, from 7 to 8 ms on it rocks more (19 of 20: 0.3 to 0.7 degrees at 10 ms), angles while driving 0.5 to 1.7 degrees off |
| | 12 ms | no fall, but leans and wheels grow |
| | 15 ms | 2 of 100 fall on the older drive model |

**So the precision each one needs:**

| Value | Proven harmless | Needed precision | What was asked until now |
|---|---|---|---|
| Wheel radius, counts per turn | together x 0.7 to x 1.5, also with a sensor 10 ms late | **about 30 %** | 1 %, four readings of each |
| Sensor height | x 0.5 to x 2 (80 to 330 mm) | **a factor of two**: whether it is `U3` or the STM32 2 cm away does not matter | 5 mm, twice |
| Sensor delay | up to 10 ms | **about 2 ms**: it must be told apart from 12 ms | 2 ms, twice |

- **Only the delay is worth measuring well.** The three sizes that cost most of bench day 2 need no more than the readings that exist.
- "Worse" is judged against chance: the right values run with four different noises. A change counts when it is beyond that and at least a twentieth of the limit it works towards (lean 5 degrees, wheel 60).
- The first version of the test compared with a single run and called chance a change; thrown over too hard, the simulated robot lay on the floor before the rule could act. Both corrected before these numbers.
- Runs in CI with 60 robots (`--quick`): there only falls and missed stops count.
- For this the simulation learned two things: a firmware that is told another size than the robot has (`sim_geometry`), and delays that are no whole ticks. Nothing in the robot's program changed.

## Step 2: nothing left to measure by hand (done)

**The sizes read on 19 December are good enough; none is measured again.** They are in [bench-day-3-values.toml](../bench-day-3-values.toml), filled in and complete. `fill_and_build.py --delay <recording>` reads it by itself: nothing to copy or type on the day.

| Value | Reading | Why one is enough |
|---|---|---|
| Counts per wheel turn | 3117, from the bench program's own `roll 5` (15,585 counts) | needed to 30 % |
| Wheel diameter | 66 mm, caliper | needed to 30 % |
| **Check of both** | 70 cm along the tape, out and back: 10,216 and 10,543 counts = 0.0675 mm a count; from the two above 0.0665 | **1.4 % apart, by a way that uses neither of them** |
| Sensor height | 165 mm | half to double is harmless; `U3` or the chip 2 cm beside it does not matter |
| Drive direction | -1 in all three rolls | a sign, not a size; contradicted by none on that day |

- **What the script now wants:** at least one reading of each size; several of one kind within 10 % (height 30 mm); diameter and counts together within 15 % of the roll along the tape. Wheel turned four or six times instead of five, centimetres for millimetres, the radius typed for the
  diameter: each is refused (33 bad values in the test). At the very worst the way per count is then 0.77 to 1.27 times the right one; 0.7 to 1.5 is proven, and the test holds the one inside the other.
- **Directions of the reaction wheels** are no longer typed. They come from the recording, and both wheels must be seen at both levels. Until now a level that was missing in a recording went unnoticed; now it is refused.
- Not changed: the drive's sign must be -1 every time, the ranges, the delay's 2 to 10 ms, the try-out on the emulated chip, no output into `firmware/`.
- **The finished file does not depend on the delay**: nothing computes with it, it only opens the gate. Built with 3.5 and with 7 ms: the same file. So its checksum is known already, `eb46b16afff57219a3766de765f41e4c633a321ab84e4dbf37e0a4b73c04977b` (76,316 bytes), and another
  one on the day means that something differs. The script takes 2 min 20 s.

**CoS decisions:**

- **CD-4** One reading instead of two within 1 %, and 15 % instead of 3 % between the two ways. Proof: step 1.
- **CD-5** The sizes of bench day 2 are used as they are, although it was not confirmed that the mark was at the floor at both ends of the five turns and that the height went to `U3`. The roll along the tape settles the first, the tolerance the second.
- **CD-6** The reaction wheels' directions come from the recording only; a person no longer types what he reads from the same recording.

## Step 3: the delay test runs by itself (done)

**Why day 1 gave no result** (its two recordings, looked at again; on day 2 the test was never reached):

1. **The encoder sleeps.** From rest a reaction wheel's encoder says nothing for 1 to 3 ticks and then gives all the missed counts in one tick (34 to 56). The script took that number for a speed. So its answers stuck to whole ticks: 0, 5 and 10 ms.
2. **The support was hard.** With wheel A the body moved by 21 to 39 counts, with B by 42 to 63; on soft cushions it would be 100 to 250. A hard support does not behave like a spring, and then each stretch of the push gives another answer.
3. The script did not notice the second thing, only that the fit was poor.

**What is new in `sensor_delay.py`:**

- The wheel's speed is a smooth curve through the ticks after the encoder woke up, run back to standstill.
- Each push is looked at three times, up to 125, 200 and 300 ms after the wheel started. **It counts only if all three explain 95 % and agree within 2 ms.**
- **Eight good pushes with each wheel** (was: eight together), scatter at most 2 ms, wheel A and B at most 2 ms apart, first and second half at most 2 ms apart. Under 2 ms is still NO RESULT, over 10 ms still TOO LATE.
- The body must move by 20 counts (was 40); the noise is 1 to 1.5. The 95 % do the real work.

**Proof** (`test_sensor_delay.py`): made-up pushes now have what the recordings show (sleeping encoder, its error once a turn, noise, hard, rubbing and bouncing supports). 1344 sets, old and new script on the same ones, 16 pushes for the old, 24 for the new:

| | Old script | New script |
|---|---|---|
| Soft supports, 768 sets: no result | 189 | **0** |
| off by, 95 % of the answers | -2.8 to +1.6 ms | **-0.5 to +0.3 ms** |
| Hard supports, 576 sets: no result | 318 | 328 |
| off by, worst | 3.8 ms | **1.3 ms** |
| Sensor 12 ms late, 168 sets: called GOOD | **25** | **0** |

On day 1's recordings the new script still says NO RESULT, as it must: 2 of 16 pushes count, both with wheel B, 5.0 and 5.25 ms. That is no measurement, but it points where the estimates did.

**`push_runner.py` does the whole test:** the user lays the robot on the cushions and switches on. The program waits until the wheels stand and the body is quiet, asks for a push, sends the number back, looks at it, and goes on until eight count with each
wheel: about 17 pushes, 3 to 4 minutes. It looks at which way each wheel counted, and ends at once, with "stop", at anything unexpected. **After four pushes without a good one, or eight with fewer than half, it ends and asks for more cushion.**

- Tests (`test_push_runner.py`): 8 soft supports with 3 delays each, 2 hard ones, 15 kinds of trouble (wrong direction, another wheel, no answer, USB or Bluetooth gone, battery low or switched off, watchdog reset, lost rows ...), and **the linked bench
  program itself on the emulated chip**, word for word. The bench program is unchanged, so its checksum is too.
- The writing is in `toolkit/src/stm32bc/bench_push.py`: five kinds of line and no other (`enable 0`, `pulse a|b 0|1 300 400`, `go NN`, `stop`), only to an outgoing Bluetooth port. `test_no_transmit.py` names it as the third and last place that may write text or keys.
- `test_bench_day.py`: the made-up robot's wheels now speed up as the recorded ones do (they took five times too long at the start).

**CoS decisions:**

- **CD-1** The program sends the number that confirms each push. Until now a person typed it. Ordered by the user. In its place: rest is checked before every push, the bench program still refuses while anything moves and ends each push after 0.4 s by its own clock, and the user's hand
  stays on the power switch. Pushes are never stronger or longer than on bench day 1.
- **CD-2** One set of 8 + 8 good pushes replaces two sets of 8. The same number of good pushes; more with each wheel; the two halves must agree as the two sets had to.
- **CD-3** A push counts from 20 counts of movement on instead of 40. Made safe by the three looks at each push; proof in the table.

## Step 4: the plant model against the runs of 19 December (done)

`python docs/research/data-pack/scripts/check_incoming.py 2026-12-19-a`: nothing fitted, nothing taken into the pack; the session stays in `incoming/`. From the recorded motor commands alone, RMS errors, on the two runs of 5 s and more:

| | Wheel A, after 0.5 s | Wheel B | Turn rate | Drive, after 0.15 s | Body front to back, after 0.15 s |
|---|---|---|---|---|---|
| 10 s run | 1.02 | 0.59 | 1.58 °/s | 8.3 counts | 5.3 °/s |
| 30 s run | 0.97 | 0.87 | 1.80 °/s | 7.6 counts | 4.9 °/s |
| the 27 known runs one by one, middle | 0.88 | 0.97 | 2.65 | 7.6 | 6.4 |
| their best to worst tenth | 0.5 to 1.4 | 0.6 to 1.4 | 1.3 to 4.7 | 5.7 to 10.1 | 4.5 to 7.9 |

- **Front to back the model fits the robot of 19 December as well as every run before it**, the body a little better than usual. "It goes on as it was" would miss by 65 counts and 15.8 °/s: the model leaves 1 % and 10 % of that (squared). No reason to fit again.
- The reaction wheels' speeds fit too. They hang on their motors, not on what pulls at the body. The turn rate fits, but the cable may have pulled there: not used as evidence.
- **Sideways nothing is concluded**: angle, balance point and wheel speeds there are robot and cable together.
- Front to back it stood at 0.85 degrees in both runs and swayed by 0.4. The simulated 2.0.0 cannot be compared with that: it is another control law.
- **What this does not show:** how fast the body falls. A robot that stands hides it (MODEL.md), then as now.

## Step 5: the plan for bench day 3

[BENCH-DAY-3](BENCH-DAY-3.md) replaces the plan of bench day 2: six steps for the user in one block, and the sixth is the first start. No tape, no marks, no numbers to type.

**The day's runs, simulated before they were planned** (`firmware/scripts/bench_day_runs.py`, half a minute; [numbers](../figures/bench-day-runs.json)): 300 robots on each of the two drive models, with the sizes of bench day 2, watched as the app
watches them, five lines a second. Ended by a limit, of 300 (belt / older drive); no run was ended by the firmware:

| Run | "Bench day" limits | The app's usual limits | Fastest reaction wheel: middle / 19 of 20 / worst |
|---|---|---|---|
| Stand 30 s | 0 / 0 | 0 / 0 | 5 / 10 / 15 |
| Drive 0.8 s forward, 0.8 s back | 0 / 2 | 0 / 1 | 7 / 13 / 26 |
| 15° left, right | 76 to 83 | 0 / 0 | 38 / 46 / 60 |
| 90° left, right in 30 s | 236 to 241 | 0 / 0 | 54 / 59 / 63 |

- Driving 1.0 s was planned first. It went over the 3 % I had set beforehand (10 of 300 with the older drive, lean over 5°). The run was made gentler, not the limit wider: at 0.8 s 6 of 600, at 0.6 s 4 of 600.
- One robot in twenty is at about 70° when the 30 s of a 90° turn are over. No fault, and no reason for a longer run.

**What was owed for dropping steps**: that 2.0.0 itself moves nothing when switched on had been shown for the two bench programs only. New in `test_target.py`: `switched_on()`, five times through the bootloader into the confirmed 2.0.0, lying, the pins
looked at every 5000 instructions, the app linked and the robot's button pressed. Nothing is driven. The same look notices every tick of a robot that does run. The test's parts now run side by side: 3.5 minutes instead of 7.

**CoS decisions**
- **CD-7** Before the first start the robot is switched on once and held upright once, instead of five and three times; the button is not pressed. Proof: `switched_on()`; and the start itself refuses beyond 2° and 3°.
- **CD-8** Driving (0.8 s each way) is allowed on the day after five good standing runs, inside the "Bench day" limits. Until now: standing only (S20). Proof: the table.
- **CD-9** For the turns only, after everything else was good, "Bench day" is switched off and the app's usual limits hold. No limit in app or firmware is changed. Proof: the table; before 90° a single 15° each way must have been good.
- **CD-10** The proofs S1 to S7 no longer stand before the data runs. They stay a condition for 2.0.0 to remain on the robot. Firmware 1.0.0 goes back last, always.

## Finish: everything run again (2026-12-20)

| What | Result |
|---|---|
| `host_tests.py` (host, acceptance, replays) | all passed |
| `test_target.py`, `test_rules.py`, `test_power.py --cuts 20`, `fuzz.py`, `budget.py` | 100 checks, 25 faults, 20 cut updates, 6 jobs: 0 failed; budget kept |
| `test_bench_day.py --robots 8`, `test_push_runner.py`, `test_sensor_delay.py`, `test_fill_and_build.py` | 0 failed |
| `monte_carlo.py` (both drive models), `fault_campaign.py`, `rare_robots.py`, `soak.py`, `sensitivity.py --quick`, `bench_day_runs.py`, `design_control.py --check`, `test_refit.py` | passed |
| Toolkit | 619 passed, ruff clean |

The app was not changed, so its C# tests ran in CI only. The robot's programs are the same as at `f97750c`; the bench program's checksum is the guide's.
Suites that build the simulation library must not run side by side in one folder: the first try of `host_tests.py` failed three times on a locked file, not on a test. `FW_MODEL_BUILD=<another name>` keeps them apart.

**Not done:** the project's rules (`.claude/CLAUDE.md`) do not list the automatic pushes of `push_runner.py`. The automatic check refused that change; it is the owner's to make.
