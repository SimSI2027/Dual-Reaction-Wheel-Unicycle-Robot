# Ledger

One page. **Overwrite it, do not append**: at the end of every session and after every major step.
Last update: 2026-12-14, 0.6.0.

## 1. Current state

> **Exception for the unicycle, only for the session of 2026-12-14 (owner's work order, owner at the robot).** Its chip may be
> written, and only by the private tool `.local/fw/flash/flash_unicycle.py`: only the robot's own backup or the reworked build,
> each checked by its SHA-256 first; only this robot's chip (unique ID); only the flash pages those two images use; every byte read back.
> Protection, option bytes and "go" commands do not exist in it. Battery switch off (status line below 6 V) at every write, USB
> powers the chip. Each stage of the private flash plan needs the owner's "yes". Not for the bike. After the session: never flash.

**Version 0.6.0** (what is published: [releases](https://github.com/SimSI2027/STM32-Balance-Control/releases)): a wheel display for the
unicycle, shaped input with reasons on the Drive page, a Firmware card, and support for a reworked unicycle firmware that is recognised in each
connection and never assumed ([decisions](decisions.md) 39 to 41). To the stock firmware the app sends exactly what 0.5.2 sent. 0.5.2 held
everything from the [improvement review](IMPROVEMENTS.md) that needs no robot. **0.5.1, 0.5.2 and 0.6.0 were tested in the simulator and with
fakes only, not on a robot.**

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
its RAM after each switch-on. They are gone at every power-off; its firmware and its stored settings are untouched. Its program was read out a
second time on 2026-12-13: two identical copies, no read protection.

**Private firmware rework for the unicycle: built and tested on the PC, not flashed.** Nothing of it is in this repository. Flashing stays
forbidden until there is a written plan that the owner approves.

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

- Neither robot has a command timeout. **The power switch is the only sure stop.**
- **The unicycle can become deaf**: after one key frame that lost a byte in its middle it ignored 50 of 50 stops (its own program, run on the PC).
- The unicycle's own button starts it without any check.
- USB keeps a board powered with the switch off: RAM tuning survives until both are off, and the unicycle then reads 3.6 V.
- The unicycle's angles creep for some seconds after switch-on. The app waits until they stand still; that wait has not been seen on
  the robot yet.
- Never tried on the unicycle: the stop changes since 0.5.1, a link drop, the four diagonal directions, and everything new in 0.6.0.
- The app's support for the reworked firmware has only met a fake of it.
- The bike's battery reading collapses while its wheel runs fast. One charger did not charge.

## 5. Next, in this order

1. **Bike: battery and charger check, then 0.6.0 on the bike** (item 5, Opus 5.5, with the owner). Its input is shaped now: check that
   driving feels the same and that a release still stops at once.
2. **Unicycle driving test with 0.6.0 and the stock firmware** (item 10). First Space while disarmed, then a link drop: check the red warning
   and the stop afterwards. Compare the wheel display with the real wheels: directions, numbers, peaks.
3. With the owner's written approval only: a spare board, proof that the backup can be put back, then the rework on the robot, stage by stage.

The rest of the list: [improvements](IMPROVEMENTS.md). Details: [roadmap](roadmap.md). Background: [development log](development-log.md), [tuning plan](../devices/unicycle/tuning-plan.md).

## 6. Start prompt for the next session

> Read .claude/CLAUDE.md and docs/development/LEDGER.md. Start with step 1 of "Next": the bike's battery, then 0.6.0 on the bike.
> Say what you need from me before anything is switched on.
