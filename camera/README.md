# The camera tool: where the robot truly is

The robot counts its own wheel and its own gyro, and both drift: after a run it believes a place and a direction that are off by centimetres and degrees
([what was found](../docs/research/RETURN-TO-START.md)). A webcam above the landing can tell it the truth. This tool reads one printed tag on the robot's
top and gives the wheel's place and the robot's heading, 20 times a second or more.

**No picture is ever saved, shown or sent.** Each one is looked at in memory and dropped; one line of numbers per picture goes to the app on the same PC
(`127.0.0.1`, UDP port 47012). A test holds that (`tests/test_camera.py`). The tool never talks to the robot. Without it, or while the tag is out of
sight, nothing is sent and everything works as before.

| | |
|---|---|
| `tag.py` | makes the tag to print: [one A4 page](print/tag-25h9-0-120mm.pdf) ([SVG](print/tag-25h9-0-120mm.svg)), the black square 120 mm, an arrow for the robot's front, a bar of 100 mm |
| `watch.py` | the tool: webcam, setup by voice, the readings to the app |
| `truth.py` | the sums: the tag's corners, its place and attitude, the floor's axes, the wheel under a leaning body |
| `pictures.py` | generated pictures of the landing, for the tests |

## Use

1. Print the page at 100 % ("actual size"). Cut along the dashed line and keep the white margin. Fix it flat on the robot's top, the arrow towards the
   robot's front.
2. Put the webcam as high above the landing as it goes, looking down. The tag must be seen from above: from the side it is too thin to read.
3. `pip install -r camera/requirements.txt`, then `python camera/watch.py --top-cm <the tag's height above the floor>`.
4. The setup is spoken and takes a minute: hold the robot upright under the camera at the start, facing ahead; tilt it slowly forward, back, left and
   right; stand it upright at the start again and hold it still. That place is the origin and that direction is "ahead".
5. Start the app with `.\Start-BalanceControl.ps1 -Camera` (`BalanceControl.exe --camera`). Without that option the app does not listen at all, and no
   program on the PC can tell the robot a place. With it the app tells the robot only while it stands in a supervised run of a pattern made for 3.7.0,
   one fix every 3 s at most; the robot takes at most 20 cm and 15° from one fix and 40 cm and 45° from all fixes of a run.

## What it can do, on generated pictures

A camera of 1920 by 1080 with a lens of 69° across, 2.5 m above the floor, sees 3 m of the landing's length and all of its width. A tag of 120 mm is
70 to 80 pixels wide there. What the tests hold on generated pictures (a floor with a grain and things lying about, a soft lens, the sensor's noise):

| | |
|---|---|
| the lens, from tilting the one tag in the setup | within 3 in 100 |
| the wheel's place, anywhere the camera sees the tag whole | within 3 cm in the middle picture, 8 cm in the worst |
| the heading | within 1.5° in the middle picture, 4° in the worst |
| a slalom that leans up to 25° | the wheel's place within 9 cm, and the lean is never read the wrong way round |
| one picture | 13 ms on this PC: the camera's 30 a second are the limit |

**Not tried on a real camera.** A real lens bends straight lines towards the picture's edge, which is not modelled; the light, a moving robot's blur
and the camera's own delay (about 0.1 s) are the owner's to see. A flat square seen from straight above looks nearly the same leant one way as the
other; the tool takes the answer nearest the one before, and after half a second without the tag it trusts a leaning reading little until the robot
is near upright again.

The tag's family is AprilTag 25h9 (the AprilTag project, BSD-2-Clause); OpenCV (Apache-2.0) finds it and solves its place.
