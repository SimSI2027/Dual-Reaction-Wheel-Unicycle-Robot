# Flight 10: log

2026-12-30, 13:48 to 14:22: [its plan](../FLIGHT-10.md). Bench mode, the owner at the robot, one typed sentence for the day.

**The outcome: 26 minutes on its wheels with 3.5.0, in seven stretches; run A flew eleven minutes whole. Four ended early: two falls with the drive at its limit, two collisions on its right side. The law (set 6) does not yet beat the rules (set 5):
its quarter curves end almost exactly on their heading (0.3° off in the middle, set 5 5°), its slalom is no better, and its full circles are worse. The eight never fell.**

## The write

3.5.0, 147,452 bytes, SHA-256 `45cd2f9618a6ebb766afb7b26ab286feca298aa0d7c650f4257cf8e60b6b4e1b`, 116 s, 0 bytes different when read back; confirmed by itself. The way back is 3.3.0. The write tool is locked again.

## Every run

50 readings a second, no row missing, all black boxes whole. Score: orders done right of 100, in brackets simulated. Battery 25.1 to 23.6 V.

| File | Run | On its wheels | Result | Score |
|---|---|---|---|---|
| 00 | A, at speed, set 5 | 670 s | **whole**, 0.59 m/s, up to 10° sideways in the eight | **69** (89) |
| 01 | B: the slalom, set 5 | 15 s | **fell** in its first lap | 50 |
| 02 | B: curves 5, the eight 5, the slalom 6 | 135 s | **hit something on its right**, stopped by a reaction wheel at 128 | 74 |
| 03 | B: curves 6, the eight 6, the slalom 6, curves 6, the eight 6, the slalom 5, curves 5, the eight 5 | 437 s | **whole** | **82** (83 and 86 for the whole run) |
| 04 | C: the first ride, set 5 | 23 s | **fell** in its slalom | 40 |
| 05 | C: turns on the spot, a whole ride, turns on the spot, a ride | 205 s | **hit something on its right** at 0.5 m/s, stopped by a reaction wheel at 128 | - |
| 06 | C: turns on the spot; the ride was left out after its second break | 60 s | whole | 100 |

A Space ended the flight as run C was armed for its second round, the robot lying. So run C was not flown at full length.

## Set 5 against set 6

An arc counts as on its heading if it ends within 4°, 0.1 s after the robot says that its turn is over. Run B only, where the two flew in pairs; in brackets simulated on the two judges.

| | Set 5 (rules) | Set 6 (law) | How sure |
|---|---|---|---|
| The slalom's arcs on their heading | 6 of 11 (94 and 95 in 100) | 8 of 15 (100 and 96) | no difference |
| ... off by, in the middle | 3.9° | 3.8° | |
| Quarter curves, 20 and 15 cm asked | 2 of 4; 3 to 8° too far | **4 of 4; 0.1 to 0.7° off** | with run A's and run C's five more under set 5: every one of set 6's is better than every one of set 5's nine: 1 in 700 by luck |
| ... radius driven, speed, lean | 18 to 25 cm, 0.42 m/s, 4.8° | 16 to 26 cm, 0.33 m/s, 3.5° | |
| Both together | 8 of 15 | 12 of 19 | **6 in 10 only: not proven** |
| A + B for a degree | 0.40 | 0.39 | the same |
| Full circles of 15 cm | **2 of 4 whole**, two cut at 190° | none of 4: cut at 55 to 170° | set 6 is worse, as simulated |
| Standing, jagged seconds | 16 of 109 | 17 of 113 | the same |

- **Most arcs of the slalom began too slow for the law.** Set 6 needs 0.2 m/s; the app asked 0.6 s after the drive's order, and the wheel was often at 0.1 to 0.15 m/s then. Below that both sets are the same rules. Two of set 6's fourth arcs hardly turned at all (0 and 7° of 45).
- **The whole flight, set 5**: 16 of 36 arcs of up to 90° on their heading. In run A three arcs of 90° in the slalom were given up after 4 to 8°, each after a touch or at 0.1 m/s; the newest order wins, so what was missing was never made.
- **The eight did not fall, in five blocks with eight eights begun.** The danger that was simulated (a fall after the circles, wheels near 100) did not come, though A or B reached 102 and A + B 186. **One eight was whole**: run B's last, set 5: two circles of 15 cm at 0.16 m/s. Its second circle
  began with A + B at −124 and ended at +119: **wound to the far side, a full circle is paid for.** Run B's other second circles began near zero and were cut.
- **Turns on the spot are good**: 49 of 51 within 4°; a full turn takes 6.3 s in the middle, and the wheel stays within 3 to 7 cm.

## The four that ended early

The last two seconds before the motors went off (A, B in units; lean front to back / sideways, from where it balances).

| | Block, set | A | B | A + B | Speed | Lean | Cause |
|---|---|---|---|---|---|---|---|
| 1 | the slalom, 5 (file 01) | −6 to 31 | −10 to 30 | 0 to 41 | 0.33 to **0.65** | +4 → **−20.5°** / 3.5° | **the drive at its limit**: reason 1, the lean |
| 2 | the slalom, 6 (02) | 71 to 56, then −128 | 66 to 50, then 120 | 138 to 106, then −8 | 0.17 | 1 → −4° / 0.7 → **6.7°** | **a hit on its right side**: reason 3, a reaction wheel |
| 3 | the ride's slalom, 5 (04) | −22 to 22 | −9 to 30 | −12 to 50 | 0.27 to **0.63** | +4.5 → **−20.5°** / 2.2° | **the drive at its limit**: reason 1 |
| 4 | the ride's straight leg, 5 (05) | 12 to 27, then −88 | 21 to 30, then 128 | 35 to 60 | 0.50 | 1 → −6° / −0.4 → **5.6°** | **a hit on its right side**: reason 3 |

