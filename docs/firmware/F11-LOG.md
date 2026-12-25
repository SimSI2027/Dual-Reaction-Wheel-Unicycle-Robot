# F11: the wheels' room before a turn

Session F11, 2026-12-25, clean-room mode, unattended, no robot, nothing written to a chip. The owner's order: every turn is one clean movement, also
after a drive and also the second one the same way. Everything here is simulation, on a model that is checked against
[flight 3](history/FLIGHT-3-LOG.md) first; what is not proven is in the last part.

## 1. The model against flight 3

**What "clean" means** (as in the flight's log): a quarter turn that stood within 5° of its aim after at most 2.0 s, in one sweep, and went less than 4°
the wrong way first. **Spent** is how fast the reaction wheels already ran, when the turn was asked, in the direction this sweep takes them (the mean of
both, in the firmware's units; negative = they had room). A turn in whose time "Come home" begins is left out.

`python firmware/scripts/turn_room.py --version 2.6.1 --against --robots 48` (its numbers in `figures/flight-3-against-model.json`): the flown turns of
both recordings, and 2.6.1's own code on 48 simulated robots a pattern, on a floor like the one flown on (3.65 by 1.3 m, hard on all sides, no carpet;
`room.py`'s new room "landing"). The app's pattern "brisk after drives" is in `motion.py` now and counts three times, as it was flown three times.

| Quarter turns, 2.6.1 | Flown | | Simulated | |
|---|---|---|---|---|
| **by the wheels' room** | clean | seconds | clean | seconds |
| room: spent −10 or less | 15 of 18 (83 %) | 1.3 | 850 of 1006 (84 %) | 1.2 |
| near rest: −10 to 10 | 8 of 14 (57 %) | 1.7 | 282 of 648 (44 %) | 2.0 |
| spent 10 to 25 | 1 of 12 (8 %) | 3.4 | 79 of 597 (13 %) | 2.9 |
| spent more than 25 | 0 of 14 | 4.4 | 49 of 655 (7 %) | 2.6 |
| all | 24 of 58 (41 %) | | 1260 of 2906 (43 %) | |
| **by what came before** | | | | |
| right after a drive | 10 of 28 (36 %) | 3.2 | 409 of 1382 (30 %) | 2.7 |
| the second of two the same way | 1 of 15 (7 %) | 4.2 | 198 of 804 (25 %) | 2.2 |
| after a turn the other way | 12 of 14 (86 %) | 1.3 | 621 of 672 (92 %) | 1.2 |

(My count of the flown turns has 58 where the log has 57, and 12 and 14 in the two lower rows where it has 10 and 15: turns at a class's edge and the
last turn of a run. The clean ones are the same.)

**What the model shows.** The flight's main finding, to within a few turns in each row: a turn is clean when the wheels have room and not otherwise;
right after a drive one in three is clean; after a turn the other way nine in ten. The wait before a second turn the same way is 1.28 s flown and 1.28 s
simulated.

**What it cannot show, said plainly.**

- **A bad turn is shorter in the model**: 2.2 to 2.9 s where the robot took 3.4 to 4.4 s. The robot needed a second sweep in every second such turn
  (1.4 to 1.6 sweeps a turn), the model in one of fifteen (1.07). So the model is **too kind to the second turn the same way: 25 % clean where 7 % flew**.
- **Standing is 2.7 times calmer in the model** (`silk.py`, which now counts every stand of a run and no longer only the one before the first move):
  sway 0.54° flown and 0.20° simulated, the heading wanders 3.9° in 4 s and 1.5°, the wheel rocks at 3.0 counts a tick (4.0 cm/s) and 1.1 (1.5 cm/s).
- **Jolt was foretold too low twice**: F10 said 199 for a turn, flight 3 flew 388 (soft) and 512 (brisk); F9 before it had been too low as well.
  Nothing in this session makes the model's jolt trustworthy: 2.7.0's jolt is given against 2.6.1's *in the same model*, never as a number the robot
  will show.
- **A turn asked while the wheel still rolls**: flown at 14.4 counts a tick (0.19 m/s) when the turn after a drive was asked, simulated 9.4: the
  simulated robot gets going sooner and is slower when the 3 s are over.

**The tyre, fitted again** (`python firmware/scripts/fit_flight3.py --write`, [its page](../research/data-pack/results/flights-1-3-fit.md)). Held out
and named before any run of flight 3 was opened: flight 3's last start (`2026-12-25-b`, run 3) and, as in F10, flight 2's run 1, third try. With F10's
numbers the heading 2 s ahead is off by 3.7° standing, 2.8° winding, 23.2° turning and 12.3° driving on the held-out start; fitted to all three flights
3.4, 2.6, 20.3 and 11.4. The seven numbers barely move (the tyre holds 324 deg/s² instead of 334, lets go within 20 counts instead of 16). **Decided:
F10's numbers stay in `motion.py`.** A refit that gains a tenth is no reason to change the robots every earlier figure was made with, and what is wrong
is not a number: on flight 3 the body turned 7 to 12° further than the model's tyre lets it for the same change of the wheels, in turns that were asked
with the drive wheel still rolling. While the wheels wind up the tyre is right where the wheel stands (0.043° of creep a unit flown, 0.052 foretold);
the real robot creeps more only because it rolls while it winds.

**In honesty about the held-out run**: it was named and the fit was run before I looked at it; afterwards the per-turn lists I printed to find the
causes below include its turns. No number of the model was chosen from them.
