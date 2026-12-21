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
