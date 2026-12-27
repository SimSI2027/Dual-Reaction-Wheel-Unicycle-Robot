# Flight 5: log

2026-12-27, noon: [its plan](../FLIGHT-5.md). Bench mode, the owner alone at the robot, one typed sentence for the day. The day's record, with times and the owner's words, is in the owner's private folder.
Figures first, then what they point to; what to do about it is for the next clean-room session. Nothing under `firmware/` is changed.

**The outcome: 2.9.2 is on the robot and stays. 5 starts, 5 taken, 5 whole runs, 11.4 minutes on its wheels; no fall, no stop, home every time (1 to 3 cm by its own count). It stood through all four lost links. Half turns are cured: 23 of 24 done in 3 s, right as well as left
(flight 4: 8 of 24). The shake is down from 14 to 4 % of the seconds. Not good: the catch rolls 12 cm where 3.4 was foretold, quarter turns the same way are worse (21 of 32 clean, flight 4 had 27), a drive that loses its link rolls on for half a metre, and before a drive the robot
still waits up to 12 s, turned off its course.**

## What was done, against the plan

| Step | |
|---|---|
| Before the owner came | The day rehearsed on the screen: once clean (all four gaps, run 3 again), once with a fall, a lost link, an empty battery and Space, once with Space in a gap. [Decision 64](../../development/decisions.md): why 50 readings a second gave way on flight 4, and one step down instead of two. The quick suite passed (9.4 min) |
| 1 Write | **2.9.2 written** over 2.9.0: 118,312 bytes, all read back the same, 107 s, SHA-256 `6a15542760d876eb6e22dc84ce53bee31d2c1b7f39af9bbd8c319f53086d5362`. It confirmed itself. The way back is 2.9.0. The write tool is locked again |
| 2 The link test | 60 s at 50 readings a second, lying: clean |
| 3 to 6, the four runs | all whole, one after the other, nobody at the PC |
| 7 Run 3 once more | flown at 24.6 V, whole: the owner's addition of the day |

17 minutes from the arming to the end. Battery 25.0 V at the start, 24.4 V at the end; no "battery low".

## Every start

Lean: degrees sideways / front to back when the run began. "The way": how far the drive wheel rolled forward in the first 3 s.

| # | Run | Lean | Fastest wheel in the first 2 s | The way, cm | Heading after 6 s, deg | On its wheels, s | Home at its end | Fastest wheel |
|---|---|---|---|---|---|---|---|---|
| 1 | 1, turns the same way | 2.6 / −3.4 | 20 | 8.4 | 1 | 81 | 2 cm, 1.2° | **102** |
| 2 | 2, the link | 2.7 / −2.9 | 13 | 9.0 | 0 | 81 | 3 cm, 0.3° | 38 |
| 3 | 3, out and back | 2.5 / 1.0 | 32 | 12.7 | 1 | 232 | 2 cm, 0.1° | 91 |
| 4 | 4, turns the same way | 5.5 / 0.8 | 19 | 14.9 | 0 | 88 | 3 cm, 0.0° | 94 |
| 5 | 3 once more | 4.8 / 1.0 | 24 | 11.3 | −1 | 203 | 1 cm, 1.7° | 90 |

## Flown against foretold

| | Flight 4 (2.9.0) | 2.9.2, foretold | Flight 5 (2.9.2) | |
|---|---|---|---|---|
| Seconds that shake | 14 % (*) | 1.3 % | **4 %** (runs 1, 3, 4 and 5: 0, 6, 5 and 2 %) | much better, and under the plan's 5 % for the runs 1, 3 and 4 together (17 of 397 s); three times the forecast |
| Quarter turns clean | 27 of 32 | 89 in 100 | **21 of 32** (run 1: 8 of 16, run 4: 13 of 16) | worse, and not as foretold |
| Half turns done in 3 s, left and right | 8 and 0 of 12 | 92 and 92 in 100 | **11 and 12 of 12** | as foretold |
| The catch: the wheel's way | 6.5 cm (six long starts, middle) | 3.4 cm | **11.8 cm** (four long starts) | not better |
| Out and back, six laps | 275 s | 231 s | 232 and 203 s | as foretold |
| The fastest reaction wheel | 88 | 95 in the middle | 102, 38, 91, 94, 90 | as foretold; no wheel-speed stop |
| Still standing after a lost link | none was lost | 562 of 565 | **4 of 4** | |

**The plan's test is passed**: under 5 % of shaking seconds in the runs 1, 3 and 4, four of four links, at least 8 of 12 half turns in 3 s with no wheel above 110.

(*) **Flight 4's 16 % was counted unfairly, and flight 5's first count, 16 % too, more so.** At 50 readings a second a row is the mean of 4 of the robot's steps, at 25 of 8; `shake.py` left every second row out instead of joining two, so a row at 50 kept twice the jitter and looked like a
shake. It joins them now. The black boxes, 200 a second and free of this, agree in part: with the firm law the pitch swings 0.13° at 9 to 17 Hz where it was 0.23°, but in the few windows in which it creeps under the firm law still 0.36°. `flight_report.py` and `not_silk.py` in
`firmware/scripts/` count the old way: their "16 %" for this flight is wrong.

## The lost links (run 2)

| Lost while | For | What it did | |
|---|---|---|---|
| it stood | 6.1 s | stood, within 1 cm | good |
| a drive of 83 cm, 33 cm in | 9.6 s | **rolled on to 103 cm.** The order ends 1.0 s after the last frame, about 50 cm in; when the link was back 8.6 s later it still crept forward at 5 counts a tick (7 cm/s) and came to rest 1.8 s after that | it stood, but it did not hold its place |
| a quarter turn was asked for | 6.7 s | the turn was all but done when the link was back (94.4° of 90°) | good |
| it was on its way home, 99 cm away | 6.1 s | stopped, crept a little, and drove home when it was asked again | good |

