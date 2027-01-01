# Flight 13: log

2027-01-01, 08:54 to 10:02: [its plan](../FLIGHT-13.md). Bench mode, the owner at the robot, one typed sentence for the day.

**The outcome: 34 minutes on its wheel with 3.8.0 and set 9. No fall in ordinary driving. All eight circles came round at the lean they were told, up to 15.4° to the left and 14.1° to the right.
Front to back it leant up to 14.9°, and nothing broke in ten rungs: the plan held it back, not the body.**
**The fence spoke 31 times and never with an edge nearer than 38 cm: it doubts its heading too much in a long run. It ended every slalom, both double circles and the circles on end.**
**The owner: "this was th best flight."**

3.8.0: 149,236 bytes, SHA-256 `0d71179d7df9953c41ccf21ddcd4190eaac1b3d8711366ac7a9ca6cf0e4b069d`, 116.8 s, 0 bytes different when read back; confirmed by itself. The way back is 3.7.0, or `67 01 08` without a write. The write tool is locked again.

**On the day** ([decision 86](../../development/decisions.md)): the owner's additions; the rest flown at 10 kHz by the rule written down before; and, after the fence had swallowed six circles, run B's blocks flown again as ten short runs, one to a start.
That got the circles, and the owner hated it (below).

## The owner's words

> this was th best flight. i especially loved the tight circles where it powers through the curve and sorta goes back where it came from, those seems to look the coolest. it looks good. sometimes after a hard run, it stops balances, and then there is an agressive push of the forward/backward wheel, seems alsmost unnecessary as it i was calm just a few ms before. look at the data and ia m sure it can show this. the tight circles are off the hook, love the. i absolutely do not like the short tests. i would like to tests to run as long as possible in a run. for specific tests i can understand and wont mind, like the tilt limit. we can set aside site just to do tilt limit testing etc. but lets try to collect data while the robot stands. i hate putting it down and starting the hole thing agian just for less than a minute, this is insane.

On the sound, 20 or 10 kHz: "20 seems good, but it seems to have some issues. lets work with what we can for now, we will dial in the sound later with video". Read as: 10 kHz, the calmer one, until a session for the sound, for which the owner brings in video.

## The push out of the calm

**The owner is right, and the recording shows it** (`python docs/research/data-pack/scripts/shoves.py`): 33 times in 838 s of calm the drive's command jumped past 2,500 with no order behind it, 23 of them at the end of a drive. The middle one of those 23:

| Time | What it does |
|---|---|
| -1.0 s | brakes, leaning 9.6° |
| -0.6 to -0.4 s | **stands, upright within 0.2°, calm, 4.4 cm past its target** |
| -0.4 to 0 s | tips 3.9° while the command creeps from nothing to 1,150 and the wheel hardly moves |
| 0 | **the command jumps to 3,840 from one reading to the next**; the wheel runs at 0.25 m/s, the body swings by 7° |
| +0.6 s | stands, 0.9 cm short of its target |

So it throws itself 5 cm back to the ordered mark, 2 to 5 s after the order, before it calls the drive done. It came with the leaning sets: flight 11 (set 7) 8 in 1,050 s of calm, flight 12 (set 8) 29 in 383 s.
**Measured: the overrun, the tipping, the jump. Not proven: which part of the law does it.** Two suspects: the stop's plan that ends 4 cm late and is then corrected by a lean of its own, and a command too small to move the belt until it lets go all at once. 4 cm is worth no shove.

## Every run

50 readings a second, the link clean; all black boxes whole. Battery 24.9 V at the start, 23.0 at the end (no longer arms). Data: [2027-01-01-a](../../research/data-pack/incoming/2027-01-01-a/README.txt), [-b](../../research/data-pack/incoming/2027-01-01-b/README.txt);
every block: `python docs/research/data-pack/scripts/rungs13.py`.

| File | Run | On its wheel | Score | What ended it |
|---|---|---|---|---|
| a 00 | A: 20, 10, 10, 20 kHz; ten rungs of the lean | 377 s | 85 | whole |
| a 01 | B: circles | 459 s | 70 | whole; the fence ended 10 of 11 blocks, 9 of them before the circle began |
| a 02, 03 | C: the catch | 24, 10 s | - | 7° and 8°: a reaction wheel |
| a 04 | C: a start | under 1 s | - | the angle sensor's stop (code 8). "Spins, slow" was not flown |
| a 05 | C: spins, dials, slaloms | 339 s | 76 | whole; the fence ended all eight slaloms |
| b 00 to 11 | run B's blocks, one to a start | 10 runs of 48 to 67 s, and one start that fell | 86 to 100 | whole |
| b 12 | D, the free ride | 272 s | 76 | whole |

## The largest lean, by speed

By the recorded pitch against where it stood. "Counts": whole, and four fifths of the lean told.

