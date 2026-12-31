# Sines and cosines: what they would change, what they cost, what was adopted

Session S9, for the **Dual-Reaction-Wheel Unicycle Robot**. Everything here is simulation and replay of recordings; nothing ran on a robot.

**Verdict.** Near upright the small-angle shortcuts cost nothing measurable: gravity with the exact sine, a turn of the attitude to fourth order, and knowing the reaction wheels' gyroscopic
pushes beforehand leave the number of falls among 10,000 robots where it was. **One thing was worth changing: the heading.** It added up the turn about the vertical instead of the change
of the direction the body faces. Corrected, more robots end a turn where they were asked to, at no cost in time. Cost was never the obstacle: a sine takes 5 µs.

## Where the angles were taken as small

| Where | Shortcut | Error | Now |
|---|---|---|---|
| Plant model (`dyn.py`) | gravity linear in the lean; leaning, pitching and turning do not touch each other | 1.1 % at 15°; the couplings were missing altogether | replaced in **every** simulation by the full motion of one rigid body with two spinning wheels ([body.py](../../research/data-pack/model/body.py)) |
| Attitude, direction "up" | none in the angles: "up" is a vector, its sideways part *is* sin(roll). One tick's turn is taken to second order | below 1e-5° a tick at 100 °/s | left |
| Attitude, **heading** | the turn about the vertical, missing the part of the pitching that a sideways lean turns into it: p′ · sin(roll) | 0.12° for every round of a 1.5° circle of swaying; adds up | **corrected** |
| Attitude, rates of the angles | 1/cos(roll) and its square as a series | 0.1 % at 10° | left |
| Attitude, the drive wheel's push | along the body, cos(roll) = 1 | 1.5 % of the push at 10° | left |
| Attitude, turning while rolling | the push to the outside is not taken out; above 5 °/s the sideways pull is weakened instead | small while it turns on the spot | left |
| Control, both balance loops | gains linear in the lean | 1.1 % at 15°, where SF-1 stops the run | left: the gains are tuned on the full model |
| Control, balance points | gravity linear in the lean, in both estimates | below 0.1 % at 3° | left |
| Control, turns | do not look at the lean | – | left |
| Safety rule SF-21 | gravity linear in the lean | 1.1 % at 15°, its threshold is 20 % | left: a safety rule, with room to spare |
| `design_control.py` | a linear design, on purpose | – | left; the Monte Carlo judges it |

The recordings show two of the couplings ([coupling.md](../../research/data-pack/results/coupling.md)): pitching with both reaction wheels spinning the same way pushes the body sideways, and turning
while rolling pushes it to the outside.

## What the variants change

Robots 10000 to 19999, none of which anything was tuned with; the same robots for every variant; the body's full motion. *Normal*: a push each way, a drive, a 90° turn. *Mixed*: pushed both ways at
once, driven round a curve, pushed again in the middle of a turn. *Hard*: pushes twice as hard (leans of 7 to 12°), which is the recovery from a large lean.

**Stopped or fell, of 10,000:**

| | normal, belt | normal, older drive | mixed, belt | mixed, older drive | hard, belt | hard, older drive |
|---|---|---|---|---|---|---|
| before S9's change | 6 | 38 | 7 | 14 | 137 | 55 |
| gravity with the exact sine, in law and estimates | 6 | 36 | 7 | 9 | 171 | 64 |
| attitude turned to fourth order, push exactly along the heading | 6 | 30 | 6 | 14 | 129 | 46 |
| **the heading's own rate** | 6 | 44 | 6 | 11 | 159 | 65 |
| gyroscopic pushes known beforehand | 6 | 37 | 6 | 16 | 153 | 52 |
| the same, half the size (as recorded) | 6 | 30 | 6 | 17 | 146 | 53 |
| the push to the outside in curves known beforehand | 6 | 35 | 6 | 16 | 155 | 59 |
| all of them | 6 | 29 | 6 | 15 | 171 | 49 |

**Ended within 5° of the 90° turn asked for, of 10,000** (in brackets: 95 % of all turns are off by less than):