The app found the robot again at the first try every time, 1 to 2 s after the end of its own pause, and went on from its step. What it did inside a gap is not recorded: the fast data end 3 s after the last frame, and the black box's drive slot was written over by the way home.

## The turns

**Half turns: cured.** 1.7 to 1.8 s each, in one movement, the wheels 51 to 91. The one that took longer was the last of run 3: "come home" was asked for 3.4 s after it.

**Quarter turns the same way wind the wheels up, and nothing unwinds them.** In run 1 the wheels stood at 10, 20, 40, 58, 72, 69, 65 and 83 (the mean of A and B, on the side the sweep takes them to) when the eight turns to the left were asked for, and at −55, −9, 3, 28, 47, 59, 54 and
84 for the eight to the right. The first three or four are clean, the rest wait up to 3 s or go in pieces. On flight 4 the same pattern found them at −3 to 8 every time: 2.9.0 brought the wheels back before it said that a turn was over, and 2.9.2 has the room to say so sooner and carries the debt on.
Clean by the wheels' room: near rest or with room 10 of 10, spent 10 to 25: 7 of 8, more than 25: 4 of 12. Run 4 stayed below 40 and had 13 of 16.

## Above 80: the reaction wheels

- **How fast**: 102 at most. **How long**: above 80 for 25 s of run 1, 1.1, 2.9 and 1.5 s in the runs 3 to 5; above 90 for 14 s, above 100 for 1.0 s, all in run 1.
- **How strong**: a clear push at 80 to 100 gained **0.95 of what the model's line says** (21 rows, one second in all, at 24.8 V); at 60 to 80 it is 0.95 as well. The motors are not weaker up there at a full battery. Wheel A gives less than B (0.85 and 0.99 at 80 to 90). Nothing is known above 100 or at a low battery
  ([wheels-high](../../research/data-pack/results/wheels-high.md)).

## "It doesn't always go in a straight line after some turns"

By its own count the 24 drives of the two laps' runs are straight: 23 of 24 set out within 2° of their course, their heading moves 1.5° in the middle, and they end 0 to 1.6 cm beside the line, but for one (4.6 cm). Three things do show:

1. **It turns away before it drives.** On the way out (after the second half turn of a lap) it waits 7.4 s in the middle, up to 12.4, and turns up to 11° off its course and back before it sets out; on the way back 3.0 s and 1 to 2°. The half turn before a leg out leaves the wheels at +40 to +75, and a drive forward winds
   them further up, so they are run down to about +10 first; the one before a leg back leaves them at −34 to −48, which is room for the drive. **A half turn that went round the other way would leave room for the drive that follows** (12 of the 24 went the other way round already, by the wheels' state when they were asked, not by what comes next): that is a lead, not a proof. It is the most expensive thing of the flight.
2. **Once it was pushed off its line in the turn**: run 5, lap 5. The wheel rolled back 4 counts a tick through the half turn, which left it 6 cm to the side; it then drove 2 to 5.6° across to its line, 4.6 cm in all.
3. **What it cannot see**: a tyre that slips sideways, and the gyro's scale. If he saw more than this, it is that.

## What spoils the seconds, ranked

`not_silk.py`'s marks, on rows of one rate ([the table](../../research/data-pack/results/not-silk.md)); a second can have more than one mark. 684 seconds on its wheels, 220 with a mark (32 %; flight 4: 33 %).

| | Seconds | Where |
|---|---|---|
| Waits before a drive | 91, and 18 in run 2's gaps | runs 3 and 5, above all the legs out |
| Off its course by more than its due | 64 | the same waits (50), and the late turns of run 1 (12) |
| A wheel above 80 | 47 | run 1 (33) |
| The catch | 30 | every start, 4 to 8 s until the wheel is quiet |
| It shakes | 27 | run 3 (15) |
| The wait at a turn's end | 12 | run 4 (7); flight 4 had 66 |
| It creeps with nothing asked | 9 | runs 3 and 5 |

## The catch

`catch_apart.py` has the four new long starts ([catch-apart](../../research/data-pack/results/catch-apart.md)): 7.8, 12.5, 15.7 and 11.0 cm at 2 to 2.5 s. The robot reads 1.2 to 1.5° behind then, more than in most starts before. The trim that begins behind (2.9.2's mend) did not hold it.
The four were hard starts: raised at 34 to 42°/s, three of them held 1.6 to 1.9° forward, and the longest ways of the earlier flights were held so, too.

## The data

- **10.7 minutes in runs at 50 readings a second**, 0.1 at 25 (the seconds after each lost link, until the app asks for the higher rate again), about half a minute without, in the gaps. 3 of 32,215 frames were lost.
- **The rate held, and the app never had to be patient.** 177 s into run 3 the radio was silent for 0.34 s, longer than the 0.32 s that ended the 50 on flight 4, and not one frame was lost; the three lost frames came at another moment, one after the other, in run 5. So a silence of that length does not always overrun the robot's Bluetooth module,
  and the new rule (one gap is waited out) is untested on the robot. The robot was near home facing back at that silence, not at the far end: the place is no rule.
- All five black boxes are whole. The recordings are [2026-12-27-a](../../research/data-pack/incoming/2026-12-27-a/README.txt) to `-e`: each lost link begins a new one, so run 2 lies across all five.

## The owner's words

(Spelling mended.)

> It generally seemed better. It still doesn't always go in a straight line after some turns, but it is much better. We should be able to get all that data out of the black box.

## What broke

Nothing on the robot. In the tools: the shake's count at 50 readings a second, as told above.
