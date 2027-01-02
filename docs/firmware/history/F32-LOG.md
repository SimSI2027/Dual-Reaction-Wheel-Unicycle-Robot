# F32: the map and the ring (open firmware 3.9.1, set 11)

Clean room, 2027-01-01 to 2027-01-02, the owner asleep: "Don't ask: decide and write it down." One agent, no robot, no write. The order is quoted in
[decision 90](../../development/decisions.md), with its change to part 1 ("THE ROBOT MAPS ITS OWN SAFE ZONE; I do not teach it with the keyboard").
**Everything here is SIMULATED** with the firmware's own C code (`algorithm/live/`); nothing of 3.9.0 or 3.9.1 has flown. Flight 13 showed that the simulation
is too kind to the fence and to the calm: the numbers say "works at all".

**What came of it**: firmware **3.9.1** (built on 3.9.0, which is never flown alone), **set 11** after switch-on, set 10 tick for tick; the app's safe zone,
its walk, the question at home and a new [flight 14](../FLIGHT-14.md) of one start; [the crash session](../CRASH-SESSION.md) as a plan; a study of two
distance sensors ([eyes](../../research/eyes.md)). The rules: [CT-71 to CT-73](../../firmware-spec/03-control.md), [PR-39](../../firmware-spec/02-protocol.md).

| The order's part | State |
|---|---|
| 1. The map (as changed: the robot maps its own safe zone) | **Built** (app; frames it had). Teaching by steering round the edge with the keyboard ("only a fallback") is **not built** |
| 2. The fence: the two readings, the knock, the stuck thermometer | **Built** (CT-71). An unfelt knock is not mended |
| 3. The ring | **Built** (CT-73). 40 cm is the large ring (45 does not fit). "5 rounds on end within 3 cm in 9 of 10": 27 of 32 from a fresh start, 19 of 32 on other robots: **not reached**, nor in the long run. 0.5 and 0.6 m/s **not reached** (0.38) |
| 4. Flight 14, one start | **Built** and simulated whole: 40 minutes, 32 robots |
| 5. The crash session | **A plan only**: no pattern in the app, nothing simulated under set 11 |
| 6. Eyes | **Studied**: buy two VL53L5CX, not TF-Luna |
| 7. Proof | section 8 |

## 1. The safe zone (part 1, as the owner changed it)

- **What the day needs is computed and said**: the app lays every block's path (turns, drives, arcs, the ring's whole disc) from the rear centre, adds 5 cm
  of ground, a tenth of the distance for the heading's doubt, three hundredths along, and 10 cm that a drive by distance may run on (a sprint 15 more). Flight
  14 needs 245 cm ahead, 45 behind and the landing's width: **"I need 3.0 by 1.3 metres."** The ring of 45 cm does not fit a landing 1.30 m wide and is
  left out; every other block fits.
- **The safe zone run** (`PatternAction.Walk`; frames the app had): a small rectangle (35 cm wide, 68 cm ahead) while the zone is not confirmed, then the
  full one, 25 cm inside the sides and 40 cm inside the far side: up the left side, across, back along the right side, home and the question; then up the
  middle and **the far side last and slowest** (0.15 m/s where the rest rolls 0.19). It says each side before it goes there. Before a leg whose line its
  own heading is 7° or more off it turns by 15° or 5° first.
- **"Too close"**: Enter, Backspace, the word "close", or a touch the robot felt. A quarter turn of the wheel back at once, that side 10 cm in and saved
  at once. Twice on one leg means the heading is wrong, not the wall: that pull is given back, it comes home and asks to be turned straight.
