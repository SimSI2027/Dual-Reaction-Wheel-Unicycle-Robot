# Bench day 5: log

Running log of bench day 5, 2026-12-20, evening: [BENCH-DAY-4](BENCH-DAY-4.md) again from step 1, with the CoS decisions at its head. Bench mode, the owner alone at the robot. Newest part last. Nothing under `firmware/`
is changed. The full record, with private paths and helpers, is in the owner's private folder.

## Part 0: the decisions, before anything else

CoS decisions given with the session's order (also in [BENCH-DAY-4](BENCH-DAY-4.md) and the [ledger](../development/LEDGER.md), section 4l):

1. **`sensor_filter.py` is advisory only from today.** Firmware 1.0.0 fails the same check and balances fine, so the check is wrong, not the sensor. It is run and logged, it never blocks.
2. **No new gates today.** Safety = the firmware's own stops, "Bench day" on (lean 5°, wheel 40 after 2 s, wheel 60), Space and B. The microphone is not required.
3. **2.0.0 stays on the robot.** After a fall or a stop: look at the recording, say what happened in one line, try again, at most three tries per step. Firmware 1.0.0 goes back only if 2.0.0 cannot stand at all after three tries.

The day's order: write 2.0.0 (the owner's approval and yes), read back, confirm; the switch-on check (battery, timing, nothing moves); the balance point, three holds; standing 3 s, 10 s, 30 s three times; the data runs of
BENCH-DAY-4; then CD-19 (2.0.0's link-loss stop on the robot) and CD-20 (the lines of `.claude/CLAUDE.md`, the owner approves); `compare_firmware.py` on today's 30 s runs against bench day 3's runs of 1.0.0.
