# What the jolt is made of

*Session F13 (2026-12-26), flight 4 added the same day (F15). Written by hand from `firmware/scripts/jolt_by_frequency.py` (its numbers: `docs/firmware/figures/jolt-by-frequency.json`);
every whole black-box slot of flights 1 to 4 (200 records a second), no robot. It continues [restless.md](restless.md).*

## The question

The model foretold the jolt half as large as flown. Is it the body's motion, or the reaction wheels' vibration in the gyro? A wheel that is not
quite balanced shakes the sensor once a turn, so such a jolt would follow the wheels' speed (one unit is 0.98 turns a second: 10 to 78 Hz).

## It is motion

The jolt (silk.py) is the angular acceleration over 40 ms, all three axes. By frequency, only records with the motors on:

| moment | slots | jolt, °/s² (peak) | below 8 Hz alone | of its square: 0 to 5, 5 to 10, 10 to 20, above 20 Hz | flight 4 alone (2.9.0) |
|---|---|---|---|---|---|
| turn | 26 | 353 (967) | 299 | 64, 29, 7, 0 % | 355, below 8 Hz 307 (5 slots) |
| drive | 21 | 149 (546) | 103 | 49, 38, 13, 0 % | **262**, below 8 Hz 109 (4) |
| start | 21 | 374 (985) | 148 | 18, 38, 44, 0 % | 455, below 8 Hz 178 (5) |
| a pattern's end, played to its end | 12 | 129 (455) | 61 | 6, 31, 62, 0 % | 112, below 8 Hz 58 (6) |
| bump | 5 | 353 (1089) | 233 | 62, 33, 4, 0 % | no wall was met |

- **Nothing lies above 20 Hz**, in any moment of any flight: 0 % of the jolt's square, with wheels at 10 to 80 turns a second. (The box could not show
  a vibration below about 2.5 °/s at 40 Hz; anything of the size of the jolt it would.)
- **Flight 4 moves the body no harder; it shakes more.** Below 8 Hz its drives are flights 2 and 3's (109 for 104 and 99); what is new lies between 10
  and 20 Hz (56 % of a drive's jolt, 6 and 12 % before): the shake through the crossing of the belt's slack ([F14-LOG](../../../firmware/history/F14-LOG.md)).
- **A turn's jolt is the turn**: 88 % of it is heading, the sweep's own start and stop. The model says 322 to 347 for the flown 351.
- **One line is there always: the pitch at 10 to 17 Hz**, 20 to 50 thousandths of a degree while standing, the drive train's own (belt and pitch law).
  It is twice as large while a reaction wheel turns at 12 to 16 turns a second, but its frequency does not go with the wheels' (correlation 0.26). The
  model has it: standing, flown 33 to 54 thousandths of a degree, simulated 36 to 46.
- **The start is where the line is large**: 262 thousandths of a degree in flight 3 (2.6.1), 120 in flight 1, 45 in flight 2 (2.4.0); the model 100 to 110.
  In flight 3's starts the pitch shakes at 12.5 Hz by 0.15 to 0.45°, the drive command swinging by ±1000 to 1350, most while the firm law is on.

## Why the forecast was half

Three things, none of them a vibration:

1. **The flown number counted what the model's did not**: records after the motors were off (the fall), and runs that ended in a crash. "End 442"
   is 143 where a pattern was played to its end; the model says 96 to 115.
2. **The model's hands were too good** (the start: flown 321, model 156). With hands like his ([hands.md](hands.md)) the model says 190 to 215.
3. **The start's shake at 12.5 Hz** is larger on the robot than in the model. This part is still missing: 2.6.1's flown start is 440, the model's 190.

## What follows

- Nothing is to be kept out of the control law: there is no vibration in the gyro that the box can see.
- The jolt is reported **with and below 8 Hz** from now on (`jolt_by_frequency.py`): the lower number is the body's motion as an eye sees it, the
  difference is the drive train's line.
- A firm law that a shake cannot keep on (the tipping judged over 50 to 80 ms) was built and tried on the model: no difference there, because the
  model does not have the shake at the start's size. It is **not in 2.9.0**. **Flight 4's black boxes say that it is still there**: 455 at the start, 48 %
  of it between 10 and 20 Hz. 2.9.1's gentle crossing (CT-29) is meant for this line; flight 5 shows whether it takes it.
