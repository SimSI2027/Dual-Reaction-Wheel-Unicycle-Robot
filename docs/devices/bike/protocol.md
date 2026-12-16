# Protocol

| Part | Status |
|---|---|
| Bike → PC telemetry over BLE | **Observed on the bike** (2026-12-10); builder confirmed in the firmware (2026-12-11) |
| PC → bike commands | `f:` drive frames reconstructed from the firmware, **verified on the bike** (2026-12-11, Phase 4), see [below](#verified-commands-phase-4) |

# Verified commands (Phase 4)

Sent over BLE to `FFF2` with the bike on its side, 2026-12-11, battery reading 3.79.
Left and right are as seen by a rider facing forward.

| Action | Frame | Observed on the bike |
|---|---|---|
| Stop | `f:0.00s:0.00` | No movement |
| Steer left | `f:0.00s:2.00` | Front wheel turns slightly left |
| Steer right | `f:0.00s:-2.00` | Front wheel turns slightly right |
| Forward | `f:6.00s:0.00` | Rear wheel spins forward |
| Back | `f:-6.00s:0.00` | Rear wheel spins backward |

So **positive speed = forward** and **positive steering = left**.

**Motor dead zone:** speeds 1.00 to 5.00 (10-52 % duty) were accepted but did not turn the
rear wheel (an audible hiss only; 4.00 and 5.00 tried once or twice each). 6.00 (62 % duty)
turns it, unloaded. The load on the floor may need more.

No PID value changed during any of these sends.

`stm32bc drive` also uses the combinations `f:6.00s:2.00`, `f:6.00s:-2.00`,
`f:-6.00s:2.00` and `f:-6.00s:-2.00`, all used in the first floor drive. Speed 6.00 is
enough to move the bike on the floor.

Since 2026-12-12 the app and `stm32bc` steer with **3.00** instead of 2.00 (pulse 1.07-1.43 ms), with the
owner's approval. Left and right at 3.00 passed on its side; together with the
rear wheel and on the floor they have not been run.

The telemetry angle is cut to five characters: below -99.99 the last digit is lost, so the usual "-17.6" on
its side is really -176 (findings.md, 2026-12-12).

# Commands (from the firmware, Phase 3)

Source: read-only dump of the bike's flash through the ROM bootloader (`stm32bc dump`,
2026-12-11), analysed in Ghidra 12.2. Addresses are flash addresses in that dump. No
firmware bytes or decompiled code are published; this section describes behaviour.

## Path

| Item | Value | Evidence | Confidence |
|---|---|---|---|
| UART | **USART2** (PA2 TX, PA3 RX), **230400 baud**, 8N1 | init `0x08000960` called as (72 MHz, 0x38400) from main `0x08000248` | High |
| Receive | Interrupt `0x08000DF0` stores each byte in a 20-byte buffer at RAM `0x20000734`, index `0x20000014`; the index wraps to 0 after 20 bytes. No framing in the interrupt | Vector 54 → `0x08000DF1` | High |
| Framing | **Idle gap**, no terminator, no checksum. The parser `0x08000AC0` runs every second control tick (100 Hz loop → every 20 ms); a frame is complete when the index has not changed since the previous run. The buffer is then parsed and cleared | `0x08000A5C`, `0x08000A4A`, call from `TIM1_UP_Handler` `0x080026D6` | High |
| Frame size | Under 20 bytes (longer frames wrap over themselves). Send one frame per BLE write, at least ~50 ms apart | Buffer size | High |

## Frames

The parser first searches the buffer for `f:` (`strstr`). If found, it is a drive frame;
otherwise the buffer is checked for the six tuning tags. Nothing else is recognised: the
three Phase 2 families are ignored, as observed.

**Drive frame**: `f:` + *speed* + a two-character tag + *steering*

```
f:1.00s:0.00        f:-0.50s:-2.00
```

| Part | Format | Notes |
|---|---|---|
| `f:` | ASCII, at offset 0 | Required; the parser reads values at fixed offsets from the buffer start |
| speed | `d.dd` or `-d.dd` | Offsets 2-5 (or 2-6 with `-`). Must start with a byte in `*`…`?` (`0x2A`-`0x3F`), else speed and steering are both set to 0 |
| tag | any two bytes | Not checked by the firmware. `s:` is used in the whitelist (a letter plus `:` matches the shape the offsets imply) |
| steering | `d.dd` or `-d.dd` | Starts 2 bytes after the speed. Same validity rule |

