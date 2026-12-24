# Ledger: Dual-Reaction-Wheel Unicycle Robot

State, next step, limits. **At most about 150 lines: overwrite, do not append.** What is no longer current goes to [history](history/README.md), what was learnt to the [development log](development-log.md).
Last update: 2026-12-23, late, after F6 (open firmware 2.2.0 built, not written). The ledger as it stood until 2026-12-22, word for word, with every session's section (4a to 4w): [LEDGER-2026-12-22](history/LEDGER-2026-12-22.md).

## 1. State now

| | |
|---|---|
| **Unicycle** | Switched off, USB out. **Open firmware 2.1.1 is on it and stays** (the owner, 2026-12-23): 91,128 bytes, SHA-256 `9e0630bda84bc7b962d1e4a84d54effd1e354f770b9de22cd7aceb0944c3f98d`. Bench day 8: one turn, the data day's pattern twice whole and once for 78 s ([log](../firmware/history/BD8-LOG.md)) |
| **The stop that did not arrive** (bench day 8, run 3) | **Mended in simulation, unseen on the robot** ([F6](../firmware/F6-LOG.md), part A): the app gives a write up after 0.3 s, closes a link whose write is unanswered for 1.0 s and makes it again; 2.2.0 switches its motors off 1.0 s after the last frame (2.1.1: 3.0 s) |
| **Next firmware: 2.2.0, built** | 91,952 bytes, SHA-256 `7509a5e586f19d1ae0919c3c0d8fda87e0cbf8c6f750f63ed20ee1a303d21245`, the firmware of commit `387732a`. The stop after 1.0 s and **the easy start**: started in the owner's hands within 4° sideways and 5° front to back, caught when let go. Every gate passed but two long ones, red by one robot each (`turn_floors.py`: 5 stops where 4 are allowed; `soak.py`: one robot stopped by SF-3); [the table](../firmware/F6-LOG.md#d2-every-gate-on-the-sources-of-that-commit-on-this-pc-windows). Written only on [bench day 9](../firmware/BENCH-DAY-9.md), with [its approvals](../firmware/APPROVALS-DAY-9.md) |
| Older builds, kept as they are | **The way back is 2.1.1** (above), then 2.0.3 (79,360 bytes, `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab`). 2.1.0 (`6d86e3fa4a9a0142c1ee5c659ce54435920c9bf0a23b796e2f839101bccb8d91`, commit `82bb1d3`) is not to be written: its fault shows in one turn in four. 2.0.4 (`c8705674537bc05fbaa31d6115703768aa82c9d1dcd25e37c8c7ee4208853d3e`, commit `5199d94`) is 2.0.3's law with fast data |
| **App** | 0.6.2 released. On `main`, not released: the pages of 0.7.0, the wheel drawing, the end beep, replay on the Robot page, fast data with the law frame (25 a second unless 50 is switched on), the stop's mend, the easy start with its tone and "let go", five experimental settings ("Run again with Enter" is the new one) and the data day's pattern (all off by default) |
| **Bike** | Works with the app as it was in 0.3.0; later versions have not run on it. Battery and charger need a check |
| **Demo page** | <https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>, published from `main` when its checks pass. Any firmware from 2.0.0 on, two side by side, six real runs, and "Let go at an angle": 2.2.0 is caught, every older one refuses the start |

- **The robot's front** (owner, 2026-12-22): the control board is at the **back**, the belt on the **left**, reaction wheel A in front and B behind. At rest it lies **on its back** (pitch about -95°); the safety texts say so since F5. Whether bench day 8's first drive went that way was not asked.
- **Runs are made without the USB cable** (it caused most of the twist), on the same spot of a larger hard floor, the owner's wireless keyboard in hand; Space is the stop there (there is no game controller). **The balance point is a fixed property of the robot**: no holds.
- **Two modes**: `claude` = clean-room, the only one that may change `firmware/`; `.\bench.ps1` = bench mode, with the owner's private folder. [Rules](../firmware-spec/CLEANROOM.md).
- **Tests**: 1,250 C#, 619 Python. CI runs on every push, the long firmware campaign every night.

## 2. Next, in this order

