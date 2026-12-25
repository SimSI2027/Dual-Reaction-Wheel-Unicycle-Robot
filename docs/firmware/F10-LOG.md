# F10: the model's tyre fitted to the flights, and a turn that begins at once

Session F10, 2026-12-24, clean-room mode, unattended, no robot, nothing written to a chip. The owner's order: the turn begins almost at once and is
still smooth as silk. 2.5.0 waits 1.4 to 2.9 s before each turn because the model's tyre crept while the wheels wound up; the real one crept 0.1° on
flight 2 and began after 0.3 s. *Don't make the robot pay for the model's mistake.* Everything here is simulation, on a model that is now fitted to
[flight 1](history/FLIGHT-1-LOG.md) and [flight 2](history/FLIGHT-2-LOG.md); what is not proven is in the last part.

## 1. The model fitted to flights 1 and 2

`python firmware/scripts/fit_flights.py` ([the page it writes](../research/data-pack/results/flights-1-2-fit.md), its numbers in
`figures/flights-1-2-fit.json`). It reads the whole black boxes of both flights (the data pack's `incoming/2026-12-23-*` and `2026-12-24-*`), 50 a second.

- **Part 1, the tyre, open loop.** The flown reaction-wheel speeds and the drive wheel's are played into the model's yaw equation and the heading it
  gives is compared with the flown one, 2 s ahead, from four starting points. One run is held out (flight 2's run 1, the third try, in `2026-12-24-k`:
  112 s, all four turning laws): it is never used to choose a number. Fitted: the tyre **holds 334 deg/s² while the wheel stands** (before: 202), over a reach of 1.0° (1.98); it **lets go within 16 counts
  of rolling on** (384); a wheel that only rocks to and fro lets go by the square of how far it rolled one way, of 35 counts (new: `side.patch_rocks`);
  what a turning body pays by the degree a second is 0.71 /s; the wheels' pull on the body is 3.16 (2.6). **The held-out run, flown against model**
  (heading 2 s ahead, degrees off): winding up 3.6 before, **1.6** fitted; turning 14.1, **8.7**; standing 1.9, 2.2 (no better: nothing was gained there).
- **Part 2, closed loop, like for like.** 2.4.0's own code (what flew) flies the flown orders on 16 fitted robots: the soft turn takes **1.4 | 1.3 s flown,
  1.2 | 1.2 s** in the model before | fitted; it goes the wrong way first by 0.1 | 0.2° flown, 0.4° before, **0.1°** fitted; it is 1.1 | 1.0 sweeps
  flown, 2.3 before, **1.2** fitted, and 86 of 96 arrived before, **96 of 96** fitted (flown: all 18). The wait before a turn is 0.32 | 0.34 s flown,
  0.24 | 0.24 s in the model.
- **The two numbers in the order.** "The soft turn, flown 1.4 s, the model said 3.1": the 3.1 s was 2.5.0's turn *with its wind-up* on the old tyre, not
  the sweep; the sweep itself was 1.2 s in the model and is 1.2 s now. "The heading's wander while standing, flown 9.0°, the model said 2.4": the 9.0°
  is the first six seconds after the hands let go (over flight 2's seven runs 0.1 to 16.3°): the catch and 2.4.0's wind-up for a turn that might come,
  not a tyre that wanders. Away from the start the flights stand within 0.8 to 1.0° and the fitted model within 0.7°. A twist that wanders by itself was
  tried (0 to 40 deg/s²) and judged on standing and long drives together: **0 was taken**: nothing in the flights asks for it.
- **Not tuned until it looks good.** Seven numbers, each with a physical meaning, chosen on the runs that are not held out; the fit of the older flight
  (`fit_flight.py`, 2026-12-23) with the new robots scores 0.47 (held-out 0.51), F7's own fit 0.41 (0.60): a little worse on the runs it was made for,
  better on the one it never saw.

Commit `23cb3fb`.

## 2. 2.5.0 flown again on the fitted model

`python firmware/scripts/decide.py --one 2.5.0 --robots 48` (the room of `room.py`, and the open floor of `motion.py --flight`), 48 robots, four runs each.

| | F9 predicted (old tyre) | 2.5.0 on the fitted model |
|---|---|---|
| whole runs in the room | 191 of 192 | **187 of 192** |
| wait before a turn, by run | 1.37, 1.91, 2.88, 2.49 s | **1.06, 2.18, 2.32, 2.95 s** |
| of it: the wind-up goes the wrong way first | 5.3° | 3.0° (one in ten: 9.6°) |
| dashes that end early, wheels spent | 124 of 432 (29 %) | **93 of 432 (22 %)** |
| after 24 turns | 1.0° (worst 5.8), 1 cm | 0.7° (worst 3.8), 1 cm (worst 5) |
| home, runs 2 to 4 | 2 to 3 cm | 2 to 3 cm (worst 0.84, 0.14, 0.55 m), 0.9 to 1.3° |
| a quarter turn, soft: one sweep | 1.09 sweeps | 1.21 on the open floor (1.01 in run 1) |

**What changes.**
- **The wait is not the tyre's fault any more, and it is still there.** On the fitted tyre the wind-up creeps 0.05 to 0.07° for a unit of A + B wound,
  whatever the speed, as long as the drive wheel stands calm; 2.5.0 winds gently all the same, and it winds **42 units before
  every turn of run 1 although the wheels could pay for the sweep as they stood** (it winds "towards what suits the next drive"). 5 turns in 100 begin
  within half a second.
- **After a dash the wind-up is long for a real reason.** A soft quarter turn costs the wheels 145 to 153 of A + B (the brisk one 117), of 124 to either
  side. Turns that alternate pay each other back. Turns the same way (the square, roam) do not: 60 to 117 units have to come back through the standing
  tyre, which gives 106 a second at best. Somewhere that second has to be spent.
- **Five runs of 192 are lost** (F9: one): three fell in a dash or on the way home, one of them standing against the carpet's ridge with its drive
  blocked; one stuck at home; one drive wheel too fast at the wall. The fitted tyre holds harder, so a wheel that is blocked or spent turns the body less
  gently than F9's did.
- **Jolt, measured like for like.** F9's figure for a turn's jolt began at the order, so most of it was the standing wind-up. Cut at the firmware's own
  mark for the sweep's beginning (`room.py`), 2.5.0's turn has **292 deg/s² rms (peak 778) in run 1 and 200 to 227 (554 to 561) in runs 2 to 4**;
  flight 2 flew 327 (875).

## 3. 2.6.0: what the fitted model asked for

*(2.6.1, which flies, is 2.6.0 with one thing changed: how fast a dash makes its wheels ready. Part 4 says why.)*

Only `core/control_turn.c` changed (and the version number). Home, the wall, the start and every stop are 2.5.0's code, untouched. The rules are in the
spec ([CT-11 and CT-12, 2.6.0](../firmware-spec/03-control.md)); what led to each:

- **Every wait of run 1 was for nothing.** 2.5.0 wound 42 units before each of its 24 turns; the wheels could pay as they stood. 2.6.0 asks one
  question, *can the wheels pay for this sweep*, with what this robot's sweeps have cost so far, and if so sweeps in the tick the order comes.
- **A second on the tyre has to be spent somewhere.** A soft quarter turn takes 145 to 153 units out of the wheels and the standing tyre gives back
  106 a second at best. Turns the same way, with a dash between (the square, roam), cannot begin at once from wheels the last turn emptied.
  Three things were tried against that: a soft sweep that goes faster with longer ramps when the wheels are short (120 °/s: an eighth cheaper; taken);
  winding only what is missing, at the speed the tyre holds (taken); and **letting the wheels down to 50 right after the sweep**, with the sweep
  planned beyond by what that takes the body back (taken: the second is spent after the turn, where nobody waits for it).
- **The gyro watches.** The first form halved the wind-up's speed at the first sign of a slide and kept it halved: after a dash, where the tyre still
  rocks, every robot learned the gentlest speed and waited longer than 2.5.0. The form taken eases with the body's rate, continuously, and learns the
  share each floor allowed.
- **The drives.** A dash ends early when a wheel is at its limit. Three causes, by count: the wheels a turn had left (85 to 95, now 50); the first
  dash of a run, which 2.5.0 never made ready (the catch leaves 30 to 80 on the side rolling winds further; the law took the side for unknown until it
  had rolled once, and a wheel that rocks at 1 to 2 counts a tick did not count as standing); and a steering limit 4 units below what the sweeps use.
- **Standing.** The fitted model says the flown wander was the start, not the tyre (part 1), so there was little to take. Three small things: standing
  wheels are let down only beyond 75 either way (2.5.0 let them down by 30 after every turn to one side, and the body crept 2° with it); a trim takes
  the wheels to 30 at most, on both sides (2.5.0's trim and its let-down took turns for as long as a body stood 3° off, and the law's own sweep never
  came); **a trim that begins a degree off the course was tried and not taken**: the heading stayed off for longer, the law's own sweeps came two to
  four times as often, and model acceptance M6 failed on one of them.
- **Tried and not taken**: leaving 35 or 65 in the wheels after a turn instead of 50 (35: no shorter wait, more jolt in run 1; 65: dashes end early in
  11 of 100 again); a sweep at once on a tyre that still rolls, with what the wheels have (two sweeps where one was asked); a turn that counts as done
  within 2° (model acceptance M9: 2.1 to 3.5° left for good).

Tests: `tests/host/test_control.c` has 2.6.0's own (a turn whose wheels can pay moves within half a second with nothing wound and nothing the wrong way;
wheels that are short are wound at 70 to 110 units a second on a tyre that holds; on one that slips the wind-up eases while the body runs with it and
the next one there begins gentler; a dash's wheels are ready within a second, from either side, and untouched in between; standing wheels at 60 stay,
at 100 come down to 67; a trim ends at 30). Model acceptance M1 to M21 and the replays pass; the quick suite passes.

## 4. The decision: 2.6.1 flies

**First 2.6.0 was chosen, and that was too early.** The table then had one line for jolt, the turn's, and by it 2.6.0 held every line (commit
`425f8e8`). Making flight 3's predictions showed what the table had not asked: **a drive's beginning was rougher with 2.6.0 than with 2.5.0** (jolt
110 against 86 deg/s² in the room's run 2, 102 against 87 in run 4). The owner's rule says "no worse in jolt", not "in a turn's jolt". Looked at:

- 2.6.0 made a dash's wheels ready as fast as a turn winds (85 units a second, on within 0.06 s). For that second the body twisted on its tyre at
  100 to 120 deg/s². **2.6.1 does it at 35 units a second, on and off within 0.2 s**: the twist is 40 to 55 deg/s², what 2.5.0's standing has.
  The price: one dash in ten waits 1.6 s before it rolls (2.6.0: 1.2; 2.5.0: 0.7). Seven paces and ramps were flown; all the gentle ones give
  the same within what 48 robots can tell apart, and the gentlest that keeps the wait short was taken, not the one with the best figure.
- **The measure counted a wait as jolt.** A robot that stands rocks front to back at 110 to 180 deg/s² by `silk.py`'s measure, three times what it
  does rolling, and `room.py` cut a drive's window at the order: a dash that stood half a second longer scored rougher for standing. The firmware's
  own black box begins a drive's moment when the dash begins to roll, as it begins a turn's at the sweep (part 2). `room.py` now cuts both there,
  so that the figure is the one flight 3's black boxes will give. Cut so, 2.5.0's drives begin with 102, 102 and 98 deg/s² and 2.6.1's with 98, 100
  and 93. (Cut at the order, 2.6.1 has 96 against 86 in run 2: a tenth of a unit outside the "same" of ten that was fixed in part 2, so it would
  have failed that line. It is said here because the cut was changed after the figure was seen.)
- **The rule in `decide.py` now has every kind of jolt** `silk.py` measures: a turn, a drive's beginning, the end of a run, a touch at the wall, rms
  and peak, each run by itself; the line shows the run in which the new version compares worst. And it takes `--first`: other robots than the
  70000 and following that every choice of this session was made on.

`python firmware/scripts/decide.py --old 2.5.0 --new 2.6.1 --robots 48`, and the same with `--first 71000`: 48 robots, the same random numbers for
both versions, flight 3's four runs in the room and on the open floor, on the fitted model.

| The owner's rule | 2.5.0 | 2.6.1 | | On 48 other robots: 2.5.0 | 2.6.1 | |
|---|---|---|---|---|---|---|
| **better**: the wait before a turn, by run | 1.06, 2.18, 2.32, 2.95 s | **0.21, 1.10, 0.68, 1.35 s** | yes | 1.08, 2.05, 1.60, 2.96 | 0.21, 1.30, 0.66, 1.41 | yes |
| **better**: dashes that end early, wheels spent | 93 of 432 (22 %) | **30 of 432 (7 %)** | yes | 130 of 432 (30 %) | 48 of 432 (11 %) | yes |
| no worse: a turn's jolt, the run it compares worst in (rms, peak) | 200, 778 deg/s² | 197, 752 | yes | 201, 544 | 199, 520 | yes |
| no worse: a drive's beginning | 102, 293 | 100, 272 | yes | 97, 289 | 95, 282 | yes |
| no worse: the end of a run | 98, 270 | 98, 275 | yes | 101, 273 | 103, 274 | yes |
| no worse: a touch at the wall | 389, 1390 | 397, 1436 | yes | 589, 1661 | 579, 1649 | yes |
| no worse: after 24 turns, direction and place | 0.7° (worst 3.8), 1 cm (worst 5) | 1.0° (worst 3.3), 1 cm (worst 4) | yes, within 0.5° | 0.8°, 1 cm | 0.8°, 1 cm | yes |
| no worse: home, runs 2 to 4 | 3, 2, 2 cm (worst 0.84, 0.14, 0.55 m); 1.3, 0.9, 1.0° | 2, 2, 2 cm (worst 0.11, 0.42, 0.08 m); 1.2, 0.9, 1.1° | yes | 3, 2, 2 cm; 1.5, 1.0, 1.3° | 2, 2, 2 cm; 0.8, 0.7, 1.1° | yes |
| whole runs in the room (at least 9 of 10) | 187 of 192 | **192 of 192** | yes | 191 of 192 | 191 of 192 | yes |

**2.6.1 flies**: every line holds, on the robots it was made on and on 48 it never saw. 2.5.0 is the second choice.

| | File (`python firmware/scripts/fill_and_build.py`) | Bytes | SHA-256 | Commit |
|---|---|---|---|---|
| **2.6.1, for flight 3** | `build/bench-day-6/open-firmware-2.6.1-whole-chip.bin` | 111,428 | `b98c12c5ad35464bad7720dceabb804e931efb4f4411501c00fa724bcbab2f9c` | `4cd055b` |
| 2.5.0, the second choice | `build/bench-day-6/open-firmware-2.5.0-whole-chip.bin` (built from its commit) | 108,372 | `22d92c51a862f836dcba3b595b029f71f039c036a469d34a799088c020df9130` | `9bfa8b3` |
| 2.6.0, set aside | built in this session, never written; 2.6.1 contains it | 111,224 | `90183cd308a4aa0b61169027c392fd958f87dbcfdfcf0e895dc054cb946f72e1` | `d53eb91` |

`fill_and_build.py`: GO; on the emulated chip, with the sensor 8.1 ms late, 2.6.1 confirmed itself lying down, stood 20 s, took a push, drove and
stopped. `quick_suite.py` passes in 8.4 minutes; `delay_proof.py` is made again for these sources (no fall, no stop by the firmware with the
sensor up to 10 ms late).

What the table does not show, and the owner should know before he looks at it on the floor:
- **The turn goes beyond and comes back**: 4.6° in the middle for a soft quarter turn, 3.1° for a brisk one (2.5.0: 1.3 and 1.7°), back within half a
  second to a second while the wheels come down. Before the turn nothing goes the wrong way any more in run 1 (0.1° in the middle; 2.5.0: 3°).
- **After a dash the wind-up still takes the body the wrong way first**: 3 to 5° in the middle of runs 2 to 4, one in ten 10 to 14° (2.5.0: 3°, one
  in ten 10°). That is the fitted tyre's 0.07° for a unit wound; flight 2's small wind-ups moved the body 0.1°.
- **"Within 0.5 s" holds for run 1 and for 67 turns in 100 overall, not for a turn after a dash**: there the middle is 0.7 to 1.4 s (2.5.0: 2.2
  to 3.0), one in ten waits 1.8 s or more, the longest 4.0 s (4.6).
- **"Under 1 in 10" holds on the robots it was made on (7 in 100 dashes end early) and not quite on the others (11)**: about 1 in 10, against 2 to 3.
- **A dash may wait**: 0.72, 0.55 and 0.75 s in the middle of runs 2 to 4 before it rolls (2.5.0: 0.55, 0.53, 0.54), one in ten 1.6 s.
- **One sweep**: 1.13 sweeps for a soft quarter turn on the open floor (2.5.0: 1.21).
- **Standing is no calmer**: the heading moves 1.5 to 2.4° in four seconds of standing (2.5.0: 1.5 to 2.8).
- **Dashes that run their whole 4 s go further**: in the square 6 touches of a wall in 48 runs (2.5.0: none; its dashes ended early instead). Each
  was felt or run through as 2.5.0 answers a wall, and all 48 runs are whole.
- Run 1 has no dash, yet in 7 of its 48 runs the way home begins with a short drive; those seven beginnings are rougher with 2.6.1 (162 against
  123 deg/s²) and on the other robots smoother (125 against 197, 2 and 3 runs). Too few to judge, and not in the rule's lines.
- On a floor that holds half as well: the wait is 0.21 s in the middle (2.5.0: 1.55), and one wind-up in ten goes 8° the wrong way (18°).

## 5. Flight 3, brought into line

[FLIGHT-3.md](FLIGHT-3.md) is for 2.6.1: the same four runs, the same 25 minutes of the owner's 30, run 1 with the soft and the brisk turn side by
side. Its two tables are made again on the fitted model (`room.py` and `motion.py --flight --day 3`, 48 robots, `--version 2.6.1`;
[the figures](figures/flight-3-predictions.json), with 2.5.0's room beside them and the 48 other robots), each line with 2.5.0 on the same robots and
flight 2 as flown. "What he will see differently" has the turn that goes beyond and comes back, the second a turn may still wait after a dash, and the
dash whose wheels change speed first. The start prompt names 2.6.1 and its sum, and 2.5.0 as the second choice; the [ledger](../development/LEDGER.md)
has both files and sums. The app is untouched: to it 2.6.1 is a 2.5.0 (the same frames, flags and notes), and its Simulator page still says 2.5.0.

Two rows of F9's table were not made again on the fitted model, because their code is unchanged and no committed script makes them: home after 1, 3
and 5 minutes of roaming, and the hard wall at the full 0.3 m/s. FLIGHT-3.md says so in both places.

## 6. The pages

- **The app page works without WebGL** (`web/site/app`). It asks the browser for a WebGL context before it makes the 3D picture; if there is none it
  says so in one line ("No WebGL in this browser: the 3D picture is left out. The top view, the wheels and every button work.") and the top view of
  the room stands where the picture was. The wheels, the readings, the home map, every page and every button work as they do with it; the two buttons
  that look round the 3D picture are hidden, since there is nothing to look round. `look.mjs app` plays it so (WebGL taken away in the same Chrome):
  let go, drive, a turn button, "Come home", STOP, every page, a phone's size.
- **Both pages play the version that flies**: the first of `versions.json` is 2.6.1, built from the sources as they are; the app page's words name it
  from that list, and `build.py` refuses to build when its Firmware page does not name that version and its sum. 2.6.0 and 2.5.0 are in the demo page's
  list beside it. **Their robot is the one fitted to flights 1 and 2** (the middle of `motion.py`'s flight robot; `check.py` holds it to that).
- A check from before this session failed on the build server one time in three (the page hears of "reduced motion" by an event, and the check read
  the page before the event came): it waits for it now.

## 7. Decided without asking, and what is not proven

**Decided** (the order: "decide, and write down what you decided"):
1. **The fit**: seven numbers with a physical meaning, one run held out (flight 2's run 1, third try), no twist that wanders by itself. The order's two
   numbers were read as what they measure: 3.1 s was a turn with its wind-up, 9.0° the first seconds after the hands let go (part 1).
2. **Jolt is measured where the firmware's black box cuts**: a turn's window at the sweep (part 2), a drive's when the dash begins to roll (part 4).
   The second cut was changed after a figure was seen, and part 4 says what the figure was before.
3. **"The same"** in the owner's rule: a tenth of the figure or a small absolute amount, the larger (`decide.py`, `SAME`), fixed in step 2 before a
   line of 2.6.0 was written. "Better" is smaller, by any amount. Whole runs: at least 9 in 10 and no more than 2 in 100 fewer.
4. **2.6.0 was replaced by 2.6.1 within the session**, after it had been called the version that flies. Both are in `versions.py`; only 2.6.1 is in
   the plan and the ledger.
5. **The second the wheels need on the tyre is spent after the sweep**: a turn goes 3 to 5° beyond and comes back. The other way to begin at once,
   keeping the wheels as the sweep left them, made 3 dashes in 10 end early and the next turn the same way wait longer than 2.5.0's.
6. **A dash waits for its wheels, gently**: one in ten 1.6 s. Smooth above fast, as F9 chose for the turn.
7. **Steering holds up to a wheel speed of 66** (62): 14 below the 80 at which the balance holds a wheel back, 24 below the stop.
8. **Standing was left nearly as it is.** The fitted model says the flown wander was the start. A dead band for the trim was tried and not taken.
9. **Not made again on the fitted model**: home after minutes of roaming and the hard wall at full speed (their code is unchanged; no committed
   script makes them), the long night campaigns, `motion.py`'s own table of laws beyond flight 3's runs.
10. **The app was not touched.** To it 2.6.1 is a 2.5.0. `.claude/CLAUDE.md` names 2.6.1 in two places where it said which version is built.

**Not proven**
- **Everything above is simulation.** Neither 2.6.1 nor 2.5.0 has run on the robot. The fit has one held-out run, and on it standing is no better
  than before (2.2° against 1.9). The model was never fitted to a wall, a carpet's edge or a start.
- **What the real tyre does under a wind-up at 85 units a second, and under a let-down right after a sweep.** Flights 1 and 2 flew sweeps at that
  rate of change, 2.4.0's small wind-ups (0.1° the wrong way), and flight 1's slow let-downs (6 to 12° beyond). 2.6.1's own form was never flown.
  The gyro's watch is there for a tyre that slips; it was tried on a simulated floor that holds half as well and in a host test, nowhere else.
- **"Within half a second"** holds in run 1 and for two turns in three. After a dash the turn still waits 0.7 to 1.4 s, and its wind-up takes the
  body 3 to 5° the wrong way by the fitted tyre.
- **"Under 1 in 10 dashes"**: 7 in 100 on the robots 2.6.1 was made on, 11 on 48 others.
- **Standing**: no calmer than 2.5.0's.
- **The direction** after 24 turns and at home: the robot's own heading cannot prove it. Only the tape and the video can.
- **The Windows app with 2.6.1**: not run. Its simulator is its own model of the robot, labelled 2.5.0; the frames, flags and notes are the same. The
  browser's app page flew a whole "Fly the day" with 2.6.1's own code (`look.mjs app`).
- **The app page without WebGL** was tried by taking WebGL away in Chrome, not in a browser that truly has none.

## 8. Checks

| | |
|---|---|
| `quick_suite.py` (it decides) | **PASS in 8.4 minutes** on 2.6.1: host tests, simulated balance (M1 to M21) and replays; the chip's programs link and fit; the toolkit's tests; the app's tests |
| `fill_and_build.py` | GO: 2.6.1, 111,428 bytes, SHA-256 `b98c12c5ad35464bad7720dceabb804e931efb4f4411501c00fa724bcbab2f9c`, the same on a second build; on the emulated chip it confirmed itself, stood, took a push, drove, stopped |
| `delay_proof.py`, `delay_budget.py --check`, `design_control.py --check` | good for these sources: no fall and no stop by the firmware with the sensor up to 10 ms late |
| `decide.py` | 2.6.1 against 2.5.0, 48 robots and 48 others: every line of the owner's rule holds (part 4) |
| `flight_report.py --self-test` | ok, with the new predictions |
| `web/build.py`, `web/check.py`, `look.mjs` (demo and app) | pass: 13 firmwares step for step against the model, the demo page, the app page with and without WebGL |
| `check_links.py` | all links lead somewhere |

