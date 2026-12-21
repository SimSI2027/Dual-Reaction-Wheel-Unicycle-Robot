# S24 log: faster CI, the robot as it is, replay, the demo page

Running log of session S24 (2026-12-21), newest entry last. Clean-room mode. No robot, no flashing, no release, nothing under `firmware/` changed.

The order: (1) record two decisions; (2) quick checks on every push in under 10 minutes, the long campaign nightly and on demand; (3) the robot's model like the real robot without shrouds,
rendered on the graphics card, in the app's Robot view; (4) replay of any recording on the Robot view; (5) a public demo page on GitHub Pages (the owner approved publishing it).

**If this session is restarted: go on after the last entry below.**

## Step 1: decisions recorded

- **"Calibrate zero" is accepted at 0.15°** (CoS decision, 2026-12-21). It answers Q57. Entered in [08-acceptance](../firmware-spec/08-acceptance.md) (M10) and [03-control](../firmware-spec/03-control.md) (CT-15).
  The row of Q57 in `firmware/QUESTIONS.md` still says "open": this session may not edit `firmware/`; the next firmware session closes it. No test changes: it was judged at 0.15° already (CD-29).
- **The automatic test pattern is in the rules** of `.claude/CLAUDE.md`: one hand release, the one fixed pattern, and Space, Esc, B and every stop end it at once.

## Step 2: faster CI

- **On every push and pull request** (`ci.yml`): the app's build, tests and coverage; the toolkit on three Pythons; the firmware's unit tests and replay R1 under the sanitizers with gcc and clang;
  bootloader and firmware linked for the chip; the stability margins and the delay budget. **Privacy** (`privacy.yml`) is untouched: every push, every pull request, every branch and tag.
- **Every night at 02:23 UTC and on demand** (`campaign.yml`, `gh workflow run campaign.yml`): everything else that was in `ci.yml`, step for step the same: the model tests M1 to M21, R7 and R8, the simulated robots,
  faults, soak, refit, emulated chip and its campaigns. Nothing was dropped.
- **What this costs**: a push no longer says whether the robot still balances. After a change under `firmware/` and before a release the campaign is run by hand.
- **Before**: 30.4 min for the last green push (`4d3519d`), 20 to 35 min for the ones before it. The longest job was the emulated chip's campaigns, 30.3 min.
