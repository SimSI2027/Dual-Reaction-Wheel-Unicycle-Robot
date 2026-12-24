# Ledger: Dual-Reaction-Wheel Unicycle Robot

State, next step, limits. **At most about 150 lines: overwrite, do not append.** What is no longer current goes to [history](history/README.md), what was learnt to the [development log](development-log.md).
Last update: 2026-12-24, after session W1, the app in the browser, which changed nothing under `firmware/` or `app/` (**open firmware 2.4.0 is on the robot; 2.5.0 is built for flight 3**). The ledger as it stood until 2026-12-22, word for word, with every session's section (4a to 4w): [LEDGER-2026-12-22](history/LEDGER-2026-12-22.md).

**How we work from now on** (the owner's order, 2026-12-23, session F7; the full text is in `.claude/CLAUDE.md`): we fly, break things and learn from the data. Sacred are only: Space stops it; a lost link
stops it; a fallen robot's motors go off; the wheel-speed and battery stops. All else is a trade-off the session decides. No new gates, no hunting for faults rarer than 1 in 1,000. Before a flight the
quick suite decides (`python firmware/scripts/quick_suite.py`, at most 15 minutes; about 9 now); the long campaigns run at night in CI and inform. **One typed sentence approves a flight day**: the write and
everything in its plan. At least 80 % of the time goes into better motion. The hard safety rules, the list of frames the app may send, and "never unattended" stand as written. **SF-21 is not sacred** (the owner, F9): it changes as a wall needs; a robot that has fallen, is lifted or is in the air still switches its motors off.

## 1. State now

| | |
|---|---|
| **Unicycle** | **Open firmware 2.4.0 is on it** (written on 2026-12-24, read back the same, confirmed itself): 101,104 bytes, SHA-256 `3d77bf19032c338fecede21a1c11a64d982ead15b075fc0427764b5b969c7f1d`, commit `d1356f7`. The way back: 2.3.0, 101,048 bytes, `89a607164687ebc41ab2cde475f906e16de280b8a31ba37e677a741a896404ad`, commit `88aee57`. Switched off after the flight; battery 24.3 V lying before the last run. **Next: 2.5.0** (F9, built, never written): 108,372 bytes, SHA-256 `22d92c51a862f836dcba3b595b029f71f039c036a469d34a799088c020df9130`, commit `9bfa8b3` |
| **What 2.5.0 is** ([F9](../firmware/F9-LOG.md)) | **A course**: the heading at the release is kept; a turn counts from it, and standing a trim and a soft sweep of the law's own bring it back. **The soft turn is the standard** (law 0; 1 brisk; the rolling one is gone). **Home**: place and direction at the release are kept in the firmware; it steps back to its place, steers back onto its line, and **comes home on command `64`**. **A wall is not the end**: the touch is felt in the body's jolt, it lets go, rolls back, stands; SF-21 waits there (3 s at most); it walks beyond 1 m from home and near a place it was touched. [What it does](../firmware/CONTROL.md#250-what-it-does-differently-f9). **Predicted** ([FLIGHT-3](../firmware/FLIGHT-3.md)): after 24 turns 1.2° and 2 cm off (flight 2: 4, 39, 22° and 0.4 to 0.75 m); 191 of 192 runs whole in the owner's room rebuilt; a turn's jolt 58 to 112 against 327 |
| What 2.4.0 is ([F8](../firmware/F8-LOG.md)) | **The start waits**: asked once, the robot takes the first moment it can be caught in (within 5°; up to 10 s). **Turning laws**: 0 kept, 1 on a rolling tyre, 2 soft, 3 both; **driving laws**: 0 walk, 1 dash, 2 run that holds its line, 3 run that keeps its speed. **The black box is kept until fetched**, slot by slot. [What it does](../firmware/CONTROL.md#240-what-it-does-differently-f8) |
| What 2.3.0 is ([F7](../firmware/F7-LOG.md)) | 2.2.0's stop after 1.0 s and easy start; a black box; four turning and four driving laws chosen while it stands; a wall felt. [What it does](../firmware/CONTROL.md#230-what-it-does-differently-f7) |
| **Flight 2**, 2026-12-24 | [The log](../firmware/history/FLIGHT-2-LOG.md). **7 starts, 7 taken; 12.6 minutes on its wheels; 7 whole black boxes; the link held.** Every turning law lands within about 1°, **law 2 (kept and soft) best: 18 of 18, 1.4 s, one movement**. Every driving law holds its course within 2° over 12 s, 2.7 to 3.3 m. **No run was whole**: the course is already up to 19° off after the first 6 s, it wanders up to 0.75 m while it turns, then meets a wall. **At 0.3 m/s a touch ends the run**; four of seven were switched off by the firmware's SF-21 (wheel without hold), three of them within 4° of upright. Not flown: the walk, most curves, the roam with the dash, the wall's second half |
| Flight 1, 2026-12-24 | [The log](../firmware/history/FLIGHT-1-LOG.md): 2.3.0, 13 starts, 9 taken, 7.2 minutes |
| **The model** | Fitted to the flight of 2026-12-23 in five numbers ([how well](../research/data-pack/results/flight-1223.md)). **Corrected by flight 1 (F8, answers Q74)**: rolling winds the reaction wheels by 7.4 units a second at every speed, not by the metre; straight is limited by time (about 16 s from wheels at rest). Not fitted: a wall, a carpet, a start. **Against flight 2** (F9; [its report](../research/data-pack/results/flight-2-report.md), now with 2.4.0's own names and predictions): right about the drives and three of four turning laws; its soft turn is slower (3.1 s against 1.4) and its tyre creeps while the wheels wind (3 to 4° against 0.1°); its standing robot wanders less (2.4° in 4 s against 9.0). Not fitted again |
| Older builds, kept as they are | 2.2.0 (91,952 bytes, `7509a5e586f19d1ae0919c3c0d8fda87e0cbf8c6f750f63ed20ee1a303d21245`, commit `387732a`): never written, 2.3.0 contains it. 2.0.3 (79,360 bytes, `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab`). [Bench day 9's plan](../firmware/BENCH-DAY-9.md) was not flown: flight 1 takes its place, and its step 1 is still how a write is made |
| **App** | 0.6.2 released. On `main`, not released: the pages of 0.7.0, the wheel drawing, the end beep, replay on the Robot page, fast data with the law frame (25 a second unless 50 is switched on), the stop's mend, the easy start with its tone and "let go", five experimental settings and the data day's pattern (all off by default); **from F7: the black box fetched after each run and kept with the recording, the laws chosen by a flight pattern, five flight patterns (turns, drives, curves, roam, roam fast; refused until the day's sentence is typed), fast data in a flight at 25 a second unless the owner's switch says 50**; **from flight 1: frames to the unicycle go without response** ([decision 58](decisions.md)), and the released stick keeps the link while a black box arrives; **from F8 ([decision 59](decisions.md), [60](decisions.md)): the flight that runs itself ("Fly the day"), four joined patterns, the start asked once, the black box slot by slot, no run ended for the battery, the sentence kept until midnight, reconnect and go on, Space from any window during a flight**. Flown on flight 2, but for two parts: going on to the next run by itself, and the reconnect. **From F9 ([decision 61](decisions.md)): the button "Come home" and a map of home and the way back; flight 3's four patterns, each ending with it; Space between two runs no longer ends the flight; Enter does nothing on a flight day; "Fly the day" says why it cannot start.** The app's simulator plays 2.5.0, and a whole flight day can be tried in the demo mode |
| **Bike** | Works with the app as it was in 0.3.0; later versions have not run on it. Battery and charger need a check |
| **Demo page** | <https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>, published from `main` when its checks pass. Any firmware from 2.0.0 on, two side by side, six real runs; **2.5.0 with its laws to choose from, "Come home", a room with cushions, the wall and the roam**. Its robot is the one of the flight of 2026-12-23 with flight 1's rolling twist |
| **The app in the browser** (W1) | <https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/app/>: Balance Control's pages, tokens, wheel drawing and home map on the demo page's engine (2.5.0 in WebAssembly, the fitted robot): "Let go", pad, keys and touch, a push, "Come home", "Fly the day" (flight 3's four runs in the rebuilt room, a simulated owner), telemetry, the log, ten real runs replayed (four of flight 2), both themes. What was decided: [web/README.md](../../web/README.md#the-app-in-the-browser-siteapp-w1) |

- **The robot's front** (owner, 2026-12-22): the control board is at the **back**, the belt on the **left**, reaction wheel A in front and B behind. At rest it lies **on its back**.
- **Runs are made without the USB cable**, on a larger hard floor, the owner's wireless keyboard in hand; **Space is the stop there**. The balance point is a fixed property of the robot: no holds on flight days.
- **Two modes**: `claude` = clean-room, the only one that may change `firmware/`; `.\bench.ps1` = bench mode, with the owner's private folder. [Rules](../firmware-spec/CLEANROOM.md).
- **Tests**: 1,294 C#, 619 Python. CI runs on every push; the long firmware campaign every night, and it informs only.

## 2. Next, in this order

1. **Flight 3** with 2.5.0 ([plan](../firmware/FLIGHT-3.md), start prompt below): at most 30 minutes of the owner, one sentence, one click, four runs that go on by themselves, each ending with "come home". **A strip of tape on the floor and the phone's video judge the direction**: the robot's own heading cannot.
2. **A clean-room session on flight 3's data**: the wait before a turn (Q76: can the wind-up be faster on the real floor?), home's direction over minutes (Q75) and the slip at a touch (Q77); the model fitted to flights 1 to 3 with a run held out (not done in F9); the curves, untouched since 2.4.0; the one failure left in the simulated room (resting against a wall, turning there).
3. **App 0.7.0**: a [first pass of its readiness list](FINAL-REVIEW-F1.md#070-the-apps-parts-a-first-pass-s29-2026-12-22) is done, nothing is released.
4. The rest of the bench tests (B1 to B12) and upright tests (U2 to U9). **Bike**: battery and charger, then the released app on it once.

Later, not now (the owner, 2026-12-23): driving up and across a sloping board; outdoors with a laptop; firmware updates over Bluetooth, so that USB is never needed (a signing key and a sender, one approval at a time); the OLED screen. More: [roadmap](roadmap.md), [improvements](IMPROVEMENTS.md).

**Before a flight day**
- The session that leads it runs the quick suite, builds with `fill_and_build.py`, reads out the sum (it must be the one above), sets the owner's write tool to it, tries it on the simulated chip and locks it again afterwards. **It rehearses the whole day in the app's demo mode before it calls the owner.**
- A full battery and a second one, glasses, the wireless keyboard, **a strip of tape on the floor where every run begins, and the phone filming it**; no cushions. In the app: the experimental setting for the open firmware 2.x, supervised verification, the start by itself, "Play a flight pattern by itself", fast data at 25 a second (50 off).
- During a run nobody types to the session: Space is the stop from any window while the robot is armed or running. Between runs Space does not end the flight; Esc does.

## 3. Start prompts

**Flight 3** (`.\bench.ps1`, a new conversation, **Opus**; the same text is at the end of [FLIGHT-3](../firmware/FLIGHT-3.md))

> Read .claude/CLAUDE.md, docs/development/LEDGER.md and the private ledger, then docs/firmware/FLIGHT-3.md and F9-LOG.md. You lead flight 3. Model: Opus. No forks, subagents or parallel workers. You never change firmware/.
> 1. **Before you call the owner**: run `python firmware/scripts/quick_suite.py` (it must pass); build with `python firmware/scripts/fill_and_build.py` and read out the sum: it must be the ledger's. Then **rehearse the whole day in the app's demo mode** (`.\Start-BalanceControl.ps1 -Demo`, the Simulator page's 2.5.0 and its simulated owner): the day's sentence, "Fly the day", four runs that go on by themselves, each ending with "come home"; once more with a run that breaks off and with a lost link; Space between two runs (the flight stays) and Space in a run (it ends); Enter (nothing). Mend in the app what sticks, run its tests, and only then call him. Tell him in five lines what he will see differently (FLIGHT-3.md has them).
> 2. **With the owner**, after his sentence "I approve the flight day for <date>": the write as on flight 1 (set his write tool to the sum, try it on the simulated chip, lock it again afterwards), then the plan's steps 2 to 7. Nobody types to you during a run: Space is the stop. Ask him to stand it on the tape for each run and to keep the phone filming.
> 3. **Afterwards**: for each run ask two things only, one at a time: is the wheel on the tape, and does it point along it? Take the video's last picture of each run if he gives you the file. Run `flight_report.py` on the day's recordings, write the log (docs/firmware/history/FLIGHT-3-LOG.md: every start, each line of the plan's two tables against what was flown, home and silk), update both ledgers, commit as ED, push with `.\scripts\push.ps1`.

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
| **One typed sentence approves a flight day**: the write and every run of its plan | 2026-12-23, the same order | "I approve the flight day for <date>", typed on the day, to the session and in the app. F8: typed once in the app, it holds until midnight, also over a restart |
| **The flight that runs itself**; the start asked once (2.4.0 waits); the black box slot by slot (`79 78 62 00 0S`, `79 78 62 00 FD`); a turn asked with the wheels up to 80 under every law; no run ended by the app for the battery, arming from 23.1 V; focus loss ends no flight, Space from any window; reconnect and go on | 2026-12-24, the owner's order F8 | the day's sentence, one click and the checklist once; every stop of the owner ends the flight; every readiness check at each arming; only after a 2.4.0 was read in the same connection; the robot's own battery stop stays. Full text in `.claude/CLAUDE.md` |
| **Open firmware 2.5.0: "come home"** (the one frame `79 78 64 00 00`), by the button or as a step of a flight pattern; **Space between two runs, not armed, no longer ends the flight** (in the app's window it still sends its stop; from another window it is not taken); **Enter does nothing on a flight day**; flight 3's four patterns; **SF-21 is not sacred** | 2026-12-24, the owner's order F9 | only after a 2.5.0 was read in the same connection, in a supervised run, the stick released; every stop holds and a direction key ends it; never `64` with another argument. Armed or running, Space stops from any window and ends the flight as before; Esc, STOP and a spoken "stop" always. A fallen, lifted or airborne robot still switches its motors off. Full text in `.claude/CLAUDE.md` |
| The app writes to the unicycle without response, the same frames; the guard test changed to match | 2026-12-24, asked on flight 1, the owner: "yes" | the unicycle only ([decision 58](decisions.md)) |
| The bike by app or toolkit | 2026-12-11 | speed 7.00, steering 3.00, no tuning frames |

**Approved for no day in advance: any write of firmware and every flight pattern.** From F7 on one sentence, typed on the day, covers the write and all runs of that day's plan ([FLIGHT-1](../firmware/FLIGHT-1.md)); the app refuses the flight patterns without it. The data day's pattern keeps its own sentence.
[The sentences of bench day 9](../firmware/APPROVALS-DAY-9.md) were never typed: that day was not flown.
**Never without a new written plan and approval**: flashing; unicycle keys 3 and 9; writes to `FFE2`; tuning frames to the bike; anything over USB but the read-only dump; runs over 420 s; another pattern.

## 5. Active limits

| | Bike | Unicycle |
|---|---|---|
| Battery | 3.7 V per cell to send | **23.1 V to arm**; in a run the app only says "battery low" under 23.0 V (F8); the robot stops itself at 22.2 V for 5 s |
| Telemetry age | 0.3 s | 0.6 s |
| Gap between frames | 50 ms | 200 ms |
| No input | stop after 0.3 s, disarmed after 5 min | stop after 0.3 s; run limit 3, 10, 30, 60, 120 or 420 s |
| App's stops | speed 7.00, steering 3.00, upright 78° to 98° | reaction wheel above 100, 8° of lean; a turn 0.6 s or 30 gained (in a flight pattern with a turning law 1 to 3: asked with the wheels up to 80, and not released in a curve) |
| Start | on the guide's cue | 2.1.1: within 1° for 1.5 s; by itself within 2° for 1 s. **From 2.2.0**: within 3.5° sideways and 4.5° front to back over two status lines, by itself or by Enter. **From 2.4.0**: asked once when it is raised within 6.5°; refused only after 11 s |
| Firmware's own | none | wheel 90 for 1 s, 100 for 0.5 s, 110 at once; 15° of lean; motors off 3.0 s after the last frame (**2.2.0: 1.0 s**). 2.2.0's start: window 4° and 5°; in the hand each reaction wheel within 12 and the drive within 8; reason 11 for A − B of 70 or a drive of 15 in the hand, or no stand within 10 s. **2.3.0**: all of these as they are; SF-21 (drive wheel without hold) waits during a sweep and a wall's retreat; its drives plan 8, 16 or 21.5 counts a tick under SF-5's 25. **2.4.0**: a start waits up to 10 s for a moment in which the robot heads to within 5° of its zeros, slower than 40 °/s, wheels below 8; the catch may use 3000 units/s² for 0.5 s; every other stop and limit as it is. **2.5.0**: SF-21 also waits while a touch at a wall is answered, 3 s at most in a row; the lean stop and the wheel-speed stops wait for nothing. Its drives slow beyond 0.7 m from home on the way out and walk from 1.0 m, and walk within 0.5 m of a place it was touched before; "come home" drives at 0.21 m/s at most and gives up after 60 s or 5 tries |

The app gives a write up after 0.3 s and remakes a link whose write is unanswered for 1.0 s. "Bench day" (experimental, off) stops at 90 after 3 s, 100 at once and 5° of lean. **The power switch is the only sure stop.**

## 6. Known gaps

**On the robot**
- **2.5.0 has never run on the robot**: everything said of it is simulation. The model's 2.4.0 does what the real one did on flight 2 in kind and size (17° and 0.5 m off after 24 turns against 4 to 39° and 0.4 to 0.75 m), but it was never fitted to a wall, a carpet's edge or a start.
- **The direction cannot be proved from the robot's own data**: its heading is the gyro's alone. After minutes of roaming it is 3 to 6° off and says 3 at most (Q75). Flight 3's tape and video judge it.
- **A turn waits 1.4 to 2.9 s** before it moves: the soft turn winds its wheels up first, standing (Q76). Smoother, and slower than flight 2's 0.3 s. About 3 dashes in 10 end before their 4 s, by themselves, with the reaction wheels spent.
- **A wall at 0.3 m/s** still ends about 1 simulated run in 6; at a walk none of 16. **A touch moves the tyre**, and home's count does not know by how much (Q77). A softer edge than flight 2's carpet (a jolt under 45 °/s) passes unfelt.
- **F8's flight that runs itself was never seen going on by itself on the robot**: flight 2 ended each flight by a Space typed into another window between runs (that rule is changed in F9). The reconnect is unseen too.
- **Curves**: as 2.4.0 had them, untouched and unmended; not in flight 3. Only the dash to the left drives an arc.
- **The start sideways**: the catch is sure to 3°, 4 times in 5 at 4°, half the time at 5°: a degree costs 15 to 30 of the wheels' 90 units. The window lets the wheels try there. With his recorded hands 65 of 80 simulated holds end standing.
- **Straight has a time, not a length** (F8, from flight 1): rolling winds A + B by 7.4 units a second at every speed; about 16 s from wheels at rest, and a leg back gives it back. Top speed stays 0.30 m/s: the drive wheel peaks at SF-5's limit.
- **Reaction wheels in 2.5.0's runs**: 71 in the middle, 85 at most in the simulated room (the stop: 90 for 1 s). Standing, they stay as the last move left them, up to about 45 each on the side the next drive wants.
- **2.2.0's parts, on the robot since flight 1**: the stop 1.0 s after the last frame worked four times (motors off about 1.2 s after the last answered frame). Q69 and Q70 are accepted (the owner, 2026-12-23): about one clean release in 10,000 to 20,000 is ended. Q71: rates, not single robots; the two long gates report.
- **The stop that did not arrive** (bench day 8, run 3) is mended in simulation, unseen on the robot ([F6](../firmware/F6-LOG.md)). From Space to motors off: 0.05 to 0.3 s on a healthy link, 0.83 s at the longest the app allows; in that fault 1.0 s from 2.2.0 on (3.0 s with 2.1.1).
- **The link**: seven stalls on flight 1, none on flight 2 with writes without response (seven runs, 12.6 minutes, at 25 a second). 50 a second is unproven in a long run. For the unicycle "acknowledged" only means that Bluetooth took the frame.
- The link-loss stop has been seen six times (after 3.0 s with 2.1.1, about 1.2 s with 2.3.0). The stop on a frozen sensor is untested. Both are backups. 2.0.4, 2.1.0 and 2.2.0 have never run there.
- The longest control step is 2.13 ms of a budget raised to 2.5 (Q73; SF-10 unchanged). The quick suite does not run the long gates of F6's table: they run at night and inform.
- The turning peaks at 141 to 147 °/s on the robot, in simulation at 149 °/s over 20 ms (153 in one robot in twenty), where SF-8 calls a step of 150 between two readings a broken sensor. No simulated robot was stopped for it; SF-8 stays (Q64), and `run_line.py` tells the peak after every run.
- **M20, M6's speed and `false_stops.py` are judged over many sets of noise against 2.0.4** (the CoS's decision; for M6 it is Q65, confirmed on 2026-12-23). By the old rule 2.1.1 fails M6 by one count on one plant.
- Never tried: the two diagonals backwards, a full turn in one go, the stops of "Bench day", a spoken stop over the motors.
- The unicycle's own button is not covered by any check of the app.
- The end beeps played with the owner at the robot on bench day 8; whether they were heard there was not answered.
- USB keeps a board powered with the switch off: settings in RAM survive until both are off.

**The bike**: its firmware has no command timeout; its voltage collapses while the reaction wheel runs fast; one charger did not charge.

**In the repository**
- **The app in the browser** (W1) is tried in Chrome or Edge only (`look.mjs app`, desktop and a phone's size with touch): no Firefox, no Safari, no real phone, no screen reader, and its voice was only switched, never heard. Its "Fly the day" is the model's room, not the owner's.
  It is a second writing of the app's run logic in JavaScript (`web/site/app/session.js`): when `SafetyController` or `TestPattern.FlightDay` change, it must be changed by hand, and no check compares the two.
- **A possible fault in the app's wheel drawing, unverified** (W1, read in the source, not seen on a screen): the belt's teeth are a pen with dashes of 0.55 and gaps of 0.75 line widths (`WheelSchematic.cs`, `teeth`) and no `DashCap`. WPF's default cap is square, half a width
  on each end, so the teeth would run into one band and the belt could not be seen to move. The warn band (1.1, 1.1) would close up the same way. To look at in a bench session at 200 %; the browser's drawing shows the teeth as written.
- Dependabot's app update (pull request 3: Microsoft.Extensions and System.Speech from 10 to 11) **stays open** (the CoS, 2026-12-23): it does not compile, four possible null references in `WindowsVoice.cs`. That is voice code, to be changed with a voice test, not in passing.
- The app's screenshot run at 200 % is slow (up to ten minutes) and fails when two run at once. One theme at a time.
- In every drive of the test pattern the app leaves 0.24, 0.24, then 0.40 s between frames. No frame is missing: that is its designed rhythm, inside the firmware's 0.6 s (S29, a test holds it).
- `docs/firmware/WORKPLAN.md` is finished but stays where it is: a comment in `firmware/core/modules.h` names it, and the proof of the sensor's delay holds the checksum of that folder.
- With the law frame the state frame comes once in two seconds: after 0.64 s without fast data a reader finds the robot's clock again up to 2 s later, not 1.

**For the owner to decide**: whether the flight that runs itself stays experimental; SF-5's 25 counts a tick if more than 0.3 m/s is wanted (Q72); a stop that need not wait for the 200 ms between frames (up to 0.2 s sooner; an approved limit); whether "Run again with Enter" stays experimental; whether the data day's pattern is approved for good; whether the app may ever send the open firmware's save (`30`) and update (`50`) commands.

## 7. How things are done here

- **Push** with `.\scripts\push.ps1 [branch or tag]` only: it scans every new commit for private things, and any hit blocks it. The same scan runs on GitHub. In a fresh clone the hook is off until that script ran once.
- **Commit subjects have at most 72 characters**; details go in the body. Published history is never rewritten. `main` and the `v*` tags are protected.
- **Links** are checked in CI: `python .github/scripts/check_links.py`.
- **Release** only on the owner's word: the version in `app/Directory.Build.props`, `toolkit/pyproject.toml` and `toolkit/src/stm32bc/__init__.py`, its changelog section, push `main`, run the Release workflow by hand (a dry run), then push the tag `v<version>`.
  `BalanceControl.exe` keeps that name: the README's download link depends on it.
