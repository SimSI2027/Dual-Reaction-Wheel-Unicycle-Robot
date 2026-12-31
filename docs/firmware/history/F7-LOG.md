# F7: the bold one, 2.3.0: log

2026-12-23, night. Clean-room mode, unattended, no robot, nothing written to a chip. The order: A see everything, B learn from the last flight,
C move like it means it, D one flight with everything in it. Read first: the ledger, [F6-LOG](F6-LOG.md), [BD8-LOG](BD8-LOG.md).
The owner's new way of working is in `.claude/CLAUDE.md` ("How we work from now on") and was followed here: no new gate, the sacred five untouched.

## Part A: see everything

| What | Where | State |
|---|---|---|
| **Black box**: 35,200 bytes of RAM that nothing used, a record of 16 bytes for every tick: angles, heading, the three wheels, the three commands, what the law wanted, its phase. Kept: the last 2.5 s before a stop and 0.5 s after, the first 2 s of the run, and four moments of 1.5 s (the catch, a turn's sweep, a drive's beginning, a wall), one of each law while there is room | `core/blackbox.c`, [02-protocol](../../firmware-spec/02-protocol.md#the-black-box-bluetooth) PR-22 | host test, 46,302 checks; read back by the data pack's reader |
| **Fetch**: one new read-only command, `62`. The app asks by itself after each run, once the robot lies still; the frames go into the recording (`bb` lines) and through the sanitised export. About a minute for everything; the end of the run comes first, in 13 s. A new start ends a fetch | `SafetyController.Laws.cs`, `fast_frames.py` (`box`) | 17 app tests |
| **Notes**: the law says in one frame what it decided (laws chosen, wall felt, rolled back, heading let go, wheels used up) | PR-23, `fn` lines | tested both sides |
| **Fast data at 50 a second** for flight patterns; the stop still goes first (F6's rule and its test are unchanged). Any other run keeps 25 | `SetPattern` | tested |
| **One command after a flight, one page** | `python firmware/scripts/flight_report.py <recordings folder>` | see part D |
| **The quick suite** | `python firmware/scripts/quick_suite.py` | see "Checks" |

What it costs: the longest control step is 2.13 ms (2.2.0: 1.94). The budget was 2.0 ms and is now 2.5 ms of the 5 (Q73; SF-10 unchanged). The firmware is
62.9 KB of 112 KB; RAM and stack 40.5 KB of 48 KB.

Not done: the app's own simulator still plays 2.1.1 and knows no black box and no laws; the tests use a scripted robot instead.

## Part C: move like it means it

What is in the firmware, with the simulated numbers: [CONTROL.md, 2.3.0](../CONTROL.md#230-what-it-does-differently-f7). The predictions: [FLIGHT-1](FLIGHT-1.md).

**The tool**: `python firmware/scripts/motion.py --flight --runs 48` plays the app's five flight patterns, step for step as the app sends them, on 48 robots
made like the flight of 2026-12-23, in about 40 s on this PC; `--json` writes the predictions. The roam runs in a room of 4 m by 2 m with cushions all round
(`scenario.py`, "room"): until then its world was one line, and that hid that the roam went round in a square of 0.7 m.

| Found in the rehearsal | What was done | Before, after (48 robots) |
|---|---|---|
| SF-21 ("drive wheel without hold") stopped runs in a fast sweep and in a wall's retreat | the first clause waits while the law sweeps or rolls back, and 0.3 s after (`sf_run.c`, `sf_run.h`, [04-safety](../../firmware-spec/04-safety.md)); SF-5's speeds do not wait | roam whole: 44, then 46 |
| A wheel that stuck at a drive's start was felt as a wall | no wall before the wheel has rolled at 5 counts a tick, unless it is 2000 counts behind | false walls in the drives: 14 of 672, then 0 to 2 |
| A stride that began with its wheels used up spun round, 50° in a second | the stride stops on its line when its wheels are used up, as the run does; the app's flight patterns wait up to 10 s for calm wheels before a drive | the stride's heading in 8 s: 11°, then 3° |
| The run that keeps its speed spun round at 0.3 m/s and fell or was stopped | the wheels' limit is firm near the limit, it winds to 50 and no further, and lets down faster the further above (see CONTROL.md: the balance sideways speeds the pair up) | drives whole: 89 of 96, then 93 |
| The drive wheel ran ahead of its plan into SF-5's 25 counts a tick | what it has beyond 22.5 comes off the plan, twice | 3 stops of 48, then 0 or 1 |
| A quarter turn came in two sweeps | the wind-up asks the sweep's own question | a same-way turn from wound wheels: 8 to 10 s in seven sweeps, then 2.5 s in one |
| Every turn went 10° beyond and came back; a let-down takes that whatever its speed | **turning law 3 is now "kept"**: it lands and keeps its wheels (it replaces "on a curve", the slowest in every rehearsal: 7.3 s) | a quarter turn: 3.3 s and 10.9° beyond, then 0.9 s and 1.8° |
| The roam's legs ended after 0.7 m, wheels used up | the roam turns with law 3: a quarter turn to the left leaves the wheels as a leg forward needs them | rolled in 330 s: 18 m; 26 m with the stride, 39 m with the run that keeps its speed |

The last rehearsal, 96 robots on the floor as part B fitted it: turns 96 of 96 runs whole, drives 92, curves 94, roam 96, roam fast 81. Of the 21 that ended,
13 are one thing: **the fast roam at a wall**. Until late in the night the simulated room's cushion had lost its spring (it only braked), the floor held more
than the flight's, and every roam was whole. With the spring the robot leans 4° into the cushion while its plan drives on, feels the wall half a second after
touching it, and is thrown back; with the floor that holds less the fast run's arc is 80° in 8 s and brings it to the side walls at speed. Feeling the wall
also after the stick's release was tried and changed nothing (as many stops, more false walls), so it is not in. The cushion is made up; the flight has a
real one, with the stride first (96 of 96). The other eight: a reaction wheel that sticks at standstill (4 falls in a sweep), SF-5 in a drive (3), SF-3 (1).
Not hunted further: the order says fly, and learn from the data.

**After the handover, looked at and left as it is** (no change to the firmware; its sum stands). The 15 fast roams that ended, taken apart:
- 6: the drive wheel above 25 counts a tick for half a second (SF-5). In the one read tick by tick a cushion met at an angle held the wheel back, 700 to
  1,200 counts behind its plan; free again it caught up at 26 to 31. The governor slows the plan, not the catching up.
- 5: SF-21 at the cushion. A wheel stopped by a wall slows faster than the wall is felt (with SF-21 off, as an experiment, those five runs were whole).
- 4: the heading let go with the wheels at 50 each, on a robot whose tyre holds little: the body spun at 150°/s, and that with turning wheels tips it sideways.
- Tried and not taken: the estimate of the sideways balance point (it follows within 1 s) made quicker in proportion to the rolling speed. The simulated balance
  point moves once in 0.33 m, which is 0.9 times a second at 0.3 m/s. On robots as the firmware assumes them A − B swings 30 % less in a fast leg; on robots whose
  reaction wheels are 30 % stronger than assumed 9 legs ended where 1 did (32 robots). The black box of a fast drive shows whether the balance point moves like that.

Not done, and why: **using lean** to hold a line. A rigid robot's lean is where its weight is; leaning it means a curve, and the simulation has no tyre that
steers when it leans, so nothing could be judged. The run that keeps its speed leans into the curve it drives (1.5° at most); the flight's black box will
show what that does (Q74). A curve forward and to the right stays short.

## Part B: learn from the last flight

[The fit, with its tables](../../research/data-pack/results/flight-1223.md); `python firmware/scripts/fit_flight.py`. Done last, as the order allowed, in under
two hours, and it changed the predictions.

- The flight's own measures (2.1.1, runs -01 and -02): a quarter turn 4.9 s, 8° the wrong way first, 10° beyond, fastest wheel 47; a metre forward costs the
  reaction wheels 140 units of A + B, the other way round than the model had it (that was the cable).
- 2.1.1's own code on simulated robots, the same pattern, the same measures. Score (1 = as far off as the flight's steps differ; run -03 against the other
  two: 0.64): **the robots before F7 2.23, F7's flight robots 0.41**, against the run held out 0.60. Five numbers were fitted, the rest of the model is as it was.
- **The first constants, set by hand in part A, were too kind**: their tyre held the rolling twist at walking pace (1 unit a metre instead of 140), and the
  floor held 0.7 of the fitted tyre instead of 0.5. All of part C was made on them. On the refitted floor the turns of laws 1 and 2 go 14° beyond instead of
  10, the fast run's arc is 80° in 8 s instead of 43, and the fast roam ends early in 15 runs of 96 instead of 7. The kept turn and the stride's roam did not
  change. No law was changed after the refit: the flight is the next teacher.
- The demo page's robot is this one now. Until tonight it was the robot of the cable days, which turned 40 to 160° in a drive of 8 s with any law.

## Part D: one flight, everything in it

- [FLIGHT-1](FLIGHT-1.md): one page, nine steps, about 50 minutes; one sentence approves the day. Its table is the prediction for every law.
- `python firmware/scripts/flight_report.py <recordings folder>` makes the page afterwards: flown against predicted for each law, which won, what to change,
  and the black box's moments at 200 a second. Its self-test plays a simulated flight through the same code.
- [The demo page](https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/): 2.3.0 with its eight laws to choose from, a room of 4 m by 2 m with
  cushions, the wall felt, and the roam; 2.2.0 and the older ones beside it.
- Later, not now: in the [roadmap](../../development/roadmap.md).

## Checks

On the firmware as built (commit named in the ledger), 2026-12-24.

| Check | Result |
|---|---|
| `quick_suite.py` (what decides before a flight) | **PASS in 8.3 minutes**: host tests, simulated balance and replays; the chip's programs link and fit; toolkit 619 tests; app 1,269 tests; `motion.py` informs |
| 2.3.0 with laws 0 and 0 against 2.2.0's own code, 32 robots, 75 s with four turns and three drives | every motor command the same, tick for tick |
| `budget.py` (emulated chip) | longest control step 2.13 ms of 2.5; firmware 63,648 bytes of 112,128; RAM and stack 40,452 bytes |
| `delay_proof.py`, made again for these sources | no fall, no stop by the firmware up to 10 ms |
| `motion.py --flight --runs 96` (informs) | whole runs: turns 96, drives 92, curves 94, roam 96, roam fast 81 of 96 |
| `fit_flight.py` | score 0.41 against the flight (0.60 against the run held out; the robots before F7: 2.23) |
| `flight_report.py --self-test` | one page from a simulated flight, with its wall and its black box |
| Demo page: `web/check.py`, `check.mjs --alone`, `look.mjs` | every step of 60 s the same as the firmware's own harness with all nine versions; the laws, the wall and the roam in a browser |
| CI after the last push | CI and Privacy green. The demo page's browser check passed in 4 min 54 s on one push and ran into its 10 minutes on the next, on a runner twice as slow: the limit is 20 now |
| Not run tonight | the long campaign (it informs, at night in CI); the gates of F6's table one by one |
