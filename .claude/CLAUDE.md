# CLAUDE.md

**Dual-Reaction-Wheel Unicycle Robot** project: app, toolkit, docs and an open firmware in the making. This file began with its
second robot, an STM32F103C6 self-balancing **bicycle**
(reaction wheel for roll, N20 rear drive, MG995 front steering). It is *not* a two-wheel
differential balance robot.

**At session start read docs/development/LEDGER.md (and, in a bench session, `PRIVATE/private/LEDGER.md`: the owner's local notes, never
committed); before ending, update both and commit the first.**

`PRIVATE/` stands for the owner's private folder, outside the repository: `../../Private/DRW-Unicycle` seen from here, or what the
environment variable `DRW_PRIVATE` names. It holds what was in `.local/` until 2026-12-17 (vendor material, dumps, captures, reports, notes, tools).

## How we work from now on (the owner's order, 2026-12-23, session F7)

> We fly, break things and learn from the data. Sacred are only: Space stops it; a lost link stops it; a fallen robot's motors go off; the
> wheel-speed and battery stops. All else is a trade-off you decide. No new gates, no hunting for faults rarer than 1 in 1,000. Before a flight a
> quick suite of at most 15 minutes decides; the long campaigns run at night in CI and inform, they block nothing. One typed sentence approves a
> flight day: the write and everything in its plan. At least 80 % of your time goes into better motion.

