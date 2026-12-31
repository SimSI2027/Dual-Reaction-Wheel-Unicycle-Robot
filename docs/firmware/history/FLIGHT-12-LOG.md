# Flight 12: log

2026-12-31, 15:31 to 16:30: [its plan](../FLIGHT-12.md). Bench mode, the owner at the robot, one typed sentence for the day.

**The outcome: 17 minutes on its wheel with 3.7.0. The limit run flew all six ladders. It leant and came back from 12° in a hard stop, 15° in a slow stop, 14° in a circle.
The last run, the free ride, left the landing and went down the stairs; one minute afterwards showed nothing broken.**
**What stopped the leaning front to back was the motor, five times of five: at full command the wheel runs 0.73 to 0.79 m/s and no faster, and the model believed 0.90.**
**What cost most is a rule of ours: after one restless second the robot drives gently for a whole minute. It explains flight 11 as well.**

3.7.0: 148,300 bytes, SHA-256 `962327c2ab0ccff1ac38410d5aa8b1c3b184251b95ffe77ce4dd1b586c5f8ca8`, 116.4 s, 0 bytes different when read back; confirmed by itself. The way back is 3.6.0. The write tool is locked again.

**On the day** ([decision 83](../../development/decisions.md)): the owner's four additions to the plan; the app got a button "The rest at 10 kHz" and its demo robot became 3.7.0. The robot lay switched on for 12 min 54 s
before its first start. **At 20 kHz it stood rougher** than at 10 (its rate front to back 3.5 for 2.5 °/s, the command's spread 804 for 517, one block each; the 20 came first after the start, so it is not a clean
comparison), over the bound written down before: everything from the long lean of run A on was flown at 10 kHz.

## Every run

50 readings a second, none missing in the link test; all black boxes whole. Battery 25.0 V at the start, 23.6 at the end: it was not empty. Data: [2026-12-31-a](../../research/data-pack/incoming/2026-12-31-a/README.txt).

| File | Run | On its wheel | Score | What ended it |
|---|---|---|---|---|
| 00 | A: the sound, hard stops, the long lean | 133 s | 85 | the drive at its limit for half a second (reason 6), the body 2° from upright |
| 01 | A: the slalom | 1.4 s | - | the start: let go 5° to the left while it was swung upright; the robot took that for its balance point (2.4 became 7.5°) and its wheels ran to 116 |
| 02 | A: tight curves, turns on the spot, a circle | 187 s | 90 | reason 6 again, in a straight drive, the body 1.5° from upright. Third break-off: run A was over. **Circles to the right and the spiral were never flown, nor the slalom in run A** |
| 03 to 09 | B, the limit run | 501 s | 67 to 83 | seven rungs broke: the map below |
| 10 | C, the free ride | 184 s | 82 | **off its course and down the stairs** |
| -b 00 | after the stairs, by hand | 60 s | - | whole, at its time limit; stands as quietly as before (0.20° sideways for 0.18), no fault told |

## The map of the breaking point

The lean is counted from the balance point. Where it fell, the number is the lean it had planned and reached before the motor ran out; the body then rose to 6 to 11°, stood there while the wheel ran at its top, and tipped. Tables: `python firmware/scripts/lean_map.py <recording>`.

