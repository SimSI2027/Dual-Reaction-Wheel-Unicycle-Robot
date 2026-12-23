# Acceptance after S3

Every host (H), replay (R) and model (M) test of [08-acceptance](../../firmware-spec/08-acceptance.md), with its result on
2026-12-14. Nothing here ran on the robot: the bench (B) and upright (U) tests are S4 and later.

```
python firmware/scripts/host_tests.py          # everything below
python firmware/tests/model/acceptance.py      # the model tests alone
```

**Passed**: the test ran and every criterion held. **Partly**: what exists passed, the rest has no code yet.
**Pending**: the test is written and runs, but needs a part that is not written, so it can neither pass nor fail.

## Host tests

| Test | Result | Where, and what is missing |
|---|---|---|
| H1 safety rules at their thresholds | **Passed** | `test_sf_run`, `test_supervisor` |
| H2 the command path | **Passed** | `test_supervisor`, `test_parser`, `test_tick` (stop in the first tick after the frame) |
| H3 late-step rule | **Passed** | `test_sf_run` |
| H4 reset and boot sequence on a simulated register map | **Partly** | The watchdog lockout and the hardware-fault paths pass (`test_supervisor`, `test_update`). "Enables off before any clock change" needs the hardware layer (T10) and its register map |
| H5 parser | **Passed** | `test_parser`, under the sanitizers in CI |
| H6 storage records | **Passed** | `test_storage`, `test_drivers` (through the EEPROM driver and the bus) |
| H7 bootloader | **Partly** | Decision list, journal under power cuts, image check, SHA-256, CRC-32, Ed25519 vectors, packed images, the confirm and roll-back cycle: `test_boot`, `test_verify`, `test_update`. The update protocol (repeats, gaps, timeouts, wrong slot) is not written (T8) |
| H8 status line | **Passed** | `test_status`, checked against the app's pattern; page 5 in `test_commands` |
| H9 USB frames | **Passed** | `test_telemetry`; the data pack's `prep/extract.py` decodes the F1 frames unchanged |

## Replay tests

| Test | Result | Detail |
|---|---|---|
| R1 safety rules over the recorded runs | **Passed** | 30 runs; the five expected stops within ±0.02 s, no other trip |
| R5 balance-point estimate on recorded runs | **Pending** (control law) | Feeds recorded angles and wheel speeds to the control law's interface; the stand-in keeps 3.00 |
| R6 calibration waiting for calm | **Pending** (control law) | As R5; the stand-in takes no calibration |
| R7 the data pack's `tables.py` on new recordings | **Passed** for the format | `tests/replay/r7.py`: standing, limits and starts tables come out for two new recordings. They are of a held robot in simulation, so their figures say nothing about standing |

## Model tests

The firmware in closed loop with the data pack's plant, [tests/model/](../../../firmware/tests/model/README.md). The control law
and the attitude filter are stand-ins.

| Test | Result | With the stand-ins |
|---|---|---|
| M1 stands 30 s, nominal and spread plants, extra delay | **Pending** (control law) | falls; stopped by the tilt rule after 1 s |
| M2 pushes are caught | **Pending** (control law) | no run to push |
| M3 held start | **Pending** (control law) | falls when let go |
| M4 blocked reaction wheel stops within 1 s | **Pending** (control law) | falls before the block |
| M5 a push past recovery | **Passed** | stopped with reason 1. An ideal plant (no disturbances) stands until pushed |
| M6 drive and release | **Pending** (control law) | falls |
| M7 no frames after the start | **Passed** | motors off 3.00 s after the last frame, reason 7 |
| M8 sensor frozen, missing, jumping | **Passed** | stops after 20, 4 and 1 ticks, reason 8 |
| M9 turns | **Pending** (control law) | falls |
| M10 calibration `C1` | **Pending** (control law) | zero stays 3.00 |
| M11 the estimate finds the balance point | **Pending** (control law) | falls |
| M12 angles while the drive wheel accelerates | **Pending** (attitude filter) | stand-in: 0.01° at rest, 2.2° while the wheel changes speed (limit 0.3°) |

One more check of this project's own, not in 08: nothing moves without a start, and every scenario file plays with every
kind of action (**passed**).

## What still stands between this and S4

1. The attitude filter (T5) and the control law (T6); then M1 to M4, M6, M9 to M12, R5 and R6 must pass.
2. The hardware layer (T10), the bootloader's hardware and main (T12) and the update protocol (T8); then H4 and H7 in full.
3. The open points of [09-open-points](../../firmware-spec/09-open-points.md), measured on the bench (S4). A build for the robot does
   not compile while a board value is open.
