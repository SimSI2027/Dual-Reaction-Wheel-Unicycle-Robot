# The robot's model

Our own pictures of the robot, built from numbers: a Blender script, the sizes it builds from, the renders, and what the app takes from them.

**Where the shape comes from.** Photographs of the robot, and the outline drawing that came with it, were looked at for shape and proportion (S27 and, for the tyre, S28, 2026-12-22). Nothing was traced or copied: no picture, outline or part of one was put under the model or into it, and none is in this repository. The model is built in code from the numbers in `dimensions.json`; two of them are measured, and the rest are estimates made by eye against the measured drive wheel.

![The robot on its one wheel, with its three axes: sideways blue, front to back violet, turning teal](renders/robot-axes-dark.png)

## What is here

| File | What it is |
|---|---|
| [`dimensions.json`](dimensions.json) | **the one place for every size**, in millimetres, each marked measured or assumed |
| [`build_robot.py`](build_robot.py) | builds the robot in Blender from those sizes, lights it and renders it |
| [`finish_pictures.py`](finish_pictures.py) | puts the turntable's frames into one animated picture, makes the demo page's preview (`web/site/preview.jpg`) and removes the metadata Blender writes into the pictures |
| `renders/robot-hero-dark.png`, `robot-hero-light.png` | the robot alone, on the brand's graphite and on a light ground (1600 × 1200) |
| `renders/robot-axes-dark.png`, `robot-axes-light.png` | the same with the three axes: the two lines it can fall along, the rings at 2°, 5° and 8° of lean, true vertical, and one arrow for each axis |
| `renders/robot-turntable.webp` | once round, 120 frames, the wheels turning the way they did while the real robot stood, slower than there so that the way shows |
| `export/app/robot-dark.png`, `robot-light.png` | the robot on nothing, lit as on a dark and a light page (800 × 800, transparent): for the app's first screen and About ([work plan](../docs/design/WORKPLAN.md), C5) |
| `export/robot.glb` | the model as glTF, for the app's Robot page and the demo page. What turns is a node of its own, its z the axle: `Reaction wheel A`, `Reaction wheel B`, `Drive wheel`, `Drive pulley`; a positive reading is a positive turn about it. Under each reaction wheel, `… marks` holds what shows its turning (the three arms, a strip of tape, the screws): the app and the demo page smear it when the wheel is fast, strongest where the wheel is now, so the way it turns shows |

On the app's Robot page the robot is this model (`RobotScene.Solid.cs` reads `robot.glb`, which is built into the app). The small picture on the Drive page, and every picture with a contrast theme, is made of lines in code (`RobotScene.cs`). Both use the same sizes: a test (`AxesTests`) fails if `dimensions.json` and the app's copy differ, another (`RobotSceneTests`) if the wheels of `robot.glb` sit elsewhere.

## Every size is assumed until it is measured

**The robot without its shrouds, not too detailed.** Two upright aluminium plates side by side, about 154 mm long and 156 mm high, with cut corners and a step at the upper rear; the drive wheel between them at the bottom, like a small bicycle wheel (a narrow black tyre, round in section, with a light tread, on a grey rim; S28), driven by a belt from a white pulley on its axle; two clear reaction wheels about 95 mm across, each on three arms like a Y, leaning like a roof (tops together) through openings in both plates, each with its motor at the hub; the control board on top, in the step. **Everything else is a guess that looks right**: the battery, the screws and spacers, what is on the board.

**Which end is the front** (the owner, 2026-12-22): the control board is at the **back**, forward is the opposite end. Until then the pictures had the board in front, which was an assumption (S27). The body was turned half round as one piece, not mirrored, so the belt is on the robot's **left**; the reaction wheels stayed where the recordings have them, A in front and B behind.
The recordings agree: at rest the robot lies on its back, and there the front-to-back angle reads about -95°. It reads about +1° when the robot stands, and more when it leans forward (in every recorded run the drive wheel follows a positive lean forwards), so at rest it is tipped some 95° backwards. The model itself would lie flat on its rear edges at 90°; the few degrees more are parts, a sensor's seat and a mat that nobody measured. The last check is bench day 8's first forward drive: the robot must move away from the board's end.

**Where the pictures and the owner's list differed, the pictures won** (work order S27). The list (S24) had one flat plate of about 182 x 181 mm and reaction wheels of about 157 mm. The photographs show two upright plates, and wheels of about 95 mm; the robot is about 181 mm high over all, and about 157 mm is what the whole robot measures across when seen from above. For the owner to confirm with a ruler; until then every such number says "by the pictures".

The reaction wheels lean like a roof, as the brand's mark has them ([brand](../docs/design/BRAND.md)). For one day (S24) the pictures had them as a V, after a work order; on bench day 6 the owner looked at the robot: tops together.

Which wheel is in front follows from the recordings and that look: A minus B pushes the body to its left and A plus B turns it to its right, and wheels that lean like a roof do that only with A in front.

The wheels are clear, so they are made to show on a light and on a dark ground: a faint blue-grey tint, and frosted cut edges round the rim. One arm of each carries a strip of tape, half white and half black, so that its turning shows on both.