- **"A lost link stops it" has a new meaning from firmware 2.9.1 on** (the owner's approval of 2026-12-26, built in F14): after 1.0 s without a frame the robot ends what it
  was doing (a drive, a turn, the way home), holds its place and balances on; only 63 s without a link switch the motors off (reason 7). Until 2.9.0 it switched off after 1.0 s
  and fell. The stops for a fall, the wheel speeds and the battery are as they were; Space needs a link, so **the power switch is the stop while the link is lost**.
- The quick suite is `python firmware/scripts/quick_suite.py` (host tests, the chip's build, the app's and the toolkit's tests; `motion.py` informs).
- A flight day has one plan (`docs/firmware/FLIGHT-<n>.md`); the owner's one typed sentence covers its firmware write and every run in it.
- F7's reading, until the owner says otherwise: this is about what the firmware and the app may trade (gates, margins, limits that are not among
  the sacred five). The hard safety rules below, the list of frames the app may send, and "never unattended" stand as written.
- **No Space test and no other ritual with the owner before a flight or after an update** (the owner, F19, 2026-12-28): "We trust it; I report back if something fails. Space itself
  stays the stop." **Only forward** (the same order): no more flying or proving old firmware; the tight belt is the robot now, and on a loose belt it only has to stand.
- **SF-21 is not sacred** (the owner's decision, F9, 2026-12-24): the firmware's stop for a drive wheel without hold may change as a wall needs. A robot
  that has fallen, is lifted or is in the air still switches its motors off.

## Two modes, one folder

```powershell
claude          # clean-room mode, the default: open firmware, and all work that needs nothing private
.\bench.ps1     # bench mode: app and bench work that needs PRIVATE/
```

- **Clean-room mode** can never read `PRIVATE/`, `.local/`, `.local-moved/` or vendor material: `.claude/settings.json` and `.claude/cleanroom_guard.py`
  block it. Never work round a block: say what is missing and that it needs a bench session. A bench session says BENCH MODE in its system prompt; without that it is clean-room mode.
- **Only clean-room mode may change `firmware/`**, always in a new conversation, along `docs/firmware-spec/CLEANROOM.md`. A bench session never does.
- The guard's rules change only with the owner's approval; `toolkit/tests/test_cleanroom_guard.py` fails if one is missing or different.

## HARD SAFETY RULES: obey in every session (Phase 4)

1. Never flash, erase, write or modify firmware/EEPROM/Flash. Never run stm32flash,
   STM32CubeProgrammer, FlyMcu, ST-Link or any flashing tool. Never attempt readout-unprotect
   (it erases the chip). The ROM bootloader may be used only through `stm32bc dump`
   (`toolkit/src/stm32bc/bootloader.py`): sync 0x7F, Get, Get Version, Get ID, Read Memory, nothing
   else. If Read Memory is refused (readout protection): stop and report. Apart from that,
   USB serial stays receive-only. Firmware dumps go to `PRIVATE/Vendor/firmware/` only.
2. Transmit only through `stm32bc send`, `stm32bc drive` (both write only via
   `toolkit/src/stm32bc/transmit.py`) or the Balance Control app (`app/`), whose only write is
   `BleBikeLink.WriteFrameAsync`, reached only through `SafetyController` (owner approval
   2026-12-11: the app may transmit to the bike, but only through BalanceControl.Core's
   safety controller, with the same frame whitelist, caps (speed 7.00, steering 3.00),
   dead-man, stop-then-disarm and battery lockout as stm32bc; tuning tags, USB serial writes
   and everything else stay forbidden). The app sends only `f:<speed>s:<steer>` drive
   frames: stop, speed 0 or ±6.00 and steering 0 or ±3.00, and other speeds from 5.25 to
   7.00 only after the owner turns on "Allow untested speeds". The app arms only after a
   checklist; it resends the current command every 200 ms while armed; releasing all keys,
   300 ms without input, focus loss or leaving the Drive page sends stop. Space and Esc are the
   emergency stop at all times while connected, armed or not, for either robot (owner, 2026-12-13). One exception (owner, F6, 2026-12-23):
   a space typed into a text box while disarmed, with nothing balancing, is only a space; Esc stops there too.
   Five minutes without input disarm. The app and stm32bc share one lock per robot (`RobotLock.cs`, `robot_lock.py`).
   For stm32bc: BLE characteristic `FFF2` only, only frames listed in
   `protocol/candidates.yaml` (max 4 families, max 10 frames each: stop, steer_left,
   steer_right, centre, forward_slow, back_slow, and the owner-approved combinations
   forward_left, forward_right, back_left, back_right). Never parameter, tuning, calibration, key or save frames
   (PID/K values, p+/p-, c+/c-, offsets, KEY1-9, BLUEV6 `AA AF`). No free-form bytes, fuzzing, brute force or value sweeps.
   TX only while telemetry is live (last frame < 300 ms old), every TX logged next to RX.
   `send`: every movement frame is followed by the family's stop within 1.0 s. `drive`: a
   movement lasts only while a key is held; release or 300 ms without input = stop. Ctrl+C = send stop,
   then disconnect. Any other BLE use: scan, connect, discover, read, subscribe only.
3. Watchdog: record PID values and battery before the first send, compare after every send.
   PID change, telemetry stop or wrong roll/wheel behaviour: stop sending at once, tell the
   owner to switch the bike off, log it. After a PID change, check after a power cycle
   whether it persisted (flash) and report before doing anything else.
4. Battery must read at least 3.7 (V/cell) before sending; if lower, ask the owner to charge.
5. DTR/RTS likely drive NRST/BOOT0: open serial ports only through
   `stm32bc.safety.ListenOnlyPort` or `bootloader.open_port`. DTR/RTS change only inside the
   bootloader client's entry/exit sequences; every dump ends with a reset to run mode, then
   confirm the bike boots and streams BLE telemetry.
6. Default position: bike on its side on the floor, wheels free, owner's hand on the power
   switch. Ask before anything needs power; ask the owner to switch off afterwards.
   Dump: switch OFF, USB only, bike on its side, wheels free; only if the bootloader does
   not answer, ask the owner to switch on. Any motor moves: tell the owner to switch off
   and unplug USB at once. Held upright only when asked: max 5 s, rear wheel off the
   floor, hands on the frame away from the reaction wheel, and only with `send --upright`
   (TX only while roll is 78-98°) or, on the floor once the owner agrees, `drive --floor`.
7. Before each test, say in one short line what to watch; afterwards ask what moved (front
   wheel, rear wheel, reaction wheel, OLED), one short question at a time.
8. `toolkit/tests/test_no_transmit.py`, `toolkit/tests/test_transmit.py` and `toolkit/tests/test_bootloader.py`
   enforce rules 1, 2, 3 and 5 (`toolkit/tests/test_uni_transmit.py` the unicycle's); `app/tests` (`SourceGuardTests`, `SafetyWiringTests`)
   enforce the app's single write path.

Phase 4 additions (first drive commands):

9. USB stays unplugged. Never write to the USB serial port while the bike's program runs:
   any byte freezes the firmware.
10. The firmware has no timeout, so the PC owns safety: every movement is followed by a stop;
    e-stop (Ctrl+C / Space) sends stop, only then disconnects; on any BLE error or stale
    telemetry try to send stop before anything else; always send stop before closing a
    connection. A Bluetooth drop leaves the bike at its last command.
11. At least 50 ms between frames, one frame per BLE write.
12. Caps: speed 7.00 (owner approved the raises from 1.00 on 2026-12-11) and steering 3.00
    (owner approved the raise from 2.00 on 2026-12-12; on its side first);
    raise only with the owner's explicit approval.
    Tuning tags stay blocked; never touch the S1/S2 button-menu flash setting.
13. Tests on its side first. Upright or floor tests only after the owner agrees. Do all
    software work, testing and analysis yourself.

If a step would break a rule, stop and explain instead. Full text: `docs/guides/safety.md`.

## Unicycle (second robot): start and joystick only in supervised verification

A dual-reaction-wheel unicycle (two bare reaction wheels that lean together like a roof, A in front, B behind; 22 V; docs `docs/devices/unicycle/`). The rules above
are about the bike; for the unicycle:

- **The app** (owner's work order U4, 2026-12-13): `SafetyController` may send the unicycle key 2 and the
  released joystick at any time; key 1 (start) and the eight joystick directions only in
  **supervised verification**, switched on in the app in every session with the owner next to the robot.
  With *Start by itself* on, the app sends key 1 once the robot, seen lying since arming, is held within 2° of both
  zeros and still for 1 s (widened from 1° and 1.5 s with the owner's approval, 2026-12-13; Enter keeps those); both hands on the robot is fine (owner approval 2026-12-13). Abort = let go and step back;
  the app e-stops at 8° of lean, the robot itself at 15°; the owner switches off once it is down. `stm32bc uni drive` has the same whitelist and needs `--supervised` for those frames.
  **The easy start** (owner's order F6, 2026-12-23; open firmware from 2.2.0 on, read in the same connection): the window is 3.5° sideways and 4.5° front to back over two status lines
  (the firmware's own: 4° and 5°); the firmware starts in his hands, gently, and catches the robot when he lets go, so "let go" is said once a wheel turns. Every other start condition stays.
  **Run again with Enter** (same order; experimental, off by default): within 3 minutes of a run's end, in the same connection, Enter on the Drive page arms again without the dialog,
  on the checklist confirmed before that run; every readiness check is made again. A key press at the robot only: never by voice, script or timer (the one exception is the flight that runs itself, F8, below).
  **Calm settings** (owner's approval 2026-12-13): after each switch-on the app may, by itself and without arming, send key 8 and the three
  approved pages of gains (`UnicycleProfile.CalmGains`, RAM only): robot lying down, wheels still for 2 s, only over exact factory
  values, read back. Not taken = nothing more is sent, arming blocked. A value gets in there only after its own good run.
  **Reworked firmware** (owner's work order 2026-12-13; private; on the robot from 2026-12-14 to 2026-12-20): once the app has read a version on the fourth
  settings page in the same connection, it may also send `79 76 C1 0A 0D` (calibrate the zero: once per click, supervised run,
  stick released) and `79 76 C2 0A 0D` (factory zeros: disarmed, lying still), both RAM only, and turn the four pages again after
  each run. **Automatic C1** (owner, 2026-12-14 and 2026-12-16): once per switch-on the app may send C1 by itself in the first supervised run, from
  8 s on, once the reaction wheels stopped drifting with the stick released, the same gates as the click; any result the robot takes is kept.
  Never to the stock program, never by itself to 2.x; key 9 and `79 76 C3` stay forbidden.
  **Open firmware 2.x** (owner's work order 2026-12-16; **on the robot since 2026-12-20**): only behind the app's experimental setting (off by default) and after a
  2.x version was read in the same connection: commands `60` and `61` (pages 5 and 6), one belt value per `AA AF` frame on page 6 (slack 0 to 200,
  change 250 to 1000; RAM only, lying still, read back), turns by ±15/45/90° (`10`) and their end (`11`) in a supervised run. Never `30` (save), `32`, `50` (update).
  **Open firmware 2.3.0** (owner's approval with the order F7, 2026-12-23; on the robot since 2026-12-24): behind the same experimental setting and after a version
  2.3.0 or later was read in the same connection, the app may also send `79 78 62 00 FF` (**fetch the black box**: reads only; disarmed, lying still, after a
  run, at most twice) and the sixteen frames `79 78 63 00 TD` (**choose the laws**: turning law T and driving law D, 0 to 3 each; RAM only; only a flight
  pattern sends them, in a supervised run, while the robot stands between moves). **Roam** is a step of a flight pattern made of forward, released and the
  turn by 90° left. In a curve (a diagonal with a driving law 1 to 3) the app does not release the turn after 0.6 s, and with a turning law 1 to 3 a turn may
  be asked for with the reaction wheels up to 80: the firmware looks after its wheels. Never `62` or `63` with another argument.
- **Flight patterns** (the same order): `TestPattern.Flight` (**F9: `TestPattern.FlightDay` is flight 3's four: turns, there and back, the square, roam and the wall, each ending with "come home"**; then F8's four joined ones and flight 1's five): one hand release,
  up to 420 s, three runs each, only frames the app has anyway plus the two above, every stop as in any pattern. Off by default, and refused until the owner typed "I approve the flight day for
  <date>" in the app on that day: one sentence for all of them. **F8: typed once, it holds until midnight, also when the app is restarted** (kept in the app's settings folder as he typed it, taken again only on
  that day). They ask for the fast data at 50 a second only where the owner's own switch does.
- **Open firmware 2.4.0 and the flight that runs itself** (the owner's order F8, 2026-12-24; 2.4.0 is on the robot since flight 2). After a version 2.4.0 or later was read in the same connection:
  **the start is asked once**, as soon as the robot, seen lying since arming, is seen raised within 6.5° of both zeros; the firmware waits by itself (up to 10 s) and takes the first moment in which the
  robot can be caught, by where it is heading; the app calls it refused only after 11 s. **The black box slot by slot**: the six frames `79 78 62 00 0S` (S 0 to 5) and `79 78 62 00 FD` ("I hold it"); they
  read only, disarmed, lying still; a slot that broke off is asked for again (at most 14 asks a run), also in the next connection. **A turn may be asked for with the reaction wheels up to 80 under every turning law.**
  **The flight that runs itself** (`SafetyController.BeginFlight`, the button "Fly the day"): one typed sentence, one click and the arming checklist once; then the app arms again by itself once the robot lies
  still and its black box is in, on the checklist confirmed at the flight's first arming, through every readiness check; it starts when the robot is stood up, plays the next pattern, says what it does, flies a
  run that broke off once more and then skips it. Space, Esc, STOP and a spoken "stop" end the run and the flight. After a lost link (the robot stops itself as ever; from 2.9.1 on it holds its place for up to 63 s: the app's half of that is row 18 of `docs/firmware/APP-CHANGES.md`, not built yet) it puts supervised verification and the
  start by itself back as they were and goes on. **Losing the window's focus does not end a flight**: the window's loop keeps the dead-man alive (a frozen app still ends the run), and Space is taken from the
  whole PC as the emergency stop while the window is not in front. Outside a flight focus loss stops as ever. **Battery**: arming from 23.1 V; the app ends no run for the battery: it judges
  the calm voltage (the middle of 10 s at low load) and warns at most three times on one battery, once below 23.0, 22.7 and 22.4 V (decision 88, F31), and flies on; the robot's own stop
  (22.2 V for 5 s) stays. (Flight 14's one long run ends itself at a block's beginning once the calm voltage is below 22.7 V: F32, below.) Never `62` with another argument.
- **Open firmware 2.5.0, "Come home", and the keys on a flight day** (the owner's order F9, 2026-12-24; 2.6.1, F10, has the same frames). Behind the same experimental
  setting and after a version 2.5.0 or later was read in the same connection, the app may also send the one frame `79 78 64 00 00` (**come home**: the firmware itself holds the place
  and the direction in which the hands let go, turns towards it, drives there and turns to that direction): only in a supervised run, with the stick released, by the button
  "Come home" or as a step of a flight pattern; every stop holds, and a direction key ends it. Never `64` with another argument.
  **Space** (the owner's decision): while the robot is armed or running, Space stops it from any window and ends the flight, as before. Between two runs, with the robot not armed,
  Space in the app's window still sends its stop but no longer ends the flight, and typed into another window it is not taken at all. Esc, STOP and a spoken "stop" end the flight
  at any time. **Enter does nothing on a flight day** (once the day's sentence is typed): it neither starts nor arms. **"Fly the day" says why** when it cannot start.
- **Open firmware 2.7.0, the drive by distance, and flight 4's five runs** (the owner's order F11, 2026-12-25: "one run tests one thing, many times over"; "if a run needs a new
  order (drive by distance), add it"). Behind the same experimental setting and after a version 2.7.0 or later was read in the same connection, the app may also send the frames
  `79 78 65 hi lo` (**drive by distance**: the argument is signed quarter turns of the drive wheel, 1 to 40 forward or back, 5.2 cm each; flight 4 uses `79 78 65 00 10`, forward 83 cm):
  only as a step of a flight pattern, in a supervised run, with the stick released, while the robot stands between moves; the firmware drives and stops by itself, every stop holds, and
  a direction key ends it. In a flight pattern a turn may also be by ±180° and ±360° (command `10`, as the ±15/45/90° it has). **Flight 4's patterns** (`docs/firmware/history/FLIGHT-4.md`): out and
  back (6 laps), turns the same way, out and back fast (6 laps), half and full turns, the wall; each ends with "come home" and five seconds of standing, under the rules of every flight
  pattern (the day's sentence, one hand release, up to 420 s, every stop ends it). Never `65` with 0 or beyond ±40.
  **The owner's decisions for flight 4 (2026-12-26)**: run 3 has 6 laps; a run that breaks off is not flown again; run 2 is flown once more if the battery is above 23.8 V after the five; the flight that runs itself is no longer
  experimental; the checklist says "clear floor, doors closed, stairs blocked". **50 readings a second** are offered for the flight day after a test of the link (60 s, armed, lying still); not clean, or worse in a run: 25, by itself.
  **Lost data ends no run**: with a firmware from 2.2.0 on (it stops by itself 1.0 s after the last frame it hears; 2.9.1 holds its place instead, and switches off after 63 s) a late or garbled status line and a slow write are waited out; 1.0 s without any sign of the robot is a lost link and stops the run (decision 62).
  **No video** (the owner, 2026-12-25): no flight plan asks for one, now or later. **No tape** (the owner, 2026-12-26: "there is no tape. do not ask for tape again"): no plan, checklist or voice asks for one; the place comes from the robot's own count.
- **The run "The link"** (flight 5, `TestPattern.Flight5TheLink`; approved by the owner, 2026-12-27, order F16): in this one flight pattern the app may close its own Bluetooth link four
  times, for 5, 8, 5 and 5 s (standing, in the middle of a drive by distance, as a quarter turn is asked for, on the way home), and sends nothing meanwhile. Only on a day whose sentence
  was typed, only after a version 2.9.1 or later was read in the same connection, only while the robot is in the run. A stop pressed in such a gap ends the waiting at once, is kept and
  is the first frame of the next connection; until then **the power switch is the stop**, and the owner stands next to it. No other pattern and no button drops the link.
- **The reaction wheels' stops are 20 higher from firmware 2.9.2 on** (the owner's decision, 2026-12-27, order F16): the firmware stops at 110 for 1 s, 120 for 0.5 s and 130 at once
  (until 2.9.1: 90, 100 and 110; SF-3). The app's limits follow, only after such a version was read in the same connection: it ends a run above 120 (with an older firmware above 100, as
  ever), and a flight pattern may ask for a turn with the reaction wheels up to 100 (80). Every other stop stays as it is.
- **The gyro's scale, and its calibration at a wall** (the owner's order F17, 2026-12-27: "the firmware keeps the scale; one new frame for it is approved"). Behind the same
  experimental setting and after a version 2.9.3 or later was read in the same connection, the app may also send the frames `79 78 66 LL RR` (**the gyro's scale**: two signed
  bytes, to the left and to the right, in steps of 1/4000, each -127 to 127; RAM only, gone at power-off): only with the motors off and the robot not armed, by itself after each
  connection (the value it keeps from the last calibration) and at the end of a calibration, read back from note 13 in the next run. **The calibration sends nothing else**: motors
  off, the owner holds the robot upright with one side flat against a wall, the app says "start", he turns it three full turns to the left and sets it flat against the wall
  again, then the same to the right; the app reads the heading from the fast data, which it may have on meanwhile as in the test of the link. Never `66` while a run is armed or
  under way, never with -128.
- **Open firmware 3.0.0, the spins and the shows** (the owner's order F19, 2026-12-28: "only forward"; built in F19, not on the robot until flight 7 writes it). The app takes the versions
  2.0.0 to 3.9.9 for the open firmware; 3.0.0 has every frame of 2.9.4 and no new one. **Nothing is told it by hand after switch-on**: it learns its belt and its drive by itself, and page 6
  is no longer set for the tension wheel, which stays.
  **No ritual before a flight** (the owner): "No Space test and no other ritual with me before a flight or after an update. We trust it; I report back if something fails. Space itself
  stays the stop." No plan, checklist or voice asks for one.
  **The drive wheel's stop may be higher** (SF-5; the owner: "from 25 to at most 45 counts a tick (for 100 ticks) and from 40 to at most 60 (for 10), so that it can drive up to about
  0.5 m/s. Go as far as the simulation carries"): 3.0.0 has 38 and 55 and drives at 0.33 m/s. More only within those bounds; every other stop stays.
  **New flight patterns** (the day's sentence still starts a flight; the rules of every flight pattern hold): **ten spins left** and **ten spins right** (ten turns by 360° one after the
  other, then "come home"), and **the shows** (`TestPattern.Shows`: the pirouette, the eight, the dance: turns by ±90, ±180 and ±360° and drives by distance of at most 52 cm, 60 to 100 s,
  each ending at home; chosen, "Fly the day" flies that one alone). Only after a version 3.0.0 or later was read in the same connection.
  **After ten spins the arrow keys turn it** (`PatternAction.Align`, in those two patterns only): the robot stands, and each press of the left or right arrow asks for a turn by 5° (the
  frames `79 78 10 00 32` and `79 78 10 FF CE`), once the key is released and no turn is under way; nothing drives. The up arrow says "it faces as at the start": from what the gyro
  counted the app has the scale for that side, keeps it and tells it with the motors off after the run (`79 78 66 LL RR`, as before). 20 s without a key and it goes on without a scale.
  **The gyro's calibration at a wall is out of the day**: no flight begins or ends with it; its button stays.
- **Open firmware 3.1.0, the lab, the lean and the arcs** (the owner's order F20, 2026-12-28: "be bold; the robot decides, in flight"; built in F20, not on the robot until flight 8 writes
  it). His approvals, word for word:
  "LAB RUNS: flight patterns in which the robot switches between settings by itself in mid-run and gives itself small pushes, to gain data. One new frame for it, RAM only, bounded
  values, in lab patterns only. In lab runs and new tricks falls may be 10 in 100 in simulation."
  "LEAN: in curves, circles and lab runs it may lean up to 12 degrees; the app's stop at 8 degrees goes to 14 there. The robot's own stop at 15 stays."
  "FASTER: SF-5 may go up to 60 counts a tick (100 ticks) and 80 (10 ticks), for up to about 0.6 m/s."
  "New patterns: curves, circles, slalom, a fast figure of eight, the spin in a tiny circle."
  "Sacred stay: Space stops it, fallen means motors off, the wheel-speed and battery stops exist."
  **How F20 read them** (until the owner says otherwise). **The one new frame is `79 78 67 hi lo`**, behind the same experimental setting and after a version 3.1.0 or later was read in
  the same connection, only as a step of a flight pattern, in a supervised run, with the stick released, while the robot stands between moves: `67 00 PP` (**the lab**: program 1 its
  sets and its pushes, 2 its pushes and its random orders, 3 its sets, 4 its random orders; 0 ends it), `67 01 SS` (**the set of the standing wheel's hold**, 0 to 5, from 3.1.1 on 0 to 6: what a lab kept
  earlier, told again at the beginning of the runs after it) and `67 02 RR` (**the radius of the arcs to come**: 60, 45, 30, 20, 15 or 12 cm, or 0 for the turning law's own; the
  firmware takes a tighter one only after the circle before held, 45 cm always from 3.1.1 on). Nineteen frames, RAM only. Never `67` with another argument.
  **An arc**: in these patterns the app may send a turn (`10`, by ±45, ±90 or ±360°) while a drive by distance rolls, up to ten one after the other, with no look at the reaction
  wheels: the firmware leans into the curve (up to 11°) and ends an arc whose wheels are spent by itself. **The lean**: while a pattern with an arc or the lab plays, the app ends a run
  at 14° of lean, at 8° otherwise. **SF-5**: 3.1.0 has 52 and 70 and sprints at 0.5 m/s (driving law 3); more only within 60 and 80. **In the lab** the robot gives itself pushes of at
  most 1,200 PWM for 80 ms on the drive and 900 and 800 units/s² on the reaction wheels, and orders of at most 0.5° of lean, 5 counts a tick and 25 °/s; a direction key, "come home",
  a lost link and every stop end it.
  **Flight 8's patterns** (`docs/firmware/history/FLIGHT-8.md`, `TestPattern.Flight8Day`): the lab (which hold), the sprint (legs of 156 cm), curves, fast curves, circles tighter
  and tighter, fast turns on the spot (260 °/s), the slalom, the fast eight, ten spins in a tiny circle, the lab (pushes and random orders); each ends with "come home", under the rules of every
  flight pattern (the day's sentence, one hand release, up to 420 s, every stop ends it; a run that breaks off is not flown again and does not end the day).
- **Open firmware 3.1.1** (the owner's order F21, 2026-12-28; built in F21, not on the robot until flight 8 writes it): "THE LAB GETS THE SIMPLE LAWS", seven sets, each twice, and "the frame
  67 01 SS takes 0 to 6"; the app says the number of each set as it begins. Flight 8 is flown with 3.1.1 or later. **His landing is 3.65 by 1.3 m**: "every run must fit into 3.3 m ahead and
  1.0 m to the left, begun near the right wall at one end"; every flight plan is sized to that.
- **Open firmware 3.1.2, the pull, the weight and the starting place** (the owner's order F22, 2026-12-28; built in F22, not on the robot until flight 9 writes it). His words: "I will put a small weight on the left
  side. The firmware must take a balance point up to 4 degrees from the stored one sideways, at the start as well, by itself. After every drive the app shows and says the pull." "THE APP SAYS WHERE TO START before each run, aloud
  and on the screen: 'middle', or 'back right' against the right-hand wall when the run needs more room on the left." "A run waits until I stand it up. Also: 'End the flight' must take the session's click."
  **How F22 read them** (until the owner says otherwise): no new frame. With 3.1.2 or later read in the same connection the app's lean limits (8°, 14°) count from where the robot balances, at most 4.5° from the stored zero; the robot's own
  15° likewise. The pull is said in units/s² of A + B ("Pull left 8.1"). **The weight goes on only with the robot switched off**, after the app asked for it. "End the flight" also disarms a run that has not started.
  **Flight 9's patterns** (`docs/firmware/history/FLIGHT-9.md`, `TestPattern.Flight9Day`): the sprint without and with the weight, curves, fast curves, circles from 45 cm, the slalom, the fast eight (15 cm), fast turns on the spot, spins in a tiny circle,
  the lab; under the rules of every flight pattern.
- **Open firmware 3.2.0, the algorithm** (the owner's order F23, 2026-12-28; built in F23, not on the robot until flight 9 writes it; `docs/ALGORITHM.md`, proof: `python scripts/verify_algorithm.py`).
  His approval, word for word: "the robot may change its own numbers in flight, RAM only, each within 30 % of the computed value, in lab runs, and keeps what won until power-off. One new frame may send
  such numbers, bounded, in lab patterns only. In lab runs falls may be 10 in 100 in simulation. Sacred stay: Space stops it, fallen means motors off, the wheel-speed and battery stops exist."
  **How F23 read it** (until the owner says otherwise). **The hold's sets are four**: 0 and 1 the old law (1, with the hum, after switch-on), **2 the algorithm, 3 the algorithm with the hum**; `67 01 SS` takes 0 to 3
  with 3.2.0. **The lab's programs mean**: `67 00 03` the duel in pairs (set 1 against sets 2 and 3: new, old, old, new, eight pairs, a bad one dropped early; the robot keeps the winner and says how sure it is, notes 19, 26, 27),
  `67 00 01` the tuning of the winner's three or four numbers (each 15 % up or down in pairs, within 70 to 130 per cent of the computed value, note 28), `67 00 02` and `04` as before; no new argument of `67`.
  **The one new frame is `79 78 68 NN VV`** (**one of the algorithm's numbers**: NN 0 to 3, VV 70 to 130 per cent of the computed value; RAM only; the firmware holds the bound itself): behind the same experimental setting
  and after a version 3.2.0 or later was read in the same connection, only as a step of a flight pattern that has the lab or follows it, in a supervised run, with the stick released, while the robot stands between moves, to tell
  again after a switch-on what a tuning kept. **The app sends it** (built in F23, row 27 of `docs/firmware/APP-CHANGES.md`): at the beginning of a run, after the set a lab kept, one frame for each number that the robot itself said a tuning kept (note 28). Never `68` with another argument.
  **Flight 9's patterns are now** (`docs/firmware/history/FLIGHT-9.md`, `TestPattern.Flight9Day`): the lab in pairs, the lab's tuning of the winner, then with the winner the sprint without and with the weight, curves, circles, the slalom,
  the fast eight, spins in a tiny circle; each with its starting place, under the rules of every flight pattern. (F24: flight 9 is flown with 3.3.0 or later, and with the patterns named there.)
- **Open firmware 3.3.0, the robot always answers** (the owner's order F24, 2026-12-29; built in F24, on the robot since flight 9; `docs/firmware/history/F24-LOG.md`).
  His words: "The robot must never ignore a command because it is busy balancing. ... Loosen the rules. I approve lower restrictions until a limit is proven. A limit stays only if it is a proven physical maximum ... and it must change with
  speed and momentum. ... Kept as they are: Space stops it, a lost link holds then stops, a fallen robot's motors go off, the wheel-speed stops and the battery stop. If your evidence says the 15 deg tilt stop or a wheel-speed stop is too strict,
  do not change it: give me the number and the proof, and I decide." "Build it as the next firmware version, as a new set of its own, so that it can be compared with the algorithm of 3.2.0." "In flight 9's plan, put most of the time into speeds above
  0.3 m/s, curves, hard stops and leans beyond 4 deg, with small known pushes mixed in. Add a score: orders done right out of 100."
  **How F24 read them** (until the owner says otherwise). **No new frame.** The hold's **set 4** is the algorithm that always answers: `67 01 SS` takes 0 to 4 with 3.3.0. **`67 00 02` while a drive by distance is under way is one small push**
  (at most 700 PWM on the drive, 500 and 400 units/s² on the reaction wheels, 60 to 100 ms), only as a step of a flight pattern; the app sends it only while the robot says that it drives. A drive by distance may be ordered in the middle of
  another (`65`, the newest wins). **With 3.3.0 the app asks for a turn without a look at the reaction wheels.** The app's stops stay: 8° of lean, 14° with an arc or the lab, a reaction wheel above 120. The score only counts, no rule hangs on it.
  **After flight 9** (the owner, 2026-12-29: "make algo adjustments as required. less rules to stop us from tilting more"; decision 74): in every pattern made for 3.3.0 or later the app's stop for the lean is at 14°, not only with an arc or the lab; by hand and in older patterns 8°.
  The robot's own 15° stay ("The 15 degree stop stays as it is: that is my decision", the same day) until the owner says otherwise.
  **Flight 9's patterns are now** (`docs/firmware/history/FLIGHT-9.md`, `TestPattern.Flight9Day`): the lab in pairs, the same orders with set 2 and with set 4, to and fro at full speed, hard stops, the slalom, curves and the eight at speed; then the fast ones round after
  round until the battery no longer arms; each with its starting place and "come home", under the rules of every flight pattern. Flight 9 is flown with 3.3.0 or later; F23's nine stay in the list, the weight and the tuning are not in the day.
- **Open firmware 3.4.0, the set that rides, and flight 10's long runs** (the owner's order F25, 2026-12-29; built in F25, flown inside 3.5.0 on flight 10; `docs/firmware/history/F25-LOG.md`).
  His approvals, word for word: "The robot's own lean stop: 20 degrees front to back ONLY while it brakes (rolling one way, leaning the other); 15 degrees everywhere else and always sideways."
  "The app's lean stop no longer cuts in before the robot's own front to back while it brakes." "One run may last up to 12 minutes." "All other stops stay as they are."
  And: "The new behaviour is a set of its own, on after switch-on; sets 0 to 4 stay tick for tick, so that we can go back without writing." "After a fall or a stop the run goes on at the NEXT block: the owner only stands the robot up."
  **How F25 read them** (until the owner says otherwise). **No new frame.** The hold's **set 5** rides (it brakes hard, learns its own lean, ends an arc by where the heading will be, takes the asked radius at once) and is the set
  after switch-on; `67 01 SS` takes 0 to 5 with 3.4.0, and `67 01 04` goes back to 3.3.0's behaviour without a write. **SF-1** is 20° front to back only while the drive wheel rolls at 3 counts a tick or more one way and the body is tipped the
  other way, not in the first second after the motors came on; 15° otherwise and always sideways. **The app's lean stop**, in a pattern made for 3.4.0 with 3.4.0 or later read in the same connection: sideways 14° as before, front to back
  7° further out (21°), so that the robot's own stop comes first. **Twelve minutes** (720 s) are the limit of a flight pattern made of blocks only (`TestPattern.LongRunLimit`); by hand and in every other pattern the longest run stays 420 s.
  **A run in blocks goes on**: after a fall or a stop inside such a run the flight that runs itself arms again by itself, as between two runs (the checklist confirmed at the flight's first arming, every readiness check), and the run begins at
  its next block once the robot is stood up, with five seconds of standing first; Space, Esc, STOP and a spoken "stop" end the flight as ever.
  **Flight 10's patterns** (`docs/firmware/history/FLIGHT-10.md`, `TestPattern.Flight10Day`): run A at speed (hard stops, to and fro, the slalom, tight curves, the eight, circles, turns on the spot in between), run B old and new (sets 5, 4, 4, 5,
  the same orders and the same turning), run C the free ride, flown again until the battery no longer arms; each begun "back right, 40 centimetres from the wall, half a metre in front of the wall behind", every block said aloud and ended with "come home",
  under the rules of every flight pattern. Flight 10 is flown with 3.4.0 or later; flight 9's patterns stay in the list.
- **Open firmware 3.5.0, arcs under the law, and flight 10's run B** (the owner's order F26, 2026-12-30; built in F26, on the robot since flight 10; `docs/firmware/history/F26-LOG.md`).
  His words: "TURNING UNDER THE LAW: firmware 3.5.0, a new set 6." "Set 6 is on after switch-on only if it beats set 5; otherwise ship it as a choice and say so. Sets 1, 4 and 5 stay tick for
  tick. Sets 0, 2 and 3 may go ... No stop changes." "FLIGHT 10 becomes 3.5.0's: the same three long runs, but run B flies set 5 and set 6 in pairs (5, 6, 6, 5) on the slalom, tight curves and
  the eight. Every block within the landing for 9 in 10."
  **How F26 read them** (until the owner says otherwise). **No new frame.** The hold's **set 6** is set 5 with its arcs (a turn asked while a drive rolls at 0.2 m/s or more) steered by a plan
  and a law; `67 01 SS` takes 0 to 6 with 3.5.0, and the app sends `67 01 06` only after a 3.5.0 or later was read in the same connection. **Set 5 is still the set after switch-on**: simulated,
  set 6 beats it in the slalom and the curves and falls more often in the fast eight. Sets 0 to 5 are 3.4.0's tick for tick; none was removed. Every stop is as it was; the app's limits are 3.4.0's.
  **Flight 10's patterns are made for 3.5.0** (`docs/firmware/history/FLIGHT-10.md`, `TestPattern.Flight10Day`): runs A and C as in F25, under set 5; run B with set 5, 6, 6 and 5 the slalom, tight
  curves and the eight, each block said with its set; under the rules of every flight pattern and of a run in blocks. Flight 10 is flown with 3.5.0 or later.
- **Open firmware 3.6.0, room to catch itself, and flight 11** (the owner's order F27, 2026-12-30; built in F27, on the robot since flight 11; `docs/firmware/history/F27-LOG.md`).
  His approval, word for word: "the drive's command may go up to 7,000 of 7,200, ONLY to catch a fall, never for a planned speed. All stops keep their meaning and their times; the stop for a
  drive at its limit follows the new limit." "New behaviour is a new set 7; sets 1, 4, 5 and 6 stay tick for tick. Sets 0, 2 and 3 may go for room." And of the heading: "The app reports the
  yardstick at every start and may learn from it; nothing for me to do. After a hit it says so, stops the figure and does not drive on as if it knew its place."
  **How F27 read them** (until the owner says otherwise). **No new frame.** The hold's **set 7** is set 6 that plans its speed by the room its wheel needs to catch the body, keeps its direction
  (the gyro's bias from the rests and by temperature, one scale both ways, the heading through the hands), lets an arc wait for the law's speed and makes up an arc that was cut. **It is the set
  after switch-on**; `67 01 SS` takes 0 to 7 with 3.6.0, the app sends `67 01 07` only after a 3.6.0 or later was read in the same connection, and `67 01 05` goes back to flight 10's behaviour
  without a write. Sets 0 to 6 are 3.5.0's tick for tick; none was removed. **The drive's command** is bounded at 6,000 as ever and at up to 7,000 only while the body falls (set 7 only); **SF-5's
  clause** for a command at its limit counts the limit of that tick, its 100 ticks are as they were. Every other stop is as it was; the app's limits are 3.4.0's.
  **The yardstick**: at every start the app holds the robot's heading against the first start of the connection, writes it down, and from 3.6.0 on says it; it sends nothing for it.
  **A hit**: in a pattern made for 3.6.0, with 3.6.0 or later read in the same connection, once the robot says that it felt a wall the app says so and ends the figure with its stop, as after a
  fall; in a run in blocks the run goes on at its next block once the owner has stood the robot up at the start.
  **Flight 11's patterns** (`docs/firmware/history/FLIGHT-11.md`, `TestPattern.Flight11Day`): run A arcs and room (turns on the spot, the slalom, tight curves to both sides, to and fro, hard stops, the
  eight, a circle each way), run B set 7 and set 5 (the slalom under sets 7, 5, 5, 7, then turns and curves), run C the free ride, flown again until the battery no longer arms; each begun "back,
  in the middle, 65 centimetres from either side wall, half a metre in front of the wall behind", every block said aloud and ended with "come home", as many turns left as right, under the rules
  of every flight pattern and of a run in blocks. Flight 11 is flown with 3.6.0 or later; flight 10's patterns stay in the list.
- **Open firmware 3.7.0, lean, the limit run, and flight 12** (the owner's order F28, 2026-12-30; built in F28, on the robot since flight 12, 2026-12-31; `docs/firmware/history/F28-LOG.md`, `docs/firmware/history/FLIGHT-12-LOG.md`).
  His approvals, word for word, "for 3.7.0 and flights 12 and 13": "LIMIT RUNS only, told by one new frame, RAM only, over at the end of the run: the robot's lean stop at 30 degrees front to back
  and 25 sideways, the app's stop behind it, planned drive command up to 7,000. Falls are the purpose there. In all other runs the stops stay, but planned lean may go to 12 degrees sideways and 12
  front to back." "One new frame that tells the robot its true place and heading: RAM only, bounded, blended in smoothly." "The drive's PWM at 20 kHz, and a frame that switches 10 and 20 for a
  comparison by ear." "Space, wheel-speed and battery stops, 'a fallen robot's motors go off' and the lost link stay exactly as they are." "New behaviour is a new set 8. Sets 5 and 7 stay tick for
  tick; every other set may go, but keep the old law the guard needs."
  **How F28 read them** (until the owner says otherwise; decision 80). **The hold's sets are 0, 1, 5, 7 and 8 with 3.7.0**; set 8 leans and is the set after switch-on; the app sends `67 01 08` only
  after a 3.7.0 or later was read in the same connection, `67 01 07` is flight 11's behaviour again without a write, and to 3.7.0 it sends no set 2, 3, 4 or 6, no `67 00 01`, `03` or `04` and no `68`.
  **Three new frames**, behind the same experimental setting and after a version 3.7.0 or later was read in the same connection, RAM only:
  `79 78 69 KK VV` (**the limit run**: `01 VV` the planned lean front to back, 8 to 26°; `02 VV` the lean into an arc, 8 to 22°; `03 VV` a tip on the spot, 5 to 100 tenths of a degree; `00 00` its
  end) and `79 78 6B 00 0A` and `79 78 6B 00 14` (**the drive's PWM** at 10 and at 20 kHz): only as a step of a flight pattern made for 3.7.0, in a supervised run, with the stick released, while
  the robot stands between moves. `79 78 6A hi lo` (**the true place and heading**: the top two bits say which part, centimetres ahead, centimetres to the left or tenths of a degree, the rest the
  signed value, within 1,000 cm and 180.0°): only from the camera tool's reading (`camera/`, heard on the PC's own loopback only), in a supervised run of a pattern made for 3.7.0, while the robot stands with the
  stick released (no turn, order, drive by distance or way home under way), from a reading at most 0.3 s old and good; three frames, one fix every 3 s at most; the app listens for the tool only when it was started with `--camera`, and the firmware takes at most 20 cm and 15° from a fix
  and 40 cm and 45° from all fixes of a run. A `69 01`, `69 02` or `6B` that the robot does not confirm (notes 30, 32) is asked again, three times at most; a tip (`69 03`) never. Never `69`, `6A` or `6B` with another argument.
  **SF-21 waits in a catch** (F28's catch map; the owner, F9: SF-21 is not sacred): under set 8 the rule for a drive wheel without hold waits while the body falls off its plan (6.6 /s times the lean plus the rate, 40 °/s or more), for half a
  second of falling in all (a purse that two seconds without a fall fill again: the second attack); a robot lifted or held still is stopped as before; one swung to and fro in the hands later, by the wheel-speed stops or the lean stop (simulated: lifted, after 0.8 to 1.3 s in the middle and 5.4 at most, where set 7 needs 0.2 and 0.8; so Space before it is lifted), and the other sets have the rule as it was.
  **In a limit run** (from `69 01`, `02` or `03` to `69 00 00`, to "come home", to the link's hold, to a direction or to any stop, and at most 3 s longer, until the body is back within 10°) the robot's own lean stop is at 30° front to back and 25° sideways and the app's at 34° and 27°; in
  every other run the stops are as on flight 11 (the app's 14° and 21°). A stop of the robot in a rung counts as a fall does. Every other stop is as it was.
  **Flight 12's patterns** (`docs/firmware/history/FLIGHT-12.md`, `TestPattern.Flight12Day`): run A the best of set 8 (it begins with the same two legs at 20 and at 10 kHz), run B the limit run (six
  ladders: the hard stop, the slow stop, the long lean, the circle at speed, the tightest circle, the catch; a ladder ends once it broke off twice, the run after twelve break-offs), run C the free
  ride, leaning by 80 % of what run B held for sure (below a ladder's first rung that broke; front to back the lower of the hard stop's and the long lean's, 12° at most), flown again until the battery no longer arms; a full circle begins 83 cm ahead with a half turn on the spot the other way (it winds the reaction wheels; frames the app had); each begun at the rear centre, every block said aloud and ended with "come home", under the rules of every
  flight pattern and of a run in blocks. Flight 12 is flown with 3.7.0 or later; flight 11's patterns stay in the list.
- **SF-5 in a limit run, and rules as dials** (the owner's decision, 2026-12-31, F28; built into 3.7.0, [decision 82](../docs/development/decisions.md)). His words: "In LIMIT RUNS only, told and ended like the lean stop there: SF-5's limits go from above 70 counts a tick for 10 ticks to above 95 for 10, and from above 52 for 100 ticks to above 70 for 100. In simulation 55 of 70 break-offs of flight 12's run B were this stop: we would have measured our rule, not the robot. Everywhere else SF-5 stays as it is. Make the plan in a limit run use that room. Extend the ladders until the BODY breaks them, not the stop. Check again that rungs keep clear of the wall behind, and that a lifted robot in a limit run is still switched off."
  **How F28 read them** (until the owner says otherwise): in a limit run, exactly as long as the robot's lean stop is at 30° and 25° there (from `69 01`, `02` or `03` until at most 3 s after its end), the drive wheel's stop is above 95 counts a
  tick for 10 ticks and above 70 for 100; in every other run above 70 and above 52 as before. The stop for a drive at its limit, SF-21, the reaction wheels' stops and every other stop are as they were; no frame is new; the app's limits are as
  they were. Run B's hard stop has a rung of 20° (12 to 20), the slow stop ends at 23°, and both begin 125 cm ahead, so that a stop that fails stays in front of the start. A robot lifted, grabbed or carried in a limit run is still switched
  off (simulated: every one of 16 in each of 11 ways, after 0.4 to 2.2 s in the middle and 4.9 s at most). **For F29, not built** (his words): "RULES AS DIALS. List every number that can hold the robot back (stops, guard, plan reserves, wall
  rule, landing margins, app limits) ... Rank them by what they cost us. The first ten become dials: RAM only, bounded, changed in mid-run by a test pattern, back to normal at power-off. Fixed for good are only: Space stops it, a fallen robot
  switches off, the battery stop, a lost link ends in motors off, and that wheel-speed stops exist." The list is in `docs/firmware/history/F28-LOG.md`, section 18.
- **Open firmware 3.8.0, the fence, set 9, rules as dials, and flight 13** (the owner's order F29, 2026-12-31, "LEAN AND SPIN"; built in F29, not on the robot until flight 13 writes
  it, and on the robot since then; `docs/firmware/history/F29-LOG.md`, `docs/firmware/history/FLIGHT-13.md`, `docs/firmware/history/FLIGHT-13-LOG.md`, [decision 85](../docs/development/decisions.md)). His approvals, word for word: "LIMIT RUNS only, told and ended as in 3.7.0: the
  drive's command up to 7,200; the stop for a drive at its limit after 200 ticks instead of 100; the reaction wheels' stop at 150 at once and 135 for half a second, the app's behind it."
  "Everywhere: the command up to 7,000 while the plan leans, not only while the body falls." "RULES AS DIALS, the first ten: one frame, RAM only, bounded as in F28-LOG section 18, back to normal
  at power-off." "Fixed: Space stops it, a fallen robot switches off, the battery stop, a lost link ends in motors off, wheel-speed stops exist." "NO CAMERA: assume there is none." And of the
  sets: "Only forward: sets 5 and 7 may go, for room. Set 8 stays tick for tick as the way back. New behaviour is set 9." And of the fence: "A FENCE, FIRST, IN THE FIRMWARE. ... The landing is
  told once a flight; before the edge the robot brakes, stands and comes home; if it is outside it moves only inwards. ... It holds without the PC and in limit runs too. There is cardboard along
  both sides now: count 5 cm less on each."
  **How F29 read them** (until the owner says otherwise). **The hold's sets are 0, 1, 8 and 9 with 3.8.0**; set 9 is the set after switch-on; the app sends `67 01 09` only after a 3.8.0 or later
  was read in the same connection, `67 01 08` is flight 12's behaviour again without a write, and to 3.8.0 it sends no set 2 to 7 and **no `6A`** (the true place: there is no camera).
  **The one new frame is `79 78 6C DD VV`** (**a rule as a dial**): DD 0 to 11 one of twelve rules within its bounds, or 0 for "as built"; DD 12 to 15 **the landing's sides** in steps of 5 cm
  (ahead 20 to 200, behind, left and right 4 to 100, never 0); `FF FF` every rule as built. RAM only. Behind the same experimental setting and after a version 3.8.0 or later was read in the same
  connection, only as a step of a flight pattern made for 3.8.0, in a supervised run, with the stick released, while the robot stands between moves. Never `6C` with another argument.
  **The fence is the firmware's**: every block of flight 13 tells the landing (315 cm ahead, 45 behind, 60 to either side of the rear centre); the robot brakes before the edge, stands and comes
  home by itself, also with the link lost and in a limit run; the app says "The fence." and sends nothing for it. **In a limit run under set 9** the robot's stops for the reaction wheels are 150
  at once and 135 for 0.5 s and the app ends a run above 155 (above 120 everywhere else); the drive's command may be 7,200 there and its stop at the limit counts 200 ticks. Every other stop is
  as it was.
  **Flight 13's patterns** (`docs/firmware/history/FLIGHT-13.md`, `TestPattern.Flight13Day`): run A the drive and the lean (standing and a leg at 20, 10, 10 and 20 kHz; ten rungs of the largest lean
  from standing, 0.15, 0.25, 0.35 and 0.5 m/s), run B circles (a told lean of 8 to 14° each way, two circles as one, circles on end), run C the catch, spins on the spot under the three turning
  laws and dials moved in pairs, run D the free ride, flown again until the battery no longer arms; each begun at the rear centre, every block said aloud and ended with "come home", under the
  rules of every flight pattern and of a run in blocks. Flight 13 is flown with 3.8.0 or later; flight 12's patterns stay in the list. **Set the robot down straight**: the fence counts on 4°.
- **Open firmware 3.9.0, silk, set 10, the endless eight, and flight 14** (the owner's order F30, 2027-01-01, "SILK AND LONG RUNS"; built in F30, not on the robot until flight 14
  writes it; `docs/firmware/history/F30-LOG.md`, `docs/firmware/history/FLIGHT-14-F30.md`, [decision 87](../docs/development/decisions.md)). His words: "Set 9 stays tick for tick as the way back; set 8 may
  go. New behaviour is set 10. No stop changes." "ONE slot over both, if nothing we use needs the second." "If it stands calmly within 6 cm, it stays there and moves the mark, or
  creeps." "THE ENDLESS EIGHT ... circles in turn, along the landing, keep the purse balanced ... raise the lean by half a degree a lap until told to stop or the body says no."
  "FLIGHT 14, ONE START, AS LONG AS THE BATTERY LASTS. My words: 'any test that does not gain data is forbidden', 'i absolutely do not like the short tests'. Two or three runs of
  12 minutes. Every block states its question, what is measured and how many repeats make the answer sure; standing between blocks gathers data too. The endless eight with
  growing lean is the heart. The limit tests where it falls on purpose are a day of their own."
  **How F30 read them** (until the owner says otherwise). **The hold's sets are 0, 1, 8, 9 and 10 with 3.9.0**; set 10 is the set after switch-on; the app sends `67 01 0A` only after
  a 3.9.0 or later was read in the same connection, and `67 01 09` is flight 13's behaviour again without a write. **No other frame is new, and no stop is changed.**
  **The endless eight is told by frames the app had**: in a pattern made for 3.9.0, while a drive by distance rolls, three full circles asked in turn (`10` by +360°, -360°, +360°, or
  mirrored; the app's rule for an arc covers them); under set 10 the third means "on and on", and the firmware flies circle after circle through one crossing, raises its lean by
  half a degree a lap up to 12° (the robot's lean stop at 15° and the app's at 14° are as they were), and ends the figure and the drive by itself; "come home", a direction, a lost
  link and every stop end it. The app says "Lap N." for each lap the robot says (note 36) and sends nothing for it. The eight is not flown in a limit run.
  **One slot**: the bootloader has one slot of 220 KB; there is no second program to fall back to after a write (there never was one on the robot).
  **Flight 14's patterns as F30 planned them** (`docs/firmware/history/FLIGHT-14-F30.md`, `TestPattern.Flight14Day`; not flown, F32 made a new flight 14): run A the eight first (the calm, four eights, a tight circle each way, spins, drives to a mark
  under sets 10 and 9, the long leg), run B silk (the calm, two eights, drives to a mark under sets 10, 9, 9 and 10, a tight circle each way, the long leg), run C the ride, flown
  again until the battery no longer arms; one start a run, about ten minutes each, every block with the landing told and ended with "come home", none a limit run, under the rules
  of every flight pattern and of a run in blocks. Flight 14 is flown with 3.9.0 or later; flight 13's patterns stay in the list.
- **Open firmware 3.9.1, the robot maps its own safe zone, the ring, and a new flight 14** (the owner's order F32, 2027-01-01, "THE MAP AND THE RING", and his change to its
  part 1; built in F32, not on the robot until flight 14 writes it; `docs/firmware/history/F32-LOG.md`, `docs/firmware/FLIGHT-14.md`, [decision 90](../docs/development/decisions.md)).
  His approvals, word for word: "command 6A again (true place and heading, bounded, blended in, RAM only), now also from the arrow keys; the workspace told as a rectangle that may lie
  turned in the robot's own frame; one run up to 45 minutes. No stop changes." And: "3.9.0 is not flown alone: build the next firmware on it, and a NEW flight 14. New behaviour is set
  11; set 10 stays tick for tick." **His change to part 1**: "THE ROBOT MAPS ITS OWN SAFE ZONE; I do not teach it with the keyboard. ... Say it: 'I need 2.6 by 1.1 metres' (the real
  numbers). My landing is 3.65 by 1.30 m, cardboard on both sides, and never changes; I put the robot at the rear centre. What does not fit is made smaller or left out. ... THE SAFE ZONE
  RUN: it walks the edge of exactly that space by itself, slowly, 0.15 to 0.2 m/s: first a small rectangle, then the full one, and comes home. It says which side it is going to next. ...
  I only watch. One large key, or the word 'close', means TOO CLOSE: it stops, steps back inwards, pulls that side in by 10 cm, for good, and goes on. A touch does the same. Space stays
  the stop for everything. If I press nothing, the zone is confirmed. ... The zone is saved and used every day ... Later days need only the one walk at the start ... The correction at home
  stays ('Am I home and straight?', arrow keys only if it is not). Steering round the edge with the keyboard is only a fallback."
  **How F32 read them** (until the owner says otherwise). **The hold's sets are 0, 1, 8, 9, 10 and 11 with 3.9.1**; set 11 is the set after switch-on; the app sends `67 01 0B` only after
  a 3.9.1 or later was read in the same connection, and `67 01 0A` is 3.9.0's behaviour again without a write. **No stop is changed.**
  **Command `6A` again** (`79 78 6A hi lo`, as in 3.7.0: three frames, the top two bits the part; RAM only; the firmware takes at most 20 cm and 15° from a fix and 3 m and 3,600° from
  all fixes of a run; a fix that a bound cut leaves the fence's doubt as it was, and the app tells it again, three times at most): behind the same experimental setting, after a version 3.9.1 or later was read in the same connection, in a supervised run of a pattern made for 3.9.1, while the
  robot stands with the stick released. **From the owner's key the app sends only the three frames of zeros** (`6A 00 00`, `6A 40 00`, `6A 80 00`: "this is home, and I stand straight"),
  only at the question "Am I home and straight?" and only after his Enter; asked again up to three times until the robot confirms (note 31). Five seconds without a key tell the robot
  nothing. The camera's path (F28) is as it was and stays off. Never `6A` with a value beyond its bounds.
  **The safe zone** is a rectangle from the rear centre, never wider than the landing (315 cm ahead, 45 behind, 60 to either side), told to the fence by the dials it had (`6C 0C` to
  `0F`); no angle is told: his word at home turns the robot's own frame instead. **The safe zone run** (`PatternAction.Walk`) is made of frames the app had (turns by 90°, and by 15° or 5° before a leg whose line the robot's own heading is 7° or more off, drives by
  distance, "come home", dial 7 for its speed: 0.2 m/s, 0.16 at the far side): a small rectangle while the zone is not confirmed, then the full one, 25 cm inside the sides and 40 cm
  inside the far side, the far side last. The app says what the day needs ("I need 3.0 by 1.3 metres": 245 cm ahead, 45 behind, the landing's width). **While it walks the fence's two sides are told 60 cm wider; the far side never is.** **"Too close"**: Enter or Backspace while it walks, the
  word "close" (offline speech; it can only stop the walk and make the zone smaller), or a touch the robot felt: a drive of one quarter turn the other way at once, that side 10 cm in,
  saved at once (`safe-zone.json` in the settings folder, per robot). Twice on one leg: that pull is given back, it comes home and asks to be turned straight. **At the question** the left
  and right arrows ask for turns by 5° (`10 00 32`, `10 FF CE`) and the up and down arrows for a drive of one quarter turn (`65 00 01`, `65 FF FF`), once the key is released and nothing
  is under way; an up or down arrow together with a left or right one asks for a quarter turn (`10 03 84`, `10 FC 7C`: the way to step sideways); nothing else drives there. **Enter has these two meanings only while a flight pattern walks or asks**; otherwise it does nothing on a flight day, as before.
  **The ring** is told by frames the app had: in a pattern made for 3.9.1, while a drive by distance rolls, three full circles the same way (`10` by +360° three times, or by -360°); the
  radii 40, 35 and 25 cm joined the list (`67 02 28`, `23`, `19`). A ring below 30 cm is begun 104 cm ahead, facing home, after half a turn on the spot against its way (`10` by ∓180°: it winds the
  reaction wheels, as flights 12 and 13 began their circles). "Come home" asked while a ring goes round is sent as ever; the firmware leaves the ring where it next faces home and comes home then.
  The app says "Round N." for note 40 and sends nothing for it. **A knock** (note 39): the app says so, the robot comes
  home by its fence, and the question waits 30 s for his word; without it the run ends there and goes on at that block once he has stood the robot up.
  **One run may last up to 45 minutes** (2,700 s): only `TestPattern.Flight14Map`, a pattern in blocks with a safe zone made for 3.9.1; every other limit stays (420 s, 720 s).
  **Flight 14's pattern** (`docs/firmware/FLIGHT-14.md`, `TestPattern.Flight14Map`; F30's three runs stay in the list, not flown): one start; the safe zone run; the calm; the ring from
  40 cm down to 15 (45 does not fit a landing 1.30 m wide); drives to a mark; the ring told 0.6 m/s; the long leg; then the same questions again and the best of it. Every block names
  its question and ends at home with "Am I home and straight?"; a block is left out once its answer is sure or when it does not fit the zone; the run ends at a block's beginning once
  the calm battery is below 22.7 V; after a fall the block that broke is begun again. Under the rules of every flight pattern and of a run in blocks. Flight 14 is flown with 3.9.1 or later.
  **The crash session** is a plan of its own, not for that day: `docs/firmware/CRASH-SESSION.md`.
- **Test conductor** (owner's work order 2026-12-16; experimental setting, off by default): the app may lead hands-on tests by voice, offline
  Windows speech only. A spoken "stop" is an extra stop; voice can never arm or start. Checklist points may be confirmed by voice at the robot,
  one by one, logged; arming needs a deliberate key press. `TestConductor` never gets the `SafetyController`.
- **Automatic test pattern** (owner's approval 2026-12-21, given via the CoS): in a supervised run with a firmware 2.x the app may play its one fixed pattern
  (`TestPattern.BenchDay6`: stand, forward 1 s, back 1 s, turns by 90°, stand, stop) by itself **after one hand release**: movement frames with no key held, runs of up to 420 s.
  Off by default, switched on by hand, started only through the normal arming flow, three runs. **Space, Esc, B, STOP, a spoken "stop" and every stop of the app and the firmware end it
  at once**, and nothing more of it is sent. No frame, limit or way to arm is added; another pattern needs a new approval.
- **Data day pattern** (work order F5 via the CoS, 2026-12-23; **not approved for good**): a second fixed pattern (`TestPattern.DataDay`: stand, turns of 15, 45 and 90°,
  forward and back for 1 and 2 s, stand, stop; one hand release, up to 420 s, three runs), made only of frames the app has anyway, with the rules and stops of the pattern above. Off by default,
  and the app refuses it until the owner has typed its sentence with that day's date in the app; that holds until the app is closed or the day ends, and is never saved.
- **Arming by script** (owner, 2026-12-14): for each run, read the arm checklist to the owner item by item; the owner, at the
  robot, confirms every item (spoken or typed); only then may a script tick it, arm and start. Never a blanket yes, never when the
  owner is not at the robot. Log each confirmation with the run (time, item, the owner's words).
  Never run either against the real robot without the owner there, and only along
  `docs/devices/unicycle/first-start-plan.md`.
- **Never flash** (the one exception, the session of 2026-12-14, is over; the private write tool is locked). Apart from that, transmit only with `stm32bc uni send <COM port or address> stop|neutral|page`
  (owner approval 2026-12-12): key 2 `79 62 02 0A 0D`, the released joystick
  `79 64 FF FF 0A 0D` and key 8 `79 62 08 0A 0D` (next page of gains in the status line, saves
  nothing), fixed in `toolkit/src/stm32bc/uni_transmit.py` and
  `protocol/devices/unicycle.yaml`. Targets: the paired
  `JDY-31-SPP`'s **outgoing** Bluetooth COM port (classic SPP), or FFE1. One frame at a time, at
  least 200 ms apart, byte by byte over the COM port as the vendor's app does. `uni check`
  sends key 8 four times, once round the pages. Never any
  other key, and no parameter (`AA AF`) frame but those below and the app's calm settings above, never FFE2. **Key 9 saves the gains to EEPROM, key 3
  changes the driving mode** (read from the robot's own program): never send them. Adding a frame needs the owner's explicit approval.
- **Tuning** (owner's standing approval 2026-12-13, RAM only, no question per run): only `stm32bc uni tune
  <COM port or address> <gain> <value>`, along `docs/devices/unicycle/tuning-plan.md`. One parameter per run, at most
  20 % per step, within half to 1.5 times the factory value (fixed in `uni_transmit.py`), robot lying down, once, read
  back. Before each run tell the owner what changes and why; log before and after. For each newly written page prove once
  that a power cycle restores it. Stop and ask if something gets worse twice in a row or behaves oddly. If a frame is
  not taken: send nothing more, power off and unplug USB. The zeros cannot be set this way. Over BLE only after one
  read-back test lying down.
- **Automatic delay pushes** (owner's approval 2026-12-20): `python firmware/scripts/push_runner.py <outgoing Bluetooth port> <USB port> --record <file>`, only with the bench program
  `bench_push.bin` on the chip, the robot lying on cushions with all wheels free, hands off, the owner at the power switch. It may type only the lines fixed in `toolkit/src/stm32bc/bench_push.py`
  (`enable 0`, `pulse a|b 0|1 300 400`, the `go NN` that confirms a push, `stop`), only over Bluetooth, at most 40 pushes; USB is listened to only. Any other power, length, line or the drive wheel needs a new approval.
- **Command path proven** (U3, `uni check`): the firmware reads our frames over classic SPP and over
  BLE. The stop key works on a *running* robot (seen 2026-12-13), but it needs a healthy link and parser: the
  power switch stays the only dependable stop.
- Reading its program is allowed (owner approval 2026-12-12): only `stm32bc dump <CH340 port>
  --sequence auto`, only with the **power switch off** (check first: battery in the status line
  below 6 V), robot lying down. Read commands only, output to `PRIVATE/Vendor/firmware/` only. If Read Memory
  is refused: stop and report.
- **Otherwise nothing over USB**: the firmware's USART1 discards what it receives, so there is nothing
  to gain, and the same USB port type freezes the bike. `uni_transmit.py` refuses every port that is not
  an outgoing Bluetooth port.
- Listen with `stm32bc uni monitor <COM port or address>` (never writes), or
  `stm32bc uni-listen <port> --link usb|bt`.
- **The robot's firmware is the open 3.8.0** (written on flight 13, 2027-01-01; before it 3.7.0, flight 12, 3.6.0, flight 11, 3.5.0, flight 10, 3.3.0, flight 9, 3.1.1, flight 8, 3.0.0, flight 7, 2.9.4, flight 6, 2.9.2, flight 5, 2.9.0, flight 4, 2.6.1, flight 3, 2.4.0, flight 2, 2.3.0, flight 1, 2.1.1, bench day 8, 2.0.3, bench day 7, and 2.0.2, bench day 6). Which version comes next, with its checksum, is in the ledger, and each write still
  needs the owner's approval on the day: from F7 on the one typed sentence that approves the flight day and everything in its plan.
- **Long runs, not short ones** (the owner after flight 13, 2027-01-01): "i would like to tests to run as long as possible in a run ... lets try to collect data while the robot stands. i hate putting it down and starting the hole thing agian
  just for less than a minute, this is insane." Every flight plan has few starts and long runs; short ones only for tests that end in a fall on purpose (the tilt limit), best in a session of their own. He loves the tight circles: every plan has some.
- **Every run starts from the rear centre** (the owner after flight 11, 2026-12-30: "in the future, we will always start from the rear center. move will be made based on that starting point"): every flight plan and pattern is sized from there. And: "we need to lean, lean, and more leaning"; the motors' sound
  "sounds bad". The stops for the lean stay as they are until the owner names other numbers.
- **The owner's stop at the robot is Space on a wireless keyboard** (owner, 2026-12-23); there is no game controller. Plans and checklists say Space, never a controller's button.
- **Runs are made without the USB cable** (owner, 2026-12-21: the cable causes most of the twist). USB is plugged in only to write firmware; the plug is changed only with the switch off,
  and it is out before any start. What a run needs is recorded over Bluetooth. **The balance point is a fixed property of the robot**: the stored value is used, the app never forgets it, and
  no balance-point holds are made on bench days unless the robot is rebuilt. Its link-loss stop was seen on the robot on 2026-12-21 and 2026-12-23 (motors off 3.0 s after the last frame, reason 7; 1.0 s from 2.2.0 on); its frozen-sensor stop is untested: backups, never relied on. Starts follow the normal arming flow (supervised
  verification, checklist). Before it the private reworked firmware 1.0.0 ran there (2026-12-14 to 2026-12-20; it passed stage 4). The robot's stock program is in `PRIVATE/Vendor/firmware/` (chip 0x414, 256 KB, never publish; differs from the vendor source), and
  writing it back is proven; that needs a new approval. Trust `docs/devices/unicycle/protocol.md`.
- "Start balancing" (key 1 or the user button) only through the normal arming flow in supervised verification, never unattended.
- Reaction wheels: if anything moves unexpectedly, the owner lets it fall and switches off; never
  ask to catch or hold it. Default: on its back, switched off. Ask before each power step.
- The power switch is the only dependable stop (the link-loss stop of the open and the reworked firmware, after 3 s, from 2.2.0 on after 1 s, from 2.9.1 on after 63 s of holding its place, is a backup; the stock program has none).

## Known facts

- The bike is BLE (service FFF0, telemetry on FFF1, commands on FFF2 → USART2, 230400).
  Command format from the firmware (Phase 3): `f:<speed><tag>:<steer>`, see
  `docs/devices/bike/protocol.md`; acts in any posture, no timeout. Verified on the bike: +speed = forward,
  +steer = left; the rear motor needs speed 6.00 to turn (5.00 and below only hisses).
- USB serial (CH340N, USART1) is silent, and **any byte sent to it hangs the firmware**.
- Chip: marked F103C6T6, reports 0x410 / 64 KB. No auto-download: bootloader only via the
  `BOOT0 3.3` jumper + RST. Firmware dump in `PRIVATE/Vendor/firmware/` (never publish).
- USB powers the board even with the switch off.

## Other rules

- **Never use forks or subagents in this project** (owner, 2026-12-13): no Agent tool, no forked or background
  agents, no workflows. All work is done in the main thread, one step after the other.
- `PRIVATE/Vendor/` (including `PRIVATE/Vendor/firmware/`), `PRIVATE/tools/` and decompiled output are never
  committed or quoted at length. Never publish firmware bytes or vendor code.
- No Windows username, PC name or absolute paths in commits, reports or metadata.
- Git identity is repo-local: name `ED`, email the SimSI2027 account's GitHub no-reply address (already in
  `.git/config`; never `ED@users.noreply.github.com`, which GitHub credits to a stranger). `origin` is the public
  repository: never push unless the owner asks, and never push anything from `PRIVATE/`. Push only with `.\scripts\push.ps1`.
- **Commit subjects have at most 72 characters** (owner, 2026-12-22); the details go in the body, after an empty line. Never rewrite published history.
- Finished plans, logs and reviews go to `docs/firmware/history/` or `docs/development/history/`. Every relative link must work, also after a
  move: `python .github/scripts/check_links.py` (CI runs it).

## Commands

```powershell
.\.venv\Scripts\python.exe firmware\scripts\quick_suite.py    # what decides before a flight: at most 15 minutes
.\.venv\Scripts\python.exe -m pytest -q toolkit
.\.venv\Scripts\ruff.exe check toolkit
.\.venv\Scripts\python.exe -m pip install -e toolkit   # after a fresh venv
.\.venv\Scripts\stm32bc.exe --help
.\.venv\Scripts\stm32bc.exe monitor <address>            # read-only live view
.\.venv\Scripts\stm32bc.exe send <address> --family F --action A
.\.venv\Scripts\stm32bc.exe drive <address> [--floor]   # keyboard controller
.\.venv\Scripts\stm32bc.exe uni monitor COM6             # unicycle, read-only (or BLE address)
.\.venv\Scripts\stm32bc.exe uni record COM3             # unicycle: record the 200 Hz USB stream, listen only
.\.venv\Scripts\stm32bc.exe uni send COM6 stop           # unicycle: stop, neutral or page, once
.\.venv\Scripts\stm32bc.exe uni check COM6               # unicycle: does the firmware read us? (key 8, four times)
.\.venv\Scripts\stm32bc.exe uni tune COM6 pitch_d 40    # unicycle: one gain, one step of at most 20 % (RAM, lying down)
.\.venv\Scripts\stm32bc.exe uni drive <COM port> [--supervised] [--limit 3|10|30|60|120|420]   # unicycle keyboard fallback; supervised = owner present
.\.venv\Scripts\stm32bc.exe dump COM3 [--id-only]   # read-only ROM bootloader dump
```

Balance Control app (`app/`, .NET 10 SDK). Run tests with a time limit; an unbounded run
hung once.

```powershell
.\Start-BalanceControl.ps1 [-Demo]   # builds first if the exe is missing or older than the source
.\scripts\build.ps1 [-Test]          # tests with a time limit, then publish
cd app
dotnet test                                                       # C# tests (wrap in a timeout)
dotnet publish src/BalanceControl.App -p:PublishProfile=win-x64   # -> ..\.local\publish\BalanceControl.exe
..\.local\publish\BalanceControl.exe --demo                     # simulator only
..\.local\publish\BalanceControl.exe --screenshots ..\.local\screenshots   # every state, simulator only
```

## Where things are

- `docs/README.md`: index of the documentation
- `toolkit/`: the Python toolkit (`src/stm32bc`, `tests`, `pyproject.toml`)
- `PRIVATE/` (never in git): `Vendor/`, `tools/`, `captures/`, `reports/`, `private/`, `fw/`, `bench1/`
- `.local/` (not in git): build output only, can be deleted at any time
- `scripts/`: `build.ps1`, `push.ps1` (with the privacy scan), `Check-Microphone.ps1`
- `docs/development/LEDGER.md`: at most about 150 lines: state, next step, start prompts, approvals, limits, gaps (read first, overwrite at the end)
- `docs/firmware/README.md`: the open firmware's current documents; what is finished is in `docs/firmware/history/` (with the table of paths
  moved on 2026-12-22) and `docs/development/history/`
- `docs/development/development-log.md`: what was done in which session, and what it taught
- `docs/devices/bike/protocol.md`: app protocol and live evidence
- `docs/research/findings.md`: dated observation log (append, with evidence and confidence)
- `docs/devices/bike/hardware.md`: components, verified vs claimed
- `docs/development/roadmap.md`: next steps and open items
- `protocol/candidates.yaml`: the transmit whitelist
- `protocol/test-vectors.json`: frames, telemetry and limits shared by the Python and C# tests
- `app/`: Balance Control app (Core = safety and protocol, Ble, Simulator, App, tests)
- `docs/guides/recordings.md`: every session is recorded (`Core/Recording/`), sanitised export, replay; format in `protocol/recording-format.md`
- `docs/guides/test-conductor.md`: hands-on tests by voice; scripts in `app/src/BalanceControl.Core/Conductor/Scripts/`
- `docs/development/decisions.md`: app design decisions; `docs/devices/bike/live-test-plan.md`: steps to take the app
  to the bike (step 6 = what is still owed on the bike);
  `docs/development/history/audit-2026-12.md`: safety audit
- `docs/screenshots/`: a small selection; add to it only on purpose
- `PRIVATE/private/`: full history before the public release, old session summaries, internal notes
