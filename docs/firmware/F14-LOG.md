# F14: the list, the model's faults, the mends, the virtual flights

Session F14, 2026-12-26, clean room, the owner away, one agent. No robot, nothing written to one. It began from 2.9.0 on the robot (`13b74c1`, flight 4).
The owner's order: review all the data, make one ranked list, make the model show each fault, mend them, build the lost link that no longer drops
the robot, and fly thousands of virtual flights. What was decided without asking is in part 9.

## 1. The one list: everything that is not silk, by the seconds it spoils

`python firmware/scripts/not_silk.py --write` goes through every flown run second by second and marks each second with what spoils it
([the page](../research/data-pack/results/not-silk.md); the marks are defined at the top of the script). Flight 4, 2.9.0, 871 s on its wheels;
the columns before it are the same marks on flights 1 to 3, where the firmware could tell them.

| # | What | Flight 4: seconds (share) | Flights 1, 2, 3 | Its cause | |
|---|---|---|---|---|---|
| 1 | **It shakes** front to back at 11 to 16 Hz, in bouts of 2 to 10 s, standing or creeping | **142 (16 %)**; run by run 57, 2, 19, 5, 16, 43 | 12, 5, 20 % | **The drive motor crosses the belt's slack too fast.** Standing, the law asks for a small push; the motor is sent through the 8 to 14 counts of slack at 2.5 to 6.5 counts a tick, lands on the far side at that speed, and the wheel and the body get a jolt (15 deg/s) that is larger than the push that was wanted; the law reverses, the motor crosses back. In the model it is there in one robot of seven, with the gentle law as with the firm one (part 2): the firm law is switched on by the shake, it does not cause it | **proven in the model**; on the robot likely: the black box shows the command at the take-up's 670 to 770 PWM for 4 or 5 ticks before every push |
| 2 | **It waits off its course** after a half turn, 4 to 18 deg off, up to 13 s on end | **95 (11 %)** | -, -, 13 % | A sweep on the spot costs 96 of A + B a quarter turn and is planned at 77; a half turn to the right after a drive forward begins with the wheels 6 to 35 on the wrong side, runs out of wheel, and ends short with both wheels at 80. Then nothing may be done until they have slowed | **proven** (flight 4: 0 of 12 to the right within 2.5 s, 8 of 12 to the left; 28 sweeps cost 86 to 102) |
| 3 | **A drive that was ordered does not set out** for more than a second, or stands in its middle | **81 (9 %)**, 67 of them in run 1 | no drive by distance | The same full wheels: a drive by distance waits until the body faces its course and until A + B is under 55 (it lets them down to 30 first) | **proven**: the waits are where row 2's are |
| 4 | **A turn that has arrived holds the next move back** | **66 (8 %)**; 23 of run 2's 77 s | 2, 7, 1 % | By design since 2.9.0: after its sweep a turn lets the wheels down to 10 of A + B, and it counts as under way until that is done. A quarter turn is there after 1.0 s and "over" after 3.1 | **proven** (the code; the app's "the turn is over after 3.1 s") |
| 5 | **The catch**: the wheel rolls to and fro for up to 7 s after the hands | **37 (4 %)**: quiet after 2.7 to 7.4 s, 9 to 49 cm of way rolled | 2, 5, 6 % | Unknown in part. The gentler catch of 2.9.0 (the trim begins only from a body held still) did not show: 1214 counts in 3 s, flight 3 had 1032. What is seen: the body is let go 1 to 4 deg off front to back and 2 deg sideways, the wheel runs under it, and the stand then swings back in a slow rocking of 1.5 to 2 s a swing that the position hold drives; start 6 also turned 45 deg in the hands | **likely** for the rocking (the model has it at 0.6 of the size); **unknown** why the first second differs from the model's |
| 6 | **A reaction wheel above 80** | **28 (3 %)** | 0, 0, 1 % | Row 2 again: the half turn that ends with both wheels full. No stop was near (90 for 1 s): the most was 88 | **proven** |
| 7 | **It creeps** on at 2 cm/s or more with nothing asked | **18 (2 %)** | 19, 28, 8 % | While it shakes, the jolts of row 1 push the wheel one way more than the other, and the stand's step back to its place answers late. Before 2.5.0 there was no place to come back to | **likely** |

Not seconds, but found in the same pass:

| What | | Cause |
|---|---|---|
| Runs that ended early | flight 4: none of 6. Flight 3: 3 of 8 (two falls at a wall, one wheel-speed stop in a turn). Flight 2: 4 of 7 by SF-21 at walls. Flight 1: 4 of 13 starts not taken | mended in 2.5.0 to 2.9.0, as flight 4 shows; walls were not met on flight 4 |
| **Start 6 came close to the wheel-speed stop** | in the catch the wheels ran to 89 and 92 for 0.1 s (the stop: 90 for 1 s), and the battery fell to 22.2 V for a moment | he let go 2.3 deg to one side while the body turned; the catch has 3000 units/s2 and spends what it needs. **Nobody had asked about this** |
| **A quarter turn's pace** | 3.9 s from turn to turn in run 2, 1.0 s of it turning | row 4 |
| The link | 50 readings a second gave way after 1.9 minutes (33 of 231 frames in 4 s); every order was taken within 16 ms on all days; no order was lost | unknown; the app steps down by itself |
| Sideways | by the robot's own count never more than 6 cm; the owner saw more | a slip in a sweep cannot be counted from inside (part 2) |
| What is quiet | sideways the body does not shake at all (0.01 deg between 14 and 30 Hz in every black box): the reaction wheels' law is not part of row 1 | |

**The order of work** follows the list: the shake (1), then the half turns with all they drag behind them (2, 3, 6), the turn's wait (4), the catch (5).
The lost link is not on the list because no run was lost to it; it is built because it is ordered (part 4).
