# Work plan: the app, 0.7.0

2026-12-19, review F1. Ranked tasks for **Opus 5.5 High** and **Sonnet 5.5 Medium**, from the [brand](BRAND.md), the [design system](DESIGN-SYSTEM.md), the [screen specs](SCREENS.md) and the
[bench day 2 review](../firmware/history/BENCH-DAY-2-REVIEW-F1.md).

**The headline: 0.7.0 puts the robot on the screen.** First what bench day 2 needs from the app (group A), then the picture on the Drive page and the screens round it (group B), then the look (group C).
Nothing in it changes what the app may send.

## Rules for every task

1. **The safety rules stand** (`.claude/CLAUDE.md`, [safety](../guides/safety.md)): one write path through the safety controller, the frame whitelist, caps, dead-man, stop on leaving the Drive page, Space and Esc
   everywhere. No task adds a frame, a key or a way to arm. A task that seems to need one stops and asks the owner.
2. **Never under `firmware/`.** App work is bench-mode or plain work; firmware is clean-room work ([PLAN-F1](../firmware/history/PLAN-F1.md)).
3. **No robot** unless the owner is there and the task says so. Everything here is built and shown against the simulator and recordings.
4. Use the design system; add to it before working round it. A screen is finished by the seven points at the end of [SCREENS](SCREENS.md#what-finished-means-for-a-screen).
5. `.\scripts\build.ps1 -Test` green (850 C# tests today, 616 Python), then the screenshot run in light, dark and contrast; look at the pictures.
6. One task, one commit, with what was checked. Push only with `scripts/push.ps1`.

**Who**: *Opus* = Opus 5.5 High: anything near the run, the start, the firmware's state, sound, or a new drawing. *Sonnet* = Sonnet 5.5 Medium: a change with a clear before and after that the tests and the
screenshots can judge.

## A. Before bench day 2

*Done on 2026-12-19 (S19), A1 to A6, and C2 with them: tests, the simulator and the screenshots, not a robot. Decision [47](../development/decisions.md).*

| # | Task | Who | Why | Done when |
|---|---|---|---|---|
| A1 | **"Confirmed" as plain as "on trial".** A banner on the Dashboard and the firmware page while the firmware reports "on trial", and one line that stays when it has confirmed itself. When the firmware refuses a start, say its reason where the start was pressed ("Not started: the firmware is on trial") | Opus | the day's GO list has "on trial gone" as a line; today it is one flag text among others | simulator with firmware 2.0.0 on trial, confirmed, and refusing; three screenshots; Narrator announces the change once |
| A2 | **Level, seen.** In the countdown and the start guide: the two leans as `AxisBar`s against the day's learned balance point, full scale 2°, with "Level" at 0.5° sideways and 1° front to back; the count does not reach "Go" while not level, and says which direction | Opus | review F1: half a degree off sideways costs more wheel speed than half a second late | simulator: held 0.4° off counts, 0.6° off does not; the window itself (the firmware's and the app's start rules) is unchanged |
| A3 | **Sound check.** Before the first count of a session: the app says one word, the owner confirms at the robot that it was heard; where a microphone is on, measure the time from the word to hearing it and show it | Opus | the day asks whether "Go" is early enough and "stop" is heard over the motors | the delay is shown in ms and written to the recording; with no microphone the check is the owner's yes alone |
| A4 | **After a stop, the reason.** The run card shows, until the next arming: who stopped it (the app, the firmware, the owner), the number that tripped with its limit, the firmware's own reason in words, the run's length | Opus | today the reason is in the event log and the health line; on the day it is the first thing asked | every stop of the simulator (lean, wheel, time limit, Space, link, firmware reason) has its sentence and a screenshot |
| A5 | **What the firmware says about its own timing**, where it reports it: the longest control step and the length of the last soft start, on the firmware page and in the recording | Sonnet | the GO list has "longest step at most 2.0 ms" and "soft start ended within 1 s" | shown when reported, "not reported" otherwise; no new command is sent for it |
| A6 | **The wheel limit's words** (Q45): once the owner has answered, the legend, the announcement and the stop sentence say the same limit the app applies | Sonnet | the app stops at 60; the plan now says 60 at any time, 40 after 2 s | one source for the number; `WheelGaugeTests` hold it |

## B. The robot on the screen

| # | Task | Who | Why | Done when |
|---|---|---|---|---|
| B1 ✓ | *Done (S22), simulator only.* **The picture on the Drive page.** `RobotScene`, compact, names off, the two leans under it, top left; the run's time as a bar with the time at which it stops ([Drive](SCREENS.md#drive)) | Opus | leaving the Drive page stops a run, so a live run can only be watched there | the run's states in the screenshot run; the page still fits 960 × 640 at 200 % by scrolling, STOP never moves; no change in what is sent (`SafetyWiringTests`) |
| B2 ✓ | *Done (S22), simulator only.* **The first screen** ([Connect](SCREENS.md#connect)): not connected shows the mark, the tagline, Find robots and the demo, the last robot first, the steps of connecting as they happen | Opus | a dashboard of dashes is the first thing a new user sees today | first run, scanning, nothing found (three causes), connecting step by step, reconnecting: all in the screenshot run |
| B3 ✓ | *Done (S22), simulator only; slots, checksum and starts left wait for a firmware that reports them.* **The Firmware page** ([Firmware](SCREENS.md#firmware)): running program, trial banner (with A1), the safety rules as sentences, last stop, the belt values; slots and checksum where reported, "this firmware does not say" otherwise | Opus | the owner must see which program runs and in what state, without reading flags | components `SlotCard`, `FlagList`, `TrialBanner` in the design system; the page never offers save, update or a command outside the whitelist (source guard test) |
| B4 | **`RobotScene`, next steps**, each its own commit: (a) after bench day 2 confirms the signs, "left / right / forward / back" in the picture and the cards; (b) the heading as a mark on the teal ring, with firmware that reports it; (c) ✓ *(S22)* the picture frozen at a stop, with "where it was when it stopped"; (d) the motors' own commands in place of the worked-out push, where reported; (e) ✓ *(S22)* a second view, from behind | Opus | the picture is honest about what it does not know yet; each of these removes one "not yet" | each with a test in `RobotSceneTests` and a screenshot |
| B5 ✓ | *Done (S22), checked on the two public sessions of the real robot.* **Recordings** ([Recordings](SCREENS.md#recordings)): each row says what happened in one line; "Play on the Robot page"; then the timeline (`RunTimeline`) with events and three traces; then two runs side by side | Opus (timeline, side by side), Sonnet (row text, the button) | finding a run again and seeing why it ended is what recordings are for | the public data pack's three runs each get a true line; a replay never sends (existing tests) |
| B6 ✓ | *Done (S22), simulator only.* **Countdown** ([Countdown start](SCREENS.md#countdown-start)): the word in Bahnschrift with the bar that runs down; after "Go" the picture and the run's time | Opus | the bar shows how long is left; the word alone does not | reduced motion: the bar steps once a count, nothing pulses but the word |
| B7 ✓ | *Done (S22), simulator only.* **Test conductor** ([Test conductor](SCREENS.md#test-conductor)): steps as dots, one sentence of at most twelve words, the compact picture, what was heard and what was done with it, a filling bar for a step that waits, the summary at the end | Opus | read from two metres with both hands on a robot | every script in `Conductor/Scripts` checked against the twelve words; the conductor still never gets the safety controller (test) |

## C. The look

| # | Task | Who | Why | Done when |
|---|---|---|---|---|
| C1 ✓ | *Done (S22) for light and dark; a contrast theme keeps the system's colours.* **Ink for controls** (owner question D2): the accent of buttons, toggles, the selected page and focus is `Brush.Ink`, not the Windows accent; in `ThemeController`, for light, dark and contrast | Sonnet | colour then always means an axis or a state | contrast of the primary button's label at least 4.5 : 1 (test); the screenshot run looked at in all three themes; a contrast theme switched on while open still recolours |
| C2 ✓ | *Done (S19).* **The new icon** (owner question D3): `Assets/make-icon.ps1` draws the mark of [`mark/make-mark.ps1`](mark/make-mark.ps1); all sizes and the `.ico` | Sonnet | the mark is the robot's own outline | the icon at 16, 24, 32, 64, 256 looked at on a light and a dark taskbar |
| C3 ✓ | *Done (S22).* **Charts by axis**: on the Telemetry page each trace takes the colour of the axis it shows; a robot with one balancing axis keeps today's | Sonnet | one colour for one axis everywhere | `Brush.Chart.*` map to `Brush.Axis.*` by what the profile says the trace is; high contrast still tells the traces apart by dash |
| C4 ✓ | *Done (S22).* **Settings**: Experimental set apart, each switch with its three sentences (what it turns on, what was tried and where, what stays forbidden); About with the mark and the tagline | Sonnet | a fence round what is not finished | the sentences agree with the ledger's "tried on" facts on the day of the commit |
| C5 ✓ | *Done (S22); 0.34 MB.* **The renders in the app**: `model/export/app/robot-dark.png` and `robot-light.png` on the first screen and in About, by theme | Sonnet | our own picture of the robot, where a new user meets the app | the exe grows by less than 1 MB; high contrast shows the mark instead |
| C6 ✓ | *Done (S22): 66 mm across, 165 mm high, as measured on 19 December.* **Measured sizes**: when bench day 2 has the drive wheel's size and the sensor's height, put them into [`model/dimensions.json`](../../model/dimensions.json) with `"measured": true`, change `RobotShape` to match, run `model/build_robot.py` and the tests, commit the new pictures | Sonnet | the pictures say "assumed" until then | `AxesTests` hold the two equal; the README's list of assumed sizes is shorter |
| C7 ✓ | *Done (S22) for the pages; the safety controller's own messages were left as they are.* **Words**: every page's text against the voice's table; one name for one thing (the list in [BRAND](BRAND.md#voice)); the guides and the screenshots in `docs/` follow the new pages | Sonnet | the app and the documentation must say the same | a list of every changed string in the commit message |

## Order

A1 to A6 before bench day 2. Then B1, because it is what the owner looks at during the day's runs; if it is ready before the day, it is tried in the simulator and on a replay of bench day 1 first, and used on the day only
if the owner says so. C1 and C2 as soon as the owner has answered D2 and D3, in one commit each, since they touch every screenshot. The rest in the order of the tables.

## Not in 0.7.0

- A live three-dimensional model in the app (the glTF in `model/export/` is there for it). The drawn picture is sharp at every size, follows the theme and high contrast, and costs nothing to ship; a rendered one
  would need its own lighting for three themes. Look again when the robot's real shape is measured.
- Tuning from the app, saving anything to the robot, firmware updates from the app: not allowed by the rules, and not planned.
- A new name. The app stays Balance Control ([BRAND](BRAND.md#names)).

## Answered (CoS decision, 2026-12-19)

| # | Question | Answer |
|---|---|---|
| D1 | The app keeps its name | yes |
| D2 | Ink instead of the Windows accent for controls (C1) | yes |
| D3 | The new mark as the app's icon (C2) | yes, with 0.7.0 |
| D4 | The Robot page stays as a page of its own beside the picture on the Drive page (B1) | yes: it serves a robot held in the hands, a replay, and showing the robot to someone |
| Q45 | The app's wheel limit against the firmware's rule (A6) | the app keeps 60 at once; the firmware's rule stays as it is |
