# Bench day 6

Written in F3, brought up to date in S23 (2026-12-21, clean-room, no robot; [S23-LOG](S23-LOG.md)). **One write, then one test pattern, three times, and one
comparison.** About 15 minutes at the robot once 2.0.2 is on it. The owner's rule for the day: minimal testing; what can be read from data is not asked of the robot.

**What you do on the day:** type the flash approval, and a yes after the checksum was read out; confirm the arming checklist point by point before each run;
hold the robot up and let go, three times. The app does the rest.

Approved on 2026-12-21, no need to ask again: runs of up to 420 s, the app playing the pattern with no key held, the full turn as four quarter turns.
**Not approved by any of that: the write.**

The power switch is the only sure stop. You = the owner, alone at the robot. PC = the bench session.

## What is on trial: open firmware 2.0.2

2.0.0 balanced on bench day 5 but was worse than 1.0.0: wheel peak 40 against 29, rocking 0.27° against 0.15° sideways and 0.56° against 0.28° front to
back, 7 of 17 starts. 2.0.1 was the first answer (F3). S23 found why the model had read the rocking 1.8 times too low, and on the better model 2.0.1 loses to 1.0.0 front
to back (0.33° against 0.27°) and leaves one quarter turn in five unfinished. **2.0.2** is 2.0.1 with a stiffer drive law and faster, closer turns ([CONTROL.md](../CONTROL.md)).
2.0.1 is not written to the robot.

| | Open 2.0.0 | Open 2.0.2 (as 2.0.1) |
|---|---|---|
| The firmware stops at a reaction wheel of | 60 for 1 s, 72 for 0.5 s, 85 at once | **90 for 1 s, 100 for 0.5 s, 110 at once** (CD-22) |
| The app stops at a reaction wheel above | 72 standing, 100 turning | **100**, standing or turning |
| "Bench day" setting (off today) | 50 after 3 s, 60 at once | 90 after 3 s, 100 at once |
| Lean: the firmware's stop, the app's | 15°, 8° | the same |
| Link loss, low battery, Space, Esc, B, a spoken "stop" | | the same |

| File | Bytes | SHA-256 |
|---|---|---|
| 2.0.2 for the whole chip, `build/bench-day-6/open-firmware-2.0.2-whole-chip.bin`, as it comes out of `fill_and_build.py` | 78,472 | `acf50b4627fda758ed9af9e0807db3a3b2ea430aa4f21303d74ab91c9f6a85b0` |
| 2.0.0 (on the robot now), to go back to | | `2f120c54275cbb043b771f1e3a2ea0005c58e72f970ad09250236e0171ac39e1` ([BENCH-DAY-4](BENCH-DAY-4.md)) |

The sum holds for the commit this page is in. Any later change under `firmware/core`, `hal`, `app`, `boot`, `board` or `link` changes it: then the
sum that `fill_and_build.py` prints on the day is the one to read out, after `git diff --stat <this commit> -- firmware` was looked at.

## Before the robot (PC)

- [ ] `python firmware/scripts/fill_and_build.py` says "GO as far as the PC can tell" with the sum above.
- [ ] `python firmware/scripts/test_pattern.py` says ok (the pattern below on 20 simulated robots, 10 s).
- [ ] CI is green on this commit.
- [ ] The app: "Open firmware 2.x" on, supervised verification on, recording on, *Start by itself* off, **"Bench day" off**. On the Drive page, *Turn on the
  spot by*: **"Play the test pattern by itself" on**. That sets the run length to 420 s and counts the three runs.
- [ ] `stm32bc uni record <USB port>` runs for the whole session: 200 readings a second. The cable lies loose on the mat with a metre of slack, as on
  bench day 5.

## Step 1: write 2.0.2

As step 1 and step 2 of [BENCH-DAY-4](BENCH-DAY-4.md), with the file and the sum of this page: switched off, lying, all three wheels free, USB in;
the PC reads the chip, reads out the sum, you type your yes; it writes, reads back, leaves the loader; **do not touch reset or the plug** until the app
no longer says "on trial". Then switch on, hands off for 20 s: nothing moves, the fourth settings page says **2.0.2**, battery at least 23.5 V, longest
step at most 2.0 ms.

Not good (another sum, NO GO, something moves, "on trial" after two minutes): as "When something is not good" in BENCH-DAY-4. Nothing more today.

## Step 2: the test pattern, three times

One hand release starts it. From then on nobody touches the robot or a key until the run is over, but to stop it.
The app plays the pattern by itself and says at each moment which step it is in.

| At, seconds after the hands open | What | Sent by the app |
|---|---|---|
| 0 | **stands 10 s** | nothing |
| 10 | **forward 1 s** | the stick forward for 1 s, then released |
| about 16 | **back 1 s** | the stick back for 1 s, then released |
| about 22 | **90° left** | turn by +90° |
| when that turn is over and both wheels are below 40 | **90° right** | turn by -90° |
| the same, four times | **360° left**, as four quarter turns | turn by +90°, four times |
| when the last is over and both wheels are below 40 | **stands 60 s** | nothing |
| then | the run ends | stop |

- **The full turn is four quarter turns.** The app offers turns of 15°, 45° and 90° only; a single 360° would be a new frame for the app and needs
  its own approval. 2.0.2 itself turns 360° in one (M9: 60 s on the recorded floor).
