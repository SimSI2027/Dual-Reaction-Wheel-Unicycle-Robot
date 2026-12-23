# Ledger: Dual-Reaction-Wheel Unicycle Robot

State, next step, limits. **At most about 150 lines: overwrite, do not append.** What is no longer current goes to [history](history/README.md), what was learnt to the [development log](development-log.md).
Last update: 2026-12-23, session S30. The ledger as it stood until then, word for word, with every session's section (4a to 4w): [LEDGER-2026-12-22](history/LEDGER-2026-12-22.md).

## 1. State now

| | |
|---|---|
| **Unicycle** | Switched off. **Open firmware 2.0.3 is on it and stays until bench day 8** (79,360 bytes, SHA-256 `a7037c1743857590e7cd7a9e68fe44d7663f4a9e581b8d56e1c36f6c6e43ddab`). It played the test pattern three times out of three on bench day 7 |
| **Next firmware** | **2.1.0: smooth turns and drives, never on the robot, first a Fable review.** 89,360 bytes, SHA-256 `6d86e3fa4a9a0142c1ee5c659ce54435920c9bf0a23b796e2f839101bccb8d91`, from `firmware/scripts/fill_and_build.py`. [Findings](../firmware/S30-FINDINGS.md) |
| **2.0.4**, kept as it is | 81,024 bytes, SHA-256 `c8705674537bc05fbaa31d6115703768aa82c9d1dcd25e37c8c7ee4208853d3e`, built from commit `5199d94`: 2.0.3's law with fast data. The plan B if the review holds 2.1.0 back; its bench day plan is in that commit too. **The way back is 2.0.3** |
| **App** | 0.6.2 released. On `main`, not released: the pages of 0.7.0, the wheel drawing, the end beep, replay on the Robot page, fast data, four experimental settings (off by default) |
| **Bike** | Works with the app as it was in 0.3.0; later versions have not run on it. Battery and charger need a check |
| **Demo page** | <https://simsi2027.github.io/Dual-Reaction-Wheel-Unicycle-Robot/>, published from `main` when its checks pass. Any firmware from 2.0.0 on, two side by side, and six real runs |

- **The robot's front** (owner, 2026-12-22): the control board is at the **back**, the belt on the **left**, reaction wheel A in front and B behind. At rest it lies **on its back** (pitch about -95°). Bench day 8's first drive is the last check.
- **Runs are made without the USB cable** (it caused most of the twist), on the same spot of a larger hard floor, the controller in the owner's hand; B is the stop there. **The balance point is a fixed property of the robot**: no holds.
- **Two modes**: `claude` = clean-room, the only one that may change `firmware/`; `.\bench.ps1` = bench mode, with the owner's private folder. [Rules](../firmware-spec/CLEANROOM.md).
- **Tests**: 1192 C#, 619 Python. CI runs on every push, the long firmware campaign every night.

## 2. Next, in this order

1. **The Fable review of 2.1.0** (start prompt below). It decides whether bench day 8 is made with 2.1.0 or with 2.0.4.
1. **Bench day 8** ([plan](../firmware/BENCH-DAY-8.md), the owner at the robot, about 75 minutes): write 2.1.0; plug out; the robot carried to the larger floor; the link, B and the end beep checked lying down; a **cold** drive of 2 s; **one single quarter turn**; the pattern three times; a **warm** drive of 2 s.
   The write and each of four new kinds of movement need the owner's typed approval that day.
