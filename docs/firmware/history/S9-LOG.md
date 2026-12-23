# S9 log: sines and cosines, the test campaign, the recording pipeline

Running log of session S9 (2026-12-15 and after) for the **Dual-Reaction-Wheel Unicycle Robot**, newest entry last. Clean-room rules:
[CLEANROOM.md](../../firmware-spec/CLEANROOM.md). Branch `cleanroom/fw2-framework`. Software only: no robot, no flashing, no signing key.

## Start

- Baseline on `b5c4dd4`: all host tests, 22 model tests, 74 checks on the emulated chip pass. Monte Carlo: about 50 robots a second on this PC.
- `protocol/recording-format.md` is not on `main` yet: step 3 waits for it.

## Step 0. The three findings of FABLE-S8: fixed

| Finding | Test, failed before | Fix |
|---|---|---|
| 1: the drive's steps of 100 could be climbed without a push | `drive_steps` in `test_bench.c`: refused starts and dry runs, then 600 is refused | `drive_most` goes up in `judge_push()`, after a push that ran with the battery on |
| 2: 500 ms were counted in sensor steps | `slow_steps` in `test_bench_chip.c`: steps of 4.5 to 6.9 ms; before up to 690 ms on | `bench_motor_write()` also looks at the chip's own clock |
| 3: the reset button ended the lockout after a watchdog reset | `by_command` in `test_bench_chip.c` | `bench/main.c` only reads the flag; the chip clears it at power-on |

**A test that tested nothing, found on the way:** the old check "after a watchdog reset no push starts" guessed the confirmation number, but its rhythm reached only 9 of the 90 numbers. It would have passed
without any lockout. The guessing now reaches all 90, and the same loop must start pushes after a normal power-on.

## Step 1. Sines and cosines

- **The plant model was small-angle throughout**, and leaning, pitching and turning did not touch each other. New: `body.py` in the data pack, one rigid body with two spinning
  wheels, derived with Kane's method. Same fitted numbers; for small motions the same model. Energy, turning momentum and Newton's law hold (test `BODY`).
- **The recordings confirm the part that was missing**: pitching with both reaction wheels spinning the same way pushes the body sideways (gyroscopic), with the computed sign and about half
  the computed size ([coupling.md](../../research/data-pack/results/coupling.md), 25 runs). The Monte Carlo takes 0.4 to 1.3 times the computed size.
- Python and C version agree to 1e-14 (`PORT`, now with and without the full motion). **Every simulation now uses the full motion** (`world.FULL`).
- **A fault of the old simulation, removed**: a blocked reaction wheel still pushed the body. With the full motion and that fault, M4 failed on three plants; with the wheel
  really blocked all pass, now with reason 4, which the specification expects on the robot.
- Today's firmware on the full model, unchanged: all 23 model tests pass. Standing of 999 robots: belt 996, older drive 994. Two harder scripts are new in `monte_carlo.py`: `mixed` (pushed
  both ways at once, round a curve, pushed in the middle of a turn) 996 / 993, `hard` (pushes twice as hard) 987 / 990.
- **CI failed on step 1, and it was right.** M4 (a blocked reaction wheel stops the run within 1 s) failed there on one plant and passed here; the PCs' last digits differ. Over 2400 noise seeds
  5 runs took up to 1.34 s. Root cause: a body that stands calmly asks little of the blocked wheel, and the law counted only ticks with much asked. It now also adds up what was asked since the
  wheel's last encoder count. 2400 of 2400 within 0.95 s. M4 now runs ten seeds a plant (600 runs).
- **Time.** The worst tick fell from 1.75 to 1.31 ms (estimate, emulated chip), without a change in any result:
  - the sensor's bus: its pins went through function pointers, which took longer than the bits. Now resolved by the compiler: 4.4 -> 2.6 µs a bit, 24,950 -> 14,205 instructions. The test of the
    bus's limits caught a clock 0.02 µs too short at the repeated start on the way; fixed, 1.53 µs is now the least (1.3 allowed).
  - float addition, multiplication and comparison of our own (`soft_float.c`), bit for bit the PC's results: 3.3 million pairs in the host tests, 4000 for each helper on the emulated chip.
- A sine costs 5 µs as a polynomial, 2.4 µs from a table in whole numbers: cost decides nothing here (`scripts/trig_cost.py`).

## Step 2. The campaign

### Half an hour at a stretch: a real weakness, fixed

