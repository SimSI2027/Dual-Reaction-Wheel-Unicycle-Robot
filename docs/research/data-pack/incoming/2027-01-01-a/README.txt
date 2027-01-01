Session 2027-01-01-a of a dual-reaction-wheel-unicycle, 6 run(s).

Made by the Balance Control app's export. The format is protocol/recording-format.md of the project.
It was sanitised: no clock times, no names, no addresses or device ids, no file paths. Times are seconds
since the recording began (recording.jsonl.gz, rec_s) or since the motors came on (t in runs/).
Rows whose source in runs/index.csv is "bluetooth" come about five times a second and lack the columns
Bluetooth does not carry; do not fit a model to them. Rows whose source is "fast" are the open firmware's
fast data over Bluetooth, 50 or 25 a second (rate_hz): no rates of turn, wheel speeds and commands as the
mean since the row before, t counted in the robot's own control steps.

FLIGHT 13, the first part: open firmware 3.8.0, set 9 for the first time, the fence told in every block (315 cm ahead, 45 behind, 60 to either side), the tension wheel
on the drive belt, page 6 told nothing. 50 readings a second throughout; no warming up. The drive's PWM: 20, 10, 10 and 20 kHz in the first four blocks, 10 kHz from
"the lean from standing, 8 degrees" on.
  00   run A, whole: standing and a leg at 20, 10, 10, 20 kHz; ten rungs of the largest lean, none broke
  01   run B, whole: the circles; but the fence ended eight of the eleven blocks on the way to the circle, in a straight drive in the middle of the landing
  02   run C: the catch, 6 degrees whole, 7 broke (a reaction wheel)
  03   run C: the catch, 8 degrees broke (a reaction wheel above 155, the app)
  04   run C: a start that fell after 1.3 s; the firmware gave its angle sensor as the cause (code 8)
  05   run C: spins on the spot under turning laws 2 and 3, to and fro in pairs of dials, the slalom in pairs (the fence ended all eight slaloms at 27 to 30 cm)
Measure it: python docs/research/data-pack/scripts/rungs13.py. The plan and its predictions: docs/firmware/history/FLIGHT-13.md.
