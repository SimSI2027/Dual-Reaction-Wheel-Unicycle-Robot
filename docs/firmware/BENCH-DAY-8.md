# Bench day 8: the data day

*Corrected on 2026-12-23 (F6, on the owner's word): there is no game controller. The stop at the robot is Space on the wireless keyboard, and it was on the day. Three lines said "B on the controller".*

**Made on 2026-12-23, ended after run 3: [log](history/BD8-LOG.md).** Its approvals are used up.

Rewritten short in F5 (2026-12-23) for open firmware **2.1.1** ([F5-LOG](F5-LOG.md)). The long page it replaces: this file in commit `f00cd1d`.
What each run is for and how the fit uses it: [DATA-DAY](DATA-DAY.md). Everything you type today: [APPROVALS-DAY-8](APPROVALS-DAY-8.md).

**One write, a link check lying down, one first turn, then four runs in order of value. You can stop after any of them: what was made is kept.**
About 70 minutes of your time, two hours at most. You = the owner, alone at the robot. PC = the bench session.

## The rules of the day

- **A bad turn, a fall, or a stop by a rule of the app or the firmware is data.** Let it fall, tell the PC what you saw, and the day goes on with the next run.
- **The day ends only if** something moved that should not have (a wheel that ran with the motors off, a start nobody asked for), **or a stop did not stop**
  (B, Space, Esc or the firmware's own). Then: switch off, nothing more today.
- The power switch is the only sure stop. Never catch the robot: step back and let it fall onto its mat. Stand clear of the reaction wheels.
- No USB cable in any run: the plug is changed only with the switch off, and it is out before the first start. No balance-point holds: the app keeps the stored one.
- Every run is armed by the checklist, point by point, and started by one hand release, as always. **Space on the wireless keyboard in your hand** is your stop at the robot.
- **Between runs the PC says one line and goes on** (`python firmware/scripts/run_line.py <the app's recordings folder> --last`: how long, what ended it, turns
  made, starts a turn, heading in the drives, fastest wheel, fastest turning, frames lost, what the firmware learned). Nothing is judged between runs.
  **The analysis comes after the last run.**
- "Lying" means on its back, the end with the control board down, all three wheels free. Forward is away from the board's end.

## What you will see that is new

| | What it looks like |
|---|---|
| A turn | both reaction wheels run up together for 1 to 2 s (to 62 to 76 each) while the body creeps some 10° the wrong way; then it sweeps round in about a second, at up to about 150°/s; it goes **past** where it was to stop by about 15° (30° at most) and comes back slowly while the wheels run down; the last degrees are slow |
| A drive | it leans a little before it rolls, starts and stops softly; 2 s forward or back is some 20 to 30 cm; the heading may swing by a few degrees (2° in the middle of the simulated robots, 15° in one of twenty) |
| Standing after a drive or a turn | the wheels come to rest within ten seconds |

In simulation ([F5-LOG](F5-LOG.md)): 48 of 48 robots play the data day's pattern to its end, in 160 s (190 s at most) of the 420 s it may take.

## The file

| File | Bytes | SHA-256 |
|---|---|---|
| **2.1.1** for the whole chip, `build/bench-day-6/open-firmware-2.1.1-whole-chip.bin`, as it comes out of `fill_and_build.py` | 91,128 | `9e0630bda84bc7b962d1e4a84d54effd1e354f770b9de22cd7aceb0944c3f98d` |
| 2.0.3 (on the robot now), to go back to | 79,360 | `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab` |

The sum holds for the commit this page is in. After any later change under `firmware/` the sum that `fill_and_build.py` prints on the day is the one to read out.

## Before you come (the PC alone)

`python firmware/scripts/fill_and_build.py` says GO with the sum above; the app is built from this commit (`.\scripts\build.ps1 -Test`); settings: "Open firmware
2.x" on, "Fast data without the cable" on, supervised verification on, recording on, sounds on, *Start by itself* off, "Bench day" off; the wireless keyboard is at the robot.

## The day

| | You | You see | Min |
|---|---|---|---|
| **1. Write 2.1.1** | Robot lying, **switched off**, USB in. Type the two approvals of the write ([APPROVALS-DAY-8](APPROVALS-DAY-8.md), 1 and 2); the PC reads the chip, reads out the sum, you type the third line; do not touch reset or the plug until the app no longer says "on trial". Then switch on, hands off for 20 s. Then **switch off and pull the plug at the robot** | Nothing moves. The app's fourth settings page says 2.1.1; the first three read 720 900 600 100 10, 620 560 200 250 300 and 60 20 10 90 25, as with 2.0.3; battery at least 23.5 V. Anything else (another sum, NO GO, something moves, other gains): nothing more today | 15 |
| **2. The spot, the link, B, the beeps** | Still switched off: carry robot and mat to the larger hard floor, two metres clear all round; the same spot all day. Tell the PC which floor and how far from the PC. Switch on, lying. The PC arms (checklist); press **B** once; listen to "Play end beeps" | "Fast data arrives", 50 of 50 a second (25 is good enough; without it the day goes on with five lines a second); B disarms within a second; three short beeps, a long tone, a low double buzz | 10 |
| **3. One first turn** | Run limit 60 s, no pattern. Hold it up, let go on "GO". It stands 10 s, the PC presses "90° left" once, it stands until the beeps at 57 to 59 s and falls at the long tone | The first sweep on the real robot, as in the table above. Whatever it does: tell the PC in a sentence | 5 |
| **4. Run 1: the data day's pattern, cold** | Type approval 5 at the PC and its sentence in the app. One hand release. Up to 420 s: stand 20 s; 90° left, 90° right; forward 2 s, back 2 s; 45° left and right, 15° left and right; forward 1 s, back 1 s; 90° left twice, right twice; forward 2 s, back 2 s; stand 60 s; beeps, long tone, it falls | Everything the model has never seen, once, with a cold drive motor: about three minutes of moving | 9 |
| **5. Run 2: the same, straight after** | Start it again within two minutes, the robot left switched on | The same with a warm motor and a floor the firmware has learned: turns should be surer than in run 1 | 8 |
| **6. Run 3: the same, third** | As run 2 | How much one run differs from the next | 8 |
| **7. Run 4: the old pattern, once** | "Play the test pattern by itself" on (the pattern of bench days 6 and 7; approved since 2026-12-21). One hand release | Stand 10 s, forward 1 s, back 1 s, 90° left, 90° right, four times 90° left, stand 60 s: the run that compares 2.1.1 with 2.0.3 and 1.0.0 | 8 |
| **After** | Switch off. Say which firmware stays (below) | | 5 |

A run that ended early (a refused start, a stop, a fall) is not repeated to "get a good one"; go on with the next line. If you have time left after run 4, a fifth
run of the data day's pattern is the most useful thing to add.

**Before each run**, read aloud and confirm point by point: glasses on; the mat on the day's spot, two metres clear, nobody else in the room; the USB cable out;
the wireless keyboard in your hand, Space is the stop; the app says recording, supervised, the right pattern, 420 s (60 s in step 3); battery at least 23.5 V; you know:
open on "GO", step back, never grab it; three beeps and a long tone = its planned end, it falls; a short low buzz = it was stopped.

## After the last run (the PC)

1. Export the session from the app's Recordings page; `python docs/research/data-pack/prep/import_session.py <exported folder>` takes it into the data pack,
   with `law/<session>.csv`: what the firmware learned and wanted, once in two seconds.
2. `python firmware/scripts/run_line.py <recording>` for all runs, into the day's notes, with the floor, the distance to the PC, the link's rate, what you saw.
3. `python firmware/scripts/smoothness.py --real --sim` and, for run 4, `compare_firmware.py` and `pattern_steps.py` as on bench day 7.
4. Ledger and log; the data pack is committed. Tonight's clean-room session fits the model to these runs ([LEDGER](../development/LEDGER.md), second start prompt).

**Which firmware stays is your word at the end.** The PC proposes: 2.1.1 stays unless the day ended for one of the two reasons above; going back to 2.0.3 is
one more write (approval 6). Which one is on the robot goes into the ledger.

## Not today

Drives longer than 2 s; another pattern; a run with the USB cable in; balance-point holds; the commands `30` (save), `32`, `50` (update over Bluetooth): never.
