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

## Part C, second half: parser and bootloader logic

- `firmware/core/proto_parser.c`: keeps the bytes of the frame it is in and checks them again from the first byte each time one
  arrives; a wrong frame loses its first byte and the rest is read again. Plus a second matcher for the five stop bytes.
- `firmware/boot/`: SHA-256 (from FIPS 180-4), image check, boot-state journal, the decision at a reset, the state changes of
  `begin` and `activate`.
- Host tests: parser 945 980 damaged-frame streams (9 unavoidable collisions, all recovered, every stop stopped), 10^7 random
  bytes; journal under 65 power cuts; every row of the reset decision list.

## Part A: review

- [REVIEW-S2.md](REVIEW-S2.md): 14 findings ranked, the terminology answer, three changes to the specification (PR-16 page-4
  flags, SF-16 against BL-3 and BL-4, the order of start-refusal reasons). 17 questions in `firmware/QUESTIONS.md`.
- The page-4 finding came from reading the app's public decoder, not from the specification: a 1.x app rejects any flag above 16.

## Part B, first half: skeleton

- `firmware/board/board_config.h` (24 open values, a robot build does not compile while one is open), `firmware/hal/hal.h`,
  `firmware/core/fw_tick.c` and `modules.h`, `firmware/app/main.c`, `firmware/boot/boot_main.c`. The skeleton files are compiled
  by the test run, not linked.
- The test run also checks three properties of the source text: SPDX line, no motor path in the bootloader, no flash writing in
  the firmware.
