# Flight 14 as F30 planned it: silk and long runs (open firmware 3.9.0, set 10)

> **Not flown.** The owner's order F32 (2027-01-01): "3.9.0 is not flown alone: build the next firmware on it, and a NEW flight 14." The plan that is flown is
> [flight 14, the map and the ring](../FLIGHT-14.md), with firmware 3.9.1. This page stays as F30 wrote it; its three runs are still in the app's list.

The plan of the flight day that writes 3.9.0 and flies it. Built in F30 ([log](F30-LOG.md)); what was flown before: [flight 13](FLIGHT-13-LOG.md).
One typed sentence approves the day: the write and every run here. **Space stops it at any time.** Every run begins at the rear centre (65 cm from either
side wall, half a metre in front of the wall behind), set down straight; the app says so before each run. Nothing is asked of the owner before the flight but
to stand the robot up.

**The owner's order** (F30): "FLIGHT 14, ONE START, AS LONG AS THE BATTERY LASTS. My words: 'any test that does not gain data is forbidden', 'i absolutely do
not like the short tests'. Two or three runs of 12 minutes. Every block states its question, what is measured and how many repeats make the answer sure;
standing between blocks gathers data too. The endless eight with growing lean is the heart. The limit tests where it falls on purpose are a day of their own.
Predictions first."

