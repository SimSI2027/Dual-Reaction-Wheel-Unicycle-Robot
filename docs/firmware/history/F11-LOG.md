# F11: the wheels' room before a turn

Session F11, 2026-12-25, clean-room mode, unattended, no robot, nothing written to a chip. The owner's order: every turn is one clean movement, also
after a drive and also the second one the same way. Everything here is simulation, on a model that is checked against
[flight 3](FLIGHT-3-LOG.md) first; what is not proven is in the last part.

## 1. The model against flight 3

**What "clean" means** (as in the flight's log): a quarter turn that stood within 5° of its aim after at most 2.0 s, in one sweep, and went less than 4°
the wrong way first. **Spent** is how fast the reaction wheels already ran, when the turn was asked, in the direction this sweep takes them (the mean of
both, in the firmware's units; negative = they had room). A turn in whose time "Come home" begins is left out.

`python firmware/scripts/turn_room.py --version 2.6.1 --against --robots 48` (its numbers in `figures/flight-3-against-model.json`): the flown turns of
both recordings, and 2.6.1's own code on 48 simulated robots a pattern, on a floor like the one flown on (3.65 by 1.3 m, hard on all sides, no carpet;
`room.py`'s new room "landing"). The app's pattern "brisk after drives" is in `motion.py` now and counts three times, as it was flown three times.

| Quarter turns, 2.6.1 | Flown | | Simulated | |
|---|---|---|---|---|
| **by the wheels' room** | clean | seconds | clean | seconds |
| room: spent −10 or less | 15 of 18 (83 %) | 1.3 | 850 of 1006 (84 %) | 1.2 |
| near rest: −10 to 10 | 8 of 14 (57 %) | 1.7 | 282 of 648 (44 %) | 2.0 |
| spent 10 to 25 | 1 of 12 (8 %) | 3.4 | 79 of 597 (13 %) | 2.9 |
| spent more than 25 | 0 of 14 | 4.4 | 49 of 655 (7 %) | 2.6 |
| all | 24 of 58 (41 %) | | 1260 of 2906 (43 %) | |
| **by what came before** | | | | |
| right after a drive | 10 of 28 (36 %) | 3.2 | 409 of 1382 (30 %) | 2.7 |
| the second of two the same way | 1 of 15 (7 %) | 4.2 | 198 of 804 (25 %) | 2.2 |
| after a turn the other way | 12 of 14 (86 %) | 1.3 | 621 of 672 (92 %) | 1.2 |

(My count of the flown turns has 58 where the log has 57, and 12 and 14 in the two lower rows where it has 10 and 15: turns at a class's edge and the
last turn of a run. The clean ones are the same.)

**What the model shows.** The flight's main finding, to within a few turns in each row: a turn is clean when the wheels have room and not otherwise;
right after a drive one in three is clean; after a turn the other way nine in ten. The wait before a second turn the same way is 1.28 s flown and 1.28 s
simulated.

**What it cannot show, said plainly.**

- **A bad turn is shorter in the model**: 2.2 to 2.9 s where the robot took 3.4 to 4.4 s. The robot needed a second sweep in every second such turn
  (1.4 to 1.6 sweeps a turn), the model in one of fifteen (1.07). So the model is **too kind to the second turn the same way: 25 % clean where 7 % flew**.
- **Standing is 2.7 times calmer in the model** (`silk.py`, which now counts every stand of a run and no longer only the one before the first move):
  sway 0.54° flown and 0.20° simulated, the heading wanders 3.9° in 4 s and 1.5°, the wheel rocks at 3.0 counts a tick (4.0 cm/s) and 1.1 (1.5 cm/s).
- **Jolt was foretold too low twice**: F10 said 199 for a turn, flight 3 flew 388 (soft) and 512 (brisk); F9 before it had been too low as well.
  Nothing in this session makes the model's jolt trustworthy: 2.7.0's jolt is given against 2.6.1's *in the same model*, never as a number the robot
  will show.
- **A turn asked while the wheel still rolls**: flown at 14.4 counts a tick (0.19 m/s) when the turn after a drive was asked, simulated 9.4: the
  simulated robot gets going sooner and is slower when the 3 s are over.

**The tyre, fitted again** (`python firmware/scripts/fit_flight3.py --write`, [its page](../../research/data-pack/results/flights-1-3-fit.md)). Held out
and named before any run of flight 3 was opened: flight 3's last start (`2026-12-25-b`, run 3) and, as in F10, flight 2's run 1, third try. With F10's
numbers the heading 2 s ahead is off by 3.7° standing, 2.8° winding, 23.2° turning and 12.3° driving on the held-out start; fitted to all three flights
3.4, 2.6, 20.3 and 11.4. The seven numbers barely move (the tyre holds 324 deg/s² instead of 334, lets go within 20 counts instead of 16). **Decided:
F10's numbers stay in `motion.py`.** A refit that gains a tenth is no reason to change the robots every earlier figure was made with, and what is wrong
is not a number: on flight 3 the body turned 7 to 12° further than the model's tyre lets it for the same change of the wheels, in turns that were asked
with the drive wheel still rolling. While the wheels wind up the tyre is right where the wheel stands (0.043° of creep a unit flown, 0.052 foretold);
the real robot creeps more only because it rolls while it winds.

**In honesty about the held-out run**: it was named and the fit was run before I looked at it; afterwards the per-turn lists I printed to find the
causes below include its turns. No number of the model was chosen from them.

## 2. The wheels' room

**What decides a turn** (flight 3, and the model with it): how fast the reaction wheels already run, the way the sweep takes them, when the turn is
asked. A brisk quarter turn costs 117 units of A + B; 2.6.1 wound to 124 at most and planned a sweep so that no wheel passed 70. A turn that begins
with more than about 10 spent must wind up first; while it winds, the body creeps the wrong way (0.04° a unit while the drive wheel stands, 0.09 while
it rolls at 1 to 2.5 counts a tick, 0.21 up to 5: flown), and that is the turn that is not clean.

**What 2.7.0 does** (turning laws 1 to 3, a turn that was asked for; [CT-11 and CT-12, 2.7.0](../../firmware-spec/03-control.md)):

1. *More room.* Wound up to 140 of A + B (124), a sweep planned so that no wheel passes 76 (70), pushing no harder from 80 (76). The stops stay
   where they are: 90 for 1 s.
2. *Less left behind.* After the sweep the wheels are let down to 20 (50), for up to 3 s (2); the body may stay 1.5° short of its course for it (0.5).
3. *Only while the wheel stands.* The quick wind-up and let-down run at full rate only while the drive wheel, smoothed over a quarter of a second,
   rolls slower than 0.4 counts a tick; from 1.0 on at a tenth.
4. *No wait for wheels that are apart*, unless the planned sweep would take one of them past its room, and then 1 s at most (2.6.1: whenever A and B
   were more than 13 apart, up to 3 s: the wait of every second turn after a drive).
5. *A half turn that goes the way its wheels can pay for* was built, and taken out again on the last day (part 5: the laps and the gyro's scale).
   A turn goes the way round it was asked; the way home chooses front or back by what its wheels cost, as 2.5.0 did.

**The soft law (0) turns as 2.6.1 does.** With the larger room a soft sweep took a wheel to 81 in acceptance test M21 and three unit tests of the
soft turn failed; the soft law's sweeps cost about 150, and no numbers came out of the runs that make it better in the model. It is as flown.

`python firmware/scripts/turn_room.py --flight hard --robots 24` (the hard kind only: quarter turns right after a drive and two the same way, the brisk
law; `--flight 3` is flight 3's own patterns, where a third of the turns come after a turn the other way and are clean anyway):

| Quarter turns, brisk law | Flown, 2.6.1 | 2.6.1 simulated | 2.7.0 simulated |
|---|---|---|---|
| **Hard turns** (`--flight hard`, 1776 turns): right after a drive | | 448 of 768 (58 %) | 477 of 768 (62 %) |
| the second of two the same way | | 262 of 1008 (26 %) | 618 of 1008 (61 %) |
| all | | 710 of 1776 (40 %) | 1095 of 1776 (62 %) |
| the wait before the body moves | | 0.88 s | 0.33 s |
| whole runs | | 144 of 144 | 144 of 144 |
| **Flight 3's patterns** (`--flight 3`): right after a drive | 10 of 28 (36 %) | 217 of 692 (31 %) | 189 of 689 (27 %) |
| the second of two the same way | 1 of 15 (7 %) | 102 of 403 (25 %) | 204 of 403 (51 %) |
| after a turn the other way | 12 of 14 (86 %) | 308 of 336 (92 %) | 311 of 336 (93 %) |
| all | 24 of 58 (41 %) | 643 of 1455 (44 %) | 720 of 1452 (50 %) |
| whole runs | | 157 of 168 | 156 of 168 |

| By the wheels' room, hard turns | 2.6.1: turns | clean | 2.7.0: turns | clean |
|---|---|---|---|---|
| room: spent −10 or less | 368 | 294 (80 %) | 345 | 296 (86 %) |
| near rest: −10 to 10 | 416 | 261 (63 %) | 389 | 287 (74 %) |
| spent 10 to 25 | 292 | 90 (31 %) | 715 | 490 (69 %) |
| spent more than 25 | 700 | 65 (9 %) | 327 | 22 (7 %) |

**What made the difference**: fewer turns begin with spent wheels (700 of 1776 with more than 25 spent became 327, because the turn before left 20
and not 50), and a turn with 10 to 25 spent is clean in 69 % and no longer in 31 % (the larger room pays for it without a wind-up, and it does not
wait for wheels that are apart). A turn that begins with more than 25 spent is as bad as it was.

**The aim, 9 of 10, is not reached**: 6 of 10 in the model, and the model is too kind to exactly these turns (part 1: 25 % where 7 % flew). What is
left is the creep: every unit let down or wound up turns the body, so the let-down ends 1.5° short with the wheels at 30 to 60 after a long sweep, and
the next turn the same way starts spent. **In flight 3's own patterns the turn right after a drive is no better (27 % after 31 %)**: there the app
asks for the turn while the wheel still rolls at 9 counts a tick, and the turn waits for the stand. Flight 4 asks for no turn while it rolls.

**What was weighed and not built**, by simulated runs:

| Idea | What the runs said | Decision |
|---|---|---|
| A quicker sweep (brisk: 132 °/s at most) | hard turns clean: 55 % at 120, 62 % at 132, 65 % at 144, 68 % at 156, 72 % at 180; jolt 323, 362, 374, 397, 422; from 144 on one run in 144 lost its way (home 0.9 m), from 156 on 2 runs broke off | stays 132: SF-8 takes a gyro reading 150 °/s from the last one for no sample, and the heading is counted from those samples. Each 12 °/s is worth 3 points; it needs SF-8 widened first, which is a safety change for another day |
| Use the wheels up to the stop (90) | the sweep's plan to 76 and no harder push from 80 keeps every wheel under 81 in all runs | 76 and 80 |
| Bring the wheels back during the drive | while it rolls the tyre holds a fifth of what it holds standing (the flown creep, above): a unit let down turns the body five times as far, and the drive's own steering needs the wheels | not built: the wheels are let down standing, after the sweep |
| Wind up further before a long sweep, so that it ends lower | flight 4's laps: drives cut short by spent wheels 6 and 17 without, 4 to 7 and 10 to 24 with; hard turns clean 61 %, 50 %, 33 % as the rule tightens | not built |
| Rolling forward winds the wheels one way, back the other | a drive of 83 cm forward winds A + B by about +30; the way home picks front or back by what its wheels cost (2.5.0), a dash makes its wheels ready (2.6.0) | built as "a half turn goes the way its wheels can pay for", and taken out again: flight 4's laps turn left and right in turn, which the gyro's scale needs more (part 5) |

## 3. Staying on course

**How much of the flown 2 to 20° comes from how a drive begins** (flight 3, the 36 straight drives; the firmware's course from its own notes):

| The drive began | Drives | Most off its course, middle (worst) |
|---|---|---|
| facing its course within 2°, wheels fresh | 9 | 2.0° (5.1) |
| more than 2° off (the turn before it had not arrived) | 10 | 7.0° (18.8) |
| with spent wheels (30 or more of A + B) | 17 | 6.7° (20.8) |

So two thirds of it is the beginning. Most of what the heading then shows against the course is the firmware's own aim back onto its line (up to
8°), which is wanted. **The model does not show this**: its drives go 1.5 to 1.9° off however they begin.

**What 2.7.0 does**: *no drive begins until it faces its course within 2°* (a direction asked for while it is further off waits, 2.5 s at most; the
law's own sweep is made from 1.6° off after 0.15 s of calm while a drive waits); *it steers back onto its line* (2.5.0's: 6° for 5 cm beside it, 8° at
most; now also in a drive by distance, part 5); *sideways error does not add up from leg to leg*: the line of every leg goes through the plan's place, which is counted along the
course and not along the path that was really rolled, and at the end of a drive by distance the plan's place is where the order said. What the
wheel is beside its line when a leg ends, the next leg takes out.

Flight 4's figures by lap are in [FLIGHT-4](FLIGHT-4.md): the largest distance from the middle line, run by run.

## 4. Come home stops at home

**The fault** (flight 3, `2026-12-25-b`, run 2): "come home" began 11 cm from home and the robot drove to 1.37 m. The record shows the body leaning
+0.3° before the order and −2.2° after it: the balance point had moved by 2.5° (why is not known: the floor, the battery's place, a belt). The pitch
trim may be 1.5° and learns 0.045° a second, and only while the plan stands; it was 2° behind when the drive home began, the wheel ran at 14 counts a
tick for a plan of 8, went past home, and after one touch the way home gave up.

**The test that fails first**: acceptance M22, 18 robots (9 plants, the balance point moved by +2.5 or −2.5° as "come home" begins), must stay within
0.5 m all the way and say "home" within 0.15 m. 2.6.1: none of 18 (0.4 to 5.6 m). **2.7.0: 17 of 18**; the one that misses is taken for being at a
wall when its wheel runs ahead of its plan, falls behind, and ends on SF-5 after 20 s, 0.85 m out.

**The mend** ([CT-24](../../firmware-spec/03-control.md)), on the way home and in a drive by distance only: the trim may be 3.5°; a hold on its place
that stays used the same way by more than 90 counts lets the trim learn up to 27 times as fast; a plan that has come down stands after 0.5 s at the
latest. Home that is passed or missed is one more try (5 in all); so is a touch on the way, wall or side, twice at most: with five tries after
touches one simulated run stood at a carpet's ridge for 67 s, and the app's pattern gave the run up after its 75. **Elsewhere the trim is 2.6.1's**:
with the faster trim everywhere the roll estimate of acceptance M11 came out 0.12 to 0.2° wrong (limit 0.1) and M6's step back was too fast.

## 5. A drive by distance, and flight 4's five runs

The owner's order during the session: one run tests one thing, many times over; a lap is driven by distance, not time; "if a run needs a new order,
add it". **Command `65`** (PR-25, CT-25): signed quarter turns of the drive wheel, 1 to 40 either way; flight 4 uses 16 (83 cm). The firmware drives
with a stick of its own, faces its course first, slows with the way that is left and stands; note 9 says how far the wheel rolled and how far beside
its line it stands.

- *It stopped 13 cm late at first* (simulated: 1 drive in 10 more than 22 cm): the wheel follows a plan that slows down about 0.8 s late. The way
  left is now counted less what the wheel rolls in that time: **1.3 cm beyond in the middle, 1 in 10 more than 3**.
- *It fell once in 12 runs*: at a drive's end the wheel, which had run ahead of its plan, slowed first, was 677 counts "behind", and was taken for a
  wall; the gentle answer to a wall that was not there let the robot fall. In a drive by distance no wall is told any more by a wheel behind a
  plan that itself slows down. (Not in a stick's drive: there the rule made 8 of 24 simulated robots push on at a cushion until their reaction
  wheels were spent; `decide.py` showed it.)
- *Spent wheels cut it short*: it now stands, lets them down to 30 of A + B and goes on, up to 4 times. And *it set out with spent wheels*: a half
  turn leaves 60 to 90 in them, the drive after it was cut within two seconds, went on, was cut again, and 1 simulated robot in 24 lost a metre
  along the floor in six laps. Before it sets out, wheels beyond 55 either way are let down to 30, standing, for 4 s at most. The two lap runs and
  the wall run, 24 robots each, without and with a gyro 1.5 % off: **143 of 144 runs whole with it, 139 without; the worst last lap 0.4 m from its
  start, without it 1.6 m**; the runs take 8 to 19 s longer. (Tried beside it: from 70 on, down to 45 only, for 2 s at most: 137 to 140 whole.)
- *The laps and the gyro's scale*, found on the last afternoon: `flight4.py --gyro 1.5` plays the runs with a gyro whose scale is off by up to
  1.5 % either way, which the robot cannot know: a half turn is 2.7° short or long. 2.7.0 had a rule of this session, "a half turn goes the way its
  wheels can pay for"; after a forward drive that is the same way round every time, the error added up, and after six laps the direction was 4.5°
  off in the middle and **21° in 1 run in 10**, the lap's end 12 and 19 cm from its start. Three mends, simulated on the same robots:

  | Six simple laps, gyro 1.5 % off: middle, 9 in 10 | Direction | Lap's end from its start | From its line | "Home" at the end |
  |---|---|---|---|---|
  | a half turn the way its wheels can pay for (as built) | 4.5°, 21° | 12, 19 cm | 10, 19 cm | 10, 19 cm |
  | turns as asked, every lap left then right | 1.9°, 4.0° | 14, 20 cm | 12, 19 cm | 14, 19 cm |
  | **turns as asked, the laps take turns: left-right, right-left** | **1.3°, 3.6°** | **2.0, 4.8 cm** | **0.9, 2.4 cm** | **1.8, 3.1 cm** |

  With turns as asked the direction holds, but the leg back runs 2.7° askew to the same side every lap; laps that take turns put that to both
  sides. **The rule is taken out; a turn goes the way round it was asked; `motion.FLIGHT4`'s laps take turns.** The cost without a gyro error:
  one half turn in ten takes 8.5 s instead of 4.2 (its wheels are wound the wrong way after the drive), the run 7 s longer.
- *It held its heading and did not come back onto its line*: the line's steering looked at the stick before the firmware had moved its own. Seen
  in the robot's own notes of a simulated run: 4 to 6 cm beside its line at the end of every leg, a centimetre more each lap. Mended: after six laps
  **0.9 cm from its line in the middle, 2 at worst** (before: 1.6 and 11; in the fast laps 1.5 and 3 after 2.0 and 34).

The five runs are `motion.FLIGHT4`; `python firmware/scripts/flight4.py` foretells each lap by lap (the tables are in [FLIGHT-4.md](FLIGHT-4.md), the numbers in
`figures/flight-4-by-lap.json`). **The app does not have them yet**: the patterns, the frame and the two notes are for the bench session
(CLAUDE.md has the rule: only `79 78 65 hi lo` with 1 to 40 either way, only as a step of a flight pattern).

## 6. A touch from the side

The owner: start 7 of flight 3 went off course into a wall sideways, and that ended it; runs before it touched walls too. Wanted: a touch from the
side, or while turning, is felt as a wall: let go, move away, go on.

**What the flown data says**: no touch from the side was recorded as one, so there is nothing to fit. A jolt of the heading does not tell one: in
free drives the heading's rate changes by up to 58 °/s within 40 ms (99.9 % under 38), standing by up to 50, in a sweep 57; at the walls that were
noted 6.5 to 87.

**What 2.7.0 has** ([CT-23](../../firmware-spec/03-control.md)): *in a drive*, a heading more than 8° off what the steering asks for 0.25 s, once it had
been within 4°, with wheels that have room: the plan lets go as at a wall, it rolls back 15 cm, and where it faces is its course. *In a sweep*, the
body 15° behind the sweep's plan and all but standing for 40 ms while the wheels push with room: the sweep lets go, the body turns 4° back, the turn
is over. Note 10 tells either; on the way home the next try turns the other way round.

**What the simulation says** (`python firmware/scripts/side_touch.py`: the 3.65 by 1.3 m room, started 25 to 35 cm from a side wall and 12 to 30°
towards it, or 10 cm from it for the turns; the contact is a guess: a body 20 cm long and 12 cm wide, a wall that pushes back, tips and twists it):

| Run, 12 robots | Whole without the answer | with it | Touches | Told |
|---|---|---|---|---|
| out and back, towards a side wall | 3 | 3 | 29 | 0 |
| turns the same way, beside a wall | 1 | 1 | 26 | 0 |
| half and full turns, beside a wall | 5 | 5 | 37 | 0 |
| the same three with a softer wall (a sixth as stiff) | 6, 11, 9 | 6, 11, 9 | 40, 107, 40 | 2, 0, 0 |

**It saves no run in this model.** A touch at a sweep's 120 °/s throws the simulated body over within 0.3 s (roll 4°, a wheel at its limit, down)
before either rule has seen enough; with the softer wall the robot mostly stays up by itself. In the open room neither rule is told once in 60 runs,
so they cost nothing there. **Not proven either way**: whether a real touch is like the guess, and whether the answer helps. The honest protection
is part 3: stay on the line, so that the wall is not met.

## 7. The small points

- **"It keeps rolling at 4 to 6 cm/s when it should stand."** It is the stand itself: the drive wheel rocks under the body as it balances, 3.0 counts
  a tick (4 cm/s) flown, about a centimetre to and fro twice a second; no plan asks for it. The model's stand is 2.7 times calmer (part 1), so nothing
  here could be chosen by simulated runs that makes the stand itself calmer. What 2.7.0 does with it: the quick wind-up and let-down wait for the
  smoothed wheel speed (part 2, point 3). **No sweep while it still rolls** is a small point since the owner's word about start 7 and has nothing of
  its own.
- **The wall straight on and the first seconds after the hands**: not worked on, as ordered ("only if time is left"). The wall's rules are 2.5.0's
  with the one change of part 5.

## 8. The decision

`python firmware/scripts/decide.py --old 2.6.1 --new now --robots 24` ([its figures](../figures/decide-2.7.0.json)). The rule is the owner's for this
session, and `decide.py` now has it: **clearly better in clean turns** (the hard kind, by `turn_room.py --flight hard`; clearly = ten in a hundred
more) **and no worse in starts, drives, home, wall and whole runs** (every line of F10's table on flight 3's four runs, and the start's jolt).

| 24 robots a run | 2.6.1 | 2.7.0 | |
|---|---|---|---|
| clean quarter turns of the hard kind | 710 of 1776 (40 %) | 1095 of 1776 (62 %) | clearly better |
| ... right after a drive | 448 of 768 (58 %) | 477 of 768 (62 %) | |
| ... the second of two the same way | 262 of 1008 (26 %) | 618 of 1008 (61 %) | |
| the wait before a turn moves, flight 3's runs | 0.72 s | 0.72 s | no worse |
| dashes that end early, wheels spent | 7 % | 7 % | no worse |
| the start: jolt (peak) | 155 (520) | 155 (520) | the same code |
| a turn: jolt (peak), the run that compares worst | 291 (748) | 296 (777) | no worse |
| a drive's beginning | 95 (254) | 97 (264) | no worse |
| the end of a run | 98 (246) | 106 (279) | no worse |
| a touch at the wall | 401 (1340) | 401 (1340) | the same |
| direction and place after 24 turns | 0.8°, 2 cm | 1.1°, 2 cm | no worse |
| home | 2 cm, 1.2° | 2 cm, 1.1° | no worse |
| whole runs of the hard turns | 144 of 144 | 144 of 144 | |
| whole runs in the room | 96 of 96 | 96 of 96 | no worse |

**2.7.0 flies by the rule.** Two things the table does not hide: the aim of 9 clean turns in 10 is **not reached** (6 in 10 in the model, and the
model is too kind to exactly these turns, part 1); and F10's two "better" lines are only "no worse" here, because flight 3's four runs fly the soft
law, which 2.7.0 leaves as it flew.

The rule earned its keep twice on the last day's code: the first table said NO for dashes that end early (8 % after 7 %; the rule against a false
wall, which is now only in a drive by distance) and showed one run given up at a carpet's ridge (the way home now tries twice after touches, not
five times).

## 9. What I decided without asking

- **The soft turning law stays as it flew.** The brisk law got the wheels' room; a soft sweep with the same rules was not clearly better in the
  model and would have changed what flight 3 measured.
- **A sweep stays at 132 °/s.** Quicker is cleaner in the model (120: 55 % clean, 132: 62 %, 156: 68 %, 180: 72 %) but its jolt grows with it (323,
  362, 397, 422), two runs of 144 broke off at 156 and 180, and SF-8 takes a gyro sample that differs by more than 150 °/s from the last for no
  sample. The answer to "how quick is best": no quicker than now until a flight shows the jolt the model cannot foretell.
- **A brisk sweep is planned so that no wheel passes 76** (2.6.1: 70) and pushes no harder from 80; the stops at 90 for 1 s stay untouched (part 2).
- **2.7.0 was frozen four times on the last day**, each time with the quick suite, the delay's proof and a new sum: after the drive by distance
  stopped where ordered; after it steered onto its line; after `decide.py` said no (a false wall, a way home that tried too long); and after the
  gyro's scale showed in the laps (turns as asked, the let-down before a drive sets out). Only the last sum is in the plan and the ledger.
- **The detectors for a touch from the side stay in**, though the model shows no run saved (part 6): they cost nothing in the open room, and the
  robot's notes will say on flight 4 whether a real touch is told.
- **Flight 4's tape** is on the middle line, 1.3 m from an end wall, facing it: the laps of 83 cm then stay 47 cm from that wall and have 2.35 m
  behind, and the wall run meets the wall by a drive by distance of 1.66 m that the wall ends. **The laps turn left and right in turn, and the next lap right and
  left** (part 5), so that an error of the gyro's scale adds up neither in the direction nor to one side; the owner's "turn around" does not say
  which way.
- **A run of flight 4 that breaks off is not flown again** (the owner: it costs only its own test).
- **`decide.py`'s rule was changed to the owner's words for F11**, and the old one is still in its text.
- **The constants a study changes keep their `#ifndef`**: `turn_room.py --study` and the scratch studies need them, and the chip's build is the same.
- **`versions.py` does not list flight 4** before it is flown; **CLAUDE.md** has the drive by distance, the half and full turns, flight 4's five
  runs and "no video" as the owner ordered them in this session.
- **No video**: taken out of the ledger's plans and the spec; the tape is the starting mark, and the owner says "on" or "off" after each run.

## 10. How well the model foretold flight 3, and what is not proven

**Foretold well**: which turns are clean (by the wheels' room: 83, 57, 8 and 0 % flown, 84, 44, 13 and 7 % simulated; all 41 % and 43 %), the wait
before a second turn the same way (1.28 s both), the creep while the wheels wind up. **Foretold badly**: jolt, twice too low (199 foretold, 388 and
512 flown); a bad turn's length and its second sweep (the model is too kind to the second turn the same way: 25 % where 7 % flew); the stand, 2.7
times too calm; the heading in a turn asked while the wheel rolls (7 to 12° further on the robot).

**Not proven**, in the order in which it matters:

1. **That the robot's turns get cleaner as the model's do.** The gain is in the class the model is too kind to. A fair reading: clearly more clean
   turns than flight 3's 41 %, and fewer than the model's 62 %.
2. **Jolt.** 2.7.0's turn jolt is 2 % above 2.6.1's in the same model; what the robot shows is unknown.
3. **The drive by distance on the robot**: where it stops (1.3 cm beyond in the model, whose wheel is slower when a drive ends), and that the line's
   steering holds a line on a real floor.
4. **A touch from the side**: neither that it is told nor that the answer helps (part 6).
5. **The fast laps**: 1 simulated robot in 24 still shifts up to a metre along the floor in single laps, after drives that spent wheels cut short
   again and again, and runs out of its 420 s in lap 8. **The gyro's scale**: 1.5 % is a guess; flight 4's run 2 will show it.
6. **The wall straight on and the first seconds after the hands**: not worked on.
7. Nothing was run on a robot, and nothing was written to a chip.
