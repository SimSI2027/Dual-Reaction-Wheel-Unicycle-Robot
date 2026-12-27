# His hands at the start, and a calmer catch

*Session F13 (2026-12-26). Written by hand from `firmware/scripts/restless.py --beginning` (flown and `--sim`) and `firmware/scripts/rule13.py`; the
22 starts of flights 1 to 3 that have fast data, no robot; the last section, of session F15, adds flight 4's six. It continues [starts.md](starts.md) and [restless.md](restless.md).*

## The question

The owner's: the model's hands are four times too good. Let them let go 2 to 3° off, as his do, then make the catch calm: less wheel, less rolling,
standing quietly within 3 s.

## What his hands do

From the fast data of every flown start (the angles count from where the robot stands 4 to 6 s later, its own upright):

- The robot lies on its back, 20° from upright. He tips it up at **25 °/s** in the middle (55 in one start of ten).
- Since 2.4.0 the firmware takes the start by itself while the body still comes up: the motors come on **1.1° before upright, still rising**.
- Sideways the hands hold it **2.0° off** (middle; 1.0° scatter), and on the same side in 18 starts of 22. It is at 1.1° after 0.6 s and at 0.5°
  after 1.0 s: a body that is free from the moment a wheel turns ("let go" is said then).
- The catch costs each reaction wheel about 45 of its 100, and the drive wheel rolls 7 cm to and fro.

| the first 3 s, middle (9 in 10) | flight 3, flown (2.6.1) | model until F13 | model with his hands (2.6.1) |
|---|---|---|---|
| pitch at the start, ° | 1.9 (3.7) | 0.2 | 2.5 (4.1) |
| roll at the start, ° | 2.8 (3.8) | 0.2 | 2.0 (3.3) |
| furthest pitch, roll, ° | 3.3, 3.2 | - | 3.7, 2.7 |
| reaction wheels' fastest, A and B | 46 and 42 (69, 62) | 11 | 36 and 37 (61, 53) |
| A − B, fastest | 88 (128) | 16 | 75 (111) |
| drive wheel to and fro, counts | 1032 (2989) | 149 | 993 (1919) |
| starts that hold | 15 of 15 (2.4.0 and later) | all | 119 of 120 |

## The model's hands of F13 (`room.raise_up`, `MODEL_HANDS=his`; fitted again in F15, below)

The robot lies 20° back. Hands (a spring of 2.5 to 5 Hz, the wheel rolling under them) tip it up at 25 °/s (12 to 70) towards a place 0.3° beyond
upright front to back (scatter 1.2) and 2.3° to one side (scatter 1.0). The app asks for the start 0.08 to 0.2 s after the body is within 6.5°; the
firmware takes its moment; the hands let go 0 to 0.15 s after the motors came on, and never before they brought it up.

Three kinds of hands were tried that stayed on longer (firm for 0.4 to 1.0 s, soft, only damping). With each of them the model's roll law wound the
reaction wheels to their stop against the hands, and one start in three to six failed. Flown, none of 15 did. **What his hands do in the first
second cannot be told apart from an angle and three wheel speeds**; hands that are gone once a wheel turns are the simplest that give the flown
numbers. One fault of the model's own was found on the way: the push that carries the hands' place acted one tick longer than the hands (a kick of
60 to 100 °/s); `scenario.py` now ends it with them (`ends_pushes`), and an action can be timed from the tick the motors come on (`after_start`).

## The calmer catch (2.9.0, CT-28)

The pitch trim began at the angle the body had when the motors came on, up to 1°. Held still, that is where the hands feel the balance. Taken in
passing at 25 °/s it is a wrong balance point, and the wheel went looking for it. Now the trim takes that angle only from a body that is held still (in full up to
5 °/s, none of it from 15 °/s on).

| 24 model robots, 5 runs each, his hands | 2.6.1 | 2.8.0 | 2.9.0 |
|---|---|---|---|
| starts that hold | 119 of 120 | 119 | 118 |
| a reaction wheel's fastest (9 in 10) | 51 (75) | 51 (76) | 49 (74) |
| the drive wheel rolls, cm | 7.5 | 7.6 | **2.4** |
| quiet after, s (pitch within 0.7°, roll within 0.5°, wheel below 4) | 4.7 | 5.1 | **2.9** |
| quiet within 3 s, of starts | 15 % | 15 % | **51 %** |

