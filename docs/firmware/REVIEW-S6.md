# S6: independent review of the open firmware (control, safety, bootloader, tests)

2026-12-15, on commit `6f9e3a2`, branch `cleanroom/fw2-framework`. Read only: no code changed, no robot, no flashing, no key. Clean-room rules followed.
Checked by reading, by `design_control.py`'s own linear model, and by a few single simulated runs of the built library (no Monte Carlo batch).

Severity: **critical** = can hurt or cannot be stopped; **high** = fix before the robot stands; **medium** = fix before longer runs; **low** = tidy up.
"Opus" = Opus 5.5 High, "Sonnet" = Sonnet 5.5 Medium.

## 1. Control law, attitude filter, belt compensation

**Verdict: the structure is sound and the signs, units and prediction terms agree with the plant. Good enough for a first supervised stand once the sensor's delay
is measured. The margins quoted in CONTROL.md are those of a simpler loop than the one built.**

| # | Severity | Finding | Evidence | Fix | Model |
|---|---|---|---|---|---|
| C1 | **high** | **The delay weakness is in the gyro and angle path only.** 10 ms more *sensor* delay: peak sensitivity 8 to 32 (belt), 6.5 to 11 (older drive). The same 10 ms in the *motor command*: 2.5 to 5.5 and 2.1 to 3.1, harmless. So only the sensor's lateness decides, and the firmware chooses part of it: the sensor's low-pass is set to 94/98 Hz (about 3 ms) | linear model, both cases, all 30 plants; `imu.c:18`; CONTROL.md "Margins" | Bench: measure body motion to gyro count. Up to 5 ms beyond the identified delay: go. More: no upright start before the prediction is redone. Try the sensor's next faster low-pass setting (about 1 ms less) | Opus |
| C2 | **high** | **The control law hides a runaway from SF-3.** It stops asking for wheel speed at 70 (`WHEEL_END`); SF-3 looks from 72 on. A robot grabbed while it runs spins its wheels at 60 to 70 with no stop: 9.0 of 10 s in simulation, and it would go on | `control.c:58-59, 198-204`; `fw_defs.h:91-94`; run "held 10 s while running" | A rule in the safety core: a wheel at 60 or more for 2 s outside a turn = reason 3. Check it against every recording (R1). Changes 04-safety: owner's approval | Opus |
| C3 | **high** | **A missed sensor sample loses rotation.** The filter turns "up" by one tick's worth per *new* sample, so the motion during a missed tick is never added. With 1 of 2 samples missing the angle is wrong by 2.2°, with 3 of 4 by 3.6° (0.2° normally), and the robot runs on: SF-8 needs 4 missing *in a row*, and SF-20's 10 % rule works only with the motors off | `attitude.c:168, 214-223`; `sf_run.c:39-42`; `supervisor.c:225-226`. `test_attitude.c:235-245` asserts this behaviour as correct | Turn by the last rate over missed ticks (bounded by SF-8). Add "more than 10 % missing within 1 s while running" = reason 8 | Opus |
| C4 | medium | **The quoted margins leave out three things the firmware does.** (a) Below 198 PWM the friction term multiplies the gain by 2.19, close to the limit of 2.4 and 2.2. With 5 ms more sensor delay **all 30 plants are then unstable at small amplitude**: a standing rock, bounded, not a fall, as far as friction does not absorb it. (b) The 380 PWM limit: 16 ticks (80 ms) from 0 to full, 160 ms for a full reversal. (c) `eased` | `control.c:32-33, 310-314, 350-352`; `design_control.py:130-137` has none of them | Add the friction factor to `--check` and report it; a describing-function or stepped-sine check for the limit. Expect rocking at rest on the robot and look for it | Opus |
| C5 | medium | **Wind-up, against CT-8** ("stops integrating while its output is at a limit"). The position hold (up to 2008 PWM) and both trims (pitch: up to 861 PWM) are limited but go on integrating while the command is at its limit, held back by the 380 step, or scaled down in the soft start | `control.c:63, 164, 324, 331, 341, 352`. No test asks for it (`test_control.c:78-108` checks limits only) | Integrate only while the command is free or the error unwinds it; a unit test for each integrator | Opus |
| C6 | medium | **The prediction remembers what the law asked for, not what the motor got.** `pitch_past` takes `u` before the step limit and the soft-start share, so exactly in a hard catch it believes in a push that is still building up | `control.c:349` before `:352` | Remember the part of the limited command that reaches the body | Opus |
| C7 | medium | **Two settings that are each allowed are bad together.** Slack 0 with the limit at its built-in 380 lets about 218 of 1000 belt robots fall; GAINS.md only warns in words | S5-LOG "Only the limit", 380: 782; `commands.c:147-155` | Refuse slack below 3 counts with a limit below 900 | Sonnet |
| C8 | low | No check for a number that is not finite between the control law and the gate; converting one to an integer is undefined in C | `fw_math.h:15`; `supervisor.c:265-278` | Not finite = motors off, reason 8 | Opus |

