# The test conductor: hands-on tests by voice

*Experimental, off by default: Settings, Experimental, Test conductor. Tried in the simulator only. On 2026-12-19 the microphone gave no signal and a spoken "stop" was not heard: do not rely on it.*

In a hands-on test you hold the robot and cannot look at the screen. The test conductor speaks one short instruction at a time, waits
for you, and checks in the telemetry what it can check. The instruction also stands in large letters on the screen, with the robot's picture beside it, a dot for each step, and for two seconds
what was heard and what it did.

## Read this first

- **"Stop" is an extra stop, not your stop.** A word can be missed: motors are loud, and people mumble when they are startled. Space,
  Esc, the STOP button and, last and surest, the **power switch** stay your stops.
- **Nothing you say can arm the robot or start a motor.** The points of the arming checklist can be confirmed by voice, one by one,
  at the robot. Arming itself is the Enter key or a click.
- Speech uses the engine that is part of Windows, on your PC. Nothing goes to a service, nothing you say is stored. The app writes
  down only which of its own words it understood and how sure it was. The microphone is open only while a test or a countdown runs, or while armed with the *Bench day* setting on (for the word "stop" alone).

## The words

| Say | It does |
|---|---|
| **ready** or **done** | goes on; in the checklist, confirms the one point just read |
| **repeat** | says the instruction again |
| **skip** | leaves this step out (the checklist has no skipping) |
| **back** | one step back; in the checklist, takes the last point back |
| **angle** | reads the two angles aloud |
| **wheels** | reads the wheel speeds aloud |
| **status** | connected, armed, battery, time left, which step |
| **stop** | emergency stop, as Space does |

A word must be at least 70 % sure; you can set 50 to 95 % on the page. *Stop* always counts from 50 % on, also in the middle of a
sentence and while the app speaks. All other words are ignored while the app speaks, and ordinary talk is recognised as talk. Say
single words with a short pause before and after. The large buttons do the same as the words.

The same voice leads the [countdown start](countdown-start.md), a setting of its own. While it counts, *stop* is the only word that does
anything, and the test says nothing in between.

## A test, step by step

1. Settings, Experimental: switch the test conductor on. Open its page and read whether speech works there. If not, the buttons do.
2. Connect the robot, pick a test, press **Begin**. The large view opens over the Drive page; the status bar and STOP stay visible.
3. Do what it says and answer. If the app can see that a step is not done (not lying down, not connected, still running), it says what is
   missing and waits. Some steps go on by themselves, for example when the run has begun or ended.
4. At "Arm", press **Arm** at the computer. The checklist is read point by point. After the last one you hear "All confirmed. Press Enter
   to arm."; the Arm button has the focus. If the link drops in between, the list begins again.
5. At the end the screen says what was done, what was left out and the name of the recording.
6. Every script ends with the robot lying down and switched off.

## The scripts

They are the steps of the open firmware's bench guide and of the standing tests, in `app/src/BalanceControl.Core/Conductor/Scripts/`, one JSON
file each:

| Script | What |
|---|---|
| Bench B, C | marks and signs; the drivers while the chip is silent |
| Bench E, F | the bench program: look, then one push per motor (the app is not connected; somebody types the commands) |
| Lying down | version, angles, battery, a start that must be refused |
| U1 to U8 | the standing tests, from three stands of 3 s to turns and a pushed robot |

Left out on purpose: the parts of the bench guide that write to the chip, and U9, which needs runs longer than the 30 s that are allowed.

A step is `{ "id", "say", "show", "check", "auto" }`. `say` is spoken (at most twelve words, never the word "stop", because the
microphone would hear it), `show` is only shown, `check` is what the app must see before "done" counts, and `auto` goes on as soon as it does.
A script can only speak and watch. It cannot send anything; tests hold it to that.
