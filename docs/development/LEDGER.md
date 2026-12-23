# Ledger: Dual-Reaction-Wheel Unicycle Robot

One page. **Overwrite it, do not append**: at the end of every session and after every major step.
Last update: 2026-12-22, session S28 (section 4v: the end beep; bench day 8 on a larger hard floor with the controller in hand; the wheel drawing made again; the tyre; the theme change mended). **Open firmware 2.0.3 is on the robot and stays until bench day 8** (79,360 bytes, SHA-256 `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab`). **The next firmware is 2.0.4, built, not on the robot: 81,024 bytes, SHA-256 `c8705674537bc05fbaa31d6115703768aa82c9d1dcd25e37c8c7ee4208853d3e`** (`build/bench-day-6/open-firmware-2.0.4-whole-chip.bin` out of `fill_and_build.py`; the sum holds while `firmware/` is as in commit `7ef4a71`). It is 2.0.3's control law, the same motor commands tick for tick, with the **fast data over Bluetooth** (50 frames a second on the emulated chip, 95 % of the link; the real module unproven). Runs are made without the USB cable. **Next: bench day 8** ([BENCH-DAY-8](../firmware/BENCH-DAY-8.md), section 6), with the fast data switched on and, after the three patterns, two forward drives of 2 s if the owner approves them that day (section 4t); each write needs the owner's flash approval on the day. The robot is switched off.

## 1. Current state

**Version 0.6.2** (published: [releases](https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/releases)): the project's new name; every session is
recorded, can be exported without anything personal in it and played again ([recordings](../guides/recordings.md)); the automatic calibration without a
target; held directions repeated every 0.4 s; two experimental settings, off by default: the voice-led [test conductor](../guides/test-conductor.md) and support for
the open firmware 2.x. 0.6.2 made three runs on the unicycle (2026-12-16): 0.7 s, then twice 30 s. 0.6.1 ran two 30 s runs on the unicycle; 0.3.0 was the last on the bike.

**Layout:** `app/` (C#), `toolkit/` (Python), `protocol/`, `docs/` ([index](../README.md)). Build output is in `.local/` (the app is
`.local/publish/BalanceControl.exe`). Captures, reports, vendor files, tools and private notes are outside the repository since 2026-12-17, in the owner's private folder
(`../../Private/DRW-Unicycle`, or where `DRW_PRIVATE` points); the toolkit and the privacy scan find it by themselves.

**Two modes** ([clean-room rules](../firmware-spec/CLEANROOM.md)): `claude` = clean-room mode, the default: never sees private or vendor material, the only one that may change `firmware/`.
`.\bench.ps1` = bench mode: app and bench work with the private folder, never changes `firmware/`. Guard: `.claude/settings.json`, `.claude/cleanroom_guard.py`; a test fails if a rule is missing or changed.
It stops mistakes, not a program written to get round it. The clone the firmware was written in is retired; the branch `cleanroom/fw2-framework` stays on GitHub as a record.

**On `main`, not released:** the [countdown start](../guides/countdown-start.md) for the unicycle, a third experimental setting, off by default: Enter or a click begins it,
the voice says which way to lean and counts three, two, one, go; the balance window is unchanged ([decisions](decisions.md) 46). Group A of the work plan (section 4d). **"Bench day"** (S20, [decisions](decisions.md) 48), a fourth: stricter stops, shown and spoken. It was on in the four runs of 19 December and none reached its limits; its stops themselves were seen in the simulator only. **And the new pages of 0.7.0** (section 4h).

**Tests:** 1185 C#, 619 Python (3.11, 3.12 and 3.14). The Python tests run on a virtual clock by default; `real_time` marks the few that need the real one.
CI also measures the coverage of the safety core (90 % of its lines).

