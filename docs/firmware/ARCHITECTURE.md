# Open firmware 2.0.0: architecture

How the firmware and its update bootloader are built, as decided in S2. The specification says *what* (`docs/firmware-spec/`); this
says *where and how*. Status of each part: **done** (written and tested in S2), **skeleton** (interface fixed, body owed),
**owed** (see [WORKPLAN.md](WORKPLAN.md)).

## 1. Principles

1. **Safety is a small core that the rest cannot go around.** One supervisor owns the mode; one gate is the only way from the
   control law to the motor pins; one function writes those pins. A bug in control, attitude or telemetry cannot switch a motor on.
2. **Portable core, thin hardware layer.** Everything that decides anything is plain C11 with integers (floats only in attitude
   and control), no heap, no hardware. The same files run on the PC under test and on the robot (AT-1).
3. **Properties are enforced by structure and checked by the test run**, not left to review: the firmware has no flash-writing
   code, the bootloader has no motor code, a robot build does not compile while a board value is unknown.
4. **Conservative where the specification is open**, with the question written down (`firmware/QUESTIONS.md`).
5. Register-level hardware code, our own start-up and handler names, no vendor library (CLEANROOM.md).

## 2. Folders

```
firmware/
  core/      portable firmware logic              fw_defs.h  crc  sf_run  supervisor  proto_parser  joystick   (done)
                                                  fw_tick  modules.h                                           (skeleton)
                                                  settings  attitude  control  commands  telemetry  storage    (owed)
  boot/      update bootloader, portable logic    bl_layout.h  sha256  bl_image  bl_journal  bl_decide         (done)
                                                  boot_main                                                    (skeleton)
                                                  bl_proto  ed25519  boot_hal                                  (owed)
  board/     board_config.h: the one file that knows the board, open points marked                             (done)
  hal/       hal.h: what the firmware needs from the board                                                     (skeleton)
             stm32f1/: register-level implementation, start-up, link scripts                                  (owed)
  app/       main.c: start order, tick handler, main loop                                                      (skeleton)
  tests/     host/ unit tests (H), replay/ data-pack replay (R), model/ plant-model tests (M, owed)
  scripts/   host_tests.py (build and run everything), privacy_scan.py (before every commit)
  QUESTIONS.md  PROVENANCE.md  THIRD-PARTY.md
```

Dependencies go one way: `app` → `core` → nothing; `app` → `hal` → `board`; `boot` → `core/crc` only. `core` never includes
`hal.h` or `board_config.h`. `boot` never includes `hal.h` or `supervisor.h`.

## 3. Modules

| Module | Does | Requirement | Status |
|---|---|---|---|
| `sf_run` | the rules while the motors are on; the soft-start phase | SF-1 to SF-5, SF-8, SF-9, SF-14, CT-13 | done; H1, H3, R1 |
| `supervisor` | mode, start checks, fault hold, dead-man, held direction, button, write and update gates, output gate, watchdog flow and lockout | SF-6, SF-7, SF-10 to SF-13, SF-16 to SF-20, CT-1 | done; H1, H2 |
| `proto_parser` | bytes to frames; the independent stop matcher | PR-3 to PR-8, SF-15, SF-17 | done; H5 |
| `joystick` | angle to drive target and turn | PR-9 | done; H2 |
| `crc` | CRC-8, CRC-16, CRC-32 | 02, 06, 07 | done |
| `fw_tick` | one control step in the order of TM-2, hardware-free | TM-2, AT-1, AT-2 | done; `test_tick` |
| `settings` | 15 gains with bounds, zeros, features | CT-16, CT-17 | done; `test_settings` |
| `commands` | what each frame does and when it is refused; page shown; flag 128 | 02-protocol tables, PR-11, PR-12 | done; `test_commands` |
| `telemetry`, status line | F1, F2, F3; the Bluetooth line | PR-13 to PR-16 | done; H8, H9 |
| `attitude` | roll, pitch, heading from raw gyro and accelerometer | CT-2 to CT-4, HW-6 | owed T5 |
| `control` | balance, drive, heading hold, turns as bursts, balance point, calibration | CT-5 to CT-15 | owed T6 |
| `storage` | EEPROM record, two slots, save | ST-1 to ST-5 | done; H6 |
| `bl_image` | header, vectors, SHA-256, signature gate | 07 header, step 6, BL-7 | done; H7 |
| `bl_journal` | boot state as a journal in two flash pages | BL-3 | done; H7 |
| `bl_decide` | the decision at a reset; state changes of `begin`, `activate`, confirm | 07 "At every reset", BL-4, BL-6 | done; H7 |
| `bl_proto` | the update protocol | BL-5 to BL-8 | owed T8 |
| Ed25519, `bl_verify` | signature verification (Monocypher, unchanged) | BL-7 | done; H7 |
| `update`, `boot_info` | command `50`, trial confirmation, what the bootloader passes on | BL-4, SF-19 | done; H7 |
| `hal/stm32f1/` `imu`, `eeprom`, `i2c_soft` | sensor and EEPROM drivers over an I2C call | HW-6, ST-2 | done; `test_drivers` |
| hardware layer | clocks, pins, timers, links, I2C2, watchdog, flash (bootloader only) | 01-hardware, 05-timing | owed T10, T12 |

