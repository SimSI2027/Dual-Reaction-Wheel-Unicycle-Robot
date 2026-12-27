# Unicycle protocol

Xingluo "dual-flywheel offset unicycle". Read from the vendor source (private folder, `Vendor/unicycle/`, not
published) and, since U3, checked against the **robot's own program**, which is a later, different build.
**Every table says which of the two it describes.** Where they differ, the robot's own program counts. Source files:
`User/Main.c`, `System/usart/usart.c`, `Hardware/*`. Machine-readable form:
[`protocol/devices/unicycle.yaml`](../../../protocol/devices/unicycle.yaml).

What this project may transmit, and with which command, is in [safety.md](safety.md). The other frames are documented so
they can be recognised and avoided. **Verified on the robot (2026-12-12): key 8, over classic SPP and
BLE.** The gains in the status line changed to the expected page within 0.35 s of every press
(session U3, [development log](../../development/development-log.md)). Keys and joystick share that parser. Seen on the running
robot since (2026-12-13): stop, start, released, forward, back and both spins. The four diagonals have not been run.

## What the robot's own program does (U3)

Read-only copy of the chip, 2026-12-12, decompiled. Confidence **high** unless marked.

- **The frames are the same**: same parser, states and lengths for keys, joystick, slider and `AA AF`.
- **Parameter frame, checked in this build (U9)**: five lengths, then the values in ASCII digits; a length of 0
  leaves that value alone. The frame fills the page shown (1 to 3), in RAM, within one 5 ms tick, and all
  gains are then loaded again, the roll and pitch zero included. It does not set the EEPROM flag; only key 9
  does. Nothing checks the values. The receive buffer has 50 entries and no limit on the index.
- The joystick sectors, drive targets (12, 10) and turn commands (500, 400) are the same too.
- **The keys are not**:

| Key | On this robot |
|---|---|
| 1, 2 | start, stop, as in the source |
| 3 | **switches heading mode on and off**, then clears the number at once: nothing on the screen |
| 4, 5 | ultrasonic avoidance and follow (no sensor) |
| 6, 7 | in heading mode only: target heading +10, -10 degrees |
| 8 | **next page of gains in the status line** (4 pages, then back). Also picks the page a parameter frame changes. RAM only |
| 9 | **DANGEROUS: saves all 17 settings to the EEPROM** |

- Pages in G-K: `700 3 33 5 25` (roll P I D, turn-rate P I), `40 8 3 1550 3` (turn-rate D, reaction wheel speed
  P I, pitch P I), `50 390 100 25 30` (pitch D, drive speed P I, heading P I), `300 100 0 0 0` (roll and pitch
  zero, times 100). These are the built-in defaults; a saved EEPROM may differ.
- **Settings live in an EEPROM** (I2C address 0xA0) and are read at power-on if valid, zeros included. So
  "all settings are lost at power-off" is not true here. Parameter frames reach pages 1 to 3 only, not
  the zeros.
- **Tilt cut-off, checked in this build**: more than 15° from either zero for 6 ticks sets the motor values
  and the start flag to 0, before the code that switches the motors on. Keys are handled after that, at
  the end of the tick. So key 1 on a robot lying down is undone in the next tick, motors never on.
- **The turn-rate I in use is not the one shown.** While turning it climbs by 1 per tick up to 90, then falls by 0.5 per tick
  to 20 and stays there, whatever was set. A value of 20 or below holds only until the first turn; any parameter frame loads the stored one again.
- Heading target: follows the robot only while the joystick is released.
- EEPROM layout: settings in bytes 1 to 34, high byte first; mark 0x55 at byte 255, which the program writes by itself at the first
  boot of an empty chip. Key 9 writes only the bytes that changed.
- Low battery 22.2 V for 1000 ticks, warning 22.9 V, PWM limits 3500 and 6000, 800 per tick: as the source.
- USB: the received byte is stored and never read. Nothing over USB can control the robot.

## Links

