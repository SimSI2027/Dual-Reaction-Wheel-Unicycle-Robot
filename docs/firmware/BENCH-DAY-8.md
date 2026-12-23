# Bench day 8

Written in F4 (2026-12-21), changed in S26 to S29, and in **S30 (2026-12-22) for open firmware 2.1.0**, which moves in another way ([S30-FINDINGS](S30-FINDINGS.md)). The page as it was for 2.0.4: this file in commit `5199d94`.
**Only after the Fable review of 2.1.0.** If the review holds it back, that older page is the plan.

**One write over USB, the plug out, the link read lying down; then six runs without the cable, recorded over Bluetooth: a cold drive of 2 s, one single quarter turn, the test pattern three times, a warm drive of 2 s.** About 75 minutes of your
time: write 15, carrying and link 15, six runs with their checklists and a look at each recording 45. What can be read from data is not asked of the robot. **No balance-point holds**: the app keeps the stored one.

**What you do on the day:** type the flash approval, and a yes after the checksum was read out; type your approval of the new movements (below); pull the USB plug with the switch off; carry the robot and its mat to the larger hard floor; confirm the arming
checklist point by point before each run; hold the robot up and let go, six times. The app does the rest.

## New movements: each needs your typed approval on the day

No frame, no limit and no way to arm is new. What the robot does with the same commands is. The PC reads these four out, you type a yes or a no to each, and the PC logs it with the time.

| | What you will see | Until now | Used in |
|---|---|---|---|
| **1. A quarter turn in one sweep** | both reaction wheels run up together for 1 to 2 s, to about 62 each; the body creeps back some 10° the wrong way; then it turns the 90° in about one second, at up to about 145°/s; then the wheels run down for 1 to 2 s | bursts of 25°, up to 140°/s for a moment, wheels up to 54 | steps 4 and 5 |
| **2. The last degrees after a turn** | the wheels keep turning slowly together, up to 30 each, and come to rest within ten seconds | small bursts | steps 4 and 5 |
| **3. Drives after a plan** | it leans a little before it rolls, starts and stops more softly, and learns while it rolls | a jolt at the start and the end | steps 3, 5 and 6 |
| **4. Two forward drives of 2 s** | it rolls some 20 to 30 cm | 1.1 s was the longest | steps 3 and 6 |

**No to 1 or 2**: steps 4 and 5 are left out. **No to 3**: no 2.1.0 today; nothing is written. **No to 4**: steps 3 and 6 are left out.

Approved and still standing (CLAUDE.md): the automatic test pattern (2026-12-21: runs of up to 420 s, the app playing its one fixed pattern with no key held after one
hand release, three runs), and runs without the USB cable. **Not approved by any of that: the write and the four movements above.** Each needs your typed approval on the day.

**One thing is new: the fast data, and it is switched on today** (Q62 in [QUESTIONS](../../firmware/QUESTIONS.md); CoS decision for the owner, 2026-12-22: no new
frame, the link stays at 9600 baud, the app steps down to 25 a second by itself, the switch goes on for this day). With the experimental switch
"Fast data without the cable" on, the app sends the approved "show page 5" (`60`) twice within a second while armed, and the released stick once a second while armed
and not started; the firmware (2.0.4 and later) then sends 50 small frames a second beside its status line. If the link does not carry it the day still works, as
run 1 of bench day 7 did: five lines a second, no heading.

The power switch is the only sure stop. You = the owner, alone at the robot. PC = the bench session.

**"Lying" on this page always means: on its back, the end with the control board down, all three wheels free.** The front-to-back angle then reads about -95°.
**Forward is away from the board's end.**

## New in S28: a larger floor, the controller in your hand, and the end beep

- **Where the runs are made.** After the write, with **the plug out and the switch off**, you carry the robot and its mat to a larger hard floor (step 1). **The same
  spot for every run of the day**; the PC writes down which floor it is (wood, tile, vinyl, concrete) and how far from the PC. The PC stays where it is.
- **Your stop there is B on the controller**, which you keep in your hand in every run. Space and Esc work only at the PC, a few metres away. The power switch is
  still the only sure stop.
