Session 2026-12-24-h of a dual-reaction-wheel-unicycle, 1 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

Flight 2. Open firmware 2.4.0, no USB cable, a hard floor of about 3 m with walls and a carpet beside it. The log is docs/firmware/history/FLIGHT-2-LOG.md of the project. Black boxes: the bb lines of recording.jsonl.gz.
-00 run 1, turns and drives, first try: 94 s, step 36 of 55, black box whole. The owner touched it near the end: it was going sideways.
