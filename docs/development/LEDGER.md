# Ledger: Dual-Reaction-Wheel Unicycle Robot

One page. **Overwrite it, do not append**: at the end of every session and after every major step.
Last update: 2026-12-17 (session S15): countdown start finished and merged, privacy scan on GitHub, no robot; firmware 1.0.0 is on the robot. The open firmware is on branch `cleanroom/fw2-framework`.

## 1. Current state

**Version 0.6.2** (published: [releases](https://github.com/SimSI2027/Dual-Reaction-Wheel-Unicycle-Robot/releases)): the project's new name; every session is
recorded, can be exported without anything personal in it and played again ([recordings](../guides/recordings.md)); the automatic calibration without a
target; held directions repeated every 0.4 s; two experimental settings, off by default: the voice-led [test conductor](../guides/test-conductor.md) and support for
the open firmware 2.x. 0.6.2 made three runs on the unicycle (2026-12-16): 0.7 s, then twice 30 s. 0.6.1 ran two 30 s runs on the unicycle; 0.3.0 was the last on the bike.

**Layout:** `app/` (C#), `toolkit/` (Python), `protocol/`, `docs/` ([index](../README.md)). Everything local is in `.local/`: build output (the app is
`.local/publish/BalanceControl.exe`), captures, reports, vendor files, tools, private notes.

**On `main`, not released:** the [countdown start](../guides/countdown-start.md) for the unicycle, a third experimental setting, off by default: Enter or a click begins it,
the voice says which way to lean and counts three, two, one, go; the balance window is unchanged ([decisions](decisions.md) 46). Simulator only so far.

**Tests:** 816 C#, 531 Python (3.11, 3.12 and 3.14). The Python tests run on a virtual clock by default; `real_time` marks the few that need the real one.
CI also measures the coverage of the safety core (90 % of its lines).

**GitHub:** `main` and the `v*` tags are protected (no force push, no deletion), Dependabot opens pull requests, nothing merges by itself.
**Pushing:** `.\push.ps1 [branch or tag]` only. It scans every new commit (added lines, file names, messages, authors) with `.githooks/privacy_scan.py`, and the same scan runs
as git's pre-push hook; any hit blocks the push. In a fresh clone the hook is off until `push.ps1` ran once, or `git config core.hooksPath .githooks`.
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
Open: that test again with the body free to rock (needs a new flash approval), the drive encoder's sign confirmed by one roll, sensor height, wheel radius, counts per turn.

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
- **[Test-data pack](../research/data-pack/README.md)**: 30 runs at 200 Hz (stock and 1.0.0), state frames, the plant model, scripts for every table and
  figure. Sanitised: no addresses, ports, names, paths or clock times.
- **[Clean-room specification](../firmware-spec/README.md)**: hardware map, protocol (version 2.0.0, compatible with 1.x), control (turns as bursts,
  360°, soft start, balance-point estimate, C1 that waits for calm, zeros by value), 20 safety rules with acceptance tests (host, replay, model, bench,
  upright), timing, its own EEPROM layout, a Bluetooth update bootloader with rollback.

## 4b. Open firmware: S2 done on branch `cleanroom/fw2-framework` (not merged; no robot)

- On that branch: a review of the specification (three errors fixed there), 17 questions in `firmware/QUESTIONS.md` built to the
  conservative reading (the owner decides Q3, Q5, Q10, Q13, Q14), the architecture, the safety core with host tests (replay R1 passes
  on all 30 runs) and a work plan of 18 tasks. Its own ledger has the details.
- **Terminology** (review): a *reaction-wheel unicycle robot*; the two wheels are **reaction wheels**, not flywheels.
- **Schematic pin facts, approved by the owner (2026-12-14), on `main`:** 6 of the 24 open board values (sensor SCL PB10, SDA PB11,
  address 0x68; button pressed = low; drive enable high = on; reaction wheel A's encoder on TIM4).
- **EEPROM, approved by the owner (2026-12-14):** there is an external 24-series EEPROM, SCL PB4, SDA PD2, its own bit-banged bus,
  device 0xA0, two address bytes (found in the program on the robot). 4 more board values closed, **14 left**
  ([09-open-points.md](../firmware-spec/09-open-points.md)). Whether a chip answers on this robot has not been seen (O2). SF-16 is unchanged.
- **Owner's decisions in the specification**, each marked in place: Q3 after a watchdog reset no start until a full power-off; Q5 a
  failed crystal blocks the start, a missing EEPROM does not (built-in settings, warning); Q10 three trial starts, one if the watchdog
  fired; Q13 0.2 s between bytes, 1.5 s a frame; Q14 new status page 5 (command `60`).
- The branch has **none** of these spec changes and its code still follows the old readings (Q3, Q5, Q10, Q13; page 5 is new).

## 5. Next, in this order

**The open-firmware series** (owner's plan, 2026-12-14):

| Session | Work | Robot |
|---|---|---|
| S1 | review of 1.0.0, data pack, specification | done |
| S2 | framework, safety core, review, work plan (section 4b) | done, on its branch |
| **S2b** | **the tasks of the work plan (`docs/firmware/WORKPLAN.md` on the branch), in its order, in a fresh clone under [CLEANROOM.md](../firmware-spec/CLEANROOM.md)** | none |
| S3 | verification: every H, R and M test; an independent review of the code against the specification; clean-room and privacy scan; answer the questions by reviewed changes to the specification | none |
| S4 | the open points (the owner measures some), then bench tests B1 to B12 and upright tests U1 to U9, one approval at a time. **Needs a new flash approval**: the write tool is locked and "never flash" holds until the owner says otherwise | yes |

Besides: **0.6.2 on the unicycle**, owner at the robot, firmware 1.0.0: one normal supervised run with the recording checked afterwards (and
`uni record` beside it), the automatic calibration, held directions; the test conductor lying down first, with a real voice and real motor noise; then the countdown start (is "stop" heard over the
motors, is the voice early enough to let go). **Bike**:
battery and charger check, then 0.6.2 on the bike.

**For the owner to decide**: whether the app may ever send the open firmware's update (`50`) and save (`30`) commands; a run limit over 30 s (a 360° turn and
test U9 need it). Until then both stay out of the app and the scripts.

The rest of the list: [improvements](IMPROVEMENTS.md). Details: [roadmap](roadmap.md). Background: [development log](development-log.md).

## 6. Start prompt for the next session (S2b, one task of the work plan)

> In a new, empty folder, clone the public repository and check out `cleanroom/fw2-framework`. Work only there. First merge
> `origin/main` into it (on a conflict keep both changes: the branch's S2 fixes and main's owner decisions). Read .claude/CLAUDE.md,
> docs/development/LEDGER.md, docs/firmware-spec/CLEANROOM.md, docs/firmware/ARCHITECTURE.md (section 12) and
> docs/firmware/WORKPLAN.md, and follow CLEANROOM.md throughout: never read `.local/`, vendor material or the private firmware, no
> forks, subagents or parallel workers, no robot (never connect, send or flash). Then bring the board configuration (14 values still
> open) and the code of the safety core and bootloader up to the decisions marked Q3, Q5, Q10, Q13 and Q14 in the specification,
> tests first, note the answers in firmware/QUESTIONS.md, and do nothing else: `python firmware/scripts/host_tests.py` must end with
> ALL PASSED, `python firmware/scripts/privacy_scan.py` must find nothing. Git as ED, no co-author line; push only when I ask.
