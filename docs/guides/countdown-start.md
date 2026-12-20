# The countdown start

*Experimental, off by default: Settings, Experimental, Countdown start. Tried in the simulator only, not on a robot yet (2026-12-17).*

For the unicycle's *Start by itself*. Without it the robot starts as soon as you hold it still near its balance point for a second. With it, the app
waits for your key, tells you which way to lean, and counts three, two, one, go. You know when the motors come on and when to let go.

It only makes that start later. The [balance window and all other conditions](../devices/unicycle/safety.md) stay as they are and must hold
through the whole count. The count also wants the robot **level**: within 0.5° sideways and 1° front to back of the balance point you measured.

## How it goes

1. Settings, Experimental: switch *Countdown start* on (not while armed). It stays on until you switch it off.
2. On the Drive page as usual: supervised verification, the balance point, tick *Start by itself*, go through the checklist, arm.
   **Once in each session, before you arm: the sound check.** Click *Sound check*, go to the robot and listen. Heard it there? Say "ready", or come back and click *Yes, at the robot*. No countdown begins before that.
   With a microphone the app shows how late the sound is; "Go!" comes as late.
3. Press **Enter** or click **Start countdown**. The large text opens over the page; the status bar and STOP stay visible. A bar under the word runs down to "Go!".
4. Lift the robot slowly and follow the voice. Two bars show how far you are from the balance point; the thin lines are the limits of "Level":

| You hear | Meaning |
|---|---|
| "Countdown. Lift it slowly." | the countdown is on. "Lay it down first" is added if the app has not seen it lying since you armed |
| "Good. Find the point slowly." | it is nearly upright |
| "A little further back.", "forward.", "to the left.", "to the right." | which way to lean; the larger error first |
| "Hold it still there." | it is level, it still moves |
| "Three. Two. One." | hold it exactly like that |
| **"Go!"** | the motors are on: let go and step back |
| "Wait." | it is not level any more, or something left the window. Correct it; the count begins again at three, without another key |

After "Go!" the same view shows the robot's picture and the run's time. The run then ends as every run does, at its time limit or with a stop. Switch the robot off once it is down.

## What ends it

- **Space, Esc, STOP or the word "stop"**, at any moment, also in the middle of a number: the robot gets its stop and the app disarms.
- Disarming, the two minutes after arming, a lost link, or another window in front. After a lost focus press Enter again.

**Nothing you say can begin it, arm the robot or start a motor.** While it is on, "stop" is the only word the app acts on. The microphone is open
from your key press until the run is over, offline, with Windows' own speech engine. If speech does not work on the PC, the view says so; the
text is there all the same.

The voice is heard about 0.15 s after the start command, plus the delay of your loudspeaker (Bluetooth loudspeakers can add much more: use the
PC's own). **The power switch stays the only dependable stop.**

In demo mode the simulated owner follows the voice: too far forward at first, then right, and lets go at "go". Every countdown is in the
[recording](recordings.md): the key, each cue, the start frame.
