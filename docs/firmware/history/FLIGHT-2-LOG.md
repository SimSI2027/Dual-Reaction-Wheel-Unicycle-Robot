# Flight 2: log

2026-12-24, midday: [its plan](../FLIGHT-2.md). Bench mode, the owner alone at the robot, one typed sentence for the day. The day's record, with times and the owner's words, is in the owner's private folder.
Figures first, then what they point to; what to do about it is for the next clean-room session. Nothing under `firmware/` is changed.

**The outcome: 2.4.0 is on the robot and stays. 7 starts asked, 7 taken. 12.6 minutes on its wheels. Every turning law lands a quarter turn within about 1°, every driving law holds its course within about 2° over 12 s.
But none of the 7 runs was whole: the robot leaves its place and its first heading in the first seconds and while it turns, and then meets a wall, and a touch at 0.3 m/s ends the run within 0.2 s.
In four of the seven the firmware itself switched the motors off, three times while the robot was within about 4° of upright.**

## What was done, against the plan

| Step | |
|---|---|
| Before the owner came | the whole day flown in the app's demo mode through "Fly the day", with a fall, a lost link and an empty battery; what stuck was mended ([decision 60](../../development/decisions.md)) |
| 1 Write | **2.4.0 written** over 2.3.0: 101,104 bytes, all read back the same, 103 s, SHA-256 `3d77bf19032c338fecede21a1c11a64d982ead15b075fc0427764b5b969c7f1d`. It confirmed itself. The way back is 2.3.0. The write tool is locked again |
| 2 Space, lying | twice: with the app in front, and with another window in front. Both sent the stop |
| 3 Run 1, turns and drives | flown three times: 94, 152 and 111 s. Turns whole each time (24 of 24), the drives begun each time |
| 4 Run 2, long drives | once, 255 s: both halves of the straight part and three rounds; the walk and the round with the soft turn are missing |
| 5 Run 3, curves and roam | once, 18 s: two curves with the dash. **The rest of the curves and the roam with the dash are not flown.** Not repeated, because the curve is what crashed |
| 6 Run 4, the wall | twice, 37 and 90 s: ten legs of roam with the run that holds its line. The second half (run that keeps its speed, soft turn) is not flown |

**Not seen on the robot**: the app going on to the next run by itself, and its reconnecting: each flight was ended after its first run (see below).

Battery 25.1 V at the start, 24.3 V before the last run. The link held in all seven runs; no stall. That is the first proof of writes without response over long runs.

## Every start

Lean: degrees from the balance point the robot then found, sideways / front to back, when the start was asked.

| Run | Lean when asked | Motors on after, s | Taken? | Fastest wheel in the first 2 s | Heading after 6 s of standing, deg | On its wheels, s | Ended by |
|---|---|---|---|---|---|---|---|
| Run 1, first | 2.0 / 1.2 | 0.1 | yes | 46 | +6 | 94 | the owner's hand: it was going sideways. Robot: reason 5 |
| Run 1, second | -0.6 / -5.2 | 0.1 | yes | 47 | 0 | 152 | met a wall in the run that holds its line, turned by 66°, fell in the stand after it. Robot: reason 3 |
| Run 2 | -3.5 / 0.0 | 0.1 | yes | 71 | -2 | 255 | the owner's hand: it was heading for a wall. Robot: reason 5 |
| Run 3 | 1.7 / -3.8 | 0.1 | yes | 41 | +9 | 18 | a wall, after a curve that turned too far. Robot: reason 1 |
| Run 4, first | -1.8 / -0.6 | 0.1 | yes | 66 | **+19** | 37 | the wall behind its start. Robot: reason 5 |
| Run 4, second | 2.7 / -1.0 | 0.1 | yes | 62 | **+15** | 90 | the edge of a carpet. Robot: reason 5 |
| Run 1, third | 3.6 / 6.6 | **0.7** | yes | 10 | +2 | 111 | a wall, just after the drives began. Robot: reason 1 |

**7 of 7 against 9 of 13 on flight 1**, with no word about holding still. Predicted: no refusal, 4 of 5 rough holds end standing. Only the last start waited for its moment, and it was the calmest.

## Turns: flown against predicted