### The belt compensation

Correct as built. `follow_belt` corrects itself at the first full crossing of the gap, so the unknown start position does not matter; `take_up` is bounded at 900 PWM;
the law gets the motor back in the same tick. It assumes the wheel only coasts in the gap (`WHEEL_COASTS`, 11 ms), which a floor with a slope breaks; harmless.
**The limit of 380 is the least supported number**: alone it makes a slack belt worse, and the log says it was picked because two noisy single-run tests happen to pass there (T1).

### Can the simulation be trusted?

**For logic, signs and comparisons: yes. For "997 of 1000" as a forecast: no.**

- The plant and the law share their numbers: the friction, coasting and motor curves in `control.c` are the nominal plant's. ±20 % variation softens that, no more.
- "Unseen" robots are new draws from the same distribution the gains were tuned on, so they test for luck, not for a wrong model.
- The data pack itself says the model is 3 to 5 times too quiet sideways and breaks the drive wheel away at 710 to 780 PWM instead of the robot's 450 to 520 (MODEL.md:48-49).
  The Monte Carlo noise goes up to 2 times, so **the real noise lies outside what was tried**, and the first friction kicks will be too strong until they are learned down.
- Each robot gets one push per axis, one drive forward, one turn to the left. No repeated pushes, no drive backward, no slope, no weak battery.

## 2. Safety supervisor, start and stop

**Verdict: no path found that starts the motors uninvited or loses a stop.** The gate (`supervisor.c:265`) is the only way to the pins and reads only the mode; a
stop beats a start of the same tick; the five stop bytes work inside damaged traffic; the dead-man counts from the last valid frame of any kind; a crash or a dead
crystal goes to the safe state and then to the watchdog's lockout. What is weak is noticing a *bad* sensor and a *slow* runaway.

| Rule | Result | Rule | Result |
|---|---|---|---|
| SF-1 tilt | ok | SF-11 safe by default | ok in code; the reaction-wheel enable is not driven while its level is open (O3) |
| SF-2 battery | ok | SF-12 fault hold | ok |
| SF-3 wheel speed | **hidden by the control law: C2** | SF-13 start checks | ok, order as specified |
| SF-4 wheel command | reachable only through the "stuck wheel" ramp, then in 0.66 s | SF-14 held start | ok; ends as soon as the roll moves 0.35°, then only C2's gap is left |
| SF-5 drive wheel | ok; it is the only thing that ends a start with the wheel in the air: **S1** | SF-15 parser | ok |
| SF-6 dead-man | ok, 3.0 s | SF-16 writes | ok |
| SF-7 held direction | ok | SF-17 stop | ok, same tick |
| SF-8 angle sensor | **weak: S2, C3** | SF-18 button | ok |
| SF-9 late step | late only: **S3** | SF-19 updates | ok |
| SF-10 watchdog | ok | SF-20 hardware fault | ok, motors off only (C3) |

