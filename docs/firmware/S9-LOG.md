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
