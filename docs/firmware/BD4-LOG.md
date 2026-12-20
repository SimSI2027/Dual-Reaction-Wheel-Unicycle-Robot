# Bench day 4: log

Running log of [BENCH-DAY-4](BENCH-DAY-4.md), 2026-12-20, afternoon. Bench mode, the owner alone at the robot. Newest part last. Nothing under `firmware/` is changed today. The full record, with private paths and
helpers, is in the owner's private folder.

## Part 0: the evening before, the PC's part

- Since the plan's commit b3140b8 nothing changed in `firmware/app`, `core`, `hal`, `boot`, `board` or `link`. Tree clean, nothing unpushed, CI and the privacy check green on af65987.
- `fill_and_build.py`: **GO as far as the PC can tell**, 76,500 bytes, `2f120c54275cbb043b771f1e3a2ea0005c58e72f970ad09250236e0171ac39e1`: the plan's sum. Computed delay 8.1 ms; on the emulated chip with the sensor 8.1 ms late it
  confirmed itself, stood 20 s, took a push (1.7° at most), drove 0.23 m and stopped.
- The write tool of the day (private; bench day 3's with this day's folder and 2.0.0 pinned to the sum above) stays locked until the owner's typed approval. On the simulated chip 40 of 40 tests pass. One needed a change first: the build
  with made-up values that the tool must refuse has a new checksum since F2 changed the sources; that checksum was added to the refused ones.
- The images of the way back (firmware 1.0.0, the stock program) have the checksums of the private notes.
- The app was rebuilt (the exe was older than F2's sentences for reasons 21 and 11). "Open firmware 2.x" on, "Bench day" and recording on, countdown start and test conductor off.
- The robot, listened to over USB for 5 s: firmware 1.0.0, 196 steps a second, lying, wheels still, battery 3.59 V (switched off).
- **`Check-Microphone.ps1`: TOO QUIET**, 3 of 100 at its loudest while the PC spoke the sentence, 10 asked for. A spoken "stop" may not be heard; Space, Esc, the controller's B and the switch are the stops.
- Rehearsed in the simulator (app in demo mode): 2.0.0 on trial, confirmed after half a minute of lying still; three holds of the balance point; a run of 10 s with "Bench day" on and a gentle drive forward and back (time limit, peak 25);
  the 15° turn with "Bench day" off. Found and fixed in the day's helpers (private): the run guide could hold keys but not press the app's turn buttons; it can now, and tries for up to 3 s while the app's gate (settled, wheels below 40,
  run time left) is not yet open. Its first search found an item of the list with the button's name instead of the button.
