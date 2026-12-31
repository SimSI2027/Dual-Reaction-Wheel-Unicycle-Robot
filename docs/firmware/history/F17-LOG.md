# F17: the line, the waits, exact turns, and open firmware 2.9.3

Session F17, 2026-12-27, clean-room mode, unattended, no robot, nothing written to a chip. The owner's order: be more aggressive; rebuild how
turns, drives and standing work together; falls in simulation may go up to 3 in 100 if the movement becomes clearly smoother and more exact.
In this order: the line it slowly leaves, the wait before a drive, exact turns, the catch, the belt's slack, a drive that loses its link, the
wall. Everything below is flight 5 read again (10.7 minutes at 50 a second, five black boxes) and simulation. **2.9.3 has not run on the
robot.**

> **Corrected in F18 ([log](F18-LOG.md)).** The turn table below (parts 3, 8 and 9) compares 2.9.2 with a gyro up to 3 % off against 2.9.3 with a
> calibrated one, so it credits the turning law with what the calibration does. **Judged with the same perfect gyro**, 2.9.3's turns are hardly more
> exact than 2.9.2's (within 1° at 45, 90, 180, 360°: 82, 71, 60, 64 in 100 for 77, 68, 52, 46) and much rougher (half turns clean 33 in 100 for 76,
> 4.9 s for 3.2, 5.7° beyond for 3.1). The shorter waits are real (16 in 100 for 44) and the line is. 2.9.4 has the soft turns back; it is what flies next.

The plan of the flight: [FLIGHT-6.md](FLIGHT-6.md). The law as it is: [CONTROL.md](../CONTROL.md#293-what-it-does-differently-f17).
The rules: [CT-33 to CT-37](../../firmware-spec/03-control.md), [PR-26](../../firmware-spec/02-protocol.md), [SF-6](../../firmware-spec/04-safety.md).

**2.9.3: 119,808 bytes, SHA-256 `30ddc1e783b81c151347fc6d79431fa9767d7aaff778d61a96650fe34a9e90fb`**, from the sources of commit `b1c7b9d`
(`fill_and_build.py` gives this sum). `quick_suite.py`: PASS in 10.4 minutes.

## 0. The tools first

At 50 readings a second a row is the mean of 4 steps, not 8. `flight_report.py`, `not_silk.py` and `shake.py` now join two rows before they
count a shake, and join the recordings a lost link cuts a run into (2026-12-27-a to -e). Flight 5 shakes in 4 % of its seconds, not 16.
`versions.py` knows that 2.9.2 flew. New: `firmware/scripts/campaign17.py`, the campaign of this session (below, part 8), and in the model a
gyro whose scale is off (`ROOM_GYRO`) and one that was calibrated (`ROOM_GYRO_KNOWN`).

## 1. It slowly leaves its line: the gyro's scale

**The lead was right, in the model; the flight cannot say it, by its nature.** The robot's heading is its gyro's alone, so a scale error is
on course by its own count.

- **Flight 4 and flight 5 turned differently.** Flight 4's laps (2.9.0) turned as the app asked: left at one far end, right at the next
  (heading from -182 to +188°). Flight 5's (2.9.2) went the way the wheels could pay for, and after a drive forward that is the same way every
  time: every lap on one side (0 to +188°).
- **Why that adds up.** With a scale off by e, a half turn is off by 180 e in truth: 2.7° at 1.5 %. The leg back then runs 2.7° askew,
  4 cm beside the line after 83 cm. The half turn back takes the heading error away again, the place stays. Turned the same way round in every
  lap, every leg back runs askew to the same side: 4 cm a lap, added up. Turned left and right in turn, the legs lie askew to either side in
  turn and it cancels.
- **Simulated** (six laps of 83 cm out and back, 32 robots no choice was made on; where the last lap ends beside the line it set out on, in
  truth: middle, and nine in ten):

  | | No scale error | Scale off by up to 3 % |
  |---|---|---|
  | 2.9.2 | 2.7 cm (4.4) | **20.6 cm (37.0)**, home 19.5 cm (36.0) off while its own count says home |
  | 2.9.3, not calibrated: turns as asked | 1.2 cm (4.4) | **1.3 cm (3.4)**, home 2.2 cm (4.3) |
  | 2.9.3, calibrated to 0.1 %: the way its wheels pay for | | 1.9 cm (4.5), home 2.6 cm (4.8) |
  | 2.9.3, calibrated badly (1 %, left and right each by itself) | | 7.2 cm (13.7), facing 7.7° off at home |

- **What 2.9.3 does** (CT-33, CT-34). It can be told its gyro's scale, to the left and to the right apart (command `66`, two signed bytes in
  steps of 1/4000, RAM only, motors off; note 13 says at each start which scale the run flies with). The rate about the vertical is multiplied
  by it before it becomes heading. **Only with a scale that was told** does a half turn go round the way its wheels pay for; without, it goes
  the way it was asked, and the app's laps ask left and right in turn. So the line holds with or without a calibration, and a calibration
  makes each single turn true: a half turn within 1° by the truth in 62 of 100, where an uncalibrated one is on course by its own count and
  2.8° (5.0) off in truth.
  The first, second and last rows are 32 plain robots; the third and 2.9.2's 20.6 cm are the proof's 320 flights of ten classes (part 8).
