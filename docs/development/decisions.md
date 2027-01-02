# Decisions

Choices made while building Balance Control (the Windows app in `app/`), most of them during
the unattended overnight run of 2026-12-11. Each entry: what was decided, why, and what it
means for the owner (the person next to the robot). Newest last; a later entry can replace an earlier one.

## 1. Use the installed .NET 10 SDK

The PC already has the .NET 10 SDK (10.0.201) installed system-wide, so `dotnet-install.ps1`
was not needed. `app/global.json` pins SDK 10.0.100 or a later 10.0.x feature band. The test
projects use Microsoft.Testing.Platform (`global.json` `test.runner`), which the .NET 10 SDK
requires for xUnit v3.

## 2. Device profiles (owner's note, 2026-12-11)

A second robot will follow: a self-balancing unicycle over classic Bluetooth SPP plus USB
telemetry. So everything device-specific sits behind `IDeviceProfile`
(`app/src/BalanceControl.Core/Devices/`):

| Part | Bike profile (`BalanceBikeProfile`) |
|---|---|
| Transport kind | Bluetooth LE (`TransportKind`; SPP and USB serial are declared, not implemented) |
| Detection rule | name starts with `@`, or advertises service FFF0 |
| GATT layout | FFF0 / FFF1 notify / FFF2 write |
| Frame builder + validator | `f:<d.dd>s:<d.dd>`; tuning tags and anything else refused |
| Caps | speed 7.00, steering 3.00 (2.00 until 2026-12-12), verified speed 6.00, offered speeds 5.25-7.00 in 0.25 steps |
| Safety rules | battery 3.7, telemetry max age 300 ms, frame gap 50 ms, upright band 78-98°, held range 50-130°, on-its-side wheel limit 10 and roll drift 20° |
| Telemetry parser | fast `dx\0` + roll/gyro/wheel; slow `bpx`…`bat` |
| Read-only settings | the six PID gains, with the values recorded on 2026-12-11 |
| Modes | Bench (on its side) and Floor (balancing), each with its checklist |
| UI labels | Roll, Gyro rate, Reaction wheel, V per cell |

The `SafetyController`, `ConnectionManager`, `TelemetryMonitor` and the pages read the profile
of the connected device; nothing there names the bike. `ITransportProvider` returns a list of
transports and the connection manager scans them all, so a unicycle needs a new profile, an
SPP/USB transport implementing `IBikeTransport`/`IBikeLink`, and a registry entry in
`DeviceProfiles`. The unicycle was **not** built. Names such as `IBikeLink` were kept because
the work order uses them.

Caveat for the unicycle: **any byte written to this bike's USB serial port freezes its
firmware**. A USB transport must stay receive-only for the bike, and the source-guard test
(`SourceGuardTests.No_serial_port_is_used_anywhere`) will have to be narrowed deliberately,
per profile, when a serial transport is added.

## 3. Only the verified speed by default

CLAUDE.md rule 2 allows only the frames in `protocol/candidates.yaml`, which use speed 6.00.
The Drive page has the requested speed slider (5.25-7.00), but the safety core sends only
6.00 until **Settings → Allow unverified speeds** is switched on. With it on, speeds are
5.25 to the speed limit (at most 7.00) in 0.25 steps. Steering is always 0 or 3.00 (2.00
until 2026-12-12, decision 18); the gamepad stick is thresholded, not proportional. Switching it on needs
the owner's approval and an update of rule 2 (see decision 4).

## 4. A new transmit path needs a rule change first

CLAUDE.md rule 2 says transmit only through `stm32bc send` or `stm32bc drive`. Balance
Control is a third path. It mirrors the same rules (whitelisted shape and caps, live
telemetry, battery, posture, PID watchdog, 50 ms gaps, dead-man, stop before disconnect),
but CLAUDE.md was **not** edited overnight: the owner approved the new wording before the first
live test (it is now quoted in `docs/guides/safety.md`).

## 5. Safety behaviour, where the work order left room

- **Connecting is receive-only.** Nothing is sent until the operator arms or presses Stop.
  Exception: after a link drop while the last stop was not confirmed, the first frame after
  reconnecting is a stop (the firmware has no timeout, so the bike may still be driving).
- **Release to move again.** After arming, an e-stop, a dead-man stop, focus loss or a pause,
  movement needs a fresh "all keys released" report first. This is stricter than
  `stm32bc drive`, which resumes when reports come back.
- **Floor mode:** leaving the upright band but staying in the held range (leaning) sends stop
  and pauses, still armed; lying down (outside 50-130°) or no reading sends stop and
  disarms. **Bench mode:** not on its side, wheel value above 10, or roll drift above 20°
  sends stop and disarms (the `transmit.py` watchdog).
- **Garbled telemetry:** three or more unreadable packets within one second while armed
  sends stop and disarms. New rule; unreadable packets are always logged.
- **PID values:** if they differ from the values recorded on 2026-12-11 when connecting, the
  app warns but allows arming. If they change during a connection, it sends stop, disarms
  and blocks arming until a reconnect, and tells the owner to switch off and check after a
  power cycle (rule 3).
- **Resend while armed:** the current command, including stop, is resent every 200 ms
  while armed, as `stm32bc drive` does. Nothing is sent while disarmed.

## 6. Deterministic tests

All timing goes through `TimeProvider`; tests use `FakeTimeProvider`, a quiet simulated bike
(no noise, no delays) and the real `ConnectionManager` and `SafetyController`, so dead-man,
resend and gap timings are exact and the tests are not flaky.

## 7. Simulator assumptions

