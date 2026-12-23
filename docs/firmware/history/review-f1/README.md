# The studies behind REVIEW-F1

Scripts and results of the [F1 review](../REVIEW-F1.md) (2026-12-18). Simulation only: no robot, and `firmware/` is read, never changed.

The studies run on a copy of `firmware/` and the data pack outside the repository. In the copy, and only there, some constants of the control law can be set from the compiler's command line,
so that one variant can be compared with another without touching the source.

```
python -m pip install ziglang numpy
python docs/firmware/history/review-f1/make_lab.py <empty folder outside the repository>
set F1_LAB=<that folder>                        (PowerShell: $env:F1_LAB = "...")
cd docs/firmware/history/review-f1
python start_window.py 300                      # findings 2, 3, 8: starts held off balance, let go late
python turns.py built "-DBLEED_X=2.0f" q        # finding 4, Q37, Q38: the law as built
python turns.py b395 "-DBURST_COMMON=79.0f" q   # 39.5 for each burst
python turns.py adapt2 "-DBLEED_ADAPT=2.0f" q   # the let-down follows the floor, up to 20 a second
```

For the [proposals](../../../firmware-spec/PROPOSALS-F1.md):

```
python robot_runs.py                            # the robot's three recorded runs of 2026-12-16, from the data pack (needs no copy)
python as_the_robot.py                          # 2.0.0 in simulation, measured the same way
```

For the [review of bench day 2](../BENCH-DAY-2-REVIEW-F1.md): `python wrong_way.py`, the first start with a direction noted the wrong way round.

The Monte Carlo studies use the copy's own `firmware/scripts/monte_carlo.py`, from the copy's folder, with the compiler and the build folder named in the environment:

| Study | Command, after `CC="python -m ziglang cc <flags>"` and `FW_MODEL_BUILD=<a name>` |
|---|---|
| delay (findings 5, 10) | `monte_carlo.py --runs 2000 --first 3000 --delay <ticks>` with `-DSENSOR_LATE=0.8f`, `1.3f`, `1.8f`, `2.8f` |
| weak motors (finding 9) | `monte_carlo.py --runs 2000 --first 20000 [--older-drive]` with `F1_STRENGTH` and `F1_DRIVE_STRENGTH` at 0.94 and 0.88 |
| accelerometer noise (finding 12) | the same with `F1_ACCEL_NOISE` at 100, 300, 1000 (counts; 30 is assumed) |

`trial.c` runs the bootloader's own decision code on the state of bench day 2's image (finding 1): compile it with `boot/bl_decide.c`, `boot/bl_journal.c` and `core/crc.c`, include paths `boot` and `core`.

| File in `results/` | What |
|---|---|
| `delay.json` | 2000 robots for each delay and each setting |
| `start-window.json` | 300 robots for each offset and each lateness of the hands; the variant with a tighter soft-start bound |
| `turns.json` | 20 seeds a case, both drives: as built, 39.5 a burst, catch-up 8, let-down 15, let-down following the floor up to 20 and 30 |
| `weak-motors-and-noise.json` | 2000 robots a case |
| `trial.txt` | what the decision code answers |
| `robot-runs.json` | the recorded runs: how still before the start, free or held, sway, wheels, rocking, place |
| `as-the-robot.json` | 2.0.0 simulated: standing 30 s and 120 s, starts held and let go late, the jolt front to back |
| `wrong-way.json` | the first start with the reaction wheels' motors, their encoders or the drive motor the other way round |

The variant "let-down following the floor" is a sketch made for this review, in `make_lab.py`. It shows the size of the gain; it is not a design, and nothing of it is in `firmware/`.
