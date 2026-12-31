# Flight 10: open firmware 3.5.0: three long runs, one start each

**Flown on 2026-12-30: [the log](FLIGHT-10-LOG.md).** What follows is the plan as it stood. The owner's order F25 (2026-12-29: "we need to make testing longer, and less start and stop"), made in [F25](F25-LOG.md), and F26 (2026-12-30: "FLIGHT 10
becomes 3.5.0's: the same three long runs, but run B flies set 5 and set 6 in pairs (5, 6, 6, 5) on the slalom, tight curves and the eight"), made in [F26](F26-LOG.md);
what the firmware does: [CONTROL.md](../CONTROL.md#350-arcs-under-the-law-f26). One page; the evening is: write and fly. No Space test, no ritual, no video, no tape, nothing
told by hand. The tension wheel stays. One sentence approves the day, the write of 3.5.0 and every run below; typed once to the session and once in the app:

> I approve the flight day for <date>

**3.5.0**: the sum that counts is in the [ledger](../../development/LEDGER.md). **After switch-on it is set 5, the set that rides**, as in 3.4.0 (which was never flown): it
brakes hard (up to 9° of lean, and the robot's own stop front to back is 20° while it brakes), reads its own lean, ends an arc on its heading and takes the asked radius at
once. **Set 6 is new and a choice**: set 5 with its arcs steered by a plan and a law. Run B flies both. **The way back needs no write**: set 4 is 3.3.0's behaviour, tick for
tick (`67 01 04`). 3.3.0 is on the robot.

## The three runs

Each run has **one start** and lasts about ten minutes (twelve at most). It is made of blocks; the app says each block's name as it begins; a block stands 2 s, makes its
moves and ends with "come home", so the place is put right before the next one. **After a fall or a stop the run goes on at its next block: stand the robot up at the
starting place and let go**; it stands 5 s first. Space, Esc, STOP and a spoken "stop" end the flight as ever. The five beeps come before the end of each run.

| Run | Its blocks, in order | Simulated: minutes (9 in 10 within), score, whole |
|---|---|---|
| **A, at speed** | hard stops (full speed for 1.4 to 2.6 s, then the order back), turns on the spot, to and fro (twice three laps of 1.46 m, pushes on the way), the slalom (three times), tight curves (20 and 15 cm asked, twice), turns on the spot, the eight (twice), circles (20 and 15 cm) | 9.1 and 9.2 (10.3 and 10.7); 89 and 89 of 100; 15 of 16 on each judge, no fall (one ran out of its 12 minutes in the circles) |
| **B, old and new** | with set 5, then 6, then 6, then 5: the slalom (twice), tight curves (20 and 15 cm asked), the eight; twelve blocks, each said with its set | 10.4 and 9.8 (11.2 and 11.1); 83 and 86; 30 and 27 of 32; 0 and 4 falls (three under set 6: a curve, the slalom, the eight; one under set 5); 2 and 1 of 32 out of their 12 minutes in the last blocks |
| **C, the free ride** | five times "the ride" (a leg there and back with a push, the slalom, a full turn on the spot, a tight curve, a hard stop), turns on the spot in between; **flown again until the battery no longer arms** | 10.1 and 9.7 (10.9 and 10.5); 83 and 83; 16 and 14 of 16, one fall, one out of its 12 minutes |

Simulated on each of two judges (the model with play, with the numbers of flights 6 to 8 and with flight 9's); runs A and C on 16 robots with 3.4.0, whose set 5 is 3.5.0's
tick for tick: 1 fall in 64 runs; run B on 32 robots with 3.5.0: 4 falls in 64, three of them under set 6. Top speed 0.55 to 0.59 m/s; it leans up to 7° sideways (9° in the eight) and 10° front to
back (12°); 78 s of run A and 71 s of run C are above 0.3 m/s. **The rules against the law in run B** is what the day is for: where each arc ended against where it was asked,
set 5 beside set 6. Simulated, arcs that end within 4° in 100: the slalom 94 and 95 under set 5, 100 and 96 under set 6; with a push 72 and 70 against 99 and 94.
**A full circle is cut under set 6 before it begins** (to about 150° of 360°, the rest turned on the spot afterwards; note 5): its wheels cannot pay for more.

## The owner's additions (2026-12-30, before the sentence was typed)

- **Falls are data.** After a fall the run goes on at the next block: stand it up at the starting place and let go.
- **A block that falls twice is left out of that run.** A block is known by its name: after its second fall "the ride" is not flown again in that run C, and "the slalom, set 6" not in that run B.
  The app does it by itself (built this day, with tests); the next run begins with every block again.
- **If set 5 falls in three blocks of run A, run C is flown with set 4, if the app can do that without new code. It cannot**: the set is fixed in each run's steps. So run C stays with set 5.
  What the app does have under set 4 is flight 9's fast ones (to and fro, the slalom, the eight, hard stops, curves); they are flown in place of run C only if the owner says so at that moment.
- **Run C goes round until the app no longer arms or the owner says stop.** Breaking off does not take it from the later rounds (flight 8's rule, "twice broken off, left out", no longer holds for runs in blocks).
- At the end one question: what was exciting, what was boring, what looked bad?
- The tick's budget of 2.6 ms is accepted.

## Where it starts, and the floor it needs

**Every run starts "back right": 40 cm from the wall on the right, half a metre in front of the wall behind**, facing down the landing. That leaves 3.15 m ahead, 0.9 m to
the left, 0.4 m to the right and 0.5 m behind. Simulated, cm from the start, 9 robots in 10 within (the worst of 32 in brackets):

| Block | ahead | behind | left | right |
|---|---|---|---|---|
| hard stops | 141 (235) | 29 (38) | 2 (13) | 5 (16) |
| to and fro | 160 (198) | 27 (54) | 62 (105) | 28 (70) |
| the slalom | 263 (307) | 9 (12) | 57 (60) | 13 (29) |
| tight curves | 69 (71) | 9 (12) | 68 (72) | 11 (17) |
| the eight | 82 (99) | 36 (39) | 84 (104) | 33 (35) |
| circles | 81 (84) | 25 (47) | **92** (146) | 21 (26) |
| run B: the slalom, set 5 and set 6 | 274 (289) | 8 (14) | 57 (132) | 29 (55) |
| run B: tight curves, set 5 and set 6 | 70 (77) | 7 (14) | 74 (97) | 14 (56) |
| run B: the eight, set 5 | 58 (88) | 33 (42) | 86 (109) | 27 (44) |
| run B: the eight, set 6 | 67 (100) | 13 (44) | **99** (119) | 10 (18) |
| the ride | 254 (281) | 19 (41) | 60 (74) | 39 (62) |

So nine robots in ten stay inside in every block but the circles (2 cm over on the left, on one judge); run B's eight under set 6 has a centimetre to spare (it has a
shorter step to the left and a shorter drive than run A's: a circle that set 6 cuts rolls out to the left). **The worst simulated robots do not**: to and fro and the ride
go 20 to 30 cm too far to the right, the eight and the circles up to half a metre too far to the left. A circle that its wheels cut short rolls out; that is where the
far ones come from. A real wall ends such a run sooner than the simulation's floor: let it fall, stand it up, and the run goes on at the next block.
As a block begins the robot is truly 4 to 5 cm from its start (9 in 10 within 10 to 14) and faces 2° off (within 7).

## What a long run meets

- **The wheels wind up**: A + B is at about 35 as a block begins and at 60 to 80 in one of ten (each wheel's first stop is at 110). An arc that meets wound wheels is cut
  short and its rest is turned on the spot. Turns on the spot stand between the fast blocks.
- **Motor heat is not modelled.** The drive is asked for 1,500 to 1,900 PWM of 6,000 (root mean square), the reaction wheels about 300. If a motor is hot to the touch
  after run A, say so: the next day gets longer calm blocks.
- **Data**: the black box holds the last seconds of a run whatever its length; the recording grows as on any day. A run of this length has not been recorded on the robot.
- **The battery**: three runs are about 30 minutes of flying; flight 9's eight runs were 15. The app arms from 23.1 V; run C is flown again until it no longer does.

## What is a gamble

- **Set 6 has not flown, and simulated it falls more often than set 5 in the fast eight** on one judge (5 of 48 for 1); in run B, simulated, it fell 3 times in 64 runs and set 5 once. If it falls,
  stand it up: the run goes on with the next block. Its arcs lean further (up to 9°).
- **Set 5 has not flown.** It leans 9° to brake where 3.3.0 leant 1°, and its first drive after switch-on is still set 4's: it learns its lean there (the app does not say note 29 yet).
- **The robot's own stop is 20° front to back while it brakes**, and the app's is 21° there: neither cuts a hard stop short any more. Sideways nothing changed (15° and 14°).
- **Grabbed or lifted, the motors go off later than under the old law** (about 3 s). Lay it down or switch it off; do not hold it.
- **The eight is worse under sets 5 and 6 than under set 4 in simulation** (70 and 75 for 77): if it is on the day too, that is a result.
- **A wall under set 5 is not tried.** No block of the day drives into one. On the older model of the robot (the demo page's, before F23, which is no judge of the algorithm) set 5 ends a drive of 0.3 m/s into a
  cushion with the wheel-speed stop (SF-5: motors off) where the old law stands, and misses "come home" from 1.67 m in one run of ten. On the two models fitted to flights 6 to 9 every block comes home within 5 cm.
  If it meets a wall on the day: let it fall, as ever.
- **A push right after letting go**: no block pushes in the first seconds; why it once fell there is not proven ([F25's log](F25-LOG.md), part 3).

## The start prompt (Opus, bench mode, a new conversation)

> Flight 10, bench mode. At most 20 minutes of preparation, then the owner. Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/history/FLIGHT-10.md. Build the app
> (`.\scripts\build.ps1 -Test`). `python firmware/scripts/fill_and_build.py` gives 3.5.0 with the sum in the ledger; set the write tool to that sum and try it on the simulated chip.
> No quick suite (F26 ran it), no Space test, no video, no tape. Then he types "I approve the flight day for <date>" to you and in the app. Write, read back, wait for
> "confirmed", plug out. In the app: the open firmware's setting, supervised verification, the start by itself, the flight patterns and the fast data on; one click on "Fly the
> day". Tell him once: three runs of about ten minutes, one start each; every run starts back right, 40 cm from the wall on the right and half a metre in front of the wall
> behind; the app says each block as it begins, in run B with its set; after a fall he only stands it up at the starting place and it goes on with the next block; it brakes hard
> now and leans far when it does; under set 6 a full circle is cut short on purpose. Ask nothing between runs. To end the day early: "End the flight", which also disarms; in doubt the emergency stop first. Afterwards: the black boxes, the
> export, `flight_report.py`; from run B the score of each block and where each arc ended against where it was asked, set 5 beside set 6 (the slalom, the curves, the eight;
> the plan says 94 and 100 arcs in 100 within 4° in the slalom), every note 5 (an arc cut) with A + B at that moment, and every fall with its block and its set; from every run note 29 (the lean it
> read), the seconds a leg of 1.46 m and a stop from full speed took (the plan says 3.9 s and 0.6 s), where each arc ended against where it was asked, the radius driven for
> 20 and 15 cm asked, how far from its start each block began, A + B as each block began, and whether a wall was touched. Then `python scripts/verify_algorithm.py` and
> `python algorithm/fit.py` with the new recordings in the data pack. The log `docs/firmware/history/FLIGHT-10-LOG.md`, the ledger, commit, push.
