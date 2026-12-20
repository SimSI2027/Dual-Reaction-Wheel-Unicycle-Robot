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

## Step 3: the delay test runs by itself (done)

**Why day 1 gave no result** (its two recordings, looked at again; on day 2 the test was never reached):

1. **The encoder sleeps.** From rest a reaction wheel's encoder says nothing for 1 to 3 ticks and then gives all the missed counts in one tick (34 to 56). The script took that number for a speed. So its answers stuck to whole ticks: 0, 5 and 10 ms.
2. **The support was hard.** With wheel A the body moved by 21 to 39 counts, with B by 42 to 63; on soft cushions it would be 100 to 250. A hard support does not behave like a spring, and then each stretch of the push gives another answer.
3. The script did not notice the second thing, only that the fit was poor.

**What is new in `sensor_delay.py`:**

- The wheel's speed is a smooth curve through the ticks after the encoder woke up, run back to standstill.
- Each push is looked at three times, up to 125, 200 and 300 ms after the wheel started. **It counts only if all three explain 95 % and agree within 2 ms.**
- **Eight good pushes with each wheel** (was: eight together), scatter at most 2 ms, wheel A and B at most 2 ms apart, first and second half at most 2 ms apart. Under 2 ms is still NO RESULT, over 10 ms still TOO LATE.
- The body must move by 20 counts (was 40); the noise is 1 to 1.5. The 95 % do the real work.

**Proof** (`test_sensor_delay.py`): made-up pushes now have what the recordings show (sleeping encoder, its error once a turn, noise, hard, rubbing and bouncing supports). 1344 sets, old and new script on the same ones, 16 pushes for the old, 24 for the new:

| | Old script | New script |
|---|---|---|
| Soft supports, 768 sets: no result | 189 | **0** |
| off by, 95 % of the answers | -2.8 to +1.6 ms | **-0.5 to +0.3 ms** |
| Hard supports, 576 sets: no result | 318 | 328 |
| off by, worst | 3.8 ms | **1.3 ms** |
| Sensor 12 ms late, 168 sets: called GOOD | **25** | **0** |

On day 1's recordings the new script still says NO RESULT, as it must: 2 of 16 pushes count, both with wheel B, 5.0 and 5.25 ms. That is no measurement, but it points where the estimates did.

**`push_runner.py` does the whole test:** the user lays the robot on the cushions and switches on. The program waits until the wheels stand and the body is quiet, asks for a push, sends the number back, looks at it, and goes on until eight count with each
wheel: about 17 pushes, 3 to 4 minutes. It looks at which way each wheel counted, and ends at once, with "stop", at anything unexpected. **After four pushes without a good one, or eight with fewer than half, it ends and asks for more cushion.**

- Tests (`test_push_runner.py`): 8 soft supports with 3 delays each, 2 hard ones, 15 kinds of trouble (wrong direction, another wheel, no answer, USB or Bluetooth gone, battery low or switched off, watchdog reset, lost rows ...), and **the linked bench
  program itself on the emulated chip**, word for word. The bench program is unchanged, so its checksum is too.
- The writing is in `toolkit/src/stm32bc/bench_push.py`: five kinds of line and no other (`enable 0`, `pulse a|b 0|1 300 400`, `go NN`, `stop`), only to an outgoing Bluetooth port. `test_no_transmit.py` names it as the third and last place that may write text or keys.
- `test_bench_day.py`: the made-up robot's wheels now speed up as the recorded ones do (they took five times too long at the start).

**CoS decisions:**

- **CD-1** The program sends the number that confirms each push. Until now a person typed it. Ordered by the user. In its place: rest is checked before every push, the bench program still refuses while anything moves and ends each push after 0.4 s by its own clock, and the user's hand
  stays on the power switch. Pushes are never stronger or longer than on bench day 1.
- **CD-2** One set of 8 + 8 good pushes replaces two sets of 8. The same number of good pushes; more with each wheel; the two halves must agree as the two sets had to.
- **CD-3** A push counts from 20 counts of movement on instead of 40. Made safe by the three looks at each push; proof in the table.
