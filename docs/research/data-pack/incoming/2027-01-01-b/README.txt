Session 2027-01-01-b of a dual-reaction-wheel-unicycle, 13 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

FLIGHT 13, the second part, the same robot, firmware and battery after the app was started again: run B's blocks once more, one to a start (the fence's doubt of the
heading begins at 4 degrees with every start and had grown to near 20 in the long run), then the free ride. 10 kHz throughout. A run that the export split has two files.
  00        the circle to the left, 12 degrees
  01, 02    the circle to the right, 12 degrees
  03        circles on end: one round (341 degrees), then the fence, 194 cm ahead; the turn after it was made on the spot
  04        a start that fell after 1.8 s (the lean stop)
  05 to 08  circles: left 14, right 10, left 10, right 14 degrees
  09, 10    two circles as one, to the left and to the right: the fence ended both after 190 to 200 degrees
  11        the circle to the right, 8 degrees
  12        the free ride, whole (272 s); then the battery no longer armed (23.0 V at rest)
