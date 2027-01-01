# How it can know where it started

The owner, after flight 11 (2026-12-30): "start position was off ... search for open source ways to track where you started. I've seen even little drones can find their way back." Searched that evening.

**Since then (F28, 2026-12-31).** The owner allowed the webcam that only measures: [the camera tool](../../camera/README.md) is built and tried on generated pictures, and firmware 3.7.0 takes its
reading with one frame while the robot stands. **Why forward drifts was looked for and not found in the sums**: the gyro does not read leaning as turning (0.2 % of a turn at 12° of lean, the same
way left and right); a simulated robot with a faultless gyro loses 1.5° in a run, to either side, where the real one lost 3 to 24°, always to one side and less as the day went on. That
points at the sensor's zero about the vertical, which is not in flight what it is at rest. 3.7.0 tells that zero and the sensor's temperature in every run, so flight 12's recording can say
([F28's log, section 9](../firmware/history/F28-LOG.md#9-why-forward-drifts-part-6)). The laser sensor below is not built.

## What is wrong, in numbers

- **The way is counted well, the direction is not.** By its own count it came home 102 times on flight 11, 1.4 cm off in the middle. But its "forward" moved by 3 to 24° in every whole run, always to the left. At the far end of a 1.5 m leg, 24° is 61 cm.
- Lying still the gyro is quiet (less than 0.1° in a minute and a half). The error comes in motion or in the hands.
- So a better count of the way does not help. **It needs a direction from outside itself.**

## How others do it

| Way | Open source | Accuracy found | For this robot |
|---|---|---|---|
| **Look at the floor** (optical flow), the usual way of small drones | [Bitcraze's driver](https://github.com/bitcraze/Bitcraze_PMW3901) for the PMW3901 (from about 8 cm above the floor) | relative: it drifts | Does not see the direction. Our wheel already counts better |
| Look at the floor from close by, with a gyro in it | [SparkFun OTOS](https://github.com/sparkfun/SparkFun_Optical_Tracking_Odometry_Sensor) | 1 to 5 % (the maker) | Must be 10 to 27 mm above the floor: hard on a body that leans. Its direction is a gyro's again |
| Base stations with infrared (Lighthouse) | [Crazyflie firmware](https://github.com/bitcraze/crazyflie-firmware), GPL-3.0 | [2 to 4 cm](https://www.bitcraze.io/2021/05/lighthouse-positioning-accuracy/) | Works, the most hardware |
| **Measure the walls with light** | [ETH Zurich's nano drone](https://github.com/ETH-PBL/Matrix_ToF_Drones), GPL-3.0 | [15 cm in a room of 31 m²](https://arxiv.org/abs/2212.00710) | **Fits: the landing is a corridor, two straight walls 1.3 m apart** |
| A printed mark on the robot, a webcam above | [AprilTag](https://github.com/AprilRobotics/apriltag) | not found for this case | Quickest and probably best, but a camera: the owner has said no video |
| Pictures of the way out, compared on the way back | TU Delft, the drone in the news; its code was not found | over 100 m | Needs a camera on the robot |

## What I propose

**1. Now, nothing to buy: learn the drift.** Each start already tells how far forward has moved. Taking the drift per minute from the other whole runs would have left **3 to 6°** in each of the four whole runs of flight 11, for 3 to 24°. That is four runs only, it did not hold for the
two runs that hit something, and on flight 10 (3.5.0, two scales) the drift went both ways. First look for the cause in simulation: a gyro that reads a part of the leaning and shaking as turning.

**2. The solid one: a small laser distance sensor that looks sideways.** For example a Benewake TF-Luna: under 5 g, 0.2 to 8 m, up to 250 readings a second, a beam of about 2°, serial or I2C ([data sheet](https://files.waveshare.com/upload/c/c3/SJ-GU-TF-Luna_A05_Datasheet.pdf)).
- It turns on the spot anyway: a full turn takes 6 s, so at 100 readings a second it measures the landing every 1.3°. **One sensor and one turn make a map.**
- Fit straight lines to it. The side walls give the direction and the place across, the wall behind gives the place along. **None of it adds up over time**: after an hour it is as good as after a minute.
- Expected: 1 to 2° and 1 to 3 cm. **That is an estimate**; the sensor may be off by up to 6 cm, the same way each time, which comparing with the first turn at the start takes out. To be simulated before anything is bought.
- Starting always at the rear centre makes it simple: the first turn says what "home" looks like.
- The robot's chip has 52 bytes left, so the sensor goes to a small board of its own (an ESP32) that talks to the PC, and the app corrects the way. That needs the owner's approval for the extra link and for any new frame.
- ETH's code is GPL-3.0 and this repository is MIT: the idea can be used, the code not copied.

**3. Not proposed**: optical flow (it does not see what is wrong), a compass (steel and motor magnets beside it).

**The owner decides**: buy the sensor and a small board, or allow a webcam that only measures and records nothing.
