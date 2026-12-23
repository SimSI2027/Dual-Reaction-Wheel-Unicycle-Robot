# Work plan: finishing open firmware 2.0.0 and its bootloader

**Headline (S4, 2026-12-15): every task is done. What is left needs the robot: the 14 board values still open (bench tests B1 to
B6), the real step time (B7), and the owner's answers to Q21 and Q22.**

State after S2: [ARCHITECTURE.md](ARCHITECTURE.md), [REVIEW-S2.md](history/REVIEW-S2.md). The tasks were done on branch
`cleanroom/fw2-framework` in a clone of its own; since 2026-12-17 it is merged and firmware work happens on `main` or a branch off it, in clean-room mode, under
[CLEANROOM.md](../firmware-spec/CLEANROOM.md).

## Rules for every task

1. Read CLEANROOM.md and ARCHITECTURE.md §12 first. No private folder, no `.local/`, no vendor material, no forks or subagents, no robot.
2. Tests first. A task is done when `python firmware/scripts/host_tests.py` prints ALL PASSED with its new tests in it, and
   `python firmware/scripts/privacy_scan.py` finds nothing. Add the new test to `TESTS` in `host_tests.py`.
3. Keep to the interfaces in `firmware/core/modules.h` and `firmware/hal/hal.h`. One commit per task; git as ED, no co-author line.
4. Add a line to `firmware/PROVENANCE.md` for each new file; put every doubt into `firmware/QUESTIONS.md` with the conservative reading.
5. Do not edit the safety core (`fw_defs.h`, `sf_run`, `supervisor`, `proto_parser`, `bl_image`, `bl_journal`, `bl_decide`) or its
   tests. If a task seems to need it, stop and write down why: that is a review item.

## Tasks, in order

"Model": **Opus** = Opus 5.5 High, **Sonnet** = Sonnet 5.5 Medium. Requirement and test ids are those of the specification.

