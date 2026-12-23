# S22 log: the comparison for bench day 3, and the app 0.7.0

Running log of session S22 (2026-12-20), newest entry last. Clean-room mode. No robot, no flashing, no release; nothing under `firmware/` changes. The app's safety behaviour (stops, limits, Bench day, countdown) does not change; its existing tests hold it.

## Step 1: 1.0.0 against 2.0.0 (done)

[`compare_firmware.py`](../../research/data-pack/scripts/compare_firmware.py) takes exported sessions and says for each firmware: wheel peak (whole run, and later than 2 s), rocking (RMS, sideways and front to back), time to settle, drift (way and turning),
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
- **A new section in [BENCH-DAY-3](../../firmware/history/BENCH-DAY-3.md#100-against-200)**: after 2.0.0 and once 1.0.0 is back, three runs of 30 s with the cable lifted.
- Tests: `test_compare_firmware.py` (made-up runs with known numbers, 19 December, simulated runs; each of the seven parts passes), also in CI.
- The limit for "settled" was first 0.3°: in simulation that was the ordinary slow sway and the times were chance (0.2 to 30 s). It is 0.5°, and 15 for the wheels.

## Step 2, B1: the robot on the Drive page (done)

![A run, simulated](../../design/screens/drive-run-light.png)

- **The picture** (`RobotPicture`): the Robot page's drawing, small, without names, at the top of the Drive page. Under it the three axes in their colours: lean sideways, lean front to back, A + B for turning, each with its push as a
  number and a bar. A run can only be watched here, because leaving the page ends it.
- **The run's time** fills beside it: "0:12 of 0:30", "Stops by itself at 0:30." (`RunTime`, tested). The bar in the run card that emptied is gone. The limit itself is where it was, in the safety controller.
- **STOP, then the arm state, then the time** in the side column: STOP stays first and does not move. The arm card came from the top of the wide column, with the same buttons and bindings.
- Nothing that is sent changed, and no code under `Core/Safety`. One existing test was changed: the time bar's name for screen readers is now on the page ("Run time"), no longer in the run card ("Run time left").
- Looked at in light 100 %, light 200 %, dark 100 % and contrast 200 %: the page scrolls at 960 × 640, STOP stays.
- **How the pictures are made in clean-room mode**: the guard allows nothing in the local build folder, so the app is built a second time into `build/app` (`dotnet build -c Release -p:ArtifactsPath=…`) and run from there with `--screenshots`
  (demo mode, throw-away settings). Nothing of the local folder is read or started.

## Step 2, C1 (D2): controls in ink (done)

- Buttons, toggles, radio buttons, the selected page, pressed keys and the direction pad are ink in light and dark (`InkAccent`, called by `ThemeController`). The Windows accent colour is no longer read there, also when it changes while the app is open.
- **High contrast is left as it was.** The plan asked for ink there too. The control library fills its controls from the contrast theme itself, so our label colour on its fill could have been unreadable in some themes. Switching to a contrast
  theme takes every ink resource out first.
- Tests: labels on ink at least 4.5 : 1, at rest, under the pointer and pressed; ink on a card at least 3 : 1; nothing of it left behind for a contrast theme. Looked at in all three themes. Not tried: a real contrast theme switched on by hand.

## Step 2, B3: the Firmware page (done)

![A simulated 2.0.0 on trial](../../design/screens/firmware-trial-dark.png)

- "Open firmware" became **Firmware**. It is in the menu for every robot that said which program it runs, no longer only with the experimental support on. What is experimental on it (reports, timing, drive belt) still needs the setting.
- **Safety rules as sentences with their numbers**, from the same table the app's limits use (`FirmwareInfo`). The spec's heading was "Safety rules it reports"; no firmware reports them, so the page says they are known from the version.
  For an unknown version every line says "Not reported" and shows no number.
- **Slot, checksum, the other slot**: no firmware reports them, so the page says so. No Copy button without a checksum.
- The page's only button is still Set for a belt value, through the safety controller. New test: no save, no update, no other request. `OpenFirmwareUiTests` was changed where it held the old menu name and condition; its belt and turn
  tests are as they were.

## Step 2, B5: Recordings (done)

![A simulated run being played](../../design/screens/recordings-run-dark.png)

- `RecordingStory` and `RecordingTimeline` (Core) read a recording; `RunTimeline` draws it. Checked against the two public sessions: 0.7 s "Reaction wheel too fast", 30.0 and 30.0 s "time limit" (16 Dec); 3.0, 3.0, 10.0 and 30.0 s "time limit" (19 Dec).
- The recorder and the format are unchanged: old recordings get their line too.
- **Not true at first**: "time limit; its firmware: it leaned more than 15°" read as if the firmware had ended the run. It fell after the stop. Now it says what the firmware *reported*, and the guide says the order is not known.
- The list is read in the background, each file once, and passes over the readings, which are most of a file.
- A replay still never sends: `ReplayTests` and the profile "monitor only" are unchanged; the new control and the page's model do not know the safety controller (new test).

## Step 2, B2: the first screen (done)

![Not connected, simulated](../../design/screens/connect-dark.png)

- `ConnectPanel` takes the Dashboard's place while there is nothing to show. What was there before (picker, scanning, Bluetooth off) moved into it; reconnecting and lost stay on the Dashboard, above the last readings.
- `ConnectSteps` reads the phase, the first status line and whether the program was read. It starts nothing.
- **Corrected**: "nothing is sent until you arm" (not true for the unicycle's calm settings) is now "nothing that moves it is sent until you arm".
- New setting `LastRobot`: name, type, day. `ConnectTests` holds that no address goes in and that the drive policy is the same before and after. `UxTests.The_first_screen_offers_the_demo` reads the new file; what it asks is the same.
- The render of the robot (half of C5) is here already.
- The clean-room guard stopped one command because the text of these notes held its search word; no search was meant or made.

## Step 2, C4 and C5: Settings, About, the renders (done)

![Experimental settings, simulated](../../design/screens/settings-experimental-light.png)

- What was tried is written from the ledger and the recording of 19 December: "Bench day" was on in all four runs on the unicycle, and none reached its limits; its stops were seen in the simulator only. The test conductor's line says that
  the spoken "stop" was not heard on that day.
- The renders (0.34 MB) come from `model/export/app`, the same files as in the repository. A contrast theme leaves them out and shows the mark.
- **Not done**: switches that go off by themselves at the next start (SCREENS, Settings, 3). It would take "Bench day" off somebody who counts on it.
- `BenchDayUiTests` looks for the shared limit sentence where it now lives; what it asks is the same.
- Looked at in light, dark and a contrast theme.

## Step 2, B6: the countdown's bar, and the run after "Go!" (done)

![After Go, simulated](../../design/screens/countdown-run-light.png)

- `CountdownWord` shows what the voice says. The test runs the real count (`CountdownStart`) on a virtual clock and compares the bar with its words: 3/3, 2/3, 1/3, gone at "Go!".
- Nothing in `BalanceControl.Core` was changed for it. All countdown tests pass as they were.

## Step 2, B7: the test conductor (done)

![A hold is waited for, simulated](../../design/screens/conductor-hold-light.png)

- The scripts' spoken texts were shortened to twelve words (33 sentences, most of them in several scripts); what fell out is in the small print, and the question of bench B3 became a step of its own ("If LEFT was not on your left, end the day here").
  **For the owner**: read bench B, E and F once before they are used; they were reworded, not tried at the robot.
- The order for the countdown still names the key: an existing countdown test holds that, and it was the text that changed, not the test.
- First version at 200 % text: the picture took the room and the instruction was cut. Now the picture goes first.
- The conductor still gets the state and the stop, nothing else; the existing tests for that pass unchanged.

## Step 2, B4 (c): where it was when it stopped (done)

![The app stopped it for its lean, simulated](../../design/screens/last-run-lean-light.png)

- The first version kept the last reading *during* the run. The screenshot gave it away: "the app stopped it, 10.0° away" beside "sideways +0.2°". The reading that trips a limit is the one that ends the run; it is kept now,
  and a test holds it. When no reading came with the stop (a lost link), the last one stands in, and the card says
  "the last reading that arrived before it stopped", not where the robot was.

## Step 2, B4 (e): the robot from behind (done)

![The same robot from behind, simulated](../../design/screens/robot-behind-light.png)

- A switch in Settings, not on the Robot page: that page has no button, and a test holds it.
- Found on the way, in the front view as well: a robot lying towards the viewer was drawn over the caption. The picture now moves over and shrinks as far as needed; a test draws eight ways of standing and lying from
  both sides and compares the drawing's bounds with its place.
- After a lost link the last reading looks fresh for a moment, so the card claimed to know where the robot was. Who ended the run decides the words now.
- B4 (a), (b) and (d) wait for the bench day and for firmware that reports it.

## Step 2, C3: charts by axis (done)

![The charts in axis colours, simulated](../../design/screens/telemetry-axes-light.png)

- The trace of wheel B was a thin grey line; it has its axis' colour now and is dashed, so the two are told apart without colour too. The trends on the dashboard and beside the wheels follow the same rule, and the lean
  gauge's robot is the roll blue. C2 (the icon) was done in S19 and only lacked its mark in the plan.

## Step 2, C7: words (done for the pages)

- All visible strings were listed and read against the voice table (about 350 in the pages, and those in the app's code). Twelve places changed; the list is in the commit message. README and the guides follow the new pages,
  and the pictures in `docs/screenshots/` were taken again.
- Left as they are: the messages of the safety controller ("Garbled telemetry packet", "Stop not confirmed"), because existing safety tests hold them and this session was not to touch that code.
- C6 waits for measured sizes.

## Step 2, C6: measured sizes (done)

![The robot with the measured wheel](../../../model/renders/robot-axes-light.png)

- C7 above says that C6 waits. It did not have to: bench day 2 measured the drive wheel (66 and 66 mm across) and the sensor's height (165 and 165 mm, perhaps to the chip beside it). Both are in `model/dimensions.json` now,
  the wheel also in the app's drawing, and all renders were made again with Blender.
- The plate stayed at its assumed height, so the fork under it is longer than before. Plate, reaction wheels and board are still guesses: a tape measure on the next bench day settles them.

## Finish

- 1019 C# and 619 Python tests pass, ruff is clean; pictures looked at in light, dark and a contrast theme, the larger views also at 200 %.
- Nothing under `firmware/`, `Core/Safety`, `Core/Protocol`, `Core/Devices` or in the Bluetooth layer differs from the end of S21. No robot was connected, nothing was flashed, nothing released.
- What is left for 0.7.0: [ledger](../LEDGER.md), section 4h.
