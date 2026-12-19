# F1: review of open firmware 2.0.0 before its first start

2026-12-18 and 19, on commit `42c972a` (`main`). Public material only: the specification, `firmware/`, QUESTIONS, the logs of S12, S13 and S17, the data pack. No robot, no flashing,
no key, nothing changed under `firmware/`. Written before any private material was opened in this session.

**How it was checked.** By reading, and by simulation on a copy of `firmware/` outside the repository, in which a few constants can be set from the compiler's command line
([review-f1/](review-f1/README.md): scripts and results). About 80,000 simulated runs: 2000 robots a case for delay, weak motors and noise; 300 a case for starts; 20 seeds a case for turns, both
drives. Every number below can be made again from there.

"Opus" = Opus 5.5 High in a clean-room session. Classes: **must** = before the first start of 2.0.0 on the robot; **should** = before driving, turning or longer runs; **later** = when recordings of 2.0.0 exist.

## Verdict

**The firmware is fit for a first supervised stand, once the five board values are in.** No way was found to start a motor uninvited, to lose a stop, or to run on with a dead sensor, a hung
program or a dead link. The safety core does what its specification says, and the faults that matter end in the safe state.

What the review adds is about the day itself and about the next step after standing:

1. Three things in the plan for the first start do not fit what the firmware will do (findings 1 to 3). None needs a change of the firmware before the first start; all three need a change of the plan, and two a new test.
2. The margin of 0.7 s on the full turn is not worth tuning. What costs the time is a fixed number, and a let-down that follows the floor halves the turn (finding 4).
3. **Q37: keep 37.5.** **Q38: both readings hold.** Reasons below.

## Ranked findings

| # | Class | Finding | Expected gain | Risk of the change | Test that proves it |
|---|---|---|---|---|---|
| 1 | **must** (plan), should (firmware) | **Every reset counts as a trial start, and bench day 2's image has nothing to fall back to.** Three resets before it confirms itself, of any kind, and the bootloader starts nothing any more; one watchdog reset does the same. The reset that leaves the ROM loader is the first of the three | no day lost to a robot that must be written again | plan: none. Firmware: see "Trial" below | `review-f1/trial.c` on the bootloader's own decision code; H7 gets the new rows |
| 2 | **must** (plan), should (test, firmware) | **A start held half a degree off balance and let go late runs the wheels past 40.** The plan says: press Space if a wheel passes 40, and a good run has "at most 40". Held 0.5° off and let go 0.3 s late, 19 of 20 robots stay under 49, the middle one reaches 39; at 1.0° it is 59 and 45. M3 promises "no flywheel above 40", and holds only for a robot held exactly at its balance point | good first runs are not ended by hand, nor counted as failed | none: it is a threshold of the plan and a wider test | `review-f1/start_window.py`; M3 with the body held 0.5° and 1.0° off |
| 3 | **must** (plan) | **Sideways is the narrow way, front to back is not.** Let go 2° off sideways, the wheels reach 69 in 1 of 20 robots; 3° off front to back, 21. SF-13 lets a start through at 3° either way | the app's start window can be wider front to back (the owner finds it too strict) without any cost, and must not be wider sideways | none | the same script, both axes |
| 4 | should | **The full turn's 0.7 s margin comes from the wheels' let-down, fixed at 10 units a second (CT-11).** Let down as fast as the floor holds, a full turn on the grippy floor takes 56 to 69 s instead of 116 to 117, the wheels reach 48 to 51 instead of 57, and a single burst keeps 12.3 to 14.4° instead of 11.6 to 11.8 | margin of 50 s instead of 0.7 s; Q37 no longer arises; wheels 6 to 9 units further from SF-3 | medium: a new piece of the turn law, and CT-11 changes (owner). On a slippery floor it must fall back to today's rate | `review-f1/turns.py`, variants `adapt2`, `adapt3`; then M9, M20 and `heading_hold.py` unchanged |
| 5 | should | **A measured delay under 2 ms is not believable, and the script calls it GOOD.** The sensor's own low-pass (set to 94/98 Hz) is 2.8 ms late by its datasheet. `sensor_delay.py` accepts anything from 0 to 10 ms | a wrong measurement is not taken for a very good sensor | none | `test_sensor_delay.py`: a made-up recording that reads 1 ms gives NO RESULT |
| 6 | should | **In update mode, `begin` erases the slot on trial although no key is built in.** No update can succeed without a key, so the only thing the command can do is destroy the one firmware there is | the only image cannot be erased over Bluetooth on bench day 2 | low: one check in the bootloader's protocol | H7: key all zeros, `begin` refused; `review-f1/trial.c` shows today's answer |
| 7 | should | **The step time of 1.39 to 1.45 ms is an estimate that rests on one assumption** (two processor cycles for each instruction). Bench day 1 confirmed the sensor bus's share on the real chip; the arithmetic's share, 0.58 ms, has never run on one | the first real figure, before the motors are on | none | read the longest step from the F2 frames with the robot lying down (plan, part E) |
| 8 | should | **SF-13 allows a start 3° off sideways; nothing the reaction wheels can do covers that cleanly.** At 2.5°, let go late, 21 of 289 robots are stopped by SF-1 or SF-3 | a start the firmware takes is a start it can hold | low: it only refuses more. Owner's decision (new question Q39) | H1 at the new threshold; `start_window.py` |
| 9 | later | **A weaker drive motor has no correction.** With every motor at 88 % (a battery at 22.2 V instead of 25.2), 27 more of 2000 robots fall on the older drive model, none more with the belt. The battery voltage is measured in every tick and not used | on the pessimistic drive model, 27 falls fewer in 2000 with a low battery | low to medium: the reading is noisy and sags under load, so it must be smoothed and bounded | Monte Carlo with `drive_strength` 0.88 and the battery at 22.2 V |
| 10 | later | **The measured delay only gates the build; the law does not use it.** Up to 10 ms more the built-in setting is the best one. From 15 ms on a setting that follows the delay halves the rocking and saves most of the falls | if a robot ever measures 10 to 15 ms, there is an answer that is not "raise the limit" | low: only chosen when the measurement says so | `monte_carlo.py --delay 3` with `SENSOR_LATE` 1.8 |
| 11 | later | **SF-2 wants 1000 ticks in a row under 22.2 V.** One reading above it starts the count again, so a battery that sags under load and recovers is never stopped by this rule | the cells are protected under load too | low: count up and down as SF-3's third clause does | H1 with a reading that dips every second |
| 12 | later | **Two things the simulation cannot show, to look for in the first recordings**: a lean of the accelerometer that grows with wheel speed (vibration), and gyro steps near SF-8's 150 °/s (the limit was set from recordings made with another filter setting) | known before the first long run | none | from the first USB recording of 2.0.0: roll by the accelerometer alone against wheel speed; the largest step between two samples (should stay under 75) |

