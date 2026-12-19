# Ledger: Dual-Reaction-Wheel Unicycle Robot

One page. **Overwrite it, do not append**: at the end of every session and after every major step.
Last update: 2026-12-19 (S18, first part, bench mode, no robot, nothing changed under `firmware/`): D1 to D4 and Q39 to Q46 answered or left open on purpose (section 4d, [S18-LOG](../firmware/S18-LOG.md)). Before it, the same day: review F1. Firmware 1.0.0 is on the robot. **Next: a clean-room session for the four tasks before the day (first prompt in section 6), then [what must be ready](../firmware/BENCH-DAY-2-READINESS.md), then [bench day 2](../firmware/BENCH-DAY-2.md) (second prompt).**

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
the voice says which way to lean and counts three, two, one, go; the balance window is unchanged ([decisions](decisions.md) 46). Simulator only so far.

**Tests:** 816 C#, 616 Python (3.11, 3.12 and 3.14). The Python tests run on a virtual clock by default; `real_time` marks the few that need the real one.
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

**Unicycle.** Runs the private reworked firmware 1.0.0 since 2026-12-14; **it passed stage 4 and stays** (owner). Nothing of the firmware is in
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
| Battery | 3.7 V per cell to send | 24.0 V to arm, 23.0 V while running |
| Telemetry age | 0.3 s | 0.6 s |
| Frame gap | 50 ms | 200 ms |
| Stop without input | 0.3 s; disarms after 5 min | 0.3 s; run limit 3, 10 or 30 s |
| Other | speed 7.00, steering 3.00, upright 78° to 98° | reaction wheel 60 (100 while turning), turn 0.6 s or 30 gained, e-stop at 8° of lean (robot's own cut-off 15°), start within 1° for 1.5 s, by itself 2° for 1 s |

**Never, without a new written plan and the owner's approval:** flashing; unicycle keys 3 and 9 (EEPROM) and writes to `FFE2`; tuning frames
to the bike; anything sent over USB except the read-only dump; unicycle runs over 30 s (one approved attempt of 90 s for a 360° turn was not used:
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

## 4b. Open firmware: where it stands (on `main` since 2026-12-17, never on a robot)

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
- **Known gaps**: turns on a floor with much grip are still near their limits (0.7 s); hands with play let it balance on (Q32, accepted: stop it with Space or by saying "stop", never by grabbing); long drives on heavy carpet or with weak motors end in falls (first long drive: hard floor, full battery).
- **Bench program** (`firmware/bench/`, `build_target.py --bench`): two builds, without start, balance or button; "look" has no motor code, "push" gives one motor one confirmed push.
  Day plan: [BENCH-GUIDE](../firmware/BENCH-GUIDE.md).
- **Tests:** `host_tests.py` (25 programs, R1 to R8, 29 model tests), `test_target.py` (85 checks on an emulated chip), `rare_robots.py` (robots that once fell). At scale: `campaign.py`, `fault_campaign.py`,
  `soak.py`, `false_stops.py`, `soft_hands.py`, `heading_hold.py`; the automatic fit: `test_refit.py`; the way of a recording through the toolkit, the app's export and the importer: `test_export_chain.py`; on the emulated chip `test_rules.py`, `test_power.py`, `fuzz.py`, `test_bench_day.py`; for bench day 2 `test_sensor_delay.py`, `test_fill_and_build.py`. Run `build_target.py` before a push.
- **5 board values are open**: counts per turn, wheel radius, sensor height, drive direction seen, sensor delay. A robot build does not compile until all are in. Tests use invented ones (`firmware/tests/board/`), never for the robot.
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
- **Q46** Claude Code runs the three build commands, in a clean-room session beside the bench session; the owner only gives the written flash approval on the day. Each write still needs the yes.
- **Still to do in clean-room mode**: these answers into `firmware/QUESTIONS.md`. **Q37** was not part of it: 37.5 stays as built.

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
| S18 | decisions recorded ([S18-LOG](../firmware/S18-LOG.md)); **still to do, clean-room mode: PLAN-F1 tasks 1 to 4, the verification, then further tasks** | begun |
| **Then: bench day 2** | [BENCH-DAY-2](../firmware/BENCH-DAY-2.md), in bench mode: the last 5 values, GO or NO GO, then the first start of 2.0.0. **Each write to the chip needs the owner's yes on the day**: "never flash" holds until then | yes |
| then | the rest of B1 to B12, upright U2 to U9, signing key, update sender, one approval at a time | yes |

**Open for bench day 2, to be settled on the day, motors running:**
1. Is a spoken "stop" heard over the motors? Until that is shown, Space is the stop. *(F1: tried once in the 10 s run, step G2a; it counts only after three of three.)*
2. Does "Go!" come early enough to let go? *(F1: yes by simulation; half a second late costs wheel speed, not the stand. Not the loudspeaker is measured but the soft start's length in the recording, step G1a.)*

**Before bench day 2** ([its F1 review](../firmware/BENCH-DAY-2-REVIEW-F1.md), with the GO and NO GO list): **Q46, answered**: the build steps of the day write under `firmware/`, which the bench session may not;
Claude Code runs them in a clean-room session beside it. **The write tool does not cover 2.0.0 yet** (about 76 KB, pages 0 to 37, also on the way back) and lacks the day's two checksums: to be
prepared and tried on the simulated chip in a bench session before the day. The plan itself has its F1 changes: 16 pushes a set, delay between 2 and 10 ms, the reaction wheels' direction read again, "confirmed"
before anything else, wheel limits 60 and 40.

**The day is set only when every line of [the readiness list](../firmware/BENCH-DAY-2-READINESS.md) has its yes**: the owner's decisions (a new flash approval among them), [PLAN-F1](../firmware/PLAN-F1.md) tasks 1 to 4 in a clean-room session, the write tool in a bench session, [WORKPLAN](../design/WORKPLAN.md) group A in the app.

Before the first open firmware on the robot: [what the app needs](../firmware/APP-CHANGES.md) (at least its points 1 and 2).

Besides: **0.6.2 on the unicycle**, owner at the robot, firmware 1.0.0: one normal supervised run with the recording checked afterwards (and
`uni record` beside it), the automatic calibration, held directions; the test conductor lying down first, with a real voice and real motor noise; then the countdown start (is "stop" heard over the
motors, is the voice early enough to let go). **Bike**:
battery and charger check, then 0.6.2 on the bike.

**For the owner to decide**: whether the app may ever send the open firmware's update (`50`) and save (`30`) commands; a run limit over 30 s (a 360° turn and
test U9 need it). Until then both stay out of the app and the scripts.

The rest of the list: [improvements](IMPROVEMENTS.md). Details: [roadmap](roadmap.md). Background: [development log](development-log.md).

## 6. Start prompts

**First: S18, the rest (Opus 5.5 High, no robot)**

> (Start with plain `claude`, a new conversation, **not** `.\bench.ps1`; if the session says BENCH MODE, stop.) Read .claude/CLAUDE.md, docs/firmware-spec/CLEANROOM.md, docs/development/LEDGER.md (section 4d), docs/firmware/S18-LOG.md, PLAN-F1.md,
> REVIEW-F1.md, BENCH-DAY-2-REVIEW-F1.md, BENCH-DAY-2-READINESS.md, docs/firmware-spec/PROPOSALS-F1.md and firmware/QUESTIONS.md. Never reach for the private folder or vendor material; no forks, subagents or parallel workers; no robot, no flashing, no
> signing key, no release; never loosen a limit or safety rule. Log in S18-LOG.md, one commit per step (as ED, no co-author lines), push only with push.ps1. 1. Enter D1 to D4 and Q39 to Q46 into QUESTIONS.md as the ledger has them. 2. PLAN-F1 tasks 1 to 4,
> each with tests. 3. Full acceptance campaign over 20 seeds, emulated chip, fill_and_build.py dry run with test values; rebuild the bench programs if anything in them changed, and update every checksum; tick the done lines in
> BENCH-DAY-2-READINESS.md. 4. Further PLAN-F1 tasks that need no robot data, the let-down that follows the floor first (in simulation, off by default: Q41), one commit each. Finish: tests, CI and Privacy green, ledger updated.

**Then: bench day 2 (Opus 5.5 High, the owner at the robot)**

> (Start with `.\bench.ps1`: this day needs the private images and the write tool.) Read .claude/CLAUDE.md and follow it strictly (change nothing under `firmware/`; no forks, subagents or parallel
> workers; create no signing key). Read docs/development/LEDGER.md (section 5: the two open items of the day; Q36 is approved), PRIVATE/private/LEDGER.md, docs/firmware/S13-LOG.md, docs/firmware/BENCH-GUIDE.md (its rules), docs/firmware/BENCH-DAY-2.md, docs/firmware/BENCH-DAY-2-REVIEW-F1.md (its GO and NO GO list is the day's) and docs/firmware/BENCH-DAY-2-READINESS.md (if a line there is open, say so and do not begin).
> Lead me through BENCH-DAY-2 from A to H, one short instruction at a time, and wait for my answer each time. Ask for my explicit yes before every write to the chip, and read me the checksum first.
> The sensor delay comes from sensor_delay.py only, the build from fill_and_build.py only; never change a limit or a number to get a GO. Start 2.0.0 only if every point of part D is met, with spoken
> levelling and a countdown, everything recorded. If anything moves that should not: tell me to switch off, stop for the day. Log everything.
