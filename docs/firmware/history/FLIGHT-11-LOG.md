# Flight 11: log

2026-12-30, 21:39 to 22:44: [its plan](../FLIGHT-11.md). Bench mode, the owner at the robot, one typed sentence for the day.

**The outcome: 43 minutes on its wheel with 3.6.0, all five runs whole, no fall. Goals: no speed fall, met; no hit, missed (two); forward within 10° after each run, missed (one of four whole runs). The owner: "this was the best flight".**
**Set 7 turns better than set 5, now proven for a single order. The guard takes hard leaning for shaking and hands the robot to the old law: that is why it hardly leans.**

3.6.0: 149,432 bytes, SHA-256 `0ac8156190f09a38548df341b8f43361b909b6ec1a47cf3a2d8a09fb004b187a`, 116.9 s, 0 bytes different when read back; confirmed by itself. The way back is 3.5.0. The write tool is locked again.
**One deviation**: the gyro lay warm for 4 min 14 s before the first start, not 10 minutes.

## Every run

50 readings a second, none missing in the link test; all black boxes whole. Battery 25.1 V at the start; at the end it no longer armed.

| File | Run | On its wheel | Score | End | "Forward" moved since the start before |
|---|---|---|---|---|---|
| 00 | A, arcs and room | 488 s | 85 | whole | - |
| 01 | B: slalom under sets 7, 5, 5 | 184 s | 73 | **hit**, on the way home | +24° |
| 02 | B: slalom 7, turns, tight curves | 177 s | 87 | whole | +60° (after the hit) |
| 03 | C, first round | 610 s | 75 | whole | +12° |
| 04 | C, second round | 390 s | 65 | **hit**, in a ride's slalom | +24° |
| 05 | C, second round, the rest | 145 s | 88 | whole | +6° (after the hit) |
| 06 | C, third round | 579 s | 69 | whole | +3 to +4° |

## Predictions beside the truth (before any new fit)

| | Predicted | Flown | |
|---|---|---|---|
| The drive's time constant | 146 ms (130 to 165) | 148 (fitted afterwards) | right |
| The wheel's speed 0.25 s ahead, above 0.2 m/s | 2.0 counts a tick off (1.7 to 2.5) | **1.7** | right |
| Slalom arcs within 4°, set 7 | 75 in 100 (60 to 88) | 84 (64 of 76) | right |
| ... set 5 | 55 (35 to 70) | **25** (4 of 16) | **wrong**, too kind |
| Tight curves, set 7 | 90 (75 to 100) | **47** (9 of 19): 7 of 8 in runs A and B, 2 of 11 in the rides | **wrong** |
| Full circles whole | 1 in 4 | 1 of 4, and that one stood on the spot instead of rolling | wrong in substance |
| Leg of 1.46 m | 4.3 s (3.6 to 5.2) | **6.0 s**; 4.8 for the 14 fast ones, 6.5 for the 10 slow ones | **wrong** |
| Falls in A, B, first C | 2 (0 to 4), none at the drive's limit | 0, in all seven files | right |
| Hits in the same three | 1 (0 to 3) | 1 (2 in all) | right |
| "A wall" where there is none | 1 (0 to 3) | 0 | right |
| Jagged seconds while it stands | 8 % (5 to 12) | 10 % (108 of 1,088) | right |
| Taken back by the old law | 1.0 a minute | 1.03 (44 times) | right |
| The second start within 10° | 55 in 100 sure | 23° off | wrong |
| A start against the first, in the middle | 6° | **more than 100°**: 23, 83, 96, 120, 125, 130 | **wrong** |
| Top speed over half a second | 0.58 m/s (0.54 to 0.62) | 0.62 | right |
| Command beyond 6,000 | 10 times | at 6,000 or more 85 times, 0.16 s at most; 7,000 reached in six files | **wrong**, more often |
| Scores A, B, C | 78, 80, 75 | 85; 73 and 87; 75, 65, 88, 69 | right |
| Late control steps | none | no late step said; 8 late sensor samples in two moments, both in the last run. **The longest step is told over USB only, so it is not known** | right |

## The two hits (no fall, no false "wall")

Both are real contacts (19 in 20 sure): the body is thrown back at 60 to 90 °/s within 10 ms, more than gravity or the drive can do.

| | Block, set | Command before | Speed | Lean, front to back / sideways | A, B | Cause |
|---|---|---|---|---|---|---|
| 1 (file 01) | the slalom's way home, set 5 | 800 to 1,300 of 7,200 | 0.12 m/s | 0° / 0° | 48, 51 | By its own count 5 cm from its start. **It was not where it believed**: this fits a lost "forward" (24° before, 60° after). 7 in 10; what it touched is not known |
| 2 (file 04) | the ride's slalom, set 7 | 1,300 to 1,600 | 0.14 m/s | +1.5° / 0° | 16, 33 | **A cut arc.** The plan cut a turn of 90° right to 59°, its wheels were spent. The next, 90° left, was made whole, so it faced 77° left instead of 45 and drove into the left wall, 72 cm out where 65 are free. 9 in 10 |

What a plan cuts is owed, and made up on the spot only once the drive is over: the rest of the figure runs on a wrong heading.

## Set 7 against set 5, run B's slalom (one arc, one trial)

