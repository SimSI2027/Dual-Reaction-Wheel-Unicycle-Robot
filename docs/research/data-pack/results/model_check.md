# Plant model, open loop, 0.5 s ahead

| run | fit | windows | flywheel A: r2 (rms) | flywheel B: r2 (rms) | baseline "speed stays": r2 A, B | heading change: r2 (rms deg) |
|---|---|---|---|---|---|---|
| 2026-12-13-u8-00 | training | 120 | 0.99 (1.6) | 0.97 (1.4) | 0.92, 0.55 | -0.83 (0.71) |
| 2026-12-13-u9a-00 | training | 104 | 1.00 (0.9) | 0.96 (1.3) | 0.95, 0.67 | -1.52 (0.80) |
| 2026-12-13-u10-1-00 | training | 23 | 0.99 (0.6) | 0.97 (0.6) | 0.77, -0.18 | -1.65 (0.27) |
| 2026-12-13-u10-1-01 | training | 73 | 0.99 (1.0) | 0.99 (0.8) | 0.71, 0.48 | -0.02 (0.60) |
| 2026-12-13-u10-2-00 | held out | 120 | 0.99 (1.1) | 0.99 (1.4) | 0.77, 0.82 | -0.13 (0.70) |
| 2026-12-13-u10-3-00 | training | 120 | 0.99 (1.3) | 1.00 (1.1) | 0.60, 0.72 | 0.76 (1.43) |
| 2026-12-13-u10-4-00 | held out | 58 | 1.00 (1.6) | 0.99 (1.6) | 0.79, 0.45 | 0.73 (2.26) |
| 2026-12-13-u10-5-00 | training | 77 | 0.98 (2.0) | 1.00 (1.3) | 0.76, 0.64 | 0.88 (1.39) |
| 2026-12-13-u10-5-01 | held out | 119 | 0.99 (1.8) | 1.00 (1.3) | 0.77, 0.70 | 0.85 (1.82) |
| 2026-12-13-u10-7-00 | training | 119 | 1.00 (1.0) | 1.00 (1.0) | 0.92, 0.83 | 0.82 (1.45) |
| 2026-12-13-u10-8-00 | training | 119 | 0.99 (1.1) | 1.00 (1.4) | 0.56, 0.74 | 0.80 (1.42) |
| 2026-12-13-u10-9-00 | training | 71 | 0.98 (1.5) | 1.00 (1.1) | 0.79, 0.85 | 0.24 (0.49) |
| 2026-12-13-u10-10-00 | training | 118 | 1.00 (1.3) | 1.00 (1.0) | 0.83, 0.76 | 0.84 (1.70) |
| 2026-12-13-u10-11-00 | held out | 119 | 1.00 (1.0) | 1.00 (1.3) | 0.90, 0.83 | -0.26 (0.69) |

Flywheel speeds in status-line units, heading in degrees. r2 = 1 - (squared error / variance of the recorded value over the windows). The baseline predicts that each flywheel keeps the speed it had at the start of the window; the model has to beat it to be of use. Heading r2 is low in runs without turns, where the heading hardly changes.
