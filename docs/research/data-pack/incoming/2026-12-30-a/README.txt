Session 2026-12-30-a of a dual-reaction-wheel-unicycle, 7 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

FLIGHT 10, three long runs in blocks: open firmware 3.5.0, the tension wheel on the drive belt, page 6 told nothing, the gyro's scale told +15 of 4000 to the left
and 0 to the right. 50 readings a second throughout. After a fall a run goes on at its next block, so the three runs are seven files:
  00        run A, at speed, whole: hard stops, turns on the spot, to and fro, the slalom, tight curves, turns on the spot, the eight, circles; all set 5
  01        run B begins: the slalom, set 5; fell in its first lap (lean, reason 1)
  02        run B goes on: tight curves and the eight, set 5; the slalom, set 6, ended by a reaction wheel at 136 (the app's stop at 120, the firmware's own, reason 3)
  03        run B to its end: tight curves and the eight, set 6; the slalom, curves and the eight, set 6; the slalom, curves and the eight, set 5
  04        run C, the free ride (set 5): the first ride fell in its slalom (lean, reason 1)
  05        run C goes on: turns on the spot, the ride (whole), turns on the spot, the ride: ended by a reaction wheel at 133 (reason 3)
  06        run C to its end: turns on the spot only (a block that broke off twice is left out of that run)
The name of each block is in the recording's events ("Said") and in the plan, docs/firmware/FLIGHT-10.md. The score of each run (orders done right of 100) is in the events too.
Pushes of the app's own (command 67 00 02) are note 20. Black boxes: six slots a file, all whole, 24 bytes a tick, 200 a second.
