# Open firmware: the current documents

What the firmware *must* do is the [specification](../firmware-spec/README.md); the code is in [`firmware/`](../../firmware/README.md); which version is on the robot, and which comes next, is in the [ledger](../development/LEDGER.md).

| Read | For |
|---|---|
| **[Flight 5: log](history/FLIGHT-5-LOG.md)** | 2.9.2 on the robot, 2026-12-27: five whole runs of five, four lost links stood through, half turns cured, flown against foretold; the wait before a drive, the wound-up wheels and the catch that are left |
| **[Flight 5: plan](FLIGHT-5.md)** and **[F16: log](F16-LOG.md)** | **2.9.2, on the robot since flight 5**: what the motors still do between 80 and 130 (too little is recorded to know); the reaction wheels' stops 20 higher and a law that uses the room; a half turn that goes round whichever way its wheels can pay for; the catch taken apart (after a raise the robot balances behind for some seconds) and its mend; how full the wheels may be when a drive sets out, against falls; 2,640 virtual flights of each version in eleven classes, two of them with weaker motors; the owner's rule and the decision; the table "flown, 2.9.1, new, target"; the same four runs for flight 5 |
| [F14: log](F14-LOG.md) | **2.9.1, never flown by itself; 2.9.2 contains it**: the one list of what is not silk on flights 1 to 4, by the seconds it spoils; the shake shown in the model (a relay through the crossing of the belt's slack) and mended; a lost link that no longer drops the robot; why half turns cannot be done in 3 s with these wheels; what the model cannot show (flight 4's catch, a way sideways); 4,320 virtual flights in nine classes; the table "flown, 2.9.0, new, target"; four runs for flight 5 |
| **[Flight 4: log](history/FLIGHT-4-LOG.md)** | 2.9.0 on the robot, 2026-12-26: six whole runs of six, each lap against its forecast, the turns, the shake at 11 to 16 Hz, why half turns to the right wait, what the next firmware should do |
| **[Flight 4: plan](FLIGHT-4.md)** and **[F13: log](F13-LOG.md)** | **2.9.0, flown on flight 4**: the upright's error that goes round with the body, learnt in both parts; a sweep planned at what it cost on flight 3; the jolt by frequency (motion, no vibration); the model's hands like the owner's and a catch that rolls a third as far; the wall approach by approach; what more room in the wheels would give; the owner's rule for F13 and its tables; flight 4 foretold lap by lap |
| [F12: log](F12-LOG.md) | **Why the robot is restless**: after every turn it believes a roll that is not there (the sensor's misfit, from flights 1 to 3); the model with it; what limits clean turns; a search on all cores; the candidate 2.8.0, built and not chosen; flight 4 foretold again, harder on 2.7.0 |
| [F11: log](F11-LOG.md) | **2.7.0, built for flight 4 and replaced by 2.9.0 before it flew**: the model against flight 3; the wheels' room before a brisk turn; a drive by distance that steers back onto its line; home that stops at home; the owner's rule for F11 and its table; five runs that each test one thing many times, foretold lap by lap |
| **[Flight 3: plan](FLIGHT-3.md)** and [F10: log](F10-LOG.md) | **2.6.1, flown on flight 3**: the model's tyre fitted to flights 1 and 2 with a run held out; a turn that begins at once and lets its wheels down after the sweep; fewer dashes that end early; the owner's rule for which version flies, and its table; the same four runs, predicted on the fitted model |
| [F9: log](F9-LOG.md) | 2.5.0, built and not flown, the second choice for flight 3: a course the turns come back to, home and "come home", smooth as silk as a number, a wall that is not the end; the owner's room rebuilt; what is predicted for flight 3 and what only a strip of tape can prove |
| **[Flight 3: log](history/FLIGHT-3-LOG.md)** | 2.6.1 on the robot, 2026-12-25: every start, each line of the plan against what was flown, what makes a turn clean, why the sway read higher, what "come home" did wrong |
| **[Flight 2: log](history/FLIGHT-2-LOG.md)**, [its plan](FLIGHT-2.md) and [F8: log](F8-LOG.md) | 2.4.0 on the robot, 2026-12-24: every start, each law against its prediction, why it met walls and what stopped it. What 2.4.0 is, made from flight 1: the start that waits and catches with full strength, the kept turn as the standard, drives of 12 s, a flight that runs itself; a prediction for each law |
| **[Flight 1: log](history/FLIGHT-1-LOG.md)** and [its plan](FLIGHT-1.md) | 2.3.0 on the robot, 2026-12-24: every start, turns and drives against the predictions, the link |
| **[F6: log](F6-LOG.md)**, [bench day 9's plan](BENCH-DAY-9.md) and [its approvals](APPROVALS-DAY-9.md) | 2.2.0: the stop that always arrives (link-loss stop after 1 s, the app's write timeout), the easy start (started in the hands, caught when let go), what the bench must show in 30 minutes |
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
