# 2. Protocol

Every byte the firmware takes in or sends. The frames marked *existing* are those the robot already understands and the Balance
Control app already sends ([protocol notes](../devices/unicycle/protocol.md)); they keep their bytes. Their meaning is restated here as
the open firmware must implement it, which in places is deliberately safer than the original. Frames marked *new* exist only from
version 2.

## Links

| Link | Port | Settings | In | Out |
|---|---|---|---|---|
| Bluetooth module (classic SPP and BLE, one serial stream) | USART2 | 9600 8N1 | commands | status line, about 5 a second; if an app asks for it, [fast data](#fast-data-bluetooth) between the lines *(2.0.4)* |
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
| send the black box, every slot | `79 78 62 00 FF E0 0A 0D` |
| laws: turns at once (1), drives with the stride (1) | `79 78 63 00 11 0F 0A 0D` |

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
| `60` | 0 | show [page 5](#page-5-all-flags) *(owner's decision Q14, 2026-12-14)*. Neither sets nor clears flag 128. *(2.0.4)* Sent again within a second while page 5 is shown: the next level of the [fast data](#fast-data-bluetooth) (PR-19) | always |
| `61` | 0 | show [page 6](#page-6-the-drive-belt) *(owner's work order S5, 2026-12-15)*. Neither sets nor clears flag 128 | always |
| `62` | 0 to 5: one slot; `0x00FF`: every slot, the end of the run first; `0x0100`: enough; `0x00FD`: "I hold this run's box" *(F8, 2.4.0)* | send what the [black box](#the-black-box-bluetooth) kept of the last run *(F7, 2.3.0; PR-22)*. Reads only | motors off, and the half second after a run recorded |
| `63` | turning law × 16 + driving law, each 0 to 3 | which of the laws aboard is used *(F7, 2.3.0; PR-23, [CT-22](03-control.md))*, RAM, back to 0 0 at power-on | motors off; or running with the stick released, standing between two moves |
| `64` | 0 | **come home** *(F9, 2.5.0; PR-24, [CT-24](03-control.md))*: turn towards the place the hands let go in, drive there, turn to the direction it faced then | running with the stick released, standing between two moves: no turn that was asked for, no calibration, not at a wall, not already coming home |
| `65` | quarter turns of the drive wheel, signed: 1 to 40 forward, −1 to −40 back (5.2 cm each; 16 = 83 cm) | **drive by distance** *(F11, 2.7.0; PR-25, [CT-25](03-control.md))*: drive so far along the course, stop there | running with the stick released, standing between two moves: no turn that was asked for, no calibration, not at a wall, not coming home, no such drive under way |
| `66` | two signed bytes: the gyro's scale to the left (high byte) and to the right (low byte), in steps of 1/4000 (0.025 %): −127 to 127 each | **the gyro's scale as calibrated** *(F17, 2.9.3; PR-26, [CT-33](03-control.md))*: from now on the direction it faces turns by so much more, or less; RAM, gone at power-on | motors off |
| `67` | two bytes: what, and its value. `00 PP`: the lab's program (0 ends it; 1 the sets and the pushes, 2 the pushes and the random orders, 3 the sets alone, 4 the random orders alone; **from 3.2.0: 1 the tuning of the algorithm's numbers, 3 the duel in pairs**, PR-28). `01 SS`: the set of the standing wheel's hold, 0 to 6 (3.1.0: 0 to 5; **3.2.0: 0 to 3; 3.3.0: 0 to 4; 3.4.0: 0 to 5**, PR-29, PR-30; **3.9.1: 0, 1 and 8 to 11**, PR-39). `02 RR`: the radius of the arcs to come, 12 to 60 cm (the app sends 60, 45, 40, 35, 30, 25, 20, 15 and 12), or 0 for the turning law's own | **the lab** *(F20, 3.1.0; PR-27, [CT-40 to CT-42](03-control.md))*: RAM only, gone at power-on; every other value is refused | `00 PP`: running with the stick released, standing between two moves, as "come home"; `00 00` at any time. `01 SS`: motors off, or standing between two moves. `02 RR`: standing between two moves |
| `68` | | *(3.2.0 to 3.6.0: one of the algorithm's numbers at 70 to 130 per cent, PR-28. **Gone with 3.7.0**, with the lab's tuning that used it: refused, flag 128)* | never |
| `69` | two bytes `KK VV`. `00 00`: the limit run ends. `01 VV`: the lean a plan may ask for front to back, 8 to 26°. `02 VV`: the lean an arc may speed up to, 8 to 22°. `03 VV`: a tip sideways on the spot, 5 to 100 tenths of a degree, to the left and to the right in turn | **the limit run** *(F28, 3.7.0; PR-33, [CT-60](03-control.md), SF-1)*: RAM only; its plan ends with `00 00`, with "come home", when the link's hold begins (SF-6), with a direction of the stick, with another set of the hold and with the run; every other value is refused | `00 00` always; the others running under the hold's set 8 with the stick released, standing between two moves, no lab, no drive by distance, not on the way home |
| `6A` | the top two bits say which part, the other fourteen are its value, signed: `0` cm ahead of home, `1` cm to home's left (each ±1000), `2` tenths of a degree from home's direction, left positive (±1800) | **the true place and heading** *(F28, 3.7.0; PR-34, [CT-61](03-control.md); refused by 3.8.0 and 3.9.0; **again from 3.9.1 under set 11**, PR-39, [CT-72](03-control.md))*: three frames within a second, in this order; with the third the fix is whole. RAM only | running, after the hands let go, not on the way home; from 3.9.1 also no drive by distance under way and the fence not acting |
| `6B` | 10 or 20 | **the drive's PWM** in kHz *(F28, 3.7.0; PR-35, HW-5)*: 20 after switch-on, 10 as until 3.6.0. RAM only | motors off; or running with the stick released, standing between two moves |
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
  reads them over Bluetooth is open (`firmware/QUESTIONS.md`, Q14). *(Added in S2, see `docs/firmware/history/REVIEW-S2.md`.)*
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
| 7 | no valid frame for 63 s (*2.9.1*: after 1.0 s the link counts as lost and the robot holds its place, SF-6; until 2.9.0 this stop came after 1.0 s, until 2.1.1 after 3.0 s) | 26 | start refused: no live link (*new*) |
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
| 2048 | the bootloader went back to the previous firmware (*new*, 07-bootloader). *(3.9.0: with one slot there is no previous firmware; the flag is up in a firmware that was uploaded after the bootloader gave up a trial)* |
| 4096 | a drive ended by itself: a wall was felt, or the reaction wheels were used up; until the stick is released (*F7, 2.3.0*, CT-23) |
| 8192 | the black box of the last run waits: no app has said that it holds it (`62 0x00FD`); from the end of a run until that, or until the next run begins (*F8, 2.4.0*, PR-22) |
| 16384 | it is coming home (command `64`): from the command until it stands at home, gives up, or the stick is moved (*F9, 2.5.0*, PR-24); or it drives by distance (command `65`, *2.7.0*, PR-25); or the lab is under way (command `67 00 PP`, *3.1.0*, PR-27) |
| 32768 | the link was lost in this run (SF-6, *F14, 2.9.1*): every order was ended and the robot holds its place; from 1.0 s without a valid frame until 5 s after the next one, or until the run ends |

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

## Fast data (Bluetooth)

*(F4, 2026-12-21; from version 2.0.4. The owner's decision of bench day 7: runs are made without the USB cable, and what a run needs is recorded over Bluetooth.)*

Short binary frames between the status lines: the angles, the heading, the three wheels and the three motor commands, 50 times a second. Off after
every switch-on. Nothing of the 1.x interface changes, and an app that does not ask never receives one byte of it.

- **PR-19** *Asking.* Command `60` shows page 5, as ever. A command `60` that arrives **less than 1 s after the command `60` before it, while page 5 is
  shown**, steps the fast data to its next level: off → 25 frames a second → 50 a second → off (from 2.2.0, F6: the rate that leaves half the link
  free comes first; until 2.1.1 it was off → 50 → 25 → off). So two commands `60` within a second switch it on, and two more change the rate. An app
  asks until the rate it wants arrives, so it needs not know the order. A command `60` at any other time only shows the page and leaves the level
  alone. The fast data ends, and its queue is emptied, when the page changes (key 8, command `61`), when no valid frame came for 3.0 s (the app is
  gone; until 2.1.1 this was also the time of SF-6, which is 1.0 s from 2.2.0: the frames go on for two seconds after such a stop and tell the fall),
  and with every reset.
  The event of command `60` on USB carries the level as its argument. No app that only reads its pages sends `60` twice within a second; one that did
  would get its status lines between frames it cannot read.
- **PR-20** *Sending.* The status line keeps its form and its rate of 5 a second, and is always sent in one piece: a line that is due goes before
  any frame that waits. Frames are made in the control tick and sent by the main loop, at most four in one transfer. Up to 12 frames wait for the
  link; when 12 wait, the newest is dropped, and the count in the next frame's start byte shows the gap. Making a frame must fit in the
  control step's budget ([05-timing](05-timing.md)).
- **PR-21** *The link's capacity.* 9600 baud carry 960 bytes a second. 50 frames are 650, the one slow frame a second (state or law) 13, the status lines 225 to 280:
  93 to 98 % of the link. On the emulated chip, with the longest status lines a run can have, 50 a second arrive without a gap
  (`tests/target/test_target.py`, part `fast_data`). Whether the Bluetooth module and the PC keep up is measured on the robot, lying down,
  before the first cable-free run (BENCH-DAY-8); 25 a second (61 % of the link) is there for a link that does not.

### The frames

13 bytes: a start byte, 11 bytes of values, and the CRC-8 of the command frames (polynomial 0x07) over the 12 bytes before it. The start byte has its
top bit set, which no byte of a status line has. Values are packed first value first, highest bit first; signed values are two's complement and
stay at the end of their range, with their sign, when the number does not fit.

| Start byte | Frame |
|---|---|
| `100c cccc` | data, 50 a second: made in every tick that divides by 4; `c` = (tick / 4) modulo 32 |
| `101c cccc` | data, 25 a second: every tick that divides by 8; `c` = (tick / 8) modulo 32 |
| `1100 0000` | state: in every tick that divides by 400, at once when it comes on, and in the tick the mode changes; before the data frame of the same tick |
| `1110 0000` | law *(F5, from 2.1.1)*: in every other tick that divides by 200, in the state frame's place: what the control law learned and is about |
| `1100 0001` to `1100 0011` | the [black box](#the-black-box-bluetooth) *(F7, from 2.3.0)*: the head of a slot, ten bytes of it, its end; only after command `62` |
| `1100 0100` | a [note](#notes-of-the-law) of the law *(F7, from 2.3.0)*, when something happens |

So one slow frame a second, as before 2.1.1, and not one byte more on the link: the state in the even seconds, the law in the odd ones. A reader
older than 2.1.1 takes a law frame for damage (its kind is unknown to it) and loses nothing else.

**Data** (88 bits):

| Bits | Value | Unit and range |
|---|---|---|
| 12 | roll, as it is in this tick | ***3.7.0: 0.02°, signed: ±40.94°*** (a limit run leans beyond 20.47°). Until 3.6.0: 0.01°, ±20.47°. A reader tells the two by the firmware's version (settings page 4) |
| 12 | pitch, as it is in this tick | the same |
| 14 | heading in this tick, modulo 163.84° | 0.01°; the state frame has the whole heading |
| 10 | reaction wheel A, the mean since the frame before | 0.25 units, signed: ±127.75 |
| 10 | reaction wheel B, the same | |
| 9 | drive wheel, the mean since the frame before | 0.25 counts a tick, signed: ±63.75 |
| 7 | command of reaction wheel A, the mean since the frame before | 56 PWM, signed: ±3528 |
| 7 | command of reaction wheel B | |
| 7 | drive command, the mean, signed as in F1 | 96 PWM: ±6048 |

The wheels' means are sums of encoder counts, and what a code cannot say (it is rounded to 0.25) is carried into the next frame's sum: the codes of a stretch of
frames add up to the wheel's way over it, to within half a code *(F4: without the carry 25 frames a second lost up to a count of the drive wheel a frame)*.
The first frame after the fast data comes on
is the first that covers a whole stretch of 4 (or 8) ticks.

**State** (88 bits):

| Bits | Value | Unit and range |
|---|---|---|
| 24 | ticks since power-on, modulo 2²⁴ (23 hours) | the data frames after it count on from here |
| 3 | mode, as in F2 | |
| 6 | reason, as on page 4 | 63: 63 or more |
| 12 | battery | 0.01 V |
| 18 | heading, whole | 0.1°, signed |
| 11 | balance-point estimate, roll (CT-14) | 0.01°, signed |
| 11 | balance-point estimate, pitch | 0.01°, signed |
| 3 | sensor samples that were late or missing since the last state frame | 7: seven or more |

**Law** (88 bits; *F5, from 2.1.1*). What a recording could not show before: what the firmware learned about this robot on this floor, and what it
wanted in this second. Nothing here is a command, and no rule of the app may act on it (it is there to fit the model, [CONTROL.md](../firmware/CONTROL.md)).

| Bits | Value | Unit and range |
|---|---|---|
| 4 | phase of the heading's law (CT-19 to CT-21) | 0 holding, 1 a burst, 2 coasting, 3 its let-down, 4 planning, 5 winding up, 6 sweeping, 7 easing, 8 letting down, 9 the last degrees |
| 4 | what is asked | bits: 8 a turn by angle, 4 a turn by key, 2 a drive is steered, 1 the heading hold's own burst |
| 6 | time in this phase | 0.1 s; 6.3: that or more |
| 3 | sweeps of this turn so far | 7: seven or more |
| 12 | heading still to go in this turn; 0 without one | 0.1°, signed: ±204.7° |
| 8 | A + B the law plans for this tick (the wind-up, the sweep's wheels) | units, signed: ±127 |
| 8 | drive speed the plan asks for in this tick | 0.1 counts a tick, signed: ±12.7 |
| 8 | grip: how much of the model's turning the last sweeps gave | 1/80: 0 to 3.19 |
| 7 | creep: how far the body follows the wheels when they are wound, against the model's | 1/40: 0 to 3.18 |
| 6 | cost of a stop: the heading a sweep loses when it ends, as the law expects it | 0.03: 0 to 1.89 |
| 4 | gentle: 1 = the full sweep, less after sweeps that slid | 1/15 |
| 6 | strength of the drive motor against the model's | 0.5 + 0.01 × the code: 0.5 to 1.13 |
| 7 | steering: A + B a drive needs for one degree a second of heading | 0.1: 0 to 12.7 |
| 5 | tyre: the resistance a drive meets, against the model's | 0.1: 0 to 3.1 |

The codes are rounded to the nearest and stay at the end of their range. The frame is made in the control tick like every other (PR-20).

Gyro rates are not sent: at 50 a second they are the angles' differences. A reader: [`prep/fast_frames.py`](../research/data-pack/prep/fast_frames.py)
of the data pack; frames for tests: `protocol/test-vectors.json`.

## The black box (Bluetooth)

*(F7, 2026-12-23; from version 2.3.0. The owner's order: see everything. Bluetooth carries 50 frames a second; the control law works 200 times a
second, and what it did in the moments that matter fits in no link. So the firmware keeps those moments in RAM and sends them after the run.)*

*(F24, 3.3.0; the owner's order of 2026-12-29: "the black box also records the three gyro rates and the exact accelerations asked of the wheels, every tick,
and more of its slots go to fast drives, curves and hard stops".)* 35,184 bytes of RAM, which nothing else used, in six slots of **records of 24 bytes, one
for every control tick** (until 3.2.0: 16 bytes, slots of 600, 400 and four times 300 ticks; what a box is, the head of a slot says: bytes = records × 16 or × 24):

| Slot | Holds | Ticks |
|---|---|---|
| 0 | the end: the last 1.1 s before the motors went off, and the 0.5 s after | 316 |
| 1 to 5 | five moments: 0.3 s before what set each off, and 0.85 s after | 230 each |

A moment is set off by the control law. **Four kinds go first (3.3.0): 8 a drive that passes 0.3 m/s, 9 an arc that begins, 10 the order to stop or to turn back from such a speed, 11 a push of the lab
in a drive.** They are kept apart by their way (law 0: forward or to the left, 1: back or to the right), take the place of any other kind, cut short one that is
being written, and never make way for one. The others: 6 the catch (he let go at the start), 3 a turn's first sweep, 5 a drive's beginning, 4 a wall felt,
**7 a link lost while it moved** *(F17, 2.9.3: the tick in which SF-6 ends a drive, a turn or the way home; flight 5's drive that rolled on after its
link was lost was in no slot)*. One moment is written at a time. A slot is given to a new moment in this order: a free one; the one that holds the same kind made with the same law (the
newer replaces it); else the oldest slot of the kind that holds most. So a run that tries every law keeps one moment of each for as long as there is room.

**A record** (bytes, high byte first):

| Bytes | Value | Unit |
|---|---|---|
| 0–1 | roll | 0.01°, signed |
| 2–3 | pitch | 0.01°, signed |
| 4–5 | heading, modulo 655.36° | 0.01° |
| 6–8 | reaction wheels A and B, 12 bits each | encoder counts in this tick, signed (20 are one unit) |
| 9 | drive wheel | counts in this tick, signed |
| 10, 11 | commands of the reaction wheels A and B | 28 PWM, signed |
| 12 | bits 0–3 the phase of the heading's law (as in the law frame); 16 a drive ended by itself; 32 rolling back from a wall; 64 the firm law (not the gentle one of a held start); 128 Running | |
| 13–17 | 40 bits: the gyro's rates of roll, pitch and heading, 13 bits each; the last bit is 1 in an odd tick | 0.1 °/s, signed (limit ±409.5) |
| 18–22 | 40 bits: the accelerations asked of the reaction wheels A and B in this tick, with the lab's own push, 13 bits each; the drive's command, 14 bits | 1 unit/s², signed (limit ±4095); 1 PWM, signed |
| 23 | in even ticks the drive speed the plan asks for (0.25 counts a tick, signed); in odd ticks the heading still to go (degrees, signed) | |

Until 3.2.0 byte 12 was the drive command (48 PWM), byte 13 the phase and its bits, byte 14 what the law wanted of A + B (even ticks) or A − B (odd; 12 units/s²) and byte 15 what byte 23 is now.

- **PR-22** *Fetching.* Command `62` is taken only with the motors off, and not in the half second after a run that slot 0 still records. It changes
  nothing in the robot: the box stays as it is, and may be fetched again. *(F8, 2.4.0: the box is kept until the next run begins, over a lost link, a new
  connection and a start that is not taken; flag 8192 says that it waits, until `62 0x00FD`. A fetch that broke off goes on with the slot it broke in: the app asks
  for one slot at a time. A catch whose second the start's slot holds anyway takes no slot of its own.)* While a fetch is under way the fast data pauses; the status line keeps its
  rate and goes first, as ever (PR-20). A fetch ends by itself with its last frame, with `62 0x0100`, when the link is lost (SF-6), and when the motors come
  on: **a new run clears the box**. Everything is sent as frames of the fast data's size and checksum, so a reader of the fast data needs
  nothing new to tell them apart:

| Frame | Start byte | After it (88 bits) |
|---|---|---|
| head of a slot | `C1` | slot (4 bits), kind (4: 0 empty, 1 the end, 2 the start, 3 turn, 4 wall, 5 drive, 6 catch, 7 a lost link, 8 fast, 9 arc, 10 hard stop, 11 push), the law the moment was made with (4; of the kinds 8 to 11 the way), records (12), the tick of the last record modulo 2²⁴ (24), records before what set it off (12), the reason the run ended with (6), run since power-on modulo 256 (8), turning law (4), driving law (4) |
| data | `C2` | a count from 0, modulo 256 (8), then ten bytes of the slot's records, oldest record first; the last frame is filled with 0 |
| end of a slot | `C3` | slot (4), 1 if this was the last slot asked for (4), data frames sent (16), CRC-16 of the ten bytes of every data frame, the filling included (CCITT-FALSE: polynomial 0x1021, begun with 0xFFFF; 16), the slot's bytes without the filling (16) |

  A reader takes a slot as whole only if every count is there and the CRC-16 fits. All six slots are 3,519 data frames, 46 KB: about a minute on this
  link; the end of the run comes first and takes 13 s. Reader: `prep/fast_frames.py` (`box`); the firmware's own test (`tests/host/test_blackbox.c`) is
  read with it.

### Notes of the law

- **PR-23** *(F7, from 2.3.0.)* When the law decides something that a reader of the run should know at once, it says so in one frame with the start
  byte `C4`, queued with the fast data and therefore only while that is on: ticks since power-on (24 bits), what (4), the turning law and the driving law
  in use (4 each), two numbers (16 bits each, signed), and *(3.1.0)* the upper four bits of "what", for the notes from 16 on (0 in every version before):

| What | Meaning | The two numbers |
|---|---|---|
| 1 | the laws were chosen (command `63` was taken) | 0, 0 |
| 2 | a wall was felt: the drive lets go and rolls back (CT-23) | the speed the wheel lacked, in 0.1 counts a tick; how far it was behind its plan, in counts |
| 3 | rolled back, standing | 0, 0 |
| 4 | the run that keeps its speed lets its heading go (CT-22) | half of A + B at that moment; 0 |
| 5 | the run that holds its line stops: its reaction wheels are used up (CT-22) | the speed it had, in 0.1 counts a tick; 0 |
| 6 | *(2.5.0)* where it stands from home, once a second while it runs | cm ahead of home, as home faces; cm to its left |
| 7 | *(2.5.0)* how it faces, in the other half second | 0.1° it faces away from home's direction, left positive; 0.1° its course does |
| 8 | *(2.5.0)* it has come home, or has given up on the way and faces as at home where it is | mm from home; 0.1° off home's direction |
| 9 | *(2.7.0)* a drive by distance (command `65`) has ended as it was ordered | mm the wheel rolled along its course (back: negative); mm it stands beside its line |
| 10 | *(2.7.0)* a touch from the side (CT-23): a sweep that something held, or a drive pushed off its heading | a sweep: 0.1° it had turned; 0.1° it had still to go (left positive). A drive: 0; 0.1° it was off |
| 11 | *(2.8.0; both parts from 2.9.0)* what the filter has learnt of the sensor's misfit from its own turns, on top of the board file (CT-26): 2 s after a run's beginning, and when either part has moved by 0.1 % of a turn (0.06°) | 0.01 % of a turn (0.0057°) that the board file would still read as roll: the pitch's part of the upright's error (negative: the sensor reads more than the file says); the same for the roll's part |
| 13 | *(2.9.3)* the gyro's scale this run is flown with (PR-26, CT-33): told once as a run begins, if command `66` was taken since power-on | to the left, steps of 1/4000, signed; to the right |
| 12 | *(2.9.1)* the link was lost and is back (SF-6): told in the first tick after the next valid frame, if the fast data is still on (it ends 3.0 s after the last frame, PR-19) | 0.1 s it was lost for; what was ended then, as bits: 1 a turn by angle, 2 a drive by distance, 4 the way home, 8 a direction that was held |
| 15 | *(3.1.0, the lab, PR-27, CT-41)* a slot of the lab is over; notes 16 to 18 follow | 100 × the slot (0 to 13, in 3.1.0 0 to 11, from 3.2.0 0 to 15; 20 to 25: the calm after a round of random orders) + the hold's set (3.2.0, in the tuning: 10 + the number that is tried); 0.1 of its score, the less the better |
| 16 | *(3.1.0)* ... while it stood | 0.1 flips a second of the drive's command; 0.1 °/s of the body's rate front to back |
| 17 | *(3.1.0)* ... | 0.1 °/s of its rate sideways; 0.1 mm a second the standing wheel rolled |
| 18 | *(3.1.0)* ... its moves (slots 0 to 13) | mm the wheel went to and fro in its quarter turn; 0.1 s the turn and the short drive took |
| 19 | *(3.1.0)* the lab's sets are over | the set it keeps (−1: it ended before it could tell, and has the set it had before); 0.1 of that set's score (3.2.0: ten times the pairs the winner was judged by; after the tuning 0) |
| 20 | *(3.1.0)* a push of the lab's own begins | the axis: 1 front to back (PWM on the drive's command, 80 ms), 2 sideways (units/s² of A − B, 60 ms), 3 about the vertical (units/s² of A + B, 100 ms); its size, signed |
| 21 | *(3.1.0)* the hold's set was chosen (`67 01 SS`); *(3.1.1)* or a slot of the lab begins with it, so that the app can say its number | the set; 0, or the slot that begins, 1 to 14 |
| 22 | *(3.1.0)* the radius of the arcs to come was asked for (`67 02 RR`) | ten times the cm it has now, and 1 more if that is the one asked for; 0 |
| 23 | *(3.1.0)* a random order of the lab's begins | what: 1 the lean sideways, 2 the speed, 3 the turn; 0: the round's orders are over. Its size: 0.01°, 0.1 counts a tick, 0.1 °/s |
| 24 | *(3.1.2, CT-45)* a drive has shown how rolling pulls it to one side | what this drive showed; what the law now expects: 0.1 units/s² of A + B, positive = left |
| 25 | *(3.2.0, CT-47)* the old law took the robot back from the algorithm for a second: it shook or leaned | 0.1 °/s of the body's rate front to back, smoothed over a quarter of a second; the same sideways |
| 26 | *(3.2.0, CT-48)* a pair of the lab is over | 100 × the pair (1 to 8) + the new set of the pair, 2 or 3 (in the tuning: 10 + the number); 0.1 points by which the new one (the changed number) was better than the old; −990: the old law had to take the robot back |
| 27 | *(3.2.0, CT-48)* how sure the duel's winner is; follows note 19 | 0.1 points of its mean lead over set 1 (if set 1 stays: how far the better new set was behind, negative); 0.1 of that lead divided by its own scatter (0 if set 1 stays) |
| 28 | *(3.2.0, CT-47)* one of the algorithm's numbers was set, by the lab's tuning or by command `68` | which, 0 to 3; its per cent of the computed value, 70 to 130 |
| 30 | *(3.7.0, PR-33)* a limit run was told (command `69`) | what: 0 it ends, 1 the lean front to back, 2 the lean into an arc, 3 a tip on the spot; its value in degrees (the tip: 0.1°, signed, positive = to the left) |
| 31 | *(3.7.0, PR-34)* a true place and heading was taken (command `6A`) | mm it moves home by; 0.1° it turns home's direction by (both after their bounds). **3.9.1**: a fix that a bound cut says −(mm) − 1 in `a`: told again, the rest is taken |
| 32 | *(3.7.0, PR-35)* the drive's PWM rate was told (command `6B`), also where it was that rate already | kHz; 1 if it changed |
| 33 | *(3.7.0, set 8)* the gyro's zero about the vertical in use, 2 s after a start and every 30 s (why forward drifts in motion is not known: F28-LOG) | 0.001 °/s; the sensor's temperature, 0.01 °C |
| 38 | *(3.9.1, set 11, CT-71)* two readings of the real chip, after each note 33 and once when the motors go off | 0.01 g the accelerometer felt at most since the note before (the first of a run: between motors-on and free flight); samples the thermometer's raw reading stood still at most (6,000 at most) |
| 39 | *(3.9.1, set 11, CT-71)* the gyro's zero is lost, said once as it happens | 1 a knock was felt, 2 the thermometer does not move; 0 |
| 40 | *(3.9.1, set 11, CT-73)* a round of the ring is over | the rounds flown so far (negative: it was one to the right); 0.1 units of A + B the round took |
| 41 | *(3.9.1, set 11, CT-73)* ... and in the tick after | mm the wheel was off its circle at most in that round, as the robot counts; 0.1° it leant in the middle |
| 14 | *(3.0.0)* what the law believes of its drive belt (CT-38): told in a run when the slack has moved by 1 count or the friction by 0.15 since it was last told | the slack, 0.1 counts; the drive's friction while it rolls slowly, 0.01 of the belt model's |

  A note that meets a full queue is offered again in the next tick. Nothing in the robot depends on whether anyone reads them.
- **PR-24** *(F9, from 2.5.0; the owner's order of 2026-12-24.)* **Home is the robot's own.** The place and the direction in which the hands let go are
  kept by the firmware for the whole run ([CT-24](03-control.md)); no app holds them, and a new start sets new ones. Command `64` with the argument 0 asks it
  to come home; any other argument is refused. It is taken only in a run, with the stick released, while the robot stands between two moves. Flag 16384 is
  set while it is on its way. A direction or a turn of the joystick ends it at once (the robot is the driver's); a turn by angle (`10`) that is asked for
  meanwhile is refused; every stop of 04-safety holds as in any move. It ends with note 8, which says how far from home and how far off its direction the
  robot counts itself. **What it counts is not what is**: the place comes from the drive wheel's counts and the heading, the heading from the gyro alone
  (AT-7), and neither sees the floor. Notes 6 and 7 tell both twice a second while a run lasts, whether anyone asked or not.
- **PR-25** *(F11, from 2.7.0; the owner's order of 2026-12-25: "a lap is driven by distance, not time".)* **A drive by distance.** Command `65` carries
  a signed number of quarter turns of the drive wheel (780 counts, 5.2 cm each), 1 to 40 either way; 0 and anything beyond are refused. It is taken
  under the conditions of command `64`. The firmware drives with a joystick of its own along its course ([CT-25](03-control.md)), at the speed of the
  driving law that is chosen, and stops by itself; flag 16384 is set from the command until it stands at its end (the same flag as on the way home: an
  app waits for it to go out). A direction or a turn of the joystick ends it at once, "come home" ends it, a wall ends it as it ends any drive, and
  every stop of 04-safety holds. It ends with note 9 when it went as ordered; after a wall there is note 2 or 10 and no note 9.
- **PR-39** *(F32, from 3.9.1; the owner's order of 2027-01-01: "New behaviour is set 11; set 10 stays tick for tick", and his approval: "command 6A again
  (true place and heading, bounded, blended in, RAM only), now also from the arrow keys".)* **Set 11, the true place again, and the ring.** `67 01 SS`
  takes 0, 1, 8, 9, 10 and 11 (`67 01 0B`; set 11 is on after switch-on, `67 01 0A` is 3.9.0's behaviour again). **Command `6A` is back, under set 11
  only** (3.8.0 and 3.9.0 refuse it): three frames within a second, in this order, the top two bits the part and fourteen signed bits its value: `0` cm ahead
  of home, `1` cm to home's left (each within 1,000), `2` tenths of a degree from home's direction, left positive (within 1,800). It is taken running, after
  the hands let go, with no order under way (no drive by distance, not on the way home, the fence not acting). With the third the fix is whole
  ([CT-72](03-control.md)): at most 20 cm and 15° of it are taken, 3 m and 3,600° from all fixes of a run, over half a second, and note 31 says by how much (negative in `a`: a bound cut it, and the doubt stays until a fix is taken whole).
  Three frames of zeros say "this is home, and I stand straight". RAM only. **The ring** ([CT-73](03-control.md)) is told by turns that exist: under set 11,
  with a drive by distance under way, three full circles the same way (`10` by +360° three times, or by −360°), each asked before the one before it is
  over; the third means "rounds on this circle, on and on". **No other frame is new, and no stop is changed.** **Note 38**: two readings of the real chip,
  after each note 33 and once when the motors go off (a: 0.01 g the accelerometer felt at most since the note before; b: samples the thermometer's raw
  reading stood still at most, 6,000 at most). **Note 39**: the gyro's zero is lost, said once as it happens (a: 1 a knock was felt, 2 the thermometer does
  not move; [CT-71](03-control.md)). **Note 40**: a round of the ring is over (a: the rounds flown so far, negative for one to the right; b: 0.1 units of
  A + B the round took). **Note 41**, in the tick after: a: mm the wheel was off its circle at most in that round, as the robot counts; b: 0.1° it leant.
- **PR-38** *(F30, from 3.9.0; the owner's order of 2027-01-01: "Set 9 stays tick for tick as the way back; set 8 may go. New behaviour is set 10. No stop
  changes".)* **Set 10, and the endless eight.** `67 01 SS` takes 0, 1, 8, 9 and 10 (`67 01 0A`; set 10 is on after switch-on, `67 01 09` is 3.8.0's
  behaviour again); everything else is refused as before. **No other frame is new.** The endless eight ([CT-69](03-control.md)) is told by turns that exist:
  under set 10, with a drive by distance under way, a full circle (`10` by ±360°), the opposite full circle and the first again, each asked before the one
  before it is over; the third means "on and on". **Note 36**: a lap of the eight is over (a: 100 times the laps plus twice the lean told for the next, in
  degrees; negative: the body said no, or the figure ends here). **Note 37**: the middle of A + B over the lap before.
- **PR-37** *(F29, from 3.8.0; the owner's approval of 2026-12-31: "RULES AS DIALS, the first ten: one frame, RAM only, bounded as in F28-LOG section 18,
  back to normal at power-off".)* **A rule as a dial, and the landing.** Command `6C DD VV`: DD 0 to 11 one of twelve rules ([CT-63](03-control.md)), VV
  within its bounds or 0 for "as built" (dial 4: 10 or 20 only); DD 12 to 15 the landing's sides in steps of 5 cm, ahead 20 to 200, behind, to the left and to
  the right 4 to 100, never 0 ([CT-64](03-control.md)); `FF FF` every rule as built, which keeps the landing. Anything else is refused. Taken with the motors
  off, or in a run with the stick released while the robot stands between two moves (no turn, no arc, no drive by distance, not on the way home). RAM only,
  gone at power-off. Note 35 confirms a dial (which, its value); **note 34** says that the fence ended what was under way (cm ahead of home, cm to its left).
  **The sets that are left**: `67 01 SS` takes 0, 1, 8 and 9; 5 and 7 are gone, and everything else is refused. **Command `6A` is gone** (the owner: "NO
  CAMERA: assume there is none"): it is refused.
- **PR-36** *(F28, from 3.7.0; the owner's approval of 2026-12-30: "New behaviour is a new set 8. Sets 5 and 7 stay tick for tick; every other set may go, but keep
  the old law the guard needs. Free at least 4 kB and 0.2 ms first.")* **The sets that are left.** `67 01 SS` takes **0, 1, 5, 7 and 8**: 0 and 1 the old law (without and
  with the hum: what the guard hands the robot to), 5 the set that rides (3.4.0), 7 room to catch itself (3.6.0), **8 the lean ([CT-57 to CT-59](03-control.md)), in force
  after switch-on**. `67 01 07` and `67 01 05` go back to flight 11's and flight 10's behaviour without a write; under them the firmware behaves as 3.6.0 did, tick for
  tick (`algorithm/live/same.py`). Sets 2, 3, 4 and 6 are gone: `67 01 02`, `03`, `04`, `06` and everything beyond 8 are refused. Of the lab (`67 00 PP`) only `00 00`
  and `00 02` are left (the pushes and the random orders standing, one small push in a drive, PR-29); `00 01`, `00 03` and `00 04` are refused, and so is command `68`.
  Notes 19 and 26 to 28 are no longer told. **In the fast data roll and pitch are in steps of 0.02°** (±40.94°; until 3.6.0 0.01°, ±20.47°): a limit run leans further
  than the old frame could say.
- **PR-35** *(F28, from 3.7.0; the owner's approval of 2026-12-30: "The drive's PWM at 20 kHz, and a frame that switches 10 and 20 for a comparison by ear.")* **The
  drive's PWM.** After switch-on the drive's bridge is switched 20,000 times a second (10,000 until 3.6.0). Command `6B` with the argument 10 or 20 chooses the rate;
  anything else is refused. It is taken with the motors off, or in a run with the stick released while the robot stands between two moves. The share of the voltage a
  command stands for is the same at either rate, from the first period on (HW-5). What the law had learnt of its motor's strength counts a quarter after a change and is
  learnt again. Note 32 tells the rate each time the command is taken, so that the app can ask again for a frame that was lost. RAM only: the next switch-on has 20.
- **PR-34** *(F28, from 3.7.0; the owner's approval of 2026-12-30: "One new frame that tells the robot its true place and heading: RAM only, bounded, blended in
  smoothly.")* **The true place and heading.** Command `6A` carries one of three parts in its top two bits and the part's value in the other fourteen, signed: 0 the
  centimetres ahead of home, 1 the centimetres to home's left, 2 the tenths of a degree by which the robot faces away from home's direction (left positive), as something
  that sees the floor has them (`camera/`: a webcam above it and a tag on the robot's top). The three come in this order within a second (200 ticks); with the third the fix is whole. A part out
  of order, late, or beyond ±1000 cm or ±180.0° ends the fix and is refused. It is taken only in a run, after the hands let go, and not on the way home. What the fix
  differs by from what the robot counted goes in over half a second, bounded at 20 cm and 15° a fix and at 40 cm and 45° for all fixes of a run ([CT-61](03-control.md)); note 31 says by how much. Nothing is
  written; a robot that is never told flies as before.
- **PR-33** *(F28, from 3.7.0; the owner's approval of 2026-12-30: "LIMIT RUNS only, told by one new frame, RAM only, over at the end of the run: the robot's lean stop
  at 30 degrees front to back and 25 sideways, the app's stop behind it, planned drive command up to 7,000. Falls are the purpose there.")* **The limit run.** Command
  `69 KK VV`. `01 VV`: from now on a plan's start, stop or reversal may lean VV degrees front to back, 8 to 26. `02 VV`: an arc that goes round speeds up until its
  circle leans VV degrees, 8 to 22. `03 VV`: on the spot the body is tipped sideways by VV tenths of a degree, 5 to 100, for a quarter of a second, to the left and to
  the right in turn, and is to stand again; refused while the tip before it is still asked for. `00 00` ends the limit run and is taken at any time. The others are taken
  only under the hold's set 8, in a run with the stick released, while the robot stands between two moves, no lab plays, no drive by distance rolls and it is not on its way home. While a limit run lasts, **SF-1 is at 30°
  front to back and 25° sideways** (04-safety) and a plan counts on a drive command of 7,000 ([CT-60](03-control.md)). *(The gate after part 4, F28.)* **Its plan ends** with `00 00`, with "come home" (`64`), when the link's hold begins (SF-6: no limit run without a link), with a direction
  of the stick and with the run: from that tick the plan leans and commands as in any run. **Its wide SF-1 goes** once the body has been within 10° of both zeros for
  half a second (100 ticks), 3 s (600 ticks) after the plan's end at the latest: ended in the middle of a lean of 20° it would otherwise stop the motors in that tick.
  Another set of the hold ends both at once (a set is chosen standing). A new `01` or `02` begins it again. Note 30 tells each frame that was taken, so that the app
  can ask again for one that was lost. Every other stop is as in any run.
- **PR-32** *(F27, from 3.6.0; the owner's order of 2026-12-30: "New behaviour is a new set 7; sets 1, 4, 5 and 6 stay tick for tick. Sets 0, 2 and 3 may go for
  room.")* **Room to catch itself.** `67 01 07` chooses the hold's set 7 ([CT-53, CT-54, CT-55](03-control.md)), which is **in force after switch-on**; `67 01 08` and
  beyond are refused. `67 01 00` to `67 01 06` choose the sets of 3.5.0, which behave as in 3.5.0 tick for tick from the moment they are told
  (`algorithm/live/same.py`); none was removed. No frame is new. In the fast data the drive's command is told in steps of 96 up to 6,048: a command beyond that
  reads 6,048 there; the black box has it whole.
- **PR-31** *(F26, from 3.5.0; the owner's order of 2026-12-30: "firmware 3.5.0, a new set 6 ... Set 6 is on after switch-on only if it beats set 5; otherwise ship it
  as a choice and say so.")* **Arcs under the law.** `67 01 06` chooses the hold's set 6 ([CT-52](03-control.md)); `67 01 07` and beyond are refused. **Set 5 is still
  the set after switch-on**, and `67 01 00` to `67 01 05` choose the sets of 3.4.0, which behave as in 3.4.0 tick for tick (`algorithm/live/same.py`). Orders are taken
  under set 6 as under sets 4 and 5 (PR-29). No frame is new. Note 5 (an arc was cut because its wheels are spent) is also told when set 6 cuts an arc before it begins.
- **PR-30** *(F25, from 3.4.0; the owner's order of 2026-12-29: "The new behaviour is a set of its own, on after switch-on; sets 0 to 4 stay tick for tick, so that we
  can go back without writing.")* **The set that rides.** `67 01 05` chooses the hold's set 5 ([CT-51](03-control.md)), which is in force after switch-on; `67 01 00` to
  `67 01 04` choose the sets of 3.3.0, which behave as in 3.3.0 tick for tick (`algorithm/live/same.py`); `67 01 06` and beyond are refused. Orders are taken under set 5 as
  under set 4 (PR-29). No frame is new. **Note 29** (a = per cent of the computed lean for an acceleration that it now plans with, b = per cent the last reading said) is told
  whenever the robot has read its own lean in a change of speed (CT-51).
- **PR-29** *(F24, from 3.3.0; the owner's order of 2026-12-29: "Take every new command in the tick it arrives. The newest one wins. Never a silent
  wait.")* **Orders under the set that always answers.** The hold's set 4 ([CT-50](03-control.md)) is new: `67 01 SS` takes 0 to 4. Under it, and only
  under it, `10` (turn), `64` (come home) and `65` (drive by distance) are taken at any time while the robot runs with the stick released, also in the
  middle of another order: the newer one takes its place. The one exception is as before: a turn asked for while a drive by distance rolls forward under laws other than 0 is
  an arc of that drive, and one the other way round replaces the arc under way. An order that comes while the robot is still Starting is kept, the
  newest one, and given in the tick it runs. Flag 16384 stays up while an arc's rest is owed (CT-50). **`67 00 02` in a drive by distance** (every set) is
  **one small push** of the lab's list (700 PWM on the drive, 500 or 400 units/s² on the reaction wheels, 60 to 100 ms; the next of the six each time, told by its note) and
  leaves the drive as it is; under set 4 the frame is refused for 1.5 s after such a drive, so that one that comes late does not begin the lab's whole program.
  Standing it is the program, as ever. The duel (`67 00 03`) compares sets 2 and 4 with set 1 (3.2.0: 2 and 3). No new frame and no new argument but `01 04`, which 3.1.1 had.
- **PR-28** *(F23, from 3.2.0; the owner's approval of 2026-12-28: "the robot may change its own numbers in flight, RAM only, each within 30 % of the
  computed value, in lab runs, and keeps what won until power-off. One new frame may send such numbers, bounded, in lab patterns only".)* **The
  algorithm's numbers.** Command `68 NN VV` sets number NN (0 to 3) to VV per cent (70 to 130) of what `algorithm/law.py` computed; nothing else is
  taken, nothing is saved, and the firmware holds the bound itself whoever asks (the lab's tuning, [CT-48](03-control.md), goes through the same
  door). Note 28 tells each change. **Command `67` from 3.2.0**: `00 03` is the duel in pairs, `00 01` the tuning of the winner's numbers, `00 02`
  and `00 04` as they were; `01 SS` takes 0 to 3 (the sets 2 to 6 of 3.1.1 are gone: 0 the old law quiet, 1 the old law with the hum, 2 the algorithm,
  3 the algorithm with the hum).
- **PR-27** *(F20, from 3.1.0; the owner's approval of 2026-12-28: "lab runs: flight patterns in which the robot switches between settings by itself
  in mid-run and gives itself small pushes, to gain data. One new frame for it, RAM only, bounded values, in lab patterns only".)* **The lab.**
  Command `67` carries two bytes. `00 PP` begins the lab's program PP (1 to 4) where "come home" could begin, and `00 00` ends it at any time;
  flag 16384 is up while it lasts, and a direction, "come home" and a lost link end it too. `01 SS` chooses the set of the standing wheel's hold
  (0 to 6, in 3.1.0 0 to 5; [CT-40](03-control.md)), with the motors off or standing between two moves: an app that knows what an earlier lab kept tells it again
  after a switch-on. `02 RR` asks for the radius of the arcs to come, 12 to 60 cm, or 0 for the turning law's own *(3.4.0, set 5: every one is taken at once, CT-51)*; a tighter one than it has is
  taken only after an arc of the one it has went round whole, but 45 cm and wider always (3.1.1; [CT-42](03-control.md)): the frame is answered as taken either way, and note 22 says
  which radius it has now. Nothing is saved. A turn (`10`) that is asked for while a drive by distance (`65`) rolls forward under a turning and a
  driving law other than 0 is an **arc**: flag 32 is up until it ends, several add up (to 3,700°), and `11` ends it where it is.
- **PR-26** *(F17, from 2.9.3; the owner's order of 2026-12-27: "the firmware keeps the scale; one new frame for it is approved".)* **The gyro's
  scale.** Command `66` carries two signed bytes, the scale of the gyro about the vertical for turns to the left (high byte) and to the right (low
  byte), in steps of 1/4000: with `50 D8` the heading turns 2 % more to the left and 1 % less to the right than the gyro reads. −128 in either byte
  is refused. Taken only with the motors off; nothing is saved, and a power-on clears it: an app that has calibrated the robot tells the scale again
  after every switch-on, before a run, and `00 00` is a valid answer of a calibration. Note 13 tells, as a run begins, what scale it is flown with;
  without the command there is no note, and the firmware behaves as 2.9.2 except where [CT-34](03-control.md) says otherwise.
  **The calibration needs no command of its own**: the fast data comes with the motors off too, its state frame has the whole heading (0.1°) and
  its fast frames the heading to 0.01°, so an app that has the fast data on reads it while the owner
  holds the robot upright with one side flat against a wall, turns it three full turns by hand and sets it flat against the wall again, to the left
  and then to the right. The wall says the truth is 1080° each time; the heading's change says what the gyro made of it; the seconds it rests against
  the wall before and after say how fast the gyro's zero drifts meanwhile. The new scale is the old one (note 13, or what the app told last) times
  what the calibration found on top of it.
  *The other reading of "keeps": saved in the EEPROM record. Not taken: the record's layout would change, and the app may never send the save
  command; the owner decides.*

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
| 10 the link *(2.9.1, SF-6)* | 1 = lost, the robot holds its place; 0 = back. Then: 0.1 s it was lost for. 0 |
