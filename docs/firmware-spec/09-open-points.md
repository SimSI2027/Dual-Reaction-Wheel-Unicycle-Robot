# 9. Open points

What this specification does not know yet, and how to find it out. None blocks S2 or S3: the firmware keeps each one in a single
board-configuration table, so that filling it in is a one-line change. All must be closed before S4 runs code on the robot.

On 2026-12-14 the owner approved reading pin and peripheral facts from the board's schematic. That closed O8, parts of O2 and O3 and
the timer assignment of O4 (see [Closed by the schematic](#closed-by-the-schematic)). Point numbers are kept.

| # | Open point | How to close it | Needed for |
|---|---|---|---|
| O1 | crystal frequency: 8 MHz by the schematic | the firmware measures it against the internal oscillator at boot (HW-1) and reports it; nothing to do by hand | HW-1 |
| O2 | whether a chip answers on PB4/PD2. The pins are known from the robot's program; the schematic shows no EEPROM, and nothing seen on the robot so far tells a silent chip from an empty one | B2: no flag 256; or find the chip on the board. Without one the firmware runs on built-in settings and cannot save | storage, B10 |
| O3 | active level of the flywheel enable, direction sense of the flywheel drivers, which drive PWM input counts the encoder up | B3 (the one bench test with motors powered) | HW-4, HW-5, SF-11 |
| O4 | the sign of each of the three encoders (flywheel A is on TIM4 by the schematic; B3 confirms it) | turn each wheel by hand, motors unpowered, and watch the counters (part of B3) | telemetry, control |
| O5 | drive-wheel radius, gearbox ratio (encoder counts per wheel turn), height of the angle sensor above the floor | a ruler; one wheel turn by hand while reading the counter | CT-3, CT-10 in metres, M12 |
| O6 | how the sensor is mounted: which of its axes is roll, which pitch, and their signs | B4: lying down pitch reads −93 to −99, upright where it balances roll reads about +3 | CT-2 |
| O7 | the EEPROM's part and size (two address bytes: 32 Kbit or more). ST-2 does not depend on it | read the marking on the chip (owner, magnifier or photo) | documentation only |
| O8 | *closed*: 0x68 by the schematic. The firmware still checks the identity register (0x75 reads 0x68) | nothing to do | HW sensor driver |
| O9 | which face the owner calls the front: it lies "on its front" at pitch −93, but leaning the way the forward command drives makes pitch grow | B4; affects only words in the app and the documents | naming |
| O10 | whether the Bluetooth module passes a 256-byte update frame written over BLE in 20-byte pieces without loss at 9600 baud | B11, with classic SPP as the fallback | BL-5 |
| O11 | the drive motor's rated voltage (why the drive command stops at 6000 of 7199) | the motor's label; keep 6000 until then | HW-5 |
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

## Still to be measured at the hands-on session

The 14 board values that remain. Only the wheel radius and the sensor height can be taken without the new firmware on the
robot; the others need it, so they come at the bench, after a flash approval. *(S7)* They are measured with the **bench program**, which holds no start and no
control law and builds while these values are open: [BENCH-GUIDE](../firmware/BENCH-GUIDE.md).

| With | Board values |
|---|---|
| a ruler and hand turns | drive encoder counts per wheel turn, wheel radius, sensor height (O5) |
| hand turns, logic powered | sign of flywheel A's, flywheel B's and the drive encoder (O4) |
| the robot held in known poses (B4) | roll axis, roll sign, pitch axis, pitch sign (O6) |
| motors powered (B3) | flywheel enable active level, flywheel A direction, flywheel B direction, which drive PWM input is forward (O3) |

Also open, outside the board configuration: O9 (which face is the front), O10 (BLE update frames), O11 (motor rating), O12 (watchdog
time).

## Known limits of the evidence

- The plant model is too quiet sideways (3 to 5 times) and does not reproduce the drive's dead zone or the size of the 14 Hz shake
  ([MODEL.md](../research/data-pack/model/MODEL.md)). Model tests prove logic and stability margins, not standing quality: U1 does.
- The recorded heading is the old sensor processor's estimate and differs from the integrated gyro (data pack README). Turn
  acceptance relies on the robot (U6 to U9).
- The balance point moves between runs and places by about 0.5°; one recording session is not a reference for another. U1 compares
  medians of at least three runs.
- Front-to-back shake was higher after a power cycle in stage 4 for reasons not separated (data pack README); U1 repeats runs across
  a power cycle.
