# The robot's model

Our own pictures of the robot, built from numbers: a Blender script, the sizes it builds from, the renders, and what the app takes from them. Nothing is traced or copied from the vendor's manual, photographs or drawings.

![The robot on its one wheel, with its three axes: sideways blue, front to back violet, turning teal](renders/robot-axes-dark.png)

## What is here

| File | What it is |
|---|---|
| [`dimensions.json`](dimensions.json) | **the one place for every size**, in millimetres, each marked measured or assumed |
| [`build_robot.py`](build_robot.py) | builds the robot in Blender from those sizes, lights it and renders it |
| [`finish_pictures.py`](finish_pictures.py) | puts the turntable's frames into one animated picture and removes the metadata Blender writes into the pictures |
| `renders/robot-hero-dark.png`, `robot-hero-light.png` | the robot alone, on the brand's graphite and on a light ground (1600 × 1200) |
| `renders/robot-axes-dark.png`, `robot-axes-light.png` | the same with the three axes: the two lines it can fall along, the rings at 2°, 5° and 8° of lean, true vertical, and one arrow for each axis |
| `renders/robot-turntable.webp` | once round, 48 frames |
| `export/app/robot-dark.png`, `robot-light.png` | the robot on nothing, lit as on a dark and a light page (800 × 800, transparent): for the app's first screen and About ([work plan](../docs/design/WORKPLAN.md), C5) |
| `export/robot.glb` | the model as glTF, for a later three-dimensional view |

The app's own drawing of the robot (`RobotScene`) is made of lines in code, not from these files; it uses the same sizes, and a test (`AxesTests`) fails if `dimensions.json` and the app's copy differ.

## Every size is assumed until it is measured

**Nothing here was measured yet.** The layout is the robot's: one drive wheel under the middle of a flat plate with one corner cut off, two reaction wheels at the same height, each about 30° from vertical with their tops
together, electronics on top. The sizes are guesses that look right. Where the motors sit, where the two battery packs hang and what the board looks like was never recorded, so they are drawn plain.

| Size | mm (or °) | | Used by | Note |
|---|---|---|---|---|
| `drive_wheel_radius` | 33 | measured | the app's drawing and the renders | Bench day 2, 2026-12-19: 66 and 66 mm across, with a caliper. |
| `drive_wheel_width` | 28 | **assumed** | the app's drawing and the renders |  |
| `plate_height` | 116 | **assumed** | the app's drawing and the renders | Underside of the body plate above the floor. |
| `plate_half_length` | 82 | **assumed** | the app's drawing and the renders |  |
| `plate_half_width` | 46 | **assumed** | the app's drawing and the renders |  |
| `plate_thickness` | 5 | **assumed** | the app's drawing and the renders |  |
| `plate_corner_cut` | 26 | **assumed** | the app's drawing and the renders | One corner of the plate is cut off; which one is not recorded. |
| `reaction_wheel_radius` | 45 | **assumed** | the app's drawing and the renders |  |
| `reaction_wheel_width` | 10 | **assumed** | the app's drawing and the renders |  |
| `reaction_wheel_height` | 186 | **assumed** | the app's drawing and the renders | Hub above the floor, both wheels the same. |
| `reaction_wheel_offset` | 56 | **assumed** | the app's drawing and the renders | Hub in front of and behind the middle. Which of A and B is in front is not recorded. |
| `reaction_wheel_tilt` | 30 | **assumed** | the app's drawing and the renders | Degrees from vertical, tops together like a roof. 'About 30' in docs/devices/unicycle/hardware.md, from the robot's documents; not measured by us. |
| `weight_height` | 150 | **assumed** | the app's drawing and the renders | Where the pictures take the robot's weight to be. Not the sensor's height. |
| `sensor_height` | 165 | measured | the renders only | Bench day 2, 2026-12-19: 165 and 165 mm above the floor; perhaps to the large chip 2 cm beside the sensor. |
| `board_length` | 96 | **assumed** | the renders only |  |
| `board_width` | 62 | **assumed** | the renders only |  |
| `battery_length` | 86 | **assumed** | the renders only |  |
| `battery_width` | 34 | **assumed** | the renders only |  |
| `battery_height` | 24 | **assumed** | the renders only |  |
| `motor_radius` | 16 | **assumed** | the renders only |  |
| `motor_length` | 30 | **assumed** | the renders only |  |

Two sizes are measured so far: the drive wheel's and the sensor's height (bench day 2).

## When a size has been measured

1. Put the value into `dimensions.json` and set `"measured": true`.
2. If it is in the first group, change the same number in `RobotShape` (`app/src/BalanceControl.Core/Telemetry/Axes.cs`); `AxesTests` holds the two equal.
3. Run the script and the app's tests, look at the pictures, and commit them with the numbers.

## Making the pictures

Blender 5.2 (`winget install BlenderFoundation.Blender`; it is not part of the repository). From the repository's root:

```powershell
$blender = Join-Path $env:ProgramFiles "Blender Foundation\Blender 5.2\blender.exe"   # where winget puts it
& $blender --background --python model/build_robot.py                       # everything, a few minutes on a processor
& $blender --background --python model/build_robot.py -- --what axes --quick   # one kind, small and fast, to look at a change
.\.venv\Scripts\python.exe model/finish_pictures.py                         # after the turntable's frames
```

`--what` takes any of `hero`, `axes`, `turntable`, `app`, `glb`. The script prints the list of assumed sizes each time it runs.

## Rules for the pictures

- The robot has no colour of its own. Colour is kept for the three axes, and the script shows those colours exactly as the [brand](../docs/design/BRAND.md) names them, whatever the light.
- Seen from the front right and a little above, as the app draws it, so that both directions of falling show.
- A picture that explains says what is drawn larger than it is: the rings on the floor are where the robot's weight lies at 2°, 5° and 8° of lean, drawn four times larger, as in the app.
- What is assumed is said under the picture wherever it is used.
