# S13 log: the sensor's clock, the values of bench day 1, the way to bench day 2

Running log of session S13 (2026-12-16 and after) for the **Dual-Reaction-Wheel Unicycle Robot**, newest entry last. Clean-room rules:
[CLEANROOM.md](../../firmware-spec/CLEANROOM.md). Branch `cleanroom/fw2-framework`. Software only: no robot, no flashing, no signing key.

## Step 1: the angle sensor's clock (Q35)

- `SENSOR_THIRD_NS` in `hal/stm32f1/wiring.c`: 780 → **900 ns**. Q35 had proposed 840; on the emulated chip that still leaves single bits at 404 kHz. With 900 a bit takes 2.8 × 64 = 180 cycles at least, which is
  2.5 µs (400 kHz) however fast the real chip runs the code. Emulated: 2.78 µs a bit (360 kHz), the shortest 2.69.
- The test's limit is 2.5 µs again (S12 had lowered it to 2.4), and there is one more check: no single bit may be shorter than 2.5 µs.
- Price: 0.04 ms a step. The longest step takes 1.41 ms instead of 1.37; the limit is 2.0.
- Both bench programs built again, same size, new checksums in [BENCH-GUIDE](../BENCH-GUIDE.md).
- `test_target.py`: 85 checks, 0 failed.
- **Corrected in step 2**: the first push of this step broke `test_hal` (its run was still to come). The test let 5 ms pass *after* each step, so its "start delay" was really the time of the bus read. Now its sensor ticks
  every 5 ms like the real one, the delay of a step on time must be under 20 µs (it was 400), and the read has its own limits.

## Step 2: `main` merged, the values of bench day 1 in the board config

- Merged without trouble; three documents had to be joined by hand.
- **Entered in `board_config.h`** as [09-open-points](../../firmware-spec/09-open-points.md) has them: enable level, both direction levels, both reaction-wheel encoder signs, the sensor's two axes and signs, and the drive's two (provisional).
- **Still open, and each one stops a build for the robot**: counts per wheel turn, wheel radius, sensor height, and two new gates:
  - `BOARD_DRIVE_DIRECTION_SEEN`: 1 once, with the motors off, rolling forward counted up. One roll at bench day 1 contradicted the others.
  - `BOARD_IMU_DELAY_US`: the measured delay. Above 10,000 the build is refused.
- The bench programs are now built without the measured values (`FW_BENCH`). With them, "look" would have driven the reaction wheels' enable pin from its start, which at bench day 1 it did not. Their sums are the ones of step 1 and stay when a value is entered.

## Step 3: fill and build

`python firmware/scripts/fill_and_build.py`, for bench day 2. Every value goes in twice, as it was read; `--check` only judges.