- **None came from spent reaction wheels.**
- **1 and 3 are one fault.** At the end of a slalom arc, planned at 0.42 m/s, the body tips forward by 4°. The drive runs after it with its full 6,000 PWM, reaches 0.64 m/s and has nothing left. The wheel is then too far ahead, the body falls back, and the command still pushes forward
  (3,600 of 7,200 at 8° back, 1,300 at 14°, 300 at 20°) where it had to brake. **About 30 times in the flight the command was at its limit, mostly at 0.5 to 0.65 m/s; two ended in a fall.** No knock is seen before the body was past 10°, so the wall is not the cause of these two.
- **2 and 4 are hits.** In 0.05 s the wheel stops and the body is thrown 6° to the left. The robot believed itself on its line (1 cm and 0 cm beside it), 1.4 and 0.9 m ahead, where the right-hand wall should have been 40 cm away. So its place or its direction was wrong: 10 to 20°, if it was the direction.
  **This is what the owner saw: it "forgot which direction was front".** Its own numbers cannot show it: it said "home, within 3°" just before.
- **Not proven, why.** Lying still the heading drifts by less than 0.02 °/s, so that is not it. Left: the direction in which it was let go is "forward" for the whole run; the scale of the gyro to the right was never measured (about 2,300° left and 1,900° right in file 05, 1,700 and 1,100 in 02); and what a touch does to the wheel's count.
- **It touched things 19 times** (note 2) and stood through 17: in run A twelve in "to and fro", at both ends of the leg, so that its legs were cut to about 1.3 m, and two in the slalom. Late in "to and fro" it faced 26 to 36° off by its own gyro and drove on so.

## Beside the limit of physics

| | The limit (9°, 0.56 m/s) | Simulated, set 5 | Flown |
|---|---|---|---|
| The leg of 1.46 m | 3.27 s | 3.9 and 4.2 s | **3.5**, 4.8, 5.0 and 5.1 s (run C's four whole legs; the last two with a small push) |
| The whole stop at its end, until it stands upright | 0.68 s from 0.5 m/s | 0.83 to 0.98 s | **0.62, 0.81 and 0.83 s**, from 0.6 m/s, leaning back 10 to 11°; 1.5 s in the leg with a push sideways |
| A hard stop with an order back, until the wheel stands | - | 0.60 s | 0.8 s from 0.51 m/s, 1.25 and 2.0 s from 0.60: the later ones leant back only 3° |

The stop is as good as simulated and near the limit (0.62 s is below it because it leant further than 9°). The leg is not: it ends 1 to 8 cm past its place and creeps back. **Top speed 0.61 m/s** over half a second (0.68 for a moment).

## Smooth?

| | Flight 6 | Flight 7 | Flight 8 | Flight 9 | **Flight 10** |
|---|---|---|---|---|---|
| Seconds that shake | 2 of 1,547 | 59 of 1,138 | 7 of 802 | 0 of 895 | **3 of 1,532** |
| Jagged seconds while it stands | 51 of 548 (9 %) | 287 of 707 (41 %) | 103 of 420 (25 %) | 9 of 358 (3 %) | **61 of 670 (9 %)** |
| The body's rate front to back, deg/s | 2.0 | 3.0 | 2.2 | 1.4 | **1.9** |

**Rougher than flight 9.** And the old law took the robot back for a second **27 times** (flight 9: 3), nearly always as a short drive or an arc tipped it.

**Drift**: 61 times home, by its own count 1.5 cm and 0.5° off in the middle, 8.6 cm and 3.1° at most, and no more at the end of eleven minutes than at the start. That count cannot see what the two hits show.

## Which model is the robot?

`python algorithm/flight10.py`; the numbers fitted again with this flight: [params-flight10.json](../../../algorithm/params-flight10.json), beside the old ones. No law was changed.

| | F23's (the law's) | With flight 9 | **With flights 9 and 10** |
|---|---|---|---|
| The wheel's speed 0.25 s ahead, counts a tick: all / above 0.2 m/s | 2.71 / 3.17 | 2.09 / 2.36 | **1.85 / 1.96** (held-out runs 1.99 / 1.96) |
| The drive's time constant | 80 ms | 125 ms | **146 ms** |
| A degree of lean, m/s² | 0.119 | 0.114 | 0.113 |
| A degree of turn at 0.3 and 0.45 m/s, units of A + B | 0.76, 0.50 | 0.75, 0.50 | **0.55, 0.38** |
| The pull while it rolls, units/s² of A + B | 10.1 | 10.2 | 9.0 |

- **The drive is slower at speed than any model before said.** The model before F23 (15 ms) is off by 5.9.
- **A degree of turn, flown**: 0.38 on the spot (mean of both sides), 0.55 at 0.2 to 0.33 m/s, 0.30 above (flight 9: 0.80, 0.46, 0.37); the new fit says the same, the old ones were too dear.
- **The pull, flown**: 8.0 units/s² to the left in the middle of 67 drives, as learnt (8.1).
- **With the drive at 146 ms the law has less in hand** than the proof says for 125 ms: the sensitivity peaks while driving are 1.85 at the motor, 3.6 at the gyro and 4.3 at the encoder (1.55, 3.0, 3.8). That fits faults 1 and 3.

## The owner's words

- To end the day: "thats enough testing. lets get whatwe have"
- What was exciting, what was boring, what looked bad: "it was generally excellent. the falls where because it banged int he side wall because it forgot which direction was front/forward. i think one run stopped because the speed was too much, this is all in the data"

The data says: two of the four were the wall, two were the speed.

The recording and black boxes: [2026-12-30-a](../../research/data-pack/incoming/2026-12-30-a/README.txt).
