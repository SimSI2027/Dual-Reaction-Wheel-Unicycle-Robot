# Open firmware 2.x for the reaction-wheel unicycle robot

MIT-licensed firmware and Bluetooth update bootloader, written under clean-room rules from
[`docs/firmware-spec/`](../docs/firmware-spec/README.md) and the [test-data pack](../docs/research/data-pack/README.md) alone.

**State (2026-12-23):** on the robot since 20 December 2026. 2.0.3 is there now; it played a fixed test pattern three times out of three. The sources are **2.1.1**, which has not run on a robot. Which version comes next, with its checksum, is in the
[ledger](../docs/development/LEDGER.md). Writing one to a robot is flashing, which needs the owner's approval each time ([safety rules](../docs/guides/safety.md)).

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
python firmware/scripts/turn_floors.py    # quarter turns on slippery floors, 1400 robots
python firmware/scripts/smoothness.py --real --sim  # how smooth it moves, recorded and simulated
python firmware/scripts/versions.py 2.0.4 # an older version's core, built from its commit in history
python firmware/scripts/figures.py        # the status figures and BUDGET.md
python firmware/scripts/new_recording.py <session folder> # an exported recording: import, plant model fitted again, acceptance tests on it
```
