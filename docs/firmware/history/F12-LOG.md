# F12: why the robot is restless

Session F12, 2026-12-25, clean room, the owner away. No robot, nothing written to one. **2.7.0 stays the firmware for flight 4; the result is a
better model, what it foretells of flight 4, and a candidate 2.8.0 that is built and was not chosen.** The data and the finding in full:
[results/restless.md](../../research/data-pack/results/restless.md). The plan: [FLIGHT-4.md](FLIGHT-4.md).

## 1. Was the idea right, and what the model was missing

The idea: the real robot never stands still, the model hides it, and a wheel that rocks loses its hold, so winding the wheels turns the body.
**Half right.** The robot is restless and the model hid half of it; but the cause is not a rocking wheel.

- **The chief of staff's slow swing** is there in size (43 and 53 % of the pitch's movement under 0.6 Hz on flights 2 and 3; flight 1: 19 %; the
  model: 10 %), but it is **a lean and a crawl one way, not a swing**. `silk.py`'s 0.54° is mostly the 2 to 4 s after the hands. In stands in
  mid-run the robot sways 0.26° over all flights (0.37° on flight 3); the model as it was: 0.17°.
- **What was missing: after every turn the robot believes a roll that is not there.** In the calm half seconds after turns, +3.2, +0.6 and +1.7 %
  of the turn's angle on the three flight days (the model: −0.06 %); the reaction wheels run apart by 47 times that on every day, and the drive
  wheel leaves its place by 3 to 5 cm. **The sensor's two halves do not fit as `board_config.h` says**: the gyro's axes are turned a little
  against the accelerometer's upright, beyond what bench day 6 measured. One term in the model (`world.FLOWN`: 1.2 % of a turn read as roll, 0.7 %
  as pitch the other way, fitted to flight 3 without the run held out) gives the believed roll (+1.5 %), the wheels apart (+77 %; flown +80) and
  the creep. The held-out run (15 calm half seconds) is too short to judge alone: wheels apart +61 ± 22 %; the better model +77, the old one −7.
- **The suspects of the order**: the hold on its place against the pitch trim is an effect, not the cause (the step back to its place after the
  false lean). A balance point that moves, friction and slack, the sensor's lateness: not needed for this, not ruled out for the rest.
- **What is still missing**: a tyre that rolls slowly lets go about twice as much as the model's (flown creep of the heading per unit of A + B at 1
  to 2.5 counts a tick: 0.18; the model: 0.08); the drive wheel rocks 2.1 counts a tick flown, 1.3 in the model; the hands at the start.

## 2. Does the better model foretell what the old one got wrong?

2.6.1 on flight 3's runs, every simulated robot with flight 3's size of the misfit:

| | flown | the model until F12 | the better model |
|---|---|---|---|
| stands in mid-run: sway, ° | 0.37 | 0.17 | 0.36 |
| the wheel's travel in a stand, counts | 516 | 89 | 215 |
| clean turns, all | 41 % | 43 % | 37 % |
| the second of two the same way | 7 % (n = 15) | 25 % | 20 % |
| the second the same way takes, s | 4.2 | 2.2 | 2.6 |
| a turn's jolt in the hard turns, °/s² | 424 (388 and 512 on the two days) | 302 | 340 |

**The stand: yes. Second turns and long bad turns: a step towards the flown figures, not there. The jolt: no.** In `decide.py`'s measure a turn's
jolt is about 210 on every version and both models, where 388 and 512 flew: the misfit does not explain it.

## 3. A calm stand

The aim was half the flown sway and rocking. **Not reached, and not provable on this model**: its drive wheel rocks less than the real one to begin
with. What the candidate does (the misfit known in the board file and learnt, part 6) on the better model, 24 flight robots whose misfit is 0.35
to 1.5 times flight 3's:

| | flown | 2.6.1 | 2.7.0 | candidate 2.8.0 |
|---|---|---|---|---|
| stands in mid-run: sway, ° | 0.26 (flight 3: 0.37) | 0.23 | 0.29 | 0.19 |
| the wheel's travel in a stand, counts | 516 | 189 | 252 | 165 |
| the wheel rocks, counts a tick | 2.1 | 1.3 | 1.3 | 1.2 |
| believed roll left by a turn, % of it | +0.6 to +3.2 | +1.50 | +1.39 | −0.20 |
| all stands of the four runs (`decide.py`): sway, °, on the usual robots and on unseen ones | 0.54 (`silk.py`) | 0.23, 0.20 | 0.22, 0.20 | 0.20, 0.21 |

Stands after turns are calmer by a third; the stand as a whole is not. Strength against pushes is unchanged (M6, M11 and M19 pass as before).

## 4. Turns: what limits them

