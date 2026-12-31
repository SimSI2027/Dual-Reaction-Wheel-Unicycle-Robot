# F24: the robot always answers

Clean-room mode, 2026-12-29; no robot, nothing flashed; one agent. The owner's order: "The robot must never ignore a command because it is busy balancing ... A limit stays only if it is a proven physical maximum."
**Everything below is SIMULATED**, with the firmware's own C code. Four worlds: the fitted model (*new*), with play (*play*, the one to believe), with a quick drive (*quick*), the model before F23 (*old*, the pessimist's). Robots have every number up to 20 % off.

**Result: 3.3.0** has the hold's set 4: the algorithm of 3.2.0 with other rules around it ([CT-50](../../firmware-spec/03-control.md), [PR-29](../../firmware-spec/02-protocol.md)). Sets 0 to 3 fly as in 3.2.0, tick for tick (64 of 64 flights the same).

## Before and after (100 robots, 10 random orders each: `python algorithm/live/response.py 100 --all --sets 2,4`)

| | play: 3.2.0 → 3.3.0 | new | quick | old | The owner's bound |
|---|---|---|---|---|---|
| Orders done right, of 100 | 60 → **96** | 59 → 95 | 58 → 93 | 51 → 71 | – |
| The motors act within 0.1 s | 81 → **98 %** | 80 → 98 | 80 → 98 | 79 → 96 | always: **not met** |
| Forward and back, 0.08 m/s within 0.6 s | 42 → **84 %** | 42 → 83 | 34 → 72 | 31 → 45 | 9 in 10: **not met** |
| ... within 1.0 s | 52 → **96 %** | 52 → 97 | 51 → 90 | 50 → 87 | all: **not met** |
| ... when it does not roll the other way: 0.6 s, 1.0 s | 50, 62 → **95, 100 %** | 93, 99 | 83, 99 | 49, 92 | met on play and new |
| Rolling the other way: middle, 9 in 10, worst | 2.42 s, never → 0.77, 1.30, 2.06 s | 0.72, 1.04, 2.12 | 0.97, 2.04, – | 1.10, 1.66, – | physics, below |
| A reaction wheel at 40 or more: middle | 4.30 → **0.34 s** | 3.27 → 0.34 | 4.38 → 0.35 | 2.14 → 0.65 | whatever the wheels: met |
| Turns, 3°: middle, 9 in 10 | 0.17, 5.33 → 0.17, **1.30 s** | 0.17, 1.52 | 0.17, 1.35 | 0.17, 2.58 | no slower: met |
| Fell, of 100 robots | 1 → **0** | 1 → 0 | 0 → 0 | 14 → 4 | no more: met |

- **Forward held** (12 s, sprint): 3.2.0 0.48 m/s, then 0.11 for good. **The reason is the leash**: from 0.7 m from home it slowed, at 1.0 m it walked; behind it "wheels spent" ended the drive. 3.3.0: 0.42 at 2.5 s, 0.46 at 6 s, 0.41 at 11.5 s; it sinks only as A + B
  fills up (rolling winds it by 8 units a second), which is the real limit. On the old model it creeps with either (0.12 → 0.14).
- **Shoves** (falls of 100, sideways, 80 and 100 °/s): old law 0 and 18, set 2 8 and 47, set 4 **4 and 20**. The guard took the algorithm away at every sideways shove from 30 °/s on; now at 2 in 100.
- **Standing**: as smooth as set 2 (3.1 for 3.2 °/s; on the old model 3.4 for 7.0).
- **Flight 9's day** (48 robots, eight runs' steps, two groups on the old model): play 1 fall in 288 runs, new 2, quick 1; old 53 of 576 (set 2 in the same runs 50, old law about the same). **Flight 9's runs as planned for 3.2.0**: no fall of 160 on play, new, quick; old 4 for 4.
- **Every fault** (`fault_campaign.py`, 1,200 robots, set 4 after switch-on): every stop came. Grabbed: motors off after 1.7 s in the middle, 3.8 s at most (set 2: 1.6 and 4.5; old law 1.1 and 2.5).

