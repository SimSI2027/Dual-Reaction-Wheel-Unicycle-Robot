# S5 log: belt slack, smooth push, the owner's decisions

Running log of session S5 (2026-12-15), newest entry last. Clean-room rules: [CLEANROOM.md](../firmware-spec/CLEANROOM.md).
Branch `cleanroom/fw2-framework`. No robot, no connection, no flashing, no signing key.

## Start

- Baseline before any change: all host tests pass, model tests 16 pass and M6 not met, 189 of the first 200 Monte Carlo robots stand.
- Owner's observation on the real robot: the drive belt has slack; when the drive motor kicks in, the push comes too late and too hard.

## Step 0: the owner's decisions built in (done)

| Decision | Built |
|---|---|
| Q22: at rest = the average drive speed over any 1 s stays within 1.5 | CT-9 and M6, marked. Test M6 now passes: at most 0.89. It also watches for 12 s after the rest begins (was 4 s). The "not met" status is gone from the test runner: nothing uses it any more |
| Q21: the drive command's sign follows the recordings | HW-5 corrected, marked. The code was built that way; only its comments change |
| 37.5 per burst, 45 °/s, drive ramp 10 are the defaults | CT-9 and CT-12, marked |