Each value is read as an integer of hundredths (only the three digits around the point are
used) and divided by 8, truncating toward zero: `1.00` → 12, `-2.00` → -25.

| Variable | Set from | Effect (control loop `0x080026D6`, 100 Hz) | Confidence |
|---|---|---|---|
| `0x20000018` speed | first value / 8 | Drive set-point = value × 60 → rear N20 motor through TIM3 CH3/CH4 (H-bridge pair, 10 kHz, full scale 7200); sign selects the channel. **Applied in every posture.** `1.00` → 720/7200 = 10 % duty. (If a VL53L0X had been found at boot, drive would follow the distance sensor instead; this bike has none) | High (mapping and direction verified) |
| `0x2000001A` steering | second value / 8 | Servo on TIM4 CH4 (PB9), 20 ms period, ~10 µs per count, PWM mode 2: pulse = 125 − value/2 counts → **1.25 ms at 0**, `+2.00` → 1.13 ms, `-2.00` → 1.37 ms. **Applied in every posture** | High (mapping and direction verified) |

Stop: `f:0.00s:0.00` (drive 0, servo at its 1.25 ms centre). A frame with `f:` and a
non-numeric value also zeroes both. **There is no timeout**: values hold until the next
frame, also if the BLE link drops.

**Tuning frames (never send)**: `B_KP_x:`, `B_KI_x:`, `B_KD_x:`, `S_KP_x:`, `S_KI_x:`,
`S_KD_x:` followed by a number set the six PID gains in RAM (`0x200003AC`-`0x200003C0`).
They are not saved: the only flash write (`0x0800327E`, at `0x08010000`) is the centre
set-point, saved from the button menu (`SET_UP` → `Saving...`). The tag copy routine
`0x08000A86` copies past its 12-byte stack buffer for long input, so malformed tuning frames
could also corrupt memory.

**USART3** (`RX3`/`TX3` connector, 230400 baud, interrupt `0x0800349C`) accepts ASCII lines
ending `\r\n`: three digits `n` set steering = (100 − n) × 3, a fourth digit `d` sets
speed = d × 4 + 60 (`0` = stop). Probably for an add-on module. Not reachable over BLE.

**USART1** (CH340 / USB) is initialised at 115200 with its receive interrupt enabled, but
its vector points to the default handler, an endless loop (`0x08000226`). **Any byte sent
from the PC's serial port hangs the firmware**, with the PWM outputs frozen at their last
values. The firmware never transmits on USART1 (hence the silent USB port).

## Telemetry builder (confirms the observed format)

`TIM1_UP_Handler` alternates: one tick reads the battery and runs the command parser, the
next sends telemetry on USART2: `dx\0` + roll × 100 (`%05d`) + gyro (`%05d`) + reaction-wheel
encoder count per tick, negated (`%04d`); then, every other telemetry tick, one of `bpx bix
bdx spx six sdx bat` with a `%f` value cut to 5 characters, cycling over 21 steps. A `pwm`
tag exists but is unreachable (duplicated condition).

`bat` = ADC1 channel 4 (PA4) × 6.6 / 4096, i.e. pin voltage × 2. The firmware calls the
battery low below 3.7 (red LED blinks; steady at 3.7 and above) and shows the same value on
the OLED (`voltage:`). Volts per cell for the 3S pack would need a ~6:1 divider: consistent
with readings (3.5-3.8 on battery, 1.39 on USB power alone), not verified.

Balance output is applied only while roll is between 60° and 120°.

# This bike (observed)

## Transport

| Item | Value | Confidence |
|---|---|---|
| Link | Bluetooth **Low Energy**. No pairing or PIN needed | High |
| Advertised name | `@` followed by 10 hex digits taken from its address | High |
| Service | `0000fff0-0000-1000-8000-00805f9b34fb` | High |
| `fff1` | notify, read, write, write-without-response. Carries all telemetry. Reads as 20 zero bytes | High |
| `fff2` | write, write-without-response. Writes (with response) are acknowledged and light a "data received" LED; no command recognised yet | High (accepted), unknown (parsed) |
| MTU | 247 (negotiated on connect) | High |
| Classic SPP | Not found by a 30 s discovery with the bike on | Medium |
| USB serial (CH340) | **Silent**: 0 bytes at 9600–921600 baud, and 0 bytes at 115200 for 150 s including while upright | High |