| Ladder | Rung | Whole | Largest lean | Speed, m/s | What ended it |
|---|---|---|---|---|---|
| **The hard stop** | 12° | yes | 12.1° | 0.77 | - |
| | 14° | no | 12.4°, then fell | 0.80 | **the motor**: 7,000 of 7,200 for 1.3 s, then the body |
| | 16° | no | 14.2°, then fell | 0.80 | **the motor**: 1.0 s at 7,000 |
| **The slow stop** | 14° | said so, **but not flown** | 3.5° | 0.17 | nothing: the gentle minute (below) |
| | 17° | yes | **15.0°** | 0.79 | - |
| | 20° | no | 16.4°, then fell | 0.80 | **the motor**: 0.9 s at 7,000 |
| | 23° | said so, **but not flown** | 3.4° | 0.17 | nothing: the gentle minute |
| **The long lean** | 12° | yes | 11.3° | 0.60 | - |
| | 14° | no | 13.6°, then fell | 0.76 | **the motor**: 0.8 s at 7,000. The app said "it hit something": that was the floor |
| | 16° | no | 14.9° in the start before it, whole; then 15.6° and fell | 0.74 | **the motor**: 0.7 s at 7,000. Again the floor, no wall |
| **The circle at speed** (20 cm) | 8° | yes, in the gentle minute | 5.8° sideways | 0.47 | - |
| | 10° | yes | 9.7° | 0.62 | - |
| | 11° | yes | 11.6° | 0.62 | - |
| **The tightest circle** | 15 cm | yes, 377° round | 13.7° | 0.62 | - |
| | 12 cm | said so, but **236 of 360°** | 13.9° | 0.63 | the plan cut it: the wheels were spent |
| **The catch** on the spot | 3, 4, 5° | yes | 3.5, 5.0, 6.6° | 0 | - |
| | 6° | no | 7.2° | 0 | **a rule**: a reaction wheel at 133 (the app stops above 120, the robot at 130) |
| | 7° | no | 8.3° | 0 | **a rule**: a reaction wheel at 142 |

| Held for sure | Simulated (16 robots on each judge) | Flown |
|---|---|---|
| The hard stop | 14 to 18°, 16 in the middle | **12°** |
| The slow stop | 17 to 23° | **17°** told, 15.0 leant; 20° broke, 14 and 23 say nothing |
| The long lean | 16° | **12°**; from standing it also leant 14.9° and was whole |
| Circles | all | all but 12 cm, which was cut |
| The catch | 5 to 7° | **5°** told, 6.6 leant |

**Why 12° and not 16.** To come back from a lean the wheel must run ahead of the body, and there is only the speed that is left. From 0.6 m/s one way to 0.79 the other there is enough for 12° and not for 14;
from 0.25 m/s, for 15° and not for 17. **How far it may lean is a question of the speed it has at that moment.** The app's "held 23 degrees" was wrong: a rung counts as whole if nothing broke, also if the robot did not lean.
Run C was not touched by it: it rode at 80 % of the lower of the hard stop's and the long lean's 12°.

## Predictions beside the truth (before any new fit)

| | Predicted | Flown | |
|---|---|---|---|
| Hard stop of run A | stands after 0.9 s (0.7 to 1.2), leaning 9° (7 to 11) | 0.96, 0.68, 0.76 s at 7.4, 9.7, 9.9° | right |
| Long lean of run A, to 0.45 m/s forward | 1.5 s (1.2 to 2.0), one lean of 8° (6 to 10) | 1.18 s, one lean of 10.4° | right, a little better |
| Held for sure, the hard stop | 16° (14 to 18) | 12° | **wrong** |
| ... the slow stop | 20° (17 to 23), ended by the drive at its limit | 17°, ended by the motor | right |
| ... the long lean | 16° (14 to 18) | 12° | **wrong** |
| ... the catch | 5° (4 to 7), ended by the wheels' stop | 5°, by that stop | right |
| The circle at speed, all three whole | 2 in 3 sure, top 0.5 m/s | all three, 0.52 to 0.53 while it turned | right |
| The tightest circle | 15 cm 2 in 3, 12 cm 1 in 2 | 15 cm; 12 cm cut at 236° | right, right |
| Full circles round within 10° | 6 of 11 (3 to 9) | 4 of 8, one of them on the spot | right |
| Break-offs in run B | 6 (3 to 9) | 7 | right |
| Run A whole | 2 in 3 sure | broken off three times | **wrong** |
| Falls in run A | 1 (0 to 3) | 3 | at the edge |
| The old law took it back, run A | once (0 to 4) | twice, both in the first seconds | right by number; **what it costs was not foreseen** |
| Jagged standing | 6 % (3 to 10) | 5 % (18 of 391 s) | right |
| The command's jumps | 140 standing, 280 at speed | 93 and 223 | **wrong**, better |
| Top speed, half a second | 0.60 m/s (0.55 to 0.64) | 0.70 in runs A and C, 0.79 in B | **wrong**: it ran away from its plan of 0.42 to 0.5 |
| Leans beyond 20.5° | in 2 rungs or more | only while it fell | **wrong** |
| 20 kHz by ear | quieter, 3 in 4 sure | the owner did not say | open |

