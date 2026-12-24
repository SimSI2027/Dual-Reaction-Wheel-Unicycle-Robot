Session 2026-12-24-c of a dual-reaction-wheel-unicycle, 3 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

Flight 1. Open firmware 2.3.0, no USB cable, its long hard floor. The log is docs/firmware/history/FLIGHT-1-LOG.md of the project. Black boxes: the bb lines of recording.jsonl.gz.
-00 start 6, refused (reason 21), black box whole. -01 start 7, stood 24 s, black box whole. -02 turns 1, ended by a stalled link in the third law; no black box.
