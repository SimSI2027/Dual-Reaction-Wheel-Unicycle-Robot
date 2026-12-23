# The final review before a public release

2026-12-19, review F1. What Fable checks, in one session at the end, before any release that carries the open firmware as "ran on the robot", or the app 0.7.0. It is a review, not a build: it reads, runs
tests and simulations, looks at pictures, and writes what it found. It changes nothing under `firmware/` and touches no robot.

**The rule of the review: every sentence the release says about the robot is either backed by a recording, or says "in simulation", or goes.**

## 1. Safety, first and separately

- [ ] The app's single write path: `SourceGuardTests`, `SafetyWiringTests` green; read the diff of `SafetyController`, `BleBikeLink`, `InputService` since 0.6.2 line by line. No new frame, key or way to arm that
      the owner did not approve in writing; each approval is quoted in `.claude/CLAUDE.md` with its date.
- [ ] The toolkit: `test_no_transmit.py`, `test_transmit.py`, `test_uni_transmit.py`, `test_bootloader.py` green; the whitelist files (`protocol/candidates.yaml`, `protocol/devices/unicycle.yaml`) differ from the last
      release only by approved lines.
- [ ] New pages and controls cannot send: the Robot page, the Firmware page, the timeline, the conductor (their source guards exist and are green).
- [ ] Stop: Space and Esc on every screen, also the new ones; leaving the Drive page still stops; the dead-man's times unchanged.
- [ ] Voice can still never arm or start. A spoken "stop" is still only an extra stop.
- [ ] The firmware's safety rules against 04-safety, rule by rule, on the released commit: no number differs; every rule changed since 2.0.0 has the owner's answer in QUESTIONS and a test.
- [ ] Every new stop or refusal (wrong-way start, moving body, narrower start check) was run through Monte Carlo for false stops, and the count is in its log.

## 2. The clean room held

