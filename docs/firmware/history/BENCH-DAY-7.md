# Bench day 7

Written in S25 (2026-12-21, clean-room, no robot; [S25-LOG](S25-LOG.md)). **One write, then the test pattern three times: the first without the USB cable, then
two with it, and one comparison.** About 20 minutes at the robot once 2.0.3 is on it. The owner's rule: minimal testing; what can be read from data is not asked of the robot.

**What you do on the day:** type the flash approval, and a yes after the checksum was read out; confirm the arming checklist point by point before each run;
hold the robot up and let go, three times; pull the USB plug before the first run and put it back before the second. The app does the rest.

Approved on 2026-12-21 and still standing (CLAUDE.md, "Automatic test pattern"): runs of up to 420 s, the app playing its one fixed pattern with no key held after one hand release,
three runs. **Not approved by any of that: the write.** Nothing new is sent: the pattern, its frames and its limits are bench day 6's.

The power switch is the only sure stop. You = the owner, alone at the robot. PC = the bench session.

## What is on trial: open firmware 2.0.3

2.0.2 played the whole pattern three times on bench day 6, but 1.0.0 stood calmer, the heading swung 28 to 35° in the first forward second, right turns took up to 46 s, the heading crept
by up to 49° in a minute, and after the moves it rocked front to back two to four times as much as before them ([BD6-FINDINGS](BD6-FINDINGS.md)). **2.0.3** answers each of those
([CONTROL.md](../CONTROL.md), "2.0.3"):

- the gyro is turned by the 2.2° by which it disagrees with the accelerometer about upright: no false pitch in turns, so the wheel no longer rolls after every turn;
- in a drive and right after it the reaction wheels steer against the turn that rolling gives;
- bursts of 25° at 90 °/s that do not count on the floor to hold the body, and the wheels let down to the side of the next burst; the last burst goes past the target by what the body came back before;
- both balance loops stiffer, the slow parts slower; the drive held to 8 (a 1 s drive is unchanged: it only gets to 6).

| On the model of S25, 64 robots, middle | 1.0.0 on the robot | 2.0.2 on the robot | 2.0.2 simulated | **2.0.3 simulated** |
|---|---|---|---|---|
| Wheel peak, standing (first 30 s; last 60 s of the pattern) | 29 | 36 | 28; 34 | **17; 19** |
| Rocking sideways | 0.153° | 0.19° | 0.119; 0.199° | **0.091; 0.094°** |
| Rocking front to back | 0.275° | 0.37° | 0.231; 0.373° | **0.184; 0.173°** |
| Quarter turn left, right (95 %) | | 17 to 46 s, 27 to 46 s | 20, 46 s (35, 46) | **8, 10 s (16, 19)** |
| Heading in the forward drive | | 28 to 35° | 8° (44) | **5° (11)** |

The simulation is the harder test since S25: it reproduces bench day 6's 2.0.2 (wheel 34 against 36, 0.199° against 0.19°, 0.373° against 0.37°). What it cannot promise is below.

Unchanged from 2.0.2: every stop of the firmware (90 for 1 s, 100 for 0.5 s, 110 at once; 15° of lean; link loss after 3.0 s, seen on the robot) and of the app (100, 8°, battery, a silent robot), the "Bench day" setting (off).

| File | Bytes | SHA-256 |
|---|---|---|
| 2.0.3 for the whole chip, `build/bench-day-6/open-firmware-2.0.3-whole-chip.bin`, as it comes out of `fill_and_build.py` | 79,360 | `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab` |
| 2.0.2 (on the robot now), to go back to | 78,472 | `acf50b4627fda758ed9af9e0807db3a3b2ea430aa4f21303d74ab91c9f6a85b0` ([BENCH-DAY-6](BENCH-DAY-6.md)) |

The sum holds for the commit this page is in. Any later change under `firmware/core`, `hal`, `app`, `boot`, `board` or `link` changes it: then the
sum that `fill_and_build.py` prints on the day is the one to read out, after `git diff --stat <this commit> -- firmware` was looked at. (`fill_and_build.py` still writes to `build/bench-day-6/`.)

## Before the robot (PC)

- [ ] `python firmware/scripts/fill_and_build.py` says "GO as far as the PC can tell" with the sum above.
- [ ] `python firmware/scripts/test_pattern.py` says ok (the pattern on 20 simulated robots).
- [ ] CI is green on this commit.
- [ ] The app: "Open firmware 2.x" on, supervised verification on, recording on, *Start by itself* off, **"Bench day" off**. On the Drive page, *Turn on the
  spot by*: **"Play the test pattern by itself" on** (420 s, three runs).
- [ ] `stm32bc uni record <USB port>` runs for the session, for the two runs with the cable.

## Step 1: write 2.0.3

As step 1 and step 2 of [BENCH-DAY-4](BENCH-DAY-4.md), with the file and the sum of this page: switched off, lying, all three wheels free, USB in;
the PC reads the chip, reads out the sum, you type your yes; it writes, reads back, leaves the loader; **do not touch reset or the plug** until the app
no longer says "on trial". Then switch on, hands off for 20 s: nothing moves, the fourth settings page says **2.0.3**, battery at least 23.5 V, longest
step at most 2.0 ms. **The first three settings pages read 720 900 600 100 10, 620 560 200 250 300 and 60 20 10 90 25** (the app knows them; it warns if not).

