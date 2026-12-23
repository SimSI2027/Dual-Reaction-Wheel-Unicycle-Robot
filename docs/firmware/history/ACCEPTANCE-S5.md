# Acceptance after S5

Every host (H), replay (R) and model (M) test of [08-acceptance](../../firmware-spec/08-acceptance.md), with its result on
2026-12-15. Nothing here ran on the robot: the bench (B) and upright (U) tests are still to come.

```
python firmware/scripts/host_tests.py          # H, R and M
python firmware/tests/model/acceptance.py      # the model tests alone
python firmware/tests/target/test_target.py    # the linked programs on the emulated chip
```

**Result: everything passes.** Nothing is pending. M9 and M10 pass partly by luck (below). The [report after S4](ACCEPTANCE-S4.md) is kept as it was.

## Host tests

| Test | Result | Where |
|---|---|---|
| H1 safety rules at their thresholds | **Passed** | `test_sf_run`, `test_supervisor` |
| H2 the command path | **Passed** | `test_supervisor`, `test_parser`, `test_tick` |
| H3 late-step rule | **Passed** | `test_sf_run` |
| H4 reset and boot sequence on a simulated register map | **Passed** | `test_hal`: enables off before any clock change, from any state; the watchdog's reset gives reason 9 and flag 8; missing sensor, wrong sensor, 11 crystals. Again on the linked program: `test_target` |
| H5 parser | **Passed** | `test_parser`, under the sanitizers in CI |
| H6 storage records | **Passed** | `test_storage`, `test_drivers` |
| H7 bootloader | **Passed** | `test_boot`, `test_bl_proto` (repeats, gaps, timeouts, wrong slot, address, size, hash, signature, a power cut at every flash operation), `test_verify`, `test_update`; on the linked programs `test_target`: whole updates end to end, and the flash driver refusing every wrong page |
| H8 status line | **Passed** | `test_status`, against the app's pattern |
| H9 USB frames | **Passed** | `test_telemetry`; the data pack's `prep/extract.py` decodes the F1 frames unchanged |

## Replay tests

| Test | Result | Detail |
|---|---|---|
| R1 safety rules over the recorded runs | **Passed** | 30 runs; the five expected stops within ±0.02 s, no other trip |
| R5 balance-point estimate on recorded runs | **Passed** | four runs, at most 0.10° from the mean lean |
| R6 calibration waiting for calm | **Passed** | on recorded runs |
| R7 the data pack's `tables.py` on new recordings | **Passed** | two new (simulated) recordings |

## Model tests

The firmware in closed loop with the data pack's plant. M1 to M6 and M9 to M12 must hold on two drive models, the one with the slack belt and the older one
without. Where two results are given, the belt comes first. [tests/model/](../../../firmware/tests/model/README.md).

| Test | Result | Detail |
|---|---|---|
| M1 stands 30 s, nominal and spread plants, extra delay | **Passed** | also on plants 9 to 14, which are only reported |
| M2 pushes are caught | **Passed** | 1.8° and 1.7° sideways, 3.2° and 4.3° to the front |
| M3 held start | **Passed** | stops after 2.00 s, reason 11 |
| M4 blocked reaction wheel stops within 1 s | **Passed** | reason 3 |
| M5 a push past recovery | **Passed** | reason 1 |
| M6 drive and release | **Passed** | from 3 s after the release the average speed over any 1 s stays within 1.19 and 0.36 (limit 1.5, the owner's decision on [Q22](../../../firmware/QUESTIONS.md)) |
| M7 no frames after the start | **Passed** | motors off 3.00 s after the last frame, reason 7 |
| M8 sensor frozen, missing, jumping | **Passed** | stops after 20, 4 and 1 ticks, reason 8 |
| M9 turns | **Passed** | one burst, 90° and 360°, floor friction 1.0 and 2.0. The 360° turn on the heavy floor ends within 2° in 10 to 12 of 12 noise sequences; the test looks at one ([Q23](../../../firmware/QUESTIONS.md)) |
| M10 calibration `C1` | **Passed** | zero 2.52 and 2.54 for 2.5, 3.69 and 3.69 for 3.6. Within 0.1° in 32 to 37 of 40 noise sequences; the test looks at one (Q23) |
| M11 the estimate finds the balance point | **Passed** | |
| M12 angles while the drive wheel accelerates | **Passed** | 0.19° scripted, 0.20° while driving in the plant (limit 0.3°) |
| M13 drive belt other than the settings say (new) | **Passed** | true slack 0 to 14 counts, slack set to 0 to 20, limit 250 to 1000 |

This project's own besides: PORT (the plant in C equals the data pack's in Python, to 1e-15), SMOKE (nothing moves without a start),
ATT (the attitude filter on 24 recordings: median RMS difference from the recorded angles 0.15° roll and 0.17° pitch). The recordings
hold no accelerometer, so ATT is weaker evidence than it looks; and single peaks differ by up to 1.3° in pitch.

Changed since S4, with the reasons in the [log](S5-LOG.md): M6 measures rest as the owner decided (Q22); ten model tests run on a second drive model; M13 is
new; R6 also prints its result. No limit was loosened.

## What still stands between this and a first standing test

1. An independent review, and the owner's word on Q23.
2. The 14 open values of [09-open-points](../../firmware-spec/09-open-points.md), and the sensor's delay, measured on the bench.
3. Bench tests B1 to B12, one approval at a time.