## 1. Safety rules and their tests

**Verdict: sound.** Read rule by rule against 04-safety and `fw_defs.h`; no number differs.

- The gate is the only way to the pins and reads the mode alone. A stop beats a start of the same tick. The stop bytes act inside damaged traffic.
- Every counter runs in every tick, the reason is the first in a fixed order. SF-3's third clause counts up and down, as specified.
- A fault of the processor, a stray interrupt and the crystal's failure all end in the safe state and then in the watchdog (`startup.c`). The watchdog's lockout outlives every reset but a power-on.
- **Finding 8** is the one place where a limit is wider than the robot: the start check takes 3° either way. Front to back that is right (finding 3). Sideways it is not.
- **Finding 11**: SF-2 as written cannot fire on a battery that only sags under load. No hazard to people; the app has its own limit of 23.0 V while running.
- Not a finding, a reminder: a robot held loosely may go on balancing (Q32, accepted). The plan's "never grab it, stop with Space" is the rule that covers it.

## 2. Control law and attitude filter

**Verdict: sound, and its weak spot is where the documents say it is: the sensor's lateness front to back.**

### Delay (findings 5 and 10)

2000 robots (3000 to 4999, belt), each with the sensor later than identified by the same amount. `SENSOR_LATE` is how far the law carries lean and rate on; 0.8 of a tick is built in.

| Sensor later by | Stood, built in (0.8) | Rocking front to back, middle / 19 of 20 | Stood, setting that follows the delay | Rocking |
|---|---|---|---|---|
| 0 | 1987 | 0.20° / 0.28° | (0.8 is best) | |
| 5 ms | 1988 | 0.20° / 0.35° | 1987 with 1.3 | 0.24° / 0.36° |
| 10 ms | 1988 | 0.26° / 0.91° | 1985 with 1.8 | 0.29° / 0.59° |
| 15 ms | 1979 | 0.82° / 1.88° | **1986** with 1.8 | **0.41°** / 1.65° |
| 20 ms | 1624 | 1.94° / 3.26° | **1918** with 2.8 | 1.25° / 2.61° |

