# Findings log

Evidence files under `captures/` and `Vendor/` are local only and not published.

| Date | Observation | Evidence | Confidence |
|---|---|---|---|
| 2026-12-10 | Upright and not level: reaction wheel runs continuously. On its side: it stops until upright again | Owner observation | High |
| 2026-12-10 | `app.apk` (`com.minuy.bluerocker` 1.03) is packed with Tencent Legu; command bytes not recoverable statically | Manifest, `libshell-super.2019.so` in the APK | High |
| 2026-12-10 | `BLUEV6.apk` is an MIT App Inventor app using classic Bluetooth SPP; full command set and telemetry format recovered | Class `Screen1`, see [protocol.md](../devices/bike/protocol.md) | High (app), unverified (bike) |
| 2026-12-10 | Vendor board photo says TB6612; vendor text says FM116C | Vendor photo and description | High that they conflict |
| 2026-12-10 | CH340 enumerates on the PC as `1A86:7523` | `stm32bc ports` | High |
| 2026-12-10 | PC has a working Bluetooth adapter | `stm32bc bt-info` | High |
| 2026-12-10 | USB powers the board with the power switch off; OLED stays on | Owner observation | High |
| 2026-12-10 | OLED reports `no vl5310!!!`: a VL53L0X distance sensor is expected but not found | Owner reading of the OLED | High |
| 2026-12-10 | Bike is a BLE device (service `FFF0`): present when powered, gone when unplugged | `bt-info` scans in both states | High |
| 2026-12-10 | USB serial silent at all eight baud rates | `captures/*_baud-scan.json`, `*_side-idle.json`, `*_upright-window.json` | High |
| 2026-12-10 | BLE `fff1` streams roll/gyro/wheel at 25 Hz plus PID gains and battery | `captures/*_ble-inspect.json` | High |
| 2026-12-10 | Upright: roll ≈ 88°, wheel value up to ±174. On side: roll ≈ −18°, wheel 0 | `captures/*_diff.json` (`side-idle`, `upright-held`, `side-again`) | High |
| 2026-12-10 | Opening the CH340 port with DTR/RTS inactive does not reset the board | Continuous BLE stream, owner saw no restart | High |
| 2026-12-10 | Bluetooth probably not on the CH340's UART (likely USART2) | BLE streaming while USB silent | Medium |
| 2026-12-10 | No new seller app in `Vendor/`; only `BLUEV6.apk` and the packed `app.apk` | Folder listing | High |
| 2026-12-10 | All 6004 notifications in the 180 s capture are one of exactly two fixed ASCII shapes; no other packet ever seen | `captures/*_ble-inspect.json`, see Phase 2 analysis below | High |
| 2026-12-10 | The bike's telemetry format matches **none** of the known command families (BLUEV6, MiniBalance-style, Joy BT Commander, Balance-Tech) | Format comparison below | High |
| 2026-12-10 | GATT: one vendor service `FFF0`; `FFF2` is write-only (the likely command input); no Device Information service exposed | `ble-inspect` service list | High (layout), medium (role of `FFF2`) |
| 2026-12-11 | Negotiated MTU is 247 | `monitor`, every `send` session | High |
| 2026-12-11 | `bat` read 3.756–3.831 after charging with the charger still connected to the powered bike; 3.77–3.80 after the charger was removed. **Scale unresolved**: volts per cell (part-charged pack) or about pack ÷ 3.33 (full pack) both fit | `captures/*_monitor.jsonl`, `send` baselines | Medium |
| 2026-12-11 | Red LED solid now; it was flashing in Phase 1 when `bat` read about 3.55. Possibly a low-battery warning | Owner observation | Low |
| 2026-12-11 | Writes to `FFF2` (with response) are acknowledged. A second blue LED lights for a few seconds after a write, for any family's frame; a plain connection does not light it. It is a data-received indicator, not proof that the MCU parsed the frame | Owner observation, `send` logs | High |
| 2026-12-11 | **No candidate family moved anything**: 16 steering frames from all three families, held upright (both wheels off the floor) and on its side, did not turn the front wheel. Reaction-wheel behaviour unchanged | Owner observation, `captures/*_send-*.jsonl` | Medium-high (two upright observations were uncertain, see below) |
| 2026-12-11 | No setting changed: all six PID values identical in every session; no watchdog trip, no unexpected packet from the bike | 37 TX frames, `send` logs | High |
| 2026-12-11 | The bike balances on its own when stood upright | Owner observation | High |
| 2026-12-11 | Held upright, the wheel value stays pinned at ±184–185 (Phase 1: ±174). The ratio 185/174 = 1.063 matches the battery ratio 3.79/3.56 = 1.065, so the field is probably reaction-wheel **speed** at full drive, not a command | `send` upright logs vs Phase 1 | Medium |
| 2026-12-11 | Owner reports the reaction wheel runs when the bike is upright with USB plugged in. USB was unplugged for the rest of the tests so the switch is a full cut-off | Owner observation | Medium |
| 2026-12-11 | Board is 纤毫电子 **DOB(V1.6)**: CH340**N** (RTS only, no DTR), no auto-download circuit, BOOT0 jumper header (`BOOT0 3.3` row), RST/S1/S2 buttons, BLE module `BT-BLE` with `BT-STA` LED, `RX3 TX3 5V GND` connector | Owner photos | High |
| 2026-12-11 | DTR/RTS sequences never reached the bootloader; the firmware hung each time (OLED frozen, telemetry stopped, red LED off) until USB was power-cycled | `dump` runs, owner observation, BLE monitor | High |
| 2026-12-11 | Cause: USART1 (CH340) receive interrupt is enabled but its vector is the default handler, an endless loop. Any byte sent over USB hangs the firmware | Vector 53 → `0x08000227`, `b .` at `0x08000226`; USART1 init `0x0800088A` | High |
| 2026-12-11 | Bootloader entered by hand (BOOT0 jumper + RST): blank OLED, the LED position at top right shows red and blue together | Owner observation | High |
| 2026-12-11 | **Chip ID 0x410 (medium density), bootloader V2.2**, F_SIZE register **64 KB**, readout protection **off** (RDP `A5`), no write protection. The part is marked STM32F103C6T6 but is 64/128 KB silicon | `Vendor/firmware/*_flash.json` | High |
| 2026-12-11 | **Firmware dumped**: 64 KB read twice, identical; program ends at offset `0xD984` (~55 KB, too big for a real C6). Past 64 KB only the saved centre set-point at `0x08010000` | `Vendor/firmware/` (local only) | High |
| 2026-12-11 | After the dump the bike booted normally; telemetry and all six PID values unchanged | `captures/*_monitor.jsonl` | High |
| 2026-12-11 | **Command format found**: Bluetooth is USART2 at 230400; drive frames `f:<speed><tag>:<steer>` (values `d.dd`, optional `-`), idle-gap framing, no checksum, no timeout; speed → rear motor in any posture, steering → servo in any posture. See [protocol.md](../devices/bike/protocol.md#commands-from-the-firmware-phase-3) | Parser `0x08000AC0`, control loop `0x080026D6` | High (format), unverified on the bike |
| 2026-12-11 | The only flash write is the centre set-point from the button menu; BLE tuning tags change RAM only | `0x0800327E` callers | High |
| 2026-12-11 | Red LED blinks when `bat` < 3.7, steady otherwise; `bat` = PA4 × 2 (6.6/4096 per count) | Control loop, `0x0800156A` | High (logic), medium (per-cell scale) |
| 2026-12-11 | Balance runs only for roll 60-120°; control loop 100 Hz (TIM1) | `0x080026D6`, `0x0800170C` | High |
| 2026-12-23 | **Unicycle, over BLE: one frame was not answered in a run, then none of the PC's next 21, stops included, for 30.0 s, until the link dropped; the robot's data went on without a gap.** Firmware 2.1.1 switched its motors off 3.0 s after the last frame it got (reason 7). 2139 frames before it were all answered | Session 2026-12-23-a, run -03; [bench day 8](../firmware/history/BD8-LOG.md) | High (what happened), low (why: perhaps a lost answer to a write with response) |

## Phase 2 passive analysis (2026-12-10)

### Reference projects (cloned to `tools/refs/`, not published)

**pxmkv/Balance-Tech** (BSD-2-Clause, ESP32, `main_LQR/main_LQR.ino`):

- Balance: Kalman-fused roll from MPU6050, then state feedback
  `u = K1·angle + K2·rate − K3·wheel_speed − K4·wheel_pos`, clamped to ±255 PWM, loop 10 ms.
  Reaction wheel forced to 0 when |angle| > 22°.
- Remote: Bluepad32 game controller, no byte protocol. Throttle/brake (0–1023) / 4 →
  drive PWM ±255; right stick X (−511…511) → servo angle 50–130° (centre 90°).
  Y+B sets the upright offset.
- Serial (USB, newline-terminated): `a<v>` `s<v>` `d<v>` `f<v>` set K1–K4, `o<v>` sets the
  offset, `c` calibrates. **All are tuning or calibration**, so Balance-Tech contributes no
  candidate frame.

**remrc/Self-Balancing-Bike** (no license: summarised, not copied; Arduino Nano):

- Balance: complementary-filter roll, the same four-term state feedback, 10 ms loop.
  A `vertical` flag is cleared beyond 10° and set again only within 0.4° of the calibrated
  point. **Steering and drive are applied only while vertical, calibrated and not
  calibrating; otherwise the servo is centred and both motors are switched off.**
- Calibration: `c+` starts, `c-` stores offsets in EEPROM. Tuning: `p+`/`p-`, `i+`/`i-`,
  `s+`/`s-`, `a+`/`a-` step K1–K4. **Forbidden in this project.**
- Remote: Joy BT Commander (classic SPP). Joystick frame is 8 bytes:
  `STX(02)` + X as 3 ASCII digits + Y as 3 ASCII digits + `ETX(03)`, each axis offset by
  200 (so −100…+100 is sent as `100`…`300`; `200200` = centre). Button frame:
  `STX` + one letter + `ETX` (`A`/`B` = button 1 on/off, `C`/`D` = button 2). Dead zone ±10.
  Y → drive speed up to ±80 PWM, ramped 4 per 10 ms; X → servo offset up to ±350 µs around
  1500 µs (squared response), ramped 5 µs per 10 ms. Feedback to the app:
  `STX` buttons `0x01` value `0x04` value `0x05` value `ETX`.

**Lesson for this bike:** it stops its reaction wheel when lying down. If, like remrc, it also
ignores steering and drive when not upright, on-side tests will show nothing even with the
right command family.

### Telemetry format, re-examined

| Item | This bike (BLE `FFF1`) |
|---|---|
| Packets | One per notification; 17-byte fast or 8-byte slow; nothing else in 6004 packets |
| Fast | `d` `x` `00` then roll×100 (5 chars), gyro (5), wheel (4). Fixed width, zero-padded, sign replaces the first digit (`-001`) |
| Slow | 3 lowercase letters + 5 chars: `bpx bix bdx spx six sdx bat`, always in that order, one burst every 0.844 s, interleaved with fast packets |
| Separators / terminator / checksum | None / none / none |
| Encoding | ASCII except the single `00` byte, which was constant in every capture (side and upright) |
| Rate | 25 fast packets per second; largest gap 63 ms |

| Family | Its telemetry | Match |
|---|---|---|
| BLUEV6 receive parser | `A…K` letter-tagged, `;`-terminated | No |
| MiniBalance-style Chinese kits | `{A…:…}$`-style brace frames | No |
| Joy BT Commander (remrc) | `STX … 0x01 … 0x04 … 0x05 … ETX` | No |
| Balance-Tech | `AGX: a,b,c,…\n` on USB serial | No |

No family's telemetry matches, so the command families are ranked by **provenance**:
the vendor-supplied app first, then the common STM32 kit convention, then the bike-specific
hobby project. The slow tags look like settings an app could write back with the same tag;
such frames would be tuning writes and are excluded by the whitelist schema.

### GATT

| Item | Value |
|---|---|
| Services listed | Only `FFF0` (vendor). No Device Information (`180A`), so module model and firmware are not readable |
| `FFF1` | notify, read, write, write-without-response. Telemetry source |
| `FFF2` | write, write-without-response. No notify or read: the conventional "data in" characteristic of a transparent UART module. **Chosen as the only command target** |
| Write type used | Write **with** response, so every transmission is acknowledged at the GATT level |
| MTU | Not recorded in Phase 1; logged by `send`/`monitor` on connect. All telemetry fits a 20-byte payload, so the default 23-byte MTU suffices |

## Vendor claims checked

| Claim | Result |
|---|---|
| MPU6050 | Confirmed |
| OLED display | Confirmed |
| Integrated Bluetooth | Confirmed (it is Low Energy) |
| CH340 on USB-C | Confirmed; serial download not tested |
| Reaction wheel balancing | Confirmed that it drives when upright |
| Classic PID | Consistent: bike reports P, I, D gains |
| Bluetooth app control with the supplied APKs | Contradicted: both apps use classic SPP, the bike offers BLE |
| Motor driver FM116C | Unknown (a vendor photo says TB6612) |
| STM32F103C6T6A, 72 MHz | Unknown (chip not read) |
| 100 Hz control loop | Unknown |
| 12 V 3S battery | Unknown (telemetry reads about 3.55, probably per cell) |
| N20 drive and MG995 steering | Unknown (not exercised) |
| Stands for over 2 hours | Unknown |

## Phase 2 live tests (2026-12-11)

Battery at every baseline 3.768–3.805 (`bat`). USB unplugged from the steering tests on.
Every movement frame was stopped by its family's stop frame within 1 s (dead-man).
Logs: `captures/*_send-*.jsonl` (local only).

| Action | Position | BLUEV6 (rank 1) | MiniBalance (rank 2) | Joy BT (rank 3) |
|---|---|---|---|---|
| stop | On its side | ×2: LED blink only | ×2: LED blink only | ×1: nothing seen |
| steer_left | Held upright | ×2 (first cut after 0.25 s when roll left the band; owner unsure): no turn | ×2 (first cut after 0.22 s): no turn | ×1: no turn |
| steer_right | Held upright | ×1: no turn | ×1: no turn | ×1 (two earlier runs timed out, nothing sent): owner "did not notice" a turn |
| steer_left, steer_right | On its side | ×2: no turn, LED blink | ×1: no turn | ×1: no turn |
| forward_slow, back_slow | - | Not run: they use the same parser as steering in every family (owner's decision) | | |

Conclusion: **none of the three candidate families is this bike's command format**, or the
module does not pass `FFF2` writes to the MCU. As agreed, no further candidates are added.

Open points for the next session:

- `FFF1` is also writable and was never written. Some modules use the notify characteristic
  as the two-way data channel. Testing it needs the owner's approval.
- Whether `FFF2` writes reach the MCU at all: the firmware's UART parser (from a read-only
  dump) or a logic analyser on the module's TX line would show it.
- Battery scale: charge fully with the bike **off**, then read `bat` once (4.1–4.2 means
  volts per cell).

## Phase 3 firmware dump (2026-12-11)

Tool: `stm32bc dump` (read-only client, `src/stm32bc/bootloader.py`). Bike on its side,
switch off, USB only.

1. Automatic DTR/RTS sequences (six wirings, 115200 and 9600 baud): no bootloader answer.
   Each run hung the firmware, because the 0x7F sync bytes reached the running program's
   USART1, which has no handler. Recovered by a USB power cycle each time.
2. Photos showed a CH340N (no DTR) and a manual BOOT0 header. With the jumper on
   `BOOT0 3.3` and RST pressed, the bootloader answered at once: ID `0x410`, V2.2, Get list
   `00 01 02 11 21 31 43 63 73 82 92`. Opcodes sent in all sessions: `7F 00 01 02 11` only.
3. Flash: F_SIZE 64 KB, read twice, identical (SHA-256 in the local sidecar). The 64 KB past
   it were also readable; only 8 bytes there are not `FF`.
4. Jumper removed, RST: normal boot, telemetry and PID values unchanged.

Analysis (Ghidra 12.2 headless, `scripts/ghidra/`): vector table, the USART1/2/3 setup and
interrupts, the BLE parser and the control loop. Result in
[protocol.md](../devices/bike/protocol.md#commands-from-the-firmware-phase-3) and the `firmware` family in
`protocol/candidates.yaml` (not yet sent).

## Phase 4 live tests (2026-12-11)

Bike on its side, wheels free, USB unplugged. Sent with `stm32bc send`, every movement
stopped within 1 s. Battery 3.78-3.80 (not fully charged, so the `bat` scale is still
unconfirmed). PID values `375.0 0.000 -2.20 65.00 0.050 0.000` before and after: unchanged.

| Sent | Observed (owner) | Confidence |
|---|---|---|
| `f:0.00s:0.00` | nothing | High |
| `f:0.00s:2.00` (x2) | front wheel slightly left | High |
| `f:0.00s:-2.00` (x2) | front wheel right | High |
| `f:1.00s:0.00`, `f:-1.00s:0.00` (x2 each) | rear motor did not move | High |
| `f:2.00s:0.00`, `f:3.00s:0.00`, `f:-3.00s:0.00` (x2 each) | did not move; hiss from the motor | High |
| `f:4.00s:0.00`, `f:5.00s:0.00` | did not move | Medium-high |
| `f:6.00s:0.00` (x2) | rear wheel spins forward | High |
| `f:-6.00s:0.00` (x2) | rear wheel spins backward, both times | High |
| `f:7.00s:0.00` (x1, during the first ladder) | not reported separately | - |

The speed cap was raised from 1.00 to 3.00 and then 7.00 with the owner's approval.

### `stm32bc drive` on its side (2026-12-11)

Owner at the keyboard, about 15 s of driving: forward, back, left and right all worked and
stopped on release ("definitely worked"); quit with Esc. Log: 111 frames, smallest gap
62 ms, no BLE errors, no watchdog trip, last frame a stop, PID unchanged, battery 3.775.
Combined arrows (e.g. Up + Left) were not pressed in this session.

Earlier runs with the bike standing and balancing (without `--floor`) sent only stop frames
and ended on the on-its-side watchdog; `drive` now says to lay the bike down instead.

### `stm32bc drive --floor` (2026-12-11)

First floor drive, bike balancing itself, about 40 s: "that worked amazing". Forward, back
and all four combined frames were sent. Roll stayed 86.8-89.8 degrees throughout (including
while driving), battery 3.76-3.78, 212 frames, no BLE errors, no watchdog trip, last frame
a stop, PID unchanged. The owner noted left steering looks a little weaker than right,
probably the servo linkage.

## Balance Control 0.2.0 first live test (2026-12-11)

The app drove the bike for the first time, after the owner approved the rule 2 change.
Operated through Windows UI Automation and synthetic key/mouse input (the window polls
`Keyboard.IsKeyDown`, so a held synthetic key acts like a real one); the owner watched and
reported. Evidence: the app log (`%LOCALAPPDATA%\BalanceControl\logs`, 08:36-09:28), one
CSV export of the final session (`Documents\Balance Control\event-log-20261211-092806.csv`,
96 events) and two `stm32bc monitor` captures (local, not committed).

| Step | Result | Evidence |
|---|---|---|
| Battery after full charge | 4.039 (monitor), 4.03 in the app | V per cell confirmed: a 3S pack reads ~12 V in total, so 4.04 can only be per cell. A little under 4.2 with the board drawing current. High |
| Receive only: scan, connect, Dashboard, Telemetry | Pass | connected ~2 s after Find, 25 Hz, roll -17.8 "On its side", PID `375.0 0.000 -2.20 65.00 0.050 0.000` "Same as the values recorded", no TX line |
| Power cycle while disarmed (twice) | Pass | Connection lost, Reconnected, still Disarmed, no TX |
| Bench: Up, Down, Left, Right, Up+Left by keyboard | Pass | `f:6.00s:0.00`, `f:-6.00s:0.00`, `f:0.00s:2.00`, `f:0.00s:-2.00`, `f:6.00s:2.00`; resent every ~200 ms; stop 28-50 ms after release. Owner: rear wheel forward/back, front wheel left/right |
| Bench: D-pad (mouse) up and left | Pass | stop 50-90 ms after mouse up |
| Bench: Space / Esc while holding Up | Pass | `Emergency stop (Space key)` / `(Esc key)`, stop frame, Disarmed |
| Bench: Drive page STOP while holding Up | **Fail, fixed** | no effect; the wheel ran until key release (0.5 s later). Bug 2 below. After the fix: stop 1 ms after the click |
| Bench: status bar STOP | Pass | stop + disarm |
| Bench: focus loss while holding Up | Pass | stop 1 ms after focus loss; stays armed and needs a fresh key release (decision 5) |
| Bench: leave Drive page while holding Up | Pass | Disarmed + stop frame 58 ms later |
| Bench: switch off while driving forward | Pass | telemetry stale 312 ms → stopped and disarmed; 3 stop attempts unanswered → "STOP NOT CONFIRMED"; after power-on the first frame was a stop (`reconnect`), app Disarmed, PID unchanged |
| Gamepad | Not tested | none connected |
| Floor: forward, back, forward-left, forward-right pulses (0.8 s), then STOP button | Pass | right frames, stop 15-140 ms after release, roll 88.1-89.1 throughout; owner: "it sure did", still balancing |
| Floor: tip past the lean limit | Not done | not in the owner's list; needs hands near the reaction wheel |

Bugs found and fixed (commit "Fix bugs found in the first live test"):

1. The log file got events only after the Event log page had been opened (the journal feed
   was created with that page). Now created at startup and it logs earlier entries.
2. **Drive page STOP did nothing** (safety). It looked up `StopCommand` through
   `RelativeSource AncestorType=Window`, which does not resolve for pages in the navigation
   frame. Now bound to `DriveViewModel.StopCommand`. The status bar STOP, Space and Esc
   were never affected.
3. The "Now / Last frame sent" column jumped up and down while armed: the detail line wrapped
   differently every 200 ms inside a vertically centred column. Now one line.
4. Readiness pills were announced as `ModeReadiness { Title = Bench, ... }` by screen
   readers; now "Bench: Ready".

### Balancing trouble during the floor step (not the app)

Before the floor step the bike would not balance: the reaction wheel ran at full speed in
one direction right after power-on, also after several battery disconnects and with the app
closed. The app log shows nothing was sent after the last stop (acknowledged), and the PID
values were unchanged at every reconnect. It also shows a 9 s telemetry gap with Bluetooth
still connected (08:57:43) and a garbled first packet: the board rebooted, most likely a
supply dip from the full-speed wheel. A read-only capture held by hand: upright (roll 83-90)
the wheel sat at -193 (saturated); past roughly 50° or 130° the motor cut out (works on both
sides); on its side roll -17.4, wheel 0. A held bike cannot balance, so the wheel winds up,
as expected. After the bike was moved back to the spot where it had balanced (owner: after
about 5 min with the battery unplugged) it balanced again, and the floor test passed.
Likely cause: a floor that is not level (the balance point is fixed at about 88.2°) and
speed-loop wind-up. Confidence: medium. Battery fell from 4.04 to 3.95 during these runs.

## Balance controller from the firmware (2026-12-11)

Read from the existing dump (no new dump, nothing sent). Addresses are flash/RAM addresses in
that dump; behaviour only, no code. Control loop: `TIM1_UP_Handler` `0x080026D6`, 100 Hz.

| Topic | Finding | Evidence | Confidence |
|---|---|---|---|
| Start-up | MPU6050 reset, then `SMPLRT_DIV 1`, `CONFIG 4` (DLPF ~20 Hz), gyro ±1000 °/s, accel ±4 g; retried until `WHO_AM_I` = 0x68. **No gyro-bias or accel zero calibration**: nothing is averaged at boot, and nothing is stored but the centre angle. Moving the bike during power-on therefore cannot spoil a calibration | `0x08001E7C`, main `0x08000248` | High |
| Start-up time | About 3.5 s of OLED messages and delays (MPU, VL53L0X probe) before the 100 Hz loop starts. The angle estimate starts at the centre value (88.0), not at the real angle | main, `0x200003D8` set from `0x200003A8` | High |
| Roll angle | Complementary filter, 10 ms step: `roll = 0.94·(roll + gyroY/32.8·0.01) + 0.06·atan2(az, ax)·180/π`. Time constant ≈ 0.16 s, so it is accelerometer-dominated: a constant gyro bias *b* (°/s) shifts the angle by only 0.16·*b*. The rest value 10 (0.3 °/s) shifts it by 0.05° | `0x080021CE`, `0x08002160`; constants 0.94/0.06/0.01/32.8 | High |
| Centre (set-point) | Read from flash `0x08010000` at boot as tens, units, tenths + marker `0x56`; the dump holds **8, 8, 0 → 88.0°** (matches the OLED `Cen_SET: 88.0deg`). If the marker is missing, the default is written back. Used from RAM `0x200003A4`, copied **only at boot** | main; `0x08010000` | High |
| Balance term | `375·(roll − 88.0) − 2.2·g`, where *g* = 0.2·*g* + 0.8·gyro (raw units). The angle integral is computed (clamp ±30000) but its gain `bix` is 0 | `0x080025FC`, gains `0x200003AC-B4` | High |
| Wheel-speed term | *v* = 0.65·*v* + 0.35·wheel; **I = I + v every tick, clamp ±20000, never reset** (only zeroed at power-on); output `65·v + 0.05·I` (`sdx` 0). Runs every tick in every posture | `0x080024A4`; `0x2000040C` written only there | High |
| What I means | At rest, balanced, *v* = 0 so `0.05·I = −375·(true balance angle − 88.0)`: I trims the centre, up to **±2.67°** at its clamp (1000 of 6900). At full wheel speed (\|wheel\| ≈ 190) I reaches its clamp in **about 1 s** and then holds it, also lying down (the wheel stops, *v* = 0, I frozen) | Arithmetic from the gains | High |
| Output | Sum clamped to ±6900 (of 7200), sign = direction, driver enabled only for \|u\| ≥ 50 | `0x08002464`, `0x080023F8` | High |
| Fall cut-off | Reaction wheel output forced to 0 outside roll 60-120°; re-armed as soon as roll is back inside. No latch, no delay, no integral reset | Control loop, constants 60.0/120.0 | High |
| Resets / disables | No watchdog (IWDG/WWDG never configured), no brownout/PVD handling, reset cause never read. Low battery (< 3.7) only blinks the red LED; balance continues. A supply dip simply reboots the MCU, which clears I | No references to `0x40003000`, `0x40002C00`, `RCC_CSR` | High |
| Button menu | Both buttons (PB12 + PB13, pull-up) held together during the loop → motors off, `SET_UP Entering...`; then PB13 alone = centre −0.1° (min 70.0), PB12 alone = +0.1° (max 110.0), ~0.2 s per step; both again = `Saving...` to flash. **The new centre is used only after the next power-on** (the RAM set-point is not updated) | `0x08002B5A`-`0x08002CDA`, `0x08000F18` | High (logic), unknown which of S1/S2 is PB12 |
| Telemetry `gyro` | MPU6050 raw gyro Y, negated; 32.8 counts per °/s | `0x200003DC` | High |
| Telemetry `wheel` | Reaction-wheel encoder (TIM2, encoder mode) counts in one 10 ms tick, negated; one sample every 4 ticks. ≈190 = full drive at 4.0 V/cell | `0x08001A66`, `0x200003C8` | High (source), counts per revolution unknown |
| First packet after a reboot | roll ≈ 88.0 (the filter starts at the centre), so a reboot is visible as a telemetry gap of several seconds followed by roll ≈ 88.0. Seen at 08:57:52 (`x\0 08802 00071 0000`, roll 88.02) | App log | High |

### Recordings, good vs bad (2026-12-11)

| Session | Roll upright (mean) | Wheel upright | Gyro at rest | Battery |
|---|---|---|---|---|
| 5 balancing drives (`*_drive.jsonl`, 05:14-05:27) | 88.19-88.39 | within -20…44, mean 0 | n/a | 3.76-3.78 |
| Held-by-hand trouble capture (`141459_monitor`) | 87.8 (60-120) | pinned ±190-194, 259 of 343 samples | 8-11 | 3.94-3.97 |
| All on-its-side captures (7 sessions, USB-only and battery) | side −17.41…−17.83 | 0 | median 9-10 in every session | |

- Gyro at rest is 9-10 in every session, good and bad, so **gyro bias is not the cause**.
- Good balancing sits 0.2-0.4° above the 88.0 centre, so I holds about −2250 (11 % of its
  range): **the stored centre is fine**.
- A held bike always pins the wheel (positive feedback through the speed term); within 1 s I
  is at its clamp and stays there after the bike is laid down. A bike stood up again starts
  with a 2.7° false lean. Only a reboot clears it.

## Balance start-up experiments (2026-12-11)

Receive only: no frame was sent, USB unplugged. Battery 3.89-3.94. Captures (local):
`captures/exp1-still-start`, `exp2-power-on-upright`, `exp3-restart-smooth-release`,
`exp4-boot-upright-release-on-screen`, `exp5-repeat-boot-upright`.

| # | What | Result | Telemetry |
|---|---|---|---|
| 1 | Power on lying still, 60 s untouched, stand up on the flat spot | **Fail** | Lift at up to 146 °/s overshot to 105°; wheel −190 within 0.5 s and stayed there while held at 84-93°. It reversed only at about 106° and 68° (18-20° from the centre) |
| 2 | Power on held upright, release when the wheel "twitches" | **Fail** | Clean boot (first packet roll 88.04, wheel 0). Held still at 88.5-89°, the wheel still ran 0 → 100 in 1.1 s and to +190 in 1.5 s |
| 3 | Off 10 s, on lying still, smooth lift, release at the top | **Fail** | Overshoot 72 → 124 → 153° in 0.3 s; wheel −99 during the lift |
| 4 | Off, held upright, power on, **let go as the normal OLED screen appears** | **Pass** | Wheel stayed within −19…16, roll 86.2-89.7 (mean 88.1) for 14 s |
| 5 | Repeat of 4 | Fail | Released late: roll steady 87.2-88.6 (still held) while the wheel ran 0 → 100 in 1.1 s |
| - | Owner's further tries, not recorded | Pass several times, fail once with a 5 s off/on while standing | Owner: a slight lean to the left (seen from the saddle) at release worked more often; "sometimes even with right lean it works" |

**Root cause** (confidence high): the firmware's wheel-speed loop (`65·v`, with `v` ≈ 36 PWM
per count of back-EMF) is unstable unless the bike is free to lean. Whenever the bike is held,
lifted slowly or swung through 60-88° with the loop running, the reaction wheel reaches full
speed in about 1 s, and once it is past about 55 % speed the speed term alone keeps the output at
its limit until the bike is 18-20° off centre, i.e. falling. The wheel-speed integral is then at
its clamp and stays there until power-off, so later tries start with up to 2.7° of false lean.
Gyro bias, the stored centre and the floor are not the cause: gyro at rest 9-10 in every
session, the stored centre (88.0) is within 0.4° of the measured balance point (88.1-88.4) and
the IMU measures roll against gravity. Previous "fixes" (5 min off, another spot) worked because
the restart cleared the integral and the next release happened to be quick; the 10-60 s
restarts here worked just as well when the release was right.

Fix: [startup-procedure.md](../devices/bike/startup-procedure.md). Not confirmed: the left/right asymmetry
(unrecorded tries), and the cause of the one board restart (no reset-cause register is read;
a supply dip at full wheel speed is the likely reason).

## Start-up procedure validation, interim (2026-12-11)

Receive only: the Balance Control app, disarmed, with its CSV recorder; 0 frames sent in all
three app runs. Recordings (local, `captures/startup-validation/`). Procedure as in
[startup-procedure.md](../devices/bike/startup-procedure.md), released straight up. "Roll at release" is the mean
roll 0.3-1.0 s after the first telemetry packet (the loop start). Not finished: the battery fell
below the limit (see below).

| Trial | Battery (V per cell) | Roll at release | Result | Wheel | Balance Health |
|---|---|---|---|---|---|
| 1 | 3.85 | 89.1 | Pass | -27..17 for 31 s (laid down late) | none, correct |
| 2 | 3.84 | 87.8 | Pass | -9..14 for 19 s | none, correct |
| 3 | 3.83 | not seen (app connected after the loop started) | Runaway | 177-187 at once | runaway at 0.56 s, then wound-up when laid down: correct |
| 4 | 3.83 | 87.1 | Runaway | past 150 after 0.9 s | same, and the wound-up banner was seen on screen: correct |
| 5 | 3.72 -> 3.60 | 88.1 | Pass | 23.5 s, no saturation | "Battery low" at 3.70: correct |
| 6 | 3.62 -> 3.45 | 86.5 | Pass | 22.6 s, no saturation | "Battery low": correct |

- So far 4 passes of 6: 2 of 4 at 3.82-3.85 V, 2 of 2 below 3.75 V.
  Far too few to say whether the battery matters.
- The "retry without restart" check was not done: the owner switched the bike off and on before
  standing it up (the telemetry shows a power cycle), and that retry balanced for 8.6 s. The
  wound-up banner was seen on screen while the bike lay on its side after trial 4.
- Health monitor accuracy so far: every runaway (2) and wound-up (2) was flagged within 0.6 s with
  the right fix text; no false alarm in the passes; "Battery low" appeared correctly twice.
- The pack was charged with a poor charger: rest voltage 3.72 -> 3.59 -> 3.45 over trials 5-6.
  The owner's rule (stop below 3.80) was relaxed to a 3.50 rest / 3.40 load floor for trial 6,
  reached at the end of it. The lean trials (7-16) wait for a proper charge.
- **App bug found and fixed:** when a reconnect attempt outlived its 15 s limit, its later failure
  ("The telemetry characteristic is missing", bike off or booting) surfaced as an unobserved task
  exception and the app logged `Emergency stop (background error)`. With the link up that fires a
  stop frame, so it could have sent a frame while disarmed. Now observed, and a link that opens
  late is closed (`ConnectionManager.DiscardAsync`, tests in `ConnectionManagerTests`). The
  failing sequence: switch the bike off for longer than the reconnect window, then on.
- The loop start is visible in telemetry (first packet roll 87.9-88.4, wheel 0, 2.2-5.1 s after the
  Bluetooth link): this became the app's "Release now" cue ([decision 12](../development/decisions.md)).
- Charge check (12:54 and 14:00, bike on its side, receive only): rest voltage 3.44 then 3.38 V per cell after about an hour on the owner's charger, so that charger does nothing. The trials resume once the pack is charged (about 4.0 V): trials 7-10 straight up, 3 left and 3 right leans, and the no-restart wound-up retry.

## Balance Control 0.3.0, first hardware test (2026-12-12)

Battery 4.23 V per cell at the start, 4.18 at the end (at rest). USB unplugged. Start trials were receive only.
Recordings and app log (local): `captures/session-7a/`. "With the cue" means the app gave "Release now".

**Starts**

| Group | Balanced | Notes |
|---|---|---|
| Held straight, with the cue | 7 of 7 | Upright 161, 36, 30, 14, 27, 21 and 7 s until laid down; wheel calm until then |
| Slight lean, with the cue | 5 of 5 | Roll 85.0-89.1 in the first 0.3 s; upright 6, 18, 11, 6 and 8 s until laid down |
| Held about 10° crooked on purpose, (false) cue | 0 of 1 | The fault fixed below |
| No cue, not crooked on purpose | 5 of 11 | Guide not open, or cue withheld; includes one stand-up without a restart and three starts with the bike swinging |
| Crooked on purpose, guide not open | 0 of 3 | |

- **Link before the first packet: 12 of 12 cued starts**, by 4.0-5.1 s. With the guide open the app was never late.
- **Cue against the OLED's normal screen: not judged** (the owner could not tell). In telemetry the cue
  came on the first packet, so on the first pass of the control loop.
- **False cue on a crooked hold.** The first packet reads close to 88 whatever the real angle (89.4, 90.5,
  87.1 and 96.3 in the four crooked holds); the second and third, 1-16 ms later, show the lean. The false cue
  lasted about 1 ms on screen, but the tone plays in full. Three packets in a row inside the band reject
  all four crooked holds and all three swinging starts, and accept every good start recorded on both days,
  16-65 ms after the first packet. Built in, and checked by replaying the recordings; the crooked hold was
  not repeated on the bike with the new build.
- **Lean: no finding on left against right.** The leans were small (within about 3°) and all balanced; the
  widest was 85.0. The 2026-12-11 impression that left works better is neither confirmed nor refuted.
- **Again without a restart after a runaway:** several tries, the wheel at 180-200 within about 0.5 s each time, and
  "Restart before the next try" shown each time. The bike was also moving by hand, so this does not separate
  the wound-up integral from the lift itself.
- **Compared with the manual trials 1-6 (4 of 6):** 12 of 12 with the cue. Encouraging, not proof: a
  difference this large would come up by chance about 1 time in 10, the battery was fuller (4.2 against 3.5-3.9),
  the owner had more practice, and several trials were shorter than 15 s.

**Bench mode on the real radio** (bike on its side)

| Check | Result |
|---|---|
| Forward, back, left, right; stop on release | Pass. 126 frames in the first run, all whitelisted, at least 80 ms apart, telemetry at most 42 ms old |
| Bike tipped while driving (roll -17.5 to -61.1) | Pass: stop and disarm at once ("Bike moved") |
| Power lost while armed, command at stop (audit H2) | Pass: disarmed after 306 ms; three attempts, "STOP NOT CONFIRMED", then every second |
| Power lost while a wheel turns: reconnect past 30 s, first frame stop (audit M2) | **Pass**, second run below |
| Closing the app with a stop unconfirmed (audit H3) | **Not tested** |

Balance settings read `375.0 0.000 -2.20 65.00 0.050 0.000` on every connection.

**Other observations**

| Observation | Evidence | Confidence |
|---|---|---|
| The jerk when the bike is switched on lying down: the angle estimate starts at 88, so the balance output is live until the estimate falls below 60; the wheel kicks to about -22. The shaking that can follow is explained below | `run4-bench`: 76.5, 52.9, 4.0, 39.2, 61.9… in the first 0.4 s | High |
| The jerk when laying it down: the wheel runs to full speed against the fall, then the output is cut at 60° | `run1`, `run2` | High |
| Battery reading falls from 4.2 to 2.4-3.6 V per cell while the wheel runs fast (a few readings within 1 s of the power-off left out of the judgement) | `bat` samples in all runs | Medium: pack, connector or wiring not checked |
| Steering at 2.00 looks small to the owner | 2.00 moves the servo pulse by 0.12 ms, roughly 10° | Medium |

**Second run, same evening: steering 3.00 and the power cut** (`run5-steer3`, app log)

| Check | Result |
|---|---|
| Steering `f:0.00s:3.00` and `f:0.00s:-3.00`, bike on its side | Pass: several holds each way, the owner reports it fine. Not yet run together with the rear wheel, nor on the floor |
| Forward and back | Pass |
| Power cut while `f:6.00s:0.00` was being sent (audit M2) | **Pass**: disarmed after 309 ms, "STOP NOT CONFIRMED", "Still reconnecting: a stop is owed" after 34 s, reconnected 53 s after the link dropped, first frame `f:0.00s:0.00`, not re-armed |

**Strong shaking after switching on lying down** (reported by the owner, seen in the recording)

The power-on after the cut shook until the bike was switched off 10 s later: 8 further wheel kicks,
wheel up to 96 counts. The power-on before it settled in 0.5 s. This is firmware behaviour; the app
sent only the one stop, before the balance loop had started.

| Step | Evidence | Confidence |
|---|---|---|
| The telemetry angle is cut to five characters, so a resting "-17.6" is really **-176** | `run5-steer3`: for 4 of 4 jumps such as -92.2 to -11.0, the known filter predicts -110.6 (mean error 0.4 degrees; 64 if -11.0 is taken literally). Runs 2-4 agree less exactly, with more movement | High |
| -176 is 4 degrees from where the sensor angle jumps between -180 and +180. A small shake makes it jump, and the filter then averages the two sides through 0 and up | Angle in the packets before a kick, for example: -161, -144, -73, -18, 25, 59 | High |
| Above 60 the fall cut-off re-arms, the wheel kicks, the kick shakes the frame, and the cycle repeats | All 8 later kicks came as the angle climbed through about 42-67 | High |
| Lying on the **other** side should rest near 0 and not do this, apart from the first short jerk | Arithmetic only; every recording on file rests on the same side. One try on 2026-12-12: the owner reports a jerk; the app was not connected, so nothing was recorded | **Not confirmed** |

The app cannot prevent it: no allowed frame turns the balance output off. Avoid it by not leaving the bike
switched on while it shakes. The readings -10 to -18 are ambiguous (-100 to -180), so the parser is unchanged.
