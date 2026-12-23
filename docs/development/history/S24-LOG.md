# S24 log: faster CI, the robot as it is, replay, the demo page

Running log of session S24 (2026-12-21), newest entry last. Clean-room mode. No robot, no flashing, no release, nothing under `firmware/` changed.

The order: (1) record two decisions; (2) quick checks on every push in under 10 minutes, the long campaign nightly and on demand; (3) the robot's model like the real robot without shrouds,
rendered on the graphics card, in the app's Robot view; (4) replay of any recording on the Robot view; (5) a public demo page on GitHub Pages (the owner approved publishing it).

**If this session is restarted: go on after the last entry below.**

## Step 1: decisions recorded

- **"Calibrate zero" is accepted at 0.15°** (CoS decision, 2026-12-21). It answers Q57. Entered in [08-acceptance](../../firmware-spec/08-acceptance.md) (M10) and [03-control](../../firmware-spec/03-control.md) (CT-15).
  The row of Q57 in `firmware/QUESTIONS.md` still says "open": this session may not edit `firmware/`; the next firmware session closes it. No test changes: it was judged at 0.15° already (CD-29).
- **The automatic test pattern is in the rules** of `.claude/CLAUDE.md`: one hand release, the one fixed pattern, and Space, Esc, B and every stop end it at once.

## Step 2: faster CI

- **On every push and pull request** (`ci.yml`): the app's build, tests and coverage; the toolkit on three Pythons; the firmware's unit tests and replay R1 under the sanitizers with gcc and clang;
  bootloader and firmware linked for the chip; the stability margins and the delay budget. **Privacy** (`privacy.yml`) is untouched: every push, every pull request, every branch and tag.
- **Every night at 02:23 UTC and on demand** (`campaign.yml`, `gh workflow run campaign.yml`): everything else that was in `ci.yml`, step for step the same: the model tests M1 to M21, R7 and R8, the simulated robots,
  faults, soak, refit, emulated chip and its campaigns. Nothing was dropped.
- **What this costs**: a push no longer says whether the robot still balances. After a change under `firmware/` and before a release the campaign is run by hand.
- **Before**: 30.4 min for the last green push (`4d3519d`), 20 to 35 min for the ones before it. The longest job was the emulated chip's campaigns, 30.3 min.
- **After**: CI on `efc0f37` took **1 min 40 s**, Privacy 41 s.

## Step 3: the robot as it is

- **[`dimensions.json`](../../../model/dimensions.json) and [`build_robot.py`](../../../model/build_robot.py)**: plate 182 x 181 mm with four cut corners and holes; two clear reaction wheels 157 mm across in a symmetric V (30 degrees), each with its motor at the hub, bolts in
  the rim and a strip of tape that shows it turning; the 66 mm wheel driven by a belt from a white pulley; the board on top. No shrouds. Pulleys, battery, screws and board are guesses and marked so. Not used by the firmware.
- **Finding: the older documents had the V upside down.** `hardware.md` says 30 degrees "from the robot's documents", and every picture had the tops together, like a roof. The order says V. All pictures and the wheel display follow the order;
  **the brand's mark still leans like a roof: the owner decides.**
- **Which wheel is where, and which way it turns**, follows from the plant model's signs (A minus B pushes the body to its left, A plus B turns it to its right): A behind, B in front, a positive reading a positive turn about an axle that
  points inwards and up. Not looked up on the robot: one look on the next bench day settles it. **Settled on bench day 6 (2026-12-21): a roof, A in front, B behind. The V was wrong; the pictures were made again.**
- **Finding: the app drew a sideways lean to the wrong side.** Plus is to the robot's left (`body.py`, `CountdownStart`, whose words were right on the bench days); the picture showed it to the right. Turned round, with its test.
- **Rendered** with Cycles and OptiX on the RTX 4090: two heroes and two with the axes (1600 x 1200, 512 samples), a turntable of 120 frames with the wheels turning, the app's two pictures, `robot.glb` (0.95 MB). Looked at.
- **In the app**: `RobotModel` reads the glTF, `RobotScene.Solid` puts it between the floor and the arrows, through the same camera. Real wheel speed: a reading of 1 is 0.977 turns a second (4096 counts a turn, claimed), the drive wheel 3117 counts a turn
  (measured by hand). Marks that go further than 5 degrees in one picture are drawn up to ten times along their way, so a fast wheel is a ring and does not seem to stand still or turn back.
