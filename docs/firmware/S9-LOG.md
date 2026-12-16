# S9 log: sines and cosines, the test campaign, the recording pipeline

Running log of session S9 (2026-12-15 and after) for the **Dual-Reaction-Wheel Unicycle Robot**, newest entry last. Clean-room rules:
[CLEANROOM.md](../firmware-spec/CLEANROOM.md). Branch `cleanroom/fw2-framework`. Software only: no robot, no flashing, no signing key.

## Start

- Baseline on `b5c4dd4`: all host tests, 22 model tests, 74 checks on the emulated chip pass. Monte Carlo: about 50 robots a second on this PC.
- `protocol/recording-format.md` is not on `main` yet: step 3 waits for it.

## Step 0. The three findings of FABLE-S8: fixed

| Finding | Test, failed before | Fix |
|---|---|---|
| 1: the drive's steps of 100 could be climbed without a push | `drive_steps` in `test_bench.c`: refused starts and dry runs, then 600 is refused | `drive_most` goes up in `judge_push()`, after a push that ran with the battery on |
| 2: 500 ms were counted in sensor steps | `slow_steps` in `test_bench_chip.c`: steps of 4.5 to 6.9 ms; before up to 690 ms on | `bench_motor_write()` also looks at the chip's own clock |
| 3: the reset button ended the lockout after a watchdog reset | `by_command` in `test_bench_chip.c` | `bench/main.c` only reads the flag; the chip clears it at power-on |

**A test that tested nothing, found on the way:** the old check "after a watchdog reset no push starts" guessed the confirmation number, but its rhythm reached only 9 of the 90 numbers. It would have passed
without any lockout. The guessing now reaches all 90, and the same loop must start pushes after a normal power-on.

## Step 1. Sines and cosines

- **The plant model was small-angle throughout**, and leaning, pitching and turning did not touch each other. New: `body.py` in the data pack, one rigid body with two spinning
  wheels, derived with Kane's method. Same fitted numbers; for small motions the same model. Energy, turning momentum and Newton's law hold (test `BODY`).
- **The recordings confirm the part that was missing**: pitching with both reaction wheels spinning the same way pushes the body sideways (gyroscopic), with the computed sign and about half
  the computed size ([coupling.md](../research/data-pack/results/coupling.md), 25 runs). The Monte Carlo takes 0.4 to 1.3 times the computed size.
- Python and C version agree to 1e-14 (`PORT`, now with and without the full motion). **Every simulation now uses the full motion** (`world.FULL`).
- **A fault of the old simulation, removed**: a blocked reaction wheel still pushed the body. With the full motion and that fault, M4 failed on three plants; with the wheel
  really blocked all pass, now with reason 4, which the specification expects on the robot.
- Today's firmware on the full model, unchanged: all 23 model tests pass. Standing of 999 robots: belt 996, older drive 994. Two harder scripts are new in `monte_carlo.py`: `mixed` (pushed
  both ways at once, round a curve, pushed in the middle of a turn) 996 / 993, `hard` (pushes twice as hard) 987 / 990.
- **CI failed on step 1, and it was right.** M4 (a blocked reaction wheel stops the run within 1 s) failed there on one plant and passed here; the PCs' last digits differ. Over 2400 noise seeds
  5 runs took up to 1.34 s. Root cause: a body that stands calmly asks little of the blocked wheel, and the law counted only ticks with much asked. It now also adds up what was asked since the
  wheel's last encoder count. 2400 of 2400 within 0.95 s. M4 now runs ten seeds a plant (600 runs).
- **Time.** The worst tick fell from 1.75 to 1.31 ms (estimate, emulated chip), without a change in any result:
  - the sensor's bus: its pins went through function pointers, which took longer than the bits. Now resolved by the compiler: 4.4 -> 2.6 µs a bit, 24,950 -> 14,205 instructions. The test of the
    bus's limits caught a clock 0.02 µs too short at the repeated start on the way; fixed, 1.53 µs is now the least (1.3 allowed).
  - float addition, multiplication and comparison of our own (`soft_float.c`), bit for bit the PC's results: 3.3 million pairs in the host tests, 4000 for each helper on the emulated chip.
- A sine costs 5 µs as a polynomial, 2.4 µs from a table in whole numbers: cost decides nothing here (`scripts/trig_cost.py`).
