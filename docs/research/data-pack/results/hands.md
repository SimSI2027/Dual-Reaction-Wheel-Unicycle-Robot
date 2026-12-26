# His hands at the start, and a calmer catch

*Session F13 (2026-12-26). Written by hand from `firmware/scripts/restless.py --beginning` (flown and `--sim`) and `firmware/scripts/rule13.py`; the
22 starts of flights 1 to 3 that have fast data, no robot. It continues [starts.md](starts.md) and [restless.md](restless.md).*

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

## The model's hands (`room.raise_up`, `MODEL_HANDS=his`, the default now)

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
