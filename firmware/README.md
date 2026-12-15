# Open firmware 2.0.0 for the reaction-wheel unicycle robot

MIT-licensed firmware and Bluetooth update bootloader, written under clean-room rules from
[`docs/firmware-spec/`](../docs/firmware-spec/README.md) and the [test-data pack](../docs/research/data-pack/README.md) alone.

**State (S3, 2026-12-14): safety core, commands, telemetry, settings, storage, drivers, update logic and a simulation harness.
It does not balance anything yet (no attitude filter, control law or hardware layer), and nothing here has run on a
robot.** Running it on one is flashing, which needs the owner's approval each time ([safety rules](../docs/guides/safety.md)).
In full: [`docs/firmware/STATUS.md`](../docs/firmware/STATUS.md).

| Read | For |
|---|---|
| [`docs/firmware/ARCHITECTURE.md`](../docs/firmware/ARCHITECTURE.md) | folders, modules, tick, state machine, bootloader |
| [`docs/firmware/REVIEW-S2.md`](../docs/firmware/REVIEW-S2.md) | review of the specification, terminology |
| [`docs/firmware/WORKPLAN.md`](../docs/firmware/WORKPLAN.md) | what is left, task by task |
| [`QUESTIONS.md`](QUESTIONS.md), [`PROVENANCE.md`](PROVENANCE.md), [`THIRD-PARTY.md`](THIRD-PARTY.md) | open questions, what each file was written from, outside code |

```
python firmware/scripts/host_tests.py     # all tests; needs a C compiler (gcc, clang or ziglang) and requirements-test.txt
python firmware/tests/model/acceptance.py # the model tests alone
python firmware/scripts/figures.py        # the status figures and BUDGET.md (requirements-tools.txt)
```