- **A bad calibration is worse than none** (the last row): left and right measured apart, each 1 % off its own way, leave a heading error
  after every pair of half turns that nothing cancels. So the app sends **the mean of the two to both sides** unless they differ by more
  than the wall can explain (0.3 %), and three whole turns each way, not one: a degree of error at the wall is 0.1 % of 1080°.
- **The calibration** (two minutes, no measuring; the app's part, [APP-CHANGES](../APP-CHANGES.md) row 21): motors off, the owner holds the
  robot upright with one side flat against a wall, the app says "start"; three full turns to the left, flat against the wall again; the same
  to the right. The app reads the heading from the fast data before, between and after (it stands still at the wall each time: what the
  heading creeps there is the zero), and from the two sums the scale. It sends nothing but the frame at the end.
- **The gyro's zero in a run of 230 s.** After flight 4's and flight 5's runs the robot lay still for 6 to 7 s with the recording on, and its
  heading stood to 0.1° (the last digit): the zero is right to 0.015 °/s at rest, which would be 3.5° in 230 s **at most**, and nothing shows
  that it is that much. Within a run the telemetry does not carry the zero, and the firmware lets it follow by no more than 0.03 °/s. So the
  flight does not say; the calibration's three standstills at the wall will, for the first time.
- **A turn's slip** (model): the wheel's foot moves 0.9 cm (1.9) in a quarter turn and 1.7 cm (5.2) in a half turn, to no fixed side. With
  no scale error at all the last lap ends 2 to 3 cm beside its line: that is the slip's part, and it does not add up.

## 2. The wait before a drive

Flight 5: 91 s of waiting, 5 to 12 s each, up to 11° off its course meanwhile. **Why 2.9.2 is slow**: three things together.

1. A half turn was allowed to leave 80 of A + B in the wheels, on either side, and left 40 to 75.
2. A drive by distance did not set out with more than 75, and while it waited the wheels came down at 16 units a second (a constant
   of 2.5.0 for a standing robot, `CALM_LETS`); a turn's own let-down runs at 40 to 59 with the body within a degree, as flight 4 shows.
3. Letting wheels down turns the body by what the tyre creeps, and 2.9.2 then wound them up again to face its course before it set out.

**What 2.9.3 does** (CT-35: every move leaves the wheels ready for the next).

- A half turn lets its wheels down **inside the turn**: to 10 of A + B on the side a drive forward winds them further (rolling winds them by
  40 to 70 in 83 cm), to 50 on the side it unwinds them from.
- A drive by distance sets out with up to 25 on the winding side and 70 on the other; what is more comes down at 50 units a second while the
  drive wheel stands; and it sets out without waiting to face its course if it is less than 8° off: it steers there as it rolls.
- Simulated (part 8): a drive waits 0.4 s in the middle (that is the lean that begins any drive) where it waited 1.0, **more than a second
  in 18 of 100 where it was 50**; out and back alone: 22 for 66; off its course meanwhile 0.9° (2.0) for 1.6° (4.8). Six laps take 202 s
  for 231. **The aim (no wait over 1 s) is not reached**: one drive in five still waits, 1.5 s in nine of ten.

## 3. Turns: exact, and the wheels back before a turn is over

Flight 5's eight quarter turns the same way began with 21, 39, 80, 116, 143, 138, 129 and 164 of A + B, because 2.9.2's let-down stopped
where the body reached its course and called the turn over with the wheels still wound; from the fourth on the body went the wrong way
first.

**What 2.9.3 does** (CT-36, CT-35 b).

- **The let-down goes on until the wheels are down**, as long as that leaves the body no more than 4° short of its course; then, if it stands
  more than 1° off, **one small sweep** from slow wheels takes it there, planned exact, and the turn is over.
- **What a sweep costs must come off the wheels on a standing tyre, and the body creeps for every unit of it**: 5 to 6° for a quarter turn.
  It can creep before the sweep (the wheels are wound up first and the body turns the wrong way) or after it (the sweep goes beyond and the
  let-down brings it back). The first reading of this session wound everything up before: turns ended exact with slow wheels, and one in
  three began by swinging 2 to 4° backwards. **Now at most 1° before, the rest after, from up to 8° beyond** (2.9.2: 4.5). A half turn keeps
  the full wind-up: a drive follows it and would wait for what is left.
- Simulated, the true error half a second after the firmware says "over" (middle, nine in ten), and how many end within 1°, **2.9.2 with a gyro up to
  3 % off and 2.9.3 with a calibrated one** (F18: most of the difference is the calibration, not the law):

  | Turn | 2.9.2 | 2.9.3 | In one movement, 2.9.2 and 2.9.3 |
  |---|---|---|---|
  | 45° | 0.8° (1.9), 61 in 100 | **0.4° (1.4), 82 in 100** | 98 and 98 in 100 |
  | 90° | 1.5° (3.1), 33 | **0.6° (1.7), 73** | 91 and 92 |
  | 180° | 2.7° (5.6), 17 | **0.8° (2.1), 61** | 90 and 75 |
  | 360° | 5.6° (9.5), 5 | **0.8° (2.1), 57** | 27 and 10 |

  Quarter turns after one the same way, clean: 75 and 77 in 100. The wheel's foot moves 1.3 cm (3.6) in a quarter turn. A half turn takes
  4.9 s (7.0) where it took 3.3 (4.6): that is the price of the wheels being ready, and the drive after it gets it back.
- **The target (within 1° in 95 of 100, in one movement, at most 1 cm of movement) is not reached**: 82, 73, 61 and 57. Twice as many as
  before are exact, by the calibration above all (F18); one in four still is not. What is left is the creep of the tyre under the let-down, which differs from turn to turn by
  more than a degree, and a full turn, which is several sweeps.

## 4. The catch: located, not mended

Started again from the flown starts (the black boxes of flights 4 and 5, 200 a second).

- **What happens.** In the hard starts the robot is let go 1.6 to 2.7° in front, with the drive wheel already running at 6 to 10 counts a
  tick in the hand. The lean is caught within 0.5 s and 4 cm. **Then the wheel rolls on at 4 to 6 counts a tick for 1 to 1.5 s, 8 cm and
  more, while the body swings front to back 9 times a second**, half a degree each way, with the drive command a triangle between 800 PWM
  one way and 2300 the other, as steep as the belt's rule lets it rise. The catch's long way is that second, not the catch.
- **By the hands' angle** (27 flown starts, [catch-apart.md](../../research/data-pack/results/catch-apart.md)): let go 1.5° or more in front,
  14 cm in the middle; between -0.5 and +1.0°, 5.5 cm.
- **The model does not have it.** Its starts roll 2.3 cm; with hands on for 0.3 to 0.9 s and a faster raise 4.8 cm, and 42 of 48 stand
  quietly after. A model whose drive holds the body 1.7 times harder swings at 7.9 to 8.8 Hz in 14 of 25 starts; that is a lead, not a fit:
  steady rolling on the flights (81 to 88 PWM for a count a tick, plus 216 to 283) agrees with the model as it is.
- **Tried in the model that swings, and not taken**: the filter pulled harder to the accelerometer in the hands (the catch got longer:
  8.1 cm for 4.7), the plan taking the wheel's speed as the hands let go (no gain, a worse tail), the crossing of the slack by the wheel's
  speed (cost clean quarter turns), the firm law from 40 or 60 °/s, the command's steps halved, doubled and four times as steep (none cured
  the swing), a brake for a wheel that coasts (cost 8 starts in 320).