## Set 8 in run A (and the ride), with intervals

| | Flown |
|---|---|
| Arcs of slaloms and curves within 4° of their order | **10 of 12** (55 to 95 %); against the sum of the orders 11 of 12 (65 to 99 %). Set 7 on flight 11: 73 of 95, 77 % |
| ... tight curves | 5 of 5 (57 to 100 %), 1.0° off in the middle; two of them slow, one made on the spot |
| ... the ride's slaloms | 5 of 7 (36 to 92 %) |
| Turns on the spot, 90, 180, 360° | 24 of 24 (86 to 100 %), 2.6, 4.3 and 6.5 s |
| Hard stops from 0.53 to 0.60 m/s | 0.76 s in the middle at 9.7° (flight 11: 1.6 to 2.3 s at 3°) |
| Rolling faster than 0.2 m/s it leant beyond 4° | **20 %** of the time, beyond 8° 6 % (flight 11: 8 %) |
| A leg of 1.46 m and stand | 3.6 s (4 of 4; flight 11: 6.0) |
| Take-backs, the whole day | 5 (flight 11: 44), all in the first 2.4 s of a start |
| Falls and stops, hits, false "walls" | A 3, B 7, C 1; no wall touched; two "walls" that were the floor |
| Jagged seconds | 5 % (flight 11: 10 %) |

**Set 8 does lean, and it moves in half the time.** Four of the nine blocks of run A were not flown, so the slalom and the spiral under set 8 stand on the ride's two slaloms alone, and circles to the right on run B's.

## The gentle minute

The guard gives the robot to the old law for a second when it shakes (note 25). What nobody had counted: **the strike is forgiven only after a minute without one, and until then every drive is gentle** (CT-51 (g)).
At 4 of 11 starts the guard struck within the first second, while the robot was still coming out of the hands.

| Drives of 73 cm and more | Within 60 s of a strike | Later, or no strike | Of the time on its wheel in such a minute |
|---|---|---|---|
| Flight 12, set 8 | **0 of 8** reach 0.5 m/s, 0.27 in the middle, lean 3° | **32 of 40**, 0.60 in the middle, lean 9.5° | 24 % |
| Flight 11, set 7 | 5 of 31, 0.40 | **15 of 15**, 0.58 | **73 %** |
| Flight 10, set 5 | 5 of 17, 0.37 | 3 of 5, 0.51 | 71 % |

That answers what flight 11's log left open ("what kept it gentle is not proven"). It spoiled two rungs of the slow stop and one circle.

## Rules as dials: what each number cost today