- **The end beep.** Before every planned end of a run (its time limit, the end of the test pattern) the PC beeps **at 3, 2 and 1 s**: three short high beeps, a
  second apart. **At the end itself: one long, higher tone.** The stop is sent with it and the robot falls onto its mat: step back at the beeps, never catch it.
  **A short low double buzz** means something stopped the run early (lean, a wheel too fast, the link, the battery, B, Space, Esc, the firmware): it falls at once.
  A run that is stopped early gets no countdown. The sounds follow the app's setting "Start cue, warning and end sounds" (on), and the screen shows the same.
- **Checked lying down before the first run, from that spot** (step 2): B stops, the link holds, and you hear the beeps.

## What is on trial: open firmware 2.1.0

**A new way to turn and to drive, and a calmer stand**, with every stop, limit and frame of 2.0.3. It has never run on the robot. In simulation it passed every test of 2.0.4's, and is stopped less often ([S30-LOG](S30-LOG.md)).

- **Fast data** ([02-protocol](../firmware-spec/02-protocol.md), PR-19 to PR-21): frames of 13 bytes with a checksum, 50 a second: both angles, the heading, the three
  wheel speeds and the three motor commands as means over the four control steps of a frame; once a second the step count, mode, stop reason, battery, balance point
  and how many sensor readings came late. The status line goes first and whole, five times a second, and every stop rule of the app reads only that. It ends by itself on a page turn,
  on `61`, after 3 s without a frame from the app, and at a reset.
- On the emulated chip: 50.0 frames and 913 bytes a second, 95 % of what 9600 baud carries, none lost in 10 s; at 25 a second 61 %. The longest control step with it:
  1.72 ms of 2.0. **The real Bluetooth module at 95 % is not proven**: that is this day's first reading. If the link does not carry it, the app goes down to 25 a
  second and then switches it off by itself; none of that stops a run, disarms or blocks a start.
- The app (rebuilt from this commit): shows the heading, records every frame, exports such a run at 50 rows a second (`source` `fast`), keeps the balance point without
  a time limit, and counts a turn of the pattern only if the robot made it.

| What the simulation says, 40 bench robots without a cable, middle (5 to 95 %) | 2.0.3 on the robot, no cable (bench day 7, one run) | 2.0.4 simulated | **2.1.0 simulated** |
|---|---|---|---|
| Quarter turn | 6 to 8 s | 9 s (7 to 14) | **5 s (4 to 8)** |
| Fastest wheel in it | 34 at most (read five times a second) | 43 (38 to 54) | **69 (65 to 72)** |
| Wheel peak, last 60 s of the pattern | 11 | 14 (9 to 19) | **18 (12 to 25)** |
| Rocking sideways | 0.06° | 0.10° (0.07 to 0.23) | **0.09° (0.07 to 0.22)** |
| Rocking front to back | 0.17° | 0.17° (0.14 to 0.33) | **0.16° (0.13 to 0.34)** |

The model's twist was fitted again in F4 with cable and robot apart ([twist.md](../research/data-pack/results/twist.md)): the steady twist and the one that wandered
were the cable's. A robot without a cable has neither in the model now, and the one real run agrees.

Unchanged from 2.0.3: every stop of the firmware (90 for 1 s, 100 for 0.5 s, 110 at once; 15° of lean; link loss after 3.0 s, seen on the robot) and of the app
(100, 8°, battery, a silent robot), the gains, the "Bench day" setting (off).

| File | Bytes | SHA-256 |
|---|---|---|
| **2.1.0** for the whole chip, `build/bench-day-6/open-firmware-2.1.0-whole-chip.bin`, as it comes out of `fill_and_build.py` | 89,360 | `6d86e3fa4a9a0142c1ee5c659ce54435920c9bf0a23b796e2f839101bccb8d91` |
| 2.0.3 (on the robot now), to go back to | 79,360 | `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab` ([BENCH-DAY-7](history/BENCH-DAY-7.md)) |

The sum holds for the commit this page is in. Any later change under `firmware/core`, `hal`, `app`, `boot`, `board` or `link` changes it: then the sum that
`fill_and_build.py` prints on the day is the one to read out, after `git diff --stat <this commit> -- firmware` was looked at. (`fill_and_build.py` still writes to
`build/bench-day-6/`.)

