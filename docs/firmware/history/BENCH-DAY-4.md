# Bench day 4

Replaces [BENCH-DAY-3](BENCH-DAY-3.md) (F2, 2026-12-20). **Four steps at the robot, and the fourth is the first start of 2.0.0.** No bench program, no pushes, no cushions to tune: the sensor's delay is computed and proven
([F2-LOG](F2-LOG.md), step 1), and the reaction wheels' directions are read from the push sets of bench day 3. One write instead of three.

**Nothing here is approved by being written here.** The flash approval is typed by the user on the day, and each write (2.0.0; firmware 1.0.0 only after a failure) needs a typed yes of its own, after its checksum was read out.
The arming checklist is confirmed point by point before every start. The power switch is the only sure stop.

You = the user, alone at the robot. PC = the bench session (Claude Code). It says one step, waits for the answer, and then the next. About 40 minutes at the robot.

## CoS decisions for bench day 5 (2026-12-20, evening; they override this plan where they differ)

Bench day 5 follows this plan again from step 1, with three changes (CoS decisions, given with the session's order):

1. **`sensor_filter.py` is advisory only from today.** Firmware 1.0.0 fails the same check and balances fine, so the check is wrong, not the sensor. It is run and logged; it never blocks anything. Its lines in step 2,
   in "When something is not good", in the GO list and in "A failure" below no longer stop a start or count as a failure.
2. **No new gates today.** Safety is the firmware's own stops, the app's "Bench day" setting **on** (lean 5°, wheel 40 after 2 s, since decision 4 wheel 50 after 3 s, wheel 60), Space and B. The microphone is not required.
3. **2.0.0 stays on the robot.** After a fall or a stop: the recording is checked, what happened is said in one line, and the step is tried again, **at most three tries per step**. Firmware 1.0.0 is written back
   only if 2.0.0 cannot stand at all after three tries. This replaces "After a failure: no further run with 2.0.0 today".

4. **(CoS, after bench day 5's pause)** The "Bench day" wheel stop becomes **above 50 after 3 s** (was 40 after 2 s); a wheel at 60 stays an instant stop; the firmware's limits are unchanged. Cause of the stops it replaces: the start lean plus heading drift. 2.0.0 stays on the robot.

The write of 2.0.0 still needs the owner's flash approval for the day and his yes after the checksum was read aloud. CD-19 (2.0.0's link-loss stop on the robot) and CD-20 (the owner approves the update of `.claude/CLAUDE.md`) follow the standing runs.
Log: [BD5-LOG](BD5-LOG.md).

## The evening before

- [ ] **You**: batteries charged. Ready beside the mat: safety glasses, the game controller, the FORWARD mark on the robot, the checksum on paper (below).
- [ ] **You**: the USB cable **stays plugged in and lies loose on the mat**, with a metre of slack, so that it pulls to no side and a quarter turn either way neither tightens it nor brings it near a wheel.
  Its dropouts are no resets ([ledger](../../development/LEDGER.md), 4i).
- [ ] **PC**: `python firmware/scripts/fill_and_build.py` says "GO as far as the PC can tell" with the sum below (2 min 30 s). It checks by itself that the delay was computed for the sensor settings of these sources and that the proof is of these sources.
- [ ] **PC**: `git diff --stat <the commit of this plan> -- firmware/app firmware/core firmware/hal firmware/boot firmware/board firmware/link` is empty; CI is green.
- [ ] **PC**: `.\Check-Microphone.ps1` says GOOD (it speaks a sentence and listens to it; nothing is kept). TOO QUIET or NO SIGNAL: say so; the day goes on with Space, Esc, the controller's B and the switch.
- [ ] **PC**: the commands of the day tried once against the simulator and the simulated chip: the write tool with `build/bench-day-4/`, the app with "Open firmware 2.x" and "Bench day" on, loudspeaker on.

| File | SHA-256 |
|---|---|
| 2.0.0 for the whole chip, as it comes out of `fill_and_build.py` | `2f120c54275cbb043b771f1e3a2ea0005c58e72f970ad09250236e0171ac39e1` |
| firmware 1.0.0 | from the private notes |

## The block: four steps

| # | You do | Then the PC does, and you wait | Good when |
|---|---|---|---|
| **1** | Switch **off**. Lay the robot on its side, all three wheels free. USB in. Say "lies" | Reads the chip, compares it with firmware 1.0.0. `fill_and_build.py`; reads you the checksum; you compare it with the paper and type your yes. Writes 2.0.0, reads it back, leaves the loader, connects the app at once. **Do not touch robot or cable now**, for about a minute, until the app says **"Firmware confirmed"**. Disconnects, reads out, compares (`--started`) | "the same" twice; "GO as far as the PC can tell"; the checksum on the paper; flag 1024 gone |
| **2** | Switch **on**. Hands off, watch all three wheels, do not touch it for 20 s. Say "on" | `stm32bc uni record <USB port>`, connects the app. Battery; the longest control step. After 15 s: `python firmware/scripts/sensor_filter.py <the recording>`. `.\Check-Microphone.ps1` | nothing moves; at least 24 V; step at most 2.0 ms; sensor filter **GOOD** |
| **3** | Glasses on. Lift it onto the mat, wheel on the floor, the plate pinched at the middle of its long edges, **away from the reaction wheels**. Hold it where it feels weightless, **three times, about 12 s each**, setting it down between. Then lean it a little towards **FORWARD** and back | Reads the angles of the three holds, notes the balance point, reads the list below aloud | the three within 1° of each other; sideways 2.5 to 3.6, front to back 0.3 to 1.3; **front to back grows towards FORWARD** |
| **4** | Keep holding. Follow the voice: "left one ... forward a half ... good ... hold". **On "GO" open both hands and step back. Do not wait to feel the motors.** Let it fall if it falls, then the switch | The arming checklist, one yes for each point. Levels you to within half a degree of step 3. "Three, two, one, GO": **the first start, 3 s** | it stands until the run ends by itself |

**When something is not good:**

- **Another checksum** than on the paper in step 1, or NO GO from `fill_and_build.py`: do not write. Something differs from what was tested; find out what. Nothing was changed on the robot: the day ends with 1.0.0 still on it.
- "On trial" still there after two minutes: stop, switch nothing, see [the review](BENCH-DAY-2-REVIEW-F1.md), point 1. After three resets 2.0.0 must be written again, with a new yes.
- Step 2, anything moves, or a step over 2.0 ms: switch off. NO GO.
- Step 2, sensor filter **NOT CONFIRMED**: the sensor is slower than its settings say, so the computed delay does not hold. No start. **NO RESULT** (too quiet, or touched): once more with hands off; still none, say so and go on, the computed delay stands by itself ([F2-LOG](F2-LOG.md), CD-14).
- NO GO after 2.0.0 was written: the last part, "firmware 1.0.0 back".

### GO for step 4: every line, read aloud in step 3

- [ ] The build said GO with the checksum on the paper: the computed delay is under the gate, and its proof is of these sources. No limit and no number was changed for it.
- [ ] 2.0.0 was read back the same and has confirmed itself.
- [ ] Nothing moved today that should not have. No watchdog message.
- [ ] Switched on with 2.0.0: nothing moved. Longest step at most 2.0 ms. Battery at least 24 V. The sensor filter said GOOD, or NO RESULT twice and you heard that.
- [ ] The three holds of step 3 agree, are in their ranges, and forward makes front to back grow.
- [ ] The cable is in, lies loose, pulls nowhere and reaches no wheel.
- [ ] The microphone said GOOD; or it did not, and you know that only Space, Esc, B and the switch stop it.
- [ ] The app: recording on, supervised verification on, *Start by itself* off, run length 3 s, **"Bench day is on" beside Start**.
- [ ] Mat on a hard floor, two metres clear, nobody else in the room. You are rested. You know: open on "GO", step back, never grab it, stand clear of the reaction wheels.
- [ ] You say "go".

**Refused, or stopped in your hands? Nothing is wrong, and it is no failed run.** 21 = moving too much (1.5° in half a second), 20 = not upright (2° sideways, 3° front to back), 22 = a wheel still turns: level again.
**11 = held too long**: the wheels ran against your hands and it switched itself off at 60; hold it, lay it down, once more, and open **on** the word. Three times 11 in a row: stop and look at the recording. Any other: [04-safety](../../firmware-spec/04-safety.md).

## Standing

Each run: arming checklist, levelling, count, as in step 4. Lay it down in between. **The next run only if the last one was good.**

| Run | Length | Limits |
|---|---|---|
| 1 (step 4) | 3 s | "Bench day" |
| 2 | 10 s | "Bench day" |
| 3, 4, 5 | 30 s, three times | "Bench day" |

**Good**: ended by its time limit, the motors off within 0.1 s of the app's stop; reaction wheels at most 60 in the first 2 s and 40 after; lean at most 5°; soft start under 1 s; longest step at most 2.0 ms; the balance point the firmware found
within half a degree of step 3; **rocking front to back at rest at most half a degree** (more is what a late sensor looks like: stop and look). The PC reads that from the recording after each run, before the next.

## Data runs

Only if all five standing runs were good. In this order, each only after a good one. Nothing is measured by hand: the recordings are the result.

| Run | What | Limits | In simulation, 300 robots on each of two drive models |
|---|---|---|---|
| 6 | Stand 30 s, touched by nothing | "Bench day" | 0 stopped |
| 7 | 5 s standing, **forward 0.8 s**, 6 s standing, **back 0.8 s**, 6 s standing | "Bench day" | 0 and 2 stopped |
| | *Now "Bench day" **off** in Settings, robot lying, not armed. Say it aloud* | | |
| 8 | 4 s standing, **15° left** | the app's usual ones | 0 stopped; wheels 38 in the middle, 60 at worst |
| 9 | 4 s standing, **90° left**, run length 30 s | the app's usual ones | 0 stopped; wheels 54 in the middle, 63 at worst |
| 10 | 4 s standing, **90° right**, run length 30 s | the app's usual ones | the same |

- **Why "Bench day" goes off for the turns**: its limit of 40 is for standing; a turn needs the reaction wheels. The usual limits stay: a wheel above 60, above 100 while it turns, a lean over 8°. So do the firmware's own.
- **Run 8 is the one run more than asked for**: the 90° turns only if it turned 10° or more and no wheel read above 60. Else no 90° today: the floor grips more than any that was simulated.
- **Say "stop", or B on the controller, yourself**: at a lean you do not like, a wheel that howls, or more than half a metre from where it stood.
- A 90° turn may still be at 70° when its 30 s are over (1 in 20 robots). That is no fault; do not repeat it.
- After run 6, robot lying, hands off for 15 s: `sensor_filter.py` once more on that stretch. It must say the same as in step 2.

## Does 2.0.0 stay? (decided in the order of 2026-12-20)

**If every run was clean, 2.0.0 stays on the robot. Firmware 1.0.0 goes back only after a failure.**

- **A failure**: a fall; a run ended by a stop limit of the firmware or of the app while the robot stood free; anything that moved when it should not; a step over 2.0 ms; a watchdog message; NOT CONFIRMED from the sensor filter.
- **No failure**: a refused start (20, 21, 22, 23); a start ended in the hands with 11, up to twice in a row; a 90° turn that ran out of time; a microphone that hears nothing.
- **After a failure**: no further run with 2.0.0 today. Look at the recording, then the last part.
- **If it stays**, before the day is over, each with your yes, "Bench day" on again:
  1. **Link loss** ([BENCH-DAY-2](BENCH-DAY-2.md#g-looking-then-longer), S7): a run of 10 s, mat all round; the PC closes the app's connection without a stop; motors off 3.0 s after the last frame, reason 7. It falls: let it.
     **Until this was seen, 2.0.0's link-loss stop is unproven on the robot** and the next session starts with it. 1.0.0's was seen on 14 December.
  2. **You**: the two sentences in `.claude/CLAUDE.md` that say which firmware is on the robot and that 2.x is "not on a robot yet". Only you change the rules.
- **PC**, in either case: ends `uni record`, copies the recordings and `build/bench-day-4/`, exports the session, and compares with the three cable-free runs of 1.0.0 of 20 December:
  `python docs/research/data-pack/scripts/compare_firmware.py <exported session> docs/research/data-pack/incoming/2026-12-20-a docs/research/data-pack/incoming/2026-12-20-b docs/research/data-pack/incoming/2026-12-20-c --out build/bench-day-4/comparison.md`.
  Another day and a cable on the mat: a small difference proves little.
- **You**: switch off. USB may stay in.

## Firmware 1.0.0 back, only after a failure

1. **You**: switch off, USB in, robot lying. **PC**: ends `uni record`, copies the recordings and `build/bench-day-4/`.
2. **PC** reads you the checksum of firmware 1.0.0; **you** type your yes. It writes it, reads it out, compares with `--whole`: "the same".
3. **You**: switch on once. **PC**: version 1.0.0, four pages of settings. **You**: switch off. Now the day is over.
4. **PC**: ledger and log: which firmware is on the robot, and why.

## What bench day 3 asked for and this day does not

| Dropped | Why that is safe |
|---|---|
| The bench program, its write, the cushions, the pushes, the delay judged from them | the delay is computed from the sensor's own settings, 8.1 ms at its worst with margin, and 2.0.0 stands in simulation up to 10 ms in 20 seeds ([F2-LOG](F2-LOG.md), step 1). The part the firmware cannot time itself is checked in step 2 from the sensor's noise |
| The wheels' directions from a set of the day | seven sets on two days all say the same as the board file; nothing was rewired. `fill_and_build.py` reads the five of bench day 3 and refuses if one disagrees |
| Firmware 1.0.0 back at the end, and its three comparison runs | the order of 2026-12-20; three cable-free runs of 1.0.0 are in the data pack since bench day 3 |
| The cable hung from above | the order of 2026-12-20: it lies loose. It was out in the good runs of 20 December; if it pulls in a run, say so with the run's number |
| Holding it very still for the start | the start check takes 1.5° in half a second now, and a start held too long ends in the hands at a wheel speed of 60 ([F2-LOG](F2-LOG.md), step 2) |
