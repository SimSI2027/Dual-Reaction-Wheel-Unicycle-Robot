# S30 log: smooth motion

Running log of session S30 (from 2026-12-22, clean-room mode, unattended, no robot, no flashing). Newest entry last. For each idea: what it was, what came out, kept or
dropped, the next step. The goal (owner): motion that looks and feels smooth; drives go straight; a turn turns on the spot; standing is calm; and **no picture or
simulation is smoothed to look better than the data**. Goals to report against, not gates: a quarter turn in one start and under 5 s; under 2 cm of rolling in a turn;
under 3° of heading swing in a drive of 2 s; the soak green. Every stop, limit and frame stays as it is.

## A. Measured

**Tools.** `firmware/scripts/smoothness.py`: the same measures for recordings and simulation, both read from the robot's own USB frames (so the sensor's noise is in
both). `firmware/scripts/versions.py`: every finished version's own C code from its commit, on today's robot model.

**What a "start" is.** The CoS's first look counted the gyro's readings that cross 10°/s. That count (column "raw") has the noise and every wobble of a burst in it. Here a
start is: the turn rate rises over 10°/s after it was below 3°/s for 0.1 s. By that, **2.0.3 on the robot sets off 3 times in a quarter turn, not 15 to 70; 2.0.2 did 14 times.** The
first look's other numbers hold: peaks 116 to 140°/s, heading swing 4 to 16° in a drive of 1 s, 8 to 12 reversals of the drive wheel a second.

Middle, and 5 to 95 % in brackets. Simulated: 24 bench robots each with the USB cable in, as those real runs had it; the same robots and random numbers for every version.

| Turns by 90° | turns | starts | raw | path (1 = never back) | peak, °/s | jerk, 1000°/s³ | took, s | off, ° | rolled, cm |
|---|---|---|---|---|---|---|---|---|---|
| 2.0.2, robot | 17 | 14 (5 to 25) | 38 | 3.2 | 63 | 4.7 | 25 (8 to 46) | 1.8 | 13.5 |
| 2.0.2, simulated | 120 | 14 (8 to 27) | 40 | 3.1 | 64 | 5.1 | 29 (12 to 46) | 2.1 | 9.9 |
| **2.0.3, robot** | 11 | 3.0 (1.5 to 5) | 57 | 5.1 | 118 | 9.3 | 18 (6 to 28) | 1.4 | 0.9 |
| 2.0.3 and 2.0.4, simulated | 144 | 3.0 (1 to 6) | 42 | 2.7 | 119 | 11.1 | 9.3 (6 to 22) | 2.6 | 1.2 |

| Drives of 1 s | drives | swing, ° | left over, ° | jerk at the start, m/s³ | at the end | pitched, ° | top, counts a tick |
|---|---|---|---|---|---|---|---|
| 1.0.0, robot (0.3 s) | 2 | 0.6 | 0.3 | 15.7 | 13.9 | 3.0 | 7.3 |
| 2.0.2, robot | 6 | 23 (14 to 37) | 17.5 | 6.6 | 1.8 | 2.6 | 7.7 |
| 2.0.2, simulated | 40 | 16.8 (4 to 91) | 7.4 | 7.0 | 2.3 | 2.5 | 7.8 |
| **2.0.3, robot** | 4 | 8.8 (4 to 16) | 5.5 | 4.0 | 4.3 | 1.9 | 1.9 (1.4 to 2.8) |
| 2.0.3 and 2.0.4, simulated | 48 | 5.5 (2 to 21) | 2.3 | 6.0 | 3.8 | 1.8 | 4.5 (2.1 to 11) |

| Standing | stands | reversals a second | rocking sideways, ° | front to back, ° | wheel, mean | heading, ° in 10 s |
|---|---|---|---|---|---|---|
| 1.0.0, robot | 7 | 5.2 | 0.09 | 0.41 | 22 | 0.8 |
| 2.0.0, robot / simulated | 5 / 42 | 11.4 / 10.3 | 0.27 / 0.14 | 0.43 / 0.48 | 18 / 12 | 12 / 15 |
| 2.0.2, robot / simulated | 6 / 40 | 10.4 / 5.8 | 0.14 / 0.13 | 0.32 / 0.26 | 13 / 19 | 5 / 9 |
| **2.0.3, robot / simulated** | 4 / 48 | 8.5 / 6.7 | 0.09 / 0.09 | 0.18 / 0.19 | 11 / 8 | 11 / 9 |

