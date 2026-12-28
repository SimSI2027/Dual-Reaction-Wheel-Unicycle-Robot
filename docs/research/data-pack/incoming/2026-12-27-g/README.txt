Session 2026-12-27-g of a dual-reaction-wheel-unicycle, 10 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

TENSION WHEEL: in every run of this session a temporary tension wheel sat on the drive belt (flight 6, the evening of 2026-12-27). The belt
has next to no slack and the drive needs about 1.7 times the command to start (912 to 984 PWM in the middle, 576 without the wheel). Do not mix
these runs with earlier ones in a fit of the belt or of the drive's friction. Part, firmware, belt value told and battery of every run:
2026-12-27-f/tension-wheel.csv. The gyro was told no scale. The black boxes are in recording.jsonl.gz, six slots a run, all whole.
A late status line cut runs 1 and 7 into two files each (00 and 01, 07 and 08); run_line.py joins them. Before run 1 lies the calibration that failed.