## What got worse, or is not met

1. **It drives rougher**: the body tips at 11.8 °/s while it drives (set 2: 5.0), leans 6° front to back at every hard start (4°). Circles come out wider (32 cm for 27).
2. **Not always 0.1 s.** 2 orders in 100 act later: the wind-up of a long turn begins gently, a turn asked for while it rolls back, the first orders while the start still feels hands.
3. **Turning round takes 0.8 s in the middle, up to 2.1 s (once in 1,000 orders on quick: not at all).** From 0.4 m/s, 0.6 s needs 6.7° of lean on the mean, over 8° with the time to lean over and up: the app's stop at 8° forbids it. About 1.0 s is the best within it.
4. **Top speed a little lower at first** (0.42 for 0.48 m/s after 2.5 s): 14 counts a tick are kept for a catch.
5. **On the old model** set 4 is no better than set 2 in flight 9's day: 53 falls for 50 in 576 runs (chance is ±7), and drives end 25 cm off. "No more falls on every model" is met in the random orders, and here only within chance. **A choice left open**: if the old law kept the robot from its first swing on, not from the third (`ANS_TRIPS` 1), the falls there would be 33, and the score on the three models that fit the flights 7 to 9 points lower. Three it is.
6. **Single arcs of the slalom and the eight end 6 to 13° off**; the day's score there is 70 and 79.
7. **A real wall**: 16 falls in 48 at the wall as it was flown (set 2: 15; old law 26), on the old model. A wall that stops the wheel dead throws every law down.

## Every rule on trial (set 2, 100 robots, `python algorithm/live/rules.py`)

Right of 100 / fell, with the rule taken out. As it is: play 57 / 1, old 50 / 13. Chance: ±3 and ±4.

| Rule | It protects against | Evidence | Without it: play; old | Verdict |
|---|---|---|---|---|
| A drive faces its course first (DRIVE_FACES, DRIVE_WAITS 2.5 s) | a crooked drive | a guess | 57 / 1; 49 / 13 | **removed**: it steers as it rolls |
| Wheels ready first (READY_OVER, READY_DEEP, READY_TICKS, READY_TICKS_MOST 3 s) | spent wheels in the drive | simulated (F17) | 61 / 0; 56 / 12 | **removed** |
| READY_TO, READY_PACE 35 units/s | the tyre slipping | simulated | 66 units/s: 57 / 1; 51 / 11 | **replaced**: standing, beyond 60, at 45 |
| Let down before a drive by distance (GO_FROM, GO_READY, GO_LETS) | the same | simulated | 59 / 1; 47 / 18 | **removed** |
| It faces its way first (GO_FACES) | a crooked end | a guess | 56 / 1; 49 / 13 | **removed** |
| A turn waits for a rolling wheel (WIND_WAITS) | a sticking wheel | flown (flight 8), for arcs | 57 / 1; 50 / 11 | **removed** |
| A turn waits for A − B (OPPOSED_WAITS) | a wheel at its stop | simulated | no difference | **removed** |
| The way home waits (HOME_WAITS, HOME_RESTS) | spent wheels | simulated | with all waits | **removed** |
| Spent wheels end a drive (SPENT_*) | SF-3 | flown | 57 / 2; 50 / 13, three stopped | **kept**, and top speed sinks with A + B first |
| The leash (LEASH_FROM, LEASH_TO) | running away from home | a guess | 57 / 1; 49 / 14 | **removed** for ordered drives |
| A plan slows when the motor works hard (WORKS_FROM) | a kerb, a weak battery | flown | 57 / 1; 49 / 15 | kept: it goes by the motor's effort |
| A wheel behind its plan is a wall (BUMP_*) | pushing at a wall | flown (flight 2) | 57 / 1; 54 / **4** | **replaced**: the wheel must stand |
| A plan waits for its wheel (PLAN_AHEAD) | a plan that runs away | simulated | 56 / 2; 39 / **47** | **proven**, kept |
| Guard: lean 6° (ALG_LEAN_MOST) | a lean it cannot catch | a guess | 57 / 1; 50 / 12 | **removed**: caught from 9 to 19° |
| Guard: shaking 12 °/s (ALG_SHAKE_MOST) | the algorithm on the wrong robot | simulated | 56 / 0; 39 / **26** | proven there; **replaced** by swinging to and fro |
| Guard: swaying 7 °/s (ALG_SWAY_MOST) | the same | simulated | 57 / 1; 50 / 13 | **replaced** by the same |
| Three trips (ALG_TRIPS) | the same | simulated | 56 / 0; 46 / 16 | kept |
| All waits together | | | 68 / 2; 55 / 18 | the waits cost most of the silence |
| The whole guard | | | 56 / 0; 13 / **68** | a guard is needed |