| From | Told | Predicted | **Leant** | Counts |
|---|---|---|---|---|
| standing | 8° / 12° | 7.1 / 8.1° | 5.1 / **10.9°** | no / yes |
| 0.15 m/s | 12° / 16° | 11.7 / 13.9° | 8.6 / **10.4°** | no / no |
| 0.25 m/s | 14° / 18° | 13.5 / 15.5° | **12.1** / 12.0° | yes / no |
| 0.35 m/s | 16° / 20° | 15.1 / 16.5° | 13.2 / **14.9°** | yes / no |
| 0.5 m/s | 16° / 20° | 15.5 / 17.0° | 13.9 / **14.8°** | yes / no |

**Nothing ended them: all ten were whole** (predicted: 20 to 32 of 32). The lean told was not reached, and telling more gave little more. The drive's command stopped at 6,050 in every rung, though a limit run allows 7,200: **the plan keeps the room back, the body did not ask for it.** The goal "15° from 0.25 m/s" is not reached: 12.1°.

## Circles, rounds and spins

| Circle of 15 cm, told | Left: leant, came round | Right: leant, came round |
|---|---|---|
| 8° | 8.4°, 382° | 10.0°, 364° |
| 10° | 10.3°, 367° (again: 10.7°, 369°) | 11.2°, 373° |
| 12° | 12.2°, 412° | 12.4°, 383° |
| 14° | **15.4°**, 414° | **14.1°**, 396° |

**All eight count, and nothing ended one.** Predicted to the right at 14°: 10 of 32. From 12° on it turns too far: 42 and 53° too much to the left. 15.4° is the furthest it ever leant sideways and came back (flight 12: 13.9°; the figure in the README counts from the balance point, not from where it stood, and has 15.5°).

**Circles on end: one, and the fence ended it** (341° round after 3.0 s, 194 cm ahead; predicted 1.6). The second turn in the recording was made on the spot afterwards. Two circles as one: the fence, after 176° to the left and 193° to the right (predicted 246 and 294).
**The pull at a crawl pays**, as far as the one straight tells: A + B went from -93 to -52 in 0.4 s at 0.3 m/s. The next half round took it all back.

**What a degree costs** in units of A + B:

| | Left | Right | A second |
|---|---|---|---|
| Circle at 0.4 m/s | **0.20** (0.14 to 0.32, 6) | **0.28** (-0.02 to 0.34, 4) | 28 |
| On the spot, 90 and 180°, 127 °/s | 0.82 (29) | 0.83 (30) | 73 to 85 |
| On the spot, 360°, 135 °/s | 0.64 (2) | 0.65 (6) | 80 |
| On the spot, 360°, about 190 °/s | 0.59 (3) | 0.56 (2) | 76 to 84 |

**Spins: yes, the price a second stays the same (about 80) at a higher rate, so a faster spin is cheaper by the degree.** Law 1 was not flown. The right still costs more than the left in a circle, by two fifths.

## The fence

| Where | Spoke | Place by its own count | Rightly? |
|---|---|---|---|
| The way back of the four kHz legs | 4 | 60 to 63 cm ahead, rolling home at 0.4 m/s | no: the leg was ordered to end at home |
| Run B, the straight before the circle | 9 | 70 to 105 cm ahead, 10 to 21 to the side | no |
| Run B, in the circle to the left, 10° | 1 | 79 cm ahead | no; the circle was round |
| Slaloms | 8 | 26 to 30 cm ahead | no |
| Short runs: on end, two circles as one | 3 | 82 to 194 cm ahead, 7 to 22 to the side | no by its count; the nearest edge was 38 cm off |
| The free ride | 6 | 30 to 137 cm ahead | no |

**By its own count it was never outside, and never nearer than 19 cm to an edge** (the wall behind, in a lean rung, where the fence did not speak). The owner said nothing of it leaving the landing either.

**Why it spoke**: its doubt of the heading starts at 4° with a start and grows by 1.5° a minute and 0.45 % of all that was turned, to 20°. In run B it was at 17 to 20° from the third circle on, and then every leg of 125 cm "might" leave. The plan's simulation began every block fresh and missed it.
**And the doubt grows in the wrong run.** Held against the first start, the heading had moved by **15.9° after run A**, the first after switch-on, with little turning (the gyro was warming; the fence allowed about 13°), and by **3.7° over run B**, which turned 7,900° (the fence allowed 20°). Setting it down by hand scatters by about 4°.

## Every fall and stop

**In ordinary driving: none.** Two starts fell and two catches broke.

| When | Block | Lean | Speed | Command | Battery | Cause |
|---|---|---|---|---|---|---|
| 09:18:00 | the catch, 7° | 8.4° from its balance | 0 | under 1,000 | 24.2, 21.9 under load | **a reaction wheel at 150** (the robot). The body was already coming back |
| 09:19:18 | the catch, 8° | 10.5° | 0 | under 700 | 24.2, 21.7 under load | **a reaction wheel at 162** (the app, 155). The body had turned round |
| 09:20:16 | a start | 3.5° as the motors came on | 0 | 0 | 24.3 | **the angle sensor's stop, code 8**, a tenth of a second after the start; then it fell. Which of that rule's parts struck is open; the black box is in the pack |
| 09:39:23 | a start | 3.4° sideways as he let go | 0.37 | 3,600 | 23.6, 22.75 under load | **it took the swing of the hands for its balance point** (moved from 2.3 to -1.0°) and ran its wheels to 117; the lean stop. The same as flight 12's start |

