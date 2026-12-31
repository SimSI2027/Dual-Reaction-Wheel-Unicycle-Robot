# 9. Open points

What this specification does not know yet, and how to find it out. None blocks S2 or S3: the firmware keeps each one in a single
board-configuration table, so that filling it in is a one-line change. All must be closed before S4 runs code on the robot.

On 2026-12-14 the owner approved reading pin and peripheral facts from the board's schematic. That closed O8, parts of O2 and O3 and
the timer assignment of O4 (see [Closed by the schematic](#closed-by-the-schematic)). Point numbers are kept.

| # | Open point | How to close it | Needed for |
|---|---|---|---|
| O1 | crystal frequency: 8 MHz by the schematic | the firmware measures it against the internal oscillator at boot (HW-1) and reports it; nothing to do by hand | HW-1 |
| O2 | *closed (2026-12-16)*: it answers at 0x50, see below. Before: whether a chip answers on PB4/PD2. The pins are known from the robot's program; the schematic shows no EEPROM, and nothing seen on the robot so far tells a silent chip from an empty one | B2: no flag 256; or find the chip on the board. Without one the firmware runs on built-in settings and cannot save | storage, B10 |
| O3 | *closed for the flywheels (2026-12-16), provisional for the drive*, see below: active level of the flywheel enable, direction sense of the flywheel drivers, which drive PWM input counts the encoder up | B3 (the one bench test with motors powered) | HW-4, HW-5, SF-11 |
| O4 | *closed for the flywheels (2026-12-16), provisional for the drive*, see below: the sign of each of the three encoders (flywheel A is on TIM4 by the schematic; B3 confirms it) | turn each wheel by hand, motors unpowered, and watch the counters (part of B3) | telemetry, control |
| O5 | *measured on bench day 2 (`docs/firmware/bench-day-3-values.toml`), built in since 2.0.0; the simulated robot of the tests has them since S25*: drive-wheel radius, gearbox ratio (encoder counts per wheel turn), height of the angle sensor above the floor | a ruler; one wheel turn by hand while reading the counter | CT-3, CT-10 in metres, M12 |
| O6 | *closed (2026-12-16)*, see below: how the sensor is mounted: which of its axes is roll, which pitch, and their signs | B4: lying down pitch reads −93 to −99, upright where it balances roll reads about +3 | CT-2 |
| O7 | the EEPROM's part and size (two address bytes: 32 Kbit or more). ST-2 does not depend on it | read the marking on the chip (owner, magnifier or photo) | documentation only |
| O8 | *closed*: 0x68 by the schematic. The firmware still checks the identity register (0x75 reads 0x68) | nothing to do | HW sensor driver |
| O9 | *closed (the owner, 2026-12-22)*: the control board is at the back, forward is the opposite end, and at rest it lies on its **back**, at pitch −93 to −99. Before: which face the owner calls the front: it lies "on its front" at pitch −93, but leaning the way the forward command drives makes pitch grow | B4; affects only words in the app and the documents | naming |
| O10 | whether the Bluetooth module passes a 256-byte update frame written over BLE in 20-byte pieces without loss at 9600 baud | B11, with classic SPP as the fallback | BL-5 |
| O11 | the drive motor's rated voltage (why the law's drive command stops at 6000 of 7199) | the motor's label; keep 6000 until then. *(The owner's approvals go to 7000: to catch a fall, F27, and for a limit run's plan, F28; the driver passes 7000 from 3.7.0 on)* | HW-5 |
| O12 | the watchdog's real timeout (its oscillator is 30 to 60 kHz by the datasheet) | B7 measures it; the firmware sets it for 50 ms at 40 kHz, which is 33 to 67 ms | SF-10 |

## Closed by the schematic

| Board value | Setting | Confirmed on the robot by |
|---|---|---|
| sensor SCL | PB10 (I2C2) | B1 or the first sensor read |
| sensor SDA | PB11 (I2C2) | the same |
| sensor address | 0x68 | the identity register |
| drive enable, active level | high | B3 |
| user button, pressed level | low | the first press at the hands-on session |
| timer of flywheel A's encoder | TIM4 (B: TIM5) | B3 |

## Closed by the robot's program

Read with the owner's approval (2026-12-14), for the EEPROM only; facts, no code.

| Board value | Setting | Confirmed on the robot by |
|---|---|---|
| EEPROM SCL | PB4 | B2 (no flag 256) |
| EEPROM SDA | PD2 | the same |
| EEPROM shares the sensor's bus | no | the same |
| EEPROM address bytes | 2 | B10 |

## What was left for the hands-on session

Now measured, except the sensor height, the wheel radius and the counts per wheel turn (see the next section). These were the 14 board
values that remained: *(S7)* They are measured with the **bench program**, which holds no start and no control law and builds while values are open:
[BENCH-GUIDE](../firmware/BENCH-GUIDE.md).

| With | Board values |
|---|---|
| a ruler and hand turns | drive encoder counts per wheel turn, wheel radius, sensor height (O5) |
| hand turns, logic powered | sign of flywheel A's, flywheel B's and the drive encoder (O4) |
| the robot held in known poses (B4) | roll axis, roll sign, pitch axis, pitch sign (O6) |
| motors powered (B3) | flywheel enable active level, flywheel A direction, flywheel B direction, which drive PWM input is forward (O3) |

Also open, outside the board configuration: O9 (which face is the front), O10 (BLE update frames), O11 (motor rating), O12 (watchdog
time).

## Measured on the robot (bench session, 2026-12-16)

With the bench programs of the open firmware (`bench_look`, `bench_push`), robot on its side or held by hand; every motor push at most 0.5 s. "Raw" is
what the counter or the sensor register gives. Facts for `board_config.h`:

| Board value | Measured | How, and how sure |
|---|---|---|
| `BOARD_FLY_ENABLE_ACTIVE` | **0** (low = enabled) | high: wheel A stayed still at 150 and 300; low: it turned at 300, in every push. With the pin an input nothing moved, also with the chip held in reset. High |
| `BOARD_FLY_A_ENCODER_TIMER` | **4** (confirmed) | pushes of A counted on A's encoder only, of B on B's only. High |
| `BOARD_FLY_A_ENCODER_SIGN` | **-1** | raw up kicks the body towards roll minus; in all 24 long runs of the data pack `fly_a` up goes with roll plus. High |
| `BOARD_FLY_B_ENCODER_SIGN` | **-1** | the same with the roles of the sides exchanged. High |
| `BOARD_FLY_A_DIR_POSITIVE` | **0** | direction pin high = raw up (11 pushes, both ways), and raw up is minus. High |
| `BOARD_FLY_B_DIR_POSITIVE` | **0** | the same (10 pushes). High |
| `BOARD_IMU_ROLL_AXIS`, `_SIGN` | **1, -1** | three poses, twice, the same result. High |
| `BOARD_IMU_PITCH_AXIS`, `_SIGN` | **0, -1** | the same. High |
| `BOARD_DRIVE_ENCODER_SIGN` | **-1** | four rolls by hand, the side named just before from the sensor: forward = raw down. In the data pack up = towards pitch plus. Medium to high: an earlier roll by hand, its side not checked, contradicted it. With firmware 1.0.0 the forward key counts up and towards pitch plus (run `2026-12-16-a-02`). **Check before the first start**, motors off: rolled forward, the telemetry's `drive` must be positive |
| `BOARD_DRIVE_FWD_IS_CH1` | **1** | a duty on channel 1 counts raw down (6 pushes at 500 to 800), channel 2 up. As sure as the sign above |

The sensor's axes on the body: up = +z, forward = +y, left = -x. Forward is the side to which pitch grows, left the side to which roll grows.

- **EEPROM (O2): a chip answers at 0x50.** Bytes 96 to 223 are blank (all 0xFF). Nothing was written.
- ***(F2, 2026-12-20)* The sensor delay is no longer measured by pushes: it is computed from the sensor's settings, 4.3 ms expected, 6.0 at worst, 8.1 with margin, and 2.0.0 is proven in simulation up to 10 ms ([F2-LOG](../firmware/history/F2-LOG.md), step 1, decision CD-11). What follows is how it stood before.** Sensor delay: no accepted result yet, so no GO for the balance firmware. The test that decides it (the bench program's `delay`: at most 10 ms, with a fit it trusts) did
  not pass and did not fail: the body bounced on its support instead of rocking freely, and the fit explained 2 % and 0 %. A separate estimate from the start of the motion (how
  much later the gyro begins to move than the reaction wheel's encoder; 20 of 21 pushes at 300 used, one left out for a bad fit) has a median of 1.3, 3.1 or 5.1 ms if
  the bounce is taken as 5, 8 or 11 Hz, largest single push 5.9, 7.9 or 10.9 ms, spread (sd) 3 ms. It points below 10 ms, but it rests on that assumption, its start detection was
  adjusted after seeing the data, and fits over the whole push scatter far more widely. **To do: repeat the test with the body free to rock.** *(S13)* And judged by `sensor_delay.py`: the bench program's own fit misleads on a body that swings ([BENCH-DAY-2](../firmware/history/BENCH-DAY-2.md), part C)
- **Timing**: 88,080 steps in one go without a missed sample or a false edge; 5005 to 5007 µs a step at rest, 4936 to 5974 µs over everything including the start. The bench
  program's own step took 0.41 ms at most.
- **Drive**: does not turn at 400, hardly at 500; at 800 for 0.5 s, wheel in the air, about 400 to 500 counts. At 800, channel 1 moves it 20 to 30 % further than channel 2.
- **Reaction wheels** at 300 for 0.4 s, from rest: A about 26,600 counts, B about 35,200, the same in both directions. The first motion comes 6 to 20 ms after the motor is switched on.
- Not done: the pin levels of PB14 and PB15 with a meter, the battery reading against a meter, half an hour at rest (gyro drift with temperature), O7, O10, O11, O12.

## Bench day 2 (2026-12-19): not complete, no GO

With `bench_push`, battery off, no motor push. **Nothing here goes into `board_config.h` yet.** *(S21, 2026-12-20; F2: and the delay is computed, see above)* But only the delay is still to be measured: one reading of each size is enough ([S21-LOG](../firmware/history/S21-LOG.md), steps 1 and 2), and they are in [bench-day-3-values.toml](../firmware/bench-day-3-values.toml).

| Board value | Read | Still needed |
|---|---|---|
| `BOARD_IMU_*` axes and signs | 1, -1 and 0, -1 again | nothing |
| `BOARD_DRIVE_ENCODER_SIGN` | **-1**: three rolls towards forward, all raw down | nothing |
| `BOARD_DRIVE_COUNTS_PER_TURN` | 15,585 counts for five turns, 3117 a turn, once; that the mark was at the floor at both ends is not confirmed | nothing *(S21)*: the roll along the tape agrees within 1.4 % |
| `BOARD_WHEEL_RADIUS_MM` | 66 and 66 mm across, caliper | nothing *(S21)* |
| `BOARD_IMU_HEIGHT_MM` | 165 and 165 mm, tape | nothing *(S21)*: half to double is harmless. The sensor is the 24-pin chip `U3` next to the print "INT=PB12" (photo; its own marking not legible, it answers 0x68 as an MPU-6050 does). Whether the 165 mm went to it or to the STM32 about 2 cm away is not confirmed |
| `BOARD_IMU_DELAY_US` | not measured | one run of `push_runner.py` on soft cushions |

## Known limits of the evidence

- The plant model is too quiet sideways (3 to 5 times) and does not reproduce the drive's dead zone or the size of the 14 Hz shake
  ([MODEL.md](../research/data-pack/model/MODEL.md)). Model tests prove logic and stability margins, not standing quality: U1 does.
- The recorded heading is the old sensor processor's estimate and differs from the integrated gyro (data pack README). Turn
  acceptance relies on the robot (U6 to U9).
- The balance point moves between runs and places by about 0.5°; one recording session is not a reference for another. U1 compares
  medians of at least three runs.
- Front-to-back shake was higher after a power cycle in stage 4 for reasons not separated (data pack README); U1 repeats runs across
  a power cycle.
