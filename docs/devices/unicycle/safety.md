# Unicycle safety

Status: **experimental**. Stop, the released joystick and the page key may be sent; start and the joystick
directions only in **supervised verification**, through the app's arming flow ([first-start-plan.md](first-start-plan.md)).
These rules add to [the safety rules](../../guides/safety.md).

## Rules

1. Never flash, erase or write firmware. (One session on 2026-12-14 was the exception; it is over, see
   [the safety rules](../../guides/safety.md#one-session-of-writing-the-unicycles-chip-2026-12-14-over).)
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
3. "Start balancing" (key 1 or the user button) only through the app's arming flow or `uni drive --supervised`, with the owner at the power switch.
4. The reaction wheels are bare and fast on 22 V. If anything moves unexpectedly: **let it fall and
   switch off**. Never catch or hold it.
5. Default: lying on its back, switched off. Ask before each power step; switch off afterwards.
6. Open the USB port only through `ListenOnlyPort` (DTR/RTS off before open).
7. Over BLE, apart from rule 2: connect, read and subscribe only. Never write `FFE2`.
8. Since 2026-12-14 the robot runs a private reworked firmware 1.0.0. **It passed stage 4 on the real robot and stays** (owner,
   2026-12-14): it balanced 30 s, and its stop key, its stop 3 s after a lost link and its reaction-wheel-speed stop worked on the robot. Its
   stop on a frozen sensor is untested, and its link-loss stop is a backup that no rule here relies on. Starts follow the normal arming
   flow below, no longer the stage-4 plan. Its stock program differs from the vendor source, but (read 2026-12-12) has the same parser,
   no command timeout, a start without checks, the rewritten zero and the 15° cut-off.
9. Tuning (owner's standing approval 2026-12-13): `stm32bc uni tune <COM port or address> <gain> <value>` changes one
   balance gain in RAM, along [tuning-plan.md](tuning-plan.md). At most 20 % per step and within half to 1.5 times the
   factory value, both fixed in the code; outgoing COM port, or BLE if the frame fits in one packet; robot lying down,
   wheels still, status line live. Sent once and read back. If it is not taken, nothing more is sent: the parser may
   still wait for the end of the frame, so **switch off and unplug USB**. The app sends only
   its three fixed pages of calm settings, by itself after each switch-on: lying down, wheels still for 2 s, only over
   exact factory values, read back (owner's approval 2026-12-13). Not taken: nothing more is sent and arming is blocked.
10. **Arming by script** (owner, 2026-12-14): for each run the checklist is read to the owner item by item; the owner, at the robot,
   confirms every item (spoken or typed), and only then may a script tick it, arm and start. Never a blanket yes, never when the owner
   is not at the robot. Each confirmation is logged with the run.

## Supervised verification (app and `uni drive`)

The unicycle falls when it stops, and its start, forward, back and spins have run only in a few supervised runs
(2026-12-13; the diagonals never). So the app treats it differently from the bike. `SafetyController` enforces this; the profile holds the numbers.

| What | Rule |
|---|---|
| Frames that exist | keys 1 and 2, the released joystick and eight directions, byte for byte. Keys 3 to 9, other angles and `AA AF` cannot be built in the app or `uni drive` |
| Always allowed | stop (key 2) and released, also disarmed and unsupervised |
| Start and directions | only while armed in supervised verification. It is switched on and confirmed in each session and goes off with the link |
| Arming | supervised on, live telemetry, battery at least 23.1 V (the owner's order F8, 2026-12-24; 23.5 V before, 24.0 V until the CoS decision of 2026-12-20), wheels still, balance point measured three times and at most 2° from the stored zeros, no fast run since switch-on, checklist confirmed |
| While armed, not started | nothing is sent. With "Fast data without the cable" on (next row): the released stick once a second |
| Fast data without the cable (experimental, off by default; open firmware from 2.0.4 on, with the open firmware switch) | while armed the app asks the firmware for its fast data: "show page 5" (command `60`) twice within a second, at most five such pairs per arming, and never a single `60` less than 1.5 s after another. No frame is new. The frames between the status lines carry the heading, the wheels and the motor commands for the display and the recording only: **every rule here reads the status line as before**, and a damaged frame is no garbled line. If more than 4 % of the frames go missing in 4 s the app asks for 25 a second, then for none. Tried in the simulator and on an emulated chip, not on the robot |
| Started with its own button while armed | counts as a run: same time limit, same stops, directions after 1.5 s; no start frame is sent. Without the app in front it is stopped at once. While disarmed the app only watches, but Space, Esc and STOP still stop it |
| Start | both angles within 1° of the zeros for 1.5 s (by itself: 2° for 1 s), changing by at most 0.6° from line to line, wheels still, no key held. Refused with the reason, never sent later |
| Start, open firmware 2.2.0 on (the easy start; owner's order F6, 2026-12-23; with the open firmware switch) | the firmware takes the start in his hands, is gentle there and catches the robot when he lets go, so the window is wide: **within 3.5° sideways and 4.5° front to back for two status lines** (the firmware's own window is 4° and 5°, and whether it moves too much the firmware judges). Wheels still, no key held, as above. "It ran fast before, switch it off" is not asked of it: that rule is for the stock program. **"Let go" is said once a wheel is seen to turn**, not when the frame goes out. A tone leads his hands: higher and faster the nearer it is. [F6-LOG](../../firmware/history/F6-LOG.md), part B, lists every start condition with its reason |
| Run again with Enter (experimental, off by default) | within 3 minutes of a run's end, in the same connection, Enter on the Drive page arms again without the dialog: the checklist confirmed before that run stands, every readiness check is made again, and three rising notes say it is armed. The start by itself still wants to see the robot lying first. For the keyboard at the robot; never by voice, script or timer. Later, or in a new connection: the checklist |
| Start by itself | a switch, off in each session, only with supervised verification on. Sends key 1 once the row above holds. Only after the robot was seen lying since arming, within 2 minutes of arming, once per arming. Both hands on the robot is fine (owner, 2026-12-13): let go when told. **Abort: let go and step back**, switch off once it is down |
| [Countdown start](../../guides/countdown-start.md) (experimental, off by default) | only delays the start by itself: it waits for Enter or a click, and the same row must hold through the whole count of three, two, one. If it does not, the count begins again. Any stop, disarming, lost focus or the 2 minutes end it. Any other start is refused meanwhile. No spoken word begins it |
| [Bench day](../../development/decisions.md) (experimental, off by default; for an operator who is alone) | on top of every row here, a run also ends at a reaction wheel above 90 later than 3 s after GO, at any reaction wheel at 100 (also while turning), and at a lean over 5° (wheels: 50 and 60 until the decision of 2026-12-20, [F3-LOG](../../firmware/history/F3-LOG.md) CD-22). Shown and spoken. It can only stop sooner. While armed, the word "stop" is listened for. Not switched while armed |
| Run length | 3 s by default; 10 or 30 s by choice, for this session only |
| While running | released: right after the start and then every 200 ms while no direction is held. A direction: three times 200 ms apart, then once a second, so that its release finds the line free; directions only after 1.5 s. Letting go of a direction means released: it keeps balancing |
| Emergency stop | **Space or Esc at any time while connected, armed or not** (owner, 2026-12-13), and the STOP button: key 2, then released. One exception (owner, F6, 2026-12-23): a space typed into a text box while disarmed, with nothing balancing, is only a space |
| **A run ends** | at the time limit, Space or Esc, no input for 300 ms, focus loss, leaving the page, telemetry older than 0.6 s, a reaction wheel above 100 (standing or turning; 72 standing until 2026-12-20, [F3-LOG](../../firmware/history/F3-LOG.md) CD-22; a firmware with lower limits of its own stops first; **above 120 with the open firmware 2.9.2 or later**, whose own stops are 110 for 1 s, 120 for 0.5 s and 130 at once: the owner's decision of 2026-12-27), a lean over 8°, a changed gain, garbled lines, a failed write, closing, sleep or a crash |
| The battery in a run (F8, 2026-12-24) | the app ends no run for it: it says "battery low" and the run goes on. Since F31 (2027-01-01) by the **calm** voltage, the middle of the last 10 s' readings at low load: once below 23.0 V, again below 22.7 V, and below 22.4 V, or after 2 s below 22.2 V, "Battery almost empty. End the run". A dip under load is written down, not sounded ([decision 88](../../development/decisions.md)). The robot's own stop, 22.2 V for 5 s, protects the cells. Armed and not yet started, the app still disarms below 23.0 V |
| **A flight that runs itself** (F8; open firmware 2.4.0; no longer experimental: the owner, 2026-12-26) | after the day's sentence, one click on "Fly the day" and the arming checklist, the app arms again by itself between runs: only once the robot lies still, the last stop is confirmed and the black box is in, through every readiness check, on the checklist confirmed at the flight's first arming. Space, Esc, STOP and a spoken "stop" end the run and the flight. In a flight a lost window focus ends nothing (the window's loop keeps the dead-man fed; a frozen app still stops the robot after 300 ms), and Space is the stop from any window. After a lost link the robot stops itself; the app reconnects and goes on. The start is asked once, when the robot is raised within 6.5° of both zeros; the firmware takes its moment. A run that broke off is not flown again (flight 4) |
| **Lost data ends no run** (the owner, 2026-12-26; open firmware from 2.2.0 on, which stops by itself 1.0 s after the last frame it hears) | a status line that is late or garbled, or a frame without an answer, ends nothing while any sign of the robot is younger than 1.0 s; the wheel and lean limits are then read from the fast data. **1.0 s without any sign of the robot is a lost link and stops the run**, and so does a write without an answer for 1.0 s. For every other firmware the 0.6 s below stand. When frames go missing at 50 a second, or the link stalls, the app goes down to 25 by itself and stays there for the flight ([decision 62](../../development/decisions.md)) |
| **A drive by distance** (F11; open firmware 2.7.0) | `79 78 65 hi lo`, 1 to 40 quarter turns of the drive wheel either way, and turns by ±180° and ±360°: only as a step of a flight pattern, in a supervised run, with the stick released, while the robot stands between moves. The robot drives and stops by itself; every stop holds, a direction key ends it. Asked again after 1 s if the robot did not take it, five times at most; then the pattern goes on |
| **The gyro's scale** (F17, F18; open firmware 2.9.3) | `79 78 66 LL RR`, two signed bytes in steps of 1/4000, -127 to 127, RAM only: sent by the app itself, never by a button of its own, with the motors off, nothing armed and the last stop confirmed: once after a connection, if a calibration of this robot is kept, and once at the end of a calibration. **The calibration moves nothing and sends nothing else**: the owner turns the robot by hand at a wall, the app listens. A firmware before 2.9.3 is never sent it ([decision 65](../../development/decisions.md)) |
| A stop | key 2, then released 200 ms later; then disarmed. Confirmed only when both were acknowledged, else retried. Since 2026-12-24 frames go without response, so "acknowledged" means that Bluetooth took them ([decision 58](../../development/decisions.md)); whether it stopped is read from its telemetry. **It falls when it stops**: that is why it stands on a mat |
| After a stop | if it is still upright with turning reaction wheels 3 s later: "switch it off" |
| Link lost | the robot keeps its last command. **Switch it off.** If a stop is owed, or it was balancing in its last readings (also when started with its own button, also disarmed), the app says so in red, keeps trying to reconnect, sends stop first and stays disarmed. Found balancing within 10 s of a reconnect: stop at once. "Stopped" is said only after an acknowledged stop |
| After a reaction wheel reached 100 | no new start until it was switched off and on: the link was away for 5 s, or the first battery reading of a new link is 0.00 V (only seen just after switching on). The firmware may have moved its zero |

Closing a connection that never started the robot sends nothing: a stop could drop a robot that was started at its
own button. Space and Esc always send.

**With a reworked firmware** (private, on the robot since 2026-12-14; [protocol.md](protocol.md#reworked-firmware-private)) the table
above holds unchanged, and the app adds only this, after it read a version on the fourth settings page in the same connection:

- its own zeros from that page are used for every angle in the table;
- a start the firmware refuses (both reaction wheels and the drive wheel read exactly 0 for 2 s) ends the run with the normal stop;
- after each run, once the robot lies still, the app turns the four pages again and shows why the run ended;
- the link-lost message adds that the firmware stops by itself after 3 s. **The power switch stays the only dependable stop**,
  and the app still owes and sends every stop;
- two more frames, RAM only: "calibrate the balance zero" (once per click, in a supervised run, stick released, reaction wheels calm,
  6 s of run time left) and "factory zeros" (disarmed, lying still). Since 2026-12-14 (owner) the app also sends "calibrate" by itself,
  once per switch-on, in the first supervised run, behind the same gates: from 0.6.2 not before 8 s, once the reaction wheels stopped drifting with
  the stick released, and any result the robot takes is kept (the robot itself refuses one that is not calm or more than 2° off). They are never sent to the stock program: the encoder
  refuses them unless a version was seen, and tests prove it. Key 9 stays impossible.

**With an open firmware 2.x** (from 0.6.2, experimental, off by default; [protocol.md](protocol.md#open-firmware-2x-from-app-062-experimental)): its pages 5 and 6, its
two drive belt values (RAM only, one at a time, within its own bounds, lying still, read back) and turns by ±15°, ±45° or ±90° in a
supervised run. Every limit in the table above holds during such a turn too. No other robot and no other firmware can get these frames: the encoder refuses
them without a 2.x version read in the same connection and the setting switched on.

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
| Start has no checks | starts at any lean or while held; reaction wheels can go to full speed | `Key`, `APP_Control` |
| Held upright while started | the roll loop and positive wheel-speed feedback run the reaction wheels up; the drive wheel also runs | control interrupt |
| Roll zero rewrites itself | after reaction wheels spin fast with the stick released, the current lean becomes "upright"; if that lean is large, start runs while lying | control interrupt |
| Parser can lock up | one bad key frame and Bluetooth stop no longer works | `USART2_IRQHandler` |
| `AA` frames | overwrite gains; a broken one can corrupt memory | `USART2_IRQHandler` |
| Key 6 while driving | releasing the stick no longer stops the drive wheel | `APP_Control` |
| Opening the USB port | DTR/RTS can reset the board or put it in the bootloader | schematic, manual |

**Stops that work in any state:** the power switch, the reset button, and tipping past 15°
from the zero. Bluetooth key 2 and release depend on a healthy link and parser; **treat the
switch as the only emergency stop.** "Write accepted" means the Bluetooth module took the frame, not
that the firmware understood it.
