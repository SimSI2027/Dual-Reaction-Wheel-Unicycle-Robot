# Unicycle: first supervised start

Replaces part 2 of [first-contact.md](first-contact.md). Rules and limits: [safety.md](safety.md).

**Time:** steps 1 to 4 take about 15 minutes and answer the main question: does the PC stop work on the running robot?
Steps 5 and 6 take about 15 more, because each run needs a restart of the robot. Stopping after step 4 is fine.

**State on 2026-12-13:** steps 1 to 4 passed, and in step 5 forward, back and both spins worked on a hard floor. 6a (lost
focus) passed. **6b (link drop) and the diagonals have never been tried.** Results: [findings.md](findings.md). Since then the
app also writes its calm settings after each switch-on, while the robot lies still ([safety.md](safety.md), rule 9).

## The abort rule

> **Power switch first. Let it fall. Never catch it.**

1. Anything unexpected: power switch. Do not look at the screen first.
2. Switch out of reach, or a hand would have to pass a reaction wheel: push the robot over with the stick. Past 15° its
   firmware cuts the motors.
3. Space on the PC is the third choice until step 4 has passed.
4. After an abort: no more runs today. Note what happened.

**Before touching the robot after any run:** both reaction wheels stand still, then switch it off.

## Before you begin

- Battery charged, charger unplugged. The app does not arm below **24.0 V** and ends a run below 23.0 V.
- Soft mat, 2 m clear all round, nobody else in the room. Safety glasses; no loose sleeves, hair or cables.
- A long stick (broom handle) within reach.
- The PC next to the mat, not on it. You need one hand for the robot and one for Start: **Enter**, or **A** on an Xbox
  controller, which is easier. Plug the controller in before step 4.
- The bike switched off and its USB cable unplugged.
- With the robot switched off, practise reaching the power switch while it stands upright.

## Step 1: USB listen check (2 min)

Robot lying on the mat, **power switch off**, USB cable in. USB powers the board, not the motors.

| Do | Pass |
|---|---|
| `stm32bc ports` | a CH340 port is listed. Use its name below |
| `stm32bc uni-listen <CH340 port> --link usb --seconds 10`, and tilt the robot by hand once | `rate_hz` near 200, `bad_checksums` 0 or a few, `roll` or `pitch` follows the tilt |
| `stm32bc uni check COM6` (robot still again) | "The firmware reads our commands." |
| **Unplug the USB cable** | it stays unplugged from here on |

A failed listen check does not block the rest: the app uses Bluetooth. A failed `uni check` does: no start.

## Step 2: connect in the app (2 min)

Robot lying on the mat. Switch on, hands off for 15 s. Start the app: `.\Start-BalanceControl.ps1`

| Do | Pass |
|---|---|
| Find the robot, connect | "Dual-reaction-wheel unicycle", about 5 Hz, at least 24.0 V, reaction wheels and drive wheel 0 |
| Compare the two zeros on row 5 of the robot's screen with the app (Drive page) | the same: 3.0 and 1.0. If not: **no start**, note both |
| Press the red **STOP** button once | nothing moves. Event log: `stop`, then `neutral`, both acknowledged |

## Step 3: balance point (4 min)

Motors off. Hands on the frame, away from the reaction wheels and from the robot's own button.

1. Hold it upright and find the angle where it tips neither way. Come from both sides: friction hides the true point.
2. Keep it there for 10 seconds, then press **Record** (Drive page): the app averages those 10 seconds, so a wobbling hand is fine.
   Do it three times, leaning it away in between.

| App says | Go on? |
|---|---|
| "Good" (up to 1° off) | yes |
| "Your decision" (1° to 2°) | your choice. The reaction wheels may turn steadily. Suggested: no |
| "No start" (over 2°, or the three differ by more than 1°) | **no.** Stop here. A wrong zero runs the reaction wheels to full speed |

Lay it down again.

## Step 4: start, and stop at once (6 min)

Drive page. Run length **3 s**.