- **So 2.9.2's mend failed because its cause was not the cause**: the trim that begins behind is right for the 22 gentle starts and does
  nothing for a start let go in front that ends in the swing. The simulated catch is 3.9 cm (13.4) with either version. **Not mended.**

## 5. The shake and the belt's slack

- **Where the fast swing lives** (black boxes of flights 4 and 5, in pieces of 0.23 s): under the firm law with the wheel rolling above 3
  counts a tick, 89 % of the pieces swing; under the firm law standing, none; under the calm law rolling, 3 %. In the fast data of flight 5:
  18 % of the seconds in which the wheel rolls at 3 to 8 counts a tick, 7 % at 1 to 3, 3 % above 8, none standing; 37 to 44 % of the first
  4 s of a run (flight 4: 26, 16, 1, 2 %). It is the creep, and the second after a catch.
- **What 2.9.3 does** (CT-37), without knowing the cause: it follows the pitch rate with a slow part, counts how often the rest changes
  its side beyond 8 °/s (a push or a catch: once or twice; the swing: 18 times a second), and from three changes on answers leaning and
  tipping with less, 40 % less from five on. A host test holds it (a body swung 9 times a second is answered with 0.6 of the first second's
  command; one swung twice a second as before). Simulated with the rule and without, 1,280 flights: 0.9 % of the seconds shake for 1.2,
  17 falls for 22; at a wall no difference. **The model does not have the swing it is made for: only the robot can say.**
