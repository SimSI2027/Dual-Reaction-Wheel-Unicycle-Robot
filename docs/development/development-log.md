# Development log

What was done, in order, and what each step taught. Evidence: [findings](../research/findings.md) (bike) and
[unicycle findings](../devices/unicycle/findings.md). "U9" and similar in other documents are the
unicycle sessions below.

## The bike

| Date | Step | Result |
|---|---|---|
| 2026-12-10 | **Phase 1: listen only.** Vendor apps analysed, USB and Bluetooth observed | The bike streams telemetry over Bluetooth LE. USB is silent. The vendor's apps do not match this bike |
| 2026-12-11 | **Phase 2: three known command families**, from a fixed whitelist | All accepted by the Bluetooth module, none did anything |
| 2026-12-11 | **Phase 3: read-only firmware dump** through the ROM bootloader, analysed in Ghidra | The real command format: `f:<speed>s:<steer>`. Also: no command timeout, and one byte on USB freezes the firmware |
| 2026-12-11 | **Phase 4: first drive commands**, then a keyboard controller | All frames verified on its side, then on the floor |
| 2026-12-11 | **Balance Control 0.2.0**, the Windows app, first live test | Drives the bike. Four bugs found and fixed, one of them in a STOP button |
| 2026-12-11 | **Why it often would not balance** | A held bike winds up its wheel-speed loop in about 1 s, and only a restart clears it. Let go the moment the control loop starts ([start-up procedure](../devices/bike/startup-procedure.md)) |
| 2026-12-12 | **0.3.0**: start guide with a "Release now" cue, balance health, [safety audit](audit-2026-12.md) | 12 of 12 starts on the cue balanced (4 of 6 by hand before). Five faults found and fixed |

## The unicycle

All on 2026-12-12 and 2026-12-13.

| Session | Step | Result |
|---|---|---|
| U1 | Listen only, vendor source read | Status line decoded. The robot's firmware is **not** the published source |
| U2 | First frames: stop, released joystick, key 3 | Accepted, but the expected sign on the robot's screen never came |
| U3 | Classic Bluetooth, read-only copy of its own program | The U2 test could not have worked: key 3 does something else in this build. Key 8 (next page of gains) gives an answer the PC can read. **Commands proven to arrive** |
| U4 | The unicycle in the app, with a simulator and supervised verification | Built without the robot |
| U5 | First runs | Balances for 35 to 45 s. Stop from the PC works on the running robot |
| U6 | Analysis only | Why a longer run would not trim the balance point by itself |
| U7 | Forward and back, time limit | Both work on a hard floor. Back stalls on carpet. It jitters |
| U8 | One run recorded at 200 Hz | The jitter is a 14 Hz vibration, kept going by the front-to-back damping gain |
| U9 | Damping 50 to 40, RAM only | The shake did not come back. A second run fell because it was started while tipping |
| U10 | Start by the app, spins ended by the app, one gain per run | Five full 30 s runs started by the app. It now puts the best gains in by itself after each switch-on |

## Software only, after the first release

