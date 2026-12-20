# S21 log: as little measuring as possible before 2.0.0

Running log of session S21 (2026-12-19 and 20), newest entry last. Clean-room mode. No robot, no flashing, no release. The order: 2.0.0 GO at the next bench session, with the least possible measuring by the user, who works alone.

"CoS decision" = decided by this session for the owner, under the order's rule: no limit and no safety rule is loosened without simulation proof.

## Step 1: how exact must the measured values be? (done)

`python firmware/scripts/sensitivity.py`: the simulated robot is as big as the real one was measured, the firmware is told something else. 20 seeds x 5 robots for each step, on both drive models; the ends of the proven tolerances, all together,
with 20 seeds x 10 robots. Each robot stands, is pushed both ways, drives 2 s; then it is thrown over, and what counts is how soon the motors go off. Numbers: [sensitivity.json](figures/sensitivity.json), [sensitivity-corners.json](figures/sensitivity-corners.json).

**Wheel radius and counts per wheel turn reach the firmware only as their quotient**, the way per count, and only in one place: the attitude filter takes the drive wheel's push out of the accelerometer. The sensor's height is used in one place too
(the body's own swing sideways). No balance gain and no stop rule knows them.

| Value | Told wrong by | What happens |
|---|---|---|
| Way per count (radius / counts) | x 0 to x 1.5 | nothing |
| | x 2 to x 3 | no fall; one reaction wheel peak 3 units higher, seen once, at the edge of chance |
| | x 5 | no fall; front to back it sways nearly twice as much, its own angles are up to 2 degrees wrong while driving |
| | x 0.5 **and** the sensor 10 ms late | no fall; angles while driving 0.3 to 0.5 degrees worse on the older drive model |
| Sensor height | x 0.5 to x 3 | nothing |
| | x 0 | no fall; after a fall the motors go off 10 ms later |
| Sensor delay, on top of what the recordings contain | 1 to 4 ms | nothing |
| | 5 to 10 ms | no fall, no wrong stop. Creeping worse: from 6 ms on a stop comes 10 ms later, from 7 to 8 ms on it rocks more (19 of 20: 0.3 to 0.7 degrees at 10 ms), angles while driving 0.5 to 1.7 degrees off |
| | 12 ms | no fall, but leans and wheels grow |
| | 15 ms | 2 of 100 fall on the older drive model |

**So the precision each one needs:**

| Value | Proven harmless | Needed precision | What was asked until now |
|---|---|---|---|
| Wheel radius, counts per turn | together x 0.7 to x 1.5, also with a sensor 10 ms late | **about 30 %** | 1 %, four readings of each |
| Sensor height | x 0.5 to x 2 (80 to 330 mm) | **a factor of two**: whether it is `U3` or the STM32 2 cm away does not matter | 5 mm, twice |
| Sensor delay | up to 10 ms | **about 2 ms**: it must be told apart from 12 ms | 2 ms, twice |

- **Only the delay is worth measuring well.** The three sizes that cost most of bench day 2 need no more than the readings that exist.
- "Worse" is judged against chance: the right values run with four different noises. A change counts when it is beyond that and at least a twentieth of the limit it works towards (lean 5 degrees, wheel 60).
- The first version of the test compared with a single run and called chance a change; thrown over too hard, the simulated robot lay on the floor before the rule could act. Both corrected before these numbers.
- Runs in CI with 60 robots (`--quick`): there only falls and missed stops count.
- For this the simulation learned two things: a firmware that is told another size than the robot has (`sim_geometry`), and delays that are no whole ticks. Nothing in the robot's program changed.