Interfaces of the owed modules are fixed in `core/modules.h` and `hal/hal.h`.

## 4. Contexts and scheduling

No RTOS: two contexts and three interrupt levels.

| Context | Runs | May |
|---|---|---|
| **Tick** (interrupt, priority 2) | every 5 ms on the sensor's data-ready edge; by the 1 kHz timer if 6 ms pass without one, with `sample_new` false | everything in §5; never blocks, never formats text |
| **Main loop** | all the time, each pass under 2 ms (TM-5) | status line, one step of a save, LED, update and confirmation requests |
| Bluetooth receive | DMA into a ring buffer (no interrupt), or interrupt priority 1 | store bytes, count overflows |
| 1 kHz timer (priority 3) | millisecond clock, missing-sample check | start a tick without a sample |

Shared data: the main loop reads what the tick writes through one snapshot copied with the tick interrupt masked for a few
instructions; the main loop hands requests to the tick only through `sup_begin_write` / `sup_end_write` and the command module's
request fields. The tick never waits for the main loop.

## 5. The tick and its time

Order (TM-2), as written in `core/fw_tick.c`:

| # | Stage | Budget (05-timing) | S2 estimate for the parts that exist |
|---|---|---|---|
| 1 | bytes → parser → commands; raw stop; button | 0.05 ms | parser: under 150 instructions a byte, 10 bytes a tick at most: about 0.02 ms |
| 2 | sensor read (hardware layer, before the step) | 0.5 ms bit-banged | owed |
| 3 | attitude | 0.3 ms | owed |
| 4 | encoders, battery | 0.02 ms | — |
| 5 | **safety** (`sup_step`) | 0.05 ms | about 400 instructions: 0.01 ms; in the tick of a start request 100 history samples more: 0.03 ms |
| 6 | control | 0.3 ms | owed |
| 7 | **output gate**, pins | — | 20 instructions |
| 8 | USB frame | 0.1 ms | owed |
| 9 | watchdog, only after stages 1, 5, 6, 7 ran once and in order | — | — |
| | **Total** | **2.0 ms at most** | to be measured (T14 by instruction counts, B7 on the robot) |

A stop frame, the raw stop bytes, the button and every rule act in stage 5 and reach the pins in stage 7 of the same tick (TM-3,
SF-17). RAM of the safety core: supervisor about 0.5 KB (the last 0.5 s of angles), parser 0.1 KB.

## 6. State machine

Owner: `supervisor.c`. The mode byte is the one in F2.

| Your word | Mode | Motors | How it is entered |
|---|---|---|---|
| disarmed | 0 Off | off | power-on; a stop by the user; fault hold released |
| arming | — | off | not a state: the start checks of SF-13 run in the tick of the start request, and the request is taken or refused there, with a reason and an F3 event |
| soft start | 1 Starting | on, limited | a start that passed every check. Authority ramps 0 to 100 % in 0.25 s; the opposed wheel speed is bounded until the body answers |
| balancing | 2 Running | on | the body answered: roll moved 0.35°, or the opposed speed stayed under 15 for 0.5 s |
| fault | 3 Fault hold | off | any rule tripped (reason set, F3 event). Left only after 2 s of stillness; a start in between is refused with the fault's reason |
| fault | 4 Hardware fault | off | sensor or clock failed at power-on, or the sensor went silent with the motors off. Left only by power-off. A silent EEPROM is only a warning (flags 2 and 256, no saving) |