1. **Tonight, unattended: the clean-room session on bench day 8's data** (the owner wants Fable for it; start prompt below): fit the model to 2026-12-23-a, judged by Q59's rule; then an all-night parameter search on all CPU cores for smoother turns, **starting from 2.2.0**.
2. **Bench day 9** ([plan](../firmware/BENCH-DAY-9.md), about 30 minutes of the owner's time): write 2.2.0 (or what tonight makes of it), the link and stop check, ten starts in a row, one data pattern. Second start prompt.
3. **App 0.7.0**: a [first pass of its readiness list](FINAL-REVIEW-F1.md#070-the-apps-parts-a-first-pass-s29-2026-12-22) is done, nothing is released. Left: a person at the PC (Narrator, keyboard), the robot, the owner's word, and the review itself by a session of its own.
4. The rest of the bench tests (B1 to B12) and upright tests (U2 to U9); a signing key and a program that sends updates over Bluetooth, one approval at a time.
5. **Bike**: battery and charger, then the released app on it once.

Later, not before: the graphics card for simulations; the robot's OLED screen and LED as a help when holding it at its balance point (backlog, the CoS, 2026-12-23). More: [roadmap](roadmap.md), [improvements](IMPROVEMENTS.md).

**Before a bench day**
- The session that leads it sets the private write tool to that day's build and checksum, tries it on the simulated chip and locks it again afterwards.
- Batteries, glasses, the wireless keyboard. The microphone was TOO QUIET, then gave NO SIGNAL on bench day 4: run `.\scripts\Check-Microphone.ps1`, or plan without a spoken stop.
- Since S29 documents and scripts have moved. A private tool that names one by its old path: [table of moved paths](../firmware/history/README.md#moved-paths). `protocol/`, the data pack, `firmware/` and the build folders did not move.

## 3. Start prompts

**Tonight: the clean-room session on the data, starting from 2.2.0** (plain `claude`, the owner wants Fable, a new conversation, unattended, no robot)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md, docs/firmware/DATA-DAY.md, F6-LOG.md, F5-LOG.md, S30-FINDINGS.md and docs/firmware/history/BD8-LOG.md. No forks, subagents or parallel workers; scripts may use all CPU cores. No robot, no flashing. Don't stop to ask.
> Every stop and safety limit, every command the app may send, and 2.2.0's start (SF-13, SF-14, CT-13) stay as they are, but for what Q69 and Q70 ask (firmware/QUESTIONS.md: a creeping wheel starved in a start; a robot standing calmly far from its zero). Keep a log and a findings page in docs/firmware/. The firmware you start from is 2.2.0 (`versions.py` builds it from its commit).
> `turn_floors.py` and `soak.py` are red by one robot each with 2.2.0 (Q71, F6-LOG part D): judge a candidate by rates over 20,000 robots or more against 2.2.0 and 2.1.1 on the same robots, not by those two gates' own counts, and do not change the gates.
> 1. Read the day: docs/research/data-pack/incoming/2026-12-23-a, `smoothness.py --real --sim` (one table for each turn angle now), `run_line.py` on its recording; its law/2026-12-23-a.csv shows what the firmware learned (grip, creep, cost of a stop, strength, steering, tyre). Which row of F5-LOG's table of floors is the real floor? (Learned grip 0.42 to 0.59: below all of them.)
> 2. Fit the model to the new runs along DATA-DAY.md's six lines: the tyre while the wheels wind up, the creep back, what a sweep costs and gives, the heading in a drive (Q56, Q65), the motor cold and warm (Q58), stick and slip standing.
>    Runs 2026-12-23-a-01 and -02 are fitted; -03 (13 of 23 steps) and the first turn, -00 (up to 43 s; then the owner's keys), are held out; bench days 6 and 7 stay held out as they were. Judge by Q59's rule (refit.py: one score over all held-out runs; below 0.93 better, above 1.07 worse). A fit that is not better is not taken. Say what the data cannot decide.
>    The day's four holds before run 1 are what `his_hands.py` is fitted to: a new model must leave `his_hands.py --check` and `easy_start.py` no worse (293 of 400 holds standing within 3 s).
> 3. Then, with the fitted model, an all-night parameter search on all CPU cores for smoother turns, then drives and standing. The measures are smoothness.py's (starts a turn, path, jerk, a drive's swing, reversals standing), over many robots and sets of noise, never single ones;
>    no candidate may be stopped more often than 2.2.0 in monte_carlo.py, turn_floors.py, odd_floors.py and soak.py, or start worse in easy_start.py and hand_starts.py. Write the search so that it can be stopped and taken up again, and log the best candidates as it goes.
> 4. A candidate that is clearly better: build it as 2.2.1, run every gate (F6-LOG's table), put its sum into the ledger and into BENCH-DAY-9.md; it is written only on bench day 9, with the owner's approval. None: say so, with the numbers; 2.2.0 stays the one to write.
> End with at most 15 lines. Push as ED, no co-author line; CI, Privacy and the demo page green.

**Bench day 9** (bench mode, a new conversation, the owner at the robot)

> Read .claude/CLAUDE.md, both ledgers, docs/firmware/BENCH-DAY-9.md and APPROVALS-DAY-9.md, and F6-LOG.md. No forks or subagents. Lead bench day 9 along its plan, step by step: before each step one short line on what to watch, afterwards one short question on what moved.
> Nothing is approved in advance: each sentence of APPROVALS-DAY-9.md is typed by the owner on the day, and logged with its time. Build with fill_and_build.py first and read out its sum; set the private write tool to it, try it on the simulated chip, lock it again afterwards.
> The stop at the robot is Space on the wireless keyboard. A failed start, a fall or a stop by a rule is data; the day ends only if something moved that should not have, or a stop did not stop. At the end: run_line.py for every run, import the session, both ledgers, the log; push as ED.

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
| Fast data without the cable: on for bench day 8 (Q62), now over | 2026-12-22, by the CoS | no new frame, 9600 baud, the app steps down to 25 a second by itself |
| The easy start with a firmware from 2.2.0 on: the app starts within 3.5° and 4.5° over two status lines; "let go" once a wheel turns | 2026-12-23, the owner's order F6 | every other start condition stays; a firmware that does not say it has the wide start keeps 1° and 2° |
| "Run again with Enter" (experimental, off by default) | 2026-12-23, the same order | within 3 minutes of a run's end, the same connection, a key press at the robot; every readiness check again |
| A space typed into a text box while disarmed, nothing balancing, is no stop | 2026-12-23, the same order | Esc stops there too |
| The bike by app or toolkit | 2026-12-11 | speed 7.00, steering 3.00, no tuning frames |

**Approved for no day in advance: any write of firmware; what 2.2.0 does in a start; the link-loss test; ten starts in a row armed by Enter; the data day's pattern** (`TestPattern.DataDay`: the app refuses it without that day's typed sentence).
Each is typed on the day: [the sentences of bench day 9](../firmware/APPROVALS-DAY-9.md). Bench day 8's are used up.
**Never without a new written plan and approval**: flashing; unicycle keys 3 and 9; writes to `FFE2`; tuning frames to the bike; anything over USB but the read-only dump; runs over 420 s; another pattern.

## 5. Active limits

| | Bike | Unicycle |
|---|---|---|
| Battery | 3.7 V per cell to send | 23.5 V to arm, 23.0 V while running |
| Telemetry age | 0.3 s | 0.6 s |
| Gap between frames | 50 ms | 200 ms |
| No input | stop after 0.3 s, disarmed after 5 min | stop after 0.3 s; run limit 3, 10, 30, 60, 120 or 420 s |
| App's stops | speed 7.00, steering 3.00, upright 78° to 98° | reaction wheel above 100, 8° of lean; a turn 0.6 s or 30 gained |
| Start | on the guide's cue | 2.1.1: within 1° for 1.5 s; by itself within 2° for 1 s. **From 2.2.0**: within 3.5° sideways and 4.5° front to back over two status lines, by itself or by Enter |
| Firmware's own | none | wheel 90 for 1 s, 100 for 0.5 s, 110 at once; 15° of lean; motors off 3.0 s after the last frame (**2.2.0: 1.0 s**). 2.2.0's start: window 4° and 5°; in the hand each reaction wheel within 12 and the drive within 8; reason 11 for A − B of 70 or a drive of 15 in the hand, or no stand within 10 s |

The app gives a write up after 0.3 s and remakes a link whose write is unanswered for 1.0 s. "Bench day" (experimental, off) stops at 90 after 3 s, 100 at once and 5° of lean. **The power switch is the only sure stop.**

## 6. Known gaps

**On the robot**
- **The stop that did not arrive** (bench day 8, run 3) is reproduced in simulation and mended there ([F6](../firmware/F6-LOG.md), part A); the fault cannot be provoked on the bench. Bench day 9 shows what it can: that Windows lets go of a link the app closes, how long making it again takes, and 2.2.0's own stop 1 s after the PC falls silent.
  From Space to motors off: 0.05 to 0.3 s on a healthy link, 0.83 s at the longest the app allows (was 1.23 s); in that fault 1.0 s with 2.2.0 (1.2 s if a frame was under way; 3.0 s with 2.1.1).
- **2.2.0's easy start has never been on the robot.** In simulation, with hands fitted to the owner's four holds: 73 holds of 100 end standing within 3 s (2.1.1 as he started it: 10); the goal of 9 in 10 is not reached. Let go on the tone 93 of 100 stand; held longer than 2 s after it, 1 in 10 ends in the hand with a wheel too fast (reason 3). Caught for sure from 3° sideways or 4° front to back; at 4° sideways 4 of 5.
  Open questions with a reading taken: held rigidly exactly at its balance point it runs the wheels up in the hands, and only the wheel stops end it (Q66); it wanders up to 5 cm after a gentle start (Q67); with motors at 70 % 2 of 36 starts fail (Q68). Out of rough hands 1 of 1,264 simulated starts falls, which 2.1.1 refused.
  **Not mended, as questions for tonight**: a reaction wheel that creeps through standstill is starved by the stuck-wheel rule and a robot let go half a degree off falls, 1 clean release in 2,400 (Q69; three ways to feed it were tried, each moved another test); a robot standing calmly more than 1.5° from its zero would get no try (Q70).
- **Is 2.2.0 stopped more often once it runs? Not shown, not ruled out (Q71).** Running, its law is 2.1.1's; the start leaves it less settled. In turns on slippery floors 93 stops in 56,000 robots against 76; in the soak 3 late stops in 2,400 against 1. Two long gates are red by one robot each and were **not changed**; whether they should judge a rate against the version before, as M6 and M20 do, is the CoS's to say.
- The link-loss stop has been seen twice (2026-12-21, and in that fault), after 3.0 s. The stop on a frozen sensor is untested. Both are backups. 2.0.4, 2.1.0 and 2.2.0 have never run there.
- **2.1.1 turns by a model of the tyre that is not yet fitted to its own runs** ([DATA-DAY](../firmware/DATA-DAY.md)). On the robot a quarter turn takes 5.0 s in 2 starts, as in simulation; the owner finds the turns not great yet. In simulation no floor from a third to three times the model's hold stops a robot; on the hard ones a quarter turn is 5 to 8 sweeps and 11 to 14 s.
- The turning peaks at 141 to 147 °/s on the robot, in simulation at 149 °/s over 20 ms (153 in one robot in twenty), where SF-8 calls a step of 150 between two readings a broken sensor. No simulated robot was stopped for it; SF-8 stays (Q64), and `run_line.py` tells the peak after every run.
- **M20, M6's speed and `false_stops.py` are judged over many sets of noise against 2.0.4** (the CoS's decision; for M6 it is Q65, confirmed on 2026-12-23). By the old rule 2.1.1 fails M6 by one count on one plant.
- 2.1.1 against its goals, in simulation: a quarter turn takes 5.0 s, four in five are one sweep, 2.0 starts a turn as `smoothness.py` counts them; a drive of 2 s swings by 3° in the middle, 13° in one of twenty.
- Never tried: the four diagonal directions, a full turn in one go, the stops of "Bench day", a spoken stop over the motors.
- The unicycle's own button is not covered by any check of the app.
- The end beeps played with the owner at the robot on bench day 8; whether they were heard there was not answered.
- USB keeps a board powered with the switch off: settings in RAM survive until both are off.

**The bike**: its firmware has no command timeout; its voltage collapses while the reaction wheel runs fast; one charger did not charge.

**In the repository**
- Dependabot's app update (pull request 3: Microsoft.Extensions and System.Speech from 10 to 11) **stays open** (the CoS, 2026-12-23): it does not compile, four possible null references in `WindowsVoice.cs`. That is voice code, to be changed with a voice test, not in passing.
- The app's screenshot run at 200 % is slow (up to ten minutes) and fails when two run at once. One theme at a time.
- In every drive of the test pattern the app leaves 0.24, 0.24, then 0.40 s between frames. No frame is missing: that is its designed rhythm, inside the firmware's 0.6 s (S29, a test holds it).
- `docs/firmware/WORKPLAN.md` is finished but stays where it is: a comment in `firmware/core/modules.h` names it, and the proof of the sensor's delay holds the checksum of that folder.
- With the law frame the state frame comes once in two seconds: after 0.64 s without fast data a reader finds the robot's clock again up to 2 s later, not 1.

**For the owner to decide**: whether `turn_floors.py` and `soak.py` judge a rate against the version before (Q71); a stop that need not wait for the 200 ms between frames (up to 0.2 s sooner; an approved limit); a stop written "without response" (a kind of write the app has never made); whether "Run again with Enter" stays experimental after bench day 9; whether the data day's pattern is approved for good; whether the app may ever send the open firmware's save (`30`) and update (`50`) commands.

## 7. How things are done here

- **Push** with `.\scripts\push.ps1 [branch or tag]` only: it scans every new commit for private things, and any hit blocks it. The same scan runs on GitHub. In a fresh clone the hook is off until that script ran once.
- **Commit subjects have at most 72 characters**; details go in the body. Published history is never rewritten. `main` and the `v*` tags are protected.
- **Links** are checked in CI: `python .github/scripts/check_links.py`.
- **Release** only on the owner's word: the version in `app/Directory.Build.props`, `toolkit/pyproject.toml` and `toolkit/src/stm32bc/__init__.py`, its changelog section, push `main`, run the Release workflow by hand (a dry run), then push the tag `v<version>`.
  `BalanceControl.exe` keeps that name: the README's download link depends on it.
