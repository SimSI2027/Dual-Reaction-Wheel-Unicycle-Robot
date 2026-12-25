# The model's tyre against flight 3, and fitted to flights 1 to 3

Made by `python firmware/scripts/fit_flight3.py --write` (F11, 2026-12-25). The heading is foretold 2 s ahead from the reaction wheels' speeds and the drive wheel's alone, with no firmware in the loop and no twist of a run's own ([how](flights-1-2-fit.md), `fit_flights.py`, part 1). Figures: degrees off, root mean square; "moved" is how far the heading really moved in those 2 s. The black boxes' turns are foretold 1.2 s ahead, at 200 a second.

Flight 3: 8 runs, 11.6 minutes, open firmware 2.6.1, 25 rows a second.

## 1. How well F10's tyre foretold flight 3

All eight runs of flight 3; F10's numbers were fitted to flights 1 and 2 and never saw them.

| Kind of moment | Stretches | Moved | Before F10 | F10's fit |
|---|---|---|---|---|
| standing | 277 | 3.7 | 5.9 | 4.8 |
| winding | 158 | 5.5 | 8.8 | 6.4 |
| turning | 422 | 61.9 | 14.9 | 17.6 |
| driving | 432 | 26.2 | 11.6 | 10.3 |
| box turns | 6 | 65.0 | 10.0 | 12.0 |
| box drives | 1 | 17.2 | 3.3 | 2.4 |

## 2. The seven numbers

| | Before F10 | F10 (flights 1 and 2) | F11 (flights 1 to 3) |
|---|---|---|---|
| deg/s2 the body gets for a unit/s2 of A + B | 2.60 | 3.16 | 3.11 |
| deg/s2 the tyre holds while the wheel stands | 202.50 | 334.45 | 323.95 |
| 1/s: what it takes for each deg/s | 0.55 | 0.71 | 0.61 |
| deg/s2 a rolling wheel twists the body by, for a count a tick | 4.03 | 4.14 | 3.90 |
| deg the tyre twists before it lets go | 1.98 | 1.00 | 1.13 |
| drive counts of rolling within which it lets go | 384.00 | 15.80 | 20.01 |
| drive counts within which a wheel that only rocks keeps its hold | 0.00 | 35.44 | 21.35 |

## 3. The runs held out

**flight 2, run 1, third try**

| Kind of moment | Stretches | Moved | Before F10 | F10's fit | F11's fit |
|---|---|---|---|---|---|
| standing | 61 | 2.8 | 1.9 | 2.2 | 2.1 |
| winding | 18 | 5.9 | 3.6 | 1.6 | 1.7 |
| turning | 126 | 56.1 | 14.1 | 8.7 | 7.7 |
| driving | 4 | 41.4 | 13.2 | 8.2 | 8.2 |
| box turns | 2 | 72.9 | 19.4 | 3.3 | 6.5 |

**flight 3, the last start**

| Kind of moment | Stretches | Moved | Before F10 | F10's fit | F11's fit |
|---|---|---|---|---|---|
| standing | 27 | 5.6 | 3.7 | 3.7 | 3.4 |
| winding | 27 | 7.1 | 4.5 | 2.8 | 2.6 |
| turning | 71 | 73.2 | 13.4 | 23.2 | 20.3 |
| driving | 72 | 41.7 | 15.8 | 12.3 | 11.4 |
| box turns | 1 | 108.6 | 23.5 | 16.2 | 14.6 |

