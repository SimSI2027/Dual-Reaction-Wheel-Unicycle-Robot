# Plant model, open loop, 0.5 s ahead

| run | fit | windows | flywheel A: r2 (rms) | flywheel B: r2 (rms) | baseline "speed stays": r2 A, B | heading change: r2 (rms deg) |
|---|---|---|---|---|---|---|
| 2026-12-13-u8-00 | training | 120 | 1.00 (1.2) | 0.96 (1.5) | 0.92, 0.55 | -1.21 (0.78) |
| 2026-12-13-u9a-00 | training | 104 | 1.00 (0.8) | 0.97 (1.2) | 0.95, 0.67 | -1.47 (0.80) |
| 2026-12-13-u10-1-00 | training | 23 | 0.99 (0.7) | 0.97 (0.6) | 0.77, -0.18 | -0.83 (0.23) |
| 2026-12-13-u10-1-01 | training | 73 | 0.99 (0.9) | 0.99 (0.8) | 0.71, 0.48 | 0.00 (0.59) |
| 2026-12-13-u10-2-00 | held out | 120 | 0.99 (1.2) | 1.00 (1.2) | 0.77, 0.82 | -0.28 (0.74) |
| 2026-12-13-u10-3-00 | training | 120 | 0.99 (1.3) | 1.00 (1.0) | 0.60, 0.72 | 0.80 (1.30) |
| 2026-12-13-u10-4-00 | held out | 58 | 1.00 (1.7) | 0.99 (1.6) | 0.79, 0.45 | 0.73 (2.29) |
| 2026-12-13-u10-5-00 | training | 77 | 0.98 (1.8) | 0.99 (1.5) | 0.76, 0.64 | 0.89 (1.34) |
| 2026-12-13-u10-5-01 | held out | 119 | 0.99 (1.8) | 1.00 (1.3) | 0.77, 0.70 | 0.89 (1.58) |
| 2026-12-13-u10-7-00 | training | 119 | 1.00 (1.0) | 1.00 (1.1) | 0.92, 0.83 | 0.85 (1.33) |
| 2026-12-13-u10-8-00 | training | 119 | 0.99 (1.0) | 0.99 (1.4) | 0.56, 0.74 | 0.85 (1.24) |
| 2026-12-13-u10-9-00 | training | 71 | 0.99 (1.2) | 1.00 (1.2) | 0.79, 0.85 | 0.16 (0.52) |
| 2026-12-13-u10-10-00 | training | 118 | 1.00 (1.3) | 1.00 (1.1) | 0.83, 0.76 | 0.86 (1.54) |
| 2026-12-13-u10-11-00 | held out | 119 | 1.00 (1.0) | 1.00 (1.2) | 0.90, 0.83 | -0.44 (0.74) |

Flywheel speeds in status-line units, heading in degrees. r2 = 1 - (squared error / variance of the recorded value over the windows). The baseline predicts that each flywheel keeps the speed it had at the start of the window; the model has to beat it to be of use. Heading r2 is low in runs without turns, where the heading hardly changes.
