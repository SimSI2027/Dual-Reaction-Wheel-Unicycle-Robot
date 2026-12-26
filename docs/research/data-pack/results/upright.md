# Does the robot know what is upright? The error that goes round

*Session F13 (2026-12-26). Written by hand from `firmware/scripts/upright.py` (its numbers: `docs/firmware/figures/upright-flights-1-3.json` and
`upright-simulated.json`); every run of flights 1 to 3, no robot. It continues [restless.md](restless.md).*

## The idea

The chief of staff's: the accelerometer's zero is off, so its "up" is off by a small fixed angle **e** in the body. In a turn that error goes round
with the body: what is believed changes by (R(turn) − 1) e, not by a share of the turn. At 90° it moves from the pitch into the roll, at 180° it
doubles in its own axis. The same error would move the balance point, and be of another size each day.

## What the data says

**The form holds, and it was already in the filter.** `attitude.c` keeps one vector, "up", turned by the gyro and pulled by the accelerometer. For
such a filter an upright that is off by e and F12's "gyro axes turned against the accelerometer's" are the same thing, and its own equation says
what a turn leaves (x: what is believed beyond what the accelerometer says, w: the turn rate):

    d x_pitch = +w (x_roll + e_roll) − 0.2 x_pitch        d x_roll = −w (x_pitch + e_pitch) − 0.8 x_roll

F12 read the calm half seconds after turns as a share of the angle turned; here they are read by this equation, e fitted to roll and pitch together.

| | read as a share of the turn (F12): roll, pitch | read as an error that goes round: e_pitch, e_roll | unexplained, °: share, round, no reading |
|---|---|---|---|
| flight 1 (2.3.0), 6 runs | +1.88 %, +0.00 % | **−0.74 ± 0.09°**, +0.14 ± 0.07° | 0.147, 0.181, 0.201 |
| flight 2 (2.4.0), 4 runs | +0.29 %, +0.64 % | **−0.62 ± 0.09°**, +0.42 ± 0.07° | 0.320, 0.311, 0.351 |
| flight 3 (2.6.1), 6 runs | +0.68 %, +0.24 % | **−0.78 ± 0.08°**, −0.05 ± 0.06° | 0.269, 0.249, 0.285 |
| simulated, 16 robots whose error is −0.57° and +0.47° in the middle | +0.95 %, +0.51 % | −0.78 ± 0.05°, +0.09 ± 0.04° | 0.371, 0.372, 0.410 |

- **Read as a share, the size was another on each day (six times apart). Read as an error that goes round, it is one error on all three days**:
  0.6 to 0.8° front to back. That is the strongest thing the data says for the idea's form. How well either reading fits a single day does not
  decide (the share is better on flight 1, the round reading on flights 2 and 3): the turns flown were of 15, 45 and 90°, where the two differ
  little. Half and full turns (flight 4's run 4) will tell them apart: the share says twice and four times a quarter turn's roll, the round reading
  says none of it in the roll after a half turn and nothing at all after a full one.
- **The method reads a known error like this**: simulated robots with −0.57° get −0.78° (the control loops colour the calm seconds), and their
  sideways part (+0.47°) is read as +0.09°. So the flown front-to-back part is about −0.6°, and the sideways part is only known to lie between 0 and
  0.5°. `world.FLOWN` (0.69° and 0.40°) stays as F12 fitted it.
- **Quarter turns by their direction** (the believed roll in the half second after the sweep against the second before, flights 1, 2, 3): to the
  left +0.35, +0.28, +0.06°; to the right −0.57, −0.32, −0.39°. The part that changes sign with the direction is the pitch's part gone into the
  roll (0.46, 0.30, 0.23°); the part that does not (−0.11, −0.02, −0.17°) is the roll losing its own. F12 took only the first.

**It does not move from day to day or with the time since power-on.**

- The pitch's part in the 12 runs that tell it to 0.35° or better: −0.75°, scatter from run to run 0.30°. Simulated robots whose error is fixed
  scatter 0.35° through the same method: there is no sign that it moved.
- Against the time since power-on (1 to 47 minutes): +0.001 ± 0.006° a minute. Nothing.
- **The sensor's temperature is not recorded**: the filter reads it (for the heading's bias) but no frame carries it.
- The believed balance point of the seven runs that have steady stands (flights 1 and 2): pitch −0.3 to +0.2°, roll +2.2 to +2.7°. Within half a
  degree; an accelerometer whose zero moved by a degree from day to day would show there.

**The 2.5° of flight 3's "come home" are not this error.** In that run (`2026-12-25-b`, first run) a turn of 75° ended one second before the
order: the equation says the pitch was believed 0.7 to 0.9° wrong when the drive home began, fading over 5 s. That is a third of the 2.5° that F11
read as a balance point that moved, and it pushed the right way to make the wheel run ahead of its plan. In the other run in which the pitch stepped
by 2.5° (`2026-12-25-a`, second run, 10 s after the order) no turn had been made for 8 s, the gyro saw the body go there within half a second, and it
stayed there with the wheel all but still: that is the body leaning on something, not the sensor.

## So

**Right in its form, wrong in its cause's behaviour.** The error goes round with the body, and the filter must learn it as such, both parts; but it
is the same on every day flown and in every minute after power-on, so nothing needs to be tracked through a day and the balance point does not
move with it. What the firmware does with it (2.9.0, spec CT-26): both parts are learnt from the roll after turns, right within two turns either
way, kept from run to run; the gyro is turned to fit, so no angle and no balance point jumps. Acceptance M23: 54 robots at six sizes of the two
parts, two beyond any day flown; after one turn to the left and one to the right a quarter turn leaves 0.03° of roll that is not there
(2.7.0: 0.34°; 2.8.0 after four turns, one part only: 0.05°).

**Not proven**: that a robot's error has no part that moves when it warms over an hour or more in a colder room; that the roll's part is learnt as
well on the robot as in the model (the model has no sideways push that depends on a sweep's speed but the sensor's place).
