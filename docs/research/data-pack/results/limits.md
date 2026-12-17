# How close each run came to the stop rules

| run | firmware | s on | fastest flywheel | s above 60 | longest at 72+ (s) | longest at 85+ (ticks) | longest flywheel command at 3500 (s) | fastest drive | longest drive command at 6000 (s) | largest angle step per tick (deg) | ended by |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-13-u8-00 | stock | 30.53 | 54 | 0.00 | 0.00 | 0 | 0.00 | 13 | 0.00 | 0.43 | app (USB cable pulled after the run) |
| 2026-12-13-u9a-00 | stock | 26.38 | 63 | 0.20 | 0.00 | 0 | 0.00 | 14 | 0.00 | 0.23 | app flywheel limit (60) |
| 2026-12-13-u9b-00 | stock | 0.35 | 67 | 0.04 | 0.00 | 0 | 0.00 | 42 | 0.12 | 1.04 | firmware tilt cut-off (15 deg) and app, together |
| 2026-12-13-u10-1-00 | stock | 6.32 | 30 | 0.00 | 0.00 | 0 | 0.00 | 4 | 0.00 | 0.09 | app (window lost focus) |
| 2026-12-13-u10-1-01 | stock | 18.62 | 65 | 0.18 | 0.00 | 0 | 0.00 | 19 | 0.00 | 0.42 | app flywheel limit (60) |
| 2026-12-13-u10-2-00 | stock | 30.57 | 55 | 0.00 | 0.00 | 0 | 0.00 | 16 | 0.00 | 0.24 | app time limit (30 s) |
| 2026-12-13-u10-3-00 | stock | 30.39 | 56 | 0.00 | 0.00 | 0 | 0.00 | 20 | 0.00 | 0.28 | app time limit (30 s) |
| 2026-12-13-u10-4-00 | stock | 15.01 | 112 | 0.76 | 0.59 | 86 | 0.00 | 15 | 0.00 | 0.25 | app stop after a runaway |
| 2026-12-13-u10-5-00 | stock | 19.70 | 63 | 0.18 | 0.00 | 0 | 0.00 | 16 | 0.00 | 0.20 | app flywheel limit (60) |
| 2026-12-13-u10-5-01 | stock | 30.14 | 50 | 0.00 | 0.00 | 0 | 0.00 | 15 | 0.00 | 0.37 | app time limit (30 s) |
| 2026-12-13-u10-7-00 | stock | 30.12 | 54 | 0.00 | 0.00 | 0 | 0.00 | 17 | 0.00 | 0.38 | app time limit (30 s) |
| 2026-12-13-u10-8-00 | stock | 30.14 | 58 | 0.00 | 0.00 | 0 | 0.00 | 18 | 0.00 | 0.19 | app time limit (30 s) |
| 2026-12-13-u10-9-00 | stock | 18.16 | 69 | 0.42 | 0.00 | 0 | 0.00 | 12 | 0.00 | 0.22 | app flywheel limit (60) |
| 2026-12-13-u10-10-00 | stock | 30.11 | 48 | 0.00 | 0.00 | 0 | 0.00 | 11 | 0.00 | 0.18 | app time limit (30 s) |
| 2026-12-13-u10-11-00 | stock | 30.16 | 46 | 0.00 | 0.00 | 0 | 0.00 | 15 | 0.00 | 0.28 | app time limit (30 s) |
| 2026-12-14-s4-00 | rework 1.0.0 | 0.30 | 94 | 0.07 | 0.04 | 4 | 0.00 | 8 | 0.00 | 0.20 | firmware: flywheel too fast (reason 3) |
| 2026-12-14-s4-01 | rework 1.0.0 | 0.61 | 95 | 0.07 | 0.04 | 4 | 0.00 | 1 | 0.00 | 0.04 | firmware: flywheel too fast (reason 3) |
| 2026-12-14-s4-02 | rework 1.0.0 | 8.91 | 65 | 0.30 | 0.00 | 0 | 0.00 | 8 | 0.00 | 0.17 | app flywheel limit (60) |
| 2026-12-14-s4-03 | rework 1.0.0 | 30.06 | 49 | 0.00 | 0.00 | 0 | 0.00 | 6 | 0.00 | 0.16 | app time limit (30 s) |
| 2026-12-14-s4-04 | rework 1.0.0 | 30.05 | 42 | 0.00 | 0.00 | 0 | 0.00 | 22 | 0.00 | 0.49 | app time limit (30 s) |
| 2026-12-14-s4-05 | rework 1.0.0 | 8.11 | 35 | 0.00 | 0.00 | 0 | 0.00 | 8 | 0.00 | 0.19 | stop key (Space) at 8.1 s |
| 2026-12-14-s4-06 | rework 1.0.0 | 1.24 | 17 | 0.00 | 0.00 | 0 | 0.00 | 1 | 0.00 | 0.04 | app: wrongly judged the start refused |
| 2026-12-14-s4-07 | rework 1.0.0 | 0.32 | 92 | 0.07 | 0.04 | 4 | 0.00 | 0 | 0.00 | 0.04 | firmware: flywheel too fast (reason 3) |
| 2026-12-14-s4-08 | rework 1.0.0 | 8.95 | 27 | 0.00 | 0.00 | 0 | 0.00 | 5 | 0.00 | 0.14 | damaged stop frame, then the stop key |
| 2026-12-14-s4-09 | rework 1.0.0 | 30.21 | 40 | 0.00 | 0.00 | 0 | 0.00 | 5 | 0.00 | 0.13 | app time limit (30 s) |
| 2026-12-14-s4-10 | rework 1.0.0 | 30.21 | 40 | 0.00 | 0.00 | 0 | 0.00 | 7 | 0.00 | 0.19 | app time limit (30 s) |
| 2026-12-14-s4-11 | rework 1.0.0 | 12.99 | 35 | 0.00 | 0.00 | 0 | 0.00 | 5 | 0.00 | 0.13 | firmware: no command for 3 s (reason 7) |
| 2026-12-14-s4-12 | rework 1.0.0 | 30.12 | 45 | 0.00 | 0.00 | 0 | 0.00 | 9 | 0.00 | 0.18 | app time limit (30 s) |
| 2026-12-14-s5-00 | rework 1.0.0 | 30.12 | 17 | 0.00 | 0.00 | 0 | 0.00 | 7 | 0.00 | 0.20 | app time limit (30 s) |
| 2026-12-14-s5-01 | rework 1.0.0 | 29.98 | 31 | 0.00 | 0.00 | 0 | 0.00 | 7 | 0.00 | 0.19 | app time limit (30 s) |
| 2026-12-16-a-00 | rework 1.0.0 | 0.72 | 65 | 0.12 | 0.00 | 0 | 0.00 | 8 | 0.00 | 0.24 | app (safety) |
| 2026-12-16-a-01 | rework 1.0.0 | 30.11 | 21 | 0.00 | 0.00 | 0 | 0.00 | 7 | 0.00 | 0.21 | app (time limit) |
| 2026-12-16-a-02 | rework 1.0.0 | 30.07 | 31 | 0.00 | 0.00 | 0 | 0.00 | 9 | 0.00 | 0.18 | app (time limit) |

Stop rules of the reworked firmware 1.0.0, for comparison: a flywheel at 85 or more for 5 ticks, or at 72 or more for 0.5 s; a flywheel command at its limit (3500) for 0.3 s; drive wheel above 40 for 10 ticks or above 25 for 0.5 s; drive command at 6000 for 0.5 s; an angle step above 10 degrees in one tick. The stock program has none of these.
