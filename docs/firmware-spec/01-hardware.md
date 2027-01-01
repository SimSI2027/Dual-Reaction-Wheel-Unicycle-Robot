# 1. Hardware map

Sources: the project's [unicycle hardware notes](../devices/unicycle/hardware.md) and [protocol notes](../devices/unicycle/protocol.md),
the recordings in the [data pack](../research/data-pack/README.md), and the datasheets listed at the end. Peripheral channels are
derived here from the datasheet's pin tables. Items marked *(schematic)* were read from the board's schematic with the owner's approval
(2026-12-14): pin and peripheral numbers and levels only; the schematic itself is not part of this repository and the implementing
session does not read it. Items marked *(program)* are bus facts found in the program on the robot, read with the owner's approval
(2026-12-14): facts only, under the same rule. Every pin is checked by a bench test before it drives anything (`B1` to `B6` in
[08-acceptance.md](08-acceptance.md)); items still unknown are in [09-open-points.md](09-open-points.md).

## The robot

One drive wheel underneath, balanced front to back by a brushed motor. Two flywheels, each tilted about 30° from vertical: the
difference of their accelerations pushes the body sideways (roll), their sum turns it about the vertical (heading). Two 3S lithium packs in
series (22.2 V nominal, 25.2 V full). A power switch for the battery; USB powers the logic even with the switch off, but not the motors.

## MCU

| Item | Value |
|---|---|
| Part | STM32F103RCT6: Cortex-M3, 256 KB flash in 2 KB pages, 48 KB SRAM, LQFP64, no floating-point unit |
| Clock | 72 MHz from the external crystal through the PLL; APB2 72 MHz, APB1 36 MHz (its timers at 72 MHz); flash 2 wait states. Crystal: 8 MHz *(schematic)*, still checked at every boot (HW-1) |
| Debug | serial-wire debug kept, JTAG switched off (frees PA15, PB3 and PB4) |

