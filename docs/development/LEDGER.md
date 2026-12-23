# Ledger: Dual-Reaction-Wheel Unicycle Robot

State, next step, limits. **At most about 150 lines: overwrite, do not append.** What is no longer current goes to [history](history/README.md), what was learnt to the [development log](development-log.md).
Last update: 2026-12-23, session F5. The ledger as it stood until 2026-12-22, word for word, with every session's section (4a to 4w): [LEDGER-2026-12-22](history/LEDGER-2026-12-22.md).

## 1. State now

| | |
|---|---|
| **Unicycle** | Switched off. **Open firmware 2.0.3 is on it and stays until bench day 8** (79,360 bytes, SHA-256 `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab`). It played the test pattern three times out of three on bench day 7 |
| **Next firmware** | **2.1.1: 2.1.0 after its review (F5), never on the robot.** 91,128 bytes, SHA-256 `9e0630bda84bc7b962d1e4a84d54effd1e354f770b9de22cd7aceb0944c3f98d`, from `firmware/scripts/fill_and_build.py`. One fault repaired (a wind-up backwards after a sweep cut short), steering in a drive up to 62 (Q63), a little more room for the wheels in a sweep, and a frame that tells what the control law learned and wants. [F5 log](../firmware/F5-LOG.md) |
| **2.1.0** and **2.0.4**, kept as they are | 2.1.0: 89,360 bytes, `6d86e3fa4a9a0142c1ee5c659ce54435920c9bf0a23b796e2f839101bccb8d91`, commit `82bb1d3`: not to be written, its fault shows in one turn in four. 2.0.4: 81,024 bytes, `c8705674537bc05fbaa31d6115703768aa82c9d1dcd25e37c8c7ee4208853d3e`, commit `5199d94`: 2.0.3's law with fast data. **The way back is 2.0.3** |
| **App** | 0.6.2 released. On `main`, not released: the pages of 0.7.0, the wheel drawing, the end beep, replay on the Robot page, fast data with the law frame, four experimental settings and the data day's pattern (all off by default) |
| **Bike** | Works with the app as it was in 0.3.0; later versions have not run on it. Battery and charger need a check |
| **Demo page** | <https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>, published from `main` when its checks pass. Any firmware from 2.0.0 on, two side by side, and six real runs |

- **The robot's front** (owner, 2026-12-22): the control board is at the **back**, the belt on the **left**, reaction wheel A in front and B behind. At rest it lies **on its back** (pitch about -95°); the safety texts say so since F5. Bench day 8's first drive is the last check.
- **Runs are made without the USB cable** (it caused most of the twist), on the same spot of a larger hard floor, the controller in the owner's hand; B is the stop there. **The balance point is a fixed property of the robot**: no holds.
- **Two modes**: `claude` = clean-room, the only one that may change `firmware/`; `.\bench.ps1` = bench mode, with the owner's private folder. [Rules](../firmware-spec/CLEANROOM.md).
- **Tests**: 1197 C#, 619 Python. CI runs on every push, the long firmware campaign every night.

## 2. Next, in this order

1. **Bench day 8, the data day** ([plan](../firmware/BENCH-DAY-8.md), [approvals](../firmware/APPROVALS-DAY-8.md), [what it measures](../firmware/DATA-DAY.md); the owner at the robot, about 70 minutes): write 2.1.1; plug out; the link, B and the beeps lying down;
   one first turn; the data day's pattern three times; the old pattern once. He can stop after any run. A bad turn or a stop by a rule is data; the day ends only if something moved that should not have, or a stop did not stop.
