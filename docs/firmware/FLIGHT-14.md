# Flight 14: the map and the ring (open firmware 3.9.1, set 11)

The plan of the flight day that writes 3.9.1 and flies it. Built in F32 ([log](history/F32-LOG.md)); what was flown before: [flight 13](history/FLIGHT-13-LOG.md).
3.9.0 and [the flight 14 that F30 planned](history/FLIGHT-14-F30.md) were never flown: the owner's order F32 (2027-01-01) was "3.9.0 is not flown alone: build
the next firmware on it, and a NEW flight 14."

One typed sentence approves the day: the write and everything here. **Space stops it at any time.** **One start**, at the rear centre (65 cm from either side
wall, half a metre in front of the wall behind), set down straight, facing along the landing. Nothing is asked of the owner before the flight but to stand
the robot up. No block is a limit run, a push or a lab: nothing falls on purpose ([the crash session](CRASH-SESSION.md) is a day of its own).

**The owner's order** (F32): "FLIGHT 14: ONE START, UNTIL THE BATTERY IS LOW. Check walk; the calm; the ring from large to small; drives to a mark; the ring
at 0.6 m/s; then the best of it again, home and the question between blocks. Each block names its question, its number and when the answer is sure, and is
skipped once it is. After a fall it goes on where it was." And his change to the map: "THE ROBOT MAPS ITS OWN SAFE ZONE; I do not teach it with the keyboard."

## 1. What the owner does