- **HW-1** The firmware must start on the internal oscillator, then try the crystal and PLL: both must lock within 10 ms and the crystal
  must measure 8 MHz ±3 % against the internal oscillator. If not, it keeps running from the internal oscillator through the PLL at
  64 MHz, with every timer set up so that PWM frequencies, baud rates and the tick stay the same, and reports it (open point O1).
  It then refuses every start (reason 27, flag 512) *(owner's decision Q5, 2026-12-14)*. The
  control tick comes from the angle sensor either way.

## Pins

| Function | Pin | Peripheral (from the datasheet) | Notes |
|---|---|---|---|
| Flywheel A PWM | PA8 | TIM1 channel 1 | 20 kHz, period 3600 counts (0 to 3599) |
| Flywheel B PWM | PA11 | TIM1 channel 4 | same timer and period |
| Flywheel A, B direction | PC1, PC2 | GPIO out | **low = positive** for both, in the data pack's sign *(measured 2026-12-16)* |
| Flywheel enable (shared) | PB14 | GPIO out | **low = enabled** *(measured 2026-12-16; the drivers are outside the schematic)*. As an input it leaves them off |
| Drive PWM, two inputs of the H-bridge | PC6, PC7 | TIM8 channels 1 and 2 | 10 kHz, period 7200 counts; one input carries the duty, the other stays at 0 |
| Drive enable | PB15 | GPIO out | **high = enabled** *(schematic, BTS7960 datasheet)*; the board pulls the line low, so the drive is off while the pin is an input |
| Flywheel encoders | A: PB6/PB7, B: PA0/PA1 | A: TIM4, B: TIM5, in encoder mode | flywheel A is the motor on PA8 and PC1, B the one on PA11 and PC2 *(schematic)*; both count against the data pack's sign *(measured 2026-12-16)* |
| Drive encoder | PA15/PB3 | TIM2 in encoder mode, partial remap 1 | needs JTAG off. Remap 1 also moves TIM2 channels 3 and 4 to PA2/PA3: leave them unused |
| IMU data ready | PB12 | EXTI line 12 | rising edge, one per IMU sample |
| IMU bus (I2C) | PB10 (SCL), PB11 (SDA) | I2C2 (hardware) | MPU6050 at address **0x68**, AD0 tied low *(schematic)* |
| EEPROM bus (I2C) | PB4 (SCL), PD2 (SDA) *(program)* | GPIO, bit-banged (no I2C peripheral on these pins) | external 24-series EEPROM at device address 0xA0 (7-bit 0x50), two address bytes *(program)*; a bus of its own, not the sensor's. PB4 needs JTAG off. The schematic does not show the chip; it answers *(measured 2026-12-16)* |
| Bluetooth module | PA2 (TX), PA3 (RX) | USART2 | 9600 baud, 8N1 |
| USB serial (CH340) | PA9 (TX), PA10 (RX) | USART1 | 115200 baud, 8N1; DTR and RTS of the CH340 drive BOOT0 and NRST |
| Battery voltage | PC0 | ADC channel 10 | 11:1 divider |
| User button | PA12 | GPIO in | **pressed = low**; the board pulls the line high *(schematic)* |
| LED | PB13 | GPIO out | |
| OLED display | PC12, PC13, PC14, PC15 | GPIO, bit-banged | optional; PC13 to PC15 are weak (3 mA, 2 MHz) |
| CAN transceiver | not used | | its pins stay inputs |

- **HW-2** Every pin not listed stays an analogue input (the reset state).
- **HW-3** TIM1's complementary outputs (which could appear on PB13 to PB15) must stay disabled.

## Motors

### Flywheels

Brushless motors with their own drivers. The MCU gives each a PWM duty, a direction and, shared, an enable. Measured behaviour (plant
model, [MODEL.md](../research/data-pack/model/MODEL.md)): the motor pushes once the command exceeds what the present speed needs
(about 4.8 counts of PWM per flywheel unit plus about 145), brakes when the command is reversed, and otherwise only feels its
friction; the response lags about 2.5 ticks. A disabled driver lets the flywheel coast down by friction: after the stops in runs s4-00,
s4-01 and s4-07 of the data pack, flywheel A lost about 45 units a second and B only 10 to 15, so B still turned at 70 two seconds later.

- **HW-4** The firmware's flywheel command is a signed number, −3500 to +3500 (of 3599). Positive must produce the sign of speed that
  the data pack shows for a positive command (`pwm_a`, `pwm_b` against `fly_a`, `fly_b`); the mapping to the direction pin is found by
  bench test B3.

### Drive wheel

A brushed gear motor with a 13-line Hall encoder, driven by a BTS7960-type half-bridge pair.

- **HW-5** The drive command is a signed number, −6000 to +6000 (of 7199) *(3.6.0, 3.7.0: up to ±7000 where the owner approved it, to catch a fall (CT-54) and in a *(3.8.0, F29: at 20 kHz the hardware layer counts a command half as much again up to 512 and adds less and less beyond it, 190 at 1,920 and nothing from 6,000 on: between two pulses the current dies away, and at a small command the same share of the voltage makes less of it the shorter the period is (flown, flight 12: the belt let go at 900 to 1,000 for 500 to 670 at 10 kHz). At 10 kHz nothing is added; the law, the stops and the black box see the command itself.)*
  limit run (CT-60); the driver passes ±7000, and until 3.6.0 it cut every command at ±6000, so that on the chip 3.6.0's catch never had more: found in F28)*. *(3.7.0:
  the bridge is switched at 20 kHz, 10 kHz until 3.6.0 and by command `6B`, PR-35; a command is the same share of the voltage at either rate.)* Positive must make the drive encoder count **down** (backward),
  as `pwm_c` against `drive` in the recordings *(corrected on the owner's decision Q21, 2026-12-15: this said up)*.
  For a positive command one PWM input carries the duty and the other is held at 0, the reverse for a negative one; both at 0 is
  coast. Both inputs must never carry a duty at the same time.

## Sensors

| Sensor | Use | Fixed by |
|---|---|---|
| MPU6050 | gyro ±2000 °/s (16.4 counts per °/s), accelerometer ±2 g, sample rate 200 Hz or more, data-ready on PB12 | datasheet; the units of the data pack's gyro columns |
| Flywheel encoders | magnetic, quoted as 1024 lines: 4096 counts per revolution in quadrature | hardware notes (claimed) |
| Drive encoder | 13-line Hall on the motor shaft, behind a gearbox (ratio: open point O5) | hardware notes |
| Battery | 11:1 divider; reads under 6 V when only USB powers the board | protocol notes, data pack |

- **HW-6** The firmware must not use the MPU6050's on-chip motion processor (its firmware image is not ours to ship). It reads raw gyro
  and accelerometer data and computes the attitude itself ([03-control.md](03-control.md#attitude)).
- **HW-7** Encoder counters are 16 bits. The firmware must read each once per tick and use the signed 16-bit difference from the last
  reading, so wrapping is harmless.

## Power and reset

- **HW-8** Motors receive power only with the battery switch on. A battery reading under 6.0 V means USB power only: the firmware must
  refuse starts (reason 23) and may otherwise run normally (link, telemetry, settings, updates).
- **HW-9** At reset every motor pin is an input. The firmware's first action after reset, before clocks, must be to drive both enable
  pins to their off level and all PWM pins low. The bootloader must do the same.
- **HW-10** The firmware must never write the option bytes (readout and write protection). Setting readout protection level 2 would
  disable the ROM loader for good, and level 1 would make a backup impossible.

## Datasheets

Public documents from the parts' makers; any edition that covers the part.

| Part | Documents |
|---|---|
| STM32F103RC | ST datasheet DS5792 (STM32F103xC/D/E), reference manual RM0008, programming manual PM0056 (Cortex-M3), flash programming manual PM0075, application notes AN2606 (system memory boot) and AN3155 (its USART protocol) |
| MPU6050 | InvenSense product specification PS-MPU-6000A and register map RM-MPU-6000A |
| Drive bridge | Infineon BTS7960 datasheet |
| EEPROM | a 24-series part with two address bytes (32 Kbit or more), for example AT24C32; the part actually fitted: open point O7 |
| USB serial | WCH CH340 datasheet |
| Flywheel encoders | Infineon TLE5012B datasheet (claimed part) |
