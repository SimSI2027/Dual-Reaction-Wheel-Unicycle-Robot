# The bench session, step by step

How the 14 open values of the board are measured on the robot, with the **bench program**. It is not the balance firmware: it holds no control law, no
start, no key frames and no button. It comes in two builds:

| Build | Can | Cannot |
|---|---|---|
| `bench_look.bin` | show the sensor, the encoders, the battery, the step time; look for the EEPROM | switch a motor on: the code for it is not linked in |
| `bench_push.bin` | the same, and give **one** motor **one** push of 50 to 500 ms per confirmed command | balance, run on, push two motors at once, push harder than 300 (reaction wheels) or 800 (drive) |

**Nothing in this guide is approved by being written here.** Writing the robot's flash, and typing to it over Bluetooth, each need the owner's explicit approval on the
day. The tools of this repository cannot write flash.

**Bench day 1 was 2026-12-16**: parts B to G were done, 11 values measured ([09-open-points](../firmware-spec/09-open-points.md)). Its sensor-delay test was not valid. What is left has its own plan: [BENCH-DAY-2](history/BENCH-DAY-2.md).

## Rules for the whole session

1. The owner stands at the power switch. It is the only stop that always works.
2. The robot lies on its back on a mat, wheels free to turn. Nobody touches a reaction wheel while the battery is on.
3. **Battery off whenever the chip is being read or written**: in the ROM loader the motor pins float.
4. USB also feeds the board. "Off" means switch off **and** USB out.
5. Nothing is ever typed into the USB port. Commands go over Bluetooth.
6. **Never start the balance firmware with the drive wheel off the floor.** The balance law races a wheel that has no grip. The firmware now stops such a start by
   itself (SF-21, about 0.3 s, at most 2 s), but that is a backup.
7. One step at a time. If something moves that should not: switch off, USB out, stop for the day, write it down.
8. **A balancing robot is stopped with Space (in the app) or by saying "stop" to whoever sits at the PC, never by grabbing it.** Held loosely between the hands it may simply go on balancing, with its
   wheels running (question Q32). The bench program cannot balance; this is for the old firmware and for every later day with the open one. If Space does not stop it: hands off, power switch as soon as it is down.

## A. Before the day (no robot)

