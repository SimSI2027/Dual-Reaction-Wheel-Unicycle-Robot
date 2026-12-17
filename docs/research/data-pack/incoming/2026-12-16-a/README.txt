Session 2026-12-16-a: three standing runs of firmware 1.0.0, 200 steps a second over USB, sanitised by the app's export.

Not yet in runs/index.csv: the importer that takes it in (prep/import_session.py) is on the open-firmware branch, with the index that has the
columns source and rate_hz. "import_session.py <this folder> --check" finds nothing wrong, also with the raw stream beside it.
The run files were made anew from the raw stream with the importer's own rule: the app's export of 0.6.2 rounds roll, pitch and yaw differently
(0.001 degree) and leaves out the steps that carried a state frame (one a second), which the importer refuses.

00  started by itself at 2.0 degrees sideways (balance point measured that day: 3.0, 3.4, 3.8). Stopped by the app after 0.7 s: reaction wheels 61 and -65, limit 60.
    The robot was probably still held during the first half second; the recording alone does not prove it.
01  count-down start at 3.4 degrees. Stood 30 s, reaction wheels 21 at most. A zero calibration sent at 8 s was refused by the robot.
02  count-down start, then four taps of about 0.4 s: forward, back, spin left, spin right. Stood 30 s, reaction wheels 31 at most.