| Date | Step | Result |
|---|---|---|
| 2026-12-13 | **0.5.1**: the first four items of the [improvement review](IMPROVEMENTS.md), in the simulator | "Stopped" needs evidence, Space and Esc always stop, `uni drive` corrected, the release workflow proven with a dry run |
| 2026-12-13 | **0.5.2**: every other item of the review that needs no robot | An owed stop survives a crash, one program per robot, steadier tests. The virtual clock showed a real fault: two frames 36 ms apart instead of 50 |
| 2026-12-13 | **Unicycle program: second read-out, rebuilt and run on the PC** (private) | Two equal copies. The emulated program repeats recorded runs exactly, and showed that one lost byte makes the robot deaf to stop |
| 2026-12-13 | **0.6.0**: wheel display, shaped input, support for a reworked unicycle firmware (private, built and tested on the PC, not flashed) | The app reads what the firmware says about itself and assumes nothing. A review found a dial that showed the app's limit where the firmware stops first, and a settings page that was rejected because of a flag added later |
| 2026-12-14 | **Unicycle: backup written back as proof, then the reworked firmware 1.0.0** (private, owner at the robot, lying down only) | Every byte verified both times. Starts refused, damaged frames harmless, nothing moved. The flash exception is over |
| 2026-12-14 | **Unicycle: the reworked firmware balances**, first standing tests (owner at the robot) | 30 s with and without its new control parts; stop key, damaged frame, cut link (3.0 s) and its own speed stop work on the robot. Turns are cut short; it stands 0.5° off its stored zero |
| 2026-12-14 | **App 0.6.1** (turns measured from their start, no false start refusal, the zero calibrated by the app), then two 30 s runs (owner at the robot) | Both stood 30 s, reaction wheel peaks 17 and 31. The automatic calibration was refused by the robot (reaction wheels still drifting). The balance point was 2.8 to 3.1, not 3.5. Short turn bursts turned 1° to 5°: the firmware's own rule (30 absolute) cut them |
| 2026-12-14 | **S1 of the open-firmware series** (no robot): an independent review of 1.0.0 (private), the [unicycle test-data pack](../research/data-pack/README.md) and the [clean-room specification](../firmware-spec/README.md) of an open firmware | No critical finding in 1.0.0. Its turns are undone after the cut, a held start winds the reaction wheels to 95, and the zero it needs moves between runs. 30 runs and the plant model are public now, with scripts for every table and figure. The spec has acceptance tests that use them; S2 can start from a fresh clone |
| 2026-12-15 | **S2 to S4 of the open-firmware series** (no robot, on their own branch): safety core, then attitude filter, control law, hardware layer and update bootloader, tested on the PC and on an emulated chip | In simulation it balances, drives and turns by 360°; 953 of 1000 made-up robots stood. One test is not met (the drive wheel "at rest" after driving, Q22). Nothing ran on the robot; 14 board values are open ([status](../firmware/STATUS.md)) |
| 2026-12-16 | **S12 of the open-firmware series** (no robot): the owner's answers to Q31 to Q34, the heading hold on slippery floors, the recording pipeline | A hold that takes the place where its own correction ended as the new target adds up every error. An automatic fit has to be tried on a robot whose numbers are known: three faults showed only there ([S12-LOG](../firmware/S12-LOG.md)) |
| 2026-12-16 | **0.6.2** (no robot): the new name, the [test conductor](../guides/test-conductor.md), [recordings](../guides/recordings.md) with a sanitised export and a replay, experimental support for firmware 2.x | A speech engine that knows only command words hears them in ordinary talk: "lay it down" became "done", 98 % sure. The stray Space stop came from a script that pulled the app to the front. Old raw captures through the new export gave the published data again, row for row, and showed two faults no test had |
| 2026-12-17 | **Countdown start** (no robot), [experimental](../guides/countdown-start.md); a privacy scan before every push and again in CI | A count that begins by itself can begin while nobody is ready, so it now waits for a key. A start asked for while the line was busy would have been lost after "go" was said: the line is one of the gates now |
| 2026-12-17 | **One project folder** (no robot): the open firmware merged into `main`, private material moved out of the repository, two modes for Claude Code with a [guard](../firmware-spec/CLEANROOM.md) | A "deny" beats every "allow" from any settings file, so the second mode has to leave the file with the rules out, not override it. That file also brings the safety rules: they now go in another way |
| 2026-12-19 | **Bench day 2** (owner alone at the robot): the last values for the open firmware 2.0.0, then standing runs | **NO GO for 2.0.0**: the way of five turns and the sensor's delay were not measured, so it was neither built nor written. Firmware 1.0.0 went back and stood 3, 3, 10 and 30 s. A measurement in many small steps is the first thing a tired person drops: ask for it once, in one go |
| 2026-12-20 | **S21** (clean-room): how little must be measured before 2.0.0 may start | Wheel size and counts may be 30 % off and the sensor's height a factor of two, so nothing is measured by hand again; only the sensor's delay counts, and it now measures itself. Ask the simulation how exact a number must be **before** asking a person to measure it |
| 2026-12-20 | **S22** (clean-room, no robot): a tool that compares two firmwares on standing runs; the app's new pages for 0.7.0 ([log](S22-LOG.md)) | Look at the picture, not only at the test: "10.0° away" beside "+0.2°" was a reading kept one step too early, and no test had asked. A reading that arrived just before the link broke looks fresh; what ended the run decides what may be claimed about it. |
| 2026-12-20 | **Bench day 3** (owner alone at the robot): the sensor's delay, then the first start of the open firmware 2.0.0 | **NO GO for 2.0.0**: five sets of pushes gave no delay, so it was neither built nor written. Firmware 1.0.0 went back on and stood three times 30 s without a cable. That showed that the cable was not why it stands at 2.6°. A plan that asks a tired person to hold still for long fails; short holds with the plate pinched like an axle worked at once |
| 2026-12-20 | **F2** (clean-room, no robot): 2.0.0 onto the robot without measuring the delay by hand; starts out of one person's hands ([log](../firmware/F2-LOG.md)) | A number that cannot be measured can often be computed and bounded: the sensor's delay follows from its own settings, and the simulation says how wrong it may be. And test with what will really hold the robot: every held-start test used a clamp, and a hand is a spring. With hands that give way, the firmware took the hand's give for the body's answer and ran the wheels up against it; how still the robot was held before the start, which yesterday's limit judged, changed nothing |
| 2026-12-20 | **Bench day 4** (owner alone at the robot): 2.0.0 onto the robot and its first start ([log](../firmware/BD4-LOG.md)) | 2.0.0 written, read back the same and confirmed itself; **its sensor check said NOT CONFIRMED twice, so it never started**, and 1.0.0 went back. Firmware 1.0.0 fails the same check: a check made only with simulated white noise has to meet the real sensor before a day depends on it |
| 2026-12-20 | **Bench day 5** (owner alone at the robot): 2.0.0 written again, its first stands, then data collection ([log](../firmware/BD5-LOG.md), [findings](../firmware/BD5-FINDINGS.md)) | **2.0.0 stood 3, 10, 30, 60 and 120 s and stays**, but 11 of 18 starts ended within 5 s: a lean or a heading kick at the start runs one wheel into the firmware's ceiling of 70 while the motors are at half their command. A limit is a guess until the data shows what it stops; the stops of the day were mostly the limits, not the robot. Battery and warm motors may matter: every run below 24.2 V failed |
| 2026-12-20 | **F3** (clean-room, no robot): open firmware 2.0.1 from the recordings alone; one test pattern for bench day 6 ([log](../firmware/F3-LOG.md), [plan](../firmware/BENCH-DAY-6.md)) | 2.0.0 rocked because the model had no springy drive train: a model that reads a firmware's rocking 1.8 times too low cannot tune it, so fit the model to the firmware that failed before tuning the next. Limits come from what was measured (the wheels ran 113 with full push; the stops sat at 60). And build for the chip early: the PC's tests passed with a function the chip does not have, and replacing it moved a chaotic test, which showed a rule that took a jerk for a hand |
| 2026-12-21 | **S23** (clean-room, no robot): the model's two gaps, open firmware 2.0.2, the app plays the test pattern ([log](../firmware/S23-LOG.md)) | A model that is wrong in one number is wrong about the next firmware too: with the tyre in it, 2.0.1, which had beaten 1.0.0 on the old model, lost. Most of a turn's time was waiting, not turning. And check every number of a report against its output before it is written: four of them came from memory and were wrong |
| 2026-12-21 | **Bench day 6**: 2.0.2 written; the app played the test pattern three times out of three; the link-loss stop seen; which reaction wheel is where ([log](../firmware/BD6-LOG.md), [findings](../firmware/BD6-FINDINGS.md)) | A simulation can be right for the first ten seconds and wrong after the first move: compare step by step, not run by run. A cable on a robot that turns is part of the experiment. And one look at the robot settles what a drawing, a document and an order said differently |
| 2026-12-21 | **S25** (clean-room, no robot): the model fitted to bench day 6 until it does what 2.0.2 did; open firmware 2.0.3 built ([log](../firmware/S25-LOG.md), [bench day 7](../firmware/BENCH-DAY-7.md)) | Two sensors on one chip can disagree about upright by 2°, and only turning shows it. A fit that changes one number changes what the firmware should be: every number of the step-2 model was corrected once more while tuning. Some tests were loosened; say so in the log the moment it happens, with the reason, and keep the one that still fails standing. Run the nightly campaign on the build commit before calling a build final: on Linux it showed a full turn ending 2.4° off and a refit verdict decided by chance, and 2.0.3 was built again |
| 2026-12-21 | **Bench day 7**: 2.0.3 written and stays; the test pattern three times out of three, once without the USB cable ([log](../firmware/BD7-LOG.md), [findings](../firmware/BD7-FINDINGS.md)) | The cable for measuring was the largest disturbance: without it left turns took 6 s instead of 18 and the wheels stood at 7. One run with the instrument taken away tells more than three with it. And check that the other link carries what the plan wants to read from it: the heading was not in the Bluetooth status |
| 2026-12-21 | **F4** (clean-room, no robot): fast data over Bluetooth for runs without the cable, the twist fitted with cable and robot apart, open firmware 2.0.4 built ([log](../firmware/F4-LOG.md), [bench day 8](../firmware/BENCH-DAY-8.md)) | A failing test that names its cause is worth more than a fix: the long drives fail because the drive motor warms, and the change that mends them in simulation would have moved every cold robot to the other edge, so the law stayed as it was. A new version can be worth building for what it lets you measure, if it is shown tick for tick that it balances as the old one. Change the simulated robots and old checks find new errors: a rounding that lost a count a frame only showed on robots that creep. Scripts that simulate "the bench robot" must set it up the one common way, or they quietly simulate another robot |
| 2026-12-22 | **S26** (bench mode, unattended, no robot): Q62 decided by the CoS, two forward drives of 2 s planned for [bench day 8](../firmware/BENCH-DAY-8.md), README and roadmap corrected; the robot's new look not started | A front page goes stale faster than anything else: it still said the open firmware had never run on a robot after three bench days with it there. And an order that names its inputs and says "stop if one is missing" is worth following to the letter: the two reference pictures were not there, so the pictures were left alone instead of redrawn from a guess |

