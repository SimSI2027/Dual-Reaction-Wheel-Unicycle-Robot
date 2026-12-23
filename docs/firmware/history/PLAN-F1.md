# Plan F1: clean-room firmware tasks

2026-12-19, review F1. Ranked tasks for **Opus 5.5 High in clean-room sessions**, from the [review of 2.0.0](REVIEW-F1.md), the [proposals from the robot's recorded runs](../../firmware-spec/PROPOSALS-F1.md) and the
[bench day 2 review](BENCH-DAY-2-REVIEW-F1.md). Each task names what is asked, where it comes from, the test that proves it, and what the owner must have answered first.

**The headline: nothing in the firmware has to change before the first stand. Four small tasks make the day safer; the first real gain after standing is a let-down of the wheels that follows the floor.**

## Rules

1. Clean-room mode, a new conversation for each session, along [CLEANROOM](../../firmware-spec/CLEANROOM.md). Nothing private is read; the guard blocks it, and a block is never worked round.
2. **Everything here is behaviour**, justified by the specification, the simulation or the project's own published recordings. No task asks for a constant, a name or a structure from any other program. If a task cannot
   be done from the public material, it stops and says what is missing.
3. A change of a specification rule (SF, CT, the bootloader's pages) is the owner's: the task waits for the answer named in its row. A change of a test or a script that only makes it stricter does not wait.
4. Every task ends with: host tests, acceptance (M and H), Monte Carlo on both drive models where the control law changed, the step time (it must stay under 2.0 ms with the margin of S17), and the logs of what was tried
   without gain.
5. No robot, no flashing. What a task claims for the robot is claimed "in simulation" until a bench day has shown it.

Classes as in the review: **must** = before the first start of 2.0.0 on the robot; **should** = before driving, turning or longer runs; **later** = when recordings of 2.0.0 exist.

## 1. Before bench day 2

None changes the firmware's control law. The day can go ahead without task 5.

| # | Class | Task | From | Proof | Waits for |
|---|---|---|---|---|---|
| 1 | must | **`sensor_delay.py` does not believe a delay under 2 ms**: it answers NO RESULT, with the reason (the sensor's own filter is later than that). It prints for each wheel which way it counted and which way the body was kicked, and says after how many pushes a result is already safe | review 5; bench review 5 | `test_sensor_delay.py`: a made-up recording that reads 1 ms gives NO RESULT; one of 4 ms GOOD; the direction lines for both signs | nothing |
| 2 | must | **`fill_and_build.py` takes the reaction wheels' directions as read on the day** and refuses if they differ from the board file. It prints three lines about the trial: the first reset is counted, no other port may be open, wait for "confirmed" | bench review 3, 4 | its own test: a direction the other way round is refused with a sentence that says which wheel; the three lines are in the output | nothing |
| 3 | must | **M3 with the body held off balance and let go late**: held 0°, 0.3°, 0.5°, 1.0° and 1.5° off sideways, let go 0.3, 0.5 and 0.7 s after the start; and a free start 1.25° off front to back. The test states what is true today; it fails only where the owner's answer sets a limit | review 2, 3; proposals 1, 2, 4 | the rows are in the acceptance report with the middle, the 19-of-20 and the largest wheel speed, both drive models | Q40 for the limits (until then: reported, not judged) |
| 4 | must | **The bootloader's counting, tested as it is**: every reset of any kind counts as a start of a trial; the fourth start goes to update mode; one watchdog reset does the same. New rows in H7 so that this cannot change unseen | review 1 | H7; `review-f1/trial.c` gives the answers to compare with | nothing |
| 5 | should | **A start whose wheels or body answer the wrong way ends early, with a reason of its own.** Asked: with a reaction wheel's motor, a reaction wheel's encoder or the drive reversed, the start ends before any wheel passes 30, and says why. A robot wired as measured is never stopped by this in 2000 starts | bench review 4: today such a start reaches 94 within 0.3 s | `review-f1/wrong_way.py`'s three cases as acceptance rows; Monte Carlo: no more false stops than today | the owner agrees to the new rule and its reason code |

## 2. Before driving, turning or longer runs

| # | Class | Task | From | Proof | Waits for |
|---|---|---|---|---|---|
| 6 | should | **In update mode, `begin` is refused while no key is built in.** No update can succeed without a key, so the command can only destroy the one program there is | review 6 | H7: key all zeros, `begin` refused, the slot unchanged | nothing (it only refuses more) |
| 7 | should | **A trial with no confirmed slot behind it is not ended by the count of its starts.** The checksum and the watchdog still end it | review 1 | H7: three resets, then a fourth: the program starts; a watchdog reset still goes to update mode | Q42 |
| 8 | should | **A body that is still being moved is not started** (reason 21). Proposed: less than 0.4° of change in either angle over the last 0.5 s and less than 3 °/s over the last 0.1 s | proposal 3 | H1: refused at 0.5° in 0.5 s, started at 0.3°; the three published starts replayed: 00 refused, 01 and 02 started; `soft_hands.py`: no more refusals than today | Q43 |
| 9 | should | **The start check sideways is 2.0°, front to back stays 3.0°** | review 8 | H1 at the new threshold; `start_window.py`: no start the firmware takes is ended by SF-1 or SF-3 | Q39 |
| 10 | should | **Held and let go late costs the wheels less.** Asked: held within 1.5° sideways for up to 0.5 s, then let go: no wheel passes 60 in 19 of 20 starts, or the start is ended as held before a wheel passes 40; held within 0.3°: no wheel above 30. Two things were tried without gain (a tighter bound, a smaller first push): do not repeat them | proposals 1, 2 | task 3's rows, now with limits | Q40 |
| 11 | should | **The start does not throw the body front to back**: a free start up to 1.25° off: the rate stays under 25 °/s in the first half second in 19 of 20 starts | proposal 4 | task 3's last row, with the limit | nothing (CT-13's ramp stays the rule; this is how it meets the belt's slack) |
| 12 | should | **The wheels' let-down follows the floor**: as fast as the floor holds, up to 30 units a second, back to the built-in 10 at the first slip. In simulation a full turn then takes 56 to 69 s instead of 116 to 117, with the wheels at 48 to 51 instead of 57 | review 4 | `review-f1/turns.py` variants `adapt2`, `adapt3`; M9, M20 and `heading_hold.py` unchanged; 3 of 240 such turns ended more than 2° off: find out why first | Q41, and test U6 on the robot (what the floor is) |
| 13 | should | **The firmware says more about itself**, for the app's Firmware page: which slot runs and what is in the other; the checksum of the running program; on trial, with the starts left; the longest control step since switch-on; the length of the last soft start | [screen spec](../../design/SCREENS.md#firmware); bench review 10 | `test_target.py`: each value in its report; the protocol page says where | the owner agrees to the new report (it adds nothing that can be sent to the robot) |
| 14 | should | **What the robot showed on itself, 2.0.0 shows on itself**: a list, in an order in which no step needs more than the one before, of the safety behaviours to be seen once on the robot (stop key, damaged stop, silent link, refusals lying down, on USB power, when jolted, the held start) | proposal 7 | the list is in the bench plan; each line has the frame and the reading that proves it | nothing |
| 15 | should | **A recording tells what the start did**: the state frame says "in its soft start" while it lasts; a held start's reason differs from every other stop | proposal 8 (most of it is there) | `test_target.py`: the frame during the start; a held start's reason | nothing |

## 3. When recordings of 2.0.0 exist

| # | Class | Task | From | Proof | Waits for |
|---|---|---|---|---|---|
| 16 | later | **Two looks at the first recordings**: does the lean by the accelerometer alone grow with wheel speed (vibration); how large is the largest step of the gyro between two samples (it should stay under 75 °/s, half of SF-8's 150) | review 12 | a script over the first USB recording, with both figures | a recording of 2.0.0 standing |
| 17 | later | **The robot stays where it was put**: within 300 counts in 30 s in 19 of 20 runs, without the rocking that keeps today's robot in place | proposal 5 | `soak.py` with the wheel's range; M1 gets the row | Q44 |
| 18 | later | **Rocking that grows is noticed**: front to back, 2 to 7 Hz, the last 10 s of 120 s no more than twice the first, under 6 °/s in 19 of 20. One simulated robot of 40 rocks at 22 °/s from start to end: find which property does it | proposal 6 | `soak.py` with both figures; that robot as a row of `rare_robots.py` | nothing |
| 19 | later | **A weak battery is corrected for in the drive** (smoothed and bounded: the reading sags under load) | review 9: 27 falls fewer in 2000 on the older drive model | Monte Carlo with the drive at 0.88 and 22.2 V | a recording that shows how the reading behaves under load |
| 20 | later | **A setting that follows a long measured delay** (from 15 ms on; up to 10 ms the built-in one is best) | review 10 | `monte_carlo.py --delay 3` with the later setting | only if a robot ever measures more than 10 ms |
| 21 | later | **SF-2 counts up and down**, as SF-3's third clause does, so that a battery that sags and recovers is still stopped | review 11 | H1 with a reading that dips every second | the owner agrees (SF-2's text changes) |

## Not to do

- **Do not tune the turn's burst** (Q37): keep 37.5. The margin of 0.7 s comes from the let-down (task 12), not from the burst.
- **Do not narrow the soft start's bound or shrink its first push**: both were tried in this review; the first makes free starts worse, the second changes nothing.
- **Do not raise a limit to pass a row.** A row that fails says what is true; the owner decides whether the rule or the firmware changes.

## Questions that gate tasks

**Done in S18** (2026-12-19, [S18-LOG](S18-LOG.md)): tasks 1, 2, 3, 4, 6, 8, 9 (one part of its test not met, see the log), 14, 15, and 12 (built and proven, in no build for the robot until U6 and the owner's yes). Looked into without a
change: 10, 11 and 18 (11 and 18 hang on the sensor's delay, so on bench day 2; `rocking.py` measures both). Skipped, the owner's agreement is missing: 5, 13, 21.

**Answered on 2026-12-19 (CoS decision), reasons in [S18-LOG](S18-LOG.md).** Where an answer differs from what a task above proposes, the answer counts.

| Question | Gates | CoS decision |
|---|---|---|
| Q39 | 9 | yes: 2.0° sideways, 3.0° front to back |
| Q40 | 3 (limits), 10 | "no flywheel above 40" stays; the new rows are reported, not judged, until the soft start does better |
| Q41 | 12 | open until U6; may be built and proven in simulation, off by default |
| Q42 | 7 | no: three starts end a trial, as Q10 says. Task 7 falls away |
| Q43 | 8 | yes: 0.4° in 0.5 s and 3 °/s |
| Q44 | 17 | open until 2.0.0 has been recorded standing |
| Q46 | the day itself | Claude Code runs the build commands, in the bench session that leads the day; they write nothing under `firmware/` (S18) |
| 5, 13, 21 | the new rules and the new report | **wait until after bench day 2** (CoS decision, 2026-12-19): nothing untried is added to the firmware before the day |

All are in the [ledger](../../development/LEDGER.md).
