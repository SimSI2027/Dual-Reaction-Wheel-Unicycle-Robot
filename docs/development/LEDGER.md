# Ledger

One page. **Overwrite it, do not append**: at the end of every session and after every major step.
Last update: 2026-12-14, after the first standing tests of the reworked unicycle firmware.

## 1. Current state

**Version 0.6.0** (what is published: [releases](https://github.com/SimSI2027/STM32-Balance-Control/releases)): a wheel display for the
unicycle, shaped input with reasons on the Drive page, a Firmware card, and support for a reworked unicycle firmware that is recognised in each
connection and never assumed ([decisions](decisions.md) 39 to 41). To the stock firmware the app sends exactly what 0.5.2 sent. 0.5.2 held
everything from the [improvement review](IMPROVEMENTS.md) that needs no robot. **0.5.1, 0.5.2 and 0.6.0 were driven in the simulator and with
fakes only.** 0.6.0 was connected to the unicycle lying down: it named the reworked firmware, and its stop was acknowledged.

**Layout:** `app/` (C#), `toolkit/` (Python), `protocol/`, `docs/` ([index](../README.md)). Everything local is in `.local/`: build output (the app is
`.local/publish/BalanceControl.exe`), captures, reports, vendor files, tools, private notes.

**Tests:** 622 C#, 499 Python (3.11, 3.12 and 3.14). The Python tests run on a virtual clock by default; `real_time` marks the few that need the real one.
CI also measures the coverage of the safety core (90 % of its lines).

**GitHub:** `main` and the `v*` tags are protected (no force push, no deletion), Dependabot opens pull requests, nothing merges by itself.

**Releasing:** set the version in `app/Directory.Build.props`, `toolkit/pyproject.toml` and `toolkit/src/stm32bc/__init__.py`, add its changelog section, push
`main`, run the Release workflow by hand (dry run, publishes nothing), then push the tag `v<version>`. `BalanceControl.exe` keeps that
name in every release: the README's download link depends on it.

**Bike.** Drives from the PC keyboard and from the app, and balances when it is let go at the right moment: 12 of 12 starts on the
app's cue. Its settings were never changed. The app was last run on it as 0.3.0.

**Unicycle.** Experimental. Balances for the full 30 s of a run and drives forward, back and spins, with gains that the app puts into
its RAM after each switch-on. They are gone at every power-off. All of that was with its stock program.

**The unicycle runs the private reworked firmware 1.0.0 since 2026-12-14, and it balances** (same day, evening, owner holding it at the start). 30 s with
its new control parts off (it stands like the stock program) and 30 s with them on (the owner: smoother; the flywheels drain to near 0). On the robot, each in its
own run: the stop key (motors off 0.03 s later), a damaged stop frame followed by a stop, **a cut link (it stopped itself 3.0 s after the last frame)**, and its
own flywheel-speed stop, which caught three bad starts. Forward and back work. Turns are weak: the app ends a turn at 0.6 s or at flywheel 30, and the
flywheels often stand near 30 already. Not tested: the stop on a frozen sensor ([findings](../devices/unicycle/findings.md)). Nothing of the firmware is in
this repository. **The rules are again "never flash" and only the normal list of frames.**

## 2. Why the flywheels run away, and the fix for each

Evidence and numbers: [unicycle findings](../devices/unicycle/findings.md), "Runaway causes, ranked again".

| # | Cause | Confidence | Fix | State |
|---|---|---|---|---|
| 1 | **Bad start**: tilted, tipping or still held when the motors come on | high | the app starts it, once it has been within 2° for 1 s | works on the robot |
| 2 | **Heading hold winds up**: every turn of the body adds flywheel speed on both, and it never drains | high | turn-rate I 25 -> 13 | in the app, but **only until the first spin**: then the robot uses 20 again |
| 3 | **Sideways zero 0.3° to 0.6° off** the real balance point, which moves with the place on the floor | high for the effect | not settable by command; flywheel speed P 8 -> 9 | no clear gain, not worse |
| 4 | 14 Hz shake of the drive motor | high | pitch D 50 -> 40 | **confirmed** |
| 5 | Drive position term overshoots after a key, stalls on carpet | medium | drive speed I 100 -> 64 | smaller swing |
| 6 | Drive motor sticks and answers 30 to 40 ms late: rocking at rest | medium-high | pitch P 1550 -> 1400 | standing stays at 0.25°: **the gains are at their limit** |
| 7 | The robot rewrites its own sideways zero above flywheel 100 | high, its own program run on the PC | stop limit stays below 100; power cycle after it | in the app |
| 8 | **A held spin**: the floor resists, so both flywheels gain about 60 a second | medium-high | the app ends a turn at 30, or after 0.6 s | works on the robot |

2 and 3 add up on one wheel, which is what ended the early runs.

**Calm settings in the app**: turn-rate I 13 and D 32, flywheel speed P 9, pitch P 1400, pitch D 40, drive I 64.

## 3. Active safety limits

| | Bike | Unicycle |
|---|---|---|
| Battery | 3.7 V per cell to send | 24.0 V to arm, 23.0 V while running |
| Telemetry age | 0.3 s | 0.6 s |
| Frame gap | 50 ms | 200 ms |
| Stop without input | 0.3 s; disarms after 5 min | 0.3 s; run limit 3, 10 or 30 s |
| Other | speed 7.00, steering 3.00, upright 78° to 98° | flywheel 60 (100 while turning), e-stop at 8° of lean (robot's own cut-off 15°), start within 1° for 1.5 s, by itself 2° for 1 s |

**Never, without a new written plan and the owner's approval:** flashing; unicycle keys 3 and 9 (EEPROM) and writes to `FFE2`; tuning frames
to the bike; anything sent over USB except the read-only dump; unicycle runs over 30 s.

## 4. Known issues

- The bike has no command timeout. The unicycle's reworked firmware stopped 3.0 s after a cut link, in one test. **The power switch is still the only sure stop.**
- **With its stock program the unicycle can become deaf** (with the reworked one not: 16 of 16 on the robot): after one key frame that lost a byte in its middle it ignored 50 of 50 stops (its own program, run on the PC).
- The unicycle's own button starts the stock program without any check. The reworked one should refuse unless upright; on the robot only key 1 was tried.
- USB keeps a board powered with the switch off: RAM tuning survives until both are off, and the unicycle then reads 3.6 V.
- The unicycle's angles creep for some seconds after switch-on. The app waits until they stand still; that wait has not been seen on
  the robot yet.
- **Unicycle turns are cut short**: the app (and the reworked firmware) end a turn when a flywheel reads 30, also when it read about 30 before the turn began.
  A turn of 360° on the spot is not possible yet.
- **A start 0.9° off sideways, or while held, runs the flywheels to the firmware's limit in 0.3 to 0.6 s** (its own stop catches it). Start within about 0.4°.
- The app once ended a run as "refused the start" while the robot was balancing: over Bluetooth it saw the flywheels too slow to count.
- The unicycle stands 0.5° off its stored sideways zero; the zero has not been calibrated on the robot yet.
- Never tried on the unicycle: the four diagonal directions. The app calls a robot that never saved settings "saved block unreadable".
- The bike's battery reading collapses while its wheel runs fast. One charger did not charge.

## 5. Next, in this order

1. **Unicycle: calibrate its sideways zero** (the approved calibration command, supervised), then one 30 s run: does the sideways wander and the flywheel
   offset go away?
2. **App:** let go of a turn when the flywheels have *gained* 30 since it began; no false "refused the start". Then a turn of 360° on the spot in short steps
   of about 10°, each followed by a pause in which the flywheels slow down while the floor holds the body (seen once); that needs runs over 30 s, which are not approved.
3. **Bike: battery and charger check, then 0.6.0 on the bike** (item 5, Opus 5.5, with the owner).

The rest of the list: [improvements](IMPROVEMENTS.md). Details: [roadmap](roadmap.md). Background: [development log](development-log.md), [tuning plan](../devices/unicycle/tuning-plan.md).

## 6. Start prompt for the next session

> Read .claude/CLAUDE.md and docs/development/LEDGER.md. If `.local/private/LEDGER.md` exists, read it and the session summary it names.
> Start with step 1 of "Next": calibrate the unicycle's sideways zero. Never flash. Say what you need from me before anything is switched on.