## The real edge of falling (`python algorithm/live/edge.py`: full power, no law can do better)

| Sideways: units of A − B still free | 200 | 150 | 100 | 50 |
|---|---|---|---|---|
| The fitted robot, lean it can be caught from | 10.6° | 8.2° | 6.1° | 3.3° |
| The weakest of 12, play | 8.8° | 6.9° | 4.9° | 2.8° |
| **Front to back: rolling at** | **standing** | **0.20 m/s** | **0.33 m/s** | **0.51 m/s** |
| The fitted robot | 25.2° | 18.8° | 14.2° | 7.9° |
| The weakest of 12, play | 15.9° | 10.9° | 7.4° | 2.9° |

- **The order's estimates were high**: sideways 20° and 9° for 220 and 100 units become 10.6° and 6.1° (the motor's strength counts, not only its speed); front to back 0.74° a count holds by hand, the lag takes a third of it.
- **How the margins were chosen**: from the weakest robot of the map. 14 counts a tick stay free (they catch 3° on the weakest, 7.9° on the fitted); 24 while the old law has the robot; top speed sinks from |A + B| = 110 on; an arc ends while 15 units of A − B are left for
  each degree of lean (6 of 160 fell without, none with). Each was then looked at on all four worlds.
- **For the owner to decide: the 15° stop is stricter than physics front to back while it stands or rolls slowly**: the fitted robot is caught from 25° standing (weakest 16), 19° at 0.2 m/s. **Sideways it is not too strict**: nothing is caught beyond 11°. At 0.5 m/s it is too wide, not too strict. Not changed. The wheel-speed stops: no evidence against them.

## Also in this version

- **The black box** (the owner's addition): three gyro rates and both asked accelerations every tick, 24 bytes a record; its slots go first to fast drives, arcs, hard stops and pushes. The price: 1.15 s a moment for 1.5, and 1.6 s of the run's end for 3.0.
- **The score**: "orders done right out of 100", by the app after each run and by the simulation, with the same rules.
- **The longest tick is 2.47 ms.** Measured set by set for the first time: 3.2.0's sets had up to 2.56, over the limit of 2.5, as its budget knew only the set after switch-on ([BUDGET](../BUDGET.md)).
- **Small pushes in a drive**: the lab's frame `67 00 02` while it drives is one push. Flight 9's day is new ([FLIGHT-9](FLIGHT-9.md)); the weight and the tuning are out of it.

## Not done as ordered

- **robot-live-bench.zip was not in the Downloads folder.** The bench in `algorithm/live` is written anew from the repository's own harness, to the order's description; its baseline came out alike (3.2.0: 57 of 100 orders slower than 0.3 s; the order said 41 of 100 of other orders).
- "Lean into the start" and "leans unwind A − B" are used as far as the plan's own lean gives them; there is no separate planner that turns the energy of a catch into a move.