1. **Supervised verification: Turn on…**, read, confirm.
2. **Arm…**, confirm the five points.
3. Hold the robot lightly at its balance point until the page says **Ready**.
4. Press Start (Enter or A), or the **button on the robot**, once the app is armed: the app then takes over with the same limits.
   **Let go at once** and step back.
5. Press **Space** straight away.

| | Pass | Fail |
|---|---|---|
| **4a** Space | the motors stop within half a second of Space, the robot falls onto the mat, the reaction wheels run down. Event log: "not balancing any more" | it goes on after Space: **power switch** |
| **4b** the same without Space | it stops by itself after 3 s | still running after 4 s: **power switch** |

- Reaction wheels slow and changing direction: good. Both getting faster and faster: power switch. The app also stops them.
- It falls over before Space: not a pass for 4a, because the firmware may have stopped the motors. Try once more.
- **4a failed: no more runs.** Stop from the PC does not work on this robot then.

**Between runs, every time:** reaction wheels still, switch off, lay it down, wait 5 s, switch on, hands off for 15 s. The app
reconnects (or press **Find robots**). Supervised verification and arming must be done again; the balance point is kept.

## Step 5: tiny moves (about 8 min)

Only after 4a and 4b passed. Run length **10 s**. One direction per run, in this order: **forward, back, spin left, spin right**.

Start, let go, wait until it stands quietly (2 s at least), hold the key for **half a second**, let go.

Pass: it moves the right way, and on letting go it stops moving and **keeps balancing**. Press Space to end the run: it falls onto
the mat. (Until 2026-12-13 letting go meant stop; changed by the owner after STOP had worked in five runs.)

- It moves the other way: note it, go on. The direction, not the stop, is wrong.
- A spin may end early with "Reaction wheel too fast": the limit of 100 is an estimate. Note the numbers; do not raise it today.
- It keeps travelling after you let go: **power switch**, no more runs.

## Step 6: dead-man and link drop (about 5 min)

| | Do | Pass |
|---|---|---|
| **6a** lost focus | 10 s run, let go, then click on another window (have one open next to the app) | it stops within half a second. The app says why |
| **6b** link drop | 10 s run, let go, then use the **power switch** | the motors stop and it falls. The app tells you in red to switch it off, and is disarmed. Lay it down, switch on: the app reconnects, sends stop by itself and **stays disarmed**, with supervised verification off |

6b is also the test of the abort rule. Skip it if the switch is hard to reach on the standing robot.

**Not tested on purpose:** the link dropping while the robot stays powered. Its firmware has no timeout, so it keeps
balancing or driving until the power switch. Nothing in the app can change that.

## Result

Switch off. Fill this in, or tell the next session.

| Step | Pass / fail | Note |
|---|---|---|
| 1 USB listen, `uni check` | | |
| 2 app connects, STOP acknowledged | | |
| 3 balance point | | off by: |
| **4a Space stops it** | | |
| 4b time limit stops it | | |
| 5 forward / back / spin left / spin right | | |
| 6a lost focus / 6b power switch | | |

The event log (**Export to CSV** in the app) and `%LOCALAPPDATA%\BalanceControl\logs` hold every frame and every stop.

**If all passed**, these can be decided next: let go of a direction = released only, so that it keeps standing; a longer run;
the gate off for stop and the moves that passed. Each is the owner's decision.

## If the app does not work: the keyboard fallback

```powershell
.\.venv\Scripts\stm32bc.exe uni drive COM6 --supervised            # 3 s; --limit 10 for longer
```

Close the app first, so that only one program talks to the robot. It asks you to type `SUPERVISED`. Enter starts, the arrows move,
**Space or Esc is the emergency stop. Letting go of an arrow does not stop it: it keeps balancing.** One run per call. Keep its
window in front.

Same limits as the app, with these differences:

- It does not send the calm settings, it only checks for them. Let the app put them in first (connect once while the robot lies),
  close the app and **do not switch the robot off in between**. Without them it refuses to start.
- Start it while the robot is lying: it waits until the angles stand still.
- It does not measure the balance point, start by itself or reconnect. If the link drops: power switch.
