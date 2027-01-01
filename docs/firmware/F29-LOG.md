# F29: open firmware 3.8.0: the fence, lean by the speed that is left, flight 13

Clean-room session of 2026-12-31 and 2027-01-01, the owner away or asleep: "Don't ask: decide and write it down. No robot, no flashing." Everything here is
SIMULATED unless it says FLOWN. The plan of the flight: `FLIGHT-13.md`; what was flown before: [flight 12's log](history/FLIGHT-12-LOG.md).

**The owner's order** ("LEAN AND SPIN"), in his words: "Build firmware 3.8.0 and flight 13. ... Only forward: sets 5 and 7 may go, for room. Set 8 stays tick
for tick as the way back. New behaviour is set 9." **His approvals, word for word**: "LIMIT RUNS only, told and ended as in 3.7.0: the drive's command up to
7,200; the stop for a drive at its limit after 200 ticks instead of 100; the reaction wheels' stop at 150 at once and 135 for half a second, the app's behind it."
"Everywhere: the command up to 7,000 while the plan leans, not only while the body falls." "RULES AS DIALS, the first ten: one frame, RAM only, bounded as in
F28-LOG section 18, back to normal at power-off." "Fixed: Space stops it, a fallen robot switches off, the battery stop, a lost link ends in motors off,
wheel-speed stops exist." "NO CAMERA: assume there is none."

## 0. Room first, and what left the firmware

- **Sets 5 and 7 are gone**; `67 01 05` and `67 01 07` are refused. The sets are 0 and 1 (the old law without and with the hum: what the guard hands the robot
  to), **8** (3.7.0's, tick for tick: the way back, `67 01 08`) and **9** (3.8.0's). What only sets 5 and 7 did left the program by itself once the three
  questions "does it ride, keep room, lean" became one (`control_parts.h`: the set is read through a function the compiler may take as constant within a call):
  1,312 bytes.
- **The camera's frame `6A` is gone** (the owner: "NO CAMERA: assume there is none"): refused, as any unknown command. 744 bytes. The camera tool and the app's
  `--camera` have nothing to talk to with 3.8.0; the app must not send `6A` to it (APP-CHANGES).
- **Sets 0, 1 and 8 are 3.7.0's tick for tick**: `python algorithm/live/same.py`, 3.7.0's own code from its commit beside today's, the same robots and orders
  (a drive, turns, the way home; and what 3.7.0 brought: an arc on a told radius, a limit run, a push in a drive, a tip): 72 runs, 472,158 ticks, 28 values
  each, every one the same.

## 1. The fence (CT-64)

The owner: "A FENCE, FIRST, IN THE FIRMWARE. It went down the stairs although it knew it was outside. The landing is told once a flight; before the edge the
robot brakes, stands and comes home; if it is outside it moves only inwards. Count in how unsure its place and heading are, and make the fence tighter after a
hit or a fall. It holds without the PC and in limit runs too. There is cardboard along both sides now: count 5 cm less on each."

**What it is.** The landing is a box round home, the place where the hands let go: so far ahead, behind, to the left and to the right, as home faces. It is told
by the dials 12 to 15 of the one new frame (`79 78 6C DD VV`, section 6), in steps of 5 cm; **no fence until "ahead" is told**, and from then on it is in the
robot (RAM, until power-off), whatever the PC does. For the owner's landing the app tells 3.15 m ahead, 0.45 m behind and 0.60 m to either side (0.65 less the
cardboard's 5 cm): `6C 0C 3F`, `6C 0D 09`, `6C 0E 0C`, `6C 0F 0C`.

**What it does**, every tick, from the robot's own count of its place (the count "come home" has):

1. *Where would the wheel stand if the plan braked now?* The plan's speed, the brake the set in use has (a ride's own stopping way times 1.5; the old law's
   10 counts a tick per second where the robot has not read its own lean yet), 0.2 s for the brake to bite, more for a plan that still speeds up (the lean
   forward comes back first), more above 0.6 m/s (near the motor's top the wheel cannot run ahead of the body: the brake comes late), and in an arc twice the
   way, along the arc it turns on meanwhile.
2. *Is that beyond the fence, and further out than it is now?* Then what is under way ends: a drive by distance, the lab, the stick (it is not heard again
   until it was let go once), an arc. The plan brakes as every plan does. In a limit run the brake is the limit run's own: ending the run first made the brake
   wait (simulated: 107 cm for 46). **No balance is touched**: a body that has to be caught is caught wherever it is.
3. *Once it stands it comes home by itself* ("come home", as the button: it ends a limit run). The way home is not judged.
4. *Outside*, an order that would take it further out is ended before the wheel moves (a step of 2 cm the way it is asked to go is tried against the
   fence); one that takes it inwards is taken. Standing outside with nothing to do, it comes home, three times at most.
5. It says so once: note 34, with the place as it counts it.

**How unsure.** 5 cm where it began. The heading as a slope of the way from home: 4° as the hands set it down, 1.5° more a minute (the gyro's zero: FLOWN,
flight 11 went 1 to 4° a minute, flight 12 less), 0.45 % of all it turned (the gyro's scale: ten spins are 16°), 12° at most; 3 % of the way along it. **After a wall was felt the box is 8 cm tighter on every side, after
a fall 5 cm, 25 cm in all**, until power-off or until another landing is told.

**Tested how** (`python algorithm/live/fence.py 96`, the firmware's own code on 96 simulated robots up to 20 % off, on each of the two judges, under set 8;
measured against the true landing, where the simulated wheel really stood):

| Sent beyond the edge | The farthest of 192, against the edge | Outside | The fence said so |
|---|---|---|---|
| ahead, two sprints of 2.08 m | 12 cm inside | 0 | all that got there |
| ahead, the stick held for 30 s | 14 cm inside | 0 | all |
| ahead, in a limit run (20° told, up to 0.99 m/s) | 15 cm inside | 0 | all that got there |
| to the left and to the right, a quarter turn and 1.46 m | 6 cm inside | 0 | all that got there |
| behind, 1.04 m back | 9 cm inside | 0 | all |
| an arc of 90° on 30 cm at 0.5 m/s, towards the side | 18 cm inside | 0 | all that got there |
| set down 4° askew, a slant of 2 m to the left | **2 cm outside** | 2 | all |
| set down 8° askew, the same | **21 cm outside** | 79 | all |
| the link lost as the fence acts | 13 cm inside | 0 | all |
| pushed forward at the edge; "come home" asked there | 12 cm inside | 0 | all |

A robot set down 8° askew at the start of a run is beyond what the fence counts on there (4°): the cardboard is what is left. "That got there": the others
fell or stopped on the way (5 of 96 in the limit run at 20°, 1 elsewhere), none of them outside. The whole of the firmware's host tests pass with it. In the host test (`f29_fence_and_dials`) a drive of
1.46 m against an edge at 1 m ends before it under the old law, under set 8 and under set 9, says so once, and the robot comes home.

**What it costs**: the box a plan may use is smaller than the landing by the doubt, and the doubt is a wedge that opens from home. 2 m ahead a robot has 41 cm
to either side at the start of a run, 31 cm after two minutes and 12 cm from six minutes on or after ten spins; 1 m ahead 48, 43 and 34 cm; the far end is
3.0 m ahead throughout. A run that is stood up again begins with 4° again. Flight 13's figures are sized to that: what turns much or needs width is flown
early in a run and near home. 444 bytes of the program would come back without the doubt; the whole fence with the dials' frame is 1,700.

## 2. The gentle minute goes (set 9, CT-51 (g))

The owner: "THE GENTLE MINUTE goes: a strike is forgiven after a few seconds, a start's first 2 seconds count for nothing." FLOWN, flight 12: the guard struck
within 2.4 s of 4 of 11 starts, and for a minute after a strike 0 of 8 legs reached 0.5 m/s (32 of 40 otherwise).

**Why a start's strike cost a minute.** A robot stands "long" from half a second after its start, and for its first 1.5 s of long standing the closer guard
judges it (the proof that the algorithm holds this robot at all). A strike there counts three, three is the lock, and a lock was forgiven one count a minute.
So one swing out of the hands locked the robot to the old law for a minute, and left it two counts for two minutes more.

**Set 9:**

- **For 2 s after the hands let go a strike counts nothing.** The old law has the robot for a second, as ever.
- **What a strike counted is forgiven, all of it, 4 s after the last one** (the dial 0: 2 to 60 s; under set 8 that dial is the minute itself).
- **A robot the algorithm does not hold is still found.** A strike in the proof of long standing begins the proof anew, and no drive is bold until the proof
  is whole: 1.5 s of long standing under the algorithm without a strike, 4.5 s after the hands let go at the latest for a robot that swung out of them (a
  pattern's run begins with five seconds of standing). From the fourth strike that counted, forgiving takes the minute again; one is taken off for each minute
  without a strike.

**SIMULATED** (`python algorithm/live/gentle.py 96`: each robot shoved to and fro 0.3 s after its start, or 6 s after it, or not at all; then three sprints of
1.46 m out and back; two judges):

| The robots set 8's guard struck, their legs that reach 0.5 m/s | Set 8 | Set 9 |
|---|---|---|
| shaken at the start (16 and 13 of 96 struck) | **0 of 174**, 0.28 m/s, lean 3° | **145 of 160**, 0.66 m/s, lean 10° |
| shaken 6 s after the start (9 and 6) | 0 of 90, 0.19 m/s | 46 of 75, 0.55 m/s |
| not shaken, all robots | 1,011 of 1,139 | 1,011 of 1,140 |
| **Fell or stopped**, of 576 flights | 7 | 12 |

**The price is in the last row.** The five more are three robots (of 96: the weakest motors under the fastest bodies) that fall in a sprint under either set
and that set 8's minute kept from sprinting at all. In `lean.py` (48 robots, the leg, the hard stop, the long lean, standing) sets 8 and 9 do not differ: no
fall, the guard took the robot back 5 times each. A first version that let a robot sprint before its proof was whole lost the one robot in 48 that rocks
under the algorithm; hence the third point.