**GitHub:** `main` and the `v*` tags are protected (no force push, no deletion), Dependabot opens pull requests, nothing merges by itself.
**Pushing:** `.\push.ps1 [branch or tag]` only. It scans every new commit (added lines, file names, messages, authors) with `.githooks/privacy_scan.py`, and the same scan runs
as git's pre-push hook; any hit blocks the push. It works in both modes and says in its last line whether the owner's own word list was used. In a fresh clone the hook is off until `push.ps1` ran once, or `git config core.hooksPath .githooks`.
**Backstop on GitHub** (`.github/workflows/privacy.yml`): the same scan runs on every push and pull request over every branch and tag and fails on any hit, so that a push with
`--no-verify` is noticed. It reports, it cannot undo: what it finds is public already. It knows the patterns, not the private words (those are only on the owner's PC), names the place
but never the value, and starts after commit 83dd014 (older hits were looked through: invented examples). A branch gets the job once `main` is merged into it; until then the
next run anywhere else scans it too.

**Releasing:** set the version in `app/Directory.Build.props`, `toolkit/pyproject.toml` and `toolkit/src/stm32bc/__init__.py`, add its changelog section, push
`main`, run the Release workflow by hand (dry run, publishes nothing), then push the tag `v<version>`. `BalanceControl.exe` keeps that
name in every release: the README's download link depends on it.

**Bike.** Drives from the PC keyboard and from the app, and balances when it is let go at the right moment: 12 of 12 starts on the
app's cue. Its settings were never changed. The app was last run on it as 0.3.0.

**Unicycle. Since bench day 7 (2026-12-21) it carries open firmware 2.0.3, which stays** (`.claude/CLAUDE.md` says so since F4). Before that 2.0.0 (bench day 5) and 2.0.2 (bench day 6), and before those the private reworked firmware 1.0.0 since 2026-12-14; **it passed stage 4 and stays** (owner). Nothing of the firmware is in
this repository. It balances 30 s with its new control parts on; its stop key, a damaged frame, a cut link (it stopped 3.0 s after the last frame) and
its reaction-wheel-speed stop worked on the robot. Not tested: its stop on a frozen sensor. With 0.6.1 (late evening): two 30 s runs, reaction wheel peaks 17 and 31.
**Rules since 2026-12-14** ([safety](../guides/safety.md)): never flash; starts follow the normal arming flow; a script may tick the arm checklist, arm and
start only after the owner, at the robot, confirmed every item of that run's checklist (logged).

**Bench session (2026-12-16).** The two bench programs ran on the unicycle, then firmware 1.0.0 was written back and verified; the flash approval is used up. Measured board values:
[09-open-points.md](../firmware-spec/09-open-points.md). **Sensor delay: inconclusive, so no GO for the balance firmware yet** (limit 10 ms).
Evaluated again on 2026-12-17 with the branch's `sensor_delay.py`: 3 pushes accepted, 8 needed; all three with reaction wheel B (4.75, 5.0 and 9.75 ms), none with A, whose pushes hardly moved the body.
That is no measurement of the delay: the robot lay too stiff.
Then three recorded runs of 1.0.0 ([data](../research/data-pack/incoming/2026-12-16-a/README.txt)): the first stopped after 0.7 s (reaction wheels 61 and -65; started 1.4° off
its balance point and probably still held), two with a count-down before the start stood 30 s, one of them with a tap forward, back, left and right (reaction wheels 31 at most).
For the app: the count-down start is built (section 1); open is a wider balance window (the owner finds the start too strict; the limit itself needs the owner's approval); the export's run files are refused by the importer (rounding by
0.001°, steps with a state frame left out). The robot's display stays dark; the program runs normally.
Open: that test again with the body free to rock (needs a new flash approval), the drive encoder's sign confirmed by one roll, sensor height, wheel radius, counts per turn: all in [BENCH-DAY-2](../firmware/BENCH-DAY-2.md).

## 2. Why the reaction wheels run away, and the fix for each

Evidence and numbers: [unicycle findings](../devices/unicycle/findings.md).

| # | Cause | Confidence | Fix | State |
|---|---|---|---|---|
| 1 | **Bad start**: tilted, tipping or still held when the motors come on | high | the app starts it within 2° for 1 s; the voice guide waits for 0.4° sideways; the firmware's own speed stop catches the rest | works on the robot |
| 2 | **Heading hold winds up** (stock program: turn-rate I back to 20 after a spin) | high | gone in firmware 1.0.0 | done |
| 3 | **Sideways zero off the real balance point**, which moves by about 0.5° from run to run and place to place | high | firmware 1.0.0's slow trim; calibration by command (C1) | trim works (reaction wheels 5 to 15 apart); C1 not yet taken on the robot |
| 4 | 14 Hz shake of the drive motor | high | pitch D 50 -> 40 | confirmed |
| 5 | Drive position term overshoots after a key, stalls on carpet | medium | drive speed I 100 -> 64 | smaller swing |
| 6 | Drive motor sticks and answers late: rocking at rest | medium-high | pitch P 1550 -> 1400 | at its limit; slack belt (owner) |
| 7 | The stock program rewrites its own zero above reaction wheel 100 | high | gone in firmware 1.0.0 | done |
| 8 | **A held spin**: the floor resists, both reaction wheels gain about 60 a second | medium-high | turns of 0.6 s at most | works |

## 3. Active safety limits

| | Bike | Unicycle |
|---|---|---|
| Battery | 3.7 V per cell to send | 23.5 V to arm (CoS, 2026-12-20; was 24.0), 23.0 V while running |
| Telemetry age | 0.3 s | 0.6 s |
| Frame gap | 50 ms | 200 ms |
| Stop without input | 0.3 s; disarms after 5 min | 0.3 s; run limit 3, 10, 30, 60, 120 or 420 s (60 and 120: owner, 2026-12-20; **420: owner, 2026-12-21, given via the CoS**, for bench day 6's pattern). **The app's automatic sequencer** may send movement frames with no key held (owner, 2026-12-21, via the CoS); Space, B and every stop of the firmware and the app end it at once |
| Other | speed 7.00, steering 3.00, upright 78° to 98° | reaction wheel above 100, standing or turning (F3, CD-22, from the motors' measured capability; was 72 and 100); 2.0.1's own: 90 for 1 s, 100 for 0.5 s, 110 at once (2.0.0's, still on the robot: 60, 72, 85); "Bench day" (off since 2026-12-20): 90 after 3 s, 100 at once, lean 5°; turn 0.6 s or 30 gained, e-stop at 8° of lean (robot's own cut-off 15°), start within 1° for 1.5 s, by itself 2° for 1 s |

**Never, without a new written plan and the owner's approval:** flashing; unicycle keys 3 and 9 (EEPROM) and writes to `FFE2`; tuning frames
to the bike; anything sent over USB except the read-only dump; unicycle runs over 420 s (60 and 120 s approved by the owner on 2026-12-20, up to 420 s on 2026-12-21 via the CoS: bench day 6's pattern, [BENCH-DAY-6](../firmware/BENCH-DAY-6.md); the 360° plan of 90 s:
[plan](../devices/unicycle/turn-360-plan.md)).

## 4. Known issues

- The bike has no command timeout. The unicycle's reworked firmware stopped 3.0 s after a cut link, in one test. **The power switch is still the only sure stop.**
- **Unicycle turns barely turn it** (1° to 5° per 0.5 s burst): firmware 1.0.0 ends a turn itself once a reaction wheel reads 30, and the reaction wheels stand 13 to 20
  apart. The app's own rule is relative since 0.6.1. A 360° turn needs the open firmware (turns as bursts, [specification](../firmware-spec/03-control.md)).
- The app's automatic calibration was changed after the robot refused it ([decisions](decisions.md) 43): no fixed target, asked from 8 s on. Not yet tried on the robot.
- The unicycle's own button starts the stock program without any check; the reworked one should refuse unless upright (only key 1 was tried).
- USB keeps a board powered with the switch off: RAM settings survive until both are off.
- The stray emergency stop by the Space key (2026-12-14, 20:05:41) is explained: a script had pulled the app to the front, and a Space meant for the
  terminal's checklist landed in it. Space keeps stopping at all times; the log now says when a stop key came right after the window came to the front.
- Never tried on the unicycle: the four diagonal directions. The bike's battery reading collapses while its wheel runs fast. One charger did not charge.

## 4a. Open firmware: S1 done (2026-12-14, night, no robot)

- **Review of 1.0.0** (private): no critical finding. High: a turn is cut at an absolute reaction wheel speed and the heading held from before it pulls the body
  back (net 1° to 3° of a 0.5 s burst); no soft start, so a held start winds the reaction wheels to 92 to 101; the zero it needs moves between runs and its
  trim is forgotten at each stop. Medium: the dead-man waits for a joystick frame; its loop-time maximum has a timer race (real worst about 2.45 ms).
- **[Test-data pack](../research/data-pack/README.md)**: 33 runs at 200 Hz (stock and 1.0.0), state frames, the plant model, scripts for every table and
  figure. Sanitised: no addresses, ports, names, paths or clock times.
- **[Clean-room specification](../firmware-spec/README.md)**: hardware map, protocol (version 2.0.0, compatible with 1.x), control (turns as bursts,
  360°, soft start, balance-point estimate, C1 that waits for calm, zeros by value), 20 safety rules with acceptance tests (host, replay, model, bench,
  upright), timing, its own EEPROM layout, a Bluetooth update bootloader with rollback.

## 4b. Open firmware: where it stood before it went onto the robot (on `main` since 2026-12-17; on the robot since 2026-12-20, sections 4l to 4r)

**[Status page](../firmware/STATUS.md)** with figures, [control law and margins](../firmware/CONTROL.md), [sine study](../firmware/TRIG-STUDY.md), logs of [S5](../firmware/S5-LOG.md),
[S7](../firmware/S7-LOG.md), [S9](../firmware/S9-LOG.md), [S11](../firmware/S11-LOG.md), [S12](../firmware/S12-LOG.md), [S13](../firmware/S13-LOG.md) and [S17](../firmware/S17-LOG.md), [review S6](../firmware/REVIEW-S6.md).

- In simulation it balances, drives and turns (360° in about a minute). Every simulation uses the full motion of the body since S9.
- **Of 10,000 fresh made-up robots 5 fall with the slack belt, 5 with the older drive model** (S12), 39 never start (sensor too noisy). Half an hour with warming motors: 296 and 250 of 300. With a fault each: 19,919 of 19,919 as specified.
- **Delay front to back** is still the thing to measure first: 15 ms more than identified, 53 (belt) and 321 (older drive) of 10,000 fall. **Expect a small rocking at rest.**
- **New in S9**: heading without the body's sway, weak reaction-wheel motors made up for, gentler driving off, a blocked wheel noticed within 0.9 s, lost event frames sent again, our own float addition and
  multiplication. Longest step 1.45 ms of 2.0 (estimate, S17).
- **S10**: a wheel at 60 or more stops the robot after 1 s; a grabbed robot whose wheels rest is no hazard (M15's clock waits, then 2 s); the wheels are let down although the warm gyro drifts.
- **S11**: a drive command of 5000 or more for 1 s without an answer stops the robot (SF-5, Q29), except while the joystick drives it and it leans 2.5° into the work: 0 false stops in 160,000. The heading's bias follows the sensor's thermometer (Q30).
- **S12**: the heading hold keeps its target through its own bursts (Q34): on slippery floors 7 of 1000 robots end up more than 20° off instead of 27, the worst 36° instead of 1861°. The lifted robot's clock waits while its wheels rest (Q33).
- **New recordings** (S12): `python firmware/scripts/new_recording.py <session folder>` imports an export, fits the plant model again and runs the acceptance tests on it ([how](../research/data-pack/README.md#new-recordings)). The three runs of bench day 1 are in (S13): the model in use describes them as well as the older runs. Fitted again: the same, not adopted; that fit just misses the margin front to back (3.57, limit 3.5) and a single burst on a floor with much grip (Q37).
- **S13**: the sensor's clock keeps 400 kHz (Q35). **The bench program's own `delay` can call a late sensor GOOD** when the body swings: `sensor_delay.py` on the USB recording decides instead. `fill_and_build.py` checks the last values, builds 2.0.0 as one file for the whole chip
  (over USB, not signed) and runs it on an emulated robot wired like the real one before it prints the checksum.
- **S17**: the 360° turn on a floor with twice the grip takes at most 117.3 s in 19 of 20 runs on that fit (was 123, limit 118), 112 s on the model in use; M9 tests both. 45 °/s, 37.5 per burst and the drive ramp are unchanged. Nine sets of 1000 robots: as good as before.
- **S18** ([log](../firmware/S18-LOG.md)): a start is taken only within 2° sideways and 3° front to back (Q39) and only if the robot was held still, 0.4° in 0.5 s and 3 °/s (Q43). **Of the first day's 15 hand-held starts 14 would be refused now, of the 18
  since then only run 00**: level, hold still half a second, start. `begin` of an update is refused while no key is built in. The USB state frame is also sent just after each change of mode, so a recording shows the soft start. The bench build writes nothing under `firmware/`.
  The let-down that follows the floor is proven in simulation (a full turn in 50 to 59 s, test M21) and in no build for the robot (Q41). **Rocking and the throw at a start come from the sensor's delay** (`rocking.py`): know it first.
- **Known gaps**: a start held off balance or let go late passes 40 on a wheel (Q40); turns on a floor with much grip are still near their limits (0.7 s); hands with play let it balance on (Q32, accepted: stop it with Space or by saying "stop", never by grabbing); long drives on heavy carpet or with weak motors end in falls (first long drive: hard floor, full battery).
- **Bench program** (`firmware/bench/`, `build_target.py --bench`): two builds, without start, balance or button; "look" has no motor code, "push" gives one motor one confirmed push.
  Day plan: [BENCH-GUIDE](../firmware/BENCH-GUIDE.md).
- **Tests:** `host_tests.py` (25 programs, R1 to R9, 31 model tests), `test_target.py` (100 checks on an emulated chip), `rare_robots.py` (robots that once fell). At scale: `campaign.py`, `fault_campaign.py`,
  `soak.py`, `false_stops.py`, `soft_hands.py`, `heading_hold.py`; the automatic fit: `test_refit.py`; the way of a recording through the toolkit, the app's export and the importer: `test_export_chain.py`; on the emulated chip `test_rules.py`, `test_power.py`, `fuzz.py`, `test_bench_day.py`; for bench day 2 `test_sensor_delay.py`, `test_fill_and_build.py`. Run `build_target.py` before a push.
- **1 board value is open**: the sensor's delay *(S21; the other four are read and good enough)*. A robot build does not compile until all are in. Tests use invented ones (`firmware/tests/board/`), never for the robot.
- **For the owner:** whether the app may send settings frames for page 6 ([APP-CHANGES](../firmware/APP-CHANGES.md), row 7). **Q36, approved by the owner (2026-12-17): 2.0.0 may go onto the robot unsigned, over USB, for bench day 2** (part E; each write still needs the yes on the day).
  **Updates over Bluetooth stay off until a signing key exists.** **Q37, open**: may a burst change the reaction wheels by 39.5 each instead of 37.5? A single burst on the grippiest floor then turns 12.3° instead of 11.7° (limit 12). For updates over Bluetooth: a signing key outside
  the repository, its public half in `firmware/boot/bl_key.h` (all zeros now), and a program that sends them.
- **F1 review of 2.0.0** (2026-12-19, simulation and reading only, [REVIEW-F1](../firmware/REVIEW-F1.md)): fit for a first supervised stand once the board values are in. For the day: **every reset counts
  as a trial start and the single image has nothing to fall back to**, so confirm (flag 1024 gone) before anything else; **a wheel at 40 to 60 in the first 2 s is a normal start** when the robot was held half a
  degree off or let go late (abort at 60, or above 40 after 2 s); sideways is the narrow way, front to back is not; a measured sensor delay under 2 ms is a wrong measurement. **Q37: the review says keep 37.5**
  (the full turn's time is the wheels' fixed let-down, not the burst; owner still to decide). **Q38: both readings hold.** New questions for the owner, to be entered in `firmware/QUESTIONS.md` by the next
  clean-room session (answers: section 4d): **Q39** start check 2° sideways instead of 3°; **Q40** what M3 promises for a start held off balance; **Q41** a let-down that follows the floor (a full turn in about 60 s instead of 117);
  **Q42** a trial with no confirmed image behind it is not given up for the count of its starts.
- **F1, the robot's recorded runs** ([PROPOSALS-F1](../firmware-spec/PROPOSALS-F1.md), behaviour only): run 00 of 2026-12-16 ended at 0.7 s because **the body was still held until about 0.5 s**, 1.2 to 1.4° off, started
  while it was being moved (the data pack's own model shows it). 2.0.0 in simulation stands that start, with a wheel at 60 in one of eight. Eight proposals; the ones 2.0.0 does not meet yet: wheels above 30 after a start held
  at the balance point, a jolt front to back of 54 °/s in 1 of 20 starts 1.25° off, and it creeps 3 to 5 cm in 30 s where today's robot keeps within 1. For the owner: **Q43** how still for a start (0.4° in 0.5 s?),
  **Q44** creep or hold the place, **Q45** the app's wheel limit of 60 against SF-3's 60 for 1 s.

## 4c. Review F1: design, model and the plans (2026-12-19, not released)

- **Brand** ([BRAND](../design/BRAND.md)): the project's name confirmed; the app stays **Balance Control**; tagline "See what it takes to stand on one wheel."; three axis colours (sideways blue, front to back violet,
  turning teal) beside the state colours; Bahnschrift for read-outs; a mark of the robot's own outline, drawn from numbers ([sheet](../design/mark/mark-sheet.png)).
- **Design system** ([DESIGN-SYSTEM](../design/DESIGN-SYSTEM.md)) and **eight screen specs** ([SCREENS](../design/SCREENS.md)). In the app, unreleased: the axis, picture and ink colours in all three themes, every live
  number in Bahnschrift, and the **Robot page**: the robot drawn in three dimensions, leaning as it leans, with the dot under its weight on the floor and one arrow for each axis's motors. It only shows; a test holds that
  it cannot send. 850 C# tests, 616 Python.
- **Found while building it: a live run cannot be watched on the Robot page**, because leaving the Drive page stops the run, by rule. The picture therefore goes onto the Drive page next (work plan B1). The page serves a
  robot held in the hands, a replay, and showing the robot to someone.
- **The robot's model** ([model/](../../model/README.md)): a Blender script, renders, a turntable, exports for the app. **Every size in it is assumed**; the drive wheel's size and the sensor's height come from bench
  day 2 (B9, B10). Which way a positive reading leans or turns is confirmed on that day too (C7a); until then the app's picture uses no "left" or "right".
- **Plans**: [the app, 0.7.0](../design/WORKPLAN.md) (first what bench day 2 needs from the app, then the picture on the Drive page); [clean-room firmware tasks](../firmware/PLAN-F1.md) (nothing in the firmware has to
  change before the first stand; four small tasks before the day; then a let-down of the wheels that follows the floor); [ready for bench day 2?](../firmware/BENCH-DAY-2-READINESS.md);
  [the final review before a release](FINAL-REVIEW-F1.md).
- **Asked of the owner, answered in section 4d**: **D1** the app keeps its name (proposed: yes); **D2** the app's controls use ink, not the Windows accent colour, so that colour always means an axis or a state (yes); **D3** the new mark becomes
  the app's icon with 0.7.0 (yes); **D4** the Robot page stays beside the picture on the Drive page (yes). Also from this review: **Q39 to Q46** (sections 4b and 5).

## 4d. Decisions of 2026-12-19 (each a CoS decision: the Chief of Staff, for the owner)

- **D1** yes, the app stays "Balance Control". **D2** yes, ink for controls. **D3** yes, the new mark is the icon. **D4** yes, the robot picture beside the Drive page.
- **Q39** yes: start check 2.0° sideways, 3.0° front to back. **Q43** yes: 0.4° in 0.5 s and 3 °/s. Both only refuse more.
- **Q40** "no flywheel above 40" stays; M3's new rows are reported, not judged. **Q42** no change: three starts end a trial. **Q45** the app keeps 60 at once, SF-3 stays. The proposals for Q40 and Q42 would have loosened something.
- **Q41** open until U6 (a turning test, so not bench day 2); in simulation it may be built, off by default. **Q44** open until 2.0.0 has been recorded standing.
- **Q46**, changed in S18: Claude Code runs the build commands in the bench session that leads the day, one session is enough; they read and write only in `build/bench-day-2/`. The owner gives the written flash approval on the day. Each write still needs the yes.
- **PLAN-F1 tasks 5, 13 and 21 wait until after bench day 2** (CoS decision, S19): a new stop rule, a new report and a changed SF-2 would all be untried code on the day.
- **One damaged stop frame may be sent as a test, only while the motors are disarmed, never during a run** (CoS decision, S19; point S8 of the day's list). No tool can send it today, and the app's and the toolkit's whitelists are unchanged.
- **The app's group A and the new icon are in** (S19, not released, simulator only, [decision 47](decisions.md)): on trial and confirmed, level, sound check, who stopped the last run, the firmware's timing from a USB recording, one wheel limit.
- **Found in S19**: 2.0.0 keeps its last reason through a new start and a stop by the user (02-protocol.md says so), so after one fault every later run seemed stopped by the firmware. The app now tells the two apart where it can. For a clean-room
  session **after** the day: should a start that is taken clear the reason?
- **Bench day 2, the user works alone** (CoS decisions, S20, [log](S20-LOG.md)): (1) the app has a **"Bench day" setting** (built in S20), off by default, that stops a run at a wheel above 40 later than 2 s after GO, at any wheel at 60, or at a lean
  over 5°; it can only stop sooner, never later, and Space, B and "stop" still stop. (2) The day's limits: standing only, runs of 3, 10, then 30 s. (3) **2.0.0 does not stay on the robot**: 1.0.0 goes back at the end of the day;
  2.0.0 is kept only after its recordings are reviewed. (4) **The flash approval is the user's own**, typed in the bench session on the day; nothing written before is one.
- All are in `firmware/QUESTIONS.md` but the decisions of S19 and S20 and the last point; Q39, Q43 and (simulation only) Q41 are built. **Q37** was not part of it: 37.5 stays as built.

## 4e. Bench day 2, the evening before (2026-12-19; robot switched off, USB only, listened to)

- **Simulator, loudspeaker on**: the "Bench day" stop ended a run at a wheel of 62, and the owner understood its sentence beside the mat. **The spoken "stop" was not heard**: the microphone gave no signal, and the app did not say so. The owner works without voice:
  it does not count as a stop. Space, B on the controller, the app's limits and the power switch do.
- **Measured, provisional**: sensor height 165 mm twice (the owner is not sure it was the right chip); drive wheel about 70 mm across, once; rolled by hand 70 cm out and back, 10,216 and 10,543 counts, so 0.067 mm a count (3 % apart). Owed: the second diameter, a look at
  the chip's marking, and the five turns, the directions and the sensor's delay with the bench program.
- **USB drops out when the robot is handled** (seven times in three minutes). Another cable or a taped plug before 2.0.0 is written: until it is confirmed, every dropout is a reset. *(Wrong, found on 2026-12-20: see section 4f.)*
- **Decided** (CoS): driving and turning on this bench day only with 2.0.0 and only if every standing run was clean: one more 30 s stand, a short gentle drive forward and back, 90° each way, each only if simulation stays inside the "Bench day" limits. This replaces
  "standing only" of section 4d. A run of 60 s and the 360° turn wait for a later day. After a NO GO firmware 1.0.0 makes standing runs of up to 30 s only. The bench program's own write is fine. **The flash approval is still to be typed, on the day.**

## 4f. Bench day 2 (2026-12-19, the owner alone at the robot; flash approval typed in the session)

- **Two writes, each with its own yes, each read back the same**: the bench program, then firmware 1.0.0 again. Before them the chip was read out: exactly 1.0.0. **2.0.0 was not built and not written.**
- **NO GO, because measurements are missing, not because one was bad.** Without a mark on the wheel two of the three rolls had no known end; then the owner ended the measuring. Nothing was worked out in place of a reading and no limit was changed.
- **Measured**: the poses as on bench day 1; the drive's raw count goes **down** towards FORWARD in all three rolls (sign -1); one roll of five turns, 15,585 counts (3117 a turn; whether the mark was at the floor at both ends was not confirmed); the drive wheel 66 and 66 mm
  across with a caliper, which replaces the tape's "about 70"; the sensor 165 and 165 mm high, if it was the right chip.
- **What is missing for a GO**: the second count of five turns; the way of five turns, twice; the height of the sensor chip once more (below); the sensor's delay (cushions, two sets of 16 pushes). The plan should ask less of the hands: both rolls in one go, beside one fixed tape measure.
- **Four standing runs with 1.0.0, "Bench day" on, all to their time limit**: 3, 3, 10 and 30 s. Reaction wheels 36 at most in the first 2 s and **40 at about 3 s in three of them, where the limit is "above 40"**; then the slow trim brought them down, to 20 and less from 15 s on. Lean at most 1.4° from the zeros. In the 30 s: 1 mm of
  way, 2.5° of turn. No stop by a rule.
- **The USB cable hung to one side in all four runs and probably pulled the robot sideways (owner).** It stood at 2.4 to 2.6°; held by hand the balance point read 3.1 to 3.5°, and 3.1 to 3.2° on bench day 1. *(Withdrawn on 2026-12-20: without a cable it stood at 2.6 to 2.7° too, section 4i.)* Take no zero, no balance point and no fit of the plant model from these runs, and read the wheels' 40 as robot and cable together. Not proven: no run
  without the cable was made. **Future runs: the cable lifted overhead, or Bluetooth only** (then about 5 status lines a second instead of 200 Hz). The automatic C1 was sent once, at 11.6 s; the robot refused it.
- **Part D in simulation, before the day** (299 made-up robots on each drive model): a drive of 1 s stays inside the "Bench day" limits (0 stops; 5 and 2 on the older drive model); **a 90° turn does not: the app would stop 226 to 228 of 299** (a wheel above 40), a single 15° burst 60 to 70. **A day with turning needs its own limits,
  decided beforehand**, or no "Bench day" setting.
- **The sensor chip is found, its print is not read.** The owner's photo shows the only small 24-pin chip on the visible side of the controller board: `U3`, next to the print "INT=PB12", about 2 cm from the large STM32. The letters on it are blurred. By software it is an MPU-6050 or one that answers like it: the bench program takes the sensor only if it replies 0x68. Not confirmed: that the
  165 mm were measured to `U3` and not to the STM32. **Next time: floor to `U3`, twice.**
- USB: twelve short dropouts in two minutes while the robot was held, although the plug had been secured. **Corrected on 2026-12-20 from the recordings: the robot never restarted at any dropout of that evening**, not even at one of 13 s: its tick counter runs straight through. The cable went on feeding the board, only the data link broke, and only while the robot
  was held or lifted. So such a dropout uses up no trial start of 2.0.0; a plug that really comes out with the battery off still does. Which part it is (data pins, cable, the PC's port) is not proven.
- **The four runs are in the data pack**, sanitised, as [`incoming/2026-12-19-a`](../research/data-pack/incoming/2026-12-19-a/README.txt), and **stay there on purpose**: what is in `runs/` goes into the fits, and these runs have the cable's pull in them. Do not import them.

## 4g. S21: as little measuring as possible (2026-12-20, clean-room, no robot)

- **How exact must the numbers be?** (`sensitivity.py`) Wheel radius and counts together 0.7 to 1.5 times, the sensor's height half to double: no difference in standing, stops or falls. The sensor's delay: up to 10 ms, known to about 2 ms.
- **So nothing is measured by hand again.** Counts 3117, wheel 66 mm, height 165 mm, sign -1, all from bench day 2, are in [`bench-day-3-values.toml`](../firmware/bench-day-3-values.toml). `fill_and_build.py` takes one reading of each and checks them against the roll along the tape.
- **The delay test runs by itself** (`push_runner.py`): about 17 pushes in 3 to 4 minutes until eight count with each wheel, or it says "more cushion" after the first few. Days 1 and 2 could not get a result: the script trusted the encoder's
  first number while the wheel still stood, and a stiffly lying body hardly moves. In 1344 made-up sets no sensor 12 ms late was called good (the old script: 25 of 168).
- **Open for the owner: the project's rules do not list the automatic pushes yet.** `push_runner.py` can send only the bench program's `enable 0`, pushes of 0.4 s at 300, their confirmation and `stop`, at most 40. Whether that goes into `.claude/CLAUDE.md` the owner decides.
- **The finished 2.0.0 does not depend on the delay**, only its release does. So its checksum is known already: `eb46b16afff57219a3766de765f41e4c633a321ab84e4dbf37e0a4b73c04977b`, 76,316 bytes.
- **The plant model fits 19 December front to back** as well as any run before. Sideways nothing is concluded (cable).
- **The day's runs are simulated** (`bench_day_runs.py`): standing and 0.8 s of driving stay inside "Bench day"; turns do not, so that setting goes off for the turns only, after everything else was good, and the app's usual limits hold.
- Decisions CD-1 to CD-10 in the log; no limit in the app or the firmware changed.

## 4h. S22: the comparison tool and the app for 0.7.0 (2026-12-20, clean-room, no robot)

- **1.0.0 against 2.0.0**: `docs/research/data-pack/scripts/compare_firmware.py` takes 30 s standing recordings and gives, for each firmware, the wheels' peak, the rocking (both directions), the time to settle, the drift and the starts that worked,
  with the difference in %; runs with a hanging cable are marked (the four of 19 December are) and left out as long as that firmware has others. The runs for it are in [BENCH-DAY-3](../firmware/BENCH-DAY-3.md), after 1.0.0 is back, cable overhead.
  Against 20 simulated runs of 2.0.0: wheels' peak 42 to 10, rocking 37 % less, 15 mm from its place instead of 5. **Simulated, not a result.**
- **The app, [WORKPLAN](../design/WORKPLAN.md) groups B and C, is built** but for what waits for the robot: the robot's picture on the Drive page, controls in ink, the first screen, the Firmware page, Recordings (what happened, a time line, two runs side by side), countdown,
  test conductor, the picture kept at a stop, the view from behind, charts in axis colours, the words, the measured wheel in the pictures. **Simulator only; the version is still 0.6.2, nothing is released.**
- **No stop, limit, frame or way to arm changed**: `Core/Safety`, `Core/Protocol`, `Core/Devices` and the Bluetooth layer are as they were in S21, and their tests in Core, with those of the countdown and "Bench day", pass unaltered. Three tests of the pages look for a text in its new file or under its new name.
- **For the owner**: the conductor's sentences are at most twelve words now; read bench B, E and F once before they are used. Which side is the robot's front (positive front-to-back readings) is not confirmed: the pictures assume it.
- **Left for 0.7.0**: one supervised run on the robot with the new Drive page; then left/right/forward/back in the picture (B4 a), the heading and the motors' own commands where a firmware reports them (B4 b, d); the owner's answer whether experimental switches go off at each start; the
  test sentence and loudness for the voice in Settings; the version, the changelog's heading and the release.

## 4i. Bench day 3 (2026-12-20, the owner alone at the robot; flash approval typed in the session)

- **NO GO for 2.0.0 at step 2: the delay test gave no result five times** (the plan allows three; the owner allowed more). On cushions the body hardly moves; on pillows, lying on its side, 2 of 8 pushes counted, at -0.5 ms, which is a wrong measurement. No limit and no number was changed. 2.0.0 was not built and not written.
- **Two writes, each with its own yes, each read back the same**: the bench program, then firmware 1.0.0. The write tool is locked.
- **Three runs of 30 s with 1.0.0, no cable, all to the time limit**: wheels 28 to 30 at most, 2.64 to 2.70° sideways, 0.79 to 0.88° front to back. They are the 1.0.0 side of the comparison. **There is no measured 2.0.0 side**; against 20 simulated runs the wheels' peak is 72 % lower, rocking sideways 40 % less, front to back 6 % more. Simulated, not a result.
- **The stand at 2.6° is not the cable's doing** (section 4f said so): without one it is the same. Held by hand it reads about 1° more.
- **What the plan got wrong, to change in BENCH-DAY-3 before it is used again**: the app arms only after **three** holds that agree within 1°, not one; "on its side" was taken for the way it usually rests, on its back, so the PC has to check the position by gravity before a push; a full grip spoils the holds, the plate pinched like an axle works.
- **For the clean-room session**: the five sets are in `docs/research/data-pack/delay/`. Why does a soft support read early (rubbing fabric?), and is there a way to the delay without a swinging body? Standing recordings do not give it: the fit jumps between -5 and 40 ms.
- Not available that day: the microphone gave no signal, so "stop" by voice would not have worked, and no controller was connected. Check both before the next day.

## 4j. F2: 2.0.0 without measuring the delay by hand; starts out of one person's hands (2026-12-20, clean-room, no robot)

[F2-LOG](../firmware/F2-LOG.md). No robot, nothing flashed, nothing released.

- **The sensor's delay is computed, not measured** (`firmware/scripts/delay_budget.py`): 4.3 ms expected, 6.0 at worst, **8.1 with margin**; the gate stays 10 ms. From the sensor settings the firmware writes and reads back, the maker's public
  table, the bus and the step's time. The margin is a sensor one filter step slower than set.
- **The proof** (`delay_proof.py`: 20 seeds x 5 robots, both drive models, the runs of the day, 5980 runs): **no fall and no stop by the firmware with the sensor up to 10 ms late.** At 10 ms on the older drive model the app's "Bench day" limit ends 4 of 99
  gentle drives; reported, beyond the computed delay.
- **The delay cannot be read from standing recordings either** (tried: 30 to 90 ms whatever the truth). What is checked on the day instead: the sensor's low-pass, from its noise in 15 s lying still (`sensor_filter.py`), and the step time the
  firmware reports. **Not tried on a real recording**: there is none of 2.0.0.
- `fill_and_build.py` needs no recording of the day: it takes the computed delay, refuses if the proof is not of these sources, and reads the reaction wheels' directions from the five push sets of bench day 3. **The bench program is not needed any more.**
- **Start checks** (Q47): still enough is now 1.5° in half a second and 0.7° in a tenth (were 0.4° and 0.3°). **39 of the 40 recorded hand-held starts are taken (were 25)**; the one refused was tipping over. The level check is unchanged.
- **A new stop, found on the way** (Q48): hands that give way (a spring, not the clamp of every test so far) let the body "answer" and hold it all the same; the wheels ran up against them. Simulated, of 390 starts held 0.4 s or longer
  38 fell and 48 ran to 85. **Now a wheel at 60 in the first 2 s ends the start, reason 11: none falls.** Cost: about 1 in 25 of the starts let go 0.2 to 0.3 s late is ended where it would have stood, each of them more than half a degree off sideways; let go within 0.2 s, 1 in about 300.
  **It is a new stop rule, taken as a CoS decision (CD-16); the owner may strike it.**
- No stop limit was loosened. Every campaign passes unchanged.
- The app: the sentences for reasons 21 and 11 of 2.x say the new numbers. `Check-Microphone.ps1`: the PC checks the microphone by itself (level only, nothing kept); tried silently, its spoken part not.
- **2.0.0 for the whole chip is now `2f120c54275cbb043b771f1e3a2ea0005c58e72f970ad09250236e0171ac39e1`** (the sum of S21 is void: the firmware changed).
- The clean-room guard stopped three of my commands (a search word in a script's comment; a look at the bench-mode start script for its style; this ledger's own start prompt, which names that script). Nothing private was read or looked for.

## 4k. Bench day 4 (2026-12-20, the owner alone at the robot; flash approval typed in the session)

[BD4-LOG](../firmware/BD4-LOG.md). Two writes, each after its own yes and with its checksum read aloud, each read back the same.

- The PC's part: `fill_and_build.py` GO with the plan's checksum `2f120c54...`; the write tool 40 of 40 on the simulated chip; app rebuilt; turns rehearsed in the simulator (the day's run guide had to learn to press the app's turn buttons).
- **Step 1**: the chip read out as exactly 1.0.0; the owner's approval ("i approve") and yes; **2.0.0 written, read back the same, confirmed itself** (flag 1024 gone; the first connection missed the version in a garbled line, the second read it); read out again: the same as the file.
- **Step 2**: switched on, nothing moved, step 0.96 ms, battery 25.1 V, no late tick, no watchdog reset. **`sensor_filter.py` NOT CONFIRMED twice** (mat 0.55/0.45/0.36; hard floor, untouched, 0.44/0.48/0.52; 0.55 asked). **A failure by the plan: no start.**
- **Firmware 1.0.0 back** (owner's yes), the whole chip `28721a42...` as this morning, seen running with its four pages. Write tool locked, approval used up. No run with either firmware today.
- **The open question, a suspicion only**: 1.0.0 lying on 19 December fails the same check (0.53/0.46/0.39); the numbers wander between axes and tries, though the sensor has one low-pass for all three; the noise is about one count. That points at
  the check's assumption (white noise at rest; its tests used only that), not at the sensor. Both recordings: data pack `rest/`. **Do not just lower the limit**: first show whether a narrower filter could hide in noise like this.
- The microphone: TOO QUIET before the day, NO SIGNAL at the second check. The controller was plugged in.
- **CoS decisions given with the order**, recorded: the held-start stop (CD-16) stays; CD-18 (15° turn before the 90°) yes; CD-19 (2.0.0's link-loss stop on the robot) and CD-20 (the 1.0.0 lines of `.claude/CLAUDE.md`) apply on the day 2.0.0 stays: not due today, still open.

## 4l. Bench day 5 (2026-12-20, evening; the owner alone at the robot)

[BD5-LOG](../firmware/BD5-LOG.md). BENCH-DAY-4 again from step 1, with three **CoS decisions** given with the order (also at the head of [BENCH-DAY-4](../firmware/BENCH-DAY-4.md)):

- **`sensor_filter.py` is advisory only from today**: firmware 1.0.0 fails the same check and balances fine, so the check is wrong, not the sensor. Run and logged, never a gate.
- **No new gates today.** Safety = the firmware's own stops, "Bench day" on (lean 5°, wheel 40 after 2 s, wheel 60), Space and B. Microphone not required.
- **2.0.0 stays on the robot.** After a fall or a stop: check the recording, say what happened in one line, try again, at most three tries per step. 1.0.0 goes back only if 2.0.0 cannot stand at all after three tries.

The day (runs 1 to 4 before an hour's pause, the rest after it):

- **Step 1**: the owner's approval ("i approve") and yes; 2.0.0 written, every byte right. It came up in **hardware fault** (the angle sensor did not answer; most likely hung through the read-out's reset of 1.0.0 while USB kept the board fed); USB out for 5 s cured it (the second of three trial starts). Then **"Firmware confirmed"** and read back the same.
- **Step 2**: nothing moved, 25.0 V, step 0.96 ms. `sensor_filter.py` NOT CONFIRMED (0.52/0.49/0.50), advisory, logged.
- **Step 3**: three holds that agree on the second try, 2.7/0.7, 2.9/0.7, 2.8/0.1; front to back grows towards FORWARD.
- **Standing**: **3 s, 10 s and 30 s to their time limits** (the first stands of the open firmware on the robot): wheels at most 22 to 27 in the first 2 s, lean at most 1.5°, step at most 1.32 ms, rocking front to back 0.19 to 0.32°, motors off within 16 ms of every stop.
  Three starts were ended by "Bench day" at 2.1 to 2.7 s, wheels 41 to 50: after a lean-out at the release, the heading hold's share stacked on one wheel's balance share (sum of the two up to about 29, the heading drifting 4°). Whether that limit fits 2.0.0 is for the owner or the CoS.
- Fixed on the way: the PC's voice guide took the app's battery warning under load for a stop and said "let it fall" 2.5 s early in run 3.
- **CoS decision after the pause**: the cause of the three "Bench day" stops is the lean at the start plus the heading drift, not the firmware. So **the "Bench day" wheel stop goes to above 50 after 3 s** (was above 40 after 2 s); **a wheel at 60 stays an instant stop**; the firmware's own limits are unchanged. **2.0.0 stays on the robot.**
  Built before run 4's last try: changed `BenchDay.Wheel` to 50 and `BenchDay.StartTime` to 3 s in `app/src/BalanceControl.Core/Safety/BenchDay.cs`, with its tests and decision 48's text, before run 4's last try. All three stops of today (41, 46, 50, each at 2.1 to 2.7 s) would have run on under it.
- Resumed the same evening (owner's order): no writes to the chip, 2.0.0 stays; the write tool's date cleared (DAY = None, file LOCKED).
- Run 4 failed three more tries under the new limit (Bench day at 3.4 and 3.6 s, wheels 54 to 55; once the firmware's held-start stop at 1.8 s). **CoS decisions then**: "Bench day" OFF for the rest of the day (the app's 60 and 8°, the firmware's stops, Space and B stay); **battery start limit 23.5 V** (firmware's own low-battery stop unchanged); run 5, the data runs, CD-19, CD-20 and the comparison without asking again unless a firmware stop or a fall. **Top item for the next clean-room tuning session: the slow wheel build-up (heading pull plus lean after the release).**

- **Owner's approvals for longer runs**: the app's reaction-wheel stop **72** (was 60; firmware's own stops unchanged) and run lengths **60 and 120 s**. Built, 1019 C# and 619 Python tests pass.
- **CoS: data-collection mode** for the rest of the day. **Run 6: 60 s and run 7: 120 s, both stood to their limits** (wheels 45 and 64). Then six runs failed within 7 s (a drive, 15° and 90° turns never sent: the app turns only below 40):
  three falls (firmware's lean stop), one app 72 stop as it fell, two held-start stops (SF-14, a wheel at 60 in the first 2 s, hands off). Every run from 24.33 V up stood to a limit (but one held start); every run from 24.17 V down failed.
- **The motors were not the limit**: at the falls the motor command was at most about 1840 of 3500; 2.0.0's control law stops asking for speed at 70. The owner asked for a motor test at higher speed (on its back, wheels free, authorised): 2.0.0 has no such command, and a test program would need a write: not done.
- **Data**: data pack `incoming/2026-12-20-d` to `-i` (sanitised by the app's export). `compare_firmware.py`, 1.0.0 (bench day 3) against 2.0.0, standing: wheel peak 29 vs 40 (+38 %), rocking sideways 0.15 vs 0.27° (+80 %), front to back 0.27 vs 0.56° (+104 %), starts 3 of 3 vs 7 of 17.
  **Findings and the top five tuning changes: [BD5-FINDINGS](../firmware/BD5-FINDINGS.md)** (heading hold, the balance share first near the ceiling, start from the day's point, sideways damping, the held-start rule).
- **Not done**: CD-19 (2.0.0's link-loss stop on the robot, still unproven there) and CD-20 (the owner changes the two lines of `.claude/CLAUDE.md` that name the robot's firmware). Turns of 2.0.0: no data yet.
- **Owner's decisions at the end** (2026-12-20): **(1) minimal testing**: new tests at the robot only for things never tested before; everything else from recorded data and simulation. **(2) The reaction-wheel speed limits will be set from the motors' measured capability**; the test space is secure.
- End: testing stopped by the owner; the app closed; the write tool locked (DAY = None, file LOCKED); robot off. "Bench day" left off in the app's settings.

## 4m. F3: open firmware 2.0.1 (2026-12-20, night; clean-room, no robot)

Log: [F3-LOG](../firmware/F3-LOG.md). Decisions CD-21 to CD-26, questions Q49 to Q54.

- **What was wrong with 2.0.0**: the model had no springy drive train (18.8 Hz), so the drive law rocked on the robot; the wheel limits came from caution (ceiling 70, stops 60 and 72); the heading hold stacked its bursts on one wheel; starts began from a stored zero; hands that held on were taken for a runaway.
- **2.0.1**: the model fitted again from the 200 Hz runs of 19 and 20 December (CD-21); wheel limits from what the motors can do (CD-22: ceiling 80 to 95, stops 90 for 1 s, 100 for 0.5 s, 110 at once; the app stops above 100); the laws retuned (BD5's top five); the older drive model is reported only (CD-23); what the tests ask of turns (CD-24); the heading hold tells a held body from a thrown one (CD-25).
- **Checked**: everything in CI's list on the final sources, the app's 1019 and the toolkit's 619 tests. `fill_and_build.py`: GO, the sum above.
- **Simulated 2.0.1 against 1.0.0 on the robot** (20 robots, 30 s): wheel peak 13 (7 to 24) against 29; rocking sideways 0.084° against 0.153°; front to back 0.248° against 0.275°; starts 20 of 20; 197 of 200 quarter turns within 5°.
- **How far to trust it**: the model read 2.0.0's rocking 1.8 times too low; with the same error 2.0.1 rocks 0.35 to 0.45° front to back and loses to 1.0.0 on that one measure. The heading drift seen on the robot (0.35° a second) is not in the model.
- **For bench day 6**: [BENCH-DAY-6](../firmware/BENCH-DAY-6.md); `test_pattern.py` (the pattern on simulated robots: 60 of 60 made it, 258 s in the middle, 406 s at most); `compare_firmware.py --pattern 10 60`; a run length of 420 s in the app and the toolkit (CD-26). The app has no sequencer: the bench session plays the pattern through the app's own controls; a full turn is four quarter turns.
- **Open**: Q49; `docs/firmware/CONTROL.md` and `GAINS.md` still describe 2.0.0's law in places; CD-19 and CD-20 from bench day 5; `.claude/CLAUDE.md`'s `--limit 3|10|30` line and its two sentences on the robot's firmware are the owner's to change.

## 4n. S23 (2026-12-21; clean-room, no robot)

Log: [S23-LOG](../firmware/S23-LOG.md).

- **The owner's approvals, given via the CoS with the order of 2026-12-21**: (1) unicycle runs of up to 420 s; (2) an automatic sequencer in the app: it may send the approved movement frames with no key held, and Space, B and every stop of the
  firmware and the app still end it at once; (3) the full turn is made as four turns of 90°. The flash approval is not among them: it is typed on the day.
- **CD-20 done**: the owner had the lines of `.claude/CLAUDE.md` changed that named 1.0.0 as the robot's firmware (it is 2.0.x) and the run limits (3, 10, 30, 60, 120, 420).

- **The model's gaps**: front to back closed (the tyre resists rolling, and slow pushes whose size is set, not explained); the heading's drift only in part (the tyre lets go as it rolls; 0.1° a second simulated, up to 0.35 on the robot; what twists the robot is open, Q56).
- **2.0.2** (CD-27, CD-28): 2.0.1 loses to 1.0.0 front to back on that model (0.33° against 0.27°) and leaves a fifth of the quarter turns unfinished. 2.0.2 has a stiffer drive law, and a quarter turn takes 16 s in the middle instead of 34. Conditions of six model tests, the soak test, the chip's 90° turn and the fit's self-test were changed, with reasons (08-acceptance). **Calibration `C1` misses its aim of 0.1° in 5 to 7 % of the runs (Q57, the owner's).**
- **The app plays bench day 6's pattern by itself** ("Play the test pattern by itself" on the Drive page). It knows the gains of 2.0.1 and 2.0.2.
- **The robot stayed switched off.** The owner allowed all testing for the night; the write was not made (it is typed on the day, and the tool is not in reach of this mode) and nothing was sent.
- **Open**: Q56. (Q57 is answered and the sequencer is in `.claude/CLAUDE.md` since S24.)

## 4o. S24 (2026-12-21; clean-room, no robot)

Log: [S24-LOG](S24-LOG.md). Not released: all of it is under "Unreleased" in the [changelog](../../CHANGELOG.md).

- **"Calibrate zero" is accepted at 0.15°** (CoS, answers Q57). The row in `firmware/QUESTIONS.md` still says "open": the next firmware session closes it.
- **CI** on every push takes 2 to 3 minutes instead of 15 to 35. The long campaign runs every night at 02:23 UTC and on demand (`gh workflow run campaign.yml`): **run it by hand after a change under `firmware/` and before a release.** Privacy is unchanged, on every push.
- **The robot's model** ([model/](../../model/README.md)): without shrouds, plate 182 x 181 mm, clear reaction wheels (drawn as a V; a roof since bench day 6), belt drive; renders, turntable, glTF. Visual only. **Rejected by the owner and made again in S27 (section 4u).**
- **The app**: the solid model on the Robot page with its wheels at real speed; a replay of any recording there, with its charts beside it. The sideways lean was drawn to the wrong side and is right now.
- **The demo page**: <https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/> ([web/](../../web/README.md)), built, checked and published by `pages.yml` from `main`. It runs the firmware's own C files, so it follows them.
- The one look it asked for was taken on bench day 6: a roof, A in front. Model, app and demo page follow; the brand's mark was right.

## 4p. Bench day 6 (2026-12-21; the owner alone at the robot; flash approval typed in the session)

Log: [BD6-LOG](../firmware/BD6-LOG.md). Findings: [BD6-FINDINGS](../firmware/BD6-FINDINGS.md).

- **2.0.2 written, read back the same, confirmed by itself.** The way back (2.0.0 as it ran, and 1.0.0) is in the private folder; the write tool is locked again.
- **The test pattern three times out of three** (295, 212, 199 s), one hand release each: first drives and first turns by angle of the open firmware on the robot. No fall, no rule stop.
- **CD-19 done**: link lost, motors off after 3.0 s, reason 7. CD-20 is open.
- **Against 1.0.0, standing**: wheel peak +24 %, sideways +28 % (runs overlap), front to back +34 %. Better than 2.0.0 in all three.
- **Against the simulation**: the first 10 s as computed. After the first drive not: the heading swings 25 to 35° in a drive and creeps up to 49° in 60 s, right turns take 27 to 46 s instead of 16, rocking front to back is two to four times as large. Cable or tyre: open.
- **The reaction wheels**: like a roof, tops together, A in front, B behind.
- The app's export now names the test pattern's moves in `keys`; before, a pattern looked like standing.
- After its USB plug was pulled and put back the robot was silent until switched off with USB out: a pulled plug stays out until the switch is off.

## 4q. S25 (2026-12-21; clean-room, no robot)

Log: [S25-LOG](../firmware/S25-LOG.md). Not released.

- **Q57 closed** (0.15° accepted); `.claude/CLAUDE.md` says 2.0.2 is on the robot and stays, its link-loss stop was seen, the reaction wheels lean like a roof.
- **The model** fitted again from bench day 6's 200 Hz runs (`results/turning.md`, `results/pattern-bd6-s25.md`). What 2.0.2 did, and why: the accelerometer's upright is 2.2° from the gyro's, so every turn added a false pitch and the wheel rolled after it; **rolling turns the body** (18 °/s² for each count a tick, forward to the right): the drive's swing; the tyre resists half as much at speed; a steady twist (+20 °/s², pushes left) and one that wanders: slow right turns, the creep. **The USB cable**: no sign of a wound-up cable; one that drags now and then is possible. Simulated 2.0.2 now: wheel 34, 0.199°, 0.373° in the last 60 s (the robot: 36, 0.19°, 0.37°).
- **2.0.3** (CD-30 to CD-34): the misfit corrected; steering while the wheel rolls; bursts of 25° at 90 °/s that do not count on the floor; stiffer loops, slower trims; the drive held to 8. Simulated against the real 1.0.0 (29, 0.153°, 0.275°): **17, 0.091°, 0.184°**, all better by more than 30 %; quarter turns 8 s left and 10 s right, none of 384 out of time; drive swing 5°.
- **Looser tests, each with a reason** (08-acceptance): M6 asks for 7 instead of 10 (the drive is held to 8, Q58); M2 front to back with three seeds, 1 of 27 may be lost; `heading_hold.py` counts 75° as lost, was 20.
- **Not met**: `soak.py`. Drives of 2 s still end in a stop about once in 80 in simulation (2.0.2: far more often), beyond what any recording covers. No long drives on the robot until one is recorded (Q58). **The nightly campaign's soak step is red for that reason** (5 of 48, limit 4); every other step is meant to be green.
- The app knows 2.0.3's gains.
- **After the nightly campaign** (CI, Linux): full turns arrived within 1° by the gyro, which after 360° is up to 1.5° off; a turn of more than 135° now arrives within 0.6° (M9). `test_refit.py`'s made-up robot leaves out the wander, which the fit does not cover (Q59 for real sessions). **2.0.3 was built again: 79,360 bytes, the sum above**; the first sum is void. Still red in that campaign, each with a question for the owner: soak (Q58), M9's full turn on Linux (Q60: 96 % within 2°, the gyro's heading over a minute), the refit's verdict on two runs (Q59). No full turns on the robot; quarter turns are not affected.

## 4r. Bench day 7 (2026-12-21, evening; the owner alone at the robot)

Log: [BD7-LOG](../firmware/BD7-LOG.md).

Findings: [BD7-FINDINGS](../firmware/BD7-FINDINGS.md).

- **2.0.3 written, read back the same, confirmed by itself; it stays.** Flash approval and yes typed; the write tool is locked again.
- **The test pattern three times out of three** (126, 179, 167 s), no fall, no rule stop. Run 1 without the USB cable. In run 2 the app left out one turn (a wheel at 40).
- **Middle of three, against 1.0.0 / 2.0.2**: wheel peak 32 (+10 % / -11 %), sideways 0.14° (-9 % / -29 %), front to back 0.18° (-36 % / -52 %). **Without the cable, one run**: 17, 0.05°, 0.18° (-41, -66, -36 % against 1.0.0).
- **Q56, cable or robot: mostly the cable.** Left turns 6 s without it, 18 s with it; both wheels together stood at 0 without it, at up to -62 with it; its twist changes sign. Without a cable there is no heading in the app's recording, so the robot's own twist is not measured yet.
- **Against the simulation**: as computed now, also after the first drive, without the cable; the model's steady twist was fitted to cable runs.
- **To change in the app**: the balance point expires after 12 hours; a pattern with a turn left out counts as whole.
- **CoS decisions given with the order** (a clean-room session copies them to `firmware/QUESTIONS.md`): **balance point** = a fixed property of the robot, the stored value is used, no holds on bench days unless the robot is rebuilt (the app still forgets it after 12 hours: to change);
  **Q58** accepted for now, bench days use 1 s drives, fixed in the next tune; **Q59** the fit is judged on all held-out runs with one combined score and a "same" band; **Q60** a known gap, the rule stays, turns are steps of 90°.

## 4s. F4 (2026-12-21; clean-room, no robot)

Log: [F4-LOG](../firmware/F4-LOG.md). Not released.

- **Rules and decisions**: `.claude/CLAUDE.md` says 2.0.3 stays and runs are cable-free; the CoS decisions are in `firmware/QUESTIONS.md` (balance point fixed, Q58 to Q60); Q59's rule is built (`refit.score`: all held-out runs, one combined score, "same" within 7 %).
- **Fast data without the cable** (CD-35, PR-19 to PR-21, firmware 2.0.4): frames of 13 bytes, 50 a second: angles, heading, wheel speeds, motor commands; once a second the state. Asked for with the approved `60` twice within a second (**no new frame**; Q62 is the owner's:
  a frame of its own later? is 95 % of 9600 baud enough?). Emulated chip: 50.0 frames a second, none lost; 25 a second is 61 %. Longest tick 1.72 ms of 2.0. **The real Bluetooth module is unproven: bench day 8's first reading.**
- **The app** (on `main`, ordinary work): experimental switch "Fast data without the cable" (off by default); shows the heading, records every frame, exports such runs at 50 rows a second; **keeps the balance point without a time limit**; a pattern's turn counts only if made. 1139 tests.
- **The twist, cable and robot apart** (CD-37, `results/twist.md`): the steady and the wandering twist were the cable's (45 deg/s², about 18 s, changes sign); the robot's own is +7 ± 10, none to speak of. Score on the two held-out runs 0.71: better.
  **Simulated 2.0.4 without a cable against the real 1.0.0, last 60 s of the pattern: wheel 14 against 29, sideways 0.10° against 0.153°, front to back 0.17° against 0.275°** (bench day 7's one real cable-free run: 11, 0.06°, 0.17°).
- **Q58 not fixed: cause found, remedy held back** (CD-38). It is the drive motor as it warms (198 of 200 robots get through 20 minutes of 2 s drives if it keeps its strength, 153 otherwise). Every drive command 1.2 times as large gives 196, but puts cold robots near the other edge,
  and the real drive is not known to 20 %. **The control law is untouched.** Needed from the robot: one 2 s drive cold and one warm, recorded with fast data: a new approval. Drives stay 1 s.
- **2.0.4** (CD-39): 2.0.3's law (the same commands in 647,818 ticks of 20 simulated patterns, fast data on or off) and the fast data. The gain is the data, not the balance. The campaign by hand: all pass but the soak.
- **The loosened tests**: M6 asks 7 of all nine plants again (was 8 of 9); the fit test has its wander back. Kept, each with a written reason: M6's 7 instead of 10 (the firmware holds 8), M2's 1 of 27, the heading's 75°. **The soak stays red** (43 of 48, limit 4 stops; Q58).
- **Fast data, a repair** (CD-40): each frame's wheel mean was rounded by itself, so at 25 a second a creeping drive wheel was told twice too fast; the remainder is carried now. Found by the campaign.
- **Open for the owner**: Q62 (above); Q58's two long drives; the switch "Fast data without the cable" on bench day 8 is the owner's yes to `60` twice a second while armed. *(All three decided in S26, section 4t.)*

## 4t. S26 (2026-12-22; bench mode, unattended, no robot, nothing flashed)

- **CoS decisions for the owner, given with the order** (the next clean-room session copies them to `firmware/QUESTIONS.md`; nothing under `firmware/` changed in S26):
  **Q62** = no new frame; the link stays at 9600 baud; the app steps down to 25 a second by itself; **the switch "Fast data without the cable" goes on for bench day 8**.
  **Two recorded forward drives of 2 s, one cold and one warm, are planned on bench day 8** (Q58), **subject to the owner's typed approval that day**: the decision plans them, it does not approve them.
- **[BENCH-DAY-8](../firmware/BENCH-DAY-8.md)** had them as step 4, after the three patterns (**changed in S27, section 4u: the cold one first, no rest**), no cable, recorded: warm = straight after a run (the third pattern), cold = after a rest. A stop by the firmware there is data, not a failure, and does not count against 2.0.4. Every line that said "no drives of 2 s that day" is corrected; the comparison is step 5.
  **This session's own readings, the safer way each time, for the owner to overrule**: the drives are made only with the fast data arriving (a recording without it has no motor command); one try each, forward only, a run of 30 s with the pattern off; the rest before the cold drive is at least 30 minutes switched off (assumed: how fast the drive motor cools is not known);
  the PC first tries in the simulator whether the app holds forward for 2 s as it is, and if it does not, the drives are not made that day.
- **README and roadmap corrected from this ledger**: the open firmware has run on the robot since 2026-12-20 (2.0.3 there now); the app and the toolkit cannot write to a chip, but the open firmware is built here to be written and was, over USB, with a tool outside the repository, each time with the owner's approval; the README's roadmap names bench day 8, the long drives, updates over Bluetooth and the bike's battery.
- **The robot's new look: not started.** The order named two private reference pictures and said to stop if either was missing; neither was in the private folder under the name given. So no change to the Blender script, the renders, the glTF, the app's Robot and Drive views, the demo page or the README's pictures: they are still S24's, which the owner has rejected. **Done in S27 (section 4u).**
- Nothing under `firmware/` changed: `git diff --stat 7ef4a71 -- firmware` is empty, 2.0.4's sum holds.

## 4u. S27 (2026-12-22; bench mode, unattended, no robot, nothing flashed)

- **Bench day 8's order changed (CoS decision, given with the order).** [BENCH-DAY-8](../firmware/BENCH-DAY-8.md): the **cold** forward drive of 2 s is **step 3**, right after the link check and before the three patterns, with the robot rested (it is 2.0.4's first start on the robot); the patterns are step 4; the **warm** drive stays straight after the third pattern (step 5); the comparison is step 6. **The rest of 30 minutes is gone.**
  A stop in the cold drive does not cancel the patterns, unless something moved that should not have. Both drives still need the owner's typed approval that day, before the first one.
- **The app can hold forward for 2 s in a 30 s run as it is** (tried in the simulator, the app as on `main`, twice; nothing was changed for it). The key was held 2.0 s from second 10: the forward frame went out 0.16 s after the key went down (the 200 ms between frames), was sent again while the key was held, and the released stick went out 0.03 s after the key came up, so forward stood for 1.85 and 1.87 s; both runs went on to their 30 s.
  Nothing in the app ends a straight drive by its length: the 0.6 s limit is for turns only. The run limit, 300 ms without input (a held key counts) and every stop bound it. **For forward to stand a full 2.0 s, hold the key about 2.2 s.** Both runs were against the simulated stock program (the simulator's open-firmware switch did not take in that try); the same code decides for a 2.x, only its resend rhythm is 0.4 s instead of 1 s.
- **The robot's look, made again.** S24's rework is rejected (wheels full of holes and pegs, clutter); the model is back to the plain style of `31638bc`, with the real robot's shapes. The owner's reference pictures in the private folder were **looked at for shape and proportion** (which ones: the owner's local ledger). **Nothing was traced or copied; no picture, crop or private file name is in the repository.** [model/README](../../model/README.md) says so.
  - **Where the photos and the order's list differed, the photos won** (for the owner to confirm with a ruler):
    1. the body is **two upright aluminium plates side by side** (each about 154 mm long and 156 mm high, 31 mm over all, cut corners, a step at the upper front), the drive wheel between them: not one flat plate of 182 x 181 mm;
    2. the **reaction wheels are about 95 mm across**, not 157 mm: about 157 mm is what the whole robot measures across from above;
    3. the wheels pass **through openings in both plates**, their motors at the hubs between the plates; the robot is about 181 mm high over all.
  - **Decided here, for the owner to overrule** (the pictures do not say): the end with the control board is the front; the belt is on the robot's right; the file names stay (`robot.glb`, the renders); `dimensions.json` has new keys for the plates (`plate_half_gap`, `plate_bottom`, `plate_top`, `plate_foot_cut_*`, `plate_notch_*`; `plate_height` and `plate_half_width` are gone) and `RobotShape` follows them; `weight_height` is 100 (assumed).
  - **The clear wheels** read on a light and on a dark ground (a faint tint, frosted cut edges), have three arms like a Y and no holes; one arm carries a strip of tape, half white and half black. In the app and on the demo page a fast wheel's smear is now strongest where the wheel is and fades behind it: the way it turns shows. In the turntable both wheels turn the way they did while the real robot stood, slower than there.
    **The node names of `robot.glb` and the sign of a positive turn are unchanged** (`RobotSceneTests` holds them).
  - **What follows the new model**: the renders (hero and axes, both grounds), the turntable, `robot.glb`, the app's two pictures (first screen, About), the Robot page (solid), the Drive page (lines: `RobotScene.cs` draws the two plates, the wheels through them, the belt and the board; `WheelSchematic` has the side plate's outline and wheels without holes), the demo page (its camera nearer), the README's and the design pages' screenshots, the brand page, the changelog.
  - **One full render round** (two were allowed), after low-sample previews from the pictures' angles.
  - **What still differs from the real robot**: every size but the drive wheel and the sensor's height is an estimate by eye; the board is two plain boards with a few blocks; the battery is one grey block; no wires, no encoder discs, no switch, no sockets; the plates have no small holes; the belt's teeth are not drawn; which end is the front and which side has the belt are assumed.
- **Checked**: the app's tests (1139 C#) and the toolkit's (619 Python) pass, the linter is clean; the app's Robot and Drive pages and the demo page were opened and looked at, in the light and the dark theme, with the wheels turning (the app in demo mode: the built-in 120 s run on the Robot page, a simulated run of 30 s on the Drive page; the demo page in a headless browser, `web/look.mjs`, all its checks ok).
- Nothing under `firmware/` changed: `git diff --stat 7ef4a71 -- firmware` is empty, 2.0.4's sum holds.
- **Screenshots**: the eleven of `docs/screenshots` that show the unicycle, and four of `docs/design/screens` (the first screen, About, the robot from behind, the conductor's hold), were taken again with the app's screenshot run (simulator). The other pictures of [S22-LOG](S22-LOG.md) are left as that day's record.
- **Seen, not looked into then**: switching the app's theme from light to dark while it runs left the surfaces light. Looked into and mended in S28 (section 4v).

## 4v. S28 (2026-12-22; bench mode, unattended, no robot, nothing flashed)

- **The end beep** (the owner's order; [decision 53](decisions.md)). Before every planned end of a run (its time limit, the end of the test pattern's last step) the PC beeps at 3, 2 and 1 s, then plays one long, higher tone at the end itself.
  Anything else that ends a run (lean, a wheel too fast, the link, the battery, the firmware, B, Space, Esc, a refused start) plays a short low double buzz at once; a run stopped early gets no countdown. It follows the one sound
  setting ("Start cue, warning and end sounds"); "Play end beeps" in Settings plays all of it for the check from the spot.
  - **Nothing the app sends, and no moment of a stop, changed.** The controller got two things that only read: `PlannedEndIn` and the run-end event's `Planned` (true for "time limit" and "test pattern done" only). `RunEndSignal` (Core) decides which sound is due;
    `EndBeep` (App) plays it on a timer of its own, every 25 ms, not on the screen's thread.
  - **Decided here, for the owner to overrule**: a run of 3 s beeps at 2 and 1 only (not as it starts); a beep more than half a second late is left out; a refused start plays the stop sound; a direction key that takes the test pattern over
    cancels its countdown, and the run limit's own comes later; the sounds are single notes of 1047 Hz (0.13 s) and 1568 Hz (0.9 s) and a 233 Hz buzz (two of 0.09 s), at more than twice the level of the two older sounds; one setting for all sounds.
  - **Tested on the clock**: 31 new tests (1170 C#), among them every kind of stop at 7.4 s of a 10 s run (after the beep at 3: the buzz, and neither 2, 1 nor the end tone), the whole test pattern, and the app's own timer in real time.
  - **Seen in the app, simulator**: a 10 s run beeped 7.005, 8.002 and 9.002 s after its start, the end tone came 1 ms after the run ended and 47 ms before the stop frame was on the line; a run stopped by the wheel limit buzzed at once. **Nobody has heard them yet from across a room**: that is bench day 8's check.
- **[BENCH-DAY-8](../firmware/BENCH-DAY-8.md)** (the owner's order): after the write, with the plug out and the switch off, the owner carries the robot and its mat to a larger hard floor; **the same spot for every run, the floor and its distance to the PC written down**;
  the controller is in the owner's hand and **B is the stop there**; step 2, lying down at that spot, now also checks that B stops, that the link holds from there for a minute, and that the beeps are heard. Every run's description says when it beeps.
- **The wheel drawing, made again** (the owner's order; [decision 54](decisions.md)). `WheelSchematic` in the Wheels panel is now a side view to scale (from the robot's right, the belt's side), and each reaction wheel is drawn once more
  as seen along its axle from its motor, with its dial round it. Each wheel turns the way and as fast as the real one; a fast wheel blurs; the arrow at a motor is its push; both pulleys, the belt's teeth and the floor run with the
  drive wheel; the body leans front to back, 4 times larger, and the drawing says so. Bands, peaks, numbers and the firmware's ticks are as they were. `WheelMotion` (Core, receive only) feeds it: the fast data when it arrives, the status lines otherwise.
  - **Nothing the app sends, and no stop, changed.** The drawing holds a feed of readings; a test names the files that may arm and it is not among them.
  - **A positive reading turns a reaction wheel anticlockwise as seen from its motor**, the drive wheel forwards (the model's axles, the firmware's signs; checked against the data pack's run of 21 December). The words beside the drawing
    said "clockwise" before: that was the old drawing's way. They now say "anticlockwise seen from its motor", "forward", "back".
  - **Watched** in the simulator through whole test patterns as sequences of pictures, light and dark (108 pictures each, about one a second, three in a row where a drive or a turn begins, one line of numbers beside each): standing,
    forward, back, both turns, the end, lying. In every picture with a wheel above 2 units (67 for each reaction wheel, 8 for the drive wheel, both sequences) the drawn way is the data's, and steady speeds are the data's
    (40.25 units told, 39.1 to 40.0 turns a second drawn; 39.3 is exact). Standing, the fast data's fractions of a unit show as a slow creep both ways; with status lines alone a 0 is drawn still.
  - **One improvement pass after the first look** (as ordered, no review rounds): a fast wheel was a tangle of spokes and is now a tail, then an even haze; a lean beyond what is drawn is said ("more than is drawn"); the drawing says
    how many readings a second it has and what the arrow is ("its command" with the fast data, "its push, worked out" without); what only explains gives way where a label would touch.
  - **Measured, simulator, a whole pattern with the drawing on the screen** (173.5 s, this PC's 144 Hz display): **144 pictures a second**, none more than 25 ms after the one before (longest 20.8 ms); the drawing took 0.28 ms a picture
    (3.3 ms at most). **Commands** reached the simulated robot every 219 ms on average with the drawing and with the panel hidden; **telemetry** every 16.4 ms in both; **a stop** posted the keyboard's way was a frame at the robot
    after 32, 61 and 67 ms with the drawing shown. With the panel hidden the same posted stop took 124 to 166 ms and the screen drew 62 pictures a second: with nothing to draw, WPF wakes for a posted message only on a timer.
    A real key press is a Windows message and wakes it at once, so that says nothing against the app without the drawing; it is written here so that nobody takes the hidden case for the faster one.
  - **Decided here, for the owner to overrule**: the side view is from the right (the belt's side); the drive wheel's speed has a straight scale under the floor, not a dial; the lean is held at 16° drawn; the panel has the drawing on top
    (up to 720 wide) and the three rows under it; the numbers beside the drawing stay the status line's whole units, also while the fast data moves the drawing (they can lag it by a fifth of a second).
  - **Not seen on a robot**: the drawing has only had simulated data. Bench day 8 is the first time it gets real fast data; if a wheel there turns the other way than the real one, that is a finding for the drawing, not for the robot.
- **The simulated unicycle** got two changes for it: its fast data now has small corrections while it stands (two slow waves of a fraction of a unit; none in the quiet mode the tests use) and motor commands of the real size and
  sign (the drive motor's the other way round, HW-5); and it hands its bytes on in order. **That was a fault**: on a busy PC two timer steps could run at once, the later frame overtook the earlier, and the app counted 31 frames lost
  and asked for 25 a second (seen once in the measuring, while a file search ran; not seen again since, through two more whole patterns with the renders running).
- **The tyre** (the owner's order). The drive wheel is like a small bicycle wheel: a narrow tyre (17 mm, was 22), round in section, a light tread with a rib round the middle, on a grey rim (radius 23 mm, new in `dimensions.json`) with a
  disc of five holes and a hub; **66 mm across as measured**. Shape and proportion by the owner's pictures in the private folder, **looked at only** (which: the owner's local ledger); nothing traced, no picture, crop or private file name here.
  One full round: `build_robot.py`, all renders, the turntable, the app's two pictures, `robot.glb` (1.5 MB, was 1.1), the app's line drawing (`RobotScene.cs`), `RobotShape`, the demo page (built and opened in a headless browser, all checks ok).
  The page's preview picture, which still showed S24's rejected look, is the new hero render now.
- **The theme change, mended** ([decision 55](decisions.md)). Three faults, each reproduced in the running app (`--shot theme-settings`, `--shot theme-windows`): the window's background stayed one theme behind (a dark theme on a light
  ground: the fault of section 4u); when the app follows Windows and Windows changes, everything inside the window kept the old theme; from the second change on a primary button kept the old ink, dark on dark.
  **Not tried**: Windows itself switched between light and dark (this PC's settings were left alone), and no look at the real screen with the backdrop behind the window; a contrast theme takes the path it took before.
- **Seen, not looked into**: in every run of the test pattern, also in those of 21 December, the event log has one gap of 0.4 s between two forward frames and one between two back frames (0.2 s is the rule). It is not the
  drawing's (the same before it) and far from the robot's 3 s; whether a frame is left out or only not logged is open.
- **CI was red after the end beep's push (e303cd5), mended here.** Its real-time test counted no beep on the build server: the beep's clock was a timer of the shared thread pool, and with that pool busy the timer waited for seconds.
  Reproduced here (400 waiting jobs in the pool: one beep of three), then the beep got a thread of its own (`EndBeep.cs`): all three with the same load. That is also the better beep for a bench day on a busy PC. Nothing else of part A changed.
- **Screenshots** (simulator, taken again on purpose): the three of the wheel drawing (light, dark, contrast), the eight more of `docs/screenshots` and the ten of `docs/design/screens` that show the robot, the Drive page or the Settings page
  as they are now. Those stills hold the drawing at rest on purpose (a picture that differs every time is no reference); the moving drawing was looked at in the sequences above. **In the contrast theme the drawing was looked at in that one
  still only**, not through a run; reduced motion and the screen reader's text are covered by tests (`WheelDisplayTests`), not tried by hand. The run's own check of names and keyboard focus: 2095 controls, no problem.
- **Checked**: 1185 C# and 619 Python tests pass, the linter is clean; the app was started normally in demo mode after the theme change (the first try threw while the window loaded: the backdrop must not be changed then, which is now a rule in the code and a test).
- Nothing under `firmware/` changed: `git diff --stat 7ef4a71 -- firmware` is empty, 2.0.4's sum holds.

## 4w. S29 (2026-12-22; clean-room, unattended, no robot, nothing flashed)

- **The robot's front (owner, 2026-12-22): the control board is at the back, forward is the opposite end, and at rest the robot lies on its back.** S27 had assumed the board in front. The body is turned half round as one piece, not mirrored: the belt is on
  the **left** now, the battery in front, the board behind. Reaction wheel A stays in front and B behind; node names, signs and turning directions are unchanged. The model, `robot.glb`, all renders and the turntable, the app's Robot and Drive pages, the
  wheel drawing (seen from the left, the belt's side), the demo page and the pictures follow.
- **The recordings agree**: two lying ones in the data pack read a pitch of -94.5 and -94.2 degrees; in all 27 recorded standing runs the drive wheel's speed 40 ms later goes with the pitch (correlation 0.13 to 0.54), so a positive pitch leans forward and -95 is tipped onto the back.
- **[BENCH-DAY-8](../firmware/BENCH-DAY-8.md)**: "lying" means on its back, wheels free. In the first drive the owner says whether it moves away from the board's end: that is the last check of the front.
- **Left for the owner**: `.claude/CLAUDE.md` and `docs/devices/unicycle/safety.md` still say "on its side" as the unicycle's default position. That is safety text, so it was not changed without being asked.

## 5. Next, in this order

**The open-firmware series** (owner's plan, 2026-12-14):

| Session | Work | Robot |
|---|---|---|
| S1 to S5 | specification and data pack; safety core; the rest of the firmware, bootloader, simulation; the slack belt | done |
| S6, S7 | independent review, then its whole fix list ([S7-LOG](../firmware/S7-LOG.md)) | done |
| S8 | the item 4 crash explained, the bench program's pulses checked ([FABLE-S8](../firmware/FABLE-S8.md)) | done |
| S9 | the three fixes of FABLE-S8, the sine study, the test campaign ([S9-LOG](../firmware/S9-LOG.md)) | done |
| S10 | Q26, Q27, the late stops, robot 207 ([FABLE-S10](../firmware/FABLE-S10.md)) | done |
| S11 | Q29's rule and its proof, the heading, the campaign, soft hands, bench readiness ([S11-LOG](../firmware/S11-LOG.md)) | done |
| S12 | Q31 to Q34 as decided; the recording pipeline ([S12-LOG](../firmware/S12-LOG.md)) | done |
| Bench day 1 | 11 board values measured, sensor delay not valid, 1.0.0 back on ([09-open-points](../firmware-spec/09-open-points.md)) | done, 2026-12-16 |
| S13 | its values and recordings, fill-and-build, the plan for day 2 ([S13-LOG](../firmware/S13-LOG.md)) | done |
| S17 | pushing from the default mode, the full turn on a grippy floor ([S17-LOG](../firmware/S17-LOG.md)) | done |
| S18 | the decisions built, PLAN-F1 tasks 1 to 4, 6, 8, 9, 12, 14, 15, 18, the bench build outside `firmware/` ([S18-LOG](../firmware/S18-LOG.md)) | done |
| S19 | the write tool, the build tried in bench mode, the app's group A, the readiness list for one person (bench mode) | done |
| S20 | the app's "Bench day" setting, the day's plan for the user alone ([S20-LOG](S20-LOG.md)) | done |
| Bench day 2 | NO GO for 2.0.0, values missing; 1.0.0 stood 3, 3, 10 and 30 s (section 4f) | done, 2026-12-19 |
| S21 | section 4g | done |
| S22 | section 4h | done |
| Bench day 3 | NO GO for 2.0.0, no sensor delay; 1.0.0 stood three times 30 s without a cable (section 4i) | done, 2026-12-20 |
| F2 | section 4j: the delay computed and proven, the start checks for one person, the held-start rule, the plan for day 4 ([F2-LOG](../firmware/F2-LOG.md)) | done, 2026-12-20 |
| Bench day 4 | 2.0.0 written and confirmed, **sensor check NOT CONFIRMED twice, never started**; 1.0.0 back (section 4k) | done, 2026-12-20 |
| Bench day 5 | 2.0.0 written and stays; stood 3, 10, 30, 60 and 120 s; 11 of 18 starts ended within 5 s; findings and top five (section 4l) | done, 2026-12-20 |
| S23 | section 4n: the model's gaps, 2.0.2, the app's sequencer ([S23-LOG](../firmware/S23-LOG.md)) | done, 2026-12-21 |
| S24 | section 4o: faster CI, the robot's model, replay in the app, the demo page ([S24-LOG](S24-LOG.md)) | done, 2026-12-21 |
| F3 | section 4m: 2.0.1 from the recordings, the wheel limits, the plan for day 6 ([F3-LOG](../firmware/F3-LOG.md)) | done, 2026-12-20 |
| ~~clean-room tuning session~~ (was F3) | [BD5-FINDINGS](../firmware/BD5-FINDINGS.md): the five changes, from the data pack (d to i) and simulation; the reaction-wheel limits from the motors' measured capability (command against speed in the recordings); a 2.0.1 build. **Minimal testing** (owner): a robot test only for what was never tested | no |
| Bench day 6 | section 4p: 2.0.2 on the robot, the pattern three of three, the link-loss stop, A in front ([BD6-LOG](../firmware/BD6-LOG.md)) | done, 2026-12-21 |
| S25 | section 4q: the model after bench day 6, 2.0.3 built ([S25-LOG](../firmware/S25-LOG.md)) | done, 2026-12-21 |
| Bench day 7 | section 4r: 2.0.3 on the robot, the pattern three of three, the cable is most of the twist ([BD7-LOG](../firmware/BD7-LOG.md)) | done, 2026-12-21 |
| F4 | section 4s: fast data over Bluetooth, the twist with cable and robot apart, Q58's cause, 2.0.4 built ([F4-LOG](../firmware/F4-LOG.md)) | done, 2026-12-21 |
| S26 | section 4t: Q62 decided, the two drives of 2 s planned for bench day 8, README and roadmap corrected; the robot's new look not started (reference pictures missing) | done, 2026-12-22 |
| S27 | section 4u: bench day 8's order (the cold drive first, no rest), the app holds forward for 2 s (simulator), the robot's look made again from the real robot's shapes | done, 2026-12-22 |
| S28 | section 4v: the end beep; bench day 8 on a larger hard floor, the controller in hand; the wheel drawing made again; the tyre; the theme change mended | done, 2026-12-22 |
| **Next: bench day 8** | [BENCH-DAY-8](../firmware/BENCH-DAY-8.md): write 2.0.4, the plug out, **the robot and its mat carried to a larger hard floor**, the link, B and the end beep checked lying down there, the pattern three times **without the USB cable**, recorded over Bluetooth. With the owner's typed approval of both that day: a **cold** forward drive of 2 s before the patterns, a **warm** one straight after the third | yes |
| then, clean-room | the runs' heading: the robot's own twist while it rolls and turns; the drive's correction for its motor's strength (Q58), if bench day 8's two drives of 2 s were made and recorded; Q62's decisions into `firmware/QUESTIONS.md` | no |
| then | the rest of B1 to B12, upright U2 to U9, signing key, update sender, one approval at a time | yes |

**Later, after 2.0.0 balances (the owner's list, 2026-12-20; not before):** the GPU (RTX 4090) for simulations; the OLED. (The model with bare spinning wheels, the demo page, GPU renders and the lighter CI are done, S24.)

**Before the next bench day** (kept from bench day 4's list, still true):
- The evening list in [BENCH-DAY-4](../firmware/BENCH-DAY-4.md). The user's part: batteries, glasses, controller, the USB cable in and lying loose. No cushions, no pushes.
- The write tool was set up for bench days 2, 3 and 4 and locked again each time (DAY = None, file LOCKED). The session that leads the next day sets it to that day's build and checksum and tries it on the simulated chip; the made-up test build gets a new checksum whenever the sources change.
- The microphone gave TOO QUIET and then NO SIGNAL on bench day 4: check it in Windows' sound settings before the day, or plan without a spoken stop.
- The word "stop" was not heard on 19 December. Space (while the hands are free), B on the controller and the power switch are the stops. "Bench day" sees five status lines a second and needs the link; it replaces no switch. The PC checks the microphone itself now: `.\Check-Microphone.ps1`.

Before the first open firmware on the robot: [what the app needs](../firmware/APP-CHANGES.md) (at least its points 1 and 2).

Besides: **0.6.2 on the unicycle**, owner at the robot, firmware 1.0.0: one normal supervised run with the recording checked afterwards (and
`uni record` beside it), the automatic calibration, held directions; the test conductor lying down first, with a real voice and real motor noise; then the countdown start (is "stop" heard over the
motors, is the voice early enough to let go). **Bike**:
battery and charger check, then 0.6.2 on the bike.

**For the owner to decide** (PLAN-F1 tasks 5, 13, 21 and the damaged stop frame are settled, section 4d): whether the app may ever send the open firmware's update (`50`) and save (`30`) commands; a run limit over 30 s (a 360° turn and
test U9 need it). Until then both stay out of the app and the scripts.

The rest of the list: [improvements](IMPROVEMENTS.md). Details: [roadmap](roadmap.md). Background: [development log](development-log.md).

## 6. Start prompts

**Next: bench day 8 (`.\bench.ps1`, a new conversation, the owner at the robot)**

> Read .claude/CLAUDE.md, docs/development/LEDGER.md (sections 4r, 4s, 4t, 4u, 4v and 5) and the owner's local ledger, then lead docs/firmware/BENCH-DAY-8.md step by step. No forks, subagents or parallel workers.
> Before the robot: fill_and_build.py must say GO with 2.0.4's sum from the ledger (81,024 bytes, c8705674...53d3e); if `git diff --stat 7ef4a71 -- firmware` shows a change, read out the sum it prints instead.
> The write needs my flash approval and a typed yes on the day. Then: plug out with the switch off; still switched off I carry the robot and its mat to the larger hard floor: the same spot for every run, write down the floor and its distance to the PC.
> I keep the controller in my hand: B is my stop there. "Fast data without the cable" on (CoS, Q62), sounds on. Before the first run, lying down at that spot: the link (write down the rate that arrives; it must hold for a minute),
> B stops it, and I hear the end beep from there ("Play end beeps" in Settings: three short beeps, a long tone, then the short low buzz of a stopped run).
> In every run the PC beeps at 3, 2 and 1 s before the planned end and plays the long tone at the end; the buzz means the run was stopped early. Tell me before each run when its beeps come.
> Ask me then to type my approval of two forward drives of 2 s today, before the first one; without it leave steps 3 and 5 out. With it, and only with the fast data arriving:
> step 3, the COLD drive, right after the link check, the robot rested: a run of 30 s, the pattern off, forward held about 2.2 s (the app holds it: tried in the simulator, S27), one try. A stop there is data and does not cancel the patterns, unless something moved that should not have: then nothing more today.
> Step 4: the test pattern three times without the cable. Step 5, the WARM drive: straight after the third pattern, within two minutes, no rest, the robot stays on, one try.
> No balance-point holds, in the pattern drives of 1 s only, no run with the cable in. Afterwards: export, import into the data pack, compare with 1.0.0 (the three patterns only), findings, ledger.

**After it: the clean-room session on its data (plain `claude`, a new conversation, no robot)**

> Read .claude/CLAUDE.md, docs/development/LEDGER.md (sections 4s and 5), docs/firmware/F4-LOG.md and bench day 8's findings. No forks, subagents or parallel workers. No robot, no flashing.
> 1. From the fast-data runs: the robot's own twist while it rolls and turns (twist.py, judged by Q59), and the turns' time against the model.
> 2. Q58: if bench day 8's two drives of 2 s were made and recorded, give the drive a correction for its motor's strength; else leave the law alone.
> 3. Copy S26's CoS decisions (ledger, section 4t) into firmware/QUESTIONS.md: Q62 = no new frame, 9600 baud stays, the step down to 25 a second by itself, the switch on for bench day 8; the two drives of 2 s as planned (S27, section 4u: the cold one before the patterns, the warm one after the third, no rest) and as made.
