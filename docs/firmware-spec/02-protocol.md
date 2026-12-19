# 2. Protocol

Every byte the firmware takes in or sends. The frames marked *existing* are those the robot already understands and the Balance
Control app already sends ([protocol notes](../devices/unicycle/protocol.md)); they keep their bytes. Their meaning is restated here as
the open firmware must implement it, which in places is deliberately safer than the original. Frames marked *new* exist only from
version 2.

## Links

| Link | Port | Settings | In | Out |
|---|---|---|---|---|
| Bluetooth module (classic SPP and BLE, one serial stream) | USART2 | 9600 8N1 | commands | status line, about 5 a second |
| USB serial | USART1 | 115200 8N1 | nothing: received bytes are ignored | binary telemetry, 200 frames a second |

- **PR-1** Neither link may ever block the control tick. Receiving must go into a ring buffer (DMA or interrupt, at least 128 bytes),
  sending must use DMA. A full buffer drops new bytes and counts them.
- **PR-2** The USB receiver must stay switched off. No byte arriving on USB may change anything, and none may stop the firmware.

## Commands in (Bluetooth)

| Frame (hex) | Kind |
|---|---|
| `79 62 KK 0A 0D` | key, *existing* |
| `79 64 A B 0A 0D` | joystick, angle = A + B, *existing* |
| `79 76 VV 0A 0D` | short command, *existing* (a slider value in the original apps) |
| `AA AF L1 L2 L3 L4 L5 <digits> 0A 0D` | settings for the page shown, *existing* |
| `79 78 CC HI LO CRC 0A 0D` | command with an argument and a check, *new* |

### Parser

- **PR-3** A frame counts only when it is complete and ends in `0A 0D`. A frame that breaks off, has a wrong length, a wrong second
  byte, a wrong check or a wrong trailer is dropped whole and counted as a link error. The parser then looks for the next `79` or `AA`
  from the byte after the one that started the broken frame.
