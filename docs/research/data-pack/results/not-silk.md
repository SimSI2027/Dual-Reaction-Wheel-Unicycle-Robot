# What is not silk in the flown runs, second by second

*Written by `firmware/scripts/not_silk.py --write`; do not edit. The marks are defined at the top of that file.*

*Flights 4 and 5 by the bench session of 2026-12-27: two rows of 50 a second joined to one of 25, as `shake.py` does since, and flight 5's five recordings as one. The tool in `firmware/` does neither yet: until it does,
running it with `--write` takes flight 5 out of this page and counts flight 4's shake as 16 %. 18 of the 109 s of flight 5's drive waits are run 2's, whose links were dropped on purpose.*

| | Runs | Seconds on its wheels | shakes | off course | catch | creeps | drive waits | wheel high | turn's wait | Any mark but the turn's wait |
|---|---|---|---|---|---|---|---|---|---|---|
| flight 1 (2.3.0) | 7 | 426 | 53 (12 %) | 0 (0 %) | 8 (2 %) | 81 (19 %) | 0 (0 %) | 2 (0 %) | 9 (2 %) | 138 (32 %) |
| flight 2 (2.4.0) | 7 | 753 | 41 (5 %) | 0 (0 %) | 35 (5 %) | 208 (28 %) | 0 (0 %) | 2 (0 %) | 52 (7 %) | 264 (35 %) |
| flight 3 (2.6.1) | 8 | 693 | 137 (20 %) | 92 (13 %) | 45 (6 %) | 54 (8 %) | 0 (0 %) | 5 (1 %) | 5 (1 %) | 257 (37 %) |
| flight 4 (2.9.0) | 6 | 871 | 123 (14 %) | 95 (11 %) | 37 (4 %) | 18 (2 %) | 81 (9 %) | 27 (3 %) | 66 (8 %) | 287 (33 %) |
| flight 5 (2.9.2) | 5 | 684 | 27 (4 %) | 64 (9 %) | 30 (4 %) | 9 (1 %) | 109 (16 %) | 47 (7 %) | 12 (2 %) | 220 (32 %) |

## flight 1 (2.3.0), run by run

| Run | Seconds | shakes | off course | catch | creeps | drive waits | wheel high | turn's wait | Quiet after, s | The catch rolled, cm | Longest off course, s | Longest shake, s | Fastest wheel | Ended |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 22 | 0 | 0 | 2 | 3 | 0 | 0 | 0 | 1.4 | 2.8 | 0 | 0 | 50 | asked |
| 2 | 26 | 0 | 0 | 6 | 0 | 0 | 0 | 0 | 5.3 | 20.5 | 0 | 0 | 54 | drive wheel without hold |
| 3 | 90 | 26 | 0 | 0 | 17 | 0 | 2 | 2 | 0.0 | 0.0 | 0 | 5 | 84 | asked |
| 4 | 23 | 11 | 0 | 0 | 6 | 0 | 0 | 1 | 0.0 | 0.0 | 0 | 5 | 50 | asked |
| 5 | 15 | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0 | 0.0 | 0 | 5 | 49 | asked |
| 6 | 123 | 3 | 0 | 0 | 43 | 0 | 0 | 5 | 0.0 | 0.0 | 0 | 1 | 80 | link lost |
| 7 | 127 | 2 | 0 | 0 | 12 | 0 | 0 | 1 | 0.0 | 0.0 | 0 | 1 | 71 | asked |

## flight 2 (2.4.0), run by run

| Run | Seconds | shakes | off course | catch | creeps | drive waits | wheel high | turn's wait | Quiet after, s | The catch rolled, cm | Longest off course, s | Longest shake, s | Fastest wheel | Ended |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 93 | 5 | 0 | 8 | 42 | 0 | 0 | 16 | 7.9 | 32.0 | 0 | 1 | 84 | asked |
| 2 | 151 | 14 | 0 | 2 | 67 | 0 | 1 | 20 | 1.5 | 3.6 | 0 | 2 | 120 | asked |
| 3 | 254 | 1 | 0 | 8 | 24 | 0 | 0 | 2 | 7.7 | 18.4 | 0 | 1 | 78 | asked |
| 4 | 18 | 1 | 0 | 8 | 2 | 0 | 0 | 0 | 7.8 | 19.9 | 0 | 1 | 60 | asked |
| 5 | 36 | 0 | 0 | 3 | 3 | 0 | 0 | 0 | 2.3 | 11.4 | 0 | 0 | 75 | asked |
| 6 | 90 | 5 | 0 | 4 | 23 | 0 | 0 | 0 | 3.7 | 8.0 | 0 | 1 | 75 | asked |
| 7 | 111 | 15 | 0 | 2 | 47 | 0 | 1 | 14 | 1.1 | 4.3 | 0 | 2 | 98 | asked |