## What the work taught

- **An acknowledged write proves nothing.** The Bluetooth module confirms every frame, also those
  the controller ignores. A test needs an answer that comes from the controller itself.
- **Check that a test can pass.** Two sessions waited for a number on a screen that this firmware
  build clears within 5 ms.
- **Published source is not the program on the robot.** Reading the robot's own program settled
  what comparing documents could not.
- **Sample fast enough.** Five readings a second showed a calm robot while its owner felt it shake.
- **Prove which settings were in use.** The firmware's own formula, fed with the recorded angles, must
  reproduce the recorded motor command. With the wrong gain it misses by far. The
  board loses its tuning at every restart and shows that nowhere.
- **One change per run, and one run is not proof.** More than one "improvement" was gone in the next run.
- **Drop a model that predicts wrong.** A first simulation called a higher gain calmer; the robot
  rocked twice as much. The next model had to reproduce the recordings first.
- **The moment of letting go matters more than the gains.** On both robots most failed starts came from
  holding on too long or starting tilted, so the app guides the bike's start and gates the unicycle's.
- **"Stopped" is a claim like any other.** The app called a balancing robot stopped, because it looked at what it had sent
  instead of at what it knew.
- **Run the program instead of reading it.** Reading two programs side by side missed a difference that running both found within a minute.
- **Assume the link will drop.** Neither firmware has a command timeout. Every movement needs its own
  stop, and the power switch stays the only sure one.
