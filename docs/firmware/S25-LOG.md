# S25 log: the model after bench day 6, firmware 2.0.3, bench day 7 ready

Running log of session S25 (2026-12-21), newest entry last. Clean-room mode. No robot, no flashing, no release. The order: close Q57 and bring the project's
rules up to date; fit the model again from the 200 Hz runs of bench day 6 until it shows what the robot did; retune on it and build 2.0.3; write BENCH-DAY-7.
Decisions numbered CD-30 on (CD-29 was S23's last).

## Step 1: housekeeping

- Q57 closed in `firmware/QUESTIONS.md`: calibration within 0.15° is accepted (CoS decision, S24).
- `.claude/CLAUDE.md`, on the owner's order: 2.0.2 is on the robot and stays; its link-loss stop was seen on 21 December (3.0 s); the wheels lean like a roof, A in front, B behind.
