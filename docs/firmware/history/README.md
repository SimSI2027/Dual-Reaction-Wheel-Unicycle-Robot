# History of the open firmware's documents

Finished bench days, session logs, reviews and plans, as they were written. **Nothing here is current**: what is, is in [the folder above](../README.md), and the state of the project in the [ledger](../../development/LEDGER.md).

## Bench days

- [BD4-LOG](BD4-LOG.md): Bench day 4: log
- [BD5-FINDINGS](BD5-FINDINGS.md): Bench day 5: findings for the tuning session
- [BD5-LOG](BD5-LOG.md): Bench day 5: log
- [BD6-FINDINGS](BD6-FINDINGS.md): Bench day 6: findings for the next tuning session
- [BD6-LOG](BD6-LOG.md): Bench day 6: log
- [BD7-FINDINGS](BD7-FINDINGS.md): Bench day 7: findings for the next tuning session
- [BD7-LOG](BD7-LOG.md): Bench day 7: log
- [BD8-LOG](BD8-LOG.md): Bench day 8, the data day: log
- [FLIGHT-1-LOG](FLIGHT-1-LOG.md): Flight 1: log
- [FLIGHT-2-LOG](FLIGHT-2-LOG.md): Flight 2: log
- [FLIGHT-3-LOG](FLIGHT-3-LOG.md): Flight 3: log
- [FLIGHT-4-LOG](FLIGHT-4-LOG.md): Flight 4: log
- [FLIGHT-5-LOG](FLIGHT-5-LOG.md): Flight 5: log
- [FLIGHT-6-LOG](FLIGHT-6-LOG.md): Flight 6: log
- [FLIGHT-7-LOG](FLIGHT-7-LOG.md): Flight 7: log
- [FLIGHT-8-LOG](FLIGHT-8-LOG.md): Flight 8: log
- [FLIGHT-9-LOG](FLIGHT-9-LOG.md): Flight 9: log
- [FLIGHT-10-LOG](FLIGHT-10-LOG.md): Flight 10: log
- [BENCH-DAY-2-READINESS](BENCH-DAY-2-READINESS.md): Bench day 2: ready for the day?
- [BENCH-DAY-2-REVIEW-F1](BENCH-DAY-2-REVIEW-F1.md): F1: safety review of bench day 2, and GO / NO GO for the first start of 2.0.0
- [BENCH-DAY-2](BENCH-DAY-2.md): Bench day 2
- [BENCH-DAY-3](BENCH-DAY-3.md): Bench day 3
- [BENCH-DAY-4](BENCH-DAY-4.md): Bench day 4
- [BENCH-DAY-6](BENCH-DAY-6.md): Bench day 6
- [BENCH-DAY-7](BENCH-DAY-7.md): Bench day 7

## Session logs

- [F2-LOG](F2-LOG.md): F2 log: 2.0.0 onto the robot without measuring the delay by hand
- [F3-LOG](F3-LOG.md): F3 log: a 2.0.1 that beats 1.0.0
- [F4-LOG](F4-LOG.md): F4 log: cable-free runs, the loosened tests, the twist fitted again
- [S2-LOG](S2-LOG.md): S2 log: framework for open firmware 2.0.0
- [S3-LOG](S3-LOG.md): S3 log: the Sonnet tasks of the work plan and the groundwork for the control law
- [S4-LOG](S4-LOG.md): S4 log: attitude filter, control law, hardware layer, update protocol
- [S5-LOG](S5-LOG.md): S5 log: belt slack, smooth push, the owner's decisions
- [S7-LOG](S7-LOG.md): S7 log: the review's fix list
- [S9-LOG](S9-LOG.md): S9 log: sines and cosines, the test campaign, the recording pipeline
- [S11-LOG](S11-LOG.md): S11 log: the drive-wheel rule (Q29), heading drift, the campaign again, softer hands
- [S12-LOG](S12-LOG.md): S12 log: the owner's answers to Q31 to Q34, the heading on a slippery floor, the recording pipeline
- [S13-LOG](S13-LOG.md): S13 log: the sensor's clock, the values of bench day 1, the way to bench day 2
- [S17-LOG](S17-LOG.md): S17 log: does the default mode push, and the 360° turn on a grippy floor
- [S18-LOG](S18-LOG.md): S18 log: the decisions after review F1, and the four tasks before bench day 2
- [S21-LOG](S21-LOG.md): S21 log: as little measuring as possible before 2.0.0
- [S23-LOG](S23-LOG.md): S23 log: the model's two gaps, the sequencer, bench day 6 ready
- [S25-LOG](S25-LOG.md): S25 log: the model after bench day 6, firmware 2.0.3, bench day 7 ready

