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

## 4. The decision

`python firmware/scripts/decide.py --old 2.5.0 --new 2.6.0 --robots 48` (it prints the rule and its verdict): the same 48 robots, the same random numbers, flight 3's four runs in the room and
on the open floor, on the fitted model.

| The owner's rule | 2.5.0 | 2.6.0 | |
|---|---|---|---|
| **better**: the wait before a turn, by run | 1.06, 2.18, 2.32, 2.95 s | **0.21, 1.21, 0.71, 1.31 s** | yes |
| turns that move within half a second | 5 in 100 | 66 in 100 | |
| **better**: dashes that end early, wheels spent | 93 of 432 (22 %) | **33 of 432 (8 %)** | yes |
| no worse: a turn's jolt, run 1 (rms, peak) | 292, 778 deg/s² | 286, 752 | yes |
| runs 2 to 4 | 205, 227, 200 | 198, 206, 198 | yes |
| no worse: after 24 turns, direction | 0.7° (worst 3.8) | 1.0° (worst 3.3) | yes, within 0.5° |
| place | 1 cm (worst 5) | 1 cm (worst 4) | yes |
| no worse: home, runs 2 to 4 | 3, 2, 2 cm (worst 0.84, 0.14, 0.55 m); 1.3, 0.9, 1.0° | 2, 2, 2 cm (worst 0.13, 0.08, 0.13 m); 0.8, 1.0, 1.2° | yes |
| whole runs in the room (at least 9 of 10) | 187 of 192 | **192 of 192** | yes |

**2.6.0 flies.** Every line of the rule holds, so nothing had to be weighed.

| | File (`python firmware/scripts/fill_and_build.py`) | Bytes | SHA-256 | Commit |
|---|---|---|---|---|
| **2.6.0, for flight 3** | `build/bench-day-6/open-firmware-2.6.0-whole-chip.bin` | 111,224 | `90183cd308a4aa0b61169027c392fd958f87dbcfdfcf0e895dc054cb946f72e1` | `d53eb91` |
| 2.5.0, the second choice | `build/bench-day-6/open-firmware-2.5.0-whole-chip.bin` (built from its commit) | 108,372 | `22d92c51a862f836dcba3b595b029f71f039c036a469d34a799088c020df9130` | `9bfa8b3` |

`fill_and_build.py`: GO; on the emulated chip, with the sensor 8.1 ms late, 2.6.0 confirmed itself lying down, stood 20 s, took a push, drove and
stopped. `quick_suite.py` passes in 8.5 minutes; `delay_proof.py` is made again for these sources (no fall, no stop by the firmware with the sensor up
to 10 ms late).

What the table does not show, and the owner should know before he looks at it on the floor:
- **The turn goes beyond and comes back**: 4.6° in the middle for a soft quarter turn, 3.1° for a brisk one (2.5.0: 1.3 and 1.7°), back within half a
  second to a second while the wheels come down. Before the turn nothing goes the wrong way any more (0.2° in the middle; 2.5.0: 3.0°).
- **"Within 0.5 s" holds for run 1 and for two turns in three overall, not for a turn after a dash**: there the middle is 0.7 to 1.3 s (2.5.0: 2.2 to
  2.9), one in ten waits 1.8 s or more, the longest 4.0 s (4.6).
- **One sweep**: 1.11 sweeps for a soft quarter turn on the open floor (2.5.0: 1.21); in the room's square 1.5 (1.3): after a dash a second, small
  sweep for the last degrees is more common than before.
- **Standing is no calmer**: the heading moves 1.5 to 2.3° in four seconds of standing (2.5.0: 1.5 to 2.8).
- **Dashes that run their whole 4 s go further**: in the square 6 touches of a wall in 48 runs (2.5.0: none; its dashes ended early instead). Each
  was felt and answered as 2.5.0 answers a wall, and all 48 runs are whole.
- On a floor that holds half as well: the wait is 0.21 s in the middle (2.5.0: 1.55), one wind-up in ten goes 7° the wrong way (18°).
