Session 2026-12-19-a: four standing runs of firmware 1.0.0 (bench day 2), 200 steps a second over USB, sanitised by the app's export code.

NOT FOR MODEL FITS, ZEROS OR THE BALANCE POINT. The USB cable hung to one side in all four runs and probably pulled the robot sideways (owner's
note the same evening; no run without the cable was made to prove it). Sideways angle and reaction wheel speeds are those of robot and cable together.
For that reason the session stays here and is not taken into runs/ and states/, where the fits would use it.

The run files were made anew from the raw stream with the importer's own rule (prep/import_session.py), as for 2026-12-16-a: the app's export of
0.6.2 rounds roll, pitch and yaw differently and leaves out the steps that carried a state frame. "import_session.py <this folder> --check" finds
nothing wrong, also with the raw stream beside it. Every start by count-down, hands off at "go"; every run ended by its time limit.

00  3 s, held for about 1.1 s after the start. Reaction wheels 40 at most.
01  3 s. Reaction wheels 37 at most.
02  10 s. Reaction wheels 40 at most, at about 3 s, then slower.
03  30 s. Reaction wheels 40 at most, at about 3 s, 20 and less from 15 s on. A zero calibration sent at 11.6 s was refused by the robot.