2. **Clean-room session on its data**: the tyre while the wheels wind up and in a sweep; the robot's own twist while it rolls and turns (`twist.py`, judged by Q59); whether 2.1.0 learned the motor's strength rightly in the cold and the warm drive (Q58).
3. **App 0.7.0**: a [first pass of its readiness list](FINAL-REVIEW-F1.md#070-the-apps-parts-a-first-pass-s29-2026-12-22) is done, nothing is released. Left: a person at the PC (Narrator, keyboard, controller), the robot, the owner's word, and the review itself by a session of its own.
4. The rest of the bench tests (B1 to B12) and upright tests (U2 to U9); a signing key and a program that sends updates over Bluetooth, one approval at a time.
5. **Bike**: battery and charger, then the released app on it once.

Later, not before: the graphics card for simulations; the robot's display. More: [roadmap](roadmap.md), [improvements](IMPROVEMENTS.md).

**Before a bench day**
- The session that leads it sets the private write tool to that day's build and checksum, tries it on the simulated chip and locks it again afterwards.
- Batteries, glasses, controller. The microphone was TOO QUIET, then gave NO SIGNAL on bench day 4: run `.\scripts\Check-Microphone.ps1`, or plan without a spoken stop.
- Since S29 documents and scripts have moved. A private tool that names one by its old path: [table of moved paths](../firmware/history/README.md#moved-paths). `protocol/`, the data pack, `firmware/` and the build folders did not move.

## 3. Start prompts

**First: the Fable review of 2.1.0** (plain `claude`, a new conversation, no robot)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md and docs/firmware/S30-FINDINGS.md; then docs/firmware/S30-LOG.md, CONTROL.md (chapter 2.1.0) and firmware/core/control_turn.c and control.c as far as you need them.
> No forks, subagents or parallel workers. No robot, no flashing. Review open firmware 2.1.0 before it is written to the robot for the first time.
> 1. Try to break it: what would the sweep do on a real floor that is not the model's? Look for states in which it goes on turning, winds up for nothing, or keeps a wheel fast. Two such faults were found late (S30-LOG, C1, steps 18 and 20); is there a third?
> 2. Answer the three hardest questions at the end of the findings, with numbers where you can.
> 3. Check the numbers that carry the decision: turn_floors.py, smoothness.py --sim, soak.py, acceptance. Judge rates over many robots, never single ones.
> 4. Read docs/firmware/BENCH-DAY-8.md as the owner would: is one single quarter turn the right first try, are its limits right, is anything missing that needs an approval?
> Decide: 2.1.0 to bench day 8, 2.1.0 with changes, or 2.0.4. Change the firmware only for a fault you can show; then run every gate, build it again and put the new sum into the ledger and the plan. End with at most 15 lines.

**Bench day 8** (`.\bench.ps1`, a new conversation, the owner at the robot)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md and the owner's local ledger, then lead docs/firmware/BENCH-DAY-8.md step by step. No forks, subagents or parallel workers.
> Only if the ledger says that the Fable review let 2.1.0 pass. fill_and_build.py must say GO with the ledger's sum for 2.1.0. If the sum is another one: stop, nothing is written.
> Read the four new movements to me, one by one; I type a yes or a no to each. The write needs my flash approval and a typed yes on the day.
> Then: plug out with the switch off; still switched off I carry the robot and its mat to the larger hard floor: the same spot for every run, write down the floor and its distance to the PC.
> I keep the controller in my hand: B is my stop there. "Fast data without the cable" on (Q62), sounds on. Before the first run, lying on its back at that spot: the link (write down the rate; it must hold for a minute), B stops it, and I hear the end beep.
> In every run the PC beeps at 3, 2 and 1 s before the planned end and plays the long tone at the end; the buzz means it was stopped early. Tell me before each run when its beeps come.
> Step 3, the COLD drive: a run of 30 s, forward held about 2.2 s, one try. Ask me whether it moved away from the board's end. Step 4, ONE quarter turn alone, and read its recording against the table before anything else: not good means no patterns today.
> Step 5: the test pattern three times. Step 6, the WARM drive: straight after the third pattern, within two minutes, the robot stays on, one try.
> No balance-point holds, no run with the cable in. Afterwards: export, import into the data pack, compare with 1.0.0 (the three patterns only), smoothness.py, findings, ledger. If 2.1.0 did not pass, 2.0.3 goes back.

**After it: the clean-room session on its data** (plain `claude`, a new conversation, no robot)

> Read .claude/CLAUDE.md, docs/development/LEDGER.md, docs/firmware/S30-FINDINGS.md and bench day 8's findings. No forks, subagents or parallel workers. No robot, no flashing.
> 1. smoothness.py --real --sim: is the real 2.1.0 as smooth as the simulated one? Where not, fit the model first (Q59's rule): the tyre while the wheels wind up, the creep, what a sweep costs; then the law.
> 2. The robot's own twist while it rolls and turns (twist.py). Q58: did it learn the motor's strength rightly, cold and warm? Q63 and Q64 with the real numbers.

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
| Fast data without the cable: on for bench day 8 (Q62) | 2026-12-22, by the CoS | no new frame, 9600 baud, the app steps down to 25 a second by itself |
| The bike by app or toolkit | 2026-12-11 | speed 7.00, steering 3.00, no tuning frames |

**Approved for no day in advance: any write of firmware, and bench day 8's four new kinds of movement** (sweeps, slow last degrees, planned drives, drives of 2 s). Each is typed on the day.
**Never without a new written plan and approval**: flashing; unicycle keys 3 and 9; writes to `FFE2`; tuning frames to the bike; anything over USB but the read-only dump; runs over 420 s; another pattern.

## 5. Active limits

| | Bike | Unicycle |
|---|---|---|
| Battery | 3.7 V per cell to send | 23.5 V to arm, 23.0 V while running |
| Telemetry age | 0.3 s | 0.6 s |
| Gap between frames | 50 ms | 200 ms |
| No input | stop after 0.3 s, disarmed after 5 min | stop after 0.3 s; run limit 3, 10, 30, 60, 120 or 420 s |
| App's stops | speed 7.00, steering 3.00, upright 78° to 98° | reaction wheel above 100, 8° of lean; a turn 0.6 s or 30 gained |
| Start | on the guide's cue | within 1° for 1.5 s; by itself within 2° for 1 s |
| Firmware's own | none | wheel 90 for 1 s, 100 for 0.5 s, 110 at once; 15° of lean; motors off 3.0 s after the last frame |

"Bench day" (experimental, off) stops at 90 after 3 s, 100 at once and 5° of lean. **The power switch is the only sure stop.**

## 6. Known gaps

**On the robot**
- 2.1.0, 2.0.4 and the fast data have never run there. The stop on a frozen sensor is untested; the link-loss stop was seen on 2026-12-21. Both are backups.
- **The nightly campaign is red**, as it was before S30: M20 on Linux, 15.4° where 15 are allowed (plant 5, half the grip). 2.0.4 misses it as often, 4 of 60 sets of noise. The review decides: a better hold there, or a judgement over many sets; that would change a test's limit and needs the owner.
- `false_stops.py` finds 1 robot where it asks for none (older drive model, pushed); 2.0.4 has 3.
- 2.1.0 against its goals, in simulation: a quarter turn takes 5.2 s (goal: under 5), and only one in six is made in a single start; a drive of 2 s swings by 4 to 7°, not under 3° (Q63). On floors with half the grip about 1 robot in 300 is stopped while it makes four turns (2.0.4: 1 in 400, too close to tell apart).
- Never tried: the four diagonal directions, a full turn in one go, the stops of "Bench day", a spoken stop over the motors.
- The unicycle's own button is not covered by any check of the app.
- Nobody has heard the end beep from across a room, and the wheel drawing has had no real data. Both are on bench day 8's list.
- USB keeps a board powered with the switch off: settings in RAM survive until both are off.

**The bike**: its firmware has no command timeout; its voltage collapses while the reaction wheel runs fast; one charger did not charge.

**In the repository**
- Dependabot's app update (pull request 3: Microsoft.Extensions and System.Speech from 10 to 11) is **not taken**: it does not compile, four possible null references in `WindowsVoice.cs`. That is voice code, to be changed with a voice test, not in passing.
- The app's screenshot run at 200 % is slow (up to ten minutes) and fails when two run at once. One theme at a time.
- In every drive of the test pattern the app leaves 0.24, 0.24, then 0.40 s between frames. No frame is missing: that is its designed rhythm, inside the firmware's 0.6 s (S29, a test holds it).
- `docs/firmware/WORKPLAN.md` is finished but stays where it is: a comment in `firmware/core/modules.h` names it, and the proof of the sensor's delay holds the checksum of that folder.
- `.claude/CLAUDE.md` and the [unicycle's safety rules](../devices/unicycle/safety.md) call "on its side" its default position; the owner says it lies on its back. That is safety text: **the owner decides.**

**For the owner to decide**: which limit gives way for straighter long drives (Q63: the steering limit of 45, the speed, or the length); whether the app may ever send the open firmware's save (`30`) and update (`50`) commands.

## 7. How things are done here

- **Push** with `.\scripts\push.ps1 [branch or tag]` only: it scans every new commit for private things, and any hit blocks it. The same scan runs on GitHub. In a fresh clone the hook is off until that script ran once.
- **Commit subjects have at most 72 characters**; details go in the body. Published history is never rewritten. `main` and the `v*` tags are protected.
- **Links** are checked in CI: `python .github/scripts/check_links.py`.
- **Release** only on the owner's word: the version in `app/Directory.Build.props`, `toolkit/pyproject.toml` and `toolkit/src/stm32bc/__init__.py`, its changelog section, push `main`, run the Release workflow by hand (a dry run), then push the tag `v<version>`.
  `BalanceControl.exe` keeps that name: the README's download link depends on it.