| # | Task | Goal | Files | Tests that must pass | Model | Needs |
|---|---|---|---|---|---|---|
| T1 ✅ | Settings | 15 gains with meaning, unit, built-in value and bounds (placeholders until T6 fixes them), zeros limited to ±2° of 3.00 / 1.00, features. The built-in pages must differ from the stock program's pages, so that a 1.x tool written for the stock program changes nothing | `core/settings.c`, `docs/firmware/GAINS.md` | new `test_settings`: bounds, defaults in bounds, refused values change nothing | Sonnet | — |
| T2 ✅ | Commands | Every frame of 02-protocol acted on or refused exactly as its table says: keys 1, 2, 8; joystick; `C1`, `C2`; the ten `79 78` commands with their "taken only when" column; settings frames (PR-11); flag 128 (PR-12); F3 events 7 and 8; page shown | `core/commands.c` | new `test_commands`: one case per table row, taken and refused; H2 "stop in the first tick after the frame" through `fw_tick` | Sonnet | T1 |
| T3 ✅ | Status line and telemetry | The Bluetooth line (PR-13, PR-14, PR-16) and F1, F2, F3 (PR-15), integer formatting only, no `printf` | `core/telemetry.c`, `core/status_line.c` | H8: every extreme matches the app's pattern; H9: layouts, lengths, checksums, and the data pack's `prep/extract.py` decodes the F1 frames unchanged | Sonnet | T1 |
| T4 ✅ | Model-test harness | The firmware core as a shared library driven tick by tick from Python against `model/plant.py`, inputs quantised as on the robot (AT-2); raw gyro and accelerometer synthesised from the plant (M12 needs O5: use a parameter) | `tests/model/` (`fwcore.py`, `conftest`-free runner), `scripts/host_tests.py` | a smoke test: motors stay off without a start; M7 (no frames after a start: stop at 3.0 s) with a stub control | Opus | T2, T3 |
| T5 ✅ | Attitude | Roll, pitch, heading from raw data with our own filter; gyro bias while lying still; the "settled" flag; the data pack's angle conventions; axis map from `board_config.h` passed in as numbers | `core/attitude.c` | M12 (CT-3: within 0.3° while driving at 12; 0.1° static); new unit tests for conventions (lying reads −93 to −99), wrap, drift (CT-4) | Opus | T4 |
| T6a ✅ | Control: balance and soft start | Roll by differential reaction-wheel torque with the wheel speeds steered to zero, pitch by the drive wheel; CT-8 limits; soft start on the supervisor's `authority_permille` and `opposed_bounded` | `core/control.c`, `docs/firmware/CONTROL.md` (the design, with margins) | M1 (nominal and spread 1 to 8, also with 1 and 2 ticks of extra delay), M2, M3, M4, M5, M8 | Opus | T4, T5 |
| T6b ✅ | Control: drive | Speed targets with ramp, position hold with limited authority (CT-9, CT-10) | `core/control.c` | M6; CT-10 on the model | Opus | T6a |
| T6c ✅ | Control: heading and turns | Heading hold, turns as bursts with relative limits, desaturation between bursts, turn by angle (CT-11, CT-12) | `core/control_turn.c` | M9 at floor friction 1.0 and 2.0 | Opus | T6a |
| T6d ✅ | Control: balance point and calibration | Estimate kept across runs (CT-14); `C1` waiting for calm (CT-15) | `core/control_zero.c` | M10, M11; R5 and R6 on the recordings | Opus | T6a |
| T7 ✅ | Storage | The 64-byte record, two slots, newer-slot choice, save as a state machine of 8-byte chunks between `sup_begin_write()` and `sup_end_write()`, read back | `core/storage.c` | H6 complete: power cut after every byte, wrapping sequence numbers, no write below 96 or above 223 | Sonnet | T1 |
| T8 ✅ | Update protocol | Frames `A5 5A`, stop-and-wait, every message of BL-5 to BL-8, built on `bl_state_begin`, `bl_state_activate`, `bl_slot_check`, `bl_signature_check`; "verified" lives in RAM for one session only; busy during erase and verification | `boot/bl_proto.c` | H7 protocol part: repeats, gaps, timeouts, wrong slot, wrong address, wrong size, wrong hash, wrong signature, power cut at every step with the simulated flash of `test_boot.c` | Opus | — |
| T9 ✅ | Signature and packing | Bring in one small Ed25519 verification under a permitted licence (record it in THIRD-PARTY.md); a PC tool that builds the header, hash and CRC for both slots and signs with a key file kept outside the repository; a test key for the tests only | `boot/ed25519/`, `scripts/pack_image.py` | H7: Ed25519 vectors 1 to 3 of RFC 8032; a packed image passes `bl_slot_check` and `bl_signature_check`, a changed one fails | Sonnet | — |
| T10 ✅ | Hardware layer | Register-level STM32F103RC: our own start-up and vector table with our own handler names, safe state, clocks with the crystal check (HW-1), PWM, encoders, data-ready tick with the 1 kHz fallback, DMA links, ADC, bit-banged I2C, watchdog, backup registers, cycle counter. Cross-compile in CI (compile and link only) | `hal/stm32f1/`, link scripts | H4 on a simulated register map: enables off before any clock change; watchdog-reset path; hardware-fault paths; `FW_ROBOT_BUILD` fails while a board value is open | Opus | T2, T3 |
| T11 ✅ | Sensor and EEPROM drivers | MPU6050 raw data at 200 Hz with data-ready, identity check at both addresses (O8), no motion processor; 24-series EEPROM in 8-byte chunks | `hal/stm32f1/imu.c`, `eeprom.c` | unit tests against a simulated I2C device; bus shared or not as a board value (TM-5) | Sonnet | T10 |
| T12 ✅ | Bootloader hardware and `main` | Flash driver that refuses every address outside the boot-state pages and the slot being updated (BL-6), Bluetooth serial by DMA, start of an image, watchdog of about 2 s, boot-info word with the reset cause; complete `boot_main.c`; size under 32 KB | `boot/boot_hal_stm32f1.c`, `boot/boot_main.c`, link script | H7 on the simulated flash end to end: install, trial, confirm, rollback; address guard; size check in CI | Opus | T8, T9, T10 |
| T13 ✅ | Firmware side of updates | Boot info into `sup_boot_t` (trial, rolled back, watchdog), command `50`, confirmation by request word once the self-test passed (BL-4), flags 1024 and 2048 | `app/main.c`, `core/commands.c` | host test of the whole cycle with the bootloader logic: a firmware that confirms, one that does not | Sonnet | T2, T12 |
| T14 ✅ | Time budget and sizes | Instruction counts of one tick on an emulated Cortex-M3 or by counting on the host (05-timing); image and bootloader sizes; RAM | `scripts/budget.py`, `docs/firmware/BUDGET.md` | total under 2.0 ms at 72 MHz by estimate; bootloader under 32 KB, image under 110 KB | Sonnet | T6, T10 |
| T15 ✅ | Replay and acceptance report | R7 (the data pack's scripts run unchanged on recordings in its format); one report listing every H, R and M test with its result, for S3 | `tests/replay/`, `docs/firmware/history/ACCEPTANCE-S3.md` | every H, R, M test of 08-acceptance listed, passed or explained | Sonnet | all |

Outside this branch (ordinary working copy, not clean-room work): app 0.6.2 should repeat a held direction every 0.4 s to a
firmware that shows a version, and say "reaction wheel" (REVIEW-S2 findings 5 and terminology).

## What Fable should check at the next review

1. **The control design (T6a to T6d)**: margins on the model with extra delay, behaviour on spread plants 9 to 14, and that soft
   start really keeps a held start under 40 (M3). This is where the robot's behaviour is decided.
2. **The update protocol (T8) and the bootloader's flash driver (T12)**: the address guard, that "verified" cannot survive a reset,
   that no path starts an image which never passed the signature check.
3. **Any change to the safety core** and every new entry in `firmware/QUESTIONS.md`; the owner's answers to Q3, Q5, Q10, Q13, Q14.
4. **The hardware layer's safe state (T10)**: the first instructions after reset on the simulated register map, and what "off"
   means while O3 is open.
5. **The attitude filter near roll ±90°** (finding 8) and its latency against finding 7.
6. **The Ed25519 code that was brought in (T9)**: source, licence, test vectors, constant size.
7. The S3 acceptance report (T15) against 08-acceptance, test by test.