Not good (another sum, NO GO, something moves, "on trial" after two minutes, other gains): as "When something is not good" in BENCH-DAY-4. Nothing more today.

## Step 2: the test pattern, three times

The same pattern, the same rules as on bench day 6 ([BENCH-DAY-6](BENCH-DAY-6.md), step 2): one hand release starts it; stand 10 s, forward 1 s, back 1 s, 90° left, 90° right,
four quarter turns left, stand 60 s; Space, Esc, B, STOP, a spoken "stop" and every stop of the app and the firmware end it at once, and then nothing more of it is sent.
The app counts to three whole runs. At most three tries for each run; a refused start or a start ended in the hands is no try.

| Run | USB cable | Why |
|---|---|---|
| **1** | **out**: switched off, pull the plug at the robot, coil the cable away from the mat; switch on | The one thing bench day 6 could not tell: is the twist that turns the robot (+10 to +40 °/s², and one that wanders) the cable or the tyre? (Q56) |
| 2 | in, loose on the mat with a metre of slack, as on bench day 6 | the same as bench day 6, for the comparison |
| 3 | in, as run 2 | |

- **Without the cable there is no 200 Hz recording**: the app's own recording of run 1 is enough (heading, turn times, wheels, rocking, at the rate the app reads them).
- **Plug the cable in or out only with the switch off.** After a plug was pulled with the robot on, on bench day 6, it stayed silent on both links until it was switched off.
  Switch off, change the plug, switch on, wait for the app to read 2.0.3 again.
- **Watch first, and stop it yourself if you do not like it**: the first forward second (2.0.2's heading swung there), the right turn (2.0.2: up to 46 s), and the 60 s at the end (creep).
  2.0.3's turns are quicker: a burst is 25°, and the robot turns by up to 90 °/s for a moment. Stand clear of the reaction wheels.

**Before each run**, read aloud: glasses on; mat on the hard floor, two metres clear, nobody else in the room; cable as the table says; app says recording,
supervised, "Test pattern" on with 420 s, "Bench day" off; battery at least 23.5 V; you know: open on "GO", step back, never grab it, stand clear of the
reaction wheels; you say "go".

## What is good, read from each recording before the next run

| | Good | 2.0.3 in simulation (middle, 95 %) | 2.0.2 on the robot, bench day 6 | 1.0.0 on the robot |
|---|---|---|---|---|
| The run | made the whole pattern, ended by the app's stop | 200 of 200 | 3 of 3 | |
| Reaction wheels, first 10 s | at most 40 | 18, 29 | 12 to 22 | 29 |
| Reaction wheels in the turns | below 90 | 72, 80 | 87 at most | |
| Reaction wheels, last 50 s | at most 29 | 20, 37 | 32, 46 | 29 |
| Rocking sideways, last 50 s | below 0.153° | 0.13°, 0.36° | 0.12°, 0.23° | 0.153° |
| Rocking front to back, last 50 s | below 0.275° | 0.18°, 0.29° | 0.36°, 0.70° | 0.275° |
| Heading in the forward drive | within 15° | 4.5°, 10° | 28°, 35°, 1° | |
| Each quarter turn | within 5° of 90°, over in less than 30 s | 1200 of 1200; 11 s, 17 s | 6 to 46 s | |
| Heading in the last 60 s | moves less than 10° | 1.2°, 3.2° | 7°, 49° | |
| Longest step | at most 2.0 ms | | 1.48 ms | |

**What the simulation cannot promise, so look at it first:**

1. **The first forward second.** The model got the swing there only after bench day 6 showed it. 2.0.3 steers against it; whether the real push is the one fitted is this day's question.
2. **The turns' speed.** 2.0.3's bursts are larger and faster than anything recorded so far. A floor that grips more than the fit costs time, not safety: the reaction-wheel limits are the same.
3. **The cable.** If run 1 (without it) shows no creep and no swing and runs 2 and 3 do, the cable was it, and the model's twist belongs to the cable, not the robot.
4. **Long drives**: none today. The model says a drive held for 2 s or more ends badly once in about 80 (question Q58); a 1 s drive never did, in 2400 simulated.

## Step 3: the comparison

The PC ends `uni record`, exports the session from the app's Recordings page, and runs:

```
python docs/research/data-pack/scripts/compare_firmware.py <exported session> docs/research/data-pack/incoming/2026-12-20-a docs/research/data-pack/incoming/2026-12-20-b docs/research/data-pack/incoming/2026-12-20-c --new "open 2.0.3" --pattern 10 60 --out build/bench-day-6/comparison-2.0.3.md
python docs/research/data-pack/scripts/pattern_steps.py <the session folder in incoming> --robots 40 --out build/bench-day-6/steps-2.0.3.md
```

As on bench day 6: the last 60 s of each pattern as a standing run, the wheel peak of its first 10 s with it. **2.0.3 beats 1.0.0** if, in the middle of the three runs, the wheel peak is below 29, rocking sideways below 0.153°,
rocking front to back below 0.275°, and all three starts were good. Run 1 against runs 2 and 3 tells about the cable: heading in the drives, the time of the right turn, the creep at the end.

## After

- **2.0.3 stays** if the three runs were made and nothing moved that should not have; otherwise **2.0.2 goes back** (a typed yes, its sum above). Which firmware is on the robot goes into the ledger.
- You: switch off. The PC: recordings and `build/bench-day-6/` copied, the session into the data pack, ledger and log.
