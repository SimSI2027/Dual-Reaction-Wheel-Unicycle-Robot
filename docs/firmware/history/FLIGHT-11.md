# Flight 11: open firmware 3.6.0: three long runs under set 7

**Flown on 2026-12-30: [the log](FLIGHT-11-LOG.md).** What follows is the plan as it was before.

The owner's order F27 (2026-12-30), made in [F27](F27-LOG.md); what the firmware does: [CONTROL.md](../CONTROL.md#360-room-to-catch-itself-f27) and
[the algorithm, 3.6.0](../../ALGORITHM.md#360-room-to-catch-itself-which-way-is-forward-the-law-in-every-arc-set-7-f27-flown-on-flight-11). One page; the evening is: write and fly.
No Space test, no ritual, no video, no tape, nothing told by hand. The tension wheel stays. One sentence approves the day, the write of 3.6.0 and every run below; typed
once to the session and once in the app:

> I approve the flight day for <date>

**3.6.0**: the sum that counts is in the [ledger](../../development/LEDGER.md). **After switch-on it is set 7.** It plans its speed by the room its wheel needs to catch
the body (0.55 m/s at most; the drive's command may go from 6,000 to 7,000 of 7,200 only while the body falls), keeps its direction through a warming gyro and through
the hands, lets an arc wait for the law's speed and makes up an arc that the next order cut. **The way back needs no write**: `67 01 05` is flight 10's behaviour tick
for tick, `67 01 04` flight 9's. 3.5.0 is on the robot.

## The goals, written before the flight

1. **No hit.** Every block fits the landing for nine simulated robots in ten, from a start in the middle of its width (the table below).
2. **No speed fall**: no fall forward with the drive's command at its limit. (Flight 10: two, both at the end of a slalom arc.)
3. **Forward within 10° after each run**, by the yardstick: the robot is stood up facing the same way at every start, and the app says how far its "forward" has gone
   since the first start. (Flight 10: 19° and 41° after the two long runs.) Simulated: 3.5° after run A in the middle robot, within 8.4° for nine in ten; **the first run after
   switch-on is the exception**, see the gambles.
4. Beside them, counted and not goals: slalom arcs that end within 4° under set 7 against set 5 (simulated 96 against 92 in 100, with a push 94 against 70); seconds
   of jagged standing (flight 10: 9 %; simulated 3 and 6 %); how often the old law took the robot back (flight 10: 27 times; simulated 5 a run).

## The three runs

Each run has **one start**, is made of blocks said aloud, and each block ends with "come home". **After a fall or a stop the run goes on at its next block: stand the
robot up at the starting place and let go.** Every run turns as far to the left as to the right, on the spot and in its arcs. Space, Esc, STOP and a spoken "stop" end the
flight as ever.

| Run | Its blocks, in order | Simulated on two judges: minutes (9 in 10 within), score, whole |
|---|---|---|
| **A, arcs and room** | turns on the spot; the slalom (three times); tight curves (20 and 15 cm, to the left, then to the right); to and fro (twice two laps of 1.46 m, a push on each leg); hard stops (full speed for 1.4, 1.8 and 2.2 s, then the order back); the eight (15 cm); a circle of 20 cm each way | 7.1 and 7.3 (8.3 and 8.6); 88 and 86 of 100; 32 and 32 of 32 |
| **B, set 7 and set 5** | the slalom twice under set 7, then 5, then 5, then 7, each block said with its set; turns on the spot; tight curves to both sides | 6.7 and 6.6 (7.2 and 7.1); 92 and 91; 30 and 32 of 32 (a fall and a stop, both under set 5 in the slalom) |
| **C, the free ride** | four times "the ride" (a leg there and back, the slalom, a full turn on the spot, a tight curve, a hard stop), to the left and to the right in turn, turns on the spot between; **flown again until the battery no longer arms** | 8.4 and 8.5 (9.9 and 9.6); 82 and 81; 32 and 32 of 32 |

Simulated with 3.6.0 on 32 robots on each of two judges: the model with flight 10's numbers (the drive at 146 ms) and the one before it. It rolls at up to 0.59 m/s
when it catches itself; **the plan's top is 0.55 m/s** (3.5.0: 0.51 planned with 0.13 m/s of room; now 0.21 m/s of room is kept, which is what 4° of lean and 15°/s of
tipping take). It leans 7° sideways and 10° front to back (13° at worst). The fast legs run along the middle of the landing and end 1.4 to 1.9 m short of the wall ahead.

## The owner's additions (2026-12-30, before the sentence was typed)

- **Warm gyro.** After the write the robot lies still, switched on, for **10 minutes** before its first start: "forward" drifts in the first run while the sensor warms (simulated 43°). The day is armed after
  about nine of them (the app disarms after five minutes without input), and the test of the link is the last minute.
- **Falls are data.** After a fall the run goes on at the next block: stand it up at the starting place and let go. **A block that falls twice is left out of that run** (the app does it, as on flight 10).
- **Run C goes round until the app no longer arms or the owner says stop.**
- Fast data on; nothing heavy runs on the PC during a flight. No Space test, no ritual, no video, no tape.
- At the end one question: what was exciting, what was boring, what looked bad?

### Predictions, written before the flight

From [params-flight10.json](../../../algorithm/params-flight10.json) and the simulations above, taken down by what flight 10 flew of what was simulated for it (slalom arcs simulated 100 and 96, flown 8 of 15; score 89, flown 69). In brackets the range I
would be surprised to see it leave (about 8 in 10 sure). The truth is set beside them in the flight's log before anything is fitted again.

| | Predicted | Simulated |
|---|---|---|
| **The drive's answer**: time constant, fitted again | 146 ms (130 to 165) | 146 |
| ... the wheel's speed 0.25 s ahead by these numbers, above 0.2 m/s: error in counts a tick | 2.0 (1.7 to 2.5) | - |
| ... 6,000 PWM from standing, by these numbers: speed after 0.1, 0.25, 0.5 s | 0.38, 0.63, 0.74 m/s (nothing in the plan asks for it for so long) | the same |
| **The leg of 1.46 m** (28 quarters, run C, without a push), in the middle | 4.3 s (3.6 to 5.2); the limit of physics is 3.27 | 3.9 and 4.2 (set 5) |
| **Slalom arcs within 4°, set 7** (runs A, B and C) | 75 in 100 (60 to 88) | 96 and 99 |
| ... **set 5** (run B) | 55 in 100 (35 to 70) | 92 and 94 |
| Tight curves within 4°, set 7 | 90 in 100 (75 to 100) | 94 to 100 |
| Full circles of 15 and 20 cm whole (within 12°) | 1 in 4 | - |
| **Falls** in runs A, B and the first C | 2 (0 to 4); a fall with the drive at its limit under set 7: none (3 in 4 sure); set 5 falls in run B: 1 in 2 | 0 to 1 |
| **Hits** in the same three | 1 (0 to 3) | - |
| "A wall" said where there is none | 1 (0 to 3) | 0 |
| **Jagged seconds** while it stands | 8 % (5 to 12) | 3 to 6 % |
| The old law took it back | once a minute (0.5 to 1.5) | 0.7 a minute |
| **The yardstick**: a start against the first, in the middle | 6° off; 7 starts in 10 within 10° | 3.5° |
| ... the second start (after the warm first run) | within 10°: 55 in 100 sure | 43° without the warm-up |
| **Top speed**, mean of half a second | 0.58 m/s (0.54 to 0.62) | 0.55 planned, 0.59 when it catches itself |
| The command above 6,000 PWM | 10 times in the three runs, each under 0.3 s | - |
| Score, runs A, B, C | 78, 80, 75 | 88, 92, 82 |
| Control steps the robot counts as late | none | the longest is 2.59 ms of 5 |

## Where it starts, and the floor it needs

**Every run starts "back, in the middle": 65 cm from either side wall, half a metre in front of the wall behind**, facing down the landing. That leaves 3.15 m ahead,
0.65 m to each side and 0.5 m behind. The app says the place before each run. Simulated, cm from the start, nine robots in ten within, on the two judges (the worst of
32 in brackets):

| Block | ahead | behind | left | right |
|---|---|---|---|---|
| the slalom | 243 and 248 (298) | 8 (12) | 48 and 41 (114) | 31 and 14 (41) |
| tight curves | 61 and 64 (153) | 9 (12) | 61 and 62 (77) | 62 and 64 (106) |
| to and fro | 162 (177) | 17 (21) | 10 (53) | 15 and 47 (148) |
| hard stops | 127 (132) | 42 (48) | 5 (10) | 10 (15) |
| the eight | 53 (75) | 20 (27) | 52 and 61 (65) | **66** and 21 (75) |
| circles | 81 (118) | 38 (52) | 44 and 55 (111) | 57 (68) |
| run B: the slalom, set 7 | 245 (255) | 7 (11) | 38 (105) | 12 (64) |
| run B: the slalom, set 5 | 269 (315) | 7 (11) | 48 (69) | 11 (121) |
| the ride | 240 (280) | 28 (56) | 57 (129) | 64 (94) |

So nine robots in ten stay inside in every block but the eight on one judge (1 cm over on the right). **The worst simulated robots do not**: a figure that went wrong
rolls out up to half a metre too far to a side. A wall ends such a figure now (below). As a block begins the robot is truly 3 cm from its start (9 in 10 within 8 to
11) and faces 2° off (within 5).

## What is new on the day

- **The yardstick is said.** A second and a half after every start but the first the app says "Forward is 4 degrees to the right of the first start" and writes it
  down. Stand the robot up facing the same way each time; nothing else is asked.
- **A hit ends the figure.** Once the robot says that it felt a wall, the app says "It hit something, so the figure is off", sends its stop (the robot goes down, as
  at any stop) and the run goes on at the next block after it is stood up at the start. It does not come home from a place it no longer knows.
- **The drive may sound harder for a moment**: up to 7,000 of 7,200 while it catches itself, never for a planned speed. The stop for a drive at its limit follows that limit.

## What is a gamble

- **Set 7 has not flown.** Simulated with flight 10's numbers it fell in none of 120 slaloms and curves where set 5 fell in five; in flight 11's 192
  simulated long runs it fell in none (the one fall and the one stop are set 5's, in run B's slalom).
- **Forward in the first run after switch-on is not mended.** The gyro's drift with warmth is learnt from the rests, lying still with the motors off; before the first
  run there is one rest. Simulated with a gyro that warms by 4° in the run: 43° off after the first run, 3.5° after the next. How much the real sensor warms is not
  known: the yardstick of the day says it.
- **A wall that is not there** was what set 7 still fell by, found and mended at the end of F27 (CT-56): in 192 simulated long runs the firmware said "a wall"
  three times on an open floor, in the swing after a brisk start or a catch, and its gentle answer to a wall let the body fall each time. Now: not once in 192.
  If it happens on the day, the app ends the figure as if it had hit.
- **A real wall is not always said** (simulated under set 7, `python algorithm/live/walls.py`; the same before and after CT-56): of 156 touches "a wall" was said
  after 65, 61 ended in a fall, and most of the rest by the robot's own stop for the drive wheel's speed. A hard edge that stops the wheel alone, met under driving
  law 1, was felt in none of 32 and the robot fell over it. So a hit ends the figure by the note, by a fall or by a stop; the goal of the day is none.
- **Circles and the eight are no better.** A full circle stays with the rules (under the law its wheels paid for 147° of 360°); a start wound to the far side is not built.
- **Under set 5 the slalom of run B falls in about one simulated run of sixteen**, as on flight 10. That block breaks off and the run goes on.
- **52 bytes are free in the slot, and the longest tick is at its limit** ([BUDGET.md](../BUDGET.md)).
- **Motor heat is not modelled.** The drive is asked for about 1,700 PWM (root mean square) as on flight 10; commands above 6,000 last tenths of a second.
- Jagged standing and the old law taking the robot back are not mended beyond what the room to catch itself gives ([F27's log](F27-LOG.md), part 4).

## The start prompt (Opus, bench mode, a new conversation)

> Flight 11, bench mode. At most 20 minutes of preparation, then the owner. Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/history/FLIGHT-11.md. Build the app
> (`.\scripts\build.ps1 -Test`). `python firmware/scripts/fill_and_build.py` gives 3.6.0 with the sum in the ledger; set the write tool to that sum and try it on the simulated chip.
> No quick suite (F27 ran it), no Space test, no video, no tape. Then he types "I approve the flight day for <date>" to you and in the app. Write, read back, wait for
> "confirmed", plug out. In the app: the open firmware's setting, supervised verification, the start by itself, the flight patterns and the fast data on; one click on "Fly the
> day". Tell him once: three runs of seven to nine minutes, one start each; **every run starts back, in the middle of the landing's width, half a metre in front of the wall
> behind, facing the same way every time**; the app says each block as it begins, in run B with its set, and after each start how far "forward" has gone; after a fall he
> only stands it up at the starting place and it goes on with the next block; if it touches a wall the app stops that figure and says so. Ask nothing between runs. To end
> the day early: "End the flight", which also disarms; in doubt the emergency stop first. Afterwards: the black boxes, the export, `flight_report.py`; then against the plan's
> goals: every hit (note 2) with its block; every fall with its block, its set, the drive's command and the lean in the last second (was the command at its limit, 6,000 to
> 7,000?); the yardstick at every start as the app wrote it ("Forward at this start"), and `python algorithm/forward.py flown` with the new recordings in the data pack;
> from run B where each slalom arc ended against where it was asked, set 7 beside set 5 (the plan says 96 against 92 in 100 within 4°); how often the command was above
> 6,000 and for how long; jagged seconds while it stands and how often the old law took it back (note 25); the top speed of each leg (the plan says 0.55 m/s). Then
> `python scripts/verify_algorithm.py` and `python algorithm/fit.py` with the new recordings. The log `docs/firmware/history/FLIGHT-11-LOG.md`, the ledger, commit, push.
