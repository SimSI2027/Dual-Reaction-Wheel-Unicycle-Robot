Session 2026-12-31-a of a dual-reaction-wheel-unicycle, 11 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

FLIGHT 12: open firmware 3.7.0, set 8 for the first time, the tension wheel on the drive belt, page 6 told nothing. 50 readings a second throughout. The robot had been on
and lying for 12 min 54 s before its first start. The drive's PWM: 20 kHz after switch-on, the sound at 20 and at 10 kHz in file 00, hard stops at 20, and 10 kHz from
"the long lean" of file 00 on (told at the beginning of each block). After a stop a run goes on at its next block, so the three runs are eleven files:
  00        run A, the best of set 8: the sound, hard stops, the long lean: the firmware stopped it (reason 6, the drive at its limit)
  01        run A: fell 1.4 s after the motors came on, let go while it was swung upright; nothing flown
  02        run A: tight curves, turns on the spot, circles to the left; the firmware stopped it in a straight drive of 83 cm (reason 6); the run's third break-off, so it was over
  03        run B, the limit run: the hard stop, 12 degrees whole, 14 fell
  04        run B: the hard stop, 16 degrees fell (its last 0.4 s, motors off and lying, left out of the table: 0.7 s of data is missing before it; it is in the recording)
  05        run B: the slow stop, 14 and 17 degrees whole, 20 fell
  06        run B: the slow stop, 23 degrees whole; the long lean, 12 degrees whole, 14 fell (the app said "it hit something": that was the floor, not a wall)
  07        run B: the long lean, 16 degrees fell (again "it hit something": the floor)
  08        run B: the circle at speed, 8, 10 and 11 degrees whole; the tightest circle, 15 and 12 cm whole; the catch, 3, 4 and 5 degrees whole, 6 ended by the app (a wheel above 120)
  09        run B: the catch, 7 degrees, ended by the app (a wheel above 120)
  10        run C, the free ride: off its course it went down a flight of stairs after 3 min 4 s. What follows in the angles is the tumble. The robot then reported a hardware fault
            (flag 256, its angle sensor) and stayed locked until it was switched off
In run B the limit run's stops hold inside the rungs (30 degrees front to back, 25 sideways). The name of each block and rung and the score of each run are in the recording's events ("Said",
"Score"), the yardstick for "forward" in "Forward at this start"; the plan and the predictions written before the flight are docs/firmware/history/FLIGHT-12.md. Black boxes: six slots a file, all whole.
