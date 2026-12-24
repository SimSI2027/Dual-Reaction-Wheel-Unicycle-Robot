# Flight 2: open firmware 2.4.0, a flight that runs itself

**Flown on 2026-12-24: [the log](history/FLIGHT-2-LOG.md).** The app's roam now drives long legs of 5 s, not 8, and after the list only run 1 is flown again.

One page, at most 40 minutes of the owner. Made in session F8 ([log](F8-LOG.md)) from [flight 1](history/FLIGHT-1-LOG.md); what the firmware does is in
[CONTROL.md](CONTROL.md#240-what-it-does-differently-f8). A bench session leads it (start prompt in the [ledger](../development/LEDGER.md)) and has everything
ready before it calls the owner. **One sentence approves the day**: the write of 2.4.0 and every run below. Typed once to the session and once in the app:

> I approve the flight day for <date>

**The file**: `build/bench-day-6/open-firmware-2.4.0-whole-chip.bin`, made by `python firmware/scripts/fill_and_build.py`: 101,104 bytes, SHA-256
`3d77bf19032c338fecede21a1c11a64d982ead15b075fc0427764b5b969c7f1d`. The way back is 2.3.0 (the ledger has its sum). Before the day: `python firmware/scripts/quick_suite.py` passes.

**The floor**: the long hard floor with 4 m free ahead and 1.5 m to each side, **a cushion at its far end and one against the wall**. Runs 1 and 2 begin 0.5 m
from the near end, facing along it; runs 3 and 4 begin 1 m in front of the cushion at the wall, facing it. **A full battery** (the app arms from 23.1 V).
**The stop is Space** on the wireless keyboard, at any time and from any window: it ends the run and the flight.

| # | Minutes | What | What the owner does |
|---|---|---|---|
| 1 | 8 | Lying, switched off, USB in. Write 2.4.0 as on flight 1; switch on, hands off 20 s; switch off, **USB out**; switch on | the switch, the plug |
| 2 | 2 | Lying: Space twice, a few seconds apart ("stop sent"). In the app: the day's sentence, then **Fly the day**, and the arming checklist, once | one sentence, one click, the checklist |
| 3 | 5 | Run 1, **turns and drives** (240 s): each turning law six turns; the dash, the two runs and the walk 8 s out and back | stands it up, lets go |
| 4 | 6 | Run 2, **long drives** (300 s): dash and runs 12 s out and back (3.4 m); a leg of 10 s, round, back, round; the walk; a round with the soft turn | picks it up, puts it at the near end, lets go |
| 5 | 7 | Run 3, **curves and roam** (335 s), in front of the cushion at the wall: curves with each law, then four minutes of roam with the dash | picks it up, puts it 1 m before the cushion, lets go |
| 6 | 7 | Run 4, **the wall** (340 s), the same place: roam with the run that holds its line, then with the run that keeps its speed and the soft turn | the same |
| 7 | 2 | "The flight is flown." Switch off. The session runs `flight_report.py` | the switch |

**Between runs there is nothing to do at the PC.** The app says "Whole. Next: ...", fetches the black box once the robot lies still (35 s after a whole run, slot by
slot; a slot that breaks off is asked for again), arms by itself and says "Stand it up". He lifts it roughly upright and lets go: the start is asked once,
and the robot takes the first moment it can be caught in. A run that breaks off is flown again once, then skipped. If the link drops, the robot stops itself
after a second; the app says so, reconnects and goes on. "Battery low" is said once and the run goes on; the robot's own stop at 22.2 V stays.

## What is predicted

From 48 simulated robots playing these four runs with the firmware's own C code, on the model corrected by flight 1's drives (rolling winds the reaction
wheels by 7.4 units a second at every speed, not by 105 to 190 a metre); the start from 80 simulated holds with his recorded hands. What flight 1 flew is beside it.

| | Predicted for flight 2 | Flown on flight 1 |
|---|---|---|
| **The start** | no refusal: asked while it is still being raised, the robot waits and catches. 4 of 5 rough holds end standing (65 of 80; 2.2.0: 73 of 100); sure up to 3° sideways, 4 of 5 at 4°, half at 5°; 5° front to back always | 4 of 13 refused (all "still moving"); the 9 taken all stood |
| Turning law 0, **kept** (the standard) | a quarter turn in 1.2 to 2.1 s, under 2° beyond, one movement; arrives 19 times of 20 | 1.2 s, 1.3° beyond, one movement, 6 of 6 (as law 3) |
| Turning law 1, kept on a rolling tyre | 1.5 s, 0.8° beyond, almost nothing the wrong way first (1.2° against 3.1°); it may look busier (the tyre rocks) | new |
| Turning law 2, kept and soft | 3.1 s, 1.7° beyond, the gentlest: wheels to 80 instead of 92 | new |
| Turning law 3, soft on a rolling tyre | 1.8 s, 0.6° beyond | new |
| Driving law 0, the walk | 0.13 m/s, 1.0 m in 10 s, within 5° | 0.8 m in 8 s, 3° |
| Driving law 1, **the dash** | at 0.30 m/s after 1.5 s; 2.2 m in 8 s, 3.4 m in 12 s, within 4°; 1 leg in 25 ends by itself (wheels used up) | new (the stride it replaces: 1.6 m, 2.2°) |
| Driving law 2, the run that holds its line | 2.2 m in 8 s, 3.3 m in 12 s, within 3°; 1 leg in 14 ends by itself | 2.2 m, 2.5° |
| Driving law 3, the run that keeps its speed | the same way, within 3°; 1 leg in 100 ends by itself | 2.2 m, 2.7° |
| Curves | the least sure: with the two runs a curve is a turn of 35 to 48° with almost no way; only the dash to the left drives an arc (1.0 m, 25°) | not flown |
| Roam and the wall | run 3: about 20 legs, the cushion felt about 7 times; run 4: the cushion felt about twice in each half | not flown |
| Whole runs | run 1: 48 of 48; run 2: 46; run 3: 46; run 4: 45. What ends the others: the drive wheel too fast at the cushion (5), a fall (1), the 420 s (1) | 1 pattern of 5 whole |

If a law does worse than its line here, that is the finding: the black box has the moment at 200 a second.
