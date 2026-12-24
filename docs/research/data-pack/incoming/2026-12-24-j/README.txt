Session 2026-12-24-j of a dual-reaction-wheel-unicycle, 3 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

Flight 2. Open firmware 2.4.0, no USB cable, a hard floor of about 3 m with walls and a carpet beside it. The log is docs/firmware/history/FLIGHT-2-LOG.md of the project. Black boxes: the bb lines of recording.jsonl.gz.
-00 run 2, long drives: 255 s, step 41 of 59, black box whole. Ended because the owner touched it: it was heading for a wall.
-01 run 3, curves: 18 s, step 6 of 27, black box whole. Crashed into a wall.
-02 run 4, the wall (legs of 8 s): 37 s, black box whole. Crashed into the wall behind its start.