| | normal, belt | normal, older drive | mixed, belt | mixed, older drive | hard, belt | hard, older drive |
|---|---|---|---|---|---|---|
| before S9's change | 9633 (1.8°) | 9463 (4.3°) | 9617 (2.0°) | 9469 (4.8°) | 9511 (1.8°) | 9431 (4.7°) |
| gravity with the exact sine, in law and estimates | 9629 (1.7°) | 9460 (4.5°) | 9620 (2.0°) | 9467 (4.8°) | 9476 (1.7°) | 9432 (4.5°) |
| attitude turned to fourth order, push exactly along the heading | 9630 (1.9°) | 9470 (4.4°) | 9617 (2.0°) | 9466 (4.9°) | 9514 (1.8°) | 9444 (4.5°) |
| **the heading's own rate** | 9706 (1.5°) | 9678 (1.4°) | 9693 (1.5°) | 9702 (1.5°) | 9557 (1.4°) | 9661 (1.5°) |
| gyroscopic pushes known beforehand | 9630 (1.7°) | 9464 (4.5°) | 9627 (1.9°) | 9476 (4.7°) | 9486 (1.7°) | 9447 (4.5°) |
| the same, half the size (as recorded) | 9636 (1.8°) | 9470 (4.5°) | 9621 (1.9°) | 9479 (4.5°) | 9498 (1.7°) | 9442 (4.4°) |
| the push to the outside in curves known beforehand | 9632 (1.9°) | 9461 (4.4°) | 9616 (2.1°) | 9459 (5.0°) | 9486 (1.8°) | 9440 (4.3°) |
| all of them | 9720 (1.4°) | 9679 (1.5°) | 9694 (1.5°) | 9702 (1.5°) | 9554 (1.4°) | 9659 (1.5°) |

About 30 robots of each set were refused the start, for a sensor too noisy to settle; they count in neither table.

Falls are rare and a matter of chance: of 40 falls, some 6 more or fewer mean nothing, of 140 some 15. `scripts/trig_study.py` repeats all of it.

**The heading**, measured again after the [weak-motor correction](../CONTROL.md#weak-motors), on 2000 robots that no other run had used (30000 to 31999):

| | Within 5° of the turn asked for | 95 % of the turns are off by less than |
|---|---|---|
| belt, before | 1893 | 4.4° |
| belt, **now** | **1913** | **2.3°** |
| older drive model, before | 1860 | 9.1° |
| older drive model, **now** | **1907** | **2.4°** |

On the nominal plant, whose balance point is known, M9 sees no difference. Test: `test_circling` in `test_attitude.c`, a minute of swaying in a circle without turning; failed before.

## What a sine costs

On the emulated chip, instructions × 2 cycles at 72 MHz (`scripts/trig_cost.py`). The chip has no floating-point unit.

| | Range | Instructions | Time | Largest error |
|---|---|---|---|---|
| polynomial, one term | ±30° | 194 | 5.4 µs | 1.8e-4 |
| polynomial, two terms | ±45° | 339 | 9.4 µs | 1.2e-5 |
| polynomial, any angle | ±180° | 703 | 19.5 µs | 8.5e-6 |
| table of 65, float | ±90° | 352 | 9.8 µs | 8.1e-5 |
| table of 65, whole numbers | ±90° | 85 | 2.4 µs | 8.1e-5 |
| sine and cosine together | ±45° | 645 | 17.9 µs | 1.2e-5 |
| the firmware's own atan2 / asin | all | 1060 / 1309 | 29 / 36 µs | – |

If a sine is ever needed: the polynomial with one term, 5.4 µs, is exact enough for everything up to SF-1's 15°. A table in floating point gains nothing over it.

## The time of a step

| | Instructions | Estimate |
|---|---|---|
| before S9, worst step | 63,010 | 1.75 ms |
| sensor bus resolved by the compiler, own floating-point helpers | 47,132 | 1.31 ms |
| **now**, with the weak-motor correction and a bus clock that cannot become too short | 49,985 | **1.39 ms** |

The limit is 2.0 ms. [BUDGET.md](../BUDGET.md) has the parts.
