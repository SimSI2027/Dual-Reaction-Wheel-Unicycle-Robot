# S13 log: the sensor's clock, the values of bench day 1, the way to bench day 2

Running log of session S13 (2026-12-16 and after) for the **Dual-Reaction-Wheel Unicycle Robot**, newest entry last. Clean-room rules:
[CLEANROOM.md](../firmware-spec/CLEANROOM.md). Branch `cleanroom/fw2-framework`. Software only: no robot, no flashing, no signing key.

## Step 1: the angle sensor's clock (Q35)

- `SENSOR_THIRD_NS` in `hal/stm32f1/wiring.c`: 780 → **900 ns**. Q35 had proposed 840; on the emulated chip that still leaves single bits at 404 kHz. With 900 a bit takes 2.8 × 64 = 180 cycles at least, which is
  2.5 µs (400 kHz) however fast the real chip runs the code. Emulated: 2.78 µs a bit (360 kHz), the shortest 2.69.
- The test's limit is 2.5 µs again (S12 had lowered it to 2.4), and there is one more check: no single bit may be shorter than 2.5 µs.
- Price: 0.04 ms a step. The longest step takes 1.41 ms instead of 1.37; the limit is 2.0.
- Both bench programs built again, same size, new checksums in [BENCH-GUIDE](BENCH-GUIDE.md).
- `test_target.py`: 85 checks, 0 failed.
- **Corrected in step 2**: the first push of this step broke `test_hal` (its run was still to come). The test let 5 ms pass *after* each step, so its "start delay" was really the time of the bus read. Now its sensor ticks
  every 5 ms like the real one, the delay of a step on time must be under 20 µs (it was 400), and the read has its own limits.

## Step 2: `main` merged, the values of bench day 1 in the board config

- Merged without trouble; three documents had to be joined by hand.
- **Entered in `board_config.h`** as [09-open-points](../firmware-spec/09-open-points.md) has them: enable level, both direction levels, both reaction-wheel encoder signs, the sensor's two axes and signs, and the drive's two (provisional).
- **Still open, and each one stops a build for the robot**: counts per wheel turn, wheel radius, sensor height, and two new gates:
  - `BOARD_DRIVE_DIRECTION_SEEN`: 1 once, with the motors off, rolling forward counted up. One roll at bench day 1 contradicted the others.
  - `BOARD_IMU_DELAY_US`: the measured delay. Above 10,000 the build is refused.
- The bench programs are now built without the measured values (`FW_BENCH`). With them, "look" would have driven the reaction wheels' enable pin from its start, which at bench day 1 it did not. Their sums are the ones of step 1 and stay when a value is entered.
