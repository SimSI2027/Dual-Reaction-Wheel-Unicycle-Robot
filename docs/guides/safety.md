# Safety rules

These rules apply to every person and every AI session working on this project. The first half is **what is in force today**.
The [second half](#history-the-rules-of-each-phase) is the record of how the rules grew; its numbers are partly out of date.

> **The power switch is the only sure stop.** Neither robot's firmware has a command timeout: if the link drops, the robot
> keeps doing the last thing it was told. Keep the switch within reach and use it first.

## In force today: the bike

1. **The chip is never modified.** No flashing, erasing or writing of firmware, EEPROM or flash, no flashing tool, no
   readout-unprotect (it erases the chip). The ROM bootloader is used only to read, through `stm32bc dump`.
2. **Three ways to transmit, no others:** the app (its one write is reached only through `SafetyController`), `stm32bc send` and
   `stm32bc drive` (both through `transmit.py`). Only to the Bluetooth characteristic `FFF2`, only the drive frames listed in
   [`protocol/candidates.yaml`](../../protocol/candidates.yaml). Never parameter, tuning, calibration, key or save frames, no
   free-form bytes, no sweeps.
3. **Never write to the USB serial port** while the bike's program runs: one byte freezes the firmware with the motors as they are.
   USB stays unplugged while driving.
4. **Only one program controls a robot.** The app and `stm32bc` share a lock per robot on the same PC, and the app runs once. A
   phone is not covered: close its app.

| Limit | Value |
|---|---|
| Speed | 7.00 at most. The app sends 0 and ±6.00, other speeds from 5.25 only after "Allow untested speeds" |
| Steering | 3.00 at most |
| Battery | at least 3.7 V per cell to arm or send |
| Telemetry | no older than 300 ms, or nothing but a stop is sent |
| Frames | at least 50 ms apart; the current command is repeated every 200 ms |
| Stop without input | all keys released, 300 ms without input, lost window focus, or leaving the Drive page |
| `stm32bc send` | every movement is followed by a stop within 1.0 s |
| Armed but unused | the app disarms after 5 minutes without input |
| Posture | on its side by default. Upright only after the owner agrees: 78° to 98°, with `send --upright`, `drive --floor` or the app's floor mode |

5. **Arming needs a checklist** and live checks, in each session. With the [test conductor](test-conductor.md) its points can be confirmed by
   voice, one by one, at the robot; arming itself needs a key press, and no word can arm or start. A spoken "stop" is an extra stop only.
   The same holds for the [countdown start](countdown-start.md): a key or a click begins it, never a word.
6. **Space and Esc are the emergency stop at all times while the app is connected**, armed or not, on every page (owner,
   2026-12-13). They need the app's window in front and a working link. In the terminal tools Space, Esc and Ctrl+C send stop.
7. **A stop is owed until it is acknowledged.** Every disconnect sends stop first. If the link breaks with a stop owed, stop is the
   first frame after the reconnect. If the app or the PC crashes, the next start of the app says "switch it off" and sends stop to
   that robot first. "Stopped" is said only with evidence.
8. **Watch the settings.** A changed PID value, stale telemetry or wrong behaviour ends the session: switch off, look, write it down.
9. Raising a limit or adding a frame needs the owner's explicit approval.
10. Before each test say what to watch; ask before anything needs power; switch off afterwards.

The tests enforce rules 1 to 3: `toolkit/tests/test_no_transmit.py`, `test_transmit.py` and `test_bootloader.py`, and in `app/tests`
`SourceGuardTests` and `SafetyWiringTests`.

## In force today: the unicycle

A second robot with its own rules and hazards: [devices/unicycle/safety.md](../devices/unicycle/safety.md).
In short: never flash; nothing over USB except the read-only program copy with the switch off; stop, released and page
through `stm32bc uni send` and `uni check`; gains in RAM only, one small step at a time, robot lying down; start and joystick
only in supervised verification with the owner at the switch; never catch or hold it (let it fall and switch off); on its back
and off until asked. Its reworked firmware 1.0.0 passed stage 4 on the robot and stays; starts follow the normal arming flow. A script
may tick the checklist, arm and start only after the owner, at the robot, confirmed every item of that run's checklist (owner, 2026-12-14).

## Physical hazards

- **Any byte sent to the USB serial port hangs the running firmware** (USART1 interrupt
  without a handler). The PWM outputs then hold their last values: a running motor keeps
  running until power is removed. Never send serial bytes unless the chip is in the
  bootloader.
- **Drive and steering commands act in every posture**, including lying down, and hold
  until the next frame (no firmware timeout), also after Bluetooth drops.
- **The power switch does not turn the board off while USB is plugged in.** To power down
  fully, switch off *and* unplug USB.
- The reaction wheel is a steel reaction wheel on a motor rated at up to 3000 rpm. It can pinch
  fingers, catch hair or cables, and make the bike jump. When held upright it runs
  continuously.
- 3S LiPo: never charge unattended, never short, stop using it if swollen. Use the balance
  charger.

## What needs a new written plan

Any *change* of firmware, parameter writes to the bike, and unicycle runs over 30 s each need their own written plan and the owner's
approval. See the [roadmap](../development/roadmap.md).

## History: the rules of each phase

**For the record, newest first. Where a number or a list here differs from the part above, the part above counts**: the caps were
raised twice, the frame list grew from 6 to 10, and the app was added.

### After stage 4 (owner's decisions, 2026-12-14)

- The reworked unicycle firmware 1.0.0 passed stage 4 on the real robot and stays. The rules no longer call it "checked lying down
  only", and starts follow the normal arming flow instead of the stage-4 plan.
- Arming by script only like this: for each run the checklist is read to the owner, who confirms every item (spoken or typed) while at
  the robot; then the script may tick it, arm and start. Never a blanket yes, never with the owner away from the robot. Each
  confirmation is logged with the run.
- The app may send "calibrate the balance zero" by itself once per switch-on, in the first supervised run (same gates as the click).
  Since 2026-12-16 (owner): only once the reaction wheels stopped drifting, about 8 s into the run, and any calm result is kept.
- **Open firmware 2.x** (owner's work order, 2026-12-16): behind an experimental setting, off by default, and only after a 2.x version was read in
  the same connection, the app may show its pages 5 and 6, set its two drive belt values (RAM only, within bounds) and ask for turns by
  ±15°, ±45° or ±90° in a supervised run. Saving, updating and runs over 30 s stay forbidden ([details](../devices/unicycle/protocol.md#open-firmware-2x-from-app-062-experimental)).
- **The test pattern** (owner's approval, 2026-12-21, given via the CoS): in a supervised run with a firmware 2.x the app may play one fixed pattern by itself (stand, forward 1 s, back 1 s,
  turns by 90°, stand, stop), so **movement frames with no key held**, and runs of up to 420 s. It is switched on by hand, starts only through the normal arming flow and counts three runs.
  Space, Esc, B, STOP, a spoken "stop" and every stop of the app and the firmware end it at once and nothing more of it is sent. It sends no frame that the app may not send otherwise.
  The arming checklist, the owner at the switch and a clear floor (doors closed, stairs blocked) stay as they are.
- **The data day's pattern** (work order F5 via the CoS, 2026-12-23; **not approved for good**): a second fixed pattern (stand, turns by 90, 45 and 15°, forward and back for 1 and 2 s, stand, stop),
  made only of frames the app has anyway, under every rule and stop of the test pattern above. It is off by default, and **the safety controller refuses it until the owner has typed its sentence
  with that day's date in the app**; that holds until the app is closed or the day ends, and is never saved ([the sentences](../firmware/history/APPROVALS-DAY-8.md)).
- **The flight that runs itself** (the owner's order F8, 2026-12-24; open firmware 2.4.0; no longer experimental: the owner, 2026-12-26): one typed sentence for the day (kept until midnight, also over a restart), one click and the arming checklist once;
  then the app arms again by itself between the runs of the flight, once the robot lies still and through every readiness check. Every stop of the owner ends the flight. In a flight a lost window focus ends nothing,
  and Space stops from any window; the app ends no run for the battery (the robot's own stop at 22.2 V stays) and arms from 23.1 V. The full text is in `.claude/CLAUDE.md`; why, in [decision 59](../development/decisions.md).
- One attempt at a 360° turn in short bursts may use one run of up to 90 s (one attempt, not a standing limit).

### One session of writing the unicycle's chip (2026-12-14, over)

The owner, at the robot, lifted "never flash" for one session and said yes to each stage. Only a private tool could write, and only two
images whose SHA-256 it checked first: the robot's own backup and a private reworked firmware. It accepted only this robot's chip, knew no
command for protection, option bytes or "go", and read every byte back. The battery switch was off at every write; USB powered the chip.
First the backup was written over itself, as proof of the way back, then the reworked firmware. Lying down, the owner also allowed the start key
(it had to be refused) and stop frames with a missing byte. **Since the end of that session the rules are again: never flash, and only
the normal list of frames.** Results: [unicycle findings](../devices/unicycle/findings.md).

### The app (approved by the owner, 2026-12-11)

> The Balance Control app may transmit to the bike, but only through BalanceControl.Core's
> safety controller, with the same frame whitelist, caps (speed 7.00, steering 3.00),
> dead-man, stop-then-disarm and battery lockout as stm32bc. Tuning tags, USB serial writes
> and everything else stay forbidden.

Rule 2 therefore reads: transmit only through `stm32bc send`, `stm32bc drive` (both write
only via `toolkit/src/stm32bc/transmit.py`) or the Balance Control app (`app/`), whose only write is
`BleBikeLink.WriteFrameAsync`, reached only through `SafetyController`. BLE characteristic
`FFF2` only. The app sends only `f:<speed>s:<steer>` drive frames: stop, speed 0 or ±6.00
and steering 0 or ±3.00, and other speeds from 5.25 to 7.00 only after the owner turns on
"Allow untested speeds". Never parameter, tuning, calibration, key or save frames (PID/K
values, p+/p-, c+/c-, offsets, KEY1-9, BLUEV6 `AA AF`). No free-form bytes, fuzzing, brute
force or value sweeps. TX only while telemetry is live (last frame < 300 ms old), every TX
logged next to RX. The app arms only after a checklist; it resends the current command
every 200 ms while armed; releasing all keys, 300 ms without input, focus loss or leaving
the Drive page sends stop.

**Space and Esc are the emergency stop at all times while a robot is connected**, armed or not,
on every page (owner, 2026-12-13). They send that robot's own stop and disarm. They need the
app's window in front, and a working link: the power switch stays the only sure stop. The app
says "stopped" only after a stop was acknowledged; if a stop is owed or the robot still looked
active when the link broke, the first thing it sends after reconnecting is stop.

Rule 8 gains: `app/tests` (`SourceGuardTests`, `SafetyWiringTests`) enforce the app's single
write path.

### Phase 4: first drive commands

> **A Bluetooth drop leaves the bike at its last command.** The firmware has no timeout. If
> the link is lost while the rear motor runs, it keeps running until you switch the bike off.
> Keep a hand on, or within reach of, the power switch.

All earlier rules stay in force. Transmitting the firmware drive family is now allowed.

1. **USB stays unplugged.** Never write to the USB serial port while the bike's program runs:
   any byte freezes the firmware (USART1 has no interrupt handler).
2. **The PC owns safety.** Every movement is followed by a stop frame. The e-stop (Ctrl+C or
   Space) sends stop and only then disconnects. On any BLE error, or if telemetry goes stale,
   try to send stop before anything else. Always send stop before closing a connection.
3. **At least 50 ms between frames** (the firmware ends a frame after a 20 ms gap), each
   frame as one BLE write.
4. **Caps:** speed 7.00, steering 3.00 (raised from 2.00 on 2026-12-12, owner approved). Raising them needs the owner's explicit approval
   (speed was raised from 1.00 to 3.00, then 7.00, on 2026-12-11: the rear motor did not
   start below speed 6.00).
   Tuning tags stay blocked. Never touch the S1/S2 button-menu flash setting.
5. **On its side first:** wheels free, owner's hand on the switch. Upright or floor tests
   only after the owner agrees.
6. Before each test, one short line on what to watch; afterwards one short question about
   what moved and which way.

#### Keyboard controller (`stm32bc drive`)

It replaces the 1-second dead-man of `send` with these (tested in `toolkit/tests/test_drive.py`):

- a movement frame is sent only while arrow keys are held, and repeated every 200 ms;
- releasing every key, losing window focus, or 300 ms without a key report sends stop;
- Space sends stop and ignores the arrows until all keys are released;
- a Bluetooth error, telemetry older than 300 ms or a changed PID value sends stop and ends
  the session; Esc and Ctrl+C send stop before disconnecting. If no stop is acknowledged it
  prints **STOP NOT CONFIRMED: switch the bike off**;
- moves only with the bike on its side, or with `--floor` only while roll is 78-98°;
- refuses to move while the battery reads below 3.7.

Closing the terminal window or a PC crash cannot send a stop. Quit with Esc.

It may only send the whitelisted frames, including four combinations (forward/back with
left/right) approved by the owner on 2026-12-11, so the limit per family is now 10 frames.

### Phase 3: read-only firmware dump

Rules 1-8 below stay in force, with these changes:

- **Rule 1, bootloader.** The STM32 ROM serial bootloader may be entered, but only through
  `stm32bc dump` (`toolkit/src/stm32bc/bootloader.py`, built from ST AN3155 Rev 22 and AN2606
  Rev 71). It sends only the sync byte `0x7F` and the read commands Get `0x00`, Get Version
  `0x01`, Get ID `0x02` and Read Memory `0x11`. No other opcode is defined in the module, and
  every outgoing byte passes `check_frame`, which refuses any byte followed by its complement
  unless that byte is 0x00-0x11 or 0xFF. Every other bootloader command (Go, Write, Erase,
  Extended Erase, Special, Write/Readout Protect, Write/Readout Unprotect, Get Checksum) is
  coded above 0x11, so it cannot appear on the wire even if host and device fell out of step.
  Read Memory accepts only flash (0x08000000-0x0801FFFF) and system memory/option bytes
  (0x1FFFF000-0x1FFFF80F), 1-16 or 256 bytes at a time.
- **Readout protection.** If Read Memory is refused, the client stops sending, resets the
  board to run mode and reports. Never try to remove protection: it mass-erases the chip.
- **No flashing tools.** Never stm32flash, STM32CubeProgrammer, FlyMcu, ST-Link or similar.
- **Rule 5, DTR/RTS.** Only `bootloader.open_port` and `ListenOnlyPort` open serial ports,
  both with the lines inactive. DTR/RTS change only in `Bootloader._set_lines`, during the
  entry and exit sequences. Every session ends with a reset into run mode (BOOT0 low) and
  both lines inactive; afterwards confirm with `stm32bc monitor` that the bike boots and
  streams telemetry.
- **Power.** First try with the power switch OFF and only USB connected (the motors then
  have no supply), bike on its side, wheels free. Only if the bootloader does not answer,
  ask the owner to switch on. In the bootloader the motor-driver inputs float: if any motor
  moves, the owner switches off and unplugs USB at once.
- **Rule 2, BLE.** No BLE commands are sent in Phase 3. The whitelist loader now accepts
  `:` and `-` only in the exact firmware drive-frame shape `f:<d.dd><letter>:<d.dd>` (each
  value optionally negative), capped at speed 1.00 and steering 2.00. Every other frame
  with those bytes, and the firmware's tuning tags `B_KP_x:` … `S_KD_x:`, stay forbidden.
- **Entering the bootloader on this board** (DOB V1.6): `stm32bc dump` (manual mode, the
  default) only after the owner has fitted the jumper on the `BOOT0 3.3` row and pressed
  RST (blank OLED). Never bridge the `GND 3.3V` row. Afterwards: jumper off, RST, then
  `monitor`.
- **Data.** Dumps go to `Vendor/firmware/` in the private folder, outside the repository ([toolkit](../../toolkit/README.md)). Firmware bytes, disassembly and
  decompiled code are never committed or published; docs cite addresses and describe
  behaviour.
- **Rule 8.** `toolkit/tests/test_bootloader.py` proves at byte level that only read commands reach
  a fake device (any byte offset, every allowed address, random calls), and at source level
  that the module has one write call, guarded, and no non-read opcode or its complement.

### Phase 2: first commands

Phase 1 rules stay in force except where rule 2 below allows transmitting.

1. **Never modify the chip.** Never flash, erase, write or modify firmware, EEPROM or Flash.
   Never enter the STM32 bootloader. Never run `stm32flash`, STM32CubeProgrammer, ST-Link
   utilities or similar. Never attempt readout-unprotect: it erases the chip.
   **USB serial stays receive-only.**
2. **Transmit only through `stm32bc send`** (`toolkit/src/stm32bc/transmit.py`), which:
   - writes only to the bike's BLE command characteristic `FFF2` (write with response);
   - sends only frames listed in [`protocol/candidates.yaml`](../../protocol/candidates.yaml),
     chosen by family and action name. At most 4 families of at most 6 frames, named
     `stop` (required), `steer_left`, `steer_right`, `centre`, `forward_slow`, `back_slow`.
     The schema has no other names, and frames that look like settings are rejected on load:
     PID/K values, `p+`/`p-`, `c+`/`c-`, offsets, KEY1-9, BLUEV6 `AA AF` parameter updates,
     AT commands, the bike's own tags (`bpx`, `bat`, …), `+ - = : # { }`. No free-form
     bytes, no fuzzing, no brute force, no value sweeps;
   - first records a baseline (six PID values and battery) and refuses to send without one;
   - sends only while telemetry is live (last fast frame less than 300 ms old);
   - logs every TX next to every RX in `captures/*_send-*.jsonl` of the private folder;
   - follows every movement frame with the family's stop frame after at most 1.0 s
     (dead-man). That stop is sent even if telemetry has just gone stale;
   - on Ctrl+C sends the family's stop frame once, then disconnects.
   Other Bluetooth use stays as in Phase 1: scan, pair, connect, discover, read, subscribe.
3. **Watchdog.** After every send the PID values are compared with the baseline, continuously.
   A changed PID value, telemetry older than 300 ms, or wrong behaviour (on its side: wheel
   value above 10 or roll moving more than 20°) **trips** the session: a movement still
   running gets its stop frame once, then nothing more is sent. The operator then tells the
   owner to switch the bike off and logs it in `docs/research/findings.md`. If a PID value changed,
   check after a power cycle (`stm32bc monitor`) whether it persisted, and report before
   doing anything else.
4. **Battery.** Commands are refused while `bat` reads below 3.7 (volts per cell, see
   [protocol.md](../devices/bike/protocol.md)). Ask the owner to charge.
5. **DTR/RTS.** The board downloads firmware over its CH340, so DTR/RTS very likely drive
   NRST/BOOT0. Create `serial.Serial()` **without** a port, set `dtr=False`, `rts=False`,
   `rtscts=False`, `dsrdtr=False`, then set `.port` and `.open()` (`ListenOnlyPort`).
   Never toggle DTR/RTS. Do not open the bike's port with a terminal program or Arduino IDE.
6. **Test position.** Default: bike lying on its side on the floor, wheels free, the owner's
   hand on the power switch. `send` refuses unless roll shows the bike lying down.
   Held upright only when the operator asks: at most 5 s, both wheels just off the floor,
   hands on the frame away from the reaction wheel, and only with `send --upright`.
   Upright tests are **hands-free** (the owner needs both hands): the operator states the
   action in one line and starts the run; it waits until roll has stayed in the upright band
   78–98° (Phase 1 held-upright interquartile range) for 1 s, giving up after 20 s; it sends
   **one** frame, stops it within 1 s, then shows LAY IT DOWN in large text with three
   beeps. The owner's e-stop is laying the bike on its side, which cuts the motors in the
   firmware; the sender also sends the stop at once when roll leaves the band.
   Ask before anything needs power; ask the owner to switch off afterwards.
7. **Communication.** Before each test, one short line on what to watch. Afterwards ask what
   moved (front wheel, rear wheel, reaction wheel, OLED), one short question at a time.
8. **Enforced in code.** `toolkit/tests/test_no_transmit.py` proves serial is receive-only and that
   the only BLE write is the single `FFF2` call in `transmit.py`; `toolkit/tests/test_transmit.py`
   covers the whitelist, gates, dead-man stop, e-stop and watchdog with a fake bike.

If a step would break a rule, stop and explain instead.
