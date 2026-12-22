# Bench day 8

Written in F4 (2026-12-21, clean-room, no robot; [F4-LOG](F4-LOG.md)); changed in S26 (2026-12-22, CoS decisions for the owner: the fast data is switched on, and
two forward drives of 2 s are added as step 4). **One write over USB, the plug out, then the test pattern three times without the cable, recorded over Bluetooth;
after the three patterns two forward drives of 2 s, one warm and one cold, if you approve them on the day.** About 20 minutes at the robot once 2.0.4 is on it,
then the two drives with a rest between them. The owner's rule: minimal testing; what can be read from data is not asked of the robot.
**No balance-point holds**: the balance point is a fixed property of the robot, the app keeps the stored one.

**What you do on the day:** type the flash approval, and a yes after the checksum was read out; pull the USB plug with the switch off; confirm the arming checklist
point by point before each run; hold the robot up and let go, three times. The app does the rest. For step 4: type your approval of the two drives, and hold it
up and let go twice more.

Approved and still standing (CLAUDE.md): the automatic test pattern (2026-12-21: runs of up to 420 s, the app playing its one fixed pattern with no key held after one
hand release, three runs), and runs without the USB cable. **Not approved by any of that: the write**, which needs your approval on the day, **and the two drives
of 2 s** (step 4), which need their own typed approval on the day.

**One thing is new: the fast data, and it is switched on today** (Q62 in [QUESTIONS](../../firmware/QUESTIONS.md); CoS decision for the owner, 2026-12-22: no new
frame, the link stays at 9600 baud, the app steps down to 25 a second by itself, the switch goes on for this day). With the experimental switch
"Fast data without the cable" on, the app sends the approved "show page 5" (`60`) twice within a second while armed, and the released stick once a second while armed
and not started; firmware 2.0.4 then sends 50 small frames a second beside its status line. If the link does not carry it the day still works, as
run 1 of bench day 7 did: five lines a second, no heading.

The power switch is the only sure stop. You = the owner, alone at the robot. PC = the bench session.

## What is on trial: open firmware 2.0.4

**2.0.4 is 2.0.3's control law, unchanged, and the fast data.** On 20 simulated robots playing the pattern (647,818 control steps) its three motor commands are
2.0.3's in every step, and switching the fast data on changes none of them (F4-LOG, CD-39). So these three runs count for 2.0.3's law, and bench day 7's run without
the cable counts with them.

- **Fast data** ([02-protocol](../firmware-spec/02-protocol.md), PR-19 to PR-21): frames of 13 bytes with a checksum, 50 a second: both angles, the heading, the three
  wheel speeds and the three motor commands as means over the four control steps of a frame; once a second the step count, mode, stop reason, battery, balance point
  and how many sensor readings came late. The status line goes first and whole, five times a second, and every stop rule of the app reads only that. It ends by itself on a page turn,
  on `61`, after 3 s without a frame from the app, and at a reset.
- On the emulated chip: 50.0 frames and 913 bytes a second, 95 % of what 9600 baud carries, none lost in 10 s; at 25 a second 61 %. The longest control step with it:
  1.72 ms of 2.0. **The real Bluetooth module at 95 % is not proven**: that is this day's first reading. If the link does not carry it, the app goes down to 25 a
  second and then switches it off by itself; none of that stops a run, disarms or blocks a start.
- The app (rebuilt from this commit): shows the heading, records every frame, exports such a run at 50 rows a second (`source` `fast`), keeps the balance point without
  a time limit, and counts a turn of the pattern only if the robot made it.

| What the simulation says, 40 bench robots without a cable, middle (5 to 95 %) | 1.0.0 on the robot | 2.0.3 on the robot, no cable (bench day 7, one run) | **2.0.4 simulated, no cable** |
|---|---|---|---|
| Wheel peak, last 60 s of the pattern | 29 | 11 | **14 (9 to 19)** |
| Rocking sideways | 0.153° | 0.06° | **0.10° (0.07 to 0.23)** |
| Rocking front to back | 0.275° | 0.17° | **0.17° (0.14 to 0.33)** |
| Quarter turn | | 6 to 8 s | **9 s (7 to 14)** |

