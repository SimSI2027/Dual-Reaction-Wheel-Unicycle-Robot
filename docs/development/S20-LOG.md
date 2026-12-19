# S20 log: the app's "bench day" setting

Running log of session S20 (2026-12-19), newest entry last. Clean-room mode. No robot, no flashing, no release; nothing under `firmware/` changes.

## Step 1: the decisions (done)

The owner works alone on bench day 2, so nobody sits at Space. Decided by the Chief of Staff for the owner (CoS decisions, 2026-12-19), each also in the [ledger](LEDGER.md), section 4d:

| # | CoS decision |
|---|---|
| 1 | **The app gets a "bench day" setting** (Settings, Experimental, off by default). While it is on the app stops a run by itself at a wheel above 40 later than 2 s after GO, at any wheel at 60, or at a lean over 5°. **It can only stop sooner, never later.** Space, B and the word "stop" still stop |
| 2 | **The day's limits**: standing only, no driving and no turning; runs of 3 s, then 10 s, then 30 s |
| 3 | **2.0.0 does not stay on the robot.** Firmware 1.0.0 goes back at the end of the day, whatever the runs were like. 2.0.0 may stay only on a later day, after its recordings are reviewed |
| 4 | **The flash approval is the user's own**, typed in the bench session on the day. Nothing written before that day is one, these lines included |

They settle three open lines of the [readiness list](../firmware/BENCH-DAY-2-READINESS.md): the day's limits, whether 2.0.0 may stay, and the empty chair at Space. The fourth, the flash approval, stays open until the day.
