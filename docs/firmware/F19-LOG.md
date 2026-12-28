# F19: open firmware 3.0.0: it adapts by itself, holds its place, drives faster, and the shows

Clean room, one night, one agent, no robot (the owner's order of 2026-12-28: "only forward"). One page. The plan it ends in: [FLIGHT-7](FLIGHT-7.md).
**3.0.0: 121,064 bytes, sources of commit `e0af60e`; its sum is in the [ledger](../development/LEDGER.md). Built, not written.**

## 1. The model's belt, fitted to flight 6

`firmware/scripts/fit_tight.py`, `motion.tight`, `MODEL_BELT=tight`: a slack of 0.3 to 1.2 counts, static friction 1.8 times and rolling friction 2.3 times the loose belt's. With
it 2.9.2 told 8.5 counts falls or is stopped in 24 of 32 simulated runs (flown: 2 of 2), told 1.0 it falls in 1 to 3 of 32. **What does not fit**: standing, the model rocks 6.1 mm
as a flight is measured, where 1.5 flew (the loose belt: 3.0 for 2.2); it needs 1300 PWM to start the wheel (912 to 984 flew); and its drives are cut by spent reaction wheels 8
times a run (flown: 3 in 44 drives). No friction tried mends the rocking. So the model is too dark about turns on the tight belt, and its two versions are compared with each other.

## 2. What 3.0.0 does differently

- **Nothing is told it** (CT-38). Page 6 begins at a slack of 1.0 count (was 8.5) and is only where the law's belief begins. A motor that stands for 35 ms under the push across
  the gap, grown to 750 PWM, has the belt against it: the belief comes down (told 8.5 on a tight belt: at 1 count within 1 to 3 s). Note 14 tells the slack it believes and the
  friction it reads while it rolls evenly (read and told, not yet used).
- **A push at a wheel that stands grows at once**: 110 PWM more in every tick, and a kick that started nothing is 1.25 times larger next time (1.04). On a taut belt only.
- **It holds its place 5 times as firmly while it stands and turns**, and its speed 1.2 times, on a taut belt only. A firmer hand on the lean (1.3) brought the shake back.
- **Faster**: the dash and the runs plan 25 counts a tick, 0.33 m/s (21.5). SF-5 stops at 38 for 100 ticks and 55 for 10 (25 and 40; the owner allows 45 and 60). Plans of 28
  and 31 reach 0.37 and 0.38 m/s on legs of 1.46 m, no more on 83 cm, and meet the landing's walls: so far the simulation carries.
- **A plan waits for its wheel** (CT-39). On the tight belt the wheel gets up to speed half as fast as the dash's plan; a plan far ahead was taken for a wall, and the gentle
  answer to a wall let the robot fall forward. Now a plan that is ahead by 30 % of its speed (3 counts a tick at least) gets no faster. Laps, 360 runs: whole 333, now 342 to 347.
- **The trim sideways may follow the floor by 2.2°** (1.5): where the floor moves the balance point by 2° the trim stood at its limit; 9 of 72 such runs fell sideways, now none.

**Tried and not taken**: the slack read from the body's answer to the motor; a belief that creeps back up; the read friction used in the push; no let-down before a drive (7 of
24 fell); seven settings of the catch at a wall (61 to 84 of 120 runs whole, 2.9.4 at its speed 92: **a wall at 0.33 m/s costs 4 runs in 10**); a narrower start window sideways.

## 3. Why turns got worse on the tight belt (flight 6's own data), and what was tried

Quarter turns asked 3 s apart find the reaction wheels still wound from the turn before: A + B at the order was 13, 56, 106, 164 in a row of four, so the later ones wait, or go
the wrong way first. The let-down between turns ran at 30 units a second where the loose belt's had 43, because it is paid for by the drive wheel's grip, and after a quarter turn
to the left the drive wheel drifts back 1.8 cm in 3 s with the pitch unchanged: the "c". 2.9.4's softer law is not the cause. 3.0.0's answer is the firm hold on the place, which
is kept through a turn. **Tried on the turn law, each no better than chance on 960 runs, none taken**: a faster let-down (it slides the body), a calmer one, a limit on the
steering while the wheel is off its place, a sweep that rolls with the wheel, a wait in the app until the wheels are down. **A full turn** needs the wheels twice: after a turn
the same way it waits 6 to 10 s, after a quarter turn the other way 1.7 to 3.2 s, and is then one sweep in 17 of 24: the pirouette show is built on that.

## 4. The numbers (simulated, tight belt, the same 32 robots; flight 4's four runs, 128 a version)

| | Flown, flight 6 (2.9.4) | 2.9.4, told 1.0 | 3.0.0, told nothing |
|---|---|---|---|
| Quarter turns clean; the wheel's way (9 in 10 within) | 14 of 32; 2 cm, up to 4 | 66 in 100; 1.8 cm (4.6) | 59; 1.3 cm (2.6) |
| Half turns clean; the wheel's way | 21 of 32 in 3 s | 57 in 100; 2.5 cm (6.6) | 70; 1.6 cm (3.2) |
| A drive waits more than a second | 14 of 24 | 8 in 100 | 9 |
| Top speed; six laps of 83 cm | 0.28 m/s; 224 and 229 s | 0.27; 243 s | 0.30; 216 s |
| The catch; beside the line | 2.6 to 11.8 cm | 5.3 cm; 2.5 cm | 3.3; 1.8 |
| Runs whole; fell | 7 of 7 under way | 113 of 128; 11 | 120; 7 |
| Six patterns, 960 runs, whole | | 886 | 927 |

Flight 7's seven runs, 224: **219 whole, 3 fell**; ten spins 195 and 197 s, the shows 73, 92 and 88 s. The start: 84 of 100 holds start within 3 s and stand. On the loose belt,
told 8.5, it is 2.9.4's law and the model's acceptance tests pass as they did; told nothing there it stands and shakes.

## 5. The app's part

3.0.0 is the open firmware for the app (2.0.0 to 3.9.9; the stock program has no version on its fourth page). Flight 7's patterns: ten spins left, ten right, out and back faster,
turns the same way, three shows (the pirouette, the eight, the dance); a chosen show is flown alone. After ten spins the arrow keys turn it by 5° a press and the up arrow gives
the gyro's scale ([decision 66](../development/decisions.md)). No calibration at a wall in the day, no ritual. The simulator plays 3.0.0; the day is rehearsed in tests.
**A smarter way to the scale while it balances**: none was found that needs no outside reference; the floor under ten turns is the reference, and the owner's eye closes it.

## 6. Not done, not reached

Nine clean turns in ten; a full turn in one movement every time; a belt that gets looser in mid-run (the belief only comes down); the catch and the missed start (as they were);
0.5 m/s (0.33 planned, 0.30 reached on 83 cm). The two pages name 3.0.0 and tell it their loose belt; the rest of them is OPUS NEXT in the ledger.
