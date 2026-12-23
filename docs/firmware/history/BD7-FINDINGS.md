# Bench day 7: findings for the next tuning session

2026-12-21, evening, open firmware 2.0.3 on the robot, the owner alone at it. Log: [BD7-LOG](BD7-LOG.md). Data: data pack `incoming/2026-12-21-d` (run 1, no USB cable, over Bluetooth) and `-e` (runs 2 and 3, with it, 200 Hz);
for comparison 1.0.0: `2026-12-20-a` to `-c`, 2.0.2: `2026-12-21-a` to `-c`. Every step beside 40 simulated robots: [`results/pattern-bd7.md`](../../research/data-pack/results/pattern-bd7.md).

## What 2.0.3 did

- **It balanced, drove and turned.** Three of three patterns to their end (126, 179 and 167 s), one hand release each, no fall and no stop by a rule while the motors ran.
- **All 17 turns that were sent arrived**: with the cable (where the heading is recorded) 86 to 94° each; none ran out of time. 2.0.2 gave up three of its turns after 46 s.
- **One turn was not sent**: run 2's first left turn. Both reaction wheels stood just under 40 and one touched it, and the app turns only below 40. The app still counted that pattern as whole.
- Longest control step 1.52 ms of 2.0, no late sensor reading, battery 25.0 to 24.6 V at rest.

## 1.0.0, 2.0.2 and 2.0.3, standing

`compare_firmware.py ... --pattern 10 60`, all read at five readings a second. Middle of three runs (smallest to largest). 1.0.0: 30 s; the others: the last 60 s of the pattern, the wheel peak with its first 10 s.

| | 1.0.0 | 2.0.2 | **2.0.3** | 2.0.3 against 1.0.0 | 2.0.3 against 2.0.2 | 2.0.3 without the cable (one run) | that against 1.0.0 |
|---|---|---|---|---|---|---|---|
| Wheel peak | 29 (28 to 30) | 36 (31 to 46) | **32** (17 to 45) | +10 % | -11 % | **17** | **-41 %** |
| Rocking sideways, RMS | 0.15° (0.15 to 0.17) | 0.19° (0.12 to 0.21) | **0.14°** (0.05 to 0.16) | -9 % | -29 % | **0.05°** | **-66 %** |
| Rocking front to back, RMS | 0.27° (0.27 to 0.29) | 0.37° (0.36 to 0.65) | **0.18°** (0.18 to 0.33) | **-36 %** | **-52 %** (every run apart) | **0.18°** | **-36 %** |
| Starts that worked | 3 of 3 | 3 of 3 patterns | 3 of 3 | | | 1 of 1 | |

- **By the plan's rule 2.0.3 does not beat 1.0.0 yet**: two of three measures are better in the middle run, the wheel peak is not (32 against 29).
- **Like for like it does, in one run**: 1.0.0 was recorded without a cable, and so was run 1. There 2.0.3 is better by 36 to 66 % in all three. One run is not three.
- Over the last 30 s alone, sideways and front to back are 46 % better than 1.0.0 with every run apart; the wheel peak is the same +10 % (it comes from the cable runs).

## With and without the cable (Q56)

| | Run 1, **no cable** | Run 2, cable | Run 3, cable |
|---|---|---|---|
| Left turns, over after | **5.2, 7.8, 6.3, 6.2, 7.3 s** | (not sent), 20.3, 15.6, 31.8, 19.4 s | 17.7, 22.9, 18.2, 9.1, 8.2 s |
| Right turn, over after | 7.5 s | 5.2 s | 5.1 s |
| Both wheels together (A+B), from 2 to 10 s / 10 to 22 s | **-2 / -6** | -30 / -62 | -17 / -4 |
| A+B in the last minute, each 10 s | **-2 to 0** | -2 to 1 | 7, 17, 15, 7, 36, 27 |
| Wheel peak, last 50 s | **7** | 13 | 46 |
| Rocking sideways, last 60 s | **0.06°** | 0.14° | 0.18° |
| Rocking front to back, last 60 s | 0.17° | 0.18° | 0.33° |
| Heading in the last 60 s | kept (the owner's eyes) | +2° | +6° |

**The cable is most of the twist.** Both wheels running up together is what it costs to hold the heading against something that turns the robot. Without the cable that was near zero in every stretch of standing; with it, it reached -62 before any turn was made.

- With the cable, left turns took three times as long (middle 18 s against 6) and the right turn was a third quicker: something pulled to the right. Without it, left and right took the same.
- **It is no property of the robot, because it changes sign.** On bench day 6 the right turns were the slow ones (27 to 46 s). In run 3 the left turns got quicker, 18 to 8 s, as the robot wound the cable up, and at the end the wheels stood on the other side (+17).
- **What this does not show**: how large the twist without a cable is. It is one run, over Bluetooth, which carries no heading (the plan thought it did), so the swing in run 1's drives was not measured; the owner saw it keep its direction in the last minute.

## Real against simulated 2.0.3

| | Real: no cable / with cable | Simulated, middle (5 to 95 %) | |
|---|---|---|---|
| Stand 10 s: wheel peak; front to back | 17 / 32, 22; 0.27 / 0.20, 0.19° | 17 (10 to 30); 0.20° (0.14 to 0.36) | as computed, run 2 just outside |
| Forward 1 s: heading went, net | – / +1, +1° | 0° (-3 to 7) | **as computed** (2.0.2: -28, -35, +1) |
| Forward 1 s: range the heading swung through in 5.5 s | – / 18, 4° | 5° (95 %: 11) | run 2, with its wheels at -40, swung more (2.0.2: 36 and 14 in its 200 Hz runs) |
| Left turns | 6 to 8 s / 9 to 32 s | 8 to 9 s (6 to 18) | **no cable: as computed**; cable: too slow |
| Right turn | 8 / 7, 6 s | 10 s (8 to 19) | a little quicker |
| Rocking sideways in the turns | 0.13 to 0.17 / 0.13 to 0.46° | 0.10 to 0.11° (0.07 to 0.18) | more than computed, mostly with the cable |
| Stand 60 s: wheel peak | 11 / 13, 46 | 20 (15 to 48) | calmer in two of three |
| Stand 60 s: sideways; front to back | 0.06 / 0.14, 0.18; 0.17 / 0.18, 0.33° | 0.09° (0.06 to 0.19); 0.17° (0.13 to 0.33) | **as computed** |

(The table in `results/` gives a real turn up to 1.5 s more than the app does: it runs until the next step begins.)

Not explained: a jolt in run 3 at 87.9 s, at the end of a turn: front to back went to -4.4° and back within half a second. It recovered by itself.

**The model now holds after the first drive too**, which it did not on bench day 6. Its steady twist was fitted to runs with a cable, though, so it is too hard on a robot without one.

## Next, in this order

1. **Run without the USB cable from now on**, and send what the cable was for over Bluetooth: heading and turn rate in the open firmware's status, recorded by the app. Until then a run without a cable cannot be judged on its heading.
2. **Fit the model's twist again, cable and robot apart**: runs `-e` and bench day 6 with a twist that belongs to the cable (it depends on the winding and changes sign), run `-d` without. By Q59's rule: all held-out runs, one combined score, a "same" band.
   In the same tune Q58, drives of 2 s.
3. **Two more patterns without the cable**, whenever the robot runs next: three runs against three decide whether 2.0.3 beats 1.0.0 on the wheel peak too.

Smaller, for the app: a balance point that does not expire after 12 hours (CoS decision); a pattern in which a turn was left out must not count as whole, or the sequencer waits until the wheels are calm.
