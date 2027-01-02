# How the open firmware balances, drives and turns

Design of `core/attitude.c`, `core/control.c`, `core/control_zero.c` and `core/control_turn.c`: where the numbers come from, how much
they may be wrong, and what is not proven. Everything here is simulation and replay of recordings. **2.0.0 (bench day 5), 2.0.2 (bench day 6) and 2.0.3 (bench day 7) have run on the robot; 2.0.1 has not. 2.0.4 is 2.0.3's law, unchanged, with the fast data over Bluetooth (F4), and has not run there yet. 2.1.0 turns and drives in another way (S30), and has not run there either.**
The numbers of the table and of the later chapters are those of the session they name; the next chapter is the law as it is now.

| Question | Answer (simulated) |
|---|---|
| Does it stand? | Yes: all 15 plants of the data pack, 31 s each. Sway (standard deviation): about 0.1° sideways, 0.3° front to back |
| How robust? | Drive belt with the slack that was measured, 2000 robots with every plant number changed by up to 20 %, noise × 0.5 to 2, sensor up to 10 ms later than identified, balance point 2.5 to 3.6°, pushed both ways, driven, turned: **none fell with the belt; 9 never started** (their sensor was too noisy to settle). Of 10,000 fresh ones 5 fell, 39 never started *(S11)* |
| How hard may it be pushed? | Caught: a 0.1 s push of 370 °/s² sideways and 740 °/s² to the front (test M2) |
| A 360° turn? | Within 10° and 120 s, no reaction wheel above 60, on the nominal floor and on one that holds twice as much (test M9) |

Numbers: `python firmware/scripts/design_control.py` (derivation and margins) and `python firmware/scripts/monte_carlo.py`
([figures/monte-carlo.json](figures/monte-carlo.json)). The plant is the data pack's
([MODEL.md](../research/data-pack/model/MODEL.md)).

## 3.9.1: the knock, the owner's word, the ring, and set 11 (F32)

**Built, not flown** ([F32's log](history/F32-LOG.md), [flight 14's plan](FLIGHT-14.md), [CT-71 to CT-73](../firmware-spec/03-control.md)). Everything here is SIMULATED, in
whole runs of forty minutes where it says so.

- **Set 11** is the set after switch-on; `67 01 0A` is 3.9.0 tick for tick (`algorithm/live/same.py`). No stop differs from 3.9.0's.
- **Two readings of the real chip** (`core/attitude.c`, note 38): the most the accelerometer felt in a run, and how long the thermometer's raw reading stood still.
- **A knock, and a thermometer that stands** (`fence_step` in `core/control.c`, CT-71): three samples of four beyond 1.73 g in free flight put the fence's doubt to its far
  end; the robot comes home by the fence's own rule, stays and says so (note 39). A still block with the motors off or the owner's word forgives it.
- **A drive by distance is judged no further on than its own end and 10 cm** (`fence_over`): it ends by itself, and where is known.
- **The true place from the owner's keys** (`control_truth`, CT-72): command `6A` again; home moves, the body stands as it stood; a whole fix takes the fence's doubt back to
  the 4° of his hands; a fix that a bound cut does not, and says so (note 31, negative).
- **The ring** (`ring_steers` and its helpers in `core/control_turn.c`, CT-73): three full circles the same way while a drive rolls. Each tick the wheel's place is held against
  the circle and the course steered along it; the purse of A + B (with the faster wheel counted) says when to change direction through the middle, by an S of two half
  circles of half the radius, begun only within 10 cm of the rim. Below 30 cm there is no room for the S: the ring goes one way and leaves where it faces along the line it
  came on, its first round flown whole if half a round more fits. "Come home" waits for the place that faces home too, so that no ring is left facing a side. The app
  begins a ring below 30 cm facing home, after half a turn on the spot against its way, which winds the reaction wheels for it.

## 3.9.0: silk, and set 10 (F30)

