# Bench day 7: log

Running log of bench day 7, 2026-12-21, evening: [BENCH-DAY-7](BENCH-DAY-7.md). Bench mode, the owner alone at the robot. Newest part last. Nothing under `firmware/` is changed.
The full record, with private paths and helpers, is in the owner's private folder.

## CoS decisions given with the order

A clean-room session copies them to `firmware/QUESTIONS.md`.

- **Balance point**: a fixed property of the robot. The stored value is used; no balance-point holds on bench days unless the robot is rebuilt.
- **Q58** (drives of 2 s): accepted for now, bench days use 1 s drives; to be fixed in the next tune.
- **Q59** (the refit's verdict): the fit is judged on all held-out runs with one combined score and a "same" band.
- **Q60** (full turn, 2 of 20 beyond 2° on Linux): a known gap; the rule stays; turns are steps of 90°.

## Part 0: the PC's part, before the robot

- `fill_and_build.py`: GO, 79,360 bytes, SHA-256 `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab`, the plan's sum. `test_pattern.py`: 20 of 20 simulated robots made the pattern, 120 of 120 quarter turns within 5°.
  CI, privacy scan and demo page green on this commit; the nightly campaign red where S25 left it (Q58 to Q60).
- The day's write tool: 2.0.3, and 2.0.2 (the very file written on bench day 6), 1.0.0 and the stock program as ways back. Its tests pass on the simulated chip with the real files.
- The app built again from this commit: the build of this morning did not know 2.0.3's gains yet.
- **The app still wants a balance point no older than 12 hours** and forgets it after that. This morning's (3.6 / 1.1, 4.2 / 1.6, 4.4 / 0.7) counts until shortly after midnight, so none is held today. For later days the app has to change, or the decision above cannot be kept.

## Step 1: 2.0.3 written and confirmed

- The robot lying, switched off (3.6 V), USB in. The sum shown in full and its two ends read aloud. **The owner's flash approval and the yes to this write, typed: "i approve, yes".**
- The write tool read the whole chip first (2.0.2 as it ran), wrote 2.0.3 and read all 256 KB back: **every byte right**, option bytes unchanged, 96 s. The tool is locked again.
- The app: 2.0.3, flags 2, **"Firmware confirmed"**; the first three settings pages are 2.0.3's own.
- **2.0.3 stays on the robot.**
- USB plug out with the switch off, then switched on: nothing moved, 25.1 V.

## Step 2: the test pattern, three times

One hand release each; then the app played it. The checklist was read out before each run and confirmed point by point.

| Run | USB cable | Length | Wheel peak: first 10 s / whole / last 50 s | Rocking, last 50 s: sideways / front to back | Quarter turns over after: 1 left, 2 right, 3 to 6 left |
|---|---|---|---|---|---|
| 1 | **out** | 126 s | 17 / 34 / **7** | 0.05° / 0.17° | 5.2, 7.5, 7.8, 6.3, 6.2, 7.3 s |
| 2 | in | 179 s | 32 / 54 / 13 | 0.13° / 0.18° | not sent, 5.2, 20.3, 15.6, 31.8, 19.4 s |
| 3 | in | 167 s | 22 / 46 / 46 | 0.12° / 0.30° | 17.7, 5.1, 22.9, 18.2, 9.1, 8.2 s |

- **Three of three to their end, no fall, no stop by a rule.** Run 1 is from the app's recording (five lines a second), runs 2 and 3 from the 200 Hz one.
- Run 2: both reaction wheels ran to about -40 together before the first turn, and the app left that turn out ("The reaction wheels must be calm first (below 40)"); it still counted the pattern.
- Run 1: the app's status over Bluetooth has no heading, which the plan had not seen. The owner was asked by voice to watch the last minute: "it kepts its direction".
- The plug was changed only with the switch off; it came out in no run. Longest step 1.52 ms. Switched off at the end, USB out.

## Step 3: the comparison and the data

- In the data pack: `incoming/2026-12-21-d` (run 1) and `-e` (runs 2 and 3), sanitised by the app's own export.
- `pattern_steps.py` now also reads a run that came over Bluetooth, with its heading left open.
- 1.0.0, 2.0.2 and 2.0.3, cable against no cable, real against simulated, and what is next: [BD7-FINDINGS](BD7-FINDINGS.md).