## Telemetry

One packet per notification, ASCII apart from one zero byte. No checksum, no terminator.

### Fast packet, 17 bytes, 25 per second

```
64 78 00  <roll: 5 chars>  <gyro: 5 chars>  <wheel: 4 chars>
 d  x  \0
```

Example `dx\0 08898 -0624 -173` (spaces added).

| Field | Scaling | Observed | Evidence | Confidence |
|---|---|---|---|---|
| roll | degrees × 100 | −17.8 on its side; mean 87.8 held upright (52.6 to 129.8 while tilting) | OLED shows `Cen_SET: 88.0deg` | High |
| gyro | raw rate units | 4…15 at rest; −2687…8639 moving | OLED `GR:` showed +8 | Medium-high |
| wheel | unitless, saturates at ±174 (battery 3.56) / ±185 (battery 3.79) | Exactly 0 on its side; pinned at the limit while held upright | Limit scales with battery voltage | Probably reaction-wheel speed (medium) |

### Slow packets, 8 bytes, each about every 0.84 s

3-character tag + 5-character number.

| Tag | Meaning (inferred from name) | Value seen |
|---|---|---|
| `bpx` | Balance P gain | 375.0 |
| `bix` | Balance I gain | 0.000 |
| `bdx` | Balance D gain | -2.20 |
| `spx` | Speed P gain | 65.00 |
| `six` | Speed I gain | 0.050 |
| `sdx` | Speed D gain | 0.000 |
| `bat` | Battery voltage; scale unresolved (volts per cell, or about pack ÷ 3.33) | 3.49–3.61 (Phase 1), 3.77–3.80 after a partial charge; dips when the wheel runs |

## Open questions

- The battery divider ratio (scale of `bat`).

## Commands tested on the bike (Phase 2)