- **Tests**: the model's hubs, axles and radius against `RobotShape`; it stays inside its picture standing and lying; sharp when slow, smeared when fast; app 218 passed, core 860 passed.

- **The campaign on demand** (run 50816008136, started by hand on `efc0f37`): all six jobs passed.

## Step 4: replay in the app

- **[`RunTrack`](../../../app/src/BalanceControl.Core/Recording/RunTrack.cs)** reads this app's recordings, the toolkit's, the 200 Hz recordings over USB and exported runs, and answers for any moment: leans, heading, how far each wheel has turned and how fast.
- **On the Robot page**: the picture leans and its three wheels turn as they did; the charts stand beside it, in place of the three cards, and show the same moment. Play, hold, 5 s back or ahead, click or drag in the charts, one run or everything, at 1, 1/2, 1/10 or 2 times
  the speed. The 120 s run of 20 December is built in; "On the Robot page" in the list of recordings opens any other.
- **Safety**: the page still has no button and no way to send; the replay has no robot in it, is refused beside a real one and ends when one is connected. The pill says "Recorded, not live".
- **Changed after looking at the pictures**: the charts were under the picture and could not be seen with it; the page said "No data" and "no heading" during a replay that has both; the axis began with "-0 s"; at the default window the play buttons were cut off. Dark, light, the contrast theme and the smallest window were looked at.
- **Tests**: core 869, the app's UI 222, toolkit 619 passed; ruff clean.

## Step 5: the demo page

- **The robot in the page is the firmware**: its C files and the fitted plant, unchanged, compiled to WebAssembly with zig (70 KB). One run of 60 s in the firmware's own harness and in the page: 12,000 steps, motors on and off in the same steps, motor commands and heading identical.
  Ten robots driven forward and back for 3 s, turned by 90° and pushed: ten still stand; the turns end at 88° to 91°.
- **The page**: drive with buttons, arrow keys or touch; quarter turns; a push; stand it up again, with the reason of the stop in words; live plots of pitch, roll, yaw and the three wheels; three real runs from the data pack (120 s stand, 30 s driven by hand, one that fell) with seek.
  Dark and light, phone, reduced motion (it waits for "Start"). It says what is simulated, measured and guessed.
- **Tried in a browser** by `web/look.mjs`: no errors, nothing loaded from elsewhere, 145 pictures a second on this PC.
- **Published by [`pages.yml`](../../../.github/workflows/pages.yml)** from `main`, after the build, the comparison with the firmware and the browser test passed. No built file is in the repository.
- **Found on the build server**: on Linux the page's robot and the harness did not agree (heading up to 9° apart), on Windows they agree to the last digit. The cause is the maths library: one rounding step (2e-16) in `sin`, `cos` or `exp` gives the same picture on this PC
  (`same stops, 3.9 to 7.4°`). A robot on a slipping tyre does not forgive a digit after nine seconds. So the step-by-step comparison runs on a Windows runner with zig, where both sides share one library; it was not loosened. The page's own robot is the same everywhere.
- **Also**: node hung when a script left with `process.exit` while WebAssembly was still being compiled (Linux); it now ends by itself.

## Finish

- **Demo page**: <https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>, published from `426afc2`; tried at that address with `web/look.mjs`: all of it works, no errors, nothing loaded from elsewhere.
- **CI on every push**: 30 min 26 s before; after: 1 min 40 s (`efc0f37`), 2 min 51 s (`426afc2`). Privacy under a minute. The demo page's own run, only when its sources change: 3 min 27 s.
- **Open**: Q57's row in `firmware/QUESTIONS.md`; one look at the robot (is A the rear wheel, do the wheels stand in a V); the brand's mark, whose wheels lean like a roof (the owner's). The app is not released.
