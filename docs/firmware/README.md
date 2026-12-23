# Open firmware: the current documents

What the firmware *must* do is the [specification](../firmware-spec/README.md); the code is in [`firmware/`](../../firmware/README.md); which version is on the robot, and which comes next, is in the [ledger](../development/LEDGER.md).

| Read | For |
|---|---|
| **[Bench day 8: log](history/BD8-LOG.md)**, [its plan](BENCH-DAY-8.md), [its approvals](APPROVALS-DAY-8.md) and [what it measures](DATA-DAY.md) | the data day of 2026-12-23: what was made, 2.1.1 real against simulated; the plan run by run; every sentence the owner types; what the model assumes and no recording shows |
| [F5: log](F5-LOG.md) | the review of 2.1.0: a third fault, 2.1.1, what a recording now tells of the control law |
| [S30: findings](S30-FINDINGS.md) and [log](S30-LOG.md) | smooth motion: what 2.1.0 does, what was tried, what is open |
| [Architecture](ARCHITECTURE.md) | folders, modules, the 5 ms tick, the state machine, the bootloader |
| [Control law](CONTROL.md) and [gains](GAINS.md) | how it balances, drives and turns; margins and weaknesses |
| [Time and size](BUDGET.md) | measured on the emulated chip; made by a script |
| [Sines and cosines](TRIG-STUDY.md) | what exact ones would change, and what they cost |
| [What the app needs](APP-CHANGES.md) | the changes in the app for firmware 2.x |
| [Bench guide](BENCH-GUIDE.md) | the bench program that measures the board's values |
| `bench-day-3-values.toml`, `figures/` | the measured values a build is made from; what the firmware's scripts write |
| [Work plan](WORKPLAN.md) | finished; it stays here because a comment in the firmware's core names it |

**[History](history/README.md)**: finished bench days, session logs, reviews and plans, and the table of moved paths.