The model's twist was fitted again in F4 with cable and robot apart ([twist.md](../research/data-pack/results/twist.md)): the steady twist and the one that wandered
were the cable's. A robot without a cable has neither in the model now, and the one real run agrees.

Unchanged from 2.0.3: every stop of the firmware (90 for 1 s, 100 for 0.5 s, 110 at once; 15° of lean; link loss after 3.0 s, seen on the robot) and of the app
(100, 8°, battery, a silent robot), the gains, the "Bench day" setting (off).

| File | Bytes | SHA-256 |
|---|---|---|
| 2.0.4 for the whole chip, `build/bench-day-6/open-firmware-2.0.4-whole-chip.bin`, as it comes out of `fill_and_build.py` | 81,024 | `c8705674537bc05fbaa31d6115703768aa82c9d1dcd25e37c8c7ee4208853d3e` |
| 2.0.3 (on the robot now), to go back to | 79,360 | `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab` ([BENCH-DAY-7](BENCH-DAY-7.md)) |

The sum holds for the commit this page is in. Any later change under `firmware/core`, `hal`, `app`, `boot`, `board` or `link` changes it: then the sum that
`fill_and_build.py` prints on the day is the one to read out, after `git diff --stat <this commit> -- firmware` was looked at. (`fill_and_build.py` still writes to
`build/bench-day-6/`.)

## Before the robot (PC)

