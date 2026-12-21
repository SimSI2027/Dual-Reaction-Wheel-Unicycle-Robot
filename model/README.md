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
| `renders/robot-turntable.webp` | once round, 120 frames, the wheels turning |
| `export/app/robot-dark.png`, `robot-light.png` | the robot on nothing, lit as on a dark and a light page (800 × 800, transparent): for the app's first screen and About ([work plan](../docs/design/WORKPLAN.md), C5) |
| `export/robot.glb` | the model as glTF, for the app's Robot page and the demo page. What turns is a node of its own, its z the axle: `Reaction wheel A`, `Reaction wheel B`, `Drive wheel`, `Drive pulley`; a positive reading is a positive turn about it |

On the app's Robot page the robot is this model (`RobotScene.Solid.cs` reads `robot.glb`, which is built into the app). The small picture on the Drive page, and every picture with a contrast theme, is made of lines in code (`RobotScene.cs`). Both use the same sizes: a test (`AxesTests`) fails if `dimensions.json` and the app's copy differ, another (`RobotSceneTests`) if the wheels of `robot.glb` sit elsewhere.

## Every size is assumed until it is measured

**The robot without its shrouds, not too detailed.** One drive wheel under the middle, driven by a belt from a white pulley; a flat aluminium plate about 182 x 181 mm with cut corners and holes; two clear reaction wheels about 157 mm across like a roof, tops together,, each with its motor at the hub; the control board on top. That is the owner's word (S24, 2026-12-21), with "about" where it says so. **Everything not named there is a guess that looks right**: the pulleys, the battery, the screws, where exactly the board and the motors sit.

The reaction wheels lean like a roof, as the brand's mark has them ([brand](../docs/design/BRAND.md)). For one day (S24) the pictures had them as a V, after a work order; on bench day 6 the owner looked at the robot: tops together.

Which wheel is in front follows from the recordings and that look: A minus B pushes the body to its left and A plus B turns it to its right, and wheels that lean like a roof do that only with A in front.

| Size | mm (or °) | | Used by | Note |
|---|---|---|---|---|
| `drive_wheel_radius` | 33 | measured | the app's drawing and the renders | Bench day 2, 2026-12-19: 66 and 66 mm across, with a caliper. |
| `drive_wheel_width` | 26 | **assumed** | the app's drawing and the renders |  |
| `plate_height` | 116 | **assumed** | the app's drawing and the renders | Underside of the body plate above the floor. |
| `plate_half_length` | 91 | **assumed** | the app's drawing and the renders | 182 mm long. The owner's word, about (work order S24, 2026-12-21); not measured with a caliper. |
| `plate_half_width` | 90.5 | **assumed** | the app's drawing and the renders | 181 mm wide. The owner's word, about (work order S24, 2026-12-21); not measured with a caliper. |
| `plate_thickness` | 4 | **assumed** | the app's drawing and the renders |  |
| `plate_corner_cut` | 24 | **assumed** | the app's drawing and the renders | The corners are cut (owner, S24); how much is assumed. |
| `reaction_wheel_radius` | 78.5 | **assumed** | the app's drawing and the renders | 157 mm across. The owner's word, about (work order S24, 2026-12-21); not measured with a caliper. |
| `reaction_wheel_width` | 6 | **assumed** | the app's drawing and the renders |  |
| `reaction_wheel_height` | 193 | **assumed** | the app's drawing and the renders | Hub above the floor, both wheels the same: the rims just clear the plate. |
| `reaction_wheel_offset` | 49 | **assumed** | the app's drawing and the renders | Hub in front of and behind the middle: A in front, B behind (the recordings' signs with the owner's look at the robot, bench day 6). |
| `reaction_wheel_tilt` | 30 | **assumed** | the app's drawing and the renders | Degrees from vertical, like a roof: tops together, bottoms apart (the owner's look at the robot, bench day 6). 'About 30' in docs/devices/unicycle/hardware.md, from the robot's documents; not measured by us. |
| `weight_height` | 150 | **assumed** | the app's drawing and the renders | Where the pictures take the robot's weight to be. Not the sensor's height. |
| `sensor_height` | 165 | measured | the renders and the app's solid model | Bench day 2, 2026-12-19: 165 and 165 mm above the floor; perhaps to the large chip 2 cm beside the sensor. |
| `board_length` | 96 | **assumed** | the renders and the app's solid model | Across the robot, between the two wheels. |
| `board_width` | 58 | **assumed** | the renders and the app's solid model |  |
| `battery_length` | 100 | **assumed** | the renders and the app's solid model |  |
| `battery_width` | 34 | **assumed** | the renders and the app's solid model |  |
| `battery_height` | 26 | **assumed** | the renders and the app's solid model |  |
| `motor_radius` | 21 | **assumed** | the renders and the app's solid model | The two reaction wheel motors, at the hubs. |
| `motor_length` | 26 | **assumed** | the renders and the app's solid model |  |
| `drive_motor_radius` | 14 | **assumed** | the renders and the app's solid model |  |
| `drive_motor_length` | 52 | **assumed** | the renders and the app's solid model |  |
| `drive_motor_height` | 92 | **assumed** | the renders and the app's solid model |  |
| `drive_motor_offset` | -30 | **assumed** | the renders and the app's solid model | Behind the wheel's axle. |
| `drive_pulley_radius` | 9 | **assumed** | the renders and the app's solid model | The white pulley on the motor. |
| `wheel_pulley_radius` | 18 | **assumed** | the renders and the app's solid model | The pulley on the drive wheel's axle. |
| `belt_width` | 7 | **assumed** | the renders and the app's solid model |  |

Two sizes are measured so far: the drive wheel's and the sensor's height (bench day 2).

## When a size has been measured

1. Put the value into `dimensions.json` and set `"measured": true`.
2. If it is in the first group, change the same number in `RobotShape` (`app/src/BalanceControl.Core/Telemetry/Axes.cs`); `AxesTests` holds the two equal.
3. Run the script and the app's tests, look at the pictures, and commit them with the numbers.

## Making the pictures

Blender 5.2 (`winget install BlenderFoundation.Blender`; it is not part of the repository). From the repository's root:

```powershell
$blender = Join-Path $env:ProgramFiles "Blender Foundation\Blender 5.2\blender.exe"   # where winget puts it
& $blender --background --python model/build_robot.py                       # everything: about ten minutes with OptiX on an RTX 4090; --cpu without a graphics card
& $blender --background --python model/build_robot.py -- --what axes --quick   # one kind, small and fast, to look at a change
.\.venv\Scripts\python.exe model/finish_pictures.py                         # after the turntable's frames
```

`--what` takes any of `hero`, `axes`, `turntable`, `app`, `glb`. With a graphics card Cycles uses OptiX, and the script says so ("RENDERS WITH OPTIX"). The script prints the list of assumed sizes each time it runs.

## Rules for the pictures

- The robot has no colour of its own. Colour is kept for the three axes, and the script shows those colours exactly as the [brand](../docs/design/BRAND.md) names them, whatever the light.
- Seen from the front right and a little above, as the app draws it, so that both directions of falling show.
- A picture that explains says what is drawn larger than it is: the rings on the floor are where the robot's weight lies at 2°, 5° and 8° of lean, drawn four times larger, as in the app.
- What is assumed is said under the picture wherever it is used.
