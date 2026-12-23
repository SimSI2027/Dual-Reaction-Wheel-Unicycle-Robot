# Tuning plan

**Since U10 the owner's standing approval covers every balance gain, RAM only**: one parameter per run, at most 20 % per step, told
before, read back, logged. Order and reasons: [the ledger of 2026-12-22](../../development/history/LEDGER-2026-12-22.md), "Why the reaction wheels run away". The first part below is the plan for the damping (U8).

## Commands

```powershell
stm32bc uni tune COM6 pitch_d 40   # one gain, one step; then back to page 1. Refuses more than 20 %
stm32bc uni check COM6             # RAM proof after a power cycle: shows all four pages, changes nothing
```

Gains: `roll_p roll_i roll_d turn_p turn_i` (page 1), `turn_d wheel_p wheel_i pitch_p pitch_i` (page 2), `pitch_d drive_p drive_i` (page 3).

## Front-to-back damping (U8, 2026-12-13)

**Status: approved by the owner 2026-12-13 (50 to 40, and 50 to restore). Sent on 2026-12-13: RAM proof
passed. Confirmed in U10: several runs at 40 without the shake.** Cause and evidence: [findings](findings.md), "The jitter, recorded at 200 Hz".

## The change

| | |
|---|---|
| Parameter | front-to-back (pitch) D, the gyro damping of the drive wheel |
| Now | **50** (page 3, read with key 8 on 2026-12-13: `50 390 100 25 30`) |
| First step | **40** (-20 %) |
| Lowest without a new plan | 32 (one more step of 20 %) |

A parameter frame always carries a whole page. The other four values of page 3 go out unchanged: `40 390 100 25 30`.

## Expected effect

- The 14 Hz shake should die out instead of sustaining itself: loop gain at that frequency 1.00 now, about 0.73 after the step. Confidence medium:
  worked out from the recording, for that frequency only.
- Not expected to change: the standing angle, the sideways balance, back stalling on carpet.
- **Possible downside**: less damping, so the slow rocking (once a second) or the swing after letting go of a key may grow.
- Other gains, -20 % each: angle P 0.99 (no use), drive speed P 1.09 (**worse**).

## Steps

1. PC: one fixed frame for this step and one that restores 50, in their own whitelist with tests. Only while page 3 is shown, the robot lies
   down, its wheels stand still and telemetry is live. No free values, no key 3, no key 9.
2. Robot lying down, switched on: page key to page 3, check `50 390 100 25 30`, send the frame once, check `40 390 100 25 30`.
3. **RAM proof**: power switch off **and USB unplugged** (USB alone keeps the chip running), 5 s, on again, page 3 must read 50. If not: stop all tuning.
4. Send 40 again, then one run of 30 s on the hard floor: 16 s standing, forward 1 s, standing. The setting is gone after each power-off.
   Recorded over USB, PC listening only (owner approval 2026-12-13, for this one run).
   **Baseline at 50**, same analysis (front-to-back gyro, 10-100 Hz): 1 to 3 deg/s standing, 14 to 39 in the 2 s windows after the
   tap on forward, peaks of 65. **Gone** means: stays near the standing level after the tap. One calm run is a good sign, not proof:
   the shake came only after the tap, and was recorded once.
5. Better: keep 40, or one more step to 32. Worse or odd: power switch, stop tuning.

Checked in the robot's own program: same frame layout, only the five values of page 3 change, and nothing is saved
without key 9. Applying the frame also reloads the stored roll and pitch zeros, as at power-on.

## Risks

- The source's parser can overrun a 50-entry buffer on a frame without its ending. The frame is short, fixed and sent once, with the robot lying down.
- The frame is 21 bytes. Whether the module passes that many on whole over BLE is untested, so it went over the COM port only. **Tested in U10: it passes them whole.**
- If the robot does not take the frame, nothing more is sent: power switch off and USB unplugged first.
- The robot's program differs from the source. Step 2 shows whether it takes the frame as expected.

## Log

| Step | Value | RAM proof | Result |
|---|---|---|---|
| U8 run | 50 | - | shakes at 14 Hz, peaks of 65 deg/s |
| U9, 12:19 | 50 -> 40, on USB power only, switch off | **passed**: 50 again after USB out and in | taken at the first try, the other four values unchanged |
| U9, 12:22 | 50 -> 40, on battery | - | taken; run of 26 s with four taps: **no shake** ([findings](findings.md)). Ended by the reaction wheel limit |
| U10, 12:58 | 40 -> 50 -> 40, turn-rate I 25 -> 20, reaction wheel speed P 8 -> 9, **over BLE**, USB power only | **passed for all three pages** (13:02) | all taken at the first try, the other values unchanged. 40 was still there from U9: USB had kept the board on |
| U10, 13:08 | pitch D 50 -> 40 | - | runs at 13:10 and 13:13: no shake. **40 confirmed** |
| U10, 13:15 | turn-rate I 25 -> 20 -> 16, pitch D stays 40 | - | taken; 30 s run to the time limit. Heading part smaller (mean 4 against 10). One run |
| U10, 13:19 | reaction wheel speed P 8 -> 9, the other two stay | - | taken; second 30 s run to the time limit, with the first spins. No clear gain, not worse |
| U10, 13:25 | turn-rate I 16 -> 13, the other two stay | - | taken; calm for 8 s, then a spin held 1.8 s ran the reaction wheels to 112. The spin did it, not the gain. Repeat without spins |
| U10, 13:46 | after a full power cycle (factory values read back): turn-rate I 13, speed P 9, pitch D 40 | passed again | taken; calmest standing so far, then three spins, ended by reaction wheel 61 |
| U10, 13:58 | same gains, start by the app | - | full 30 s with moves and spins, peak 50. Best run so far. Next: turn-rate D 40 -> 32 for smoothness |
| U10, 14:01 | turn-rate D 40 -> 32 | - | full 30 s, stands steadier sideways (0.04 deg against 0.11 to 0.14). Kept. Next: drive speed I 100 -> 80 |
| U10, 14:07 | drive speed I 100 -> 80 | - | full 30 s. Standing the same, smaller swing after a press, owner: slightly better. Kept. Next: pitch P 1550 -> 1700 |
| U10, 14:11 | pitch P 1550 -> 1700 | - | 18 s, **worse**: rocks at 4 to 5 Hz at rest, twice as much. Undone |
| U10, after it | pitch P 1700 -> 1400, over BLE, USB power only | - | taken, the other values unchanged |
| U10, 15:55 | pitch P 1400 | - | full 30 s, owner: a little smoother. Fast shake (7 to 25 Hz) of the motor command 95 against 131, but slow wander (below 2 Hz) 344 against 209; total lean the same (0.26 deg). Kept. Refitted model: drive P 330 would be worse, **dropped** |
| U10, 16:01 | drive I 80 -> 64, over BLE, USB power only | - | taken, the other values unchanged |
| U10, 16:04 | drive I 64 | - | full 30 s, owner: a little better. Swing after forward 5.3 / 3.5 / 4.1 deg against 6.0 / 4.5, after back 2.8 / 3.4 against 3.7. Standing like run 8: lean 0.25 deg, wander down again (231 against 320), fast shake back up (128 against 95). Kept. Pitch P 1400 and drive I 64 are now in the app's calm settings |
| U9, 12:33 | 50 -> 40, on battery | - | taken; fell 0.35 s after the start, it was tipping when the motors came on. **Says nothing about the shake** |
