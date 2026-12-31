# F9: 2.5.0 from flight 2: a course, a home, and smooth as silk

Session F9, 2026-12-24, clean-room mode, unattended, no robot, nothing written to a chip. The owner's order: the turns bring it back to where it started,
facing exactly the same way; **home** (it remembers where the hands let go, and comes back on one command); **smooth as silk, above speed**; a wall is
not the end, and SF-21 is not sacred; whole runs on his real floor, without crutches. Made from [flight 2](FLIGHT-2-LOG.md)'s seven runs in the
data pack (`incoming/2026-12-24-h` to `-k`, seven whole black boxes). The plan it leads to: [FLIGHT-3](FLIGHT-3.md). What 2.5.0 does:
[CONTROL.md](../CONTROL.md#250-what-it-does-differently-f9). Everything predicted here is simulation; what is not proven is in part 8.

## 1. Turns: back where it started, facing the same way

**What flight 2 flew.** Every single turn landed within about 1°, and after 24 turns that cancel out the robot faced 4, 39 and 22° away and stood 0.4 to
0.75 m off. **How much of that is real, how much could be the gyro?** Almost all of it is real turning, as far as the sensor can tell. The heading is the
gyro's rate added up, so two things could fake it: its scale (it cancels, because the turns cancel) and its bias, which the firmware learns lying still
and cannot see once it stands: 0.02 to 0.03 °/s unseen is about 3°, 4.5° and 3.5° over those three runs, of unknown sign. So: 4° could be all gyro; of the
39 and 22° at least 34 and 18 were turned for real. And the reverse holds for every number below: **a perfect heading in our own data proves nothing**,
which is why flight 3 has a strip of tape and a phone's video.

**Why it turned.** Three things, all in the law, none in the turns themselves:
- *The catch.* The firmware notices that the hands let go 0.5 to 2.6 s after they did, and the body has turned by up to 5° by then. 2.4.0 took the
  heading it then had for the right one.
- *Standing.* 2.4.0 wound its reaction wheels up while it stood, for the turn that might come. The tyre does not hold against that for ever: the body
  crept, up to 19° in the first six seconds on flight 2, and the hold's target went with it.
- *Every turn that ran out of time* was ended where the body was, and that became the new target.

**What 2.5.0 does** ([CT-11](../../firmware-spec/03-control.md)). The heading at the release is the run's **course**: the one the body had a second before the
release was noticed, while the hands held it calm. A turn by angle moves the course by exactly what was asked, wherever the body then stands; nothing else
moves it. Standing, the wheels stay as the last move left them (no winding up for a move that may come), a trim holds the heading, and beyond 2.5° for
0.4 s a soft sweep of the law's own puts it right: at once when the wheels can pay for it, otherwise after a gentle wind-up; two at most, then it waits
(3 s, doubling). **The soft turn is the standard** (flight 2's best: 18 of 18, one movement); the brisk one stays beside it as law 1; the turn on a
rolling tyre is gone (it turned no better and moved the robot off its place).

**Its place.** It cannot step sideways, so both ways the order names are used, each where it fits ([CT-24](../../firmware-spec/03-control.md)). *Small
drives between turns*: standing with nothing asked for half a second, more than 2 cm from where its plan has it along the way it faces, it rolls there at
5 cm/s at most: one slow movement, not a twitch, and never while a calibration runs. *Its line*: in a drive the heading aims up to 8° beside the course,
back onto the line it left. *Turn, drive, turn*: that is "come home" (part 2), for what is left sideways.

**After 24 turns that cancel out** (24 simulated robots, the simulation's truth):

| | Flight 2, flown | 2.4.0, simulated | **2.5.0, predicted** |
|---|---|---|---|
| Faces away from its first direction | 4, 39 and 22° | 17° in the middle, 102° at worst | **1.2° in the middle, 5.8° at worst** |
| Stands away from its first place | 0.4 to 0.75 m | 0.52 m in the middle, 1.60 m at worst | **2 cm in the middle, 7 cm at worst** |

The model's 2.4.0 does what the real one did, in kind and in size: that is the best evidence there is that the model can judge this.

## 2. Home

The firmware holds it, not the app ([CT-24](../../firmware-spec/03-control.md), [PR-24](../../firmware-spec/02-protocol.md)). The tick the hands let go it is at
home: place and direction are kept for the whole run, through turns, drives, roam and a touch at a wall; a new start is a new home. Its place is counted
from the drive wheel and the heading. One new command, `64` ("come home", the owner's order): the shorter turn that points its front **or its back**
home, a drive there at 0.21 m/s at most that slows towards its end, the turn to home's direction. It sets out again up to 5 times if its wheels were
spent on the way; after 60 s it faces as at home where it is, and says how far it is (note 8). The app has the button "Come home", shows home and the way
back on a small map (what the robot counts, in its fast data's notes), and every flight 3 run ends with it.

**How far off it will be, honestly** (24 simulated robots roam on an open floor, 1.3 m out at most, then come home; truth against what the robot says):

| After | It stands from home | It faces off | It says |
|---|---|---|---|
| 1 minute (5 m driven) | 2 cm (9 in 10 within 4, worst 5) | 5° (9 in 10 within 9, worst 11) | under 6 cm, within 3° |
| 3 minutes (17 m) | 3 cm (9 in 10 within 5, worst 7) | 3° (9 in 10 within 9, worst 18) | the same |
| 5 minutes (27 m) | 3 cm (9 in 10 within 4, worst 5) | 6° (9 in 10 within 12, worst 19) | the same |
| a run with walls (the room's run 4, 61 touches in 48 runs) | 2 cm (worst 0.68 m) | 1.5° (worst 10°) | |

After 3 and 5 minutes about 1 robot in 7 says it gave up on the way (its wheels were spent five times); nearly all of those stand within 12 cm of home,
1 in 72 far out (1.5 m). **The direction is the weak part**: the robot itself believes it is within 3°, and it is 3 to 6° off, because the gyro's bias
cannot be seen standing. In the room's short runs (90 s) it is 1 to 1.5°. A wall is worse than the model says: at a touch the tyre slips and the wheel's count is wrong by what it slipped; the model has a
tyre that slips little. Expect a few centimetres per touch on the real floor, in the direction of the wall.

## 3. Smooth as silk

**A number** (`firmware/scripts/silk.py`, from the 200 Hz black boxes; each the smaller the smoother; nothing is smoothed beyond its definition):
*jolt*, the body's angular acceleration about all three axes over 40 ms, root mean square and peak; *steps*, the largest change of a motor command from
one tick to the next; *sway* while it stands (lean, the heading's wander in 4 s, the wheel's rocking); *waits* from a command to the body moving.
`flight_report.py` prints them for every flight from now on, beside the prediction and flight 2.

**Flight 2, measured first.** A turn: jolt 327 (peak 875 in the middle, 1235 at worst), steps of 588 PWM. A drive's beginning: 134 (489). The last 3 s
of a run: 544 (2927): every run ended in a crash. Standing: sway 0.29°, **the heading wandered 9.0° in 4 s**. **The three roughest moments** that were no
crash and no wall: the drive at 1536.5 s of recording k, run 1 (jolt 1052, peak 2892, steps of 812 PWM 67 times a second: the carpet's edge, met at speed);
the turn 4 s before it at 1532.8 s (jolt 393, peak 1235, steps of 616: 2.4.0's kept turn); the drive's beginning at 203.1 s of recording h, run 1 (peak
1113, steps of 700).

**What mends them.** The carpet's edge is felt as a touch (part 4) and met at a walk. The turn is the soft one: ramps 1.4 times as long, at most 96 °/s,
begun from wheels the law itself set. A drive's beginning: the steering bites as the wheel rolls (a fifth at rest, all of it from 3.5 counts a tick: a
tyre that stands holds the body, and what the reaction wheels are given then only throws them about), and the standing let-down acts only on wheels far
on the wrong side, so a drive seldom begins into one.

**Predicted, in the owner's room** (48 simulated robots a run; 2.4.0 played the same four runs in the same room):

| | Flight 2, flown | 2.4.0, simulated | **2.5.0, predicted** |
|---|---|---|---|
| A turn: jolt (peak) | 327 (875) | 103 to 346 (321 to 943) | **58 to 112 (147 to 348)** |
| A turn: largest step of a command, PWM | 588 | 392 to 532 | **364 to 413** |
| A drive's beginning: jolt (peak) | 134 (489) | 91 to 97 (298 to 332) | **81 to 89 (240 to 274)** |
| The last 3 s: jolt (peak) | 544 (2927) | 193 to 334 (924 to 2905) | **86 to 107 (252 to 270)** |
| Standing: sway | 0.29° | 0.20° | **0.20 to 0.30°** |
| Standing: the heading wanders in 4 s | 9.0° | 2.4° | **3.0 to 6.1°** |
| Wait before a turn moves | 0.3 s | 0.2 to 1.7 s | **1.4 to 2.9 s** |
| Wait before a drive moves | 0.7 s | 0.5 to 0.65 s | **0.5 s** |

Two lines here are not a gain and are said plainly. **A turn now begins 1.4 to 2.9 s after it is asked**: the wheels are wound up then, visibly, while
the body stands, where 2.4.0 had done that beforehand and paid with its heading. It is one slow movement in place of a quick one and a creep; the order
says to take the smoother one. **The heading's wander while standing** is not predicted well: the model's 2.4.0 wanders 2.4° where the real one did 9.0°.
2.5.0's 3.0 to 6.1° is mostly its own small sweep back onto the course after a drive; on the real floor expect more than the model says, and less than
flight 2.

**The joins.** Where the wheels allow it one movement flows into the next: a sweep back onto the course goes at once, from where the wheels are, and a
drive moves 0.5 s after it is asked (flight 2: 0.7 s). A stop and a wait remain before every turn by angle: that is the wind-up above. It is the one
join that got slower, and the next thing to mend if the real floor holds as well as flight 2's turns say (part 6).

## 4. A wall is not the end; SF-21

**Flight 2's crashes, rebuilt** from the black boxes: at 0.24 and 0.31 m/s the body tipped 1 to 2.6° within 20 ms; 30 ms after the touch the motor, stopped
by its belt, threw the body back at 150 to 200 °/s; the wheel's speed fell only after that, so 2.4.0's two signs came too late (reason 1 after 0.15 s).
- **The touch itself is felt** ([CT-23](../../firmware-spec/03-control.md)): what the wheel and gravity do not explain of the pitch rate's change is 45 °/s
  or more for 2 ticks while the wheel rolls (free driving on flight 2: 35 at most; its walls 84 to 202; the carpet's edge 52). Then it lets go at once,
  holds its push to 750 PWM until it has rolled 2 cm back, catches gently, rolls back 0.15 m, stands. A turn asked meanwhile waits until it stands; after a
  touch the roam turns away and goes on.
- **It slows where a wall is likely**: more than 0.7 m from home on the way out its speed falls, from 1.0 m on it walks; and within 0.5 m of a place where
  it was touched before (it keeps the last four) it walks towards it. The way back is free.
- **SF-21** (the owner's decision: not sacred) ([SF-21](../../firmware-spec/04-safety.md)): a wheel without hold **at a wall** no longer ends the run: the
  rule waits through the touch and the retreat, at most 3 s. A robot that has fallen, is lifted or is in the air still switches its motors off: the lean
  stop (15°) and the wheel-speed stops wait for nothing, and SF-21 itself is as it was in every other case. A robot lifted while it believes itself at
  a wall is stopped by SF-21 after those 3 s, sooner by the wheel's speed or the lean. A wheel at a wall is told from one in the air by the touch: it
  is the jolt of the body while the wheel rolls that opens the wait, and nothing in the air makes one.
- **A hard wall met on purpose** (16 simulated robots each): walking (beyond 1 m from home) 16 of 16 stand and go on (2.4.0: 8); at the full 0.3 m/s, 0.6 m
  from home, 13 of 16 with the dash and 14 of 16 with the run that holds its line (2.4.0: 5 and 3).

## 5. The owner's room, and no crutches

`firmware/scripts/room.py`: 3 m of hard floor, 2.4 m wide, hard walls on three sides, a carpet 1 m wide beside it with a ridge at its edge; the robot
begins up to 0.15 m off the middle and **crooked by up to 20°**. Each of 48 simulated robots plays each of flight 3's four runs. A run is whole when the
pattern was played to its end, "come home" included, and the robot stands.

| Run | 2.5.0: whole | At its end: from home; off its first direction | 2.4.0 in the same room |
|---|---|---|---|
| 1 Turns (24, both laws) | **48 of 48** | 1 cm (worst 5); 1.0° (worst 5.8) | 38 of 48; 0.39 m; 10° |
| 2 There and back | **48 of 48** | 3 cm (worst 0.23 m); 1.4° (worst 7.0) | 47 of 48; 0.64 m |
| 3 The square | **48 of 48** | 2 cm (worst 1.39 m); 1.0° (worst 6.9) | 39 of 48; 1.03 m; 45° |
| 4 Roam and the wall (the wall met on purpose) | **47 of 48** | 2 cm (worst 0.68 m); 1.5° (worst 10.3) | 16 of 48 |
| **All** | **191 of 192** (the aim: 9 in 10) | | 140 of 192 |

The one that was not whole was stopped for its drive wheel's speed 59 s into run 4: it had come to rest touching a wall, turned there, and its wheel
stuck and broke free. The count moves by two either way with any small change of the law: every variant tried in the last hours was between 189 and
191, and the ones that broke off fell after a drive back or at the wall. The worst places (0.68 and 1.39 m) are robots that gave up coming home.

## 6. The laws, the curves, the model

- **Turning**: 0 soft (the standard), 1 brisk, 2 and 3 as 1. **Driving**: as 2.4.0: 0 walk, 1 dash, 2 run that holds its line, 3 run that keeps its speed.
  The run (law 2) is not backed in flight 3: 1 simulated robot in 24 fell backing with it, 2.4.0's too.
- **The curves are dropped from flight 3** (the owner: "if time gets short, drop the curves"). They are in the firmware as 2.4.0 had them, untouched and
  unmended: only the dash to the left drives an arc.
- **The model against flight 2.** `flight_report.py` now names the laws of the version that flew and takes that flight's own predictions
  (`motion.py --flight --day 2 --version 2.4.0`, [figures](../figures/flight-2-predictions.json)); [flight 2's report](../../research/data-pack/results/flight-2-report.md)
  is made again with them. With 2.4.0's own code the model was right about the drives (2.2 m predicted, 2.6 to 3.0 flown; 0.30 m/s; heading within 3°) and
  about three of four turning laws (1.5 to 2.1 s, about 1° beyond). It was wrong about the soft turn's time (3.1 s predicted, 1.4 flown) and about going the
  wrong way first (3 to 4° predicted, 0.1 flown): the real tyre holds better while the wheels wind than the model's. **The model was not fitted again**:
  `fit_flight.py` still fits the flight of 2026-12-23 only, and a fit to flights 1 and 2 with a run held out was not made, for time. What that means for the
  predictions: the model's soft turn is slower and creeps more than the real one, so the real 2.5.0 should turn sooner and hold its heading better than
  predicted, not worse.

## 7. The app

- **"Come home"**: a button on the Drive page (in a supervised run, the stick released), the one new frame `79 78 64 00 00`; a small map shows home, the
  robot and the way back as the robot counts them; flight 3's four patterns end with it (`TestPattern.FlightDay`).
- **Space** (the owner's decision): armed or running, Space stops it from any window and ends the flight, as before. Between two runs, not armed, Space
  in the app's window still sends its stop but the flight stays; typed into another window it is not taken. Esc and STOP end the flight at any time.
- **Enter does nothing on a flight day** (once the day's sentence is typed). On flight 2 it had armed a run by hand, and "Fly the day" then did nothing.
- **"Fly the day" says why** when it cannot start. The roam's legs, the fast data and the run flown again are as flight 2's mends left them; nothing is
  flown twice by itself now (`FlightDayAgain` is empty: four runs, as ordered).
- The app's simulator and the public demo page play 2.5.0, with "Come home" (the page's check: out 1 m round a corner and home, 10 of 10 within 4 cm and 2°).

## 8. Decided without asking, and what is not proven

**Decided** (the order: "decide, and write down what you decided"):
1. The course is the heading a second before the release was noticed, not the heading at that tick.
2. No winding up while standing. The price: a turn begins 1.4 to 2.9 s after it is asked. Smooth above fast.
3. The law's own sweep: at once when the wheels can pay, a gentle wind-up (16 units/s) otherwise; over within 2.5°; two at most, then a wait that doubles.
4. Standing wheels are left alone within 30 units on the wrong side (calm standing; the price: more drives end with their wheels spent, 90 to 130 in
   48 runs against 73 to 110: about 3 dashes in 10 end before their 4 s, gently and by themselves).
5. Come home may go backwards; it gives up after 5 tries or 60 s and says so; a run in which it gave up still counts as whole in the app.
6. "Come home" by the button is refused while a pattern plays (its last step does it); a direction key ends it.
7. SF-21 waits at a wall for at most 3 s; every other stop is untouched.
8. A turn waits for a retreat to end; a retreat ends after 4 s at the latest; the gentle catch is only for a wall that was felt as one.
9. Flight 3's run 4 meets the wall on purpose, at a walk. The curves are not flown. The run (law 2) is not backed.
10. Model acceptance: M20 now judges that every robot stands and that the heading comes back (it strays more on the way than 2.0.4's bursts did: 22 and
    13 of 360 against 2 and 0); M6 allows the slow step back to its place; M9 gives the soft turn 4.5 s for its first 12° and 160 s for a full turn on
    the firm floor. Each is said in [08-acceptance](../../firmware-spec/08-acceptance.md).
11. The model was not fitted again (part 6). One kind of failure in the room was left: resting against a wall, turning there, driving along it.
12. Four bounds that the tests asked for late, each one line: the standing trim may use 50 units of A + B and no more (on a floor that holds the tyre it
    wound the wheels to 44 each for 2° that stayed: the host test's floor); a sweep of the law's own that turned nothing is not followed by a second
    (a body held in the hands got 13 s of winding up); no wall is felt during the slow step back to its place (with a sensor 10 ms late a jolt was
    taken for a touch there, and the gentle answer to a wall that was not there let 1 robot of 99 fall: `delay_proof.py`); and it steps back only when
    it is off for half a second on end (M6: the wheel's own rocking set off steps of 1 to 2 cm for as long as it stood).

**Not proven**
- **Everything above is simulation.** 2.5.0 has never run on the robot. The model's 2.4.0 matches flight 2 on the turns' drift and on the walls in kind;
  it was never fitted to a wall, a carpet or a start.
- **The direction**: the robot's own heading cannot prove it. Only the tape and the video can.
- **The real carpet's edge and the real wall at a walk**: felt in simulation from flight 2's own signs (52 and 84 to 202 against a bound of 45); a softer
  edge than flight 2's may pass unfelt, and then it is 2.4.0's answer.
- **The slip at a touch** is not in home's count. **The gyro's bias** over five minutes is not in the robot's own "how far off".
- **Standing on the real floor**: the model underrates the heading's wander (2.4° against 9.0° for 2.4.0).
- The flight that runs itself going on to the next run, and its reconnect, are still unseen on the robot (flight 2 ended each by a Space between runs:
  that rule is changed now).

## 9. Checks, and the version

**Open firmware 2.5.0**: 108,372 bytes, SHA-256 `22d92c51a862f836dcba3b595b029f71f039c036a469d34a799088c020df9130` (`fill_and_build.py`: GO; on the emulated chip it confirmed itself,
stood 20 s, took a push, drove 0.25 m and stopped). Built, never written to the robot.

| Check | Result |
|---|---|
| `quick_suite.py` (it decides) | **PASS in 8.5 minutes**: host tests, simulated balance and replays; the chip's programs link and fit; the toolkit's tests; the app's tests |
| `host_tests.py`, all of it | passes: every C test (the control law's 174,548 checks), 31 model cases (M6, M9, M20 and M21 judged as part 8 says), the replays |
| `delay_proof.py` | passes for these sources: no fall and no stop with the sensor up to 10 ms late (it found the false wall in a step back: part 8, point 12) |
| CI's own: `design_control.py --check`, `delay_budget.py --check`, `link_gaps.py --check`, links | pass |
| The demo page: `web/build.py`, `web/check.py` | pass, for 2.5.0 and the ten versions before it |
| `silk.py --self-test`, `flight_report.py --self-test` | pass |

What the quick suite's motion part shows and does not decide: at its wall at 0.3 m/s 2 of 36 robots were stopped for the drive wheel's speed (2.4.0: none of 36 there; in the
room's hard wall at that speed 2.4.0 lost 11 and 13 of 16 and 2.5.0 loses 3 and 2), and at its "kerb", which stops the wheel dead, nearly all fall with 2.5.0 as with 2.4.0 (31 and 35 of 36):
the model has nothing there that rights the body.