## Before the robot (PC)

- [ ] `python firmware/scripts/fill_and_build.py` says "GO as far as the PC can tell" with the sum above.
- [ ] `python firmware/scripts/test_pattern.py` and `python firmware/scripts/test_fast_data.py --runs 6` say ok.
- [ ] CI is green on this commit, and the last night's campaign too.
- [ ] The app is built from this commit (`.\scripts\build.ps1 -Test`).
- [ ] The app's settings: "Start cue, warning and end sounds" on, and Windows' volume up (the beeps are tried from the spot in step 2). A controller is plugged in
  or paired, and the app's Drive page shows it: B is your stop at the robot.
- [ ] The app's settings: "Open firmware 2.x" on, **"Fast data without the cable" on** (the CoS decision above; it cannot be changed while armed), supervised
  verification on, recording on, *Start by itself* off, "Bench day" off. On the Drive page, *Turn on the spot by*: "Play the test pattern by itself" off for
  steps 3, 4 and 6 (run limit 30, 60 and 30 s), on for step 5 (420 s, three runs).
- [ ] No `uni record`: there is no cable in a run.
- [ ] For steps 3 and 6, in the simulator: a run of 30 s in which the app's own forward control is held for 2 s and let go, and the recording shows one drive of 2 s.
  If the app cannot hold a drive that long as it is, the two drives are not made today: nothing in the app is changed for them on the day.
  **Tried in S27 (2026-12-22, simulator, the app as on `main`): it can.** Two runs of 30 s, the forward key held for 2.0 s from second 10: the forward frame went out
  0.16 s after the key went down (the 200 ms between frames), was sent again while the key was held, and the released stick went out 0.03 s after the key came up,
  so forward stood for 1.85 and 1.87 s; both runs went on to their 30 s. Nothing in the app ends a straight drive by its length: the 0.6 s limit is for turns
  only. What bounds it is the run limit, the 300 ms without input (a held key counts as input) and every stop. To have forward stand for a full 2.0 s the key is held about 2.2 s.

## Step 1: write 2.1.0, then the plug out

As step 1 of [BENCH-DAY-7](history/BENCH-DAY-7.md), with the file and the sum of this page: switched off, lying on its back, all three wheels free, USB in; the PC reads the chip, reads
out the sum, you type your yes; it writes, reads back, leaves the loader; **do not touch reset or the plug** until the app no longer says "on trial". Then switch on,
hands off for 20 s: nothing moves, the fourth settings page says **2.1.0**, battery at least 23.5 V, longest step at most 2.0 ms. The first three settings pages read
720 900 600 100 10, 620 560 200 250 300 and 60 20 10 90 25, as with 2.0.3.

**Then: switch off, pull the plug at the robot, and leave the cable where it is.** The plug is changed only with the switch off, and it stays out for the rest of the day.

**Then, still switched off: carry the robot and its mat to the larger hard floor.** Lay the mat down, the robot on its back on it, with two metres clear all round
(the drives of steps 3 and 6 need the way in front clear). **This is the spot for every run today**: do not move the mat between runs. Tell the PC which floor it
is and about how many metres it is from the PC; the PC writes both into the day's notes. Take the controller with you. **Switch on there**, and wait for the app to
read 2.1.0 again over Bluetooth.

Not good (another sum, NO GO, something moves, "on trial" after two minutes, other gains): as "When something is not good" in BENCH-DAY-4. Nothing more today.

## Step 2: lying down at the new spot, before the first run: the link, the stop with B, the beep

Robot lying on its back on the mat at the day's spot, wheels free, hands off; you stand where you will stand in the runs, the controller in your hand. Arm it as
for a run (the checklist, point by point; *Start by itself* is off, so nothing starts). The app asks for the fast data only while armed.

**The link, from there:**

