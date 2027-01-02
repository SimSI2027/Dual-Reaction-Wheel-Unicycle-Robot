# Eyes: two small distance sensors that look sideways (a study on the PC, F32)

The owner's order (F32, part 6): "EYES, a study on the PC: two small distance sensors looking sideways (VL53L5CX or TF-Luna) on an ESP32 that talks to the
PC. Simulate them on the leaning robot on my landing: centimetres and degrees, while it drives. Ideas only from GPL code. If it is good: an exact shopping
list, weight, where it goes, how it is powered."

**Everything here is SIMULATED or read from the makers' pages. Nothing was bought, built or measured**, and no code of anyone's was read for it: the
method is the textbook's (localisation in a known map with an extended Kalman filter: Thrun, Burgard, Fox, *Probabilistic Robotics*, chapters 3 and 7).
The study is one file, [`algorithm/eyes/eyes.py`](../../algorithm/eyes/eyes.py); `LIVE_BATTERY=1 python algorithm/eyes/eyes.py 8` makes the table again.

## The answer

**Buy two VL53L5CX, not TF-Luna.** With two of them the PC knows where the robot is across the landing within 1 cm and how it faces within 1°, nearly
all of the time, while it drives and leans; without eyes the robot's own count is 3.7 cm and 3.8° off in the middle and 17 cm and 9° in the worst twentieth.
That is what the fence's doubt is made of: with eyes it would stay small for a whole run, with no word from the owner. **Along the landing the eyes
see nothing**: both look at walls that run the way the robot drives, and ahead are the stairs. The wheel's own count stays the measure there
(0.5 cm in the middle, 2 cm in the worst twentieth, over legs of 2 m).

## What was simulated

The flight is the firmware's own simulation (3.9.1, set 11): a robot set down up to 4° askew at the rear centre flies two legs of 2 m out and back, a
ring of 40 cm, a tight ring of 20 cm and the legs again, 140 s, with its true place, heading and lean 200 times a second. 15 robots on two floors (a 16th
fell and is left out). On that path each kind of sensor is simulated ray by ray against the landing: cardboard 65 cm to either side of the middle line,
not flat (it bulges by 1 cm, 1.2 m from crest to crest) and not exactly where the map has it (1 cm); the wall behind; nothing ahead. The sensors sit
20 cm above the floor and lean with the body.

