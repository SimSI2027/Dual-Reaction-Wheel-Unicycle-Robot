Session 2026-12-23-a of a dual-reaction-wheel-unicycle, 4 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

Bench day 8, the data day. Open firmware 2.1.1, no USB cable in any run, one hand release each, on its mat on a hard floor (which floor and how far from the PC was asked and not told).
-00  60 s: one turn by 90 deg left asked for by the PC; the keys after 43 s are the owner's own, for fun.
-01  the data day's pattern, the drive motor cold.
-02  the same, two minutes later.
-03  the same, broken off at 78 s in its ninth turn: the PC's frames over Bluetooth were no longer taken (the robot's went on arriving), the app's stop did
     not arrive either, and the firmware stopped by itself 3.0 s after the last frame it got (reason 7, read after the link was made again).
law/ is what the control law told of itself, once in two seconds.
