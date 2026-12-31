# What a sweep costs the wheels, and whether a rolling tyre makes it cheaper

*Session F13 (2026-12-26), flight 4 added the same day (F15). Written by hand from `firmware/scripts/sweep_cost.py` (its numbers: `docs/firmware/figures/sweep-cost-flown.json` and
`sweep-cost-simulated.json`) and `firmware/scripts/rule13.py`; every quarter sweep of flights 1 to 4, no robot. It continues [restless.md](restless.md)
and [upright.md](upright.md).*

## The question

The owner's: the tyre lets go two to four times more easily while it rolls slowly. So let it roll a little during the sweep, to and fro within 1 to
2 cm or on a tiny arc, and the turn costs the reaction wheels less.

## What the flights say

A sweep is taken from the wheels' common speed: the 25-a-second lines from the tick the body turns faster than 30 °/s to the tick it stands again. Its
cost is what A + B changed by, brought to 90°; the rolling is the drive wheel's mean speed within it.

| | sweeps | 90° cost, A + B (middle half) | s | by the tyre's rolling, counts a tick: below 1, 1 to 2.5, 2.5 to 5 |
|---|---|---|---|---|
| flight 1, law 0 | 9 | 113 (101 to 117) | 0.88 | 112, 113, - |
| flight 1, law 1 | 7 | 103 (96 to 111) | 0.84 | 103, 108, 77 |
| flight 2, law 0 (2.4.0) | 23 | 83 (71 to 99) | 0.82 | 101, 83, 68 |
| flight 2, law 1, on a rolling tyre | 8 | 82 (73 to 91) | 0.81 | -, 87, 75 |
| flight 2, law 2, soft | 11 | 123 (112 to 140) | 1.04 | 139, 114, - |
| flight 3, law 0, soft (2.6.1) | 14 | 109 (90 to 117) | 1.06 | 113, 107, - |
| flight 3, law 1, brisk | 18 | **77** (67 to 87) | 0.79 | 89, 80, 65 |
| flight 3's last start, held out | 10 | 75 (63 to 82) | 0.85 | 69, 96, 64 |
| **flight 4, law 1, brisk (2.9.0)** | 28 | **96** (86 to 102) | 0.81 | 96 (26 sweeps), -, - |

Three things follow from flights 1 to 3; the fourth is flight 4's.

1. **Rolling helps, but only from 2.5 counts a tick on** (3 to 7 cm/s): there a sweep costs a fifth to a third less (65 to 77 where it is 80 to 113).
   Between 1 and 2.5 it saves nothing that can be told from the scatter. That is the owner's "two to four times more easily" seen from the wheels: the
   patch lets go sooner, but most of a sweep's cost is rubber sliding, not rubber letting go.
2. **A fast sweep is cheaper than a slow one**: 77 at 132 °/s, 109 to 123 at 84 °/s. Rubber that slides holds less the faster it slides.
3. **The firmware and the model both took a sweep for dearer than it is.** The law's own tyre says 117 for a brisk quarter turn; the model's robots
   paid 103; the robot paid 77. A law that expects 117 winds its wheels up when it need not, and a wind-up is what makes the body go the wrong way first.
4. **A sweep from a standing wheel costs 96, not 77.** Flight 4 turned from standing: 26 of its 28 sweeps rolled less than one count a tick, and cost 96
   (flight 3 in the same column: 89, four sweeps). The 77 was the middle of sweeps that mostly rolled. So **2.9.0 plans a quarter turn 19 of A + B too
   cheap where the robot stands**, a half turn twice that: the wheels are full before the body is round, and that is part of why half turns to the right are
   never clean ([F14-LOG](../../../firmware/history/F14-LOG.md), part 4). The firmware learns the cost from every whole sweep, but begins at 77.

## What was done with it

**The model** (`plant_port.c`, `patch_slides`; `motion.SLIDES` 0.6): a patch that slides at 130 °/s holds 0.6 of what it holds standing, and more the
slower it slides (by the square of the speed). One number, fitted to flight 3 without its last start:

| a quarter sweep costs | flown | the model until F13 | the model now |
|---|---|---|---|
| 2.6.1 brisk (flight 3) | 77 | 103 | 77 |
| 2.6.1 soft (flight 3) | 109 | 123 | 105 |
| 2.4.0 law 0 (flight 2) | 83 | 106 | 82 |
| 2.4.0 law 1, rolling (flight 2) | 82 | 95 | 71 |
| flight 3's last start (nothing fitted to it) | 75 | 103 | 77 |

**The to and fro under the sweep was built and taken out.** The drive wheel was asked forward for the first half of the sweep and back for the second,
at 3, 5 and 8 counts a tick. On 8 robots, 24 runs of hard turns each: clean quarter turns 64, 45, 39, 32 in a hundred (none, 3, 5, 8); the second the
same way 65, 35, 29, 18; the travel after the turn 0.6, 1.2, 2.8, 5.7 cm. The sweep cost 100, 97, 95, 95: asked for 8 counts a tick the wheel reached
2.4. A body that balances on the wheel cannot get it up to speed and back inside 0.8 s, and what it does manage is still rocking while the wheels are
let down. **A tiny arc** (the rolling sweep that is in the firmware and switched off, `rolls_on()`) needs some 1.5 s of rolling before the sweep; it
was not tried again in this session.

**The firmware expects what the robot paid** (CT-27, 2.9.0): the sweep's cost begins at 0.7 of the law's tyre (0.9) and is taken without the 1.05 for
safety; the wind-up begins at 50 units/s (85; F12's gentler wind-up, which was 65 there, tried again on the corrected sensor: 65 gave 82 clean
turns in a hundred where 85 gave 79, 50 gave 84, on 12 robots, and the wait before a turn stayed 0.20 s); the wheels are let down to 10 of A + B (20); the sweep stops in 0.36 s (0.28).

| hard quarter turns, 32 robots no choice was made on (`rule13.py --first 93000`) | clean | the second the same way | after a drive | 4° the wrong way | over 2.0 s |
|---|---|---|---|---|---|
| 2.8.0 | 78 % | 82 % | 72 % | 8 % | 19 % |
| 2.9.0 without the gentler stop | 83 % | 88 % | 77 % | 3 % | 16 % |
| 2.9.0 | **86 %** | **89 %** | **82 %** | 3 % | 13 % |

The aim was 9 of 10. It is reached for the second turn the same way within a point, and missed for the turn right after a drive (8 of 10): there the
wheel still rolls at 10 counts a tick when the turn is asked, and the sweep ends 5° beyond its aim or takes two.

## What is not proven

- **Flight 4 answered the first point below: 96, on the same floor.** The model's tyre (0.6 while it slides) was fitted to flight 3's rolling sweeps and
  is too cheap for a standing one; nothing was changed for it yet.
- That the robot's sweeps cost 77 on another floor, with another tyre pressure or a lower battery. The firmware learns the cost from every whole sweep;
  what F13 changed is where it begins.
- The form of the sliding (the square of the speed, least 0.4): two speeds were flown, 84 and 132 °/s.
- That a rolling tyre cannot help at all: at 2.5 to 5 counts a tick it does, on the robot. What does not work is getting there and back within one
  sweep. A turn made while driving on (a curve that ends where it began) was not built.
- `rule13.py` first counted the last turn before "Come home" with that movement in it (a turn that "took 12 s"); the numbers here are from the corrected
  measure, which leaves such a turn out as every other script does.
