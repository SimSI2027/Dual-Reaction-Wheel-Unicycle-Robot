Session 2026-12-30-b of a dual-reaction-wheel-unicycle, 7 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

FLIGHT 11, three long runs in blocks and two more rounds of the third: open firmware 3.6.0, the tension wheel on the drive belt, page 6 told nothing. 50 readings a
second throughout. Set 7 but where a block says set 5. The robot had been on and lying for 4 min 14 s before its first start (the plan said ten). After a stop a run
goes on at its next block, so the five runs are seven files:
  00        run A, arcs and room, whole: turns on the spot, the slalom, tight curves, to and fro, hard stops, the eight, circles
  01        run B begins: the slalom, set 7, then set 5 twice; the app ended the second of these as the robot said "a wall" (note 2)
  02        run B to its end: the slalom, set 7; turns on the spot; tight curves
  03        run C, the free ride, whole
  04        run C, second round: the app ended its ride as the robot said "a wall" (note 2)
  05        run C, second round to its end, from "turns on the spot"
  06        run C, third round, whole; the battery then no longer armed
The robot never fell. The name of each block and the score of each run are in the recording's events ("Said", "Score"), the yardstick for "forward" in "Forward at this start"; the plan and
the predictions written before the flight are docs/firmware/FLIGHT-11.md. Pushes of the app's own (command 67 00 02) are note 20. Black boxes: six slots a file, all whole.
