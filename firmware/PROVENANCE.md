# Provenance

What each file was written from (CLEANROOM.md, "How to work", 3). Nothing here was written from the robot's original program, its
vendor's material, the project's private firmware, or ST's peripheral libraries. Every file is this project's own work, MIT.

| File | Written from |
|---|---|
| `core/fw_defs.h` | 02-protocol (modes, reasons, flags), 04-safety (every threshold), 03-control CT-13 |
| `core/crc.c` | 02-protocol (CRC-8/SMBUS), 06-storage (CRC-16/CCITT-FALSE), 07-bootloader (CRC-32); the textbook bitwise form, checked against the three check values |
| `core/sample.c` | 04-safety SF-8 as extended in S7; the limit from what the recordings show (REVIEW-S6, S2) |
| `core/sf_run.c` | 04-safety SF-1 to SF-5, SF-8, SF-9, SF-14, SF-21 (its numbers from the data pack's `model/params.json` and our own runs over its recordings); 03-control CT-13; thresholds confirmed on the data pack by replay (R1); SF-5's third clause from FABLE-S10, its lean condition from our own simulations (`scripts/false_stops.py`) |
| `core/supervisor.c` | 04-safety SF-6, SF-7, SF-10 to SF-13, SF-16 to SF-20; 03-control "Modes"; 02-protocol reasons and F3 events; 05-timing TM-2 |
| `core/proto_parser.c` | 02-protocol frames and PR-3 to PR-8; the frame bytes as listed there and in `protocol/devices/unicycle.yaml` |
| `core/joystick.c` | 02-protocol, the joystick table |
| `core/fw_tick.c`, `core/modules.h`, `app/main.c`, `hal/hal.h` | 05-timing TM-1 to TM-7, 01-hardware; our own interfaces |
| `board/board_config.h` | 01-hardware (pin table), 09-open-points |
| `core/settings.c` | 03-control CT-16 to CT-18; 06-storage ST-3 bounds; slot meanings and values are ours |
| `boot/sha256.c` | FIPS 180-4; checked against its "abc" and two-block examples |
| `boot/bl_layout.h`, `boot/bl_image.c` | 07-bootloader: flash layout, image header, step 6, BL-7; vector-table rules from the Cortex-M3 programming manual (PM0056) |
| `boot/bl_journal.c` | 07-bootloader BL-3; the record layout is ours; flash rules (erased half-words only, page erase) from PM0075 |
| `boot/bl_decide.c`, `boot/boot_main.c` | 07-bootloader "At every reset", BL-4, BL-6 |
| `boot/bl_proto.c`, `boot/bl_guard.h` | 07-bootloader "Update protocol", BL-5 to BL-8; payload layouts, refusal codes and the pause limit are ours |
| `core/control.c`, `core/control_turn.c`, `core/control_zero.c`, `core/control_parts.h` | 03-control CT-5 to CT-18; textbook linear-quadratic state feedback with prediction over the input delay and disturbance observers; plant numbers from the data pack's `model/params.json`; the drive's and the belt's from `model/belt.json`, and the gentle push is our own answer to what `results/belt.md` measured; carrying lean and rate on over the sensor's lateness (S7): the same plant numbers, textbook prediction |
| `core/attitude.c` | 03-control CT-2 to CT-4; the textbook complementary filter on the gravity vector (as in Mahony, Hamel and Pflimlin 2008); sensor axes from 01-hardware; checked on the data pack. The heading's bias: a textbook Kalman filter with two states; temperature scale and drift per degree from the MPU6050's public datasheet |
| `core/attitude.c`: the learnt misfit (2.8.0, F12) | 03-control CT-26: from our own recordings of flights 1 to 3 (`scripts/restless.py`, data pack `results/restless.md`); a textbook least-squares step on a regressor (the turn that is left in an angle), taken only where both signs of the regressor agree. Numbers are ours, from simulation (M23) |
| `core/attitude.c`: both parts of the misfit, as an error that goes round (2.9.0, F13) | 03-control CT-26: the filter's own error equation (a vector turned by the gyro and pulled by the accelerometer, CT-2), linearised near upright; a textbook recursive least-squares step with forgetting on its two regressors. From our own recordings of flights 1 to 3 (`scripts/upright.py`, data pack `results/upright.md`). Numbers are ours, from simulation (M23) |
| `core/control_turn.c`: what a sweep costs; `core/control.c`: the trim a run begins with (2.9.0, F13) | 03-control CT-27 and CT-28: numbers from our own recordings of flights 1 to 3 (`scripts/sweep_cost.py`, `scripts/restless.py --beginning`; data pack `results/sweep-cost.md`, `results/hands.md`); no new method |
| `scripts/upright.py`, `scripts/sweep_cost.py`, `scripts/rule13.py`, `scripts/jolt_by_frequency.py`, `scripts/wheel_room.py` (F13) | our own: the flights' turns, sweeps, black boxes and starts measured (a spectrum by windows and a least-squares fit, both textbook), and the owner's rule for F13 on simulated robots |
| `scripts/restless.py`, `scripts/search.py` (F12) | our own: the stands and turns of flights 1 to 3 against simulated ones; a search over the constants a study may set, on simulated robots |
| `tests/model/plant_port.c` | port of the data pack's own `model/plant.py` and `dyn.py`, compared tick by tick (test PORT) |
| `core/commands.c` | 02-protocol key, joystick, short-command, command and settings-frame tables, PR-8 to PR-12, PR-17 to PR-19 |
| `core/telemetry.c` | 02-protocol "Telemetry out", PR-15; frame check as the data pack's `prep/extract.py` reads it |
| `core/status_line.c` | 02-protocol "Status line out", PR-13 to PR-18; the pattern as given there |
| `core/blackbox.c` (2.3.0, F7) | 02-protocol "The black box (Bluetooth)", PR-22: the owner's order F7 (keep every tick of the interesting moments in the free RAM, fetch after the run). Slots, record and frames are ours; a ring buffer with a pre-trigger is textbook; CRC-16/CCITT-FALSE from its public definition (check value 0x29B1 for `123456789`), CRC-8 as the command frames' |
| `core/fast_data.c` | 02-protocol "Fast data (Bluetooth)", PR-19 to PR-21; the frame's layout is ours (F4), fitted to what 9600 baud carry; CRC-8 as the command frames' |
| `tests/stub/` | a stand-in for tests only: fixed commands |
| `core/storage.c` | 06-storage ST-1 to ST-5 and the record table; SF-16 |
| `boot/ed25519/` | Monocypher 4.0.2, third party, unchanged (THIRD-PARTY.md) |
| `boot/bl_verify.c`, `boot/bl_key.h` | 07-bootloader BL-7 and the image header |
| `scripts/pack_image.py` | 07-bootloader "Image header"; signing with the Python `cryptography` package; test vectors from RFC 8032 |
| `hal/stm32f1/soft_float.c` | IEEE 754 (the number format and its rounding), Arm's run-time ABI IHI 0043 (the names the compiler calls); written from the definition, no other library looked at |
| `hal/stm32f1/i2c_bits.h`, `i2c_soft.c` | I2C-bus specification (NXP UM10204); pins from 01-hardware |
| `hal/stm32f1/imu.c` | MPU-6000/6050 register map RM-MPU-6000A; settings from 01-hardware |
| `hal/stm32f1/eeprom.c` | 24-series datasheet behaviour (random read, page write, acknowledge polling); 06-storage ST-2 |
| `core/boot_info.h`, `core/update.c` | 07-bootloader BL-4, "At every reset"; SF-19; command `50` of 02-protocol |
| `scripts/design_control.py`, `scripts/monte_carlo.py` | the data pack's plant model; standard control theory (LQR, sensitivity function) with numpy and scipy |
| `core/fw_math.h` | textbook octant reduction; polynomial fitted by our own script; compared with the PC's library |
| `hal/stm32f1/regs.h`, `chip.c`, `serial.c`, `hal_f103.c`, `wiring.c`, `startup.c`, `app/vectors.c` | ST's reference manual RM0008, core manual PM0056, datasheet DS5792; 01-hardware, 05-timing; names are ours |
| `boot/boot_flash.c`, `boot/boot_hal_f103.c`, `boot/boot_update.c`, `boot/vectors.c` | PM0075 (flash programming), RM0008; 07-bootloader BL-2, BL-5 to BL-8 |
| `link/stm32f103rc.ld`, `scripts/build_target.py` | 07-bootloader, flash layout; DS5792 memory sizes; GNU ld's manual |
| `hal/stm32f1/ticker.c` | 05-timing TM-1, SF-8, SF-9; RM0008 (external interrupts, basic timer); the rule for early edges is ours (REVIEW-S6, S3) |
| `bench/` | 08-acceptance B1 to B4, 09-open-points "Still to be measured", REVIEW-S6 G1, G2 and section 5; pose and sign conventions from 03-control and `core/attitude.c`; RM0008 for the pins; commands, texts and the delay fit are ours |
| `scripts/sensor_delay.py` | a body on a spring with damping, pushed by a wheel's reaction (textbook mechanics), least squares; ours |
| `scripts/push_runner.py` | the texts of our own `bench/bench.c`; ours |
| `scripts/bench_day_runs.py` | Ours; robots and plants from `monte_carlo.py`, the app's limits from our own app |
| `scripts/sensitivity.py` | Ours; the data pack's plant and our own model tests |
| `scripts/fill_and_build.py` | 07-bootloader (layout, header, journal), 09-open-points "Measured on the robot"; the limits are the simulation's and the bench program's, ours |
| `scripts/delay_budget.py` | The sensor maker's public register map (RM-MPU-6000A, register 26: bandwidth and delay of each low-pass setting; register 25: sample rate), the settings our own `hal/stm32f1/imu.c` writes, 05-timing, our own measurements of bench day 1 |
| `scripts/delay_proof.py`, `scripts/hand_starts.py` | Ours; robots and plants from `monte_carlo.py`, the app's limits from our own app, hands from the data pack's `model/dyn.py`; the recorded holds they are set against are the data pack's runs |
| `scripts/sensor_filter.py`, `scripts/test_sensor_filter.py` | Textbook signal processing (averaged periodograms, Welch 1967; a low-pass shapes white noise); the format of `stm32bc uni record`, ours |
| `tests/board/invented_values.h` | invented, and says so |
| `tests/host/sim_chip.h`, `tests/target/` | RM0008, PM0075 and the Unicorn emulator: our own model of the chip |
| `scripts/soak.py` | 08-acceptance; the data pack's plant; the assumed warming is ours |
| `scripts/trig_study.py`, `scripts/trig_cost.py`, `scripts/fault_campaign.py`, `scripts/campaign.py`, `scripts/rare_robots.py` | Ours; plants and couplings from the data pack's `body.py`, sines from their Taylor series and a table, limits and reasons from 04-safety |
| `scripts/budget.py` | 05-timing budget; the emulated chip of `tests/target/` |
| `scripts/heading_hold.py` | Ours; 03-control CT-11, the data pack's plant |
| `tests/replay/exporter.py`, `tests/replay/r8.py`, `scripts/new_recording.py`, `scripts/test_refit.py`, `scripts/test_export_chain.py`, `tests/chain/` | `protocol/recording-format.md`, 02-protocol "Telemetry out"; the data pack's `prep/` and `scripts/` |
| `tests/model/`, `tests/replay/r7.py` | 08-acceptance; the data pack's `model/` (plant), `prep/extract.py`, `scripts/` |
| `tests/` | 08-acceptance H1 to H7, R1; the data pack's runs and `runs/index.csv` |
| `scripts/host_tests.py`, `scripts/privacy_scan.py` | 08-acceptance, CLEANROOM.md; our own |
| 2.0.1's control and safety changes (`core/control*.c`, `core/sf_run.c`, `core/fw_defs.h`, `core/settings.c`) | The data pack's own results from the public recordings of 2026-12-19 and 20 (`results/motors.md`, `results/drive_sway.md`), the model in `model/`, `scripts/design_control.py`; [F3-LOG](../docs/firmware/history/F3-LOG.md). Nothing from the robot's original program or its maker |
| 2.0.2's control changes (`core/control.c`, `core/control_turn.c`, `core/settings.c`, `core/fw_defs.h`) | The data pack's `results/tyre.md` (our own fit of the public recordings of 2026-12-13 to 20), the model in `model/`, `scripts/design_control.py`; [S23-LOG](../docs/firmware/history/S23-LOG.md) |
| 2.0.3's control changes (`core/control.c`, `core/control_turn.c`, `core/attitude.c`, `core/settings.c`, `core/fw_defs.h`, the misfit in `board/board_config.h`) | The data pack's `results/turning.md` (our own fit of the public recordings of 2026-12-21), the model in `model/`, `scripts/design_control.py`; [S25-LOG](../docs/firmware/history/S25-LOG.md) |
| 2.3.0's control changes (`core/control.c`, `core/control_turn.c`, `core/control_parts.h`, `core/commands.c`, `core/fw_tick.c`, `core/modules.h`, `core/fw_defs.h`, `core/sf_run.c`, `core/sf_run.h`) | The owner's order F7 (2026-12-23) and our own reading of the public recordings of the flight 2026-12-23-a in the data pack (`incoming/2026-12-23-a`, `results/flight-1223.md`, `scripts/fit_flight.py`): which way and how much a rolling wheel twists the body without the cable, what the turns of 2.1.1 cost. Turning while rolling, pre-winding, a turn that keeps its wheels' speed for the next move, a drive that ends when the wheels are used up, and a wall felt from the wheel's lag and the drive's effort are our own ideas, tried on the model (`scripts/motion.py`, whose rehearsals also showed what CONTROL.md's 2.3.0 chapter tells); SF-21's wait during a sweep is our own, from the same rehearsals; 03-control CT-22 and CT-23, 04-safety SF-21 |
| 2.4.0's changes (`core/supervisor.c`, `core/supervisor.h`, `core/sf_run.c`, `core/sf_run.h`, `core/control.c`, `core/control_turn.c`, `core/blackbox.c`, `core/fw_tick.c`, `core/modules.h`, `core/fw_defs.h`) | The owner's order F8 (2026-12-24) and our own reading of the public recordings of flight 1 in the data pack (`incoming/2026-12-24-a` to `-g`, `results/flight-1-report.md`), the black boxes of 2.3.0 above all: why four starts were refused, what the wheels did when the hands opened, what a second of rolling costs the reaction wheels, which turning law landed in one movement. A start that waits and is judged by where the body is heading, the stronger catch, the kept turn as the standard with its rolling and soft kinds, the dash, and a black box kept until the app says it holds it are our own ideas, tried on the model (`scripts/easy_start.py`, `scripts/motion.py`). No other program was looked at |
| 2.5.0's changes (`core/control.c`, `core/control_turn.c`, `core/control_zero.c`, `core/control_parts.h`, `core/commands.c`, `core/fw_math.h`, `core/modules.h`, `core/fw_defs.h`) | The owner's order F9 (2026-12-24) and our own reading of the public recordings of flight 2 in the data pack (`incoming/2026-12-24-h` to `-k`, `results/flight-2-report.md`), the black boxes of 2.4.0 above all: where the heading went between turns that each landed, what the body and the wheel did in the first tenth of a second at a wall and at a carpet's edge, how rough each moment was (`scripts/silk.py`). A course that only a turn by angle moves, the law's own soft sweep back onto it, a home kept in the firmware with the way back, the touch felt in what the wheel and gravity do not explain of the pitch rate, walking where a wall is likely, and steering that bites as the wheel rolls are our own ideas, tried on the model (`scripts/room.py`, `scripts/motion.py`). No other program was looked at |
| 2.6.0's and 2.6.1's changes (`core/control_turn.c`, `core/fw_defs.h`) | The owner's order F10 (2026-12-24) and our own fit of the model's tyre to the public recordings of flights 1 and 2 in the data pack (`incoming/2026-12-23-*`, `incoming/2026-12-24-*`, `results/flights-1-2-fit.md`, `scripts/fit_flights.py`): how hard the standing tyre holds while the reaction wheels wind, how far the body creeps for it, what a sweep costs the wheels. A turn that sweeps in the tick it is asked for, a soft sweep that goes faster with longer ramps when the wheels are short, a wind-up at the speed the tyre holds with the gyro watching for a slide and the floor's share learned, a let-down right after the sweep that is aimed while it runs, a dash that makes its wheels ready when it is asked for, and a standing trim with a bound on both sides are our own ideas, tried on the fitted model (`scripts/decide.py`, `scripts/room.py`, `scripts/motion.py`). No other program was read for it. |

Public code of this repository that was read for the 1.x interface (what the app sends and accepts), not copied:
`app/src/BalanceControl.Core/Devices/Unicycle/UnicycleFirmware.cs`, `UnicycleFrameCodec.cs`, `UnicycleStatusDecoder.cs` and
`Safety/SafetyController.Balance.cs`.
