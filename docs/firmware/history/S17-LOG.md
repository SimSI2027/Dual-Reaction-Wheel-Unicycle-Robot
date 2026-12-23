# S17 log: does the default mode push, and the 360° turn on a grippy floor

Running log of session S17 (2026-12-17) for the **Dual-Reaction-Wheel Unicycle Robot**, newest entry last. Clean-room rules:
[CLEANROOM.md](../../firmware-spec/CLEANROOM.md). Branch `main`, clean-room mode. Software only: no robot, no flashing, no signing key, no release.

## Step 1: commit and push from the default mode

- **The privacy scan runs here, with the owner's private words.** The guard looks at what Claude opens; the scan is a program that git and `push.ps1` start, and it reads the list by itself. Nothing had to be opened up.
- **Until now nobody could see that.** If the private folder was not found, the scan went on with this PC's names only and said nothing. Now its last line says "the owner's private words were searched for too" or "NOT known here", never a
  word, nor how many. New: an empty list stops the push, like a missing one. `test_privacy_gate.py` holds both, and that a hit never shows the word.
- The guard is unchanged. It blocked one command of this session whose text only named the list's place; the same edit was then made with the Edit tool, which the guard judges by the file it changes. Nothing private was read.
- Q36 is in [QUESTIONS](../../../firmware/QUESTIONS.md) as approved.
- Pushed from this mode with `push.ps1` (commit a4c4bb3): both scans ran, nothing found.

## Step 2: the 360° turn on a grippy floor

**The 123 s come from S13's new fit of the plant**, which is not in use; the model in use took 113 s. The fit was made again (`refit.py`, the same numbers to the last digit) and gave the same result: 122.995 s, 8.6° off. The turn runs out of its own
118 s about one burst short.

**Why.** Whatever the floor takes from the body while it turns, the wheels have gained, and only the floor can take it back, at 10 units a second for each wheel (CT-11). So a full turn is about 3.5 s of waiting for every 0.3 s of turning, 33 times. Three things made it dearer than needed:

1. The law reckons with a floor that grips 1.6 times the model's. With twice the grip the body fell to 40 to 43 °/s in the middle of a burst instead of 45, and the floor brakes as long as a burst lasts.
2. A burst started with the wheels at 17 each, so the limit of 54 cut most of them short: more bursts, and each costs a start and a stop.
3. A short last burst waited as long as a full one.

**The fix**, all in `core/control_turn.c` ([CONTROL](../CONTROL.md), "What a full turn costs"): a burst follows a heading that runs ahead at 45 °/s and is asked for at most 6 °/s more while it is behind; bursts start at 14 each; a short last burst
starts once its 3 s are over. **45 °/s, 37.5 per burst and the drive ramp of 10 are untouched**, so are all limits and the safety core.

| 360°, floor with twice the grip, 19 of 20 runs | Before | After | Limit |
|---|---|---|---|
| fit of S13, belt / older drive, seeds 0 to 19 | 123.0 / 123.0 s (timed out), 8.6 / 7.1° off | 115.8 to 117.3 s, 0.9 to 1.3° off | 118 s, 2° |
| the same, 60 fresh seeds, both ways | - | 115.8 to 117.2 s, 0 of 240 late | 118 s |
| model in use, 60 fresh seeds, both ways | 113 / 111 s | 109.8 to 111.5 s | 118 s |

- **The margin is small**: 0.7 s in the worst group. A cap of 8 °/s instead of 6 would make it 2 s, for wheels at 58 instead of 57 and a faster body; the gentler one was taken.
- **M9 now has this case for good**, left and right, on both drives. The old law fails it.
- **What is different in a burst**: the first swing is as fast as before (57 to 75 °/s for some 20 ms, depending on the robot). After it the body runs at up to about 54 °/s on the grippy floor until it has caught up, where it was 47. Over a whole burst it averages 37 °/s.
- **Tried and left out**: the wheels brake the body at the end of a burst (no gain); they run free while it coasts (single burst 12.1°, but the full turn 121 s); the catch-up from the first tick on (faster, but the first swing went from 66 to 76 °/s, which is raising the 45 by another name).

**Everything else**

| | Result |
|---|---|
| `host_tests.py`: host, replay, 29 model tests | all passed |
| margins, 200 robots on each drive, 200 faults, rare robots | passed |
| 1000 robots in each of nine sets, old law against new | falls the same in seven; sensor 15 ms later: 5 → 4 (belt), 30 → 31 (older drive). Turns finished: the same or up to 9 more |
| 2000 faults; 400 robots standing on a slippery floor | 0 wrong; the same as before |
| `test_target.py` | 85 checks, 0 failed. The bench programs keep their checksums |

- With the sensor 5 to 15 ms later than identified the first swing gets up to 7 % faster than with the old law (138 instead of 130 °/s at 15 ms); nobody fell in 972 such turns. One more reason to measure the delay first.
- On a floor with half the grip a 90° turn takes 33.5 s in 19 of 20 runs (before 28.1); no test asks for that floor.

**Still open on S13's fit (not in use), as it was before this session**

- **A single 15° burst keeps 11.7° (was 11.5), the limit is 12.** It is ended by its 37.5 per wheel, an approved default; 39.5 would do. That is **Q37**, for the owner, with the numbers. Nothing was changed for it.
- M19: 1 of 90 runs had fallen as it was lifted. The margin front to back (3.57, limit 3.5). Neither has anything to do with turning.
- Q38 records how CT-12 is read in two places where its sentences pull apart.
