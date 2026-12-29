# F23: the algorithm

Clean-room mode, unattended, the night of 2026-12-28; no robot, nothing flashed; one agent. The owner's order: one algorithm from physics and mathematics in place of
hand-set rules; every claim with a proof others can run. The algorithm itself is in [ALGORITHM.md](../ALGORITHM.md); the proof is `python scripts/verify_algorithm.py`.
**Simulated and flown are kept apart in every line below.**

## The owner's approvals of this order (word for word)

> I APPROVE, write it down as such: the robot may change its own numbers in flight, RAM only, each within 30 % of the computed value, in lab runs, and keeps what won
> until power-off. One new frame may send such numbers, bounded, in lab patterns only. In lab runs falls may be 10 in 100 in simulation. Sacred stay: Space stops it,
> fallen means motors off, the wheel-speed and battery stops exist.

## What counts as good, written down before any fit was looked at (20:55)

1. **Prediction.** On runs the model was not fitted to (every third run of each session of the tight belt is held out, by the run's number: run % 3 == 0), started from
   the same measured state and driven by the recorded commands, its error after 0.2 s and after 0.5 s is smaller than today's model's (the data pack's plant as
   `f20.py` flies it: tight belt, cone tyre) on every axis: roll, pitch, heading, drive wheel, A - B, A + B.
2. **Jagged seconds.** Flown: 2.9.4 9 %, 3.0.0 41 %, 3.1.1 25 % of the standing seconds. The three firmwares, played on the new model, come out in that order
   and near that size.
3. If it cannot by the end of part 1 (3 hours): say so, go on with the best model, and let the robot's lab correct it.

## Log

- 20:48 begun. Read the order, CLAUDE.md, the ledger, ALGORITHM-START, F20, F22, flight 8's log, the clean-room rules, the data pack's model.
