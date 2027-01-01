# Flight 12: open firmware 3.7.0: the breaking point

**Flown on 2026-12-31: [the log](FLIGHT-12-LOG.md).** What follows is the plan as it was before.

The owner's order F28 (2026-12-30): "lean, lean, and more leaning", "lean hard and counter with acceleration", "we need to know where the breaking point is
before setting limits". Made in [F28](F28-LOG.md); what the firmware does: [CONTROL.md](../CONTROL.md#370-lean-as-the-way-to-move-f28) and
[the algorithm, set 8](../../ALGORITHM.md#370-lean-as-the-way-to-move-set-8-f28-flown-on-flight-12). One page; the evening is: write and fly. No Space test, no ritual, no
video, no tape, nothing told by hand. The tension wheel stays. One sentence approves the day, the write of 3.7.0 and every run below; typed once to the session and
once in the app:

> I approve the flight day for <date>

**3.7.0**: the sum that counts is in the [ledger](../../development/LEDGER.md). **After switch-on it is set 8**: every start, stop and reversal leans to the plan's
limit (10.5°), an arc leans up to 12° into its circle and speeds up while it turns, and the guard judges the body against the plan, not against zero. **The drive
is switched at 20 kHz**, above what people hear. **The way back needs no write**: `67 01 07` is flight 11's behaviour, `67 01 05` flight 10's, tick for tick.
3.6.0 is on the robot. Everything here is simulated; set 8 has not flown.

## The goals, written before the flight

1. **The map.** For each trick the largest lean that held, and what ended the rung above it: a fall, the motor at its limit, a wheel-speed stop, the reaction wheels' stop.
   Falls are the purpose in run B: at most twelve.
2. **Run A whole**: every block inside the landing (the table below), the hard stop standing within 0.9 s at 9° or more, the long lean in one lean.
3. **By ear**: is the drive at 20 kHz quieter than at 10? Run A begins with the same two legs at each.
4. Beside them, counted: how often the old law took the robot back (flight 11: 44 times in 43 minutes; simulated now 0.0 to 0.1 a run of 8 minutes); jagged
   standing (flight 11: 10 %; simulated 2 to 3 %); the command's jumps from tick to tick (flight 11: 160 standing, 340 at speed).

## The three runs

Each run has **one start, at the rear centre**, is made of blocks said aloud, and each block ends with "come home". **After a fall or a stop the run goes on at
its next block: stand the robot up at the starting place and let go.** Space, Esc, STOP and a spoken "stop" end the flight as ever.

| Run | Its blocks, in order | Simulated on two judges |
|---|---|---|
| **A, the best of set 8** | the sound at 20 kHz, then at 10 (two legs of 83 cm there and back each); hard stops (three, from full speed); the long lean (full speed back, one order: forward; twice); the slalom (twice); tight curves (20 and 15 cm, to the left, then to the right); turns on the spot; circles to the left (20 and 15 cm); circles to the right; the spiral (two circles of 20 cm on end, speeding up, each way, each after a step of 21 cm to the other side). **Every circle and spiral begins 83 cm ahead with a half turn on the spot the other way**, which winds the reaction wheels for it (below): the robot then faces the start and comes round towards it | 8.5 and 8.6 minutes (9 in 10 within 9.3 and 9.7; the longest of 96 robots 11 minutes); score 92 and 91 of 100; **whole about nine times in ten** (32 and 31 of these 32 robots, 55 and 54 of 64 others); 78 s above 0.3 m/s, top 0.59 m/s; leans 11.8° sideways and 12.1° front to back in the middle robot |
| **B, the limit run** | six ladders, each rung harder than the one before (the table below). Under the limit run's frame: the robot's lean stop at 30° front to back and 25° sideways, the app's behind it, the plan free to use 7,000 of the command, **and the drive wheel's stop at 95 counts a tick for 10 ticks and 70 for 100 (the owner, 2026-12-31; everywhere else 70 and 52)**. **A ladder ends once it broke off twice; twelve break-offs end the run** | about 11.5 minutes of orders if nothing broke off; of 26 rungs about 5 break off (3 to 7) |
| **C, the free ride** | the ride (a leg there and back, the slalom, a full turn on the spot and a circle the other way, a hard stop, the long lean), turns on the spot, the ride again: **leaning by 80 % of what run B held for sure** (below); flown again until the battery no longer arms | 4.8 and 5.0 minutes; score 90 and 88; whole 31 and 30 of 32; top 0.61 m/s; leans 12.7° front to back and 8.2° sideways (held: 14 and 10°, so 11 and 8) |

## Run B: the ladders

A rung is one figure from the rear centre and back home. The app says the ladder and the rung ("The hard stop: 16 degrees"), flies it, and after the ladder says
what it held ("The hard stop held 14 degrees"). A rung that breaks off (a fall or any stop) counts for its ladder; after two the ladder is over and the next begins.
What a ladder held is its highest rung flown whole; **what it held for sure** is its highest rung flown whole below the first that broke, and that is what run C
rides on. A rung whose limit the robot did not confirm (its note 30) is flown but does not count.

| Ladder | What a rung is | Rungs | Simulated, 16 robots on each judge: where it breaks |
|---|---|---|---|
| **the hard stop** | 125 cm ahead first, then full speed (0.5 m/s) for 1.6 s, then the order back: it leans back by the rung's degrees | 12, 14, 16, 18, 20° | 12 and 14° hold in all; at 16° 4 of 16 break off (3 fall); at 18° 8 and 9; at 20° 11 and 12. What ends them: the fall in 34 of 48, the drive at its limit in 11, the wheel-speed stop in 3 |
| **the slow stop** | the same from 0.33 m/s | 14, 17, 20, 23° | 14° holds in all; at 17° 1 and 2 of 16 break off and none falls; at 20° 5 (2 and 3 fall); at 23° 6. What ends them: the drive at its limit in 16 of 25, the fall in 6 |
| **the long lean** | rolling back at full speed, one order: forward; one lean through zero | 12, 14, 16, 18, 20° | 12 and 14° hold in all, 16° in 16 and 14; at 18° 9 of 16 break off (3 and 5 fall); at 20° 13 and 12. What ends them: the fall in 21 of 45, the drive at its limit in 21 |
| **the circle at speed** | 83 cm ahead, a half turn to the right, then a circle of 20 cm to the left, speeding up while it turns; the rung is the lean it may have | 8, 10, 11° | none falls; it leans 7.3 to 7.9° in the middle of the circle (10.6 at most) at 0.52 to 0.53 m/s: the speed, not the limit, bounds it |
| **the tightest circle** | the same to the right (a half turn to the left first): a circle of 15 cm (lean up to 14°), then of 12 cm (18°) | 15 cm, 12 cm | both hold in all (9.0 to 9.5° in the middle at 15 cm, 10.3 to 10.7 at 12 cm, 12.7 at most; each wheel at 99 to 102). Begun without the half turn, 12 cm fell in 3 of 32 and leant 2° less |
| **the catch** | standing, the robot tips itself sideways by the rung's degrees for a quarter of a second, to the left and to the right in turn, and catches itself | 3, 4, 5, 6, 7, 8, 10° | to 5° all hold; 6 and 7° fall in 1 of 16; 8° in 5 and 6; 10° in 11 and 12 |

**What breaks first is now mostly the fall.** Until the owner's decision of 2026-12-31 the wheel-speed stop (SF-5) ended 55 of 70 simulated break-offs: to lean back by
q degrees the wheel must first run ahead of the body by about 2 to 2.5 counts a tick for each degree, and from 0.5 m/s (38 counts) a stop of 16° asks for more than
SF-5's 70. "We would have measured our rule, not the robot." **In a limit run SF-5 is now at 95 counts a tick for 10 ticks and at 70 for 100**, as long as the lean
stop is wide there; everywhere else it is at 70 and 52 as before. Of 162 simulated break-offs 85 are now the lean stop (the body fell past 30°), 48 the stop for a drive
at its limit (7,000 for half a second: the motor has no more), 20 the reaction wheels' stop (120 to 130, which the catch on the spot reaches at 8°) and 9 SF-5. The
planned lean tops out near 21°, with the wheel at 0.95 to 0.99 m/s: rungs of 23° and 26° from full speed were simulated, are as 20° and are not flown. The slow stop
is flown as well: from 0.33 m/s the wheel has room for more lean, and what ends it is mostly the motor at its limit. In the circles no stop ends a rung: their lean is
the rate of turning times the speed, and both are the plan's. An arc planned faster in a limit run leant 13 to 15° and left the landing by 20 cm (simulated), so it
was taken out again; it is the first of the dials for F29 ([F28's log, section 18](F28-LOG.md#18-rules-as-dials-for-f29)).

## Where it starts, and the floor it needs

**Every run and every rung starts at the rear centre: 65 cm from either side wall, half a metre in front of the wall behind**, facing down the landing: 3.15 m
ahead, 0.65 m to each side, 0.5 m behind. The app says the place before each run. Simulated, cm from the start, nine robots in ten within, on the two judges (the
worst of 32 in brackets):

| Block of run A | ahead | behind | left | right |
|---|---|---|---|---|
| the sound, hard stops | 96 (103) | 15 (22) | 1 (8) | 2 (3) |
| the long lean | 209 (233) | 4 (10) | 14 (169) | 7 (7) |
| the slalom | 276 (284) | 5 (11) | 39 (58) | 11 (13) |
| tight curves | 42 (53) | 4 (12) | 43 (48) | 50 (53) |
| circles to the left | 95 (107) | 4 (12) | 27 (47) | 51 (53) |
| circles to the right | 94 (121) | 4 (10) | 47 (68) | 22 (24) |
| the spiral | 118 (128) | 6 (11) | 54 (60) | 50 (75) |
| run C: the ride | 280 (290) | 8 (13) | 48 (62) | 48 (63) |

Every block is inside the landing for nine robots in ten. **The worst simulated robots are not** (a long lean that swerved 1.7 m to the left, a
circle 68 cm, a spiral 75 cm): a wall ends such a figure, as on flight 11. **The spiral is the tightest fit**: on 64 other robots (the second attack) it stays within 57 cm to the
left and 44 to the right for nine in ten, the worst at 82 and 72, and its track crosses the wall's line in 4 runs of 58 with flight 10's drive and 1 of 58 with flight 11's; without its step
to the other side first it did so in one run in seven. **A circle that begins with its half turn lies on the side it turns away from**: the robot
faces the start as it begins, so a circle to the left lies to the right of the middle. **Run B's rungs may leave the landing: that is what a limit run is.** The hard stops and the long lean run down the middle and
end half a metre and more short of the wall ahead (the stops 2.2 m ahead of the start, the long lean 2.6 m), and a stop's rung comes back to within 12 cm behind the
start, the wall half a metre behind it (it begins 125 cm ahead for that: with a limit run's wider wheel-speed stop a stop that fails rolls back at up to 0.99 m/s, and begun 62 cm ahead it came 58 to 60 cm behind the start, simulated); the circles' rungs stay within 54 cm of the middle to either side and 1.2 m ahead (simulated, the worst of 16). **Flown as one run** (64 robots, each until its first break-off; SIMULATED): 60 break off, 48 of them in the hard stop (6 at 16°, 31 at 18°, 11 at 20°), 12 in the catch or the long lean; by what ended them 34 the lean stop, 15 the drive at its limit, 7 the wheel-speed stop, 4 the reaction wheels. Every rung stays within 2.9 m ahead and 12 cm behind; **one robot in 64, its heading knocked 15° by a hard stop that just held, ran the slow stop's rungs 51 to 73 cm to the left** (the wall is at 65): a wall ends that rung, and the next begins at the start.

## What is new on the day

- **Leans beyond 20.5° are in the recording now.** The fast data carry roll and pitch in steps of 0.02° up to 40.9° (until 3.6.0: 0.01° up to 20.47°).
- **The limit run is told by one frame and is over at the end of the run**: its plan ends at `69 00 00`, at "come home" of every rung, in the link's hold, on a
  direction key, at any stop and at switch-off, and the wide stops go within 3 s of that, as soon as the body is back within 10°. Outside it every stop is as on
  flight 11; the app's stop for the lean is at 14° sideways and 21° front to back as before, and at 27° and 34° only while a limit is told and 3 s longer.
  The robot confirms each limit (note 30) and the app asks up to three times; a limit is refused in the middle of a drive by distance or on the way home.
- **Twelve falls end run B**, said aloud ("12 falls: this run is over"). The day goes on with run C.
- **Run C leans by what run B held for sure**: front to back 80 % of the lower of the hard stop's and the long lean's, **12° at most**; into an arc 80 % of the
  circle at speed's; told again after every "come home", as long as the app stays open. If a ladder held nothing for sure, or less than the frame's least (8°),
  the plan is the firmware's own (10.5° and 12°). Simulated with 14° and 10° held: 62 of 64 rides whole, one robot 79 cm to the left.
- **The sound**: run A's first block is at 20 kHz, its second at 10 kHz, the same two legs; everything after is at 20. The owner says which he liked.
- **The map**: `python firmware/scripts/lean_map.py <the day's recording>` prints, for every rung, the largest lean front to back and sideways, the top speed and
  how it ended, and for the whole day the largest lean by speed. **The robot tells its gyro's zero and warmth** (note 33, every 30 s), for the drift of forward.
- **The camera is not in the day.** The app listens for it only when started with `-Camera`; without, nothing is different ([camera/](../../../camera/README.md)).
- **The drive's command reaches 7,000 on the robot for the first time.** 3.6.0's driver cut every command at 6,000, so flight 11's set 7 never had the 7,000 that
  were approved for the catch; 3.7.0's driver takes them (set 7's and set 8's catch, and a limit run's plan).

## The owner's additions of the day (2026-12-31, before the sentence)

1. **After the write the robot lies still, switched on, for ten full minutes before the first start** (a warm gyro). Supervised verification stays off until they are
   over, so "Fly the day" cannot begin earlier (on flight 11 it began after 4 min 14 s).
2. **If run A breaks off three blocks, the day goes on to run B all the same**: run B is the purpose of the day. The app does it by itself ("3 falls: this run is
   over. Next: run B").
3. **If the battery gets low before run B is done, the session tells the owner: he charges it, and run B is finished before run C.** The app stays open; the flight waits
   for the robot and goes on with run B's next rung. A rung that the battery's own stop ended says nothing about the lean and is marked in the map.
4. **If 20 kHz makes the robot stand rougher than 10, the rest is flown at 10, and it is written down.** For that each of the two sound blocks begins with ten seconds of
   standing. The rule, fixed now: over the still seconds of the two blocks, 20 kHz is rougher if the body's rate front to back (its spread) **and** the drive command's
   are both more than 1.25 times those at 10 kHz. Then the session presses "The rest at 10 kHz", and the next block tells it.

At the end one question: which sound was better, and what was exciting, boring or bad?

## Predictions, written before the flight

From the simulations above, taken down by what flight 11 flew of what was simulated for it. In brackets the range I would be surprised to see it leave.

| | Predicted | Simulated |
|---|---|---|
| **The hard stop of run A**: stands after | 0.9 s (0.7 to 1.2), leaning 9° (7 to 11) | 0.65 to 0.73 s at 9.0 to 9.9° |
| **The long lean of run A**: from the order to 0.45 m/s forward | 1.5 s (1.2 to 2.0), one lean of 8° (6 to 10) | 1.2 s at 8.9° |
| **Held for sure, the hard stop** (from 0.5 m/s) | 16° (14 to 18); ended by a fall, not a stop for the wheel: 2 in 3 | 14 to 18°, 16° in the middle |
| **Held for sure, the slow stop** | 20° (17 to 23); ended by the drive at its limit | 17 to 23° |
| **Held for sure, the long lean** | 16° (14 to 18) | 16° |
| **The circle at speed**: all three rungs whole | 2 in 3 sure; leans 7° in the middle (5 to 9), top 0.5 m/s | 7.3 to 7.9°, 0.52 to 0.53 m/s |
| **The tightest circle** | 15 cm held: 2 in 3; 12 cm: 1 in 2 | both in all |
| **Full circles that come round within 10°** (run A's four, the five rungs, the ride's two) | 6 of 11 (3 to 9) | two in three; one in four without the half turn first |
| **Held, the catch** on the spot | 5° (4 to 7); ended by the reaction wheels' stop | 5 to 7° |
| **Break-offs in run B** | 6 (3 to 9) | 5 |
| **Run A whole** (no block broke off) | 2 in 3 sure | 9 runs in 10 (172 of 192, on 96 robots) |
| **Falls in run A** | 1 (0 to 3) | none in 32 and 1 in 32 runs |
| The old law took it back, run A | once (0 to 4) | 0.0 to 0.1 times |
| Jagged standing | 6 % (3 to 10) | 2 to 3 % |
| The command's jumps from tick to tick | 140 standing, 280 at speed: a tenth to a fifth less than flight 11, **not halved** | set 8 10 to 20 % below set 7 |
| **20 kHz against 10**, by ear | quieter: 3 in 4 sure | - |
| Top speed, mean of half a second | 0.60 m/s (0.55 to 0.64) | 0.59 to 0.62 |
| Leans beyond 20.5° in the recording | in 2 rungs or more of run B | the upper rungs of the stops and the long lean |

## What is a gamble

- **Set 8 has not flown, and simulated it still falls in arcs where set 7 does not**: once in 384 slaloms, curves, eights and circles on the PC it was made on,
  twice on GitHub's, where set 7 had none (2 for 0 with flight 10's numbers before the guard waited for twelve half swings). Set 8 starts harder, and a slow
  drive overshoots at a start. `67 01 07` is set 7.
- **20 kHz was never on the robot.** The driver is sold for up to 25 kHz; twice the switching is more heat in it, and the PWM at which the motor begins to move may
  be another. The firmware learns its drive again in flight, as after every switch-on; if the robot stands rougher at 20 than at 10 in run A's first two blocks,
  say so, and `6B 00 0A` (the app's second block does it) is 10 kHz again without a write.
- **The lean in circles is 7 to 8°, not the 10 to 12 asked for**: at 20 cm and 0.5 m/s the wheel is near its speed stop. The owner's "steering under the fall" as
  one coupled law is not in the chip ([the algorithm](../../ALGORITHM.md#370-lean-as-the-way-to-move-set-8-f28-flown-on-flight-12)).
- **The command's jumps are not halved**, only the switching frequency is doubled. What was tried and left out is in [F28's log](F28-LOG.md).
- **A cut arc now shortens the next one** (so that a slalom keeps its line); simulated it left 3 drives of 553 more than 20° off for 10, with 8 falls for 5 in
  192 slaloms, which proves nothing either way.
- **Motor heat is not modelled**; run B's hard stops ask for the full command for tenths of a second, twenty times.
- **In a limit run the drive wheel's stop is wider** (95 and 70 counts a tick): a stop that fails rolls back at up to 1 m/s before the lean stop or the stop for a drive at
  its limit ends it; its rungs begin 125 cm ahead for that. A robot lifted, grabbed or carried while a limit is told is still switched off (simulated: every one of 16 in
  each of 11 ways, after 0.4 to 2.2 s in the middle, 4.9 s at most), later than in other runs: Space before it is lifted.
- **Forward still goes to the left in motion** (flight 11: 1 to 4° a minute); the yardstick is said at every start as on flight 11.
- 1,184 bytes are free in the slot, and the longest tick is 2.81 ms (the one in which an arc is ordered at speed; a tick of a sprint 2.67); its limit was 2.6 and is 2.9 from 3.7.0 on ([BUDGET.md](../BUDGET.md), decisions 80 and 81): the stop
  for a late tick (SF-9) is at 4.0 ms three times in a row, as ever.
- **Two agents attacked the law, the stops, the frames and this plan, twice** ([the gate](F28-LOG.md#11-the-gate-two-attacks-and-what-was-mended), [the second attack](F28-LOG.md#16-the-second-attack-e-and-what-was-mended)).
  Not mended: a circle before a hard stop leaves the wheels wound for it; a drive 20 % weaker loses set 8 more often than set 7.
- **Lifted while it balances, set 8 keeps its motors on longer than set 7** (the second attack, [F28's log, section 16](F28-LOG.md#16-the-second-attack-e-and-what-was-mended)):
  the rule for a drive wheel without hold waits while the body falls, so that a shove can be caught, and hands that swing the robot look like a fall. Simulated,
  lifted and swung: off after 0.8 to 1.3 s in the middle and 5.4 at most, by the wheel-speed stops or the lean stop, where set 7 needs 0.2 and 0.8; held still
  it is off as fast as ever. **Space before it is lifted.**
- **A hard shove front to back is caught over 0.8 m of floor** (1.1 at most), turning 15°: at the rear centre a shove backwards ends in the wall behind. No run
  shoves it front to back.
- **The wheels' purse is planned by this plan, not by the firmware** ([F28's log, section 15](F28-LOG.md#15-turns-on-the-spot-and-full-circles-part-d-the-purse-is-planned-in-the-flights-plan)): a full circle
  costs 60 to 200 units of A + B and the wheels have 160 to 170; a half turn the other way first winds them about 100 to the far side. Simulated, two circles in
  three then come round, one in four without. A half turn takes 3 s in the middle and up to 10.

## The start prompt (bench mode, a new conversation)

> Flight 12, bench mode. At most 20 minutes of preparation, then the owner. Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/FLIGHT-12.md. Build the app
> (`.\scripts\build.ps1 -Test`). `python firmware/scripts/fill_and_build.py` gives 3.7.0 with the sum in the ledger; set the write tool to that sum and try it on the simulated chip.
> No quick suite (F28 ran it), no Space test, no video, no tape. Then he types "I approve the flight day for <date>" to you and in the app. Write, read back, wait for
> "confirmed", plug out. In the app: the open firmware's setting, supervised verification, the start by itself, the flight patterns and the fast data on; one click on "Fly the
> day". Tell him once: three runs of eight to eleven minutes, one start each, **always at the rear centre** (65 cm from either side wall, half a metre in front of the wall
> behind, facing the same way every time); run A is the best it can do and begins with the same two legs at 20 and at 10 kHz, **ask him afterwards which sounded better**; every circle begins 83 cm ahead
> with a half turn on the spot the other way, which is meant;
> **run B is the limit run: it is meant to fall**, each ladder gets harder until it broke off twice, twelve falls end the run, and after each fall he only stands it up at the
> start; run C rides at 80 % of what B held for sure (12° at most), round after round. In run B a figure may leave the landing: nothing fragile near the walls. Ask nothing between runs. **Space before he lifts a robot that
> balances** (lifted and swung, set 8 keeps its motors on for a second or more). To end the
> day early: "End the flight", which also disarms; in doubt the emergency stop first. Afterwards: the black boxes, the export, `flight_report.py`; then **the map** (`python firmware/scripts/lean_map.py <recording>` makes its tables): for every
> rung of run B whether it was whole, the largest lean front to back and sideways and the top speed in it, and what ended it (the stop's reason: 1 the lean, 3 a reaction
> wheel, 5 or 21 the drive wheel, 6 the drive at its limit); what each ladder held as the app said it; from run A the hard stops (seconds from the order to standing, the lean)
> and the long lean (seconds to 0.45 m/s forward, one lean or two); how often the old law took it back (note 25) and in which block; of the full circles how many came round within 10°, and A + B as each began and ended; the command's jumps from tick to tick in
> the black boxes, standing and at speed, at 20 and at 10 kHz; how often the command was above 6,000; jagged seconds; the yardstick at every start. Set the truth beside the
> plan's predictions before anything is fitted again. Then `python algorithm/fit.py` with the new recordings. The log `docs/firmware/history/FLIGHT-12-LOG.md`, the ledger,
> commit, push.
