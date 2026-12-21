# Bench day 6

Written in F3 (2026-12-20, clean-room, no robot; [F3-LOG](F3-LOG.md)). **One write, then one test pattern, three times, and one comparison.** About
15 minutes at the robot once 2.0.1 is on it. The owner's rule for the day: minimal testing; what can be read from data is not asked of the robot.

**Nothing here is approved by being written here.** Three things need the owner's word on the day, typed in the session:

1. **The flash approval** for the day, and a yes for the write of 2.0.1 after its checksum was read out (as on bench days 4 and 5).
2. **A run of up to 420 s.** The ledger forbids unicycle runs over 120 s without a written plan and the owner's approval. This page is the plan; the
   pattern below does not fit into 120 s (it stands 70 s by itself, and turns one and a half times round). The app and the toolkit offer 420 s since F3;
   it is used only for this pattern.
3. **The arming checklist**, point by point, before each of the three runs.

The power switch is the only sure stop. You = the owner, alone at the robot. PC = the bench session.

## What is on trial: open firmware 2.0.1

2.0.0 balanced on bench day 5 but was worse than 1.0.0: wheel peak 40 against 29, rocking 0.27° against 0.15° sideways and 0.56° against 0.28° front to
back, 7 of 17 starts. 2.0.1 is the answer from the recordings of 19 and 20 December alone ([F3-LOG](F3-LOG.md)): the model fitted again, the wheel limits
from what the motors can do, the laws retuned.

| | Open 2.0.0 | Open 2.0.1 |
|---|---|---|
| The firmware stops at a reaction wheel of | 60 for 1 s, 72 for 0.5 s, 85 at once | **90 for 1 s, 100 for 0.5 s, 110 at once** (CD-22) |
| The app stops at a reaction wheel above | 72 standing, 100 turning | **100**, standing or turning |
| "Bench day" setting (off today) | 50 after 3 s, 60 at once | 90 after 3 s, 100 at once |
| Lean: the firmware's stop, the app's | 15°, 8° | the same |
| Link loss, low battery, Space, Esc, B, a spoken "stop" | | the same |

| File | Bytes | SHA-256 |
|---|---|---|
| 2.0.1 for the whole chip, `build/bench-day-6/open-firmware-2.0.1-whole-chip.bin`, as it comes out of `fill_and_build.py` | 78,428 | `26755abcf1336599588e19d0a29d2b728ddc87390deca914c0f918edb1acd4a1` |
| 2.0.0 (on the robot now), to go back to | | `2f120c54275cbb043b771f1e3a2ea0005c58e72f970ad09250236e0171ac39e1` ([BENCH-DAY-4](BENCH-DAY-4.md)) |

The sum holds for the commit this page is in. Any later change under `firmware/core`, `hal`, `app`, `boot`, `board` or `link` changes it: then the
sum that `fill_and_build.py` prints on the day is the one to read out, after `git diff --stat <this commit> -- firmware` was looked at.

## Before the robot (PC)

- [ ] `python firmware/scripts/fill_and_build.py` says "GO as far as the PC can tell" with the sum above.
- [ ] `python firmware/scripts/test_pattern.py` says ok (the pattern below on 20 simulated robots, 10 s).
- [ ] CI is green on this commit.
- [ ] The app: "Open firmware 2.x" on, supervised verification on, recording on, *Start by itself* off, **"Bench day" off**, run length **420 s**.
- [ ] `stm32bc uni record <USB port>` runs for the whole session: 200 readings a second. The cable lies loose on the mat with a metre of slack, as on
  bench day 5.

## Step 1: write 2.0.1

As step 1 and step 2 of [BENCH-DAY-4](BENCH-DAY-4.md), with the file and the sum of this page: switched off, lying, all three wheels free, USB in;
the PC reads the chip, reads out the sum, you type your yes; it writes, reads back, leaves the loader; **do not touch reset or the plug** until the app
no longer says "on trial". Then switch on, hands off for 20 s: nothing moves, the fourth settings page says **2.0.1**, battery at least 23.5 V, longest
step at most 2.0 ms.

Not good (another sum, NO GO, something moves, "on trial" after two minutes): as "When something is not good" in BENCH-DAY-4. Nothing more today.

## Step 2: the test pattern, three times

One hand release starts it. From then on nobody touches the robot or a key until the run is over, but to stop it.

| At, seconds after the hands open | What | Sent by the PC through the app |
|---|---|---|
| 0 | **stands 10 s** | nothing |
| 10 | **forward 1 s** | the stick forward for 1 s, then released |
| 16 | **back 1 s** | the stick back for 1 s, then released |
| 22 | **90° left** | turn by +90° |
| when that turn is over and both wheels are below 40 | **90° right** | turn by -90° |
| the same, four times | **360° left**, as four quarter turns | turn by +90°, four times |
| when the last is over and both wheels are below 40 | **stands 60 s** | nothing |
| then | the run ends | stop |

- **The full turn is four quarter turns.** The app offers turns of 15°, 45° and 90° only; a single 360° would be a new frame for the app and needs
  its own approval. 2.0.1 itself turns 360° in one (M9: 73 s on the recorded floor).
