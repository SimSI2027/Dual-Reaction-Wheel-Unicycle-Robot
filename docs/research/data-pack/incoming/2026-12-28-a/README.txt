Session 2026-12-28-a of a dual-reaction-wheel-unicycle, 1 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

FLIGHT 7, run 1: open firmware 3.0.0 (first flight), the tension wheel on the drive belt, page 6 told nothing, the gyro told no scale. Ten full turns
to the left, then turns by 5 deg on the owner's arrow keys. From "come home" on (about 167 s) the owner drove by hand: the app took the up arrow for
driving. The run was ended by Space. Its black box is not whole: 3 of 6 slots (the app was closed during the fetch).
