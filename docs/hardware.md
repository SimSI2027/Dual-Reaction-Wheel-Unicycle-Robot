# Hardware

Grades: **Verified** (observed on this bike), **Vendor** (vendor text, photo or app; not
checked), **Assumed** (inferred).

| Component | Detail | Grade | Evidence |
|---|---|---|---|
| Vehicle layout | Two wheels in line: passive steered front wheel, driven rear wheel, reaction wheel | Verified | Owner's description of the bike |
| MCU | Marked **STM32F103C6T6**, but reports chip ID **0x410 (medium density)**, F_SIZE **64 KB**, bootloader V2.2; USART3 is used. Readout protection off | Verified | Chip marking in owner photo; `stm32bc dump` |
| Board | 纤毫电子 **DOB(V1.6)**. Buttons RST, S1, S2 (S1/S2 drive the `SET_UP` centre-angle menu); BOOT0 jumper header (`BOOT0 3.3` row; the `GND 3.3V` row below must never be bridged) | Verified | Owner photos, firmware |
| Attitude sensor | MPU6050 | Verified | OLED boot text `mpu6050 init...`; live roll angle |
| Roll balance | Reaction wheel runs when upright and not level, stops when lying on its side. Balances on its own when stood upright | Verified | Owner observation |
| Reaction wheel motor | 12 V BLDC with encoder, ~3000 rpm, 10 W, 0.085 N·m, steel wheel (70 mm per one photo) | Vendor | Description and photos |
| Rear motor | N20 DC gear motor, 5 V, ~300 rpm, belt to rear wheel | Vendor | Description and photos |
| Motor driver | **Conflicting**: text says FM116C; a vendor board photo says TB6612 | Vendor, contradictory | Photo shows a board marked `AI_ONE(V1.4)` that may be a different revision |
| Steering | MG995 servo (per vendor) on TIM4 CH4 (PB9), 20 ms period, centre pulse 1.25 ms | Firmware | Control loop `0x080026D6` |
| Motor outputs | Reaction wheel: TIM3 CH2 PWM + two direction lines; rear drive: TIM3 CH3/CH4 pair; 10 kHz, full scale 7200 | Firmware | `0x080023F8`, `0x08001792` |
| Display | 0.96 inch OLED | Verified | Owner reads it |
| Distance sensor | VL53L0X (laser time-of-flight) expected by firmware but **not detected** | Verified message | OLED: `no vl5310!!!`. A vendor photo shows a small sensor board at the front |
| Indicator LEDs | Blue: solid when powered. Second blue: lights for a few seconds after a BLE write (data received), not on a plain connection. Red: flashing in Phase 1 (battery reading about 3.55), solid after charging, so possibly a low-battery warning | Verified (blue), assumed (red meaning) | Owner observation during Phase 2 tests |
| Bluetooth | Bluetooth Low Energy serial module (`BT-BLE`), service `FFF0`, MTU 247, on **USART2 (PA2/PA3) at 230400**. Model unknown | Verified | `ble-inspect`, `monitor`, firmware init `0x08000960` |
| USB | USB-C with **CH340N** (VID:PID `1A86:7523`; RTS only, no DTR) on USART1 (PA9/PA10, 115200). Powers the board and Bluetooth even with the switch off. **No auto-download circuit**: bootloader only with the BOOT0 jumper + RST. Any byte sent to it hangs the running firmware (USART1 interrupt without handler) | Verified | `ports`, photos, dump, firmware |
| Debug | SWD header | Vendor | Description |
| Battery | 3S LiPo, ~12 V, 500 mAh | Vendor | Description |
| DTR/RTS wiring | Not connected to NRST/BOOT0 (six sequences never reset into the bootloader) | Verified | Phase 3 `dump` runs |
| Opening the port with DTR/RTS inactive | Does **not** reset the board | Verified | No gap over 0.06 s in BLE telemetry while the port opened; OLED did not restart |
| Control loop | 100 Hz (TIM1 update interrupt); balance only for roll 60-120° | Verified (firmware) | `0x0800170C`, `0x080026D6` |
| Size / weight | 150 × 70 × 100 mm, 400 g; board 63 × 44 mm | Vendor | Description |

## Which UART is Bluetooth on?

**USART2** (PA2/PA3, 230400 baud), verified from the firmware (Phase 3). USART1 (PA9/PA10)
goes to the CH340 and is used only by the ROM bootloader; the application never transmits
on it, which is why USB was silent in Phase 1. USART3 serves the `RX3 TX3` connector.

## OLED screen text

```
mpu6050 init...
vl5310 init...
no vl5310!!!
Vx :+ 0
voltage :1390mV
GR: + 8   Dis 1000
Rol :+ 5.8deg
remot_moto: + 0
Cen_SET: 88.0deg
```

(As read out by the owner. `Dis 1000` is probably a placeholder for the missing distance
sensor.)