What does not get better is the wheel: 2° sideways cost what they cost (a body 2° off falls, and only the wheels' momentum brings it back). Tried
without a gain: a faster or slower first learning of the trim, the place held from where he let go, a firm law that a shake does not keep on. After
the first second what is left is the standing's own rocking (pitch 0.2 to 0.3°, in one robot of ten 0.7°), not the catch.

**Not proven:** the model's hands are fitted to 22 starts of one person. And the cheapest help is not in the firmware: he holds it 2° to the same side
18 times of 22, so a word from the app at the start ("a little to the left") would halve the wheels' part.

## Fitted again to flight 4 (F15), and the catch beside the flown 8 cm

*2026-12-26. The first 3 s of flight 2's 7 starts, flight 3's 8 and flight 4's 6 against the model with the firmware each of them flew (2.4.0, 2.6.1,
2.9.0): the angle front to back when the motors come on and 0.1 to 0.8 s later, its rate, the wheel's way. 48 sets of hands with 40 robots each chose;
the table is from 60 robots (from 9000 on) that chose nothing. The firmware is unchanged.*

Flown, the body **goes through its upright**: 0.2 to 0.5 s after the motors come on it is 0.4 to 1.1° beyond it, and the wheel rolls forward to catch it. With
F13's hands the model's was still 0.4 to 1.9° behind. So his hands now end **2.2° beyond upright** (was 0.3; scatter 1.2 as before) and the start is
asked **0.3 to 0.5 s** after the body came within 6.5° (was 0.08 to 0.2). The tipping up (25 °/s) and the letting go (0 to 0.15 s) stay.

| middle of the starts | flight 2, flown | F13's | F15's | flight 3, flown | F13's | F15's | flight 4, flown | F13's | F15's |
|---|---|---|---|---|---|---|---|---|---|
| pitch as the motors come on, ° | 1.4 | −5.1 | 0.4 | −0.2 | −5.1 | 0.6 | −0.8 | −4.6 | 0.8 |
| its rate, °/s | 16 | 24 | 18 | 16 | 24 | 18 | 17 | 24 | 18 |
| pitch 0.3 s later, ° | 1.1 | −1.9 | −0.4 | 0.4 | −1.8 | −0.1 | 1.0 | −0.6 | 0.0 |
| the wheel to and fro, cm | 6.7 | 7.6 | 3.9 | 6.7 | 7.6 | 3.6 | **8.0** | 2.8 | **2.5** |
| where it is after 3 s, cm forward | 5.4 | −6.0 | 0.6 | 0.8 | −1.4 | 0.5 | 7.4 | −1.0 | 0.7 |
| a reaction wheel's fastest | 47 | 51 | 51 | 49 | 51 | 52 | 38 | 51 | 53 |
| misfit (0 = the flown spread) | | 2.12 | 0.85 | | 1.51 | 0.65 | | 1.42 | 0.81 |

**What the new hands do not explain is the way the wheel rolls.** Flown, 2.9.0's catch cost 8 cm and 2.6.1's 7; simulated it is 2.5 and 3.6 cm with the new
hands. The model's 7.6 cm for 2.6.1 with F13's hands was right for the wrong reason: it rolled back, from a body that was behind, where the flown one rolled
forward. So "2.9.0 rolls a third as far", which F13 found on the model, was **not** seen in flight 4 and is not a promise for 2.9.1 either: its simulated
catch is the same (2.6 cm). What is missing is not in the angles: a push of the hands as they let go, or an upright front to back that lies 0.5 to 1° from the one
the firmware holds. Flight 5's four starts say more; until then a flown catch is to be expected at 7 to 8 cm.

The campaigns of F13 and F14 were made with F13's hands. They compare versions with each other on the same hands, and nothing in the firmware was chosen
from the first second alone but CT-28's trim, which flight 4 flew without a lost start (6 of 6).