2.0.1 never ran on the robot. Runs with five readings a second (Bluetooth) are left out: they cannot show any of this.

**Does the model show the same jerkiness? Yes.** Nothing of it was fitted to these measures, and version for version starts, path, peak and jerk of the turns are the robot's.
The turn rate's spectrum in a turn (right turn of `2026-12-21-e-01` beside one simulated robot), °/s RMS: 0 to 2 Hz 37.5 and 37.2; 2 to 5 Hz 17.0 and 14.0; 5 to 10 Hz 7.6 and
7.0; 10 to 16 Hz 3.9 and 4.0; above 16 Hz 1.0 and 0.9.

**Where it does not: 2.0.3's drives.** The real wheel got to 1.9 counts a tick, the simulated one to 4.5. Tried: 31 variants of motor strength (1, 0.85, 0.7), tyre resistance (1, 1.3,
1.7), how it fades with speed (1, 1.5, 2.5) and builds up (0.6, 1, 1.6), judged on both versions' drives and stands at once (six measures, mean logarithmic error). **The
model as it is comes out best (0.30; the next 0.33).** What slows 2.0.3's drives also ruins 2.0.2's, which fit. **Dropped, the model stays.** Every drive law below is tried on robots with
a tyre that resists 1.3 times as much and longer too.

**What the shape of a turn already says.** The tyre takes some 405°/s² for as long as the body turns, and 2.2/s of its rate. So the change of A + B a sweep of angle θ in T seconds costs is
(405 T + 2.2 θ) / 2.6: for 90°, 230 units in 1 s and **390 in 2 s**. A slow sweep is the dear one. The order's rough idea (2 to 3 s) does not fit the wheels; about 1 s does.

## C1. Turns

Bench: 24 to 48 bench robots, four quarter turns each, on floors that take 0.6, 1, 1.4 and 2 times what the model's does; 100 Monte Carlo robots; and the plain-friction floor of
acceptance M9. "Took" and "jerk" are the middle and the 95 % mark. All of it is simulation.