| Within 4° of | Set 7 | Set 5 | Difference (95 %) |
|---|---|---|---|
| its own order | **14 of 16** (64 to 97 %) | 4 of 16 (10 to 49 %) | **+62 points (+29 to +80): proven** |
| the sum of the figure's orders | 12 of 16 (51 to 90 %) | 8 of 16 (28 to 72 %) | +25 (−8 to +52): not proven |

Set 7 is 0.7° off in the middle, set 5 6°. When set 7 misses it misses by 28 to 90°: its wheels were spent (8 of 22), it was never begun (6), the old law took it back (6), other (2).

## For one law over all turning

| A degree costs, units of A + B | left | right |
|---|---|---|
| on the spot (78) | 0.60 | 0.61 |
| 0.12 to 0.2 m/s (20) | 0.52 | 0.83 |
| 0.2 to 0.3 m/s (37) | 0.42 | 0.70 |
| 0.3 to 0.4 m/s (19) | 0.34 | 0.45 |
| above 0.4 m/s (21) | 0.36 | 0.43 |

**Right costs more than left at every rolling speed**: the pull, which a plan can use.

| On the spot | Within 4° | Takes | A + B at the start → end | Most |
|---|---|---|---|---|
| 90° | 24 of 24 | 2.7 s | 31 → 16 (without sign) | 82 |
| 180° right | 11 of 11 | 3.4 s | −8 → 60 | 138 |
| 360° left | 16 of 16 | 5.8 s | 1 → −97 | 191 |
| 360° right | 17 of 17 | 6.8 s | −51 → 98 | 182 |

| Rolling circle | Asked | Turned | Speed | A + B | A degree |
|---|---|---|---|---|---|
| the eight, 15 cm | 360° left | 266° | 0.29 m/s | −10 → −92, most 148 | 0.35 |
| the eight, 15 cm | 360° right | 359°, on the spot | 0.02 | −89 → 81, most 123 | 0.44 |
| circle, 20 cm | 360° left | 250° | 0.34 | −10 → −77, most 136 | 0.26 |
| circle, 20 cm | 360° right | 241° | 0.29 | −54 → 90, most 100 | 0.48 |

**The tight curves of the rides began with the wheels already spent**: A + B stood at 59 to 124 the way this turn takes them in the ten misses, at 40 at most in the nine good ones. The order of the figure decides it.

**What the plan was doing when the old law took over** (44 times; 41 under set 7): 17 with an arc or just after (0.18 m/s, 25 °/s of tipping), 16 on a straight leg at 0.55 m/s (12 °/s), 10 braking or turning round (14 °/s), 1 on the way home.

## Why it hardly leans

- **Rolling faster than 0.2 m/s it leant less than 0.8° half the time, and beyond 4° in 8 % of it** (flight 10: 1.0°, 11 %). It accelerated harder than 0.9 m/s² in 1 % of the time; 9° of lean would give 1.0.
- **In every fast leg forward (11 of 11) the old law took the robot back once.** All four hard stops from 0.47 m/s or more came within half a second of it: they leant back 2.6 to 3.7° of the 8.9 planned and took 1.6 to 2.3 s (the limit is 0.68).
- The guard says "it swings" by the body's rate; the note in the code itself says that a sprint makes 10 to 15 °/s. **A limit made for standing judges a drive.**
- Nine of twelve legs back ran at 0.41 m/s and leant back 1°. That is the speed of the gentle plan; what kept it gentle is not proven.

## The sound

**The drive motor is switched 10,000 times a second, which people hear; the reaction wheels at 20,000, which they do not.** On top, the drive's command jumps by about 150 of 7,200 at every tick, 200 times a second; standing, 45 % of its movement is faster than 30 Hz.
No microphone was used, so which of the two the owner hears is not measured.

## Which model is the robot?

`python algorithm/flight11.py`: the numbers of flights 9 and 10 predict this flight best (1.66 counts a tick; 1.75 with flight 9 alone, 2.54 for the law's own). Fitted again with this flight ([params-flight11.json](../../../algorithm/params-flight11.json), used by no law) they
hardly move: the drive 148 ms, a twist of the tyre 180 for 234 °/s² a degree.

**Where forward goes**: lying still, the heading moves less than 0.1° in a minute and a half. So it is lost in motion or in the hands, always to the left, 1 to 4° a minute in the whole runs. What to do about it: [the way back to the start](../../research/RETURN-TO-START.md).

## The owner's words

> this was th ebst flight.  
> i would ove to see more leaning, i fell like we hardly into leaning anf acceleration to counter the lean.  
> start position was off. it was even more off with a deplited battery.  
> add something to have claude code search for open source ways to track where you started. i seen even little drones can find there way back, this should be much simpler. do the serach and come back with something solid.  
> we need to lean, lean, and more leaning.i do hear alot of chatter fromt he motors. frequency of the motors perhaps. very audible to humans, sounds bad.  
> in the future, we will always start from the rear center. move will be made based ont hat srting point.  
> balancing is pretty smooth. silk is ver smooth enough, so if we find issues, we fix them, and make sure we are snoother than silk babay.  

(As typed. Asked: what was exciting, what was boring, what looked bad?) The recording and black boxes: [2026-12-30-b](../../research/data-pack/incoming/2026-12-30-b/README.txt).