- **"Over" is the firmware's word**: its flag on settings page 5 goes off when the heading is reached, or after its own time limit (46 s for a
  quarter turn). The app waits for that by itself and refuses a turn while a wheel reads 40 or more. A turn that ran out of time is no fault: the
  next one starts from where it stands.
- **How long**: in simulation 207 s in the middle, 257 s at most.
  Three runs with laying down and arming between them: 15 minutes.
- **What ends it at once**: Space, Esc, B, the red STOP, a spoken "stop", every stop of the app (lean, wheels, battery, a silent robot) and of the firmware. After any of them
  nothing more of the pattern is sent, and the run does not count. A direction key does not stop the robot: it ends the pattern, and you drive.
- **Leave the app's window in front and the Drive page open** while a run goes on: another window in front, or another page, stops the robot, and it falls.
- **The app counts to three** whole runs, then the switch goes off by itself. Losing the link or ending the supervised run turns it off too: switch it on again.
- **Between runs**: lay it down, switch stays on, wheels still. The next run only after the last one's recording was looked at (below).

**Before each run**, read aloud: glasses on; mat on the hard floor, two metres clear, nobody else in the room; cable loose; app says recording,
supervised, "Test pattern" on with 420 s, "Bench day" off; battery at least 23.5 V; you know: open on "GO", step back, never grab it, stand clear of the
reaction wheels; you say "go".

**Stop it yourself** (Space, Esc, B, "stop", then the switch): a lean you do not like, a wheel that howls, more than half a metre from where it
stood, the cable taut.

## What is good, read from each recording before the next run

| | Good | In simulation (60 robots, sensor 8.1 ms late) | 1.0.0 on the robot, 20 December |
|---|---|---|---|
| The run | made the whole pattern, ended by the app's stop | 60 of 60 | |
| Reaction wheels, first 10 s | at most 40 | 19 in the middle, 32 at most | 29 (28 to 30) |
| Reaction wheels in the turns | below 90 | 58 in the middle, 82 at most | |
| Reaction wheels, last 50 s | at most 29 | 21 in the middle, 31 at most | 29 |
| Rocking sideways, last 50 s | below 0.15° | **0.21°** in the middle, 0.39° at most | 0.153° |
| Rocking front to back, last 50 s | below 0.28° | 0.18° in the middle, 0.42° at most | 0.275° |
| Each quarter turn | within 5° of 90° | 359 of 360; 0.7° off in the middle; there after 17 s | |
| The four quarter turns together | within 10° of 360° | 3° off in the middle | |
| Longest step | at most 2.0 ms | | |

**What the simulation cannot promise, so look at it first:**

1. **Rocking sideways.** The model now has slow pushes whose size was set, not explained. With them 2.0.2 rocks a little more sideways than 1.0.0 did. It may lose there.
2. **The heading while it stands.** 2.0.0 drifted by up to 0.35° a second. The model has the way it happens now (the tyre lets go a little as it rolls to and fro), but still shows
   less of it, 0.1° a second, and what twists the robot is not known: perhaps the cable. Watch that the two wheels do not climb together in the first 10 s and the last 60 s.
3. **The drive.** 2.0.0 fell in its one drive (0.8 s forward: the heading swung 17°). 2.0.2's drive law is new. The first forward second is the
   one moment of the pattern that was never good on the robot.

**Front to back only the drive wheel balances.** It has to roll a little to and fro to do it; the reaction wheels can only push sideways and turn.

**A run that ends early** (a fall, a stop by the firmware or by the app): one line on what happened from the recording, then the pattern again;
**at most three tries for each of the three runs** (CoS decision 3 of bench day 5). A refused start (20 to 23) or a start ended in the hands (11) is
no try. If 2.0.2 cannot stand 10 s in three tries: no more runs; 2.0.0 goes back with its sum above and a typed yes of its own.

## Step 3: the comparison

The PC ends `uni record`, exports the session from the app's Recordings page, and runs:

```
python docs/research/data-pack/scripts/compare_firmware.py <exported session> docs/research/data-pack/incoming/2026-12-20-a docs/research/data-pack/incoming/2026-12-20-b docs/research/data-pack/incoming/2026-12-20-c --new "open 2.0.2" --pattern 10 60 --out build/bench-day-6/comparison.md
```

`--pattern 10 60` takes the last 60 s of each pattern as a standing run and the wheel peak of its first 10 s with it, so that 2.0.2 is measured
where 1.0.0 was: standing, with its start. (`open 2.0.2` is the name the app's export gives it in `runs/index.csv`; if it differs, take it from there.) The driving and the turns are not compared (1.0.0 has no such runs); they are read from the table above.

**2.0.2 beats 1.0.0** if, in the middle of the three runs: the wheel peak is below 29, rocking sideways below 0.153°, rocking front to back below
0.275°, and all three starts were good. With three runs of each the tool also says whether the two lie apart or only differ.

## After

- **2.0.2 stays** if the three runs were made and nothing moved that should not have; otherwise 2.0.0 goes back (a typed yes, its sum above).
  Which firmware is on the robot goes into the ledger.
- Still open from bench day 5, each with its own yes, if there is time: the link-loss stop of the open firmware on the robot (CD-19: a run of 10 s,
  the PC closes the connection without a stop; motors off 3.0 s after the last frame, reason 7; it falls, let it).
- You: switch off. The PC: recordings and `build/bench-day-6/` copied, the session into the data pack, ledger and log.
