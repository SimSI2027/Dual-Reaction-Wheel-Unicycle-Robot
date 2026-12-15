# Ledger

One page. **Overwrite it, do not append**: at the end of every session and after every major step.
Last update: 2026-12-14, night: open firmware S3 done (every Sonnet task, the simulation harness, a status page); no robot. Branch `cleanroom/fw2-framework`, not merged.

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

**[Status page](../firmware/STATUS.md)**, [acceptance](../firmware/ACCEPTANCE-S3.md), [log of S3](../firmware/S3-LOG.md). It does not balance yet.

- **Done and tested on the PC:** safety core (owner's decisions Q3, Q5, Q10, Q13 built in), parser, commands, status line and USB
  telemetry, settings, storage, EEPROM and sensor drivers, bootloader decision, journal, image check and Ed25519 (Monocypher 4.0.2,
  unchanged), image packing tool, the firmware's side of updates, time and size budget (partial).
- **Simulation:** [tests/model](../../firmware/tests/model/README.md), the core against the data pack's plant, scenario files. Every
  model test is written; M5, M7, M8 pass; the others report **pending** until there is a control law. R7 passes.
- **Tests:** `python firmware/scripts/host_tests.py` (15 programs, replay R1, model tests 4 pass / 11 pending, R7); CI green on
  gcc and clang with sanitizers. Needs `firmware/requirements-test.txt`.
- **Missing:** attitude filter (T5), control law (T6a to T6d), hardware layer (T10), update protocol (T8), bootloader hardware (T12);
  then finishing T14. 14 board values open: a robot build does not compile.
- **Terminology:** *reaction-wheel unicycle robot*, **reaction wheel A / B** (`fly_a`, `fly_b` stay as data names).
- **For the owner:** Q18 (zeros limited to ±2° so the 1.x app keeps reading page 4, though the command table allows ±3°). Q19 (a
  trial firmware confirms itself even with a silent EEPROM). Later, before the bootloader is built: a signing key outside the
  repository (`firmware/scripts/pack_image.py keygen`), its public half in `firmware/boot/bl_key.h` (all zeros now).

## 5. Next, in this order

**The open-firmware series** (owner's plan, 2026-12-14):

| Session | Work | Robot |
|---|---|---|
| S1, S2 | review of 1.0.0, data pack, specification; framework and safety core | done |
| S3 | the Sonnet tasks, simulation harness, status page | done, on its branch |
| **S4a** | **Opus 5.5 High: the attitude filter (T5) and the control law (T6a to T6d)** against the model tests | none |
| S4b | Opus: hardware layer (T10), update protocol (T8), bootloader hardware (T12), finish T14 | none |
| S5 | every H, R and M test; independent review against the specification; clean-room and privacy scan | none |
| S6 | open points measured, bench tests B1 to B12, upright tests U1 to U9, one approval at a time. **Needs a new flash approval**: "never flash" holds until the owner says otherwise | yes |

Besides: **app 0.6.2**, the automatic calibration (owner's decision first: take a calm result within 1° of the factory zero, ask only after the
flywheels stopped drifting); **bike**: battery and charger check, then 0.6.1 on the bike.

The rest of the list: [improvements](IMPROVEMENTS.md). Details: [roadmap](roadmap.md). Background: [development log](development-log.md).

## 6. Start prompt for the next session (Opus 5.5 High: the control law)

> Work only in the clean-room clone, on `cleanroom/fw2-framework`; merge `origin/main` into it first. Read
> docs/firmware-spec/CLEANROOM.md and follow it strictly (never `.local/`, vendor material or the private firmware; no forks,
> subagents or parallel workers; no robot: never connect, send or flash). Then read docs/development/LEDGER.md,
> docs/firmware/STATUS.md, docs/firmware/ARCHITECTURE.md, docs/firmware/S3-LOG.md, docs/firmware-spec/03-control.md and
> firmware/tests/model/README.md. Do WORKPLAN T5 (attitude filter, `firmware/core/attitude.c`) and then T6a to T6d (control law,
> `firmware/core/control*.c`, design and margins in docs/firmware/CONTROL.md) behind the interfaces in core/modules.h: the
> simulation links them by itself, and the model tests M1 to M4, M6, M9 to M12, R5 and R6 turn from pending into pass or fail.
> M12 first: the stand-in is 2.2° off while the drive wheel accelerates, the limit is 0.3°. Never loosen a pass criterion or a
> safety rule to get a pass; where the plant model cannot judge something (its MODEL.md), say so. Commit after every task, push,
> log in docs/firmware/S4-LOG.md, and end with all tests passing and CI green.