| Step | Idea | Result | Kept |
|---|---|---|---|
| 1 | wind both wheels up to the far side, one S-shaped sweep, let down | jerk 10.6 → 2.2; but it corrected itself 4 to 6 times, wheels up to 100 | the shape |
| 2 | go past the target by what the let-down creeps back; learn the floor's grip | first turns in one sweep, 4.3 s; creep forecast 1.7 times too small | the idea |
| 3 | say how far the body creeps from how much the drive wheel rolls: 0.04 + 0.0004 × counts a second, degrees per unit of A + B | explains three quarters of it | yes |
| 4 | end the let-down where the heading comes right, not at 0 | endless hunting: the sign was wrong. Right way round: one sweep, 4.2 s | yes |
| 5 | grip measured during the sweep, from what the wheels pay | sweeps land within 1 to 2°, grip read as 2.1 on a floor of 2.0 | yes |
| 6 | big turns on strong floors in equal sweeps; small sweeps quicker | floor 2.0: 18 → 11 s | yes |
| 7 | wind-up and let-down only as fast as this floor holds | floor 0.6: from 9.8 (23.6) to 6.5 (9.5) s. **At 120 units/s² a slippery tyre slides** | yes |
| 8 | gentler still when the body is seen to slide | needed on the plain-friction floor, where 29 units/s² is all it holds | yes |
| 9 | last degrees by a slow change of the wheels' common speed; where that moves nothing, the hold's small burst | no more hunting on either floor | yes |
| 10 | feedback in the ease-out, and a ceiling of 70 that also holds when a motor is stronger than thought | fastest wheel in Monte Carlo 99 → 90 (2.0.4: 87) | yes |
| 11 | keep the heading, standing, by a slow offset (up to 15 units a wheel) instead of bursts | turning about in 40 s: 4.0 → 2.4° | at first, at 4 units/s²: at 12, more robots fell to double pushes (54 against 45 of 600). **Taken out again, step 17** |
| 12 | that offset gives way at once when the heading needs a burst | Monte Carlo, heading after a turn: the slow offset had filled up against a steady twist and left the burst no room: 95 % mark 17°. Now 3.3 to 3.9° (2.0.4: 3.6°) | yes |
| 13 | peak rate held under 150°/s, with shorter ramps | at 208°/s a body that a hand stops at once looks like a broken gyro to SF-8, which then stops with reason 8 (4 of 1200 in the fault campaign; now 0). Costs 0.4 s a turn | yes |
| 14 | ramps of small sweeps scaled for 36°, not 50° | with the shorter ramps one turn in 20 by 15° on plain friction needed a second try (M9, M21) | yes |
| 15 | wound up, the wheels make way when the balance needs them further apart | the only new kind of fall: 2 of 600 Monte Carlo robots ran a wheel to its limit, waiting wound up. Now 0 of 600, as 2.0.4 | yes |
| 16 | the let-down ends once the body has come back 1° past the target and still moves | on plain friction it slid through the target at 14°/s, just under what counted as sliding, and a second sweep fetched it back (M9, 2 of 20 turns by 15°). Now every one keeps 14.9°; quarter turns there 14 → 9 s | yes |
| 17 | the slow offset of step 11 out again; what a turn left in the wheels goes by itself, a quarter a second | the pattern script of the bench day showed it: in the last minute a wheel reached 24 (14 to 33), with 2.0.4 14 (9 to 19). At 4 units/s² the offset held the heading no better than nothing did (0.8° against 0.7° in a minute; slippery floor 85° against 86°; the same with the cable) and kept the wheels running. Now 18 (12 to 25), and 7 to 8 from the sixth second on, as 2.0.4 | yes |
| 18 | one limit for every phase of a turn: near 70 no wheel is driven further, to either side, and beyond it the pair makes way for the balance | 3 of 1500 Monte Carlo robots were stopped with a wheel at 100: a stop on a slippery floor, and step 16's halt while the balance needed the wheel. Now 0 | yes |
| 19 | on a slippery floor turn slower (the wheels could pay for it there) | no fewer stops, longer turns | no |
| 20 | turning faster than 30°/s that no sweep asked for is braked | **on half the grip 2.1.0 was stopped twice as often as 2.0.4**: the sweep makes the drive wheel roll, a rolling tyre holds the body less, it spins up, the drive wheel runs off. Stops among robots that made four turns: 2.0.4 21 of 8700 (0.24 %), without the brake 9 of 1400 (0.64 %), with it **22 of 6800 (0.32 %)**, with the final firmware 20 of the same 6800: no difference from 2.0.4 that these numbers could show, and no gain either. (My first count, 4 of 2600, was luck.) Step 19 once more, with the brake, looked better on 2600 robots (5) and was not on 3500 others (12) | yes |
| 21 | the same brake standing, from 20°/s, up to a wheel speed of 45 | the gate `rare_robots.py` failed: two robots on a slippery floor went 87 and 91° astray in five minutes (75 allowed). By the rates 2.1.0 was better than 2.0.4 already, but the brake helps there too. Of 1000 new robots 87 (2.0.4) → 71 → **52** go astray, the two 29 and 33°. A first version left the wheels running after it and was no use to these two | yes |
| 22 | plan one round a control step, not all four in one | on the emulated chip a step took 2.33 ms while it turned; 2.0 are allowed. Now 1.77, and 1.87 at the most in any state. A quarter turn takes 0.1 to 0.3 s longer | yes |
| 23 | a turn of more than 135° is over at 0.3° by the gyro, not 0.6° | acceptance M9 failed: −360° on the floor that grips most ended 2.10° off in 19 of 20, 2 are allowed. A full turn takes 66 s there, with 2.0.4 42 s, and the gyro drifts longer. Of 200 such turns 6 were off by more than 2°, now 3; 2.0.4 none | yes, but 2.0.4 is better here |

**A quarter turn, 2.0.4 → now**, middle (95 %):