- **PR-4** A frame is dropped if more than 0.2 s pass between two of its bytes, or if it is not complete within 1.5 s of its first
  byte (the app sends byte by byte, 20 ms apart or more) *(owner's decision Q13, 2026-12-14: was 0.5 s in all)*.
- **PR-5** No input, however long or malformed, may write outside the parser's buffers. Longest valid frame: 34 bytes (a settings frame with five values of five digits).
- **PR-6** A damaged frame must never make a later frame unreadable: after any broken frame the next complete frame must be understood.
- **PR-7** Bytes outside a frame (the app sends six `FF` on connecting) are ignored.
- **PR-8** Every valid frame, of any kind, renews the link: the dead-man of SF-6 ([04-safety.md](04-safety.md)) measures the time
  since the last valid frame.

### Keys

| Key | Open firmware |
|---|---|
| 1 | ask to start; all start checks apply (SF-13 ([04-safety.md](04-safety.md))) |
| 2 | stop: motors off within one tick; cancels a turn and a calibration |
| 8 | show the next settings page: 1, 2, 3, 4, then 1 again (from page 5: 1) |
| any other | ignored: no other key starts, stops, saves or changes a mode |

### Joystick

The angle is A + B in degrees, 0 to 510. There is no magnitude: speeds are fixed.

| Angle | Drive | Turn |
|---|---|---|
| 510 | none (released) | none |
| 250 to 290 | forward, target +12 | none |
| 70 to 110 | back, target −12 | none |
| 201 to 249 | forward, +10 | left |
| 291 to 339 | forward, +10 | right |
| 111 to 159 | back, −10 | right (backing to the left turns the body clockwise, as a car does) |
| 21 to 69 | back, −10 | left |
| 160 to 200 | none | spin left |
| 340 to 359 and 0 to 20 | none | spin right |
| 360 to 509 | none | none: treated as released |

- **PR-9** Drive targets are wheel speeds in drive units (counts per tick). A turn is carried out as described in
  [03-control.md](03-control.md#heading-and-turns).
- **PR-10** A direction holds for 0.6 s after the frame that set it and is then released, unless the same or another joystick
  frame came meanwhile (the app repeats it every 0.2 s while a key is held).

### Short commands (`79 76 VV 0A 0D`)

| VV | Meaning | Taken only when |
|---|---|---|
| `C1` | calibrate the zeros, waiting for calm ([CT-15](03-control.md#zero-calibration)) | running, stick released, no turn |
| `C2` | factory zeros back (roll 3.00, pitch 1.00), RAM only | motors off |
| anything else | ignored (`C3` too: its old meaning is not provided) | |

### Settings frame (`AA AF`)

`L1` to `L5` are the numbers of ASCII digits of the five values that follow, one per slot of the page shown; 0 leaves that slot alone.

- **PR-11** Taken only for pages 1 to 3 and [page 6](#page-6-the-drive-belt), only with the motors off, only if every `Ln` is 0 to 5, the digits match the lengths and
  every new value lies within that slot's bounds ([03-control.md](03-control.md#gains)). Otherwise the whole frame is refused and
  flag 128 is set. RAM only.

### Command frame (`79 78`), new

`CC` is the command, `HI LO` a signed 16-bit argument (high byte first), `CRC` the CRC-8 of `CC HI LO` (polynomial 0x07, initial
value 0, no reflection, no final XOR: CRC-8/SMBUS, whose check value for the ASCII bytes `123456789` is 0xF4).

| Example | Frame |
|---|---|
| turn left 90.0° | `79 78 10 03 84 08 0A 0D` |
| turn right 90.0° | `79 78 10 FC 7C 39 0A 0D` |
| turn left 360.0° | `79 78 10 0E 10 04 0A 0D` |
| end the turn | `79 78 11 00 00 C9 0A 0D` |
| calibrate the zeros | `79 78 20 00 00 43 0A 0D` |
| roll zero 3.00 | `79 78 22 01 2C 44 0A 0D` |
| pitch zero 1.00 | `79 78 23 00 64 C5 0A 0D` |
| save | `79 78 30 53 56 77 0A 0D` |
| update bootloader | `79 78 50 55 50 DE 0A 0D` |
| show page 5 | `79 78 60 00 00 C5 0A 0D` |
| show page 6 | `79 78 61 00 00 AE 0A 0D` |

| CC | Argument | Meaning | Taken only when |
|---|---|---|---|
| `10` | turn, in 0.1° (−3600 to +3600), positive = left | turn by this angle from the present heading ([CT-12](03-control.md#heading-and-turns)) | running, stick released, no calibration |
| `11` | 0 | end the turn where the body is now | a turn is in progress |
| `20` | 0 | calibrate the zeros (same as `C1`) | as `C1` |
| `22` | roll zero × 100, 0 to 600 | set the roll zero by value, RAM | motors off |
| `23` | pitch zero × 100, −200 to 400 | set the pitch zero by value, RAM | motors off |
| `24` | 0 | make the present balance-point estimate the zeros, RAM ([CT-14](03-control.md#balance-point)) | motors off, after a run of at least 10 s |
| `30` | `0x5356` | save gains and zeros to the EEPROM ([06-storage.md](06-storage.md)) | motors off, lying still for 2 s |
| `32` | `0x4446` | built-in gains and factory zeros back, RAM | motors off |
| `40` | feature mask ([CT-17](03-control.md#features)) | switch control features, for tests, RAM | motors off |
| `50` | `0x5550` | restart into the update bootloader ([07-bootloader.md](07-bootloader.md)) | motors off, lying still for 2 s |
| `60` | 0 | show [page 5](#page-5-all-flags) *(owner's decision Q14, 2026-12-14)*. Neither sets nor clears flag 128 | always |
| `61` | 0 | show [page 6](#page-6-the-drive-belt) *(owner's work order S5, 2026-12-15)*. Neither sets nor clears flag 128 | always |
| other | | ignored, flag 128 | |

- **PR-12** A command that is not taken changes nothing and sets flag 128 until the next command that is taken. Every command taken
  or refused is reported as an event on USB ([F3](#f3-event-new)).

## Status line out (Bluetooth)

One line about five times a second (4 to 6), sent in one piece by DMA, never interleaved with anything else:

```
A:<roll>B:<pitch>C:<volts>VD:<fly A>E:<fly B>F:<drive>G<g>H<h>I<i>J<j>K<k>;
```

- roll and pitch in degrees with exactly one decimal; volts with two decimals; the wheels in flywheel and drive units as integers; G to K
  the five numbers of the page shown, integers. Plain ASCII: `-` for negative numbers, `.` as decimal point, no `+`, no exponent.
- **PR-13** Every line must match this pattern, which the app uses:
  `A:(-?\d+\.\d)B:(-?\d+\.\d)C:(-?\d+\.\d{1,2})VD:(-?\d{1,5})E:(-?\d{1,5})F:(-?\d{1,5})G(-?\d{1,6})H(-?\d{1,6})I(-?\d{1,6})J(-?\d{1,6})K(-?\d{1,6})`
  followed by `;`. Anything before `A:` may only be spaces; `\r\n` may follow the `;`.
- The battery value is the measured voltage, also under USB power (then about 3 to 5 V).

### Settings pages

| Page | G | H | I | J | K |
|---|---|---|---|---|---|
| 1 to 3 | the firmware's 15 gains, five per page ([03-control.md](03-control.md#gains)) | | | | |
| 4 | roll zero × 100 | pitch zero × 100 | version: 200 | reason | flags 1 to 16 only (PR-16) |

- **PR-14** Page 1 is shown after power-on. Key 8 shows the next page within one status line.
- **PR-16** K on page 4 is the sum of the flags 1 to 16 only (at most 31). A 1.x app takes a page 4 with any flag it does not know
  for some other page, and would then treat the robot as the stock program. The flags from 32 up are reported in F2; how a 2.x app
  reads them over Bluetooth is open (`firmware/QUESTIONS.md`, Q14). *(Added in S2, see `docs/firmware/REVIEW-S2.md`.)*
- G and H on page 4 are the zeros in use: the firmware's angle checks (SF-1, SF-13) measure from them. The balance-point estimate,
  which the control aims at (CT-14), is reported in F2.
- **Reason**: why the last start was refused or the last run was ended by the firmware itself since power-on; 0 for none. A stop by the
  user (key 2, button, stop by the app) does not change it.

| Reason | Meaning | Reason | Meaning |
|---|---|---|---|
| 1 | leaned more than 15° | 20 | start refused: not within 2° of the zeros sideways or 3° front to back |
| 2 | battery under 22.2 V for 5 s | 21 | start refused: still moving |
| 3 | flywheel too fast | 22 | start refused: a wheel is turning |
| 4 | flywheel command at its limit too long | 23 | start refused: battery under 23.0 V, or USB power only |
| 5 | drive wheel too fast | 24 | start refused: angles not settled since power-on |
| 6 | drive command at its limit too long | 25 | start refused: saving |
| 7 | no valid frame for 3 s | 26 | start refused: no live link (*new*) |
| 8 | angle sensor data missing, frozen or jumping | 27 | start refused: hardware fault (*new*) |
| 9 | reset by the watchdog | | |
| 10 | control step late | | |
| 11 | held at the start (*new*) | 28 | start refused: new firmware not yet confirmed (*new*, [BL-4](07-bootloader.md)) |

- **Flags**, a sum:

| Flag | Meaning |
|---|---|
| 1 | gains and zeros came from the saved block |
| 2 | no valid saved block: built-in gains and factory zeros in use |
| 4 | the zeros or gains in use differ from the saved block |
| 8 | the last reset was by the watchdog |
| 16 | the last calibration was refused or cancelled (cleared by the next one taken) |
| 32 | a turn is in progress (*new*) |
| 64 | a calibration is in progress (*new*) |
| 128 | the last command or settings frame was refused (*new*) |
| 256 | hardware fault: angle sensor or EEPROM not answering (*new*); only the sensor blocks starts (Q5) |
| 512 | running on the internal oscillator (*new*, HW-1) |
| 1024 | trial firmware, not yet confirmed (*new*, BL-4) |
| 2048 | the bootloader went back to the previous firmware (*new*, 07-bootloader) |

### Page 5: all flags

*(Owner's decision Q14, 2026-12-14.)*

| G | H | I | J | K |
|---|---|---|---|---|
| 5 (the page's mark) | the flags, the sum of all of them | 0 | 0 | 0 |

- **PR-17** Page 5 is reached only by command `60`, never by key 8, and stays until key 8 (which shows page 1). A 1.x app never asks
  for it and, should it see it, takes it for neither page 4 nor the stock program. No gain page has 0 in I, J and K, so a 2.x app
  knows it by its mark and those zeros.

### Page 6: the drive belt

*(Owner's work order S5, 2026-12-15: both values can be tuned on the robot after the belt is tightened.)*

| G | H | I | J | K |
|---|---|---|---|---|
| slack of the belt, in 0.1 counts of the drive encoder | largest change of the drive command per tick, PWM | 0 | 0 | 6 (the page's mark) |

- **PR-18** Page 6 is reached only by command `61`, never by key 8, and stays until key 8 (which shows page 1). A settings frame on
  page 6 changes G and H under the conditions of PR-11, with the bounds of [CT-18](03-control.md#the-drive-belt); one that carries a
  value for I, J or K is refused. RAM only; command `30` saves both with the gains, command `32` brings the built-in values back, and
  flag 4 covers them. A 1.x app never asks for this page.

## Telemetry out (USB)

All multi-byte values big-endian. Each frame: `AA AA`, a function byte, a length byte, the payload, then the low 8 bits of the sum
of all bytes before it.

### F1, every tick (existing)

`AA AA F1 30` and 12 IEEE-754 single floats: roll, pitch, heading (degrees, heading unwrapped), gyro roll, pitch, yaw (counts, 16.4 per
°/s, after the firmware's bias correction), flywheel A, B (flywheel units), drive (drive units), flywheel commands A, B, drive command.
53 bytes. These are the data pack's columns, in its units and signs.

- **PR-15** One F1 frame is started each tick if the previous transfer has finished: at least 199 a second. The other frames below
  take the place of an F1 frame, at most one per second in all, except events, which may take up to five in a second, and an F2 at each change of mode *(S18)*. *(S9)* If the previous
  transfer has not finished, an F1 is left out; an F2 or an event is sent in the next tick instead.

### F2, state, once a second (new layout)

*(S18)* And 50 ms after every change of mode: a soft start may begin and end between two seconds. Not at once, so that the first steps of a start keep their F1; the event has the exact moment.

Length byte `22` (34 bytes of payload), so decoders can tell it from the 1.x layout.

| Offset | Type | Field |
|---|---|---|
| 0 | u16 | version, 200 |
| 2 | u8 | mode: 0 off, 1 starting, 2 running, 3 fault hold, 4 hardware fault |
| 3 | u8 | reason (as page 4) |
| 4 | u16 | flags (as page 4) |
| 6 | i16 | roll zero × 100 |
| 8 | i16 | pitch zero × 100 |
| 10 | i16 | roll balance-point estimate × 100 ([CT-14](03-control.md#balance-point)) |
| 12 | i16 | pitch balance-point estimate × 100 |
| 14 | u16 | features |
| 16 | u16 | longest control step since power-on, µs |
| 18 | u16 | longest control step since the last F2, µs |
| 20 | u16 | battery, mV |
| 22 | u32 | ticks since power-on |
| 26 | u16 | ticks the angle sensor was late since power-on *(S7: also ticks with a refused sample or a false edge on its ready line, SF-8)* |
| 28 | u16 | valid Bluetooth frames since the last F2 |
| 30 | u16 | link errors since power-on (broken frames and dropped bytes) |
| 32 | u16 | resets by the watchdog, saturating (kept in a backup register) |

### F3, event (new)

Length byte `0B` (11 bytes): event u8, tick u32 (ticks since power-on), then three i16 arguments.

| Event | Arguments |
|---|---|
| 1 start taken | roll, pitch at the start × 100, battery × 100 |
| 2 start refused | reason, roll, pitch × 100 |
| 3 run ended | reason (0 if by the user), source (1 key 2, 2 button, 3 command, 4 firmware), seconds × 100 |
| 4 turn begun | target × 10, heading × 10, common flywheel speed |
| 5 turn ended | turned × 10, outcome (0 reached, 1 cancelled, 2 time limit, 3 fault), bursts |
| 6 calibration | outcome (0 taken, 1 refused, 2 cancelled, 3 timed out), roll, pitch × 100 |
| 7 settings | 1 frame taken, 2 refused, 3 saved, 4 save failed, 5 defaults back |
| 8 command | command byte, argument, 0 taken / 1 refused |
| 9 held direction released | angle, 0, 0 |
