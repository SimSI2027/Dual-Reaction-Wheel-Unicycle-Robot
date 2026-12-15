# 9. Open points

What this specification does not know yet, and how to find it out without vendor material. None blocks S2 or S3: the firmware keeps
each one in a single board-configuration table, so that filling it in is a one-line change. All must be closed before S4 runs code on the
robot.

| # | Open point | How to close it | Needed for |
|---|---|---|---|
| O1 | crystal frequency (8 MHz is the usual value) | the firmware measures it against the internal oscillator at boot (HW-1) and reports it; nothing to do by hand | HW-1 |
| O2 | the I2C pins of the angle sensor and of the EEPROM, and whether they share one bus | continuity test with a meter, battery out and USB unplugged: from the sensor module's SCL and SDA pads and from the EEPROM's pins 5 (SDA) and 6 (SCL) to the MCU's pins (pinout in the STM32F103RC datasheet, LQFP64). Or the owner decides to take them from the board's schematic, as was done for the pins in the hardware notes | sensor and storage drivers |
| O3 | active level of the two enables, direction sense of the flywheel drivers, pressed level of the button | B3 for the motors (the one bench test with motors powered); the button: the level at power-on is taken as released | HW-4, HW-5, SF-11 |
| O4 | which flywheel's encoder is on TIM4 and which on TIM5 | turn each flywheel by hand, motors unpowered, and watch the counters (part of B3) | telemetry, control |
| O5 | drive-wheel radius, gearbox ratio (encoder counts per wheel turn), height of the angle sensor above the floor | a ruler; one wheel turn by hand while reading the counter | CT-3, CT-10 in metres, M12 |
| O6 | how the sensor is mounted: which of its axes is roll, which pitch, and their signs | B4: lying down pitch reads −93 to −99, upright where it balances roll reads about +3 | CT-2 |
| O7 | the EEPROM's size and addressing | read the marking on the chip (owner, magnifier or photo) | ST-2 |
| O8 | the angle sensor's I2C address (0x68 or 0x69) | the firmware tries both at boot and checks the identity register (0x75 reads 0x68) | HW sensor driver |
| O9 | which face the owner calls the front: it lies "on its front" at pitch −93, but leaning the way the forward command drives makes pitch grow | B4; affects only words in the app and the documents | naming |
| O10 | whether the Bluetooth module passes a 256-byte update frame written over BLE in 20-byte pieces without loss at 9600 baud | B11, with classic SPP as the fallback | BL-5 |
| O11 | the drive motor's rated voltage (why the drive command stops at 6000 of 7199) | the motor's label; keep 6000 until then | HW-5 |
| O12 | the watchdog's real timeout (its oscillator is 30 to 60 kHz by the datasheet) | B7 measures it; the firmware sets it for 50 ms at 40 kHz, which is 33 to 67 ms | SF-10 |

## Known limits of the evidence

- The plant model is too quiet sideways (3 to 5 times) and does not reproduce the drive's dead zone or the size of the 14 Hz shake
  ([MODEL.md](../research/data-pack/model/MODEL.md)). Model tests prove logic and stability margins, not standing quality: U1 does.
- The recorded heading is the old sensor processor's estimate and differs from the integrated gyro (data pack README). Turn
  acceptance relies on the robot (U6 to U9).
- The balance point moves between runs and places by about 0.5°; one recording session is not a reference for another. U1 compares
  medians of at least three runs.
- Front-to-back shake was higher after a power cycle in stage 4 for reasons not separated (data pack README); U1 repeats runs across
  a power cycle.