| Link | MCU side | Settings | Direction used by the firmware |
|---|---|---|---|
| Bluetooth module `JDY-31-SPP` (classic SPP, PIN 1234; also BLE service FFE0) | USART2 (PA2/PA3) | 9600 8N1 | commands in, text status out (`usart2_init`, `fputc`) |
| USB, CH340 | USART1 (PA9/PA10) | 115200 8N1 | ANO telemetry out; received bytes are read and discarded (`USART1_IRQHandler`) |

USB cannot carry commands: the USART1 handler stores the byte and nothing ever reads it.

### Classic Bluetooth, SPP (checked 2026-12-12)

This is the module's main side and what the vendor's apps use. Paired in Windows (PIN 1234) it gives two
COM ports; the **outgoing** one is the robot (`stm32bc ports`: `bluetooth-outgoing`; it carries the same
address as the BLE side). The same status line arrives, 4.8 per second, without lost pieces. Writes are
accepted. BLUEV6 sends and flushes every byte by itself, so `uni send` does the same on a COM port, 20 ms
apart.

### BLE (checked 2026-12-12)

The module forwards the MCU's text as notifications on `FFE1` (service `FFE0`), in pieces of up
to 20 bytes, with no pairing. Listen with `stm32bc ble-inspect <address> --label <name>`, then
`stm32bc uni-decode <capture>.bin --link bt`. `FFE1` and `FFE2` are writable. Writes to
`FFE1` **reach the MCU** (key 8 answered, U3). `FFE1` is the data channel and the only one `uni send` writes.
**Never write `FFE2`**: on JDY modules it usually configures the module itself. A few pieces
get lost.

## Which app belongs to this robot

**BLUEV6 is one of its two apps** (confidence high for the vendor package, likely for the build on
the robot). The manual's driving app is the other one, 蓝摇, whose code is packed and unreadable.

| Evidence | Detail |
|---|---|
| Shipped with it | `BLUEV6.apk` in the unicycle folder is byte-identical to the one analysed for the bike |
| Parameter frame | the firmware has a separate parser branch for BLUEV6's `AA AF` frame, with the same five lengths and digits |
| Key 9 | the firmware handles it; BLUEV6 has nine keys, 蓝摇 only eight |
| Stop value | BLUEV6's stop `FF FF` adds up to 510, the firmware's own "released" value |
| Status line | BLUEV6 splits on `A`...`K` and `;`, which is what the robot sends |

It came with the bike because the same seller ships both; the bike's firmware has no parser for it.

BLUEV6 sends **one frame per tap**, byte by byte, with no repeat and no release event: after
"forward" the robot keeps going until "stop" is tapped. On connecting it sends six `FF` bytes,
which the parser ignores when idle. How often 蓝摇 repeats its joystick frame is unknown.

## Commands (`USART2_IRQHandler` in `usart.c`)

| Frame (hex) | Meaning |
|---|---|
| `79 62 KK 0A 0D` | key `KK` (raw byte 1-8, not ASCII) |
| `79 64 A B 0A 0D` | joystick, angle = `A + B` |
| `79 76 VV 0A 0D` | slider; stored and never used |
| `AA AF L1 L2 L3 L4 L5 <digits> 0A 0D` | **DANGEROUS**: BLUE-app parameter write (ASCII digits into the gains, RAM only) |

Source and robot agree here (confidence **high**: read in both programs; keys 1, 2 and 8, the released joystick, forward,
back, both spins and the parameter frame were also seen to work).

### Joystick encoding

`A` and `B` are not two axes. The firmware only uses their **sum**, an angle in degrees, 0 to 510:
0 right, 90 back, 180 left, 270 forward. Two bytes are needed because one stops at 255. BLUEV6 puts
the whole angle in `A` and only the part above 255 in `B`. **There is no magnitude**: speed is fixed
in the firmware. Neutral is 510 (`FF FF`), which is also the value at power-on.

