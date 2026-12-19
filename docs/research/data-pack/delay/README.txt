Sensor delay, bench day 1 (2026-12-16): the two sets of eight pushes, as the bench program (firmware/bench, build "push") sent them over USB.

The robot lay on its side, on a support that was too stiff; the bench program says so itself at the end of each set ("fit 2 %", "fit 0 %").
Evaluated with    python firmware/scripts/sensor_delay.py docs/research/data-pack/delay/2026-12-16-1.txt docs/research/data-pack/delay/2026-12-16-2.txt
both give NO RESULT: with wheel A the body hardly moved, with wheel B too little of the movement is explained. They say nothing about the sensor's delay. They are here
as the example of a set that does not count, and for the directions: both wheels count up at direction pin 1 and down at 0.

2026-12-16-1.txt   first set, battery 24.8 V     reaction wheels, power 300 for 400 ms, each push announced by a READY line
2026-12-16-2.txt   second set, battery 24.7 V    the same, about three minutes later

T lines: tick (5 ms, 0 = motor on), gyro x y z in counts (16.4 per deg/s, axes as the sensor has them), encoder counts of reaction wheels A and B and of the drive in that tick.
A lines, five a second: the same at rest, with acceleration (mg), the sensor's temperature and the battery.

Complete from "The delay is measured anew" to the board values at the end; line ends changed, empty lines left out, nothing else. No address, port, name, path or clock time is in them.
