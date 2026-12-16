# 4. Safety rules

Each rule says what the firmware must do, why (with evidence), and how it is tested. Test ids refer to
[08-acceptance.md](08-acceptance.md): **H** host unit tests, **R** replay of the data pack, **M** plant model, **B** bench (robot lying
down, motors unpowered unless stated), **U** upright on the robot. The firmware's rules are a second line: the app has its own limits,
and the power switch is the only stop that does not depend on software.

"Stop" below means: motors off within the same tick (both enables off, all commands 0), Fault hold, reason set, event F3 sent.

## Rules while the motors are on

| Rule | What | Why | Tests |
|---|---|---|---|
| **SF-1 Tilt** | roll or pitch more than 15° from the zeros in use, 6 ticks in a row: stop, reason 1 | a fallen robot must not keep driving; the original rule, seen to work (data pack u9b-00) | H1, R1 (u9b-00 trips at 0.345 s), M5 |
| **SF-2 Battery** | under 22.2 V for 1000 ticks (5 s): stop, reason 2. Under 22.9 V the LED blinks | two 3S packs; protects the cells | H1, B6 |
| **SF-3 Flywheel speed** | a flywheel at 85 or more for 5 ticks, or at 72 or more for 100 ticks: stop, reason 3. *Added in S7 (owner's approval Q24):* or at 60 or more for **1 s** *(owner's decision Q26, 2026-12-16; was 2 s)*, counted up in every tick at 60 or more and down in every tick below | a runaway means the body no longer answers. Good runs peaked at 69 (stock) and 49 (1.0.0). S7: the control law stops asking for speed at 70, so a robot that is grabbed while it runs kept its wheels at 60 to 70 for good (REVIEW-S6, C2). The longest good recording held 60 for 0.42 s | H1, R1 (u10-4-00 trips at 14.60 s), M4 |
| **SF-4 Flywheel command** | a flywheel command at ±3500 for 60 ticks (0.3 s): stop, reason 4 | a saturated loop has lost control; no recorded run came near | H1, R1 |
| **SF-5 Drive wheel** | drive speed above 40 for 10 ticks or above 25 for 100 ticks, or the drive command at ±6000 for 100 ticks: stop, reason 5 or 6 | a run-off; good runs peaked at 22 | H1, R1, M6 |
| **SF-6 Dead-man** | no valid Bluetooth frame for 3.0 s: stop, reason 7. Counted from the start command, not only after a joystick frame | a lost link must not leave it running; 1.0.0 armed this rule only after a joystick frame (review M1) | H2, M7, U5 (1.0.0 stopped 3.03 s after the link was cut) |
| **SF-7 Held direction** | a direction expires 0.6 s after the frame that set it (PR-10) | a lost release must not keep it driving | H2 |
| **SF-8 Angle sensor** | no new sample for 4 ticks; or all three gyro readings unchanged for 20 samples; or roll or pitch jumping by more than 10° between two samples: stop, reason 8. *Added in S7 (owner's approval Q24):* (a) a sample whose gyro reading differs by more than 150 °/s on any axis from the last good one is **no sample**: not used, counted as missing; after four in a row the new readings are believed again. (b) More than 10 % bad ticks within the last second (over 20 of 200; bad = no sample, a refused one, or a false edge on the ready line): stop, reason 8. (c) Over a missed tick, up to three in a row, the angles go on turning at the last rate, and the next sample corrects it | a stuck sensor balances nothing. S7: the angles are summed up from the gyro, so one false sample put them 5° off for seconds and every missed one lost what the body turned meanwhile (REVIEW-S6, C3 and S2). Recorded: at most 39 °/s between two samples. In every recorded run the gyro never repeated for more than 1 sample and the largest step was 1.04° | H1, R1 (no trip), M8, M17 |
| **SF-9 Late step** | a control step that starts more than 2.5 ms late or lasts more than 4.0 ms, three times in a row: stop, reason 10 | the loops' delay budget ([05-timing.md](05-timing.md)) | H3, B7 |
| **SF-10 Watchdog** | the independent watchdog, about 50 ms, fed only after a complete control step (or, with the motors off, by a check that the tick is alive). After a watchdog reset the motors stay off, reason 9 and flag 8 are shown, and every start is refused with reason 9 until the power has been fully off (battery off and USB out). No other reset (pin, software, update) clears this: it is kept in a backup register and only a power-on reset clears it. In SF-13's order it comes right after 27 *(owner's decision Q3, 2026-12-14)* | a hung program | H4, B7 |
| **SF-14 Held start** | in Starting, the body does not answer within 2.0 s; or within the first second the opposed flywheel speed reaches 35 while roll has moved less than 0.35° since the start: stop, reason 11 | every held start of 1.0.0 ran the flywheels to 92 to 101 (data pack, figure 4) | H1, R1 (s4-00 trips at 0.21 s, s4-01 at 0.48 s, s4-07 at 0.20 s; no other run trips), M3 |
| **SF-21 Drive wheel without hold** *(added in S7, owner's approval Q24)* | the drive wheel changes speed and the body does not answer: what the wheel and gravity must have done to the pitch rate lately (7 °/s per count a tick, against the wheel; gravity 49.4 /s² times the lean; both fading with 0.2 s) is 70 °/s or more, the wheel's share too, and the pitch rate shows less than 20 % of it, 12 ticks in a row. Also, in Starting: drive speed above 15 for 3 ticks with the pitch within 0.5° of where it started. Stop, reason 11 in Starting, 5 in Running | a wheel in the air, or a body held by hands, makes the balance law race the drive motor (REVIEW-S6, S1). Before this rule such a start ran up to 1.9 s and to 52 counts a tick. In the recordings the condition never held for more than 5 ticks | H1, R1 (no trip), M14, M16 |
| **SF-22 Numbers only** *(added in S7, owner's approval Q24)* | the attitude or the control law holds a value that is infinite or no number at all: motors off in the same tick, reason 8. The control law starts afresh | such a value passes every comparison, and turning it into a motor command is undefined (REVIEW-S6, C8). No input is known that causes it | H1 (`test_windup`, `test_tick`) |
| **SF-17 Stop** | key 2, the stop command of the app, the button: motors off within one tick of the frame's last byte | the user's stop; 1.0.0 took 0.03 s (findings, stage 4) | H2, U4 |

R1 replays every run of the data pack through the rules above, from the first tick with the motors on to the first tick after
(the original program's own stop shows as commands of 0 in its stopping tick). Expected: exactly the trips named in the table, at those
times ±0.02 s, and no trip in any other run.

## Rules at all times

| Rule | What | Why | Tests |
|---|---|---|---|
| **SF-11 Safe by default** | at reset, in the bootloader, in Off, Fault hold and Hardware fault: enables off, commands 0, before anything else after reset | nothing may move unless running (HW-9) | H4, B1 |
| **SF-12 Fault hold** | after a stop by a rule, every start is refused until the robot has been still (angles within 1° and wheels below 3) for 2 s; the refusal keeps the fault's reason | no restart into the same fault | H1 |
| **SF-13 Start checks** | a start (key 1, command, button) is refused, with a reason, unless: not in Fault hold or Hardware fault; roll and pitch within 3° of the zeros in use (20); both angles changed by less than 1.5° over the last 0.5 s (21); every wheel below 3 (22); battery at least 23.0 V (23); 5 s since power-on and the attitude settled (24); not saving (25); a valid frame within the last 1.0 s (26); no hardware fault (27); a trial firmware has confirmed itself (28). When several fail, the reason shown is the first of: the held fault's reason, 27, 9, 28, 25, 24, 26, 23, 20, 21, 22, so that B6 and B8 see 23 and 26 with the robot lying down *(order added in S2)* | refused starts seen to work on the robot for 20 and 23 (findings) | H1, B8 |
| **SF-15 Parser** | PR-3 to PR-7: complete frames only, a damaged frame never blocks a later one, no input writes outside the buffers | the original parser could be made deaf, or overrun, by one damaged frame (protocol notes); 1.0.0 fixed it and was seen to (data pack s4-08, findings) | H5 (every truncation and corruption of every valid frame, random bytes), B9 |
| **SF-16 No unintended writes** | the EEPROM is written only by command `30` and only with the motors off; the flash only by the bootloader (an update and its boot-state records): the firmware holds no code that writes flash *(S2: was "by the bootloader's update", which contradicted BL-3 and BL-4)*; the option bytes never. A write never starts while the motors are on, and a start is refused while a write is under way | settings must not change by accident; key 9 of the original saved everything with one byte | H6, B10 |
| **SF-18 Button start** | the user button starts only while a valid frame came within the last 1.0 s (reason 26 otherwise); a click while running stops | no start without a link and an app to stop it | H2 |
| **SF-19 Updates** | update mode is entered only with the motors off and the robot lying still for 2 s; the bootloader contains no code that switches a motor on | an update must never move the robot | H7, B11 |
| **SF-20 Hardware fault** | an angle sensor that does not answer at power-on, or more than 10 % of its samples late in a second while the motors are off *(S7: refused samples and false edges count as late)*: Hardware fault, every start refused (27), flag 256. A failed crystal (HW-1) is a Hardware fault too, flag 512. An EEPROM that does not answer is not: built-in settings, a warning (ST-3) *(owner's decision Q5, 2026-12-14)* | a robot that cannot sense must not start | H4, B2 |

## What the firmware does not promise

- A stop switches the motors off; it does not brake. After a stop the flywheels coast for several seconds (01-hardware, flywheels).
- The dead-man is a backup. The app's stop and the power switch remain the primary stops.
- *(S10, Q27)* **A robot held calmly at its balance point is not stopped while its wheels are idle** (M15 says what idle is). Nothing tells it from a robot that stands calmly, and it is no more dangerous than one:
  let go, it stands on. Its wheels may start to run at any moment, and then go from rest to 70 in about half a second; SF-3 stops them within 2 s of that. So whoever holds it keeps clear of the wheels and switches it off.
- The firmware cannot see hands: SF-14 and SF-21 notice them only by the body not answering. A robot held upright with its drive wheel in the air
  does start, and turns its wheels for up to 2 s. **Never start it with a wheel off the floor.**