- **It refuses** a value out of its range, or two measurements that differ too much: counts and five turns 1 %, diameter 2 mm, height 5 mm, delay 2 ms, the radius from five turns against the one from the diameter 3 %. The delay must be
  0 to 10 ms, with a fit of 60 % and eight pushes, both times (the bench program's own limits). A drive sign of +1 is a NO GO, not a value to enter.
- **The ranges** come from simulation, 100 robots each on both drives: sensor height 50 to 600 mm and 0.05 to 0.8 mm per count all stand (98 to 100 of 100), also when the firmware is told 20 % too much or too little. The balance law hardly uses these two numbers;
  the script stays inside (50 to 400 mm, 0.05 to 0.6 mm).
- **Then it builds one file for the whole chip**: bootloader, "slot A is on trial", firmware. No signing key exists and no program that sends an update over Bluetooth, so this is the way 2.0.0 can get onto the chip: over USB, like the bench program. The file is not
  signed; the bootloader checks its hash at every start and accepts no update over Bluetooth until a key is built in ([07-bootloader](../../firmware-spec/07-bootloader.md), "What this does not protect against").
- **Before it prints the checksum, that file runs on the emulated chip**, on a simulated robot wired after the raw facts of bench day 1, not after `board_config.h`. With made-up sizes it confirmed itself lying down, stood 20 s, took a push (1.4° at most), drove 0.68 m
  forward and stopped: **the values of bench day 1 fit together.** With the drive's direction the other way round it falls after 1.4 s, with a wrong reaction-wheel direction or sensor sign after 0.5 s; the script finds all three.
- `test_fill_and_build.py` (in CI) does this with made-up values; `host_tests.py` now checks each of the 16 guarded values by itself.

## Step 4: the recordings of bench day 1

`new_recording.py` took the three runs of 2026-12-16 in at the first try: nothing wrong found, and the safety rules, replayed, would have stopped none of them (the first run was ended by the app, not by a rule of ours).

**How the real robot compares with the model.** The two 30 s runs are new to the model in use, so this is a real forecast. From the recorded commands alone, half a second ahead (drive and body 0.15 s), RMS error:

| | Reaction wheel A | Reaction wheel B | Turn rate | Drive | Body, front to back |
|---|---|---|---|---|---|
| the two new runs | 0.84 | 0.70 | 1.56 °/s | 8.1 counts | 5.8 °/s |
| older runs that no fit has seen | 1.19 | 1.22 | 4.57 °/s | 8.1 counts | 6.6 °/s |

- **The model describes the robot of bench day 1 as well as the older runs, or better.** The robot has not changed.
- It stood 3.10 to 3.17° sideways, inside the 2.5 to 3.6° that every simulated robot is drawn from.
- This tests the plant only. The robot ran firmware 1.0.0, so nothing here says how 2.0.0 balances it.

**Fitted again with them: "the same"** (errors on unseen runs 1.18, 1.23, 4.28, 8.13, 6.62). The belt's slack comes out at 8.4 counts (was 8.5). The largest change: turning on the spot meets 11 to 23 % more resistance (`kz`, `cz`).

**The new model fails the acceptance tests, narrowly. The one in use passes them all.**

| Test | Limit | Model in use | Fitted again |
|---|---|---|---|
| Front to back with the belt: largest sensitivity of 15 plants | 3.5 | 3.35 | **3.57** |
| M9, 360° on the floor with twice the friction: time, 19 of 20 | 118 s | 113 s | **123 s** |
| M9, the same: error at the end | 2° | 1.1° | **8.6°** (it ran out of time) |
| M9, one burst on that floor: kept | 12° | 12.2° | **11.5°** |
| M19, lifted with a weak drive motor | all stop | all | **1 of 90 runs had fallen just as it was lifted** |

The 200 made-up robots on each drive, the 200 faults and the ten-minute runs pass on both.

- **Not adopted**, because the verdict is "the same"; no limit and no gain was touched.
- **What it means:** standing is not in question. Turning on a floor with much grip is: S12 said it was near its limits, and the better the model gets, the nearer it looks. The first turns on the robot: hard, smooth floor, short ones, 360° last.

## Step 5: the plan for bench day 2, and a fault in our own delay test

**[BENCH-DAY-2](BENCH-DAY-2.md)**: drive direction and wheel size with the battery off, sensor delay, GO or NO GO, 2.0.0 lying down, and only then the first start with spoken levelling and a countdown: 3 s, 10 s, 30 s.

**Found while planning: the bench program's `delay` can call a late sensor GOOD.** It compares the gyro with the wheel's speed alone, which is right only for a body that nothing holds. Simulated, with pushes of bench day 1's size:

| Support | What `delay` says | Its fit |
|---|---|---|
| none | right | 100 % |
| swings at 0.3 to 0.7 Hz | 8 to 17 ms **too early**; 12 ms late was told as -3 ms, "GOOD" | 72 to 99 % |
| bounces at 3 to 11 Hz | the end of its range | 0 to 2 %, as on bench day 1 |

So "free to rock", which 09-open-points asks for, would have made it worse: a wrong answer with a good fit. Nothing was decided with it so far.

- **`scripts/sensor_delay.py`** works the delay out on the PC, from the same pushes in the USB recording, with the support's spring and damping as part of the fit. On 66 made-up bodies, from quite free to 8 Hz: off by 0.4 ms at most, 4 times "no result", and no late sensor
  called good. A body that leaves its support and lands gives no result or the right one. Both in CI.
- `fill_and_build.py` takes the two recordings themselves. What `delay` prints counts no more ([BENCH-GUIDE](../BENCH-GUIDE.md), F13). The bench programs are unchanged, so are their checksums.
- **Could be tried at once, on the owner's PC:** if the USB recordings of bench day 1 were kept, `sensor_delay.py` may find the delay in them. They are not in this repository.

**How 2.0.0 behaves once it is written** (the whole-chip file on the emulated chip): it confirms itself after 30 s with the app connected, and restarts once. Switched on three times without that, it counts as broken; at the fourth the bootloader waits for an update. The bootloader writes 15 bytes
at each such start, so a read-out afterwards is compared with `same_image.py --started`.

## Finish: CI found one more

The job that records, imports and fits a made-up robot failed after step 4. The new recordings changed which runs are held out as judges, and the fit then called a second recording of the same made-up robot "better" (6 to 8 % less error, two judges).
That was chance, and the rule let it through. Looked at for all four ways the held-out runs can fall: the same robot differs by up to 8 % downwards and 20 % upwards, another robot by 38 to 83 %.
**With fewer than four judges "better" now needs 10 %** instead of 3. Stricter only; the verdict on bench day 1 (five judges, "the same") does not change.