| Off by (middle / the worst twentieth of the time) | to the side | along | heading |
|---|---|---|---|
| **No eyes** (the wheel's count and the gyro, as today) | 3.7 / 17.4 cm | 0.5 / 2.7 cm | 3.8 / 9.4° |
| **Two TF-Luna** (one ray each, 100 readings a second) | 0.9 / 2.2 cm | 1.0 / 3.5 cm | 0.3 / 1.5° |
| **Two VL53L5CX** (8 × 8 zones each, 15 frames a second) | **0.5 / 1.0 cm** | 0.5 / 2.0 cm | **0.2 / 0.8°** |
| Cardboard only 20 cm high and bulging 3 cm: two TF-Luna | 1.6 / 14.3 cm | 1.0 / 3.4 cm | 0.6 / 5.3° |
| ... two VL53L5CX | 1.0 / 2.0 cm | 0.5 / 2.0 cm | 0.4 / 1.9° |

By part of the flight (cardboard 30 cm): on the legs no eyes 5.9 / 22.5 cm and 3.9 / 10.0°, VL53L5CX 0.5 / 1.0 cm and 0.1 / 0.9°; in the ring of 40 cm
1.6 / 4.1 cm and 3.5 / 6.9° against 0.6 / 1.0 cm and 0.1 / 0.4°; in the ring of 20 cm 2.6 / 6.9 cm and 3.7 / 8.1° against 0.5 / 1.1 cm and 0.3 / 0.8°.
At the flight's end the worst robot was 8.1 cm and 11.2° off without eyes, 2.3 cm and 0.7° with two TF-Luna, 0.9 cm and 0.4° with two VL53L5CX.

**Why the VL53L5CX and not the TF-Luna.** The TF-Luna has one narrow ray. When the robot leans 10° the ray of a sensor 20 cm up is lifted or dipped by
10°: over 65 cm that is 11 cm, and with cardboard no higher than the sensor the ray goes over its top ("0 zones a frame" in the middle of the flight, the
fourth row). It is also blind below 20 cm, and the robot is at times nearer than that to a side. The VL53L5CX looks with 64 zones over 45° by 45°: some
always meet the cardboard (58 zones a frame in the middle with cardboard of 30 cm, 34 with 20 cm), and several zones along the wall give the heading from
one frame, where one ray needs the robot to move.

**What the simulation assumed, and did not measure**: the cardboard's height (30 cm; 20 cm also tried), how flat it is, the sensors' place on the
robot (20 cm up; the clean room has no drawing of the robot), and the sensors' noise. The noise figures are the makers' claims read cautiously:
VL53L5CX 5 mm and 1.5 % of the range a zone, 1 cm of the whole sensor's that stays, 5 zones in 100 without a reading, nothing beyond 70° of incidence;
TF-Luna 1 cm of noise and up to 4 cm that stays. Cardboard is a dull, bright target, which suits both; glossy tape or a gap in it would not.

## What the makers say (read on 2027-01-01; what could not be confirmed is marked)

| | VL53L5CX (ST) | TF-Luna (Benewake) |
|---|---|---|
| What it measures | 8 × 8 zones at up to 15 frames a second, or 4 × 4 at up to 60; 45° by 45° (63° across the diagonal); up to 4 m | one distance, 0.2 to 8 m |
| Accuracy | **not confirmed here** (the data sheet has tables by target and light; the study took 5 mm + 1.5 %) | ±6 cm from 0.2 to 3 m |
| Nearest | **not confirmed** (the study let it read from 2 cm) | 20 cm |
| Size and weight | the bare sensor is a few millimetres long; a carrier board about 2 g (**to be weighed**) | 35 × 21.25 × 12.5 mm, under 5 g |
| Supply, link | 2.8 or 3.3 V on a carrier, I2C | 3.7 to 5.2 V, UART or I2C |
| Frame rate, field of view, current | as above; current **not confirmed** | **not confirmed** (the study took 100 a second and 2°) |

Sources: ST's [VL53L5CX page](https://www.st.com/en/imaging-and-photonics-solutions/vl53l5cx.html) and its data sheet
([a copy](https://cdn.sparkfun.com/assets/6/e/3/0/6/vl53l5cx-datasheet.pdf)); Benewake's TF-Luna data sheet
([a copy](https://files.waveshare.com/upload/c/c3/SJ-GU-TF-Luna_A05_Datasheet.pdf), [the maker's](https://en.benewake.com/uploadfiles/2025/04/20250430174501874.pdf)).

## If the owner buys: the list, the weight, the place, the power

| Piece | Exactly | Weight (estimated, **to be weighed**) |
|---|---|---|
| 2 × distance sensor | a **VL53L5CX carrier board** with its own regulator and I2C pull-ups (8 × 8 zones; not the VL53L1X or VL53L4CX, which have one zone). Any maker's carrier will do; one with a cable socket saves soldering | 2 × 2 g |
| 1 × small ESP32 board | an **ESP32 board with a battery socket and charger** (any ESP32: it has two I2C buses, so each sensor gets its own and no address has to be changed) | 5 to 10 g |
| 1 × battery of its own | **one lithium polymer cell, 3.7 V, 400 to 500 mAh**, with the plug the board takes | 10 g |
| Cables, a bracket | two four-wire cables of 10 to 15 cm; a small printed or bent bracket, foam tape | 5 g |
| **In all** | | **about 25 to 30 g** |

- **Where it goes**: at the top of the body, as near as can be above the wheel (so that leaning moves the sensors little), one looking exactly to
  the left and one exactly to the right, level when the robot stands, **below the cardboard's top edge** and clear of both reaction wheels. The study
  had them 20 cm above the floor; a bench session measures what the robot allows. Nothing may sit where a fall lands on it: the robot lies on its back.
- **How it is powered**: by its own small cell, not by the robot's battery. Nothing of the robot's wiring is touched, nothing can pull its supply
  down in a catch, and it comes off in a minute. (Not confirmed: the currents. From memory an ESP32 with its radio on and two such sensors draw 0.2 to
  0.3 A, so a cell of 500 mAh lasts more than an hour: to be measured.) A feed from the robot's 22 V through a step-down converter would be lighter,
  and is a change to the robot: the owner's decision, later.
- **How it talks**: the ESP32 sends each frame's ranges to the PC over Wi-Fi (or its own Bluetooth); the PC already has the robot's lean and count
  from the robot's own link and holds the ranges against the map. **The robot's firmware is not changed and hears nothing new**: what the PC learns
  goes in by command `6A`, the true place and heading, as the owner approved it for the camera in 3.7.0 and again for 3.9.1 (while the robot stands,
  bounded, blended in). Telling it while it drives would be a new approval.
- **Weight on the body**: 30 g at the top shifts the balance point a little; the firmware finds a balance point up to 4° from the stored one by
  itself (3.1.2). Left and right must weigh the same.
- **The sensor's driver** is ST's own (the sensor needs its program loaded at every switch-on). **Its licence was not read**; before anything of
  it comes into this repository it must be. The ESP32's program would be a small project of its own.

## What is not known until it is tried

1. The true noise on cardboard at 20 to 110 cm, in the landing's light, and whether the reaction wheels' motors disturb the sensors.
2. How high and how flat the cardboard is; whether the far end (no wall: the stairs) needs a strip of its own to be seen.
3. The delay between a frame and the robot's own lean (the two come by two radios): at 30 °/s of leaning, 50 ms are half a centimetre.
4. Whether 30 g at the top cost rounds in the ring (the reaction wheels' purse is what ends a ring today).
