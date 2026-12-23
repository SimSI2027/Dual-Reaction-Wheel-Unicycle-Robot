# Key screens

2026-12-19, review F1. A spec for each of the eight screens that matter, built from the [design system](DESIGN-SYSTEM.md) in the [brand](BRAND.md)'s voice. **Built** says what is in the app
today; **To do** is in the [work plan](WORKPLAN.md) with its rank.

The safety rules are not design choices and no screen changes them: one write path through the safety controller, arming by checklist, the dead-man, Space and Esc as stop everywhere, stop on leaving the Drive page.
A spec that seems to need a rule changed is wrong.

**What every screen shares**

```
+------+---------------------------------------------------------------+
| nav  |  Title                                    [state of this page]|
|      |  One sentence: what this page is for                          |
|      |                                                               |
|      |  [ the one thing: a picture, a number, a list ]   [ beside it]|
|      |                                                               |
+------+---------------------------------------------------------------+
| Connected · Disarmed · health · battery · link               [ STOP ]|
+----------------------------------------------------------------------+
```

- Left aligned, one column of content up to 1240 px, cards 16 px apart. The status bar and STOP never move.
- One primary button at most. One banner at most, the most serious.
- Every state of a page is in the screenshot run (`--screenshots`), in light, dark and contrast.

---

## Robot

**The reference screen: built, and the pattern for the others.** `Views/Pages/RobotPage.xaml`, `Controls/RobotScene.cs`, `Controls/AxisBar.cs`, the `AxisCard` template, `Core/Telemetry/Axes.cs`.

![The Robot page, dark](../screenshots/state-replay-robot-dark-100.png)

**A recorded run** (S24, `RunReplayPanel`, `RunReplayChart`, `TrackChart`, `RunReplayViewModel`, `Core/Recording/RunTrack.cs`): the charts take the place of the three cards, so robot and charts are seen at once; the controls stand under both.
One moment feeds all of it: the leans, the three wheels at their real speed, the line in the charts and the number of each lane. The pill says "Recorded, not live". Files of their own, because they have buttons and this page has none; none of them can send.

![The 120 s run of 20 December 2026, replayed](../screenshots/state-robot-replay-dark-100.png)

**For**: seeing what the robot has to do, all of it at once: one wheel on the floor, upright in two directions, with three motors.

```
Robot                                                      [ 5 Hz ]
One wheel on the floor, upright in two directions at once. …

+-----------------------------------------+ +----------------------+
|              Turning (teal ring)        | |▌Sideways        roll |
|            A  /\  B   reaction wheels   | |  +1.4°  from the …   |
|           (blue arrow across them)      | |  ────────●━━──────   |
|          ┌───────────┐  body plate      | |  Reaction wheels A−B |
|              ( O )   drive wheel        | |  +12 speed  +35 push |
|   ·········(violet arrow round it)      | +----------------------+
|  ---- floor: blue line sideways,        | |▌Front to back  pitch |
|       violet line front to back,        | |  …  Drive wheel      |
|       rings 2° 5° 8°, the weight's dot  | +----------------------+
|  Leans up to 10° are drawn 4 times …    | |▌Turning          yaw |
+-----------------------------------------+ |  …  A + B            |
                                            +----------------------+
+----------------------------------------------------------------+
| How it stands: ■ sideways … ■ front to back … ■ turning …      |
+----------------------------------------------------------------+
```