The simulated rear wheel turns from 58 % duty upwards (between the verified 52 % hiss at
5.00 and 62.5 % turning at 6.00), so 5.25 and 5.50 only "hiss" in the demo. Balancing is a
lightly damped oscillation around 88° (the OLED's `Cen_SET`), roll stays within about ±2°.
Battery drains slowly and sags under load. Values are illustrative, not measured.

## 8. Address display

Addresses are shown masked except the last four hex digits (`••:••:••:••:4E:5F`). They are
never written to settings; the bike is found again by its detection rule.

## 9. App input and stopping

- **Keep-awake is always on while armed**, with no setting: a sleeping PC would stop the
  resend loop, and the bike holds its last command.
- **Space and Esc are the e-stop at all times while connected**, armed or not, on every page and in every
  window of the app ([number 30](#30-space-and-esc-always-stop-2026-12-13-owner)). Until 0.5.0 only while armed.
- **While armed on the Drive page, the drive keys go only to driving**, so an arrow key
  cannot also move focus or a slider.
- **Leaving the Drive page disarms** (stop first). Driving needs the D-pad, the live frame
  and the STOP button in view.
- **The on-screen D-pad is not focusable.** Keyboard users drive with the arrow keys or their
  bound keys; the pad is for mouse and touch (press and hold).
- **The status bar STOP is always visible and always enabled.** With nothing connected it
  does nothing harmful; hiding or greying it would teach people not to look for it.
- **"STOP" is in capitals** on the stop buttons only; all other copy is sentence case.

## 10. App structure

- Pages and view models are DI singletons, so state survives navigation and the safety core
  has one owner. Pages start and stop their timers when shown or hidden.
- `LiveStatus` polls the safety core and telemetry at 20 Hz on the UI thread rather than
  raising events from the BLE thread. It is simple, cannot deadlock and is cheap.
- Safety alerts show in a banner above the status bar, so they never cover the page content
  or the STOP button.
- The arm dialog draws its own buttons: WPF UI hides a disabled primary button, and a
  visible, greyed "Arm" shows that something is still missing.
- Settings say "Allow untested speeds" (not "unverified"): plain words.
- Telemetry charts share the window height and scroll only below a minimum height.
- Screenshot mode (`--screenshots <folder>`) forces demo mode, uses a throw-away settings
  file and refuses to run if the simulator is not active.

## 11. Packaging

- One self-contained, single-file `BalanceControl.exe` for win-x64 (about 79 MB, compressed),
  so it runs without installing .NET. Release builds embed symbols in each assembly, so
  crash logs have line numbers and no `.pdb` files sit next to the exe; source paths are
  mapped to `/gui/`, so no local path is inside the binary.
- `THIRD-PARTY-NOTICES.md` and SkiaSharp's native notice are copied next to the exe;
  Settings > About opens the first.
- ScottPlot.WPF pulls in OpenTK and GLFW (for its OpenGL control). The app does not use
  them, but they ship inside the exe and are listed in the notices.

## 12. Release cue (0.3.0, decided without the owner watching)

- **Only inside the start guide.** A cue that fires on any power cycle would also fire when the
  bike restarts lying on the floor. The owner starts the guide; without it there is no cue.
- **The moment.** The control loop starts with the first fast packet after at least 1 s of
  silence (`StartupRules.BootSilence`), or one carrying the start signature (roll within 0.5° of
  the 88.0 centre with the wheel at exactly 0). Evidence: the 2026-12-11 start-up recordings
  (`docs/research/findings.md`). If that packet shows the bike in the balance band (centre ± 2.5°) with a
  calm wheel (|wheel| ≤ 45), the app says "Release now".
- **After the cue.** A reading outside the band within 0.6 s means "not upright" (the bike was
  held crooked). The cue cannot rule that out beforehand: the firmware's first packet reads
  88.0 whatever the real angle, so a crooked bike gets the cue for a moment before the guide
  corrects itself. Waiting for a second packet would close that gap at the cost of 40 ms; not
  done until the bike shows how fast the reading settles (live test plan, 6a). Otherwise the app watches for 3 s: balancing, runaway (shows the Balance Health
  fix) or fell. Connected too late to see the first packet: "Missed", no cue, try again.
- **Receive only.** `StartupCoach` has no reference to the safety controller or a link; it reads
  telemetry and connection state. The one thing it changes is the reconnect interval (0.5 s
  instead of 2 s while it waits), so the link is back before the loop starts. To check on the
  bike: that the link really is back within the roughly 2.5 s between power-on answering and the
  first packet (`docs/devices/bike/live-test-plan.md`).
- **Sound.** A generated rising tone on the cue and a falling one when a runaway is seen, on by
  default, one setting, a Play button to try it. No system sound: those can be muted or replaced
  by the Windows sound scheme. The screen always shows the same thing; the sound is never the
  only signal.
- **No "lay it down after 15 s" cue.** The polish note suggested one; it would be a timer the
  bike does not need (a good start just keeps balancing). Left out.
- **A guided restart clears "wound up".** The health monitor used to need 5 s of silence to
  believe a restart. A guided restart can be quicker, so a first packet with the start signature
  after `BootSilence` now also counts: that packet can only come from a fresh boot.

## 13. Balance health (0.3.0)

- **One quiet line when all is well** ("Balance health: No problems seen" / "Balancing
  normally"), on the Dashboard, the Drive page and as a status bar pill, so silence is never
  ambiguous. A robot whose profile has no health rules says so.
- **A card per finding**: title, one sentence on the cause, numbered steps. Critical first.
- **Acknowledge rules.** A finding that needs action now (runaway, wound up) has no "Got it":
  it leaves when the cause does. The others can be acknowledged for one episode; they move to a
  one-line "Acknowledged: …" and come back as a card if they happen again. Acknowledging changes
  nothing in the safety core (battery lockout and arming checks do not read it).
- **The fix for a runaway offers the start guide**, since the fix ends with a fresh start.

## 14. More than one robot (0.3.0)

- **No unicycle was added**: its documents (`docs/devices/unicycle/`, `protocol/devices/
  unicycle.yaml`) do not exist, and inventing a protocol would be worse than nothing.
- **What was done instead**: the profile now declares everything the pages need (names, summary,
  telemetry labels and bands, modes and checklists, caps, health rules, start-up rules, whether
  its commands are verified). Pages, view models and controls name no profile (a test fails if
  one does); the only per-profile thing in the app is an optional icon.
- **Proof**: demo mode has a second simulated robot with a different profile (`SIM-ROBOT-2`,
  monitor only, no health rules, no start guide, no tuning values). It appears in the picker,
  connects, and every page adapts with no page code for it. It is not in `DeviceProfiles.All`,
  so real Bluetooth never matches it.
- **Monitor only means no transmit path at all**: the frame encoder refuses the profile and the
  safety controller never writes to the link, not even stop (nothing was ever sent, so nothing
  is owed). STOP still disarms and logs. A new robot type starts here and gets commands only
  after they are verified on the hardware and the owner extends the rules.
- **Picker.** One robot found: connect at once, as before. More than one: a list, closest first,
  with type, signal and masked address.

## 15. Shell and polish choices (0.3.0)

- Status bar pills are buttons that open the page that explains them.
- The window opens where it was closed if that place is still on a screen.
- The roll dial keeps the horizon level and leans the symbol (lying down now looks lying down).
- Closing the app with the stop unconfirmed shows a blocking message ("If the robot is moving,
  switch it off now") before the window closes. Stricter than before, which only logged it.
- Motion: entrance fade/slide for banners and cards, a pulse on the release cue, a press scale
  on STOP. All off when Windows has animations off, and in screenshot runs.
- High contrast screenshots force the app's high contrast resources with the system colours of
  the machine that ran them (normal colours, not a real high contrast theme). They show the
  mapping and the layout; they are not a substitute for one look with a real contrast theme on.
- Screenshots at 150 % and 200 % are taken in smaller windows (1100 × 740 and the minimum
  960 × 640), as on a real display of the same size, so they also show the tightest layout.

## 16. Audit fixes that changed behaviour (0.3.0, all stricter)

See `docs/development/history/audit-2026-12.md`. In short: an exception anywhere in the safety tick now stops and
disarms; an unconfirmed stop is retried every second for as long as the link is up, and
reconnecting continues past its time limit while a stop is owed; a stop owed to one device is
never sent to another; the arm checklist is cleared whenever the link drops; `stm32bc` bounds
every stop attempt so a hung Bluetooth write cannot block the stop sequence.

## 17. Changes from the first hardware test of 0.3.0 (2026-12-12)

- **The cue waits for three packets in a row** inside the band with a calm wheel (`StartupRules.CuePackets`),
  replacing "at once" in decision 12. On the bike the first packets arrive in a burst, so it costs 16-65 ms.
- **After the cue, only the outcome counts.** The 0.6 s "not upright" check after the cue is gone: it failed a
  start that went on to balance. No cue because of a tilt now says "Not upright", not "Released too late".
- **The guide waits as long as the operator does.** While it waits for the bike to come back, reconnecting does not
  stop after 30 s (`KeepReconnecting`), and the guide can begin with the bike already off. Receive only;
  closing the guide restores the normal limit.
- **A battery dip from before a restart is dropped** once a fresh start is seen.
- **Contrast themes are read again 0.7 s after Windows changes them**, because the system colours change in steps.
- **The operator arms and drives.** The arm checklist states things only the person next to the bike can see, so
  it is not ticked by a script.

## 18. Steering 3.00 (2026-12-12)

The owner found the turns too wide and approved raising the cap and the one steering amount from 2.00 to 3.00.
The servo pulse goes from 1.25 -/+ 0.12 ms to 1.25 -/+ 0.18 ms, well inside the usual 1-2 ms. It runs on
the bike's side first; the floor only after that passes and the owner agrees. 4.00 (1.01-1.49 ms) needs a new approval.
Still one fixed amount: no sweeps, no proportional steering.

## 19. Unicycle access path (2026-12-12, session U2; the owner was away, best option taken)

- **Its own module** (`uni_transmit.py`), not a family in the bike's whitelist. The bike's sender blocks every
  `79 62` frame, and loosening that for another robot would weaken the bike's protection. The source-guard
  tests now allow exactly two Bluetooth write calls, each tied to its own characteristic.
- **The bytes are fixed in the code as well as in the profile.** Editing the YAML alone cannot add a frame.
- **One frame per command, never repeated.** A cut key frame can lock this parser, so retries do not help.
- **Telemetry counts as live up to 0.6 s** (bike: 0.3 s): the status line comes every 0.2 s and pieces get lost.
- **Stop is allowed in any posture; neutral only while lying still.** Withholding a stop is less safe.
- **No stop is sent when the watchdog trips.** The owner asked for "switch off at once", and the frame sent just
  before may be the cause.
- **"Balancing off" is inferred** from still wheels and a tilt past the cut-off. The status line has no start flag;
  the screen does.
- **The rules in CLAUDE.md and docs/guides/safety.md changed** from "send nothing" to these two frames, as the work
  order asked.
- **A pass will be reported as access to the Bluetooth link**, because neither frame has a visible effect while the robot is
  off. Key 3 would prove more, but it was not approved, so it is only proposed
  ([first-contact.md](../devices/unicycle/first-contact.md)).

## 20. Unicycle first contact: what was not done (2026-12-12)

- **Key 3 was never committed.** It was approved for one session, so it existed only in the working copy.
- **Sending stopped when the owner had to leave.** The approval was for tests with the owner at the power switch, which is
  the only dependable stop. The message "test away" does not replace that.
- **`FFE2` was not tried** as another way in: on related modules it controls the module itself.
- **Key 1 was not sent**: the source rules out motion while lying, but the robot runs a different build.

## 21. The unicycle in the app (2026-12-13, session U4, unattended; best option taken)

- **The same controller, a second path.** `SafetyController` stays the only transmitter. A device with `BalanceRules` in
  its profile takes `SafetyController.Balance.cs`; stop, retry, reconnect and lockout are shared with the bike, whose
  behaviour did not change.
- **The gate is in three places:** the frame encoder refuses start and directions without it, arming needs it, and the
  link switches it off. It is a switch of its own besides the arm checklist, because the checklist is about this run and
  the switch is about frames nobody has verified.
- **A stop is key 2, then released.** Key 2 goes first because it switches the motors off; the other order would cost 200 ms.
- **Letting go of a direction ends the run and drops the robot.** The work order asks for "release -> joystick released +
  stop". It is one flag (`StopOnRelease`); once stop and released are verified, released alone should do.
- **Armed but not started sends nothing.** Stray bytes are this parser's weak point, and there is nothing to keep alive.
- **Closing a connection that only watched sends no stop.** A stop would drop a robot started at its own button.
- **Limits:** arm at 24.0 V and end a run at 23.0 V (firmware: warning 22.9, cut-off 22.2 after 5 s). Reaction wheels 60 as in
  first-contact.md, but 100 while turning, because turning is done with the reaction wheels. 100 is an estimate: the first
  spin may be cut short by it.
- **Bluetooth LE only in the app.** Classic SPP would need a serial port, and the source guard bans serial ports from the app
  because one byte freezes the bike. The fallback is `stm32bc uni drive COM6`.
- **Recognised by the name `JDY-31`, not by service FFE0**, which many serial modules share. The first whole status line
  proves the rest: without one it cannot be armed.
- **Key 8 stays out of the app.** `stm32bc uni check` covers it.

## 22. The unicycle simulator (2026-12-13, session U4)

- **Its own class** next to the simulated bike, behind a small interface. The two robots share no physics or parser.
- **Protocol and limits follow the robot's own program; the forces are invented.** It shows that the app reacts correctly. It
  does not show how the real robot balances, so a run in demo mode is no evidence for the real one.
- **The status line loses a piece on demand**, because that is what the real Bluetooth link does.

## 23. The unicycle's controls (2026-12-13, session U4)

- **One new panel, shown for every profile with `BalanceRules`.** It holds supervised verification, the balance point and
  Start. No page names the unicycle; the words ("Spin left", "Reaction wheel A") come from its profile.
- **Start needs its own press** (the button, Enter, or A on a controller) and never follows from a direction key. All three
  end in `SafetyController.RequestStart`. Enter counts once per press and only while armed on the Drive page.
- **Supervised verification asks first, and "Cancel" is the default.** A link that drops while the question is open
  cancels the answer.
- **Armed, the two set-up cards disappear**, so that Start and the direction pad are on screen together.
- **The CSV has two new columns at the end** (`pitch`, `wheel_b`), so that older scripts keep working.
- **Fixed on the way: screenshot mode crashed at start** since the contrast-theme fix of 2026-12-12, because the window
  backdrop was changed while the window was loading. It is now set before the window is shown. A start with a Windows
  contrast theme on takes the same code path; that was not tried.

## 24. `stm32bc uni drive` (2026-12-13, session U4)

- **A second fixed frame table, `SUPERVISED`,** next to the approved one. `uni send` still refuses start and joystick, and the
  profile file cannot add frames to either.
- **One run per call.** After a run the session ends, so the next start needs a new command and a new typed confirmation.
- **The word `SUPERVISED` must be typed** after the five points. The app measures the balance point; here the owner
  confirms having measured it.
- **Another window in front ends a run** (no key report). The bike's controller reads that as "no key held"; here that would
  mean "keep balancing".
- **Frames on the COM port can no longer be cut.** Ctrl+C cancels the caller but not the writing thread, so the stop waits
  for the last byte of the frame under way. A cut frame can lock the robot's parser.
- **The limits are compared with the app's in a test**, through `protocol/test-vectors.json`.

## 25. Balance point: 10 seconds per hold (2026-12-13, first time on the real robot)

- **The first full round failed on its spread** (1.8°, limit 1.0°): a hand wobbles by about a degree, and each measurement
  averaged only one second. Now it averages ten.
- **The verdict limits did not change.** The wobble allowed inside a hold went from 0.8° to 5°, because it averages out; in
  exchange a hold whose second half differs by more than 1° from its first is refused, and overlapping holds do not count.
- Repeating the old measurement until three happened to agree was rejected: that proves nothing.

## 26. The robot's own button counts as a start while armed (2026-12-13)

- **The owner starts it with its button**, and the app's Start was out of reach: in 57 s of holding by hand the angles were never
  within 1° for a whole second. Before this change the app did nothing for a run started at the robot: no time limit, no directions.
- **Upright with a reaction wheel above 6 while armed** is taken as started. Being wrong is harmless: it sends "released", later stop.
- The Start button's own condition (1° for 1 s) did not change. No new frame, and nothing changes while disarmed.

## 27. Letting go of a direction keeps the unicycle balancing (2026-12-13, owner)

- Replaces "release means stop" in number 21. The owner wants to drive it, and the stop from the PC had worked in all five runs.
- The `StopOnRelease` flag is gone; nothing used the other setting any more.
- All other ends of a run are unchanged, and a release is still sent as "released" within 0.2 s.

## 28. Fewer repeats, and a record of every run (2026-12-13)

- Frames stay at least 200 ms apart, and the app repeated the same one all the time, so each press and release waited up to 200 ms. An
  unchanged command now goes out three times and then once a second. The bike keeps its 200 ms: there the repeat is part of the rules.
- Every run gets a line "How it balanced" in the event log and a CSV file in `%LOCALAPPDATA%\BalanceControl\runs` (not in demo mode), so
  that a change can be judged by numbers.

## 29. Released every 200 ms again (2026-12-13, owner)

- The owner saw it drive forward on its own right after a start. "Released" now follows the start at once and is repeated every 200 ms while
  no direction is held, in the app and in `uni drive`. Replaces number 28 for "released"; a held direction keeps its slower rhythm.
- Cost: a key press waits up to 200 ms again. A release still goes out at once.
- It rules out an old joystick value. It does not cure the likelier causes, see
  [findings](../devices/unicycle/findings.md), "Why it can drive off right after a start".

## 30. Space and Esc always stop (2026-12-13, owner)

- Replaces "only while armed" in number 9. A robot can run while the app is disarmed (the unicycle's own button, a stop that was
  never confirmed), and in a fright people press Space.
- **What they send** is the stop of the connected robot: `f:0.00s:0.00` for the bike, key 2 and then released for the unicycle.
  Once per press; a held key does not repeat it. Not connected, the two keys mean what they always did.
- **The price:** Space no longer presses the focused button or ticks a box while connected. Enter does both. Disarmed, Space in a
  text box still types and Alt+Space still opens the window menu, besides stopping. Armed, both keys belong to the stop alone.
- **Esc also closes an open dialog** when disarmed. It stops first.
- They work only while a window of the app has the focus. A system-wide key was not considered: it would take Space from every
  other program.

## 31. "Stopped" needs evidence (2026-12-13)

- **The app says "stopped" only after the Bluetooth module has acknowledged a stop** and nothing has run since. Otherwise it says what it
  knows: "No command sent", "Balancing", "Stop not confirmed".
- **Every run owes a stop, however it began.** Before, a run from the unicycle's own button did not, so a lost link was reported as
  "was stopped", no stop followed the reconnect, and reconnecting gave up after 30 s.
- **The telemetry counts too, also while disarmed.** If the robot was balancing in its last readings when the link broke, a stop is owed.
  If it is found balancing within 10 s of a reconnect, the app sends stop at once.
- **Connecting for the first time sends nothing**, as before: whoever connects to a running robot may only want to watch.
- **Wheels must be still for a whole second** to count as at rest: a balancing robot's wheels pass through zero all the time.

## 32. `uni drive` checks, but does not set (2026-12-13)

- **It refuses to start without the calm settings** instead of sending them: parameter frames stay with the app and `uni tune`.
- **It waits for the angles to stand still while lying**, with the app's numbers.
- **Space and Esc stop at any time**, also without `--supervised`. Ctrl+C on a session that only watched sends nothing, because it
  would drop a robot that its owner started at the robot.
- It still cannot measure the balance point, start by itself or reconnect. The start plan says so.

## 33. An owed stop survives a crash (2026-12-13)

- **A small file** (`owed-stop.json`, only there while a stop is owed) holds the robot's name, its kind and the time. Writing it
  starts before the first movement frame leaves (a few milliseconds, flushed to the disk), so that it also survives a power cut. No address: the app never
  stores one.
- **At the next start** the app says "switch it off" in red. A robot with that name and kind gets stop as the first frame, before
  anything else is possible. Any other robot gets nothing, and arming it waits until the warning is dismissed.
- **A damaged file counts as an owed stop.** It is there only when something was running.
- **The price:** two robots of the same kind with the same name cannot be told apart. The wrong one would receive a stop, which is
  harmless for the bike and makes a balancing unicycle fall.
- Simulated robots leave no file.

## 34. One controlling program per robot (2026-12-13)

- **A named Windows mutex per robot**, the same in the app and in `stm32bc`. Its existence is the lock: nobody waits for it, and Windows
  removes it when the program ends, however it ends. A lock file would stay behind after a crash.
- **The name is a hash of the address**, because every user of the PC can list such names. The COM port and the Bluetooth LE side of the
  unicycle have the same address, so they share one lock.
- `stm32bc uni send ... stop` ignores the lock: nothing may hold up a stop. Commands that only listen do not take it.
- **The app runs once** per signed-in user. A second start shows the first window. Screenshot runs are exempt.
- It does not cover a phone or another PC.

## 35. Five idle minutes disarm (2026-12-13)

Armed, no direction, no start: after 5 minutes the app sends stop and disarms. A running unicycle has its own time limit and is not
touched by this.

## 36. Text size scales the page, not the fonts (2026-12-13)

The Windows text size enlarges everything below the title bar together, as far as the window has room for it. Scaling only the fonts
would cut texts off in places that nobody would notice, STOP among them. In a small window the text therefore grows less: make the
window larger. The title bar stays as Windows draws it.

## 37. What the release offers (2026-12-13)

- `BalanceControl.exe` stays available alone, against the review's advice: the download link in the README points to it. Its licence
  notices are inside the exe now, and "Open notices" shows them.
- GitHub records which workflow run built the files (build attestation). The exe is still not signed: that needs a certificate.

## 38. Python tests run on a virtual clock (2026-12-13)

Time jumps to the next event, so a slow machine cannot change the order of things, and the suite takes 4 s instead of 140. It found
two faults that real time had hidden: `send` and `drive` could leave as little as 36 ms between two frames, because one sleep can end
15 ms early on Windows, and `stm32bc uni --help` crashed.

## 39. A reworked firmware is recognised, never assumed (2026-12-13)

A reworked firmware for the unicycle exists as a private project (on the robot since 2026-12-14, checked lying down only). From 0.6.0 the app supports it.

- **Recognised passively.** The fourth settings page carries a version where the stock program shows zeros. The app reads it
  while it turns the pages for the calm settings anyway. Nothing is sent to find out, and a page that fits neither form counts
  as "test values", as before.
- **Per connection.** The knowledge ends with the link. A firmware seen yesterday, or before a power cycle, does not count.
- **The stock program is treated exactly as in 0.5.2**: same frames, same order, same texts. Tests hold that.
- **Every stop of the app stays**, also where the reworked firmware has its own (dead-man, start checks, reaction wheel limits). Its
  dead-man is named in the link-lost message and relied on nowhere.
- **Two new frames, approved by the owner's work order for this release** ("use its new features (calibration, timeout) when
  present", 2026-12-13): `79 76 C1 0A 0D` calibrates the balance zero, `79 76 C2 0A 0D` brings the factory zeros back. Both
  RAM only. Sent only on the owner's click, only after a version of major 1 was seen in the same connection; calibrate only in a
  supervised run with the stick released, factory zeros only under the rules of the settings step. The encoder refuses them
  otherwise, so they cannot reach the stock program. **Key 9 (save) stays impossible**, and so does `79 76 C3`.
- **A refused start** shows as "no reaction wheel moves for 1.2 s after key 1" (from 0.6.1: every wheel at exactly 0 for 2.5 s, decision 42). The app then sends its normal stop: if the judgement
  were ever wrong, the result is the designed abort.
- **After each run** on a reworked firmware the pages are turned once more, lying still, to read the reason and the zeros.
  Arming waits for that, about five seconds. It is the same four page keys as after switch-on, and nothing is written.
- **A newer major version** is shown and its zeros are used; its commands are not sent.

## 42. Turns are measured from their start; the app calibrates the zero itself (2026-12-14)

From the first standing runs of the reworked unicycle firmware (stage 4):

- **A turn ends when a reaction wheel has gained 30 in the turn's direction since the turn began** (until 0.6.0: when it read 30). The
  robot stood 0.5° off its stored sideways zero, so its reaction wheels held about 30 against each other, and every turn towards the faster
  one was let go before it began. The limit of 100 while turning, the 0.6 s per turn and the lock until all keys are released stay.
  A change of direction without a release measures afresh; the 0.6 s count does not start again.
- **A refused start is "every wheel reads exactly 0 for 2.5 s"**, from "no reaction wheel above 2 for 1.2 s". The USB recording of the
  false refusal (19:24) shows the first reaction wheel count 0.75 s after a calm start, and 0 on every wheel while the robot was held with
  its motors off, also when it was jolted to 8°. A refusal the app misses costs little: the robot falls when let go and the lean stop
  ends the run. A balancing robot stopped by mistake falls too, so the app now waits longer.
- **The app calibrates the balance zero itself** (owner's decision, 2026-12-14). The firmware cannot be told a zero, only asked to
  measure one (`79 76 C1`, 5 s of calm balancing); its fourth page is read-only. So the app asks once per connection, in the first
  supervised run, when the zeros the robot reports are more than 0.3° from where the owner measured it to balance
  (`BalanceRules.CalibrationTarget`, 3.5 and 1.0: the median of seven stage-4 runs). It waits until both reaction wheels stayed within 8
  for 1.5 s (the firmware refuses a calibration whose reaction wheels changed by more than 10), and goes through the same gate as the
  button. If the robot took a zero more than 0.3° from the target, the app sends "factory zeros" once it lies still and blocks
  arming until that was read back. Nothing is saved (key 9 stays impossible), so after each switch-on it happens again.
  **Replaced on 2026-12-16 (decision 43).**

## 43. The automatic calibration has no target; open firmware 2.x behind a switch (2026-12-16)

- **The app asks for a calibration only once the reaction wheels stopped drifting, and keeps any result the robot takes** (owner). The fixed target of
  decision 42 was wrong: the balance point was 2.8 to 3.1 an hour after it had been 3.3 to 3.6. And the app asked 1.7 s after the start, while
  the wheels were still settling; the robot refused it, rightly. Now: not before 8 s, and neither wheel's average of one second may differ by more
  than 5 from its average three seconds earlier (the firmware refuses a change of more than 10 in its 5 s). The firmware's own check, calm
  and within 2° of the factory zeros, is the only judge of the result. The app sends "factory zeros" only on a click.
- **A held direction is repeated every 0.4 s to every firmware that shows a version.** Those firmwares let a direction go 0.6 s after its last
  frame; the app repeated it once a second, so a held key would have stuttered. Only frames that were approved before.
- **Open firmware 2.x is an experimental setting, off by default.** With it off, a 2.x robot is named, connects, starts, stops and drives with the frames every
  unicycle gets, and nothing else. The encoder refuses the new frames unless a 2.x version was read in this connection and the setting is
  on. It cannot be changed while armed.
- **The drive belt values go in one at a time and are read back**, only while page 6 is shown, because a settings frame changes whatever page is shown.
  There is no "save": command 30 writes the EEPROM and is not among the app's frames. Closing the question is for the owner.
- **Turns by angle are six fixed ones (±15, ±45, ±90°).** They must fit in the run that is left (3 s and 1 s per 6°), and every limit of a run
  applies to them. 360° takes about a minute and would need runs over 30 s: the owner's decision.
- **No updater.** Command 50 makes the robot write its own flash. That needs its own plan, rules and approval.
- **The log says where a stop key came from.** On 2026-12-14 an emergency stop by the Space key seemed to come from nowhere. The recordings of that
  evening show the cause: a script had just pulled the app's window to the front, and a Space meant for the checklist in the terminal landed
  in the app. The app did what it should, so the rule stays; a stop key within 5 s of the window coming to the front now says so in the log.

## 44. The test conductor: voice leads, voice never arms (2026-12-16)

The operator holds the robot and cannot look at the screen, so the app speaks and listens (owner's work order of 2026-12-16).

- **It cannot arm or start by construction.** `TestConductor` is given the safety controller's *state* and its *emergency stop*, not the
  controller. A test checks that no type in its namespace holds a `SafetyController`, and that its source names no call that arms, starts,
  turns or sets anything.
- **A spoken "stop" is an extra stop.** It goes to the same emergency stop as Space, before anything else, from 50 % confidence on, also
  while the app speaks and also inside a sentence. A stop too many costs a fall onto the mat. It is never called a replacement for
  Space or the switch.
- **The app never says "stop" itself**: the microphone would hear it. Script texts are tested for it, other texts say "halt".
- **Ordinary talk must not become a command.** With a list of words alone, the Windows engine presses everything into it: it took the app's
  own "Lay it down" for "done", 98 % sure, so a confidence threshold alone protects nothing. A free dictation with low weight now
  competes with the words. Tried with synthetic speech: 0 of 118 instructions and everyday sentences were taken for a word, and the
  words themselves were nearly all heard. Real voices next to real motors have not been tried. What the dictation takes is dropped, never logged.
- **The checklist by voice** follows the owner's standing approval: at the robot, one point at a time, each confirmation logged with the point and the
  confidence. No skipping; a dropped link starts it again. After the last point the Arm button gets the focus, so that Enter
  arms. Without the conductor Enter still presses Cancel, as before.
- **System.Speech, not Windows.Media.SpeechRecognition**: the first is offline by design, the second may use Microsoft's online service.
- **The large view lies over the Drive page inside the same window.** Leaving the Drive page disarms and a second window would take
  the focus, which stops; so neither is used. The alert, the status bar and STOP are never covered.

## 45. Every session is recorded; a replay is a robot that cannot be commanded (2026-12-16)

- **The recorder listens and is not asked for anything.** It hangs on events of the telemetry, the connection, the log and the safety controller; its
  handlers only put a line in a queue, a timer writes. An exception in it or a full disk ends the recording, never a stop: the controller
  raises its event for a sent frame inside a guard. A test lists which members of the controller the recorder may use (its state and two events).
- **The bytes as they arrived** are the recording; the decoded values beside them are a convenience. So a replay goes through the same
  parser as the robot did, and a mistake in a parser does not spoil old recordings.
- **Local and export are two things.** The local file keeps the time of day, for the owner's own notes. The export is rebuilt field by field from a list;
  what is not on the list is dropped, what is free text is cleaned, and at the end all files are searched again. Anything found deletes
  the export. An allow-list fails by leaving something out, a block-list by letting something through.
- **The app still opens no serial port.** The 200 Hz stream comes from the toolkit (`uni record`), which had a listen-only port already. The export
  joins the two files by their start time.
- **A replay is a simulated device with a monitor-only profile.** The safety controller then refuses to arm and sends nothing by the rules it
  already has; no new case in it. It plays in demo mode only, never beside a real robot.
- **Checked against old data**: a raw capture of 2026-12-13 through the new parser, recording and export gives the published data pack's run,
  all 6,076 rows the same; a second capture gives its 13 runs.

## 46. The countdown only delays a start, and a hand begins it (2026-12-17)

Two runs of 2026-12-16 with a count-down before the start stood 30 s; the one before them, let go late and off balance, lasted 0.7 s.

- **It sits behind the gates, not beside them.** The start by itself asks the same question as before at every look; the count only adds that the
  answer must stay yes until "go". So the countdown cannot start anything that would not have started without it, and the balance window stays
  2° for 1 s. A test compares both, inside, at the edge of and outside the window.
- **A key or a click begins it.** `BeginCountdown` takes one of two values, Enter key or Start button. Two places in the app call it, and a test
  lists them. The voice's side gets text and the emergency stop, nothing else. The controller's A button is refused too.
- **Leaving the window needs no new key, ending it does.** Too far off, moved, a wheel turning, a direction held or a gap in the input: "Wait.", and again
  from three, because the hands are at the robot by then. A stop, disarming, a lost focus or the 2 minutes after arming end it.
- **The controller counts, the conductor speaks.** The numbers come from the safety controller's clock and telemetry; the voice gets finished text
  in a queue of its own. A slow or missing speech engine can delay a word, never a stop or a start. A text that a newer one has overtaken is not said.
- **The frame goes out with "go", not after it.** Windows' voice has about 0.15 s of silence before a word, plus the sound card's delay (not
  measured), so the word is heard when the motors are on. That is the order wanted: let go of a robot that already balances. A busy line
  counts as a closed gate, so "go" is never said without its frame.
- **"Stop" is heard through the count.** The microphone opens with the key press and closes after the run. The app speaks nearly all the time
  then, so every other word is ignored.

## 47. Before bench day 2: the app asks, tells and refuses more, and starts nothing sooner (2026-12-19)

Work group A of the [work plan](../design/WORKPLAN.md). Everything here can only delay or refuse a start.

- **On trial.** Firmware 2.x refuses starts until it has confirmed itself, and each power cycle costs it one of three trial starts. So the app says "do not switch it off", sends no start, and asks for page 5 again every
  45 s while the robot lies still and the app is disarmed. The frames are the two it already had (`60`, key 8). If the answer does not come, the app stops asking in this connection and locks nothing: the usual advice
  after an unanswered settings frame, "switch it off", would be wrong here.
- **Level.** Half a degree off sideways at the start costs more wheel speed than letting go half a second late (review F1, simulation). The count therefore also waits for 0.5° sideways and 1° front to back, measured against the
  owner's three measurements of the day and not against the firmware's zeros. The gate of the start (2° for 1 s) is the same as before and still has to be open. The start without the count does not look at it.
- **Sound check.** The controller asks one question at the press that begins a countdown: is something in the way? The test conductor answers for the sound check. It can only refuse, and the owner's yes begins nothing.
  The measured time runs from the order to speak until the microphone is 10 (of 100) louder than the room was. It contains the engine's, the loudspeaker's and the microphone's delay: an upper bound for "Go".
- **The last run.** One record, made where a run ends: who, the sentence of the rule that tripped, the length. The firmware's reason is added when its page 4 is read after the run. Firmware 2.x keeps its last reason through a
  new start and a stop by hand, so the same reason as before the run blames nobody. An answer to "was it the same reason twice?" is only in its events over USB.
- **Timing.** The longest control step and the soft start are in the state and event frames over USB, not in anything Bluetooth carries. The app reads them from the last USB recording and asks the robot for nothing.
- **The wheel limit (Q45).** The app keeps 60 at once, 100 while turning. `BalanceRules.WheelLimit` is the one source for the stop, the dial, the legend, the announcement and the sentence after the stop. The app trips *above* the
  number, the firmware *at* its own, and the words say so.

## 48. The bench day setting adds stops and takes none away (2026-12-19)

On bench day 2 the user is alone, and the plan's hand over Space has nobody to belong to (CoS decision). `BenchDay` (Core, Safety) holds the three limits: a reaction wheel at 60, one above 40 later than 2 s after GO, a lean over 5°.
**Since bench day 5 (CoS decision, 2026-12-20): above 50 later than 3 s after GO**; 60 stays an instant stop, the lean 5°, the firmware's limits unchanged. Three of six starts of 2.0.0 had ended at 41 to 50, 2.1 to 2.7 s after GO, while the robot stood: a lean at the start plus heading drift stacked on one wheel.

**Since F3 (owner's decision, 2026-12-20; [F3-LOG](../firmware/history/F3-LOG.md), CD-22): the wheel limits come from what the motors were measured to do.** The app stops a run at a
reaction wheel above 100, standing or turning (was 72 standing); bench day: above 90 later than 3 s after GO, at 100 at any time (were 50 and 60); the lean limits (8° and 5°)
stay. Open firmware 2.0.1 stops by itself at 90 for 1 s, 100 for 0.5 s and 110 at once, and the wheel display names those from the version it reads; the reworked firmware's
72 and 85 are lower than the app's 100, so there the display says that the firmware stops first. `stm32bc uni drive` has the same 100.

- **One question more, at the end of the questions about a run.** Link, battery and garbled lines come first, then the bench day, then the two rules that always hold. Those are asked exactly as before whenever the bench day has no
  objection, so a run can only end at the same moment or sooner. A test plays 400 made-up runs with and without it.
- **Asked before the 60 and 8° that always hold, only for the words.** Status lines come every 200 ms, and a wheel can go from 55 to 77 between two of them. Both rules end the run at that look; this way the reason is said aloud too.
- **"Wheel" is a reaction wheel, "lean" is from the balance zeros in use**, as in the rules beside it. GO is the moment the start frame goes out. A reading counts for the moment it arrived: one from 1.9 s is not held against the
  robot at 2.05 s. While a turn is held nothing is raised: the day is for standing.
- **Not while armed**, on or off, like the other settings of this kind. It stays on until it is switched off, also over a new connection, and the run card beside Start says so; the recording has it (`bench_day`).
- **The word "stop" needs an open microphone.** Until now it was open during a test or a countdown only, and the day's first starts use neither. With the setting on it is open from arming to disarming, for that one word.
- **The sentence is heard to its end.** A test script that goes on by itself when the run is over waits seven seconds. The sentence says "ended", not "stop", so that the app does not hear itself, and not "stopped", which it cannot know.
- **What it is not**: a fast stop. Up to 0.2 s pass until the next status line, and it needs the link. The firmware's own rules and the power switch stay where they were.

## 49. The pages of 0.7.0 show more and decide nothing (2026-12-20)

The robot's picture, the bars, the time line and the conductor's dots read what the app already knew. None of them can send, arm, stop or delay a stop; the source guard holds the picture and its pages to that.

- A picture never claims more than its reading. At a stop it keeps the reading that came with the stop; without one, or after a lost link, it says "the last reading that arrived before it stopped".
- One colour for one axis everywhere: roll blue, pitch violet, yaw teal. Two traces of one axis differ by a dash, so that they can be told apart without colour. The bike has one balancing axis and keeps its own colours.
- Green, yellow and red stay for states. Controls are ink, so a button is never taken for an axis or a state.
- What the firmware does not report is said as "not reported", not left out: the owner should see the gap.
- The safety controller's messages keep their words: tests and recordings hold them.

## 40. The wheel display (2026-12-13)

For robots with reaction wheels, on the Drive page and the Dashboard: a drawing of the robot as it is built, seen from the side (a flat body
plate, the two reaction wheels at the same height like a roof, about 30° from vertical, A in front, the drive wheel under the
middle; for one day, S24, it had them as a V) whose wheels turn with their readings. The real discs are seen almost edge-on from the side; the drawing opens each
towards the viewer so that its turning shows. Our own drawing, made of
lines in code.

- **Turning is the integral of the speed.** Status lines arrive about five times a second; the drawing turns at the screen's
  rate, with the speed eased towards the last reading (0.15 s). A positive reading turns clockwise (in that drawing; since decision 54 the wheels turn the real way and at the real speed). A reading of 60 turns twice
  a second; the rate is capped so the spokes never seem to stand still.
- **Bands follow the limit in force**: the app stops a standing run at 60 and a turn at 100, so the warning band starts at 45
  while standing and at 60 while turning. The firmware's own limits are ticks outside the dial, shown only when a reworked
  firmware reported itself, and the legend then always names them. Where that firmware stops earlier than the app (in a
  turn: at 85, the app at 100), its limit is the one in force and the stop band starts there. The drive wheel has no limit of
  the app's, so it has bands only then.
- **Peaks** hold the reading furthest from zero, with its sign. They start again with the button, a new connection and each run.
- **Trends** use the dial's scale, so the three can be compared, and show the stop limit as a dashed line.
- **Reduced motion**: nothing turns. An arrow under each wheel and the numbers say the same, also while it does turn.
- **High contrast and colour blindness**: the warning band is dashed and thin, the stop band solid, and every band is also said
  in words beside the drawing. Colours come from the theme, none is fixed in the drawing.
- **Screen readers**: the drawing is a named picture whose description is every wheel's reading; each row has the same in
  words; one sentence is announced when a wheel changes its band, at most every 3 s, at once when it reaches a limit.
- **Cost**: the clock runs only while the drawing is visible and a wheel moves, and a tick only changes three angles.
- It sits between Start and the direction pad. In a small window the pad is then below the fold while running: the keyboard
  and the STOP button do not need it.

## 41. Input is shaped before the safety controller, and the page says what happens to it (2026-12-13)

The robots know fixed speeds, so "ramped input" cannot mean a ramp of speed. It means that the same hands always give the
same frames:

- **A release counts at once.** Nothing below delays a stop, and the stop keys and the controller's B button do not pass
  through the shaping at all.
- **A press counts after 40 ms** (two polls). The two keys of a diagonal never go down in the same instant; without this the
  first frame was the straight direction and the second the diagonal. A tap shorter than that moves nothing.
- **The opposite direction waits 150 ms** after the first was let go, and passes through "released" on the way.
- **Key repeat means nothing**: the keys are polled every 25 ms, a held key is one press.
- **A stick is a switch with eight positions**: a round dead zone (0.25), on beyond 0.6, off again only below 0.4, per axis.
  A stick held at the threshold no longer chatters between two frames.
- Shaping can only delay a movement or leave it out; a test with 20,000 random steps holds it to that. The 200 ms between
  frames, the dead-man, the rule that ends a turn and every other limit stay where they were, in the safety controller.

The Drive page says what the input led to: the command now; under it, why a pressed direction does nothing (not armed, not
started, the 1.5 s after a start, opposite directions, focus lost, movement locked, a paused turn, a change of direction);
how long ago the robot last accepted a frame; the run time left as a bar that empties.

A **Firmware** card shows what the robot said about itself in this connection: stock or reworked with its version, whether it
has a dead-man, the balance zeros in use and where they come from, its last report in words, its flags. Before it is read the
card says so and promises nothing. The two zero commands are buttons that exist only when that firmware reported itself;
whether one goes out is the safety controller's decision (decision 39), and the button's tooltip is its reason.

## 50. The app plays the test pattern itself (2026-12-21)

Bench day 6 asks for the same 200 s three times, from one hand release. A person who presses twelve keys by the clock makes three different runs. Approved by the owner; until then
every movement needed a held key.

- **One fixed list in the code** (`TestPattern.BenchDay6`), no editor and no file. A pattern that can be typed in is a way to send anything.
- **It lives in the safety controller** (`SafetyController.Pattern.cs`) and gives it an intent, as a key does. So it goes through the same whitelist, the same gap between frames, the same
  caps and the same stops. It has no way to write of its own, and `SourceGuardTests` see to that.
- **Every stop ends it for good.** Nothing goes on after a stop; the run does not count. Twelve kinds of stop are tested in five steps each.
- **A direction key ends the pattern but not the run**: somebody who takes hold of the controls wants to drive, and a robot that is stopped falls over.
- **A step begins when the last one is over**: a turn when the firmware says so and both wheels are below 40, a drive with its first frame. Not by the clock alone, since a turn takes 13 to 28 s.
- **It turns itself off** after three whole runs, when the link is lost, when the supervised run ends, and when another run length is chosen.

## 51. A run is replayed from its file, not through the simulator (2026-12-21)

The replay of 0.7.0 feeds the status lines of a recording to the simulator, at five a second. On the Robot page that is too coarse for a wheel that turns fifty times a second, and it cannot show a 200 Hz recording at all.

- **`RunTrack` reads the file once and answers for any moment.** Between two readings it goes in a straight line; the wheels' turns are the readings added up, so a wheel stands where it stood however the replay is paused, slowed or jumped.
- **The picture, the numbers and the charts take one `TrackMoment`.** They cannot drift apart: there is one clock (`TrackClock`), read once for each picture of the screen.
- **There is no robot in it**, simulated or real, so there is nothing to stop and nothing to send to. It is refused beside a real robot and ends when one is connected: what looks live must be live.
- **The old replay stays** for the other pages, where the status line itself is what is looked at.

## 52. The demo page runs the firmware, not a copy of it (2026-12-21)

- **The open firmware's C files are compiled to WebAssembly**, with the fitted plant beside them. A rewrite in JavaScript would be a second control law that nobody tests. `web/check.py` plays one run in the firmware's own harness and in the page's robot: every step is the same.
- **Built in CI and published from there** (`pages.yml`); no built file is committed. A change of the firmware changes the page, and a page whose robot falls is not published.
- **No package manager's bundle, no fonts, no counters**: three.js is copied as it is, and the page's content policy forbids every other origin.

## 53. The end beep tells, and decides nothing (2026-12-22)

The owner stands a few metres from the PC in a run, the controller in hand, eyes on the robot. A run that ends by its time limit or with the test pattern drops the robot with no warning there; and a
run that a rule stopped looks the same from that distance.

*Changed on 2026-12-29 (F24b, [decision 73](#73-five-beeps-and-a-last-stand-that-holds-them-2026-12-29)): five beeps, from 5 s on, each longer than the last.*

- **Three kinds of sound, each one thing.** A short high beep at 3, 2 and 1 s before a *planned* end (the run's time limit; the end of the test pattern's last step); one long tone, a fifth higher, at that
  end; a short low double buzz when *anything else* ends the run. Chosen against the two sounds there were: single notes where "release now" rises and the warning falls, above the first and below the
  second, the buzz rough where everything else is smooth, and all three at more than twice their level.
- **What is planned is the controller's word**, not the page's guess: a run's end event says `Planned` for exactly two reasons ("time limit", "test pattern done"), and `PlannedEndIn` is the smaller of
  the run's time left and the pattern's last step's. Both only read. No frame, limit, gate or moment of a stop changed, and the pattern's and the run limit's tests pass untouched.
- **A run stopped early gets no countdown.** With the run over there is nothing to count, so a stop at 2.5 s to go plays the buzz and neither "2", "1" nor the end tone. A beep more than half a second
  late is left out: a late beep would count wrongly.
- **A run of 3 s does not beep as it starts**: it beeps at 2 and 1.
- **Its own clock.** `RunEndSignal` (Core) decides, on any clock, which is how it is tested; `EndBeep` (App) looks every 25 ms on a thread of its own, not the screen's, so a busy picture cannot delay a
  beep; the end's sound is handed to that thread, so the thread that ends the run never waits for a loudspeaker. (First a timer of the shared thread pool: on the build server, with the pool busy, a whole
  countdown went missing in the test, so it got its own thread the same day.) It holds a reading and a sound, never the safety controller (`EndBeepTests`).
- **It follows the one sound setting.** A second switch would be one more thing to have wrong on a bench day. The screen shows the same: the time left, and who stopped the run.

## 54. The wheel drawing is a drawing to scale that moves only as the data says (2026-12-22)

*Changed the same day (S29, the owner: the control board is at the back): the belt is on the robot's left, so the drawing is now seen from its **left**, the front on
the left: wheel A at the left, B at the right, forward to the left, the drive wheel anticlockwise when it rolls forward. Where the text below says right it was the view before.*

The owner's order (S28): the drawing in the Wheels panel looked like an icon; make it a precise, living engineering drawing, calm, with no
decoration without meaning. It replaces the flat drawing of decision 40; the bands, the peaks, the numbers, the firmware's ticks, the words
for a screen reader and the rules for who stops where are that decision's, unchanged.

- **One true view, to scale.** The robot from its right (the belt's side, the front to the right), 1.3 units of the drawing for a millimetre,
  from `RobotShape`: the side plate with its cut corners and openings, the two reaction wheels as they really are from there (leaning discs,
  almost edge-on, their motors at the hubs), the belt with both pulleys, the tyre on its rim, the board. No perspective: a side elevation.
- **Each reaction wheel again in its own true view**, along its axle from its motor (A from the front, at the right; B from behind, at the
  left), joined to its place in the robot by a thin line. That is where turning can be seen, and the dial with the bands is round it.
- **The real way and the real speed.** A positive reading turns a reaction wheel **anticlockwise as seen from its motor** (the model's axle,
  the firmware's sign; in the data pack's run of 21 December the motor's command and the wheel's speed agree in sign 95 % and 91 % of the
  time) and the drive wheel forwards, clockwise from the right. A reading of 1 is 0.977 turns a second for a reaction wheel and 0.064 for the
  drive wheel (`RunTrack`), and that is what is drawn: no cap, no minimum. The words beside the drawing say the same ("anticlockwise seen
  from its motor", "forward"); they said "clockwise" before, which was the old drawing's way, not the robot's.
- **Fast wheels are drawn as the eye sees them.** Above about 6 turns a second the arms get a tail behind them, above 12 they give way to an
  even haze; the tail's length is the angle swept in 35 ms. The strip of tape shows which arm is which while it can be seen.
- **The motor's push is separate from the speed**: an arc arrow round each motor. With the fast data it is the command the firmware reports
  (of 3500 for a reaction wheel, of 6000 for the drive motor, whose sign is the other way round, HW-5); with the status lines alone it is the
  change of speed, as on the Robot page, and the drawing's note says which ("its command", or "its push, worked out"). Its length grows with the square root.
- **What runs with the drive wheel runs with it**: both pulleys (the motor's twice as fast), the belt's teeth, the marks on the floor, and the
  drive wheel's own speed on a straight scale under the floor, forward to the right, with the same bands as a dial.
- **The lean front to back is drawn 4 times larger, and the drawing says so** ("lean +0.3° · drawn 4× larger"), on a small scale above the
  robot whose ticks are real degrees. More than 4° real is held at 16° drawn and the note changes to "more than is drawn": a robot that
  lies is not drawn lying.
- **Standing is alive, and only as far as the data is.** With the fast data a standing robot's wheels show their fractions of a unit (the
  frame carries quarters): the arms creep and turn back. With status lines alone (whole units, five a second) a reading of 0 is drawn as
  nothing moving: nothing is added to make it look alive. Without data nothing moves and the drawing is grey.
- **The data decides the smoothness, not a filter with a memory.** `WheelMotion` (Core, receive only) adds up the way each wheel has turned
  from the frames (mean speeds, lost frames counted in) or from the status lines; the drawing follows that way with a short ease (0.05 s on
  fast data, 0.15 s on lines), so between two readings it moves at the speed last told and never further than the data went. After a gap it
  jumps; it never spins to catch up.
- **Cost, measured in the simulator through a whole test pattern with the drawing on the screen** (173.5 s, a 144 Hz display): 144 pictures
  a second, none more than 25 ms after the one before (longest 20.8 ms); the drawing itself took 0.28 ms a picture, 3.3 ms at most. The
  commands reached the simulated robot every 219 ms on average with the drawing and every 219 ms with the panel hidden; the telemetry
  every 16.4 ms in both; a stop posted the keyboard's way was a frame at the robot 32 to 67 ms later with the drawing shown (three tries).
  The clock runs only while the panel is visible and something moves; per picture a few transforms change and nothing is laid out again.
  The feed is written on the telemetry's thread and read without a lock.
- **Reduced motion**: nothing turns and nothing slides; the arrows, the numbers, the lean and the push still say everything. **Contrast
  themes**: the same lines in the system's colours; the warning band dashed, the stop band solid. **Screen reader**: as before, one named
  picture with every wheel's reading in words.
- **Labels never touch**: a test lays the drawing out from 320 to 720 wide and compares every label's box with every other. Numbers and
  names come first; what only explains (where a view is seen from, the scale's ends, the notes under the drawing) is left out where it
  would touch.
- **The panel**: the drawing takes the panel's width (up to 720), the three rows with their trends go under it side by side.
- **To watch it**: `BalanceControl.exe --screenshots <folder> --shot watch-light` (or `watch-dark`, `watchslow-light`) saves the panel about
  once a second through a whole test pattern, with one line of numbers a picture (what was sent, what the data said, what was drawn);
  `--shot measure-light` measures the above. Simulator only.

## 55. A theme change while the app runs reaches the whole window (2026-12-22)

Seen in S27, looked into in S28 (`--shot theme-settings`, `--shot theme-windows`: the theme changed in the running app, with its real
backdrop, and the colours an element inside the window gets written down after every change). Three faults, each with its own cause:

- **The window's background stayed one theme behind** when the theme was changed in Settings: WPF UI restores a window's background from
  the window's own copy of the theme, which at that moment is still the old one. So a dark theme sat on the light theme's background.
  Now the backdrop is taken off and put on afresh after every change, which leaves the background clear for it. Not while the window
  loads: changing the backdrop then throws inside WPF.
- **Everything inside the window kept the old theme** when the app follows Windows and Windows changed: WPF UI's watcher changes the
  application's dictionaries only, and the window holds copies (it must: without them the status bar kept the old colours, an earlier fix). The app now does its
  part after the watcher: the window's copies, the backdrop, and WPF UI's theme loaded once more for the next point.
- **A primary button kept the old theme's ink** from the second change on, dark on dark: WPF UI's theme gives its filled controls the
  accent colour there is when the theme is loaded, and the ink was put in afterwards. The ink now goes in first.
- The window's copies of the app's own dictionaries no longer pile up with every change.
- **Tried in the app** (simulator): light, dark, light, dark by the setting, and dark, light, dark the way the watcher does it; after every
  change the colours inside the window are the application's, the background is clear, the primary button reads. A contrast theme takes
  the path it took before. **Not tried**: Windows itself changed between light and dark (this PC's settings were left alone), and no
  look at the real screen with the backdrop behind the window.

## 56. A second pattern, usable only after the owner typed its approval that day (2026-12-23)

Bench day 8 is a data day: turns of three sizes and drives of two lengths that the model has never seen, in one hand release. That is another pattern than the one approved on 2026-12-21,
and "another pattern needs a new approval". The work order asked for it built, off by default, and only usable after the owner's typed approval on the day.

- **Still one fixed list in the code** (`TestPattern.DataDay`), and still no editor and no file. Its steps are the kinds the first pattern has: stand, drive forward or back with the keys' own frame,
  turn by 15, 45 or 90°. A test holds every frame it can send against the list of frames the app may send, and its steps against `protocol/test-vectors.json`, which the firmware's simulation plays.
- **The approval is a sentence, not a tick.** `SafetyController.ApprovePattern` takes what was typed and compares it with the pattern's sentence and today's date ("I approve the data day pattern for
  2026-12-23"). A switch can be turned on by a stray click, by a script, by a setting left over from last week; a sentence with a date cannot.
- **It lives in the controller, in memory only.** Not in the settings file, not in the view model: closing the app forgets it, and a run that begins on another day switches the pattern off and says
  why. `SetPattern` refuses an unapproved pattern whoever calls it, so no page, script or conductor can play it around the box.
- **Nothing else is new.** It plays through the first pattern's code: the same gates before each movement, the same stops, three runs a switch-on, a run limit of 420 s.
- **The law frame** (firmware 2.1.1) is decoded, recorded (`fl`) and exported (`law/<session>.csv`), and nothing in the app decides by it: what the firmware says it learned is data for the fit, not a
  measurement the safety rules may lean on.

## 57. The easy start: wide, by ear, and again with one key (2026-12-23)

The owner's order F6: the start must be fun, not a chore. He bends over the robot, cannot see the screen, and had to hold it within 1° for 1.5 s.

- **The window follows the firmware.** Open firmware 2.2.0 takes the start in his hands and catches the robot when he lets go
  ([F6-LOG](../firmware/history/F6-LOG.md), part B). For it the app asks only for 3.5° sideways and 4.5° front to back over two status lines, half a
  degree inside the firmware's own window, because the app's angles are up to 0.2 s older. Whether it moves too much is the firmware's call.
  Every other firmware keeps its narrow window: its law begins where it is held.
- **"Let go" must be true.** The firmware may still refuse a start. So the cue waits until a wheel is seen to turn, one or two status lines
  after the frame. In his hands the robot gives way meanwhile; a refused start says nothing and holds nothing.
- **A tone, not a number.** `StartTone` turns the distance to the window into one of eight steps; `CueSound` beeps higher and sooner the
  nearer it is. It says how near, and decides nothing. It follows the sound setting.
- **Run again with Enter** (a setting, off by default). After a fall he is at the robot with the wireless keyboard. Within three minutes of a
  run's end, in the same connection, Enter arms again on the strength of the checklist he confirmed before that run; every readiness check is
  made again. Three minutes because the checklist's points (the mat, the room, glasses, the switch) hold as long as he has not left. It is a
  key press at the robot: no voice, script or timer may call it, and the start by itself still wants to see the robot lying first.
- **Two start conditions dropped for 2.2.0**: the app's own "not moving" (the firmware judges it), and "it ran fast before, switch it off"
  (for the stock program, which may rewrite its zero; the open firmware never does).
- **A typed space is a space** while disarmed and nothing balances. The approval sentence of decision 56 has spaces, and each was logged as an
  emergency stop. Esc, and Space anywhere else or while armed, stop as ever.
- **Tried**: in the simulator, 28 tests of the safety core and 4 of the app. **Not tried**: on the robot, and the sounds were not heard at
  the robot by anyone.

## 58. Frames to the unicycle go without response (2026-12-24)

On [flight 1](../firmware/history/FLIGHT-1-LOG.md) a write got no answer seven times, and four runs ended by it. Bluetooth allows one write with response at a time, so an unanswered one holds back every later
frame, a stop included. The owner allowed the change that day.

- **For the unicycle only, and only if its characteristic can** (`BleLayout.WithoutResponse`). The bike's frames go with response, as before. It is still the app's one write, and a guard test holds that no other profile asks for it.
- **What is given up**: the answer. "Acknowledged" now means for the unicycle that Bluetooth took the frame, not that the module got it. Such an answer never proved that the robot acted; its telemetry shows whether it stopped, and that is
  watched after each stop as before. A dead link is now noticed by missing telemetry (0.6 s), and by the firmware's own link-loss stop.
- **Fast data stays at 25 a second in a flight pattern** unless the owner's setting says 50, and the released stick goes out every 2 s while a black box arrives, because the firmware ends a fetch after 3 s without a frame. A stop goes before both.
- **Tried**: lying and armed at 50 a second for 180 s, 191 writes, no stall (with response: a stall after 42 s); one start, whose stop arrived. **Not tried**: a long run.

## 59. A flight that runs itself (2026-12-24)

The owner's order F8, after [flight 1](../firmware/history/FLIGHT-1-LOG.md): one approval, one click, and then he only picks the robot up and lets go. What the app may do by itself for that, and what it may not.

- **It arms again by itself, but only inside a flight** (`SafetyController.BeginFlight`, the button "Fly the day"). A flight needs the day's sentence, supervised verification and the arming dialog with its checklist, once, by hand.
  Each later arming goes through the same `ArmLocked` and every readiness check, on that checklist, and only once the robot lies still, the stop of the last run is confirmed and its black box is in.
  Outside a flight nothing arms by itself, as before.
- **Every stop of the owner ends the flight, not only the run**: Space, Esc, STOP, a spoken "stop", choosing another pattern, leaving supervised verification. To go on he clicks again.
- **A run that broke off is flown again once, then skipped.** A start that was not taken is no run: armed again, at most five times.
- **Focus.** Outside a flight a lost focus stops the robot, as ever. In a flight it does not: the window's loop reports that the app is alive, which keeps the dead-man fed with a released stick, and nothing else;
  a frozen app still ends the run after 300 ms. While the window is not in front, Space is registered with Windows as a hot key for the whole PC and is the emergency stop. Registered only then, and given back at once.
- **The link.** If it drops, the robot stops itself (1.0 s) as before. The app says so, reconnects, switches supervised verification and the start by itself back on as they were in this flight, and goes on.
- **The start is asked once** with a firmware from 2.4.0 on: as soon as the robot, seen lying since arming, is within 6.5° of both zeros. The firmware waits and takes its moment (SF-13); no "hold still", no Enter.
- **The battery ends no run from the app.** Below 23.0 V in a run it says "Battery low" once. The robot's own stop (22.2 V for 5 s) protects the cells. Arming needs 23.1 V (23.5 before): flight 1 ended on one reading under load.
- **The day's sentence is kept until midnight** as the owner typed it, in the app's settings folder, and is judged again when the app starts: another day's is not taken. It is a convenience for one day, not a standing approval.
- **The black box slot by slot** (`62` with 0 to 5, then `00FD`): a slot that broke off is asked again, at most 14 asks a run; after a pattern played to its end the end ring comes last (until flight 3 it was left on the robot; its 13 s are worth it: the last seconds of a whole run have a figure of their own in `silk.py`).
- **Not tried on a robot**: any of it. Tried against the test rigs (11 tests of the flight), and since decision 60 against the app's own simulator.

## 60. The flight day is rehearsed in the app before it is flown (2026-12-24)

The owner, before flight 2: fly the whole day once against the simulator, with a broken run and a dropped link, and mend what sticks before the robot is in his hands.

- **The simulated robot plays 2.4.0** (`SimulatedUnicycle.Laws.cs`): the start that waits, the laws, the black box slot by slot, a room with two cushions. It shows that the app's part holds together; how the
  real robot moves it cannot show. The simulated owner on the Simulator page follows a flight, and has a "rough flight day" with a fall, a lost link and an empty battery.
- **Found and mended**: the pause of the fast data between two runs was counted as lost frames. The app then switched the fast data off "because the link does not carry it", and without it no law was confirmed.
- **Space from another window is watched twice**: as the hot key, and by looking at the key itself every 25 ms, because Windows gives a hot key to one program only. Only while a flight is on and the window is not in front.
- **A flight never waits without a word**: what it waits for is said aloud after 75 s ("Lay it down" after 12 s). An empty battery is said at once: he changes it and the flight goes on by itself.
- **Run 1 is flown again** after the list while the battery is good enough to arm (the owner's wish for flight 2; run 3 as well, until its curve ran into a wall that day); an empty battery then ends the flight.
- **Mended on the day** ([flight 2](../firmware/history/FLIGHT-2-LOG.md)): "Fly the day" begins with the run chosen in the list. At 25 a second the fast data stays on while at most 1 frame in 6 is missing and at most 2 status lines
  in 4 s are garbled, because below 25 there is nothing and no law is confirmed then. The roam's long legs last 5 s instead of 8: 8 s went 1.8 m and back into the wall behind the start.
- **A sentence typed in demo mode is never kept**, and is forgotten when demo mode ends: a rehearsal approves nothing for the real robot.

## 61. Come home, and the keys on a flight day (2026-12-24)

The owner's order F9, after flight 2: the robot remembers where his hands let go and comes back on one command; Space between two runs must not end the day; Enter must not get in its way.

- **The firmware holds home, not the app** (open firmware 2.5.0). The app sends the one new frame `79 78 64 00 00`, in a supervised run with the stick released, by the button **Come home** or as the last step of each
  flight 3 pattern. It shows what the robot tells in its fast data's notes (its place, its direction, "home" with how far it is) on a small map (`HomeMap`): home, the robot, the way back. Nothing is counted in the app.
- **It ends as the robot says**: "home" (also when it gave up on the way: then with how far it is), or its flag going out. A frame the robot did not take is sent again, four times at most; then the app says so and
  goes on. A run in which it gave up is still whole. A direction key ends it; every stop holds. The button is refused while a pattern plays: its last step does it.
- **Space** (`SafetyController.EmergencyStop(source, space)`): while armed or running it stops and ends the flight, from any window, as before. Between two runs, not armed, Space in the app's window sends its stop and
  the flight stays; the hot key and the watching of the key from other windows are off then (`InputService.WatchFlight`). Esc, STOP and a spoken "stop" end the flight at any time.
- **Enter does nothing on a flight day** (`SafetyStatus.FlightDay`: the day's sentence is typed): it neither starts nor arms again. Nor does it click the button with the focus (from 2026-12-25: "Fly the day" is "End the flight" by then, and Enter between two runs ended the flight in the rehearsal). On flight 2 it armed a run by hand, and "Fly the day" then did nothing without a word.
- **"Fly the day" says why** it cannot start (`SafetyController.BeginFlight` returns the reason; the Drive page shows and speaks it).
- **Flight 3's four patterns** are the flight day (`TestPattern.FlightDay`): turns, there and back, the square, roam and the wall; nothing is flown again by itself after the list (`FlightDayAgain` is empty).
- The simulator plays 2.5.0: home, the course, the soft turn; the flight day's rehearsal test flies all four runs with "come home".

## 62. Flight 4's part of the app: distance, 50 a second, and lost data that ends no run (2026-12-26)

The owner's order for flight 4: five runs that each test one thing many times; 50 readings a second, because the jolt has nothing above 20 Hz; "losing data must never end a run"; the flight that runs itself is no longer experimental.

- **A drive by distance is one frame and the robot's own work** (`SafetyController.Distance.cs`). The app asks while the robot stands between moves, sees flag 16384 come and go (or note 9), and goes on. Not taken: asked again after 1 s, five times
  at most, then the pattern goes on without it. Turns of ±180° and ±360° are in the codec, and offered by no button: only a pattern's step may ask for them.
- **A link test before the first run** (`SafetyController.Line.cs`): 60 s at 50 a second, armed, the robot lying, the released stick every 200 ms as in a run. Clean means at most 2 frames in 100 missing or damaged, at most 2 garbled status lines and no silence
  of 0.5 s. Then the flight is flown at 50, otherwise at 25; picked up too early counts as not clean. Once a flight; a link that dropped during the test is tested again.
- **Down to 25 by itself, and down for good**: missing frames, a flood of garbled lines or a stall at 50 bring 25 for the rest of the flight, also over a new connection. The run goes on.
- **What still ends a run, and why.** "A lost link stops it" is sacred, "lost data ends no run" is new: the line between them is the robot's own. From 2.2.0 on it stops by itself 1.0 s after the last frame it hears. So with these firmwares the app waits up to 1.0 s for any
  sign of the robot (a status line or a frame of the fast data), where it waited 0.6 s for the status line; while that line is late it reads the wheels and the lean from the fast data and holds them to the same limits. A write without an answer for 0.3 s
  ended a run before; now only one without an answer for 1.0 s does. Nothing is put behind such a write but a stop. An error that Bluetooth itself reports ends the run as before. **For every older firmware nothing changed.**
- **A run that breaks off is not flown again** (it was, once, on flights 2 and 3): it costs only its own test. After the five the second is flown once more if the battery reads above 23.8 V.
- **After a whole run the app says "Whole" and what comes next, and asks nothing.** On the day it still asked "on or off the tape?"; there is no tape, and the owner never wants to be asked again. The question is out since the flight.
- **The checklist's second point** is "clear floor, doors closed, stairs blocked", which is true where the robot is flown; the soft mat never was there.
- **Tried** in the test rigs (`Flight4Tests`, `LostAnswerTests`) and, as a whole day, against the app's simulator (`FlightRehearsalTests`, and by hand in the demo mode): with a clean link, with one that carries 25 and no more, and with one that gets worse in a run.

## 63. A lost link ends no run of firmware 2.9.1, and the run "The link" drops it on purpose (2026-12-26)

The owner's approval of 2026-12-26 ("a lost link no longer drops the robot"); [APP-CHANGES](../firmware/APP-CHANGES.md), row 18; the code is `SafetyController.Gap.cs`. Only after a version 2.9.1 or later was read in the same
connection. With every older firmware a lost link is what it was, and so is a link lost with nothing running.

- **The run stays.** The app says "Link lost. It holds its place." once, keeps the run, the pattern and its step, and tries to connect every 0.2 s. 1.0 s without any sign of the robot, a write without an answer for 1.0 s, or three writes in a row that
  Bluetooth refuses are a lost link too: the app closes the link and makes it again, and the run goes on.
- **A stop pressed meanwhile is kept**: said aloud, shown with the words "use the power switch", and key 2 is the first frame of the new connection. The run and the flight end at once in the app. Nothing begins again by itself.
- **"Is it still the run I left?"** The row asked for the version to be read again. Its page can be read only from a robot that lies (key 8 is not sent in a run), so the flag 32768 on page 5 answers: no firmware before 2.9.1 has it, it is up for 5 s after the
  first frame of the new link, and it is gone with the run. For a gap under 1.5 s, which the robot may not have noticed, upright and live is enough. A robot that lies, or that shows its flags without this one, has ended its run: stop first, then the black box, and the flight goes on.
- **What is left of an order** is worked out from the robot's own heading and place, once it stands. The row says "by what is left of it"; the app has frames only for turns by 15, 45, 90, 180 and 360°, and the row says "no new frame". So a rest is made of 90, 45 and 15°,
  measured again after each piece, and may end up to 7.5° off; under 5° nothing is asked. Without the fast data nobody knows what is left, and the step is over.
- **At 60 s** the voice says that the motors go off in three seconds; at 63 s after the last frame the run is over, by the link.
- **The app closed or crashed in a run**: the note of an owed stop now says that this robot holds its place. The next start of the app then sends nothing by itself while the robot balances: it says that it still runs and offers the stop. For every other robot the stop goes out first, as before.
- **A start that still waits for its moment** ends in the robot when the link is lost. The app looks when it is back: running, the run goes on; lying, it was no run and is armed again.
- **The run "The link"** (flight 5, run 2): in four of its steps the app closes its own link, for 5, 8, 5 and 5 s, and sends nothing. It is one pattern of a flight day like any other: refused until the day's sentence is typed, and refused for a firmware before 2.9.1. Its step
  texts, the page and a point of the arming checklist say what it does and that only the power switch stops the robot at once in those seconds. **No standing rule allows it; the owner's sentence on the day does**, and the ledger holds the words `.claude/CLAUDE.md` would need. A stop
  pressed in such a gap ends the waiting: the app connects at once.
- **"Fly the day" flies flight 5's four runs.** Flight 4's five stay in the list; chosen, they fly as on flight 4, with run 2 once more above 23.8 V. Flight 5 has its repeat in its list, so nothing follows it.
- **Tried** against the app's simulator, which plays 2.9.1 (`LostLinkTests`, `Flight5RehearsalTests`: the whole day clean, with a loss in every run, with a fall in a gap, with Space in each of the four gaps). **Not tried**: a real Bluetooth link, a real robot, and the rehearsal on the screen, whose built app
  lies in a folder this mode may not touch.

## 64. Why 50 readings a second gave way on flight 4, and one step down, not two (2026-12-27)

The owner's order for flight 5: "try 50 readings a second again; find out why the link gave way after 1.9 minutes; the drop to 25 must stay automatic, and only one level of it: losing data never ends a run"; and run 3 once more above 23.8 V.

- **What happened** (the notifications of flight 4's recording, byte by byte). The link was not too full: 870 of 960 bytes a second, as in the minute before. At 15:54:59 the radio was silent for 0.32 s. The robot wrote on, 280 bytes, into its Bluetooth module, whose
  buffer holds about 200: it overran. A piece of the stream jumped ahead by 12 frames, then the module went back and sent 11 of them again. **Seven frames were really lost.** The app took the way back for 21 lost ones and one cut for ten damaged ones, 43 of 241, and went down to 25.
  At 25 the same silence is 180 bytes and loses nothing.
- **How often** ([`link_silence.py`](../research/data-pack/scripts/link_silence.py), 73 minutes of six days): 11 silences over 0.24 s, the longest 0.32 s. Three of the four in runs with a known place came at the far end of a lap with the robot facing back, where it is a tenth of the
  time: the way from its antenna to the PC, not the rate, decides. That is four cases, a lead and no proof. **Flight 5, the same day: 10.7 minutes of runs at 50 a second, 3 of 32,215 frames lost, no step down.** Its one long silence, 0.34 s near home, lost no frame at all: not every silence overruns the module, and the place is no rule.
- **The decoder takes a step back as one** (more than 16 of 32 frames ahead is a step back): nothing is counted as lost for it, and one cut in the stream is one damaged frame. The export puts such frames in their place and leaves the second copies out: the run is not cut there.
- **One gap at 50 is waited out.** Only a second stretch of 4 s with more than 4 in 100 missing within a minute brings 25; frames that stop for 0.6 s, a status line that stays away, a slow write or a flood of garbled lines still do at once. The minute's test before the first run is as it was.
- **There is no step below 25.** The app used to switch the fast data off when a fifth of it was missing at 25; now it keeps what arrives and says so once a minute at most.
- **Run 3 once more**: "Fly the day" flies "out and back" again after flight 5's four if the battery reads above 23.8 V at rest, as flight 4 did with its run 2.
- **The arming dialog has the points to confirm first**, above the checks: a flight day has seven, and the last of them and the Arm button were below the edge of the window (seen in the rehearsal).

## 65. The gyro's calibration at a wall, and flight 6's day (2026-12-27)

The owner's order F17 approved the frame `79 78 66 LL RR` and the calibration by hand; F18 built the app's half (row 21 of [APP-CHANGES](../firmware/APP-CHANGES.md)).

- **Who listens and who sends.** `GyroCalibration` (Core) is fed the fast data and hands back what is to be said; it knows no link, no frame and no controller (`SourceGuardTests`). The `SafetyController` owns it and sends the one frame, in one place, through the same write path as
  every other. The conductor is only the voice: it speaks what the controller says, as the countdown's words before, and still never gets the controller.
- **The frame has its own gate.** `FrameEncoder` builds it only for a caller that says the motors are off, and `SafetyController` says so only when nothing is armed, no run is on, the last stop is confirmed and no wheel turns by the robot's own readings. It cannot be built with -128.
- **When it is sent**: once after each connection, when the settings were read, if a calibration of this robot is kept; and once at the end of a calibration. Never without one: a scale that was told, also `00 00`, changes which way round a half turn goes.
- **Kept by a hash of the robot's address**, in the app's settings folder, as the robot's lock is named: the address itself is never stored. What a simulated robot was found to have stays in memory and never reaches a real one.
- **The button is on the Drive page**, beside "Fly the day", not on the Robot page as the row said: the Robot page only shows, and a test holds it to having nothing that sends.
- **Fast data at 25 a second during a calibration**, whatever the flight's own rate is: a stand is judged over 1.5 s, and 25 rows a second are enough.
- **A wrong number of turns is judged after 4 s of standing**, a right one after 1.5 s: he may be taking a new grip. A left half that was good stays when the right one is asked for again. After three refusals of one half the calibration is off, and the day goes on without it.
- **In a flight** the checklist is confirmed once, before the wall. The app then disarms for the calibration and arms by itself for the first run, as it does between runs since flight 2. A lost link begins the calibration again, after he has laid the robot down (its settings are read only
  from a robot that lies). Space between runs ends nothing, as ever; Space during a calibration that the button began ends it.
- **The robot has the last word**: note 13 says in every run with which scale it flies. If it says another than it was told, or says nothing within 4 s of fast data, the app warns "The run flies without its calibration" and the run goes on.
- **"Fly the day" flies flight 6's four runs** between two calibrations and needs 2.9.3 or later. Flight 5's and flight 4's patterns stay in the list. No run has a lost link on purpose, so the checklist has six points again and not seven.
- **The simulator's gyro is off** by 1.4 % and creeps, plays 2.9.4, and its hands turn it by button: three turns left, three right, or two where three were asked for.
- **Tried** in tests: the whole day clean; a half with two turns for three; refused three times; a link lost at the wall; two calibrations that do not agree; Space between runs; a kept value told once per connection; a run without its calibration; a firmware before 2.9.3, which is offered none of it.
  **Not tried**: a real wall and a real gyro.

## 66. Ten spins, the arrow keys, and the shows: flight 7's part of the app (2026-12-28)

The owner's order F19 approved the patterns, the turns by 5° and the higher stop of the drive wheel; F19 built the app's half (row 22 of [APP-CHANGES](../firmware/APP-CHANGES.md)).

- **The scale comes from the floor, not from a wall.** After ten spins the robot stands; the owner turns it with the left and right arrows until it faces as when his hands let go, and the up arrow says so. Ten whole turns were then made, and what the gyro counted is in the fast data: the ratio is the scale for that side. Each side is kept apart (ten left, ten right), and the side not measured stays as it was.
- **The arrow keys are a step of a pattern** (`PatternAction.Align`, `SafetyController.Align.cs`), in the two spin patterns only: outside that step the arrows drive, as ever. In it they send no direction frame; a press asks for a turn by 5° through the gate of every turn (the wheels' room, no turn under way), once the key is released. Space, Esc and STOP stop as ever.
- **Two frames more for command 10** (±5°), in the list of frames the app may send and in `protocol/test-vectors.json`; the turn's own gate refuses them outside the step.
- **20 s without a key and it goes on**, without a scale; each key begins the 20 s again. A count more than 4 % from ten turns is a mistake (a spin too few, a key the wrong way) and gives no scale.
- **Told with the motors off, after the run**, as after a calibration at a wall: the frame and its gate are those of decision 65. The next run's note 13 says what it flies with.
- **A show is a pattern like any other**: the day's sentence, one hand release, every stop. Chosen in the list, "Fly the day" flies that one alone; the day's seven are the spins, out and back faster, turns the same way and the three shows.
- **The pirouette show turns a quarter the other way before each full turn**: that leaves the reaction wheels turning the way that pays for the full turn (simulated: it then waits 1.7 s for 3.1).
- **After the seven the shows go round until the battery no longer arms** (the owner's order for flight 7, 2026-12-28; it was twice more above 23.8 V): one checklist for all of it, and Space ends it. **Once "the eight" broke off, the later rounds leave it out.**
- **The versions 2.0.0 to 3.9.9 are the open firmware.** The version is the third number of the fourth settings page, where the stock program has 0 (`UnicycleFirmware.Read`: its last three numbers are all 0), so 3.0.0 cannot be taken for it.
- **The wall is out of the day and no ritual is asked**: no calibration before or after the runs, no Space test in any checklist or voice; the calibration's button stays.
- **Tried** in tests (`Flight7RehearsalTests`): the day's seven in their order; the arrows turning it and the up arrow giving a scale; 20 s without a key; a count that is no scale; an arrow outside the step; a firmware before 3.0.0, which is offered none of it. **Not tried**: a real robot, and how well an eye sees "as at the start".

## 67. The lab, arcs and the lean of 14°: flight 8's part of the app (2026-12-28)

The owner's order F20 after flight 7 ("jagged, too slow, it must stop to turn"; "the robot decides, in flight"), with his approvals in `.claude/CLAUDE.md`. Firmware 3.1.0 has the lab, six sets of the standing wheel's hold and arcs; the app only asks for them.

- **One frame, eighteen values** (`79 78 67 hi lo`, `CommandKind.Lab`): the lab's four programs and its end, the hold's six sets, seven radii. The codec has these and no other, so "bounded values" is a list, not a range; `ForbiddenReason` refuses the rest of the 65,536. Only a step of a flight pattern makes one, and `FrameEncoder` refuses it outside a supervised run.
- **The steps wait for the robot's flags, not for a time** (`SafetyController.Lab.cs`): the lab is over when flag 16384 was seen up and is out again; an arc when flag 32 is out; a status line that was under way when the frame went out is not believed. A step that is not taken is asked for five times and then given up: the pattern goes on, the run counts, and the journal says so. A day of ten runs must not end on one lost frame.
- **An arc is asked for only while the drive's flag is up.** Without a drive under way the same frame would be a turn on the spot, ten of them a minute of spinning; then nothing is sent.
- **No gate on the reaction wheels before an arc.** The app's turns wait for calm wheels; an arc cannot wait, it is asked for while the robot rolls. The firmware ends an arc whose wheels are spent, and the app's stop above 120 holds as ever.
- **The set the lab kept is held in the app, not on the disk.** The robot keeps it until it is switched off; the app tells it again at the beginning of the runs after the lab, which matters only after a power cycle within the day. Tomorrow's robot may be another (a belt, a tyre): tomorrow's lab decides again.
- **14° only where the owner said**: a pattern with an arc or the lab, while it plays, on a firmware that has them (`StopLeanLocked`). The sprint and the fast turns on the spot keep 8°.
- **The day's list is flight 8's ten**, the lab first so that the nine after it fly with what it found; flight 7's list stays to be chosen, as every day before it.
- **Tried** in tests (`Flight8RehearsalTests`); **not tried**: a real robot, and whether a status line five times a second is quick enough to see a quarter arc of 15 cm begin and end (the step then takes 0.4 s longer, no more).

## 68. The lab's sets are said aloud, and flight 8 fits the landing (2026-12-28)

The owner's order F21. The robot scores its holds by numbers; the owner sees which one looks best, and can only say so if they know which it is.

- **The robot tells, the app speaks**: 3.1.1's note 21 carries the slot, and the app says "Set N." only then. The app does not count the sets itself: a lost row would put every number after it wrong; so a lost row costs one word.
- **Speed was not traded for floor, the runs were shortened**: the drive before a curve is 36 cm (73), the slalom has four bends for five and 42 cm of drive for 104, the eight first moves 31 cm away from the right-hand wall for its second circle. At the sprint's speed a curve of 45 cm ends more than 1.0 m to the left with what it rolls until it stands: it is flown at the dash only.
- **Flight 8 needs 3.1.1**: with 3.1.0 the ladder's first circle of 45 cm would be refused, and the simple laws would be missing from the lab.
- **Tried** in tests (`Flight8RehearsalTests`); **not tried**: a real robot.

## 69. After flight 8's ten: the lab once more, then the wild ones until the battery is low (2026-12-28)

The owner's order of the day, in [FLIGHT-8](../firmware/history/FLIGHT-8.md) before the sentence. `TestPattern.Flight8DayAgain` is the lab once more, then the circles, the fast eight, the ten spins and the sprint, round after round.

- **The lab only above 23.6 V at rest**; below it is left out and the wild ones follow. They ask only for a battery that arms, as flight 7's shows did (`TestPattern.AgainAbove`).
- **A run that broke off twice in a flight is left out of the later rounds**, whichever it is; "the eight" of flight 7's shows after once, as before.
- **His own pick of a set is not told to the robot**: the app holds only what a lab kept. He ordered it only if it needs no new code.

## 70. The pull, the starting place and the weight (2026-12-28)

The owner's order F22, for flight 9.

- **The pull is told in the robot's own unit** (units/s² of A + B: "Pull left 8.1"), not a count of speed ("0.6") as the order had it: the recordings show it does not depend on the speed.
- **The weight goes on with the robot switched off.** The app asks for it only after the black box is in (it is lost at power-off), and arms nothing until the link was gone and is back.
- **The lean is measured from where the robot balances**, followed with 2 s and held within 4.5° of the stored zero; else a weight would leave 4° of the 8. In a pattern that leans it does not follow. The limits themselves are unchanged, and only firmware 3.1.2 or later gets this.
- **"End the flight" disarms what has not started.** A run under way goes on as before: ending a flight must not drop the robot.
- **The start still comes as soon as the robot is raised** (F8: no holding still). So he carries it lying or tipped to the place the app names.
- **The eight is of 15 cm now**: two circles of 30 cm need more than the landing's 1.3 m.
- **Tried** in tests (`Flight9RehearsalTests`); **not tried**: a real robot.

## 71. What the lab's tuning kept is told again (2026-12-29)

The owner's approval F23: "the robot ... keeps what won until power-off. One new frame may send such numbers, bounded, in lab patterns only." Flight 9 switches the robot off after its third run, for the weight, so
without this the four minutes of tuning would serve one run.

- **The app keeps only what the robot itself said** (note 28: a number 0 to 3 at 70 to 130 per cent). It has no way to enter a number, and nothing outside the bound is kept, so nothing outside it can be sent.
- **Told where the set is told**: at the beginning of a run, in the step that tells the set a lab kept, one frame `79 78 68 NN VV` for each number kept, 0.4 s apart; only to a firmware 3.2.0 or later read in the same
  connection, in a supervised run, with the stick released. No button sends it.
- **244 frames and no other**: the codec builds a frame only for those, and refuses every other argument of `68` (`OpenFirmwareTests`).
- **No read-back that ends a run**: the robot answers each with note 28, which the app shows; a frame that is not taken leaves the computed number, which is what the robot has after any switch-on.
- **Tried** in tests (`Flight9RehearsalTests`: the tuning, the switch-off for the weight, the number told again); **not tried**: a real robot.

## 72. An order while another is under way, pushes in a drive, and the score (2026-12-29)

The owner's order F24: "Take every new command in the tick it arrives. The newest one wins"; and for flight 9 "most of the time into speeds above 0.3 m/s ... with small known pushes mixed in. Add a score: orders done right out of 100".

- **Read as approved by that order, and to be said to the owner**: the set `67 01 04` ("as a new set of its own"); the lab's push frame `67 00 02` inside a drive by distance, where 3.3.0 gives one push within the lab's approved
  bounds; a turn asked for without a look at the reaction wheels with 3.3.0, whose own rule for them is in the firmware. **No new frame and no new argument.** Every stop of the app stays: 8° and 14° of lean, a reaction wheel above 120.
- **A push that comes late is not sent**: the app looks at the robot's own flag for a drive under way, and the firmware refuses the frame for 1.5 s after a drive, so that it can never begin the lab's whole program by accident.
- **The score judges, it does nothing**: no limit, stop or repetition hangs on it. 1.0 s for "at once", though the robot's own share is 0.1 s: the link and 25 to 50 readings a second lie between. The simulation counts by the same rules.
- **Tried** in tests (`Flight9RehearsalTests`: the whole day with 3.3.0, the score's rules, the larger box); **not tried**: a real robot.

## 73. Five beeps, and a last stand that holds them (2026-12-29)

The owner, who flies from a few metres away: before a planned end he mostly heard one beep, and then the motors went off. The order: one beep each at 5, 4, 3, 2 and 1 s, each longer than the last.

- **The cause.** A pattern's steps take as long as the robot needs, so its end is known only once its last step runs. That was a stand of 1 to 3 s, and in flight 9's slalom and curves a step without a time after it: the
  seconds before were already past, and `RunEndSignal` rightly leaves out what is past.
- **Every pattern ends with one stand of at least 6 s**: 5 for the countdown, 1 to see it coming. `TestPattern` makes it so itself, whatever a pattern is written as (stands at the end become one), so that a new pattern cannot
  forget it. Every flight pattern has exactly 6 s; a run becomes 1 to 6 s longer, standing at home.
- **0.10, 0.20, 0.35, 0.55 and 0.80 s**, one note: the length alone tells how near the end is. Each is over before the next, because Windows plays one of these sounds at a time.
- **Unchanged**: the end tone, the low buzz of a run cut short, no beep for a second that is past or half a second late, and every frame, limit and stop.
- **Tried** in tests: every pattern of flight 9 is played to its end by the whole Core with the simulated robot, and all five beeps come within a tenth of a second (`Flight9RehearsalTests`), the whole day too; the last step of
  every pattern in the app's list (`EndBeepTests`). **Not tried**: heard at the robot.

## 74. The app lets the set that answers lean to 14° (2026-12-29)

The owner, after flight 9: "less rules to stop us from tilting more".

- **What the 8° did.** In flight 9's hard stop the robot leaned back 8.70° as it braked from 0.52 m/s, caught itself, and stood at 5.4° and 0.08 m/s when the app's stop arrived. The rule ended a run that had succeeded.
- **From now on** the app's stop for the lean is at 14° while any pattern made for 3.3.0 or later plays, not only in one with an arc or the lab. In every other run, by hand and with older patterns, it stays at 8°. No new number: 14° is what the owner approved for curves and labs (F20).
- **Not changed: the robot's own 15°.** The owner's word that morning was "The 15 degree stop stays as it is", and the evening's sentence does not name it. The number for that decision is in [flight 9's log](../firmware/history/FLIGHT-9-LOG.md): braking from 0.5 m/s even the weakest simulated robot can be caught from 29°, rolling fast the way it leans only from 4°.
- **Tried** in a test (`Flight9RehearsalTests`: the hard stops at 14°, an older drive at 8°); **not tried**: a real robot.

## 75. Long runs in blocks, a run that goes on, and a lean stop that lets the robot brake (2026-12-29)

The owner's order F25: "we need to make testing longer, and less start and stop"; "One run may last up to 12 minutes"; "After a fall or a stop the run goes on at the NEXT block:
the owner only stands the robot up"; "The app's lean stop no longer cuts in before the robot's own front to back while it brakes". Built in F25 for firmware 3.4.0 and flight 10
(row 30 of [APP-CHANGES](../firmware/APP-CHANGES.md)); tried in `Flight10RehearsalTests` on the app's simulator, not on a robot.

- **A block** is a step that carries a name (`PatternStep.Block`): the app says the name as the block begins. Flight 10's blocks stand 2 s, tell their laws and their set, make
  their moves and end with "come home", so the place is put right before the next one.
- **Twelve minutes** (`TestPattern.LongRunLimit`) are taken only from a pattern that has blocks. Why not for all: by hand and in the older patterns nothing puts the place right
  on the way, and seven minutes were what the owner had approved for them.
- **A run that goes on.** When a run in blocks ends before its last block (a fall, a stop of the robot or the app, Space between runs does not count: it ends the flight as ever while
  armed), the flight that runs itself keeps that run and remembers its next block. It arms again as between two runs: the same checklist, every readiness check, the black box
  first. The run then begins at that block, says "It goes on with: ...", and stands 5 s from the moment the robot has taken the start (no push in the first seconds: F25's log,
  part 3). A start that is not taken leaves the place in the run where it was. A fall in the last block ends the run; the run then counts as broken off, as before.
- **The lean stop.** In a pattern made for 3.4.0, with 3.4.0 or later read in the same connection, the app's 14° count sideways as before and front to back only beyond 7° more
  (21°): the robot's own stop there is 20° while it brakes and 15° otherwise, so the robot's comes first in both cases. Why 7 and not "no stop": a robot whose own stop failed
  is still switched off by the app one degree later. By hand and in older patterns nothing changes.
- **Not done**: the app does not say note 29 (the lean the robot read); the page of the app in the browser does not have flight 10.

## 76. Flight 10's run B flies the rules against the law (2026-12-30)

The owner's order F26: "FLIGHT 10 becomes 3.5.0's: the same three long runs, but run B flies set 5 and set 6 in pairs (5, 6, 6, 5) on the slalom, tight curves and the
eight." Built in F26 for firmware 3.5.0 (row 31 of [APP-CHANGES](../firmware/APP-CHANGES.md)); tried in `Flight10RehearsalTests` on the app's simulator, not on a robot.

- **Set 6** is the hold's set whose arcs are steered by a plan and a law ([CT-52](../firmware-spec/03-control.md)). The frame `79 78 67 01 06` exists since 3.1.1; with the
  algorithm's firmwares the app sends a set only if that firmware has it, so set 6 goes out only after a 3.5.0 or later was read in the same connection.
- **Flight 10's three patterns are made for 3.5.0** (`UnicycleFirmware.FirstWithArcLaw`): with 3.4.0, which has no set 6, "Fly the day" says why it cannot start.
- **Run B** is twelve blocks: for set 5, 6, 6 and 5 the slalom (two laps), tight curves (20 and 15 cm) and the eight, each said with its set ("the slalom, set 6"). Why in
  pairs that mirror each other: what drifts over ten minutes (the wheels' winding, the battery, the motors' heat) then counts for both sets alike. Until F26 run B flew the
  orders and the turning under sets 5 and 4; set 4 is still there by hand (`67 01 04`).
- **Run B's eight is smaller than run A's**: a step of 26 cm to the left and a drive of 31 cm (36 and 42 in run A). Under set 6 a full circle is cut before it begins to
  what its wheels can pay, the drive rolls out where that leaves it, and with run A's eight the block was 114 cm wide to the left in 9 of 10 simulated robots, on a landing
  that has 100.
- **Not done**: the app does not say when an arc was cut (note 5) or note 29; the page of the app in the browser does not have flight 10.

## 77. A block that falls twice is left out, and the free ride goes round (2026-12-30)

The owner's additions to flight 10, made before the day's sentence was typed (row 32 of [APP-CHANGES](../firmware/APP-CHANGES.md); [the plan](../firmware/history/FLIGHT-10.md)): "Falls are
data. After a fall the run goes on at the next block. A block that falls twice is left out of that run." "Run C goes round until the app no longer arms or I say stop."

- `SafetyController` counts, for each block of a run in blocks, how often a fall or a stop ended it; a block that broke twice is passed over when the run goes on. A lost link and a refused
  start are not counted. The count begins anew when a run begins at its first step.
- A run in blocks is never dropped from the later rounds because a round of it broke off, and a run played to its end leaves nothing to resume.
- Tried in two new tests of `Flight10RehearsalTests`, and flown on 2026-12-30: "the ride" broke twice and was left out ([the log](../firmware/history/FLIGHT-10-LOG.md)).
- **Seen on the day**: with the ride left out, run C was one minute of turns on the spot. For a run whose blocks are the same block, leaving it out leaves nothing worth flying.

## 78. Set 7, flight 11, the yardstick, and a hit that ends the figure (2026-12-30)

The owner's order F27 (row 33 of [APP-CHANGES](../firmware/APP-CHANGES.md); [the log](../firmware/history/F27-LOG.md), [the plan](../firmware/history/FLIGHT-11.md)): "The app reports the yardstick at every start
and may learn from it; nothing for me to do. After a hit it says so, stops the figure and does not drive on as if it knew its place."

- `67 01 07` is one more of the hold's frames, sent only to a 3.6.0 or later (`UnicycleFirmware.FirstWithRoom`); the shared test vectors have it, and set 8 is the forbidden one now.
- **Flight 11** is three runs in blocks under set 7, begun "back, in the middle" (65 cm from either side wall): the two models disagree on the side the robot drifts to, so neither side gets less.
  Every run turns as far left as right (a test adds the degrees up), which also makes one wrong gyro scale harmless.
- **The yardstick** (`SafetyController.Forward.cs`): a second and a half after the robot has taken a start, its heading is held against the first start of the connection; written to the journal with
  every firmware, said aloud from 3.6.0 on. Not at the start itself: the owner's hands are still on the robot then and "let go" comes first. The app only reports; it tells the firmware nothing.
- **A hit**: the firmware's note "a wall" (or "rolled back"), in a pattern made for 3.6.0, ends the block by the app's stop, the same way a fall does, and a run in blocks goes on at its next block.
  **Why a stop and not a stand**: the robot no longer knows its place, "come home" would drive on as if it did, and a robot that stands where it hit can only be moved by hand. The cost: it goes
  down once more than it had to; and a "wall" that the firmware only believed (3 in 192 simulated runs on an open floor before the firmware's CT-56, none after) ends a figure too.
- Tried in `Flight11RehearsalTests` (the day's list, every run flown whole on the app's simulated robot, a wall 1.5 m ahead in the slalom, no hit rule for flight 10's patterns). Not flown.

## 79. After flight 11: always from the rear centre, more lean, a way back (2026-12-30)

The owner's words are in [the log](../firmware/history/FLIGHT-11-LOG.md#the-owners-words). Read so until the owner says otherwise:

- **Every run starts from the rear centre** of the landing, and every pattern is sized from there. "Back right" and "middle" are no longer used for new patterns.
- **More lean** is the first goal of the next firmware, within the stops there are (15° sideways, 20° front to back while it brakes). What holds it back is the guard, not a stop.
- **The sound**: the drive motor's switching goes above hearing if the driver stays cool.
- **Where it started**: [what was found and what is proposed](../research/RETURN-TO-START.md). Nothing is bought or built before the owner decides; a camera would need a new word on "no video".

## 80. Set 8, the limit run and flight 12 (2026-12-31, F28)

The owner's order and approvals are in [F28's log](../firmware/history/F28-LOG.md), word for word. Decided in the session, the owner asleep ("Don't ask: decide and write it down"):

- **The limit run's frame is `79 78 69 KK VV`** (PR-33): 01 the lean front to back (8 to 26°), 02 the lean into an arc (8 to 22°), 03 a tip on the spot in tenths of a degree (5 to 100), `00 00` its end. The planned
  leans stay 4° and 3° below the robot's lean stop of a limit run (30° and 25°), so that the stop is what ends a rung, not the plan itself. **The app's stop** is at 27° sideways and 34° front to back while a rung of a
  limit run is flown: behind the robot's own, as approved. Outside a limit run every stop of the app and the robot is as on flight 11.
- **A rung that breaks off counts for its ladder, two end the ladder, twelve end the run** (the owner: "harder step by step until it fails twice, then the next; at most 12 falls"). A stop of the robot counts as a fall
  does: its motors go off and it lies. What a ladder held is its highest rung flown whole; the app says it and keeps it until it is closed.
- **Run C leans by 80 % of what run B held**, front to back by the hard stop's ladder, into an arc by the circle at speed's. Below the frame's least (8°) nothing is told and the plan is the firmware's own.
  *(After the gate, below: what a ladder held for sure, the lower of two ladders front to back, 12° at most.)*
- **The hard stop is flown as two ladders**, from full speed and from 0.33 m/s: simulated, from full speed the wheel-speed stop ends it at 16 to 18°, so the lean's own limit shows only from the slower roll.
  **No stop was moved for it**: the wheel-speed stops are among the sacred ones, and the number goes to the owner.
- **The true place moves home, not the order under way** (`6A`, PR-34): a number that arrives late over a radio must never steer the body. **The drive's PWM is 20 kHz after switch-on**, and `6B` goes to 10 and back
  (PR-35); run A flies the same two legs at each so that he can say which sounds better.
- **Sets 2, 3, 4 and 6, the lab's pairs and tuning and command 68 are gone** (PR-36); the app keeps their frames for older firmware and does not send them to 3.7.0.
- **The eight is not in run A**: at 0.5 m/s it does not fit the landing's width from the rear centre for nine robots in ten.
- **3.6.0's driver cut the command at 6,000**, so flight 11 flew without the 7,000 approved for a catch. 3.7.0's driver takes them; said in the plan and the log, since it changes what the robot does on the day.
- **After the gate (two adversarial agents, one attack each, [F28's log](../firmware/history/F28-LOG.md), section 11)**, each decided the narrower way:
  **a limit run's plan ends** with `69 00 00`, "come home", the link's hold, a direction and the run, and its wide lean stop goes within 3 s of that, once the body is back within 10° (ended in mid-lean it would
  otherwise stop the motors in that tick); another set ends it at once; a limit is refused in a drive by distance and on the way home. The owner's words were "over at the end of the run": this ends it sooner, never later.
  **The app's 27° and 34°** hold only while a limit is told, and 3 s longer. **Every rung of a stop begins 62 cm ahead**: a stop that fails rolls back 60 to 84 cm, and the wall behind is at 50.
  **Run C leans by what a ladder held for sure**: its highest rung flown whole below the first that broke; front to back the lower of the hard stop's and the long lean's, and **12° at most** (a ride that plans 14°
  ends at the wheel-speed stop in half the simulated runs). **A limit and a PWM rate are confirmed by the robot's note** and asked again if lost; a rung whose limit was never confirmed does not count.
  **A true place moves home by at most 20 cm and 15° a fix and 40 cm and 45° a run**, and **the app hears the camera tool only when started with `--camera`**: off by default, as every experimental path.
- **The tick's limit is 2.9 ms from 3.7.0 on** (2.6 before; 2.75 in 3.7.0's first build, see decision 81): a tick of set 8's sprint with an arc takes 2.67 ms, the one in which the arc is ordered up to 2.81, set 7's longest 2.63. The owner asked for 0.2 ms to be freed first; that was not reached, and
  [BUDGET.md](../firmware/BUDGET.md) says what was tried. Half the tick is no longer free; SF-9 (4.0 ms three times in a row) is 1.3 ms away and unchanged. His to take back: `67 01 07` and `67 01 05` are shorter.
- **A note at every start and every 30 s tells the gyro's zero about the vertical and the sensor's temperature** (note 33, set 8): flight 12's recording will say whether forward drifts with the warming.

## 81. The catch map, SF-21's wait, the guard at twelve, wound circles (2026-12-31, F28, the owner's addition)

The owner, asleep, added deep work to F28: a map of what any law could catch, no take-back that is not a real fault, circles with the wheels' budget planned.
Decided here, his to take back; the numbers are in [F28's log](../firmware/history/F28-LOG.md), sections 13 to 15.

- **SF-21 waits in a catch, under set 8 only**: the catch map showed that the rule for a drive wheel without hold ended catches that physics allows (a shove of
  118 deg/s standing where 202 can be caught). It waits while the body falls off its plan (6.6 /s times the lean plus the rate, 40 deg/s or more) and for at most
  half a second of falling in all (a purse that two seconds without a fall fill: the second attack proved that "in a row" never ended for a robot held softly
  and swung to and fro). A robot lifted or clamped and held still does not fall off a plan, and is stopped as before. **The price**: one swung to and
  fro in the hands is stopped later, and by the wheel-speed stops or the lean stop, not by this rule (simulated: lifted, after 0.8 to 1.3 s in the middle,
  3.6 at most in 32 robots and 5.4 in 1,200 runs, where set 7 needs 0.2 and 0.8; held softly on the floor 2 to 2.6 s for 1 to 1.6). No shorter wait bought
  it back (0.1 and 0.2 s: the same), so it is the wait or the catch. Taken, because every such robot is still switched off by a stop that waits for
  nothing, the catch is the order ("lean hard and counter with acceleration"), and nobody lifts a robot that balances: Space comes first. `67 01 07` is the
  rule as it was, without a write. For F29, measured (`python algorithm/live/air.py`): the wheel's own speed tells nothing (it changes alike on the floor and in the air), the body's answer
  does: over 0.1 to 0.2 s that begin 60 ms after a shove, the pitch rate changes by 52 to 109 % of what the wheel must have done to it on the floor, and by
  -41 to +47 % in the hands. SF-21 judged by the change of the rate, not by the rate, would need no wait. SF-21 is not sacred (the owner, F9). The other sets have
  the rule as it was.
- **The guard hands the robot to the old law after twelve half swings, not six.** Of 58 take-backs in 128 simulated runs of flight 12 none was needed (123 runs
  whole without any guard for 122 with it), and three were followed by a fall that did not happen without them. With twelve, 6 take-backs are left, each in a curve
  at speed with the drive's command at its limit. On the model before, the pessimist's, it makes no difference that 64 robots could show (6 and 7 falls in 64
  short drives; set 7, which flew flight 11 without a fall, 11); that the proof's check there had passed was the luck of its 16 robots, and it is a known fail now, with 64.
- **Flight 12's circles begin with a half turn the other way**, in the plan and in the app's patterns, with frames the app had: the wheels' purse is planned by
  the plan, not by the firmware (1,224 bytes were free then). Two simulated circles in three come round, for one in four.
- **The tick's limit is 2.9 ms.** The budget had timed each set on one simulated robot; when the guard's change moved that robot's path, the tick in which an arc
  is ordered at speed showed 2.76 ms, and on other robots up to 2.81. The budget now flies three robots a set and takes the longest. Nothing in the firmware
  made the tick longer; the first number was one sample. SF-9 (4.0 ms three times in a row) is unchanged.
- **80 % of what physics allows is not reached** (78 % front to back standing, less rolling and sideways): written down as a known fail of the proof, with what
  ends a catch early, for F29.

## 82. SF-5 in a limit run, and rules as dials (2026-12-31, F28, the owner's second addition)

The owner, as 3.7.0 and flight 12 were frozen: "we have too many rules, and progress is slow because of them. The freeze is lifted for this one thing". His decision:
"In LIMIT RUNS only, told and ended like the lean stop there: SF-5's limits go from above 70 counts a tick for 10 ticks to above 95 for 10, and from above 52 for 100 ticks to above 70 for 100. In simulation 55 of 70 break-offs of flight 12's run B were this stop: we would have measured our rule, not the robot. Everywhere else SF-5 stays as it is. Make the plan in a limit run use that room. Extend the ladders until the BODY breaks them, not the stop. Check again that rungs keep clear of the wall behind, and that a lifted robot in a limit run is still switched off."

- **Built**: `SF5_LIMIT_FAST` 95 and `SF5_LIMIT_HIGH` 70 (`fw_defs.h`), taken by `sf_run.c` exactly where SF-1 takes its 30° and 25°: while a limit run is told and
  until its wide stops go (at most 3 s after its end, once the body is back within 10°). The tick counts (10 and 100), the stop for a drive at its limit, SF-21 and
  every other stop are as they were. Outside a limit run nothing changed: sets 5 and 7 are tick for tick 3.6.0's, as before.
- **"Make the plan use that room"**: front to back the plan already took all the motor has in a limit run (7,000 of the command), and the wheel's run ahead of the
  body was what SF-5 cut. Simulated now, the planned lean tops out near 21° with the wheel at 0.95 to 0.99 m/s: the motor's end, not a rule. **In arcs the room was
  tried and taken out again**: an arc that may plan up to 0.77 m/s in a limit run leant 13 to 15° instead of 12, and its circles left the landing (86 cm to the left
  and 84 to the right of the middle, the walls at 65). What bounds a circle's lean is the rate of turning (about 215 °/s in an arc) times the speed, the reaction
  wheels' purse and the landing's width, no stop: that is in the list of dials for F29.
- **The ladders**: the hard stop goes to 20° (12, 14, 16, 18, 20), the long lean stays at 12 to 20°, the slow stop ends at 23° (26° told nothing 23° did not, and
  the run has twelve minutes: 688 s in the app's rehearsal). Rungs of 23° and 26° from full speed were flown in simulation and are as 20°. Circles and the catch are
  as they were: no stop ended them.
- **The wall behind**: with the wider stop a stop that fails rolls back at up to 0.99 m/s; begun 62 cm ahead it came 58 to 60 cm behind the start, the wall at 50.
  A ladder's stop now begins 125 cm ahead and stays 9 to 12 cm behind the start at most (the first leg out and back); ahead the stops reach 2.2 m and the long lean
  2.6 m of the landing's 3.15.
- **Lifted in a limit run**: simulated on 16 robots in 11 ways (lifted in a clamp, in loose and firm hands, grabbed, carried and swung, tipped in the hand, rocked on
  the floor, the drive wheel held), standing with a limit told and in the middle of a drive at full speed: every robot's motors went off, after 0.4 to 2.2 s in the
  middle, 4.9 s at most (tipped 8° in the hand in mid-drive, by the reaction wheels' stop). Without a limit told the same hands take 0.3 to 2.1 s, 3.9 at most. The
  price is the limit run's lean stop, which was approved for it; Space stays the stop before a robot is lifted.
- **What it gained**: of 162 simulated break-offs of the ladders 85 are now the lean stop, 48 the stop for a drive at its limit, 20 the reaction wheels' stop and 9
  SF-5; before, 55 of 70 were SF-5.
- **Rules as dials** are not built. The list he asked for, ranked by what each cost on flights 9 to 11 and in flight 12's simulations, with the first ten as dials,
  is in [F28's log, section 18](../firmware/history/F28-LOG.md#18-rules-as-dials-for-f29). Fixed for good, his words: "Space stops it, a fallen robot switches off, the
  battery stop, a lost link ends in motors off, and that wheel-speed stops exist."

## 83. The owner's additions to flight 12 (2026-12-31, flight 12's session)

His words: "If run A breaks off three blocks, go on to run B all the same: run B is the purpose of the day." "If 20 kHz makes the robot stand rougher than 10, fly the rest at 10 and write it down."

- **Run A ends with its third block that broke off** (`FallsMost` 3, as run B's 12) and run B follows. It ends a run earlier; no stop, frame or limit is different.
- **The drive's PWM of the rest of the flight** is one number in the app (`SafetyController.RestPwm`, 20 kHz). Every block after the comparison tells it as its own step,
  standing, only if the robot has not said that it has it already (note 32). The button "The rest at 10 kHz" changes it while a flight is on; the frames are the two of `6B` that were approved.
- **Each sound block begins with ten seconds of standing**, so that there is something to compare.

## 84. What flight 12 decided (2026-12-31, flight 12's session)

- **The rest of the day was flown at 10 kHz**: at 20 the robot stood rougher (its rate front to back 3.5 for 2.5 °/s), over the bound of the owner's addition. One block each, the 20 first after the start: to be compared again, 10 first.
- **"Held" in the app means only that nothing broke.** Two rungs of the slow stop and the circle of 12 cm counted as whole though the robot did not lean or did not come round. For F29: a rung counts if four fifths of the told lean, or the circle, was there. Not changed today; run C did not ride on it.
- **Run C was not flown again** after the stairs. The owner asked for one minute instead: whole, no fault.
- **The new fit is used by no law** (`algorithm/params-flight12.json`): it misses the motor's true top speed; first the battery goes into the model.
- **The stairs are blocked with something heavy from now on**, before every flight, until the firmware watches the landing's edge itself.

## 85. What F29 decided: 3.8.0, the fence and flight 13 (2026-12-31 and 2027-01-01, F29; the owner away: "Don't ask: decide and write it down")

- **The one new frame is `79 78 6C DD VV`** (the owner: "RULES AS DIALS, the first ten: one frame, RAM only, bounded"). Twelve dials, not ten: the ten of
  F28-LOG section 18 that can be a number, and two that the owner's other words in the same order need (how soon a strike is forgiven; the planned lean). The
  landing's four sides go by the same frame: the owner approved one frame, and the fence has to be told its landing.
- **The landing told is 3.15 m ahead, 0.45 m behind, 0.60 m to either side** of the rear centre: 3.65 by 1.3 m, the start half a metre in front of the wall
  behind, and "count 5 cm less on each" side for the cardboard. **A told landing cannot be taken away** but by power-off, and there is a fence only once all
  four sides were told.
- **With a landing told, a lost link stops as an ended drive does**, not with the gentle stop of the link's hold: gentle, 5 of 16 were up to 8.5 cm out. The
  hold itself, its 63 s and the motors off after them are as they were.
- **While the fence brings it home** the stick is not heard until it was let go once, and no drive by distance is taken.
- **The heading's doubt grows to 20° by what was turned** (12° by time alone): ten spins with a gyro scale 0.3 % off are 11°.
- **An arc that goes round is judged as a circle**, and a full circle that reaches the fence gets slow in its own circle before it is ended (set 9 only):
  judged as a brake straight out of it, no circle at speed fits a landing 1.2 m wide. This rule was flown in simulation, not attacked: both agents had been used.
- **A dial is taken only standing** (motors off, or between two moves; not in a drive by distance, not on the way home).
- **The tick's limit is 3.1 ms** (it was 3.0): set 9's plan and the fence cost 0.1.
- **The told radius is the widest in a limit run's arc**; turn orders wait under set 9 (up to eight); rounds are half rounds with straights at a crawl and may
  last 300 s; the stand-up reserve is 7 in a limit run's arc and in rounds.
- **20 kHz is mended in the hardware layer** (a small command counts half as much again, HW-5): the law is told nothing of it.
- **Set 8 keeps 3.7.0's fault** that a direction seen for one tick leaves an arc owed: it stays tick for tick; set 9 has it mended.
- **Flight 13 turns by 180° and more under the fast turning law** where it only turns on the spot between figures: a full turn costs the reaction wheels 175
  units there and 290 under law 1.
- **Standing**: the goal (a wheel above 50 for less than 2 % of the standing time) is not reached and nothing was changed for it: flown, 9.7 %. The wind-up
  inside the turn and the belt's stick-slip are for F30.
- **Ten circles on end do not fit the landing**: the fence ends the rounds after 1.6 (simulated). Flight 13 flies them and writes down which stop ended them.
- **The app's lean stop and a rung's verdict are unchanged**: "held" in the app still means only that nothing broke; flight 13's log decides by the data.

## 86. The owner's additions to flight 13, and what the day decided (2027-01-01, flight 13's session)

The additions, word for word in substance, are in [the plan](../firmware/history/FLIGHT-13.md#the-owners-additions-written-before-the-days-sentence-2027-01-01).

- **No run without a confirmed fence**: the app waits for the robot's answer (note 35) to each side of the landing, asks up to five times, and otherwise ends the run and the day (`SafetyController.Fence.cs`). One centimetre outside by the robot's own count ends the day too. No frame is new.
- **The rest was flown at 10 kHz**: at 20 the body's rate was 22 % and the command 12 % above 10, over the bound of 10 % written down before.
- **Run B's blocks were flown again one to a start** (`TestPattern.Flight13Short`): the fence's doubt of the heading grows over a run and had swallowed six circles; a start sets it back. The blocks are the plan's own, step for step. It got every circle. **The owner does not want it again**: long runs, and data gathered while the robot stands. A cure for a long run belongs in the run.
- **No new fit**: the models of flights 9 to 11 foretell this flight as well as the last.
- **The next simulation of a plan flies whole runs**: each block from a fresh start hid that the fence ends a long one.

## 87. What F30 decided: 3.9.0, set 10 and flight 14 (2027-01-01, F30; the owner away: "Don't ask: decide and write it down")

The order and what came of it: [F30's log](../firmware/history/F30-LOG.md); the plan: [flight 14 as F30 planned it](../firmware/history/FLIGHT-14-F30.md).

- **One slot.** The bootloader has one slot of 220 KB where it had two of 110. Lost: the old program as a fall-back after an update over Bluetooth, which no robot ever had (no key is built in; the app never sends an update). A trial that does not confirm itself ends in update mode with the motors off.
- **Set 10 is the set after switch-on; sets 0, 1, 8 and 9 are 3.8.0's tick for tick.** Set 8 stays though the owner allowed it to go: there is room.
- **`67 01 0A` is the only new frame**, read as part of "New behaviour is set 10" (as every set before it had its number): the app sends it only after a 3.9.0 or later was read in the same connection, and a set 10 asked of 3.8.0 is its set 9.
- **No new frame for the endless eight.** The list of frames the app may send stands as written, so the figure is told by frames it has: under set 10, a third full circle asked while the first of two opposite full circles goes round means "on and on". The app's rule for an arc (a turn by ±360° while a drive by distance rolls, up to ten one after the other) already covers the three.
- **The fence is safe first.** The attack found that arcs that wait were not judged for where they roll on to (9 of 64 robots outside by up to 46 cm). Closed, at the price of a false fence in every slalom: the slalom is out of flight 14, one S of two arcs is flown once.
- **The eight ends itself upright at its crossing** when the purse has no room for the next circle (A + B beyond 160), instead of being cut in mid-circle with a wheel near its stop. That costs laps (none to two for one to two) and no stop is touched.
- **The eight is not flown in a limit run**, and no block of flight 14 is a limit run: "The limit tests where it falls on purpose are a day of their own."
- **Flight 14 is three runs of about ten minutes**, one start each, run C flown again until the battery no longer arms; every block has its question, what is measured and how many repeats (`algorithm/live/flight14.py`, the plan's table). The app says "Lap N." for each lap the robot says (note 36) and sends nothing for it.
- **The loader feeds the watchdog in its reads** (the attack: at 8 MHz the check of a 140 KB image would outlast it). Changed after the first power-cut tests, which were run again.
- **Not done, and said so**: 20 laps of the eight, no false fence in twelve minutes, a doubt that shrinks while it stands, 15° where 15 is told, a tick of 2.5 ms.

## 88. The battery is judged calm, and what is no news is not said (2027-01-01, F31; the owner away: "Don't ask: decide and write it down")

- **Calm** is the middle of the readings of the last 10 s in which the drive wheel turned less than 5 counts a tick and the two reaction wheels together changed by less than 10 from one status line to the next; at least three of them. Measured on flights 11 to 13, such a reading is 0.01 to 0.02 V under the battery at rest, one under load up to 2.4 V. Other limits (3 to 10, 6 to 20, 1 to 5 readings) give the same count of warnings.
- **Three warnings at most on one battery**: below 23.0 V (the run's limit as it was), 22.7 V, and 22.4 V, 0.2 V before the robot's own stop. The last says "Battery almost empty. End the run: the robot switches off soon." and rings the tone. Raw readings below 22.2 V for 2 s without a break count as the last at once: the robot stops after 5 s, and the longest such dip flown was 0.34 s.
- **A lost link or a new run does not warn again**; a battery that reads 23.6 V calm is another one, or was charged, and begins anew.
- **Unchanged**: arming from 23.1 V, disarming below 23.0 V while armed and not started, the robot's stop at 22.2 V for 5 s: all by the raw reading.
- **The sounds, replayed**: flight 11: 119 tones and 6 times "Battery low." before, 1 warning after; flight 12: 13 and 3, 0 after; flight 13: 144 and 14, 1 after.
- **The pull was the other sound that repeated**: 103, 59 and 118 times on those flights. It is said as the first of a run and when it changed by 2 units/s² or more. "The fence." stays: each one tells of something the robot did.

## 89. "Algorithms for Everyone", and the algorithm's page stands as the robot does (2027-01-01, F31; the owner away: "Don't ask: decide and write it down")

- **One idea a screen, one picture each, nothing to install and nothing to know.** The curve begins with a motorcycle, because at 26° the two pushes are seen apart and at the robot's 5.8° they are not; the robot is one button further.
- **K is tried out on a small model in the page**, with the real gains (930 PWM a degree), marked "Simulated". Too weak is an eighth of the robot's own, too strong four times: there the small model surely falls and surely shakes (it stands from a quarter to 2.4 times).
- **Flown and simulated never share a picture.** The loop's numbers and the replay are flight 13's readings, straight lines between them; leans drawn larger say so, and how much.
- **The algorithm's page was rougher than the robot because of its model, not its law**: 3.7 °/s front to back in the middle second for 2.3 flown, under every set alike. Two numbers the fit sees while driving and hardly while standing: the push to set off (1,000 PWM for 576 to 672 flown) and the
  tyre's answer to a lean (45 for 36 to 38). They are changed **in the page's robot only** (`algorithm/page.py`): now 2.1. `check.mjs` holds it between 1.5 and 2.7. The fitted parameters, the gains and every simulated figure of 3.9.0 stay; whether the next fit takes the two over is the next firmware's question.
- **Left as it is, and said on the page**: the real robot rests and then takes one step, the simulated one corrects a little all the time. Leans are no longer drawn four times larger unless asked: that alone made it look rough.
- **The long list went to where it belongs** (`docs/ALGORITHM.md`, chapter 9, already had every number of it); the page keeps three cards: flown, simulated, not good yet.
- **The demo page** lost two thirds of its text above the robot; the history of the turning laws folds away; its drive buttons stood in a column 50 pixels wide and two lists ran off a phone's screen.
- **The README and the app's Firmware page** lost their long paragraphs too: what is flown and what is not good yet in two points, and the newest version in four sentences. Every figure that went stands in the flights' logs or in `docs/ALGORITHM.md`.

## 90. What F32 decided: 3.9.1, the robot maps its own safe zone, the ring and a new flight 14 (2027-01-01 and 2027-01-02, F32; the owner away: "Don't ask: decide and write it down")

The order: "THE MAP AND THE RING", and its change to part 1: "THE ROBOT MAPS ITS OWN SAFE ZONE; I do not teach it with the keyboard." His approvals: "command 6A again
(true place and heading, bounded, blended in, RAM only), now also from the arrow keys; the workspace told as a rectangle that may lie turned in the robot's own
frame; one run up to 45 minutes. No stop changes." Log: [F32-LOG](../firmware/history/F32-LOG.md); plan: [flight 14](../firmware/FLIGHT-14.md).

- **Version 3.9.1, set 11**, on after switch-on; set 10 is 3.9.0's tick for tick (`algorithm/live/same.py`), `67 01 0A` is the way back without a write. No stop is changed.
- **The zone is a rectangle from home, four sides in cm** (`SafeZone`): never wider than the landing (315 ahead, 45 behind, 60 to either side: the owner's own fence of flight 13).
  **What the day needs is computed from its blocks** (`PathBox`: every turn, drive, arc and the ring's whole disc, each place with 5 cm of ground, a tenth of its distance from
  home to the sides for the heading, three hundredths along; a drive by distance with the 10 cm it may run on, a sprint 15 more): flight 14 needs 245 cm ahead and the
  landing's full width, "3.0 by 1.3 metres" with the robot's own width.
  **The robot's half width is taken as 5 cm**: the clean room has no drawing of it, and 5 cm is what the owner's own fence leaves to the cardboard. The ring of 45 cm does not
  fit a landing 1.30 m wide (its disc with its doubt needs 61 cm to either side): it is left out, and 40 cm is "what the map allows".
- **No angle is told for a rectangle that lies turned**: the owner's correction at home (6A) turns the robot's own frame instead, which is the same thing with one number less
  and no new frame. A fifth dial for the angle was not built.
- **The safe zone run** goes by the robot's own count (notes 6 and 7), with frames the app had: turns by 90°, drives by distance, "come home". First a small rectangle (35 cm wide about the
  middle line, 68 cm ahead), then the full one: up the left side, across, back down the right side, home; then up the middle and **the far side last and slowest** (0.16 m/s
  where the rest has 0.2). **It is walked inside the zone**: 25 cm inside the two sides and 40 cm inside the far side, and the long sides end 40 cm short of the far line.
  Simulated, a robot set down 8° askew on a walk along the zone's own edge was 16 cm from the stairs before the fence turned it; with these margins nothing came within a metre.
- **While it walks, the fence's two sides are told 60 cm wider; the far side never is.** The fence counts on a robot set down within 4° and grows its doubt from there: told the
  zone's own sides it ended nearly every walk at its first corner. What the walk settles is exactly how the robot stands; beside it is cardboard, and a touch there is one of the
  walk's own signals. Ahead are the stairs: there the fence is as strict as ever, and a fence that speaks ends the walk (the robot comes home by itself).
- **"Too close" is Enter or Backspace** (the two largest keys beside Space, which stays the stop), the word "close", or a touch the robot felt. It stops by a drive of one quarter
  turn the other way (the newest order wins in the firmware; sent at once), the side comes in by 10 cm and is saved at once, the fence is told, and the leg goes on inside the
  new line. **Twice on one leg means the heading is wrong, not the wall**: that leg's pull is given back, it comes home and asks to be turned straight (arrows, then Enter), and the
  walk begins again. "If I press nothing, the zone is confirmed": said at home, kept per robot in the settings folder (`safe-zone.json`, by a hash of its address).
- **Later days walk the full rectangle only**; the small one is flown only while the zone is not confirmed. `ForgetZone` (and deleting the file) maps anew from the landing.
- **A figure that needs both sides alike is centred on the zone's middle line**, so a side that came in costs the large rings and not all of them.
- **"Am I home and straight?" after every block, and twice inside the walk.** Left and right arrow: 5° (the frames of the ten spins). Up and down arrow: one quarter turn of the
  wheel, 5 cm (`65 00 01`, `65 FF FF`). Enter: "true", three frames `6A` of zeros. **Five seconds without a key: it goes on, and nothing is told** (the order said "if I do nothing
  for 5 s it goes on"; F32 first read silence as "yes" and changed it: only his word may shrink the fence's doubt, since a wrong "yes" moves the fence towards the stairs).
- **All fixes of a run may move home by 3 m and turn it by 3,600°** (first built: 90 cm and 120°). A word after every block of a 45 minute run used the 120° up (what the count is
  off by after a ring has one sign), the fixes after that took nothing and still took the fence's doubt back: simulated, 6 of 32 robots outside by up to 19 cm. What bounds a fix is
  the fix's own 20 cm and 15°. **A fix that a bound cut does not take the doubt back**; the robot says so (note 31, negative) and the app tells the fix again, three times at most.
- **A drive by distance needs its end and 10 cm more inside the zone** (`PathBox`): that is how far the firmware's fence judges it. Without it the zone's far side was 220 cm, the
  long leg of 208 cm was ended by the fence in most simulated runs (88 of 96), and "false fences" were mostly that. A sprint overshoots by 15 cm more. The day needs 245 cm
  ahead: "3.0 by 1.3 metres".
- **An up or down arrow together with a left or right one is a quarter turn** (`10 03 84`, `10 FC 7C`, frames the app had): the way to move it sideways at the question (a
  quarter turn, steps, a quarter turn back). Simulated, a ring left the robot a hand's width beside home in one block of three, and steps ahead and back cannot mend that;
  without his word the fence's doubt stays (1.6° for every round more one way than the other) and the next large ring is refused.
- **The step to the side before a ring is driven at 0.2 m/s** (the sprint's dial told 15 before it). At the sprint's own speed a step of 42 cm overshot by 3 cm, and the fence
  (60 cm, less 5, less the 10 a drive may run on) ended it there: every ring of 40 cm after a walk, simulated.
- **A knock** (note 39): the app says "A knock. It comes home and asks."; the firmware's fence brings it home; the question then waits 30 s for Enter. With no word the run ends
  there ("a knock felt"), lying still forgives it, and the flight goes on at that block: the day does not end.
- **Flight 14 is one pattern** (`TestPattern.Flight14Map`), up to 45 minutes (`DayRunLimit`, only for a pattern in blocks that has a zone and is made for 3.9.1). A block names its
  question, and how many flights make the answer sure; it is left out once it is sure, when it does not fit the zone, or (the small rectangle) once the zone is confirmed. The
  run ends at a block's beginning once the calm battery is below 22.7 V. After a fall the block that broke is begun again; broken twice, it is left out.
- **The ring by frames the app had**: the third full circle the same way while a drive rolls. Radii 40, 35 and 25 cm joined the list for it (`67 02 28`, `23`, `19`).
  **From 30 cm on it changes direction through its middle; below that there is no room for the S** (its half circles would turn faster than the body follows), so a tight ring
  goes one way until its wheels are spent and the app flies it once each way.
- **The ring's speed is what the plan's own room allows**, about 0.37 m/s simulated, whatever is told (0.5 or 0.6). Not mended: F32 did not take reserve out of the catch to
  meet a number. The blocks "faster" tell 0.6 and measure what the floor gives.
- **The walk holds its heading**: before every leg the app reads the heading the robot says (note 7) and turns it by 5° if it is 7° or more off the leg's line, by 15° from 11°
  on, by a quarter turn beyond 45°. Simulated, a stop twisted a body by 10° and the next leg ran into the cardboard; the walk may make 16 moves more than its legs for that.
- **A tight ring leaves only where it faces along the line it came on**, home if it can (CT-73). As first built the law cut it wherever its wheels were spent, it braked
  straight on as it faced and stood up to 16 cm beyond the side. **"Come home" asked in a ring waits for that place too** (15 s at most), in the firmware: the app sends what it
  sent. Simulated over 32 runs of 40 minutes the fence then spoke 77 times, not 378 (250 of those were rings told to come home where they were).
- **Keyboard teaching was not built**: "only a fallback", and the walk with "too close" covers it. Written down as not done.
- **The old whole-run script counted the askew twice** when it judged "outside" (`algorithm/live/whole.py`): mended; F30's numbers of robots outside were too dark by that.