- **Saved and used every day** (`safe-zone.json`, per robot); later days walk the full rectangle only.
- **The fence while it walks**: its two sides are told 60 cm wider (the cardboard is there, and a touch is the walk's own signal); the far side never.

**Simulated** (`python algorithm/live/walk.py 16 --askew A [--later]`; 32 robots for each row, on the tyre fitted to flight 13):

| Set down | First day: s in the middle (at most) | Later days | Fell | Touched the cardboard | "Askew" said, home and asked | Furthest ahead | Over the far side |
|---|---|---|---|---|---|---|---|
| straight | 257 (349) | 175 (231) | 0 | 0 to 2 robots | 0 | 214 cm | 0 |
| 4° askew | 258 (349) | 175 (256) | 0 | 0 to 2 | 0 | 216 cm | 0 |
| 8° askew | 270 (479) | 194 (253) | 0 | 27 to 31 | 1 to 2 | 219 cm | 0 |

**What the walk needs: four and a half minutes on the first day, three on later days; 2.45 m ahead of the start by the landing's width.** The owner asked:
"it must notice nothing falls over the edge towards the stairs before I could press". Set down 8° askew, it finds the cardboard on the way out (a touch,
one step back, that side in), and the stairs' side is never nearer than 96 cm (the far line is walked 40 cm inside a zone that ends 70 cm before the
landing's end, at 0.15 m/s, after both long sides). An early version that walked the zone's own edge stood 16 cm from the stairs before the fence turned it.

## 2. The question at home, and the owner's word (CT-72)

"Am I home and straight?" after the walk's two rectangles and after every block. Arrows turn by 5° or drive 5 cm; an up or down arrow with a left or right
one is a quarter turn, to step sideways; **Enter is his word**: three frames `6A` of zeros. The firmware moves home, not the body, takes 20 cm and 15° from
one fix at most and 3 m and 3,600° from all fixes of a run, and **a whole fix takes the fence's doubt back to the 4° of his hands**; a fix that a bound cut
does not, says so (note 31, negative), and the app tells it again, three times at most.

- **Silence tells the robot nothing.** The order said "if I do nothing for 5 s it goes on": it does go on, but only his word may shrink the doubt, since a
  wrong "yes" moves the fence towards the stairs. **So the day needs his Enter at every question, about 28 times in 40 minutes.** The same 32 runs with no
  key pressed: the fence speaks 60 times a run (1,914 in 32 runs), one ring of 40 cm in 210 flies a round (the doubt grows by 1.6° for every round more one
  way than the other, and the next ring is refused), and 4 robots of 32 touch the cardboard.
- `python algorithm/live/truth.py 16`: driven 16 cm ahead and turned 10°, then told "home, and straight": 16 of 16 on both floors and both tyres take it;
  its own place reads 0 afterwards, the robot moves 2 cm at most for the fix.
- **Found on the way** (3.9.0's, not new, not mended): on the tyre fitted to the flown price one robot in eight swings its heading by 10 to 18° while it
  stands after a small turn; the fix is refused meanwhile and asked again.

## 3. The fence: two readings, a knock, a thermometer that stands (CT-71)

Built along [NEXT-FIRMWARE](../NEXT-FIRMWARE.md), items 1 and 2, with F30b's attack mended: the simulated thermometer flickers as a real one does (without
that every simulation counted as cold), the knock is not counted in the hands or in the first second after them, and **a felt knock makes it come home and
ask, not end the day**.

- **Two readings of the real chip** (note 38): the most the accelerometer felt in a run, and the longest time the thermometer's raw reading stood. **Flight
  14 brings the first flown peak**; until then the knock's threshold (three samples of four beyond 1.73 g) is a guess.
- `python algorithm/live/knock.py 16` (32 robots each, legs of 1.25 m):

| | Note 39 said | Outside the true landing | What it does |
|---|---|---|---|
| No knock | 0 of 32 | 0 | drives on (2 stopped: the drive at its limit) |
| A knock it feels (the gyro's zero jumps) | 32 of 32 | 0 | the fence brings it home, it asks; the word taken, it drives again |
| A thermometer that stands | 32 of 32 | 0 | the doubt grows as for a cold sensor |
| **A knock it does not feel** (below the threshold, the zero jumps all the same) | 0 | **30 of 32, by up to 24 cm** | **not mended**: nothing on the robot sees it. The owner's word at the next question does |

- **A drive by distance is judged no further on than its own end and 10 cm**: judged by its plan's speed alone, a step of 36 cm to the side was ended after
  6 cm on a landing with 60 cm there (every one of 32).

## 4. The ring (CT-73)

**Told by frames the app had**: while a drive by distance rolls, three full circles the same way; under set 11 the third means "rounds on this circle".

- **The path**: the circle touches the drive's line 30 cm after the order; its centre stays put in the robot's own count. Every tick the wheel's place is
  held against the circle and the course steered along it (7.5° inwards for 10 cm outside). A round is told as it ends (note 40: which round, what it took
  from A + B; note 41: how far off its circle, how much it leant).
- **The purse decides**: A + B as it would be at rest, counted the way this direction takes it, with what A − B has of the faster wheel. **It learns the
  price round by round** (left and right apart), and when the next half round would take it past 135 it **changes direction through the middle**: half a
  circle of half the radius inwards, half a circle the other way out, then round the other way. So the rounds each way come out as the prices are (the
  Chief of Staff's flown prices, 28 and 81 units a round at 45 cm, would give three to the left for one to the right).
- **Below 30 cm there is no room for the S** (half circles of 12 cm are tighter than the body follows): a tight ring goes one way until its purse is
  spent, and leaves by itself, upright, where it faces along the line it came on. **The app begins it with its wheels wound**: 104 cm ahead, half a turn on
  the spot against its way, then towards home (flights 12 and 13 began their full circles that way): 3, 2 and 2 rounds in the middle where it was 1.
- **The fence judges the ring as its whole disc**, with the doubt the heading had as it was placed (what the gyro is off by while it goes round moves no
  circle), and also while it turns out and brakes.
- **"Come home" in a ring waits for the place that faces home** (15 s at most): left where it stood, a ring ended facing a side, and the fence fetched it.

**From a fresh start** (`LIVE_BATTERY=1 LIVE_TYRE=0.55,0.7 python algorithm/live/ring.py 16 --radius R --seconds 120`; 16 robots on each of two floors):

| Radius | Rounds on end within 3 cm: the middle robot (the least) | 5 or more on end | Round within: middle, 9 in 10, worst | The centre moved | Rolls at; leans | Ended |
|---|---|---|---|---|---|---|
| 45 cm | - | - | - | - | - | the fence refuses it in 15 of 16: it does not fit |
| **40 cm** | 7 (2); 6 (0) | **15 and 12 of 16** | 1.5 to 1.7 cm, 2.8, 4.4 | 3 cm (6) | 0.38 m/s; 3.9° | told to stop; the fence 1 |
| 35 cm | 6 (1); 6 (1) | 11 and 9 | 1.7 to 1.9, 3.3, 13.9 | 3 cm (12) | 0.34 m/s; 3.8° | told to stop; wheels spent 3 |
| 30 cm | 4 (0); 4 (0) | 7 and 3 | 2.0 to 2.1, 4.4, 12.8 | 5 cm (12) | 0.30 m/s; 3.5° | told to stop; wheels spent 4 |
| 25 cm, wound | 3 (2) one way | 2 and 0 | 1.0 cm, 1.6, 2.4 | 2 cm (6) | 0.38 m/s; 3.8° | it leaves by itself, its wheels spent (A + B from +100 to -119) |
| 20 cm, wound | 2 (1) | 0 | 0.9 cm, 1.5, 2.0 | 2 cm (3) | 0.36 m/s; 4.4° | the same |
| 15 cm, wound | 2 (1) | 0 | 1.0 cm, 1.9, 2.4 | 1 cm (3) | 0.29 m/s; 3.7° | the same |

No robot fell and none was outside in these. Told 0.6 m/s (`--speed 45`) every row is the same to the round: the ring flies no faster.

**The change of direction, counted from the heading itself.** At 40 cm the middle robot changes its direction **8 or 9 times in two minutes**: about two
rounds to the left, through the middle, most of a round to the right, through the middle again. It turns 14.7 rounds' worth to the left and 6.7 to 7.4 to
the right. A round to the left moves A + B by 45 to 58 units one way and a round to the right by 93 to 104 the other way (as the robot tells it in note
40), so **two to the left for one to the right**; the Chief of Staff's flown prices (28 and 81 at 45 cm) say three for one, and flight 14's notes will say
what it is. At 35 cm it changes 10 to 12 times, at 30 cm 13 or 14. A stretch to the right is seldom a whole round, so the robot tells few of them (at 40
cm 248 whole rounds told to the left, 14 to the right). **Until F32's last hour `ring.py` counted the changes between those whole rounds and found none,
and this log said that the robot never changed its direction: that was the count's mistake, not the robot's.**

**What the order asked and what is there.** "First master the large circle: round within 3 cm, 5 rounds on end, in 9 of 10 simulated robots": **27 of 32 at
40 cm from a fresh start** (84 in 100), a round within 1.5 cm in the middle and 2.8 cm for 9 in 10. **On 32 other robots** (`--first 7100`; the ring's
numbers were chosen on the first 32) **19 of 32**: the fence refuses four at once (their step to the side ran 3 to 4 cm on), the wheels of two are spent,
one falls. So **46 of 64, 72 in 100**; at 35 cm 20 and 19 of 32, at 30 cm 10 and 10, the tight rings as in the table. (A step to the side one quarter turn
shorter flew 50 of 64 from a fresh start, and in the long run the fence then ended 57 of 94 rings of 40 cm: not taken.) In the long run, after a walk and
other blocks: 5 rounds or more in 62 of 80 rings of 40 cm (51 of 76 on the other robots). **"At 0.5, then 0.6 m/s" is not reached**: the ring rolls at 0.38 m/s at 40 cm and slower when tighter; the law slows
an arc to what its lean and its reaction wheels allow, and told 0.6 it flies as told 0.5. **A round to the right costs about twice a round to the left**
in the simulated robots (93 to 104 units against 45 to 58), and the drive's own pull winds A + B the same way.

**Found and mended on the way** (each in whole runs of 32 robots):

1. The drive rolled on past home after its ring had left: it brakes at once now.
2. Every ring told to come home ended with "The fence." (250 of 317): the exits are found by where the wheel is round the centre, the doubt is held while
   it leaves, and the way home that is owed is not the fence's. The fence's words fell from 378 in 32 runs to 73.
3. The law cut a ring in the middle of a round (the faster wheel at 84): the ring's purse counts the faster wheel and changes direction or leaves first.
4. A tight ring flew half a round and left: its first round is flown whole if half a round more fits.
5. A ring entered at 0.47 m/s while the drive still sped up came late to its circle, spiralled inwards, began its S near the centre and swung 30 cm
   outside its disc, to the cardboard (3 rings of about 330): it leans in by the wheel's true speed, and an S begins only within 10 cm of the rim.
   **After that no robot was outside in a ring in the 32 long runs.**

## 5. The whole day, forty minutes on end

`LIVE_WORD=1 LIVE_BATTERY=1 LIVE_TYRE=0.55,0.7 python algorithm/live/whole.py 16 --world play11,play10 --sets 11 --runs 1 --day 14m --seconds 2400`: 32
robots from lying cold, set down up to 4° askew, a sensor that warms, a scale up to 0.3 % off, and a simulated owner who answers the question.

| | |
|---|---|
| **Falls** | 2 in 32 runs of 40 minutes (rings of 30 and 40 cm, right first); 2 stops by the robot (the drive at its limit, in a drive to a mark) |
| **Robots outside the true landing** | 2 of 32, by 1 and 5 cm, **both in the safe zone run** (a touch at the cardboard, which the walk takes as its signal). None in any other block, none over the far side |
| **False fences** | the fence spoke 73 times in 26 of 32 runs, **16 of them falsely** (more than 25 cm inside the true landing): one false fence in two runs. Mostly the rings of 40 cm (55 of 73) and the long leg (11) |
| The owner stands it up again | once in 32 runs (his keys did not bring it home) |
| The owner's word | 913 times, 28 a run; after a step to the side 225 |
| Rings of 40 / 35 / 30 cm | flown 80 / 67 / 64; 5 rounds or more in 62 / 41 / 28; none in 12 / 13 / 21 |
| Told 0.6 m/s, 40 / 30 cm | flown 59 / 59; 5 or more in 44 / 29 |
| Tight rings of 25 / 20 / 15 cm | flown 128 / 147 / 128; a round in the middle; none in 16 / 8 / 10; 5 or more in 3 / 0 / 0 |
| Rings left out (the 45 cm ones: they do not fit) | 82 |
| Pushes out of the calm | 11.9 in 800 s of calm; after the walk 2.3, after a drive to a mark 1.6, after a tight ring 15 to 20 |
| Jagged standing; a wheel above 50 | 0.7 %; 9.9 % of the standing time (the wound tight rings: 7.6 % before them) |
| Minutes flown | 41 in the middle |

**Judged on 32 other robots** (the same line with `--first 7100`; every number of 3.9.1 was chosen on the robots 7000 to 7015, so these judge it fairly):
the fence spoke 70 times in 28 runs, **23 of them falsely**; **5 of 32 at the cardboard, by 2 cm at most** (three in the safe zone run, two in rings of 35
and 30 cm to the right), none over the far side; **no fall; 5 stops by the robot**; the owner stood it up twice; his word 919 times. Rings of 40 / 35 / 30
cm: 76 / 68 / 67 flown, 5 rounds or more in 51 / 36 / 26; told 0.6 m/s 57 / 60, 5 or more in 44 / 29; tight rings as above (a round in the middle). Pushes
out of the calm 13.9 in 800 s. **Four of the five stops are one robot** (the most play in its belt of its sixteen but one, and the slowest drive but one):
its drive swings to and fro from the twelfth minute on, in drives of every kind, and in a ring the heading's wheels are spent on it until the robot's stop
for the reaction wheels (SF-3) ends the ring. **It is not set 11's**: on the long leg and the drives to a mark alone that robot's drive swings 48 times
under set 11, 36 under set 10 and 31 under set 9, where two of its neighbours swing 0 to 8 times. Not mended in F32.

**160 robots in all** (`--first 7000`, `7100`, `7200`, `7300`, `7400`; 107 hours of flight): the fence spoke 414 times in 139 of the 160 runs, **121 of
them falsely (three in four runs)**; **17 robots at the cardboard, by 7 cm at most: 13 in the safe zone run**, where a touch is the walk's signal, and 4 in
rings of 35 and 30 cm; none over the far side; **11 falls and 28 more stops by the robot, 39 in all: the lean stop 9 times
in 9 runs** (8 in rings, 1 in a drive to a mark); **the stop for a drive at its limit 26 times in 12 runs** (8 in drives to a mark, 7 on the long leg, 9 in
rings, 2 in the slow walk; two of them ended past 30° and count as falls); the stop for the reaction wheels 4 times, the swinging robot's. The weak
drives and their stop are as old as the sprint at 0.5 m/s; nothing of them is F32's. (The day's script broke on the fourth
and fifth set, where a robot was stopped inside its walk or a ring's entry: mended, and the first three sets print what they printed.)

## 6. The app and flight 14

[Decision 90](../../development/decisions.md), row 40 of [APP-CHANGES](../APP-CHANGES.md), `Flight14MapTests`. `TestPattern.Flight14Map` is "Fly the day":
one start, up to 45 minutes, every block with its question, its number and when its answer is sure; a block is left out once it is, or when it does not fit
the zone that is left; after a fall the block that broke is begun again; the run ends at a block's beginning below 22.7 V calm. Set 11 (`67 01 0B`) only to a
3.9.1; `6A` only as three frames of zeros after his Enter; notes 38 to 41 read; "Round N." said. F30's three runs stay in the list, not flown.

## 7. Eyes (part 6): a study on the PC

[The study](../../research/eyes.md), `python algorithm/eyes/eyes.py 8`: two small distance sensors looking sideways on the leaning robot, on the landing with
its cardboard, 15 simulated flights of 140 s; the textbook's localisation in a known map, no code of anyone's read for it.

| | Off to the side: middle (worst twentieth) | Along | Heading |
|---|---|---|---|
| No eyes (the robot's own count) | 3.7 cm (17.4) | 0.5 cm (2.7) | 3.8° (9.4) |
| Two TF-Luna (one ray each) | 0.9 (2.2) | 1.0 (3.5) | 0.3° (1.5) |
| **Two VL53L5CX (8 by 8 zones each)** | **0.5 (1.0)** | 0.5 (2.0) | **0.2° (0.8)** |
| Cardboard 20 cm high that bulges 3 cm: TF-Luna / VL53L5CX | 1.6 (14.3) / 1.0 (2.0) | | 0.6° (5.3) / 0.4° (1.9) |

**Buy two VL53L5CX, not TF-Luna**: the leaning robot's single ray looks over low cardboard or into the floor; of 64 zones about half still see it. The list,
the weight (25 to 30 g, to be weighed), the place and the power (a cell of its own) are in the study. Not known: how the real sensor sees corrugated
cardboard at a slant, and its driver's licence was not read.

## 8. Proof

- **Set 10 is 3.9.0 tick for tick**: `python algorithm/live/same.py`: sets 0, 1, 8, 9 and 10 against 3.9.0's sources, 300 runs, 3,095,128 ticks, 28 values
  each: every one the same.
- **The firmware's host tests**: all passed. **The sensor delay's proof** (`delay_proof.py`): no fall and no stop with the sensor up to 10 ms later.
  **The quick suite**: passed once (the ledger has its time).
- **3.9.1's whole-chip file: 186,688 bytes, SHA-256 `ddc547eefbe5704dfdd9ac946dbd03cf49bf1de17f53e41c9af9e76005b214ed`** (`fill_and_build.py`; on the emulated
  chip it confirmed itself, stood, took a push and drove). The program has 149,336 of 224,768 bytes: 75,432 free.
- **The longest tick is 3.00 ms of a limit of 3.1** ([BUDGET.md](../BUDGET.md)): a tick in which the ring steers. Standing 2.54 ms, a drive back 2.64;
  set 10 has 2.88 (3.9.0: 2.86). **As first built the ring's tick took 3.10 ms, and the proof's check "under 3.1 ms" failed on it**: the wheel's place round
  the centre (an arctangent and a square root), the square root of the ring's speed and the eight points at which the fence judges the disc were worked
  out twice or in every tick. They are kept now; the numbers are the same bit for bit (the rings of 40, 30 and 20 cm and the whole day of 32 robots
  print the same to the last digit, and `same.py` holds). SF-9, the stop for a late tick, is at 4.0 ms three times in a row.
- **The algorithm's proof** (`python scripts/verify_algorithm.py`, which CI runs): see the ledger.
- **No stop was changed**: SF-1 to SF-21 are 3.9.0's; the fence, the knock and the ring only end what is under way and bring the robot home.
- The app: its tests pass (the count is in the ledger), with the day rehearsed on the simulated robot (`Flight14MapTests`).

## 9. Decided alone, for the owner to overrule

1. **Silence at the question tells the robot nothing; his Enter is needed at every question** (section 2). The other reading (silence means "yes") makes a
   day without a key work, and moves the fence towards the stairs when he is not looking.
2. **40 cm is the large ring**: 45 does not fit a landing 1.30 m wide with the fence's doubt.
3. **No angle for a rectangle that lies turned**: his word at home turns the robot's own frame instead; no new frame.
4. **The robot's half width is taken as 5 cm** (the clean room has no drawing of it).
5. **The knock's threshold is 1.73 g on three samples of four**, a guess until flight 14's note 38 says what flight feels like. Too low and it comes home
   and asks without need; too high and a knock is not felt.
6. **A tight ring begins with half a turn on the spot against its way.** It trebles the rounds at 25 cm; it is also what made flight 13's tight circles.
7. **While it walks the fence's sides are 60 cm wider.** Told the zone's own sides, the fence ended nearly every walk at its first corner.
8. **Teaching by keyboard was not built**: he said it is only a fallback, and the night went into the walk and the ring.

## 10. What F32 left, ranked

1. **Rounds on end in the long run**: one ring of 40 cm in seven flies no round (its entry after a step to the side costs about 100 units of A + B, or the
   fence refuses it); 5 or more in three of four. The entry is the lever: a ring begun from a quarter arc instead of a step and a turn. **And the
   ring's place**: the step to the side is counted in quarter turns of 5.2 cm and runs 3 to 4 cm on, so the disc of 86 cm (with what it may be off) lies
   up to 6 cm off the middle of a fence that has about 96 cm for it. The firmware could set a ring's centre on the middle of the landing it was told
   when it is asked within 10 cm of it. **Tried in simulation in F32's last hour, not built**: from a fresh start the fence refused none of 64 rings (5
   before); in whole days of 96 robots it spoke 144 times for 236 (falsely 60 for 69) and 11 robots for 13 were at the cardboard, **but 11 fell for 5**
   (a ring of 30 cm taken up to 10 cm to the side begins a third of its radius off its circle). The next session takes it up with that mended.
   **Judge on other robots** (`--first 7100`): the first 32 flattered the large ring (27 of 32 against 19).
2. **The ring's speed**: 0.38 m/s where 0.5 and 0.6 are told. What holds it back is the law's own slowing of an arc (its lean and the faster wheel), and the
   price to the right. Flight 14 measures the price; then the plan can be made to use it.
3. **Tight rings: 1 to 3 rounds.** Physics as F30 found it (a tight round costs 60 to 84 units to the left, far more to the right, and the wheels have
   135); the wound start is the only lever found.
4. **False fences**: 16 in 32 long runs (23 on 32 other robots), at the rings of 40 cm (a disc of 80 cm on a landing of 120 leaves 20 cm for the doubt).
5. **Pushes out of the calm after a tight ring** (15 to 20 in 800 s) and **a wheel above 50 for 9.9 % of the standing**: the wound rings leave the wheels
   fast. Standing a few seconds longer before the next block would let them down.
6. **An unfelt knock** (30 of 32 outside by up to 24 cm with no word): only his word, or eyes, see it.
7. **The heading's flutter while standing after a small turn** on the flown-price tyre (one robot in eight, 10 to 18°; 3.9.0's).
8. **The crash session is a plan**; its pattern and its simulation under set 11 are not made.
9. **The tick has 0.1 ms left** (3.00 ms of 3.1 in a ring; standing under set 11 takes 2.54 where set 10 takes 2.43, not looked into).
10. **NEXT-FIRMWARE's items 3 and 4** (the eight balanced by the lean of its lobes; 15° where 15 is told): not taken up. The endless eight is in 3.9.1 as
   3.9.0 had it and is not flown on flight 14.
11. **The two pages' robot** still flies the old law; the ring and the walk are on no page.
12. **A robot with much play and a slow drive swings its drive to and fro** (one of 64 simulated; sets 9, 10 and 11 alike, so it is older than F32): in a
    ring that spends the heading's wheels, and the robot's own stop ends the ring. The flown robot's drives at 0.5 m/s (flight 13) showed no such swing.
