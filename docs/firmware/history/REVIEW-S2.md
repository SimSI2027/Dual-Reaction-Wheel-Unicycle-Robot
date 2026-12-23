# Engineering review of the open-firmware specification (S2)

Reviewed: `docs/firmware-spec/` against itself, against the data pack and against what the Balance Control app really sends and
accepts (its public code). Date 2026-12-14. Clean-room rules kept: nothing of the robot's original program was read.

**Verdict: the specification is good enough to build from. Three errors blocked the design and are fixed in the specification;
seven more findings need the owner's or S3's decision and are built to the most conservative reading meanwhile
([`firmware/QUESTIONS.md`](../../../firmware/QUESTIONS.md)).**

## Changes made to the specification

| # | Where | Change | Why it blocked |
|---|---|---|---|
| 1 | 02-protocol, new PR-16 | Page 4 shows only the flags 1 to 16 | The 1.x app rejects a page 4 that carries a flag it does not know (`UnicycleFirmware.Read`: `flags & ~AllFlags`). With flag 32 to 2048 set it would take firmware 2.0.0 for the stock program: the opposite of "compatible with 1.x" |
| 2 | 04-safety SF-16; 07-bootloader BL-3, BL-4, reset list | The firmware never writes flash. It asks for its confirmation with a request word and a reset; the bootloader writes the record | SF-16 said "flash only by the bootloader's update", BL-3 and BL-4 had the firmware write and even erase boot-state pages. Resolved in favour of the safety rule: the firmware holds no flash-writing code at all, and a test checks that |
| 3 | 04-safety SF-13 | The order in which start-refusal reasons are shown | B6 expects reason 23 and B8 reason 26 with the robot lying down, where reason 20 also applies. Without an order H1, B6 and B8 cannot all pass |

## Findings, ranked

| # | Rank | Finding | Evidence | What S2 did / recommends |
|---|---|---|---|---|
| 1 | high | **1.x app and the new flags** (fixed, change 1). Still open: the 1.x app also rejects a page 4 whose zeros are more than 2° from 3.00 / 1.00, but commands `22`, `23` and ST-3 allow ±3°; and a 2.x app has no Bluetooth way to read flags 32 and up | app code; 02-protocol, 06-storage | Limit zeros to ±2° everywhere. Add a page 5 reached only by a new command (key 8 keeps cycling 1 to 4). Q14 |
| 2 | high | **The bootloader could start an image that never passed the signature check.** The signature is checked only at `end`; step 6 falls back to "the other valid slot", where valid means CRC and hash | 07-bootloader, steps 2 and 6, BL-7 | Built so: a slot is started only if it was confirmed once or is on its one trial; an empty journal means update mode. Needs one sentence in the specification. Q10 |
| 3 | high | **The stop key can be swallowed, and H5 cannot hold as written.** Frames have no common length field, so a broken frame plus the start of the next one can itself be a valid frame. One command byte (`EC`) makes `79 78 EC` + stop key a valid command frame | measured: 9 of 945 980 damaged-frame streams | Built: the five stop bytes in a row always stop, by a second matcher that ignores framing (false stops are the safe side). H5 should say "understood, or the damage and it form another valid frame; the stop key always stops". Q9 |
| 4 | high | **A good update can be thrown away.** Any reset before confirmation (30 s and one Bluetooth frame) marks the trial image bad for good: switching off early, or switching on without the app | 07-bootloader, step 4, BL-4 | Built as specified, with one constant (`BL_MAX_TRIAL_STARTS`). Recommend: roll back at once after a watchdog reset, after the third unconfirmed start otherwise. Q10 |
| 5 | high | **A held key will stutter with today's app.** PR-10 says the app repeats a direction every 0.2 s. It repeats three times, then once a second (`SteadyResend`); the hold is 0.6 s. Result: 0.6 s on, 0.4 s off | app code, `SafetyController.Balance.cs` | Keep 0.6 s (it is a safety rule). Change the app: repeat every 0.4 s to any firmware that shows a version |
| 6 | high | **Long settings frames cannot arrive over classic Bluetooth.** PR-4 gives a frame 0.5 s; byte by byte at 20 ms that is 26 bytes, but frames go up to 34. With Windows' timer (a 20 ms pause is often 31 ms) about 17 bytes fit: the app's own 20-byte page would fail | arithmetic; a test shows 26 pass, 27 fail | Built as specified. Recommend: 0.2 s per gap and 1.5 s overall; safe because the stop no longer depends on framing. Q13 |
| 7 | medium | **Loop delay is under-budgeted.** "Sensor to output under one tick" leaves out the MPU6050's own low-pass delay (2 to 5 ms at useful settings), and the plant's lags were fitted through the old sensor path | 03-control, MPU6050 register map | Add to M1: must also stand with one and with two ticks of extra delay |
| 8 | medium | **Angles are singular where a fallen unicycle lies.** Roll ±90° is the singularity of the chosen angle convention, and a unicycle falls sideways. Pitch gets noisy there, so "still for 2 s" (SF-12) may never be met | CT-2, SF-12 | Built on angles as specified. Recommend stillness from the gyro and the gravity vector. Q4 |
| 9 | medium | **After a watchdog reset: may it start?** SF-10 says the motors stay off; SF-13 has no such check. And the bootloader runs first after every reset, so it must hand the reset cause on, or reason 9 is never seen | SF-10, SF-13, 07 step 7 | Built: starts refused with reason 9 until power-off. The boot-info word carries the reset cause. Q3 |
| 10 | medium | **Do a failed crystal or a silent EEPROM block starts?** The modes table says hardware fault; HW-1 and ST-3 read as "carry on and report" | 03 modes, HW-1, ST-3, SF-20 | Built: both block (reason 27). Q5 |
| 11 | medium | **Bootloader gaps.** No watchdog of its own (erasing a slot takes 1.5 s). "SHA-256 in about 30 ms" needs 64 MHz, not the bare internal oscillator; the signature check takes longer still, so `end` needs busy answers too. Button entry needs the pressed level, which O3 says is taken from power-on. First installation with an empty journal was undefined | 07-bootloader, 09 O3 | Architecture: bootloader watchdog about 2 s, internal oscillator through the PLL, busy during verification, button entry off until O3 is measured, first image goes through a trial like any other |
| 12 | medium | **HW-1 is harder than it reads.** The F103 cannot time the crystal against the internal oscillator directly (the clock-output pin PA8 is flywheel A). At 64 MHz a 20 kHz PWM has 3200 steps, not 3600 | RM0008 | Architecture: RTC clocked from the crystal / 128, timed by a timer on the internal oscillator; commands scaled by 8/9 on the fallback clock |
| 13 | low | SF-8 jump check across pitch ±180°; HW-5 calls both bridge inputs low "coast" (with the bridge enabled it brakes; coast is enable off); the back diagonals turn "as a car does", the app labels them the other way and they were never run | — | Wrapped difference built. Wording for S3. Check the diagonals before U3 |
| 14 | low | R1 cannot replay SF-2, SF-6, SF-9, SF-10: the data pack has no battery, link or step-time columns | data pack format | Stated in the test; those rules are covered by H1 to H3 |