| From | To | When |
|---|---|---|
| Off | Starting | start by key 1, command or button, and none of: held fault, 27, watchdog reset since power-on (9), 28, 25, 24, 26, 23, 20, 21, 22 |
| Starting | Running | the body answered |
| Starting | Fault hold | held start (reason 11): no answer in 2.0 s, or opposed speed 35 within 1 s with roll still; or any rule below |
| Starting, Running | Fault hold | SF-1 tilt, SF-2 battery, SF-3 / SF-4 wheel speed or command, SF-5 drive, SF-6 dead-man, SF-8 sensor, SF-9 late step |
| Starting, Running | Off | stop: key 2, the five stop bytes anywhere in the stream, the stop of a command, a button click |
| Fault hold | Off | body within 1° and wheels below 3 for 2 s |
| Off, Fault hold | Hardware fault | more than 10 % of the sensor samples late in a second |

Order inside one tick: stop, release of a fault hold, start, rules. So a stop beats a start that arrives in the same tick, and a
rule can trip in the very tick of a start.

## 7. Rules of the structure

| Rule | Enforced by |
|---|---|
| Motors move only in Starting and Running (CT-1, SF-11) | `sup_gate_outputs()` zeroes everything otherwise; `hal_write_motors()` is called in one place, with the gate's output; test run greps for other callers |
| No setting weakens a safety rule (CT-16) | thresholds are constants in `fw_defs.h`; the supervisor reads no gain |
| The firmware writes no flash, no option bytes (SF-16, HW-10) | `hal.h` has no such function; the test run fails if firmware sources name one |
| The bootloader cannot move a motor (BL-2, SF-19) | it links neither `hal.h` nor the supervisor; test run checks; its hardware layer has only the safe state |
| EEPROM writes and update entry only lying still with the motors off (SF-16, SF-19) | `sup_begin_write()`, `sup_may_enter_update()`; a start is refused (25) until `sup_end_write()` |
| The watchdog is fed only by a complete step (SF-10) | `sup_flow_mark()` / `sup_watchdog_may_feed()` |
| Safe state first (HW-9) | `hal_safe_state()` is the first statement of both `main()`s |

## 8. Board configuration

`firmware/board/board_config.h` holds every pin, timer, level and dimension, and nothing else does. 14 values are still open
(O3 to O6 of the open points) and carry the placeholder `BOARD_OPEN`. Defining `FW_ROBOT_BUILD` with any of them open is a
compile error. Until O3 is measured, "motors off" on real hardware can only mean "leave the pins as inputs", which is the reset
state: so no code may run on the robot before bench tests B1 and B3 have filled in the levels.

## 9. Across a reset: backup registers

They survive a reset, not a power cut. Three 16-bit words:

| Register | Written by | Read by | Content |
|---|---|---|---|
| 1 request | firmware | bootloader, which clears it at once | 0; `0x5550` stay in update mode (command `50`); `0x4F4B` the trial image confirms itself (BL-4) |
| 2 boot info | bootloader, before it starts an image | firmware | slot, "on trial", "rolled back", and the reset cause the bootloader read from the reset flags before clearing them |
| 3 watchdog count | firmware | firmware | resets by the watchdog since power-on, saturating (F2). Not 0: every start refused with reason 9; cleared only by a power-on reset (SF-10) |

## 10. Update bootloader

### Memory map

| Region | Addresses | Size | Written by |
|---|---|---|---|
| Bootloader | 0x0800 0000 to 0x0800 7FFF | 32 KB | the ROM loader only (never by itself) |
| Boot state: journal, two pages | 0x0800 8000 to 0x0800 8FFF | 4 KB | the bootloader only |
| Slot A: 512-byte header, then the image | 0x0800 9000 to 0x0802 47FF | 110 KB | the bootloader, during an update of slot A |
| Slot B | 0x0802 4800 to 0x0803 FFFF | 110 KB | the bootloader, during an update of slot B |

Images run in place: each release is linked twice (vector table at slot start + 0x200) and the updater sends the build for the slot
that is not confirmed. The bootloader's flash driver refuses every address outside the boot-state pages and the slot named in
`begin` (BL-6).

