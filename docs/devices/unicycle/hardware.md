# Unicycle hardware

"Claimed" comes from the vendor documents and schematics; "source" from the firmware source.
Measured behaviour is in the [findings](findings.md).

| Part | Detail | From |
|---|---|---|
| MCU | STM32F103RCT6 (256 KB, high density), 72 MHz | claimed, source |
| IMU | MPU6050, DMP at 200 Hz, gyro ±2000 °/s, accel ±2 g, INT on PB12 runs the 5 ms control loop | source |
| Reaction wheels | two brushless motors with built-in drive, PWM PA8/PA11 (20 kHz), direction PC1/PC2, shared enable PB14 | source, schematic |
| Reaction wheel angle | about 30° from vertical, like a roof: tops together, **A in front, B behind**; difference of the two speeds acts on roll, sum on yaw | angle: source; roof and places: seen on bench day 6 ([log](../../firmware/history/BD6-LOG.md#step-2-the-wheels-and-the-switch-on)) |
| Reaction wheel encoders | 2 × TLE5012B magnetic, "1024 lines", on TIM4 (PB6/PB7) and TIM5 (PA0/PA1) | claimed |
| Drive motor | brushed with 13-line Hall encoder, BTS7960 driver, PWM PC6/PC7 (10 kHz), enable PB15, encoder TIM2 (PA15/PB3) | claimed, source |
| Display | OLED (SPI-style, PC12-PC15) | source |
| Bluetooth | serial module on USART2; advertises as `JDY-31-SPP` | observed 2026-12-12, identification likely |
| USB | CH340 on USART1, with the one-key download circuit: **DTR/RTS drive BOOT0 and NRST** | schematic |
| CAN | VP230 transceiver, unused by the firmware | schematic, source |
| Battery | two 3S packs in series, 22.2 V nominal; voltage sensed on PC0 through an 11:1 divider | manual, source |
| Controls | power switch, reset button, user button (PA12), red LED (PB13) | manual |

## OLED (`oled_show`)

| Row | Content |
|---|---|
| 1-3 | motor PWM and encoder for A, B, C |
| 4 | roll, pitch, yaw |
| 5 | **roll zero, pitch zero, yaw target** (on the robot: +3.0 and +1.0; the source has 1.7 and 0.5) |
| 6 | volts, gyro roll, last app key, start flag (1 = balancing) |

## Vendor material (private folder, `Vendor/unicycle/`, never published)

| Item | What it is |
|---|---|
| Operation manual (Chinese PDF) and a machine-translated `English.pdf` | switch, OLED, buttons, app, charging, ANO setup, warnings |
| Tuning notes (`.docx`) | how to measure zero points and check loop signs |
| Software framework and hardware PDF | block diagrams, encoder types |
| Mechanical drawing, pin list (`.txt`), 3 schematics | main board, programmer, motor adapter board |
| Datasheets and STM32 reference PDFs | MPU6050, STM32F103, VP230 |
| Source folder (`Hardware`, `System`, `User`, `scp`) | Keil project, GBK encoded; `scp/XLZN.hex` is a built firmware (**never flash**) |
| Software | ANO ground station, BLUEV6 and 蓝摇 Android apps, XCOM, sscom, CH340 driver, ST-Link driver, mcuisp (a flasher, **never run**) |
| Encoder note (`.txt`) | how the 16-bit encoder counter is read |
