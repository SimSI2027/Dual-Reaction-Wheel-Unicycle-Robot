# F4 log: cable-free runs, the loosened tests, the twist fitted again

Running log of session F4 (2026-12-21 and 22), newest entry last. Clean-room mode. No robot, no flashing, no release. The order, in short: (1) housekeeping:
the project's rules, the CoS decisions into `firmware/QUESTIONS.md`, Q59's rule built; (2) the tests that S25 loosened, each restored where the firmware can meet it;
(3) cable-free data: heading and a compact frame over Bluetooth, the app shows and records it and keeps the balance point; (4) the twist fitted again with cable and
robot apart, Q58, and 2.0.4 if it is a real gain; (5) BENCH-DAY-8. Decisions numbered CD-35 on (CD-34 was S25's last), questions from Q61.

Rule of the session (owner): minimal testing, proven with data and simulation. Runs are made without the USB cable from now on; the balance point is fixed.

## Step 1: housekeeping

- `.claude/CLAUDE.md`, on the owner's order: 2.0.3 is on the robot and stays (bench day 7); runs are made without the USB cable (USB only to write firmware, the plug changed only
  with the switch off); the balance point is a fixed property of the robot.
- `firmware/QUESTIONS.md`: the CoS decisions of bench day 7 are in. **Q56** answered (mostly the cable; the owner's decision to run without it). **Q58** decided for now (1 s drives
  until fixed; step 4 below). **Q59** decided (below). **Q60** decided: a known gap, the rule stays, turns are steps of 90°. **Q61**, new: the balance point is a fixed property of the robot.
- **Q59's rule built** (`docs/research/data-pack/scripts/refit.py`): one combined score = the geometric mean of the five errors after the fit, each as a
  share of what it was before, over **all held-out runs of the sessions in use taken together**. Below 1 − band "better", above 1 + band "worse",
  in between "the same". The votes run by run and the 3 % for each error by itself are gone. `refit.md` and `refit.json` carry the score.
- **The band is 7 %, measured.** The made-up robot of `test_refit.py` was recorded again and fitted again six times with other noise, with the
  wandering twist and without it (twelve fits, each from the model that the first fit left):

  | Same robot, six seeds | combined score | the old rule said |
  |---|---|---|
  | without the wander | 1.025, 0.960, 0.999, 1.009, 0.954, 0.961 | worse, better, same, same, worse, better |
  | with the wander | 0.963, 0.993, 0.980, 0.990, 0.980, 1.004 | same, worse, same, worse, same, worse |
  | another robot (the test's first fit) | 0.461 without, 0.520 with | better, better |

  Mean 0.985, standard deviation 0.022: 0.93 is 2.5 standard deviations below the mean, 1.07 nearly 4 above (a fit to a session describes that session's
  held-out runs a little better, so the mean is below 1). A real change of the robot is far outside. What the rule cannot see: a gain in one
  measure alone below about 30 % (the fifth root of it must pass 0.93). That is what the CoS decided, and step 4 reports the single measures beside the score.
- **`test_refit.py`**: the made-up robot has its wandering twist back (S25 had taken it out because the old verdict tripped on it; one of the loosened
  tests of step 2), and the second session must now come out as "the same", not merely "not better". Run: pass, 4 min 30 s. First fit "better", score 0.520;
  second fit "the same", score 0.963; every number found within its tolerance as before (roll balance 3.71 for 3.40, within 0.4).
- Checks run for this step: `firmware/scripts/test_refit.py` (pass). Nothing else in this step touches code that runs.
