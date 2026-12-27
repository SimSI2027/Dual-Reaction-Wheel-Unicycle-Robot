# The reaction wheels between 80 and 130: what the motors still do, at a full and at a low battery

*Session F16 (2026-12-27). Made by `scripts/wheels_high.py --write`; no robot. It continues [motors.md](motors.md).*

## Flown: the speed a push gained against the model's line

Every row of the flights' fast data (2026-12-23 to -27) in which a motor pushes its wheel faster, with 150 PWM or more above what holds the speed, in this row and the next: 1404 rows, the fastest at 92 units. 1.00: the wheel gained what the model's line says; less: the motor is weaker there.

| Speed, units | Battery | Rows (seconds) | Mean push asked, units/s2 | Gained, of what the model's line says | Wheel A | Wheel B |
|---|---|---|---|---|---|---|
| 20 to 40 | full, 24.4 V and more (24.6 V) | 320 (13) | 202 | **1.03** | 0.99 | 1.10 |
| 20 to 40 | between (24.2 V) | 213 (9) | 237 | **0.89** | 0.88 | 0.91 |
| 20 to 40 | low, under 23.8 V (23.5 V) | 8 (0) | 374 | **0.90** | nan | nan |
| 40 to 60 | full, 24.4 V and more (24.7 V) | 218 (9) | 194 | **0.97** | 0.91 | 1.04 |
| 40 to 60 | between (24.2 V) | 94 (4) | 189 | **0.93** | 0.87 | 0.98 |
| 40 to 60 | low, under 23.8 V | 3 | | too few | | |
| 60 to 80 | full, 24.4 V and more (24.7 V) | 101 (4) | 193 | **0.95** | 0.88 | 1.03 |
| 60 to 80 | between (24.2 V) | 26 (1) | 172 | **0.92** | nan | 0.92 |
| 60 to 80 | low, under 23.8 V | 6 | | too few | | |
| 80 to 100 | full, 24.4 V and more (24.8 V) | 21 (1) | 170 | **0.95** | nan | 1.01 |
| 80 to 100 | between | 0 | | too few | | |
| 80 to 100 | low, under 23.8 V | 0 | | too few | | |
| 100 to 130 | full, 24.4 V and more | 0 | | too few | | |
| 100 to 130 | between | 0 | | too few | | |
| 100 to 130 | low, under 23.8 V | 0 | | too few | | |

Over the battery, rows at 40 units and faster: the wheels gain **0.97** of the model's line at 24.6 V and **+4 % a volt** (so 0.90 at 22.7 V, where the campaign's low battery flies). The voltage is the firmware's own reading under load.

## What is left of the push, by the model's line

The line is fitted to speeds mostly below 60 and commands below 1,500 PWM; the fastest wheel on record ran at 113. Beyond that it is carried on, not measured.

| Speed, units | To hold it, PWM (A / B) | Push left at the full command, units/s2 (A / B) | Of the push at rest | The same with motors that give 0.85 up there |
|---|---|---|---|---|
| 0 | 167 / 147 | 3547 / 2856 | 100 % / 100 % | 3547 / 2856 |
| 60 | 452 / 425 | 3240 / 2619 | 91 % / 92 % | 3240 / 2619 |
| 80 | 547 / 517 | 3138 / 2540 | 88 % / 89 % | 2667 / 2159 |
| 100 | 642 / 610 | 3036 / 2460 | 86 % / 86 % | 2581 / 2091 |
| 110 | 690 / 656 | 2985 / 2421 | 84 % / 85 % | 2537 / 2058 |
| 120 | 737 / 703 | 2934 / 2381 | 83 % / 83 % | 2494 / 2024 |
| 130 | 785 / 749 | 2883 / 2341 | 81 % / 82 % | 2450 / 1990 |

## Recorded at 200 a second: tick by tick, by the wheel's speed

Every tick of the 200 Hz recordings (the first 33 runs, 2026-12-19 and -20) in which the model, with the driver's rise and the delay, says a motor pushes its wheel faster by 100 units/s2 or more: what the wheels gained over all those ticks, against the model.

| Speed, units | Ticks, A and B | Fastest | Gained, of what the model says: A | B | both |
|---|---|---|---|---|---|
| 20 to 40 | 3384 and 1408 | 39 | 0.86 | 0.83 | **0.85** |
| 40 to 60 | 237 and 205 | 59 | 0.78 | 0.83 | **0.80** |
| 60 to 80 | 70 and 64 | 79 | 0.68 | 0.80 | **0.73** |
| 80 to 100 | 35 and 22 | 98 | 0.43 | 0.58 | **0.50** |
| 100 to 130 | 21 and 0 | 111 | 0.51 | nan | **0.51** |

## The recordings at 200 a second

Half-second windows that begin at a speed, with the motor pushing: the factor on the commands with which the model tells them best.

| A window begins at, units | Windows, A and B | Commands times, A | B | Error left, units, A | B |
|---|---|---|---|---|---|
| 0 to 40 | 3614 and 3192 | 1.00 | 1.00 | 2.0 | 1.8 |
| 40 to 60 | 145 and 182 | 1.00 | 1.02 | 6.1 | 5.4 |
| 60 to 80 | 6 and 8 | 0.98 | 1.02 | 4.8 | 4.5 |
| 80 to 120 | 1 and 0 | nan | nan | nan | nan |

## What this says (F16)

- **Up to 80 units the model's line is right**: flown pushes gained 0.92 to 1.02 of it at every speed, and the 200 Hz windows that begin at 60 to 80 want the commands
  times 0.98 and 1.02.
- **The battery takes 8 % a volt** (flown, under load): at 22.7 V the wheels gain 0.84 of the line. The campaign's low battery flew with 0.92 until F16; it now flies
  with 0.84.
- **Between 80 and 113 there is next to nothing**: no flown row with a clear push, and 78 ticks at 200 a second (a held spin of the stock program and three hard starts).
  Tick by tick the wheels gained half of what the model says there, where the same measure reads 0.85 at 20 to 40 and 0.73 at 60 to 80. The tick-by-tick measure reads
  low everywhere (the reading is whole units, and the ticks are chosen by the model's own push), so the figure that counts is the fall with the speed: **about 0.6 of the
  line at 80 to 113, on 78 ticks**. That is thin, and it is on the wrong side.
- **Above 113 nothing was ever recorded.** The line says 81 % of the push at rest is left at 130; nobody knows.
- **So the law is planned with a reserve, and judged twice more**: `campaign14.py` has a class with reaction wheel motors that push 15 % less from 100 on, fading in
  from 80 (`MODEL_FLY_FADE=80,0.85`), which the owner ordered, and one with 40 % less, which is what the 78 ticks say.

## Flight 5 (2026-12-27): the wheels flew up there

The section above was written before the flight; the first table now has flight 5's rows.

- **Between 80 and 100 the motors do what the line says**: 21 rows with a clear push, all at 24.8 V, gained 0.95 of it (18 of them at 80 to 90, 0.93). Neither the 15 % less that the owner ordered as a reserve nor the 40 % less of the 78 ticks shows. One second in all: thin, but on the good side.
- **How long**: a reaction wheel ran above 80 for 25 s of the first run's 81 and for 1 to 3 s of the runs 3 to 5; above 90 for 14 s, above 100 for 1.0 s, the fastest 102. No wheel-speed stop. A held speed needs little push, so those seconds hold few rows that can be measured.
- **Still unknown**: a push above 100, and anything above 80 at a low battery (all rows are above 24.4 V).