**Built, not flown** ([F30's log](history/F30-LOG.md), [F30's plan for flight 14](history/FLIGHT-14-F30.md), [CT-67 to CT-70](../firmware-spec/03-control.md), [the algorithm's chapter](../ALGORITHM.md#390-the-doubt-by-its-cause-silk-circles-on-target-the-endless-eight-set-10-f30-not-flown)).
Everything here is SIMULATED, in whole runs of twelve minutes where it says so.

- **One slot of 220 KB** (bootloader 1.1): 85 KB are free, and what the tick runs through is built for speed again.
- **Set 10** is the set after switch-on; `67 01 09` is 3.8.0 tick for tick (`algorithm/live/same.py`). No stop differs from 3.8.0's.
- **The doubt of the heading by its cause** (`fence_step` in `core/control.c`, `attitude_zero_unsure` in `core/attitude.c`): 4° as set down, what the gyro's zero may have been
  off by so far (it follows the thermometer from the first run on), 0.45 % of the net turn, 0.03 % of all of it; 36° at most. It does not shrink while the robot stands.
- **Silk** (`core/control.c`, at the drive by distance): standing calmly within 6 cm of its mark it stays and the mark moves; beyond, it creeps.
- **An arc's rate comes off over the time its lean needs to stand up** (`arc_out` in `core/control_turn.c`); a limit run's arc keeps 6 counts a tick below the top, not 12.
- **The endless eight** (`eight_next`, `eight_steers` in `core/control_turn.c`): three full circles asked in turn; each circle homes on the crossing; the lean grows half a
  degree a lap; the purse's middle moves where a circle begins; it ends by itself at a crossing when the purse has no room.

## 3.8.0: the fence, and set 9 (F29)

**Built, not flown** ([F29's log](history/F29-LOG.md), [flight 13's plan](history/FLIGHT-13.md), [CT-63 to CT-66](../firmware-spec/03-control.md), [the algorithm's chapter](../ALGORITHM.md#380-the-fence-lean-by-the-speed-that-is-left-circles-that-lean-rounds-set-9-f29-flown-on-flight-13)).
Everything here is SIMULATED, on the worlds with the battery and the motor's flown top.

- **The fence** (`fence_step` in `core/control.c`; every set). The landing is told by four dials; there is a fence once all four were told. Every tick: where would the wheel
  stand if it braked now, with 5 cm, the heading's doubt (4° as set down, more with time and with every degree turned, 20° at most), 3 % of the way and 8 cm for every hit and 5
  for every fall counted in? Beyond: what is under way ends, the robot brakes, stands and comes home; outside it moves only inwards. An arc that goes round is judged as a circle,
  every 60° of what it has left; a full circle gets slow in itself before it is ended. 18 ways out, 32 robots each, two floors, sets 8 and 9: none outside.
- **Set 9** is the set after switch-on; `67 01 08` is 3.7.0 tick for tick. It has no gentle minute (a strike is forgiven after 4 s); plans its lean by what the motor's true top
  leaves above the speed it rolls at (`top9`: the drive's strength, the battery under load, what the wheel has shown), with 7,000 while the plan leans; makes the lean a limit
  run's arc is told by a tighter circle that gets faster; lets turn orders in a drive wait (eight); and flies an arc of two rounds or more as half rounds with straights at a crawl.
- **Rules as dials** (`control_dial`; `6C DD VV`): twelve numbers within bounds, RAM only, taken standing.
- **In a limit run under set 9**: the command up to 7,200, the stop for a drive at its limit after 200 ticks, the reaction wheels' stop at 150 at once and 135 for 0.5 s.
- **20 kHz** (`hal`, HW-5): a command counts half as much again up to 512 and less and less more beyond it, nothing more from 6,000 on, so that a small command pushes as it does at 10 kHz. Proved on the host only.
- **Not reached**: a quiet stand (a wheel above 50 for 9.7 % of the standing time, flown on flight 12; nothing changed); ten circles on end on the owner's landing (the fence
  ends the rounds after 1.6); circles to the right as good as to the left.

## 3.7.0: lean as the way to move (F28)

3.6.0 with fewer sets and one new one, **8, the set after switch-on** ([CT-57 to CT-62](../firmware-spec/03-control.md), [PR-33 to PR-36](../firmware-spec/02-protocol.md), [SF-1](../firmware-spec/04-safety.md)): set 7 with a plan
that leans. **Sets 5 and 7 are 3.6.0's tick for tick** (`python algorithm/live/same.py`: 24 runs, every value of every tick), so `67 01 07` is flight 11's robot again without a write and `67 01 05` flight 10's. Sets 2, 3, 4 and 6,
the lab's pairs and its tuning and command `68` are gone; sets 0 and 1, the old law, stay, because the guard hands the robot to it. Not flown.

**Lean as the way to move.** A lean held still is an acceleration, 0.113 m/s² a degree, and there is no other way to speed up. Set 7 planned a speed and seldom leant more than a degree on flight 11; set 8 plans the lean. Every start,
stop and reversal leans to 10.5° (the owner's bound is 12), a reversal is one lean through zero and not a stop and a start. Simulated, 48 robots, flight 10's and flight 11's drive: the hard stop from 0.5 m/s stands in 0.73 and
0.69 s leaning 9.9 and 9.8° (set 7: 0.77 and 0.74 s at 8°); from 0.6 m/s backward to 0.45 forward takes 1.26 and 1.21 s in one lean (set 7: 1.85 and 1.79 in two).

**The guard judges the body against the plan.** On flight 11 the old law took the robot back in every fast leg: a planned lean coming on looks like a swing to a guard that counts about zero. Set 8's guard counts half swings of the
body's rate beside the plan's that do not die away. Simulated, 192 runs a set: taken back 10 times for 51, fell once for 4 times.

**Arcs lean into their circle.** The lean that costs the reaction wheels nothing in a circle is the one its speed gives, `tan φ = v²/(gR)`. An arc may lean 12° and speeds up while it turns, by what A − B is paying, up to 0.61 m/s.
Simulated: the eight leans 11.6° in the middle of its curves (set 7: 7.3), circles 10 to 10.6° (6.7). In arcs set 8 still falls where set 7 does not: once or twice in the proof's 384 runs for none (as first built, with flight 10's numbers, 12 of 384 for 4).
**What a cut arc leaves shortens the next arc the other way round**, so that a slalom ends where its orders add up to.

**The limit run** (`69`; the owner's approval). Only while it is told: the robot's lean stop is at 30° front to back and 25° sideways, the plan leans by the degrees the frame gives (to 26° front to back, 22° into an arc) and may count on
7,000 of the command, and on the spot the robot tips itself sideways by a told angle and catches itself. Its plan is over at `69 00 00`, at "come home", in the link's hold, on a direction, at the end of the run and at any stop, and its wide stops within 3 s of that. Simulated, what ends a hard stop there is the wheel-speed stop:
leaning q degrees first runs the wheel 2.5 counts a tick the other way for each degree.

**The truth, blended in** (`6A`): a place and a heading from outside (a camera) move home by a hundredth of the difference in every tick, at most 20 cm and 15° a fix and 40 cm and 45° a run. **The drive at 20 kHz** (`6B` switches to 10 and back), above
what people hear. **The driver takes 7,000**: 3.6.0's cut every command at 6,000, so flight 11 never had the 7,000 approved for the catch. **The fast data carry leans to 40.9°.**

**A shove is no wheel in the air** ([SF-21](../firmware-spec/04-safety.md); the owner, F9: the rule is not sacred). Shoved front to back, the body tips while the wheel runs after it, and for the first tenths of a second the pitch rate shows the shove and not the wheel's answer: the rule for a drive wheel without hold switched the motors off 0.13 s into every simulated catch of a shove from 120 °/s on. Under set 8 it waits while the body falls off its plan (6.6 /s times the lean plus the rate, both against the plan, 40 °/s or more), for half a second of falling in all: the wait is a purse that a falling tick takes two from and every second other tick gives one back, so that a body swung to and fro in the hands has spent it after about a second. The fitted robot then catches 202 °/s standing (113 before; any law could catch 260): [the catch map](../ALGORITHM.md#the-catch-map). A robot lifted or clamped and held still does not fall off its plan and is stopped as before. **One swung to and fro in the hands is stopped later, and by the wheel-speed stops or the lean stop**: lifted, after 0.8 to 1.3 s in the middle and 3.6 at most (set 7: 0.2 and 0.8; of 1,200 simulated runs the last after 5.4 s); held softly on the floor, after 2 to 2.6 s (set 7: 1 to 1.6). Space before it is lifted; `67 01 07` is the rule as it was.

**The build.** 110,944 bytes of 112,128; the longest tick 2.81 ms of 2.9 (the one in which an arc is ordered at speed; the limit was 2.6 until 3.6.0): [BUDGET.md](BUDGET.md). The numbers, what was tried and left out, and what is not done: [F28's log](history/F28-LOG.md).

## 3.6.0: room to catch itself (F27)

3.5.0 and one more set of the hold, **7, the set after switch-on** ([CT-53, CT-54 and CT-55](../firmware-spec/03-control.md), [PR-32](../firmware-spec/02-protocol.md)): set 6 with three differences. Sets 0 to 6 are 3.5.0's tick for tick
once they are told (`python algorithm/live/same.py`: 84 runs, every value of every tick), so `67 01 05` is flight 10's robot again without a write. Not flown.

**Room to catch itself.** Both speed falls of flight 10 were the same: at the end of a slalom arc the plan sped up at 0.4 m/s, the body tipped 4 to 5° forward, the command stood at 6,000 and the wheel could not get under it. A
body that leans q and tips at r is caught only if the wheel can still gain `dv = (w q + r)(1 + w tau) / c`: 0.21 m/s for 4° and 15 °/s (`python algorithm/room.py`). 3.5.0 planned 0.51 m/s on a robot whose wheel reaches 0.64
at 6,000: 0.13 m/s of room. Set 7 plans the top speed from what the wheel reaches at **7,000 PWM, which only a catch may use** (the owner's approval), less that dv: 0.55 m/s; a plan gains speed only as fast as the room above it
allows, and a brake begins only as hard as the wheel can run ahead for. Simulated with flight 10's numbers (the drive at 146 ms), 24 robots, 120 slaloms and curves a set: set 5 falls 5 times, set 7 not once.

**Which way is forward.** Three causes, each simulated alone: the line that followed the gyro's bias while the robot balanced (with a gyro that warms it made the heading worse than no line at all); two scales for one sensor (told
+15 to the left and 0 to the right, flight 10's second long run ends 11° off by that alone); and the heading's sum with the motors off, which loses the turn about the axle (rolled onto its side, turned by 50° and stood up, 3.5.0
says 1.5°, set 7 50.2°). Set 7 learns nothing about that bias while it balances, takes it from the rests and lets it go with the sensor's temperature, uses one scale both ways, and with the motors off turns a direction of the room
with the body. Simulated, 32 robots, a gyro that warms by 4° in the run, six knocks, the two scales of flight 10, the second run of the day: after flight 10's run A set 5 is 69° off in the middle and set 7 6°; after flight 11's
run A, which turns as far left as right, 35° and 3.5°. **The first run after switch-on is not mended** (43°): there is one rest before it and so no slope.

**The law in every arc.** An arc asked while the drive still speeds up waits for the law's 0.2 m/s; an arc cut by the next order is made up in that order; a full circle stays with the rules. Simulated, 24 robots a judge, arcs that
end within 4° in 100, set 5 against set 7: with flight 10's numbers the slalom 92 against 96, with a push 70 against 94, quarter curves 93, 89 and 90 against 94, 96 and 96; on the model before 94, 72, 94, 93 and 97 against 99,
98, 100, 97 and 97. The slalom asked early with every arc cut: its four arcs' sum is off by 57° under set 5 and 1.3° under set 7 (nine in ten within 10°: the goal of 4° is not met there). The eight and the circles are no better.

**A wheel that stands in a swing is no wall** (CT-56). A brisk start and a catch throw the body into the drive; it swings back, the wheel stands at the swing's turn while the body tips at 30 °/s, and the rule for a wall (a wheel behind its plan and a jolt, for 0.15 s) fired although the motor pulled the other way. The gentle answer to a wall then let the body fall: all three falls of set 7 in flight 11's 192 simulated long runs. Under set 7 the jolt counts only while the motor works towards what holds the wheel. Real walls, 192 simulated runs: felt as before, run for run.

**The build.** 112,076 bytes of 112,128: the table of sets lost the fields that were the same in every row, and the attitude filter is built small. The longest tick: [BUDGET.md](BUDGET.md). The numbers and what is not done: [F27's log](history/F27-LOG.md).

## 3.5.0: arcs under the law (F26)

3.4.0 and one more set of the hold, **6: set 5 with its arcs steered by a plan and a law** ([CT-52](../firmware-spec/03-control.md), [PR-31](../firmware-spec/02-protocol.md)). **Set 5 is still the set after switch-on**;
`67 01 06` chooses set 6, and sets 0 to 5 are 3.4.0's tick for tick (`python algorithm/live/same.py`). ALGORITHM.md said that a law for the heading needs a planner and no feedback. Half of that was wrong: a feedback
does work on everything the motors can reach, once the one sum they cannot change (chapter 6's tie) is taken out of it and booked on A + B (`python algorithm/turn.py`: on the model's own equations with the sliding tyre,
60 robots a case with every number up to 20 % off, the slalom and quarter curves at 0.30 to 0.50 m/s, with and without a push of 30 °/s: every arc within 4°, no fall). The planner is still needed, for what is left
in the wheels: it prices an arc before it begins and slows or cuts it.

Simulated on the firmware itself, 32 robots on each of the two judges, set 5 against set 6, arcs that end within 4° in 100: the slalom 94 and 95 against 100 and 96; the slalom with a push in every lap 72 and 70
against 99 and 94; quarter curves of 20 cm 96 and 94 against 100 and 99, of 15 cm 94 and 89 against 97 and 100, with a push 97 and 93 against 98 and 97. Flight 9's slalom at speed scores 79 and 78 against 97 and 97.
**Not better: full circles.** A circle of 15 cm costs 260 to 400 units of A + B by its speed and the wheels have 110 to 160 from rest, so set 6 cuts it to about 150° before it begins where set 5 runs into its wheels after about 275°; the
eight scores 72 and 70 against 74 and 76. **Worse: falls in the fast eight** on the second judge, 5 of 48 against 1, which is why set 6 is a choice and not the set after switch-on. Not flown.

**The build.** Set 6 did not fit: 114,460 bytes for a slot of 112,128. The parts of the firmware that a balancing tick spends little time in are now built without copies of functions (`build_target.py`, `QUICK`): 110 kB,
and the longest tick is estimated at 2.56 ms for 2.48 (the budget is 2.6 ms now, [05-timing](../firmware-spec/05-timing.md); SF-9 is not changed). Sets 0, 2 and 3 are still there. The numbers and what is not done: [F26's log](history/F26-LOG.md).

## 3.4.0: the robot rides (F25)

3.3.0 and one more set of the hold, **5: set 4 with a plan for the speed that brakes** ([CT-51](../firmware-spec/03-control.md), [PR-30](../firmware-spec/02-protocol.md)); **it is the set after switch-on**, and sets 0 to 4 are
3.3.0's tick for tick (`python algorithm/live/same.py`), so `67 01 04` goes back without a write. On flight 9 a leg of 1.46 m sped up in 1.3 s and braked for 3.2 s at 1° of lean: the end of a drive let the stick go, and a released
stick's plan came down at 16 counts a tick a second behind a leash. Set 5 brakes every plan at 80 (8.9° planned), ends a drive by its stopping distance, and tells the law the lean as it is to come on: its rate, the wheel's speed
that makes that rate, and what the motor needs for it. It reads its own lean for an acceleration in every change of speed (within 30 % of the computed one, note 29) and drives as set 4 until the first reading. The robot's own
tilt stop is 20° front to back while it brakes, 15° otherwise ([SF-1](../firmware-spec/04-safety.md)). Simulated, 100 robots on each of the two judges: the leg in 3.9 and 4.2 s for 6.4 and 6.1, 0.50 m/s to standing in 0.60 s for
0.9, at most 0.56 m/s. Not flown.

**Turning is still under the old rules**, three of them mended in set 5: an arc's course ends 0.08 s of its rate early, so that the rate that is left carries the body onto its heading and not past it; the asked radius
is taken at once; and a drive brakes hard once its arc is over. Simulated, 32 robots on each judge, set 4 against set 5: arcs of the slalom that end within 4° 47 and 41 in 100 against 97 and 92, the slalom's score
78 and 78 against 94 and 89, curves 88 and 86 against 96 and 94, an asked 20 cm driven at 28 to 33 cm against 15 to 21. Not better: the eight (77 and 80 against 70 and 69) and full circles, which the wheels still
cut short. The numbers and what is not done: [F25's log](history/F25-LOG.md).

## 3.3.0: the robot always answers (F24)

3.2.0 and one more set of the hold, **4: the same algorithm, but every order is taken in its tick** ([CT-50](../firmware-spec/03-control.md), [PR-29](../firmware-spec/02-protocol.md)); sets 0 to 3 are unchanged, and set 1 is still the one after switch-on.
Where the other sets wait for a course, for calm wheels or for a sticking wheel, set 4 moves: it leans into the start, steers onto its course as it rolls, turns with what the wheels have and makes the rest as they allow. The newest order wins, also in the
middle of another. Forward held keeps its speed (the leash is gone); how fast it may go is what the motors have left, from the calculated edge of falling ([ALGORITHM.md](../ALGORITHM.md), chapter 6). What an arc's wheels cannot pay for is made on the spot after the drive.
The guard hands the robot to the old law when it swings to and fro, not at a shove. Simulated: 96 of 100 random orders done right for 60, and rougher while it drives. Every rule with its trial: [F24-LOG](history/F24-LOG.md).

**The black box** has 24 bytes a tick now: the three gyro rates and the accelerations asked of both reaction wheels in every one; fast drives, arcs, hard stops and pushes go first. **The longest tick** is 2.47 ms, every set measured ([BUDGET](BUDGET.md)).

## 3.2.0: the algorithm (F23)

3.1.2 with **one law computed from a model of the robot** beside the rules set by hand: [ALGORITHM.md](../ALGORITHM.md) is the whole of it, for a student, and
`python scripts/verify_algorithm.py` its proof. In the firmware it is the hold's sets 2 and 3 ([CT-47](../firmware-spec/03-control.md)); the old law is sets 0 and 1, and
set 1 is still the one after switch-on. The lab decides between them in flight, in pairs, and then tunes the winner ([CT-48](../firmware-spec/03-control.md),
[PR-28](../firmware-spec/02-protocol.md)). The law is computed for a drive halfway (in ratio) between the two that were identified, 80 and 15 ms, and is stable on
both. Simulated on the new model the algorithm stands with a sixth of the old law's jagged seconds, with the fitted drive, with play in it (on which the old law stands as roughly as it flew) and with a
quick one; on the model the project had before it is as rough as the old law, and its guard hands the robot back in half the runs. Which model is right is the flight's question ([F23-LOG](history/F23-LOG.md)). The longest step is 2.49 ms ([BUDGET](BUDGET.md)).

Two things changed for the old law too. **A drive in which an arc is expected sets out wound for it** ([CT-49](../firmware-spec/03-control.md)): A + B up before a left
arc and down before a right one, because a degree of turning has a price in A + B that no command changes (ALGORITHM.md, chapters 6 and 8); simulated, a circle then
turns 350 to 356° of 360 where 3.1.2's turned 286. And **the lab's sets are four, not seven**: the five that lost on flight 8 are out, for the algorithm's space.
**Known and not mended**: lifted under the algorithm, the motors go off later than under the old law (simulated, grabbed or lifted: up to 4.5 s for 2.9 s; [Q78](../../firmware/QUESTIONS.md)).

## 3.1.2: what it does differently (F22)

3.1.1 after flight 8 ([F22-LOG](history/F22-LOG.md); the plan it flies: [FLIGHT-9](history/FLIGHT-9.md)). **Quiet in a turn's quiet phases**: the firm hold only while the body
sweeps, and set 1, the hum, after switch-on. **It knows that it pulls to the left** ([CT-45](../firmware-spec/03-control.md)): fed forward, learned in each drive, told by note 24; a drive sets out
with its wheels wound to the other side and stops before they are full, so the sprint no longer swerves. **It finds a balance point up to 4.5° away by itself**
(CT-46), for a weight on one side. **Curves** (CT-42): they begin when it rolls, keep the speed they began with (0.41 m/s at most), slow down when the motor's command nears
its limit, and end at the angle asked for. Simulated only; the numbers are in the log.

## 3.1.1: what it does differently (F21)

3.1.0 with two simple laws for a wheel that stands, as sets of the lab ([F21-LOG](history/F21-LOG.md), [CT-40](../firmware-spec/03-control.md)): **the hum** (+400 and
-400 PWM in turn, so that the wheel never quite sticks) and **simple** (the law's push plus at most 300 PWM more the same way; no kick, no growing push, no
belt take-up). Set 0 after switch-on is 3.1.0's. Chief of staff's test, 20 robots, laps and turns, seconds that shake while standing: 46 % for set 0, 36 with
the hum, 31 simple, 32 both; quarter turns clean 80, 83, 75, 78 %; whole 38 or 39 of 40 each. The robot decides in the lab. An arc of 45 cm is taken with none before it.

## 3.1.0: what it does differently (F20)

3.0.0 after flight 7 ("jagged front to back, too slow, it must stop to turn, the spins were terrible"; [F20-LOG](history/F20-LOG.md); the plan it flies:
[FLIGHT-8](history/FLIGHT-8.md)). The simulation was wrong about the shake, so none of its numbers was polished there: it showed only that each thing
works at all (`python firmware/scripts/f20.py`), and the robot decides in flight. The rules: [CT-40 to CT-44](../firmware-spec/03-control.md),
[PR-27](../firmware-spec/02-protocol.md), [SF-5](../firmware-spec/04-safety.md).

| | 3.0.0 | 3.1.0 |
|---|---|---|
| a wheel that stands | the firm hold everywhere: five times the hold beyond 2 mm, a kick that grows at once | **the firm hold only in a turn**, 2.9.4's quiet stand otherwise; six sets that can be switched in flight (`67 01 SS`) |
| which set is right | chosen in simulation | **the lab** (`67 00 PP`): each set twice in one run, scored by the robot's own shake, sway and rolling; it keeps the best |
| data for the next model | what a flight happens to show | twelve known pushes on three axes, and six rounds of random orders for lean, speed and turn |
| a turn in a drive | stop, turn on the spot, drive on | **an arc**: it leans (up to 11°) and goes round a circle of 60, 30 or 15 cm, or of 12 to 60 cm step by step (`67 02 RR`) |
| ten spins | ten turns on the spot, each with its stop | one arc of ten circles of 15 cm under the sprint: as many of them as its wheels pay for |
| the fastest drive | 25 counts a tick, 0.33 m/s | the sprint (driving law 3): **38, 0.5 m/s**; SF-5 at 52 and 70 (3.7.0, in a limit run: 70 and 95) |
| the fastest turn on the spot | 140 °/s | turning law 3: **260 °/s** |
| the tilt in a curve | the filter takes the lean for upright (0.8° of pitch in a simulated circle) | v ω / g is taken out of the sideways force |

## 3.0.0: what it does differently (F19)

2.9.4 made for the belt with its tension wheel, which is the robot since flight 6 ([F19-LOG](history/F19-LOG.md); the plan it flies: [FLIGHT-7](history/FLIGHT-7.md)). The
numbers are simulated on the model's tight belt (`motion.TIGHT`, the second fit of F19: the floor holds the standing wheel, as flight 6's fast data shows
it), 64 robots no choice was made on, the same for both versions, 2.9.4 told a slack of 1.0 count as on flight 6 and 3.0.0 told nothing. **3.0.0 has not
run on the robot.** The rules: [CT-38 and CT-39](../firmware-spec/03-control.md), [SF-5](../firmware-spec/04-safety.md).

- **Nothing is told it by hand** (CT-38). The slack on page 6 is built in at 1.0 count and is only where the law's belief begins. A motor that stands
  for 35 ms under the push across the gap has the belt against it: the belief comes down. Told 8.5 on the tight belt (flight 6's two falls): 44 of 48
  runs whole (2.9.2: 9 of 32). Note 14 tells what it believes.
- **A push at a wheel that stands grows at once**, by 30 PWM in every tick; a kick may be up to 2.0 times gain 9 (1.6). Stronger was built first and
  taken back: on a wheel the floor holds it shook.
- **On a taut belt it holds its place 5 times as firmly** while it stands and turns, beyond 2 mm of it, and its speed 1.2 times. The drive wheel's way
  in a half turn: 1.1 cm, 9 in 10 within 2.6 (2.9.4: 1.3 and 4.4); in a quarter turn 0.8 and 2.0 (0.8 and 2.1). The catch out of the hands rolls
  2.5 cm (3.2).
- **Faster**: the dash and the runs plan 25 counts a tick, 0.33 m/s (21.5, 0.29). SF-5 stops at 38 for 100 ticks and 55 for 10 (25 and 40). On legs of
  83 cm nine drives in ten reach 0.28 m/s (0.27; the faster laps 0.31); on legs of 1.46 m a plan of 28 or 31 reaches 0.37 and 0.38.
- **A plan waits for its wheel** (CT-39), from 6 counts a tick ahead; **a wheel that sticks for a moment is no wall** (CT-23's effort rule: 80 ms and
  800 PWM for 40 and 500; of 512 runs with drives 8 fall for 51); **the trim sideways follows the floor by up to 2.2°** (1.5).

Flight 4's four runs, 256 a version: whole 239 (2.9.4: 219), fell 10 (20); half turns clean 72 in 100 (59); a drive waits more than a second in 16
of 100 (22); six laps take 252 s (260). Flight 7's seven runs: 424 of 448 whole.

**The price, and what is not reached**: quarter turns are clean 78 times in 100 (2.9.4: 85), and 1.1 % of the seconds shake (0.6): both are the firm
hold's price (without it, `SLACK_TAUT 0`: 88 in 100 and a third of the shake in the turns run, but in runs with drives the wheel's way in a turn is
4.1 cm for 2.3 and fewer runs are whole). "The eight" still ends early in 1 run of 6: a wheel behind its plan is taken for a wall by CT-23's second rule. A full turn
is still several movements (ten spins take 155 s). **The model is not to be believed about turns yet**: it has 2.9.4's quarter turns clean 85 times in
100, and 14 of 32 flew. On a slack belt told 8.5 the law is 2.9.4's; told nothing there it stands and shakes.

## 2.9.4: what it does differently (F18)

2.9.3 with soft turns ([F18-LOG](history/F18-LOG.md)). The numbers are simulated (`campaign17.py`: 1,920 flights a version on robots no choice was made
on, **every version with the same perfect gyro**). **2.9.4 has not run on the robot.** The rules: [CT-35 and CT-36](../firmware-spec/03-control.md).

- **A half turn is one soft movement** (CT-35). Its wheels come down inside it only as far as the drive after it sets out with: 55 of A + B on the
  side a drive forward winds them further, 75 on the other; further only while the body stands beyond its course. It goes at most 3° beyond. Half
  turns clean: 69 in 100 (2.9.3: 33, 2.9.2: 76), in 3.3 s (4.9, 3.2).
- **Nothing is wound up before a sweep the wheels can pay for**, and a sweep is planned at most 4.5° beyond. Quarter turns the same way clean: 79
  in 100 (70, 79).
- **The last small sweep follows only a turn of more than 270°** (CT-36). Within 1° at 45, 90, 180 and 360°: 77, 68, 59 and 60 in 100 (2.9.3: 82, 71,
  60, 64; 2.9.2: 77, 68, 52, 46).
- **A drive by distance sets out with up to 60 and 85 of A + B** (2.9.3: 25 and 70). It waits more than a second in 15 of 100 (16, 44).

**The price**: a little exactness against 2.9.3, and 1.5 % of the seconds shake for 1.0, in laps and at the wall. Falls 2.0 in 100 (2.2, 1.6).
**Not proven**: all of it on the robot, as for 2.9.3.

## 2.9.3: what it does differently (F17)

**Built, never flown; 2.9.4 contains it.** Corrected in F18: the numbers for exact turns below compare 2.9.2 with a gyro that is off against 2.9.3
with a calibrated one, so they are the calibration's above all. With the same gyro 2.9.3's turns are hardly more exact than 2.9.2's and rougher.

Made from flight 5 ([F17-LOG](history/F17-LOG.md)); the base is 2.9.2, and the balance, the start, home, the wall and every stop are 2.9.2's. The numbers
are simulated (`campaign17.py`: 2,560 flights a version on robots no choice was made on, each with a gyro whose scale is off by up to 3 %).
**2.9.3 has not run on the robot.** The rules: [CT-33 to CT-37](../firmware-spec/03-control.md), [PR-26](../firmware-spec/02-protocol.md) and
[SF-6](../firmware-spec/04-safety.md).

- **The gyro's scale can be told** (CT-33; command `66`). Two signed bytes, to the left and to the right, in steps of 1/4000; RAM only; taken
  with the motors off. The rate about the vertical is multiplied by it before it becomes heading. Note 13 says at each start which scale the run
  flies with. Nothing aboard can see the scale: a half turn with a gyro 1.5 % off ends 2.7° off in truth and on course by its own count.
- **The way round** (CT-34). A half turn goes round the way its wheels pay for only with a scale that was told; without, the way it was asked,
  so that laps asked left and right in turn lay their legs askew to either side in turn. Six laps out and back with the scale off by up to 3 %:
  the last one ends 20.6 cm beside its line with 2.9.2, 1.3 cm without a calibration and 1.9 cm with one.
- **Every move leaves the wheels ready for the next** (CT-35). A half turn lets its wheels down inside the turn, to 10 of A + B on the side a
  drive forward winds them further and to 50 on the other. A drive by distance sets out with up to 25 and 70, lets more than that down at 50 units
  a second (16), and does not wait to face its course if it is less than 8° off. A drive waits more than a second in 18 of 100 where it was 50.
- **A turn is over when its wheels are down** (CT-36). The let-down goes on until they are, as long as the body is left no more than 4° short;
  then one small sweep, planned exact, makes the last degrees. Before its first sweep a turn winds its wheels up only as far as turns the body 1°
  the wrong way (a half turn: all it needs), and goes up to 8° beyond instead (4.5), from where the let-down brings it back. The true error half
  a second after "over", with the gyro calibrated: 0.4, 0.6, 0.8 and 0.8° at 45, 90, 180 and 360°; within 1° in 82, 73, 61 and 57 of 100. (2.9.2,
  whose gyro cannot be calibrated: 0.8, 1.5, 2.7, 5.6° and 61, 33, 17, 5; with the same perfect gyro 77, 68, 52 and 46.) A half turn takes 4.9 s (3.3).
- **A fast swing front to back is answered with less** (CT-37). The pitch rate's fast part is watched; when it has changed its side beyond 8 °/s
  three times within 0.3 s, the law's answer to leaning and tipping is cut, by up to 40 %. A push or a catch changes it once or twice; the swing
  of flights 4 and 5 (9 times a second, while the wheel creeps) 18 times a second.
- **A drive that loses its link stops firmly** (SF-6). Its plan slows at 20 counts a tick per second (10) and stands for half a second after it
  has come down. The black box keeps that second (kind 7).

**Not proven**: all of it. The model has neither the swing nor the long catch nor the creep after a lost link, so it cannot judge their mends;
the turns' exactness rests on the model's tyre; the real gyro's scale is not known until it is calibrated. The catch is unchanged (3.9 cm
simulated, 11.8 flown), and a wall run is 3 in 100 worse.

## 2.9.2: what it does differently (F16)

Made for the owner's decision of 2026-12-27 that the reaction wheels' stops go up by 20 ([F16-LOG](history/F16-LOG.md)); the base is 2.9.1, and the shake's
mend, the lost link, home, the wall and every stop but SF-3 are 2.9.1's, line for line. The numbers are simulated (`campaign14.py`: 2,640 flights
on robots no choice was made on). 2.9.2 has not run on the robot. The rules: [CT-30 to CT-32](../firmware-spec/03-control.md) and
[SF-3](../firmware-spec/04-safety.md).

- **The stops, and the balance's reserve** (SF-3). A reaction wheel at 110 for 1 s, at 120 for 0.5 s or at 130 at once ends the run (90, 100, 110).
  The balance law asks a wheel for less from 100 on and for nothing more at 115 (80 and 95): the last units before the first stop are the balance's,
  and no turn or drive plans into them.
- **A turn uses the room** (CT-30; turning laws 1 to 3). A wheel is wound to 90 (70), a sweep is planned so that no wheel passes 96 (76), and a turn
  may leave 78 in each (58). A sweep's cost begins at 0.87 of what the tyre's fit says, because a standing quarter turn cost 96 of A + B on flight 4
  and not 77, and it is learnt for each direction by itself. Quarter turns clean: 77 in a hundred become 89.
- **A half turn goes round the way its wheels can pay for** (CT-31). Half a turn to the left and half a turn to the right end facing the same way.
  The law takes the side on which the wheels have room, and the next half turn the other, so that what the asked turns add up to stays within half
  a turn (a gyro's scale error cannot add up). The app's order is unchanged: it asks for ±180° and waits until the turn is over. Half turns done
  in 3 s: 56 and 38 in a hundred (left and right) become 92 and 92; 42 in a hundred go the other way round.
- **A drive sets out with fuller wheels** (CT-30; driving laws 1 to 3). It steers with a wheel up to 76 (66), and a drive by distance sets out
  with up to 75 of A + B (55). Half of the room on purpose: with all of it (95) the laps were a tenth faster and twice as many ended in a fall at
  the wall at their far end. The marks from which a dash makes its wheels ready are not higher: the way home missed with them (test M22).
- **The trim after a raise** (CT-32). For some seconds after it is raised the robot balances 0.7 to 0.9° behind where it balances later, the more
  the faster it was raised ([the finding](../research/data-pack/results/catch-apart.md)); a law that stands it at the stored point lets the wheel
  roll 5 to 6 cm until the trim has learnt that. The trim now begins behind by 0.027° for every °/s of the raise (1.2° at most), and for the first
  3 s of a run, while the robot does not turn, it learns three times as fast from the wheel's roll. The catch: 5.2 cm become 3.4.
  The target of 3 cm is not reached.

**Not proven**: everything above 80 units. Between 80 and 113 the motors were recorded for 78 ticks, above 113 never
([wheels-high.md](../research/data-pack/results/wheels-high.md)); the campaign flies it with motors 15 and 40 % weaker there, and 2.9.2 keeps its
gain with both. Why the robot balances behind after a raise is not known.

## 2.9.1: what it does differently (F14)

Made from flight 4's data ([F14-LOG](history/F14-LOG.md)); the base is 2.9.0, and the turning law, the catch, home, the wall and every stop but SF-6 are
2.9.0's, line for line. The numbers are simulated (`campaign14.py`: 4,320 flights on robots no choice was made on). 2.9.1 has not run on the robot.
The rules: [CT-29](../firmware-spec/03-control.md) and [SF-6](../firmware-spec/04-safety.md).

- **A crossing of the belt's slack that goes to and fro comes on gently** (CT-29). The shake of flights 1 to 4 (11 to 16 Hz front to back, 16 % of
  flight 4's seconds) is a relay: any push above 130 PWM towards the loose side sends the motor across the gap with 528 PWM and more, at once; the
  body feels the motor start, tips the other way, the law asks the other way 6 to 10 ticks later, and the motor is sent back as hard. The law now
  counts its crossings to and fro, each forgotten with a time constant of half a second. Above six, and for 3 s after, the crossing's command rises
  by 120 PWM a tick. A stand that does not shake keeps the hard crossing and its tight wheel, which the turns need (a crossing that is always gentle
  costs 13 clean quarter turns in a hundred). Within 20 s of a wall that was felt the crossing stays hard: it is what catches the body there, and the
  shake at a wall is as it was. Seconds that shake: 2.2 % where 2.9.0 has 11.0; quarter turns clean: 82 in a hundred where it has 85.
- **A lost link no longer drops the robot** (SF-6, the owner's approval of 2026-12-26). 1.0 s after the last valid frame the link counts as lost: a
  held direction is released, a turn by angle, a drive by distance and the way home are ended as a released stick ends them, and the robot holds its
  place and balances on, under every other stop. Flag 32768 is up until 5 s after the next frame, event 10 tells the loss and the return, note 12 how
  long it was and what was ended. 63 s after the last frame the motors go off (reason 7). In simulation it stood after 607 of 607 losses: in a stand,
  a drive, a turn, on the way home, at the wall and within 3 s of the hands. The app's half (reconnect, say so, go on from the step it was in, keep a
  stop pressed in the gap) is row 18 of [APP-CHANGES](APP-CHANGES.md).

**Not proven**: all of it on the robot; that the robot's shake is this relay; the falls in a wall run (7 in 100 where 2.9.0 has 6: within chance,
on the worse side). **Not changed, and not good**: half turns, the waits off the course after them, the catch ([the table](history/F14-LOG.md#7-ready-to-show-flown-290-new-target)).

## 2.9.0: what it does differently (F13)

Made from the black boxes and fast data of flights 1 to 3 ([F13-LOG](history/F13-LOG.md)); the base is F12's candidate 2.8.0. The numbers are simulated
(`rule13.py`, `flight4.py`, the acceptance tests) on a model that now has hands like the owner's and a tyre that slides in a sweep as flown. 2.9.0
has not run on the robot. The soft turning law (0), the start's checks, the wall and every stop are 2.8.0's, and those are 2.7.0's. The rules:
[CT-26, CT-27 and CT-28](../firmware-spec/03-control.md).

- **It knows what is upright while it turns** (CT-26). The accelerometer's upright is off by a fixed angle in the body (0.6 to 0.8° front to back,
  up to 0.4° sideways on flights 1 to 3), and in a turn that error goes round with the body. 2.8.0 had one part of it in its board file and learnt
  the rest of that part; 2.9.0 fits both parts against the heading while it runs, is right within two quarter turns, keeps what it learnt from run
  to run and corrects the balance point along with it. A quarter turn leaves 0.04° of roll that is not there (2.7.0: 0.19°); the reaction wheels no
  longer run apart after a turn. Note 11 tells what was learnt.
- **A sweep costs what it cost on the robot** (CT-27, turning laws 1 to 3). Flight 3's brisk quarter sweeps cost 77 of A + B where the law's tyre
  said 117. The sweep is planned at 0.7 of the tyre's cost (0.9) without the 1.05 for safety, the wind-up begins at 50 units a second (85), the
  wheels are let down to 10 of A + B after it (20), and it stops in 0.36 s (0.28). Hard quarter turns, clean: 80 % after 2.8.0's 73 and 2.7.0's 63;
  the second of two the same way 82 % after 77 and 62. A to and fro of the drive wheel under the sweep was tried and made it worse.
- **The catch out of the hands** (CT-28). Since 2.4.0 the start is taken while the hands still raise the robot, at 25 °/s and 1.1° before upright.
  The pitch trim began with that passing angle, and the wheel went looking for a balance point that was none. Now the trim takes it only from a
  body held still. On the model the drive wheel rolls 2.4 cm after the hands instead of 7.6; **flown it was
  8 cm** (flight 4, six starts; [hands.md](../research/data-pack/results/hands.md)). Sideways nothing changed: 2° off cost each reaction wheel half its
  speed, as flown.

**Not proven**: all of it on the robot; the second turn the same way, to which the model is kinder than flight 3 was; the aim of 9 clean turns in 10
(8 in the model).

## 2.7.0: what it does differently (F11)

*F12 (2026-12-25) played 2.7.0 on a better model, whose sensor has the misfit that flights 1 to 3 show: after a turn 2.7.0 believes a roll that
is not there and creeps off its place. A candidate 2.8.0 that knows and learns it was built and not chosen then; F13 built 2.9.0 on it (above).
[F12's log](history/F12-LOG.md) has the figures side by side.*

Made from flight 3 ([its log](history/FLIGHT-3-LOG.md)) and the owner's orders of 2026-12-25 ([F11-LOG](history/F11-LOG.md)); the numbers are simulated
(`turn_room.py`, `flight4.py`, `decide.py`, the acceptance tests), on a model whose jolt was too low twice and whose bad turns are shorter than the
robot's. 2.7.0 has not run on the robot. The start, the wall straight on, every stop and the soft turning law (0) are 2.6.1's. The rules:
[CT-11 and CT-12 for 2.7.0, CT-23, CT-24, CT-25](../firmware-spec/03-control.md) and [PR-25](../firmware-spec/02-protocol.md).

- **The wheels' room** (turning laws 1 to 3). A sweep may use more of the wheels (wound to 140 of A + B, planned to 76 a wheel) and leaves less in
  them (let down to 20, the body up to 1.5° short of its course for it); the quick wind-up and let-down run only while the drive wheel stands; a turn
  no longer waits for wheels that are apart unless its sweep needs it. (A half turn goes the way round it was asked: see the laps below.) Hard quarter turns (right
  after a drive, two the same way), clean: 62 % after 40 %; the second of two the same way 61 % after 26 %; the wait before the body moves 0.33 s
  after 0.88. The aim was 9 of 10.
- **No drive begins until it faces its course** within 2°, and the law's own sweep comes sooner while a drive waits. A direction of the stick still
  ends a turn that was asked for at once.
- **A drive by distance** (command `65`): quarter turns of the drive wheel, forward or back, along its course and back onto its line. It slows with the way that is left, counted less what
  the wheel rolls in the 0.8 s it follows its plan late, and stands 1.3 cm beyond its order in the middle (1 in 10 more than 3). **It sets out with wheels that have
  room**: beyond 55 of A + B either way they are first let down to 30, standing, for 4 s at most; spent wheels on the way: it stands, lets them down
  likewise, goes on.
- **A turn goes the way round it was asked, a half turn too**, and the laps of flight 4 take turns in which way they turn round first. The gyro's
  scale is not known to better than about 1.5 %: a half turn is then 2.7° short or long and the robot cannot know. Laps that turn the same way round
  every time (as "the way the wheels can pay for" made them) stood 21° off after six laps in 1 simulated run in 10, and 19 cm from their start;
  asked left and right in turn, and right and left in the next lap, 4° and 5 cm.
- **Come home stops at home.** On the way home and in a drive by distance the pitch trim may be 3.5° and learns fast from a hold that stays used one
  way; home that is passed, missed, or barred by a touch is one more try. Acceptance M22: 17 of 18 robots whose balance point moves by 2.5° as they
  set out stay within 0.5 m and say "home" within 0.15 m (2.6.1: none).
- **A touch from the side** is answered in a drive and in a sweep (note 10). **Unproven**: there is no flown touch to fit, and in the model, whose
  contact is a guess, the answer saves no run. In the open room it is never told.
- **In a drive by distance no wall is told by a wheel behind a plan that itself slows down** (a fall in 1 simulated run of 12 at such a drive's end).

`python firmware/scripts/decide.py --old 2.6.1 --new 2.7.0` ([its figures](figures/decide-2.7.0.json)), the owner's rule for F11: clearly better in
clean turns, no worse in starts, drives, home, wall and whole runs. 24 robots: clean hard turns 62 % after 40 %; the wait before a turn 0.72 s and
0.72; dashes that end early 7 % and 7 %; a turn's jolt 296 after 291 (flight 3's four runs, mostly the soft law, which is unchanged); home 2 cm and
2 cm; whole runs 96 of 96 and 96 of 96. **It flies by the rule.**

## 2.6.1: what it does differently (F10)

Made from the model fitted to flights 1 and 2 ([F10-LOG](history/F10-LOG.md), [the fit](../research/data-pack/results/flights-1-2-fit.md)); the numbers are
from `python firmware/scripts/decide.py` (flight 3's four runs in the owner's room and on the open floor, 48 robots, 2.5.0 beside it with the same
robots and random numbers). 2.6.1 has not run on the robot. (2.6.0, built an hour before it in the same session, is the same but for the dash's
readying, which it did as fast as a turn winds; it was never written either.) Home, the wall, the start and every stop are 2.5.0's, untouched. The
rules: [CT-11 and CT-12, 2.6.0 and 2.6.1](../firmware-spec/03-control.md).

- **A turn begins at once.** Wheels that can pay for the sweep sweep in the tick the order comes; wheels that are short first go faster (the soft
  sweep up to 120 °/s with ramps as much longer, so the push is no harder), and only what is then missing is wound, as fast as the standing tyre holds
  (85 units a second of A + B; 2.5.0: gently, and always 40 "towards what suits the next drive").
- **The gyro watches the tyre.** While wheels are wound or let down the body's rate with the push eases the speed, from 8 °/s on down to 15 % at
  24 °/s, and what a floor allowed is kept for it. On a floor that holds half as well, the wind-up goes the wrong way by 8° in one case in ten
  (2.5.0 there: 18°).
- **After its sweep a turn lets its wheels down to 50, at once**, and plans the sweep beyond by what that takes the body back (3 to 5°, half a
  second to a second). That is the price of beginning at once: the second the wheels need on the tyre is spent after the turn and no longer before
  it, and the drive or the turn that follows finds wheels it can use.
- **A dash makes its wheels ready** when it is asked for, gently (35 units a second, on and off within 0.2 s): 2.5.0 did so only from 40 a wheel
  and never before a run's first dash. One dash in four stands for it, half a second to a second and a half. Steering holds against the rolling
  wheel up to 66 (62).
- **Standing**: wheels are let down only beyond 75 either way, and a trim takes them to 30 at most, on both sides (2.5.0's trim took them to where
  its let-down began; the two took turns for as long as the body stood 3° off, and the law's own sweep never came). It is no calmer for it: the
  heading moves 1.5 to 2.3° in 4 s of standing, as 2.5.0's.

| On the fitted model, 48 robots | 2.5.0 | 2.6.1 |
|---|---|---|
| Wait before a turn moves, runs 1 to 4 | 1.06, 2.18, 2.32, 2.95 s | 0.21, 1.10, 0.68, 1.35 s |
| Turns that move within half a second | 5 in 100 | 67 in 100 |
| The wrong way before a turn (the middle; one in ten) | 3.0°; 9.6° | 0.2°; 8.3° (after a dash 3 to 5° in the middle) |
| A soft quarter turn goes beyond | 1.3° | 4.6°, and comes back |
| Dashes that end early, wheels spent | 93 of 432 | 30 of 432 |
| Wait before a dash rolls, runs 2 to 4 | 0.55, 0.53, 0.54 s | 0.72, 0.55, 0.75 s |
| A drive's beginning, jolt, runs 2 to 4, °/s² | 102, 102, 98 | 98, 100, 93 |
| Whole runs in the room | 187 of 192 | 192 of 192 |
| After 24 turns | 0.7°, 1 cm | 1.0°, 1 cm |
| A turn's jolt, runs 1 to 4, °/s² | 292, 205, 227, 200 | 286, 195, 202, 197 |

**Not proven**: all of it on the robot. The fit has one held-out run. What the tyre does under a let-down right after a sweep was not flown by
either flight in this form (flight 1's laws 1 and 2 let everything down slowly and went 6 to 12° beyond; this lets down half as much, quickly, and
aims it). How the real floor holds at 85 units a second was flown only by the sweeps themselves; the gyro's watch is there for the case that it does
not.

## 2.5.0: what it does differently (F9)

Made from [flight 2](history/FLIGHT-2-LOG.md), the first flight of 2.4.0 ([F9-LOG](history/F9-LOG.md)); the numbers are from `python firmware/scripts/room.py --robots 48`
(the owner's room rebuilt, starts crooked by up to 20°), `motion.py --flight` and `silk.py`. 2.5.0 has not run on the robot.

- **A course** ([CT-11](../firmware-spec/03-control.md)). The heading a second before the release was noticed is the run's course. A turn by angle moves it by
  exactly what was asked; a turn by key and a turn that is ended leave it where the body comes to rest; nothing else moves it. The hold with bursts is gone.
  Standing, the wheels stay as the last move left them: a trim holds the heading with at most 50 units of A + B, and beyond 2.5° for 0.4 s **a soft sweep of
  the law's own** puts it right, at once when the wheels can pay, after a gentle wind-up otherwise; two at most, then a wait that doubles from 3 s. A sweep
  that turned nothing (hands, a floor that does not let go) is not followed by a second. Wheels are let down while standing only when A + B is beyond 95 on
  the side the next drive winds further or beyond 30 on the other, and only to just inside. After 24 turns that cancel out it faces 1.2° off and stands 2 cm
  off (2.4.0, simulated: 17° and 0.5 m; flight 2: 4, 39, 22° and 0.4 to 0.75 m).
- **The soft turn is the standard** ([CT-22](../firmware-spec/03-control.md)): law 0 soft, 1 brisk, 2 and 3 as 1. Soft winds its wheels up first, slowly
  enough for the floor to hold the body (1.4 to 2.9 s), then sweeps once at 84 to 96 °/s with ramps 1.4 times as long, and keeps its wheels. Jolt in a turn:
  58 to 112 °/s² (2.4.0 in the same room: 103 to 346; flight 2: 327). The turn on a rolling tyre is gone.
- **Home** ([CT-24](../firmware-spec/03-control.md), command `64`). Place and direction at the release are kept for the run; the place is counted from the
  drive wheel and the heading. Standing more than 2 cm off along the way it faces for half a second, it rolls there at 5 cm/s; in a drive the heading aims up
  to 8° beside the course, back onto its line; "come home" turns front or back towards home, drives there at 0.21 m/s at most, turns to home's direction, and
  says how far it is. After 1, 3 and 5 minutes of roaming: 2 to 3 cm from home, and 3 to 6° off its first direction while it believes 3 (the gyro's bias).
- **A wall** ([CT-23](../firmware-spec/03-control.md), [SF-21](../firmware-spec/04-safety.md)). The touch itself is felt: what the wheel and gravity do not
  explain of the pitch rate's change, 45 °/s or more for 2 ticks while the wheel rolls. It lets go, holds its push to 750 PWM until it is 2 cm back, catches
  with 2000 at most, rolls back 0.15 m and stands; a turn waits for that; SF-21 waits at a wall, 3 s at most. It walks where a wall is likely: beyond 1 m from
  home on the way out, and within 0.5 m of a place it was touched before. A hard wall at a walk: 16 of 16 stand; at 0.3 m/s 13 and 14 of 16 (2.4.0: 8; 5 and 3).
- **A drive steers as its wheel rolls**: a fifth of its strength at rest, all of it from 3.5 counts a tick. A dash or a run ends by itself when a wheel is
  at its limit and the heading still asks more (flag 4096, note 5): about 3 dashes in 10 in the room's runs.
- **In the owner's room** (3 m of hard floor, walls, a carpet's edge; crooked starts): 191 of 192 runs whole (2.4.0: 140). Reaction wheels: 71 in the middle,
  85 at most.

**Not proven**: all of it on the robot. The direction can only be judged from outside (the tape of [FLIGHT-3](history/FLIGHT-3.md)). The model's tyre creeps more
than the real one while wheels wind (it said 3 to 4° the wrong way of 2.4.0's turns, the robot did 0.1°), so the wait before a turn may be longer than
the real floor needs; and it underrates the heading's wander while standing (2.4° against 9.0° flown for 2.4.0).

## 2.4.0: what it does differently (F8)

Made from [flight 1](history/FLIGHT-1-LOG.md), the first flight of 2.3.0 ([F8-LOG](history/F8-LOG.md)); the numbers are from `python firmware/scripts/motion.py --flight --runs 48`
and `python firmware/scripts/easy_start.py`, on the model as flight 1 corrected it.

- **The start waits** ([SF-13](../firmware-spec/04-safety.md)). Asked to start, the robot is no longer refused for being moved: for up to 10 s it waits, and it takes the
  first tick in which it can be caught. That is judged by where the body is heading, lean and speed together: the lean plus what it moved in the last 0.1 s, times 1.2
  sideways and 1.4 front to back, within 5° of its zero, and slower than 40 °/s. Stillness is not asked for. All four refusals of flight 1 (reason 21, the frame came while
  the owner was still raising the robot) become starts; of the 31 recorded hand-held starts every one is taken in the tick of its key.
- **The catch has the wheels' full strength** ([CT-13](../firmware-spec/03-control.md#soft-start)): 3000 units/s² for the first half second out of the hand (1500 before), the
  target back at its zero at 60 °/s (20), and a start taken while the body already falls begins as a catch. The gentle start in the hands stays: it cost no start on
  flight 1 (9 taken, 9 stood), and without it 28 of 100 simulated holds stand (F6). With his recorded hands 65 of 80 holds end standing (2.2.0: 73 of 100); let go from a
  rigid hold it stands 76 times of 78 at 3° sideways, 64 at 4°, 22 of 41 at 5°, and 49 of 49 at 5° front to back. Without the stronger catch: 73, 60 and 15.
  **Sideways 5° is at the edge of what the wheels can catch** (a degree costs 15 to 30 units of A − B of 90); the window is as wide as that allows.
- **The kept turn is the standard, and every turning law builds on it** ([CT-22](../firmware-spec/03-control.md#laws-to-choose-from-curves-a-wall)): 0 kept (as flown: 1.2 s,
  1.3° beyond, one movement), 1 kept on a rolling tyre, 2 kept and soft, 3 both. The three laws that let their wheels down are gone: on the robot they went 6 to 12° beyond.
- **The dash replaces the stride**: driving law 1 is the run that holds its line, at 0.30 m/s after 1.5 s. Laws 2 and 3 are the two runs as flown.
- **The black box is kept until it is fetched** (PR-22): until the next run begins, over a lost link and a new connection; flag 8192 says that it waits; a catch that
  the start's slot holds takes no slot of its own; the app fetches slot by slot and asks again for one that broke.

**Why the real fast drives were so much straighter than predicted**, in five lines:
1. The model charged the reaction wheels by the metre: 105 to 190 units of A + B for each, fitted to one flight at 0.09 m/s.
2. On the robot rolling winds them by the second: +7.4 units a second forward (6.9 to 8.0 over nine legs), −7.3 back, the same at 0.10, 0.20 and 0.26 m/s.
3. So at 0.3 m/s the model charged six times too much: its wheels were spent after 2 to 3 s, and it predicted an arc of 80° where the robot held 2.7°.
4. The model now has a twist that grows with speed only up to 5 counts a tick and stays there (`kyv_most`, plant_port.c): 6 to 9.5 units a second.
5. Straight is therefore limited by time, not by distance: about 16 s from wheels at rest, 30 s from wheels wound the other way; a leg back gives back what a leg out took.

| | Simulated, 48 robots | Flown on flight 1 |
|---|---|---|
| Turn 0, kept | 2.1 s, 1.9° beyond, 1.5 sweeps, arrives 94 % | 1.2 s, 1.3°, one sweep, 6 of 6 |
| Turn 1, kept on a rolling tyre | 1.5 s, 0.8° beyond, 1.2° the wrong way first (law 0: 3.1°) | new |
| Turn 2, kept and soft | 3.1 s, 1.7° beyond, wheels to 80 (law 0: 92) | new |
| Turn 3, both | 1.8 s, 0.6° beyond | new |
| Drive 0, the walk | 0.13 m/s, within 5° | 0.8 m in 8 s, 3° |
| Drive 1, the dash | 2.2 m in 8 s, top 0.30 m/s, within 4°; ends by itself in 4 % of legs | new |
| Drive 2, holds its line | 2.2 m, within 3°; 7 % | 2.2 m, 2.5° |
| Drive 3, keeps its speed | 2.2 m, within 3°; 1 % | 2.2 m, 2.7° |

**What was tried and dropped**: taking the catch for granted at 6 °/s instead of 9 (59 of 80 stand, 10 end in the hand); a kept turn that lets its wheels down afterwards
(the data refute it: every let-down flown went 6 to 12° beyond); a higher top speed (the drive wheel already peaks at 0.33 m/s, SF-5's 25 counts a tick). The model's
simulated turns are slower than the real ones (2.1 s against 1.2 s): it is pessimistic about the grip, and was not refitted in this session.

## 2.3.0: what it does differently (F7)

Laws to choose from ([CT-22, CT-23](../firmware-spec/03-control.md#laws-to-choose-from-curves-a-wall), command `63`): four for turning and four for driving, chosen while
it stands between two moves, so that one run compares them on the real robot. **Law 0 of each is 2.2.0's**: with 0 and 0, on 32 simulated robots over 75 s with
four turns and three drives, every motor command of 2.3.0 is 2.2.0's, tick for tick. Every stop and limit is as it was, but SF-21's first clause, which waits
during a sweep and a retreat ([F7-LOG](history/F7-LOG.md)). The numbers are from `python firmware/scripts/motion.py --flight --runs 96`: 96 robots fitted to the flight
of 2026-12-23 (no cable, the hard smooth floor; [how well](../research/data-pack/results/flight-1223.md)) play the app's five flight patterns; they are the
predictions of [FLIGHT-1](history/FLIGHT-1.md).

| Turning law | The idea | A quarter turn, simulated: seconds, wrong way first, beyond, sweeps |
|---|---|---|
| **0 wound up** (2.2.0) | the wheels are wound the far way first, then one sweep; the body pays for the wind-up by creeping the wrong way | 4.6 s, 5.6°, 11.7°, 2.3 |
| **1 at once** | sweeps from where the wheels are, at once; goes beyond by what the let-down will take back | 3.4 s, 0.2°, 14.5°, 2.4 |
| **2 rolling** | as 1, and the drive wheel rolls on slowly during the sweep and back afterwards: a rolling tyre holds less, the sweep is cheaper | 4.3 s, 0.3°, 13.5°, 2.4 |
| **3 kept** | as 1, but it stops where it is to stand and **keeps the wheels' speed**; the next move uses it | 0.9 s, 0.2°, 1.9°, 1.3; 94 in 100 arrive |

| Driving law | The idea | 8 s forward, simulated: metres, top speed, heading moved |
|---|---|---|
| **0 walk** (2.2.0) | 8 counts a tick, slower when the heading strays | 0.79 m, 0.12 m/s, 7° |
| **1 stride** | 16 counts a tick; stops on its line when the reaction wheels are used up | 1.42 m, 0.22 m/s, 6°; 278 of 660 ended so |
| **2 run that holds its line** | 21.5 counts a tick, wheels wound the other way while it stands before; stops on its line when they are used up | 1.79 m, 0.29 m/s, 12°; 64 of 88 ended so |
| **3 run that keeps its speed** | the same speed, never slower; lets the heading go and leans into the curve | 2.10 m, 0.30 m/s, 79° |

From driving law 1 on a diagonal of the stick is a curve (forward and left 0.8 to 1.1 m and 60 to 110° in 5 s; forward and right the stride and the run that holds its
line stop after 0.2 m, because that curve and the rolling wheel's twist wind the reaction wheels the same way), and a wall is felt (CT-23).

**What the night's rehearsals taught** (each was a stop or a hop in the simulation before; none is seen on the robot):

- **A let-down takes the body back, however slowly.** Letting 100 units of A + B down moves the body 5 to 8° the other way at 160 units/s² and at 16 alike: the
  tyre creeps under the balance's to and fro. So a turn either pays before its sweep (law 0: the wrong way first), after it (1 and 2: beyond, and back), or not
  at all (3: the wheels keep it). A quarter turn to the left leaves about -110, which is what a leg forward takes: **turn left, drive on** costs nothing twice.
  That is the roam's gait. A turn the same way again must wind first: 2.5 s and 3° the wrong way.
- **One sweep, not two.** The wind-up was planned with one margin and the sweep after it with another; a quarter turn then came as two sweeps of 45° more
  often than as one. The wind-up now asks the sweep's own question.
- **Straight has a length.** The flight showed that rolling forward winds A + B by 105 to 190 units a metre. With 62 a wheel either side that is 1.3 to 2.4 m
  from wheels wound the far way, and half of it from wheels at rest. Nothing in a rigid robot changes that (its lean is where its weight is). So the stride and
  the run stop on their line when the wheels are used up, the run that keeps its speed drives the arc the tyre wants (about 40° a metre: a circle of 1.5 m), and a roam's
  legs are 1.5 m, not 3.
- **The balance sideways speeds the pair up.** Two wheels that turn the same way gain 40 units/s² at 0.3 m/s from the corrections of the balance alone (a wheel
  speeds up at once and slows down only by friction), and on a robot whose motors are stronger than the model's the law believed it was letting them down by
  12 meanwhile. A wheel near 80 then had no push left, the balance braked the other one alone, and that turned the body: it spun round at 0.3 m/s in 3 of 96
  flights. Now the limit is firm (a motor is reversed for 5 units/s² near it) and the run that keeps its speed winds to 50 only.
- **SF-21 took a sweep for a wheel in the air** in 2 to 6 of 48 flights (see the rule), **a wheel that stuck at a drive's start for a wall**, and a spin for
  a wall. A drive that finds its wheels wound the wrong way lets them down first; the drive wheel waits up to 3 s.

**What stays**: of 96 simulated robots, in the turns, drives and curves together, 4 fall in a sweep because a reaction wheel sticks at standstill, 3 are
stopped by SF-5 in a drive and one by SF-3. **A cushion met at 0.3 m/s** throws the robot back before the wall is felt (4 cm in, half a second), and the fast
run's arc brings it to the side walls: 13 of 96 roams with the run that keeps its speed end at a wall, the drive wheel too fast; with the stride none.
A wall is felt where there is none in about 1 leg of 25. A curve forward and to the right is short. The simulation has no
tyre that steers when it leans, and its twist has the sign of the flight; if the robot's is the other (Q74), left and right change places, which the firmware
learns but the roam's "left" does not know. With the wheels kept at 55 each a push sideways has 35 units of wheel left, not 90.

## 2.1.1: what it does differently (F5)

The review of 2.1.0 ([F5-LOG](history/F5-LOG.md)). The law is 2.1.0's; three things in it changed, and the firmware now tells what the law learned and wants. Every stop, limit and frame is as it was.

| | 2.1.0 | 2.1.1 |
|---|---|---|
| **A sweep that stopped short** (cut for the wheels' sake) with the body past the target for a moment | took the way of the next wind-up from where the body stood in that tick: the wheels came down as a "wind-up", a sweep of 2° went backwards, and a third wind-up and sweep made up for it. Of 154 wind-ups of 24 bench robots 24 were for nothing, and 23 sweeps went the wrong way | the next wind-up goes on the way the turn goes, and is planned for what will be left once the wheels have come over: 0 for nothing, 0 the wrong way; a quarter turn takes as long as before |
| **Room for the wheels in a sweep** | a sweep stops in time for no wheel to pass 64, and near 70 a wheel pushes no harder | 70 and 76: 79 of 96 quarter turns are one sweep (57), 2.3 starts a turn (2.5). The fastest wheel in a turn is 76 in the middle of the robots (71), 80 at the 95 % mark (74); of 7000 robots on half the grip, and of 12,000 pushed while they turn and drive, no more are stopped. Up to 80, where the balance's own hold on a wheel begins, and to 90, where SF-3 counts, the room is the balance's. The bursts of the spin keys and of the heading hold end at 76 too (70) |
| **Steering in a drive** (Q63, the CoS's decision) | the wheels give up at 45 each, after about 1.6 s of a drive at 8 counts a tick | 62, as far as a turn winds them: a drive of 2 s swings by 3.1° in the middle of 48 robots (8.6°), and the heading is off by 2.6° afterwards (6.5°). Speed and length of a drive are as they were |

**What the firmware tells** (PR-19, the law frame): once in two seconds, in every other state frame's place and so without one byte more on the link: the phase of a turn, what is asked,
the heading still to go, the common wheel speed and the drive speed its plans ask for, and what it has learned: grip, creep, the cost of a stop, how gentle a sweep is, the drive motor's
strength, the steering, the tyre. A recording shows them beside what the robot did ([DATA-DAY](history/DATA-DAY.md)).
On the emulated chip the tick in which a law frame is made takes 1.93 ms (the longest of 2.1.0: 1.87; allowed: 2.0, [BUDGET](BUDGET.md)).

**What stays**: on a floor that holds the body three times as hard as the model's, or drags at it four times as hard, a quarter turn is 5 to 8 sweeps and 11 to 14 s; on one that slides
(half the hold, forgetting four times as fast) or twists the body steadily at 80 °/s² a turn in twenty is given up for its time. On none of 19 such floors is a robot stopped, and after a
turn both wheels are below 40 at once (`odd_floors.py`). The turning peaks at 149 °/s over one frame of 20 ms (153 at the 95 % mark), 2.1.0's too; SF-8 stays at 150 (Q64).

## 2.1.0: what it does differently (S30)

Smooth motion. New are the turns by angle, the drives, and a softer front-to-back law while it stands calmly. The gains on the settings pages are 2.0.3's, and so is the law sideways. Every stop, limit and frame is as it was. All of it is simulated; what was tried, with the
numbers, is in the [S30 log](history/S30-LOG.md).

| Cause of the jerk | What 2.0.3 and 2.0.4 do | 2.1.0 |
|---|---|---|
| The tyre takes about 405 °/s² as long as the body turns, however slowly. The wheels can pay for a quarter turn at once only if they start from the far side | bursts of 25°, with waiting between them | both wheels run up slowly the other way while the tyre holds, then one sweep through zero, then slowly down |
| The tyre lets go of its twist as the drive wheel rolls to and fro: 0.04° and more for each unit of common speed | springs back after every burst, corrected by another | the sweep goes past the target by that much; the let-down ends where the heading comes right |
| Every floor takes something else | reckons with 1.6 times the model's | learned in each sweep from what the wheels paid |
| Nothing tells the body to lean before the wheel is to roll | half a second of nothing, then 11 counts a tick instead of 8 | the speed follows a plan with limited jerk, the lean goes ahead of it |
| A warm motor is weaker, a cold one stronger | one fixed factor | its strength is learned while it rolls |
| Standing, the drive wheel sticks, lets go and crosses the belt's slack, and every correction of the damping sets that off again | the full law always | less damping and a gentler way through the slack, as long as it stands calmly |

**The rule for a sweep.** The common speed it costs is grip × (405 × seconds + 2.2 × degrees) / 2.6: 230 units for 90° in a second, 390 in two. With 62 a wheel on either side there are about 250. So a slow sweep is the dear one,
and one of 2 to 3 s is out of reach. The rate is kept at about 145 °/s, because [SF-8](../firmware-spec/04-safety.md) takes a step of 150 from one gyro reading to the next for a broken sensor, and a body that is stopped dead makes a step as large as its rate.

**What a turn must not do.** A sweep is so fast that it disturbs the balance: the drive wheel rolls along, and a rolling tyre holds the body less. So whatever turns the body without a sweep asking for it is braked from 30 °/s on, and near 70 no wheel is driven further,
to either side. Without the two, robots were stopped on slippery floors more than twice as often as with 2.0.4; with them about as often (`turn_floors.py`). Standing it is braked from 20 °/s on, up to a wheel speed of 45.

**Standing calmly.** `c.firm` goes from 0 (calm) to 1 (the full law): at once with 2° of lean or 20 °/s, back over 0.2 s; always 1 in a turn by angle. Calm, gain 5 counts 1.2 times, gain 6 0.9 and gain 7 0.93 times. The margins of the calm law:
sensitivity 3.0, and 4.7 with the sensor two ticks later (allowed: 3.5 and 4.5 to one tick, stable at two); it stays stable from 0.70 to 2.0 times the gain (asked: 0.75 to 1.5). Softer always, instead of only calm, let half as many again of the hard pushes end in a fall.

**What stays**: the body goes back some 10° during the run-up and comes the last 12° slowly; and a drive of more than about 1.6 s uses up what the reaction wheels have for steering (45 a wheel), after which the heading goes.

## 2.0.3: what it does differently (S25)

Bench day 6 showed what 2.0.2 does wrong ([BD6-FINDINGS](history/BD6-FINDINGS.md)). Four causes, found in its 200 Hz runs ([turning.md](../research/data-pack/results/turning.md)), and an answer to each:

| Cause | What it did | 2.0.3 |
|---|---|---|
| The accelerometer's upright lies 2.2° to the left of the gyro's | every degree turned added 0.04° of false pitch, the drive wheel rolled after it, and a rolling wheel lets the floor go: rocking after every move, turns that sprang back | `attitude.c` turns the gyro's rates by the measured misfit (`board_config.h`) |
| Rolling turns the body, forward to the right: 18 °/s² for each count a tick | the heading swung 28 to 35° in the first drive | in a drive and until the wheel rests the reaction wheels steer all the time, against that push too |
| The tyre resists half as much when it rolls fast | asked for 12, the wheel ran to 20 | a third of the lean for the speed asked, a drive speed of 8, a position hold that may insist |
| The tyre gives like a spring, 3° and more, and a steady twist of about 20 °/s² pushes to the left | short bursts sprang back; right turns took up to 46 s; the heading crept | bursts of 25° at 90 °/s; the wheels come down four times as fast, to the side the next burst starts from; the last burst goes past the target by what the body came back before, learned for each side |

Both balance loops are stiffer (sideways 1.5 times, front to back 1.4), with the commands under way counted accordingly, and every slow part (roll target, pitch trim) is three times slower: they
had followed the rocking. Margins (`design_control.py --check`, worst of 15 plants): sensitivity 2.9, 2.5 and 3.7 with the sensor 0, 1 and 2 ticks later.

| Standing, middle | 1.0.0, real | 2.0.2, real | 2.0.2, simulated | **2.0.3, simulated** | asked for: 30 % under 1.0.0 |
|---|---|---|---|---|---|
| wheel peak, first 30 s; last 60 s of the pattern | 29 | 36 | 28; 34 | **17; 19** | 20.3 |
| rocking sideways, ° | 0.153 | 0.19 | 0.119; 0.199 | **0.091; 0.094** | 0.107 |
| rocking front to back, ° | 0.275 | 0.37 | 0.231; 0.373 | **0.184; 0.173** | 0.193 |

64 robots, measured as 1.0.0 was (five readings a second). In the pattern: quarter turns left in 8 s, right in 10 (95 %: 16 and 19), none of 384 out of time; heading in the forward drive 5° off (95 %: 11).

**Known limit: long drives** *(2.0.3 and 2.0.4; in 2.1.0 none of 320 was stopped)*. Held for 2 s, one drive in 80 still ends with the floor letting go and the drive wheel stopped by SF-5, in simulation (2.0.2: more than half of the robots within eight drives).
No recording has a drive longer than 1.1 s, so nobody knows whether the real floor does that. Until it is known: drives of 1 s.

## 2.0.2: what it does differently (S23)

The model was wrong in two places, both found in the 200 Hz recordings of 19 and 20 December ([tyre.md](../research/data-pack/results/tyre.md), [S23-LOG](history/S23-LOG.md)):

- **The tyre resists rolling**, up to 36 °/s² on the body, built up over 25 encoder counts after every reversal. Around standstill, where the robot lives, the drive wheel does
  less than the law thinks. With slow pushes of 14 °/s² for what is still unexplained, the simulated 2.0.0 rocks as the robot did.
- **The tyre's contact patch gives way**: it twists like a spring, and every bit of rolling lets some of it go. A small steady twist, which every run of 20 December shows, then
  turns the body round slowly: the heading's drift.

| On that model, 20 robots, standing 30 s (middle) | 1.0.0 on the robot | 2.0.1 | 2.0.2 |
|---|---|---|---|
| Rocking front to back | 0.27° | 0.33° | **0.24°** (0.17 to 0.51) |
| Rocking sideways | **0.15°** | 0.20° | 0.18° (0.10 to 0.27) |
| Wheel peak | 29 | 20 | 20 (10 to 30) |

The left column is three real runs, the others are simulated. Sideways 2.0.2 is not expected to be better than 1.0.0.

**Front to back**: a stiffer lean gain (440 for 360), with the commands under way counted 1.4 times as much so that the loop stays damped; the slack of the belt is taken up from
130 PWM on, not 170; and the pitch trim follows at 0.15 a second, not 0.5: it had run after every swing and pushed the next one. Margins (worst of 15 plants): sensitivity 2.7, 2.3
and 3.5 with the sensor 0, 1 and 2 ticks later; the gain may fall to 0.65 or grow to 1.8 times.

**Only the drive wheel can balance front to back.** The reaction wheels' difference tilts the body sideways and their sum turns it; neither has a part about the drive wheel's axle.
They do all of the sideways balance and all of the turning.

**Turns by angle** (all of it only there; standing, driving and the spin keys are as before):

- Between two bursts the wheels are let down 1.8 times as fast, 18 units a second (question Q41, the owner's approval of 2026-12-21). That wait was most of a turn's time.
- The body may slip by 5 °/s before the let-down pauses, not 2.5: a standing robot turns to and fro by that much anyway. The heading hold keeps the 2.5.
- A turn starts from the heading that was held, if the body is within 3° of it, and counts as there within 0.6° (2.1.0: 0.3°), not 1°. Four quarter turns are then one full turn.

| Bench day 6's pattern, the same 60 random robots of the new model (middle, 95 %) | 2.0.1 | 2.0.2 |
|---|---|---|
| a quarter turn is there after | 34, 50 s | **16, 24 s** |
| ... and off by | 1.8, 34° | **0.9, 2.5°** |
| ... not there within 50 s | 20 % | **none** |
| four quarter turns together off by | 8, 119° | **3.0, 7.1°** |
| four quarter turns together take | 153, 212 s | **79, 108 s** |

2.0.1 was made on the model without the patch, where it finished its turns.

## Attitude

One state: the direction "up" seen from the body. The gyro turns it, the accelerometer pulls it back slowly (time constant 5 s while
running). Roll and pitch are read off that direction, so no pose is singular. Before the accelerometer is used, the drive wheel's own
acceleration, known from its encoder, is taken out of it: that is what brings the error while driving from 2.2° to 0.2°.

*(S7)* Sideways the pull is four times as strong (time constant 1.25 s) unless the body turns faster than 5 °/s: the drive wheel does not push that way. What the
sensor feels of the body's own swing, known from the gyro and the sensor's height, is taken out. The roll angle wanders half as much (0.03° instead of 0.06°).

*(S7)* A missed sample does not lose what the body turned meanwhile: the last rate goes on for up to three ticks, and the next sample corrects it.

The gyro's bias is learned in any second in which nothing moves. While running, the heading's bias is learned only in seconds in which
the control law knows that the floor holds the body (`attitude_heading_held`), at most 0.03 °/s away from the one found at rest. *(S11)* A sensor that gets warm drifts much further, and its rate alone does not tell that from a body that
creeps round. Its thermometer does: each degree away from the temperature at rest allows 0.3 °/s more. *(S7)* The wheel rolls to and fro
even then and takes the heading along a slight arc; a line followed through those seconds, turn against way rolled, tells the two apart (*S11:* a Kalman filter with two states, so that it keeps up with a warming sensor). The
heading drifts 0.25° in two minutes of turning instead of 1.0° (standard deviation, 20 simulated runs). *(S9)* The heading is the direction the body
faces, not the sum of its turn about the vertical: the two drift apart when it sways ([TRIG-STUDY.md](history/TRIG-STUDY.md)).

## The three loops

| Axis | Moved by | Law |
|---|---|---|
| Sideways (roll) | the reaction wheels' accelerations apart, A − B | state feedback on lean, rate and A − B |
| Front to back (pitch) | the drive wheel | state feedback on lean, rate, wheel speed, position and the motor torque under way |
| Heading (yaw) | the reaction wheels' accelerations together, A + B | bursts; the floor holds the heading in between |

Both balance loops are linear-quadratic regulators for the nominal plant at 200 Hz. The plant answers about 3 ticks late, so the gains act
on the state *predicted* past that delay. Written out, the prediction is feedback on what is measured now plus feedback on the last five
commands (`ROLL_PAST`, `PITCH_PAST`). The reaction wheels' motor curves (dead band, back-EMF, braking) are inverted, so the loop asks
for an acceleration and the PWM follows.

Then the built-in gains were tuned on the real C code against the spread plants and the Monte Carlo robots, because static friction, the
belt's slack and encoder steps are not in a linear design. Sideways it moved the gains up by a third (better with noise and the moving balance
point); front to back it raised the rate gain by a third, the speed gain by 60 %, and made the position hold far stronger than the linear optimum.

### The slack drive belt

*(S5. The owner's observation: the push comes too late and too hard.)* The encoder sits on the motor, the belt behind it has
[8 to 10 counts of slack](../research/data-pack/results/belt.md). When the push changes direction, the motor first spins through the gap and then hits
the body all at once. Five things deal with it:

- **The wheel is followed through the gap** (`follow_belt`). From the motor's counts and the slack the law works out where in the gap the belt is and
  how fast the wheel itself turns. The loop uses the wheel's speed, not the motor's, and does not count commands given in the gap as under way.
- **A gentle push closes the gap** (`take_up`): at most 900 PWM, aimed at 2.5 counts per tick, up to 4 more for every 1000 PWM the law asks for.
  Once the belt is tight, the law has the motor back within the same tick.
- **Friction is added where it belongs**: what it takes to keep the motor turning (235 PWM) goes on top of what the law asks for.
- **Speed counts for less beyond 10 counts per tick** (`eased`). The law has to push harder the faster the wheel already turns; with the command at its
  limit that fed on itself, and the wheel ran away after hard pushes. This change did more for robustness than any gain.
- **The command changes by at most 380 PWM per tick**, so it takes a few ticks to its limit. CT-8 allows 1000; this is the setting H of page 6.

**What each idea brings.** The same simulated robots with five control laws, as measured in S5 (`python firmware/scripts/belt_variants.py`,
[figures/belt-variants.json](figures/belt-variants.json)). Robots 0 to 999 / 1000 to 1999 that stood to the end; none of them was used for tuning in S5:

| Control law | Slack as measured, 6 to 14 counts | Slack 0 to 6, a tightened belt | Older drive model, no belt |
|---|---|---|---|
| S4, before | 655 / 687 | 677 / 712 | 950 / 953 |
| S5 without any compensation | 941 / 938 | 977 / 973 | 814 / 819 |
| only a limit on the command's change | 944 / 953 | 982 / 979 | 767 / 774 |
| only the gentle push | 997 / 994 | 997 / 994 | 945 / 945 |
| **gentle push and limit (built in)** | **997 / 994** | **997 / 994** | **987 / 978** |

A search of equal length on the same robots (3000 to 8999) chose the gains of each row but the first; all have the friction and speed terms above. The two
rows with the gentle push were then adjusted by hand against the test list and differ only in the limit; the other two were not, and each misses one of the
margins below on one plant. So differences of a few robots mean nothing. These do:

- Retuning for the belt, with the two new terms, brings about 270 robots of 1000.
- The gentle push brings another 55, and less lean after a push (2.8° instead of 3.5°).
- The limit by itself brings nothing; its search chose 969, which is hardly a limit, and at 380 only 782 stood. **Together with the gentle push** it costs the slack
  belt nothing and takes the older drive model from 945 to 987 and 978. Values from 300 to 450 do about equally well ([S5-LOG.md](history/S5-LOG.md)).

### The sensor's lateness, limits and wind-up *(S7)*

- **Lean and rate are carried on by 0.8 of a tick, 4 ms** (`SENSOR_LATE`). The gyro tells late what the wheel has done to the body; the encoder tells at once. So what the wheel did in the last
  tick is added to the measured rate. A whole tick bears 10 ms more delay still better (4.4 instead of 5.7), but then the robot rolls to and fro a little too much at rest
  (CT-9's 1.5 counts per tick, on 15 of 90 runs over plants 0 to 8).
- With that the lean gain went up from 574 to 602, the speed gain down from 381 to 375, and the position hold up from 1339 to 1500, which calms the rest.
- **The prediction remembers the command the motor got**, after the limits, not the one the law asked for.
- **Nothing winds up**: the position hold and both trims wait while the command is at its limit, unless they would take it away from there (CT-8, `test_windup`).
- **In the hands both wheels stay slow**: the soft start now also holds A + B near zero. Before, a stronger motor ran its wheel to 50 while the other stood.
- **A value that is no number** stops the motors in the same tick (SF-22).
- Not changed: the sensor's low-pass filter. The next faster setting gains about 1 ms and lets more motor vibration through, which only the robot can show.

### The balance point

It is not a constant: in the recordings it moves by half a degree from place to place. Two estimates deal with it.

- **Fast, inside the balance loops**: the body's acceleration that the motors do not explain must come from gravity, which gives the
  lean's distance from the true balance point. Limited to ±1.5° and forgotten at every stop.
- **Slow, CT-14**: the mean lean over some seconds, corrected for momentum. This is what page 4 and F2 report; the roll *target* follows it
  by at most 0.03 °/s. Kept from run to run until power-off.

### The drive wheel sticks

Below about 500 PWM the wheel does not move. A linear law waits for that, leans further, and then rolls back and forth. So while the wheel
stands and the law asks for something, it gets a kick of 3 ticks aimed at the motor torque that just moves it. The size is learned: 4 %
more after a kick that did nothing, 1 % less after one that did too much, between 0.5 and 1.6 of its gain.

### Weak motors

*(S9)* The inverted motor curves hold for the motors of the recordings. A warm motor, or one on a low battery, gives less of everything:
less push, but also less against friction and its own back voltage, and then the wheel stays behind all the time. The margins below do
not show that, because a linear loop has no friction. In the simulated half hour ([figures/soak.json](figures/soak.json)) 110 of 300
robots fell, 123 with the older drive model, as their motors became 10 to 30 % weaker.

- **What each wheel lacks is learned** (`learn_strength`): what was asked of it against what its encoder shows, both smoothed over a tenth
  of a second, while it turns and its command is below the limit. Its commands are multiplied by up to 1.6, never by less than 1. The
  first 5 % are left alone, so a healthy robot drives as before. Forgotten at every start.
- Smoothing matters. Tick by tick, a command that jumps always seems to be answered too weakly: a motor of full strength was taken for
  one of 89 %, and a full turn ended 4° off instead of 1.5°.
- **Nothing is learned from a slow wheel** (below 5 units friction decides, not the motor's strength), nor during a turn. Learning there gave
  healthy robots help they did not need: 1.4 % of them no longer finished a turn in time.
- **Nor while the body rocks** (its sideways rate above 3 °/s on average). Too much help makes it rock, and a wheel that
  is driven to and fro while it spins seems to lack even more: in 2 of 10,000 robots that fed itself until SF-3 stopped the run.
- Both reaction wheels at 80 %, 5 minutes: 200 of 200 simulated robots stand, without the correction 142. At 70 %: 197, without 12. Test M18.
- The half hour now *(S11)*: **296 of 300**, and 248 of 300 with the older drive model. What is left there is the **drive wheel**, which has no such
  correction: that model bears a drive at 80 % less well (170 of 200 robots, 5 minutes) than the one with the belt (199 of 200).
- *(F4, [F4-LOG](history/F4-LOG.md) step 4, Q58)* **That is what ends drives of 2 s.** Of 200 robots that warm for 20 minutes with such a drive every minute, 47 are
  stopped; 2 if only the drive motor keeps its strength. The wheel is slow to get going, the speed and the place the drive asks for run ahead and ask for more lean,
  and the wheel then runs to 25 or 30 counts a tick to catch a lean of 2°. Every command to the drive 1.2 times as large leaves 4 of 200 (1.1: 16; 1.3: 9; 1.4: 29),
  so the law bears about 0.8 to 1.25 times the motor it was made for and sits at the weak edge. **Not built in**: a cold robot would sit near the upper edge, and the
  real drive is not known well enough. The drive needs the correction the reaction wheels have; a first estimate from speed against command does not read true
  (0.4 to 1.3 on simulated robots of strength 1). Until then: 8 counts a tick at most, drives of 1 s on the robot.

### Reaction-wheel speeds

A − B is part of the roll state, so the loop itself brings it to zero by leaning a little. A + B is let down by at most 10 units a second
while the floor holds the heading, slower if the body starts to slip (above 2.5 °/s; *S10: was 1*, which the drift of a warm gyro reaches by itself, and then the wheels kept their speed). Above 58 a wheel is asked for less and less acceleration, above 70
for none, and what one wheel may not give the other one gives: **balance goes before heading.** That rule, and leaving the balance some
room in every burst, took the stops among the Monte Carlo robots with at most 5 ms more delay from 22 of 653 to 5; higher roll gains
took care of the rest.

*(S18, Q41, not in the robot's program)* **A let-down that follows the floor** waits for test U6: between two bursts of a turn it creeps up from 10 towards 30 units a second while the body stands, is back at 10 at the first slip (2 °/s)
and then stays below 80 % of what slipped. Not after the last burst, not while driving, not while merely holding. Simulated (M21): a full turn in 50 to 59 s instead of 62 to 117, the wheels 5 to 8 units slower, as many robots stand as without it.

### Turns

*(2.1.0: turns by angle are sweeps, see the chapter on it above. What follows holds for the spin keys and the heading hold's bursts, with 2.0.3's numbers.)*

A burst speeds both wheels up together until the body has turned 15°, the common speed has changed by 37.5 each, or one wheel reaches 54.
The floor then stops the body, the wheels are let down, and the next burst starts once they are slow and the balance is quiet. How far
the body coasts after a burst is learned. A turn ends within 1° by the gyro; what is left of the error is the gyro's own drift.

**What a full turn costs on a floor with much grip** *(S17)*. Whatever the floor takes from the body while it turns, the wheels have gained, and only the floor can take it back, at 10 units a second for each
wheel (CT-11). With twice the grip that is nearly all of the time: about 3.5 s of waiting for 0.3 s of turning. Each degree costs a fixed part (viscous) and one that grows with the time it takes (Coulomb), so **a slow burst is a dear one**.

- The law counts on a floor that grips 1.6 times the model's. With twice the grip the body fell to 40 to 43 °/s. Now it follows a heading that runs ahead at 45 °/s: 50 ms into the burst, when the first swing is
  over, it is asked for up to 6 °/s more while it is behind (and less while it is ahead).
- Bursts start with the wheels at 14 each, not 17. Before, the limit of 54 cut most bursts short, and more bursts means more starting and stopping.
- A short last burst changes the wheels less, so it starts as soon as the 3 s are over.
- Tried and left out: the wheels brake the body at the end of a burst (they get back 10 units, the burst loses 1.3°: no gain); the wheels run free while the body coasts (12.1° in a single burst, but 121 s for the full turn).

### Limits that do not depend on any gain

Command ±3500 and ±6000 and their change per tick (CT-8), opposed wheel speed in the soft start (±20 asked for, CT-13 allows 25), target
shift ±1.5°, kick size, burst change. Every integrator is limited and starts from zero. The stop rules are in the safety core, which reads
no gain. `test_control` feeds the law noise and extreme gains and checks the limits.

## Margins

Linear model of the loops as built, one at a time, over all 15 plants: **worst plant / middle plant**. `design_control.py --check` runs in CI and demands on every plant: peak
sensitivity at most 3.5, at most 4.5 with the sensor 5 ms later, stable with 10 ms; the motor's effect may fall to 0.75 and rise to 1.5.

| | Sideways | Front to back, belt (taken as tight) | Front to back, older drive |
|---|---|---|---|
| **Gain margin**: motor effect may fall to | 0.45 / 0.35 | 0.50 / 0.40 | 0.70 / 0.65 |
| … may rise to | 3.0 / 3.7 | 4.0 / 4.0 or more | 2.4 / 2.6 |
| **Phase margin** | 44° / 56° | 18° / 33° | 38° / 55° |
| Motor command later by, until unstable | 35 / 44 ms | 26 / 46 ms | 75 / 90 ms |
| **Angle sensor** later by, still stable | 20 / 25 ms | 10 / 10 ms | 15 / 15 ms |
| Peak sensitivity (2 is good, smaller is better) | 1.5 / 1.4 | 3.3 / 1.7 | 3.1 / 2.0 |
| … sensor 5 ms later than identified | 1.9 / 1.7 | **3.1 / 2.3** (before S7: 3.9 / 3.5) | **3.1 / 2.2** (3.3 / 3.0) |
| … 10 ms later | 2.6 / 2.2 | 5.7 / 4.8 (32 / 14) | 4.8 / 4.0 (11 / 8) |

Heading has no such margin: it is turned in bursts with the floor holding in between, not by a steady loop.

**The weak spot is still the lateness of the angle sensor front to back**, but 10 ms more no longer bring it to the edge. Robots of 500 (3000 to 3499) that stand with every sensor later by that much:

| | 0 | 5 ms | 10 ms | 15 ms | 20 ms |
|---|---|---|---|---|---|
| belt, before S7 | 494 | 494 | 494 | 447 | 252 |
| belt, now *(S11)* | 494 | 494 | 494 | 492 | 408 |
| older drive, before | 494 | 493 | 475 | 401 | 290 |
| older drive, now *(S11)* | 494 | 494 | 494 | 479 | 407 |

(6 of the 500 never start, their sensor is too noisy to settle.) 5 ms more are borne with margin; from 15 ms on it gets worse quickly. So the delay stays the first thing to measure
on the robot, before the first start.

**What the linear table leaves out**, three things the firmware does:

| | Belt | Older drive |
|---|---|---|
| **Small commands, below 198 PWM**: the friction term makes the gain 2.19 times as large. Peak sensitivity / the same with the sensor 5 ms later | 2.3 / unstable on 10 of 15 plants | 12 / unstable on all |
| **Fast wheel**: beyond 10 counts per tick a faster wheel counts for 0.6. Peak sensitivity | 3.4 | one plant unstable, very slowly: a lean doubles in 2 s |
| **Command limits**: largest sudden turn rate caught, with ±6000 PWM only / with 380 per tick as well | 196 / 126 °/s | 185 / 134 °/s |
| … the same with the sensor 10 ms later | 174 / 81 °/s (before S7 with 380: 55) | 169 / 123 °/s |

- Unstable for small commands means **a small rocking at rest, not a fall**: as it grows, the gain falls back to the normal one. The model has no static friction here; with it,
  the simulated robots sway 0.2° to 0.3°. Expect a small rocking on the robot and look for it.
- The eased case is a wheel that stays fast. In the simulation it is fast for moments only, in a hard catch.

## Monte Carlo

1000 robots, 74 s each, with the firmware's own safety rules watching: a run counts only if nothing stops it.

The drive has the slack belt, 6 to 14 counts. The last two columns: the older drive model, fitted without a belt, as a second opinion.

| Sensor delay beyond the identified one | Robots 0 to 999 | 1000 to 1999 | Older drive, 0 to 999 | 1000 to 1999 |
|---|---|---|---|---|
| none | 328 of 329 | 339 of 340 | 328 of 329 | 339 of 340 |
| 5 ms | 324 of 324 | 321 of 322 | 324 of 324 | 321 of 322 |
| 10 ms | 345 of 347 | 334 of 338 | 344 of 347 | 334 of 338 |
| **all** *(S11)* | **997** | **994** | **996** | **994** |
| after S7 | 997 | 994 | 995 | 992 |
| before S7 | 997 | 994 | 987 | 978 |
| before S5 | 655 | 687 | 950 | 953 |
| finished the 90° turn | 978 | 979 | 977 | 980 |

9 never started (reason 24). With the belt none fell; on the older drive robot 101 did, which is at the edge (4 of 40 runs with other noise; in S9 7 of 40).

| Of those that stood, robots 0 to 999, belt | Median | 95 % | Worst |
|---|---|---|---|
| Sway sideways, standard deviation | 0.09° | 0.17° | 0.34° |
| Sway front to back (before S7: 0.27° / 1.15° / 3.13°) | 0.21° | 0.65° | 1.50° |
| Largest lean after the two pushes (before S7: 2.8° / 4.7° / 8.6°) | 2.7° | 4.3° | 5.7° |
| Fastest reaction wheel (the rules stop at 72 and 85) | 56 | 61 | 71 |
| 90° turn, error in truth (before S7: 0.4° / 7.6°) | 0.4° | 1.3° | not finished |
| Balance-point estimate, error (before S7: 0.07° / 0.26° / 0.57°) | 0.04° | 0.13° | 0.27° |

**Robot 1862**, the one that rocked by 8° and ran away in S4 without any extra delay. Cause: on most robots a rolling wheel pushes the body back a
little, which calms the position hold; this one's numbers cancel that push, so the strong position hold of S4 winds up a slow swing
([S5-LOG.md](history/S5-LOG.md)). It now stands on both drives; until S9 it still ran away on the older one.

### Ten thousand robots a set *(S11, again in S12)*

Robots 80000 to 89999, none of them used for any decision ([figures/campaign.json](figures/campaign.json), `python firmware/scripts/campaign.py`). 39 or 40 of each set never started: sensor too noisy (reason 24).

| Set, 10,000 robots each | Fell or were stopped: belt | older drive | Finished the 90° turn: belt | older drive |
|---|---|---|---|---|
| normal: pushed both ways, driven, turned | **5** | **5** | 9823 | 9814 |
| mixed: both pushes at once, round a curve, pushed while turning | 8 | 11 | 9793 | 9789 |
| pushed twice as hard | 146 | 46 | 9681 | 9773 |
| belt slack from 0 to 20 counts | 7 | – | 9812 | – |
| sensor 15 ms later than identified | 53 | 321 | 9432 | 9296 |

- The 5 on the belt all fall faster than 98 % of the robots do (the fastest recorded fit, plant 4, made faster still). On the older drive all 5 have that model's weakest drive, plant 13.
- Twice as hard is beyond what M2 asks: the drive wheel's own rules (SF-5, SF-6) end those runs within half a second of the push.
- With a fault each (`fault_campaign.py`, 20 faults, 10,000 robots a drive): 19,919 of 19,919 as specified *(S12; S11: 19,918)*. The one that was missing (81679) was lifted in perfect balance and rested for 14 s; the clock for the hands waits for that now, as the owner decided (Q33).
- *(S12)* The same robots as in S11, so the differences are the heading hold's (Q34): more turns finished in every set, and on the older drive 2 to 7 more falls in 10,000. The belt, the closer model, has none more.

**Read all of it with care.** All of these robots come from one family of models, fitted to recordings of the original program. What no model here contains: a soft or uneven floor,
a flexing frame, a belt that slips or stretches more with age, a weak battery.

## Values changed from the specification's starting values

The specification marks them *(default)*: to be tuned in S2 and S3.

| What | Starting value | Built in | Why |
|---|---|---|---|
| Common speed change per burst | 35 | 37.5 for each wheel | 35 turned the body too little on the heavier floor to finish 360° in 120 s |
| Turn rate in a burst | 40 °/s | 45 °/s | the same |
| Drive ramp | at most 24 units a second | 10 | keeps the lean while driving off under 5° (4.5° at most on the nominal plant) |
| Drive ramp when starting *(S9)* | 10 units a second | 6 (2 s to full speed); slowing down still 10 | with the older drive model, robots with a late sensor and a slow motor began to swing while starting to drive: of 10,000, 26 fell, now 4. No difference with the belt (8 and 9) |

## Known weaknesses

- **Delay, still**: see the margins above. 10 ms more than identified are borne with little margin, 15 ms no longer by all.
- **Small commands** with a late sensor: a rocking at rest is likely, see above.
- **C1** lands within 0.08° of the balance point, a **360° turn** within 1.8°, in 19 of 20 simulated runs (M9, M10; the limits are 0.1° and 2°). Until S7 both passed or
  failed by chance (QUESTIONS Q23).
- **A blocked reaction wheel** (M4): since S9 noticed within 0.90 s in 2000 of 2000 simulated cases, 0.44 s in the middle, nearly always with reason 4. Before, 5 of them took up to 1.34 s: a body that stands calmly
  asks so little of the blocked wheel that nothing showed. Now what was asked of a wheel since its last encoder count is added up, and half a unit of speed without a count is a stall. Until S9 the model let
  a blocked wheel go on pushing the body, which a real one cannot.
- **Grabbed or lifted exactly at the balance point**: the reaction wheels may rest for seconds, then run up in half a second; SF-3 ends that within 2 s. Decided in S10 (Q27, [FABLE-S10](history/FABLE-S10.md)): the rest is no hazard.
- **Lifted with a weak drive motor**: the wheel ran at almost full command in the air without any rule seeing it. Since S11 SF-5's third clause ends that after 1 s (Q29). Left: a motor that ends at 18 counts a tick, whose command swings around 5000, took up to 3.4 s.
- **In the air the estimated pitch is wrong by 1° or more** while the wheel gathers speed: the accelerometer does not feel it, the filter takes out a push that is not there. No limit on the disagreement tells the air from the floor: a healthy robot
  disagrees by up to 23° for 0.1 s when it is pushed, a lifted one by 7 to 12. The safety rules therefore ask the gyro as well (SF-21).
- **The heading creeps** with a warming gyro (up to 1.5 °/s by the end): until S11 by about 50° a **minute** in the half-hour runs, now by 2.7° in the worst minute of the middle robot and by 13° in 19 of 20. That rests on the sensor's thermometer (Q30); without it about 33° are left. Nothing on the robot measures the true heading.
- **On a slippery floor the heading hold turned the robot round** *(found in S11, repaired in S12, Q34)*: each burst took the place where the body stopped as the new target, so every correction's error was kept. The target stays now, unless a burst gets less than
  0.3 of its way. Of 1000 robots on a floor that holds half as much to a fifth more, pushed for 5 minutes ([figures/heading-hold.json](figures/heading-hold.json)): more than 20° away 7 instead of 27, the farthest 36° instead of 1861°. With the older drive 6 instead of 29, 32° instead of 1817°.
  *(S30)* Those numbers are S12's. Since bench day 6 the model knows that rolling turns the body, and on it, more than 75° away: 2.0.4 103, 2.1.0 55 (the figure's file holds these); with the older drive 260 and 400.
  Left, by design: somebody who shoves it round by more than 15° again and again carries it away.
- **Turns on a floor with much grip are near their limits** *(S12)*: if the floor holds the robot a quarter more against turning than the model says, then on one with twice the friction a 360° turn takes 123 s (limit 118) and ends 5.9° off (limit 2). The first recorded turns will show which it is.
- **Long drives on a heavy carpet or with weak motors** *(S11)*: with both at random, 14 % of the robots on the belt and 63 % on the older drive do not last through 8 s each way ([S11-LOG](history/S11-LOG.md), step 1).
- **Direction of the drive command**: the recordings say a positive command counts the encoder *down*, the hardware chapter said up (HW-5).
  Decided by the owner (Q21): the recordings are right. The hardware layer turns it with one board value, found by bench test B3.