- **Crossing the slack so gently that nobody sees it** was not reached by a rule of the crossing: every change there cost turns or starts
  (part 4). The swing rule is what is left of it.
- **What a tensioner must do, if flight 6 still shakes while it creeps**: take the slack out for every push the law uses standing and
  creeping, about 2,500 PWM either way, so that a push that changes its side reaches the wheel in the same 5 ms step (today the crossing
  takes 3 to 5 steps each time, 18 times a second in the swing); and add no friction the law cannot see: the drive's own is 180 to 310 PWM,
  and a tenth of that more would be felt. A spring-loaded idler on the belt's slack side does the first; whether it does the second is the
  question to ask of it.

## 6. A drive that loses its link

- Flight 5: the link went 33 cm into a drive, the rule ended the order at about 50 cm, and the robot came to rest at 103 cm, 10 s later,
  creeping. The plan slowed as any drive ends (10 counts a tick per second), and then the law followed a wheel that crept.
- **2.9.3** (SF-6): a drive that lost its link slows twice as fast and comes to that twice as quickly, as at a wall, and its plan
  stands for half a second once it has come down. In the model (48 robots, the link lost 2.2 s into a drive of 83 cm): at rest 27 to 28 cm
  after the order ended, where 2.9.2 took 35. **The flown creeping is not in the model**; the rule is the firm stop, and whether the creep
  is gone only a lost link on the robot will show.
- **The black box keeps that second** (kind 7, PR-22): the tick in which the order was ended, half a second before and a second after.
  Until now the drive's slot held the drive's beginning, the link went two seconds later, and the rolling on was in no slot. A host test
  holds both.

## 7. The wall: traced, not mended, and a little worse

- **Where wall runs end** (2.9.3, 160 runs of five classes, 25 not whole): 13 within a second of a touch, 5 in a drive before any
  touch (3 of them had felt a wall where none was), 7 on the way home 10 to 24 s after one. 2.9.2: 9, 4 and 7 of 20.