| BLUEV6 button | Frame | Angle | Effect in the source (drive target, turn command) |
|---|---|---|---|
| Stop | `79 64 FF FF 0A 0D` | 510 | 0, 0 |
| Forward | `79 64 FF 0F 0A 0D` | 270 | -12, 0 |
| Back | `79 64 5A 00 0A 0D` | 90 | +12, 0 |
| Left | `79 64 B4 00 0A 0D` | 180 | 0, +500 (spin) |
| Right | `79 64 01 00 0A 0D` | 1 | 0, -500 (spin) |
| Forward left | `79 64 DF 00 0A 0D` | 223 | -10, +400 |
| Forward right | `79 64 FF 3B 0A 0D` | 314 | -10, -400 |
| Back left | `79 64 86 00 0A 0D` | 134 | +10, -400 |
| Back right | `79 64 2B 00 0A 0D` | 43 | +10, +400 |

### Joystick (`APP_Control` in `Main.c`, only in turn-rate mode)

Angle 270 is forward (firmware comment), 510 is released. The drive target is in wheel encoder
counts per 5 ms; the turn command is in gyro counts.

| Angle | Drive target | Turn command | Meaning |
|---|---|---|---|
| 250-290 | -12 | 0 | forward |
| 70-110 | +12 | 0 | back |
| 201-249 | -10 | +400 | forward left |
| 291-339 | -10 | -400 | forward right |
| 21-69 | +10 | +400 | back right |
| 111-159 | +10 | -400 (not at 159) | back left |
| 160-200 | 0 | +500 | spin left |
| 340-359 and 0-20 | 0 | -500 | spin right |
| 510 | 0 | 0 | released |
| 360-509 | 0 | **keeps its last value** | undefined: never send |

**Left is 180, right is 0** (confidence medium-high, was open after U1). BLUEV6's eight button names
fit one rule: a positive turn command is a left turn, and reversing towards the back left needs a
right turn. The turn comments in the source agree; only its two spin comments say the opposite.
**Seen on the robot on 2026-12-13**: both spins turn the expected way.

A spin stops itself when a reaction wheel encoder stays above 160 for about 30 ticks; the manual
calls this the 360 degree limit. Spinning the other way clears it. The limit is on reaction wheel
speed, not on the heading.

### Keys in the vendor source (not this robot)

BLUEV6 labels them only `KEY1` to `KEY9`. For the robot's own keys see [above](#what-the-robots-own-program-does-u3): only
1, 2 and the ultrasonic functions are the same. This table is for other builds of the same kit.

| Key | Effect in the source |
|---|---|
| 1 | **DANGEROUS: start balancing** (no angle, speed or battery check) |
| 2 | stop; does nothing visible when already stopped |
| 3, 8 | none, but the number stays on the screen (row 6, after the volts) until the next key. **Not on this robot**, see above |
| 4 | heading mode: heading +10 degrees. Turn-rate mode: ultrasonic avoidance while forward (inert, no sensor) |
| 5 | heading mode: heading -10 degrees. Turn-rate mode: ultrasonic follow while released (holds the drive target at 0) |
| 6 | heading-hold mode. **DANGEROUS**: the joystick is ignored and the last drive target stays latched |
| 7 | turn-rate mode (default) |
| 9 | **DANGEROUS**: swaps which gain list is shown and which one a parameter write changes |

The user button on the board (PA12) toggles start/stop with a single click.

### Timing and parser hazards

- **No timeout.** A joystick state holds until another joystick frame arrives. A dropped link
  or a closed app leaves the robot driving or turning.
- A key or slider frame that loses its 3rd or 4th byte leaves the parser waiting forever; **no
  later command, including stop, is understood** until power-off. A joystick frame cannot do this:
  the parser always starts again after six bytes, so at worst the next frame is lost too.
- Byte loss inside the MCU is unlikely: the Bluetooth interrupt has priority over the control loop.
- A frame starting `AA` that does not end as expected lets the index run past the 50-entry
  buffer and overwrite other variables. A stray `AA` (noise at power-on) would do the same to every
  later byte, so send at most 49 bytes per power-on until a command is seen to work.

## USB telemetry (`Send_data`, `usart1_niming_report`)

`AA AA F1 30`, then 48 data bytes, then one checksum byte: 53 bytes. Checksum: low 8 bits of
the sum of the previous 52 bytes. Data: 12 IEEE floats, **big-endian**:

