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

**States**: live; no live readings (the robot upright and greyed, numbers as dashes); a robot without three axes (a card that says what the page is for, no picture).

**Behaviour**: the page only shows. It has no button, and a test holds that it cannot reach the safety controller. Values glide in 0.15 s; with reduced motion they jump and nothing turns.

**Narrator**: the picture is an image named "The robot, drawn, with its three directions"; its help text is the three axes in words ("Sideways: lean 1.4 degrees, reaction wheels, a minus b 20, push 35 a second…"), read on
request, never with every number. Card titles are level-2 headings.

**Known limits, and To do**

1. **A live run cannot be watched here**: leaving the Drive page stops the run, by rule. So the picture belongs on the Drive page too (next section). This page serves a robot held in the hands, a replay, and
   learning what the robot does.
2. Which way a positive reading leans or turns on the real robot is not confirmed (bench day 2, C7a). Until it is, the picture follows the sign of the readings and uses no "left", "right", "forward".
3. No heading: the status line has none. With the open firmware's turns, show the heading as a mark on the teal ring.
4. The shape is assumed, not measured (wheel size, sensor height: bench day 2, B9 and B10). Change `dimensions.json`, run the script and the tests.
5. A view from the other side, and the picture frozen at the moment of a stop ("where it was when it fell").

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
|  Wheels: flat drawing with limits    | | Keyboard, controller        |
|  Direction pad, last frame           | |                             |
+--------------------------------------+ +-----------------------------+
```

The wheels card stays in the wide column: its drawing with the limits needs more than the side column has. A robot without three axes has no picture; its page starts with the direction pad.

| # | Change | Why |
|---|---|---|
| 1 | Built: the picture (`RobotScene`, compact, names off, the three axes with their pushes under it) takes the top left | it is what the eyes return to between looks at the robot |
| 2 | Built: the run's time as a bar that fills, with the time at which it stops | "26 s left" is the number asked for most during a run |
| 3 | The wheels card keeps the flat drawing: it is the only place that shows the limits and who stops where | the picture shows what happens, the flat drawing how close to a stop |
| 4 | Built (A4): after a stop, the reason takes the run card's place until the next arming: who stopped it (the app, the firmware, the owner), the number that tripped, the firmware's own reason in words | today the reason is in the event log and the health line |
| 5 | The wheel limit question (Q45) is settled before the limit's text changes | settled 2026-12-19: the app keeps 60 at once, and every text takes it from one place (A6) |

**Keyboard**: unchanged. W A S D and the arrows drive while held; Space and Esc stop; Enter arms from the dialog only. Tab order: arm, start, pad, the rest.

**States to keep in the screenshot run**: disarmed, arm dialog, ready, let go, running, wheels turning, stopped with a reason, battery trip, monitor only, replay.

---

## Connect

**For**: getting from "the app is open" to "I see my robot's numbers", and saying plainly that nothing is sent.

**Built**: on the Dashboard: "Connect to your robot" with Find robots, the picker, scanning, nothing found, reconnecting, the first run's offer of the demo. The sentence "only listens: nothing is sent until you arm
on the Drive page" is already the right one.

**To do**

```
            (the mark, large)   Balance Control
            See what it takes to stand on one wheel.

   +---------------------------+  +---------------------------+
   | Find robots               |  | Try the demo              |
   | Bluetooth. Only listens.  |  | A simulated robot. Nothing|
   | [ Find robots ]           |  | is sent anywhere.         |
   +---------------------------+  +---------------------------+
   Found: (o) Unicycle · JDY-31-SPP · last used yesterday   [Connect]