- **The touch that ends a run is a bounce, and one touch is not it.** Traced tick by tick: the wall throws the body back at 60 °/s; the law
  drives the wheel back under it with all the catch allows, 17 counts a tick within 60 ms, and that swings the body forward again, to 2.6°
  towards the wall with the wheel standing 1.9 cm from it; the wheel goes forward to catch that and meets the wall again, faster than the
  first time (12 counts a tick for 10), and the third touch tips it 11°. Each reversal crosses the belt's slack and waits for the command's
  steps, 30 to 40 ms; that delay is what makes the bounce grow.
- **Tried and not taken** (320 wall runs each): a slower walk towards a wall it has felt before (5 and 4 counts a tick for 8: 254 and 250
  whole runs for 269), a faster one or none (269 and 254), a weaker push towards the wall and a wider zone for it (265, 270, 260). The walk
  of 8 is at its best already.
- **The wall is 3 in 100 worse with 2.9.3** (270 of 320 whole for 280 on the proof's robots, 269 for 282 on another set): the robot arrives
  with fuller wheels (A + B 65 in the middle at the touch, 100 in one of ten; 2.9.2: 45 and 84), because a drive sets out sooner. Not
  mended. No wall is in flight 6's plan.

## 8. The proof: robots no choice was made on

`python firmware/scripts/campaign17.py 2.9.2 now --robots 32 --first 131000 --gyro 3 --known 0.1` with eight patterns (flight 4's five, a
square, a stand, eighth turns) and ten classes (plain, shaky, a worn belt, a low battery, warm motors, two other floors, turning hands, lost
links, motors weak above 80): **2,560 flights a version**, each robot's gyro off by up to 3 %, the new firmware told its scale to 0.1 %
(2.9.2 does not know the command, so **its turns are judged with a gyro that is off and 2.9.3's with one that is right**: F18's proof gives both the same), the start as F16 fitted it to the flown ones. The settings were chosen on robots 99000 to 99431.

| | 2.9.2 | 2.9.3 |
|---|---|---|
| Whole runs | 2,373 (93 %) | 2,376 (93 %) |
| **Fell** | 69 (2.7 %) | **65 (2.5 %)** |
| A drive's wait; more than 1 s | 1.0 s (5.0); 50 % | **0.4 s (1.5); 18 %** |
| A drive stands in its middle for more than 1 s | 39 % | **13 %** |
| The last lap beside its line, six laps out and back | 20.6 cm (37.0) | **1.9 cm (4.5)** |
| Home, in truth | 3.0 cm (28.3) | **2.3 cm (4.8)** |
| Six laps out and back; eight fast laps | 231 s; 291 s | **202 s; 241 s** |
| The catch | 3.9 cm (13.4) | 3.9 cm (13.4) |
| Seconds that shake | 1.2 % | 1.2 % (laps: 0.3 for 0.5; the wall: 4.5 for 3.4) |
| The fastest reaction wheel of a run | 88 (103) | 88 (103) |

By pattern, whole runs of 320 (fell): out and back 294 (5) and 295 (5); turns the same way 319 (1) and 315 (4); half and full turns 309
(1) and 312 (0); eighth turns 301 (0) and 302 (0), the rest starts that were refused (17 and 16); a stand 318 and 319; fast laps 283 (20) and
**294 (11)**; a square 269 (26) and 269 (21); **the wall 280 (16) and 270 (24)**. By class the two are within 8 runs of 256 of each other,
either way.

## 9. Ready to show: flown, 2.9.2, new, target

| | Flown (flight 5, 2.9.2) | 2.9.2, simulated | 2.9.3, simulated | Target | |
|---|---|---|---|---|---|
| The line: the last of six laps beside it | seen by the owner; not in the data | 20.6 cm | **1.9 cm** | stays on its line | **met in simulation**, with and without a calibration |
| Waits before a drive | 91 s, 5 to 12 s each, up to 11° off | 50 % over 1 s | **18 % over 1 s**, 1.5 s in nine of ten | none over 1 s, facing its course | **not met**: three times fewer |
| Turn error at 45, 90, 180, 360° | by its own count on course | 0.8, 1.5, 2.7, 5.6° | **0.4, 0.6, 0.8, 0.8°** | within 1° in 95 of 100 | **not met**: 82, 73, 61 and 57 of 100 (61, 33, 17, 5) |
| Quarter turns the same way, clean | 21 of 32 | 75 % | 77 % | all, with the wheels back | **not met**; left in the wheels after a quarter turn: 15, and 50 in nine of ten (14 and 85) |
| The catch | 11.8 cm (four hard starts) | 3.9 cm | 3.9 cm | 3 cm | **not met, not changed**: the cause is found, the model lacks it |
| Seconds that shake | 4 % | 1.2 % | 1.2 % | nobody sees it | **not shown**: the rule is for a swing the model lacks |
| Falls | none in 5 runs | 2.7 % | **2.5 %** | up to 3 in 100 allowed | **met** |
| A drive that loses its link | rolled on half a metre | 35 cm after the order | 27 to 28 cm | stops and holds | **better in the model**; the flown creep is not in it |

**2.9.3 beats 2.9.2 clearly in three rows the owner sees (the line and the waits by its law; exact turns by the calibration: F18), is level in falls, the catch and the shake,
and is worse at a wall and slower in a half turn.** So a flight is planned.

## 10. Decided without asking, what nobody asked about, and what is not proven

**Decided**

- **The scale is kept in RAM, and the app sends it after every connection.** "The firmware keeps the scale" could also mean the saved
  record; that needs the save command, which the app may not send. Not taken; one frame, as approved.
- **Without a calibration it turns as asked; with one, the way its wheels pay for** (CT-34). With a calibrated gyro the two are level on the
  line (2.2 and 2.3 cm) and the wheels' way is quicker (a half turn in 4.7 s for 5.2, six laps in 200 s for 212).
- **A turn swings back by at most 1° before it turns**, and goes up to 8° beyond instead. Either is seen; one movement there and back was
  taken for a backswing and a stop.
- **Half turns are slower** (4.9 s for 3.3) so that the drive after them need not wait: the lap is 5 s shorter all the same.
- **The swing rule goes in unflown**, on the black boxes' evidence alone, because it costs nothing in the model.
- **The reserve of 15 % for motors above 80** is a class of the campaign, not a constant of the firmware: nothing to take out. Flight 5's
  21 rows (0.95 of the line at 24.8 V) stand in the ledger; the class stays as the careful reading.
- **The wall is left as it is**, and 2.9.3's small loss there is accepted: no wall is flown next.
- **Flight 6 has one new run, the eighth turns**: sixteen turns by 45°, frames the app may send anyway. The order asks for exact turns at 45°
  and no flown run has one. It is in the plan, so the day's sentence approves it; if the owner strikes it, the flight has three runs.
- **The calibration is made twice on flight 6**, before the runs and after them: nothing else can say how exact a calibration by hand is.

**What nobody asked about**

- **The pages and CI were red** from the moment the version's number changed: the pages' build wants the version it names listed with its
  sum, and the chip's build wants the delay proof of these sources. Both are mended; a version's first commit should carry both.
- **A calibration measured left and right apart can do harm** (part 1): the app sends the mean.
- **One step of the pages' browser check was a race**: "D spins it right" looked every 0.2 s for a direction the app holds for 0.6 s at most,
  and failed once on GitHub with pages that had passed the push before. It listens to the robot's order now (`web/look.mjs`).
- **The reaction wheels reach 98 and 100 in the middle of the laps' runs** (2.9.2 and 2.9.3; 103 and 104 in nine of ten): the room of F16 is used in
  full, and there is none above it.
- `host_tests.py --only <name>` with a name that does not exist runs nothing and prints ALL PASSED.
- `firmware/PROVENANCE.md` had no row for 2.7.0 to 2.9.2; it has one now.

**Not proven**

- **Everything here is simulation.** The gyro's scale of the real robot is not known; the calibration will give it, and with it how far
  flight 5's laps ran askew.
- **The model's calibration** is a number told to 0.1 %; whether three turns by hand at a wall give that is flight 6's first question.
- **The swing, the long catch and the creep after a lost link are not in the model**, so nothing the model says about their mends counts.
- **The exact turns rest on the model's tyre** (its creep under a let-down); flight 5 has no truth to hold them against.
- The targets for waits, turns, the catch and the wall are not reached.