- [ ] `git log -- firmware/`: every commit comes from a clean-room session (the session's log says so) or is the five board values of a bench day, entered as the plan says.
- [ ] `.claude/settings.json` and `cleanroom_guard.py` unchanged, or changed with the owner's approval; `test_cleanroom_guard.py` green.
- [ ] Nothing in `firmware/`, `docs/firmware-spec/` or `docs/firmware/` names or mirrors another program: read the proposals that became code (PLAN-F1 tasks 5, 8 to 13) for constants or structure that the public
      material does not explain. A number without a public reason is a finding.
- [ ] The privacy scan is green on the release commit, and was green on every push since this review (the Privacy job's history).
- [ ] No firmware bytes, vendor text, device addresses, user or PC names or absolute paths in the repository, the release notes, the pictures' metadata or the recordings of the data pack.

## 3. What is claimed against what was seen

- [ ] For each line of the bench day's GO list: the reading, in the recording or on the owner's paper. A GO without its evidence is reported as such.
- [ ] The first recordings of 2.0.0 against the simulation: wheel speeds at the start (middle and largest), lean, rocking front to back, creep, the longest step. Where the robot is outside what 2000 simulated robots
      did, the model is wrong somewhere: say where, before anything is tuned.
- [ ] Review F1's finding 12, from the recordings: the accelerometer's lean against wheel speed; the gyro's largest step.
- [ ] Every number in the README, the release notes and the changelog made again from its source (a script and a result file, or a recording). The sentence and the number agree to the last digit shown.
- [ ] "Tried on the robot" appears only for what a recording shows. Everything else says "in simulation" or "on an emulated chip".
- [ ] The open questions (Q37 to Q46 and later) are each answered, or listed as open in the release notes where they matter to a user.

## 4. Firmware quality

- [ ] Host tests, acceptance M and H, Monte Carlo on both drive models, the soak and the rare robots: green, on the release commit, run by this review and not taken from a log.
- [ ] The step time with the released build, in emulation and as the robot reported it: under 2.0 ms with the margin the specification asks.
- [ ] The update path once more on the emulated chip: trial, confirm, going back, the three starts, a watchdog reset, `begin` without a key, a damaged image.
- [ ] The build is reproducible: two builds of the release commit give the same checksum, and it is the one in the release notes.
- [ ] Targeted simulations for whatever changed since 2.0.0, as in REVIEW-F1: delay, start window on both axes, turns on both floors, weak motors. The tables of REVIEW-F1 are made again and compared.

## 5. The app

- [ ] Every screen against the seven points of ["finished"](../design/SCREENS.md#what-finished-means-for-a-screen). The screenshot run in light, dark and contrast at 100 and 200 %, every picture looked at.
- [ ] Keyboard only, through every screen. Narrator through the first screen, Drive, the countdown and the Firmware page.
- [ ] Colour: nothing coloured that is not an axis, a state or STOP. Each axis has the same colour in the picture, the cards, the charts, the renders and the documentation's figures.
- [ ] The picture: its directions are the robot's (confirmed on the bench day), or it still uses no direction words. Leans drawn larger say so. The sizes say "assumed" or are measured, and `dimensions.json` agrees.
- [ ] Words: the voice's table; one name for one thing; no praise for itself; every experimental switch says what was tried and where, and that agrees with the ledger on the release day.
- [ ] `.\scripts\build.ps1 -Test` green; the published exe starts, connects to the simulator, records and replays; its size and start time against 0.6.2.

## 6. Brand and pictures

- [ ] D1 to D4 answered by the owner; the app shows what was decided, not what was proposed.
- [ ] The icon and the mark are drawn by their scripts from numbers; the pictures in `model/renders/` are made again from the release commit's `dimensions.json`.
- [ ] Our own artwork only: nothing traced or copied from the vendor's manual, photographs or drawings. Fonts: Bahnschrift and Segoe are Windows' own and are not shipped; nothing else is used.
- [ ] `THIRD-PARTY-NOTICES.md` lists everything the exe carries.

## 7. The release itself

- [ ] Version numbers agree: the app, the toolkit, the firmware, the changelog, the tags.
- [ ] The changelog says what a user will notice, in the voice, with what is experimental marked.
- [ ] CI and Privacy green on the tag. The release is made by the owner's word only, with `scripts/push.ps1`.
- [ ] The ledgers say what was released, what stayed open and what the next session starts with.

## 0.7.0: the app's parts, a first pass (S29, 2026-12-22)

Done by the session that also changed the app, without a person and without a robot. **It is preparation: the review itself is still to be made on the release commit, by a session of its own.** Nothing was released.

| Point | Result |
|---|---|
| 1, single write path | `SourceGuardTests`, `SafetyWiringTests` green. `SafetyController`, `InputService` and their neighbours read line by line since 0.6.2; `BalanceControl.Ble` has not changed at all. No new frame: what is new on the line is command `60` in pairs and the released stick once a second, both approved, both only with the fast-data switch. Every end of a run still goes through one method |
| 1, toolkit and whitelists | the four test files green; `candidates.yaml` differs from 0.6.2 in two comments, `unicycle.yaml` not at all |
| 1, new pages cannot send; voice cannot arm or start | their guards are green |
| 1, stop keys on every screen, dead-man times | tests green, times unchanged. **By hand on the new screens: open** |
| 2, privacy, picture metadata | the scan is green on every push; 67 pictures looked through: six plots name the plotting program, nothing else |
| 3, "tried on the robot" | the README, the changelog's unreleased part and the five experimental switches agree with the ledger |
| 5, every screen | light, dark and contrast at 100 %, light and dark at 200 %, each picture looked at on a sheet. **One fault in four places, mended**: sentences cut off at 200 %, among them the release cue before "let it fall" and the step "Keep your hands away until both reaction wheels stand still". **Open**: contrast at 200 % |
| 5, keyboard | the screenshot run's own check of names and focus finds no problem. **By hand, and with Narrator: open.** Found and mended: Narrator could not work the Simulator page's switches |
| 5, colour, words | the tests hold them. By eye on the sheets: nothing out of place |
| 5, directions in the picture | the board is at the back (owner). **Bench day 8's first drive confirms it** |
| 5, sizes | `dimensions.json` says which are assumed; only the drive wheel and the sensor's height are measured |
| 5, the published exe | `scripts/build.ps1 -Test` green. 81.5 MB (0.6.2: 79.7). Its window is there after 1.2 to 1.4 s in demo mode, and it closes with exit code 0. The start time of 0.6.2 was not measured: it would have written to the owner's settings |
| 6, brand | D1 to D4 were answered on 2026-12-19; the renders are from today's `dimensions.json`; `THIRD-PARTY-NOTICES.md` has every package of the exe |
| 7, version numbers | still 0.6.2 everywhere, on purpose |

**Known, for the review to judge**: a run of the test pattern that ends early does not count towards its three, so there can be more than three starts; each needs its own arming.

**Left, and what each needs**

- **A person at the PC**: Narrator through the first screen, Drive, the countdown and the Firmware page; every screen by keyboard alone; the end beep heard from across a room; Windows switched between light and dark while the app runs; a real controller.
- **The robot** (bench day 8): the fast data on the real Bluetooth module, the wheel drawing on real data, the front, the countdown start, the stops of "Bench day".
- **The owner's word**: whether 0.7.0 comes before or after bench day 8, then the version numbers and the release itself.
- **A review session of its own**: sections 1 and 3 again on the release commit; sections 2 and 4 for the firmware, if the release says that it ran on the robot.

## What the review writes

One page, `docs/development/FINAL-REVIEW-<version>.md`: a verdict in one sentence, then findings ranked must / should / later, each with its evidence and the test that would have caught it. A must stops the release.
Nothing is fixed during the review except a wrong sentence in the documentation; everything else becomes a task.
