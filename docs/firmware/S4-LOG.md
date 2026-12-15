# S4 log: attitude filter, control law, hardware layer, update protocol

Running log of session S4 (from 2026-12-14, night), newest entry last. Clean-room rules: [CLEANROOM.md](../firmware-spec/CLEANROOM.md).
Branch `cleanroom/fw2-framework`. No robot, no connection, no flashing, no signing key.

## Start

- Same clone as S2 and S3: no `.local/`; the only ignored folder is `firmware/build/`. Tools (zig, numpy, unicorn) live outside the clone.
- Baseline before any change: all host tests pass; model tests 4 pass, 11 pending.
- Owner's decisions for this session: Q19 yes (a trial firmware may confirm itself without the EEPROM); Q18 to be decided from data.

## Step 1: attitude filter (T5, done)

- `core/attitude.c`: one state, the direction "up" seen from the body, turned by the gyro and pulled slowly by the accelerometer, so
  no singular pose. The drive wheel's acceleration is taken out of the accelerometer with the wheel's own encoder. Gyro bias from any
  second in which nothing moved; roll and pitch bias also tracked while running.
- **M12 passes: 0.19° while the drive wheel changes speed, against 2.21° for the stand-in (limit 0.3°)**; 0.00° at rest.
- `test_attitude` (72,107 checks): all 24 mountings of the chip, lying and upright, round through pitch 180°, 0.1° after 2 s at rest,
  heading drift under 2° a minute, wheel size 40 % wrong still within 0.3°.
- On the recordings (test ATT, 24 runs of 8 s or more, real gyro and encoder): median RMS difference from the old sensor program
  0.15° roll, 0.17° pitch; worst run 0.31° and 0.48°. The old program is no exact truth: in u10-10 its pitch moves 1.5° against its own
  gyro while the robot drives. The recordings hold no accelerometer, so that part is made from the recorded angles.
- **Found**: the gyro sits on a body that reads 3° sideways, so a turn shows up in the pitch gyro (recordings: -0.0465 of the turn rate, the
  sine of 2.7°). The simulated sensor left that out; `world.py` now has it. The filter gives the control law angle rates freed of it.
- **Changed interface** (`modules.h`): `attitude_update` gets the drive encoder; `attitude_configure` the sensor's axes and the size of
  an encoder count (O5, O6, from `board_config.h`); `attitude_t` also has the angles and their rates as floats.
- **Changed test** M12: it now gives the firmware the encoder counts that belong to the scripted acceleration (it used to say the wheel
  stands still while it accelerates). Criterion unchanged. With a control law it also compares the angles in the closed loop.
- **Plant in C** (`tests/model/plant_port.c`, AT-2): the same plant about 40 times faster, for the Monte Carlo runs. Test PORT compares it
  with the data pack's Python plant, with equal noise, pushes and faults: largest difference 1e-15.
- Host builds no longer fuse multiply-adds: the robot has none, and a rounding residue made the two plants differ.
