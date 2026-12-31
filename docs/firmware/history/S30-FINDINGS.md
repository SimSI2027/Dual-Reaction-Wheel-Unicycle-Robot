# S30 findings: smooth motion (open firmware 2.1.0)

For the review. 2026-12-22, clean-room, no robot: **everything about 2.1.0 is simulated.** Every step with its numbers: [S30-LOG](S30-LOG.md). The law: [CONTROL](../CONTROL.md), chapter 2.1.0.

## Result

Middle (95 % mark). 2.0.4 and 2.1.0 on the same 48 simulated bench robots without the cable (Monte Carlo robots where it says so); the robot: 2.0.3, whose law 2.0.4 has, on 2026-12-21 with the cable in.

| | Real robot, 2.0.3 | 2.0.4 | **2.1.0** | Goal |
|---|---|---|---|---|
| Quarter turn, s | 18 | 8.9 (13.9) | **5.2 (8.5)** | under 5: **just missed** |
| Starts in it; made in one start | 3 | 3 (6); 16 % | **2.5 (4); 17 %** | one: **not met** |
| Its jerk, 1000°/s³ | 9.3 | 10.5 | **3.5** | |
| Rolled in it, cm | 0.9 | 1.2 (3.4) | **0.8 (2.4)** | under 2: in the middle, not always |
| Heading swing, drive of 1 s | 8.8° | 4.4° (9.7) | **2.0° (8.7)** | |
| Heading swing, drive of 2 s: Monte Carlo; bench | never made | 7.9° (69); 12.7° (54) | **3.6° (42); 6.8° (29)** | under 3°: **not met** |
| Stopped in it with a weak, warm motor | | 40 of 100 | **0 of 100** | |
| Standing: drive wheel jerk, m/s³; turns back a second | –; 8.5 raw | 5.7; 0.55 | **5.2; 0.48** | calmer: a little |
| Soak, 10 min | | 43 of 48 | **48 of 48** | green |
| 8 s forward, 8 s back; any motor, floor, slope: still up | | 873 of 1992 | **1430 of 1992** | |
| Standing on a slippery floor for 5 min: more than 75° astray | | 87 of 1000 | **52 of 1000** | |

## What causes each jerk

1. **Turns.** The tyre takes about 405°/s² for as long as the body turns, however slowly. From rest the wheels can pay for 25°, so 2.0.x turns in bursts, and after each the twisted tyre springs back. 2.1.0 winds both wheels up the other way first (62 each, while the tyre holds) and then has 250 units for one sweep.
2. **Drives.** Nothing told the body to lean before the wheel was to roll, so it waited and then overshot. The heading goes because rolling turns the body, by an amount that differs from robot to robot; it is learned now. So is the drive motor's strength, the cause of Q58.
3. **Standing.** 8.5 counts of slack in the belt and a tyre that sticks, then lets go. Damping sets it off again and again.
4. **Changes** are no rougher than standing. Nothing was needed.

## Kept, dropped

- **Kept**: wind up, sweep, let down gently; grip, creep and the cost of a stop learned; drives after a plan with limited jerk, lean led; motor strength learned; 7 to 20 % less damping while it stands calmly, the full law at 2° or 20°/s.
- **Dropped**: slower sweeps (the slow one is the dear one); 208°/s (4 of 1200 robots stopped as if the gyro had failed); a slow wheel offset to hold the heading (no better, and the wheels never came to rest); softer always (half as many again of the hard pushes ended in a fall); a fixed factor for the motor; slowing down to save the heading (misses M6).
- **Found late.** On floors with half the grip the sweeps were stopped twice as often as 2.0.4 (6.4 against 2.4 of 1000 robots); braking every turn nobody asked for made that no worse than 2.0.4, and helps the heading when it stands. And 3 of 1500 robots ran a wheel to 100. The first is a nightly test now (`turn_floors.py`). Planning a sweep in one control step took 2.33 ms of the 2.0 allowed; spread over four it is 1.87 at the most in any state.

## What physics does not allow

- **A quarter turn in 2 to 3 s**: at grip 1 it costs 390 units of A + B, and there are about 250. The sweep itself takes about 1 s; the rest is winding up and letting down, and faster than about 160 units/s² the tyre slides.
- **A turn without going back first**: the body creeps some 10° the other way during the wind-up.
- **90° in one sweep where the floor grips twice as much**: there it takes 2 or 3 sweeps, 8.9 s.
- **A long straight drive with a steering limit of 45**: after some 1.6 s at 8 counts a tick the wheels have given all they have.

## What got worse

- Wheels in a turn: 68 (71), was 43 (50). The firmware's stop is at 90 for 1 s, the app's at 100.
- Where a turn ends, at the 95 % mark: with the cable 4.2° (was 2.8°), Monte Carlo 3.0° (2.4°).
- On floors with half the grip 2.9 of 1000 robots are stopped while they make four turns, with 2.0.4 2.4: the numbers (20 of 6800, 21 of 8700) do not tell them apart, but it is no gain.
- A floor that only rubs and grips twice as much: a full turn takes 66 s (was 42), and 3 of 200 end more than 2° off by the truth (2.0.4: none), because the gyro drifts longer.
- With the older drive model, which the robot does not have: on a slippery floor 400 of 1000 lose their heading (was 260), though fewer fall (28, was 61).
- `false_stops.py` asks for none and finds 1 in 140,000 robots, with the older drive model. 2.0.4 fails it too: 3 in the one set of pushed robots.
- The nightly campaign is red: M20 misses by 0.4° on Linux and passes on this PC. In 60 sets of noise it misses 4 times, as with 2.0.4. One fixed set of noise judges little here.
- The longest control step is 1.87 ms on the emulated chip (was 1.72; 2.0 are allowed).
- The motion is chaotic: a sixteenth decimal of the sensor's delay decides which robot falls. Only rates mean something, and those here rest on 1000 to 3000 robots.

## Only the robot can answer

Does the tyre hold while the wheels wind up? Is the grip near 1? Does it creep back as the model does? How strong is the motor cold, and warm? [Bench day 8](BENCH-DAY-8.md) reads all four.

## The three hardest open questions

**Answered with numbers in F5** (2026-12-23): [F5-LOG](F5-LOG.md#the-findings-three-hardest-questions-with-numbers). Q63 and Q64 are decided; the first is what bench day 8, [the data day](DATA-DAY.md), measures.

1. **Is the model's tyre right where 2.1.0 uses it and no recording has been?** The law leans on three things nobody has measured: that the tyre holds for a second while both wheels run up, that it creeps 0.04° for each unit, and that a sweep at 145°/s takes no more than a burst did. The real 2.0.3 needed 9 to 32 s for turns the model made in 9, with the cable in, and 6 to 8 s without. If the model is wrong there, what does the robot do in the first sweep, and is one single turn of 90° the right first try?
2. **Q64: is a sweep at 145°/s too near SF-8's step of 150?** A body stopped dead from there makes a step of 145 in the gyro. The real robot's bursts peaked up to 20 above the model's. Slower costs more than the wheels have; is SF-8's number, or the rate, the one to change?
3. **Q63: which limit gives way for a straight drive of 2 s and more?** The steering limit of 45 (62 gives 1.9° in simulation), the speed (slower gives 2.1°, M6 missed), or its length? And is the steering learned from one robot's drive good enough to rely on?
