# S22 log: the comparison for bench day 3, and the app 0.7.0

Running log of session S22 (2026-12-20), newest entry last. Clean-room mode. No robot, no flashing, no release; nothing under `firmware/` changes. The app's safety behaviour (stops, limits, Bench day, countdown) does not change; its existing tests hold it.

## Step 1: 1.0.0 against 2.0.0 (done)

[`compare_firmware.py`](../research/data-pack/scripts/compare_firmware.py) takes exported sessions and says for each firmware: wheel peak (whole run, and later than 2 s), rocking (RMS, sideways and front to back), time to settle, drift (way and turning),
starts that worked and starts refused, and the difference in %. Definitions at the top of the file.

- **Cable**: a run is marked if its note says so or `--cable` names it, and left out as long as the same firmware has free runs. If it has none they are used, and the report says in its first lines what may not be concluded.
- **Chance**: "apart" is said only from three runs of each on, and only if every run of one is better than every run of the other.
- **Bluetooth only**: then both firmwares are read at 5 a second, or the one over USB would show higher peaks just because it is looked at more often.
- **Tried on** the four runs of 19 December (all marked), the 1.0.0 runs before them, and 20 simulated runs of 2.0.0 (`--simulate 20`):

| | 1.0.0, 3 runs without cable or key | 2.0.0, simulated, 20 runs | |
|---|---|---|---|
| Wheel peak | 42 (21 to 49) | 10 (6 to 17) | −76 % |
| Rocking sideways / front to back | 0.14° / 0.47° | 0.09° / 0.30° | −37 % / −37 % |
| Furthest from its place | 5 mm (4 to 23) | 15 mm (8 to 35) | +179 % |
| Starts | 17 of 21 | 20 of 20 | +19 points |

  A simulated robot is no measurement: this shows that the script works and what to look for.
- **A new section in [BENCH-DAY-3](../firmware/BENCH-DAY-3.md#100-against-200)**: after 2.0.0 and once 1.0.0 is back, three runs of 30 s with the cable lifted.
- Tests: `test_compare_firmware.py` (made-up runs with known numbers, 19 December, simulated runs; each of the seven parts passes), also in CI.
- The limit for "settled" was first 0.3°: in simulation that was the ordinary slow sway and the times were chance (0.2 to 30 s). It is 0.5°, and 15 for the wheels.