```

| # | Change |
|---|---|
| 1 | Not connected: the first screen is this one, not a dashboard of dashes. The gauges appear once there is something to show |
| 2 | The mark and the tagline here, once. Nowhere else in the app |
| 3 | The last robot used is offered first, with one button |
| 4 | Connecting shows its steps as they happen (found, connected, first status line, firmware read) and which one failed, with what to do |
| 5 | "Nothing found" names the three usual causes in order: switched off, out of reach, held by another program (the toolkit and the app share one lock per robot) |

**Narrator**: each step of connecting is announced once. The picker's rows never show a full address (tested).

---

## Countdown start

**For**: starting with both hands on the robot and nobody at the keyboard. See [the guide](../guides/countdown-start.md).

**Built**: a view over the whole window: the word ("Three."), the state, the two leans, the reaction wheels, the battery, "Space, Esc or STOP end it at once. The app cannot hear you.", a pill when the voice is not
complete.

**To do**

| # | Change | Why |
|---|---|---|
| 1 | The word in Bahnschrift, with a bar under it that runs down to "Go" | the word alone does not show how long is left; the bar does, and it is seen from the side of the eye |
| 2 | The two leans as bars (`AxisBar`) against 0.5°, each in its axis colour, with a tick at the balance point learned that day | bench day 1: levelling sideways within half a degree matters more than the moment of letting go. The owner needs to see level, not read a number |
| 3 | "Level" appears beside a bar while it is within 0.5°; "Not level" stops the count before "Go" if either is outside, and says which | a start that is not level costs wheel speed (review F1, start window) |
| 4 | The words are the same every time and never change length: "Three." "Two." "One." "Go." | a count that stumbles is worse than none |
| 5 | A sound check before the first count of a session: one word, and the owner confirms it was heard at the robot | bench day 2 asks whether "Go" is early enough and "stop" is heard over the motors |
| 6 | After "Go": the picture and the run's time, as on Drive | the same view serves the run |

**Sound and screen**: every word is on the screen at the moment it is spoken. Voice can never arm or start; a spoken "stop" is an extra stop only.

---

## Test conductor

**For**: hands-on tests led by voice, the owner at the robot. See [the guide](../guides/test-conductor.md).

**Built**: the conductor page (scripts, run), the at-the-robot view with the instruction at 56 px, Listening, Done / Repeat / Back / Skip / Arm…, the last words heard, the robot's numbers now.

**To do**

| # | Change |
|---|---|
| 1 | Progress as steps (`StepDot`), not "4 of 11": the owner sees how much is left from two metres |
| 2 | The instruction is one sentence of at most twelve words; what else there is to say goes under it, smaller. A script that needs more is two steps |
| 3 | The robot's numbers now become the compact picture with the two leans: "hold it level" is then seen |
| 4 | What the microphone heard appears where the eye is, beside the instruction, for two seconds, and what the app did with it ("Heard 'done': next step") |
| 5 | A step that waits for the robot (still for 2 s, level within 0.5°) shows the thing it waits for as a bar that fills |
| 6 | At the end: what was done, what was skipped, and the recording's name, on one screen |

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
| 3 | Which slot runs, and what is in the other one | needs a report (clean-room task, behaviour only: [PLAN-F1](../firmware/PLAN-F1.md)) | "This firmware does not say" |
| 4 | **Checksum** of the running program, in four-character groups, with Copy; and a file to compare it with | needs a report | the owner compares on paper, as the bench plan says |
| 5 | The safety rules as a list of plain sentences with their numbers, each on or off | the flag texts (built) | each missing one says "not reported", never a tick |
| 6 | The last stop: who, why, when; and the firmware's refusal reason when a start is refused ("Not started: the firmware is on trial") | reason code and text (built) | |
| 7 | Bluetooth updates: "off: this firmware has no key" | the report | |

**Rules**: the page never offers save, update or any command outside the whitelist. "Confirmed" is shown as plainly as "on trial": the owner must be able to tell at a glance that the trial is over. A checksum is in
mono type, the only place on the page.

---

## Recordings

**For**: finding a run again, seeing what happened in it, playing it, and giving it to someone without giving away anything private. See [the guide](../guides/recordings.md).

**Built**: the list, play with jump, the replay shown on Dashboard, Drive and Robot as if live (marked REPLAY, nothing can be sent), sanitised export.

**To do**

```
Recordings                                      [ Export… ] [ Folder ]
 Today
 14:02  Unicycle  0:31  Stood 30 s · stopped by the time limit     ▶
 13:58  Unicycle  0:01  Stopped at 0.7 s · reaction wheel 65       ▶
 ─────────────────────────────────────────────────────────────────
 ▶ 13:58   |·····▲start·····■stop···················|  0:07 / 0:31
            sideways ~~~~~~~   front to back ~~~~~~~   wheels ~~~~~
```

| # | Change |
|---|---|
| 1 | Each row says what happened in the run in one line: how long it stood, who stopped it and why. The file name moves to the details |
| 2 | A timeline for the recording being played (`RunTimeline`): events as marks (armed, start, let go, stop, each stop's reason), three thin traces in the axis colours, a handle to drag |
| 3 | "Play on the Robot page" from a row: the fastest way to see a run again |
| 4 | Two runs side by side on the same time axis from "start" (run 1 against run 2 of bench day 1 is the case this is for) |
| 5 | Export says what it removes (addresses, names, paths) before it writes, and shows the result's size |

**Keyboard**: arrows move in the list, Enter plays and pauses. Space and Esc stay what they are everywhere: stop.

---

## Settings and Experimental

**For**: the few choices that are the user's, and a clear fence round what is not finished.

**Built**: four sections: General, Driving, Experimental (each switch off by default) and About.

**To do**

| # | Change |
|---|---|
| 1 | Experimental is set apart from the rest: its own card with a caution tone and one sentence on top: "Not finished. Each of these has been tried only as far as it says." |
| 2 | Each experimental switch says, in one sentence each: what it turns on, what has been tried and where (simulator only, or on the robot, with the date), and what stays forbidden with it on |
| 3 | A switch that needs the owner at the robot says so, and is off again at the next start of the app |
| 4 | "About" gains the mark and the tagline: the only place they appear besides the first screen |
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
