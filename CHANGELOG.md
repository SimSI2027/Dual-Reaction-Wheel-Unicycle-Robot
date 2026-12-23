# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project uses [Semantic Versioning](https://semver.org/).

**0.5.0 is the first public release.** The versions before it were internal steps.

## [Unreleased]

### Added

- **The wheel drawing, made again**: in the Wheels panel the robot is now drawn to scale from its left side (the belt's), and each reaction wheel once more as seen along its axle from its motor. Every wheel turns the way and as fast as the
  real one (a fast wheel blurs), the arrow at a motor is its push (the firmware's command where the fast data gives it), the belt, both pulleys and the floor run with the drive wheel, and the body leans front to back, 4 times
  larger, which the drawing says. With the fast data a standing robot's small corrections show; without data nothing moves. Bands, peaks and numbers are as before. Measured in the simulator through a whole test pattern:
  144 pictures a second on a 144 Hz display, 0.3 ms a picture, and no command, stop or telemetry later for it ([decision 54](docs/development/decisions.md)).
- **The end beep**: before every planned end of a run (its time limit, the end of the test pattern) the PC beeps at 3, 2 and 1 s, then plays one long, higher tone at the end itself; when anything else stops a run (lean, a wheel too fast,
  the link, the battery, the firmware, B, Space, Esc) it plays a short low double buzz at once, and a run stopped early gets no countdown. Made to be heard a few metres from the PC and to be told from the start cue and the runaway warning.
  It follows the sound setting; "Play end beeps" in Settings plays all of it. It only tells: no run ends sooner or later for it. It counts on a thread of its own, so a busy PC does not lose a beep.
  Tried in the simulator ([decision 53](docs/development/decisions.md)).
- **Runs without the USB cable keep their data** (simulated and on an emulated chip; not on a robot yet): an open firmware from 2.0.4 on can send its angles, its **heading**, all three wheels and the motor commands over Bluetooth
  50 times a second, in frames of 13 bytes between the status lines ([protocol](docs/firmware-spec/02-protocol.md#fast-data-bluetooth)). Behind the experimental switch "Fast data without the cable", off by default, the app asks for it
  while armed, shows the heading on the Dashboard and the Telemetry page, records every frame and exports such a run at 50 rows a second. If frames go missing it asks for 25 a second, then for none. No new frame is sent, and the
  stop rules read the status line as before ([recording format](protocol/recording-format.md)).
- **Open firmware 2.0.4** (built and checked in simulation and on an emulated chip; not on a robot): 2.0.3's control law, unchanged, with the fast data. On 20 simulated runs of the test pattern its motor commands are
  2.0.3's in every control step ([bench day 8](docs/firmware/BENCH-DAY-8.md)).
- **The twist about the vertical, cable and robot apart** ([result](docs/research/data-pack/results/twist.md)): the steady twist and the wandering one in the model were the USB cable's. A simulated bench robot without a cable has
  neither; with one it gets the cable's slow twist. Judged on the two runs no number came from, the model's error fell to 0.71 of what it was.

- **Replay on the Robot page**: any recording, also the 200 Hz ones and exported runs, with the lean, all three wheels at their real speed and the charts beside it, in step. The 120 s run of 20 December 2026 is built in ([recordings](docs/guides/recordings.md#play)).
- **A demo page**: <https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>. Drive the robot in the browser, its own firmware on the fitted model, and watch three real runs ([web/](web/README.md)).
- **The robot as it is, solid, on the Robot page**: two upright plates with cut corners, the belt-driven wheel between them, two clear reaction wheels on three arms each that lean together like a roof through the plates (wheel A in front), the board on top. Its shape and proportions follow photographs of the robot (looked at, nothing traced or copied); the reaction wheels are about 95 mm across, not the 157 mm of the first model. Its wheels turn at their real speed; what is too fast to see is smeared, as a camera would, strongest where the wheel is now, so the way it turns shows.
  New renders and a turntable from the same model ([model/](model/README.md)). A sideways lean is now drawn to the side it goes to. A contrast theme keeps the drawing in lines.
- **The open firmware 2.x, for a start out of one person's hands** (simulated, not on a robot): its start check takes a robot that is held by hand (up to 1.5° of movement in half a second); a start that is held too long ends in the hands (reason 11: a reaction wheel at 60 in the first 2 s); the app's sentences for reasons 21 and 11 say so. The sensor's delay is computed and proven in simulation instead of measured by pushes. `Check-Microphone.ps1`: the PC finds out by itself whether the microphone hears anything, and keeps nothing ([log](docs/firmware/F2-LOG.md), [bench day 4](docs/firmware/BENCH-DAY-4.md)).
- **The robot on the Drive page**: the Robot page's picture, small, with all three axes and their pushes under it, so that a run can be watched where it is driven. Beside it the run's time fills up to the moment the app stops it.
  STOP is first in the side column, the arm state under it. Tried in the simulator, not on a robot ([screens](docs/design/SCREENS.md#drive)).
- **The robot's pictures have the measured drive wheel**, 66 mm across; it was drawn half as large again. The other sizes are still assumed.
- **Words**: the pages say *reading* and *command* where some said packet and frame, and *confirmed* where one said acknowledged.
- **Charts take the colour of their axis**: the lean and the reaction wheels blue, the drive wheel violet, as everywhere else; wheel B is dashed. The bike keeps its colours.
- **See the robot from behind**: a switch in Settings. And a robot that lies towards you is no longer drawn over the words under its picture.
- **After a stop**, the last run's card shows the robot as it was when it stopped, with both leans. Tried in the simulator.
- **Test conductor**: a dot for each step, instructions of at most twelve words, the robot's picture, what was heard and what it did, a bar for the ten-second holds, and a summary at the end. Tried in the simulator.
- **Countdown start**: a bar under the word runs down to "Go!", and after it the robot's picture and the run's time are on the same view. The count itself is unchanged. Tried in the simulator.
- **Settings, Experimental** stands apart, and each switch says what it turns on, what was tried and where, and what stays as it is. About has the mark, the tagline and the robot's picture.
- **A first screen** in place of a dashboard of dashes: the mark, what the app is for, the robot used last with one button, Find robots and the demo. Connecting shows its steps as they happen, and which one failed. "Nothing found" names the
  three usual causes. The last robot is kept by name and type, never by address. Tried in the simulator.
- **Recordings say what happened**: each row gives the length of its run and what ended it. The recording being played is drawn over its time, whole or one run at a time, with a handle to drag; it can be held; "On the Robot page" plays it there
  from just before the longest run. Two runs can be put side by side, counted from their starts. The export says what it leaves out before it writes. Tried in the simulator and on the two public sessions.
- **A Firmware page** for every robot that says which program it runs: its name, whether it is on trial, and its own safety rules as sentences with their numbers. What a firmware does not report (slots, checksum) is said, not
  guessed. The app cannot install, save or update a firmware. The drive belt values stay behind the experimental setting. Tried in the simulator.
- **Bench day, an experimental setting, off by default**, for somebody alone with the unicycle: the app also ends a run at a reaction wheel above 40 later than 2 s after the start, at any reaction wheel at 60, and at a lean
  over 5°. It shows the reason and says it aloud, and listens for the word "stop" while armed. It can only stop sooner, never later; every other rule and every stop key stays. Tested in the simulator, not on a robot
  ([decisions](docs/development/decisions.md) 48).
- **What bench day 2 needs** (tested in the simulator, with fakes; not on a robot):
  - **"On trial" and "confirmed", equally plain.** A banner on the Dashboard and the Open firmware page while an open firmware 2.x is on trial, one line once it has confirmed itself. The app asks again by itself every 45 s
    (page 5 and back, lying still, disarmed), and sends no start while it is on trial.
  - **Level, seen.** The countdown and the start guide show both leans as bars against the balance point you measured. The count runs only within 0.5° sideways and 1° front to back, and says which way to go. The
    start window itself is unchanged.
  - **A sound check** before the first countdown of a session: the app says a word until you answer at the robot. With a microphone it measures the time from the word to its sound; the recording keeps it (line `sound`).
  - **Who stopped the last run, and why**: on the Drive page until the next arming, with the number and its limit, the run's length, and the firmware's own reason once it was read.
  - **The firmware's own timing** (longest control step, last soft start) on the Open firmware page, from the last recording over USB; "not reported" without one.
- **A Robot page**: the unicycle drawn in three dimensions, leaning as the readings say, with the dot under its weight on the floor, the two directions it can fall in, and one arrow for what the motors of each axis
  do (the drive wheel front to back, reaction wheels A − B sideways, A + B turning). Beside it each axis in numbers. Leans up to 10° are drawn 4 times larger, and the page says so; the motors' push is worked out from the
  status lines. The page only shows and cannot send. A live run still has to be watched on the Drive page, because leaving it stops the run. The robot's sizes in the picture are assumed, not measured yet
  ([screens](docs/design/SCREENS.md#robot)).
- **Three axis colours** (sideways blue, front to back violet, turning teal) in all three themes, and **live numbers in Bahnschrift**, whose figures are made to be read at a glance
  ([brand](docs/design/BRAND.md), [design system](docs/design/DESIGN-SYSTEM.md)).
- **The robot's model**: a Blender script that builds the robot from one file of sizes, with renders and a turntable ([model/](model/README.md)). Every size is assumed until bench day 2 measures the first two.

- **Countdown start for the unicycle, as an experimental setting, off by default.** With *Start by itself* on, the app waits for Enter or a
  click, says which way to lean, counts three, two, one, go, and starts the robot at "go", with the last cue in very large text. Leaving the
  balance window starts the count again; Space, Esc, STOP and the word "stop" end it; no word can begin it. The balance window is
  unchanged. Tested in the simulator, not on a robot yet ([guide](docs/guides/countdown-start.md), [decisions](docs/development/decisions.md) 46).

### Changed

- **Controls are black on white, or white on black**, no longer in the Windows accent colour: colour in the app now always means an axis or a state. High contrast themes are unchanged.
- **A new icon**: the robot's own outline ([brand](docs/design/BRAND.md#the-mark)).
- The wheel limit is said the same way everywhere and comes from one place: "the app stops above 60", "above 100 while turning". The limit itself is unchanged.
- Reasons 20 and 21 of firmware 2.x have their own words: its start window is not that of 1.x.
- **The balance point is kept**: the holds made for a start no longer lapse after 12 hours. It belongs to the robot, not to the day; hold it again only after the robot was rebuilt.
- **The drive wheel looks like a small bicycle wheel**: a narrow tyre, round in section, with a light tread, on a grey rim with a disc and a hub; still 66 mm across. In the renders, `robot.glb`, the app and the demo page
  ([model/](model/README.md)).
- **A reaction wheel's direction is said as it is**: "anticlockwise seen from its motor" for a positive reading (it said "clockwise", which was the old drawing's way, not the robot's); the drive wheel says "forward" and "back".
- The simulated unicycle's fast data is more like the real one's: a standing robot's wheels make small corrections, and the motor commands have the real sizes and signs.

### Fixed

- **The robot is the right way round in every picture**: its control board is at the back and its belt on the left. It was drawn with the board in front, which had been a guess. The wheels did not change places: A is in front, B behind.
- **Changing the theme while the app runs** left the window's background in the old theme (a dark theme on a light ground), left the whole window in the old theme when Windows itself changed, and left a primary button dark on
  dark. All three are mended ([decision 55](docs/development/decisions.md)).
- The simulated unicycle could hand two frames of fast data on in the wrong order on a busy PC; the app then counted 31 frames as lost and asked for 25 a second.
- **The test pattern counts a turn only if the robot made it.** A turn that the app's own gate held back (a reaction wheel too fast in that moment) is asked again within its step; a turn the robot refused ends the run, and that
  run does not count. Before, the pattern went on to the next step and counted as whole (bench day 7, run 2).
- Firmware 2.x keeps its last reason through later runs. The app said "the robot stopped by itself" after a run you had stopped, if it showed an older reason. It now says that the reason may be the old one.
- The note of a stop that is still owed is written again (for up to half a second) when another program, such as a virus scanner, holds its file.
  Before, one failed write left the old state on the disk.
- Tests of that file and of the log no longer fail on a busy PC: closing may wait a minute for the disk there; the app itself still waits 2 seconds.
- The recorder no longer stumbles over the fourth settings page of firmware 1.x.

## [0.6.2] - 2026-12-16

The project's new name, recordings of every session, and two experimental settings: a test conductor that leads by voice, and support for the open
firmware 2.x. Tested in the simulator, with fakes and against earlier recordings. **Nothing new in it has run on a robot yet.**

### Added

- **Support for the project's open firmware 2.x, as an experimental setting, off by default.** With it on, and only for a robot that shows a 2.x
  version: all its warnings, its two drive belt settings (slack and largest change; until switch-off) and turns by 15, 45 or 90 degrees on the
  spot. The firmware has not run on a robot yet; this was tested with a simulated one ([decisions](docs/development/decisions.md) 43).
- **Test conductor, as an experimental setting, off by default**: leads through hands-on tests by voice, one short instruction at a time, with a
  large-text view for reading from the robot. It understands ready, done, repeat, skip, back, angle, wheels, status and stop, offline, with
  Windows' own speech engine. A spoken "stop" is an extra emergency stop. Nothing said can arm the robot or start a motor: checklist
  points can be confirmed by voice, arming needs the key. 13 scripts: bench tests and the standing tests U1 to U8
  ([guide](docs/guides/test-conductor.md), [decisions](docs/development/decisions.md) 44).
- **Every session with a robot is recorded by itself**, on this PC only: all telemetry as it arrived, every command and its result, safety events, test
  steps, words heard, firmware version and settings. A new page, Recordings, lists them, plays one in the simulator and writes a
  **sanitised export** in the form of the test-data pack: no clock times, names, addresses, device ids or paths. A switch turns it off
  ([guide](docs/guides/recordings.md), [format](protocol/recording-format.md), [decisions](docs/development/decisions.md) 45).
- **Toolkit: `stm32bc uni record <port>`** records the unicycle's 200 steps a second over USB, listen only; the app's export joins them.
- The simulator can run the open firmware 2.0.0 on its unicycle.
- The log says when a Space or Esc stop came right after the window was brought to the front. The stray emergency stop of 2026-12-14 is explained:
  a script had pulled the app to the front while the operator pressed Space in another window.

### Fixed

- **The automatic calibration** asks only once the reaction wheels stopped drifting (from 8 s into the run) and keeps any result the robot
  takes. Before, it asked after 1.5 s, which the robot refused, and it measured the result against a fixed target that was wrong.
- A page now opens at its top, not where the last page was scrolled to.
- **A held direction no longer stutters** on a firmware that lets it go after 0.6 s: it is repeated every 0.4 s.

### Changed

- **New name: Dual-Reaction-Wheel Unicycle Robot.** The repository, the documentation and the app's About page carry it; old links lead
  to the new address. The unicycle comes first now, the bicycle is the second supported robot. The app is still called Balance Control,
  and `BalanceControl.exe` keeps its name.
- The two big wheels of the unicycle are called **reaction wheel A and B** everywhere, not flywheels.
- The project says plainly that it is a preview: versions stay 0.x, and 1.0.0 is reserved for the showcase.

## [0.6.1] - 2026-12-14

Three fixes from the first standing runs of the reworked unicycle firmware, and its balance zero calibrated by the app. Tested in the
simulator and with fakes; the unicycle runs follow in the same session (see the [findings](docs/devices/unicycle/findings.md)).

### Changed

- **A unicycle turn ends when a flywheel has gained 30 since the turn began**, not when it reads 30. The flywheels often stood near 30
  against each other before a turn, and the app let go of it at once. The 0.6 s limit per turn and the flywheel limit of 100 while
  turning stay as they were. A turn that changes direction is measured afresh. The reworked firmware 1.0.0 keeps its own rule (it ends a
  turn at 30 absolute); with its zero calibrated the flywheels stand near 0, so that rule rarely matters
  ([decisions](docs/development/decisions.md) 42).
- **The app calibrates the reworked firmware's balance zero by itself**, once per connection, in the first supervised run, when the
  zeros the robot holds are more than 0.3° from where the owner measured it to balance (3.5° sideways, 1.0° front to back). It waits
  until the robot has balanced and its flywheels stayed calm for 1.5 s with the stick released, through the same checks as the button.
  A result more than 0.3° from that point is undone with "factory zeros" once it lies still; arming waits for that. RAM only, as before:
  the robot forgets it at switch-off, so the app does it again after each switch-on (owner's decision, 2026-12-14).

### Fixed

- **No false "refused the start"** while the robot balances: a start right on the balance point moved the flywheels so little in its
  first 1.2 s that the Bluetooth status lines showed at most 2, and the app stopped a robot that was balancing. A start now counts as
  refused only when every wheel reads exactly 0 for 2.5 s; with its motors off the firmware's wheels read 0 even when held and jolted.
- A robot that never saved settings is no longer called "saved block unreadable": the flag now reads "no saved settings (none saved
  yet, or unreadable)".

### Documentation

- The unicycle runs the private reworked firmware 1.0.0 since 2026-12-14 and it stays (owner, 2026-12-14). It balances for 30 s; on the
  robot its stop key, a damaged frame, a cut link (it stopped 3.0 s after the last frame) and its own flywheel-speed stop work. The stop on
  a frozen sensor is untested. The safety rules forbid flashing again; starts follow the normal arming flow. A script may tick the arm
  checklist, arm and start only after the owner, at the robot, confirmed every item for that run.

## [0.6.0] - 2026-12-14

A wheel display for the unicycle, steadier input, and support for a reworked unicycle firmware. Tested in the simulator and with fakes,
**not on either robot**. The reworked firmware is a private project and has **not been written to any robot**; to the stock firmware
the app sends exactly the frames 0.5.2 sent. The power switch is still the only sure stop.

### Added

- **Wheel display** for robots with flywheels, on the Drive page and the Dashboard: a drawing of the robot seen from the side, whose
  three wheels turn with their readings. Each wheel has a dial with a warning band and a stop band, a peak that is held until it is
  reset, and a trend of the last ten seconds on the same scale. Nothing turns when Windows animation effects are off; every band is also
  said in words, the drawing has a description for screen readers, and one sentence is announced when a wheel changes its band.
- **The Drive page says what happens to the input**: why a pressed direction moves nothing, how long ago the robot last accepted a
  frame, and the run time left as a bar.
- **A Firmware card**: what the robot's program said about itself in this connection: stock or reworked with its version, whether it
  stops by itself when the link is lost, the balance zeros in use, and its last report. Before it is read, the card promises nothing.
- **Support for a reworked unicycle firmware.** It is recognised by the version on its fourth settings page, in every connection anew
  and never assumed. The app then uses its balance zeros, tells in words why it refused a start or stopped by itself, shows its own
  wheel limits, and offers two commands that change only the robot's memory until switch-off: calibrate the balance zero (in a
  supervised run) and factory zeros (lying still). They cannot reach the stock firmware. Saving to the robot stays impossible.
  [Protocol](docs/devices/unicycle/protocol.md), [decisions](docs/development/decisions.md) 39.

### Changed

- **Input is shaped before it reaches the safety controller**, for both robots: a release counts at once, a press after 40 ms, the
  opposite direction after 150 ms and by way of "released". A diagonal no longer starts with one frame of the straight direction, and a
  stick held at its threshold no longer flips between two frames. A tap shorter than 40 ms moves nothing. The stop keys do not pass
  through it ([decisions](docs/development/decisions.md) 41).
- After each run on a reworked firmware the app turns the four settings pages once more to read why the run ended; arming waits about
  five seconds for that. Nothing is written.
## [0.5.2] - 2026-12-13

Safety and comfort, tested in the simulator and with fakes, **not yet on either robot**. The power switch is still the only sure stop.

### Added

- **The app remembers an unconfirmed stop across a crash or a power cut.** The next start warns in red and sends stop to that robot first.
- **One controlling program per robot.** The app runs once; a second start shows the first window. The app and `stm32bc` refuse a robot
  that the other one is controlling on the same PC.
- The app disarms after 5 minutes without input.
- The app follows the Windows text size.
- Pressing a direction while disarmed says why nothing moves.
- GitHub records which workflow run built the release files (`gh attestation verify`).
- [Starting the robots](docs/guides/starting-the-robots.md), and a list of all toolkit commands in [toolkit/README.md](toolkit/README.md).

### Fixed

- A link that died while it was being set up stayed "Connected". Now the app notices and reconnects.
- "Reconnecting" stayed up after cancelling or giving up, and blocked a new scan. Messages about the unicycle no longer say "bike".
- `stm32bc send` and `stm32bc drive` could send two frames less than 50 ms apart (36 ms at worst; the bike needs 20).
- `stm32bc uni --help` crashed.
- `monitor`, `drive` and `uni monitor` answer with one sentence when the robot is not there, and every command works in any folder.
- After one failed write, for example on a full disk, the log stayed silent until the next start. Exporting to a forbidden folder no
  longer fails without a word. Run files older than 90 days are removed.
- The unicycle's calm settings message says that the turn-rate I holds only until the first spin: the robot then changes it by itself
  ([findings](docs/devices/unicycle/findings.md)).
- "Open notices" works when only `BalanceControl.exe` was downloaded.
- The battery bar is readable in high contrast.
- Documents that contradicted the code: today's safety rules now come first, and the unicycle's protocol says for every table whether it
  describes the robot or the vendor's source.

### Changed

- Repository layout: the app is in `app/`, the Python toolkit in `toolkit/` (install with `pip install -e toolkit`), the
  documents are grouped under `docs/`.
- Local files go to `.local/`: build output (the built app is `.local/publish/BalanceControl.exe`), and the toolkit's captures,
  reports and firmware dumps.
- README and release notes start with a download link that always gives the newest `BalanceControl.exe`, and four steps to run it.

## [0.5.1] - 2026-12-13

Safety fixes, tested in the simulator and with fakes, **not yet on either robot**. The power switch is still the only sure stop.

### Changed

- **Space and Esc are the emergency stop at all times while a robot is connected**, armed or not, on every page and in dialogs.
  Before, they worked only while armed. Space therefore no longer presses the focused button while connected: use Enter, which now
  also ticks boxes. Esc still closes a dialog, after it has stopped.
- `stm32bc uni drive`: Space and Esc stop the robot at any time, also without `--supervised`.

### Fixed

- **The app could say that the unicycle "was stopped" while it was still balancing**: started with its own button, no direction pressed,
  then a lost link. Now a stop is owed for every run, the warning is red, and stop is the first thing sent after the reconnect. The
  same when the robot was balancing while the app was disarmed. "Stopped" appears only after an acknowledged stop.
- Pressing stop again and again no longer hides "Stop not confirmed".
- After a stop, wheels that only pass through zero no longer count as standing still.
- **`stm32bc uni drive` said that letting go stops the unicycle. It keeps balancing**; Space or Esc stops it. It also claimed that start
  and stop were never tested.
- `uni drive` now has the app's checks: it refuses to start without the calm settings or before the angles stood still, ends a
  run on garbled telemetry, treats a start with the robot's own button as a run, and keeps trying when a stop is not accepted.
- `stm32bc --help` names every command that transmits.
- A unicycle safety test could fail on a slow machine: its fake clock ran past the limit before the stop's confirmation came
  through. The app itself is unchanged. This stopped the 0.5.0 release workflow.
- Release workflow: `SHA256SUMS.txt` has Unix line endings, so `sha256sum -c` can read it.

### Added

- Release workflow: a dry run by hand (Actions > Release > Run workflow) that tests, builds and packs without publishing. It also
  runs the Python tests now.
- Demo mode: "Press its start button" for the simulated unicycle.

## [0.5.0] - 2026-12-13

First public release.

- **Balance Control**, a Windows app to watch and drive a self-balancing robot over Bluetooth: start guide, balance health,
  telemetry charts, event log, and a demo mode that needs no hardware.
- **`stm32bc`**, the Python toolkit that the protocols were found with.
- **Self-balancing bicycle: verified** on the real bike (last run on it with 0.3.0).
- **Flywheel unicycle: experimental.** It works with balance settings that the app puts into its RAM after each switch-on.

**Read the warning in the README first.** The wheels are fast and bare, the firmware of both robots has no timeout, and the
power switch is the only sure stop.

The exe is not signed, so Windows may ask before the first start. The list below is against the internal version 0.4.0.

### Fixed

- Settings: the key names were black on dark in dark mode.
- A second copy of the app (for example the demo) no longer leaves the first or second one without a log file.
- Unicycle: after a fast run, switching it off and on was not always recognised, and arming stayed blocked.
- Unicycle: no more "Battery low (0.0 V)" at every switch-on, and no repeated runaway warning while a flywheel hovers around the limit.
- The app could not connect to the real unicycle ("Could not connect", 0x80070016): its Bluetooth module does not answer
  when asked for a single service. The app now lists all services and picks the right one. Not yet retried on the bike.

### Added

- Unicycle: **calm settings by themselves**. After each switch-on, with the robot lying still, the app puts in the balance settings that
  ran best, reads every page back and says so on the Drive page. RAM only; values set by hand for a test are left alone. If the robot
  does not take them, nothing more is sent and arming is blocked.
- Unicycle: arming waits until the angles stand still. After switching on they are up to 17° off and creep to the right value; a start on
  them would be a tilted start.
- Unicycle: **start by itself**. A switch, off in each session: once the robot was lying down after arming and is then held within 2°
  of both zeros and still for 1 s, the app sends the start. Once per arming, within 2 minutes.
- `stm32bc uni tune <address> <gain> <value>`: changes one of 13 balance gains in RAM, at most 20 % per step and within half to 1.5 times
  the factory value, over the COM port or BLE, with a read-back. Replaces the two fixed damping values.
- Unicycle: every run is saved as a CSV file, with a line in the event log that says how well it balanced. The file also has the 5 seconds
  before the start and the distance from both zeros; the line says whether the drive wheel travelled.
- The unicycle can be started with its own button while the app is armed. The app treats it as a run, with the same time limit,
  stops and directions. Enter needs both angles within 1° for a second, which is hard to do by hand.
- The balance-point holds are kept for 12 hours, so restarting the app does not cost another round.
- The .NET runtime's own notice file is copied next to the exe.
- GitHub Actions: build and tests on every push, and a release build of the exe on a version tag.
- Code of conduct, issue and pull request templates, development log.

### Changed

- One version number for the app and `stm32bc`.
- Unicycle: the app lets go of a turn by itself once a flywheel reaches 30 in the turn's direction or after 0.6 s, and waits until the keys are released.
  A spin held 1.8 s ran the flywheels up to 112 on the robot (2026-12-13). Same in `stm32bc uni drive`.
- Unicycle: a start needs 1.5 s instead of 1 s within 1° of the zeros, and the angles may change by at most 0.6° from one status line to the
  next, so it cannot start while it tips through the zeros.
- Unicycle: "joystick released" is sent right after the start and then every 200 ms while no direction is held, in the app and in `uni drive`.
- Unicycle: letting go of a direction goes out faster. A held direction is repeated less often, so its release no longer waits for a repeat.
- Unicycle: it says so when the robot runs while the app is not armed.
- **Unicycle: letting go of a direction keeps it balancing** instead of stopping it, in the app and in `uni drive`. Several moves fit in
  one run. Space, the time limit, a fast flywheel, a lean and lost focus still stop it.
- Switching between demo mode and Bluetooth clears the balance-point holds, so simulated holds can no longer count for the real robot.
- The balance-point check averages 10 seconds per hold instead of 1, refuses a creeping angle and counts one hold only once.
  Its limits are the same: three holds within 1° of each other, no start beyond 2°.

## [0.4.0] - 2026-12-13

The unicycle part was built and tested against the simulator only; its start and joystick had not run on the
real robot yet (`docs/devices/unicycle/first-start-plan.md`).

### Added

- **The flywheel unicycle as a device** in Balance Control: connection over BLE, both angles, two flywheels, drive wheel,
  6-cell battery, health rules, a start guide, and start, stop and joystick from the screen, the keyboard or a controller.
- **Supervised verification**: the unicycle's start and joystick frames can be sent only after a confirmation in each
  session. Stop and released are always allowed. A run ends by itself after 3, 10 or 30 s.
- **Balance-point check**: three measurements against the stored zeros; no start when they are more than 2° off.
- **A simulated unicycle** with the limits of the robot's own program, its faults on the Simulator page.
- `stm32bc uni drive`: keyboard fallback for the app, start and joystick only with `--supervised`.
- Telemetry CSV: two new columns at the end, `pitch` and `wheel_b`.
- `stm32bc uni check`, and `uni monitor` and `uni send` over the unicycle's outgoing Bluetooth COM port.
- `stm32bc uni monitor` (unicycle status over BLE, read-only) and `stm32bc uni send` (the stop key
  or the released joystick, once, with live telemetry; nothing else can be loaded).
- `Start-BalanceControl.ps1` (starts the app, builds it first when needed, `-Demo`) and
  `build.ps1` (`-Test` runs the C# tests first).

### Changed

- The demo button on the first screen says "Try demo".
- Steering is 3.00 instead of 2.00, in the app and in `stm32bc` (owner approved).
- The "Release now" cue waits for three upright packets in a row (16-65 ms later on the bike).

### Fixed

- The status bar pills had black text in dark mode.
- Screenshot mode crashed at start.
- `uni send` and `uni drive` can no longer leave a cut frame on the COM port after Ctrl+C.

Found in the first hardware test of 0.3.0 (2026-12-12):

- The start guide gave up about 40 s after the bike was switched off. It now waits, and can begin with
  the bike already off.
- A bike held crooked got a false "Release now" tone.
- The guide said "Released too late" when the bike had been tilted, and "Not upright" for a start that
  went on to balance.
- A battery dip from before a restart stayed up over a good start.
- Switching a Windows contrast theme on or off while the app was open left parts of it unreadable.

## [0.3.0] - 2026-12-12

Built and tested against the simulator only when it was made; it ran on the bike the same day
(`docs/findings.md`).

### Added

- **Start guide with a "Release now" cue** (Dashboard and Drive page). Four steps: switch off,
  hold upright and switch on, keep still, release. The app detects the control loop starting
  (the first telemetry packet after the start) with the bike inside the balance band and shows
  and sounds the cue. Outcomes: balancing, released too late (runaway, with the fix), not
  upright, missed, fell, timed out. Receive only. `StartupCoach` in Core.
- **Balance health cards**: one quiet line when all is well; a card per finding with the cause
  and numbered steps; "Got it" for findings that need no action now (runaway and wound-up
  cannot be dismissed); a status bar pill; a warning tone on a runaway.
- **Robot picker and device profiles**: the profile now declares its summary, whether its
  commands are verified, its health rules and its start-up rules. Pages name no profile. Demo
  mode has a second, monitor-only robot to show a new type plugging in. A monitor-only robot
  has no transmit path at all.
- **Simulator**: power off and on with the real boot timing, hold and let go, runaway and fall
  after a late release, a simulated owner that follows the guide (or lets go too late).
- Settings: start cue and warning sounds (on by default) with a Play button.
- Event log: compact rows; level pills. Telemetry: "Fit to data". Window position remembered.
- `--screenshots <folder>` now captures every page and state in light, dark and high contrast
  at 100 %, 150 % and 200 %, and writes the UI Automation tree with a list of unnamed or
  unreachable controls (none).
- `docs/audit-2026-12.md`: a safety audit of Core, BLE, the app lifecycle and the Python
  transmit path.

### Changed (all stricter)

- An exception anywhere in the safety check now stops and disarms; a failing event log
  listener can no longer skip the dead-man stop.
- A stop that is not acknowledged is retried every second for as long as the link is up
  (it used to give up after three tries), and reconnecting continues past its time limit
  while a stop is owed.
- A stop owed to one device is never sent to, or confirmed by, another.
- The arm checklist is cleared whenever the link drops or changes.
- Closing the app with the stop unconfirmed shows a blocking warning first.
- `stm32bc`: every stop attempt has a time limit, so a hung Bluetooth write cannot block the
  stop sequence.
- Status bar pills are buttons that open their page; the navigation pane closes to icons in a
  narrow window; the roll dial leans the symbol instead of the horizon; "Find robots" wording;
  the arm dialog scrolls in a small window; many small layout and wording fixes.

### Fixed

- "Last frame sent" detail no longer truncates; the hint after focus loss says what to do;
  the Drive page no longer jumps between Disarmed and Armed.
- Screen readers: the caption and menu buttons and every list row now have plain names (rows
  used to be announced with their internal field list).

## [0.2.0] - 2026-12-11

### Added

- **Balance Control**, a Windows 11 desktop app (`gui/`, .NET 10, WPF with WPF UI):
  Dashboard (connection, roll dial, motion, battery, read-only balance settings), Drive
  (arm with a checklist, D-pad, keyboard, gamepad, live frame, large STOP), Telemetry
  charts with CSV recording, Event log with filters and CSV export, Settings (theme, keys,
  speed limit within the caps, demo mode, about and licences). Light, dark and high
  contrast; full keyboard use; screen-reader names.
- Safety core (`BalanceControl.Core`), unit-tested and the only path to the bike: whitelisted
  frame shapes, hard caps (speed 7.00, steering 2.00), no tuning tags, Bench and Floor arming,
  200 ms resend, 300 ms dead-man, e-stop, stop-then-disarm on any fault, keep-awake while
  armed, reconnect lands disarmed.
- Device profiles (`IDeviceProfile`), with the bike as the first profile, ready for a second
  device type.
- BLE transport (`BalanceControl.Ble`, WinRT), tested with fakes only.
- Simulated bike and demo mode with fault injection (link drop, stale or garbled telemetry,
  low battery, PID change, tipping over, failed writes).
- Shared test vectors (`protocol/test-vectors.json`) used by the Python and C# tests.
- Single-file `BalanceControl.exe` publish profile; `THIRD-PARTY-NOTICES.md`.
- Docs: design decisions, live test plan, screenshots.
- `stm32bc dump`: read-only STM32 ROM bootloader client (`bootloader.py`, AN3155/AN2606).
  Sync, Get, Get Version, Get ID and Read Memory only; byte-level guard against any other
  command; stops on readout protection; tries six DTR/RTS wirings; reads flash twice and
  compares; always resets to run mode. Saves to `Vendor/firmware/` (gitignored).
- Phase 3 safety rules.
- `dump --sequence manual` (now the default): bootloader entered by hand with the BOOT0
  jumper; DTR/RTS untouched.
- Phase 3 results: firmware dumped (chip ID 0x410, 64 KB, no readout protection) and the
  BLE command format reconstructed (`f:` drive frames, USART2 230400).
- `firmware` family in `protocol/candidates.yaml` (rank 1, not yet sent); the loader
  accepts `:`/`-` only in that exact frame shape, with speed and steering caps.
- `scripts/ghidra/`: headless Ghidra pre/post scripts for STM32F103 raw images.
- `stm32bc send`: the only transmit path. BLE `FFF2` only, frames only from
  `protocol/candidates.yaml` (closed set of action names, settings-like frames rejected),
  live-telemetry gate, battery and posture gates, 1 s dead-man stop, e-stop on Ctrl+C,
  PID/telemetry/behaviour watchdog, TX and RX logged together.
- `stm32bc monitor` (read-only live telemetry view) and `stm32bc candidates`.
- `protocol/candidates.yaml`: three candidate command families with sources.
- Tests with a fake BLE bike; the no-transmit test now pins the single BLE write site.
- `send --upright`: hands-free held-upright tests. Two beeps = lift; arms only after the
  bike was seen lying down and then held in the upright band for 1 s; one frame; LAY IT
  DOWN banner and beeps; a movement stops at once when roll leaves the band.
- Phase 2 live results: no candidate command family works; no setting changed.

### Changed

- Safety rules updated for Phase 2. USB serial remains receive-only.
- The dead-man hold is counted from the movement write and leaves 0.1 s for the stop write.
- New dependency: PyYAML.

## [0.1.0] - 2026-12-10

### Added

- Listen-only CLI `stm32bc`: `ports`, `bt-info`, `ble-inspect`, `baud-scan`, `log`,
  `diff`, `report`.
- Safety layer that opens serial ports with DTR/RTS inactive, with tests proving there is
  no transmit path.
- Protocol notes from static analysis of the vendor App Inventor app.
- Hardware, safety, pairing, methodology and roadmap documentation.
- Decoder for the bike's BLE telemetry (roll, gyro, reaction wheel, PID gains, battery),
  used by `diff` and `report`; `ble-inspect --label` saves a capture.

[Unreleased]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.6.2...HEAD
[0.6.2]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.6.1...v0.6.2
[0.6.1]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.5.2...v0.6.0
[0.5.2]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/releases/tag/v0.5.0
