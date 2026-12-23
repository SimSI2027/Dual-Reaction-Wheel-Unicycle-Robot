# The tyre: how it resists rolling and holds the heading

*Written by `scripts/tyre.py`; do not edit.*

27 standing runs at 200 a second, 12.5 s or longer.

## Rolling

The unexplained push on the body front to back, 0.35 to 3.5 Hz, deg/s RMS, with one set of numbers per group. Resistance = `most` deg/s2, built up over `reach` counts after every reversal.

| Runs | without | with | c | most, deg/s2 | reach, counts | error at every reach (4, 8, 12, 16, 20, 25, 30, 36, 45, 60, 90) |
|---|---|---|---|---|---|---|
| stock, 13 December | 3.28 | 3.14 | -4.49 | 10 | 8 | 3.14 3.14 3.14 3.15 3.15 3.16 3.17 3.18 3.19 3.20 3.21 |
| 1.0.0, 14 to 19 December | 2.05 | 1.82 | -4.69 | 14 | 4 | 1.82 1.83 1.84 1.85 1.86 1.87 1.88 1.89 1.90 1.91 1.93 |
| 2.0.0, 20 December | 1.94 | 1.46 | -5.06 | 37 | 25 | 1.70 1.63 1.56 1.51 1.48 1.46 1.46 1.48 1.52 1.60 1.70 |

Each run with its own numbers, judged on its other half:

| Run | without | with | reach |
|---|---|---|---|
| 2026-12-14-s4-03 | 1.16 | 0.84 | 90 |
| 2026-12-14-s4-04 | 3.71 | 3.58 | 4 |
| 2026-12-14-s4-09 | 1.47 | 1.04 | 90 |
| 2026-12-14-s4-10 | 1.71 | 1.52 | 4 |
| 2026-12-14-s4-11 | 1.72 | 1.26 | 12 |
| 2026-12-14-s4-12 | 3.38 | 2.75 | 90 |
| 2026-12-14-s5-00 | 0.66 | 0.60 | 4 |
| 2026-12-14-s5-01 | 1.09 | 0.95 | 90 |
| 2026-12-16-a-01 | 1.37 | 1.18 | 90 |
| 2026-12-16-a-02 | 2.19 | 1.66 | 90 |
| 2026-12-19-a-03 | 1.25 | 0.98 | 90 |
| 2026-12-20-d-03 | 1.79 | 1.24 | 45 |
| 2026-12-20-g-01 | 1.90 | 1.50 | 30 |
| 2026-12-20-h-01 | 1.67 | 1.26 | 25 |

## Heading

Errors: turn rate over 1.5 s, deg/s, and the heading after it, deg (RMS). "Before": the model with Coulomb and viscous friction.

| Runs, fitted on | kz | most, deg/s2 | reach, deg | counts | viscous | kyv | error | before |
|---|---|---|---|---|---|---|---|---|
| 2.0.0 alone | 2.71 | 400 | 2.36 | 59 | 0.50 | 5.4 | 3.27, 1.15 | 8.44, 3.15 |
| all runs | 2.73 | 202 | 1.39 | 176 | 2.67 | -2.2 | 3.92, 1.74 | 5.20, 2.22 |

The fit over all runs, group by group: stock, 13 December 3.98, 2.31 (before 3.90, 2.23); 1.0.0, 14 to 19 December 3.23, 1.16 (before 2.71, 1.12); 2.0.0, 20 December 4.62, 1.41 (before 8.44, 3.15).

The steady twisting push in it, deg/s2: stock, 13 December +9, +34, +9, +7, +10, +15, +13, +14, +18, +15, +10, +5, -3; 1.0.0, 14 to 19 December -9, +2, -4, +21, -10, +0, +9, -4, +2, -2, +0; 2.0.0, 20 December -27, -36, -27.

A wheel that stands holds such a push for good. One that rolls to and fro lets go a little with every count, and the heading creeps: 2.0.0's drift of up to 0.35 deg/s. What pushes is open (the USB cable, the floor, a wheel that leans while it rolls); it was there, and always the same way, in every run of the evening of 20 December; before, it was weaker and went either way.

## What the model takes

```json
{"tyre": [36.0, 25.0], "c": 0.98, "cv": 0.2, "patch": [202.0, 1.36, 170.0, 2.6, -25.0], "kz": 2.72, "kyv": -2.4, "unrest": [14.0, 16.0, 1.0]}
```

`unrest` is not fitted here: slow pushes of so many deg/s2 front to back and sideways, below about 1 Hz, for what is still unexplained (docs/firmware/history/S23-LOG.md, step 3).
