# S7 log: the review's fix list

Running log of session S7 (2026-12-15), newest entry last. Clean-room rules: [CLEANROOM.md](../firmware-spec/CLEANROOM.md).
Branch `cleanroom/fw2-framework`. No robot, no connection, no flashing, no signing key. Work list: [REVIEW-S6](REVIEW-S6.md), section 6, in its order.

(The ledger called this session "S6b"; the hands-on bench session that it called S7 comes after it.)

## Start

- The owner's approvals for this session are recorded in [QUESTIONS.md](../../firmware/QUESTIONS.md) (Q23, Q24) and marked in the specification where they act.
- Baseline before any change, on `e3f0946`: all host tests pass, 18 of 18 model tests, margins check passes, 47 checks on the emulated chip pass.
- Monte Carlo to compare with, robots standing of 1000 (robots 0 to 999 / 1000 to 1999): slack 6 to 14 counts 997 / 994, slack 0 to 6 997 / 994, older drive
  987 / 978. One set was run again today: 994, the same robots.
- The rule for M9, M10 and M11 (Q23) is in 08-acceptance from the first commit of this session on, before anything was run by it.