- [ ] `python firmware/scripts/fill_and_build.py` says "GO as far as the PC can tell" with the sum above.
- [ ] `python firmware/scripts/test_pattern.py` and `python firmware/scripts/test_fast_data.py --runs 6` say ok.
- [ ] CI is green on this commit, but for the soak (red since S25, Q58: drives of 2 s; today's two are step 4).
- [ ] The app is built from this commit (`.\build.ps1 -Test`).
- [ ] The app's settings: "Open firmware 2.x" on, **"Fast data without the cable" on** (the CoS decision above; it cannot be changed while armed), supervised
  verification on, recording on, *Start by itself* off, "Bench day" off. On the Drive page, *Turn on the spot by*: "Play the test pattern by itself" on (420 s, three runs).
- [ ] No `uni record`: there is no cable in a run.
- [ ] For step 4, in the simulator: a run of 30 s in which the app's own forward control is held for 2 s and let go, and the recording shows one drive of 2 s.
  If the app cannot hold a drive that long as it is, step 4 is not made today: nothing in the app is changed for it on the day.

## Step 1: write 2.0.4, then the plug out

As step 1 of [BENCH-DAY-7](BENCH-DAY-7.md), with the file and the sum of this page: switched off, lying, all three wheels free, USB in; the PC reads the chip, reads
out the sum, you type your yes; it writes, reads back, leaves the loader; **do not touch reset or the plug** until the app no longer says "on trial". Then switch on,
hands off for 20 s: nothing moves, the fourth settings page says **2.0.4**, battery at least 23.5 V, longest step at most 2.0 ms. The first three settings pages read
720 900 600 100 10, 620 560 200 250 300 and 60 20 10 90 25, as with 2.0.3.

**Then: switch off, pull the plug at the robot, coil the cable away from the mat, switch on**, and wait for the app to read 2.0.4 again over Bluetooth. The plug is
changed only with the switch off, and it stays out for the rest of the day.

Not good (another sum, NO GO, something moves, "on trial" after two minutes, other gains): as "When something is not good" in BENCH-DAY-4. Nothing more today.

## Step 2: the link, lying down, before the first run

Robot lying on its side, wheels free, hands off. Arm it as for a run (the checklist, point by point; *Start by itself* is off, so nothing starts). The app asks for
the fast data only while armed.

| Within 10 s of arming | Good | If not |
|---|---|---|
| Journal | "Fast data arrives" | "Fast data: given up for this arming": the firmware did not answer. Disarm, check that page 4 says 2.0.4 and both switches are on, arm once more |
| Dashboard and Telemetry page | "Heading 0.0°" or near it, and it follows when you turn the lying robot by hand | |
| Telemetry page, the tip on the heading, after 20 s | "Fast data: 50 of 50 a second arrive", at most 4 in 100 lost or damaged | "down to 25 a second": good enough, go on with 25. "switched off, the link does not carry it": go on without; the runs are recorded as on bench day 7, and the heading stays open |
| The status line | five a second as always, battery and angles alive, no "garbled" in the journal | more than one garbled line in the 20 s: switch "Fast data without the cable" off (disarmed), go on without, and say so in the notes |
| Firmware page, longest step | at most 2.0 ms | above: nothing more today |

Disarm. Write the rate and the counts into the day's notes: **this is the Bluetooth data rate reached on the real link.**

## Step 3: the test pattern, three times, no cable

The same pattern, the same rules as on bench days 6 and 7: one hand release starts it; stand 10 s, forward 1 s, back 1 s, 90° left, 90° right, four quarter turns
left, stand 60 s; Space, Esc, B, STOP, a spoken "stop" and every stop of the app and the firmware end it at once, and then nothing more of it is sent. The app counts
to three whole runs. At most three tries for each run; a refused start or a start ended in the hands is no try.

- **In the pattern, drives of 1 s only** (the pattern's own), and no drive is held longer by hand in these three runs. The two drives of 2 s (question Q58)
  come after them, in step 4, and only there.
- **No balance-point hold** before or between the runs. If the app asks for one, stop and tell the PC: it should not.
- **Watch first, and stop it yourself if you do not like it**: the first forward second, the turns (a burst is 25°, up to 90 °/s for a moment), the 60 s at the end.
  Stand clear of the reaction wheels. If anything moves that should not: let it fall, switch off.

**Before each run**, read aloud: glasses on; mat on the hard floor, two metres clear, nobody else in the room; **the USB cable out and away from the mat**; app says
recording, supervised, "Test pattern" on with 420 s, "Bench day" off; battery at least 23.5 V; you know: open on "GO", step back, never grab it, stand clear of the
reaction wheels; you say "go".

## What is good, read from each recording before the next run

| | Good | 2.0.4 in simulation, no cable (middle; 5 to 95 %) | 2.0.3 on the robot, no cable | 1.0.0 on the robot |
|---|---|---|---|---|
| The run | made the whole pattern, ended by the app's stop | 40 of 40 | 1 of 1 | |
| Fast data in the run | at least 96 of 100 frames | none lost (emulated chip) | none (2.0.3 has none) | |
| Reaction wheels, first 10 s | at most 40 | 15; 6 to 29 | 17 | 29 |
| Reaction wheels in the turns | below 90 | 43; 38 to 54 | 34 at most (read five times a second) | |
| Reaction wheels, last 60 s | at most 29 | 14; 9 to 19 | 11 | 29 |
| Rocking sideways, last 60 s | below 0.153° | 0.10°; 0.07 to 0.23° | 0.06° | 0.153° |
| Rocking front to back, last 60 s | below 0.275° | 0.17°; 0.14 to 0.33° | 0.17° | 0.275° |
| Heading in the forward drive | within 15° | swings by 4.6°; 8.9° at 95 %, 17.5° at most | not recorded | |
| Each quarter turn | within 5° of 90°, over in less than 30 s | 9 s; 7 to 14 s | 6 to 8 s | |
| Heading in the last 60 s | moves less than 10° | 1.1°; 2.8° at 95 %, 3.2° at most | not recorded; you saw it keep its direction | |
| Longest step | at most 2.0 ms | 1.72 ms (emulated chip) | | |

**What the simulation cannot promise, so look at it first:**

1. **The link.** 95 % of 9600 baud through the real module was never tried. Step 2 reads it lying down; the app steps down by itself.
2. **The heading without a cable.** No run without the cable has a recorded heading yet. The model now gives such a robot no twist of its own; this day's three runs
   are the first measurement of that, in the drives and in the last minute.
3. **The turns' time.** The one real run turned in 6 to 8 s where the model says 9: the real floor holds the body less in a turn than the fit, or the model is too careful.
4. **Long drives**: two today, in step 4, and they are there to be measured. The cause of Q58 is known since F4 (a warm drive motor answers more weakly, and the
   law cannot tell); its remedy is not in 2.0.4. In simulation a drive of 2 s ends in a stop by the firmware about once in 80.

## Step 4: two forward drives of 2 s, one warm, one cold (only with your typed approval on the day)

Planned by a CoS decision for the owner (2026-12-22). **It is not approved by that**: before the first of them you type, in the bench session, that you approve two
forward drives of 2 s today. The PC logs your words with the time. Without them the day ends after step 3, and that is a whole day.

What it is for (Q58, [F4-LOG](F4-LOG.md)): no recording has a drive longer than 1.1 s. These two show whether the real wheel runs past the 8 it is asked for, and how
much more weakly the warm drive motor answers than the cold one. They change nothing in the firmware today.

- **Only after the three patterns were made**, with nothing that moved when it should not have. After a fall or a stop by a rule in step 3: not today.
- **Only with the fast data arriving** (step 2 and the three runs: 50 or 25 a second). Without it a recording has five lines a second and no motor command, and does
  not show what Q58 asks: then the drives are not made. *(This session's reading of "recorded"; the owner may decide otherwise on the day.)*
- **No cable**, as all day. Battery at least 23.5 V before each. The same mat on the hard floor; it rolls further than in the pattern, so the two metres in front of
  the robot are clear, and you stand beside its way, not in it.
- **Each drive is one run**: run limit 30 s, "Play the test pattern by itself" **off**. Armed by the checklist, started by one hand release as always. It stands for
  10 s; then forward is held for 2 s through the app's own forward control and let go (no new frame: the approved forward direction, sent again while it is held, as a
  held key is); it stands until the 30 s end the run. One drive in a run, forward only, no turn, nothing else sent.
- **Warm = straight after a run**: the first drive follows the third pattern at once (within two minutes of its end).
- **Cold = after a rest**: then switch off and let the robot rest for at least 30 minutes; then the second drive. How long the drive motor takes to cool is not
  known: the 30 minutes are assumed, and the PC writes the real length of the rest into the notes.
- **One try each.** A start refused, or ended in the hands, is no try.
- **A stop by the firmware in such a drive is data, not a failure**: it does not count against 2.0.4, and the recording of it is what was wanted. Let it fall, switch
  off, tell the PC what you saw. The drive is not repeated to "get a good one". The same holds for a stop by the app.
- Space, Esc, B, STOP, a spoken "stop" and the power switch stop it as always. Stop it yourself if it runs towards anything.

The PC reads from each recording, before the next: the drive wheel's speed against the 8 asked for, the drive motor's command, the lean front to back, how far it
went, and how the run ended. Nothing is judged good or bad here.

## Step 5: the comparison

The PC exports the session from the app's Recordings page (runs with fast data come out at 50 rows a second, `source` `fast`), imports it into the data pack, and runs:

```
python docs/research/data-pack/scripts/compare_firmware.py <exported session> docs/research/data-pack/incoming/2026-12-20-a docs/research/data-pack/incoming/2026-12-20-b docs/research/data-pack/incoming/2026-12-20-c --new "open 2.0.4" --pattern 10 60 --out build/bench-day-6/comparison-2.0.4.md
python docs/research/data-pack/scripts/pattern_steps.py <the session folder in incoming> --robots 40 --out build/bench-day-6/steps-2.0.4.md
```

The three pattern runs only (step 4's two drives are left out of the comparison and go to the clean-room session as they are).
The last 60 s of each pattern as a standing run, the wheel peak of its first 10 s with it. **2.0.3's law beats 1.0.0** if, in the middle of the three runs, the wheel
peak is below 29, rocking sideways below 0.153°, rocking front to back below 0.275°, and all three starts were good. The runs' heading goes to a clean-room session:
it is what the twist without a cable (Q56) and the turns are fitted to next.

## After

- **2.0.4 stays** if the three runs were made and nothing moved that should not have; otherwise **2.0.3 goes back** (a typed yes, its sum above). Which firmware is on
  the robot goes into the ledger. What happened in step 4's two drives does not change that.
- You: switch off. The PC: the app's recordings and `build/bench-day-6/` copied, the session into the data pack, ledger and log.

## Not today

Drives longer than 2 s, a third drive of 2 s, or one without your typed approval of the day (Q58). Balance-point holds. A run with the USB cable in. The command
`30` (save), `32`, `50` (update over Bluetooth): never.
