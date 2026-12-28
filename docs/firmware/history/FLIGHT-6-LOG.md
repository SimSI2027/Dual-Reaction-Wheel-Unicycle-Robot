# Flight 6: log

2026-12-27, 22:06 to 23:38: [its plan](../FLIGHT-6.md). Bench mode, the owner at the robot, one typed sentence for the day. A short log by the owner's order: every run's result, the calibrations, the owner's words.
**The analysis is the next session's** (clean room). The day's record with its times is in the owner's private folder. Nothing under `firmware/` is changed.

**The outcome: a tight belt takes the shake away, 2 of 1,547 seconds (flight 5's same runs: 21 of 519). But the firmware must be told that the belt is tight: with the built-in 8.5 counts of slack it fell twice in two
runs. Told 1.0 count, 9 of 10 runs that got under way were whole, all seven with 2.9.4 among them. 2.9.4 is on the robot and stays.**

## Every run

All with the temporary tension wheel on the drive belt. Battery at rest, as the run was armed. "Home" is the robot's own count. As a table for a program: [tension-wheel.csv](../../research/data-pack/incoming/2026-12-27-f/tension-wheel.csv).

| Part | Run | Firmware | Belt told | Battery | On its wheels | Result |
|---|---|---|---|---|---|---|
| A 1 | out and back | 2.9.2 | 8.5, built in | 25.0 V | 17 s | **fell** as a half turn began: the drive wheel stood still |
| A 2 | turns the same way | 2.9.2 | 8.5, built in | 25.0 V | 61 s | **fell**, the same way. The owner ended the flight before the third |
| A again 1 | out and back | 2.9.2 | 1.0 | 24.8 V | 212 s | **fell** in its tenth drive: it rolled evenly, then tipped 4° in 30 ms with a touch felt. Most likely it ran into something; nobody has confirmed that |
| A again 2 | turns the same way | 2.9.2 | 1.0 | 24.7 V | 101 s | whole; home 5 cm, 0.9° |
| A again 3 | out and back | 2.9.2 | 1.0 | 24.5 V | 274 s | whole; 1 cm, 3.8° |
| B 1 | turns the same way | 2.9.4 | 1.0 | 24.9 V | 96 s | whole; 3 cm, 1.2° |
| B 2 | out and back | 2.9.4 | 1.0 | 24.7 V | 224 s | whole; 1 cm, 1.5° |
| B 3 | eighth turns | 2.9.4 | 1.0 | 24.5 V | 77 s | whole; 5 cm, 0.9° |
| B 4 | half and full turns | 2.9.4 | 1.0 | 24.5 V | 89 s | whole; 1 cm, 0.3° |
| D 1 | turns the same way | 2.9.4 | 1.0 | 24.3 V | 109 s | whole; 2 cm, 0.0° |
| D 2 | out and back | 2.9.4 | 1.0 | 24.2 V | 229 s | whole at the second start (the first was 20.6° off after 0.4 s); 2 cm, 0.2° |
| D 3 | half and full turns | 2.9.4 | 1.0 | 23.8 V | 80 s | whole; 3 cm, 0.1° |

**Changed on the way, approved by the owner in the chat**: after the two falls part A was flown again with 1.0 count, and the parts B and D with 1.0 in every run instead of 8.5 in some; part C fell away (it would have been B 2 again).
D 4 and D 5 were not flown: 23:40. D 3 was first set up by hand and did not start, because a run by hand starts by itself only within 2 minutes of the arming, and the session's voice kept the owner waiting.

**The write**: 2.9.4, 119,600 bytes, SHA-256 `c452a39ddf86faf8f1e9c20a7aa0cb796ca7224b2470c7f715f9a0fa333e6e86`, 108 s, all read back the same, confirmed by itself after a minute. A first try ended before anything was
written (the port went away while the tool still listened). The way back is 2.9.2. The write tool is locked again.

## Why it fell with 8.5 counts

The firmware closes the belt's slack with a gentle push before it pushes the body: at most 900 PWM (`TAKE_UP_MOST` in `firmware/core/control.c`), for as long as the motor has not turned through the gap. With the tension wheel there is
no gap, and the drive needs more than that to start. So the wheel stood still at 912 PWM, for 0.3 to 0.4 s, while the body tipped to 9°. Told 1.0 count, a gap never counts as open (`BELT_TIGHT` is 1.18) and that push never
comes; the 2 counts the plan would have fallen back to would still have allowed it. 2.9.4 has the same rule.

**So, for as long as the tension wheel is on: tell page 6 a slack of 1.0 count after every switch-on, before the first start.** It is RAM only; at every switch-off the 8.5 are back.

## First figures

From `side_by_side.py` and `slack.py` ([scripts](../../research/data-pack/README.md)); no more than a first look. Two things changed at once, the wheel and the 1.0 count: these runs cannot tell them apart.

| | Flight 5, runs 3 to 5 (2.9.2, no wheel) | A again (2.9.2) | B (2.9.4) | D (2.9.4) |
|---|---|---|---|---|
| Seconds that shake | 21 of 519 | **0 of 583** | 2 of 477 | 0 of 411 |
| Swing at 9 to 17 Hz: middle; nine in ten under | 0.06°; 0.30° | 0.03°; 0.09° | 0.03°; 0.08° | 0.03°; 0.10° |
| The catch, cm | 12.5, 15.7, 11.0 | 3.8, 8.1, 2.6 | 5.0, 4.8, 6.9, 11.8 | 7.7, 4.7, 5.7 |
| Rocking while it stands | 2.2 mm | 1.5 | 1.5 | 1.4 |
| Quarter turns clean | 13 of 16 | 11 of 16 | **6 of 16** | **8 of 16** |
| Half turns done in 3 s | 23 of 24 | 19 of 21 | **10 of 16** | **11 of 16** |
| Drives that waited over 1 s; together | 20 of 24; 81 s | 18 of 22; 83 s | 8 of 12; 31 s | 6 of 12; 22 s |
| Six laps out and back | 232 and 203 s | 274 s | 224 s | 229 s |
| PWM to start the wheel; to keep it rolling slowly | 576; 456 | 984; 775 | 960; 732 | 912; 702 |

Better with the tight belt: the shake, the swing, the catch, the rocking. Better with 2.9.4: the waits. **Worse with 2.9.4: turns**, quarter and half; whether that is its softer law, the drive's friction or the wound-up wheels is not looked into. The price of the wheel is a drive that is 1.6 times
as hard to turn.

## The calibrations: no numbers

- **The first, before part B, failed**: asked for three times. The gyro saw a turn to the right, then 0.3 turns, and the third took over a minute. It never saw as much as one full turn in any try. No scale was told; all runs with 2.9.4 flew without one.
- **The second was not made**: the owner called it off. "i am not doing the wall thing, it is out os scope".
- So **the gyro's scale is still not known**, and what it says of flight 5's laps stays open. The owner's two ideas instead: calibrate it while it balances, and ten full turns one way, then ten the other. The two are one:
  a gyro that is 1.5 % off leaves the robot 54° askew after ten turns, and that can be seen by eye.

## The owner's words

- After the two falls: "the robot is a lot smoother due to belt tension (added a temporary belt tensioner. seems to help with the shakes"
- After part A: "this was pretty damns mooth. it was the smoothest i hve ever sen, i knew the belt tensioner would be hella helpful"
- During part D: "you can calibrate gyra from when it is balancing"
- At the end, asked what looked good and what looked bad: "witht h belt tensioner, its so much smoother 100% the drift is probably coming from when the robot spins or turns, some times is spins on its axis, and sometimes it sorta does a small "c" included along
  witht he turn. this is for sure introducing drift. pretty damn good though. as part of our testing. maybe we can do 10 spins 1 directiona nd 10 spins int he other directions and see hwo that helps us. we only do it if it is cool, and will be useful to us..."

## For the next session

1. **The firmware for a tight belt**: no gentle push at a wheel that does not move, the slack's built-in value, the friction as measured here. Until then a forgotten page 6 is a fall.
2. **Turns**: why they are less often clean with 2.9.4, and the small "c" (does the wheel roll in a turn? the boxes' turn slots have it).
3. **Ten full turns each way**, as a flight pattern (new, needs the owner's approval): the robot's own count against what the owner sees.
4. The app: a run by hand that has waited longer than 2 minutes should say so aloud; a calibration that says which way is left.