**The picture** (`RobotScene`), in three dimensions, from the numbers in [`model/dimensions.json`](../../model/dimensions.json) (a test holds the app's copy equal):

| Element | Shows | Rule |
|---|---|---|
| The robot | leans sideways and front to back about the point where the wheel touches the floor | leans up to 10° are drawn 4 times larger, held at 40° in the drawing until the lean itself is larger; never through the floor. The page says so |
| The plumb line | true vertical through that point | dashed, ink. What the robot looks for |
| The floor | a blue line sideways, a violet line front to back; rings at 2°, 5° and the lean at which the app stops the run | the stop ring is dashed. Ring sizes follow the same enlargement |
| **The weight's dot** | where the robot's weight is over the floor, with one bar along each line | the two bars are the two leans. Balanced means the dot on the point. This is the one element to look at |
| Three arrows | what the motors do: round the drive wheel (violet), across the two reaction wheels (blue, A − B), above the robot (teal, A + B) | length = the push, growing with its square root to full at 200 a second; under 2 a second none. Each has a faint track and a tick at nothing |
| The wheels | turn with their readings | positive is clockwise as drawn |
| Names | "Sideways", "Front to back", "Turning", "A", "B", the rings' degrees | every colour is said in words |

**Push**: a wheel pushes the body only while its speed changes. The status line carries speeds, about five a second; the push is the change between two lines, a second, eased over 0.4 s. It is the nearest thing to the
motors' force that the status line gives, and the page says it is worked out. Where a firmware reports what it commands its motors, show that instead and drop "worked out" (To do, with the open firmware).

**States**: live; a recorded run; no live readings (the robot upright and greyed, numbers as dashes); a robot without three axes (a card that says what the page is for, no picture).

**Behaviour**: the page only shows. It has no button, and a test holds that it cannot reach the safety controller. Values glide in 0.15 s; with reduced motion they jump and nothing turns.

**Narrator**: the picture is an image named "The robot, drawn, with its three directions"; its help text is the three axes in words ("Sideways: lean 1.4 degrees, reaction wheels, a minus b 20, push 35 a second…"), read on
request, never with every number. Card titles are level-2 headings.

**Known limits, and To do**

1. **A live run cannot be watched here**: leaving the Drive page stops the run, by rule. So the picture belongs on the Drive page too (next section). This page serves a robot held in the hands, a replay, and
   learning what the robot does. A real run can be watched here afterwards (above).
2. A positive reading is a lean to the robot's left, and towards its front (the plant model and the hold-steady guide agree, [body.py](../research/data-pack/model/body.py)). The picture follows that since S24; before, sideways was drawn the other way round. The words still name no side.
3. No heading: the status line has none. With the open firmware's turns, show the heading as a mark on the teal ring.
4. The picture is the solid model of [`model/`](../../model/README.md) since S24: clear reaction wheels like a roof, A in front, the belt, the board; each wheel turns at its real speed and is smeared when it is fast. With a contrast theme, and in the small picture on the Drive page, the robot is drawn in lines. Of the shape only the drive wheel and the sensor's height are measured. Change `dimensions.json`, run the script and the tests.
5. The picture kept at the moment of a stop stands on the last run's card on the Drive page since S22. When no reading came with the stop, the card says "the last reading that arrived before it stopped".
6. A view from behind, for someone who stands there: one switch in Settings, for every place the picture stands ([picture](screens/robot-behind-light.png)). Its front is the side that positive front-to-back readings
   lean to.

---

## Drive

**For**: arming, starting, driving and stopping, with both the robot and the screen in view.

**Built** (S22): one order, by what is needed when. The eye goes to the robot; beside it, under STOP, what state it is in and how long it still runs.

![The Drive page during a run, simulated](screens/drive-run-light.png)

```
Drive
+--------------------------------------+ +-----------------------------+
|  (guide and warnings, when there are)| | [ STOP ]                    |
|        [ RobotPicture ]              | +-----------------------------+
|        three arrows, weight's dot    | | Running · Supervised        |
|                                      | | [ Arm… / Disarm ]           |
| ■Sideways  ■Front to back  ■Turning  | +-----------------------------+
|  +0.3°      −0.2°           0        | | Run            0:12 of 0:30 |
|  push bar   push bar        push bar | | ━━━━━━━━━━──────────────    |
+--------------------------------------+ | Stops by itself at 0:30.    |
|  Start and stop, setup while disarmed| +-----------------------------+
|  Wheels: drawing to scale, limits    | | Keyboard, controller        |
|  Direction pad, last frame           | |                             |
+--------------------------------------+ +-----------------------------+
```

The wheels card stays in the wide column: its drawing with the limits needs more than the side column has. Since S28 the drawing is a side view to scale that moves as the data says ([decision 54](../development/decisions.md)): each wheel the way and as fast as the real one, the motors' pushes, the belt, the floor and the lean; the three rows with their trends are under it. A robot without three axes has no picture; its page starts with the direction pad.

| # | Change | Why |
|---|---|---|
| 1 | Built: the picture (`RobotScene`, compact, names off, the three axes with their pushes under it) takes the top left | it is what the eyes return to between looks at the robot |
| 2 | Built: the run's time as a bar that fills, with the time at which it stops | "26 s left" is the number asked for most during a run |
| 3 | The wheels card keeps its own drawing: it is the only place that shows the limits and who stops where | the picture shows what happens, the wheel drawing how close to a stop |
| 4 | Built (A4): after a stop, the reason takes the run card's place until the next arming: who stopped it (the app, the firmware, the owner), the number that tripped, the firmware's own reason in words | today the reason is in the event log and the health line |
| 5 | The wheel limit question (Q45) is settled before the limit's text changes | settled 2026-12-19: the app keeps 60 at once, and every text takes it from one place (A6) |

**Keyboard**: unchanged. W A S D and the arrows drive while held; Space and Esc stop; Enter arms from the dialog only. Tab order: arm, start, pad, the rest.

**States to keep in the screenshot run**: disarmed, arm dialog, ready, let go, running, wheels turning, stopped with a reason, battery trip, monitor only, replay.

---

## Connect

**For**: getting from "the app is open" to "I see my robot's numbers", and saying plainly that nothing is sent.

**Built** (S22), in the Dashboard's place while there is no robot: the mark, the tagline and the robot's picture; the robot used last with one button; Find robots and the demo; the picker; the steps of connecting as they happen and the
one that failed; the three usual causes when nothing is found. The gauges come with the first connection and stay while the app reconnects or has lost the robot.

![Not connected, the robot used last is offered first (simulated)](screens/connect-dark.png)

![Connecting, step by step (simulated)](screens/connecting-dark.png)

- **"Nothing that moves it is sent until you arm."** The old sentence, "nothing is sent until you arm", was not true for the unicycle: after switching on the app may send it the calm settings by itself.
- The last robot is kept by name and type, never by address. If two in range have that name, the list is shown instead.
- The last step, "Its program read", is only there for a robot that says its program.

**Narrator**: each step of connecting is announced once. The picker's rows never show a full address (tested).

---

## Countdown start

**For**: starting with both hands on the robot and nobody at the keyboard. See [the guide](../guides/countdown-start.md).

**Built** (S19 and S22): a view over the whole window. The word in Bahnschrift with a bar under it that runs down to "Go!" (`CountdownWord`); both leans against the balance point measured that day, with "Level" or "Not level"; the robot
now; "Space, Esc or STOP end it at once"; a pill when the voice is not complete. After "Go!" the robot's picture stands beside the word and the run's time takes the place of the two leans. The sound check before the first count is on Drive.

![Three, with the bar still full (simulated)](screens/countdown-light.png)

![After Go: the same view serves the run (simulated)](screens/countdown-run-light.png)

- **The bar has no clock of its own.** Each word of the count sets it anew, and any other word ("Wait.") takes it away, so it cannot show another time than the one that is said. With reduced motion it steps once a word.
- The count itself, its words, its beat and what ends it are as they were.

**Sound and screen**: every word is on the screen at the moment it is spoken. Voice can never arm or start; a spoken "stop" is an extra stop only.

---

## Test conductor

**For**: hands-on tests led by voice, the owner at the robot. See [the guide](../guides/test-conductor.md).

**Built** (S16 and S22): the conductor page (scripts, run) and the at-the-robot view: the steps as dots, the instruction at 56 px, the robot's picture with its leans beside it, what was heard and what it did for two seconds under the
instruction, a bar that fills while a hold is waited for, Done / Repeat / Back / Skip / Arm…, and at the end one screen with what was done, what was left out and the recording's name.

![A hold is waited for (simulated)](screens/conductor-hold-light.png)

![The end of a test (simulated; most steps left out)](screens/conductor-finished-light.png)

- **At most twelve words are spoken**, held by a test over every script. Often that is two or three very short sentences, not one: "Hold it upright, quite still. At the tone, let go at once." What else there is to say is under it, smaller.
- The bar belongs to the ten-second holds of the balance point. It only shows; `BalancePointCheck.Record` still decides. The one second before a start by itself has no bar: only the safety controller knows it, and it was not opened up for a picture.
- In a small window or with large text the picture goes and the numbers stay, so that the instruction is never cut (`Room`, from 1100 × 640 on).
- A test that is ended early closes without the summary.

**Rules that stay**: the conductor never gets the safety controller. Checklist points may be confirmed by voice, one by one; arming needs a key.

---

## Firmware

**For**: knowing which program runs on the robot, whether it is the one that was meant, what state an update is in, and what the firmware's own safety rules say.

**Built** (S22): the page "Firmware", in the menu for every robot that said which program it runs: the running program, the trial banner, the safety rules as sentences, the last stop. With the experimental support on, also the
reports, the timing and the two drive belt values with Set.

![The Firmware page, a simulated open firmware on trial](screens/firmware-trial-dark.png)

**The rules are what the app knows for the reported version**, and the page says so: no firmware lists them itself. A tick means the version is known to have the rule; "Not reported" never gets one.

**To do** as soon as a firmware reports them: slots, checksum with Copy, starts left in a trial. Until then the cards say "This firmware does not say". The values in the sketch are examples of the form, not readings.

```
Firmware                                             [ On trial ]
+---------------------------------------------------------------+
| ▌On trial. It becomes the robot's program after it has run    |
|   for one minute without a reset. 2 of 3 starts left.         |
|   Leave it lying, switched on, cable still.                   |
+---------------------------------------------------------------+
+------------------------------+ +------------------------------+
| Running now                  | | The other slot               |
| Open firmware 2.0.0          | | Reworked firmware 1.0.0      |
| Slot B · built 2026-12-17    | | Slot A · confirmed           |
| 3f9a 41c0 … e21b  [Copy]     | | 8b02 77de … 0c4f             |
| ✓ the same as the file …     | | The way back                 |
+------------------------------+ +------------------------------+
+---------------------------------------------------------------+
| Safety rules it reports                                       |
| ✓ Stops at 15° of lean      ✓ Stops when the link is lost 3 s |
| ✓ Stops a wheel at 60/1 s   – Sensor check: not reported      |
| Last stop: a reaction wheel ran too fast (60 for 1 s) · 14:02 |
+---------------------------------------------------------------+
| Drive belt (as today)                                         |
+---------------------------------------------------------------+
```

| # | Content | From | If not reported |
|---|---|---|---|
| 1 | Version and name of the running program | the firmware's version report (built) | "Stock firmware: reports nothing about itself" |
| 2 | **Trial state**: on trial with the starts left, confirmed, or went back, as a banner | flag "on trial" (built into the reports); starts left needs a report | the banner without the count |
| 3 | Which slot runs, and what is in the other one | needs a report (clean-room task, behaviour only: [PLAN-F1](../firmware/history/PLAN-F1.md)) | "This firmware does not say" |
| 4 | **Checksum** of the running program, in four-character groups, with Copy; and a file to compare it with | needs a report | the owner compares on paper, as the bench plan says |
| 5 | The safety rules as a list of plain sentences with their numbers, each on or off | the flag texts (built) | each missing one says "not reported", never a tick |
| 6 | The last stop: who, why, when; and the firmware's refusal reason when a start is refused ("Not started: the firmware is on trial") | reason code and text (built) | |
| 7 | Bluetooth updates: "off: this firmware has no key" | the report | |

**Rules**: the page never offers save, update or any command outside the whitelist. "Confirmed" is shown as plainly as "on trial": the owner must be able to tell at a glance that the trial is over. A checksum is in
mono type, the only place on the page.

---

## Recordings

**For**: finding a run again, seeing what happened in it, playing it, and giving it to someone without giving away anything private. See [the guide](../guides/recordings.md).

**Built** (S22): each row says what happened in one line (how long it ran, what ended it); play, hold, go on and jump; the replay shown on Dashboard, Drive and Robot as if live (marked REPLAY, nothing can be sent); "On the Robot page"
with its charts, from just before the longest run (S24: read from the file, no longer through the simulator); the time line of the recording being played, whole or one run; two runs side by side, counted from their starts; the sanitised export, which first says what it leaves out and then shows its size.

![A run being played, simulated](screens/recordings-run-dark.png)

![Two simulated runs side by side](screens/recordings-two-runs-light.png)

- The words for an end are the recording's own. Nothing is worked out from them, and a run without a stop frame says "no stop was sent". What the firmware reported after it stands beside them, not as the cause: a recording does not hold which came first.
- Marks: armed, start, stop with its words, and every error. "Let go" is not among them: a recording does not hold that moment.
- A lean reaches the edge of its lane at 10°, the wheels at 100. Each column of the picture keeps the lowest and the highest reading in it, so no peak is lost in a long recording.

**Keyboard**: arrows move between the buttons of the list, Enter on Play plays and holds. Space and Esc stay what they are everywhere: stop.

---

## Settings and Experimental

**For**: the few choices that are the user's, and a clear fence round what is not finished.

**Built** (S22): four sections: General, Driving, Experimental and About. Experimental stands behind a bar in the caution colour with one sentence on top, and each switch says what it turns on, what was tried and where, and what stays as it
is. About has the mark, the tagline and the robot's picture.

![The fence round what is not finished](screens/settings-experimental-light.png)

- The three sentences live in `Services/Experimental.cs`. "Tried" follows the [ledger](../development/LEDGER.md): change it on the day something was tried.

**To do**

| # | Change |
|---|---|
| 3 | A switch that needs the owner at the robot is off again at the next start of the app. **Not done, owner's decision**: "Bench day" adds stops, and a setting that adds stops should not switch itself off |
| 5 | Sound: the voice used, a test sentence, and the level, here and in the countdown's sound check |

---

## What "finished" means for a screen

A screen is finished when:

1. it has one thing the eye goes to first, and that thing is the robot or a number about it;
2. every state it can be in is in the screenshot run, in light, dark and contrast, at 100 and 200 %;
3. it can be used with the keyboard alone, and Narrator reads it in an order that makes sense;
4. every number has its unit and, if worked out, says so; nothing unknown is shown as zero;
5. no colour is used that is not an axis, a state or STOP;
6. its words pass the voice's table in the [brand](BRAND.md#voice);
7. the tests hold: tokens, brushes, buttons' names, the single write path.

The Robot page is the worked example of all seven.