The sixteen numbers of [F28's log, section 18](../F28-LOG.md#18-rules-as-dials-for-f29), ranked again by what was flown.

| Rank now | Was | The number | What it cost on flight 12 |
|---|---|---|---|
| **1** | 1 | **The guard's hand-back, and its minute** | 240 of 1,011 s driven gently, two rungs without a result. The 12 half swings are not the matter any more, **the 60 s are** |
| **2** | 5, 12 | **The stop for a drive at its limit (100 ticks), with the 6,000 the command is held to unless the body falls** | ended two of run A's three blocks with the body 1.5 to 2° from upright; in 16 and 34 % of those ticks the command stood at exactly 6,000 with 1,000 to spare. With run A's three allowed break-offs it cost four blocks |
| **3** | 8, 15 | **The reaction wheels' stops** (130 at once; the app's 120) | ended the catch at 6 and 7°, both times |
| 4 | 4 | The wheels' purse | cut the circle of 12 cm at 236°; one circle of the ride was made on the spot |
| 5 | 3 | What the plan keeps back for a catch, the sprint at 38 | cannot be judged: at 10° of lean the wheel ran 0.2 to 0.3 m/s past its plan. **The reserve is counted from a top speed the motor does not have** |
| 6 | 14 | The run's own rules | run A ended after three break-offs, the owner's rule of the day; it did its work: run B was flown whole |
| 7 | 6 | The arc's own plan | arcs at 0.42 to 0.56 m/s, the lean 9.7 to 13.9°; nothing broke |
| 8 | 13 | The landing | **the other way round: a rule is missing.** Nobody watches the place (next chapter) |
| 9 | 7 | The wall's answer | two false "walls", both the floor after a fall: no cost |
| 10 | 9 | The lean outside a limit run | nothing ended by it; from standing 14.9° was whole |
| 11 | 2 | **SF-5**, second until today | **nothing, and it cannot: 70 and 95 counts a tick are beyond the motor's 59.** Of its numbers only 52 for 100 ticks can ever strike |
| 12 | 10 | SF-21's wait | nothing |
| 13 | 11 | The app's lean stop | nothing: it came after the fall each time |
| 14 | 16 | The kept radius | gone |

## Off course: why it went down the stairs

The owner: "it only crashed because it was off course". The robot's own count says so too.

- It was the ride's second slalom, begun to the right. By its own count it was 52 cm to the right after the first bend, where the figure needs about 15: each turn is ordered when the last one is reported done, and until the body
  answers the wheel rolls on at 45°. The third bend ended 7 to 10° too far. At the end it believed itself **2.4 m ahead and 68 cm to the right**, facing 50° to the right, at 0.2 to 0.5 m/s.
- The landing is free to 65 cm. Simulated, nine in ten stay within 48 cm to the right and the worst of 32 within 63.
- **So it knew that it was outside, and nothing listens to that.** Neither the firmware nor the app compares the place with the landing. That is the cheapest thing to add, and no camera is needed for it.
- Where it really was is not known; its sense of forward at that start was 8° from the first start's.
- **The stairs were not blocked well enough**; the checklist asks for it. From now on: something heavy that a rolling 0.7 m/s cannot push.
- The tumble made its angle sensor late seven times; the firmware told a hardware fault (flag 256) and refused every start until it was switched off, as built. After the next switch-on the fault was gone.

## Which way is forward: the gyro's zero and its warmth

| Start of file | On its wheel before | "Forward" moved since the start before | The zero in use, °/s | Warmth, °C |
|---|---|---|---|---|
| 00 | - | - | 1.88 | 30.2 to 31.6 |
| 02 | 134 s, and the bad start | +6.9° | 1.36 | 31.7 to 32.9 |
| 03 | 188 s | −7.9° | 1.36 | 32.1 |
| 04 | 41 s | +3.2° | 1.29 | 31.8 |
| 05 | 17 s | **+15.8°** | 1.32 | 31.4 to 32.2 |
| 06 | 89 s | **−27.4°** | 1.30 | 31.7 to 32.6 |
| 07 | 102 s | +9.3° | 1.39 | 31.8 |
| 08 | 16 s | −0.5° | 1.41 | 31.6 to 32.8 |
| 09 | 230 s | −3.8° | **0.68** | 32.1 |
| 10 | 8 s | −3.8° | **0.12** | 32.0 to 32.8 |
| -b 00 | the stairs, switched off and on | - | **2.89** | 29.9 |