### Boot state

A journal of 16-byte records (`bl_journal.h`): sequence number, confirmed slot, slot on trial, how often it was started, two flags
per slot (bad; never confirmed), CRC-16. The newest record with a correct CRC is the state. Writing appends; a record that will not
take the write is skipped; a full page is changed by erase-other, write, erase-full. Tested with the power cut after every flash
operation: the state read afterwards is the old one or the new one.

### At every reset (`bl_decide.c`)

1. Safe state. Read the journal, the request word (cleared at once), the button.
2. Confirm word and a slot that was started on trial: it becomes the confirmed slot.
3. Update word or button: update mode.
4. A slot on trial, started fewer than three times (a watchdog reset after a start ends the trial at once), image good: count the start
   **on flash first**, then start it, marked as trial.
5. A slot on trial whose starts are used up, or with a bad image: it did not confirm itself. Mark it bad, clear the trial, note
   "rolled back".
6. The confirmed slot, if its image checks (header CRC, magic, format, size, slot address, vectors inside RAM and the image,
   SHA-256). If not: mark it bad and start the other slot only if that one was confirmed once.
7. Nothing startable: update mode. An image that was only uploaded is never started except through its one trial.

### Update, verification, rollback

| Step | Who | What happens | If power fails here |
|---|---|---|---|
| command `50` | firmware | only with the motors off, lying still 2 s: request word, reset | nothing changed |
| `begin` slot | bootloader | refuses the confirmed slot; journal: slot "never confirmed", any trial of it ended; **then** erase | the slot is invalid and marked; the confirmed slot starts |
| `data` | bootloader | in order only; a repeat is acknowledged, a gap refused; written, read back | as above |
| `end` | bootloader | image check as in 6, then the Ed25519 signature over header bytes 0 to 55 by the built-in key. No key built in: every image fails | as above |
| `activate` | bootloader | only for the slot verified in this session; journal: on trial; reset | either not yet on trial, or on trial |
| trial starts | bootloader, firmware | started as trial, three times at most; the firmware shows flag 1024 and refuses starts (reason 28) | the start was counted: the next reset is the next try |
| confirmation | firmware, then bootloader | self-test passed, 30 s without watchdog reset, one valid Bluetooth frame, lying still: confirm word, reset; the bootloader writes "confirmed" | not confirmed: rolled back at the next reset |
| fourth reset, or a watchdog reset | bootloader | rollback: trial slot bad, the confirmed slot starts, flag 2048 | the journal write is atomic: old or new state |

Recovery beyond all of this: the ROM loader over USB, which neither program can disable (HW-10, BL-9).

Bootloader details fixed here: it runs from the internal oscillator through the PLL (hash and signature in reasonable time); it has
its own watchdog of about 2 s, which the firmware re-programs to 50 ms; it answers busy during erase and during verification; its
button entry: pressed = low by the schematic; Bluetooth receive goes by DMA so that a page erase loses no byte.

## 11. Build and tests

```
python firmware/scripts/host_tests.py              # source rules, skeleton compile, H tests, replay R1
python firmware/scripts/host_tests.py --sanitize   # the same under address and undefined-behaviour sanitizers (gcc, clang)
python firmware/scripts/privacy_scan.py            # before every commit (CLEANROOM.md)
```

The compiler is `$CC`, gcc, clang, or `zig cc` from the Python package `ziglang`. CI runs both lines on Linux with gcc and clang.
The robot build (arm-none-eabi-gcc, three link scripts: bootloader, slot A, slot B) is owed (T10, T12).

## 12. For whoever writes the rest

- Read `docs/firmware-spec/CLEANROOM.md` first. Tests before code. Every source file starts with the licence line and the SPDX line.
- Do not change `fw_defs.h`, `sf_run`, `supervisor`, `proto_parser`, `bl_image`, `bl_journal`, `bl_decide` or their tests without
  saying so in the commit message: those go back to review.
- New modules keep to `modules.h` and `hal.h`. If an interface must change, change it there, in its own commit, with the reason.
- Where the specification is unclear: `firmware/QUESTIONS.md` and the conservative reading. Never fill a gap from memory of any program.
- No robot, no connection, no flashing. Nothing in S2 or S3 needs one.
