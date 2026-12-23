# Unicycle findings

## 2026-12-12: discovery

- A scan (inquiry and advertisements only, no pairing, no connection) found `JDY-31-SPP`, both
  as a classic device with the generic "uncategorised" class and as BLE with service FFE0. It
  was not paired. Windows usually hides such devices unless *Bluetooth devices discovery* is
  set to *Advanced*. Identification as the unicycle: **likely** (the only serial module seen,
  robot powered on; the module's default baud matches the source), not confirmed.

## 2026-12-12: first live listen (BLE, receive only, lying on its side, not started)

About 20 s, 105 status lines. No pairing, nothing written.

- **This is the unicycle** (confidence high): the line has the source's tags and gain values.
- **The firmware is not the vendor source** (confidence high): volts have two decimals, and
  G-K are 700, 3, 33, 5, 25 where the source sends 700, 33, 25, 30, 0. Everything below was
  derived from the source, so treat it as **likely, not established, for this robot**.
- A 1.6-1.7°, B -98.9 to -99.0°, battery 24.60 V (4.10 V per cell), all wheel speeds 0.
- B reads about 90° with the robot on its side, so on this build B may be the sideways lean
  (the source calls that axis roll, tag A), or the robot lies front or back. **Open.**
- USB: the CH340 did not appear in Windows at all (no unknown device either), so most likely
  a charge-only cable or a loose plug. The USB stream is still unchecked.

## 2026-12-12: the robot's screen (owner's photo, not started, after the listen)

| Row | Read |
|---|---|
| 1-3 | all PWM and encoder values 0 |
| 4 (angles) | roll +0.7, pitch -93.1, yaw +4.1 |
| 5 (zeros) | **roll zero +3.0, pitch zero +1.0**, yaw target +4.1 |
| 6 | 24.53 V, last key 0, gyro 0, start flag 0 |

- **This build's zeros are 3.0° and 1.0°**, not the source's 1.7° and 0.5° (confidence high:
  the screen layout matches `oled_show`; the top pixel row of the digits does not show, so
  they were read with that in mind). Nothing had spun since power-on as far as is known, so
  these look like the build's fixed values.
- Cause 1 below stands, with 3.0 and 1.0 as the numbers to test. Whether they suit this robot
  is unknown: that needs the angles at the real balance point.
- After any run or fall, a different roll zero on row 5 would show cause 3.

## 2026-12-12: which angle is the sideways lean (from the source, one look needed)

The source computes A (roll) with an arcsine, so it stays within ±90°, and B (pitch) with an
arctangent over the full ±180°. B read -99°, which only the second can do, so the robot's tags match the
source here (confidence medium). A stayed at 1.7°, so the robot was turned about B's axis only.
In the source B controls the drive wheel (front to back) and A the reaction wheels (sideways).

That gives a test without power or motion: look at how the robot lies. **Result (same day): the owner
says it lies on its front, with B near -93°, so the first row applies.**
*(Corrected by the owner on 2026-12-22: the control board is at the robot's back, and this is lying on its **back**. That fits the sign, B grows when it leans
forward. The row and its meaning stay as they are.)*

| Drive wheel's axle | It lies on its | Then B is | Meaning |
|---|---|---|---|
| along the floor | front or back | front to back | matches the source; A is the sideways lean |
| pointing up | side | the sideways lean | the robot differs from the source: redo the runaway analysis before any start |

## 2026-12-12: first frames sent

Key 2, released joystick and key 3 were each accepted by the module over BLE. Key 3 should have put a 3 on
the screen; a photo 44 s later shows 0. So it is unproven that the firmware receives BLE writes. Angle A
wobbled by about 1° for 5 s after the joystick frame, wheels at 0, nothing seen to move: unexplained. Details and possible
causes: the U3 entry below.

## 2026-12-12: classic Bluetooth (U3)

- The paired module's outgoing COM port gives the same status line (39 lines in 8 s). Same address as
  the BLE side, so both are one module.
- Key 3 sent over it as one block at 04:22:11 UTC: accepted; the owner's photo of 04:28:26 UTC still
  shows 0 after the V. So **the link was not the (only) reason for the failure in U2** (confidence high).
- Key 3 sent again at 04:37:09 and 04:47:55 UTC, byte by byte like BLUEV6: accepted.
- **Why the 3 never came**: on this robot key 3 switches the heading mode and clears the number in the same
  5 ms tick. The test could not pass, so U2 and U3 say nothing about whether the commands arrive.
  The resets during the program copy put the mode back to its default.
- The vendor's compiled `XLZN.hex` is the published source (it prints volts with one decimal), not the
  robot's build, so it does not show the robot's real parser.
- Battery: 24.6 V at the first listen, 23.6 V about an hour later, with nothing running. Do not leave it
  switched on.

## 2026-12-12: the firmware reads our commands (U3)

Switch off, board on USB power (3.56 V), robot lying down, owner's approval for key 8.

- **Classic SPP, 04:59:10 UTC**: key 8 four times. Gains 700 3 33 5 25 -> 40 8 3 1550 3 -> 50 390 100 25 30 ->
  300 100 0 0 0 -> 700 3 33 5 25: exactly the four pages in its program. **Confidence high.**
- **BLE, 04:59:33 UTC**: key 8 once, same answer within 0.2 s. The watchdog then stopped the check, because
  the robot was being moved by hand (pitch already going from -58 to -85 before the frame), motors at 0.
- So the frames sent in U2 very likely arrived as well.
- The live pages equal the program's defaults, so the EEPROM holds nothing different. Zeros 3.00 and 1.00.

## 2026-12-12: the robot's own program (U3)

- USB with a data cable: CH340 on COM4, the 53-byte stream as in the source, 199 per second, no bad
  checksum, motors 0. **USB format confirmed.**
- With the power switch off the board runs from USB; the status line then reads 3.6 V.
- Read with `stm32bc dump --sequence auto`, switch off: chip 0x414, 256 KB, no read protection, both reads
  the same, read commands only. The robot ran normally afterwards. The DTR/RTS circuit works
  (`dtr-reset_rts-idle-boot`), but only answered when `auto` tried the first sequence before it.
- What it does: [protocol](protocol.md#what-the-robots-own-program-does-u3). It keeps causes 1 to 4 below:
  same start without checks, same zero rewrite, zeros 3.0 and 1.0 as defaults.
- New for cause 1: the zeros are settings in an EEPROM, not only constants. No Bluetooth command changes
  them, so fixing a wrong zero still needs a write that this project does not do.

## 2026-12-13: first-start plan, step 1 (pass)

Power switch off, board on USB power (3.57 V), lying on its side, not moved.

- USB, COM4: 199.5 frames per second, no bad checksum, roll 1.8, pitch -92.0, motors and wheels 0. The tilt by hand
  was not done.
- Classic SPP, COM6: 4.8 lines per second. `uni check` at 13:44:50 UTC: all four pages answered, back on page 1, nothing
  moved. Zeros on page 4 still 3.00 and 1.00. **Confidence high.**
- Lying down it is 93 degrees from the pitch zero, far past the 15 degree cut-off, so start, balancing and the joystick
  cannot be tested on its side.

## 2026-12-13: first-start plan, step 2 (pass, after a fix in the app)

On battery (25.07 V), USB unplugged, lying on its side. The agent operated the app; nothing turned in the telemetry.

- The app could not connect at first: asking the JDY-31 module for one service by UUID, uncached, fails with 0x80070016
  (every try, also outside the app). Listing all services works (3 of 3), so the app now does that. **Confidence high.**
- Connected at 5 Hz, MTU 136. Opening FFE1 twice, for reading and for writing, works.
- STOP at 13:50:41 UTC: `stop`, 0.25 s later `neutral`, both acknowledged, "not balancing any more". This shows that the
  path works, **not** that it stops a running robot: that is step 4.
- Disconnect and connect again: fine. Without supervised verification Start and the direction pad are greyed out.
- The zeros were read over Bluetooth in step 1 (page 4: 3.00 and 1.00); row 5 of the screen was not compared after switching on.

## 2026-12-13: first-start plan, step 3 (no start: the holds do not agree)

Motors off, held upright by hand, wheels 0. The agent pressed Record. Stored zeros 3.0 (sideways) and 1.0 (front to back).

| Holds | Roll, pitch | Note |
|---|---|---|
| first round, one recorded | 4.6, -0.1 | cleared before the full round, not counted there |
| four holds, averaged from the trace, not recorded in the app | 2.5, 0.5 / 2.2, -0.4 / 3.4, 0.9 / 2.9, 0.5 | 5 to 30 s each |
| full round, recorded | 2.3, -0.2 / 3.6, -0.6 / 1.8, 0.2 | **No start: they differ by 1.8** (limit 1.0) |

- The average of the full round is 2.6, -0.2: 1.2 from the zeros, "your decision" if they had agreed.
- Both angles follow the hand. They keep creeping for a few seconds after a movement, and the hand wobbles by about 1 degree,
  so one second per hold is too short to tell 1 degree from 2. A large zero error (3 to 5 degrees) looks unlikely; confidence medium.

### Step 3 again, with 10 seconds per hold (pass)

Recorded 3.0, 0.1 / 3.1, -0.2 / 3.3, 0.4: they agree within 0.6. **"Good": 0.9 from the stored zeros.** Sideways the zero is right
(0.1 off), so cause 1 below is unlikely on this robot. Front to back it is about 0.9 off; it may creep. Battery 24.5 V. Confidence
medium-high.

## 2026-12-13: first run seen in telemetry; stop from the PC works

The owner stood it up and started it **with the button on the robot**, not from the app, so the app's run limit did not apply. The
agent watched the app's readings and had a script press the app's STOP when a reaction wheel passed 60. Battery 24.4 V.

- **It balanced by itself for at least 35 s**: roll 2.4 to 2.9, pitch 0.2 to 1.0, drive wheel -2 to 3. All three motors work.
  Confidence high.
- **STOP from the PC stops the running robot.** At 14:15:29.96 UTC, reaction wheels -61 and 3: `stop`, then `neutral`, both acknowledged;
  about 0.8 s later it was falling and the reaction wheels were running down. This was the STOP button; Space and the time limit take the
  same path but were not tried. One run.
- **A slow wind-up, not a sudden runaway.** In 35 s reaction wheel A went from -23 to -61 and B from 14 to 3. The part the two have in
  common grew most (A + B from -9 to -58) while the lean stayed at 2.7. That fits cause 4 below (yaw integral); not proven.
- Start from the app (key 1) and the joystick are still untested.

### Runs 2 and 3, also started with its own button

| Run | Length | Reaction wheels at the stop | Note |
|---|---|---|---|
| 2 | about 45 s | -79, -29 | A + B from +15 to -98 with the lean steady at 2.7 to 3.0: the same slow wind-up, in the same direction |
| 3 | about 4 s | -20, 68 | started further from balance (pitch off by about 2); B went to 60 within 3 s, the drive wheel held -11 for 1.5 s |

- **STOP from the PC worked in all three runs** (14:16:52 and 14:21:21 UTC): motors off within about half a second.
- After runs 2 and 3 the robot stayed upright for some seconds with the motors off, so it was probably held by hand.
- So causes 2 (started away from balance: fast) and 4 (yaw wind-up: slow) both fit what was seen. Confidence medium.

### Run 4: started before the app was armed

Started 11 s after the link came up, so the app only watched. A reaction wheel passed 100 in the first seconds; after that it balanced for
about 45 s at roll 1.5, pitch 3.7 with the reaction wheels near 50 and 46. STOP from the PC at 14:30:16 UTC, falling 0.6 s later. The different
resting angles may mean that the firmware had rewritten its zero (cause 3); row 5 of the screen was not read.

### Run 5: the first run under the app's control, and the first direction sent

Switched off and on, lying still, armed with the 10 s limit, started with the button on the robot.

- The app took the run over at the first reading (reaction wheels -17 and 21) and sent "released" every 0.24 s.
- **Forward held for about half a second: two `forward` frames** at 14:31:58 UTC, both acknowledged. Pitch went from -0.1 to 3.6, the drive
  wheel read 5 and 3. Too short to say that it travelled.
- **Letting go ended the run**: `stop`, then `neutral`, falling within 0.6 s. Run length 5.0 s.
- Reaction wheels -60 and 32 at the end, close to the limit of 60. Battery 23.9 to 24.0 V under load.
- Still untested: start from the app (key 1), back, both spins, the time limit, lost focus, link drop.

### What the runs say about the balance

Averages over the steady parts, stored sideways zero 3.0. "Opposed" is (A - B) / 2, "common" is (A + B) / 2.

| Part | Lean while balancing | Opposed | Common | Drive wheel, standard deviation |
|---|---|---|---|---|
| run 1, first and second half | 2.66, 2.64 | -30, -31 | -12, -22 | 1.2, 1.0 |
| run 2, three parts | 2.81, 2.78, 2.83 | -24, -16, -11 | -11, -21, -42 | 1.4, 1.7, 1.8 |
| run 5 | 2.27 | -41 | -8 | 4.1 |

- **The reaction wheels never rest because the robot balances 0.2 to 0.7 degrees away from its stored zero.** The further off, the faster they
  turn against each other, about as predicted below (roughly 100 per degree). Confidence medium-high: three runs, one direction.
- The lean it settles at differs between power-ups (2.3 to 2.8), so a fixed weight cannot be relied on.
- **The robot can trim itself, and our stop limit prevents it.** Source: once "released" has stood for 5 s, a reaction wheel above 100 for 21
  control steps (0.1 s) makes the firmware average the sideways lean over 0.25 s and use that as its zero until it is switched off. The
  app stops a run at 60. Run 4 passed 100 unarmed: opposed speed afterwards 2 and 5 (50/46 and 54/44) at a lean of 1.5 to 1.6, against 11
  to 41 in the other runs. Confidence medium: one run, two readings, and the zero itself was not read. It does not help the common part
  (48 and 49 in run 4), and it takes over a wrong lean if the robot is held at that moment.
- The common part grows in every run: the yaw control holds against something (gyro offset, friction on the mat). Confidence medium.
- Front to back it rocks: run 5 about once a second, 1 degree. The vendor's manual blames the brushed motor's dead zone and calls standing
  still hard to achieve. Run 5 rocked more than runs 1 and 2, cause unknown. Not the repeated "released": the source
  starts up in that state, so a repeat changes nothing.
- **A direction is all or nothing.** The position term fills up within 0.2 s of holding a direction (12 per step, limit 500) and then asks
  for about 3.2 degrees of lean; run 5 showed 2.6 to 3.6. There is no approved frame for a slower speed.
- **Rough sound: cause unknown.** Sensor noise at rest adds at most 7 of 3599 to the motor command, so that is not it. Five readings a second
  cannot show vibration. A loose or unbalanced reaction wheel or a bearing is possible; to be checked by hand with the switch off.

### Attempt 6: started before arming again, and a wrong refusal

- Started with its button 30 s after connecting, not armed: reaction wheels to -69 and 76, switched off by the owner.
- Switched off for about 10 s. The app still refused to arm: "no fast run before" counted from the moment Windows reported the lost link
  (4 s), not from the last line (10 s), while the health panel had cleared it. Fixed: both now also accept a first battery reading of 0.00 V,
  which the source gives only until its first average, about 6 s after switching on. Seen at every switch-on in the app log.

### Why it can drive off right after a start (U7, source, recordings and a calculation; no recording of it happening)

| # | Cause | Evidence | Confidence |
|---|---|---|---|
| 1 | **The front-to-back angle is wrong at the start**, more than about 3 degrees off | Source: the position term can hold at most 3.2 degrees of error (limit 500 counts); beyond that the wheel keeps rolling. Calculated: it rolls on at a steady speed. Recorded: after it was moved, the angle crept from -1.9 to -0.5 in 4 s and was still creeping (perhaps partly the hand); run 4, started 11 s after the link came up, balanced at 3.7, 2.7 from the zero | medium |
| 2 | **Still held after the start** | Source: the position term fills in a fraction of a second when the wheel turns and the body cannot. Calculated: half a second is enough for a run-off of about a metre. Run 3: drive wheel at -11 for 1.5 s, then leaning 2 degrees forward and rolling forward at the stop | medium |
| 3 | **The front-to-back zero is about 0.9 too high** (1.0 stored, 0.1 measured by hand) | Alone it only costs a short creep forward (about 140 counts) and then stands. It uses up part of the 3.2 degrees on the forward side, so 1 and 2 show up as "forward" more easily | offset medium-high, role medium |
| 4 | **Old joystick value** | Source: it begins as "released" (510); a start does not reset it, so a direction whose release got lost would live on until power-off. In the recordings a direction was sent in one run only, followed by "released", acknowledged | low |

- The calculation uses the source's gains and assumed sizes (wheel, encoder, motor), so its distances are rough.
- How to tell them apart in a run file: 1 = drive wheel at a steady speed until the end; 2 = a burst, then it stands; 3 = a few centimetres, then it stands.
- The status line carries both angles and all three encoders, **not the motor PWM** (that is on USB only). The zeros are on page 4, which
  the app does not ask for: `uni check` shows them, with the app disconnected.

### Start tests (U7): it stays in place, but it rocks

Reaction wheels turned by hand, switched off: smooth (owner). All three runs were started with the robot's own button; Start from the app is untested.

| Run | Length | Drive wheel | Front to back (zero 1.0) | End |
|---|---|---|---|---|
| not armed, app only listening | about a minute, no data | 0 at the stop | 0.4 | STOP button |
| armed, 3 s | 3.0 s | 8, 2, 0, -3, then 0 | 0.7 | **time limit: works on the robot** |
| armed, 30 s | 26 s | swings between -9 and 8 all the time | 0.8, swings by 1 | reaction wheel -83, limit 60 |

- **None of them drove off.** "Released" went out every 0.24 s in the armed runs. Not proof of a cure: it happened only sometimes before.
- **Rocking, about once a second (0.93 Hz).** Drive wheel standard deviation 4.5, as in U5 run 5 (4.3, 0.93 Hz); the calm runs had 0.9 to 1.8 and the
  wheel stood still more than half the time. Same gains, so the robot has a calm and a rocking state. Confidence high.
- Not the repeated "released", as far as can be seen: the source only writes the same value again, and the calm 3 s run got it as well. But both rocking
  runs were armed, and no long calm run was. Confidence medium.
- Likely cause: dead zone or play in the drive (motor, gear, wheel), perhaps the soft mat. Checked by hand, switched off: almost no
  play and the wheel is tight (owner), so a dead zone or the mat. A fitted model with a dead zone rocks at the same rate and
  size. In it, half the drive-speed I gain makes the swing about 40 % smaller but does not stop it. Confidence medium; the sizes are assumed.
- **At 22.3 s something else happened**: reaction wheel B went from 36 to -31 in 1.2 s while A hardly changed, so it was also turned about its
  upright axis; after that both reaction wheels changed direction again and again until one passed 60. Cause unknown: the wheel slipping, a touch, or
  rough running of the reaction wheel motors near standstill.

### A push stops the rocking (U7, 11:25, 30 s, armed, on a glass table)

First armed run that reached its 30 s limit. The owner pushed it by hand at about 13 s (front to back down to -2.8, reaction wheel A to -59).

| | Drive wheel, standard deviation | Front to back | Reaction wheels together |
|---|---|---|---|
| 0 to 12 s | 3.0 to 4.4 | swings by 1.2 to 2.0, mean about 0.9 | 2 to -7 |
| push, 12 to 16 s | 1.9 to 2.7 | -2.8 to 1.5 | -14 to -31 |
| 16 to 30 s | **0.3 to 1.7** | swings by 0.2 to 0.7, mean 0.5 | -31 to -45 |

- **It has two states, rocking and calm, in the same run**, with the same gains, the same surface and the same "released" every 0.24 s. So the app's
  frames and the soft mat are not what keeps it rocking. Confidence high. (It rocked on the glass as well.)
- That fits a controller with a dead zone in the motor: once it swings it keeps swinging, and once it rests inside the dead zone it stays there.
  Confidence medium-high.
- **The stored front-to-back zero is too high**: calm, it stands at 0.5, not 1.0.
- After the push both reaction wheels turned the same way at up to 45, peak 59, close to the limit of 60.
- A hand is not a cure. A short tap on a direction also pushes it; whether that calms it or sets it rocking is untested.

### First arrow keys (U7, 11:30, armed, 30 s limit, on carpet)

Forward six times, back six times, spin right once; it kept balancing after every release of forward and back.

| | Front to back | Drive wheel |
|---|---|---|
| forward, after 0.5 s | leans forward, up to 4.6 | **6.2 on average**, still in 1 of 19 readings |
| back, after 0.7 s | **stops at -2.3** | **still in 17 of 21 readings** |

- **Forward works, back starts and then stalls.** Directions confirmed in the telemetry: forward is a positive drive reading. Confidence high.
- **Not the battery**: 24.0 to 24.6 V during the run; the firmware cuts off at 22.2 V.
- **Why it stalls**: the position term ends at 500, worth 3.2 degrees of lean (1550 per degree against 10 per count). Zero 1.0 minus 3.2 is
  -2.2, and it stood at -2.3. There the two terms cancel and the motor gets almost nothing; it only rolls if its own weight beats the
  friction. Forward it does, backward on carpet it does not. Confidence medium-high for the limit, low for where the friction comes from.
  Holding the key longer cannot help.
- **Spin right**: pressed while reaction wheel B was already at 49. It sped up by about 120 a second; the key was released at once, the limit
  went back from 100 to 60, and 82 ended the run. Both reaction wheels went on to 51 and 115 after the stop, so it needs switching off and on. A spin has
  to start with slow reaction wheels; not tested properly yet.
- Before the first key the robot was fairly calm (drive wheel standard deviation 1.7, front to back 0.9).

### Forward and back on a hard floor (U7, 11:34, armed, 30 s, ended by the time limit)

| | Drive wheel | Front to back |
|---|---|---|
| first 10 s, no key | 0 or 1, still in 45 of 50 readings | 0.56, within 0.7 |
| forward, held 1 to 2 s | 12 to 13 | 0.7 to 1.0, up to 4.4 |
| back, held 1 to 2 s | -9 to -11 | -0.3 to -0.7 |
| after letting go | swings | 3 to 4 degrees the other way, then settles |

- **Both directions travel on a hard floor**, at about the source's target of 12. Back stalled only on carpet. Confidence high.
- The longest calm stretch so far, armed and with "released" every 0.24 s.
- The owner still felt jitter, less of it while driving forward. The telemetry is too slow and too coarse to show it.

### The jitter, recorded at 200 Hz over USB (U8, 11:47, 30 s, hard floor, listen only)

**A front-to-back vibration at 14.3 Hz that the balance loop keeps going by itself.** 31101 frames at the first look, none damaged.

| Time in the run | Gyro front to back, 10-100 Hz | Drive motor PWM (sd) |
|---|---|---|
| 0 to 19 s, standing | 1 to 3 deg/s | 330 to 610 |
| 20.6 to 26.4 s, from 1.3 s after the first tap on forward | **peaks of 50 to 65 deg/s at 14 Hz** | **1750 to 2170** |
| after 26.6 s | 2 deg/s | 300 |

- **The gyro damping term drives it** (pitch D, 50). At 14.3 Hz it makes up 1.4 times the motor's signal; the angle term 0.3, the drive
  speed term works against it (-0.45). Confidence high: the source's formula with gains 1550/3/50/390/100 and zero 1.0 reproduces the
  real motor value with a median miss of 1.
- **Dead zone of the drive motor: about 500.** Below it the wheel turns in 11 to 21 % of the readings, above it in 73 to 100 %. It probably hides the
  vibration while the robot stands still; a key press pushes it out of that zone. Confidence medium.
- **Not the reaction wheels**: sideways shake stays below 1 deg/s, and the frequency stays at 14 while reaction wheel A slows from 29 to 7. Confidence high.
- **Not the battery** (24.3 to 24.8 V). Gear play can add to it; the owner found almost none.
- One run. The cable was attached; the owner felt jitter without it too.
- Settings pages read with key 8 afterwards, robot lying: as in `protocol.md`, all four. The session ended early because the USB cable,
  its only power, was unplugged.

Plan: [tuning-plan.md](tuning-plan.md).

### Damping 40 instead of 50: the 14 Hz shake did not come back (U9, 12:23, one run, hard floor, USB recording, listen only)

Same measures for both runs; "after the tap" is everything after the first tap on forward.

| | 50 (U8) | 40 (U9) |
|---|---|---|
| Gyro front to back, 10-20 Hz, standing, rms | 2.0 deg/s | 1.7 |
| after the tap, median / highest 0.64 s window, rms | 23 / 45 deg/s at 14 Hz | **1.7 / 5.0**, no 14 Hz line |
| Windows above 10 deg/s after the tap | 19 of 33 | **0 of 33** |
| Pitch while standing (4 to 12 s), sd | 0.18 deg | 0.22 |
| Pitch swing after a tap, highest to lowest | 4.4 to 5.7 deg (3 taps) | 3.9 to 6.3 (4 taps) |
| Rest offset after a tap, from the zero of 1.0 | about 2.5 deg | about 3 deg for 2 s |

- 40 was really in use: the firmware's formula matches the motor value with a median miss of 1 at D = 40, and 101 at D = 50. High.
- The shake is gone **in this run**. Medium: one run each, but the shake came at the first tap before and stayed away through four taps now.
- Standing and swing: no clear change; too few taps to see a small one.
- The run ended after 26 s by the app's reaction wheel limit: B read 62 (limit 60) during the last tap. B had been near 50 since the start, against 25 to 30
  in the U8 run. The damping term does not feed the reaction wheels (source), so probably the start, not the change. Medium-low.
- Owner: a bit better, no shaking after releasing the arrow, sway about the same.
- RAM only, proven: after USB out and in with the switch off, page 3 read 50 again.

### Second run at 40: it shot off and fell in 0.35 s, because it was tipping when the motors came on (U9, 12:34)

| At the moment the motors came on | U8 (50) | U9, first (40) | U9, second (40) |
|---|---|---|---|
| Front to back, off the zero of 1.0 | 0.4 deg | 0.5 deg | **2.8 deg forward** |
| and tipping at | 3 deg/s | 4 deg/s | **13 deg/s** |
| Sideways, off the zero of 3.0 | 0.3 deg | 0.7 deg | 1.7 deg, moving at 20 deg/s |
| Drive motor in the first 0.1 s | up to 640 | up to 1220 | **6000, the firmware's limit** |

- It drove forward at full power to catch the lean, overshot to 8.5 deg back, then to 18 deg forward. The firmware cut the motors at 0.35 s (15 deg);
  the app's stop came at the same time. Confidence high: recorded at 200 Hz, and the firmware's formula matches the motor value.
- It was already 1.5 deg off before the button was pressed; the press pushed it further in the last 0.2 s. The robot's own button checks nothing.
  The voice guide accepted up to 6 deg; it now asks for 1 deg, as the app's own Start does.
- **Whether 40 made the catch worse is open.** Full power was reached anyway, but less damping brakes a swing later. Low.
- The run says nothing about the shake or reaction wheel B, so **40 is not confirmed yet**.

### Runaway causes, ranked again (U10, from the recordings and the robot's own program, robot not used)

The robot's program was decompiled again (offline). Its formulas for both reaction wheels, with gains 700/3/33, 8/3, 5/20/40 and zero 3.0, reproduce the real
motor values of both long runs with a median miss of **1**. So every part of the reaction wheel command can be read off a recording. Confidence high.

| Run, standing | Against each other | Together | Faster wheel |
|---|---|---|---|
| U8, 4 to 14 s | -38 (lean 2.46, so 0.54 off the zero) | -5 to -12 | 48 |
| U9 first, 4 to 14 s | -28 (lean 2.67, 0.33 off) | 18 to 22 | 50 |
| U9 first, 20 to 26 s, after taps | -3 to -7 | **45 to 50** | 50 to 62 |

- **Together = heading hold winding up.** The turn-rate I term adds up every degree the body is turned and is limited to 400. The taps turned the robot from 48 to 59
  degrees; the term went to 392 to 397, and both wheels to 50. A wheel at a steady speed gives no turning force, so this does not bring the robot back; it
  only uses up speed. Nothing drains it. High for the mechanism; that the taps turned it: high, why they do: open.
- The status line says 25 for this gain, the loop uses **20**: the firmware walks it down to 20 by itself. A value of 20 or below stays, until a spin
  (which walks it up to 90 and back to 20).
- **Against each other = the sideways zero.** The lean it really balances at is 2.5 to 2.7, the stored zero 3.0. In balance: speed x (2 x speed P - motor's own
  braking) = 404 x error + friction. The braking is 5 to 8 per unit of speed, friction about 80 (rough fit, medium-low), against 16 from the speed P of 8.
  More speed P should give slower wheels: about -18 % at 9. A rough model of the body (r2 only 0.17, low confidence) warns that more of it brings a slow sway
  near 0.9 Hz, worst case already at 10. So one step, after the heading term.
- The sideways I term is full (-90) all the time and adds about 6 to the speed. Steps of 20 % are not possible on a value of 3.
- **The zeros cannot be set by command**: the handler for parameter frames covers pages 1 to 3, page 4 is display only.
- 100 is a hard border: above it, 5 s after the last key, the firmware takes the present lean as its new zero.

### U10, two short runs by the owner, hard floor, started with the robot's own button

| Run | Ended | Standing | Reaction wheels | Damping in use |
|---|---|---|---|---|
| 13:06 | 3.9 s, window lost focus | calm | peak 12 after the start, A at 0 most of the time | unknown: 40 was set, but the board restarted at some point and USB was not recorded |
| 13:10 | 5.8 s, window lost focus | calm | 27 against each other, 0 together | **40** (formula misses by 1; at 50 by 46), USB recorded |

- **The stop on lost focus works on the robot**: twice, motors off about half a second later. High.
- 13:10: no 14 Hz shake while standing (1.6 to 2.7 deg/s, 10 to 100 Hz). No tap, so it **does not confirm 40**.
- What is left to hear, probably: the drive motor swings about +-400 around 0, changing direction 4 to 13 times a second, right at its dead zone (at 250 to 500 the wheel
  turns in 54 % of the readings). Medium-low: nobody recorded the sound.
- **The balance point is not a fixed error.** It stood at 3.25, above the zero of 3.0, and the reaction wheels turned the other way round; U8 and U9 stood at 2.46 and
  2.67. So a fixed weight would help one run and hurt the next. Even a small error ends near 27, because motor friction and the full I term add to it.
- The board loses RAM tuning when it restarts, and that shows nowhere: read the gain back right before a run, with the recorder already on.
- The owner: "sounds better, but not perfect" (13:06 run).

### Damping 40 confirmed (U10, 13:13, 18.6 s, hard floor, USB recorded, own button)

10 to 20 Hz shake, 0.64 s windows above 10 deg/s after the first tap: **0 of 20** at 40 in this run and 0 of 31 in the U9 run, against 19 of 33 at 50.
Median after the tap 2.5, worst 5.9, against 23 and 45. Seven taps at 40 without the shake, two runs. 40 in use is proven by the formula (misses by 1). **High.**

- Pitch swing after a key: 5.2 to 5.9 deg, at 50 4.5 and 7.2. No clear change.
- Ended by the app: reaction wheel A 63, limit 60. Standing it read 24 and 0. **Driving did it**: after each forward the robot leaned 0.4 to 0.5 deg further to one side for a second or
  more, and the part against each other went from 12 to 40. The heading part (together) grew from 1 to 12 while standing and to 20 after the keys.
- Started 2.4 deg off front to back (own button); the app's own start would have refused that. Start from the app is still untested.

### Turn-rate I 16 (U10, 13:17, 30 s, hard floor, USB recorded, own button): first full run to the time limit

Four moves (the 16.4 s one by the voice guide, the others by hand). Both gains proven from the recording: the reaction wheel formula misses by 0 at 16 (14 at 20), the drive
formula by 1 at 40 (46 at 50).

| | I 20, 13:13, 18.6 s | I 16, 13:17, 30 s |
|---|---|---|
| Reaction wheels together (heading): mean, max | 9.9, 23 | **4.2, 15** |
| Heading part of the motor command, max | 262 | **182** |
| Reaction wheels against each other (sideways): mean, max | 14, 42 | 22, 51 |
| Fastest wheel (200 Hz) | 65 | 55 |
| Windows with the 14 Hz shake after the first key | 0 of 20 | 0 of 72 |

- The heading part built up less, in a longer run. **Medium**: one run each, and how the body is turned at the moment of letting go also matters.
- What is left is the sideways part: 31 to 35 against each other while standing.
- **The balance point moves with the place the robot stands on.** Within this one run it stood still at 2.9 to 3.0 (reaction wheels 1 to 6 against each other) after rolling
  back, and at 3.45 (34) after rolling forward. The U9 and U8 runs also shift after a move. High for the shift itself. Why is open: a tyre or wheel that runs out of
  true, or a floor that is not flat (low; heading changes by 1 to 2 deg at the same time and is not separated). No single zero can fit both places.
- **The app's own start has still not fired.** In the 1.5 s before the button it was held 1.0 to 1.15 deg off sideways, and the limit is 1.0.

### Reaction wheel speed P 9, and the first full spins (U10, 13:23, 30 s, hard floor, USB recorded, armed and driven by the owner, own button)

Second full run to the time limit. Nine moves: six forward or back, **one spin left, two spins right** (before that only one, right, in U7, stopped by the limit at once). Gains proven before the first spin:
the reaction wheel formula misses by 0 at speed P 9 and turn-rate I 16 (32 at P 8, 28 at I 20); the drive formula by 1 at pitch D 40.

- **Spins work**, both ways, short presses: left turned the body from about 4 to 14 deg, right from there to -13. No wheel above 46 meanwhile.
- No 14 Hz shake: 0 of 61 windows after the first key. Four runs and 17 drive presses at 40 without it.
- Fastest wheel 56 (200 Hz), as in the run before.
- **Speed P 9 shows no clear gain.** Standing: 18 to 23 against each other, less than the 31 to 35 before, but the robot also stood nearer its zero (3.2 to 3.3, before 3.45).
  At the same lean the two runs read about the same (3.27: 23 and 23). Not worse either.
- **The gain of turn-rate I 16 is not confirmed.** Together: near 0 to 5 while standing, then 14 to 27 during the moves and 36 after the spins. It follows how far the body is
  turned away from where it started (here 4 to 5 deg after the moves): the I term is a spring that pulls the heading back, and the floor holds the wheel. High for the mechanism.
- Started 1.5 to 2 deg off front to back (leaning back), so the app's own start could not fire. Started by hand it still caught itself.

### Runaway during a held spin (U10, 13:35, turn-rate I 13, hard floor, USB recorded, own button)

Calm for 8 s, one forward, one back, then **spin left held for 1.8 s: both reaction wheels went to -72, -89 and up to 112**. The app let go and stopped it (limit 60 after the
release, 100 during a spin). Gains proven: I 13, P 9, D 40, formulas miss by 1.

- **Not instability.** The robot did what it was told: the command is 500 counts, 30.5 deg/s, and it turned at 24 to 40 deg/s, upright (sideways 2.8 to 3.2).
- **Why they run away**: the wheel scrubs on the floor, and only the reaction wheels can push against that, by speeding up. They gained about 60 a second, all the time.
  So a spin costs speed for as long as the key is held, from any gain. The U7 spin gained 120 a second. **Medium-high.** Little of it has to do with I 13.
- They kept gaining after the release (89, 102, 111 within 0.5 s).
- **Fix, in the app**: it lets go of a turn once a reaction wheel reaches 30 in the turn's own direction, and waits until the keys are released. 30 + about 25 stays below 60.
  Left drives both negative, right both positive (seen in three spins). Tested in the simulator only.
- Above 100 with the stick released the firmware may have rewritten its sideways zero, and USB keeps that alive with the switch off: switch off **and** USB out before the next run.

### Turn-rate I 13 again, and the spin limit on the robot (U10, 13:48, 19.7 s, hard floor, USB recorded, own button)

Gains proven (I 13, P 9, D 40: formulas miss by 1). One forward, one back, two spins left, one right. Ended by the app: reaction wheel B 61, limit 60.

- **Calmest standing so far**: in the first 9 s no reaction wheel above 16; together 0, against each other -2 on average. Part of it is luck: it stood at 2.95, right at its zero.
- After forward and back the part together stayed within 11 (14 to 27 at I 16). Two moves only. Medium-low.
- **The app ended all three spins** ("Turn released"). After the first two the reaction wheels stayed at about 40 and came down slowly.
- The third ended the run: a status line came 0.36 s late, so the app let go at 38 instead of 30. Then B crept on to 61 while the robot stood still and upright: 25 from the spin
  (together) plus 25 to 33 from the lean of 2.5 (against each other).
- **Fix, in the app**: no turn longer than 0.6 s, whatever the readings say. Tested in the simulator only.

### First start by the app, and where the noise comes from (U10, 13:58, 30 s, hard floor, USB recorded)

**The app started it by itself** (2 deg, 1 s; held 1.8 deg off), 6 s after arming, and it stood at once. Full 30 s, ended by the time limit: four drive moves, short spins both ways.
Same gains as the run before (read back, no restart since).

- Standing: no reaction wheel above 11 for 9 s. Whole run: peak 50 with many spins. The 0.6 s rule and the limit of 30 ended every spin; the next one the other way took the speed out again.
- The owner: lots of electric noise, not smooth enough yet. Split into parts, 7.5 s of standing (rms above 10 Hz, PWM units):

| Motor | Command | Largest rough parts | Reverses |
|---|---|---|---|
| Reaction wheel A | 71 | **turn-rate D 60**, roll D 39, turn-rate P 11, all others below 5 | 1/s |
| Reaction wheel B | 78 | the same | **32/s**: it stands near 0, so every ripple flips its direction |
| Drive | 96 | pitch D 132, drive speed P 62, pitch P 35 (they partly cancel) | 9/s |

- Replay with other gains (same movement, so only a forecast): turn-rate D 32 makes reaction wheel A and B 6 to 11 % smoother, 26 about 13 to 20 %.
- The drive still rocks at 1.6 Hz by +-400, the size of its dead zone. No single gain changes that in the replay; it needs runs.
- **Not fixable by gains**: the drive motor is switched at 10 kHz (source), which can be heard as a steady whine whenever it gets power. Changing that means flashing: forbidden. Medium.

### Turn-rate D 32 (U10, 14:04, 30 s, hard floor, USB recorded, started by the app)

Second start by the app, held 1.6 deg off. Full 30 s, peak 54 (200 Hz). Gain proven (formula misses by 0.2 at 32, 3.1 at 40).

- **Sideways swing while standing 0.04 deg, in four earlier runs 0.11 to 0.14.** Roughness of the turn gyro 8 counts, before 14 to 20. One run: medium-low.
- The reaction wheel commands are not rougher or smoother than at 40 with the same reaction wheel speed (27 and 35 per 5 ms, runs 2 to 4: 25 to 33). The 47 and 58 of the 13:58 run came
  from reaction wheels near standstill, where they stick and reverse. So the quietest reaction wheels are slow ones that keep turning one way.
- The owner could not name the sound.

**Drive motor, now the largest unrest**: the same in every run (front to back 0.26 to 0.32 deg, PWM +-375 to 440, mostly 1.5 to 3 Hz). A simple simulation with a
sticking motor, fitted to four recordings, rocks the same way but with too little PWM (300 instead of 410), and falls with pitch D 32, so it is close to its edge
where the robot may not be. What it says about 20 % steps: **drive I 100 -> 80 is calmer on every measure** (front to back -20 %, wheel -19 %, PWM -9 %); pitch P up also; pitch P down,
pitch D down and drive speed P up fall. Low to medium; it fits the older guess that the position part overshoots.

### Drive I 80 (U10, 14:08, 30 s, hard floor, USB recorded, started by the app)

Third full run in a row started by the app and ended by the time limit. Peak 58 (200 Hz), in quick changes between drive and spin. Gain proven (misses by 0.6 at 80, 151 at 100).

- **Standing: no measurable change.** Front to back 0.29 deg (before 0.26 to 0.32), PWM +-380 (before 375 to 440). The simulation promised 10 to 20 % less, so it does not
  predict the size of a change. The owner: "slightly better".
- First forward press: front to back -2.4 to 3.4, at I 100 -2.6 to 4.4 and -1.4 to 4.7; the wheel ended 0.2 from its spot, before -1.6 and -3.8. One press each: low.
- **Turn-rate D 32 confirmed**: sideways swing 0.05 deg again (0.04 before; 0.11 to 0.14 at 40). Medium.

### Pitch P 1700 (U10, 14:12, 18 s, hard floor, USB recorded, started by the app): worse at rest

- **Measured**, standing: lean spread 0.49 deg against 0.25 at 1550, drive wheel 2.8 against 1.2, motor command 662 against 376. From about
  3.5 s on it rocked at 4 to 5 Hz. Ended by the app at reaction wheel 63 (A -19, B 63), after presses on back. The formula with 1700 fits the recorded
  motor command to 0.6, with 1550 only to 67, so the value was in use. **Undone.**
- My first simulation had called this step calmer. It was wrong, and it is dropped.

### A model of the rocking that reproduces the recordings (U10, from the recordings, robot off)

- **Measured over eight runs**: wheel acceleration, lean, wheel speed and motor command together explain 92 % of the body's acceleration front to
  back. The drive wheel follows its command after 30 to 40 ms and needs a command of about 350 to 550 before it turns.
- **Model**: those parts plus the robot's own formula, fitted to standing under four gain sets at once and to the shake after a tap. Ten different
  fits reproduce: damping 50 shakes after a tap and 40 does not; drive I 80 stands like 100; 1700 rocks about twice as much at 4.9 Hz.
  It shakes more than the robot at 10 to 20 Hz with 1700 (7 against 3.3 deg/s), so fast shake is its weak side. Confidence medium.
- **Cause of the jitter at rest, from the model**: the drive motor sticks, answers late, then overshoots. Pitch P and drive speed P are both
  close to the point where that rocking grows. Less of either calms it; pitch D below 40 makes it fall.
- **Prediction**, 42 variants (weak and strong battery, more friction, heavier), lean spread / wheel / command:
  now 0.37 / 1.80 / 471; pitch P 1400 0.29 / 1.24 / 371; plus drive P 330 and drive I 64 0.25 / 1.07 / 347.
- **Order, one gain per run**: pitch P 1400, then drive P 390 -> 330, then drive I 80 -> 64. A run on the robot decides each one.

### The app's calm settings step on the robot (U10, 14:42, lying down, switch off, USB power)

- Connected, 2 s still, then key 8 four times, each acknowledged and answered within 0.45 s. It found page 2 with the test value
  (`32 9 3 1400 3`), kept it, and wrote nothing. Writing the three pages from the app has only been seen in the simulator.

### Pitch P 1400 (U10, 15:55, 30 s, hard floor, USB recorded, started by the app): less shake, more wander

- The recorded motor commands fit the formula with 1400 (median miss 0.7; 91 with 1550). Standing 10 s, then moves and spins; ended by the time
  limit, reaction wheel peak 48. Owner: "seemed a little smoother".
- Drive motor command while standing, by speed of the movement (run 8 with 1550 against this run): below 2 Hz 209 against 344, 2 to 7 Hz 291 against
  195, 7 to 25 Hz 131 against 95. Lean 0.25 against 0.26 deg. The fast part is lower in every 2.5 s piece (82 to 94 against 101 to 145 in runs 7
  and 8), so that is not chance. One run each. Confidence high for the fast part, medium for the slow one.
- So the total did not drop, as the model had said (0.29 against 0.37 deg): the rocking became slower. **The model was wrong on that.** Refitted on nine
  runs, judged by these three bands, 14 plants: it now shows the trade, but still puts the fast part too high (138 against 95).
- Next single step on it: drive I 64 stands calmer in 14 of 14 plants and swings least after a key (5.1 against 6.7 deg). Drive P 330 is worse in
  13 of 14: dropped. Pitch D 44 stands calmer too, but shakes more. Confidence medium. Drive I 80 -> 64 set and read back at 16:01.

### Drive I 64 (U10, 16:04, 30 s, same floor, USB recorded, started by the app): smaller swing, standing unchanged

- The recorded commands fit 64 (median miss 0.6; 50 with 80). Standing 13.9 s before the first key, ended by the time limit, reaction wheel peak 46.
  Owner: "seem a little better".
- Swing in the 3 s after a key: forward 5.3, 3.5, 4.1 deg (1400 with 80: 6.0, 4.5), back 2.8, 3.4 (3.7). Few presses of unequal length:
  confidence medium.
- Standing: lean 0.25 deg, motor command slow / middle / fast 231 / 265 / 128. With 80 it was 320 / 218 / 95, in run 8 184 / 282 / 128. So the wander
  fell, as the model said, but the fast shake came back, which it did not say. **Corrects the entry above**: the lower fast part of the 15:55
  run was real in that run, but one run does not show that pitch P did it; place on the floor and lean (0.4 against 0.9 deg) differ too.
- **Runs 7, 8, 10 and 11 all stand at 0.25 to 0.26 deg** with the wheel still 63 to 68 % of the time. Single gains now only shift the movement
  between slow and fast. What is left fits the drive motor sticking, which no gain removes. Confidence medium-high.

### The app writes the calm settings on the robot (U10, 16:19, switch off and USB out, then on battery, lying down, motors off): works

- Bluetooth dropped, the app reconnected by itself after 6 s and read the factory values (`700 3 33 5 25`), so the power-off had cleared RAM.
- It wrote pages 1, 2 and 3 once each; each read back right within 0.5 s: `700 3 33 5 13`, `32 9 3 1400 3`, `40 390 64 25 30`. Page 4 unchanged.
- The front-to-back angle still crept from -77 to -87 deg in those 3 s and stood at -92 later: the sensor needs its first seconds lying still.
  Confidence high, one power cycle.

### Why the app's own start never fires

Replayed on the five starts of this session, at the status line's 5 readings a second: 1 deg, 1.5 s, at most 0.6 deg between lines would have fired in **1 of 5**; 1.5 deg
for 1.5 s in 2; **2 deg for 1.0 s, still 0.6 deg between lines, in 5 of 5**. All five were started by hand 1 to 2.4 deg off, and all five caught themselves.
High for the count, but five starts are few. The owner approved 2 deg for 1.0 s for the start by itself; Enter keeps 1 deg for 1.5 s.

### Would 30 s be long enough for the trim? (U6, from the recordings, robot not used)

- Steady runs: the faster reaction wheel read 52 (run 1) and 30 (run 2) after 30 s, at most 60 after 35 s and 79 after about 45 s. The trim needs
  more than 100. A clean 30 s run probably never gets there. Confidence medium-high for these two runs; start quality changes it.
- The trim writes the variable that row 5 of the robot's screen shows (source), so a changed row 5 while it balances proves it.
  Confidence high for the source, not checked in the robot's own program.

## 2026-12-13: second read-out, and the robot's own program run on the PC (robot not used for the tests)

- **Backup**: the whole flash was read twice through the read-only bootloader client, power switch off, USB only. Both reads are equal, and
  equal to the copy of the day before. No read protection. The board went back to its program and sent its status line. High.
  The 17 settings in the EEPROM are not part of it: the bootloader cannot read that chip.
- **The program runs in an emulator** on the PC, with a model of its registers, serial ports and EEPROM. Fed with the recorded angles and wheel
  speeds of three real runs, it gives **exactly** the motor commands the robot gave: 8 s each, three motors, miss 0. So what it does there can be
  trusted, apart from the sensor itself and real timing. High.

| Tried on it | Result |
|---|---|
| Key frame that loses its 3rd or 4th byte, then stop, 50 times | **all 50 ignored**; after a lost 2nd or last byte the next stop works |
| Forward once, then nothing for 12 s | still driving |
| Start 7° off the zeros with fast reaction wheels | starts, both at full power within 0.1 s |
| Turn-rate I set to 13 (the calm setting), then a spin of 0.6 s | 90 at its end, then **20 for good**; the status line still says 13 |
| A reaction wheel above 100, stick released for 5 s | the sideways zero becomes the present lean; any settings frame brings the stored one back |

- **So the calm turn-rate I of 13 holds only until the first spin of a run.** It explains why its gain was so hard to confirm. It cannot be
  cured from the app while the robot balances.

## 2026-12-14: stock program written back, then the reworked firmware 1.0.0 (lying down only)

Battery switch off at every write (status line 3.6 V), USB power, all of it under the owner's one-session exception.

- **The way back works** (high): the chip was erased and its own backup written; all 262,144 bytes equal. The stock program came up
  with the same four pages (`700 3 33 5 25`, `40 8 3 1550 3`, `50 390 100 25 30`, `300 100 0 0 0`). The owner switched the battery on: nothing moved
  (seen by the owner, not recorded).
- **The reworked firmware runs on the chip** (high): all bytes equal; pages `700 3 33 5 13`, `32 9 3 1400 3`, `40 390 64 25 30`, `300 100 100 0 2`. Angles as
  with the stock program. 200 control steps a second, the slowest 3.4 ms of 5, no watchdog reset.
- **A start lying down is refused** (high): once on USB power (reason 23, battery) and once at 25 V (reason 20, not upright). No motor command, no wheel.
- **A damaged stop frame no longer makes it deaf** (high): four kinds, each twice, on USB power and at 25 V: the next frame was understood 16 of 16 times.
- **Restart with the motors powered** (high for one press of the reset button): telemetry back after 2.4 s, nothing moved. A cold switch-on of this firmware
  with the battery alone was not tried.
- **Recording**: USB telemetry without a break from before the battery was switched on until after it was off (126,179 frames; only the restart
  is silent). All motor commands 0. Reaction wheel B showed single counts of ±1 while the owner handled the switch.
- **App 0.6.0**: connected, named the firmware, its zeros, limits and last refusal, wrote no settings, and its stop was acknowledged.
  Closing it while the robot lay there changed nothing.
- The stop key could only be shown to be taken: with the motors off there was nothing to stop.
- **Not tested, because they act only while it balances:** balancing itself, the stop 3 s after a lost link, the stop on a frozen sensor.
- Entering the bootloader again needed the toolkit's first reset pattern before the robot's own one, as on 2026-12-12.

## 2026-12-14 evening: the reworked firmware 1.0.0 balances (stage 4 of the private plan)

Hard floor, mat, 30 s runs, supervised verification, battery 24.2 to 25.1 V. Started by the app on a spoken count, the owner holding it until "go".
USB recorded at 200 Hz throughout (listen only), Bluetooth telemetry in the app's log. Never flashed.

- **Cold start on the battery alone** (high): silent, telemetry after about 2 s, all wheels 0, it named itself 1.0.0.
- **It stands for 30 s with its new control parts off** (high, one 30 s run and one of 8.9 s; a command used for this session only, then forbidden again):
  like the stock program with the calm settings. **And with them on** (high, five runs of 30 s): the owner found it smoother.
- **The stop key while balancing** (high, one run): motors off 0.03 s after the frame.
- **A damaged stop frame, then the stop** (high, one run, a private test copy of the app): the damaged one did nothing, the stop was taken at once.
- **A cut link** (high, one run: the app was killed, no stop sent): **it stopped itself 3.03 s after the last frame**, with the reason "link silent".
- **Its own reaction-wheel-speed stop** (high, three times): a start while held, or 0.9° off sideways, ran the reaction wheels to about 90 in 0.3 to 0.6 s; the firmware cut
  them each time, before or together with the app. A jolt to 8° at the start was refused, no motor moved.
- **Forward and back** (one run each way): taken, it kept balancing; reaction wheel peak 45.
- **Turns are weak** (two runs): the app lets go of a turn after 0.6 s or once a reaction wheel reads 30. With the reaction wheels near 30 already, the left turn ended
  before any frame and a right turn lasted 0.4 s. A turn of 0.5 s gave about 10° (owner). No runaway. The firmware's own turn limit was never reached.
- **The app once ended a run as "refused the start"** while the robot balanced: in 1.2 s the reaction wheels reached 8 and 17 (USB), the app saw at most 2.
- Not tested: the stop on a frozen sensor.

Standing, 1.5 to 29.5 s after the start, no keys (USB, 200 Hz):

| | new control parts off | on | on (second run) |
|---|---|---|---|
| sideways sway, sd | 0.05° | 0.19° | 0.11° |
| front to back, sd | 0.38° | 0.54° | 0.27° |
| reaction wheels against each other, mean | 30 | 6 | 7 |
| reaction wheels together, mean | -10 (growing) | -2 | -3 |
| fastest reaction wheel | 49 | 42 | 40 |

In its first 6 s it matched the stock program with the calm settings (front to back 0.25°, about the same shake). **It stands 0.5° off its stored sideways
zero** in every run (3.5 against 3.0; held, the app measured 3.3). With the new parts off the reaction wheels hold that with 30 against each other, as with stock;
with them on, that drains within about 8 s, but the robot wanders slowly sideways (periods of 4 to 20 s). Front-to-back sway and shake vary more from one
start to the next than between the two settings. The owner adds: some of the movement comes from a slack drive belt.

**A turn on the spot of 360°** cannot be a held spin: the floor costs the reaction wheels about 60 a second (U10). What looked usable: after a 0.5 s turn
the reaction wheels ran down within 1.5 s while the body stayed where it had turned (one turn). Steps of about 10° with a pause each would make 360° in
about 70 s. Medium-low, one observation.

## 2026-12-14, late evening: app 0.6.1, two runs (automatic calibration, short turn bursts)

Same floor and mat as stage 4, battery 24.3 to 24.7 V, reworked firmware 1.0.0 with its new control parts on, app 0.6.1. Two 30 s runs, each armed
by script after the owner confirmed the five checklist items one by one (logged), started on a spoken count. USB recorded at 200 Hz (listen only).

- **Both runs stood the full 30 s** (high). Reaction wheel peaks 17 and 31, against 40 to 49 in stage 4. No false "refused the start".
- **The automatic calibration went out once, 1.7 s into run 1, and the robot refused it** (high: flags 2 + 16). Its lean was calm enough (sideways sd 0.17°,
  front to back 0.42°), but in the 5 s the reaction wheels drifted by 15 and 21; the firmware takes a calibration only when both changed by 10 at most. They were
  still settling after the start.
- **The balance point was not where stage 4 put it** (medium-high, two runs): mean sideways lean 3.1° in run 1 (28 s) and 2.8° in run 2 (first 11.5 s),
  against 3.3° to 3.6° in the seven stage-4 runs. With the stored 3.0 the reaction wheels stood 5 and -13 against each other. A C1 taken today would have given
  about 3.05, and the app's rule (3.5 ± 0.3) would have undone it. **The balance point moves by about 0.5° from run to run and place to place; a fixed
  target is the wrong model.**
- **Short turn bursts barely turn it** (high, yaw gyro; the owner: "barely"): six bursts of 0.5 s from second 12, three left, three right, 2.5 s apart.

| Burst | Reaction wheels before | Turn-side peak | Yaw in 1 s | Yaw to the next burst |
|---|---|---|---|---|
| left 1 | 5, -14 | B -30 | -0.9° | -0.9° |
| left 2 | 0, 9 | A -31 | +2.7° | +2.9° |
| left 3 | 7, -13 | B -30 | -0.6° | +0.4° |
| right 1 | 10, -20 | A 31 | -5.2° | -2.3° |
| right 2 | 24, -6 | A 31 | +1.1° | +1.0° |
| right 3 | 11, -12 | A 22 | -4.4° | -1.3° |

  The app no longer cuts a turn because a reaction wheel already reads near 30 (none of the six was ended by the app). But **firmware 1.0.0 ends a turn itself
  when a reaction wheel reaches 30 in the turn's direction**, and with the reaction wheels standing 13 to 20 apart one of them gets there within about 0.2 s. The yaw
  scale was checked on the stage-4 right turn: -14.5° in its first second, -8.4° net, the owner then saw about 10°. After a burst the body also turns part
  of the way back. **A 360° turn needs firmware 1.1** (relative turn limit, turn to a heading); with 1.0.0 it was not attempted.
- An emergency stop by the Space key was logged at 20:05:41, before run 2 was armed, the robot lying down and disarmed. Harmless; its cause is not known.
- Files: private folder, `captures/20261214_s5-usb.*`, `20261214_s5-run1-guide.txt`, `20261214_s5-run2-guide.txt`, `20261214_s5-confirmations.txt` (not in git).

## 2026-12-19: four standing runs with firmware 1.0.0 (bench day 2)

Countdown by voice, hands off at "go", the app's "Bench day" setting on, battery 24.9 to 25.0 V, recorded at 200 Hz. Every run ended by its time limit. Confidence: high for the numbers, medium for the cause.

**The USB cable hung to one side in all four runs and probably pulled the robot sideways (owner's note, the same evening).** The sideways angles and the reaction wheels' speeds below are those of robot and cable together, not the robot's own:
no zero, no balance point and no model fit may be taken from them.

| Run | Stood | Started at (sideways, front to back) | Fastest reaction wheel: first 2 s, after | At the end (A, B) | Sideways while standing |
|---|---|---|---|---|---|
| 1 | 3 s | 3.3, 0.9; held for 1.1 s more | 28, 40 | -18, 38 | 2.5 |
| 2 | 3 s | 2.8, 0.3 | 34, 37 | -20, 36 | 2.4 |
| 3 | 10 s | 2.8, 0.7 | 36, 40 | -14, 27 | 2.4 |
| 4 | 30 s | 2.6, 0.9 | 36, 40 | -5, 16 | 2.4 to 2.7 |

- **It stood about 0.5° under the stored zero of 3.0** (*first put down to the cable; withdrawn on 2026-12-20, see below*), which shows as reaction wheels about 28 against each other, as in the runs of 2026-12-14 on the other side of it. They are fastest at 3 s; the slow trim then takes about 12 s to bring them under 20.
- Held by hand with light fingers the same evening it read 3.5, 3.2 and 3.1: 0.6 to 1° from where it then stood. That fits a sideways pull: the hands take it up, and the free robot has to lean against it. To be proven by a run without the cable.
- Run 4 asked for the calibration (C1) by itself at 11.6 s with the wheels at -10 and 23; the robot refused it. Just as well: it would have taken the cable's pull into the zero.
- **Future runs: the cable lifted overhead, or Bluetooth only.**
- The recordings are in the data pack, [`incoming/2026-12-19-a`](../../research/data-pack/incoming/2026-12-19-a/README.txt), kept out of every fit.
- **Angle sensor**: on the owner's photo the chip `U3` (24 pins, next to the print "INT=PB12") on the controller board. Its marking could not be read from the photo. The bench program found it at once, and it accepts only a sensor that answers 0x68, the MPU-6050's number. Confidence: high for the place, high for "works like an MPU-6050", none for the print.

## 2026-12-20: three standing runs without a cable, firmware 1.0.0 (bench day 3)

USB out, Bluetooth only (about 6 readings a second, so short peaks are missed), hands off at "go", "Bench day" on, battery 24.5 to 24.7 V. All three stood the full 30 s and ended by their time limit. Confidence: high for the numbers.

| Run | Started at (sideways, front to back) | Fastest reaction wheel: first 2 s, after | Stood at, from 15 s on | Rocking, RMS |
|---|---|---|---|---|
| 1 | 3.9, 0.4 | 29, 30 | 2.64, 0.88 | 0.15, 0.27 |
| 2 | 3.3, 1.3 | 29, 29 | 2.68, 0.84 | 0.17, 0.27 |
| 3 | 3.2, 0.1 | 21, 28 | 2.70, 0.79 | 0.15, 0.29 |

- **The cable was not why it stands under the stored zero.** Without one it stood at 2.64 to 2.70° sideways, as on 19 December with it (2.4 to 2.7). What was written that evening, "probably because of the cable", is withdrawn.
- Held by hand it read 3.4 to 3.8° the same day, about 1° more, also without a cable. So the hands, not the cable, seem to make that difference (medium confidence).
- The wheels peaked at 28 to 30, on 19 December with the cable at 37 to 40. Whether the cable did that is open: those runs were read at 200 Hz, which also sees short peaks, and they began elsewhere.
- **The hold that works**: the plate pinched at the middle of its long edges with finger and thumb, so that it can tip like on an axle, about 12 s. Three earlier rounds with a full grip were refused by the app (one 2.0° from the zeros, two with holds 1.4 and 1.6° apart), the first round held this way was accepted.
- The automatic calibration was sent in each run; its result is not known, because the robot was switched off before it was read.
- **Sensor delay: no result** in five sets of pushes ([data](../../research/data-pack/delay/README.txt)). It cannot be read from standing recordings either: the best fit jumps between -5 and 40 ms from run to run.
- Recordings: `incoming/2026-12-20-a`, `-b`, `-c` in the [data pack](../../research/data-pack/README.md).

## 2026-12-12: why the reaction wheels run off (from source, not yet seen in telemetry)

Control each 5 ms (`EXTI15_10_IRQHandler`, `R_balance_Control`, `Velocity_Control_A`,
`Yaw_balance_Control`):

- Roll: `700·(roll − zero) + 3·Σ(clamped ±30) + 3.3·gyro`, divided by √3 per motor.
- Wheel speed: **positive feedback**, `8·(A − B)·√3` (filtered), so about +16 PWM per speed
  unit per motor; its integral adds at most 30 PWM.
- Yaw: turn-rate PI-D added equally to both motors; integral clamp ±20000 (about 6° of
  accumulated heading), giving 400 PWM while idle and up to 1800 while turning. **No speed
  feedback acts on this common part.**
- Then: 800 PWM per tick slew limit, ±3500 clamp, 15° cut-off.

**The key point.** There is almost no trim. If the zero is wrong by δ degrees, the robot can
only hold still with a constant reaction wheel speed `s ≈ 404·δ / (b − 16)`, where `b = 3599 / s_max`
is the motor's PWM per speed unit. With a free speed `s_max` of 100-150 rev/s (assumed, not
measured) an error of **about 3-5°** saturates the reaction wheels; above about 220 rev/s the positive
feedback alone is enough to keep them at full speed.

### Ranked causes

| # | Cause | Evidence | Confidence | What telemetry would confirm it |
|---|---|---|---|---|
| 1 | **Wrong balance zero**, hard-coded (roll 1.7°, pitch 0.5°, `Flag_B` block) for another unit, with nothing strong enough to trim it | code; tuning notes say zeros must be measured per robot | mechanism high; that it is wrong on this robot: untested | while balancing: D and E steady, opposite signs, roll constant and different from 1.7 |
| 2 | **Started while held, or away from the balance point.** Start checks nothing; while held, wheel torque cannot move the body, so the speed runs to the limit | `Key`, `APP_Control`; same physics as the bike | high | roll flat while D and E climb together in opposite directions; PWM at ±3500 |
| 3 | **Roll zero rewrites itself** (`count_A`/`count_B`/`count_D`): stick released 5 s, then a reaction wheel above 100 for 21 ticks → the next 50 roll samples become the zero. Runs even when stopped, so coasting reaction wheels after a fall can store the fallen angle until power-off | code | logic high; whether the wheels exceed 100: untested | OLED row 5 roll zero no longer +1.7 after a run or fall |
| 4 | **Yaw integral winds up** (heading held or turned by hand, gyro bias, friction) and spins both reaction wheels the same way | code | medium: explains slow spinning, not full speed | D and E same sign, motor A ≈ B ≈ ±400, roll near the zero |
| 5 | **IMU not settled at start**: gyro bias is set only if still at boot, and the manual says wait 15 s | `run_self_test`, DMP gyro calibration, manual | medium-low | roll or yaw still drifting in the first 15 s after power-on; non-zero gyro at rest |
| 6 | Wiring or encoder fault (one encoder dead or reversed turns roll feedback into common-mode feedback) | possible only | low | wheels moved by hand with the robot not started show wrong signs (needs its own safe plan) |

Battery: under load the 22.2 V cut-off is at nominal pack voltage, so it stops early rather
than causing a runaway. No encoder overflow: 150 rev/s is about 3000 counts per tick.

### Compared with the bike ([the bike findings](../../research/findings.md))

| | Bike | Unicycle |
|---|---|---|
| Positive wheel-speed feedback | yes | yes |
| Speed integral | large (±2.67° of trim), never reset, winds up when held | tiny (about 0.2°), reset at stop |
| Stored zero | in flash, was correct | in the source, changes itself in RAM |
| Held robot | runaway | runaway expected for the same reason |
| Survives a restart of balancing | yes, until power-off | only the rewritten zero does |

So the bike's cure (release at once, power-cycle after a runaway) helps only partly here: a
power cycle restores the zero to 1.7°, but if 1.7° is wrong the runaway returns. The vendor
offers no way to change the zero without flashing, which this project does not do.

### What listening alone can and cannot show

Without starting it: the roll and pitch at rest and when the owner is **not** touching it, gyro
bias, yaw drift, battery voltage, the gains (source match) and OLED zeros. Causes 1-4 need the
reaction wheels running, which is out of scope for this phase.

## Other safety findings

No command timeout, lockable parser, buffer overrun from `AA` bytes, key 6 latching the drive
target, start without checks: see [safety.md](safety.md). The drive wheel's speed loop has a
large integral (up to 5000 PWM), so a lifted or held started robot also runs the drive wheel.