| | took, s | starts | jerk, 1000°/s³ | path | peak, °/s | off, ° | rolled, cm | fastest wheel |
|---|---|---|---|---|---|---|---|---|
| bench robots, floor as the model has it | 8.9 (13.9) → **5.2 (8.5)** | 3 (6) → 2.5 (4) | 10.5 → **3.5** | 2.5 → 1.8 | 118 → 145 | 0.7 (1.8) → 0.7 (2.2) | 1.2 (3.4) → **0.8 (2.4)** | 43 → 68 |
| floor 0.6 | 9.8 (23.6) → 6.5 (11.9) | 1 → 3 | 10.6 → 2.5 | 3.1 → 2.0 | 125 → 135 | 0.7 → 0.8 | 1.3 → 1.0 | 36 → 58 |
| floor 1.4 | 9.5 (12.8) → 6.3 (9.5) | 6 → 3 | 10.3 → 3.7 | 2.4 → 2.0 | 113 → 144 | 0.7 → 0.6 | 1.2 → 0.9 | 56 → 67 |
| floor 2.0 | 11.2 (14.6) → 9.1 (11.9) | 6 → 6 | 9.8 → 4.6 | 2.2 → 1.9 | 107 → 144 | 0.7 → 0.6 | 1.3 → 1.1 | 71 → 68 |
| with the USB cable | 9.7 (18.3) → 6.0 (10.5) | 3 → 2 | 10.8 → 3.7 | 2.8 → 2.0 | 118 → 145 | 0.8 (2.8) → 0.8 (4.2) | 1.2 → 1.0 | 44 → 68 |
| 300 Monte Carlo robots | 9.7 (16.9) → 6.5 (11.7) | 4 (7) → 3 (6) | 10.6 → 3.7 | 2.6 → 2.1 | 117 → 142 | 0.8 (2.4) → 0.8 (3.0) | 2.8 (9.7) → 2.5 (10.4) | 48 → 68 |

