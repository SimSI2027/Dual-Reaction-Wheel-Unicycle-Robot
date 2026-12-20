The robot lying still, motors off: 200 Hz USB frames, for the sensor-filter check (firmware/scripts/sensor_filter.py). Telemetry (f1) and state (f2) frames only, as the
toolkit's recorder decodes them; the recording's header (start time, program) is left out. t = seconds from the start of the recording.

2026-12-20-open-2.0.0-lying.jsonl.gz   Bench day 4, open firmware 2.0.0 (confirmed), robot on its side. About 0 to 13 s battery off (board fed by USB), then switched on;
                                        on a mat until 77 s, carried to a hard floor 77 to 83 s (it then lies on its other side), untouched there; the check of the day used 99.5 to 125.5 s. sensor_filter.py: NOT CONFIRMED on every stretch
                                        (mat, before switch-on: 0.55 0.60 0.34; mat, after: 0.56 0.44 0.44; floor, last 26 s: 0.44 0.48 0.52; the whole file: 0.48 0.46 0.46; at least 0.55 asked).
2026-12-19-rework-1.0.0-lying.jsonl.gz Bench day 2, firmware 1.0.0, lying, battery off. sensor_filter.py: 0.53 0.46 0.39, NOT CONFIRMED.

The open question (BD4-LOG): is the sensor slower than 2.0.0 sets it, or is its noise at rest not white, which the check assumes? The numbers wander from axis to axis and
from try to try, although the sensor has one low-pass for all three axes; the noise is about one count.
