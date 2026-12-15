# S2 log: framework for open firmware 2.0.0

Running log of session S2 (2026-12-14), newest entry last. Clean-room rules: [CLEANROOM.md](../firmware-spec/CLEANROOM.md).
Branch `cleanroom/fw2-framework`. No robot, no connection, no flashing.

## Start

- Fresh clone, nothing ignored or untracked, no `.local/`. Read only: `docs/firmware-spec/`, `docs/research/data-pack/`, the public
  unicycle notes, the app's public unicycle code (what a 1.x app sends and accepts) and `protocol/devices/unicycle.yaml`.
- No C compiler on this PC. Host tests are built with `zig cc` from the Python package `ziglang`, installed outside the clone; CI
  uses gcc and clang with sanitizers.
- Scope set by the owner: the review, the architecture, the safety-critical core with host tests, and a work plan for cheaper
  models. Control law, attitude filter, drivers and the update protocol are not written in this session.

## Part C, first half: running rules and supervisor

- `firmware/core/sf_run.c`: SF-1 to SF-5, SF-8, SF-9, SF-14 and the soft-start phase, integers only.
- `firmware/core/supervisor.c`: modes, start checks in a fixed order, fault hold, dead-man, held direction, button, write and
  update gates, output gate, watchdog flow check, sensor health with the motors off.
- **R1 passes on all 30 runs at the first attempt**: tilt in u9b-00 at 0.345 s, flywheel speed in u10-4-00 at 14.595 s, held start
  in s4-00 at 0.210 s, s4-01 at 0.480 s, s4-07 at 0.200 s; no trip in the other 25.
- A test found a real weakness in my first version: the fault-hold refusal returned the stored reason, so a stored reason of 0
  would have let a start through. The refusal no longer depends on it.