The aim was 9 clean of 10, also the second the same way. **Not reached: 59 of 100 hard turns with the candidate (2.7.0: 46; 2.6.1: 31), 57 of
100 second ones the same way (38; 19).** What limits it is physical, and the numbers say where (candidate, 1,008 hard turns, by the reaction
wheels' speed on the sweep's side when the turn is asked):

| wheels when asked | under −10 | −10 to 10 | 10 to 25 | 25 to 40 | 40 to 55 | over 55 |
|---|---|---|---|---|---|---|
| clean | 79 % | 71 % | 72 % | 9 % | 4 % | 0 % |

A quarter sweep costs each wheel about 37 of its 76 usable units (the tyre's scrub on the floor times the sweep's time). A second sweep the same
way needs them let down first, and the tyre holds only about 85 units a second of A + B without turning the body: **0.5 to 1 s of letting down,
which the 2.0 s of a clean turn do not have when the turns are asked back to back.** Winding faster turns the body the wrong way by more than the
4° allowed (the tyre creeps about 0.07° a unit). **What would lift it**: more momentum in the reaction wheels (heavier rims or a higher speed
limit); a tyre that scrubs less (narrower, harder, crowned); or turning while the tyre rolls slowly, where it lets go 2 to 4 times more easily
(flown, part 1) so that a sweep costs less. Asked with a second's pause between them, 7 turns in 10 are clean already.

## 5. Letting the PC work: `search.py`

`python firmware/scripts/search.py --minutes 60` tries settings of the wind-up, the let-down, the sweep, the trim and the stand (23 constants,
each built into its own copy of the firmware) on all cores: every constant alone, then combinations and steps from the best. It chooses on one
set of robots (three runs each: flight 3's brisk turns after drives, flight 4's turns the same way and out and back) and `--prove` plays the
chosen settings on robots it never saw and on worse ones (60 % more slack, a floor that holds 35 % less, a balance point that moves 2° in the
run). **No search ran 60 minutes**: three ran 10 to 15 minutes each (two were stopped because I changed the firmware under them); the last tried
166 settings.

- **The one thing it found: a gentler wind-up** (`HOLD_FLIGHT` 65 instead of 85 units a second). On 24 unseen robots: 65 clean turns in 100
  instead of 57; with more slack 65 instead of 54; on the slippery floor 49 instead of 40 (and 50 units a second there: 68). Combinations that
  were best while choosing (72 %) fell to 67 to 70 % on unseen robots and to 44 % on the slippery floor: chosen to their set.
- **Not taken**: with it the wait before a turn after a drive grows (0.78 to 0.97 s in the middle) and a drive's beginning jolts more (99 to
  112), and the rule says no worse. It is the first thing to try next, with the wait in the score.
- A balance point that moves 2° in the run ends a third of all runs with every setting (whole 67 to 72 %): no setting of the turn mends that.

## 6. The decision

By `decide.py` on the better model, 48 robots a run, on its usual robots and on a second set no choice was made on (figures:
[2.7.0](../figures/decide-2.8.0.json), [unseen](../figures/decide-2.8.0-unseen.json), [2.6.1](../figures/decide-2.8.0-against-2.6.1.json),
[unseen](../figures/decide-2.8.0-against-2.6.1-unseen.json)). Each cell: usual robots, unseen robots.

| | 2.6.1 | 2.7.0 | candidate 2.8.0 |
|---|---|---|---|
| clean hard turns (after a drive, two the same way) | 32 %, 31 % | 47 %, 46 % | **59 %, 59 %** |
| ... the second of two the same way | 20 %, 18 % | 38 %, 38 % | 57 %, 57 % |
| ... right after a drive | 49 %, 48 % | 59 %, 56 % | 62 %, 61 % |
| sway in the stands of the four runs, ° | 0.23, 0.20 | 0.22, 0.20 | 0.20, **0.21** |
| a turn's jolt, °/s² | 206 | 214, 202 | 216, 201 |
| a touch at the wall, jolt | 460, 524 | 437, 526 | 470, **655** |
| the end of a run, jolt | 95, 86 | 99, 88 | 105, **105** |
| the drive wheel rocks in the stands, counts a tick | 1.09, 1.07 | 1.07, 1.07 | 1.08, 1.11 |
| whole runs of the hard turns, of 288 | 278, 278 | 278, 277 | 287, 287 |
| `decide.py` says | | | **flies** on the usual robots, **does not** on the unseen ones |

**2.7.0 stays.** The owner's rule: the new one flies only if it is clearly better in standing and in clean turns and no worse in the rest. Its
clean turns are clearly better on both sets. Its stand is not (a tenth less sway on one set, none on the other), and on the unseen robots a touch
at the wall jolts a quarter more and the end of a run a fifth more. Taking the set on which it passes would be making a number look good.

