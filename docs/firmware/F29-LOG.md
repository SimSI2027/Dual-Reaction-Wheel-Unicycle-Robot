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

## 3. Lean by the speed that is left (set 9, CT-54 (c)), and the approvals for a limit run

The owner: "LEAN BY THE SPEED THAT IS LEFT, with the motor's true top (0.73 to 0.79 m/s) and the battery's voltage: deep where it is slow, less where it is
fast, never asked for what the motor cannot catch. Goal: 15 degrees from 0.25 m/s."

**The true top, FLOWN** (flight 12's fast data, every stretch with the command at its end and the wheel no longer gaining): 51 to 53.5 counts a tick at
6,000 (0.68 to 0.71 m/s) and 55 to 59 at 7,000 (0.73 to 0.79 m/s). The law's own measure of the drive ("strength") read 0.6 to 1.1 in the same flight: it
promised 42 to 77 counts a tick at 7,000, from one minute to the next. And the model every simulation flew so far holds 64 and 75 there: **all earlier
simulations had a motor a quarter too fast at its top**, which is where a lean ends.

**The simulated world has a battery now** (`LIVE_BATTERY=1`; `bench.py`: 24.1 V at rest, 2.5 V lower at the drive's full command, and a drive that loses
16 % of its speed there beside that): the robot in the middle holds 51 and 57 counts a tick, the others 46 to 66 at 7,000. Without the switch the world is
3.7.0's, so that `same.py` and every older number stay comparable. What follows is flown with it.

**Set 9 counts with the top the wheel really has** (`top9`), the least of three:

- what the strength promises, as before;
- **2.64 counts a tick for each V under load** at 7,000: the battery at rest is what the firmware reads while the drive's command is small, and under a
  command it is 2.5 V x command / 7,200 lower (so a battery at 22.6 V plans 7 % less than one at 24.1 V);
- **what the wheel has shown**: a wheel that gains nothing with the command at its end for 0.1 s is at its top, and the plan remembers it until power-off.

The stopping way, the brake's first hardness, the speed a plan comes up with and the cruise all count with it. **Outside a limit run set 9 plans 12° front
to back** (set 8: 10.5°; the owner's approval of F28), a dial moves it from 8 to 16° with the robot's own stop 4° behind it, up to 20°. **The command has
7,000 while the plan leans** (the owner: "Everywhere: the command up to 7,000 while the plan leans, not only while the body falls"): all of it from 3° of
planned lean on. And a lean that is at the edge of the room comes off as fast as the speed comes up: set 8 took it back at a third of that rate, and out of
a hard stop the plan still leant 12° when its speed had room for 5°.

**In a limit run under set 9** (told and ended as in 3.7.0, as long as the lean stop is wide there): the command up to **7,200**, the stop for a drive at
its limit after **200 ticks**, the reaction wheels' stop at **150 at once and 135 for half a second**. The plan keeps 12 counts a tick below the top there
(nothing kept: 11 of 23 robots whole out of the deepest rung and 13.7° leant; 10 to 15 kept: 19 to 20 whole and 16°). Decided, the owner asleep:

- **7,200 is the whole period: the output high without a gap.** The board's own bound was 7,000; it is 7,200 now, and the core gives more than 7,000 only
  in a limit run under set 9, for a second at most. Whether this driver holds a duty of 100 % for a second is not measured: flight 13's first rung finds it.
- **SF-3's third clause, 110 for a second, is as it was in a limit run.** The owner named two numbers. A wheel between 120 and 134 for more than a second
  still ends the run there; if the catch's rungs end so, the number to ask him for is 125.
- The dial of the wheels' stops takes 10 or 20 only.

**SIMULATED** (`LIVE_BATTERY=1 python algorithm/live/ladder.py 48`: a rung as flight 13 flies it: the lean told standing, 2 s forward at the rung's speed,
then ordered back; 48 robots, two judges, 4,800 flights). Told 18°: whole of 48, and how far the robots leant in the middle:

| From | Set 8 | Set 9 |
|---|---|---|
| 0 (the start itself) | 43 and 42 whole, 6.8° and 6.9° | 47 and 44 whole, **8.3° and 8.5°** |
| 0.15 m/s | 30 and 31 whole, 11.3° and 10.7° | 43 and 42 whole, **12.0° and 11.7°** |
| **0.25 m/s** | 15 and 18 whole, 15.9° and 14.5° | 39 and 40 whole, **15.5° and 15.0°** |
| 0.35 m/s | 10 and 11 whole (the others fell back) | 36 and 35 whole, **16.2°** |
| 0.5 m/s | 10 and 11 whole | 33 and 33 whole, **16.3° and 16.2°** |

**The goal, 15° from 0.25 m/s: reached by the robot in the middle, not by nine in ten.** Told 12°, 45 of 48 are whole from 0.25 m/s and lean 11.7°; told
18°, 39 to 40 are whole. The robots that break are the ones whose motor is weakest under the fastest body, and a rung in a limit run keeps nothing back for
them: falls are the purpose there. **From 0 the lean is 8°, and that is the room, not the plan:** what speeds up at 15° is at its top after 0.3 s, and the
lean must be gone by then; a start whose lean comes on two and three times as fast leant the same (tried). From a speed the lean is deeper because a brake
has the whole way down to gain it.

**In ordinary runs** (`lean.py 48`, `gentle.py 96`, `fence.py 48`, the same world):

| | Set 8 | Set 9 |
|---|---|---|
| The hard stop from 0.45 m/s | leans 10.0°, stands after 0.72 s, rolls on 24 cm | **12.2°, 0.55 s, 20 cm** |
| The long lean back to 0.45 m/s | 9.2° | **12.0°** |
| Fell, of 384 (`lean.py`) | 21, and 18 ended otherwise | 25, and 7 ended otherwise |
| Fell, of 576 (`gentle.py`) | 134 | **70** |
| The fence, twelve ways out | | as in section 1: 0 outside but askew by 8° |

Set 8 falls twice as often in `gentle.py`'s sprints as it did without the battery: it plans with a top the motor does not have. Most of `lean.py`'s falls
under either set are two robots of 48 (the most play in the belt, the fastest body) that swing in their first sprint until they fall; set 8's minute kept
one of them from sprinting at all.

**Room.** With the fence, the dials and this part the firmware had 96 B left of its slot. `control.c` is built small now, as every file but the algorithm
and the arithmetic already was: 3,228 B shorter (108,808 B of 112,128), and the longest tick 0.08 ms longer: 2.89 ms under set 9 in the tick in which an
arc is ordered at speed, 2.40 ms standing (`budget.py`; the limit is 2.9 ms of the 5).

**Sets 0, 1 and 8 are 3.7.0's, tick for tick** (`same.py`: 72 runs, 472,158 ticks, every one the same).
