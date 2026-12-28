# Flight 7: log

2026-12-28, 10:57 to 11:42: [its plan](../FLIGHT-7.md). Bench mode, the owner at the robot, one typed sentence for the day. A short log by the owner's order: the analysis is the next session's (clean room).

**The outcome: 3.0.0 flew with nothing told and fell in no run, turns cleanly and keeps its place in a turn; and it balances front to back more jaggedly than 2.9.4 did. The owner: "last time was smoother", "poor performance
generally". The flight's last condition, as smooth as flight 6, is not met. 3.0.0 is on the robot; the jaggedness is the first thing to mend.**

## The write

3.0.0, 121,172 bytes, SHA-256 `301b24d0e2e4f13663b081061cb83b7d9990177364dbc5007aef582eb01b376f`, 108 s, 0 bytes different when read back; confirmed by itself before the app connected. The way back is 2.9.4 (it must be told 1.0 on page 6). The write tool is locked again.

## Every run

The tension wheel on the belt, page 6 told nothing, 50 readings a second (16 of 57,710 rows lost, all in run 1). "Home" is the robot's own count at the end of "come home".

| Plan | Run | Battery | On its wheels | Result | Home | Seconds that shake |
|---|---|---|---|---|---|---|
| 1 | ten spins left | 25.0 V | 220 s | **ten spins whole and the scale taken; then not played to its end**: the app took the up arrow for driving, the owner drove by hand and pressed Space | not driven | **33 of 219** |
| 2 | ten spins right | - | - | **not flown**: the list was set to begin at run 3 | - | - |
| 3 | out and back, faster | 24.7 V | 162 s | whole | 1 cm, 3.8° | 2 of 160 |
| 4 | turns the same way | 24.6 V | 84 s | whole | 3 cm, 2.0° | **9 of 83** |
| 5 | the pirouette | 24.5 V | 85 s | whole | 3 cm, 0.2° | 1 of 84 |
| 6 | the eight | 24.4 V | 87 s | whole at the second start (the first was 13.8° off after 0.4 s) | 8 cm, 0.9° | 6 of 85 |
| 7 | the dance | 24.3 V | 94 s | whole | 1 cm, 0.0° | 1 of 92 |
| more | the pirouette | 24.3 V | 80 s | whole | 5 cm, 6.2° as it came home; 22° off at the end | 0 of 79 |
| | the eight | 24.2 V | 78 s | whole | 9 cm, 0.3° | 1 of 76 |
| | the dance | 24.2 V | 98 s | whole | 6 cm, 0.5° | 2 of 96 |
| | the pirouette | 24.1 V | 84 s | whole | 3 cm, 1.5° | 2 of 82 |
| | the eight | 23.9 V | 84 s | whole | 8 cm, 0.5° | 2 of 82 |

**12 starts: 10 whole runs, one ended by the owner, one start not caught, no fall under way.** The owner ended the day at 23.8 V.

## Flown on flight 6, simulated, flown now

"Clean" and the drives by [flight_report.py](../../../firmware/scripts/flight_report.py), the way by [jagged.py](../../research/data-pack/scripts/jagged.py). Middle; in brackets nine in ten under.