- **It is not the warmth.** At 31.7 to 32.1 °C the zero was 1.36, 1.39, 0.68 and 0.12. A slope by temperature cannot follow that.
- **The zero jumps, by 0.5 to 0.7 °/s, three times, each time between two starts with a fall between.** 7 in 10 sure that the knock does it; the rest before the next start finds the new zero, so it does no harm
  there. A knock while it rides would: 0.5 °/s is 30° in a minute.
- **"Forward" does not run away with time**: the longest runs (188 and 230 s) moved it by 8 and 4°, runs of 17 and 89 s that ended in a hard fall backwards by 16 and 27°. Most of it is lost in the fall and in the hands. The hands set the robot
  down to a few degrees only, so less than about 5° says nothing here.
- Flight 11 went always to the left, 1 to 4° a minute, without falls. Today's signs are mixed. That slow part is not explained, and not contradicted.

## Which model is the robot?

`python algorithm/flight12.py`. The numbers of flights 9 to 11 foretold this flight's wheel to 2.8 counts a tick a quarter of a second ahead (flight 11: 1.7), and all candidates are too fast above 0.55 m/s.

| Held-out runs 3, 6, 9 | The drive, above 0.2 m/s | above 0.55 m/s | Speed at the full command of 7,000 |
|---|---|---|---|
| Flown | | | **55 to 59 counts a tick, 0.73 to 0.79 m/s** |
| F23's, which the law uses | 3.29 | 3.51 | 65.5, 0.87 |
| With flights 9 to 11 | 3.07 | 3.52 | 68.0, 0.90 |
| Fitted again with flight 12 ([params-flight12.json](../../../algorithm/params-flight12.json), used by no law) | **2.98** | 3.46 | 67.4, 0.90 |

- **The new fit is hardly better, because the model has no battery.** The battery reads 24 V standing and 21 to 23.4 at full load; a drive whose speed follows the voltage is missing. Under hard lean the model's body is upright again where the real one fell.
- The drive's time constant 134 ms (148), the friction at rest 73 (67). Wheel B's motor reads weaker by a quarter (0.66 for 0.91 units/s² a PWM), A by an eighth: to be looked at before anything is built on it, the fit's weights may have moved with the hard catches.
- **At 20 kHz** the same 0.27 m/s took a command of 2,112 for 1,920 at 10 kHz, a tenth more, and the robot believed its drive at 0.6 to 0.9 of its strength. One block each, the 20 with a cold drive: a hint, no proof.

| A degree of turn costs, units of A + B | left | right |
|---|---|---|
| on the spot (26 turns) | 0.65 | 0.56 |
| 0.2 to 0.4 m/s (3) | 0.34 | - |
| above 0.4 m/s (14) | **0.29** | **0.35** |

Cheaper than flight 11 at speed (0.36 and 0.43), few of them; the right still costs more.

## The owner's words

> yes it tumbled down the stairs. can we just make sure nothing is broken, lets do 1 small 1 minute run
>
> generally, it looked good
>
> it only crashed because it was off course, looks good.

(As typed. Asked: which sound was better, the first two legs or the next two, and what was exciting, boring or bad? The sound he did not name.)

## For F29, in this order

1. **The gentle minute**: forgive a strike after a few seconds, and do not let the first two seconds of a start count as one.
2. **Plan the lean by the speed the motor has left**: its real top (0.75 m/s at 7,000 on a used battery), and the battery's voltage in the model. That gives the robot 15° where it is slow and stops it from asking 14° where it is fast.
3. **A fence**: the robot knows its place; at the landing's edge it stops, stands and comes home. The landing told once a flight.
4. **The command free up to 7,000 while the plan leans**, and the stop for a drive at its limit from the new limit.
5. **The slalom as one path**, so that a turn does not wait for the last one to be reported.
6. **A rung counts only if the lean was there** (four fifths of what was told) and the circle came round. That is the app's.
7. Rules as dials, in the order above. SF-5 needs none.