- **"Over" is the firmware's word**: its flag on settings page 5 goes off when the heading is reached, or after its own time limit (46 s for a
  quarter turn). The app waits for that by itself and refuses a turn while a wheel reads 40 or more. A turn that ran out of time is no fault: the
  next one starts from where it stands.
- **How long**: on the recorded floor about 200 s; in simulation, on floors that hold up to twice as much, 258 s in the middle and 406 s at most.
  Three runs with laying down and arming between them: 15 minutes.
- **The app has no sequencer of its own in this repository.** The PC plays the table through the app's own controls, as it played the data runs of
  bench day 5 (forward 0.8 s at 5 s, back at 12 s, the quarter turns). Every frame is one the app already sends in a supervised run: the stick's
  directions, released, turn by ±90°, stop. If the bench session cannot time them itself, it says each line of the table aloud and you press it on
  the controller; the times need not be exact.
- **Between runs**: lay it down, switch stays on, wheels still. The next run only after the last one's recording was looked at (below).

**Before each run**, read aloud: glasses on; mat on the hard floor, two metres clear, nobody else in the room; cable loose; app says recording,
supervised, run length 420 s, "Bench day" off; battery at least 23.5 V; you know: open on "GO", step back, never grab it, stand clear of the
reaction wheels; you say "go".

**Stop it yourself** (Space, Esc, B, "stop", then the switch): a lean you do not like, a wheel that howls, more than half a metre from where it
stood, the cable taut.

## What is good, read from each recording before the next run

| | Good | In simulation (60 robots, sensor 8.1 ms late) | 1.0.0 on the robot, 20 December |
|---|---|---|---|
| The run | made the whole pattern, ended by the PC's stop | 60 of 60 | |
| Reaction wheels, first 10 s | at most 40 | 14 in the middle, 27 at most | 29 (28 to 30) |
| Reaction wheels in the turns | below 90 | 71 in the middle, 80 at most | |
| Reaction wheels, last 50 s | at most 29 | 13 in the middle, 20 at most | 29 |
| Rocking sideways, last 50 s | below 0.15° | 0.10° in the middle, 0.33° at most | 0.153° |
| Rocking front to back, last 50 s | below 0.28° | 0.19° in the middle, 0.36° at most | 0.275° |
| Each quarter turn | within 5° of 90° | 349 of 360; 0.5° off in the middle | |
| Longest step | at most 2.0 ms | | |

**What the simulation cannot promise, so look at it first:**

1. **Rocking front to back.** The model read 2.0.0's rocking 1.8 times too low (0.31° where the robot showed 0.56°). If it reads 2.0.1 as badly,
   2.0.1 rocks 0.35 to 0.45° front to back and loses to 1.0.0 there while it wins on the wheels and sideways.
2. **The heading while it stands.** 2.0.0 drifted by 0.35° a second on the robot; nothing in the model does that. 2.0.1's hold is softer and lets
   the wheels down between its bursts; watch that the two wheels do not climb together in the first 10 s and the last 60 s.
3. **The drive.** 2.0.0 fell in its one drive (0.8 s forward: the heading swung 17°). 2.0.1's drive law is new. The first forward second is the
   one moment of the pattern that was never good on the robot.

**A run that ends early** (a fall, a stop by the firmware or by the app): one line on what happened from the recording, then the pattern again;
**at most three tries for each of the three runs** (CoS decision 3 of bench day 5). A refused start (20 to 23) or a start ended in the hands (11) is
no try. If 2.0.1 cannot stand 10 s in three tries: no more runs; 2.0.0 goes back with its sum above and a typed yes of its own.

## Step 3: the comparison

The PC ends `uni record`, exports the session from the app's Recordings page, and runs:

```
python docs/research/data-pack/scripts/compare_firmware.py <exported session> docs/research/data-pack/incoming/2026-12-20-a docs/research/data-pack/incoming/2026-12-20-b docs/research/data-pack/incoming/2026-12-20-c --new "open 2.0.1" --pattern 10 60 --out build/bench-day-6/comparison.md
```

`--pattern 10 60` takes the last 60 s of each pattern as a standing run and the wheel peak of its first 10 s with it, so that 2.0.1 is measured
where 1.0.0 was: standing, with its start. (`open 2.0.1` is the name the app's export gives it in `runs/index.csv`; if it differs, take it from there.) The driving and the turns are not compared (1.0.0 has no such runs); they are read from the table above.

**2.0.1 beats 1.0.0** if, in the middle of the three runs: the wheel peak is below 29, rocking sideways below 0.153°, rocking front to back below
0.275°, and all three starts were good. With three runs of each the tool also says whether the two lie apart or only differ.

## After

- **2.0.1 stays** if the three runs were made and nothing moved that should not have; otherwise 2.0.0 goes back (a typed yes, its sum above).
  Which firmware is on the robot goes into the ledger; the two sentences in `.claude/CLAUDE.md` about it are the owner's to change (CD-20).
- Still open from bench day 5, each with its own yes, if there is time: the link-loss stop of the open firmware on the robot (CD-19: a run of 10 s,
  the PC closes the connection without a stop; motors off 3.0 s after the last frame, reason 7; it falls, let it).
- You: switch off. The PC: recordings and `build/bench-day-6/` copied, the session into the data pack, ledger and log.
