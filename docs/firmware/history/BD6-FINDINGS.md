# Bench day 6: findings for the next tuning session

2026-12-21, open firmware 2.0.2 on the robot, the owner alone at it. Log: [BD6-LOG](BD6-LOG.md). Data: data pack `incoming/2026-12-21-a` to `-c`; 1.0.0 for comparison: `2026-12-20-a` to `-c`.
Every step beside 40 simulated robots: [`results/pattern-bd6.md`](../../research/data-pack/results/pattern-bd6.md), made by `scripts/pattern_steps.py`.

## What 2.0.2 did

- **It balanced, drove and turned**: three of three patterns to their end (295, 212 and 199 s), one hand release each, no fall and no rule stop. 2.0.0 had 7 good starts of 17 and no turn.
- **The link-loss stop works** (CD-19): 3.0 s after the last frame the firmware switched its motors off, reason 7.
- Longest control step 1.48 ms of 2.0; battery 24.9 to 24.4 V in all three runs.

## 1.0.0 against 2.0.2, standing

`compare_firmware.py ... --new "open 2.0.2" --pattern 10 60`, read at five readings a second, the way 1.0.0 was recorded. Middle of three runs (smallest to largest).

| | 1.0.0 (30 s) | 2.0.2 (last 60 s of the pattern) | Difference | Every run apart? |
|---|---|---|---|---|
| Wheel peak | 29 (28 to 30) | 36 (31 to 46) | +24 % | yes |
| Rocking sideways, RMS | 0.15° (0.15 to 0.17) | 0.19° (0.12 to 0.21) | +28 % | no |
| Rocking front to back, RMS | 0.27° (0.27 to 0.29) | 0.37° (0.36 to 0.65) | +34 % | yes |
| Starts that worked | 3 of 3 | 3 of 3 | 0 points | – |

**1.0.0 still stands calmer.** 2.0.2 is better than 2.0.0 was (wheel peak 38, 0.27° and 0.56° by the same tool).
Not like for like: 1.0.0 stood 30 s without a cable right after its start; 2.0.2 stood 60 s after eight moves, with a USB cable that its turns had wound up.
Three runs a side are few, and 1.0.0 cannot be compared in drives and turns: it was never recorded doing the pattern.

## Real against simulated 2.0.2

| Step | Real (runs 1, 2, 3) | Simulated, middle (5 to 95 %) | |
|---|---|---|---|
| Stand 10 s: wheel peak; rocking front to back | 22, 12, 21; 0.23, 0.31, 0.21° | 18 (11 to 28); 0.22° (0.17 to 0.35) | **as computed** |
| Forward 1 s: heading went | -28, -35, +1° | 0° (-1 to 1) | not in the model |
| Back 1 s: heading went | +16, +10, +22° | 0° (-2 to 2) | not in the model |
| Quarter turns left (13 whole at 200 Hz): over after | 6 to 46 s, middle 25 | 17 s (12 to 24) | too varied |
| Quarter turn right: over after | 46, 27, 46 s | 16 s (9 to 22) | **much slower** |
| In the turns: rocking front to back | 0.26 to 1.05° | 0.18 to 0.19° | up to five times |
| Stand 60 s: wheel peak; rocking front to back | 32, –, 46; 0.36, –, 0.68° | 22 (12 to 27); 0.19° (0.14 to 0.33) | worse |
| Stand 60 s: heading went | +7, –, +49° | 0° (-2 to 2) | not in the model |

The time of a real turn runs until the firmware called it over, of a simulated one until it was first within 2°; the real one is a little longer by that alone.
46 s is the firmware's limit for a turn: three turns were given up there, at 9°, 23° and 3° from the target.

**The first 10 s are the model's; what follows the first drive is not.** The balance itself is understood. What is missing begins once the robot has moved.

## What the recordings say

1. **The floor does not hold the heading as the model says.** Between two bursts the firmware lets the wheels down and trusts the tyre to hold. On the robot the body slid back:
   run 1's first left turn stood 25° short at 15 s and 59° short at 30 s, its right turn 46° short at 15 s and 51° at 20 s. Once it went the other way: run 3's third turn was 72° past its target at 10 s.
2. **Driving turns it.** The heading swung 25 to 35° to the right in the first two seconds of the forward drive in runs 1 and 2, with the wheels' sum near zero in run 2: something outside the reaction wheels turned the body. Run 3 did not show it. Back turned it left all three times.
3. **It rocks front to back at about 1.6 Hz** (2.0.0: 1.45 Hz), the drive wheel at rest a quarter to a third of the time: stick, slip and slack belt. In the first 10 s it is as small as computed; after moves it is two to four times that.
4. **The three may be one thing** (a guess, not shown): a tyre that rolls to and fro all the time grips less against turning. That would explain sliding in turns, the creep while standing and the swing when a drive begins.
5. **Or the cable.** Each run wound it up by a full circle, it pulled its own plug out in run 2, and the owner thinks it drags. The best 10 s are those before any turn. Nothing here separates cable from tyre.

## For the next tuning session, in this order

1. **Separate cable from robot, without a new kind of test**: the next time the robot runs anyway, one pattern without the USB cable (the app's own recording is enough: heading, turn times, rocking). If the heading trouble is gone, items 2 and 3 are not needed.
2. **Give the model a tyre that grips less while it rolls**, fitted to these three runs: turning friction against rolling speed, and the turning push of a drive. The test of the model is this day's table: it must reproduce the slide-back, not only the first 10 s.
3. **Turns that do not trust the floor**: let the wheels down only as fast as the heading stays, notice a slide and hold at once, and start a slow let-down before the last burst. Right turns first.
4. **Front to back after a move**: find what keeps the 1.6 Hz rocking up after a drive when the same law is calm before it (the balance point learned during a drive, the belt's side, the wheel's sum). 1.0.0's 0.27° is the mark to beat.
5. **A drive that holds its heading**: let the reaction wheels answer the turning push while the drive wheel moves, not after it.

Also seen: after its USB plug was pulled and put back, the robot stayed silent on both links until it was switched off with USB out. Most likely the port's reset line left the chip in its ROM loader; not proven.
Until it is, a pulled plug stays out until the run is over and the switch is off.
