# S12 log: the owner's answers to Q31 to Q34, the heading on a slippery floor, the recording pipeline

Running log of session S12 (2026-12-16 and after) for the **Dual-Reaction-Wheel Unicycle Robot**, newest entry last. Clean-room rules:
[CLEANROOM.md](../firmware-spec/CLEANROOM.md). Branch `cleanroom/fw2-framework`. Software only: no robot, no flashing, no signing key.

## Start

- **Owner's decisions (2026-12-16)**, in [QUESTIONS](../../firmware/QUESTIONS.md): Q31 yes, the wheel-in-the-air start check may also use the gyro alone. Q32 acceptable, a robot held loosely may keep balancing; the bench guide says now how
  to stop it (rule 8). Q33 yes, the lifted robot's 3 s wait while the wheels rest. Q34 yes, the heading hold is to be fixed.
- **The bench program stays as it is** (owner's order). Built before any change: both sums are those of [BENCH-GUIDE](BENCH-GUIDE.md), A2.
- `protocol/recording-format.md` is not on `main` yet (looked at the start).
