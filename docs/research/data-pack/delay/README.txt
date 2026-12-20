Sensor delay, bench day 1 (2026-12-16): the two sets of eight pushes, as the bench program (firmware/bench, build "push") sent them over USB.

The robot lay on its side, on a support that was too stiff; the bench program says so itself at the end of each set ("fit 2 %", "fit 0 %").
Evaluated with    python firmware/scripts/sensor_delay.py docs/research/data-pack/delay/2026-12-16-1.txt docs/research/data-pack/delay/2026-12-16-2.txt
both give NO RESULT: with wheel A the body hardly moved, with wheel B too little of the movement is explained. They say nothing about the sensor's delay. They are here
as the example of a set that does not count, and for the directions: both wheels count up at direction pin 1 and down at 0.

2026-12-16-1.txt   first set, battery 24.8 V     reaction wheels, power 300 for 400 ms, each push announced by a READY line
2026-12-16-2.txt   second set, battery 24.7 V    the same, about three minutes later

Bench day 3 (2026-12-20), the same bench program, pushes sent by firmware/scripts/push_runner.py. All five say NO RESULT:
2026-12-20-1.txt   on its back, on cushions                      0 of 4 count: the body hardly moved
2026-12-20-2.txt   on its side, on the same cushions             0 of 4: hardly moved, springs back at about 12 Hz or more
2026-12-20-3.txt   on its back, on pillows                       0 of 4: more movement, too little explained
2026-12-20-4.txt   on its back, on pillows (side was intended)   0 of 4
2026-12-20-5.txt   on its side, on pillows                       2 of 8, both wheel B, at -0.5 ms with 96 and 97 % explained: under 2 ms, so a wrong measurement
Open: why a soft support reads about 3 ms or more too early. The fabric may rub, which the fit does not know.

T lines: tick (5 ms, 0 = motor on), gyro x y z in counts (16.4 per deg/s, axes as the sensor has them), encoder counts of reaction wheels A and B and of the drive in that tick.
A lines, five a second: the same at rest, with acceleration (mg), the sensor's temperature and the battery.

Complete from "The delay is measured anew" to the board values at the end; line ends changed, empty lines left out, nothing else. No address, port, name, path or clock time is in them. The files of 2026-12-20 are complete, with line ends changed and empty lines left out.