| Size | mm (or °) | | Used by | Note |
|---|---|---|---|---|
| `drive_wheel_radius` | 33 | measured | the app's drawing and the renders | Bench day 2, 2026-12-19: 66 and 66 mm across, with a caliper. |
| `drive_wheel_width` | 17 | **assumed** | the app's drawing and the renders | By the pictures (S28): a narrow tyre, round in section like a small bicycle tyre, with room to both side plates. |
| `drive_rim_radius` | 23 | **assumed** | the app's drawing and the renders | By the pictures (S28): the rim the tyre sits on; the tyre is about 10 mm high. |
| `plate_half_length` | 77 | **assumed** | the app's drawing and the renders | Each side plate is about 154 mm long, front to back. By the pictures. |
| `plate_half_gap` | 14 | **assumed** | the app's drawing and the renders | The middle of each side plate from the middle of the robot: the two plates are about 31 mm over all. By the pictures. |
| `plate_thickness` | 3 | **assumed** | the app's drawing and the renders |  |
| `plate_bottom` | 23 | **assumed** | the app's drawing and the renders | The plates' lower edge above the floor: the drive wheel reaches out below them. By the pictures. |
| `plate_top` | 179 | **assumed** | the app's drawing and the renders | The plates' upper edge above the floor. The robot is about 181 or 182 mm high over all (the owner's word, work order S24). |
| `plate_corner_cut` | 34 | **assumed** | the app's drawing and the renders | The upper front corner is cut off at 45 degrees. By the pictures; the board's end is the back (the owner, 2026-12-22). |
| `plate_foot_cut_length` | 36 | **assumed** | the app's drawing and the renders | Both lower corners are cut off: this far along the lower edge. By the pictures. |
| `plate_foot_cut_height` | 26 | **assumed** | the app's drawing and the renders | And this far up the front and the rear edge. |
| `plate_notch_length` | 60 | **assumed** | the app's drawing and the renders | The step at the upper rear, where the control board sits. By the pictures; the board's end is the back (the owner, 2026-12-22). |
| `plate_notch_depth` | 42 | **assumed** | the app's drawing and the renders |  |
| `reaction_wheel_radius` | 47.5 | **assumed** | the app's drawing and the renders | About 95 mm across. By the pictures, against the drive wheel and the plates. The work order said about 157 mm; in the pictures that is the circle round the whole robot seen from above, not a wheel (S27; for the owner to confirm with a ruler). |
| `reaction_wheel_width` | 6 | **assumed** | the app's drawing and the renders |  |
| `reaction_wheel_height` | 89 | **assumed** | the app's drawing and the renders | Hub above the floor, both wheels the same. By the pictures: a little below the middle of the plates. |
| `reaction_wheel_offset` | 31 | **assumed** | the app's drawing and the renders | Hub in front of and behind the middle: A in front, B behind (the recordings' signs with the owner's look at the robot, bench day 6). How far: by the pictures. |
| `reaction_wheel_tilt` | 30 | **assumed** | the app's drawing and the renders | Degrees from vertical, like a roof: tops together, bottoms apart (the owner's look at the robot, bench day 6). 'About 30' in docs/devices/unicycle/hardware.md, from the robot's documents; the pictures agree; not measured by us. |
| `weight_height` | 100 | **assumed** | the app's drawing and the renders | Where the pictures take the robot's weight to be. Not the sensor's height. |
| `sensor_height` | 165 | measured | the renders and the app's solid model | Bench day 2, 2026-12-19: 165 and 165 mm above the floor; perhaps to the large chip 2 cm beside the sensor. |
| `board_length` | 56 | **assumed** | the renders and the app's solid model | Across the robot: wider than the two plates. |
| `board_width` | 50 | **assumed** | the renders and the app's solid model |  |
| `battery_length` | 60 | **assumed** | the renders and the app's solid model | Between the plates, at the top in front of the board. |
| `battery_width` | 22 | **assumed** | the renders and the app's solid model |  |
| `battery_height` | 34 | **assumed** | the renders and the app's solid model |  |
| `motor_radius` | 18 | **assumed** | the renders and the app's solid model | The two reaction wheel motors, at the hubs: wider than the gap between the plates, so each sits in a window. |
| `motor_length` | 26 | **assumed** | the renders and the app's solid model |  |
| `drive_motor_radius` | 19 | **assumed** | the renders and the app's solid model | A flat motor between the plates, under the roof of the two reaction wheels. |
| `drive_motor_length` | 20 | **assumed** | the renders and the app's solid model |  |
| `drive_motor_height` | 89 | **assumed** | the renders and the app's solid model |  |
| `drive_motor_offset` | 0 | **assumed** | the renders and the app's solid model | Straight above the wheel's axle. |
| `drive_pulley_radius` | 8 | **assumed** | the renders and the app's solid model | The small pulley on the motor. |
| `wheel_pulley_radius` | 16 | **assumed** | the renders and the app's solid model | The white pulley on the drive wheel's axle: twice the motor's. |
| `belt_width` | 6 | **assumed** | the renders and the app's solid model |  |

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

`--what` takes any of `hero`, `axes`, `turntable`, `app`, `glb`, `preview`. With a graphics card Cycles uses OptiX, and the script says so ("RENDERS WITH OPTIX"). The script prints the list of assumed sizes each time it runs.

## Rules for the pictures

- The robot has no colour of its own. Colour is kept for the three axes, and the script shows those colours exactly as the [brand](../docs/design/BRAND.md) names them, whatever the light.
- Seen from the front left (the belt's side) and a little above, as the app draws it, so that both directions of falling show.
- A picture that explains says what is drawn larger than it is: the rings on the floor are where the robot's weight lies at 2°, 5° and 8° of lean, drawn four times larger, as in the app.
- What is assumed is said under the picture wherever it is used.