**Three starts, then one start for each run C flown again.** Each run is one hand release and about ten minutes (570 s in the app's rehearsal, with eights of
one lap; an eight that flies ten laps adds a minute and a half, and the run's limit is 720 s). No block is a limit run, a push or a lab: nothing falls on purpose.

## 1. Predictions first

Everything in this section is **SIMULATED**: the firmware's own C code, the three runs flown **whole, one after the other**, 32 robots (two floors), each
set down up to 4° askew, with a gyro that warms and a scale up to 0.3 % off (`LIVE_BATTERY=1 python algorithm/live/whole.py 16 --world play11,play10
--sets 10 --runs 3 --day 14`; the blocks are [flight14.py](../../../algorithm/live/flight14.py), the same lists as the app's). F29 simulated every block from a
fresh start and missed the fence; here run B begins with run A's warmth and doubt behind it.

| | Run A, the eight first | Run B, silk | Run C, the ride |
|---|---|---|---|
| The fence spoke (of them falsely: more than 25 cm inside the true landing, and 0.6 s of its speed more) | 88 times in 32 runs (25) | 36 (13) | 50 (33) |
| Robots outside the true landing | none (nearest: 4 cm inside) | none (9 cm) | none (5 cm) |
| Falls and stops by the robot | 2 | none | 4 |
| The endless eight: laps a figure (none / one / two / three or more) | 128 figures: 53 / 39 / 33 / 3 | 64: 29 / 23 / 10 / 2 | 128: 54 / 42 / 29 / 3 |
| Pushes out of the calm in 800 s of calm | 6.3 | 8.6 | 2.6 |
| ... in the drives to a mark, set 10 / set 9 | 1.7 / 24 | 1.2 / 23 | 0.4 / none flown |
| Jagged standing; a wheel above 50 | 0.6 %; 7.2 % | 0.5 %; 3.3 % | 0.4 %; 7.3 % |

| Block | Question | Measured | Repeats | Predicted |
|---|---|---|---|---|
| **The calm** (40 s of standing, first in each run) | Does it stand without a push, and how far does the gyro's zero move in a cold run? | pushes past 2,500 with no order; jagged seconds; a wheel above 50; the heading at the next start | once a run; all calm of the day counts with it | no push; the first run's heading 5° off at its end in the middle robot (flight 13: 15.9°) |
| **The eight, left first / right first** (31 cm ahead, half round on the spot, 15 cm circles through one crossing, then 20 s of standing) | How many laps, what does a lap cost the reaction wheels, how far does the lean get? | laps and the lean told (note 36), the middle of A + B each lap (note 37), how it ended; **from the recording's fast data: A + B at every crossing, so what the circle to the left and the one to the right each cost, and how far the purse's middle moved in a lap**; the speed and the lean in the lobes | 4 in run A, 2 in run B, 4 in run C: 10 on the day, 4 more with each run C again. The median is sure within a lap from 8 on | **1 lap in the middle, 4 at most; 4 figures in 10 end after their first circle**; ended by itself at the crossing, upright; lean 4.5 to 5°; none outside, no fall; the fence ends 1 in 15 falsely |
| **To a mark and stand, set 10** (62 cm out, 31 back, 52 out, 83 back; 15 s on each mark) | Silk: does it stay where a drive ended, within 6 cm, without a push? | pushes out of the calm in 800 s; where it stands against the mark 5 s later | 4 blocks: 16 drives, 240 s of calm after a drive. 3 in 800 s against 33 shows after 200 s | **0.4 to 1.7 in 800 s** (flight 13: 33 in 838 s); it stands 2 cm from its mark in the middle, within 6 cm nine times in ten |
| **To a mark and stand, set 9** (the same drives) | The pushes of flight 13 again, on the same day and floor? | as under set 10; flown in the order 10, 9, 9, 10 | 3 blocks: 12 drives | **23 to 24 in 800 s** |
| **A tight circle each way** (42 cm ahead, 15 cm, one to the left, one to the right) | Does a circle end on its target; is the fence silent near home? | the heading after each circle against 360°; the fence's words; A + B a degree | 3 each way, 1 more with each run C again | simulated in a limit run only: told 12 to 18° of lean it ends 3 to 19° too far (set 9: 35 to 65°; flight 13: 20 to 50°); **the fence speaks in 1 block of 3, mostly rightly: 30 cm from the side; 4 of 96 blocks fall or are stopped** |
| **An S of two arcs** (once, in run C) | Two arcs as one path under the fence that now judges where an arc rolls on to: is it ended, and rightly? | arcs flown of 2; the fence's words and the place it names | once | **the fence ends it** (25 of 32, 22 falsely) |
| **The long leg** (2.08 m out and back, 10 s of standing at each end) | Is the doubt of the heading right late in a run? | the fence's words with the place it names; where it stands against the mark; the pull | 1 in runs A and B, 2 in run C | **in run A the fence ends it nearly every time and mostly rightly** (a cold gyro: 57 cm to the side after 2 m at 16°); in run B 21 times in 32, in run C 12 in 64 |
| **Spins on the spot** (a full turn each way) | What does a turn on the spot cost, how far off is the heading after 720°? | A + B before and after; the heading against the start | 1 in run A, 1 in run C | both turns whole; no push |

What this says before the flight:

- **The endless eight does not reach 20 laps: expect none to two, four at most.** At 0.33 m/s a degree of circle costs the reaction wheels 0.7 units of A + B,
  a circle about 250 of the 160 the figure allows each way; the tyre's pull winds 18 a lap. The figure ends itself upright at its crossing when the next
  circle has no room (it says so: note 36, negative), stands for 20 s and comes home. What the day measures is the cost of a lap on the real floor: flown on
  flight 13 a degree cost 0.20 and 0.28 at 0.4 m/s, a third of what the model says, and **if the floor is that cheap the eight flies on**: it raises its lean by
  half a degree a lap up to 12° and is ended by "come home" after four minutes at the latest.
- **On the flown price the eight flies three laps, not one** (F30b, [log, 9.1](F30-LOG.md#91-the-endless-eight-on-the-flown-price)): the model's tyre is about half too dear at 0.4 m/s
  (fitted to flight 13's 0.20 and 0.28 a degree: none to 5 laps, the middle 3). What ends the figure then is the drift: a circle to the right costs a third more
  than one to the left, 30 to 50 units a lap, and the purse has 160 either way. **The day's reading that settles it: what each circle cost, left and right, and
  the drift a lap.** 15 a lap or less flies on as built; more asks for lobes balanced by their lean (tried in a copy: 8 robots of 32 then fly 16 to 40 laps).
- **The fence will still speak without need, about once a run.** In run A, cold, its doubt is large and mostly right. It ends the long leg there: that is the
  answer to the leg's question, and the place it names (the app writes it down) says how right the doubt was.
- **No robot was outside the true landing in the 96 runs** (nearest: 4 cm inside), each begun up to 4° askew with the gyro's zero still moving. The cardboard is at 65 cm; the fence counts 60.
- **Set 10 against set 9 on the same drives is the day's clearest pair**: 0.4 to 1.7 pushes in 800 s against 23 to 24.
- **A wheel above 50 for 3 to 7 % of the standing** (goal 5; flight 13: 12 %): more in the runs with four eights, whose wheels come down slowly afterwards.
- **Circles of 15 cm fall or are stopped in 4 of 96 blocks.** A run goes on at its next block once the robot is stood up.

## 2. The runs

Every block is said aloud, tells its laws, its set (10, or 9 where its name says so), the landing and "every rule as built", does its moves, comes home and
stands five seconds. The robot stands between the moves of a block for 10 to 20 s: that standing is data (the calm, the wheels coming down, the gyro's zero).

- **Run A, the eight first** (cold: the doubt of the heading grows all run, so the eights come while the fence has room): the calm; the eight left first,
  right first, left first, right first; a tight circle each way; spins on the spot; to a mark and stand under set 10, then under set 9; the long leg.
- **Run B, silk**: the calm; the eight left first, right first; to a mark and stand under sets 10, 9, 9 and 10 (the same battery and warmth for both); a tight
  circle each way; the long leg.
- **Run C, the ride**: the calm; the eight left first, right first; the long leg; a tight circle each way; an S of two arcs; the eight left first, right
  first; spins on the spot; to a mark and stand under set 10; the long leg. **Flown again until the battery no longer arms.**

In the app: `TestPattern.Flight14Day` ("Fly the day"), each run 720 s at most. **The endless eight is asked by frames the app had**: a drive by distance and
three full circles in turn while it rolls; the third says "on and on" (set 10, [CT-69](../../firmware-spec/03-control.md)). The app counts the laps aloud ("Lap 2.").

## 3. The landing and the fence

As on flight 13: every block tells the landing, 3.15 m ahead, 0.45 m behind, 0.60 m to either side of the rear centre; no run starts before the robot
confirmed it; outside by its own count ends the day. Before the edge the robot brakes, stands and comes home by itself; the app says "The fence." and sends
nothing. **Set the robot down straight**: the fence counts on 4°. The stairs blocked with something heavy; doors closed. **After a knock against the robot in flight: Space.**
The fence counts on a gyro zero that follows the thermometer: simulated, a felt or silent knock in flight or a thermometer that stands still puts 25 to 32
of 32 robots outside, by up to 1.4 m; the healthy robot none in 96 runs ([F30's log, 9.3](F30-LOG.md#93-the-stairs-agent-2-read-and-simulated-in-its-own-copy-changed-no-file-28-minutes):
the rule that mends the felt knock and the thermometer is F32's, it needs two readings of the real chip first).

## 4. What counts, and who decides

- The robot's own notes and the recording decide, not the voice: laps (note 36), the purse (37), the fence's place (34), the gyro's zero (33).
- A block that a fall or a stop ended is not flown again in that run; the run goes on at its next block once the owner has stood the robot up at the start.
- The day is a success if the eights' laps, the pushes under sets 10 and 9 and the fence's words are in the recordings, whatever their numbers.

## 5. The stops on this day

Every stop is as on flight 13's ordinary blocks: the robot's lean stop at 15° (20° front to back while it brakes), the app's at 14° sideways and 21° front
to back, a reaction wheel above 110 for 1 s, 120 for 0.5 s or 130 at once (the app: above 120), the drive wheel above 70 counts a tick for 10 ticks or 52 for
100, the drive's command at its limit for 100 ticks, the battery at 22.2 V for 5 s, the lost link (it holds its place, 63 s). **No stop was changed in 3.9.0.**
Space, Esc, STOP and a spoken "stop" end the run and the flight. **Space before it is lifted**: on the emulated chip a lifted 3.9.0 switches its
motors off after 0.1 to 2.5 s, and with a drive too weak to reach the wheel-speed stop after up to 3.6 s (set 9: 2.6 s).

## 6. Not in this day

- **The limit tests, where it falls on purpose**: a day of their own (the owner). With 3.9.0 a limit run's arc plans with 6 counts a tick less kept back
  and steep circles end on target ([log](F30-LOG.md)); that is flown there.
- **Flight 13's slalom of four arcs**: simulated, 3.9.0's fence ended it every time (29 of 32 falsely) and three robots fell in it. Not flown until the fence
  can tell an arc that turns back from one that rolls on.
- 20 kHz (the plans fly at 10, which stands calmer), the camera, a video, tape.