- New: `scripts/soak.py`. 100 robots, 30 minutes each, a push each way, a drive and a turn every minute. Meanwhile the gyro drifts by up to 1.5 °/s, the balance point creeps by up to 0.3°, the motors
  get 10 to 30 % weaker (assumed: warm windings and magnets, battery 25 to 23 V).
- **First result: 68 of 100 stood (older drive model 58).** Taking the disturbances out one at a time named the cause: without the weaker motors 60 of 60 stand; drift and creep hardly matter.
- Root cause: the law inverts the motors' curves with fixed numbers for friction and back voltage. A weak motor leaves part of both standing, all the time. The linear margin (down to 45 %) has no
  friction in it and did not show this. Both reaction wheels at 80 %: 16 of 64 robots fell.
- Fix: the law learns by how much each reaction wheel falls short ([CONTROL.md](../CONTROL.md#weak-motors)). **Now 100 of 100**, older drive model 73. Exposing test: M18, fails on the law before.
- Three things the tests caught on the way:
  - M9, a full turn ended up to 4° off: tick by tick the estimate took jumping commands for weak motors. Both sides are smoothed now; turns are as exact as before (1.4°, limit 2).
  - M4, a blocked wheel took 1.05 s in 3 of 3600 runs: the body stands more calmly and asks even less of it. Noticed from half a unit on instead of one: at most 0.89 s in 3600.
  - SF-22: a limit written with `fminf` would have turned a number that is none into 0.9 without a word.

### Safety rules on the emulated chip

- New: `tests/target/test_rules.py`, 23 faults, every rule SF-1 to SF-22, on the linked firmware with the simulated robot on its pins.
- **It found a real fault: an event frame could get lost.** When the step that switches the motors off was shorter, the USB port was still sending, and F3 "run ended" with its reason was dropped. An
  event or F2 that could not be sent now comes again in the next tick (`telemetry_not_sent`, PR-15). The motors were never affected.
- The check of the sensor bus failed on an unrelated change: the compiler had put more code before the clock's rising edge, and the clock was high for only 0.53 µs (0.6 is the least). The high time
  now counts from the edge itself, whatever the compiler does. The worst tick, with the strength estimate, is 1.43 ms.
- The rig was wrong once: without a ready signal it stepped in whole ticks; now millisecond by millisecond, as the firmware's own timer does.

### Protocol, power cuts, bench day

- New: `tests/target/fuzz.py` (firmware and bootloader), `test_power.py` (the battery cut at any flash operation of an update, half-done operations and a second cut during the recovery included),
  `test_bench_day.py` (the whole bench guide with both bench programs, robots wired at random). First small runs: all pass.
- The bench day's rig first gave the main loop far too little time for the delay fit, and the program seemed to fall silent. The watchdog is fed by the tick, so nothing happens on the chip.

### The rare falls

- Belt, normal script, robots 10000 to 19999: 5 fall (10757, 13262, 14130, 15782, 17097), all front to back. One cause: the one recorded fit that falls fastest (plant 4), made 3 to 19 % faster
  still, and nearly always with a weak, slow drive as well. The swing grows until SF-5 ends it. This is the edge of what that drive can do, outside everything recorded; no fault in the program.
- Reason 24 (27 of 10,000) is no fall: the start is refused because the sensor is too noisy to settle.

### 10,000 robots with a fault each

- New: `scripts/fault_campaign.py`, 20 faults, each robot one of them at a moment of its own. Belt: 9963 judged, 1 not as it should be; older drive: 9951 judged, 7. Every fault that must stop the robot did so,
  for the right reason and in time. The 8 are robots that should have stood on and fell; 5 of them fall without the fault as well, the other 3 are older-drive robots of the same weak kind
  (next point). The script now tells these apart.
- The player went on delivering frames that were on their way when the link was cut: fixed (in the simulation only).
- `test_rules.py --each 20` on the emulated chip, 460 faults: 1 failed. **A lifted robot stopped after 3.14 s, M16 says 3 s.** Of 3000 calm robots lifted, 5 need more than 3 s, at most 4.1 s.
  Only SF-3's time could change that: a question for the owner (Q26), with numbers. Test and rule are unchanged.

## Step 1, end: the sines

- [TRIG-STUDY.md](../TRIG-STUDY.md). Eight variants, six sets of 10,000 robots each. Only the heading is worth it: it summed the turn about the vertical, which a swaying body has without ever turning.
  Adopted in `attitude.c`; test `test_circling`, failed before. Repeated on the new law with robots 30000 to 31999: within 5° of the turn 1907 instead of 1860 (older drive), 1913 instead of 1893 (belt).
- All host tests, 84 checks on the emulated chip and the budget pass: worst step still 1.43 ms.

### The rare falls, continued

- Hard script, belt, robots 10000 to 12999: 36 stopped, 35 of them within a second of the push front to back, 34 of those with more than 800 °/s² (M2 asks for 740); the 36th is robot 10757 again. The body is caught and
  on its way back, but the wheel needed more than 40 counts a tick for 50 ms to do it, and SF-5 ends the run. The rule does what it says; nothing to fix.
- Older drive model, normal script, robots 10000 to 15999: 20 fell, all 1.3 to 2.8 s after the forward drive began. Two kinds: a late sensor with a slow motor and a strong push per command (near the
  limit of stability already; starting to drive sets off a growing swing at 3 Hz), and the fit of plant 13, which hardly answers a steady command, so the wheel runs off to SF-5.
- Braking more gently after the drive: no difference (tried 10, 7 and 5 units a second). **Starting more gently: yes**, see below.
- **Changed: driving off takes 2 s to full speed instead of 1.2** (`SPEED_RAMP` 0.03: 6 units a second; CT-9 allows at most 10). Slowing down stays at 10. Robots 20000 to 29999, older drive model: fell
  26 at 10 a second, 10 at 7, **4 at 6**; with the script *mixed* 10, 6, 7. With the belt 8, 9, 9: no difference. M6 passes on all plants.
- Kept: `scripts/rare_robots.py`, the 20 robots above and the 5 of the belt. 16 stand now; 4 weak drives and the 5 that fall faster than any recorded robot are listed there as still falling.

### On the emulated chip, at scale (commit 186fab4)

| What | How much | Result |
|---|---|---|
| Updates with the power cut, the cut during the recovery included | 1000 | 0 wrong: always a program that starts |
| Random bytes to firmware and bootloader | 180 jobs | 0 failed, 0 restarts of the bootloader |
| Every safety rule with its fault | 460 | 459 as specified; the other one is question Q26 |
| The whole bench session of the guide | 60 robots wired at random | 57; the other three were the test's fault (below) |

- Bench session: one robot's drive wheel needed 100 more in the second direction; the program said so and the test did not listen. For two the program read the sensor's delay 1.0 ms too late; the test
  allowed 1.0, the older host test 1.5. Now 1.5 in both, and "GOOD" is never allowed for a sensor later than 11.25 ms.

### The weak-motor correction could feed itself: fixed

- Found by 10,000 fresh robots (40000 to 49999): a few were stopped for a reaction wheel that was too fast (reason 3), which had not happened before. Robots 41124 and 47132 stand without the correction.
- Root cause: after a turn, with both wheels spinning, the body begins to rock sideways at 5 Hz if a wheel gets a little too much help. A wheel driven to and fro while it spins seems weaker than it is,
  because it brakes and pushes unlike the model. So it got still more help (1.1, 1.2, 1.4, 1.6), and rocked more.
- Fix: nothing is learned while the body rocks. Tried and dropped: smoothing five times longer, learning at low wheel speeds only (both leave it), taking the help back (fewer stand the half hour).
- Tests: `strength()` in `test_windup.c`; both robots in `rare_robots.py`.
- **A mistake of the simulation on the way:** since M18 the shared simulated robot can have weak motors, and `soak.py` went on weakening them as well, so 80 % became 64 %. Every half hour run in between
  was too hard; the figures committed before (68, then 100 of 100) were right. The script now refuses to weaken twice. All numbers measured again with 300 robots:

| Half an hour, standing of 300 | belt | older drive model |
|---|---|---|
| without the weak-motor correction | 190 | 177 |
| with it, driving off at 10 units a second | 295 | 225 |
| **now** | **296** | **245** |

### And it cost turns: fixed

- Compared with the study, fewer robots ended their 90° turn in time: 9569 to 9589 of 10,000 instead of about 9700. Switching single parts off named the weak-motor correction. It learned from wheels that
  hardly turned, where friction decides, and it changed the help between the bursts of a turn.
- Now it learns only from wheels above 5 units, and not during a turn. Robots 10000 to 19999: **9700 turns instead of 9647** (with only the second change), and no robot is stopped for a fast wheel any more;
  5 fall, all five of the kind that falls faster than any recorded robot. Half an hour: 285 of 290, both wheels at 70 %: 196 of 200, both unchanged.
- Tried and dropped: help only for pushing commands (145 instead of 148 of 150 half hours), slower learning (103 instead of 147 of 150 at 70 %), a dead band of 15 %, a lower limit for the help.

### A blocked wheel once took 1.06 s (M4: 1 s): fixed

- Robot 8496, older drive model, wheel B blocked while the robot stood with hardly any sway. The wheel was found stuck after 0.5 s, then the command climbed by 60 a tick to the limit SF-4 looks for.
  Now by 150 (`STALL_STEP`): at most 0.90 s in 2000 blocked wheels, 0.44 instead of 0.60 s in the middle.

### A grabbed robot is sometimes stopped later than M15 says: open, question Q27

- Robot 7998, grabbed while it stood almost exactly at its balance point, was stopped only after 8.8 s; M15 says 3.5 s. Its wheels hardly moved at first, then ran away.
- **A mistake of mine, taken back:** commit d489630 made `fault_campaign.py` count a grabbed robot's time from where its wheels begin to run, so that this robot passed. M15 counts from the grab. That was
  a weakened check; the old one is back, and it shows how common this is.
- **20 of 3986 grabbed robots (0.5 %) miss the 3.5 s**: 12 of 1993 with the belt, 8 of 1993 with the older drive. 19 were stopped, the latest after 9.9 s; one (198) was still held, wheels at rest, when the
  run ended. M15 itself, plants 0 to 8, passes (3.2 s at most).
- SF-3's "60 for 2 s" cut to 1 s (Q26) mends 4 of the 20. In the others the wheels hardly turn at first, and no rule of the specification reacts to that.
- **Robot 198 is among the 200 of CI, so CI's fault step is red** until this is decided. Nothing was exempted. The steps after it now run all the same.

### The final campaign: 90,000 robots, then 20,000 with a fault each

- On the final law, with robots 60000 to 69999 (faults 30000 to 39999), none of them used for a decision. Table: [CONTROL.md](../CONTROL.md#monte-carlo). Normal script: 8 of 10,000 fell with the belt, 6 with
  the older drive. Both reference sets of 1000: nobody fell on either drive, for the first time.
- Every robot that fell in the normal and mixed sets was looked at. Belt: all 8 fall faster than 95 % of the robots. Older drive: 5 of 6 in the normal set are plant 13, the drive that hardly answers a steady command.
  Robot 68170 (mixed, reason 3) falls with and without the weak-motor correction; its fast wheel comes from the fall.
- Twice as hard, older drive: 4 stops for reason 6. SF-6, drive command at its limit, 0.4 s after a push of twice what M2 asks. As specified.
- Faults: 7 of 19,901 not as specified, 6 grabbed and 1 lifted (Q27, Q26). All 7 were stopped.
- Half an hour: **295 of 300** with the belt, **247 of 300** with the older drive. Belt: 4 of the 5 are the fastest recorded fit. The fifth, robot 207, was stopped for a fast reaction wheel after 28 minutes, with
  motors at 72 %: a slow sideways swing after a turn made while it still rolled. Without the correction it falls after 14 minutes. Not traced further.

### CI failed on d489630: M2

- M2 pushes harder and harder until the body leans by 3°. On CI's computers plant 2 with the older drive leaned by less even at the last push of 1050 °/s², and the test had none left. The robot had not fallen.
- One harder push added (1480); what must be caught is unchanged. Over 40 noise seeds, all plants, both drives, front and back: 1440 of 1440 caught, 2 of them only reached 3° with the new push.

### The emulated chip, on the final law

| What | How much | Result |
|---|---|---|
| Checks on the linked programs | 84 | 0 failed |
| Every safety rule with its fault | 460 | 0 failed |
| Updates with the power cut | 300 (1000 more on 186fab4; the bootloader is unchanged) | 0 wrong |
| Random bytes to firmware and bootloader | 60 jobs (180 more on 186fab4) | 0 failed |
| The whole bench session | 43 robots, the three that failed before among them (on 614cb4e or later; the bench program is unchanged) | 0 failed |
| Longest control step | | 49,985 instructions, 1.39 ms of 2.0 |

## End of S9

- Steps 0, 1 and 2 are done. **Step 3 was not started:** `protocol/recording-format.md` is not on `main` (last looked on 2026-12-16).
- CI: everything green but one step, on purpose: the fault campaign's robot 198 (grabbed, question Q27).
- Checks of this session that were changed after they failed, all named above: the bench day's delay tolerance (1.0 to 1.5 ms, as in the older host test), M2's extra push. The loosened time of grabbed
  robots was taken back.
