# Bench day 5: log

Running log of bench day 5, 2026-12-20, evening: [BENCH-DAY-4](BENCH-DAY-4.md) again from step 1, with the CoS decisions at its head. Bench mode, the owner alone at the robot. Newest part last. Nothing under `firmware/`
is changed. The full record, with private paths and helpers, is in the owner's private folder.

## Part 0: the decisions, before anything else

CoS decisions given with the session's order (also in [BENCH-DAY-4](BENCH-DAY-4.md) and the [ledger](../../development/LEDGER.md), section 4l):

1. **`sensor_filter.py` is advisory only from today.** Firmware 1.0.0 fails the same check and balances fine, so the check is wrong, not the sensor. It is run and logged, it never blocks.
2. **No new gates today.** Safety = the firmware's own stops, "Bench day" on (lean 5°, wheel 40 after 2 s, wheel 60), Space and B. The microphone is not required.
3. **2.0.0 stays on the robot.** After a fall or a stop: look at the recording, say what happened in one line, try again, at most three tries per step. Firmware 1.0.0 goes back only if 2.0.0 cannot stand at all after three tries.

The day's order: write 2.0.0 (the owner's approval and yes), read back, confirm; the switch-on check (battery, timing, nothing moves); the balance point, three holds; standing 3 s, 10 s, 30 s three times; the data runs of
BENCH-DAY-4; then CD-19 (2.0.0's link-loss stop on the robot) and CD-20 (the lines of `.claude/CLAUDE.md`, the owner approves); `compare_firmware.py` on today's 30 s runs against bench day 3's runs of 1.0.0.

## Step 1: 2.0.0 written and confirmed

- The robot lying, switched off, USB in. Heard over USB: firmware 1.0.0, battery 3.6 V. Read out (read-only, two reads the same): exactly firmware 1.0.0, as on bench day 4.
- **The owner's flash approval, typed: "i approve"** (2.0.0 today; 1.0.0 back only if 2.0.0 cannot stand after three tries). The checksum `2f120c54...` read aloud and shown; **the owner's yes: "yes"**.
- **2.0.0 written and read back: every byte right**, 94 s.
- **Found: 2.0.0 came up in "hardware fault"** (mode 4, flag 256): the angle sensor did not answer at all, every tick late, angles and wheels 0, motors off. The app therefore did not see the robot lying and did not read its version.
  Most likely the sensor (or its bus) hung during the read-out's reset of 1.0.0 just before the write, while USB fed the board the whole time; nothing resets the sensor but a power-off. On bench day 4 the same sequence worked.
  **Fix: USB out for 5 s, then in** (switch off throughout; the second of 2.0.0's three trial starts). After it the sensor answered at once.
- The app connected: Open firmware 2.0.0 on trial; the confirming restart (0.6 s gap, a garbled line); connected again: **"Firmware confirmed"**, flag 1024 gone.
- Read out once more: **the same as the written file** (`same_image.py --started`). After that reset the sensor answered normally (mode 0, flags 2).
- **For the firmware (clean-room)**: a sensor that does not answer at power-on is held as a hardware fault until power-off, which is as specified (03-control). Whether 2.0.0 should free a hung sensor bus itself at power-on (the usual nine clock pulses) is a question for a clean-room session.

## Step 2: switched on

- Switched on, hands off for 20 s: **nothing moved** (every motor command 0), battery 25.0 V, longest control step 0.96 ms, the sensor late in 0 ticks, no watchdog reset.
- `sensor_filter.py`, **advisory only (CoS)**: NOT CONFIRMED, 0.52 / 0.49 / 0.50 (limit 0.55; noise about one count), as on bench day 4 and as 1.0.0. Logged, no gate.

## Step 3: the balance point

- Try 1: 3.1 / 0.5, 2.0 / 0.3, 1.3 / 0.9 (sideways / front to back): 1.8° apart, the app refused them. The third slid down to the left during its hold.
- Try 2: **2.7 / 0.7, 2.9 / 0.7, 2.8 / 0.1: they agree**, sideways inside 2.5 to 3.6, front to back 0.1 to 0.7 (the plan says 0.3 to 1.3; the third a little low). The day's balance point: about 2.8 / 0.5.
- Leaned towards FORWARD by hand: **front to back rose from 0.6° to 25°**, so it grows towards FORWARD.
- The owner asked for every instruction to be spoken as well; from here on the PC says each one aloud.

## Standing (each run: the checklist, one yes per point; "Bench day" on; the guide levels and counts; Enter on GO)

| Run | Length | Result | Wheels first 2 s / after | Lean max | Soft start | Longest step | Rocking front to back |
|---|---|---|---|---|---|---|---|
| 1 | 3 s | **stood**, time limit; motors off 16 ms after the stop | 27 / 26 | 0.80° | 0.55 s | 1.32 ms | 0.24° |
| 2, try 1 | 10 s | stopped at 2.7 s by "Bench day" (wheels -39 / 41, limit 40 from 2 s) | 35 / 52 at the stop | 1.13° | 0.55 s | 1.27 ms | 0.19° |
| 2, try 2 | 10 s | **stood**, time limit; motors off 15 ms after | 22 / 34 | 0.93° | 0.36 s | 1.30 ms | 0.24° |

- **The first stand of the open firmware 2.0.0 on the real robot**: run 1, 3 s.
- Run 2, try 1, in one line: it stood, but from 0.7 to 1.5 s it leaned 0.6 to 0.9° to one side after the release and the reaction wheels ran up against it (about 15 a second) to Bench day's 40 before the slow trim brought them down. No fault of the firmware's; tried again (CoS: three tries a step).
- Rocking is the standard deviation of front to back from 1.5 s to the end in these short runs.
| 3 | 30 s | **stood**, time limit; motors off 15 ms after | 24 / 42 (wheel B at 40 to 42 for about 0.05 s at 18.5 s, in a sway to 4.3° sideways; the app's 5 Hz lines did not show it, no stop) | 1.49° | 0.26 s | 1.32 ms | 0.32° |
| 4, try 1 | 30 s | stopped at 2.1 s by "Bench day" (wheels -14 / 46) | 47 / 54 at the stop | 1.33° | 0.55 s | 1.28 ms | — |
| 4, try 2 | 30 s | stopped at 2.1 s by "Bench day" (wheels -23 / 50) | — / 57 at the stop | — | — | — | — |

- **Three stands of 2.0.0 to their time limit: 3 s, 10 s, 30 s.** No fall while the motors ran; every run ended by the app (time limit or "Bench day"), the motors off within 16 ms of the stop. Longest step 1.32 ms of 2.0. Rocking front to back 0.19 to 0.32°.
- **The three "Bench day" stops (run 2 try 1, run 4 tries 1 and 2) look alike**: within 2 s after the release the robot leans out sideways by 0.5 to 1°; the reaction wheels take about 27 each to hold it (as in the good runs); and in run 4 the
  two wheels then part: their sum grows to about +29 within 0.6 s while the heading drifts 4° (from -10 to -14). The heading hold's share adds to one wheel's balance share, so **one wheel passes 40 while the sideways share alone stays near 27**.
  Not proven: whether the release turns the body (the hands) or the heading hold answers too hard. In the good runs the wheels stayed nearly opposite (sum within a few counts).
- A guide fault, fixed: in run 3 the PC's voice guide took the app's battery warning under load (23.9 V at 28 s) for a stop and said "Stopped. Let it fall" 2.5 s too early, while the robot still balanced. It now ends only on a real stop line.
- The USB recorder ended by itself after run 3 (the stream froze for 2 s, a dropout while the robot was handled); restarted at once, nothing of a run lost.

## Paused (the owner, after run 4 try 2: "lets continue in about an hour")

- **2.0.0 stays on the robot**, confirmed, switched off, lying, USB in. The app disconnected and disarmed; the recorder stopped. Today's flash approval is still open for the way back (1.0.0 only if 2.0.0 cannot stand at all after three tries); the write tool is locked.
- **Where it stands**: standing runs 1, 2, 3 done; **run 4 has one try left** (CoS: three a step), then run 5. Then the data runs (6 to 10), CD-19, CD-20, the comparison with `compare_firmware.py`.
- **For the owner (CoS) before run 4's last try**: the "Bench day" limit of 40 per wheel after 2 s ended three of six starts while the robot stood upright, within 1.5° of its balance point. The F1 review called 40 to 60 in the first seconds a normal start. Changing that limit is not the PC's to decide; trying again as it is, is.

## CoS decision after the pause (2026-12-20)

- **Cause of the three "Bench day" stops**: the lean at the start plus the heading drift (the heading hold's share stacked on one wheel's balance share), not the firmware.
- **The "Bench day" wheel stop goes to above 50 after 3 s** (was above 40 after 2 s). **A wheel at 60 stays an instant stop.** The firmware's own limits are unchanged.
- **2.0.0 stays on the robot.**
- Built in the app (`BenchDay.cs`, its tests, decision 48) before run 4's last try. Under the new limit none of today's three stops (41, 46, 50 at 2.1 to 2.7 s) would have ended its run.
- Resumed (owner's order): no writes to the chip; the write tool's date cleared (DAY = None, file LOCKED).

## Resumed: the new "Bench day" limit (above 50 after 3 s)

The owner's order counts the two remaining 30 s runs (run 4 and run 5) afresh with up to three tries each under the new limit. App rebuilt with it (18:10), connected, 2.0.0 confirmed itself, 24.56 V.

| Run | Length | Result | Wheels first 3 s / after | Lean max | Soft start | Longest step | Rocking front to back |
|---|---|---|---|---|---|---|---|
| 4, try 3 (new limit, try 1) | 30 s | stopped at 3.4 s by "Bench day" (wheels -47 / 55, limit 50 from 3 s); motors off 15 ms after | 52 / 64 at the stop | 1.68° | 0.55 s | 1.29 ms | 0.19° |
| 4, try 4 (new limit, try 2) | 30 s | **ended by the firmware's held-start stop at 1.81 s** (reason 11), then fell; the app's "Bench day" lean stop followed at 13.5°; motors off 16 ms after | 60 / — | 1.20° before the stop | 0.50 s | 1.29 ms | — |
| 4, try 5 (new limit, try 3) | 30 s | stopped at 3.6 s by "Bench day" (wheels -54 / 4); motors off 16 ms after | 58 / 64 at the stop | 1.61° | 0.50 s | 1.29 ms | 0.66° |

- Run 4, try 3, in one line: it leaned out to 3.6° sideways at 1 s, swung back to 1.3° at 2.25 s, and the reaction wheels ran up against it **opposite each other** (sum within 10, so not the heading this time) at about 17 a second, to 55 at 3.25 s. Battery 24.48 V at the start, 23.8 V under load at 3 s.
- Run 4, try 4, in one line: GO at 3.1 / 1.1 (front to back 0.6 above the day's 0.5); from 0.6 s wheel B ran up alone (A -29, B +59 at 1.8 s, sum up to 30) while the heading jumped about 6° at 1.2 to 1.4 s, and the firmware judged a held start and switched off; without motors it fell. Whether a hand was still on it or the body turned by itself is not clear from the data.
- First call of this try did not start: the app had lost the foreground (my window took it), so the guide could not press Enter. Brought to the front; the owner stood it up again.
- The owner heard **two voices at a stop**: the app's Bench day sentence and the guide's "Stopped. Let it fall." at the same time. The guide now stays silent on a Bench day stop (the app speaks).- Run 4, try 5, in one line: GO at 2.8 / 0.2, right on the day's point; then a sideways swing of 1.9 to 4.2° every 1.2 s or so, the heading swinging 12.5 → -10.8 → 1.6° within a second, and the sideways share of the wheels going from +99 to -54 (A-B). At the stop wheel A carried both shares (-54 with B at 4). Battery 24.36 V at the start, 23.7 V under load (the app says charge).
- **Run 4 failed all three tries under the new limit** (and both before the pause). Before the pause, runs 1 to 3 stood at 24.6 V; the three tries since started at 24.48, 24.40 and 24.36 V. Not proven that the battery is the cause; the motion grows faster than before (sideways swing, the heading wandering ±10°).

## CoS decisions after run 4 (2026-12-20, about 18:25)

- **"Bench day" OFF for the rest of today, all runs.** The app's own stops (a reaction wheel at 60, a lean over 8°), the firmware's own stops, Space and B stay.
- **The app's battery start limit lowered to 23.5 V** (was 24.0; `UnicycleProfile.Rules.MinBattery`, `arm_battery` in `protocol/test-vectors.json`, `ARM_BATTERY` in `uni_drive.py`); the app's 23.0 V run limit and the firmware's own low-battery stop are unchanged. Tests: 1019 C#, 619 Python pass.
- Then run 5 (30 s), all the data runs, CD-19, CD-20 and the comparison, without asking again unless a firmware stop or a fall happens.
- **Top item for the next clean-room tuning session: the slow wheel build-up** (the heading pull plus the lean after the release): in the failed tries one or both reaction wheels kept rising at 15 to 20 a second instead of levelling off as in runs 1 to 3.
- The owner, at the robot: "the wheels hardly ran very fast … we shut them down after like 5% capacity"; "its balancing, i dont know what the problem is". The battery is fine (the owner); charging it.

## Run 5 and on ("Bench day" off; the app's 60 and 8°, the firmware's stops, Space and B)

| Run | Length | Result | Wheels first 3 s / after | Lean max | Soft start | Longest step | Rocking front to back |
|---|---|---|---|---|---|---|---|
| 5, try 1 | 30 s | **stood 10.4 s**, then the app's own stop at a wheel above 60 (3 / -61); motors off 15 ms after; it fell after the stop | 30 / 65 at the stop | 1.64° | 0.16 s | 1.31 ms | 0.33° |

- Run 5, try 1, in one line: the sideways share stayed at 30 to 40 (A-B) the whole time; **the heading drifted 5 to 9° from where it started and the heading hold pulled it back in two kicks** (4.5 to 5 s: -21.3 → -16.7°, A+B to -34; 9 to 9.5 s: -24.6 → -15.2°, A+B to -53), each kick stacking on wheel B, the second to 61.
  A wheel pair cannot hold a heading against a steady turning push from the floor for long without speeding up: that momentum has nowhere to go. That is the slow build-up of the CoS note, seen clearly.

## Owner's approvals for longer runs, and data-collection mode (2026-12-20, about 18:35)

- The owner, at the robot: "you need to do longer runs, it is running really good.. collect data on longer runs". **Approved**: the app's always-on reaction-wheel stop **60 → 72** (standing; above 100 while turning unchanged) and **run lengths of 60 s and 120 s** besides 3, 10 and 30 s.
  The firmware's own stops are unchanged (2.0.0: a wheel at 60 for 1 s, 72 for 0.5 s, 85 at once). Built in `UnicycleProfile` (and `uni_drive.py`, `protocol/test-vectors.json`); 1019 C# and 619 Python tests pass.
- **CoS decision: data-collection mode for the rest of today.** Safety: the firmware's own stops, the app's wheel stop 72 and lean 8°, Space and B; "Bench day" off. No questions between runs but physical steps or a firmware fault (the arming checklist is still confirmed point by point before each run).
  Run list: 60 s stand, 120 s stand, gentle drive forward and back, 15° left, 90° each way, 180° each way (two 90° turns), 360° each way (four 90° turns), then 120 s stands until the battery is done. Then: the data pack, `compare_firmware.py`, a findings report for the tuning session, push.

## Data runs (data-collection mode; "Bench day" off; app stop 72, lean 8°)

| Run | What | Result | Wheels max | Lean max | Longest step | Rocking front to back | Heading |
|---|---|---|---|---|---|---|---|
| 6 | 60 s stand | **stood 60 s**, time limit; motors off 16 ms after | 45 (27 in the first 3 s) | 2.76° | 1.32 ms | 0.50° | -15 → -36° over 52 s, then back to -29 |

| 7 | 120 s stand | **stood 120 s**, time limit; motors off 16 ms after | 64 (-62 / 64 at 6 s, opposite: the sideways share after the start; 59 in the first 3 s) | 2.42° | 1.32 ms | 0.66° | -19 → -54° over 100 s, then held |

| 8 | 30 s: forward 0.8 s at 5 s, back 0.8 s at 12 s | **fell at 7.1 s**: the firmware's lean stop (reason 1, over 15°), the app's lean stop at 11.7° the same moment | 72 (-69 / 71, opposite) | fell | 1.28 ms | 0.71° | -12 → -35°, 17° of it in 0.6 s during the drive |
| 9 | 30 s: 15° left at 4 s | **fell at 3.3 s**, before the turn: the firmware's lean stop (reason 1) | 70 (69 / -70, opposite) | fell | 1.29 ms | 0.68° | jumped -24 → -34° in 0.2 s at 1.8 s |
| 9b | 30 s: 15° left at 4 s | **fell at 4.9 s**: the firmware's lean stop (reason 1); the app's 72 stop the same moment; the turn was not sent (its button not available by then) | 77 (-71 / 77, opposite) | fell | 1.30 ms | 0.44° | -19 → -33° |
| 10 | 120 s: 90° left at 4 s | **ended at 4.8 s** by the app's wheel stop (-71 / 74), then fell; the turn was not sent (the app turns only with both wheels below 40) | 74 | fell | — | — | — |
| 10b | 120 s: 90° left at 4 s | **ended at 1.75 s by the firmware's held-start stop** (reason 11: a wheel at 60 within the first 2 s), then fell | 59 at the stop | fell | — | — | -24 → -35° in 1.6 s |
| 11 | 120 s: 15° left from 20 s | **ended at 1.7 s by the firmware's held-start stop** (reason 11), then fell | — | fell | — | — | — |
- Run 6: the longest stand of 2.0.0 so far. The heading crept by about -0.4°/s; at 12 s and 44 s the hold pulled it back with a kick on the wheel sum (A+B -25 and -39). The sideways share stayed within ±45.
- Run 7: two minutes. The start's sideways share peaked at -62 / 64 at 6 s (it would have ended under the old 60), then came down to 15 to 25 for the rest. The heading drifted -35° over 100 s, slower towards the end, with the wheel sum small (within -26).
- Run 8, in one line: the sideways share was already climbing (-39 / 13 at 5.4 s) when the forward key came at 5.1 s; during the drive the heading swung 17° in 0.6 s and the wheels ran opposite to -69 / 71, where the control law stops asking for more (70), and it fell sideways. The drive wheel itself hardly moved (speed at most 7). Battery 24.17 V at the start, 23.3 V under load at 1.7 s.
- Run 9, in one line: the body sat at 2.0 to 2.5° sideways, 0.5 to 1° below the 3.00° the firmware balances about, and to hold that the wheels had to accelerate apart at about 25 a second, to 70 by 3.0 s, where the control law asks for no more; then it fell. Battery 24.0 V under load (the 21.3 V reading came with the switch-off). The turn was never sent; repeated once.
- Run 9b, in one line: a growing sideways sway, roll 1.9 → 5.4 → 2.1 → 3.8° about every 2.4 s, the wheels swinging from +40 to -63 and back to 70 with it; at 70 the control law asks for no more and it fell. Runs 6 and 7 had the same sway small. Three side falls in a row (runs 8, 9, 9b).
- **The motors have headroom; the ceiling is the firmware's.** The owner asked for a motor test at higher speed (robot on its back, wheels free, authorised). 2.0.0 has no such command (its motors run only in a balancing run, and a start lying down is refused), and a bench program would need a write to the chip: not done.
  From today's recordings instead: in the runs that reached wheel speed 64 to 76, the motor command peaked at about 1840 of 3500 (about half), and at wheel speed 65 and above at most about 1500. The falls at 70 are 2.0.0's own speed ceiling (its control law stops asking for speed at 70, S7) meeting a sideways sway, not the motors running out.- Run 10, in one line: the same early sideways sway into the wheels' ceiling as runs 8 to 9b.
- **What tells the falls from the stands**: the sway in the first 4 s. Roll's standard deviation from 0.6 to 4 s after GO: 0.21, 0.14 and 0.62° in the runs that stood 10, 60 and 120 s; 1.14, 2.54, 0.97 and 0.69° in the four that fell by 7 s. The mean roll was about the same (2.5 to 3.2°).
- The guide now keeps trying a planned turn for 25 s, so the turn goes when the wheels have calmed below 40.- Run 10b, in one line: GO right on the point (0.0 / -0.1); roll swung 2.4 to 3.9° in the first second, wheel B ran ahead of A (sum to +26) while the heading drifted 10°, and B reached 59 at 1.75 s, which 2.0.0 takes for hands still on it (SF-14).
- **The owner, at the robot**: "physically in the real world, i see nothing wrong, its almost as if it is too sensitive. it should be, but we should also be able to work through hard times." Agreed by the data: the robot quits at a start disturbance it could ride out, by three firmware choices together: the speed ceiling of 70, the held-start rule at 60 in the first 2 s, and a heading hold that adds to one wheel. For the tuning session.
- **Battery against outcome, every run of the day** (start voltage at rest; from the firmware's own start event):

| Start voltage | Runs | Outcome |
|---|---|---|
| 24.33 to 24.66 V | 12 | every one stood until a limit ended it: the time (3, 10, 30, 60, 120 s), "Bench day" (40 or 50) or the app's 60; one held start (24.40 V) |
| 24.07 to 24.17 V | 6 | every one failed within 7 s: three falls (firmware's lean stop), one app 72 stop as it fell, two held-start stops |

  The difference is only about 1 % of voltage, and it comes with an hour of runs (warmer motors), so it is a correlation, not a cause yet. Decision: charge now (and let the motors cool), then the long runs again. The sag under load was 0.3 to 0.8 V in both groups (one 23.0 V dip at a fall).

## End of the day (the owner: "Stop testing for today")

- While the battery charged: the data pack (`incoming/2026-12-20-d` to `-i`, sanitised by the app's own export; duplicates named in each README), `compare_firmware.py` (in [BD5-FINDINGS](BD5-FINDINGS.md)), the findings report.
- **Owner's decisions**: (1) **minimal testing**: new tests at the robot only for things never tested before; everything else from recorded data and simulation. (2) **The reaction-wheel speed limits will be set from the motors' measured capability**; the test space is secure.
- Not done: CD-19 (link loss on the robot), CD-20 (`.claude/CLAUDE.md`, the owner), any turn of 2.0.0.
- 2.0.0 stays on the robot; robot off; the app closed; the write tool locked (DAY = None, file LOCKED).

