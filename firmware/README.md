# Open firmware 2.0.0 for the reaction-wheel unicycle robot

MIT-licensed firmware and Bluetooth update bootloader, written under clean-room rules from
[`docs/firmware-spec/`](../docs/firmware-spec/README.md) and the [test-data pack](../docs/research/data-pack/README.md) alone.

**State (S4, 2026-12-15): complete on the PC. In simulation it balances, drives and turns; the linked programs run on an emulated
chip. Nothing here has run on a robot, and a build for one is refused until the last 5 values of its board are measured.** Running it on one is flashing, which needs the owner's approval each time ([safety rules](../docs/guides/safety.md)).
In full: [`docs/firmware/history/STATUS.md`](../docs/firmware/history/STATUS.md).

| Read | For |
|---|---|
| [`docs/firmware/ARCHITECTURE.md`](../docs/firmware/ARCHITECTURE.md) | folders, modules, tick, state machine, bootloader |
| [`docs/firmware/BENCH-GUIDE.md`](../docs/firmware/BENCH-GUIDE.md) | the bench program and the day with it, step by step |
| [`docs/firmware/CONTROL.md`](../docs/firmware/CONTROL.md), [`GAINS.md`](../docs/firmware/GAINS.md) | the control law: design, margins, weaknesses; the 15 gains |
| [`docs/firmware/history/ACCEPTANCE-S5.md`](../docs/firmware/history/ACCEPTANCE-S5.md) | every test of the specification with its result |
| [`docs/firmware/history/REVIEW-S2.md`](../docs/firmware/history/REVIEW-S2.md) | review of the specification, terminology |
| [`docs/firmware/WORKPLAN.md`](../docs/firmware/WORKPLAN.md) | how it was built, task by task |
| [`QUESTIONS.md`](QUESTIONS.md), [`PROVENANCE.md`](PROVENANCE.md), [`THIRD-PARTY.md`](THIRD-PARTY.md) | open questions, what each file was written from, outside code |

```
python firmware/scripts/host_tests.py     # all tests; needs a C compiler (gcc, clang or ziglang) and requirements-test.txt
python firmware/tests/model/acceptance.py # the model tests alone
python firmware/scripts/build_target.py   # bootloader and firmware for the chip, with invented board values (requirements-tools.txt)
python firmware/tests/target/test_target.py # those programs on an emulated chip
python firmware/scripts/monte_carlo.py    # 1000 robots, none like the other
python firmware/scripts/figures.py        # the status figures and BUDGET.md
python firmware/scripts/new_recording.py <session folder> # an exported recording: import, plant model fitted again, acceptance tests on it
```
