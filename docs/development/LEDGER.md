# Ledger: Dual-Reaction-Wheel Unicycle Robot

State, next step, limits. **At most about 150 lines: overwrite, do not append.** What is no longer current goes to [history](history/README.md), what was learnt to the [development log](development-log.md).
Last update: 2026-12-24, after flight 1 (open firmware 2.3.0 is on the robot). The ledger as it stood until 2026-12-22, word for word, with every session's section (4a to 4w): [LEDGER-2026-12-22](history/LEDGER-2026-12-22.md).

**How we work from now on** (the owner's order, 2026-12-23, session F7; the full text is in `.claude/CLAUDE.md`): we fly, break things and learn from the data. Sacred are only: Space stops it; a lost link
stops it; a fallen robot's motors go off; the wheel-speed and battery stops. All else is a trade-off the session decides. No new gates, no hunting for faults rarer than 1 in 1,000. Before a flight the
quick suite decides (`python firmware/scripts/quick_suite.py`, at most 15 minutes; 8.3 now); the long campaigns run at night in CI and inform. **One typed sentence approves a flight day**: the write and
everything in its plan. At least 80 % of the time goes into better motion. The hard safety rules, the list of frames the app may send, and "never unattended" stand as written.

## 1. State now

| | |
|---|---|
| **Unicycle** | **Open firmware 2.3.0 is on it** (written on 2026-12-24, read back the same, confirmed itself): 101,048 bytes, SHA-256 `89a607164687ebc41ab2cde475f906e16de280b8a31ba37e677a741a896404ad`, commit `88aee57`. The way back: 2.1.1, 91,128 bytes, `9e0630bda84bc7b962d1e4a84d54effd1e354f770b9de22cd7aceb0944c3f98d`. **Its battery is low**: 23.6 V lying, 22.8 V under a start; charge it first. Whether it was switched off after the flight is not recorded |
| What 2.3.0 is ([F7](../firmware/F7-LOG.md)) | 2.2.0's stop after 1.0 s and easy start, and: **a black box** (every tick of the catch, the turns, a wall and the 2.5 s before a stop, fetched by the app after each run); **four turning and four driving laws** chosen while it stands ([what each does](../firmware/CONTROL.md#230-what-it-does-differently-f7)); curves; **a wall felt**, let go and rolled back from. With laws 0 and 0 it is 2.2.0, tick for tick |
| **Flight 1**, 2026-12-24 | [The log](../firmware/history/FLIGHT-1-LOG.md), [flown against predicted](../research/data-pack/results/flight-1-report.md). 13 starts, 9 taken, 7.2 minutes on its wheels, no fall of its own. One whole turns pattern: **turning law 3 (kept) lands a quarter turn in 1.2 s, 1.3° beyond, one sweep**. Every driving law once forward and once back, all straight, the runs 2.2 m at 0.31 m/s. **Not flown: curves, roam, roam fast**, the leg-and-round part of the drives. Ended by the battery |
| **The model** | Fitted to the flight of 2026-12-23 in five numbers ([how well](../research/data-pack/results/flight-1223.md)): as close to it as that flight's third run is to its first two. Rolling twists the body the other way than the cable days said (Q74). Not fitted: anything at 0.2 to 0.3 m/s, a wall, a start |
| Older builds, kept as they are | 2.2.0 (91,952 bytes, `7509a5e586f19d1ae0919c3c0d8fda87e0cbf8c6f750f63ed20ee1a303d21245`, commit `387732a`): never written, 2.3.0 contains it. 2.0.3 (79,360 bytes, `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab`). [Bench day 9's plan](../firmware/BENCH-DAY-9.md) was not flown: flight 1 takes its place, and its step 1 is still how a write is made |
| **App** | 0.6.2 released. On `main`, not released: the pages of 0.7.0, the wheel drawing, the end beep, replay on the Robot page, fast data with the law frame (25 a second unless 50 is switched on), the stop's mend, the easy start with its tone and "let go", five experimental settings and the data day's pattern (all off by default); **from F7: the black box fetched after each run and kept with the recording, the laws chosen by a flight pattern, five flight patterns (turns, drives, curves, roam, roam fast; refused until the day's sentence is typed), fast data in a flight at 25 a second unless the owner's switch says 50**; **from flight 1: frames to the unicycle go without response** ([decision 58](decisions.md)), and the released stick keeps the link while a black box arrives |
| **Bike** | Works with the app as it was in 0.3.0; later versions have not run on it. Battery and charger need a check |
| **Demo page** | <https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>, published from `main` when its checks pass. Any firmware from 2.0.0 on, two side by side, six real runs; **2.3.0 with its laws to choose from, a room with cushions, the wall and the roam**. Its robot is now the one of the last flight (no cable) |

- **The robot's front** (owner, 2026-12-22): the control board is at the **back**, the belt on the **left**, reaction wheel A in front and B behind. At rest it lies **on its back**.
- **Runs are made without the USB cable**, on a larger hard floor, the owner's wireless keyboard in hand; **Space is the stop there**. The balance point is a fixed property of the robot: no holds on flight days.
- **Two modes**: `claude` = clean-room, the only one that may change `firmware/`; `.\bench.ps1` = bench mode, with the owner's private folder. [Rules](../firmware-spec/CLEANROOM.md).
- **Tests**: 1,270 C#, 619 Python. CI runs on every push; the long firmware campaign every night, and it informs only.

## 2. Next, in this order

1. **A clean-room session on the flight** (start prompt below): hold it against the predictions, drop the laws that lost, tune the one that won, fit the model to drives at 0.2 and 0.3 m/s.
2. **An app session**: the calm start (0.7 s within 0.7°) in the app itself instead of the script; the text of reason 7; the day's sentence kept over a restart, if the owner wants that.
3. **The rest of flight 1, or flight 2**: drives with their black box, curves, roam, roam fast ([plan](../firmware/FLIGHT-1.md), steps 5 to 8). First a long run with writes without response. **A full battery at the first start, a second one ready.** It needs that day's own sentence.
4. **App 0.7.0**: a [first pass of its readiness list](FINAL-REVIEW-F1.md#070-the-apps-parts-a-first-pass-s29-2026-12-22) is done, nothing is released. The app's own simulator still plays 2.1.1 and knows no black box and no laws.
5. The rest of the bench tests (B1 to B12) and upright tests (U2 to U9). **Bike**: battery and charger, then the released app on it once.

Later, not now (the owner, 2026-12-23): driving up and across a sloping board; outdoors with a laptop; firmware updates over Bluetooth, so that USB is never needed (a signing key and a sender, one approval at a time); the OLED screen. More: [roadmap](roadmap.md), [improvements](IMPROVEMENTS.md).

**Before a flight day**
- The session that leads it runs the quick suite, builds with `fill_and_build.py`, reads out the sum (it must be the one above), sets the owner's write tool to it, tries it on the simulated chip and locks it again afterwards.
- Batteries, glasses, the wireless keyboard, a cushion for the wall. In the app: the experimental setting for the open firmware 2.x, supervised verification, "Play a flight pattern by itself", and the day's sentence.
- After each run wait for "Black box stored" (about a minute) before the next start.

## 3. Start prompts

**After the flight: the clean-room session on its data** (plain `claude`, a new conversation, unattended, no robot)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md, docs/firmware/history/FLIGHT-1-LOG.md, docs/firmware/F7-LOG.md, FLIGHT-1.md, CONTROL.md's chapter on 2.3.0 and docs/research/data-pack/results/flight-1-report.md. The runs are the data pack's incoming/2026-12-24-a to -g. No forks, subagents or parallel workers; scripts may use all CPU cores. No robot, no flashing. Don't stop to ask.
> 1. Where was the prediction wrong, law by law? Read the black boxes there are (four whole ones, none of the drives; the `bb` lines; flight_report.py shows how) and the fast data of the rest. Answer Q74 from the drives at 0.2 and 0.3 m/s: what does a metre cost the reaction wheels, which way, and does it grow with speed?
> 2. Fit the model to that flight as fit_flight.py does for 2026-12-23 (the same measures, the new runs; hold one run out), with the wall and the cushion as they were (no wall was flown).
> 3. Keep the turning and the driving law that won; replace the losers by clearly different ideas; mend what stopped runs. Most of the time goes into better motion. The sacred five and the app's frames stay as they are.
> 4. Build the next version, quick_suite.py, its sum into the ledger and a FLIGHT-2.md with a prediction for each law. End with at most 15 lines. Push as ED, no co-author line; CI quick checks, Privacy and the demo page green.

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
| Open firmware 2.3.0: fetch the black box (`79 78 62 00 FF`); choose the laws (the sixteen `79 78 63 00 TD`); the flight patterns, with the roam | 2026-12-23, the owner's order F7 | the fetch reads only: disarmed, lying still, after a run, at most twice. Laws: RAM only, only a flight pattern sends them, standing between moves. Patterns: off by default, one hand release, up to 420 s, every stop ends them |
| **One typed sentence approves a flight day**: the write and every run of its plan | 2026-12-23, the same order | "I approve the flight day for <date>", typed on the day, to the session and in the app; never saved |
| The app writes to the unicycle without response, the same frames; the guard test changed to match | 2026-12-24, asked on flight 1, the owner: "yes" | the unicycle only ([decision 58](decisions.md)) |
| The bike by app or toolkit | 2026-12-11 | speed 7.00, steering 3.00, no tuning frames |

**Approved for no day in advance: any write of firmware and every flight pattern.** From F7 on one sentence, typed on the day, covers the write and all runs of that day's plan ([FLIGHT-1](../firmware/FLIGHT-1.md)); the app refuses the flight patterns without it. The data day's pattern keeps its own sentence.
[The sentences of bench day 9](../firmware/APPROVALS-DAY-9.md) were never typed: that day was not flown.
**Never without a new written plan and approval**: flashing; unicycle keys 3 and 9; writes to `FFE2`; tuning frames to the bike; anything over USB but the read-only dump; runs over 420 s; another pattern.

## 5. Active limits

| | Bike | Unicycle |
|---|---|---|
| Battery | 3.7 V per cell to send | 23.5 V to arm, 23.0 V while running |
| Telemetry age | 0.3 s | 0.6 s |
| Gap between frames | 50 ms | 200 ms |
| No input | stop after 0.3 s, disarmed after 5 min | stop after 0.3 s; run limit 3, 10, 30, 60, 120 or 420 s |
| App's stops | speed 7.00, steering 3.00, upright 78° to 98° | reaction wheel above 100, 8° of lean; a turn 0.6 s or 30 gained (in a flight pattern with a turning law 1 to 3: asked with the wheels up to 80, and not released in a curve) |
| Start | on the guide's cue | 2.1.1: within 1° for 1.5 s; by itself within 2° for 1 s. **From 2.2.0**: within 3.5° sideways and 4.5° front to back over two status lines, by itself or by Enter |
| Firmware's own | none | wheel 90 for 1 s, 100 for 0.5 s, 110 at once; 15° of lean; motors off 3.0 s after the last frame (**2.2.0: 1.0 s**). 2.2.0's start: window 4° and 5°; in the hand each reaction wheel within 12 and the drive within 8; reason 11 for A − B of 70 or a drive of 15 in the hand, or no stand within 10 s. **2.3.0**: all of these as they are; SF-21 (drive wheel without hold) waits during a sweep and a wall's retreat; its drives plan 8, 16 or 21.5 counts a tick under SF-5's 25 |

The app gives a write up after 0.3 s and remakes a link whose write is unanswered for 1.0 s. "Bench day" (experimental, off) stops at 90 after 3 s, 100 at once and 5° of lean. **The power switch is the only sure stop.**

## 6. Known gaps

**On the robot**
- **2.3.0's curves, wall and roam have never been on the robot, and what is said of them is simulation** on robots fitted to one flight at 0.09 m/s ([predictions](../firmware/FLIGHT-1.md#what-is-predicted)). Predicted to end early: 15 of 96 fast roams (13 at a wall at 0.3 m/s, the drive wheel too fast), 4 of 96 drive runs, 2 of 96 curve runs, none of the turns or of the stride's roam. A wall is felt where there is none in 1 leg of 25.
- **Straight has a length**: a metre forward costs the reaction wheels about 140 units of A + B, so the stride and the run that holds its line end by themselves after 0.7 to 2.4 m, and the run that keeps its speed drives an arc (80° in 8 s). Whether that is so at 0.3 m/s, and which way, is Q74: on flight 1 all eight straight legs lasted their 8 s, and the arc did not come (2.7°); not analysed yet. A curve forward and to the right is short.
- **Turning laws 0 to 2 go 12 to 14° beyond and come back**: letting the wheels down takes the body back however slowly. Only the kept turn (3) does not; with its wheels kept at 55 each a push sideways has 35 units left, not 90.
- **The wall is the least sure**: the simulated cushion is made up, a hard wall was not rehearsed with the last laws, and the wall is felt only half a second after touching it.
- **2.2.0's parts, on the robot since flight 1**: the stop 1.0 s after the last frame worked four times (motors off about 1.2 s after the last answered frame); the easy start was refused 4 times of 6 when the app started by itself, because it sends the frame while the robot is still being raised, and taken 7 times of 7 when the script waited for 0.7 s of calm: **that wait is not in the app yet** (simulated: 73 holds of 100 end standing within 3 s in simulation; held rigidly at its balance point it runs the wheels up in the hands, Q66). Q69 and Q70 are accepted (the owner, 2026-12-23): about one clean release in 10,000 to 20,000 is ended. Q71: rates, not single robots; the two long gates report.
- **The stop that did not arrive** (bench day 8, run 3) is mended in simulation, unseen on the robot ([F6](../firmware/F6-LOG.md)). From Space to motors off: 0.05 to 0.3 s on a healthy link, 0.83 s at the longest the app allows; in that fault 1.0 s from 2.2.0 on (3.0 s with 2.1.1).
- **The link**: seven stalls on flight 1, a write without an answer. Writes without response mend it lying down (180 s at 50 a second); **no long run has been flown with them**. For the unicycle "acknowledged" now only means that Bluetooth took the frame. The app's text for reason 7 still says 3 seconds.
- **A flown run's black box is lost with its link**: there is none of the drives. `flight_report.py`'s column "Ended by" shows the robot's last own reason, also after a stop that was asked for.
- The link-loss stop has been seen six times (after 3.0 s with 2.1.1, about 1.2 s with 2.3.0). The stop on a frozen sensor is untested. Both are backups. 2.0.4, 2.1.0 and 2.2.0 have never run there.
- The longest control step is 2.13 ms of a budget raised to 2.5 (Q73; SF-10 unchanged). The quick suite does not run the long gates of F6's table: they run at night and inform.
- The turning peaks at 141 to 147 °/s on the robot, in simulation at 149 °/s over 20 ms (153 in one robot in twenty), where SF-8 calls a step of 150 between two readings a broken sensor. No simulated robot was stopped for it; SF-8 stays (Q64), and `run_line.py` tells the peak after every run.
- **M20, M6's speed and `false_stops.py` are judged over many sets of noise against 2.0.4** (the CoS's decision; for M6 it is Q65, confirmed on 2026-12-23). By the old rule 2.1.1 fails M6 by one count on one plant.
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

**For the owner to decide**: after the flight, which laws stay; SF-5's 25 counts a tick if more than 0.3 m/s is wanted (Q72); a stop that need not wait for the 200 ms between frames (up to 0.2 s sooner; an approved limit); whether "Run again with Enter" stays experimental; whether the data day's pattern is approved for good; whether the app may ever send the open firmware's save (`30`) and update (`50`) commands.

## 7. How things are done here

- **Push** with `.\scripts\push.ps1 [branch or tag]` only: it scans every new commit for private things, and any hit blocks it. The same scan runs on GitHub. In a fresh clone the hook is off until that script ran once.
- **Commit subjects have at most 72 characters**; details go in the body. Published history is never rewritten. `main` and the `v*` tags are protected.
- **Links** are checked in CI: `python .github/scripts/check_links.py`.
- **Release** only on the owner's word: the version in `app/Directory.Build.props`, `toolkit/pyproject.toml` and `toolkit/src/stm32bc/__init__.py`, its changelog section, push `main`, run the Release workflow by hand (a dry run), then push the tag `v<version>`.
  `BalanceControl.exe` keeps that name: the README's download link depends on it.
