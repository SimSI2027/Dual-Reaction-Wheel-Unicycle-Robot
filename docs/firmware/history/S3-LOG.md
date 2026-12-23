# S3 log: the Sonnet tasks of the work plan and the groundwork for the control law

Running log of session S3 (from 2026-12-14), newest entry last. Clean-room rules: [CLEANROOM.md](../../firmware-spec/CLEANROOM.md).
Branch `cleanroom/fw2-framework`. No robot, no connection, no flashing.

## Start

- Same clone as S2: no `.local/`; the only ignored folder is the build output `firmware/build/`.
- Compiler: `zig cc` from the Python package `ziglang`, installed again outside the clone.
- Baseline before any change: all host tests and replay R1 (30 of 30) pass.

## Step 1: sync with `main`

- Merged `origin/main` (spec changes: EEPROM bus, board facts, owner's decisions). One conflict, the ledger: both kept, main's
  newer status first.
- **Decision**: the decisions change the safety core (`supervisor`, `proto_parser`, `bl_decide`), which work-plan rule 5 keeps
  closed to the tasks. The owner's order for this session asks for exactly these changes, so they were made, tests first, and are
  named here for the next review.
- Q3: the watchdog count in backup register 3 is the lockout; `sup_watchdog_count()` clears it only on a power-on reset.
- Q5: a silent EEPROM blocks nothing (flags 2 and 256); saving is refused (`sup_may_save()`). Sensor and crystal still block.
- Q10: three trial starts, one if the watchdog fired after a start. `bl_decide_in_t` has `reset_by_watchdog`.
- Q13: 0.2 s between bytes and 1.5 s a frame.
- Q14: page 5 is part of the command and status-line modules (tasks T2, T3 below).
- Board table: the schematic's and the program's facts entered; 14 values open, checked by a new test; the test run also checks
  that a robot build still does not compile.
- Changed tests (the requirement changed, nothing was loosened to make code pass): the start checks with a silent EEPROM, the
  parser's time limits, the bootloader's trial starts.
- Specification: written down what was built (no valid application: the bootloader waits; only a confirmed slot is a fallback),
  and reason 9 added to SF-13's order where SF-10 puts it.
- **Decision**: the button is pressed = low by the schematic, so the bootloader's button entry is no longer kept off.

## T1 settings (done)

- `core/settings.c`, `docs/firmware/GAINS.md`, `test_settings` (155 checks).
- **Decision**: the slot meanings (roll, pitch/drive, heading/turns) are chosen now so that commands, telemetry and storage have
  something real to carry; values and bounds are placeholders for T6.
- `modules.h` gained `settings_init`, `settings_bounds`, `settings_set_features`, `settings_factory`, `settings_apply`.
- Zeros limited to ±2° as the work plan says, although the command table allows ±3°: question Q18, for the owner.

## T2 commands (done)

- `core/commands.c`, `test_commands` (985 checks): every row of the key, joystick, short-command, command and settings-frame
  tables, taken and refused. The case "stop in the first tick, through `fw_tick`" needs telemetry to link and comes with T3.
- **Decisions**: flag 128 is cleared by a command, `C1`/`C2` or settings frame that is taken, not by keys or the stick (the app
  repeats the stick, the flag would vanish at once). A refused `C1`/`C2` raises it; unknown short commands (`C3` too) are ignored
  without it. Commands `11`, `20`, `24`, `60` need argument 0. Command `24` is refused if the estimate lies outside the zero range.
  Command `30` is refused while a taken save is pending and for 10 s after it (ST-4).
- `modules.h` gained the control queries the command table needs (`control_turning`, `control_calibrating`,
  `control_balance_point`), the save and reset requests and the event queue of the command module.

## T3 status line and telemetry (done)

- `core/telemetry.c`, `core/status_line.c`; `fw_tick.c` now links and runs: it feeds them, forwards the F3 events and keeps a
  status snapshot for the main loop (`fw_status`).
- Tests: `test_telemetry` (layouts, sums, rates), `test_status` (11 lines, checked against the app's pattern by the runner),
  the data pack's `prep/extract.py` decodes our F1 frames unchanged (H9), `test_tick` (whole tick: stop in the first tick, T2's
  missing case).
- **Stand-ins** for the attitude filter and the control law live in `tests/stub/`, so that the tick can run. They are not
  firmware; T5 and T6 replace them.
- **Decisions**: F2 takes its tick even if an event waits; events at most five in any 200-tick window; the queue holds 16 and
  drops the newest. The status line ends in CR LF (PR-13 allows it). `control_out_t` gained events 4 to 6 for turns and
  calibration.

## T7 storage (done)

- `core/storage.c` / `.h`, `test_storage` (H6): record, every single-bit damage rejected, bounds, newer slot with wrapping
  numbers, saves alternating, a power cut after each of the 64 bytes over three histories and three states of the byte in flight,
  nothing written outside 96 to 223. The tick test runs command `30` end to end (starts refused with 25 meanwhile, event, flags).
- The save writes one 8-byte chunk a call and reads back one chunk a call, so a main-loop pass stays under 2 ms (TM-5).
- `fw_tick.h` gained `fw_apply_stored`, `fw_take_save_request`, `fw_save_begin`, `fw_save_step`; `app/main.c` uses them.
- **Decisions**: flag 4 compares gains and zeros with the saved block, or with the built-in values when there is none. A record
  with a zero beyond ±2° is not valid (follows Q18). A write cycle longer than 25 ms is a failed save.

## T9 signature and packing (done)

- Brought in Monocypher 4.0.2 (Ed25519 with SHA-512), unchanged, under `boot/ed25519/`; recorded in `firmware/THIRD-PARTY.md`;
  the test run checks its files against their SHA-256. It is compiled without this project's warning flags.
- `boot/bl_verify.c` (the bootloader's check) and `boot/bl_key.h` (the owner's public key: **all zeros**, so nothing can be
  activated until the owner builds one in).
- `scripts/pack_image.py`: key generation (refuses a path inside the repository, never overwrites), header, hash, CRC and
  signature for slot A or B; refuses a binary linked for the other slot.
- H7: RFC 8032 tests 1 to 3 (plus every byte of each signature damaged) and packed images for both slots through
  `bl_slot_check` and `bl_signature_check`; any changed byte fails. The test key is RFC test key 1, a published one.
- CI installs `firmware/requirements-test.txt` (cryptography, numpy) into its own environment.
- **For the owner (later)**: before the bootloader is built for the robot, make a signing key outside the repository
  (`pack_image.py keygen`) and put its public half into `boot/bl_key.h`.

## T11 sensor and EEPROM drivers (done, ahead of T10)

- `hal/stm32f1/`: `i2c.h` (one transfer call for both buses), `i2c_soft.c` (the bit-banged bus, with a limit on clock stretching
  and a nine-clock recovery), `imu.c` (MPU6050 raw data, identity at both addresses, settings read back), `eeprom.c`.
- `test_drivers`: a simulated device that sees only the two pins; the storage record goes through storage, driver, bus and chip.
- T10 (Opus) is not done, so these sit behind the interface: T10 still owes the pin functions, the I2C2 transfer and the
  `hal_eeprom_*` calls, which are one line each on top of them.
- **Decisions**: 200 Hz from 1 kHz / 5 with the 94/98 Hz low-pass; data-ready as a 50 µs high pulse; the sensor is reset at
  start-up (100 ms). Full-scale and rate as 01-hardware says.

## T13 firmware side of updates (done, ahead of T12)

- `core/boot_info.h` (the two backup words, shared with the bootloader), `core/update.c` (when to reset for command `50`, when a
  trial image confirms itself), `fw_reset_request` and `fw_note_rolled_back` in the tick; `app/main.c` reads the boot word and
  resets with the request word; `boot_main.c` now passes on slot, trial, rolled back, watchdog and power-on.
- `test_update` runs bootloader decision, journal and the real tick through: confirm after 30 s and one frame; no frame: three
  starts, then back with flag 2048; a hang: back after one watchdog reset, starts refused (9) until power-off; command `50`.
- **Decisions**: confirmation also waits for motors off and lying still (SF-19), and for no hardware fault. Q19: a missing EEPROM
  does not stop a confirmation.
- Flags 1024 and 2048 are set; command `50` itself was already in `commands.c` (T2). The bootloader's hardware calls stay T12.

## T14 time budget and sizes (partial)

- `scripts/budget.py`: compiles for Cortex-M3, runs the pieces on an emulated core (Unicorn, a tool for this report only) and
  counts instructions; links firmware and bootloader with empty hardware calls (`hal/stub/`, `tests/budget/`) for sizes.
  Report: [BUDGET.md](../BUDGET.md). Not part of CI.
- Worst tick found: 11,019 instructions, 0.31 ms at an assumed 2 cycles an instruction, of 2.0 ms. Firmware 15 KB of 110 KB,
  bootloader 16 KB of 32 KB.
- **Partial** because the attitude filter (T5), the control law (T6), the hardware layer (T10) and the update protocol (T8) are
  not written. Run the script again when they are.

## Step 3: simulation harness (T4, done; the control law not written)

- `tests/model/`: the core as a shared library against the data pack's plant at 200 Hz, raw sensor synthesised with offset,
  noise and optional extra delay; JSON scenarios (start, hold, push, drive, turn, link loss, stop key, faults); the model
  tests M1 to M12 and the replay tests R5 and R6 with their pass criteria written.
- The stub behind the final interface is `tests/stub/stub_control.c`. The loop runs end to end: a start, the robot falls,
  the tilt rule stops it.
- Today: M5, M7, M8 and a smoke test pass; M1 to M4, M6, M9 to M11, R5, R6 are **pending the control law**, M12 pending the
  attitude filter (the stand-in is 2.2° off while the wheel changes speed; the limit is 0.3°, so T5 must correct for the
  drive's acceleration).
- R7: `tests/replay/r7.py` makes new recordings in the simulation and runs the data pack's `tables.py` unchanged on them.
- `host_tests.py` now runs all of this; CI installs numpy.
- **Decisions**: T4 done here although the plan gave it to Opus (step 3 asks for exactly it), and before T15, whose report
  needs it. M7 and M5 use an "ideal" plant (no jolts) so that they can stand or wait without a control law. For M8's jump the
  test build renames the attitude filter and wraps it; the firmware's files are unchanged.

## T15 replay and acceptance report (done)

- [ACCEPTANCE-S3.md](ACCEPTANCE-S3.md): every H, R and M test with its result. H1 to H3, H5, H6, H8, H9, R1, R7, M5, M7, M8
  passed; H4 and H7 partly (T10, T8); R5, R6 and the other M tests pending T5 and T6.
- ARCHITECTURE's module table brought up to date.

## Sonnet tasks: all done or accounted for

T1, T2, T3, T7, T9, T11, T13, T15 done; T14 partial (needs T5, T6, T8, T10). No Sonnet task was skipped. Not for this
session: T4 (done anyway, as step 3), T5, T6, T8, T10, T12 (Opus).

## Step 4: status page and figures (done)

- [STATUS.md](STATUS.md), linked from the documentation index and `firmware/README.md`.
- `scripts/figures.py` regenerates three figures (safety rules over the recorded runs, time of a control step, bootloader under
  power cuts) and BUDGET.md. `test_boot --cuts` prints how each cut ended; its checks are unchanged.

## Finish

- All host tests pass; model tests 4 pass, 11 pending; R7 passes. CI green on `5d4a275` (app, toolkit, firmware with gcc and
  clang under the sanitizers).
- Ledger updated; next session: Opus 5.5 High, the attitude filter and the control law.