## flight 3 (2.6.1), run by run

| Run | Seconds | shakes | off course | catch | creeps | drive waits | wheel high | turn's wait | Quiet after, s | The catch rolled, cm | Longest off course, s | Longest shake, s | Fastest wheel | Ended |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 88 | 31 | 3 | 4 | 4 | 0 | 0 | 0 | 3.0 | 8.3 | 2 | 6 | 77 | asked |
| 2 | 88 | 7 | 12 | 4 | 4 | 0 | 2 | 1 | 3.5 | 10.4 | 8 | 1 | 99 | asked |
| 3 | 39 | 5 | 2 | 4 | 3 | 0 | 0 | 0 | 3.7 | 14.8 | 2 | 2 | 73 | asked |
| 4 | 87 | 13 | 13 | 6 | 8 | 0 | 1 | 0 | 5.1 | 43.3 | 4 | 4 | 102 | fell (15 deg) |
| 5 | 107 | 21 | 6 | 7 | 5 | 0 | 0 | 1 | 6.1 | 13.4 | 2 | 4 | 80 | fell (15 deg) |
| 6 | 119 | 22 | 26 | 4 | 12 | 0 | 1 | 3 | 3.2 | 25.5 | 6 | 4 | 81 | asked |
| 7 | 60 | 11 | 9 | 8 | 10 | 0 | 1 | 0 | 7.7 | 26.4 | 2 | 3 | 108 | asked |
| 8 | 105 | 27 | 21 | 8 | 8 | 0 | 0 | 0 | 7.9 | 47.7 | 6 | 10 | 78 | wheel too fast |

## flight 4 (2.9.0), run by run

| Run | Seconds | shakes | off course | catch | creeps | drive waits | wheel high | turn's wait | Quiet after, s | The catch rolled, cm | Longest off course, s | Longest shake, s | Fastest wheel | Ended |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 274 | 38 | 52 | 3 | 11 | 67 | 14 | 7 | 2.7 | 8.9 | 13 | 5 | 81 | asked |
| 2 | 77 | 2 | 0 | 7 | 0 | 0 | 0 | 23 | 6.1 | 16.3 | 0 | 2 | 77 | asked |
| 3 | 200 | 19 | 20 | 3 | 3 | 12 | 2 | 12 | 2.9 | 12.2 | 5 | 3 | 81 | asked |
| 4 | 81 | 5 | 11 | 8 | 0 | 0 | 6 | 12 | 7.2 | 33.0 | 4 | 2 | 81 | asked |
| 5 | 147 | 16 | 2 | 8 | 0 | 2 | 0 | 0 | 7.3 | 27.5 | 2 | 1 | 66 | asked |
| 6 | 92 | 43 | 10 | 8 | 4 | 0 | 5 | 12 | 7.4 | 49.1 | 3 | 8 | 88 | asked |

## flight 5 (2.9.2), run by run

| Run | Seconds | shakes | off course | catch | creeps | drive waits | wheel high | turn's wait | Quiet after, s | The catch rolled, cm | Longest off course, s | Longest shake, s | Fastest wheel | Ended |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 80 | 0 | 12 | 5 | 0 | 0 | 33 | 1 | 4.1 | 19.1 | 3 | 0 | 102 | asked |
| 2 | 81 | 4 | 1 | 6 | 0 | 18 | 0 | 0 | 5.2 | 20.8 | 1 | 2 | 37 | asked |
| 3 | 232 | 15 | 36 | 5 | 5 | 53 | 2 | 2 | 4.9 | 27.8 | 9 | 2 | 91 | asked |
| 4 | 88 | 4 | 1 | 8 | 0 | 0 | 6 | 7 | 7.7 | 27.7 | 1 | 2 | 94 | asked |
| 5 | 203 | 4 | 14 | 6 | 4 | 38 | 6 | 2 | 5.2 | 27.7 | 5 | 1 | 89 | asked |