| Within 10 s of arming | Good | If not |
|---|---|---|
| Journal | "Fast data arrives" | "Fast data: given up for this arming": the firmware did not answer. Disarm, check that page 4 says 2.1.0 and both switches are on, arm once more |
| Dashboard and Telemetry page | "Heading 0.0°" or near it, and it follows when you turn the lying robot by hand | |
| Telemetry page, the tip on the heading, after 20 s | "Fast data: 50 of 50 a second arrive", at most 4 in 100 lost or damaged | "down to 25 a second": good enough, go on with 25. "switched off, the link does not carry it": go on without; the runs are recorded as on bench day 7, and the heading stays open |
| The status line | five a second as always, battery and angles alive, no "garbled" in the journal | more than one garbled line in the 20 s: switch "Fast data without the cable" off (disarmed), go on without, and say so in the notes |
| Firmware page, longest step | at most 2.0 ms | above: nothing more today |

Write the rate and the counts into the day's notes: **this is the Bluetooth data rate reached on the real link**, at this distance.
The status line must stay at five a second for a whole minute with you standing at the spot: if the app says "Stale", "Reconnecting" or "Connection lost" even once,
the spot is too far from the PC. Move the mat nearer (switched off), and read the link again from there.

**B stops it, from there:** still armed, lying, nothing started: press **B** on the controller. Good: the app's journal names the controller's B button as the
stop, the stop is sent, and the app is disarmed, within a second. Not good (nothing happens, or late): no run until it does. Check that the controller is on and that the
app's window is the one in front; without a working B at the robot there are no runs today.

**The beep, from there:** the PC presses "Play end beeps" in the app's Settings. You hear, in this order: three short high beeps a second apart, one long higher
tone, then, after a pause, a short low double buzz. Say what you heard. Not heard clearly over the room's noise: Windows' volume up, or the PC's loudspeaker turned
towards the spot, and once more. Not heard at all: the runs can still be made (the screen shows the same and the stops do not depend on it), but then you watch the
time yourself; the PC says so in the notes.

## Step 3: the cold drive: forward for 2 s, the robot rested (only with your typed approval on the day)

Only with a yes to movements 3 and 4. Without it the day goes on with step 4.

What they are for (Q58, [F4-LOG](history/F4-LOG.md)): no recording has a drive longer than 1.1 s. These two show whether the real wheel runs past the 8 it is asked for, and how
much more weakly the warm drive motor answers than the cold one. 2.1.0 learns the motor's strength while it drives: the two show whether it learns it rightly.

- **Cold = rested**: right after the link check of step 2, before any pattern. The drive motor has not run today: the write and the link check move nothing.
  No rest has to be waited for.
- **It is also 2.1.0's first start on the robot**, and its stand is new. It stands for 10 s before the drive: watch it, and stop it yourself in that time if you do not like the stand.
- **Only with the fast data arriving** (step 2: 50 or 25 a second). Without it a recording has five lines a second and no motor command, and does
  not show what Q58 asks: then the drives are not made. *(S26's reading of "recorded"; the owner may decide otherwise on the day.)*
- **No cable**, as all day. Battery at least 23.5 V. The mat on the hard floor; it rolls further than in the pattern, so the two metres in front of
  the robot are clear, and you stand beside its way, not in it.
- **The drive is one run**: run limit 30 s, "Play the test pattern by itself" **off**. Armed by the checklist, started by one hand release as always. It stands for
  10 s; then forward is held for 2 s through the app's own forward control and let go (no new frame: the approved forward direction, sent again while it is held, as a
  held key is); it stands until the 30 s end the run: **beeps at 27, 28 and 29 s, the long tone at 30 s, and it falls**. One drive in a run, forward only, no turn,
  nothing else sent.
- **One try.** A start refused, or ended in the hands, is no try.
- **A stop by the firmware in this drive is data, not a failure**: it does not count against 2.1.0, and the recording of it is what was wanted. Let it fall, switch
  off, tell the PC what you saw. The drive is not repeated to "get a good one". The same holds for a stop by the app.
- **A stop in the cold drive does not cancel the rest**: switch on again and go on with step 4. **Unless something moved that should not have** (a wheel that
  ran with the motors off, a start nobody asked for, a robot that did not stop on a stop): then nothing more today.
- **B on the controller in your hand**, Space, Esc, STOP, a spoken "stop" and the power switch stop it as always. Stop it yourself if it runs towards anything.
  A short low double buzz from the PC says the run was stopped, by you or by a rule.

