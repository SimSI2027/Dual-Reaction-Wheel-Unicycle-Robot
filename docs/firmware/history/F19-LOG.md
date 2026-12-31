# F19: open firmware 3.0.0: it adapts by itself, holds its place, drives faster, and the shows

Clean room, one night, one agent, no robot (the owner's order of 2026-12-28: "only forward"). One page. The plan it ends in: [FLIGHT-7](FLIGHT-7.md).
**3.0.0: its bytes, sum and commit are in the [ledger](../../development/LEDGER.md). Built, not written.**

## 1. The model's belt, fitted to flight 6 twice

**The first fit** (`MODEL_BELT=first`): no slack, and a drive train that sticks 1.8 and 2.3 times as much. Most of the night's choices were made on it. **The second fit, late in
the night** (`MODEL_BELT=tight`, `motion.TIGHT`), from what flight 6's fast data shows: **the wheel stands for 0.4 to 1.0 s at a time under a steady 360 to 540 PWM while the lean
drifts by half a degree** (41 stretches in 740 s), then rolls on at 1 to 3 counts a tick. The body is balanced by the motor's torque against a wheel the floor holds; a drive
train that sticks in itself cannot do that, its robot hops. So the hold is put under the wheel (0.6° of lean), and the drive train's own friction rises 1.2 and 1.5 times.

| As flown is measured | Flown, flight 6 | First fit | Second fit |
|---|---|---|---|
| PWM to start a standing wheel; to roll at 1 to 4 counts a tick | 912 to 984; 726 to 775 | 1300; 715 to 749 | 1056 to 1104; 742 to 763 |
| Rocking while it stands (2.9.4) | 1.5 mm | 6.1 | 2.2 |
| 2.9.2 told 8.5: fell or was stopped; told 1.0 | 2 of 2; none of 10 by the belt | 24 of 32; 1 to 3 | 23 of 32; 5 |
| 2.9.4: a drive waits more than a second; seconds that shake | 14 of 24; 2 of 1,547 | 8 in 100; - | 22 in 100; 0.6 in 100 |

Still wrong: 2.9.4's quarter turns are clean 85 times in 100 where 14 of 32 flew, and six laps take 260 s for 224 and 229. **Refit it to flight 7's black boxes.**

## 2. What 3.0.0 does differently

- **Nothing is told it** (CT-38). Page 6 begins at a slack of 1.0 count (was 8.5) and is only where the law's belief begins. A motor that stands for 35 ms under the push across
  the gap has the belt against it: the belief comes down. Note 14 tells the slack it believes and the friction it reads (read and told, not yet used).
- **A push at a wheel that stands grows at once**, by 30 PWM in every tick; a kick may be 2.0 times gain 9 (1.6). **110 a tick, a kick a quarter larger each time and up
  to 3.0 were built first and taken back on the second fit**: where the floor holds the wheel they are blows, and 2.5 % of the seconds shook (flight 5's shake had 4).
- **It holds its place 5 times as firmly while it stands and turns, beyond 2 mm of it** (on the very place a firm hold hunts), and its speed 1.2 times; on a taut belt only.
- **Faster**: the dash and the runs plan 25 counts a tick, 0.33 m/s (21.5). SF-5 stops at 38 for 100 ticks and 55 for 10 (25 and 40; the owner allows 45 and 60). Plans of 28
  and 31 reach 0.37 and 0.38 m/s on legs of 1.46 m, no more on 83 cm, and meet the landing's walls: so far the simulation carries.
- **A plan waits for its wheel** (CT-39): a plan far ahead of its wheel was taken for a wall, and the gentle answer to a wall let the robot fall forward. **3 counts a tick
  ahead was built first**: a wheel the floor holds glides at 1 count a tick under 500 PWM, the plan stood 3 ahead and the push never grew, so drives crept for 3 to 5 s. Now 6.
- **A wheel that sticks is no wall** (CT-23): as it sets out it lags its plan by 5 to 8 counts a tick while the motor works; that was "a wall", and the gentle answer let
  the robot fall forward: 51 of 512 simulated runs with drives. The effort rule now needs 80 ms and 800 PWM (40 and 500): 8 fall, and the wall run is no worse (82 of 128 for 72).
- **The trim sideways may follow the floor by 2.2°** (1.5): 9 of 72 runs on a floor that moves the balance point by 2° fell sideways, now none.

**Tried and not taken**: the slack read from the body's answer; a belief that creeps back up; the read friction used in the push; no let-down before a drive; seven settings of
the catch at a wall (**a wall at 0.33 m/s costs 4 runs in 10**, 2.9.4 at its speed 2; first fit); a narrower start window; a gentler kick while it stands.

## 3. Why turns got worse on the tight belt (flight 6's own data)

Quarter turns asked 3 s apart find the reaction wheels still wound from the turn before (A + B at the order: 13, 56, 106, 164 in a row of four), so the later ones wait, or go
the wrong way first. The let-down between turns ran at 30 units a second where the loose belt's had 43, and after a quarter turn to the left the drive wheel drifts back 1.8 cm
in 3 s with the pitch unchanged: the "c". It rolls slowly against its friction, and the gentle hold on the place lets it; 2.9.4's softer law is not the cause. 3.0.0's answer is
the firm hold on the place, kept through a turn. **Tried on the turn law, each no better than chance on 960 runs, none taken**: a faster let-down, a calmer one, a limit on the
steering while the wheel is off its place, a sweep that rolls with the wheel, a wait in the app. **A full turn** needs the wheels twice: after a turn the same way it waits 6 to
10 s, after a quarter turn the other way 1.7 to 3.2 s: the pirouette show is built on that.

## 4. The numbers (simulated, the second fit, 64 robots no choice was made on; flight 4's four runs, 256 a version)

| | Flown, flight 6 (2.9.4) | 2.9.4, told 1.0 | 3.0.0, told nothing |
|---|---|---|---|
| Quarter turns clean; the wheel's way (9 in 10 within) | 14 of 32; 2 cm, up to 4 | 85 in 100; 0.8 cm (2.1) | **78**; 0.8 cm (2.0) |
| Half turns clean; the wheel's way | 21 of 32 in 3 s | 59 in 100; 1.3 cm (4.4) | 72; 1.1 cm (2.6) |
| A drive waits more than a second | 14 of 24 | 22 in 100 | 16 |
| Top speed, 9 drives in 10; six laps of 83 cm | 0.28 m/s; 224 and 229 s | 0.27; 260 s | 0.28; 252 s |
| The catch (9 in 10 within); seconds that shake | 2.6 to 11.8 cm; 0.1 in 100 | 3.2 cm (7.7); 0.6 | 2.5 (5.4); **1.1** |
| Runs whole; fell | 7 of 7 under way | 219 of 256; 20 | 239; 10 |

Flight 7's seven runs, 448: **424 whole, 14 fell, 7 starts not taken**; ten spins 154 and 153 s, the shows 71, 96 and 92 s. **"The eight" loses 9 of 64**: CT-23's second
rule (the wheel 4 cm behind its plan) still takes a lagging wheel for a wall there; one more number mends it on one set of robots and not on another, so it is left.
A second set of 96 robots, turns only: quarter turns 83 (2.9.4: 84), half turns 82 (69), shake 1.1 (0.6) again. **The firm hold costs quarter turns** (without it 85 to 88
in 100 clean) and pays in runs with drives (the wheel's way in a turn 2.3 cm for 4.1, 16 runs more whole in 512). On the first fit: 123 of 128 whole; the loose belt, told
8.5: 2.9.4's law, 46 of 48; the tight one, told 8.5: 44 of 48.
**The first set of 32 robots, on which the night's numbers were chosen, said 116 of 128 and 217 of 224: too kind.** The last choices were made on 512 fresh runs each.

## 5. The app's part, and what is not reached

3.0.0 is the open firmware for the app (2.0.0 to 3.9.9; the stock program has no version on its fourth page). Flight 7's patterns: ten spins each way, out and back faster, turns
the same way, three shows; a chosen show is flown alone. After ten spins the arrow keys turn it by 5° a press and the up arrow gives the gyro's scale
([decision 66](../../development/decisions.md)). No calibration at a wall in the day, no ritual. **A smarter way to the scale while it balances**: none was found that needs no outside
reference; the floor under ten turns is the reference, and the owner's eye closes it.
**Not reached**: nine clean turns in ten (the model says 78 and is not to be believed yet); a full turn in one movement; a belt that gets looser in mid-run; the
catch and the missed start (as they were); 0.5 m/s (0.33 planned, 0.28 to 0.31 reached on 83 cm). The two pages name 3.0.0; the rest of them is OPUS NEXT in the ledger.