| # | Do | Good when |
|---|---|---|
| A0 | `python -m pip install -r firmware/requirements-tools.txt` (the compiler's version is pinned there) | |
| A1 | `python firmware/scripts/host_tests.py` | ALL PASSED |
| A2 | `python firmware/scripts/build_target.py --bench` | two files in `firmware/build/target/`, with their SHA-256. Both sums must be those below |
| A3 | Find the two files that bring the robot back: the read-out of the **original program** and the image of the **firmware on it now** (both private, on the owner's PC) | both are 262,144 bytes or known to be shorter images |
| A4 | Compare the original program's two read-outs: `python firmware/scripts/same_image.py --whole <one> <other>` | "the same", and the sum equals the one noted when it was made |
| A5 | Have ready: tape, pen, ruler, multimeter, mat, a second person if possible | |

**The bench program of 2026-12-16, second build** (S13: the angle sensor's clock at its 400 kHz limit, Q35; nothing else changed). The sums of bench day 1's build, `5f1cb440…` and `c2271be1…`, are no longer right:

| File | Bytes | SHA-256 |
|---|---|---|
| `bench_look.bin` | 23,704 | `d4a6c16462f5a7f1307eda9354b7c09a0b0580d9bb5ac2a7a9bdc89d51a4fe61` |
| `bench_push.bin` | 24,412 | `261ae17576866f1a98cd3a16f9cf1085b59a62751466b6aa1e8fdcd7cb2f5a2d` |

Another sum means another compiler or changed sources: find out which before anything is written to the chip. Board values entered in `board_config.h` do not change the sums: the bench programs are built without them (S13).

## B. With the firmware that is on the robot now (listen only)

Only `stm32bc uni monitor <port>`, which never writes. The marks made here carry the signs of all recordings over to the new firmware.

| # | Do | Write down |
|---|---|---|
| B1 | Robot on its back, switch on, monitor on | |
| B2 | Hold it upright. Lean it until **pitch grows**. Tape "FORWARD" on that side | which side it is |
| B3 | Upright again. Lean it until **roll grows**. Tape "LEFT" on that side | check: seen from behind (FORWARD away from you) this is your left |
| B4 | Lay it down. Turn wheel A slowly by hand so that its speed reads **positive**. Tape an arrow that way | |
| B5 | The same for wheel B | |
| B6 | Roll it on its drive wheel towards FORWARD | drive speed positive or not |
| B7 | Measure the drive wheel's radius and the sensor's height above the floor with the robot upright | `BOARD_WHEEL_RADIUS_MM`, `BOARD_IMU_HEIGHT_MM` |
| B8 | Switch off, USB out | |

If B3 comes out on the right, stop: then the frame of the recordings is understood wrongly, and every sign below would be too.

## C. The drivers with the chip silent (decides whether a reset is safe)

| # | Do | Good when |
|---|---|---|
| C1 | Switch off. Meter on PB14 (reaction wheels' enable) against ground | |
| C2 | Hold the RST button down | |
| C3 | Switch the battery on, RST still held, for 5 s | **no wheel moves** |
| C4 | Read the meter: level of PB14 with every pin an input | noted |
| C5 | The same on PB15 (drive enable) | low: the board pulls it down |
| C6 | Switch off, then let RST go | |

A wheel that moves in C3 means a reset in the middle of a run is not safe on this board. Then the session ends here, and the firmware needs a hardware answer first.

## D. Read the chip once more, then write the first build

Battery **off** in all of D, USB in, robot lying down.

| # | Do | Good when |
|---|---|---|
| D1 | `stm32bc dump <CH340 port> --id-only` | chip 0x414. If it does not answer, use `--sequence auto`; on 2026-12-14 the toolkit's first reset pattern was the one that worked |
| D2 | `stm32bc dump <CH340 port> --sequence auto` (reads twice, compares) | both reads equal, 262,144 bytes |
| D3 | `same_image.py <image of the firmware on it now> <this read-out>` | the same: the file that brings today's state back is proven |
| D4 | **Approval of this one write by the owner, in words** | |
| D5 | Write `bench_look.bin` to **0x08000000** with the owner's write tool (private, locked by default; used on 2026-12-14). Settings: erase first; no option bytes; no read or write protection | the tool reads back what it wrote |
| D6 | Leave the ROM loader: BOOT0 low, reset. Read once more as in D2 and `same_image.py bench_look.bin <read-out>` | the same |

Why straight to 0x08000000: the bench program is linked for the start of the flash and needs neither bootloader, signature nor key. Writing it removes whatever was there.
**The EEPROM is not touched** by any of this, and the bench program only reads it.

## E. Look (build `bench_look.bin`)

USB in, battery off until E12. Open a terminal on the robot's paired outgoing Bluetooth port, 9600 baud, line ending CR or LF (owner's approval: this is outside the toolkit's whitelist). For
the fast live line, listen on USB at 115200 as well (listen only). Every answer that starts with `#define` goes into `firmware/board/board_config.h` as it stands.

| # | Do | Type | Good when |
|---|---|---|---|
| E1 | Read the greeting | `?` | "build LOOK"; no line with FAULT, and none that the watchdog reset it |
| E2 | Switch off and on (USB out and in) ten times, meter on PB14 and PB15 | | nothing moves, both levels stay as in C |
| E3 | Hold it upright, still | `up` | "Upright noted" |
| E4 | Lean it 30 to 60° to the mark FORWARD, hold | `forward` | "Forward noted" |
| E5 | Upright, then lean it as far to the mark LEFT, hold | `left` | four `#define BOARD_IMU_…` lines |
| E6 | Lay it down | `zero` | |
| E7 | Turn wheel A one full turn along its arrow | `turn a` | `BOARD_FLY_A_ENCODER_SIGN` |
| E8 | `zero`, then the same with wheel B | `turn b` | `BOARD_FLY_B_ENCODER_SIGN` |
| E9 | `zero`, then roll the drive wheel five full turns **forward** | `roll 5` | `BOARD_DRIVE_ENCODER_SIGN`, `BOARD_DRIVE_COUNTS_PER_TURN`. Do it twice: within 1 % |
| E10 | Look for the settings memory | `eeprom` | an answer at 80, or "No EEPROM answers" (O2 closed either way) |
| E11 | Leave it alone for 30 minutes | `zero` … `stats` | missed samples 0 or a handful; false edges noted; steps 4,800 to 5,200 µs apart. Note the live line's three gyro values and its temperature ("C") at the start and at the end: the heading's repair (S11) reckons with at most 0.3 °/s a degree |
| E12 | Battery on, still no motor code. Compare the voltage with the meter | `stats` | within 0.1 V; nothing moves |
| E13 | Ask for everything found | `board` | only the enable level, the two directions and the drive channel are still `BOARD_OPEN` |
| E14 | Switch off, USB stays in | | |

Repeat E3 to E5 once. If the two results differ, the marks or the poses are wrong.

## F. Push (build `bench_push.bin`)

Write it as in D4 to D6: **a second approval**, battery off, read back and compared. Then do E3 to E9 again (the program remembers nothing), and only then:

| # | Do | Type | Good when |
|---|---|---|---|
| F1 | Battery still **off**: a dry run | `enable 1`, then `pulse a 1 150` | "READY … go NN" |
| F2 | Send the number it names, within 10 s | `go NN` | "this was a dry run" |
| F3 | Press any key during a longer dry run (`pulse a 1 150 500`) | any key | "stopped by a received key" |
| F4 | Hands off. Battery **on** | | nothing moves |
| F5 | First push, wheel A | `pulse a 1 150`, `go NN` | it turns a little. "It did not turn": go to F6 |
| F6 | Only if it did not turn | `enable 0`, then F5 again | one of the two levels works |
| F7 | Same push at 300 | `pulse a 1 300`, `go NN` | `BOARD_FLY_ENABLE_ACTIVE`, `BOARD_FLY_A_DIR_POSITIVE` |
| F8 | The other direction | `pulse a 0 300`, `go NN` | the same two values again |
| F9 | Wheel B | `pulse b 1 300`, then `pulse b 0 300` | `BOARD_FLY_B_DIR_POSITIVE`, the same both times |
| F10 | Drive wheel, in steps until it turns | `pulse d 1 400`, then 500, 600 … at most 800 | `BOARD_DRIVE_FWD_IS_CH1`. "At most 100 more" means: a step counts only once it really ran with the battery on |
| F11 | The other direction, same power | `pulse d 0 …` | the same value again. If it says "It did not turn", 100 more, as it asks |
| F12 | **Sensor delay**: put it so that the body can rock a little. Eight pushes, A and B, both directions, 400 ms | `delay clear`, then `pulse a 1 300 400` … | |
| F13 | ~~Read it with `delay`~~ *(S13)* | | **Its answer does not count**: if the body swings or bounces it is wrong, and a slow swing makes a late sensor look GOOD. `sensor_delay.py` on the USB recording decides; `push_runner.py` does the pushes and asks it by itself: [BENCH-DAY-3](history/BENCH-DAY-3.md), step 2 |
| F14 | Everything found | `board` | no `BOARD_OPEN` left |
| F15 | Battery **off** | | |

Each push ends by itself after its time (counted in sensor samples **and** on the chip's own clock, so a slow sensor does not lengthen it), on any received byte, when the sensor goes silent, when a wheel is too fast or when the body turns too fast. After each there is one second of rest.

**"The watchdog reset this program"**: no more pushes until the power was off (switch off **and** USB out). The RST button does not lift that. If it happens twice, stop for the day and write down what was done before it.

**If a wheel keeps turning under power after its time: switch off.** Then nothing further on this day.

## G. Back, or on

**Back** (the normal end of the day):

| # | Do | Good when |
|---|---|---|
| G1 | Battery off, USB in, robot lying down, the owner's approval of this write | |
| G2 | Write the image of the firmware that was on it this morning to 0x08000000, all of it, as in D5 | |
| G3 | Read out, `same_image.py <that image> <read-out>` | the same |
| G4 | Reset, then `stm32bc uni monitor` | the old version and its four pages of gains |

The original program goes back the same way; that was proven on 2026-12-14, all 262,144 bytes equal. The 17 settings in the EEPROM are not in any flash backup, and nothing here writes them.

**On to the open firmware** (another day, its own approvals):

1. The values still open go in with `fill_and_build.py` ([BENCH-DAY-4](history/BENCH-DAY-4.md)), which checks them and builds. The sensor's delay is computed, not measured (F2).
2. The owner makes a signing key (`pack_image.py keygen`, kept off this repository) and puts its public half into the bootloader before it is built.
3. The bootloader is written to 0x08000000 through the ROM loader, like the bench program. It finds no firmware, so it waits for an update and cannot move a motor.
4. The signed firmware goes over Bluetooth into slot A as an update ([07-bootloader](../firmware-spec/07-bootloader.md)); it runs on trial and confirms itself lying down.
   No program that sends it exists yet ([APP-CHANGES](APP-CHANGES.md)): that is work to do before that day.
5. Then B1 to B12 of [08-acceptance](../firmware-spec/08-acceptance.md), then, upright and **on the floor**, U1.

## What to write down

For every step: time, what was typed, the answer, what moved. Keep the USB recording of the pushes (lines starting with `T`: tick, gyro x y z, wheel A, B, drive).