(10 or 11 of each 2000 never start, their sensor is too noisy to settle. Of the others, up to 15 ms nearly all that are lost are stopped by the drive wheel's rule SF-5, not by falling.)

- **The gate at 10 ms is in the right place**: up to there nothing is lost, only the rocking at rest grows. Expect 0.3° at rest if the measured delay is small and up to 0.9° if it is near 10 ms.
- **What the measurement should read**: about 3 ms. The low-pass is 2.8 ms late by the datasheet, the read adds a little, and `sensor_delay.py` already allows for the encoder's half tick.
  Bench day 1's rough figures (1.3, 3.1 or 5.1 ms, depending on what was assumed) agree. The simulation's "0 more" is the lateness of the recordings the model was fitted to, which is not known and not
  negative; so taking the measured figure as "more than identified" is the safe reading, and the columns for 0 and 5 ms are the ones to expect.
- So a result under 2 ms means the measurement is wrong, not the sensor fast (finding 5).
- Beyond 10 ms the answer is a setting that follows the delay, not a new limit (finding 10). Not needed unless a robot measures it.

### The start (findings 2, 3 and 8)

300 robots a case (5000 to 5299, belt). The hands hold the body like a clamp, so far off its **true** balance point, and open with key 1 or later. "Wheel" is the fastest reaction wheel of those that stood.

| Held off by | Let go with key 1: wheel, middle / 19 of 20 / worst | 0.3 s late | 0.7 s late | Stopped, of those that started |
|---|---|---|---|---|
| 0, sideways | 10 / 17 / 22 | 25 / 38 / 43 | 31 / 36 / 44 | none |
| 0.5° | 9 / 16 / 24 | **39 / 49 / 55** | 37 / 47 / 58 | none |
| 1.0° | 13 / 19 / 21 | **45 / 59 / 67** | 44 / 57 / 67 | none |
| 1.5° | 17 / 34 / 73 | 51 / 66 / 74 | 50 / 65 / 76 | none |
| 2.0° | 26 / 69 / 79 | 57 / 73 / 83 | 56 / 71 / 84 | 1 and 3 of 299 (late) |
| 2.5° | 53 / 66 / 71 | 62 / 73 / 84 | 61 / 75 / 85 | 21 and 15 of 289 (late), SF-3 and SF-1 |
| 3.0° front to back | 10 / 21 / 29 | 25 / 39 / 42 | 31 / 38 / 42 | 1 of 155 (held start) |

- **Why late is dear.** While the hands hold it, the soft start lets the wheels run apart to 20 each to see whether the body answers (CT-13). That speed is in the wheels when the hands open, and the
  catch comes on top. It cannot simply be made smaller: with a bound of 16 each a late start is 5 to 6 units better, but a free start 1.5° off gets worse (61 instead of 34 in 19 of 20), and below 15
  each a held robot would look like one that stands calmly, so the held-start rule would no longer see the hands. Tried, not recommended.
- **What follows for the first start**: level sideways as well as it can be done, and let go on the word, not after it. A wheel at 40 to 60 in the first two seconds is what a normal start looks like.
  The abort rule of the plan should be: **60 at any time, or above 40 after the first two seconds.** SF-3 itself stops at 60 for 1 s, 72 for 0.5 s and 85 at once.
- **What follows for the app**: after the first run the firmware knows the balance point (CT-14, kept until power-off, in F2 and on page 4). Level to that, not to the zeros.
  The window may be 3° front to back. Sideways it should stay at 1° for a start on Enter.
- **M3 should be asked the hard way**: held 0.5° and 1.0° off, let go 0.3 and 0.7 s late. As the specification's sentence stands ("no flywheel above 40") it fails that today; either the soft start
  gets better or the sentence says what is true (40 when held at the balance point, 60 when held within 1°). That is a question to the specification (new Q40), not a fault to hide.

### Weak motors and noise (findings 9 and 12)

2000 robots (20000 to 21999), stood of 2000:

| | Belt | Older drive |
|---|---|---|
| as they are | 1990 | 1992 |
| every motor at 94 % | 1989 | 1988 |
| every motor at 88 % | 1986 | **1965** (26 fall over, SF-1) |
| only the drive motor at 88 % | 1988 | **1968** |
| accelerometer noise 3, 10, 33 times the assumed | 1990, 1990, 1931 | |

- The reaction wheels' correction (S9) does its work: weakness there costs nothing. What is left is the drive, on the older model only.
- With 33 times the noise nobody falls: the 59 more are refused at the start (reason 24, the stillness test), the rest stand, and the balance-point estimate is off by 0.27° instead of 0.13° in 19 of 20.
  **Plain noise on the accelerometer is not a risk.** A steady error that grows with wheel speed would be, and no model here has one.

### Read and found good

- Signs, units and the prediction over the commands under way agree with the plant's. Every integrator is limited, starts from zero and waits at a limit.
- The filter has no singular pose; a missed sample loses no rotation; a false sample is refused; a value that is no number stops the motors in the same tick.
- The sensor's two unmeasured numbers (height, way per count) hardly matter (S13: 98 to 100 of 100 stand with either wrong by 20 %).

## 3. Belt-slack compensation

**Verdict: correct as built; nothing new found.** The follower corrects itself at every full crossing of the gap, the gentle push is bounded at 900, the law has the motor back in the same tick, and no
safety rule reads either setting. The campaign's set with 0 to 20 counts of slack (7 of 10,000 fall) covers a belt that is tighter or looser than measured. What only the robot can show: a slack that changes round the
wheel's turn, and a belt that slips.

## 4. Turning: the 0.7 s, Q37 and Q38

20 seeds a case, both drives. "Fit of S13" is the heading as bench day 1's runs make it (not adopted), on the floor with twice the grip. Left: belt, right: older drive.

| Law | One burst keeps (1 of 20 keeps less) | Full turn takes (19 of 20) | Fastest wheel, burst / full turn |
|---|---|---|---|
| **as built** (37.5 a burst, let-down 10 a second) | 11.6° / 11.8° | 115.8 s / 117.0 s | 43 / 57 |
| 39.5 a burst (Q37) | 12.3° / 12.5° | **117.2 s** / 115.1 s | 45 / 57 |
| catch-up 8 °/s instead of 6 | 11.9° / 11.8° | 116.0 s / 114.3 s | 44 / 58 |
| let-down 15 a second, fixed | 13.1° / 12.9° | 81.6 s / 81.6 s | 43 / 51 |
| **let-down that follows the floor**, up to 20 a second | 14.4° / 12.3° | **67.0 s** / 68.7 s | 43 / 50 |
| the same, up to 30 a second | 14.2° / 13.3° | 55.5 s / 60.5 s | 43 / 51 |

On the model in use, floor with twice the grip: as built 12.2° and 112 s; following the floor 14.1° and 60 to 64 s. On the nominal floor: 15.2° and 62 s as built; 14.4° and 52 to 55 s.

- **Where the time goes.** A full turn is 33 times "0.3 s of turning, 3.5 s of waiting". The waiting is the let-down of the wheels at 10 units a second, and that number is in the specification (CT-11), not a
  property of the floor. On the nominal floor 10 is near the most it holds (the body's reaction is 41 °/s², the floor holds 60); on a floor with twice the grip it holds twice as much, and the law
  does not use it. The grippy floor is exactly where the turn is slow, and exactly where the wheels could come down faster.
- **The lab's variant** raises the rate by one tenth a second while the body stands and halves it when the body starts to slip (the law already stops the let-down at 2.5 °/s of slip). It is a sketch, not a
  design: in 3 of 240 full turns on the tested floors the heading was more than 2° off at the end, and on the nominal floor a burst keeps 0.8° less. On a floor with half the grip, which no test asks for, it is no better and no worse than the built law. But the size of the gain is clear, and it comes with *lower* wheel speeds.
- **A fixed 15 a second is not the answer**: on the nominal floor it is more than the floor holds (62 against 60), the body slips back, and a burst keeps 14.1° instead of 15.2°.

### Q37: 39.5 instead of 37.5 for each burst? **No. Keep 37.5.**

1. It buys 0.65° in one case, on a fit that is not in use, on a floor nobody has measured.
2. It is paid from the wheels' room, the one thing a burst must leave alone: 2 units more in a burst, and a burst that starts from 14 then ends at 53.5, half a unit under the 54 at which the law cuts it (S17 lowered the start to 14 for just that).
3. It does not help the full turn: with the belt its margin shrinks from 2.2 s to 0.8 s.
4. The same 12° comes for nothing from the let-down (finding 4), with the wheels 6 to 9 units slower.
5. Test U6 (six short bursts on the real floor) has not been run. It decides what the floor is, and it should be run before any number of the burst is touched.

If the owner wants more turn per burst after U6, take it from the let-down. If the real floor turns out as grippy as that fit and nothing else is done, 38.5 (11.9° / 12.1°) is the most that is free of point 2.

### Q38: the two readings

**(a) "At up to 45 °/s" is said of the target heading: holds.** Measured on 120 single bursts: the body is never more than 0.1° ahead of a heading that runs at 45 °/s from the burst's start. Its
rate, averaged over 20 ms, peaks at 57 to 63 °/s in the first swing, as before S17, and the 6 °/s of catch-up only ever bring it back to the line. So the turn as a whole never goes faster than CT-12 says.
The sentence in CT-12 should say so in words: *the target heading advances at up to 45 °/s; the body may be asked for up to 6 °/s more while it is behind it, never to get ahead of it.*

**(b) "For 3 s at most" against "no flywheel above 60": holds, the 60 goes first.** A safety-relevant limit outranks a waiting time. The code does it: the next burst waits for room, and a turn that never gets room ends by its
own time limit, where the body is. CT-12's sentence should read: *until it is within ±5, or for 3 s, and longer if the next burst would take a wheel beyond its room.*

Neither reading loosens anything.

## 5. Sensor clock and delay handling

**Verdict: sound.** The tick is the sensor's own data-ready edge; the law takes 5 ms a tick, the real clock ran 5.005 to 5.007 ms on bench day 1, and 0.1 % of error in a rate is nothing. An early edge is
refused and counted, a silent sensor is replaced by the 1 kHz timer after 6 ms and the tick marked as one without a sample, and SF-9 looks at start to start, which also sees a masked interrupt. The bus keeps
400 kHz (Q35). Delay: section 2.

## 6. Held-robot detection

**Verdict: as specified, and the accepted gaps are the right ones.** A held start ends within 2.0 s without winding the wheels; a wheel in the air ends within 2 s; a robot grabbed while its wheels run is stopped
within 2 s of that. What is left is written down and decided (Q27, Q32, Q33). The review's one addition is finding 2: the start is where hands meet the firmware most often, and the simulation's hands are a clamp. Real
hands give way, so the body may "answer" while they still hold it, and the soft start then ends early. The first recordings of real starts should be read for that: the time from key 1 to the end of the soft start, against when the hands opened.

## 7. Update: trial, confirmation, rollback

**Verdict: the logic is right and well tested. Two things about bench day 2's single image.**

### Trial (finding 1)

The bootloader's own decision code, run on the state that `fill_and_build.py` writes (slot A on trial, nothing confirmed), `review-f1/results/trial.txt`:

```
(shortened)
reset 1 (the reset that leaves the ROM loader): firmware started, trial starts counted 1
reset 2 (a reset by the reset pin (a serial port opened)): firmware started, trial starts counted 2
reset 3 (a switch-on): firmware started, trial starts counted 3
reset 4 (a switch-on): UPDATE MODE, nothing started, rolled back
a watchdog reset after the first trial start: UPDATE MODE, nothing started
```

- That is the specification (Q10), and with a second, confirmed image behind it it is right. With one image there is nothing to roll back **to**: the robot is then safe, silent, and has to be written again over USB, which needs the owner's yes again.
- The plan says "never switch it on three times before E6 is done". It should say **reset**, and count the first one. This board's USB adapter may pull the reset line when a serial port is opened, so a recorder started at the wrong moment is a reset too.
- To confirm, the firmware needs all of: 30 s running, a valid Bluetooth frame, the robot lying (more than 15° from upright) and still for 2 s, motors off. Held upright or carried about, it does not confirm.
- **For the plan (must):** after writing, connect the app, leave the robot lying, and do nothing else until the app shows that the trial flag (1024, page 5) is gone. Start no recorder and open no port in between.
- **For the firmware (should), as behaviour:** *while no other slot is confirmed, a trial is not given up for the number of its starts.* Such an image still refuses every start of the motors until it has confirmed itself, so counting it out
  protects nothing; a failed check of its hash still ends it, and so does the watchdog. With a confirmed slot behind it, everything stays as it is.

### `begin` without a key (finding 6)

In update mode (reached with the motors off by holding the button 3 s at power-on, or after a failed trial) `begin` for a slot that is not confirmed is accepted and the slot is erased; no signature is asked for until `end`. 07-bootloader says
so and accepts it, because the confirmed firmware stays. On bench day 2 the slot on trial **is** the firmware. With the key all zeros no update can ever be accepted, so the bootloader should answer `begin` with "refused" then.

### Read and found good

The journal under a power cut, the order "write the state, then act", the three starts and the one after a watchdog reset, the confirmation only for an image that was really started on trial, and that the firmware itself holds no code that writes flash.

## 8. Scheduler timing (finding 7)

1.39 ms (S9), 1.41 (S13), 1.45 with 32 bytes of commands in a tick (BUDGET.md); the limit is 2.0, SF-9 stops at 4.0 three times in a row.

- The figure is instructions counted on an emulated processor, times an assumed two cycles each. For code that runs from flash with two wait states that is likely on the high side, but it is an assumption.
- One share is confirmed: the sensor bus. It is paced by the chip's own clock, the estimate for it was 0.4 ms, and the bench program, which does little else, took 0.41 ms at most on the real chip (bench day 1).
- The share that is not confirmed is the arithmetic without a floating-point unit, 0.58 ms of an average tick. If the assumption were wrong by half, the longest tick would be 1.74 ms: still inside the limit.
- **So there is room, and one reading closes the question**: the longest step in the F2 frames with 2.0.0 lying down (about 1.0 ms is expected with the motors off), and again after the first 3 s run (about 1.4). Over 2.0 at rest: stop and look, do not start.
- The order of the tick, the lock of 11 µs round the main loop's reads, the watchdog fed only after a complete tick: read and found good.

## 9. Failure handling

**Verdict: sound.** For each fault, where it ends:

| Fault | Ends in | Checked by |
|---|---|---|
| processor fault, stray interrupt, crystal dies while running | safe state, watchdog reset, lockout until power-off | reading (`startup.c`, `chip.c`), `test_rules.py` |
| program hangs | watchdog (33 to 67 ms), lockout | H4, emulated chip |
| sensor silent, frozen, jumping, or one false sample | no sample used, stop by SF-8, or the sample refused | M8, M17 |
| a value that is no number | motors off in the same tick, the law starts afresh | H1 |
| link lost | direction dropped after 0.6 s, stop after 3.0 s | H2, M7 |
| EEPROM silent | built-in settings, a warning, no saving | H1 |
| late or long control step | stop after three in a row | H3 |
| battery low under load only | **not stopped by SF-2** (finding 11) | reading |
| trial image never confirms, no other image | **update mode, nothing starts** (finding 1) | `trial.c` |

## For Opus, in order

The clean-room tasks that follow from this are in PLAN-F1.md (written at the end of this run), with the tests first. In short: M3 with the body held off balance; the trial rule for a single image; `begin` without a key; the delay script's lower bound; then,
after the owner's answers to Q39 and Q40 and after test U6 on the robot, the let-down that follows the floor.

## Questions this review adds

For `firmware/QUESTIONS.md`, to be entered by the next clean-room session (this one may not change `firmware/`):

| # | Requirement | Question | Proposed |
|---|---|---|---|
| Q39 | SF-13 | The start check takes 3° from the zeros either way. Sideways the robot cannot hold that cleanly (finding 8). Narrow it sideways? | 2.0° sideways, 3.0° front to back. It only refuses more |
| Q40 | CT-13, M3 | "A start held for up to 1 s and then released goes on to balance with no flywheel above 40" holds only when it is held exactly at its balance point (finding 2) | Test it held 0.5° and 1.0° off. Until the soft start does better: 40 at the balance point, 60 within 1° |
| Q41 | CT-11, CT-12 | The let-down is fixed at 10 units a second. May it follow the floor, up to 30, falling back at the first slip (finding 4)? | Yes, after U6 has shown the real floor; the built-in 10 stays the rate it starts from and returns to |
| Q42 | 07-bootloader, Q10 | With no confirmed slot to fall back to, a trial that runs out of starts leaves a robot that starts nothing (finding 1) | While no other slot is confirmed, the count does not end a trial; the hash and the watchdog still do |
