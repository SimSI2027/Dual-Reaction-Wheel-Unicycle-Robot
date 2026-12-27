# Improvements

A read-only review of the whole project at 0.5.0, on 2026-12-13. No robot was used and no code was changed.
The list is ranked: number 1 comes first. Finished items stay in the list, marked **done**.
State at 0.6.2: everything that needs no robot is done. The firmware rework (6) is built and tested on the PC, privately; since 2026-12-14 it is on the robot, balances for 30 s and stays (owner).

- **Effort:** S = up to an hour, M = one session, L = several sessions.
- **Model:** the cheapest one I would trust with it. Opus 5.5 for anything that decides whether a robot stops, Sonnet 5.5
  for normal code and docs, Haiku 5.5 for small text fixes, Fable 5.2 only for the firmware rework.
- **Evidence:** *shown* = reproduced in a throw-away copy, *read* = seen in the code or docs, *known* = already in the
  [roadmap](roadmap.md).

## Overview

| # | Item | Effort | Model |
|---|---|---|---|
| | **Must** | | |
| 1 | **Done (0.5.1).** The app can say "was stopped" while the unicycle still balances | S | Opus 5.5 |
| 2 | **Done (0.5.1).** Space and Esc do nothing while disarmed, even if the robot runs | M | Opus 5.5 |
| 3 | **Done (0.5.1).** `uni drive` gives wrong safety advice and has fewer checks than the app | M | Opus 5.5 |
| 4 | **Done (0.5.1).** Prove the release workflow | S | Sonnet 5.5 |
| 5 | **Deferred - needs hands-on test.** Run the published version on the bike, battery first | M, owner | Opus 5.5 |
| | **Should** | | |
| 6 | **On the robot since 2026-12-14, private, checked lying down only; balancing untested.** Unicycle firmware rework | L, owner | Opus 5.5, then one Fable 5.2 run |
| 7 | **Done (0.5.2).** Remember an unconfirmed stop across a crash | M | Opus 5.5 |
| 8 | **Done (0.5.2).** One controlling program per robot | M | Opus 5.5 |
| 9 | **Done (0.5.2).** A link that dies while connecting stays "Connected" | S | Opus 5.5 |
| 10 | **Deferred - needs hands-on test.** Finish the unicycle's supervised tests | M, owner | Opus 5.5 |
| 11 | **Partly done (0.5.2).** Text size and contrast. **Deferred - needs hands-on test.** Narrator. Accessibility: Narrator, text size, contrast | M, owner | Sonnet 5.5 |
| 12 | **Done (0.5.2).** Protect the public repository | S, owner | Sonnet 5.5 |
| 13 | **Done (0.5.2).** Correct the docs that contradict the code | S | Sonnet 5.5 |
| 14 | **Partly done (0.5.2).** README shortened. **Deferred - needs hands-on test.** Clips. Show the robots moving in the README | S, owner | Sonnet 5.5 |
| 15 | **Done (0.5.2).** Toolkit: clear errors, and run from any folder | S | Sonnet 5.5 |
| 16 | **Done (0.5.2).** Steadier and wider CI | M | Sonnet 5.5 |
| 22 | **Open (the owner's order, 2026-12-26).** W2, the live demo app in the browser: every page of the Windows app, real flights to replay, show runs on the real firmware ([roadmap 2b](roadmap.md#2b-w2-the-live-demo-app-in-the-browser-the-owners-order-2026-12-26-never-to-be-forgotten)) | L | Opus |
| | **Nice** | | |
| 17 | **Done (0.5.2).** App messages that are not quite true | S | Sonnet 5.5 |
| 18 | **Done (0.5.2).** Disarm after a long idle time | S | Opus 5.5 |
| 19 | **Done (0.5.2).** Logs: survive a full disk, remove old runs | S | Sonnet 5.5 |
| 20 | **Done (0.5.2).** Release extras | S | Sonnet 5.5 |
| 21 | **Done (0.5.2).** Split the three largest files | M | Opus 5.5 |

## Must

**1. The app can say "was stopped" while the unicycle still balances** (*shown*)
Arm, start the unicycle with its own button, press no direction, lose Bluetooth. The app then shows the mild message "The
unicycle was stopped. Reconnecting…". It was not stopped: it keeps balancing. After reconnecting the app sends no stop either,
and it gives up reconnecting after 30 s. A run started from the app does this correctly: red warning, stop on reconnect.
*Why:* it is the one place where the app calls a running robot safe.
*Fix:* `BeginRunLocked` in `SafetyController.Balance.cs` must mark a stop as owed. Add the missing test.
**Done in 0.5.1**, simulator only: every run owes a stop, also one seen while disarmed, and "stopped" needs an acknowledged stop
([decisions](decisions.md) 31).

**2. Space and Esc do nothing while disarmed, even if the robot runs** (*read*)
They are the emergency stop only while armed ([decisions](decisions.md), README). If the unicycle was started with its own button
while disarmed, or a stop is still unconfirmed, only the red STOP button works. Space may even press the button that has the focus.
*Why:* in a fright people press Space. It should work whenever a robot may be moving.
*Fix:* also treat them as stop while the robot runs or a stop is owed. This changes an earlier decision, so the owner decides.
**Done in 0.5.1**: the owner chose *at all times while connected* ([decisions](decisions.md) 30). Enter presses buttons and ticks boxes.

**3. `uni drive` gives wrong safety advice and has fewer checks than the app** (*read*)
It prints "letting go stops it and it falls". Since 2026-12-13 letting go keeps the unicycle balancing; only Space, Esc or the time
limit stop it. It also says that start and stop were never tested. It does not wait until the angles have settled after switching
on (they can be up to 17° off), and it does not load the calm settings, although the
[start plan](../devices/unicycle/first-start-plan.md) says "Same limits".
*Why:* it is the fallback for when the app fails, so it must not mislead.
*Fix:* correct the text first (S, can go alone), then add both checks, or refuse to start without them.
**Done in 0.5.1**, with fakes only: text corrected, and it refuses to start without either ([decisions](decisions.md) 32).

**4. Prove the release workflow** (*shown by the v0.5.0 run*)
The only run failed at a racy test, since fixed. "Pack" and "Publish" have never run; 0.5.0 was uploaded by hand. It also runs only
the C# tests, not the Python ones.
*Why:* the next tag would be the first real test, in public.
*Fix:* add a manual dry run that builds, packs and keeps the files without publishing. Then release v0.5.1 with items 1 to 3.
**Done**: the dry run passed, and v0.5.1 was tested, built, packed and published by the workflow itself. Only its notes were
extended by hand afterwards, with the download steps; from the next release on the workflow adds them.

**5. Run the published version on the bike, battery first** (*known*)
0.4.0, 0.5.0 and 0.5.1 have never run on the bike, yet the download offers to drive it. Still owed: connecting, the blocking warning when
closing with an unconfirmed stop, steering 3.00 on the floor, and a real gamepad. Before that: the battery reading drops from 4.2
to 2.4-3.6 V per cell when the wheel runs fast, and one charger did not charge.
*Why:* a weak LiPo pack is a fire risk and can reset the board in the middle of a run.
**Deferred - needs hands-on test.**
*Fix:* check pack, connector and charger, then [live test plan](../devices/bike/live-test-plan.md) steps 1 to 3 and the open parts of step 6.

## Should

**6. Unicycle firmware rework** (*known*, roadmap 2)
*State 2026-12-13:* program backed up (a, without the EEPROM and without the proof on a spare board), b done on the PC, the plan for c written. All of it is private;
nothing was flashed.

Three parts, each finished before the next:

| Part | What | Effort | Model |
|---|---|---|---|
| a. Backup | Read out the 17 settings in the EEPROM (no tool does this yet). Prove on a **spare board** that program and settings can be restored | M, owner | Opus 5.5 |
| b. Rebuild | A build from source that behaves like the robot's own program. The vendor source is *not* that program: other zeros, other status line, other key meanings | L | Opus 5.5 |
| c. Rework | Command timeout, start checks, a parser that cannot lock up, no settings saved by accident, dead-zone compensation for the drive motor. First against a simulated robot, then on the spare board, then supervised | one long run, then owner | **one Fable 5.2 run** |

*Pros*
- The only real cure for the largest safety gap: today a lost link leaves the robot at its last command, and nothing in the app can
  change that.
- The only cure for the rest of the jitter: the drive motor sticks, and the gains are at their limit.
- Written from scratch, it could be published. That would make the project complete.
- A good start exists: two matching copies of the program, no read protection, and a bootloader that answers reliably.

*Risks*
- It breaks the project's first rule, **never flash**. It needs a written plan, new rules and the owner's approval first.
- A failed write or a lost setting can cost the only working robot. The backup has never been restored.
- A bug here drives bare reaction wheels at 22 V. The app's limits do not help if the firmware misbehaves.
- The licence of the vendor source is unclear: nothing derived from it may be published.
- The app's limits, calm settings and messages match the present program. All must be checked again.

*Advice:* buy the spare board first. Do not start the Fable run before a and b are done and the test plan is written: it should
write firmware, not find out what is missing. If b fails, stop there.

**7. Remember an unconfirmed stop across a crash** (*read*)
If the PC crashes or loses power while driving, the robot keeps its last command. The next start of the app knows nothing of it: no
warning, no stop.
*Fix:* write a small marker while a stop is owed. If it is there at the next start, show "switch the robot off" and send stop on
connecting.
**Done in 0.5.2** ([decisions](decisions.md) 33).

**8. One controlling program per robot** (*read*)
Nothing stops a second copy of the app, or the app and `stm32bc` together, from opening the same robot. Each has its own limits and
knows nothing of the other's commands.
*Fix:* allow one copy of the app, and share one lock per robot with the toolkit.
**Done in 0.5.2** ([decisions](decisions.md) 34).

**9. A link that dies while connecting stays "Connected"** (*shown with a fake link*)
If Bluetooth drops between opening the link and handing it over, nobody hears it. The app stays at "Connected" without data and does
not reconnect. Arming stays blocked, so this is confusing, not dangerous.
*Fix:* check the link once more after subscribing in `ConnectionManager`.
**Done in 0.5.2**, tested with links that die before and while they are handed over.

**10. Finish the unicycle's supervised tests** (*known*, roadmap 1)
The four diagonals and a Bluetooth drop during a run have never been tried. Item 1 is done; check its red warning and the stop after the reconnect here.
**Deferred - needs hands-on test.**

**11. Accessibility: Narrator, text size, contrast** (*read*, partly *known*)
Names, keyboard use and live messages are in place, but nobody has listened to it. The app ignores the Windows text size setting. In
high contrast the battery bar keeps its own green.
*Why:* "full keyboard use and screen reader names" is promised in the README.
*Fix:* one listening session with the owner, then text size and the bar. Ask before changing any Windows setting.
**Text size and bar done in 0.5.2** ([decisions](decisions.md) 36), checked with screenshots. **Narrator: deferred - needs hands-on test.**

**12. Protect the public repository** (*shown*)
`main` and the version tags have no protection, Dependabot alerts are off, nothing watches the pinned actions and packages, and an
unused wiki is open.
*Fix:* block force pushes and deletion on `main` and `v*`, switch on the alerts, add `dependabot.yml`, switch the wiki off. The
owner clicks or approves the settings.

**13. Correct the docs that contradict the code** (*read*)
- `SECURITY.md` puts the settings in `%LOCALAPPDATA%`; they are in `%APPDATA%`.
- `CLAUDE.md` says the stop key's effect on a running unicycle is unseen; it was seen on 2026-12-13.
- `safety.md` still lists the old limits of earlier phases (speed 1.00) as in force. Put today's rules on top, history below.
- The unicycle's `protocol.md` mixes values of the vendor source with the robot's own.
- ~~`stm32bc --help` does not mention that `uni check`, `uni tune` and `uni drive` also transmit.~~ Done in 0.5.1.

*Why:* this project tells people to trust its safety pages.
**Done in 0.5.2.** The safety rules start with today's; the phases are history.

**14. Show the robots moving in the README** (*read*)
The README is good but long (229 lines), and a visitor sees only still pictures.
*Fix:* a clip of 10 to 15 s of each robot (no faces, no addresses) near the top, followed by "try the demo, no robot needed". Move
details into the docs.
**README shortened to 180 lines in 0.5.2. Clips: deferred - needs hands-on test** (both robots must run).

**15. Toolkit: clear errors, and run from any folder** (*shown*)
If the robot is off, `monitor`, `drive` and `uni monitor` end in a Python traceback. Commands that need the whitelist work only from
the project folder.
*Fix:* one sentence ("Not found. Is it switched on?"), and find the protocol files relative to the package.
**Done in 0.5.2.**

**16. Steadier and wider CI** (*read*)
The Python tests use real time (467 tests, 107 s): the same kind of race that stopped the release. Only Python 3.12 is tested,
although 3.11 and later are promised.
*Fix:* a fake clock where it matters, add 3.11 and the newest version, and report coverage for the safety core.
**Done in 0.5.2** ([decisions](decisions.md) 38): 4 s instead of 140, Python 3.11, 3.12 and 3.14, 92 to 96 % of the safety controller's lines.

## Nice

**17. App messages that are not quite true** (*read*): connection messages say "bike" for the unicycle too. ~~The crash window always
says that a stop was sent, even when nothing was connected.~~ (done in 0.5.1) "Reconnecting" stays up after giving up. Disarmed arrow keys do nothing
and do not say why. **Done in 0.5.2.**

**18. Disarm after a long idle time** (*read*): an armed bike stays armed for ever. Five minutes without input should disarm it. **Done in 0.5.2.**

**19. Logs** (*read*): after one write error, for example a full disk, the log stays silent until the next start. Run recordings are
never removed. Exporting to a forbidden folder is not handled. **Done in 0.5.2**: run files are kept for 90 days.

**20. Release extras** (*read*): `BalanceControl.exe` is also offered alone, without the licence notices, and "Open notices" then
does nothing. The program is not signed, so Windows warns. The manifest still says 0.2.0. Offer only the zip, add GitHub's build
attestation, and sign only if a free certificate for open source is granted.
**Done in 0.5.2** ([decisions](decisions.md) 37), except signing: the exe stays available alone, with the notices inside.

**21. Split the three largest files** (*read*): `SafetyController` (about 2,000 lines in three parts), `LiveStatus` and `cli.py`. Only
after items 1, 2, 7 and 8, and never mixed with a change in behaviour. **Done in 0.5.2**, as moves only.

## Gaps that software on the PC cannot close

- Neither robot's program has a command timeout: after a lost link the last command stays.
- Neither Bluetooth link asks who is sending.
- The unicycle's own button starts it without any check.

Until item 6 is done, **the power switch is the only dependable stop**.

## What is in good shape

- **GitHub credits:** every public commit and the v0.5.0 tag belong to SimSI2027, as author and committer. No other account is
  credited and there are no co-author lines.
- **Tests:** 473 C# and 467 Python tests pass on a clean copy, and so does the style check. The app's one write path is guarded.
- **Hygiene:** no personal data, real device addresses or vendor files in the public files; no broken links between the docs; no
  known holes in the app's packages. Actions are pinned, secret scanning and private reporting are on.
- **Performance:** nothing to do. An open copy of the app used under 1 % of one processor core, and about 300 MB of memory.

Not checked: either robot, the app with Narrator, a real gamepad, known holes in the Python packages.