2. **Tonight, unattended: the clean-room session on its data** (Opus; start prompt below): fit the model to the new runs, judged by Q59's rule; then an all-night parameter search on all CPU cores for smoother turns, drives and standing.
3. **App 0.7.0**: a [first pass of its readiness list](FINAL-REVIEW-F1.md#070-the-apps-parts-a-first-pass-s29-2026-12-22) is done, nothing is released. Left: a person at the PC (Narrator, keyboard, controller), the robot, the owner's word, and the review itself by a session of its own.
4. The rest of the bench tests (B1 to B12) and upright tests (U2 to U9); a signing key and a program that sends updates over Bluetooth, one approval at a time.
5. **Bike**: battery and charger, then the released app on it once.

Later, not before: the graphics card for simulations; the robot's OLED screen and LED as a help when holding it at its balance point (backlog, the CoS, 2026-12-23). More: [roadmap](roadmap.md), [improvements](IMPROVEMENTS.md).

**Before a bench day**
- The session that leads it sets the private write tool to that day's build and checksum, tries it on the simulated chip and locks it again afterwards.
- Batteries, glasses, controller. The microphone was TOO QUIET, then gave NO SIGNAL on bench day 4: run `.\scripts\Check-Microphone.ps1`, or plan without a spoken stop.
- Since S29 documents and scripts have moved. A private tool that names one by its old path: [table of moved paths](../firmware/history/README.md#moved-paths). `protocol/`, the data pack, `firmware/` and the build folders did not move.

## 3. Start prompts

**Bench day 8, the data day** (`.\bench.ps1`, a new conversation, the owner at the robot)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md and the owner's local ledger, then lead docs/firmware/BENCH-DAY-8.md line by line. No forks, subagents or parallel workers.
> fill_and_build.py must say GO with the ledger's sum for 2.1.1. If the sum is another one: stop, nothing is written.
> Everything I approve today is in docs/firmware/APPROVALS-DAY-8.md: show me each sentence when its turn comes, I type it, you log it with the time. A sentence I do not type leaves its part out, and the day goes on.
> Step 1: the write (my flash approval, the sum read out, my typed yes). Then the plug out with the switch off; still switched off I carry the robot and its mat to the larger hard floor: the same spot all day; write down the floor and its distance to the PC.
> Step 2, lying on its back there: the link (write down the rate), B stops it, I hear the beeps. "Fast data without the cable" on, sounds on, the controller in my hand: B is my stop.
> Step 3: one run of 60 s with one turn by 90°. Steps 4 to 6: the data day's pattern three times (I type its sentence in the app). Step 7: the old pattern once.
> Before every run read me the checklist point by point. After every run say ONE line (python firmware/scripts/run_line.py <the app's recordings folder> --last) and go on to the next run; no analysis between runs.
> A bad turn, a fall or a stop by a rule is data: note what I saw and go on. The day ends only if something moved that should not have, or a stop did not stop. No balance-point holds, no run with the cable in.
> After the last run: export the session, import it into the data pack (with law/), run_line.py for all runs into the notes, smoothness.py --real --sim, commit and push the data pack, ledger. I say which firmware stays.

**Tonight: the clean-room session on its data** (plain `claude`, Opus, a new conversation, unattended, no robot)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md, docs/firmware/DATA-DAY.md, F5-LOG.md and S30-FINDINGS.md, and what the ledger says of bench day 8. No forks, subagents or parallel workers; scripts may use all CPU cores. No robot, no flashing. Don't stop to ask.
> Every stop and safety limit, and every command the app may send, stays as it is. Keep a log and a findings page in docs/firmware/.
> 1. Read the day: firmware/scripts/run_line.py and smoothness.py --real --sim on the imported session; law/<session>.csv shows what the firmware learned (grip, creep, cost of a stop, strength, steering, tyre). Which row of F5-LOG's table of floors is the real floor?
> 2. Fit the model to the new runs along DATA-DAY.md's six lines: the tyre while the wheels wind up, the creep back, what a sweep costs and gives, the heading in a drive (Q56, Q65), the motor cold and warm (Q58), stick and slip standing.
>    Runs 1 and 2 are fitted; run 3 and the old pattern's run are held out. Judge by Q59's rule (refit.py: one score over all held-out runs; below 0.93 better, above 1.07 worse). A fit that is not better is not taken. Say what the data cannot decide.
> 3. Then, with the fitted model, an all-night parameter search on all CPU cores for smoother turns, drives and standing. The measures are smoothness.py's (starts a turn, path, jerk, a drive's swing, reversals standing), over many robots and sets of noise, never single ones;
>    no candidate may be stopped more often than 2.1.1 in monte_carlo.py, turn_floors.py, odd_floors.py and soak.py. Write the search so that it can be stopped and taken up again, and log the best candidates as it goes.
> 4. A candidate that is clearly better: build it as 2.1.2, run every gate, put its sum into the ledger; it is written only on another bench day, with the owner's approval. None: say so, with the numbers.
> End with at most 15 lines. Push as ED, no co-author line; CI, Privacy and the demo page green.

## 4. Standing approvals

The full text, which decides, is in `.claude/CLAUDE.md`.

| Approved | Since | Bounds |
|---|---|---|
| The app sends to the unicycle: start and eight directions in supervised verification; stop and the released stick at any time | 2026-12-13 | the owner next to the robot, after the arming checklist |
| Calm settings, and gains with `stm32bc uni tune` | 2026-12-13 | RAM only, lying still, read back |
| A script may tick the arming checklist, arm and start | 2026-12-14 | only after the owner confirmed each point of that run, logged |
| Open firmware 2.x behind the experimental setting: pages 5 and 6, belt values, turns | 2026-12-16 | RAM only; never `30` (save), `32`, `50` (update) |
| The test conductor by voice | 2026-12-16 | a word can stop, never arm or start |
| Automatic pushes with the bench program | 2026-12-20 | lying on cushions, at most 40, fixed lines |
| Runs of 60 and 120 s; up to 420 s | 2026-12-20; 2026-12-21, via the CoS | supervised |
| The automatic test pattern `BenchDay6` | 2026-12-21, via the CoS | after one hand release, three runs, every stop ends it |
| Fast data without the cable: on for bench day 8 (Q62) | 2026-12-22, by the CoS | no new frame, 9600 baud, the app steps down to 25 a second by itself |
| The bike by app or toolkit | 2026-12-11 | speed 7.00, steering 3.00, no tuning frames |

**Approved for no day in advance: any write of firmware; 2.1.1's new movements (sweeps, planned drives of up to 2 s); the single first turn the PC asks for; the data day's pattern** (`TestPattern.DataDay`: the app refuses it without that day's typed sentence).
Each is typed on the day: [the sentences](../firmware/APPROVALS-DAY-8.md).
**Never without a new written plan and approval**: flashing; unicycle keys 3 and 9; writes to `FFE2`; tuning frames to the bike; anything over USB but the read-only dump; runs over 420 s; another pattern.

## 5. Active limits

| | Bike | Unicycle |
|---|---|---|
| Battery | 3.7 V per cell to send | 23.5 V to arm, 23.0 V while running |
| Telemetry age | 0.3 s | 0.6 s |
| Gap between frames | 50 ms | 200 ms |
| No input | stop after 0.3 s, disarmed after 5 min | stop after 0.3 s; run limit 3, 10, 30, 60, 120 or 420 s |
| App's stops | speed 7.00, steering 3.00, upright 78° to 98° | reaction wheel above 100, 8° of lean; a turn 0.6 s or 30 gained |
| Start | on the guide's cue | within 1° for 1.5 s; by itself within 2° for 1 s |
| Firmware's own | none | wheel 90 for 1 s, 100 for 0.5 s, 110 at once; 15° of lean; motors off 3.0 s after the last frame |

"Bench day" (experimental, off) stops at 90 after 3 s, 100 at once and 5° of lean. **The power switch is the only sure stop.**

## 6. Known gaps

**On the robot**
- 2.1.x, 2.0.4 and the fast data have never run there. The stop on a frozen sensor is untested; the link-loss stop was seen on 2026-12-21. Both are backups.
- **2.1.1 turns by a model of the tyre that no recording has tested** ([DATA-DAY](../firmware/DATA-DAY.md)). In simulation no floor from a third to three times the model's hold stops a robot; on the hard ones a quarter turn is 5 to 8 sweeps and 11 to 14 s.
- The turning peaks at 149 °/s over 20 ms (153 in one robot in twenty), where SF-8 calls a step of 150 between two readings a broken sensor. No simulated robot was stopped for it; SF-8 stays (Q64), and `run_line.py` tells the peak after every run.
- **M20, M6's speed and `false_stops.py` are judged over many sets of noise against 2.0.4** (the CoS's decision for the first and the last; **for M6 it is F5's own reading, Q65: the owner confirms it or takes it back**). By the old rule 2.1.1 fails M6 by one count on one plant.
- 2.1.1 against its goals, in simulation: a quarter turn takes 5.0 s, four in five are one sweep, 2.0 starts a turn as `smoothness.py` counts them; a drive of 2 s swings by 3° in the middle, 13° in one of twenty.
- Never tried: the four diagonal directions, a full turn in one go, the stops of "Bench day", a spoken stop over the motors.
- The unicycle's own button is not covered by any check of the app.
- Nobody has heard the end beep from across a room, and the wheel drawing has had no real data. Both are on bench day 8's list.
- USB keeps a board powered with the switch off: settings in RAM survive until both are off.

**The bike**: its firmware has no command timeout; its voltage collapses while the reaction wheel runs fast; one charger did not charge.

**In the repository**
- Dependabot's app update (pull request 3: Microsoft.Extensions and System.Speech from 10 to 11) **stays open** (the CoS, 2026-12-23): it does not compile, four possible null references in `WindowsVoice.cs`. That is voice code, to be changed with a voice test, not in passing.
- The app's screenshot run at 200 % is slow (up to ten minutes) and fails when two run at once. One theme at a time.
- In every drive of the test pattern the app leaves 0.24, 0.24, then 0.40 s between frames. No frame is missing: that is its designed rhythm, inside the firmware's 0.6 s (S29, a test holds it).
- `docs/firmware/WORKPLAN.md` is finished but stays where it is: a comment in `firmware/core/modules.h` names it, and the proof of the sensor's delay holds the checksum of that folder.
- With the law frame the state frame comes once in two seconds: after 0.64 s without fast data a reader finds the robot's clock again up to 2 s later, not 1.

**For the owner to decide**: Q65 (M6's speed judged over sets of noise); whether the data day's pattern is approved for good after today; whether the app may ever send the open firmware's save (`30`) and update (`50`) commands.

## 7. How things are done here

- **Push** with `.\scripts\push.ps1 [branch or tag]` only: it scans every new commit for private things, and any hit blocks it. The same scan runs on GitHub. In a fresh clone the hook is off until that script ran once.
- **Commit subjects have at most 72 characters**; details go in the body. Published history is never rewritten. `main` and the `v*` tags are protected.
- **Links** are checked in CI: `python .github/scripts/check_links.py`.
- **Release** only on the owner's word: the version in `app/Directory.Build.props`, `toolkit/pyproject.toml` and `toolkit/src/stm32bc/__init__.py`, its changelog section, push `main`, run the Release workflow by hand (a dry run), then push the tag `v<version>`.
  `BalanceControl.exe` keeps that name: the README's download link depends on it.
