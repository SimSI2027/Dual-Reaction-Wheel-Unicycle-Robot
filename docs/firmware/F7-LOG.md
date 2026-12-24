# F7: the bold one, 2.3.0: log

2026-12-23, night. Clean-room mode, unattended, no robot, nothing written to a chip. The order: A see everything, B learn from the last flight,
C move like it means it, D one flight with everything in it. Read first: the ledger, [F6-LOG](F6-LOG.md), [BD8-LOG](history/BD8-LOG.md).
The owner's new way of working is in `.claude/CLAUDE.md` ("How we work from now on") and was followed here: no new gate, the sacred five untouched.

## Part A: see everything

| What | Where | State |
|---|---|---|
| **Black box**: 35,200 bytes of RAM that nothing used, a record of 16 bytes for every tick: angles, heading, the three wheels, the three commands, what the law wanted, its phase. Kept: the last 2.5 s before a stop and 0.5 s after, the first 2 s of the run, and four moments of 1.5 s (the catch, a turn's sweep, a drive's beginning, a wall), one of each law while there is room | `core/blackbox.c`, [02-protocol](../firmware-spec/02-protocol.md#the-black-box-bluetooth) PR-22 | host test, 46,302 checks; read back by the data pack's reader |
| **Fetch**: one new read-only command, `62`. The app asks by itself after each run, once the robot lies still; the frames go into the recording (`bb` lines) and through the sanitised export. About a minute for everything; the end of the run comes first, in 13 s. A new start ends a fetch | `SafetyController.Laws.cs`, `fast_frames.py` (`box`) | 17 app tests |
| **Notes**: the law says in one frame what it decided (laws chosen, wall felt, rolled back, heading let go, wheels used up) | PR-23, `fn` lines | tested both sides |
| **Fast data at 50 a second** for flight patterns; the stop still goes first (F6's rule and its test are unchanged). Any other run keeps 25 | `SetPattern` | tested |
| **One command after a flight, one page** | `python firmware/scripts/flight_report.py <recordings folder>` | see part D |
| **The quick suite** | `python firmware/scripts/quick_suite.py` | see "Checks" |

What it costs: the longest control step is 2.13 ms (2.2.0: 1.94). The budget was 2.0 ms and is now 2.5 ms of the 5 (Q73; SF-10 unchanged). The firmware is
62.9 KB of 112 KB; RAM and stack 40.5 KB of 48 KB.

Not done: the app's own simulator still plays 2.1.1 and knows no black box and no laws; the tests use a scripted robot instead.

## Part C: move like it means it

See [CONTROL.md](CONTROL.md) for what is in the firmware, and [FLIGHT-1](FLIGHT-1.md) for the predictions. `python firmware/scripts/motion.py` plays
every law on robots made like the flight's (no cable, the hard smooth floor) and prints the table the predictions come from.

## Checks

Filled in at the end of each part.
