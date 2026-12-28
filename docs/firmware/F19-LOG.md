# F19: open firmware 3.0.0: it adapts by itself, holds its place, drives faster, and the shows

Clean room, one night, one agent, no robot (the owner's order of 2026-12-28: "only forward"). One page. The plan it ends in: [FLIGHT-7](FLIGHT-7.md).

## 1. The model's belt, fitted to flight 6

`firmware/scripts/fit_tight.py`, `motion.tight`, `MODEL_BELT=tight`: a slack of 0.3 to 1.2 counts, static friction 1.8 times and rolling friction 2.3 times the loose belt's. With
it 2.9.2 told 8.5 counts falls or is stopped in 24 of 32 simulated runs (flown: 2 of 2), told 1.0 it falls in 1 to 3 of 32, and on the loose belt in none of 128. What does not
fit: the model needs 1300 PWM to start the wheel where 912 to 984 flew.

## 2. What 3.0.0 does differently (CT-38)

- **Nothing is told it.** Page 6 begins at a slack of 1.0 count (was 8.5) and is only where the law's belief begins. A motor that stands for 35 ms under the push that crosses
  the gap, grown to 750 PWM, has the belt against it: the gap counts as closed and the belief comes down (told 8.5 on a tight belt: at 1 count within 1 to 3 s). It tells what it
  believes (note 14: slack, and the friction it reads while it rolls evenly; the friction is read and told, not yet used).
- **A push at a wheel that stands grows at once**: 110 PWM more in every tick while the body leans or a drive is on, and a kick that started nothing is 1.25 times larger next time
  (was 1.04). Only on a taut belt (belief under 2 counts): on a slack one a push that grows fast is a blow.
- **It holds its place firmly while it stands** (5 times the gain on the place) and its speed 1.2 times as firmly, on a taut belt only. A firmer hand on the lean (1.3) brought
  the shake back and was not taken.
- **Faster**: the dash and the runs plan 25 counts a tick, 0.33 m/s (21.5). SF-5 stops at 38 for 100 ticks and 55 for 10 (25 and 40; the owner allows 45 and 60). At 30 counts a
  tick 3 of 12 simulated runs fell, and legs of 1.04 and 1.46 m spent the reaction wheels: so far the simulation carries.
- A drive by distance goes on after spent wheels 8 times (4), and is leashed 0.8 m further out.

**What was tried and not taken**: the slack read from the body's answer to the motor (3 to 7 counts on a tight belt: the sway of the belt answers too); a belief that creeps back
up; the read friction used in the push (a tight belt looks like a weak motor to the strength it learns already, and that helps); no let-down before a drive (7 of 24 fell).

## 3. The numbers (simulated, tight belt, robots no choice was made on)

| | 2.9.4, told 1.0 | 3.0.0, told nothing |
|---|---|---|
| Quarter turns clean; the wheel's way | 68 in 100; 1.5 cm | 66 to 71; 1.1 to 1.3 cm |
| Half turns clean; the wheel's way | 55 in 100; 2.1 cm | 62 to 71; 1.5 to 1.7 cm |
| A drive waits more than a second | 11 in 100 | 9 to 12 |
| Top speed, laps of 83 cm | 0.30 m/s | 0.31 |
| Flight 4's runs whole; fell | 40 of 48; 6 | 42 of 48; 4 |
| Told 8.5 on the tight belt (flight 6's falls) | 12 of 32 fell, 12 stopped | 20 of 24 whole |

On the loose belt, told 8.5, it is 2.9.4's law, and the acceptance tests of the model's slack belts pass as they did; told nothing there it stands and shakes.

## 4. The app's part

3.0.0 is the open firmware for the app (2.0.0 to 3.9.9). Flight 7's patterns: ten spins left, ten right, out and back faster, turns the same way, three shows (the pirouette,
the eight, the dance); a chosen show is flown alone. After ten spins the arrow keys turn it by 5° a press and the up arrow gives the gyro's scale (`SafetyController.Align.cs`;
two frames more for command 10: ±5°). No calibration at a wall in the day. The simulator plays 3.0.0, and the day is rehearsed in tests (`Flight7RehearsalTests`).
**A smarter way to the scale while it balances**: none was found that needs no outside reference; the floor under ten turns is the reference here, and the owner's eye closes it.

## 5. Not done, not reached

Nine clean turns in ten (71 and 62 to 71); a pirouette in one movement (a full turn is still several sweeps, 10 to 14 s); a belt that gets looser in mid-run (the belief only comes
down); the catch and the missed start; 0.5 m/s. The app in the browser still flies flight 6's day.
