# Ledger

One page. **Overwrite it, do not append**: at the end of every session and after every major step.
Last update: 2026-12-15: open firmware S5 done (the drive belt's slack measured, modelled and compensated; the owner's answers built in); no robot. Branch
`cleanroom/fw2-framework`, not merged.

## 1. Current state

**Version 0.6.1** (published: [releases](https://github.com/SimSI2027/STM32-Balance-Control/releases)): a unicycle turn ends when a flywheel has
gained 30 since the turn began (not when it reads 30); a start counts as refused only when every wheel reads 0 for 2.5 s; the app calibrates the
reworked firmware's balance zero itself once per connection; "no saved settings" instead of "saved block unreadable" ([decisions](decisions.md) 42).
0.6.1 ran two 30 s runs on the unicycle; 0.6.0 and older were run on it lying down, 0.3.0 was the last on the bike.

**Layout:** `app/` (C#), `toolkit/` (Python), `protocol/`, `docs/` ([index](../README.md)). Everything local is in `.local/`: build output (the app is
`.local/publish/BalanceControl.exe`), captures, reports, vendor files, tools, private notes.

**Tests:** 636 C#, 499 Python (3.11, 3.12 and 3.14). The Python tests run on a virtual clock by default; `real_time` marks the few that need the real one.
CI also measures the coverage of the safety core (90 % of its lines).

**GitHub:** `main` and the `v*` tags are protected (no force push, no deletion), Dependabot opens pull requests, nothing merges by itself.

**Releasing:** set the version in `app/Directory.Build.props`, `toolkit/pyproject.toml` and `toolkit/src/stm32bc/__init__.py`, add its changelog section, push
`main`, run the Release workflow by hand (dry run, publishes nothing), then push the tag `v<version>`. `BalanceControl.exe` keeps that
name in every release: the README's download link depends on it.

**Bike.** Drives from the PC keyboard and from the app, and balances when it is let go at the right moment: 12 of 12 starts on the
app's cue. Its settings were never changed. The app was last run on it as 0.3.0.

**Unicycle.** Runs the private reworked firmware 1.0.0 since 2026-12-14; **it passed stage 4 and stays** (owner). Nothing of the firmware is in
this repository. It balances 30 s with its new control parts on; its stop key, a damaged frame, a cut link (it stopped 3.0 s after the last frame) and
its flywheel-speed stop worked on the robot. Not tested: its stop on a frozen sensor. With 0.6.1 (late evening): two 30 s runs, flywheel peaks 17 and 31.
**Rules since 2026-12-14** ([safety](../guides/safety.md)): never flash; starts follow the normal arming flow; a script may tick the arm checklist, arm and
start only after the owner, at the robot, confirmed every item of that run's checklist (logged).

## 2. Why the flywheels run away, and the fix for each

Evidence and numbers: [unicycle findings](../devices/unicycle/findings.md).

| # | Cause | Confidence | Fix | State |
|---|---|---|---|---|
| 1 | **Bad start**: tilted, tipping or still held when the motors come on | high | the app starts it within 2° for 1 s; the voice guide waits for 0.4° sideways; the firmware's own speed stop catches the rest | works on the robot |
| 2 | **Heading hold winds up** (stock program: turn-rate I back to 20 after a spin) | high | gone in firmware 1.0.0 | done |
| 3 | **Sideways zero off the real balance point**, which moves by about 0.5° from run to run and place to place | high | firmware 1.0.0's slow trim; calibration by command (C1) | trim works (flywheels 5 to 15 apart); C1 not yet taken on the robot |
| 4 | 14 Hz shake of the drive motor | high | pitch D 50 -> 40 | confirmed |
| 5 | Drive position term overshoots after a key, stalls on carpet | medium | drive speed I 100 -> 64 | smaller swing |
| 6 | Drive motor sticks and answers late: rocking at rest | medium-high | pitch P 1550 -> 1400 | at its limit; slack belt (owner) |
| 7 | The stock program rewrites its own zero above flywheel 100 | high | gone in firmware 1.0.0 | done |
| 8 | **A held spin**: the floor resists, both flywheels gain about 60 a second | medium-high | turns of 0.6 s at most | works |

## 3. Active safety limits

| | Bike | Unicycle |
|---|---|---|
| Battery | 3.7 V per cell to send | 24.0 V to arm, 23.0 V while running |
| Telemetry age | 0.3 s | 0.6 s |
| Frame gap | 50 ms | 200 ms |
| Stop without input | 0.3 s; disarms after 5 min | 0.3 s; run limit 3, 10 or 30 s |
| Other | speed 7.00, steering 3.00, upright 78° to 98° | flywheel 60 (100 while turning), turn 0.6 s or 30 gained, e-stop at 8° of lean (robot's own cut-off 15°), start within 1° for 1.5 s, by itself 2° for 1 s |

**Never, without a new written plan and the owner's approval:** flashing; unicycle keys 3 and 9 (EEPROM) and writes to `FFE2`; tuning frames
to the bike; anything sent over USB except the read-only dump; unicycle runs over 30 s (one approved attempt of 90 s for a 360° turn was not used:
[plan](../devices/unicycle/turn-360-plan.md)).

## 4. Known issues

- The bike has no command timeout. The unicycle's reworked firmware stopped 3.0 s after a cut link, in one test. **The power switch is still the only sure stop.**
- **Unicycle turns barely turn it** (1° to 5° per 0.5 s burst): firmware 1.0.0 ends a turn itself once a flywheel reads 30, and the flywheels stand 13 to 20
  apart. The app's own rule is relative since 0.6.1. A 360° turn needs the open firmware (turns as bursts, [specification](../firmware-spec/03-control.md)).
- **The app's automatic calibration is built on a fixed target (3.5 ± 0.3)**, but the balance point moved to 2.8 to 3.1 today. And it asks too early: the
  robot refused it because the flywheels still drifted after the start. Harmless (refused, or undone with factory zeros), but it will rarely help.
- The unicycle's own button starts the stock program without any check; the reworked one should refuse unless upright (only key 1 was tried).
- USB keeps a board powered with the switch off: RAM settings survive until both are off.
- An emergency stop by the Space key was logged once (20:05:41) with nobody at the keyboard knowingly; harmless (lying, disarmed), cause unknown.
- Never tried on the unicycle: the four diagonal directions. The bike's battery reading collapses while its wheel runs fast. One charger did not charge.

## 4a. Open firmware: S1 done (2026-12-14, night, no robot)

- **Review of 1.0.0** (private): no critical finding. High: a turn is cut at an absolute flywheel speed and the heading held from before it pulls the body
  back (net 1° to 3° of a 0.5 s burst); no soft start, so a held start winds the flywheels to 92 to 101; the zero it needs moves between runs and its
  trim is forgotten at each stop. Medium: the dead-man waits for a joystick frame; its loop-time maximum has a timer race (real worst about 2.45 ms).
- **[Test-data pack](../research/data-pack/README.md)**: 30 runs at 200 Hz (stock and 1.0.0), state frames, the plant model, scripts for every table and
  figure. Sanitised: no addresses, ports, names, paths or clock times.
- **[Clean-room specification](../firmware-spec/README.md)**: hardware map, protocol (version 2.0.0, compatible with 1.x), control (turns as bursts,
  360°, soft start, balance-point estimate, C1 that waits for calm, zeros by value), 20 safety rules with acceptance tests (host, replay, model, bench,
  upright), timing, its own EEPROM layout, a Bluetooth update bootloader with rollback.

## 4b. Open firmware: where it stands (branch `cleanroom/fw2-framework`, not merged, never on a robot)

**[Status page](../firmware/STATUS.md)** with figures, [acceptance](../firmware/ACCEPTANCE-S5.md), [control law and margins](../firmware/CONTROL.md),
logs of [S4](../firmware/S4-LOG.md) and [S5](../firmware/S5-LOG.md).

- In simulation it balances, drives and turns (360° in about a minute). **The [work plan](../firmware/WORKPLAN.md) is done.**
- **The drive belt** (owner: the push comes too late and too hard): the recordings show 8 to 10 counts of slack, 10 ms dead time and a 60 ms motor lag
  ([belt.md](../research/data-pack/results/belt.md)). The plant model has a drive with that belt now, beside the older one without. The firmware closes the gap with a
  gentle push, limits the command's change, and has a retuned pitch loop. Slack and limit are settings on page 6 (command `61`), in RAM until saved.
- **Robustness**, made-up robots not used for tuning in S5: with the slack belt 997 and 994 of 1000 stand (S4's control: 655 and 687), the rest never started; on the older
  drive model 987 and 978 (950 and 953). Front to back with 10 ms more delay is still the weak point; delay is the first thing to measure on the robot.
- **The linked programs run on an emulated chip** (`firmware/tests/target/`). Longest tick 1.66 ms of 2.0 (estimate); firmware 31 KB of 110, bootloader
  20 KB of 32.
- **Tests:** `host_tests.py` (19 programs, R1 to R7, 18 of 18 model tests), `test_target.py` (47 checks), `monte_carlo.py`, `design_control.py --check`.
- **14 board values are open**: a robot build does not compile. Tests use invented ones (`firmware/tests/board/`), never for the robot.
- **Terminology:** *reaction-wheel unicycle robot*, **reaction wheel A / B** (`fly_a`, `fly_b` stay as data names).
- **For the owner:** Q23 (tests M9 and M10 look at one noisy run and pass partly by luck; proposal in [QUESTIONS](../../firmware/QUESTIONS.md)); whether the app may send
  settings frames for page 6 ([APP-CHANGES](../firmware/APP-CHANGES.md), row 7). Later: a signing key outside the repository (`pack_image.py keygen`), its public
  half in `firmware/boot/bl_key.h` (all zeros now).

## 5. Next, in this order

**The open-firmware series** (owner's plan, 2026-12-14):

| Session | Work | Robot |
|---|---|---|
| S1 to S5 | specification and data pack; safety core; the rest of the firmware, bootloader, simulation; the slack belt | done, on its branch |
| **S6** | **independent review** of control law, bootloader and hardware layer against the specification; clean-room and privacy scan; the owner's answers built in; merge | none |
| S7 | open points and sensor delay measured, bench tests B1 to B12, upright tests U1 to U9, one approval at a time. **Needs a new flash approval**: "never flash" holds until the owner says otherwise | yes |

Before S7, in the ordinary working copy: [what the app needs](../firmware/APP-CHANGES.md) (at least its points 1 and 2).

Besides: **app 0.6.2**, the automatic calibration (owner's decision first: take a calm result within 1° of the factory zero, ask only after the
flywheels stopped drifting); **bike**: battery and charger check, then 0.6.1 on the bike.

The rest of the list: [improvements](IMPROVEMENTS.md). Details: [roadmap](roadmap.md). Background: [development log](development-log.md).

## 6. Start prompt for the next session (S6: independent review; Opus 5.5 xhigh, a fresh session)

> Work only in the clean-room clone, on `cleanroom/fw2-framework`. Read docs/firmware-spec/CLEANROOM.md and follow it strictly (never `.local/`, vendor
> material or the private firmware; no forks, subagents or parallel workers; no robot: never connect, send or flash; create no signing key). Then read
> docs/development/LEDGER.md, docs/firmware/STATUS.md, ARCHITECTURE.md, CONTROL.md, S4-LOG.md, S5-LOG.md, ACCEPTANCE-S5.md and firmware/QUESTIONS.md. You did not write this code:
> review it against docs/firmware-spec/, requirement by requirement, in the order of "What Fable should check" in WORKPLAN.md. Look hardest at: the safe
> state and the first instructions after reset (hal/stm32f1/chip.c, startup.c) against RM0008; the flash driver's address guard; that nothing starts an image
> that was never verified; the belt code in core/control.c (follow_belt, take_up, eased) and whether its gains fit the model rather than the robot; the register model of tests/host/sim_chip.h and tests/target/chip.py, which was written by the same hand as the code it checks;
> Monte Carlo robot 1862 (stands with the belt, still runs away on the older drive model); the margins with 10 ms more delay; the time budget's assumption of 2 cycles an instruction. Fix what is clear, with a test first;
> write down the rest in docs/firmware/REVIEW-S6.md. Never loosen a criterion or a safety rule. Commit after every step, push, end with CI green.