The catch: 6° held (the wheels to 119; predicted 106), 7 and 8° broke. Predicted for 8°: 22 of 32 whole. The higher wheel stops bought 1° over flight 12.

## Standing

| Run A, 20 s each, in the order flown | 20 kHz | 10 kHz | 10 kHz | 20 kHz |
|---|---|---|---|---|
| The body's rate front to back, °/s | 2.54 | 2.15 | 2.34 | 2.93 |
| The command's spread, PWM | 651 | 569 | 567 | 623 |
| Seconds with a wheel above 50 | 0 | 0 | 0 | 0 |

**10 kHz stands calmer**: 20 is rougher by 22 % in the rate and 12 % in the command (the bound was 10 %), so the rest was flown at 10. On the 83 cm leg both drove alike (0.39 to 0.40 m/s).
**A wheel above 50**: 12 % of the standing time over the day (7 % in a, 20 % in b), by the same count 12 % on flight 12 and 21 % on flight 11: not better. All of it is the wind-up that turns leave behind. **Jagged seconds: 2 %** (17 of 851; flight 12: 5 %). The belt: it lets go in jerks at the pushes above.

## The dials, in pairs

| Dial | As built (2 blocks) | Moved (2 blocks) | Helped? |
|---|---|---|---|
| The planned lean at 14°, the room kept at 3 | leans 11.4, 11.3°; top 0.60 m/s; a hard stop stands after 0.30 s | 12.8, 12.6°; top 0.62 to 0.63 m/s; 0.28 s | **deeper by 1.3°, not sooner**: 0.02 s is within the scatter |
| An arc that gets fast quicker (24, up to 56) | 15° round after half a second (10 to 23, 8 arcs) | 17° (13 to 23, 7 arcs) | **no answer**: the fence cut every slalom |

## Predictions beside the truth (before any new fit)

| | Predicted | Flown | |
|---|---|---|---|
| Lean from 0.25 / 0.35 / 0.5 m/s, the lower rung | 13.5 / 15.1 / 15.5° | 12.1 / 13.2 / 13.9° | **wrong**, 1.4 to 1.9° too much |
| ... from standing, told 12° | 8.1° | 10.9° | **wrong**, better |
| Rungs of the lean that break | 2 of 10 | none | **wrong**, better: it leant less |
| Circles, left | 26 to 31 of 32 whole | all | right |
| Circle to the right at 14° | 15 of 32 whole | whole | open: one circle |
| Circles on end | 1.6, ended by the fence | 1, by the fence | right in kind |
| The fence ends about half the slaloms and some circles | 19 of 32, 4 to 12 of 32 | 8 of 8; 9 blocks of run B before they began | **wrong**: a long run was never simulated |
| The catch at 8° | 22 of 32 whole | broke, as did 7° | **wrong** |
| Spins | whole, wheels to 100 | whole, to 100 (laws 2 and 3; law 1 not flown) | right |
| The lean dial | 12.4 → 14.0°; 23 of 31 whole | 11.4 → 12.7°; whole | right in kind |
| 20 kHz as calm as 10 | expected | 22 % rougher | **wrong** |
| A wheel above 50 | 9.7 % | 12 % | right |
| Never outside the landing | none of 1,000 | never | right |

**The models** foretell this flight as well as the last (`python algorithm/flight13.py`; none has seen it): the wheel a quarter of a second ahead within 1.8 to 2.1 counts a tick with the numbers of flights 9 to 11, 2.4 to 2.7 with those in the law. There is no new fit.

## What it leaves, the hardest first

1. **Which way is forward, and how sure it is.** The fence needs a doubt that is large while the gyro warms and small afterwards, and that shrinks again while the robot stands. Without it there is no slalom, no circles on end and no long run on this landing.
2. **The stop and the push after it.** Stop on the mark, or stay where it stands: no shove for 4 cm. And the other side of the same plan: it holds back the command (6,050 of 7,200) and so leans 12° where 15 is the goal.
3. **The reaction wheels' purse.** It ends the catch at 7°, fills in every turn (0.8 a degree on the spot), stays above 50 for 12 % of the standing, and allows one circle on end. A circle at speed pays four times less than a turn on the spot; a straight at a crawl pays back.

Then: a start that takes the hands' swing for its balance point (flights 12 and 13); code 8 at a start; circles from 12° on that turn 40 to 50° too far.

**For the next flight's plan** (the owner): few starts, each run as long as it can be, the robot standing between blocks to gather data; the tilt limit, where it falls on purpose, in a session of its own. And more tight circles.
