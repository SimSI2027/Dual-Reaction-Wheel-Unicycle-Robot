# F29: open firmware 3.8.0: the fence, lean by the speed that is left, flight 13

Clean-room session of 2026-12-31 and 2027-01-01, the owner away or asleep: "Don't ask: decide and write it down. No robot, no flashing." Everything here is
SIMULATED unless it says FLOWN. The plan of the flight: [FLIGHT-13.md](FLIGHT-13.md); what was flown before: [flight 12's log](history/FLIGHT-12-LOG.md).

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

## 4. Lean sideways (set 9, CT-65)

**What held the lean down.** A circle leans by v² / (g r): 12° need 0.50 m/s round 12 cm, 0.56 round 15, 0.65 round 20. Traced on the simulated robots
(`rounds.py`, a circle as flight 13 asks for it: a drive by distance, and 2 s later turns by 360°):

- set 8's plan stepped from the 29 counts a tick it rolled at to 22 as the circle began, braked into the curve and got faster by 12 counts a tick in a
  second: a circle of 1.5 s was flown at 0.40 m/s and leant 5 to 7°;
- the room below the motor's top bounds it next: 0.46 m/s on a weak robot, 0.55 on the middle one. Planned at that edge, the speed of a weak robot swung by
  7 counts a tick at 1.6 Hz, and the circle's rate with it, since a circle is steered by its lean (tried, and taken back: the reserve of 10 counts a tick
  stays outside a limit run);
- and the wheels' purse ends it: a degree costs 0.27 units of A + B to the left and 0.40 to the right at 0.43 m/s, and a leaning circle must keep
  11 units of A − B free for each degree to stand up from. To the right the pull has wound the wheels the wrong way before the circle begins.

**What set 9 does.**

