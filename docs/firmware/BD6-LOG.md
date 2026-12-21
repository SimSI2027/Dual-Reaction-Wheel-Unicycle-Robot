# Bench day 6: log

Running log of bench day 6, 2026-12-21: [BENCH-DAY-6](BENCH-DAY-6.md). Bench mode, the owner alone at the robot. Newest part last. Nothing under `firmware/` is changed. The full record, with private paths and helpers,
is in the owner's private folder.

## Part 0: the PC's part, before the robot

- `fill_and_build.py`: GO, 78,472 bytes, SHA-256 `acf50b4627fda758ed9af9e0807db3a3b2ea430aa4f21303d74ab91c9f6a85b0`, the plan's sum. `test_pattern.py`: 20 of 20 simulated robots made the pattern, 120 of 120 quarter turns within 5°. CI green.
- **2.0.2 ends in flash page 38; 2.0.0 ended in page 37.** The day's write tool covers one page more, for the way back too, and passes its tests on the simulated chip with the real files.
- **The way back was not where it was thought to be**: the file named 2.0.0 in `build/bench-day-4/` was built again after bench day 5 and has another sum (`42d195b4...`). The true 2.0.0 (`2f120c54...`) was recovered from last night's
  read-out of the chip. For later days: keep a copy of every image that goes onto the robot outside the build folders.
- The app from this commit, settings as the plan says. Arming, the count and the pattern's gate rehearsed in the simulator.
- The app arms only with a balance point measured in the last 12 hours, which the plan does not mention: three holds are needed before the first run.
- **Which wheel is A, from the recordings** (10 runs at 200 Hz): when A speeds up, the body leans to its left and turns to its right; when B does, it leans to its right and turns to its right. So A's axle points forwards and up, and the top
  of wheel A leans to the rear, the top of B to the front. That leaves one question for the eye: tops apart (a V) means A is the rear wheel, tops together (a roof) means A is the front one.

## Step 1: 2.0.2 written and confirmed

- The robot lying, switched off (3.6 V), USB in. **The owner's flash approval, typed: "i approve"; then a separate yes: "yes"** (the sum shown, its two ends read aloud).
- The write tool read the whole chip first (exactly last night's 2.0.0), wrote 2.0.2 and read all 256 KB back: **every byte right**, option bytes unchanged, 95 s.
- The app: 2.0.2 on trial (flags 1026), the confirming restart after about half a minute, connected again: **"Firmware confirmed"** (flags 2). The angle sensor answered at once; last night's hung sensor did not come back.
- No second read-out after the confirmation: it would have been one more reset with USB feeding the board, which is what hung the sensor last night, and the write's own read-back is complete.
- **2.0.2 stays on the robot.** The write tool is locked again.

## Step 2: the wheels, and the switch-on

- **The owner's one look: the tops of the two reaction wheels are closer together than the bottoms, a roof ("^").** With the recordings above that makes **wheel A the front wheel and B the rear one**. S24's drawing (a V, A at the rear) is wrong on both; the brand's mark was right. The drive wheel is in the centre, as drawn.
- Switched on: nothing moved, 25.0 V, longest step 0.95 ms, no late sensor reading.
- Balance point held by hand: 3.6 / 1.1, 4.2 / 1.6, 4.4 / 0.7 (sideways / front to back). The app took it. For the count the guide used 3.0 / 0.6, where the robot stood by itself on bench day 5.

## Step 3: the test pattern, three times

One hand release each; then the app played it. **Three of three made the whole pattern. No fall and no stop by a rule while the motors ran.** These are the first drives and the first turns by angle of the open firmware on the robot.

| Run | Length | Wheel peak: first 10 s / whole / last 50 s | Rocking, last 50 s: sideways / front to back | Quarter turns: 1 left, 2 right, 3 to 6 left | Battery |
|---|---|---|---|---|---|
| 1 | 295 s | 22 / 87 / 30 | 0.13° / 0.35° | +81° (46 s limit), -67° (46 s limit), +89°, +90°, +87°, +89° | 24.9 to 24.7 V |
| 2 | 212 s | 12 / 54 / not at 200 Hz | not at 200 Hz | +91°, -91°, +88°, +88°, then two more | 24.6 V |
| 3 | 199 s | 20 / 73 / 46 | 0.19° / 0.67° | +90°, -87° (46 s limit), +88°, +86°, +91°, +89° | 24.5 to 24.4 V |

- **Run 2 at 200 Hz only for its first 120 s**: the turning robot pulled the USB plug out. The rest is in the app's own recording, five lines a second. The owner thinks the cable drags on the robot; the turns wind it up by a full circle each run.
- After run 2 the robot was silent on both links, switch on, plug in again. Switched off, USB out for 5 s: it came back with no fault recorded. Most likely the plug going in pulsed the board's reset line and left the chip in its ROM loader (motors off); not proven.
- In run 3 the heading crept by 49° in the last 60 s of standing; in run 1 by 8°.
