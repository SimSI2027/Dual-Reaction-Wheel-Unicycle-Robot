# F22: quiet turns, a straight sprint, curves that roll, and a weight

Clean-room mode, unattended, 2026-12-28; no robot, nothing flashed. The owner's order after flight 8. Firmware **3.1.2**; the plan is [FLIGHT-9](FLIGHT-9.md), the sum is in the [ledger](../../development/LEDGER.md).

## Were the two leads right?

**1. The firm hold shakes the quiet phases of a turn: right.** Jagged standing seconds, flight 8's runs 2 to 9 beside flight 6: winding 18 of 30 (6 of 76), letting down 23 of 40 (21 of 140), sweeping 8 of 43 (15 of 120), holding 15 of 89 (7 of 178).

**2. It pulls to the left when it rolls: right, but not in proportion to the speed.** It is a steady **8 units/s² of A + B at any speed** from 4 to 40 counts a tick (6.6 before the tension wheel, 8.4 to 9.3 since). "0.4 to 0.7 a
count" is that divided by the speed. So the app says "Pull left 8.1", not "0.6". A tyre that leans 2.3° would give 6 to 8, which fits the leaning wheel; **not proven**: within the runs the pull does not grow with the lean. The weight will tell.

## What was wrong, and what mends it

| | Found in flight 8 | 3.1.2 |
|---|---|---|
| **Shake in turns** | firm from a turn's order to its end | firm only while the body sweeps; set 1 (the hum) after switch-on |
| **The swerve** (run 2) | the drive began with A + B at 56 to 66 left from the turn before, the pull filled them, and the sprint's law let its heading go | the pull is learned in each drive and fed forward; a drive sets out with A + B wound to the other side; it stops while there is still room; no heading is let go in a straight drive |
| **The fall at 0.6 m/s** (run 5) | leaning into the circle the wheel ran from 22 to 48 counts a tick, the command at its limit | an arc keeps the speed it began with, 31 counts a tick (0.41 m/s) at most, and slows once the command passes 4,700 PWM |
| **The wheel stood 3 to 11 s** (runs 4, 9) | it let its wheels down slowly; 2.4° off its course it waited 2.5 s for a correcting sweep that the drive itself forbade; the arc, asked meanwhile, became a turn on the spot | the let-down goes at a turn's pace; up to 5° off is steered away while rolling; an arc asked early waits for the drive |
| **Curves 7 to 30° too far** | the rate left at the arc's end still moved the course | the course ends at the angle asked for |

**A balance point up to 4° away.** A body that is let go falls away from where it balances, 68°/s² for each degree. The start reads that and takes the new point, up to 4.5° from the stored zero; SF-1's 15° go by it. It is
kept until power-off. Simulated, 16 robots at each whole degree from -4 to +4: 143 of 144 whole (the rule before: 2 of 32 at 4°, 18 of 32 at 3°).

**The app** ([decision 70](../../development/decisions.md)): the pull after every drive; the starting place before every run; the pause for the weight; the lean measured from where the robot balances. **"End the flight"** ended the
flight but left the app armed for the next run, so the robot started when it was stood up: it disarms now. Its button also kept the name "Fly the day by itself" for whoever looks for it by name. Which of the two it was on flight 8 is not known; both are mended.

## What was checked

32 simulated robots through flight 9's day (the table is in the plan; run 2 is run 1 with the balance point moved). Beside 3.1.1 on the same robots: the sprint went up to 292 cm to the left, now 7; arcs end 2 to 7° beyond in
the middle run (5 to 17). **Slower**: fast curves 0.30 m/s (0.38). **Not mended**: some arcs are not made (curves 8 of 94, circles 45 of 157). All host and model tests, the delay proof, the app's tests and one quick suite passed.
**Not flown: every number that is not flight 8's or flight 6's is the model's.**
