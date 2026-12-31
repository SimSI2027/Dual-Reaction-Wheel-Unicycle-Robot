# Bench day 9: the stop that arrives, and ten easy starts

Written in F6 (2026-12-23) for open firmware **2.2.0** ([F6-LOG](F6-LOG.md)). Everything you type that day: [APPROVALS-DAY-9](APPROVALS-DAY-9.md).

**One write, a link and stop check, ten starts in a row, one data pattern. About 30 minutes of your time.** You can stop after any step: what was made is kept.
You = the owner, alone at the robot. PC = the bench session. Nothing here is approved by this page.

## The rules of the day

- **A start that fails, a fall, or a stop by a rule of the app or the firmware is data.** Let it fall, and go on with the next start.
- **The day ends only if** something moved that should not have (a wheel that ran with the motors off, a start nobody asked for), **or a stop did not
  stop** (Space, Esc or the firmware's own). Then: switch off, nothing more that day.
- The power switch is the only sure stop. Never catch the robot: step back and let it fall onto its mat. Stand clear of the reaction wheels.
- **Space on the wireless keyboard in your hand** is your stop at the robot. There is no game controller.
- No USB cable in any run: the plug is changed only with the switch off, and it is out before the first start. No balance-point holds.
- "Lying" means on its back, the end with the control board down, all three wheels free.

## What is new, and what you will feel

| | What it is like |
|---|---|
| The start | Roughly upright is enough: 3.5° sideways, 4.5° front to back, for a fifth of a second. A short tone gets **higher and faster** the nearer you are |
| In your hands | The motors come on **while you still hold it**, gently: the reaction wheels turn slowly (up to 12 each), the drive wheel hardly. It gives way to your hands. You may feel a short twitch every second or two: it tries whether it stands by itself |
| "Let go" | Two rising notes, the second held, once a wheel is seen to turn. Open your hands, at once or a second later, and step back |
| The catch | Let go off its balance point it leans further for a quarter of a second, then the wheels run up (to about 50; in one start of twenty to 90; at 100 the stops act as always) and bring it back. It stays where it stands. The wheels are slow again after about 3 s; in one start of twenty they still turn after 8 s |
| The stop by itself | The firmware switches the motors off **1 s** after the last frame from the PC (3 s until now) |
| A second run | With "Run again with Enter" on: after a run, leave it lying about 5 s, press **Enter** on your keyboard, three rising notes say "armed", stand it up |

In simulation, with hands that hold as yours did on 2026-12-23: 73 starts of 100 end standing within 3 s (2.1.1 as you started it: 10). Let go at once on the
notes: 93 of 100. Held longer than about 2 s after the notes, more of them end in your hands with a wheel too fast (reason 3). **Held rigidly, exactly where it
balances, it believes it stands and runs the wheels up in your hands: let go, or press Space.**

## The file

| File | Bytes | SHA-256 |
|---|---|---|
| **2.2.0** for the whole chip, `build/bench-day-6/open-firmware-2.2.0-whole-chip.bin`, as it comes out of `fill_and_build.py` | 91,952 | `7509a5e586f19d1ae0919c3c0d8fda87e0cbf8c6f750f63ed20ee1a303d21245` |
| 2.1.1 (on the robot now), to go back to | 91,128 | `9e0630bda84bc7b962d1e4a84d54effd1e354f770b9de22cd7aceb0944c3f98d` |

The sum holds for the commit named in the [ledger](../../development/LEDGER.md). After any later change under `firmware/` the sum that `fill_and_build.py` prints on the
day is the one to read out.

## Before you come (the PC alone)

`python firmware/scripts/fill_and_build.py` says GO with the sum above; the private write tool is set to it and tried on the simulated chip; the app is built from this
commit (`.\scripts\build.ps1 -Test`); settings: "Open firmware 2.x" on, supervised verification on, recording on, **sounds on**, "Bench day" off, "Fast data without the
cable" on (25 a second), run limit 10 s; *Start by itself* and "Run again with Enter" are switched on in step 4. The wireless keyboard is at the robot.

## The day

| | You | You see and hear | Min |
|---|---|---|---|
| **1. Write 2.2.0** | Robot lying, **switched off**, USB in. Type approvals 1 and 2; the PC reads the chip and reads out the sum; you type approval 3. Do not touch reset or the plug until the app no longer says "on trial". Switch on, hands off for 20 s. Then **switch off and pull the plug** | The app's Firmware page: 2.2.0, confirmed; its rules: link 1.0 s, start 4° and 5° | 6 |
| **2. Link and stop, lying** | Carry robot and mat to the day's spot. Switch on, lying, hands off. Press **Space** three times, a few seconds apart. Then the PC switches its own Bluetooth off for 10 s and on again | Each Space: "stop sent", acknowledged, in the journal with its milliseconds. Bluetooth off: the app says the link is lost and makes it again by itself; the PC tells you how long that took. **Nothing on the robot moves** | 4 |
| **3. The firmware's own stop** | Type approval 4. Arm by the checklist, run limit 30 s. Stand it up, let go on the notes, step back. When it has stood 5 s the PC switches its Bluetooth off | The motors go off **about 1 s later** and it falls onto its mat; the PC reads the reason from the robot once the link is back: 7. If it still stands 3 s after the PC said "off": **switch off**, the day is over | 3 |
| **4. Ten starts in a row** | Type approval 5. *Start by itself* on, "Run again with Enter" on, run limit 10 s. The first start by the checklist, the next nine by Enter on your keyboard. **More careless each time**: 1 and 2 as upright as you can, let go on the notes; 3 and 4 a little to one side; 5 and 6 a little forward or back, not still; 7 and 8 count "one, two" after the notes before you let go; 9 and 10 just pick it up, roughly upright, and let go when you like | Each: the tone, the notes, the catch, 10 s standing, three beeps and the long tone, it falls. The PC says one line after each: how long from upright to the start, stood or not, the fastest wheel. **How many of ten end standing is the day's number** (simulation: 7 or 8) | 12 |
| **5. One data pattern** | Type approval 6 at the PC and its sentence in the app. One start, one hand release, up to 420 s | The data day's pattern, as on bench day 8: about 160 s, then the beeps, it falls | 5 |
| **After** | Switch off. Say which firmware stays | | 1 |

**Before the first run of steps 3, 4 and 5**, read aloud and confirm point by point: glasses on; the mat on the day's spot, two metres clear, nobody else in the room; the
USB cable out; the wireless keyboard in your hand, Space is the stop; the app says recording, supervised, the right run limit; battery at least 23.5 V; you know: open
on the two notes, step back, never grab it; three beeps and a long tone = its planned end, it falls; a short low buzz = it was stopped.
In step 4 that confirmation stands for the nine starts by Enter, as long as each follows the last within 3 minutes and you have not left the robot.

A start that the firmware refuses (the falling warning; the app is disarmed) counts as one of the ten: lay it down, wait, Enter.

## After the last run (the PC)

1. `python firmware/scripts/run_line.py <the app's recordings folder>` for all runs; the ten starts into a table: time to start, lean when let go, stood, fastest wheel, what ended it.
2. Export the session; `python docs/research/data-pack/prep/import_session.py <exported folder>`.
3. Ledger and log: how long the link took to come back in step 2, the seconds from "Bluetooth off" to motors off in step 3, the ten starts, the pattern.

**Which firmware stays is your word at the end.** The PC proposes: 2.2.0 stays unless the day ended for one of the two reasons above; going back to 2.1.1 is one
more write (approval 7).

## Not that day

Calibration (C1): not needed, the stored balance point is used. Starts with the drive wheel off the floor. Runs with the USB cable in. Another pattern. The
commands `30` (save), `32`, `50` (update over Bluetooth): never.
