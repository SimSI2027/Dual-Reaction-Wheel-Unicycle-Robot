# F21: the simple laws in the lab, and flight 8 cut to the landing

Clean-room mode, unattended, 2026-12-28, two hours; no robot, nothing flashed. The owner's order: the lab gets the simple laws, every run fits the landing of 3.65 by 1.3 m
(3.3 m ahead, 1.0 m to the left, begun near the right-hand wall at one end). Firmware **3.1.1**; the plan is [FLIGHT-8](FLIGHT-8.md), the sum is in the [ledger](../../development/LEDGER.md).

## The lab's seven sets

Fourteen slots, each set twice, mixed (0 3 5 1 4 6 2, then backwards), 222 s in the middle robot; the app says "Set N." as each begins. The rules: [CT-40 and CT-41](../../firmware-spec/03-control.md).
The chief of staff's test (`campaign17`, tight belt, laps and turns, 20 robots from 152000), with the final code:

| Set | What it is | Standing seconds that shake | Quarter turns clean | Drives that halt on the way | Whole of 40 |
|---|---|---|---|---|---|
| 0 | quiet stand, firm in a turn (3.1.0) | 46 % | 80 % | 49 % | 38 to 39 |
| 1 | 0 with the hum | 36 % | 83 % | 50 % | 38 to 39 |
| 2, 3, 4 | 2.9.4 throughout; 3.0.0 as flown; half as firm | not run again | | | |
| 5 | simple | 31 % | 75 % | 54 % | 38 to 39 |
| 6 | simple with the hum | 32 % | 78 % | 51 % | 38 to 39 |

The order's own numbers were 43, 34, 18 and 19 % for sets 0, 1, 5 and 6. Set 5 stays at 31 here because the law is simple only while the plan's speed is zero, as ordered; the
order of the sets is the same. Simple in drives too gave 70 to 73 % of drives halted: not taken. Friction added at standstill as well gave 17 % and 91 % clean turns: seen once, not
taken, worth a try after the flight.

## What else changed

- The simple law's prediction counts its whole push. The first build counted the old law's share only and shook in 76 to 80 % of its seconds.
- 45 cm is taken as the first radius (`67 02 2D`), with no wider circle before it.
- The day: the runs, their order and the floor each used are in the plan. The curve of 45 cm is not flown at the sprint's speed: it ends more than 1.0 m to the left.

## What was checked

32 simulated robots once through the day (table in the plan): every run works, and the middle robot of each stays on the landing; of 320 runs, 27 went beyond it somewhere, most in the eight, the
fast curves, the circles and the sprint. A touch at a wall ends that run, not the day; **at the sprint's speed it throws the robot down** (9 of 10 into a cushion at 0.48 m/s, reason 5; at 0.34 m/s all 10 stand, as with 3.0.0).
The demo page's check found that: its run "at 0.3 m/s into the cushion" used driving law 3, which is the sprint since 3.1.0; it uses law 2 now, and the sprint into a wall is unmended. **Not flown: every number is the model's, which was wrong about flight 7's shake.**
