# Where an algorithm can start

Written at the end of F22 (2026-12-28), when the owner said: "we will now work on an algorithm that will help us. we are currently doing things as if it is 1960". **He has not said yet which algorithm or what it is to do.** This page only
collects what is known and what it would need. Until now a session reads a flight, changes numbers in `firmware/core` by hand, simulates, and flies one new version.

## 1. What there is to learn from

| Data | How much | Where |
|---|---|---|
| Every flight, sanitised | 41 session folders, about 150 minutes with the motors on (`2026-12-21-a` and `-c` hold the same recording) | [`data-pack/incoming`](data-pack/README.md); `runs/index.csv` in each says firmware, rate, orders and end of every run |
| **The robot as it is now** (tension wheel on the belt) | about **48 minutes**: 2.9.4 15, 3.0.0 19, 3.1.1 14; and the 2.9.2 runs of `2026-12-27-f` | `2026-12-27-f`, `-g`, `2026-12-28-a`, `-b`, `-c`. Older runs have the loose belt: another robot front to back |
| Fast data | 25 or 50 rows a second: roll, pitch, heading, three wheel speeds, three motor commands. No rates of turn; speeds and commands are means since the row before | `runs/*.csv.gz` |
| Black boxes | 200 rows a second, a few seconds round starts, turns, drives, falls; six slots a run | the `bb` lines; `prep/fast_frames.py` (`box`) puts them together |
| **Known pushes** | **12**: ±700 and ±1,200 PWM on the drive, ±500 and ±900 units/s² of A − B, ±400 and ±800 of A + B; then six rounds of random orders. **The only runs in which the input is known and not the law's own answer.** Nobody has fitted anything to them yet | `2026-12-28-c`, run 10; notes 20 and 23 |
| The law's own beliefs | plan, phase, strength, friction, belt, pull (from 3.1.2) | `law/*.csv` and the notes (`fn`) |

## 2. What the robot is, in numbers

- **It falls** front to back with 49.4 /s² times the lean, sideways with 68 /s²: a lean grows e-fold in 0.14 s and 0.12 s. One control step is 5 ms.
- **What pushes it**: sideways 0.75 °/s² for each unit/s² of A − B; front to back −5.1 °/s² for each count a tick a second of the drive.
- **The drive**: 0.0109 counts a tick for each PWM; its torque goes 29 % of the way in a tick; 912 to 984 PWM to start a standing wheel, 726 to 775 to keep it rolling (flight 6); at most 6,048.
- **Delay of the sensor**: 4.3 ms expected, 6.0 at worst. The law is proven up to 8.1.
- **Rolling pulls it to the left** by a steady 8 units/s² of A + B at any speed ([F22](../firmware/history/F22-LOG.md)).
- **Limits**: reaction wheels 110 for 1 s, 120 for 0.5 s, 130 at once; drive 52 for 0.5 s, 70 for 50 ms; lean 15°.
- **The chip**: 72 MHz, no floating-point unit. Longest control step last measured: 2.14 ms of the 2.5 allowed (2.4.0; not measured for 3.1.2). Free: 17 KB of program, about 8 KB of RAM less the stack. A big network does not fit; the PC can compute, the link cannot close the loop.

## 3. How good is good: scores that exist

- `data-pack/scripts/jagged.py`: jagged standing seconds. Flight 6: 9 %, 7: 41 %, 8: 25 %. **The owner's eye agreed with it.**
- `shake.py`, `flight_report.py`, `silk.py`: shake, clean turns, drives, waits. `campaign17.py` gives the same for simulated robots, on all cores.
- **The lab's score** (CT-41), made on the robot itself: hard flips, rates of the body, rolling, the wheel's way in a turn, time.

**One slot of the lab is too noisy to choose by.** The same set scored up to 5.3 apart in its two slots; the scatter of a slot is 1.9 points. The seven sets differ by no more than that scatter gives by chance (F = 0.82 with 6 and 7
degrees of freedom). So "set 1 won" is not shown, and 3.1.2's use of it is the owner's order, not a proof. To see a true difference of 2 points between two sets takes about 15 slots of each (7 minutes for both), of 1 point about 58 of each.
**An algorithm must therefore repeat, compare side by side in the same run, and drop bad candidates early.** A shorter slot or a score with less scatter is worth more than a cleverer search.

## 4. What is wrong with the simulation

It said 1.1 % of the seconds shake where 5 % flew, and quarter turns 85 % clean where 14 of 32 were. The belt was fitted to flight 6 only; **it has not been fitted to flights 7 and 8 or to the pushes**. The owner's rule: no numbers are
polished in it. It is good for "does it work at all", for falls, and for trying an algorithm before it touches the robot. The body's fall (49.4, 68) cannot be fitted to a robot that merely stands: the law hides it. The pushes may show it.

## 5. What an algorithm may touch

- **Now, in flight, without a new frame**: the set of the hold (`67 01 SS`, seven), the laws (`63 00 TD`), the arcs' radius (`67 02 RR`), the lab's programs. The firmware may also learn by itself, as it does with belt, friction, strength and pull.
- **The numbers in `firmware/core/control.c` and `control_turn.c`** are fixed when it is built. Changing them in flight from the PC needs a new frame (RAM only, bounded), and that needs the owner's approval in words.
- **Always**: Space stops it; a fallen robot's motors go off; the wheel-speed and battery stops; what happens on a lost link; the owner next to it; one typed sentence a flight day; the landing (3.3 m ahead, 1.0 m to the left). In lab runs falls may be 10 in 100, in simulation.
- **What a day gives**: about ten runs of 1 to 4 minutes on one battery, some 14 to 20 minutes of balancing. That is the budget of any learning on the robot.

## 6. Three ways, for him to choose from

| | What it does | For | Against |
|---|---|---|---|
| **A. It tunes itself in flight** | The lab grown up: the robot stands and turns, tries numbers near the present ones in pairs, keeps what is better, goes on from there | uses the real robot, whose shake the model does not show; the lab's machinery is there | one new frame or code in the firmware; slow, see section 3: few numbers at a time |
| **B. It learns its own model** | Pushes and random orders in every flight, a fit after each, the best law computed from the fit | every flight makes the next better; the first 12 pushes are there and unused | stick, slack and tyre are what decides, and they are hard to fit |
| **C. A law learned in simulation** | Thousands of simulated robots, all different; a small learned correction on top of the present law | runs at night on the PC, no flights needed | the model is wrong exactly where it shakes; must fit a chip without a floating-point unit |

**Suggested**: B then A. First fit the 12 pushes that are already recorded, which costs no flight and shows how far the model can be trusted; then let the robot tune the three or four numbers of its standing hold in flight, in pairs. Not decided.

**To ask him first**: what should get better first (standing smoothly, turns, speed, curves)? May the robot change its own numbers in flight, within bounds he approves? Is flight 9 flown before, so that there is data of 3.1.2 and of the weight?