## Reviews, plans and acceptance

- [ACCEPTANCE-S3](ACCEPTANCE-S3.md): Acceptance after S3
- [ACCEPTANCE-S4](ACCEPTANCE-S4.md): Acceptance after S4
- [ACCEPTANCE-S5](ACCEPTANCE-S5.md): Acceptance after S5
- [FABLE-S8](FABLE-S8.md): Session S8: why the item 4 build crashed on the emulated chip
- [FABLE-S10](FABLE-S10.md): Session S10: the grabbed robot, the late stops, robot 207
- [PLAN-F1](PLAN-F1.md): Plan F1: clean-room firmware tasks
- [REVIEW-F1](REVIEW-F1.md): F1: review of open firmware 2.0.0 before its first start
- [REVIEW-S2](REVIEW-S2.md): Engineering review of the open-firmware specification (S2)
- [REVIEW-S6](REVIEW-S6.md): S6: independent review of the open firmware (control, safety, bootloader, tests)
- [STATUS](STATUS.md): Open firmware 2.0.0 for the Dual-Reaction-Wheel Unicycle Robot: status

Also: [review F1's studies](review-f1/README.md) (scripts and results), [the values of bench day 2](bench-day-2-values.toml) (bench day 3's replaced them).

## Moved paths

Moved on 2026-12-22 (session S29), for tools and notes outside this repository that name a file by its old path. Not moved: `protocol/`, `docs/research/data-pack/`, everything in `firmware/`, `docs/firmware/bench-day-3-values.toml`, `docs/firmware/figures/`, the build folders, `Start-BalanceControl.ps1` and the script that starts bench mode.