| # | Field | Unit |
|---|---|---|
| 1-3 | roll, pitch, yaw | degrees (yaw is unwrapped and drifts; no magnetometer) |
| 4-6 | gyro roll, pitch, yaw | raw MPU6050 counts, 16.4 per degree/s |
| 7-8 | reaction wheel A, B | encoder counts per 5 ms, divided by 20 (about 1 rev/s per unit, assuming 4096 counts/rev) |
| 9 | drive wheel C | encoder counts per 5 ms |
| 10-11 | motor A, B | PWM, limit 3500 of 3599 |
| 12 | motor C | PWM, limit 6000 of 7199 |

Sent by DMA from the 5 ms interrupt whenever the previous transfer has finished: about 200
frames/s (a frame takes 4.6 ms). The first frame after boot is 53 zero bytes. Zero points,
start flag and battery voltage are **not** in this stream. The vendor reads it with the ANO
ground station v4.22 (function byte `F1`, user data).

## Bluetooth status (`send_data_to_blue`)

One text line each time round the main loop, about 5 per second over BLE. Recorded from the
robot, lying on its side and not started:

```
  A:1.7B:-99.0C:24.60VD:0E:0F:0G700H3I33J5K25; 
```

| Tag | Value |
|---|---|
| A, B | roll, pitch (degrees) |
| C | battery volts (two 3S packs in series) |
| D, E, F | reaction wheel A, reaction wheel B, drive wheel (same units as USB) |
| G-K, **on the robot** | the page shown, see [above](#what-the-robots-own-program-does-u3). After switch-on `700 3 33 5 25`: roll P, I, D and turn-rate P, I. Key 8 shows the next page |
| G-K, source only, normally | roll P 700, roll D 33, yaw-angle P 25, yaw-angle I 30, yaw-angle D 0 |
| G-K, source only, after key 9 | wheel-speed P 8, I 3, turn-rate P 5, I 20-90 (ramps), D 40 |

The source prints volts with one decimal; the robot prints two. Both ramp the turn-rate I down to 20 while idle; the robot keeps
showing the stored 25.

## Start, stop and limits (`EXTI15_10_IRQHandler`)

Read in both programs unless marked.

| Item | Behaviour |
|---|---|
| Start | key 1 or one button click; nothing else is checked |
| Tilt cut-off | roll or pitch more than 15 degrees **from the zero** for 6 ticks (30 ms): motors off, must start again |
| Low battery | below 22.2 V for 1000 ticks (5 s): motors off. Below 22.9 V the LED and OLED blink. Readings under 6 V are ignored |
| Output limits | reaction wheels 3500, change at most 800 per 5 ms; drive 6000 |
| Zeros, **on the robot** | roll 3.0, pitch 1.0 degrees, from the EEPROM or the same built-in defaults; the roll zero can change by itself (see [findings.md](findings.md)) |
| Zeros, source only | fixed at roll 1.7, pitch 0.5 degrees |
| CAN (VP230) | **no code uses it** |
| Saved settings, **on the robot** | key 9 writes 17 settings to the EEPROM; nothing else does. Changes by parameter frame are lost at power-off |
| Saved settings, source only | none; no program writes the flash |

## Reworked firmware (private)

A reworked firmware for this robot exists as a private project. Version 1.0.0 is on the robot since 2026-12-14 and was checked lying down
only: the pages, the refused starts (20, 23) and the parser below are seen on the robot, everything about a run is not. The app supports it from 0.6.0, and
treats the stock program exactly as before. What follows is the reworked firmware's own interface, designed in this project.

**How the app tells them apart.** The fourth settings page. The app turns the four pages with key 8 after each switch-on anyway
(the calm settings), so it sends nothing extra to find out.

| Page 4 | G | H | I | J | K |
|---|---|---|---|---|---|
| Stock program | 300 (roll zero × 100) | 100 (pitch zero × 100) | 0 | 0 | 0 |
| Reworked | roll zero × 100 | pitch zero × 100 | version | reason | flags |

- **Version**: major × 100 + minor × 10 + patch, so `100` is 1.0.0. The app uses these extra features of major versions 1 and 2; a
  higher major version is shown, and its zeros are used, but no extra command is sent.
- **Reason** for the last refused start or the last stop by the firmware itself since switch-on; 0 for none. It changes only when
  a start is asked for or a run ends.

  | J | Meaning | J | Meaning |
  |---|---|---|---|
  | 1 | leaned more than 15° | 20 | start refused: not within 3° of the zeros |
  | 2 | battery below 22.2 V for 5 s | 21 | start refused: still moving (more than 1.5° in half a second) |
  | 3 | reaction wheel too fast | 22 | start refused: a wheel is turning |
  | 4 | reaction wheel at full power too long | 23 | start refused: battery below 23.0 V |
  | 5 | drive wheel too fast | 24 | start refused: angles not settled since switch-on |
  | 6 | drive motor at full power too long | 25 | start refused: busy saving its settings |
  | 7 | no command for 3 s (dead-man); 1 s from the open firmware 2.2.0; 63 s from 2.9.1, which holds its place from 1 s on | | |
  | 8 | angle sensor data bad | | |
  | 9 | watchdog reset | | |
  | 10 | control loop late | | |
- **Flags** (a sum): 1 settings came from its saved block; 2 the saved block was unreadable, built-in settings in use; 4 the
  zeros were calibrated and are not saved; 8 the last reset was the watchdog; 16 the last calibration was refused or cancelled
  (cleared by the next one that is taken).
- After a fault the firmware keeps its motors off until the robot has been still for 2 s. A start asked for in that time is
  refused and the reason stays the fault's; the app then says that the start was refused because the fault is still held.

**What changes for the app when a version is shown**

| What | Stock program | Reworked 1.x |
|---|---|---|
| Calm settings | written by the app after each switch-on | already there; the app writes nothing |
| Balance zeros | 3.0 and 1.0, fixed in the app | read from page 4 and used for every angle check |
| Start | taken whatever the posture | refused unless upright within 3°, still, wheels still, battery ≥ 23.0 V. The app sees every wheel read exactly 0 for 2.5 s (1.2 s and "no reaction wheel above 2" until 0.6.0), ends the run with a normal stop and reads the reason once the robot lies still |
| Link lost | keeps its last command | motors off after 3 s without a command (its dead-man; 1 s from the open firmware 2.2.0). The app says so and still does everything it did before |
| A held direction | holds until released | becomes "released" after 0.6 s without a repeat; the app repeats it anyway |
| Its own limits | tilt 15°, battery | also reaction wheel speed (72 for 0.5 s, 85 at once), shown next to the app's limits |
| After each run | nothing | once it lies still the app turns the four pages again and shows why the run ended and the zeros |

**Two commands, to a reworked firmware only.** They ride on the slider frame `79 76 VV 0A 0D`, whose value the stock program
stores and never reads. The app builds them only after it saw a version in the same connection.

| Frame | Effect | When the app sends it |
|---|---|---|
| `79 76 C1 0A 0D` | calibrate the balance zero: average the lean for 5 s, take it into RAM if it was calm and within 2° of 3.0 / 1.0 | once, on the owner's click, in a supervised run after 1.5 s, stick released, reaction wheels below 40, at least 6 s of run time left. A direction, a stop or a fault cancels it. Afterwards, lying still, the app reads page 4: flag 16 means not taken; no flag and unchanged zeros are reported as "unchanged", never as taken. **Also by itself** (owner, 2026-12-14; as of 0.6.2): once per connection, in the first supervised run, when the robot's zeros are not calibrated yet, from 8 s into the run and only once neither reaction wheel's average changes by more than 5 in 3 s, behind the same checks. Any result the robot takes is kept. Never to an open firmware 2.x, which finds its balance point itself |
| `79 76 C2 0A 0D` | factory zeros (3.00, 1.00) again, RAM | on the owner's click, disarmed, lying still, wheels still, then read back. Never by itself (0.6.1 did) |

Neither saves anything. Saving is key 9, which the app cannot build. `79 76 C3` (built-in settings back) is not sent either.

## Open firmware 2.x (from app 0.6.2, experimental)

The project's own open firmware is in [`firmware/`](../../../firmware/README.md); its protocol is [specified](../../firmware-spec/02-protocol.md).
It has run on the robot since 2026-12-20, driven by the app.
Its page 4 shows a version from 200 to 299. Connecting, start, stop and driving use the frames above, so they work with any setting.

Everything below needs two things: the version, read in this connection, and the setting **Open firmware 2.x** (Settings, Experimental; off by
default). `CC` commands travel as `79 78 CC HI LO CRC 0A 0D`, with a CRC-8 over `CC HI LO`.

| Frame | Effect | When the app sends it |
|---|---|---|
| `79 78 60 00 00 C5 0A 0D` | shows page 5: all flags, also those from 32 up | once after the four pages, lying still; and before a turn by angle, because only this page tells whether the turn was taken |
| `79 78 61 00 00 AE 0A 0D` | shows page 6: slack of the drive belt (0.1 counts) and largest change of the drive command (PWM per step) | after page 5, disarmed, lying still |
| `AA AF` with one value for G (0 to 200) or H (250 to 1000), the other lengths 0 | sets that value, **in RAM** | on the owner's click, disarmed, lying still, only while page 6 is shown, then read back. Not taken: nothing more is sent, arming blocked |
| `79 78 10 HI LO CRC 0A 0D`, ±15°, ±45°, ±90° only | turns by this angle on the spot, positive = left | on the owner's click in a supervised run, stick released, reaction wheels below 40, and only if the turn fits in what is left of the run |
| `79 78 11 00 00 C9 0A 0D` | ends the turn where the body is | on the owner's click |
| `79 78 62 00 FF E0 0A 0D` *(firmware 2.3.0 on; owner's approval 2026-12-23)* | the robot sends its black box: what it recorded of the last run 200 times a second ([PR-22](../../firmware-spec/02-protocol.md#the-black-box-bluetooth)). Reads only | by itself after each run, once the robot lies still and its pages were read; at most twice a run. The frames go into the recording (`bb` lines) |
| `79 78 62 00 0S CRC 0A 0D`, S 0 to 5, and `79 78 62 00 FD CRC 0A 0D` *(firmware 2.4.0 on; the owner's order F8, 2026-12-24)* | one slot of the black box; then "I hold it", after which the robot no longer says that a box waits (flag 8192). Read only | by itself after each run, lying still: the slots one by one, a slot that broke off again (at most 14 asks a run), also after a new connection; after a pattern played to its end the end ring (slot 0) is left on the robot |
| `79 78 63 00 TD CRC 0A 0D`, T and D 0 to 3 *(firmware 2.3.0 on; the same approval)* | chooses the turning law T and the driving law D, **in RAM** ([CT-22](../../firmware-spec/03-control.md#laws-to-choose-from-curves-a-wall)) | only by a flight pattern, in a supervised run, while the robot stands between moves; sent again if the robot does not confirm it in its fast data, three times at most |
| `79 78 64 00 00 6E 0A 0D` *(firmware 2.5.0 on; the owner's order F9, 2026-12-24)* | **come home**: the robot turns towards the place the hands let go in, drives there and turns to the direction it faced then; it holds both itself ([CT-24](../../firmware-spec/03-control.md), PR-24) | only in a supervised run, with the stick released, by the button "Come home" or as a step of a flight pattern; sent again if the robot's flag 16384 does not come, four times at most. A direction key ends it; every stop holds. Never with another argument |

Never sent: command `30` (save), `32` (built-in values back), `22` to `24` and `40` (zeros by value, features), `50` (update: it writes flash). An
updater needs its own plan and the owner's approval. A turn of 360° needs about a minute, longer than the approved 30 s of a run.

**A held direction.** Versions from 1.0.0 on let a direction go 0.6 s after its last frame. The app repeats a held direction every 0.4 s to any
firmware that shows a version (before 0.6.2: once a second, so it would have stuttered), and once a second to the stock program as before.