(With C3's standing law in both benches; its effect on turns and drives is small.) So a turn is one sweep on a floor like the model's, but not one *start* by the measure of A: 17 % of the turns there, 10 % of the Monte Carlo robots' (2.0.4: 16 and 19 %). **That goal is not met.** The rest are the slow way before and after:

**What physics does not allow.** One sweep in 2 to 3 s (see A). And the wind-up and the let-down show: the body goes back some 10° before the sweep and comes back some 12° after it,
slowly, because the tyre lets go of what it holds as the drive wheel rolls. That slow way back often goes just over 10°/s, and then counts as a start. Worse than 2.0.4: the wheels run faster (68, still under their ceiling), and the 95 % mark of where a turn ends with the cable in and among the Monte Carlo robots.

## C2. Drives

**What was wrong**, seen in plots of single drives: for the first second the wheel hardly rolls (the body has to lean first, and nothing told it to), then it runs past the 8 counts a
tick asked for, to 11 and with a warm motor to 17; both reaction wheels go up to hold the heading, reach their steering limit of 45, and from there the heading goes: 50° and more in under a second.
After the release the robot rolls on, further than it went before it.

Bench: drives of 1.1, 2 and 5 s, forward and back, 48 bench robots and 60 to 100 Monte Carlo robots, with the drive motor at 1, 0.85 and 0.7 of its strength. Simulation.
"Swing" is the change of heading from the start to 2 s after the end; middle and 95 % mark, for 2 s and the Monte Carlo robots unless it says otherwise.

| Step | Idea | Result | Kept |
|---|---|---|---|
| 1 | the speed follows a plan with limited jerk; the lean for speeding up and for the tyre's resistance is asked for in advance | rolls from the first moment, no overshoot with a cold motor; swing 12.7 → 9.3°, warm still 22 of 48 stopped | yes |
| 2 | steering limit 60 or 62 instead of 45 | swing 9.3 → 6.3°, and with step 5 1.9 (8.3)° | **no: it is one of the wheel ceilings the order keeps** |
| 3 | learn the drive motor's strength while it rolls, from its speed against what the command should give; the command is divided by it | learned 0.6 to 1.1, mostly within 0.03 of the truth after two drives of 2 s; **stops with a motor at 0.7: 22 → 0 of 48** | yes |
| 4 | stiffer steering (40, 12 instead of 10, 4), and learn how much rolling turns this robot | swing 3.9 → 2.3°. The learning alone changes little (3.9 → 3.3); it is for the robots at the edge | yes |
| 5 | roll slower as soon as a reaction wheel is over 5 units, down to 1 count a tick at 35 | swing **2.1 (8.9)°**, but half as far in 2 s and a fifth as far in 5 s. **M6 fails: the wheel has to reach 7 within 3 s** | **no** |
| 6 | roll slower only when the heading has already strayed, and gradually | M6 holds; swing 3.9 (44)° | yes |
| 7 | learn the tyre's resistance too, for the lean in advance | reaches 7 on all nine plants of M6 again | yes |
| 8 | wind the reaction wheels to the far side before rolling, to have twice the room | the tyre gives way meanwhile: 7° of swing before it rolls at all | no |
| 9 | jerk limit 10, 20, 40; lean led faster or slower; gentler braking; ramp of 4; other ends of a drive | jerk at the start 4.3 to 5.1 whatever is set; a ramp of 4 fails M6 | the middle values |

**2.0.4 → now**, middle (95 %):

| | swing, ° | left over, ° | on after the release, cm | rolled while asked, cm | fastest wheel, 95 % | stopped |
|---|---|---|---|---|---|---|
| 2 s, motor 1 | 7.9 (69) → **3.6 (42)** | 4.5 → 2.3 | 11.5 → **7.1** | 8.6 → 9.8 | 75 → 58 | 0 → 0 of 100 |
| 2 s, motor 0.7 | 30 (115) → **4.4 (43)** | 23 → 3.0 | 21 → **6.7** | 11 → 10 | 88 → 63 | **40 → 0** of 100 |
| 5 s, motor 1 | 42 (212) → **22 (120)** | 39 → 20 | 7.7 → 7.0 | 47 → 35 | 76 → 71 | 1 → 0 of 60 |
| 5 s, motor 0.7 | 82 (272) → **24 (123)** | 73 → 21 | 14 → 6.4 | 61 → 36 | 92 → 73 | **34 → 0** of 60 |
| 2 s, bench robots | 12.7 (54) → **6.8 (29)** | 10.5 → 5.4 | 12.5 → 7.0 | 8.0 → 9.4 | 68 → 56 | 0 → 0 of 48 |
| 2 s, bench robots, cable | 12.8 (81) → **8.1 (54)** | 8.5 → 4.4 | 11.5 → 6.6 | 7.5 → 9.4 | 72 → 59 | 0 → 0 of 48 |
| 1.1 s, bench robots | 4.4 (9.7) → **2.0 (8.7)** | 1.1 → 1.2 | 3.3 → 4.8 | 1.0 → 2.5 | 53 → 53 | 0 → 0 of 48 |

**A weak motor's command is raised to 4700 at most.** The learned strength took weak motors beyond 5000, where SF-5's third clause counts: 5 false stops among 40,000 robots on carpet or with weak motors. With the bound none there, and the drives as before. In all sets together one is left, a robot of the older drive model that was pushed while its wheel ran at 22 for more than a second; the law itself asked for that. **So `false_stops.py` does not pass** (it asks for none, last met in S12); 2.0.4 does not either: 3 in that one set. With the older drive model, which the robot does not have, ten minutes of pushes, drives and turns end in a stop for 42 of 600 robots; without the bound 29, 2.0.4 90 of 300. Letting the command go beyond 4700 for 0.3 or 0.6 s did not help (14 of 300; with the plain bound 10 of the same). With the belt model none of 200 stops, with 2.0.4 17.

**The goal, under 3° in 2 s, is not met.** Rolling turns the body, the reaction wheels pay for it, about 55 units/s² of A + B at 8 counts a tick; 45 a wheel are 90, spent in 1.6 s. After that the heading goes,
whatever the law does. The three ways out are all the owner's to choose: drive slower than M6 asks (step 5: 2.1°), a higher steering limit (step 2), or shorter drives.

**The jerk did not get much smaller, and it does not come from the drive.** With the same measure, standing has 7.0 m/s³ before the drive, the first second 5.2, rolling 2.7, the end 5.1: it is the drive wheel sticking and
slipping, there all the time. No setting of the plan moves it. So this is C3's.

## C3. Standing

Bench: standing for 60 s, 128 to 160 bench robots and as many Monte Carlo robots, and 600 robots pushed so hard that some fall. "Jerk" is the drive wheel's, m/s³. Simulation.

| Step | Idea | Result | Kept |
|---|---|---|---|
| 1 | each number of the front-to-back law and of its kicks, take-up and friction help, one at a time, by 20 to 50 % (20 variants) | none is a gain of its own; less damping is calmer, a harder take-up worse | the lesson |
| 2 | less damping (gains 6 and 7 at 0.8 and 0.75) and a gentler way through the belt's slack | jerk 6.7 → 4.1, turning back 0.6 → 0.35 a second. **But hard pushes: 59 to 78 of 600 fall, not 39** | no |
| 3 | the same only while it stands calmly; 2° of lean or 20°/s of tipping bring the full law back at once | hard pushes as before (38 to 41); front to back it rocks 5 to 9 % more | the switch |
| 4 | with it 1.1 times gain 5, against the rocking | rocking gone, jerk 6.1 → 4.7. **But the margins that `design_control.py` asks for are missed**: sensitivity 4.6 (3.5 allowed) | no |
| 5 | gains with which the margins hold (gain 7 at 0.93 or more) | gain 5 × 1.2, gain 6 × 0.9, gain 7 × 0.93: sensitivity 3.0; jerk **6.1 → 5.2** and **6.2 → 4.8**, turning back 0.6 → 0.5 and 0.53 → 0.43, front to back 0.171 → 0.163° and 0.166 → 0.152°, sideways the same, hard pushes 44 of 600 (2.0.4: 45) | **yes** |

With the final law, 128 robots each: jerk 5.7 → 5.2 (bench) and 5.8 → 4.5 (Monte Carlo), turning back 0.55 → 0.48 and 0.46 → 0.43.
A modest gain: a tenth to a fifth less jerk. The rest is the drive wheel itself: 8.5 counts of slack in the belt and a tyre that holds until it lets go. In turns by angle the full law stays, or they take 5 % longer.
`design_control.py --check` now asks the same margins of the calm law as of the full one.

## C4. From one motion to the next

Measured: the body's angular acceleration in half a second round each change (64 bench robots). **No change is rougher than standing itself**, so nothing was built for it. Setting off for a turn went from 30 to 11°/s² sideways
(standing: 13), the end of a drive from 41 to 25°/s² front to back (standing: 58). C1 and C2 did that: speeds and wheel speeds now run along S-shaped ways, and when a turn ends the wheels stay as they are.

## All gates, 2.0.4 → 2.1.0

| | 2.0.4 | 2.1.0 |
|---|---|---|
| Acceptance on this PC; in the nightly campaign (Linux) | 31 of 31; M9 missed the day before | 31 of 31; **M20 missed** |
| Soak, 48 robots, 10 min; with the older drive | 43; 35 | **48; 45** |
| Rare robots repaired; at the edge; older drive | 3 of 3; 8 of 12; 9 of 20 | 3 of 3; **12 of 12; 19 of 20** |
| Faults | 0 of 1200 wrong | 0 of 1200 wrong |
| Hard pushes that end in a stop | 45 of 600 | 42 of 600 |
| Longest control step on the emulated chip, ms (2.0 allowed) | 1.72 | 1.87 |
| False stops of SF-5's third clause, 10,000 pushed robots on each drive model | 0; **3** | 0; **1** |
| Last through 8 s forward and 8 s back, any motor, floor and slope, of 1992: belt; older drive | 873; 695 | **1430**; 832 |
| The same on carpet | 497; 303 | **910**; 313 |
| Ten short drives in a row | 1169; 861 | **1407**; 819 |
| Pushed while driving, of 9962 | 3510; 2446 | **4575**; 2372 |
| Slippery floor, 5 min: heading at the 95 % mark; more than 75° astray | 127°; 87 of 1000 | **82°; 52 of 1000** |
| The same, `heading_hold.py`'s own robots: belt, astray; older drive, astray and fell | 103; 260 and 61 | **55**; **400** and 28 |
| Four quarter turns, ordinary floor: stopped | 0 of 2700 | 0 of 1500 |
| The same on half the grip | 21 of 8700 | 20 of 6800 |

**M20 on Linux**: jerked round twelve times on half the grip, plant 5 ended 15.4° off; 15 are allowed. The last digits differ there, and the motion is chaotic. Over 60 sets of noise M20 misses in 4, with 2.0.4 also in 4, always with plant 5: no worse, but the campaign stays red until this is decided. The limit was not touched.

**One robot is odd**: rare robot 78 with the *older* drive model fell on the slippery floor with 2.0.4; now it stands, and turns round four times in five minutes. That model only reports, it does not judge (CD-23).

## B. The demo page

- **Versions**: 2.0.0 to 2.0.4 out of their own commits, today's from the working tree; one file each, about 80 KB, fetched when chosen. **Beside it**: a second version with the same random numbers and the same commands in the same steps.
- **Two faults of the old page, by this session's rule**: the plots drew the wheels' speed as a mean of four steps and left points out when there were many, and the recordings were kept as means of two readings. Now every step and every reading is drawn;
  where several fall on one pixel the line goes through the lowest and the highest. A recording is never interpolated, and the run with 5 readings a second is drawn as dots and says what it cannot show.
- **The proof** (`look.mjs`, in CI): in 60 pictures the drawn body is exactly the simulated state, never more than 5 ms old; the plots' every step is what the robot does when it is played again outside the browser from its seed and commands: 0 apart.
  `check.py`: every version is step for step the one of the firmware's own test harness, and the page's measures are `smoothness.py`'s within 0.02 %.
