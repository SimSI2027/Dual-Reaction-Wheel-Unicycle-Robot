# How fast the reaction wheels could turn, and what more room would give

*Session F13 (2026-12-26). Written by hand from `firmware/scripts/wheel_room.py` (its numbers: `docs/firmware/figures/wheel-room.json`) and
`firmware/scripts/rule13.py --why`; the black boxes of flights 1 to 3, no robot. It continues [motors.md](motors.md) and [limits.md](limits.md).
**No stop was changed: that is the owner's decision, and this page is the number for it.***

## The question

The wheel-speed stops end a run at 90 (for 1 s), 100 (0.5 s) and 110 (at once); the laws use the wheels up to 76 to 80. How fast could the
wheels really turn, and how many clean turns would more room give?

## The motors are nowhere near their end

A motor's push falls with its speed: part of the command only holds the speed. Fitted over every tenth of a second of every black box with the
motors on (2,308 and 2,389 stretches, 144 and 104 of them above 60 units):

| | wheel A | wheel B |
|---|---|---|
| the fastest in these black boxes (ever recorded: 113, [motors.md](motors.md)) | 95 | 98 |
| command that holds one unit of speed, PWM | 4.23 | 3.79 |
| friction, PWM | 177 | 131 |
| **top speed at the full command (3500), by the straight line** | **790** (750 to 830) | **890** (850 to 950) |
| from rest at the full command, units a second | 940 | 1110 |
| of the motor's push left at 80, 100, 110, 130 units | 90, 87, 86, 83 % | 91, 89, 88, 85 % |

So at the stop at 110 a motor still has 86 to 88 % of its push. The top speed itself is a straight line drawn seven times further than any
wheel was seen to turn: air and bearings would end it earlier, and nobody has seen a wheel above 113. What the data prove is the last row: **up to
130 units the motors lose a twentieth more of their push, no more.** What the stops guard is not the motors but the wheels (their balance, the
bearings, the noise) and the time a wheel at speed needs to be caught: that is not in these data.

## What more room would give the turns

Whether a quarter turn is clean is decided by the room its wheels have when it is asked ("spent": the mean of A and B on the side the sweep takes
them to). 2.9.0 on 32 simulated robots no choice was made on, with hands like his:

| wheels when the turn is asked | room (−10 or less) | near rest (−10 to 10) | spent 10 to 25 | 25 to 40 | over 40 |
|---|---|---|---|---|---|
| clean quarter turns | 160 of 187 (86 %) | 600 of 655 (92 %) | 137 of 180 (76 %) | 15 of 86 (17 %) | 0 of 25 |

If every wheel had more room, each turn is given the chance of the turns that began with so much less spent:

| more room for each wheel, units | 0 | 5 | 10 | 20 |
|---|---|---|---|---|
| clean quarter turns, 2.9.0 | 80 % | 82 % | **83 %** | 85 % |
| the same for 2.8.0 | 73 % | 75 % | 77 % | 81 % |
| the same for 2.7.0 | 63 % | 66 % | 69 % | 75 % |

**Ten units more for each wheel (the stops at 100, 110 and 120, the laws up to 86 to 90) would give 2.9.0 three more clean turns in a hundred;
twenty more, five.** It is little because 2.9.0 lets its wheels down after a turn: only one turn in ten is still asked with its wheels more than 25
spent. For 2.7.0 the same room is worth twice as much.

**Not proven:** this is a count over simulated turns moved from one row to the next, not a firmware flown or even simulated with other stops; a
sweep that may use more of its wheels could also be planned faster, which is not in it. The model is still kinder to the second turn the same way
than flight 3 was (2.6.1: 43 % clean in the model, 1 of 13 flown).
