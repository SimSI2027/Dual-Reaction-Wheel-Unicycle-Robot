# Ledger

One page. **Overwrite it, do not append**: at the end of every session and after every major step.
Last update: 2026-12-13, first public release (0.5.0).

## 1. Current state

**The project is paused at 0.5.0**, the first public release:
[v0.5.0](https://github.com/SimSI2027/STM32-Balance-Control/releases/tag/v0.5.0). Its files were built on a PC from the tag, because
the release workflow stopped at a test with a timing problem. The test is fixed on `main`; the next tag is the first real try of that
workflow's last two steps.

**Bike.** Drives from the PC keyboard and from the app, and balances when it is let go at the right moment: 12 of 12 starts on the
app's cue. Its settings were never changed. The app was last run on it as 0.3.0.

**Unicycle.** Experimental. Balances for the full 30 s of a run and drives forward, back and spins, with gains that the app puts into
its RAM after each switch-on. They are gone at every power-off; its firmware and its stored settings are untouched.

## 2. Why the flywheels run away, and the fix for each

Evidence and numbers: [unicycle findings](devices/unicycle/findings.md), "Runaway causes, ranked again".

| # | Cause | Confidence | Fix | State |
|---|---|---|---|---|
| 1 | **Bad start**: tilted, tipping or still held when the motors come on | high | the app starts it, once it has been within 2° for 1 s | works on the robot |
| 2 | **Heading hold winds up**: every turn of the body adds flywheel speed on both, and it never drains | high | turn-rate I 25 -> 13 | in the app; gain not proven by a clean repeat |
| 3 | **Sideways zero 0.3° to 0.6° off** the real balance point, which moves with the place on the floor | high for the effect | not settable by command; flywheel speed P 8 -> 9 | no clear gain, not worse |
| 4 | 14 Hz shake of the drive motor | high | pitch D 50 -> 40 | **confirmed** |
| 5 | Drive position term overshoots after a key, stalls on carpet | medium | drive speed I 100 -> 64 | smaller swing |
| 6 | Drive motor sticks and answers 30 to 40 ms late: rocking at rest | medium-high | pitch P 1550 -> 1400 | standing stays at 0.25°: **the gains are at their limit** |
| 7 | The robot rewrites its own sideways zero above flywheel 100 | read in its program, not seen | stop limit stays below 100; power cycle after it | in the app |
| 8 | **A held spin**: the floor resists, so both flywheels gain about 60 a second | medium-high | the app ends a turn at 30, or after 0.6 s | works on the robot |

2 and 3 add up on one wheel, which is what ended the early runs.

**Calm settings in the app**: turn-rate I 13 and D 32, flywheel speed P 9, pitch P 1400, pitch D 40, drive I 64.

## 3. Active safety limits

| | Bike | Unicycle |
|---|---|---|
| Battery | 3.7 V per cell to send | 24.0 V to arm, 23.0 V while running |
| Telemetry age | 0.3 s | 0.6 s |
| Frame gap | 50 ms | 200 ms |
| Stop without input | 0.3 s | 0.3 s; run limit 3, 10 or 30 s |
| Other | speed 7.00, steering 3.00, upright 78° to 98° | flywheel 60 (100 while turning), e-stop at 8° of lean (robot's own cut-off 15°), start within 1° for 1.5 s, by itself 2° for 1 s |

**Never, without a new written plan and the owner's approval:** flashing; unicycle keys 3 and 9 (EEPROM) and writes to `FFE2`; tuning frames
to the bike; anything sent over USB except the read-only dump; unicycle runs over 30 s.

## 4. Known issues

- Neither robot has a command timeout. **The power switch is the only sure stop.**
- The unicycle's own button starts it without any check.
- USB keeps a board powered with the switch off: RAM tuning survives until both are off, and the unicycle then reads 3.6 V.
- The unicycle's angles creep for some seconds after switch-on. The app waits until they stand still; that wait has not been seen on
  the robot yet.
- Never tried on the unicycle: a link drop, and the four diagonal directions.
- The bike's battery reading collapses while its wheel runs fast. One charger did not charge.

## 5. Next, in this order

1. **Unicycle driving test.**
2. **Unicycle firmware**: backup and a rebuild that works, then one run for the firmware rework.
3. **Bike battery and charger check.**

Details: [roadmap](roadmap.md). Background: [development log](development-log.md), [tuning plan](devices/unicycle/tuning-plan.md).

## 6. Start prompt for the next session

> Read CLAUDE.md and docs/LEDGER.md. The project was paused at 0.5.0. Start with step 1 of "Next": the unicycle driving test.
> Say what you need from me before anything is switched on.