**Which way it went**: right after this drive the PC asks you one question: **did it move away from the end with the control board?** Yes is what the model, the app's
pictures and the recordings say now. If it moved towards the board's end, nothing is unsafe and the patterns go on, but the pictures and the word "front" are wrong
again: the PC writes it into the day's notes. If this drive is left out, the PC asks it after the pattern's first forward move in step 5.

The PC reads from the recording, before step 4: the drive wheel's speed against the 8 asked for, the drive motor's command, the lean front to back, how far it
went, and how the run ended. Nothing is judged good or bad here. 

## Step 4: one single quarter turn

Only with a yes to movements 1 and 2. **The first sweep on the real robot, alone, before the app makes six in a row.** Run limit 60 s, "Play the test pattern by itself" **off**. It stands for 10 s; then the PC presses the app's own button "90° left" once; it stands until the
beeps at 57, 58 and 59 s. One try; stand clear of the reaction wheels, two metres.

**Read from the recording before step 5:**

| | Good: go on | Not good: no patterns today |
|---|---|---|
| How it ended | by the time limit | any stop by the app or the firmware |
| Fastest wheel | below 85 | 85 or more |
| Lean while it turned | within 4° of the balance point | more |
| Heading | 80 to 100° to the left, in less than 30 s | anything else |
| What you saw | it turned and stood | it slid about, hopped, or ran off |

Also written down, not judged: does the body creep back while the wheels run up, and how far (about 10° in the model); the peak rate (145°/s in the model); how many starts; how long.
**Not good**: the recording is what the next clean-room session needs. Step 5 is left out, step 6 may be made, and 2.0.3 goes back at the end.

## Step 5: the test pattern, three times, no cable

"Play the test pattern by itself" goes **on** again, with 420 s.

The same pattern, the same rules as on bench days 6 and 7: one hand release starts it; stand 10 s, forward 1 s, back 1 s, 90° left, 90° right, four quarter turns
left, stand 60 s; **in the last 3 s of that minute the PC beeps three times, and with the long tone the stop is sent and it falls**; B (in your hand), Space, Esc,
STOP, a spoken "stop" and every stop of the app and the firmware end it at once (the short low double buzz), and then nothing more of it is sent. The app counts
to three whole runs. At most three tries for each run; a refused start or a start ended in the hands is no try.

- **In the pattern, drives of 1 s only** (the pattern's own), and no drive is held longer by hand in these three runs. The two drives of 2 s (question Q58)
  are steps 3 and 6, and only there.
- **No balance-point hold** before or between the runs. If the app asks for one, stop and tell the PC: it should not.
- **Watch first, and stop it yourself if you do not like it**: the first forward second, the turns (one sweep, up to 145 °/s), the 60 s at the end.
  Stand clear of the reaction wheels. If anything moves that should not: let it fall, switch off.

**Before each run**, read aloud: glasses on; **the mat on the day's spot, not moved**, two metres clear, nobody else in the room; **the USB cable out** (it stayed
at the PC); **the controller in your hand, B is the stop**; app says recording, supervised, "Test pattern" on with 420 s, "Bench day" off, sounds on; battery at least
23.5 V; you know: open on "GO", step back, never grab it, stand clear of the reaction wheels; three beeps and a long tone = its planned end, it falls; a short low
buzz = it was stopped; you say "go".

## What is good, read from each recording before the next run

| | Good | 2.1.0 in simulation, no cable (middle; 5 to 95 %) | 2.0.3 on the robot, no cable | 1.0.0 on the robot |
|---|---|---|---|---|
| The run | made the whole pattern, ended by the app's stop | 40 of 40 | 1 of 1 | |
| Fast data in the run | at least 96 of 100 frames | none lost (emulated chip) | none (2.0.3 has none) | |
| Reaction wheels, first 10 s | at most 40 | 14; 7 to 27 | 17 | 29 |
| Reaction wheels in the turns | below 90 | 69; 65 to 72 | 34 at most (read five times a second) | |
| Reaction wheels, last 60 s | at most 29 | 18; 12 to 25 | 11 | 29 |
| Rocking sideways, last 60 s | below 0.153° | 0.09°; 0.07 to 0.22° | 0.06° | 0.153° |
| Rocking front to back, last 60 s | below 0.275° | 0.16°; 0.13 to 0.34° | 0.17° | 0.275° |
| Heading in the forward drive | within 15° | swings by 2.0°; 7.9° at 95 % | not recorded | |
| Each quarter turn | within 5° of 90°, over in less than 30 s | 5 s; 4 to 8 s | 6 to 8 s | |
| Heading in the last 60 s | moves less than 10° | 1.0°; 2.7° at 95 %, 5.1° at most | not recorded; you saw it keep its direction | |
| Longest step | at most 2.0 ms | 1.87 ms (emulated chip) | | |

