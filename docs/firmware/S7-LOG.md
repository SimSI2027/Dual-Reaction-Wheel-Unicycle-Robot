# S7 log: the review's fix list

Running log of session S7 (2026-12-15), newest entry last. Clean-room rules: [CLEANROOM.md](../firmware-spec/CLEANROOM.md).
Branch `cleanroom/fw2-framework`. No robot, no connection, no flashing, no signing key. Work list: [REVIEW-S6](REVIEW-S6.md), section 6, in its order.

(The ledger called this session "S6b"; the hands-on bench session that it called S7 comes after it.)

## Start

- The owner's approvals for this session are recorded in [QUESTIONS.md](../../firmware/QUESTIONS.md) (Q23, Q24) and marked in the specification where they act.
- Baseline before any change, on `e3f0946`: all host tests pass, 18 of 18 model tests, margins check passes, 47 checks on the emulated chip pass.
- Monte Carlo to compare with, robots standing of 1000 (robots 0 to 999 / 1000 to 1999): slack 6 to 14 counts 997 / 994, slack 0 to 6 997 / 994, older drive
  987 / 978. One set was run again today: 994, the same robots.
- The rule for M9, M10 and M11 (Q23) is in 08-acceptance from the first commit of this session on, before anything was run by it.

## 1. Bench program (G1, G2, B1, S1): done

- `firmware/bench/`, two builds. "look" has no motor code linked in; "push" gives one motor one confirmed push of at most 500 ms. Neither has a start, a control law, a
  supervisor, key frames or a button; `build_target.py` checks the linked symbols for that. Both build while board values are open, and print each value as the line for `board_config.h`.
- False edges on the sensor's ready line (S3, the hardware half) are counted and give no step. Same code in the firmware.
- The sensor's delay is measured by fitting the body's turning against the wheels' speed. The same fit on the recordings: the old program's gyro is **9.5 ms behind**
  the wheels (22 of 25 runs agree; yaw axis, the roll axis does not give a usable fit). The plant model assumes none sideways. The bench calls up to 10 ms good.
- [BENCH-GUIDE.md](BENCH-GUIDE.md): the day step by step, how the first program gets onto the chip, the check of the backup, the way back.
- **Start with the wheel in the air: SF-21.** 36 simulated starts (9 plants, 2 drive models, 2 noise seeds): all end with reason 11, 0.19 to 2.0 s after the start, drive
  wheel at most 22 counts a tick. Before: up to 1.9 s and 52. Those that take 2 s are the ones where the drive wheel stays still; there SF-14 ends it.
- The limits of SF-21 were chosen on the Monte Carlo sets and recordings, so that no good run is stopped: at 60 deg/s and 30 % four robots of the sets were stopped wrongly, at
  70 deg/s and 20 % none. The limits for the drive wheel in the new tests M14 (25) and M16 (40) were set after seeing first results (22 and 33): they say "never as far as
  SF-5 lets it", they are not from the original specification.

## 3. Reaction wheels that run on (C2), drive wheel without hold: done

Done together with 1, because SF-21 is the same rule while running.

- SF-3 has a third clause: 60 or more for 2 s, counting down below 60. Grabbed while it balances (36 runs): stopped after 1.0 to 3.1 s. Before: not at all in most.
- Lifted while it balances (36 runs): stopped after 0.15 to 2.6 s with reason 3 or 5.
- Recordings (R1): the same five trips at the same times, no new one.
- Two unit tests changed because the new rule stops what they held for 15 s: "71 for 3000 ticks never trips" is now "for 399 ticks", and the drive speed cases of SF-5 start
  from a wheel already at that speed. Nothing that stopped before runs on now.

| Monte Carlo, standing of 1000 | before | now |
|---|---|---|
| slack 6 to 14 | 997 / 994 | 997 / 994 |
| slack 0 to 6 | 997 / 994 | 997 / 994 |
| older drive | 987 / 978 | 987 / 978 (one in each that used to fall, reason 1, is now stopped earlier, reason 5) |

Host tests all pass, 21 model tests, 70 checks on the emulated chip.

## 2. Sensor faults (C3, S2, S3, T2): done

- **Missed samples**: the angles go on turning at the last rate for up to three ticks, and the next sample adds what the rate had changed meanwhile. **False samples**: a gyro reading
  more than 150 °/s from the last good one is refused (`core/sample.c`). The review proposed 300; recorded are at most 39, and a refused true sample costs nothing.
- **10 % rule while running**: more than 20 of the last 200 ticks without a sample, with a refused one, or with a false edge on the ready line = reason 8.
- The count of late ticks in F2 now includes refused samples and false edges; its place in the frame is the same.
- The review's cases, now in the raw data (M17, after a push, both drive models):

| Case | before (review) | now |
|---|---|---|
| 1 of 2 samples missing | 2.2° off, runs on | 0.25° off at most, stopped after 0.20 s |
| 3 of 4 missing | 3.6° off, runs on | 0.24° off at most, stopped after 0.13 s |
| one false sample of 976 °/s (the 5° case) | 5° off, fell in roll | M17 tries 160 to 2000 °/s on each axis: at most 0.15° off, stands on |
| a false edge in every second tick | fell | gives no step; stopped within 0.5 s |

- `test_attitude` asked that missed samples change nothing. It now also asks that a body turning through gaps is followed. The old check stays for a body at rest, where it is right.
- Monte Carlo: 997/994, 997/994, 987/978. No change. All host tests pass, 22 model tests.

## 4. M9, M10, M11 by the approved rule (T1, Q23): done

First result with the code as it was, 20 seeds on each of the two drive models, limits untouched: **all three failed.**

| Case, 95th percentile | limit | before | now |
|---|---|---|---|
| M9 360° on the heavy floor: time, error | 118 s, 2° | 123 s, 2.1° | 114 s, 0.9° |
| M9 360° on the nominal floor: error | 2° | passed | 1.8° |
| M10 `C1`, worst of four cases | 0.1° | 0.130° | 0.08° |
| M11 estimate, worst of four cases | 0.1° | 0.101° | 0.06° |

(90° turns and the 15° burst pass with room. "Passed" = the first run printed failures only.)

Where the errors came from, and what was changed (`core/attitude.c`; the control law is as it was):

- **The roll angle wandered by 0.06°** (gyro noise). Sideways the accelerometer now pulls four times as hard, since the drive wheel does not disturb it there, and what it
  feels of the body's own swing is taken out with the sensor's height, a board value that nothing had used yet.
- **The heading drifted by up to 2° in two minutes**: what the wheel's rolling to and fro does to the heading was taken for gyro bias. Now the two are told apart by a fitted line.
- Tried and dropped: the same swing correction front to back (27 fewer of 6000 robots stood on the older drive model).

The older-drive sets change by ±6 of 1000 with any change at all, so five variants were compared on 6000 other robots each: before 5908, as built 5902 (older drive);
5977 and 5976 (belt). **No real difference.** The balance-point estimate's error halves there (95 %: 0.25° to 0.13°).
- M17 (item 2) then caught a fault of the gap handling: with 1 of 10 samples missing the pitch was 0.6° off, because wheel steps during a missed tick were lost. A sample after a gap
  now stands for the whole gap. Error with 10 % missing: as without any.

| Monte Carlo, standing of 1000 | before S7 | after item 4 |
|---|---|---|
| slack 6 to 14 | 997 / 994 | 997 / 994 |
| slack 0 to 6 | 997 / 994 | 997 / 994 |
| older drive | 987 / 978 | 986 / 974 |
