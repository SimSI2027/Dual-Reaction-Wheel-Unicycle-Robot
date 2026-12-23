# Proposals F1: what the robot's own runs ask of the open firmware

2026-12-19. For the next clean-room session. **Proposals, not requirements**: each becomes one only when the owner agrees and it is written into the numbered files of this specification.

Every proposal says what the robot must **do**. None says how. Each rests on three things only, all public:

- **the recording** of 2026-12-16 in the data pack ([`incoming/2026-12-16-a`](../research/data-pack/incoming/2026-12-16-a/README.txt)): three standing runs of the robot as it is today, 200 steps a second;
- **the simulation** of firmware 2.0.0 ([`firmware/tests/model/`](../../firmware/tests/model/README.md)), measured the same way;
- this specification.

The numbers can be made again: [`robot_runs.py`](../firmware/history/review-f1/robot_runs.py) reads the recording, [`as_the_robot.py`](../firmware/history/review-f1/as_the_robot.py) runs the simulation
(results beside them, [how](../firmware/history/review-f1/README.md)). "Middle" is the median, "19 of 20" the 95th percentile.

## What the recording shows

Three runs, the same firmware and settings. The first lasted 0.7 s, the other two stood 30 s.

| | Run 00 (0.7 s) | Run 01 (30 s) | Run 02 (30 s, four taps) |
|---|---|---|---|
| Off the balance point sideways at the start | **1.2 to 1.4°** | 0.3° | 0.1° |
| Off front to back | **1.25°** | 0.1° | 0.4° |
| Sideways lean moved in the last 0.5 s before the start | **0.66°** | 0.07° | 0.07° |
| Sideways rate in the start's own step | **6.3 °/s** | 0.5 °/s | 0.6 °/s |
| Was the body free? | **no: held until about 0.5 s** | yes | yes |
| Reaction wheels 0.5 s after the start | **54 and -48** | -1 and 4 | 0 and 0 |
| Front-to-back rate, largest in the first 0.5 s | **46 °/s** | 1 °/s | 26 °/s |
| Fastest reaction wheel of the run | 65 after 0.66 s, stopped by the app at its limit of 60 | 21 | 31 |

**Why run 00 ended.** The start came while the robot was still being levelled, and the hands stayed on for half a second more. The check for that: feed the data pack's sideways model with the recorded wheel
speeds and compare with the recorded lean. In run 02 the two agree within 0.1° over every 0.15 s: a free body. In run 00, between 0.2 and 0.5 s, the wheels' push should have moved the body 1.0 to 3.7° further in
each 0.15 s than it moved, whichever of the day's three balance points is taken: something held it. The wheels ran up against the hands; when the hands opened, the body was thrown through its balance point.
The run's own note said "probably still held; the recording alone does not prove it". With the model beside it, it does.

**What the two good runs look like**, after their first 2 s, and 2.0.0 in simulation (40 robots, 30 s):

| | Recorded, run 01 / run 02 | 2.0.0 simulated, middle / 19 of 20 | |
|---|---|---|---|
| Sideways sway (standard deviation) | 0.14° / 0.20° | 0.09° / 0.17° | as good |
| Front-to-back sway | 0.46° / 0.52° | 0.20° / 0.30° | better |
| Front-to-back rocking, 2 to 7 Hz | 9.7 / 6.4 °/s | 1.5 / 4.3 °/s | better |
| Fastest reaction wheel | 21 / 31 | 9 / 16 | better |
| Reaction wheels apart, on average | 8.2 / 1.7 | 0.0 / 1.0 | better |
| Heading wandered by | 3.0° / (taps) | 0.4° / 1.0° | better |
| **The wheel stayed within** | **97 counts** / (taps) | **360 / 520 counts** | **looser** (proposal 5) |

In run 01 the rocking **grew through the run**: 5.6, 6.2, 7.0, 9.7, 13.9, 15.2 °/s in its six stretches of 5 s. In run 02 each tap ended it and it began again.

## Proposals

Ranked. "Now" is what 2.0.0 does in simulation today.

### 1. A start that is held and let go late must not cost the wheels

**Asked:** the body is held within 1.5° of its balance point sideways for up to 0.5 s after the start and then let go. The robot goes on to balance, and **in 19 of 20 such starts no reaction wheel passes 60**; or
the firmware ends the start as held before a wheel passes 40.

**Why:** this is run 00. It is also what hands do: nobody opens them in the same 5 ms as the start.

**Now:** held 1.4° off, let go after 0.5 s (300 robots): all 299 that start stand. Fastest wheel 49 in the middle, 64 in 19 of 20, 72 at most; **35 of 299 reach 60**. So the firmware would have stood run 00, and the app, whose
limit is 60, would still have ended one start in eight of this kind.

**Test:** M3 with the body held 0.5°, 1.0° and 1.5° off, let go 0.3, 0.5 and 0.7 s late (question Q40 of [REVIEW-F1](../firmware/history/REVIEW-F1.md) is the same matter).

### 2. Held at the balance point, waiting costs little

**Asked:** held still within 0.3° of the balance point for up to 0.5 s and then let go: **no reaction wheel above 30** in 19 of 20 starts.

**Why:** the recorded good starts never passed 21 and 31 in the whole run, and 0.5 s after the start their wheels stood at 0 to 4. A start that was done right should not be the wheels' largest moment.

**Now:** held at the balance point for 0.5 s: 31 in the middle, 37 in 19 of 20, 42 at most; held 0.3° off: 34, 43, 51. Two thirds of these starts pass 30. Let go with the start, the same robots stay at 9 and 19. While the
body does not answer, the soft start goes on to its bound and waits there, and that speed is in the wheels when the hands open.

