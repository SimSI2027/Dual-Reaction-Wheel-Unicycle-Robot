# Unicycle safety

Status: **experimental**. Stop, the released joystick and the page key may be sent; start and the joystick
directions only in **supervised verification**, along [first-start-plan.md](first-start-plan.md).
These rules add to [the safety rules](../../guides/safety.md).

## Rules

> **Exception for the unicycle, only for the session of 2026-12-14 (owner's work order, owner at the robot).** Its chip may be
> written, and only by the private tool `.local/fw/flash/flash_unicycle.py`: only the robot's own backup or the reworked build,
> each checked by its SHA-256 first; only this robot's chip (unique ID); only the flash pages those two images use; every byte read back.
> Protection, option bytes and "go" commands do not exist in it. Battery switch off (status line below 6 V) at every write, USB
> powers the chip. Each stage of the private flash plan needs the owner's "yes". Not for the bike. After the session: never flash.

1. Never flash, erase or write firmware.
2. Over Bluetooth send only with the Balance Control app, `stm32bc uni drive` (both below), `stm32bc uni send`
   `uni check` and `uni tune` (rule 9). `uni send` and `uni check`: key 2 (stop), the released
   joystick and key 8 (page: steps the gains in the status line, saves nothing). Never key 3 (changes the driving
   mode) or key 9 (**saves the gains to EEPROM**). The frames are fixed in `toolkit/src/stm32bc/uni_transmit.py` and in
   `protocol/devices/unicycle.yaml`; for `uni send` the start key, motion, other keys and parameter frames
   cannot be loaded. It sends once, only while the status line is live, logs every frame next to
   the telemetry, and stops for good if a wheel turns, an angle or gain changes, or the status
   line disappears. The target is the module's outgoing Bluetooth COM port or BLE `FFE1`; the tool
   refuses any other port. Send nothing over USB, except the read-only program copy:
   `stm32bc dump <port> --sequence auto` with the power switch **off** (owner approval 2026-12-12). In
   the bootloader the chip lets go of the motor pins, so never do it on battery power.
3. "Start balancing" (key 1 or the user button) only along the plan, with the owner at the power switch.
4. The flywheels are bare and fast on 22 V. If anything moves unexpectedly: **let it fall and
   switch off**. Never catch or hold it.
5. Default: lying on its side, switched off. Ask before each power step; switch off afterwards.
6. Open the USB port only through `ListenOnlyPort` (DTR/RTS off before open).
7. Over BLE, apart from rule 2: connect, read and subscribe only. Never write `FFE2`.
8. The firmware on the robot differs from the vendor source, but its own program (read 2026-12-12) has the
   same parser, no command timeout, a start without checks, the rewritten zero and the 15° cut-off.
9. Tuning (owner's standing approval 2026-12-13): `stm32bc uni tune <COM port or address> <gain> <value>` changes one
   balance gain in RAM, along [tuning-plan.md](tuning-plan.md). At most 20 % per step and within half to 1.5 times the
   factory value, both fixed in the code; outgoing COM port, or BLE if the frame fits in one packet; robot lying down,
   wheels still, status line live. Sent once and read back. If it is not taken, nothing more is sent: the parser may
   still wait for the end of the frame, so **switch off and unplug USB**. The app sends only
   its three fixed pages of calm settings, by itself after each switch-on: lying down, wheels still for 2 s, only over
   exact factory values, read back (owner's approval 2026-12-13). Not taken: nothing more is sent and arming is blocked.

## Supervised verification (app and `uni drive`)

The unicycle falls when it stops, and its start, forward, back and spins have run only in a few supervised runs
(2026-12-13; the diagonals never). So the app treats it differently from the bike. `SafetyController` enforces this; the profile holds the numbers.

| What | Rule |
|---|---|
| Frames that exist | keys 1 and 2, the released joystick and eight directions, byte for byte. Keys 3 to 9, other angles and `AA AF` cannot be built in the app or `uni drive` |
| Always allowed | stop (key 2) and released, also disarmed and unsupervised |
| Start and directions | only while armed in supervised verification. It is switched on and confirmed in each session and goes off with the link |
| Arming | supervised on, live telemetry, battery at least 24.0 V, wheels still, balance point measured three times and at most 2° from the stored zeros, no fast run since switch-on, checklist confirmed |
| While armed, not started | nothing is sent |
| Started with its own button while armed | counts as a run: same time limit, same stops, directions after 1.5 s; no start frame is sent. Without the app in front it is stopped at once. While disarmed the app only watches, but Space, Esc and STOP still stop it |
| Start | both angles within 1° of the zeros for 1.5 s (by itself: 2° for 1 s), changing by at most 0.6° from line to line, wheels still, no key held. Refused with the reason, never sent later |
| Start by itself | a switch, off in each session, only with supervised verification on. Sends key 1 once the row above holds. Only after the robot was seen lying since arming, within 2 minutes of arming, once per arming. Both hands on the robot is fine (owner, 2026-12-13): let go when told. **Abort: let go and step back**, switch off once it is down |
| Run length | 3 s by default; 10 or 30 s by choice, for this session only |
| While running | released: right after the start and then every 200 ms while no direction is held. A direction: three times 200 ms apart, then once a second, so that its release finds the line free; directions only after 1.5 s. Letting go of a direction means released: it keeps balancing |
| Emergency stop | **Space or Esc at any time while connected, armed or not** (owner, 2026-12-13), and the STOP button: key 2, then released |
| **A run ends** | at the time limit, Space or Esc, no input for 300 ms, focus loss, leaving the page, telemetry older than 0.6 s, battery below 23.0 V, a flywheel above 60 (100 while turning), a lean over 8°, a changed gain, garbled lines, a failed write, closing, sleep or a crash |
| A stop | key 2, then released 200 ms later; then disarmed. Confirmed only when both were acknowledged, else retried. **It falls when it stops**: that is why it stands on a mat |
| After a stop | if it is still upright with turning flywheels 3 s later: "switch it off" |
| Link lost | the robot keeps its last command. **Switch it off.** If a stop is owed, or it was balancing in its last readings (also when started with its own button, also disarmed), the app says so in red, keeps trying to reconnect, sends stop first and stays disarmed. Found balancing within 10 s of a reconnect: stop at once. "Stopped" is said only after an acknowledged stop |
| After a flywheel reached 100 | no new start until it was switched off and on: the link was away for 5 s, or the first battery reading of a new link is 0.00 V (only seen just after switching on). The firmware may have moved its zero |

Closing a connection that never started the robot sends nothing: a stop could drop a robot that was started at its
own button. Space and Esc always send.

**With a reworked firmware** (private, not flashed; [protocol.md](protocol.md#reworked-firmware-private-not-flashed)) the table
above holds unchanged, and the app adds only this, after it read a version on the fourth settings page in the same connection:

- its own zeros from that page are used for every angle in the table;
- a start the firmware refuses (no flywheel moves for 1.2 s) ends the run with the normal stop;
- after each run, once the robot lies still, the app turns the four pages again and shows why the run ended;
- the link-lost message adds that the firmware stops by itself after 3 s. **The power switch stays the only dependable stop**,
  and the app still owes and sends every stop;
- two more frames, RAM only: "calibrate the balance zero" (once per click, in a supervised run, stick released, flywheels calm,
  6 s of run time left) and "factory zeros" (disarmed, lying still). They are never sent to the stock program: the encoder
  refuses them unless a version was seen, and tests prove it. Key 9 stays impossible.

**`uni drive`** has the same frames and limits, and refuses to start until it has seen the angles stand still while lying and
reads one of the calm settings' pages. It never sends settings. What it cannot do: measure the balance point, start by itself,
or reconnect after a lost link. In a session without `--supervised`, Space and Esc still stop the robot.

**One controlling program.** The app and `stm32bc` share a lock per robot on the same PC, whichever Bluetooth side they use. A
plain `uni send ... stop` is never held up. If the app or the PC crashes while a stop is owed, the next start of the app says so in red and
sends key 2 and released first. Armed but not started for 5 minutes: the app disarms.

## Hazards found in the source

| Hazard | Effect | Source |
|---|---|---|
| No command timeout | link lost while the stick is held: keeps driving or spinning | `APP_Control` |
| Start has no checks | starts at any lean or while held; flywheels can go to full speed | `Key`, `APP_Control` |
| Held upright while started | the roll loop and positive wheel-speed feedback run the flywheels up; the drive wheel also runs | control interrupt |
| Roll zero rewrites itself | after flywheels spin fast with the stick released, the current lean becomes "upright"; if that lean is large, start runs while lying | control interrupt |
| Parser can lock up | one bad key frame and Bluetooth stop no longer works | `USART2_IRQHandler` |
| `AA` frames | overwrite gains; a broken one can corrupt memory | `USART2_IRQHandler` |
| Key 6 while driving | releasing the stick no longer stops the drive wheel | `APP_Control` |
| Opening the USB port | DTR/RTS can reset the board or put it in the bootloader | schematic, manual |

**Stops that work in any state:** the power switch, the reset button, and tipping past 15°
from the zero. Bluetooth key 2 and release depend on a healthy link and parser; **treat the
switch as the only emergency stop.** "Write accepted" means the Bluetooth module took the frame, not
that the firmware understood it.