1. **Put the robot at the rear centre, straight, and start the day** (the day's sentence, "Fly the day", the checklist once, stand it up). The app says what
   the day needs: **"I need 3.0 by 1.3 metres."** (245 cm ahead of the start, 45 behind, the landing's whole width; the landing is 3.65 by 1.30 m.)
2. **Watch the safe zone run.** The robot walks the edge of that space by itself and says each side before it goes there. If it comes too close to
   anything: **Enter or Backspace, or say "close"**. It stops, steps back inwards, pulls that side in by 10 cm for good and walks on. A touch of the cardboard
   does the same by itself. Press nothing and the zone is confirmed and saved.
3. **At "Am I home and straight?"** (at home, after the walk and after every block, about 28 times in the run): **press Enter when it is.** If it is not,
   first the keys: the left and right arrows turn it by 5°, up and down drive it 5 cm, an up or down arrow together with a left or right one turns it a
   quarter turn (to step sideways); then Enter. **Enter is his word "it is home and straight"**: it takes the fence's doubt back to what it is after his
   hands. **Five seconds without a key and it goes on, but it has been told nothing**: its doubt stays, and grows with every ring. A day without his word
   does not work (simulated, the same 32 runs with no key pressed: the fence speaks 60 times a run, no ring flies a round, 4 robots of 32 touch the
   cardboard). Only his word may shrink the doubt: a wrong "yes" moves the fence towards the stairs, so silence is never taken for one.

After a fall: wait until the motors are off, stand it up at the rear centre. The block that broke is begun again.

## 2. Predictions first

Everything here is **SIMULATED**: the firmware's own C code, the whole day flown on end for forty minutes, 32 robots (two floors), each set down up to 4°
askew, with a gyro that warms, a scale up to 0.3 % off, the battery's voltage, the tyre fitted to what a degree of arc cost on flight 13, and a simulated
owner who answers the question with the keys when the robot stands more than 6 cm or 7° off (`LIVE_WORD=1 LIVE_BATTERY=1 LIVE_TYRE=0.55,0.7 python
algorithm/live/whole.py 16 --world play11,play10 --sets 11 --runs 1 --day 14m --seconds 2400`; the blocks are
[flight14m.py](../../algorithm/live/flight14m.py), the same lists as the app's). Flight 13 showed that the simulation is too kind to the fence and to the
calm: read these as "works at all", not as numbers to hold the robot to.

| | Simulated, 32 robots, 40 minutes each |
|---|---|
| The fence spoke (of them falsely: more than 25 cm inside the true landing, and 0.6 s of its speed more) | 73 times in 26 of the 32 runs (16 falsely): two a run, one false in two runs. Flight 13: 31 in 34 minutes, every one without need |
| Robots outside the true landing (the wheel beyond 60 cm to a side: the body at the cardboard) | 2 of 32, by 1 and 5 cm, both **in the safe zone run**, where a touch is the walk's own signal; none in any other block; none over the far side |
| Falls and stops by the robot | 2 falls (rings of 30 and 40 cm, to the right first), 2 stops (the drive at its limit in a drive to a mark) in 21 hours of flight |
| The owner stands it up again at the rear centre (his keys did not bring it home) | once in 32 runs |
| The owner's word ("home and straight", Enter) | about 28 times a run; after a step to the side 7 |
| Pushes out of the calm, in 800 s of calm | 11.9 over all; after the safe zone run 2.3, after a drive to a mark 1.6, after a tight ring 15 to 20 |
| Jagged standing; a wheel above 50 | 0.7 %; 9.9 % of the standing time |
| **The same day on 128 other robots** (the numbers were chosen on the first 32): 160 in all | the fence 414 times in 160 runs (121 falsely: three in four runs); 17 of 160 at the cardboard by 7 cm at most (13 in the safe zone run, 4 in rings of 35 and 30 cm), none over the far side; 11 falls and 28 more stops by the robot: the lean stop 9 times (8 in rings), the stop for a drive at its limit 26 times in 12 runs (robots with a weak drive: as old as the sprint), the stop for the reaction wheels 4 times in one robot whose drive swings to and fro (under sets 9 and 10 too) |

**The safe zone run** (`python algorithm/live/walk.py 16 --askew 0|4|8 [--later]`, 32 robots each):

| Set down | First day (small rectangle, then the full one): seconds in the middle, at most | Later days (the full one only) | Fell | Furthest ahead (the stairs' side is at 315 cm) | Over the far side |
|---|---|---|---|---|---|
| straight | 257 s, 349 s | 175 s, 231 s | none | 214 cm | none |
| 4° askew | 258 s, 349 s | 175 s, 256 s | none | 214 cm | none |
| 8° askew | 270 s, 479 s | 194 s, 253 s | none | 219 cm | none |

So **the walk needs about four and a half minutes on the first day and three on later days, and 2.45 m ahead by the landing's width**. Set down 8° askew it
touches the cardboard on the way out in nearly every robot (27 to 31 of 32), steps back, pulls that side in, and after the second touch on one leg gives
that pull back, comes home and asks to be turned straight. It rolls at 0.19 m/s in the middle, and at 0.15 m/s towards and along the far side, which is
walked last, after the sides have shown that its count holds. **Nothing is nearer to the far edge than 96 cm in any simulated walk.**

**The ring** (from a fresh start, 120 s, `python algorithm/live/ring.py 16 --radius R`; the long run's numbers are in the table of blocks):

| Radius | Rounds on end within 3 cm (middle robot; floor 1, floor 2) | 5 or more on end | A round is round within (middle; 9 in 10) | Rolls at | What ends it |
|---|---|---|---|---|---|
| 45 cm | does not fit: a disc of 90 cm and the doubt on a landing of 120 | - | - | - | the fence refuses it; the app leaves it out |
| 40 cm | 7; 6 | 27 of 32 (19 of 32 other robots) | 1.5 to 1.7 cm; 2.8 | 0.38 m/s | told to stop after its time |
| 35 cm | 6; 6 | 20 of 32 (19) | 1.7 to 1.9 cm; 3.3 | 0.34 m/s | told to stop; its wheels spent in 3 of 32 |
| 30 cm | 4; 4 | 10 of 32 (10) | 2.0 to 2.1 cm; 4.4 | 0.30 m/s | told to stop; its wheels spent in 4 of 32 |
| 25 cm | 3 rounds one way (the least 2) | 2 of 32 | 1.0 cm; 1.6 | 0.38 m/s | its wheels spent: it leaves by itself, upright |
| 20 cm | 2 (the least 1) | none | 0.9 cm; 1.5 | 0.36 m/s | the same |
| 15 cm | 2 (the least 1) | none | 1.0 cm; 1.9 | 0.29 m/s | the same |

**Not reached, and said so**: "5 rounds on end within 3 cm in 9 of 10" holds for 27 of 32 robots at 40 cm from a fresh start (for 19 of 32 other robots: 46 of 64), and for about three rings of
four in the long run. The ring does not roll at the 0.5 or 0.6 m/s it is told: the law slows an arc to what its lean and the reaction wheels allow, 0.38 m/s
at 40 cm; told 0.6 it flies as told 0.5. **What it looks like**: about two rounds to the left, through the middle in an S, most of a round to the right, through the
middle again: 8 or 9 changes of direction in two minutes at 40 cm. A round to the right costs the reaction wheels about twice a round to the left (simulated:
93 to 104 units of A + B against 45 to 58), as on flight 13. In brackets: the same rings on 32 robots the numbers were not chosen on.

## 3. The run, block by block

One start, up to 45 minutes (the app's limit for this one pattern). Every block: its name is said, two seconds of standing, the zone's four sides told to
the fence, its moves, "come home", **"Am I home and straight?"**. A block is left out once its answer is sure, and when its path with its doubt does not fit
the zone that is left (the app says which). The run ends at a block's beginning once the calm battery is below 22.7 V.

| # | Block | The question | Measured | Sure when | Predicted (simulated) |
|---|---|---|---|---|---|
| 1 | **The safe zone run** (first day: a small rectangle, 35 cm wide and 68 cm ahead, then the full one 25 cm inside the sides and 40 cm inside the far side; the far side last and slowest) | Is the zone free, and does the robot's own count hold along its edge? | touches and "too close" by side; where it stood at home after each rectangle; the gyro's zero warming | walked whole once without a pull; flown at every start | 257 s; no touch set down straight, home within 4 to 7 cm |
| 2 | **The calm** (40 s of standing) | How still does it stand, and where is its gyro's zero? | pushes out of the calm, jagged seconds, a wheel above 50, the heading's drift | once | 2.3 pushes in 800 s after the walk (flight 13: 33 in 838 s) |
| 3 | **The ring, 40 cm, left first** (a step of 42 cm to the right at 0.2 m/s, 52 cm ahead, the drive, three full circles to the left: "rounds on this circle"; 100 s; it changes direction through its middle by itself) | 5 rounds on end, round within 3 cm, the change of direction through its middle? | "Round N." (note 40): what each round cost A + B, how far off its circle, its lean; rounds each way; what ended it | two rings with 5 rounds on end | 7 rounds in the middle, 5 or more in 62 of 80, none in 12; the fence ends 4 |
| 4 | **The ring, 35 cm** and **30 cm** (the same) | the same | the same | the same | 5 rounds in the middle (5 or more in 41 of 67); 4 (28 of 64) |
| 5 | **The tight ring, 25, 20, 15 cm, each to the left and to the right** (a step of one radius to the side it will turn to, 104 cm ahead, half a turn on the spot against its way, then towards home: three full circles; 76 s) | How many rounds before its reaction wheels are spent, and how round? | rounds, what each cost, the wheels as it begins (wound: about +100 or -100 of A + B) and as it leaves | two rings with a whole round | 1 round in the middle in the long run (none in 1 of 12); 3, 2 and 2 from a fresh start |
| 6 | **To a mark and stand** (62 cm out, 31 back, 52 out, 83 back; 15 s on each mark) | Does it stop on its mark and stay there? | where it stands against the mark; pushes out of the calm | twice | 1.6 pushes in 800 s |
| 7 | **The ring told 0.6 m/s, 40 and 30 cm** | Does it roll faster when told, and hold 5 rounds? | the speed it rolled at; as block 3 | two rings with 5 rounds | no faster: 6 rounds in the middle at 40 cm (5 or more in 44 of 59), 4 at 30 cm |
| 8 | **The long leg** (208 cm out, 10 s, back, 10 s) | Is the robot's own count right two metres out, and the fence silent? | the fence's words with the true distance; where it stands at home | twice | the fence speaks in one leg of six, rarely falsely |
| 9 | **The same questions again, right first**, then left first: blocks 3 to 8 mirrored | what is not yet sure | | | |
| 10 | **The best of it** (always flown, four times: the ring of 40 cm, a tight ring of 20 cm each way, the long leg) | the same, with a warm robot and a lower battery | | never left out | as above |

## 4. What ends what

- **Space**: everything, at once, from any window. Esc, STOP and a spoken "stop" end the flight too. Enter and Backspace mean "too close" while it walks and
  "home and straight" at the question, and nothing else.
- **The fence is the firmware's**: before the zone's edge it brakes, stands and comes home, also with the link lost. The app says "The fence." While it
  walks, the fence's two sides are told 60 cm wider (the walk is there to find them); **the far side never is**.
- **A knock** the robot feels (note 39; nothing on flight 13 tells how hard a flown knock is, so its threshold is a guess): it comes home by its fence and
  asks. His Enter within 30 s takes it as home and straight and the run goes on; without it the run ends there, and goes on at that block once he has stood
  the robot up.
- **Every stop of the robot and of the app is as on flight 13** (15° of lean, the app's 14° and 21°, the wheel-speed stops, the battery, the lost link). No
  stop was changed for 3.9.1.
- **The way back without a write**: `67 01 0A` is 3.9.0's behaviour (never flown either), `67 01 09` is flight 13's robot.

## 5. Afterwards, in the flight's log

Beside the predictions of section 2: the walk's time and touches, and where the robot truly stood at home after it; every word of the fence with the true
distance to the edge; for every ring its rounds, what each cost (left, right, by radius), how round, the speed it rolled at, what ended it, and the wheels
at its start; how often the owner's keys were needed and by how much; pushes out of the calm by block; the two new readings (note 38: the hardest knock of
each run, and how long the thermometer's raw reading stood) **so that the knock's threshold can be set from a flown peak**.