**Tried, without gain:** a tighter bound (late starts 5 to 6 better, free starts 1.5° off much worse); a smaller first push (no change at all).

**Test:** the same as proposal 1, with the offsets 0° and 0.3°.

### 3. A body that is still being moved is not started

**Asked:** a start is refused, with reason 21, while the body is being moved by hand. A robot held as still as in the two good runs is never refused for it.

**Why:** run 00 was started while the lean moved 0.66° in half a second and 6.3 °/s in the start's own step. The good runs moved 0.07° and 0.5 °/s. SF-13 allows 1.5° in half a second, so it would have let run 00 through.

**Proposed numbers** (owner's decision, question below): less than **0.4°** of change in either angle over the last 0.5 s, and less than **3 °/s** averaged over the last 0.1 s. Run 00 is over both; the good
runs are five times under both.

**Test:** H1: refused at 0.5° in 0.5 s, started at 0.3°. The three recorded starts replayed: 00 refused, 01 and 02 started. `soft_hands.py`: no more starts refused than today with hands that tremble as recorded.

### 4. The start does not throw the body front to back

**Asked:** a free start up to 1.25° off front to back: the front-to-back rate stays **under 25 °/s** in the first half second, in 19 of 20 starts.

**Why:** run 00's first drive command threw the body 2.7° in an eighth of a second, 46 °/s. Run 02, 0.4° off, got 26 °/s; run 01, 0.1° off, 1 °/s. The jolt shakes the sideways axis in its most delicate moment.

**Now:** 1.25° off (100 robots): 20 °/s in the middle, **54 in 19 of 20, 66 at most** (averaged over 20 ms, so if anything milder than the recorded single readings). The middle is better than the recording; the tail is not. CT-13
ramps the commands over 0.25 s; that is not enough when the first thing the drive meets is the belt's slack.

**Test:** M3, new row: free start 1.25° off front to back, both drive models: the rate's peak, and the fastest wheel.

### 5. The robot stays where it was put

**Asked:** standing 30 s without keys, the wheel stays **within 300 counts** of where it started in 19 of 20 runs (CT-10 allows 2000, and keeps that as its limit).

**Why:** in run 01 it stayed within 97 counts, about a centimetre. 2.0.0 in simulation moves 360 in the middle and 520 in 19 of 20, about three to five centimetres, slowly. Nothing is unsafe in that. But a robot that creeps across
the mat looks worse than the one it replaces, and on a small table it matters.

**To know first:** today's robot keeps its place by rocking round it, which nobody wants back. The proposal is the place, not the rocking. If it cannot be had without rocking, the owner decides which he prefers.

**Test:** `soak.py` tells the range of the wheel's position; M1 gets the row.

### 6. Rocking that grows is noticed

**Asked:** the front-to-back rocking between 2 and 7 Hz in the last 10 s of a 120 s run is **no more than twice** that of the first 10 s, and under **6 °/s** in 19 of 20 robots.

**Why:** in run 01 it nearly tripled in 30 s. A rocking that grows ends in a stop or a fall if the run is long enough, and no 30 s test sees it.

**Now:** 120 s, 40 robots: 1.4 °/s at the start and at the end in the middle; the ratio 1.2 in the middle, 1.9 in 19 of 20. **One robot of 40 rocks at 22 °/s from the first second to the last** and still stands; it is worth finding out which
property of it does that (its numbers are in the results).

**Test:** `soak.py` with the two figures; the one robot as a row of `rare_robots.py`.

### 7. What the robot showed on itself, 2.0.0 shows on itself

**Asked:** before 2.0.0 stays on the robot, each of these has been seen once **on the robot**, lying down or in a supervised run, and logged: the stop key ends a run within 0.1 s of the frame; a damaged stop does nothing and the next stop is
taken; a silent link stops it 3.0 s after the last frame; a start is refused lying down, on USB power alone and when jolted; a held start is ended by SF-14.

**Why:** the firmware on the robot today has shown all of these on the robot ([findings](../devices/unicycle/findings.md)). 2.0.0 has shown them on an emulated chip. The rules are the same; the proof is not.

**Test:** the readiness list of bench day 2 names them, in an order in which none needs more than the one before.

### 8. A recording tells what the start did

**Asked** (most of it is there: keep it, and test it)**:** the state frame says, while it lasts, that the robot is in its soft start, and the reason for the end of a start says "held" apart from every other stop (reason 11 does). The per-step stream keeps lean, rates, wheel speeds and all three
commands at 200 a second.

**Why:** run 00 could be explained two days later only because every step was there. With 2.0.0 the question "were the hands still on?" should be answered by the frame, not by a model.

**Test:** `test_target.py`: the frame during Starting; a held start's reason.

## Questions for the owner

| # | Question | Proposed |
|---|---|---|
| Q43 | Proposal 3: how still must the robot be for a start? Today 1.5° in 0.5 s | 0.4° in 0.5 s and 3 °/s. The good runs had 0.07° and 0.5 °/s |
| Q44 | Proposal 5: is creeping three to five centimetres in 30 s acceptable, or shall the firmware hold its place as closely as today's does? | Hold it within 300 counts if that costs no rocking; else accept the creep |
| Q45 | The app ends a run when a wheel reads 60. SF-3 allows 60 for 1 s. With 2.0.0 the app's limit would end one late start in eight that would have stood (proposal 1) | Keep the app's limit for the first start; decide after the first recordings |

## Not proposed

- Nothing here asks for a behaviour because the firmware on the robot has it. Each one is asked for because a run shows it matters.
- No gain, limit or structure of any other program is given or meant. Where a number is proposed, it comes from the recording's own figures or from the simulation.