- **An arc begins at the speed it rolls at**, also when it goes round from its first tick, and gets faster from there.
- **The lean that was told is what a limit run's arc makes** (`69 02 VV`): the radius told is the widest. While the speed is short of that lean the circle is
  tighter, down to 8 cm and 300 °/s, and gets faster at 12 counts a tick a second until its own radius leans so; there its speed is bounded by the room
  below the true top at 7,200 and not by the reserve. This is the owner's "speeding up into the lean": the curve, the speed and A − B answer the same lean.
  (A speed that also followed the body's own lean, 4 counts a tick a second for each degree, gained nothing and went.)
- **It keeps 7 units of A − B a degree free** in such an arc and in rounds (section 5), 11 otherwise: with 7 everywhere, 11 of 48 single circles to the
  right fell where 7 did with 11.
- **The slalom is one path**: a turn ordered while an arc is under way the other way round waits for that arc's end and begins in the same tick, and so does
  every order after it, eight at most. The app may send a slalom's four turns one after the other as the drive begins (frame `10`, as ever; no new frame).
  The same way round they add up, as before. The drive's end, a stop, a direction and command 11 drop what waits; what waited when the drive ended is owed,
  as a cut arc is.

**Simulated** (48 robots a world, the worlds of flights 11 and 10 with the battery, a circle of 15 cm; `rounds.py`, `slalom.py`):

| | Set 8 | Set 9 |
|---|---|---|
| One circle from rest, to the left: came round whole, of 48 | 23 and 23 | **30 and 30** |
| ... to the right | 2 and 6 | 6 and 6 |
| ... leant, in the middle of its time (most) | 5.6° to 6.5° (9.5°) | 6.2° (9.0°) |
| A limit run told 12°, the wheels wound first, left: leant | 7.5° and 7.1° (10.4°) | **9.9° and 9.8° (12.0°)** |
| ... to the right | 6.7° (10.0°) | **8.8° and 9.4° (11.7°)** |
| ... came round whole, left and right, of 48 | 33 and 36, 17 and 17 | 35 and 30, **23 and 22** |
| ... fell, left and right | 3 and 3, 3 and 2 | 9 and 12, 13 and 14 |
| Told 16°: leant (most) | 7.2° (10.5°) | **10.3° (14.3° to 15.1°)** |
| ... fell, left and right | 2 and 5, 4 and 2 | 12 and 17, 18 and 21 |
| The slalom, four arcs: the heading at its end, 9 in 10 within | 12.0° and 14.7° | one by one 11.7° and 13.0°; **at once 3.4° and 8.3°** |
| ... the last arc ends so far ahead, and to the side | 187 cm, 29 cm | at once **173 cm**, 27 cm |
| ... fell, of 48 | 7 and 5 | one by one 4 and 6, at once **3 and 5** |

**The goal, "12 degrees and more held through whole circles, both ways", is met at the top and not in the middle.** Told 12° in a limit run, set 9 comes
round whole to both sides and leans 12.0° at most, 9.8° in the middle of the circle's 1.6 s: a third of that time is leaning in and standing up. Told 16° it
reaches 14° to 15° and a third of the robots fall, which is what a limit run is for. What bounds it is the speed: 0.47 m/s is what these robots' motors leave
room for, and the flown robot is at the strong end of them (51 to 53.5 counts a tick at 6,000 where the simulated middle has 51). Outside a limit run a circle
leans 6°, as before: the speed reserve is the reason, and the dial `ARC_TOP` does not lift it.

**The slalom** gains little in simulation, where "one by one" hears of an arc's end within 0.1 s. On flight 12 the app heard of it over Bluetooth, and the
wheel rolled 52 cm to the side meanwhile.

## 5. Ten spins (set 9, CT-66)

**The physics** (`python algorithm/spins.py`: the tyre's part of the model fitted to flight 11; mathematics, checked against `rounds.py`).

- **On the spot** a turn costs 67 units of A + B a second whatever its rate (flown: 74): 200 units last 3 s. Nothing gives them back while it turns.
- **Rolling round a circle** a degree to the left costs 0.27 units at 0.45 m/s, 0.22 at 0.52 and 0.18 at 0.59 (the Chief of Staff's count of the flights:
  0.35, 0.23, 0.16), and to the right a third more: the leaning wheel rolls round by itself, as a cone does, and the faster the more.
- **The purse** is 168 units of A + B either way (the rules end an arc with a wheel at 84), 336 from one end to the other if the circle begins wound the
  other way, less what must stay free to stand up from the lean.
- **So a circle on end is 3 to 4 rounds** at any speed the robot can hold with room to catch itself (0.4 to 0.6 m/s, 15 to 20 cm), begun wound; half that
  from wheels at rest; 2 to 3 to the right. At 0.70 to 0.75 m/s round 30 cm it would be 10 to 13, and round 45 cm 18 to 31: the motor's true top is 0.73 to
  0.79 m/s, which leaves no room to catch a fall there, and a circle of 45 cm is 90 cm of a landing 120 cm wide.
- **The circle that costs nothing** is the one the cone and the camber turn by themselves: 0.97 m round at 0.45 m/s, 0.83 at 0.60, 0.60 at 0.75. None fits.
- **But rolling straight gives back**: the camber pulls to the left with 8.6 units a second (flown: 8.1), at any rolling speed, as much in a second at a
  crawl as at a sprint. A round that spends 85 units at 0.50 m/s is paid for by two straights of 5 s, which at 0.08 m/s are 40 cm each.

**That is the periodic round, and set 9 flies it.** An arc of two rounds or more (the turns add up, as ever: ten orders of 360° are one arc) is flown as
half rounds at speed with a straight after each, at a crawl of 6 counts a tick, for as long as the pull needs to bring A + B back to where the first round
began: 10 s at most, and the last 0.8 s of it getting fast again. The straights lie where the halves end, all along the line the arc began on: an oval 1.5
to 1.9 m long and 40 cm wide. No pull that pays (to the right; the firmware's own count of this robot's pull, 3 units a second or more), or the last half:
no straight, and the arc makes what its wheels pay for, as before. The order's 30 s do not run while rounds are under way: ten take two minutes. Their end
is the arc's own, the wheels', any stop's, the fence's and the pattern's.

**Simulated** (48 robots a world, ten rounds of 15 cm asked for 3 s into a drive, wheels at rest; `rounds.py --rounds 10 --rolls 3`):

| | Set 8 | Set 9 |
|---|---|---|
| To the left: made all ten rounds, of 48 | 1 and 0 | **24 and 18** |
| ... turned, in the middle | 295° and 289° | **3,585°** and 1,267° |
| ... fell or were stopped | 6 and 9 | 12 and 12 |
| ... the track's length | 1.2 m | 1.7 m |
| To the right: turned, in the middle | 146° and 108° | 181° and 172° (no pull to pay: one robot in sixteen has its camber the other way and goes round) |

A robot that makes its ten rounds has A + B at the beginning of each round where it was at the first, within 12 units (traced: 105, 94, 93, ...): the round
is periodic, and it would make twenty. The others: a quarter fall or are stopped on the way, most of them in the brake into the first crawl, swinging front
to back (the same two-in-ten robots that swing in a sprint); the rest have too little pull and end after one to three rounds with their wheels spent.

**What physics allows, and what would change it.** On end, without a straight: 3 to 4 rounds, and no firmware can make it more. With straights: any number
to the left, **if the pull at a crawl is what it is at speed**. That is the model's, and the firmware's own reading of the flown drives (full from 0.05 m/s
on); no flight has measured it at a crawl. Flight 13 does. What would change the number on end: reaction wheels with half as much inertia again make 5.4
rounds of 3.6; a weight on the right side makes the pull larger and the straights 3 s instead of 5 (one on the left, which the owner tried on flight 9,
makes them 11 s); the tyre's viscous loss as it turns is nearly all of the cost, so a harder or narrower tyre is the one change that could make a plain
circle last; a softer one only weakens the pull.

**Room and time.** 110,524 B of 112,128. The tick in which an arc is ordered at speed takes 2.91 ms under set 9 (2.87 under set 8): the limit of
`budget.py` and of 05-timing is 3.1 ms now, 62 % of the tick, decided here; SF-9 stops at 4.0 ms as before. Sets 0, 1 and 8 are 3.7.0's tick for tick.

## 6. Quiet while it stands, and 20 kHz (HW-5)

**The measure** (`LIVE_BATTERY=1 python algorithm/live/quiet.py`): the rows of the fast data, flown or simulated alike. "Standing" is every second in which the
drive wheel rolls at 2 counts a tick or less and the body turns slower than 12 °/s. Flown, flight 12, all eleven files: 112 s of standing, **a wheel above 50
for 9.7 % of it, A − B more than 15 from its own mean over 6 s for 12.7 %** (the owner's 13 %). Simulated, thirteen moves with standing after each, 24 robots
a world: 15 to 19 % and 1 to 2 %, under set 8 and set 9 alike.

**Where the wheels' time above 50 comes from** (the flown episodes, one by one; `quiet.py` and the black boxes agree):

| What | Flown | Why |
|---|---|---|
| After a turn | 10 of 13 episodes: wheels at 60 to 84, let down at 25 to 47 units/s of A + B, 0.4 to 2.4 s each | a half turn at 133 °/s costs 120 units and a full one 290 from top to bottom: the tyre takes 67 to 74 units a second whatever the rate, so **a slow turn is a dear turn** |
| Before a full turn | wheels wound up from 38 and 50 to 71 and 74 while it stood | the wind-up for the turn to come: 4.5 s of standing with A + B up to 168 (simulated) |
| The let-down itself | at a tenth of its speed whenever the drive wheel rolls faster than 2.4 counts a tick | a rolling tyre holds no twist (it is gone in 40 ms at 4 cm/s): let down then, the wheels turn the body, 15 °/s at full speed. The law is right to wait; the drive wheel is what does not stand |

**The drive wheel does not stand: it creeps against its belt.** Flown, file 00, standing: the command sits at +1,000 for three seconds while the wheel creeps
back at 3 counts a tick (4 cm/s), then at −900 while it creeps forward, and so on, every 6 to 12 s. That is stick and slip: the belt with its tension wheel
lets go only at 500 to 670 (10 kHz) or 900 to 1,000 (20 kHz). It is what "jagged standing" was, it is why the let-down waits, and it is one source of the
slow sway: A − B swings by 6 units every 2.8 s with the roll (0.14° either way) on top of a drift that follows the creeping. **Not mended in 3.8.0**: a law
for the belt's friction would be new behaviour for every second of standing, and the model has no such belt; flight 13 measures it (run A, standing for 40 s
at each rate in two blocks of 20 s, with the mend below).

**Tried and not kept.** The let-down at half its speed at least while a wheel is near 50 (set 9): no gain in the measure (15.6 to 18 % either way), and it
turns the body. Turning law 3 (260 °/s) does what no let-down can: a full turn costs 175 units from top to bottom for 290, takes 7 s with its wind-up and
let-down for 11, and no wheel stands above 50. **So flight 13's turns of 180° and more are flown under turning law 3**, and its rung "spins on the spot at
growing rate" measures the cost by rate; the firmware is unchanged here. **The goal of 2 % is not reached**: what is left needs the wind-up inside the turn and a drive that
stands, both for F30.

**20 kHz: why it stood rougher, and the mend.** One input of the drive's bridge is pulsed and the other is low (HW-5), so between two pulses the current
dies away. At a small command it does not flow on from pulse to pulse, and the same share of the voltage then makes less current the shorter the period
is: at 20 kHz about half as much again is needed for the same push near zero. Flown, all in file 00: the belt let go at 900 to 1,000 for 500 to 670, 0.27 m/s
took 2,112 for 1,920 (190 more: at speed the current flows on, and the difference is small), the robot "believed its drive at 0.6 to 0.9 of its strength",
and standing the command's spread was 804 for 517. A dead zone half as wide again is a law half as weak around zero. **3.8.0**: at 20 kHz the hardware
layer counts a command half as much again up to 512 and adds less and less beyond it (190 at 1,920), nothing from 6,000 on, so that the approved 7,000 and
7,200 are exactly those; at 10 kHz (`6B 00 0A`) nothing changes, and the law, the black box and the stops see the command as before. 44 bytes. It is
proved on the host only (`test_hal`); the simulated robot has no bridge. Flight 13's run A stands and drives at 20, 10, 10 and 20 kHz and says whether 20
now stands as 10 does; if not, `6B 00 0A` is the way back in mid-flight.

**Room.** 110,612 B of 112,128.

## 7. What the two agents proved

The owner's exception: "at most two adversarial agents, one attack each, once, when parts 1 to 5 are built. They read and simulate and change no file." Both ran
once, each on its own copy of the simulated firmware, 16 robots a case at least; neither changed a file. What follows is theirs, flown again here, and what
was done about it.

**Attack 1, the fence: six ways out, five closed.**

| Way out (set 9, simulated, before) | Cause | Now (`fence.py`, 32 robots a world) |
|---|---|---|
| **The stick, pressed again**: let go for 0.2 s as the fence acted, then forward: 16 of 16 outside, up to 4.6 m ahead (7.1 m under law 3, 8.3 m to the side), rolling on at 0.6 m/s while held | one released frame ended the fence's deafness while it still braked, and a braking fence judged nothing | the stick is heard again only once the fence is done (it stands at home, or the way home was given up): **0 of 32**, also 1 s after and to the side |
| **The link lost a second before the edge**: 17 and 16 of 32 outside by up to 20 cm | the link's hold stops gently (20 counts a tick per s), a quarter of the brake the fence counted on | with a landing told, a lost link stops as a drive that is ended does: **0 of 32** |
| **A heading more than 12° off**: the gyro's scale 0.3 % wrong, ten spins on the spot, two sprints: 5 to 12 of 32 outside sideways by up to 17 cm; 0.45 %: 41 cm; 1 %: 108 cm | the doubt of the heading ended at 12°, below what ten spins add by the fence's own rule | time takes the doubt to 12°, turning on top of it to 20°: **0 of 32 at 0.3 and at 0.45 %**; at 1 % 3 of 32 by up to 24 cm |
| **A drive ordered every 0.1 s after the fence acted**: 13 and 15 of 16 crept outside at 3 cm/s, up to 75 cm | each order ended the fence's way home | no drive by distance is taken while the fence brakes or brings the robot home: **0 of 32** |
| **`6C 0C 00` in a run took the fence away**: 13 and 14 of 16 outside by up to 117 cm | 0 meant "no fence" | a landing that was told is changed, never taken away, until power-off: **0 of 32** |
| Small: the plain sprint under set 9, 1 of 48 by 4 cm; the stick held back as the hands let go, 3 and 2 of 16 by up to 32 cm behind | the first is the fence's margin; the second is the start, before the robot has a home | **open** (behind is a wall, 5 cm beyond the fence) |

What held against it: 13,824 flights of rounds at radii 0 to 30 cm, both ways, from ten places and headings; limit runs of 26° and 22° at every edge; every dial; the
slalom's queue; pushes; "come home" asked outside; the stick's diagonals. Still known and open: a robot set down askew by 8° leaves the side by up to 16 cm (13
to 17 of 32), because the fence counts on 4°. **And the fence is narrower than the figures**: the agent found that it ends nearly every circle at its first arc
and 62 of 64 slaloms flown from the centre line, with sides of 0.60 m; with 5 m told either side all ten rounds went. Flight 13's plan is sized to that
(section 8 and `FLIGHT-13.md`).

**Attack 2, the stops and the new orders: five findings.**

| Finding (simulated) | What was done |
|---|---|
| **A direction seen for one tick left the arc it ended owed, and the robot then turned on the spot alone**: 16 of 16 under set 9 by 1,075 to 3,311° in 90 s; 14 of 14 under set 8, so 3.7.0 has it too. Held for 2 ticks or more it does not happen, and the app's frames are 10 ticks apart at least | set 9: what the turn made owed in the tick of a direction is dropped: 0 to 4° in the minute after (12 robots). **Set 8 still does it**: it is 3.7.0's tick for tick, and no frame of the app lasts one tick |
| **A drive whose arc goes in rounds had no end** when turns were ordered again every 20 s: 13 of 16 still in the same drive after 15 minutes | rounds have 300 s (`ROUNDS_MOST`), where any other drive has 30 |
| **Turns that arrive in one tick: only the last counts**, under both sets (as 3.7.0) | left: the app's frames are 50 ms apart; the plan says so |
| **A dial was taken in a drive by distance and on the way home**, where the rule says "standing between two moves" | refused there now (`control_dial`); `ladder.py` and the app's rungs set the speed's dial back only once the robot is home |
| **Set 8 was not 3.7.0's in an arc inside a limit run** (read by the agent, then flown here: 2 of 108 runs differed from tick 1,072 on, leaning up to 13.3°): part 4 had dropped the speed's reserve there for every set | the reserve is dropped for set 9 only; `same.py` has the agent's orders as a third list now (an arc inside a limit run, turns against an arc under way, rounds) and says "every one the same" |

What held against it: the stop key (motors off in 1 tick in every state, also in a round's straight), a robot shoved over (off in 16 of 16), grabbed (4.6 s at most,
both sets) and lifted (3.9 s at most, its own rough model); the dials' bounds with the motors off, every dial and value; a limit run's end by `69 00 00`, "come
home", the stick and the lost link within 0.3 to 1.4 s; the ninth waiting turn refused, and nothing turned later after "come home", a stop or a new start.
**By design, and said here for the owner**: the dials for the lean (11), the wheels' stops (4) and the command's ticks (2) move those stops without a limit run,
within the bounds of F28-LOG section 18, and stay through a stop and a new start until `6C FF FF`, the link's hold or power-off.

**Room after the agents' fixes.** 110,776 B of 112,128.

## 8. Flight 13: what its plan found in the fence, and the app

Flight 13's blocks were flown in simulation **with the landing told** before the plan was written (`algorithm/live/day13.py`: the orders as the app's pattern
sends them, waiting on the robot's own flags as the app does). The first table ended every circle, every slalom and every round at the fence. What was wrong,
and what was done:

| Found (SIMULATED) | Done |
|---|---|
| **Told one side after the other while it stood, the first frame alone was a landing with no room behind and beside**: the fence acted at once and refused the other three frames | there is a fence once all four sides were told (`fenced()`) |
| **In an arc the stopping way was twice and half as much again what the ride counts on**, and that is long while the robot is slow (the wheel's room is kept for standing up): 82 cm at 0.22 m/s, where it stands after 14. Every slalom ended at its first arc | under set 9 an arc's stopping way goes by its speed alone (`FENCE_ARC_A`, `FENCE_ARC_B`: 20 cm at 0.22 m/s, 69 cm at 0.5), also between two arcs of a path. A drive straight on keeps the ride's own way: with the speed's, 7 of 32 slow drives to the side were 6 cm out |
| **A circle at speed was judged as a brake straight out of it** (42 to 69 cm at 0.5 m/s): no circle fits a landing 1.2 m wide so | **an arc that goes round is a circle whose place is known** (CT-64 (f)): its radius by the speed it rolls at and the rate it turns at, no more than its plan's and a fifth; judged is where it will be every 60° of what it has left and, for an arc of less than a full circle, where it would stand once the arc is over. A full circle that reaches beyond **gets slow where it is, in its own circle**, and ends at a crawl; a shorter arc ends at once, while it still faces as it came (getting slow in it, 3 of 32 were 8 cm out at its end) |
| **Every straight of a round lay 16 to 18° across the line the rounds began on** (the body turns on after the straight is told): a track 60 cm wide | the straight is told early by 0.1 s of the turning rate (`ROUND_COASTS`): the track lies on its line |
| A round's straight at a crawl ran past home and on to the fence behind | the pattern begins the rounds 62 cm further ahead |
| The slalom with a radius of 30 cm ends 2 m ahead and 30 cm to the left, where the fence's doubt of the heading leaves 34 cm | the pattern's slalom has 20 cm |
| A circle on the middle line reaches 30 to 38 cm to one side, a circle's end at speed towards home needs up to 98 cm (a short drive brakes gently) | the pattern steps 16 cm to the side first and begins 125 cm ahead |
| **A first drive that has not read its own lean yet sprints at 0.21 m/s**, not 0.41 (1 robot of about 12, by when it was started; sets 8 and 9 alike) | left; run A's first legs are there for it |

**After that** (32 robots a block, two floors; the table is in [the plan](FLIGHT-13.md#1-predictions-first)): circles lean what they are told (12.3° of 12 to
the left in 26 of 32, 12.0° to the right in 19), the slalom comes through in 17 of 32, and **circles on end are ended by the fence after 1.6 rounds in every
robot**: the rounds' track is 1.4 m long, and 0.45 % of all that was turned is counted as doubt of the heading. No robot was outside the true landing in any
block. `fence.py` after these changes: none outside in 18 cases under sets 8 and 9 but the robot set down askew (4°: 1 or 2 of 32 by 2.4 cm; 8°: 12 to 18 of
32 by up to 17 cm), as before them. `same.py`: sets 0, 1 and 8 are 3.7.0's in 108 runs, every value.

**Not attacked**: the two agents had been used before these changes. The fence's new rule for a circle was flown in `fence.py`'s 18 cases and in flight 13's
blocks, not by an attacker.

**The app** ([decision 85](../development/decisions.md), row 36 of [APP-CHANGES](APP-CHANGES.md)): the frame `79 78 6C DD VV` (745 of its 65,536 arguments:
twelve rules within their bounds or as built, the landing's four sides, "every rule as built"), only as a step of a flight pattern made for 3.8.0 after a 3.8.0
was read in the same connection; the hold's set 9 (`67 01 09`); to 3.8.0 no set 2 to 7 and no `6A`; the wheels' stop above 155 in a limit run with 3.8.0; the
robot's notes 34 (the fence: said aloud, "The fence.", and written down; nothing is sent for it) and 35 (a dial); `Rolled` waits as long as its step says (an
arc in rounds takes minutes). **Flight 13's four runs** are `TestPattern.Flight13Day`; flight 12's stay in the list. The app's tests: 1,516 passed, with
`Flight13RehearsalTests` (every run whole in its twelve minutes on the app's own simulated robot, every frame one the app may send, the landing told in every
block). **A rung still counts as held in the app though the robot did not lean**: the flight's log decides by the recorded data.

**Room.** 111,884 B of 112,128: 244 free.
