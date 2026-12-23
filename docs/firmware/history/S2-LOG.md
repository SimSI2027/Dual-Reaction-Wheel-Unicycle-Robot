# S2 log: framework for open firmware 2.0.0

Running log of session S2 (2026-12-14), newest entry last. Clean-room rules: [CLEANROOM.md](../../firmware-spec/CLEANROOM.md).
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

## Part B, second half, and Part D

- [ARCHITECTURE.md](../ARCHITECTURE.md): folders, modules, contexts, the tick and its time, the state machine, the structural rules
  and what enforces each, board configuration, backup registers, the bootloader's memory map, reset decision, update, verification
  and rollback with what a power cut does at each step.
- [WORKPLAN.md](../WORKPLAN.md): 18 tasks (9 Opus 5.5 High, 9 Sonnet 5.5 Medium), each with goal, files, tests; seven points for the
  next review.
- Ledger updated (section 4b, the S2b row, a start prompt for one task). Documentation index updated.
- CI: a new job runs the host tests and the replay on Linux with gcc and with clang, under the address and undefined-behaviour
  sanitizers; the workflow also runs on pushes to `cleanroom/**`.

## Results

| Test | What | Result |
|---|---|---|
| source rules | SPDX line; no motor path in the bootloader; no flash writing in the firmware | pass |
| skeleton | `fw_tick.c`, `app/main.c`, `boot/boot_main.c` compile against the fixed interfaces | pass |
| H1, H3 `test_sf_run` | every running rule at its threshold, soft start, held start | 292 checks, pass |
| H1, H2 `test_supervisor` | start checks with every reason and their order, fault hold, stop, dead-man at 2.995 s and 3.000 s, held direction, button, gates, watchdog flow, sensor health, all 511 joystick angles | 1640 checks, pass |
| H5 `test_parser` | every valid frame; 945 980 streams of a damaged frame followed by a good one; time limit; 10^7 random bytes | 21 986 927 checks, pass |
| H5, H6, H7 `test_crc` | three check values, the nine CRC-8 examples of the specification | 12 checks, pass |
| H7 (part) `test_boot` | SHA-256 and CRC-32 values, image check with 16 kinds of damage, journal under 65 power cuts, every row of the reset decision, a whole update cycle with and without confirmation | 13 973 checks, pass |
| **R1** replay | all 30 runs of the data pack through the running rules | **30 of 30 as expected**: 5 trips at the specified times (largest difference 0.005 s), no trip in the other 25 |

Data-pack tests that do not apply yet: R5, R6 (balance-point estimate, calibration: control law), R7 (needs new recordings), all
M tests (need attitude and control). H4, H6, H8, H9 and the protocol and signature parts of H7 belong to tasks T3, T7, T8, T9, T10.

Sanitizers: not available with the compiler on this PC; they run in CI.