Middle values of quarter turns; "arrived" counts all turns. The page: [flight-2-report](../../research/data-pack/results/flight-2-report.md) (its law names and predictions are still 2.3.0's).

| Turning law | Arrived within 5° | Seconds | Beyond, deg | Wrong way first, deg | Sweeps | Fastest wheel | Predicted (2.4.0) |
|---|---|---|---|---|---|---|---|
| 0 **kept** | 35 of 37 | 1.7 | 1.1 | 0.1 | 1.6 | 78 | 1.2 to 2.1 s, under 2° beyond, 19 of 20: **as predicted** |
| 1 kept, on a rolling tyre | 16 of 18 | 1.5 | 0.9 | 0.3 | 1.6 | 78 | 1.5 s, 0.8°: **as predicted** |
| **2 kept and soft** | **18 of 18** | **1.4** | 1.1 | 0.1 | **1.1** | 76 | 3.1 s, 1.7°: **twice as fast as predicted**, and the only one that always arrived in one movement |
| 3 soft, on a rolling tyre | 15 of 18 | 1.9 | 1.2 | 0.6 | 2.2 | 79 | 1.8 s, 0.6°: time as predicted, but the least sure: one turn of 90° stopped at 62° after 17 s, and the course was 37° off from there on |

**Law 2 won.** The app then waits until the wheels have wound down before the next turn: up to 11 s with law 3.

## Drives: flown against predicted

Metres are counted from the wheel, from one leg's start to the next one's, so they hold the rolling out. Heading: how far it moved between the leg's first and last moment.

| Driving law | 12 s, m | 10 s, m | Top speed, m/s | Heading moved | Predicted |
|---|---|---|---|---|---|
| 0 walk | not flown | not flown | | | |
| 1 dash | 2.7, 2.9 | 2.7, 2.6 | 0.30 | 2.0°, 0.6° | 3.4 m, within 4°: **shorter**, straight as predicted. Three of its four 8 s legs ended early, "wheels used up", two of them in the moment of a touch |
| 2 run that holds its line | 3.2, 3.3 | 2.8, 2.8 | 0.31 | 0.7°, 0.2° | 3.3 m, within 3°: **as predicted** |
| 3 run that keeps its speed | 3.1, 3.1 | 2.9, 2.7 | 0.31 | 0.2°, 0.2° | 3.3 m, within 3°: **as predicted**, the straightest |

- **Run 2 drove 35 m in 12 legs and was then 0.3 m from where it had started.** A drive keeps the course it begins with.
- The 10 s legs of the leg-and-round part lasted 10 to 20 s in the pattern, most of it waiting for the wheels.
- Law 2 ran once into a wall and turned by 66° there.

## Curves, roam and the wall

| | Flown | Predicted |
|---|---|---|
| Curve forward left, dash, 5 s | ended by itself after 0.8 s ("wheels used up"; the wheels stood at 45 and 56 when it began), 4° | an arc of 1.0 m, 25° |
| Curve forward right, dash, 5 s | lasted 7 s, 0.75 m, **turned by about 90°**, into a wall | a turn of 35 to 48° with almost no way |
| Roam, run that holds its line, legs of 8 s and 2.5 s | 3 legs; a long leg goes **1.8 m** | the cushion felt about twice in each half |
| The same, legs of 5 s and 2.5 s | **7 legs, 9.2 m, 90 s** in an area of 1.8 by 0.9 m; long legs 1.2 to 1.4 m; quarter turns within 1° | the same |
| The cushion | never felt in run 4: it turned round before it | |

**The wall.** Felt and survived once: rolling back at 0.11 m/s in run 2, 17 cm behind its start, it felt something, let go and went on. At 0.3 m/s it felt a wall once (run 1, second), let go within 0.1 s and still fell 1.5 s later; in the other crashes no wall was felt at all. What the black boxes show at 200 a second:

| Run | Before | What happens | Motors off at (roll / pitch; upright is about 2.7 / 0.5) | By |
|---|---|---|---|---|
| Run 1, first (hand) | 0.31 m/s | turns by about 100° within 0.6 s, the wheel stands still | 4.9 / 0.2 | reason 5 |
| Run 2 (hand) | 0.28 m/s | the wheel goes from 17 to 1 in 0.05 s | **2.3 / -3.5** | reason 5, about 0.15 s after the touch |
| Run 3 (wall) | 0.24 m/s | the wheel from 22 to 5 in 0.05 s, the body tips back at 150 °/s | 3.5 / -17.4 | reason 1 |
| Run 4, first (wall) | 0.31 m/s | the same, and sideways | 9.4 / -10.1 | reason 5, 0.15 s after the touch |
| Run 4, second (carpet) | -0.24 m/s | the wheel swings from -26 to +24 and back in 0.5 s; the pitch comes back from 9.5° | **3.3 / 0.2** | reason 5 |
| Run 1, third (wall) | 0.08 m/s | both wheels wind up to 97 against each other, still at 4° of lean | 21.3 / 2.5 | reason 1 |

**None of the four stops with reason 5 was a drive wheel that ran away**: in the 0.3 s before them it turned at most 18 to 26 counts a tick, and SF-5 needs more than 25 for half a second or 40 for ten ticks. By elimination it was
**SF-21, "drive wheel without hold"**, which is there for a wheel in the air or a robot in the hand. A wheel held by a wall or slipping on a carpet looks the same to it: the wheel changes speed and the body does not answer as expected.

## What the owner said

- **At the end, asked what looked good and what looked bad**: it all looked decent; the turns need work. **After turning away and back the robot must stand where it started, in exactly the same direction.**
- The turns must be precise, so that it goes straight when it drives; it must drive straight from where it started. This is the first wish.
- It should be sensitive to walls and not die: it should try to move away from the wall it ran into.
- The room there is, is the room to work with: about 3 m of hard floor, walls, a carpet beside it. The way it needs should be measured, so that it stays inside.

## What this points to, for the clean-room session

**The first goal, in the owner's words: the turns go back to where the robot started, the same direction exactly.** Each single turn ends within about 1°, but the errors and the drift between turns add up: the 24 turns of run 1 cancel out,
and yet the robot then faced 4, 39 and 22° away from its first direction and stood 0.7, 0.4 and 0.75 m from its place. Points 1 and 2 are this goal; the measure for it is direction and place after the 24 turns, not the error of one turn.

1. **Where the crooked runs come from.** Not from the drives: they hold their course within 2°. The course is already wrong when they begin: +6, 0, -2, +9, +19, +15 and +2° after the first 6 s, 2 to 6° more in some stands, and in run 1 the whole turning part ends with a course 4, 39 and 22° off.
   The robot takes the heading it has as the right one. **Wanted: the heading at the moment of the release kept as the run's own zero, every turn and drive counted from it, and corrected while it stands.**
2. **It leaves its place while it turns**: 0.7, 0.4 and 0.75 m from its start after 24 turns on the spot (from the wheel and the heading). **Wanted: a place it returns to.**
3. **The wall**: SF-21 must not end a run in which a drive met something and the body is still near upright. The wall is felt too late, or not at all, at 0.3 m/s; after the touch there are about 0.1 s before the body tips. Rolling away from it is asked for by the owner. Whether SF-21 counts among the sacred "wheel-speed stops" is the owner's to say.
4. **Speed near walls**: at 0.11 m/s a wall was survived, at 0.24 to 0.31 m/s never. The robot knows how far it has come.
5. **Turning law 2 as the standard**: every turn arrived, in one movement, at the same speed. Law 3 should go.
6. **The curves** do something else than asked for: about 90° to the right, nothing to the left with wound wheels.
7. **The next plan must fit the real floor**: legs of at most 1.2 m, a metre free all round, no 12 s legs.
8. `flight_report.py` needs 2.4.0's law names and flight 2's predictions; `motion.py` rehearses the roam with legs of 8 s, the app now drives 5 s.

## What cost the owner time, and what was mended

| | |
|---|---|
| Seven pick-ups for four runs, each run broken off by a wall or a hand | the points above |
| **Every flight ended after its run by a Space typed into the session's window**: Space stops from any window, and the owner was writing what had happened | left as it is: that rule is the owner's. The session chose the next run each time. An idea: Space ends the flight only while the robot is armed |
| The fast data was switched off in the middle of the day for 4 missing frames of 93, and without it no law is confirmed | mended: at 25 a second it stays on while at most 1 frame in 6 is missing |
| "Fly the day" always began with run 1 | mended: it begins with the run chosen in the list |
| **Enter armed the app outside a flight** ("Run again with Enter"), and "Fly the day" then did nothing | disarmed by the session. Not mended: the button should say why, or Enter should do nothing on a flight day |
| The first roam ran back into the wall behind its start | mended: long legs of 5 s instead of 8, about 1.2 m |

App: 1,289 C# tests pass.

## The data

`incoming/2026-12-24-h` to `-k`: 7 runs, 12.6 minutes, 25 rows a second, no cable. **All seven black boxes are there and whole, six slots each; none is missing.** The importer finds nothing wrong.

| Session | Runs | Black boxes |
|---|---|---|
| -h | run 1, first | whole |
| -i | run 1, second | whole |
| -j | run 2, run 3, run 4 first | three, whole |
| -k | run 4 second, run 1 third | two, whole |

Way and place are counted from the drive wheel and the sensor's heading; where the wheel slipped they are wrong.