**What speaks for the candidate, said as plainly**: flight 4's own five runs are not in `decide.py`, and there the difference is the largest of
the session. On the better model 2.7.0 keeps **89 of 120** runs whole (18 ended by the drive wheel's speed stop, 10 by a fall, 3 by the clock:
after half turns it creeps off its place until it meets a wall), the candidate **118 of 120**, with 6 walls touched where 2.7.0 touches 206 in
the four runs without a wall of their own. Quarter turns in run 2: 183 of 360 clean against 225. If flight 4 breaks off as foretold, the candidate
is the next version to fly; if it does not, the better model is too hard and the candidate's gain is smaller than it looks.

**The candidate**: commit `1dab46e` (taken out of `main` again by the commit after it), 115,664 bytes, SHA-256
`aeaafd0889298394cfcdd42a1088e446495174f7eed7bdaa1ab267d463a45256`, host tests all passed, the build's own run on the emulated chip good.
`versions.py` plays it as "2.8.0" in every script and on the demo page. What it is:

- `board_config.h` has the misfit as flights 1 to 3 show it on top of bench day 6's: 2.49° and −1.19° (2.2° and −0.5° until now).
- The filter learns what is still missing of the roll's part from its own turns (spec CT-26 in that commit): what is left of a turn in the calm
  after it, and only what turns to the left and to the right agree on; from nothing at each power-on; within ±3 % of a turn. The angles told do
  not change, so the stored balance point holds. Note 11 tells what it learnt.
- Acceptance test M23 (in that commit): 27 robots at 0.35, 1 and 1.5 times flight 3's size; after four turns a turn leaves 0.05° of roll that is
  not there (2.7.0: 0.34°, up to 0.7°).
- **On the flight robots the learning adds nothing that `decide.py` sees**: the same firmware with the learning switched off has the same
  figures. The gain is the board file's two numbers; the learning is for a day on which the misfit is another size (flight 2's was a third of
  flight 3's), and only M23 shows it.

To fly it: `git cherry-pick 1dab46e` in a clean-room session (or take back the commit that took it out), `quick_suite.py`,
`fill_and_build.py` (the sum above), and a plan that names it.

## 7. What I decided without asking

- **The acceptance tests' robots keep a sensor that fits its board file**; only the flight robots (`motion.flight_robot`) have the misfit, 0.35
  to 1.5 times flight 3's. So every acceptance test is as it was, and the campaign's history stays comparable.
- **The candidate lives in the history, not on a branch**: one commit, taken back by the next, so that `main` is 2.7.0's firmware byte for byte
  (`fill_and_build.py` gives 2.7.0's sum) and CI has one line to judge.
- **`decide.py`'s line for the stand**: sway in the stands of the four runs, clearly better from a tenth less; and a line for the wheel's rocking.
- **Jolt and sway of simulated runs are taken from what the firmware believes** (as the flown figures are), not from the simulation's truth.
- **The pitch's part of the candidate's board value is the three days' mean** (0.5 %), the roll's part flight 3's (1.2 %), which the learning mends.
- **The demo page** opens with 2.6.1 beside 2.7.0, the version that flies, in flight 4's first run on the better model; 2.8.0 is in its lists.
- **The gentler wind-up was not taken** (part 5).

## 8. Not done, and not proven

- **Point 5 of the order: a look at the first seconds, nothing changed; the wall straight on was not touched.**
  `python firmware/scripts/restless.py --beginning --sim --version 2.6.1`: when the motors come on, the flown robot is 2.8° off its upright
  sideways and 1.9° front to back in the middle of flights 2 and 3 (one start in ten: 3.8° and 4.5°); the model's hands hold it within 0.6° and
  0.2°. The catch then costs each reaction wheel 46 of its units (one start in ten: 62 to 69; the two apart by 88, one in ten by 125), in the model
  27 (53 apart), and the drive wheel goes 1,000 counts to and fro where the model's goes 180. From 4 s on both stand alike (front to back 0.2 to
  0.3° flown, 0.19° simulated; sideways 0.06° and 0.07°). **So the restless first seconds are the catch of a robot let go 2 to 3° off its
  upright, and the model's hands are four times too good.** Before a start can be made calmer on the model, its hands must let go as his do.
- **Not proven**: that the robot's misfit is this one term and nothing else. Three flights show its sign; its size was another on each day, which
  a fixed sensor should not do (the accelerometer's zero moving with its temperature is a guess). Flight 4 shows it: [the plan](FLIGHT-4.md) has
  the four figures it can be wrong in.
- **Not proven**: that the candidate's gain holds on the robot. It rests on the board file's two numbers being right for the day.
- The jolt of a turn is still foretold half as large as flown.
- The better model is still too kind where it was checked against a flight: 2.6.1 kept 5 of 8 runs whole on flight 3, the model 94 of 96.