| | Flown, flight 6 (2.9.4, told 1.0) | Simulated, 3.0.0 | Flown now (3.0.0, told nothing) |
|---|---|---|---|
| Quarter turns clean | 14 of 32 | 78 in 100 | **46 of 47** (run 4, the same run as flight 6's: 16 of 16) |
| Half turns clean; done in 3 s | 20 of 30; 21 of 32 | 72 in 100 | **11 of 14; 13 of 15** |
| The wheel's way in a quarter turn | 1.6 (5.0) cm | 0.8 (2.0) cm | **1.5 (2.7) cm**; in run 4 alone 1.1 (1.7) |
| The wheel's way in a half turn | 3.6 (7.1) cm | 1.1 (2.6) cm | **1.9 (3.3) cm** |
| Drives that waited over 1 s | 14 of 24 | 16 in 100 | **13 of 65** (the laps alone: 5 of 12); the longest 4.8 s |
| Top speed on 83 cm, the mean of half a second | 0.24 (0.25), at most 0.26 m/s | 0.28 m/s; these laps 0.31 | 0.25 (0.27), at most 0.29 m/s: **hardly faster** |
| Six laps | 224 and 229 s, 24 s of rests in each | 225 s, no rests | **162 s, no rests** |
| The catch | 4.7 to 11.8 cm | 2.5 cm | **0.7 to 4.3 cm** |
| **Seconds that shake** | **2 of 1,547** (both firmwares) | 1.1 in 100 | **59 of 1,138 (5 in 100)**; 57 of them while it stands |
| Whole runs; falls | 7 of 7; none | 424 of 448; 14 | 10 of 11; none |

## The jagged balance

It is in the data, front to back, while the robot stands (`python docs/research/data-pack/scripts/jagged.py`). A flip: the drive's command changes by more than 300 PWM in 40 ms, the other way than the last such change.

| While it stands | Flight 6, 2.9.4 | Flight 7, 3.0.0 | Turns the same way: flight 6 | flight 7 |
|---|---|---|---|---|
| Seconds with 4 flips or more | 51 of 548 (9 %) | **287 of 707 (41 %)** | 22 of 168 (13 %) | **48 of 77 (62 %)** |
| Flips a second | 0 (3) | 2 (9) | 1 (4) | 5 (8) |
| The body's rate front to back, deg/s | 2.0 (3.1) | 3.0 (5.4) | 2.2 (3.1) | 3.4 (5.3) |
| Rocking of the drive wheel, mm | 1.3 to 1.7 | 1.8 to 2.3 | 1.4 | 2.0 |

- **Not in the drives and not while it creeps**: no second of 376 there shook.
- "Stands" is: the drive wheel hardly rolls. A turn on the spot is in it. In the ten spins the shaking is spread over all of them; as the owner drove by hand it was nearly gone (1 of 53 seconds).
- **What is new in 3.0.0 while it stands, and so what to look at first**: the hold on the place five times as firm beyond 2 mm (`SLACK_TAUT`, `PLACE_FIRM`), the push that grows by 30 PWM a tick at a wheel that stands (`STUCK_GROWS`), the
  kick up to 2.0 times (`KICK_MOST`), the hold on the speed 1.2 times (`SPEED_FIRMER`). Which of them it is has **not** been worked out here. F19 foresaw the price (0.6 to 1.1 in 100 simulated); flown it is five times that.
- **The trade**: the same firm hold is, by F19's figures, what keeps the wheel in its place in a turn. The clean turns and the small "c" should be kept as the jaggedness goes.

## What it learnt

- **Its belt (note 14)**: the slack stayed at 1.0 count in every run: it began there and nothing changed it. The friction it reads went to and fro between 104 and 209 % of the model's.
- **The gyro's scale**: **to the left +0.4 %** (+15 of 4000: 3,586.3° counted in ten turns, set straight with the arrows); told to the robot and flown with from run 3 on (note 13). **To the right: not measured**, told as 0.

## The app

- **A trap, mended on the spot**: the up arrow that says "it faces as at the start" was still down as "come home" began, and the app read it as "you drive now". The direction keys now count again only once they rested for 2 s (`SafetyController.Align.cs`, two tests).
- Closing the app for that cut run 1's black box short: 3 of 6 slots. All others are whole.
- The shows go round until the battery no longer arms, and leave the eight out once it broke off (it never did).
- The rehearsal on the screen ended in run 3 of 7: a Space at the PC. The whole day passes in the tests.

## The owner's words

- After the third eight: "thats enough testing"
- Asked whether it was as smooth as last night, whether the small "c" is smaller, and which show was the best: "last time was smoother. this time there was a lot of jaggered movemnts on the forward to backwards balance. poor performance
  generally. but look at the data and lets move on, the jaggered movements should show int he data and should be addressed." (The "c" and the best show: not answered.)

The recordings and black boxes: [2026-12-28-a](../../research/data-pack/incoming/2026-12-28-a/README.txt) (run 1) and [-b](../../research/data-pack/incoming/2026-12-28-b/README.txt) (the rest).