| Old | New |
|---|---|
| `Check-Microphone.ps1` | `scripts/Check-Microphone.ps1` |
| `build.ps1` | `scripts/build.ps1` |
| `docs/development/S20-LOG.md` | `docs/development/history/S20-LOG.md` |
| `docs/development/S22-LOG.md` | `docs/development/history/S22-LOG.md` |
| `docs/development/S24-LOG.md` | `docs/development/history/S24-LOG.md` |
| `docs/development/audit-2026-12.md` | `docs/development/history/audit-2026-12.md` |
| `docs/firmware/ACCEPTANCE-S3.md` | `docs/firmware/history/ACCEPTANCE-S3.md` |
| `docs/firmware/ACCEPTANCE-S4.md` | `docs/firmware/history/ACCEPTANCE-S4.md` |
| `docs/firmware/ACCEPTANCE-S5.md` | `docs/firmware/history/ACCEPTANCE-S5.md` |
| `docs/firmware/BD4-LOG.md` | `docs/firmware/history/BD4-LOG.md` |
| `docs/firmware/BD5-FINDINGS.md` | `docs/firmware/history/BD5-FINDINGS.md` |
| `docs/firmware/BD5-LOG.md` | `docs/firmware/history/BD5-LOG.md` |
| `docs/firmware/BD6-FINDINGS.md` | `docs/firmware/history/BD6-FINDINGS.md` |
| `docs/firmware/BD6-LOG.md` | `docs/firmware/history/BD6-LOG.md` |
| `docs/firmware/BD7-FINDINGS.md` | `docs/firmware/history/BD7-FINDINGS.md` |
| `docs/firmware/BD7-LOG.md` | `docs/firmware/history/BD7-LOG.md` |
| `docs/firmware/BENCH-DAY-2-READINESS.md` | `docs/firmware/history/BENCH-DAY-2-READINESS.md` |
| `docs/firmware/BENCH-DAY-2-REVIEW-F1.md` | `docs/firmware/history/BENCH-DAY-2-REVIEW-F1.md` |
| `docs/firmware/BENCH-DAY-2.md` | `docs/firmware/history/BENCH-DAY-2.md` |
| `docs/firmware/BENCH-DAY-3.md` | `docs/firmware/history/BENCH-DAY-3.md` |
| `docs/firmware/BENCH-DAY-4.md` | `docs/firmware/history/BENCH-DAY-4.md` |
| `docs/firmware/BENCH-DAY-6.md` | `docs/firmware/history/BENCH-DAY-6.md` |
| `docs/firmware/BENCH-DAY-7.md` | `docs/firmware/history/BENCH-DAY-7.md` |
| `docs/firmware/F2-LOG.md` | `docs/firmware/history/F2-LOG.md` |
| `docs/firmware/F3-LOG.md` | `docs/firmware/history/F3-LOG.md` |
| `docs/firmware/F4-LOG.md` | `docs/firmware/history/F4-LOG.md` |
| `docs/firmware/FABLE-S10.md` | `docs/firmware/history/FABLE-S10.md` |
| `docs/firmware/FABLE-S8.md` | `docs/firmware/history/FABLE-S8.md` |
| `docs/firmware/PLAN-F1.md` | `docs/firmware/history/PLAN-F1.md` |
| `docs/firmware/REVIEW-F1.md` | `docs/firmware/history/REVIEW-F1.md` |
| `docs/firmware/REVIEW-S2.md` | `docs/firmware/history/REVIEW-S2.md` |
| `docs/firmware/REVIEW-S6.md` | `docs/firmware/history/REVIEW-S6.md` |
| `docs/firmware/S11-LOG.md` | `docs/firmware/history/S11-LOG.md` |
| `docs/firmware/S12-LOG.md` | `docs/firmware/history/S12-LOG.md` |
| `docs/firmware/S13-LOG.md` | `docs/firmware/history/S13-LOG.md` |
| `docs/firmware/S17-LOG.md` | `docs/firmware/history/S17-LOG.md` |
| `docs/firmware/S18-LOG.md` | `docs/firmware/history/S18-LOG.md` |
| `docs/firmware/S2-LOG.md` | `docs/firmware/history/S2-LOG.md` |
| `docs/firmware/S21-LOG.md` | `docs/firmware/history/S21-LOG.md` |
| `docs/firmware/S23-LOG.md` | `docs/firmware/history/S23-LOG.md` |
| `docs/firmware/S25-LOG.md` | `docs/firmware/history/S25-LOG.md` |
| `docs/firmware/S3-LOG.md` | `docs/firmware/history/S3-LOG.md` |
| `docs/firmware/S4-LOG.md` | `docs/firmware/history/S4-LOG.md` |
| `docs/firmware/S5-LOG.md` | `docs/firmware/history/S5-LOG.md` |
| `docs/firmware/S7-LOG.md` | `docs/firmware/history/S7-LOG.md` |
| `docs/firmware/S9-LOG.md` | `docs/firmware/history/S9-LOG.md` |
| `docs/firmware/STATUS.md` | `docs/firmware/history/STATUS.md` |
| `docs/firmware/bench-day-2-values.toml` | `docs/firmware/history/bench-day-2-values.toml` |
| `docs/firmware/review-f1/` (the whole folder) | `docs/firmware/history/review-f1/` |
| `push.ps1` | `scripts/push.ps1` |
| the ledger's sections 2 and 4a to 4w | `docs/development/history/LEDGER-2026-12-22.md` |
