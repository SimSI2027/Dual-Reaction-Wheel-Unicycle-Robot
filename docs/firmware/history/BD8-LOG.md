# Bench day 8, the data day: log

2026-12-23, midday: [BENCH-DAY-8](../BENCH-DAY-8.md), [its approvals](../APPROVALS-DAY-8.md), [what it measures](../DATA-DAY.md). Bench mode, the owner alone at the robot. Nothing under `firmware/` is changed.
The full record, with the owner's words and times, is in the owner's private folder.

**The outcome: 2.1.1 is on the robot and stays (the owner's word). One turn and two whole data day's patterns, a third broken off after 78 s: the PC's stop did not reach the robot, which stopped itself. By the day's rule that ended the runs; the old pattern was not made.**

## Before the robot

- `fill_and_build.py`: GO, 91,128 bytes, SHA-256 `9e0630bda84bc7b962d1e4a84d54effd1e354f770b9de22cd7aceb0944c3f98d`. The write tool of the day passed 27 tests on the simulated chip with the real files. App built from this commit; 1197 C# and 619 Python tests.
- **Q65 is confirmed** (the CoS, with the order): M6's speed is judged over sets of noise. A clean-room session copies it to `firmware/QUESTIONS.md`.
- No game controller here: **the owner's wireless keyboard is the controller**, Space on it the stop. B was not tested.

## Steps 1 to 3

- **2.1.1 written** (approvals 1 to 3): over 2.0.3 as it ran, all 256 KB read back the same, 100 s. "The firmware has confirmed itself" after a minute. The settings pages are the plan's; on 25.1 V nothing moved; plug out with the switch off.
- **The link**: fast data at once, 50.1 frames a second, 0 lost of 1336. Space disarmed it at once, lying down. The end beeps were played with the owner at the robot; whether they were heard there was asked and not answered.
- **The first turn** (approval 4; 60 s): 90° in 9.9 s. The body crept **21° the wrong way** in the wind-up, which lasted 3 s, went 19° past and came back in steps. The firmware's grip fell from 1.00 to 0.46. From 43 s on the owner drove it by keys, for fun.

## Runs 1 to 3: the data day's pattern

`run_line.py` for every run (its turns: see "Found"):

| Run | Seconds, ended by | Turns within 5° | Heading swung in the drives, middle (most) | Fastest wheel, turning | Rocking, last minute | Frames lost | Learned: grip, creep, strength, steering, tyre |
|---|---|---|---|---|---|---|---|
| first turn | 60, time limit | 1 of 1 | 1.6° (1.9), the owner's keys | 64, 147 °/s | | 0 of 2997 | 0.46, 1.00, 0.79, 0.0, 1.9 |
| **1**, cold | 160, pattern done | 10 of 10 | 1.2° (2.9) | 66, 143 °/s | 0.05° / 0.19° | 0 of 7988 | 0.59, 0.47, 0.78, 0.2, 2.2 |
| **2**, 2 minutes later | 156, pattern done | 10 of 10 | 1.6° (7.5) | 54, 142 °/s | 0.05° / 0.19° | 0 of 7787 | 0.42, 0.28, 0.78, 0.6, 2.5 |
| **3**, third | **78, the app's "safety"**, firmware reason 7 | 8 of 9 (the ninth broken off) | 1.1° (4.0) | 56, 141 °/s | | 0 of 3916 | 0.53, 0.17, 0.76, 1.4, 2.0 |
| 4, the old pattern | not made | | | | | | |

The owner: "it ram much better, turns arent great. but its much better." Which floor it was, and how far from the PC, was asked twice and not told.

## The stop that did not arrive

- In run 3's ninth turn a frame of the released stick was not answered. The app called it a Bluetooth error after 0.5 s, disarmed, and sent stop about once a second. **None of 22 frames was answered**, "STOP NOT CONFIRMED". The robot's data went on arriving without a gap.
- The robot finished its turn, stood, and **switched its motors off 3.0 s after the last frame that arrived** (CD-19; reason 7, read after the link was made again). That backup was seen for the second time, now in a real fault.
- Before it, all 2139 frames of that connection were answered: 37 ms in the middle, 153 ms at most.
- **What it looks like (not proven)**: the link dropped 30.0 s after the first unanswered frame. The app writes every frame "with response"; Bluetooth allows one such write at a time and gives up after 30 s. One lost answer would then hold back every later frame, stops included. **Space and B go the same way.**
- Fast data fills 95 % of the link and is new on the robot, so it is a suspect; no earlier run shows this fault. One event decides nothing.

## Real against simulated, and against 2.0.3

Turns by 90° and drives only, measured alike (`smoothness.py`); middle (smallest to largest). Real 2.1.1: runs 1 to 3, 16 turns, the broken one and the first turn left out. Simulated: `--sim --drive 2.0`, 96 turns; the fastest wheel and
the turning over 20 ms from `data_day.py`. **2.0.3's runs with a heading had the USB cable in**, which slowed its turns; without it they were over after 5.2 to 7.8 s.

| | 2.1.1, robot | 2.1.1, simulated | 2.0.3, robot (cable in) |
|---|---|---|---|
| A quarter turn takes, s | 5.0 (3.8 to 6.7) | 5.0 (3.7 to 10.9) | 18.4 (5.8 to 32.1) |
| Starts a turn | 2.0 (1 to 4) | 2.0 (1 to 5) | 3.0 (1 to 6) |
| ... in one start | 3 of 16 | 24 of 96 | 1 of 11 |
| Path, degrees turned for each degree | 1.4 (1.3 to 1.9) | 1.7 (1.4 to 3.9) | 5.1 (1.7 to 8.1) |
| Jerk | 2.5 (2.0 to 3.4) | 3.4 (2.7 to 7.9) | 9.3 (8.1 to 10.3) |
| Goes past, degrees | 6 (4 to 13) | 14 (22 at the 95 % mark) | not measured |
| Off afterwards, degrees | 0.9 (0.1 to 5.3) | 0.9 (0.0 to 2.8) | 1.4 (0.4 to 4.1) |
| Heading swings in a drive, degrees | 1.6 (1.1 to 7.8) | 3.1 (1.2 to 10.3) | 8.8 (4.3 to 16.1), drives of 1 s |
| Fastest reaction wheel in a run | 54 to 66 | 76 (80 at the 95 % mark) | 34 to 54 |
| Fastest turning over 20 ms, °/s | 141 to 143 (first turn 147) | 149 | not measured |

- **The model's turns are the robot's in time and starts.** The robot goes less far past, needs less of the wheels and swings less in a drive than the model says.
- **The floor is a slippery one in the firmware's eyes**: grip 0.42 to 0.59, below every floor of [F5-LOG](../F5-LOG.md)'s table; nearest are "holds a third" (0.60) and "no viscous part" (0.62). The learned creep falls through the day (1.00 to 0.17), the body still creeps 1 to 27° the wrong way.
- **Standing** (`compare_firmware.py`, last minute, without the cable: one run against two): rocking the same, 0.05° and 0.18°; the wheel peak 11 with 2.0.3, 8 and 37 with 2.1.1. Too few to say more.
- The peak rate stayed under SF-8's 150 (Q64) in every run; no stop for the sensor.

## The data

[`incoming/2026-12-23-a`](../../research/data-pack/incoming/2026-12-23-a/README.txt), with `law/`: four runs, 50 rows a second, no cable, with the heading and what the control law learned. The importer finds nothing wrong in it. Like every session since 2026-12-19 it stays in `incoming/`.

## Found

- **`run_line.py` finds no turn in a recording of the app**: the app writes `turn_by` with the angle in its bytes, the script looks for `turn_left_90`; its self-test uses the script's own names. The lines above were made on a copy with the names changed. For a clean-room session to mend.
- **`smoothness.py --real` puts turns by 15 and 45° under "Turns by 90°"**, and a turn that was broken off too. The table above leaves them out.
- **The replay test R8 does not allow for fast data in the pack's `runs/`**: it counts every run there as one from USB. With this session imported there it fails, though `pack.py` rightly leaves such runs out. So the session is not in `runs/`; for a clean-room session.
- `test_export_chain.py` names its own session after the day it runs on, and refuses if the pack's `runs/` hold a real one of that name.
- The app's pattern approval takes each space typed into its box as an emergency stop as well. Harmless while disarmed; it is in the log as such.