Sent with `stm32bc send` to `FFF2`, write with response, from the whitelist
[`protocol/candidates.yaml`](../../../protocol/candidates.yaml). Every movement frame was
stopped within 1 s. Full record: [findings.md](../../research/findings.md#phase-2-live-tests-2026-12-11).

| Family | Frames sent | Result on its side | Result held upright |
|---|---|---|---|
| BLUEV6 `79 64 p q 0A 0D` | stop, steer left/right | Accepted (LED blink); nothing moved | Front wheel did not turn |
| MiniBalance single letters `Z G C` | stop, steer left/right | Accepted (LED blink); nothing moved | Front wheel did not turn |
| Joy BT `02 XXX YYY 03` | stop, steer left/right | Accepted; nothing moved | Front wheel did not turn |

**Verified commands: none.** No PID value changed during 37 transmitted frames. The
firmware explains why: it only recognises `f:` drive frames and the six tuning tags.
Drive frames were not sent: in each family they go through the same parser as steering.

# Vendor apps (static analysis)

**These do not match this bike's link or telemetry.** Kept because the firmware may share
command bytes with them; that is unverified.

## Sources

| APK | Package / version | Framework | Result |
|---|---|---|---|
| `BLUEV6.apk` | `appinventor.ai_….BLUE` 1.0 (versionCode 1) | MIT App Inventor (YAIL compiled with Kawa) | Fully readable |
| `app.apk` (same file also shipped under a Chinese name meaning "Bluetooth remote app") | `com.minuy.bluerocker` 1.03 (3), label 蓝摇 | Native Java, packed with Tencent Legu | Code encrypted; only manifest and layouts readable |

Permissions:

- `BLUEV6`: `BLUETOOTH`, `BLUETOOTH_ADMIN`, `INTERNET`, `ACCESS_NETWORK_STATE`,
  `ACCESS_WIFI_STATE`. No BLE or location permissions.
- `app.apk`: `BLUETOOTH`, `BLUETOOTH_ADMIN`, `READ_PHONE_STATE`,
  `READ_/WRITE_EXTERNAL_STORAGE`. Bundles Tencent Bugly crash reporting.

What the packed app still shows: it uses the `app.akexorcist.bluetotohspp` library
(classic SPP), and its screen has a joystick, a vertical speed slider, buttons 1–8, a
"test send" box with an "append CR/LF" option and a receive text area. Its command bytes
are **unknown**; unpacking would need a running Android device.

It is not proven that either app was written for this exact bike. `BLUEV6` belongs to the same
seller's dual-reaction-wheel unicycle, whose firmware parses these frames
([devices/unicycle/protocol.md](../unicycle/protocol.md)).

## App transport

| Item | Value | Evidence | Confidence |
|---|---|---|---|
| Bluetooth type | Classic SPP (RFCOMM) | `BluetoothClient` component; second app uses an SPP library | High (for the apps) |
| Service UUID | `00001101-0000-1000-8000-00805F9B34FB` | `runtime/BluetoothClient.SPP_UUID` | High |
| BLE UUIDs | None in either app | No BLE API or permission | High (for the apps) |
| Device name filter | None; lists all paired devices | `列表选择框1$BeforePicking` uses `AddressesAndNames` | High |
| UART baud, module ↔ MCU | Unknown | Not visible from the app | - |

## Commands (app → bike), from `BLUEV6` class `Screen1`

Raw binary bytes. No checksum. Terminator is `0A 0D` (LF then CR). Each button tap sends
**one** frame: there is no repeat and no release event.

### Drive: `79 64 <p> <q> 0A 0D`

`p + q` reads as a joystick angle in degrees (0 = right, 90 = back, 180 = left,
270 = forward). That interpretation is inferred; the bytes themselves are exact.

| Action | Bytes (hex) | p+q | Method | Confidence (bytes) |
|---|---|---|---|---|
| Forward | `79 64 FF 0F 0A 0D` | 270 | `上$Click` | High |
| Back | `79 64 5A 00 0A 0D` | 90 | `下$Click` | High |
| Left | `79 64 B4 00 0A 0D` | 180 | `左$Click` | High |
| Right | `79 64 01 00 0A 0D` | 1 | `右$Click` | High |
| Forward-left | `79 64 DF 00 0A 0D` | 223 | `左前$Click` | High |
| Forward-right | `79 64 FF 3B 0A 0D` | 314 | `右前$Click` | High |
| Back-left | `79 64 86 00 0A 0D` | 134 | `左后$Click` | High |
| Back-right | `79 64 2B 00 0A 0D` | 43 | `右后$Click` | High |
| **Stop** | `79 64 FF FF 0A 0D` | 510 (out of range) | `停$Click` | High |

Whether **this bike's firmware** accepts these bytes: **unverified**.
There is no speed value in these frames.

### Other

| Action | Bytes | Method | Notes |
|---|---|---|---|
| On connect | `FF FF FF FF FF FF` | `列表选择框1$AfterPicking` | Probably flushes the receiver |
| KEY1…KEY9 | `79 62 0n 0A 0D` (n = 1…9) | `KEY1$Click` … `KEY9$Click` | **DANGEROUS: function unknown** (may change mode or save settings) |
| Update parameters | `AA AF L1 L2 L3 L4 L5 <t1><t2><t3><t4><t5> 0A 0D` | `更新参数$Click` | **DANGEROUS: rewrites five control parameters** (probably PID gains), possibly persistently. `Ln` = length of ASCII number `tn`. Never use without a written plan and a record of the old values |

## App telemetry format (not seen on this bike)

ASCII, one record terminated by `;`, with letter-tagged fields:

```
A<v>B<v>C<v>D<v>E<v>F<v>G<v>H<v>I<v>J<v>K<v>;
```

Parsed in `计时器1$Timer`, which runs every 50 ms, reads all waiting bytes, and discards
anything it cannot match. A field is shown only if its letter and the next one are both in
the same chunk.

| Field | Shown in app as | Meaning | Scaling |
|---|---|---|---|
| A–F | Raw text including the letter | Unknown | Shown as sent |
| G, H, I, J, K | Labelled `G:` … `K:`, next to the five parameter input boxes | Probably current values of the five writable parameters | Shown as sent |

Confidence in the format the app expects: **High**. This bike does **not** send it.