**What the simulation cannot promise, so look at it first:**

1. **The link.** 95 % of 9600 baud through the real module was never tried. Step 2 reads it lying down; the app steps down by itself.
2. **The heading without a cable.** No run without the cable has a recorded heading yet. The model now gives such a robot no twist of its own; this day's three runs
   are the first measurement of that, in the drives and in the last minute.
3. **The sweeps.** No recording has a wind-up or a sweep. The model says that the tyre holds while the wheels run up, and what a sweep costs; the real floor may say otherwise. It learns the floor in the first turns.
4. **Long drives**: two today, steps 3 and 6. In simulation 2.1.0 was never stopped in one, with a strong motor or a weak one; the heading swings by 4 to 7°, more on a bad floor.

## Step 6: the warm drive: forward for 2 s, straight after the third pattern

The second of the two drives of movement 4; without that yes the day ends after step 5.

- **Warm = straight after a run**: within two minutes of the end of the third pattern (or of step 4, if there are no patterns). No rest, and the robot stays switched on between the two.
- **Only after the three patterns were made** (or left out by step 4), with nothing that moved when it should not have. After a fall or a stop by a rule in step 5: not today.
- Everything else as in step 3: the fast data arriving, no cable, battery at least 23.5 V, the way in front clear; one run of 30 s with "Play the test pattern by
  itself" **off**; stand 10 s, forward held for 2 s, stand to the end; one try; a stop by the firmware or the app is data, not a failure, and the drive is not repeated.

The PC reads the same from this recording as in step 3. Nothing is judged good or bad here.

## Step 7: the comparison

The PC exports the session from the app's Recordings page (runs with fast data come out at 50 rows a second, `source` `fast`), imports it into the data pack, and runs:

```
python docs/research/data-pack/scripts/compare_firmware.py <exported session> docs/research/data-pack/incoming/2026-12-20-a docs/research/data-pack/incoming/2026-12-20-b docs/research/data-pack/incoming/2026-12-20-c --new "open 2.1.0" --pattern 10 60 --out build/bench-day-6/comparison-2.1.0.md
python docs/research/data-pack/scripts/pattern_steps.py <the session folder in incoming> --robots 40 --out build/bench-day-6/steps-2.1.0.md
python firmware/scripts/smoothness.py --real --sim   # finds the new session by itself
```

The three pattern runs only (the two drives of 2 s are left out of the comparison and go to the clean-room session as they are).
The last 60 s of each pattern as a standing run, the wheel peak of its first 10 s with it. The last line says how smooth it was, in the measures of [S30-LOG](S30-LOG.md). **2.1.0 beats 1.0.0** if, in the middle of the three runs, the wheel
peak is below 29, rocking sideways below 0.153°, rocking front to back below 0.275°, and all three starts were good. The runs go to a clean-room session: the twist without a cable (Q56), the tyre in a sweep and the turns are fitted to them next.

## After

- **2.1.0 stays** if the single turn and the three patterns were made and nothing moved that should not have; otherwise **2.0.3 goes back** (a typed yes, its sum above). Which firmware is on
  the robot goes into the ledger. What happened in the two drives of 2 s does not change that.
- You: switch off. The PC: the app's recordings and `build/bench-day-6/` copied, the session into the data pack, ledger and log, with the day's floor, the
  distance to the PC, the link's rate there, and whether B and the beeps were good from the spot.

## Not today

Drives longer than 2 s, a third drive of 2 s, or one without your typed approval of the day (Q58). Balance-point holds. A run with the USB cable in. The command
`30` (save), `32`, `50` (update over Bluetooth): never.
