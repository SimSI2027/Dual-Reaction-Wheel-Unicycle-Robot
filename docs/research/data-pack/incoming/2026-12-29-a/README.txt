Session 2026-12-29-a of a dual-reaction-wheel-unicycle, 8 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

FLIGHT 9, the eight runs of the plan: open firmware 3.3.0, the tension wheel on the drive belt, page 6 told nothing, the gyro's scale told +15 of 4000 to the left
and 0 to the right. Run 1 (file 00) is the lab in pairs: set 1 (the old law) against set 2 (the algorithm of 3.2.0) and set 4 (the one that always answers); notes 26, 27 and 19.
Runs 2 and 3 are the same fourteen orders with set 2 and with set 4. Runs 4 to 8, all set 4: to and fro, hard stops, the slalom, curves, the eight. Run 5 (file 04) was stopped by the
APP at 8.7 deg of lean as the robot braked from 0.5 m/s: not the firmware's fall. Note 25: the old law took the robot back. Pushes of the app's own (command 67 00 02) are note 20.
Black boxes: six slots a run, all whole, 24 bytes a tick (also the gyro's three rates and the accelerations asked of both reaction wheels).
