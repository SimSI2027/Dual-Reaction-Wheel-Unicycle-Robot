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