| # | Severity | Finding | Evidence | Fix | Model |
|---|---|---|---|---|---|
| S1 | **high** (bench) | **Started with the drive wheel off the floor, the robot races its drive motor to full command.** That is the balance law doing its job: it pushes harder the faster the wheel turns. The run ends by SF-5 after 0.3 to 1.9 s, at 33 to 52 counts a tick. The same happens when a running robot is lifted. A start is only refused when the robot is more than 3° from upright, so a robot *held upright with its wheel in the air* does start | six single runs "wheel in the air", three "running, then lifted"; `control.c:339` | Bench rule: **never key 1 or the button with the wheel off the floor**; the bench program (G1) must contain no start at all. For later: in the soft start, drive speed above 15 with a still pitch = reason 11 | Opus |
| S2 | **high** | **SF-8's jump rule is nearly dead.** The angle is now integrated from the gyro, so one false sample can move it by at most about 10° (2000 °/s for 5 ms), and the rule asks for more than 10°. A false sample of 976 °/s puts the angle 5° off for seconds and no sensor rule notices; in roll the simulated robot fell (reason 1) | single runs with one false sample: 122 to 976 °/s pass, only full scale trips; `fw_defs.h:109`. Recordings: at most 39 °/s between two samples, 211 °/s at all | Judge the raw gyro: a change of more than 300 °/s between samples = not a sample (use the last rate, count it as missing under C3's 10 % rule) | Opus |
| S3 | medium | **False edges on the sensor's ready line make extra control steps.** The line is a plain input next to 20 kHz motor wiring. Each false edge reads the same sample again as new and turns the angle twice. SF-9 sees only late steps. One false edge in every second tick: fell; one in 4 to 20: angle error 0.6 to 0.9° | `hal_f103.c:218, 258-267`; single runs | Ignore an edge less than 4 ms after the last step and count it; show the count in F2; stop when it is frequent | Opus |
| S4 | low | A start needs a frame within 1.0 s, but nothing says whether it came from the app or from noise: key frames carry no checksum. Accepted by the protocol; noted only | 02-protocol; `proto_parser.c:33` | None now; a checked start command in a later protocol | — |

## 3. Bootloader: trial, confirm, roll back, image check

**Verdict: sound. No way found to start an image that did not pass the signature check at its upload, none to overwrite the confirmed slot or the bootloader, and no
power cut that leaves it without a readable state.** Checked: the decision list against 07-bootloader row by row, the journal's page change, the repeat handling,
"verified" living only in RAM and cleared by begin, data, end, abort and reset, the driver's own address guard, and the hand-over of the reset cause to SF-10.

| # | Severity | Finding | Evidence | Fix | Model |
|---|---|---|---|---|---|
| B1 | **high** (blocks the bench) | **There is no described way to get the first firmware onto the chip.** The bootloader's key is all zeros, so it activates nothing; an empty journal means "wait for an update"; a firmware written straight into slot A through the ROM loader is therefore never started, and the program is linked only for the two slots | `bl_key.h:17`; `bl_decide.c:27, 59-81`; `build_target.py:33`; 07-bootloader "First install" names only the missing write tool | Write the procedure: for the bench a program linked at 0x08000000 without bootloader (with G1); for later: key, bootloader by ROM loader, firmware by Bluetooth as a trial | Opus |
| B2 | medium | **Verification is not timed against the bootloader's 2 s watchdog.** Hashing and the Ed25519 check run in one go without a feed. It passes on the emulated chip, where 2 cycles an instruction are assumed, but the time is not reported anywhere | `bl_proto.c:180-202`; `boot_update.c:17-20`; BUDGET.md has no line for it | Report it in `budget.py`; feed between hash and signature if it takes more than 0.7 s | Sonnet |
| B3 | low | Every start checks the hash, not the signature. That is the specification's choice (an unsigned image cannot become confirmed), but whoever can write flash by the ROM loader can also write the journal | `boot_main.c:13-18` | Say so in 07-bootloader | Sonnet |
| B4 | low | Anyone in Bluetooth range can erase the fallback slot while the bootloader is in update mode (begin needs no signature). The confirmed firmware is safe | `bl_proto.c:119-136` | Say so in 07-bootloader | Sonnet |