## Top improvements (already in the code unless marked)

1. The stop bytes stop the robot independently of the frame parser.
2. The firmware has no flash-writing code; the bootloader has no motor code; a robot build does not compile while a board value is
   open. All three are checked by the test run, not by review.
3. The watchdog is fed only when every stage of the tick ran once and in order.
4. *(proposed)* Count trial starts and use the reset cause, so that a power cycle does not discard a good update.
5. *(proposed)* Frame time limit per gap; extra-delay model test; stillness without Euler angles; page 5 for the new flags.

## Terminology

**What the robot is.** A **reaction-wheel unicycle robot**: a single-wheel inverted-pendulum robot with one driven ground wheel and
two reaction wheels. "Unicycle" is right. It names the ground contact, one wheel, and is the established term for this class of
robot. The two rotors never touch the floor, so they do not make it a three-wheeler.

**What the two wheels are.** **Reaction wheels.** The test is what the controller uses:

| Term | Meaning | Here |
|---|---|---|
| reaction wheel | a motor-driven rotor whose *acceleration* puts an equal and opposite torque on the body; rests near zero speed; its speed is a limited reserve (saturation) | **yes**: "the difference of their accelerations pushes the body sideways", speeds are steered back to zero, the speed stops are saturation limits |
| inertia wheel | the same thing in the control literature ("inertia wheel pendulum") | acceptable synonym |
| flywheel | a rotor that stores energy or smooths speed, at high and roughly constant speed | colloquial here and misleading: it suggests gyroscopic stabilisation, which this robot does not use |
| momentum wheel | runs at a high constant speed for gyroscopic stiffness | wrong |
| control-moment gyroscope | a spinning rotor tilted by a gimbal | wrong |

**Which actuator controls which axis.**

| Axis | What it is on the robot | Actuator | Principle |
|---|---|---|---|
| pitch | front-to-back balance, and travel | the drive wheel | wheeled inverted pendulum: the wheel moves the contact point under the centre of mass |
| roll | sideways balance | both reaction wheels, **differential** torque (A − B in the data pack's signs) | reaction torque about the roll axis |
| yaw | heading | both reaction wheels, **common** torque (A + B) | reaction torque about the vertical, working against the tyre's friction on the floor |

The wheels are inclined (about 30° by the hardware notes) so that each one's torque has a roll part and a yaw part; opposite
commands add up in one axis and cancel in the other. Yaw has no restoring force and the wheels saturate, which is why a long turn must
be bursts with pauses in which the wheels slow down against floor friction: in engineering terms, **momentum desaturation**.

**Recommended wording.**

- First mention: "a self-balancing **reaction-wheel unicycle robot**: one driven wheel balances it in pitch and moves it; two
  inclined reaction wheels balance it in roll (differential torque) and turn it in yaw (common torque)". After that: "the unicycle".
- Documents and app: **"reaction wheel A / B"** instead of "flywheel A / B"; "reaction-wheel speed limit" instead of "flywheel too
  fast"; "differential speed (A − B) / 2, the roll channel" and "common speed (A + B) / 2, the yaw channel" instead of "opposed" and
  "common".
- Keep `fly_a`, `fly_b`, "flywheel units" and the status-line letters as they are: they are data and protocol names, and changing
  them breaks the data pack and the 1.x interface. One glossary line covers it: "flywheel (name in data columns) = reaction wheel".
- Axes: always roll, pitch, yaw, with the plain word once in brackets: roll (sideways), pitch (front to back), yaw (heading).
- The bike's single rotor is a reaction wheel too; the same word serves both robots.
