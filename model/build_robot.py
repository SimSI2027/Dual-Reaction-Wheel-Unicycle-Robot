"""Builds the robot in Blender from model/dimensions.json and renders it. Our own artwork: nothing is traced or copied.

    blender --background --python model/build_robot.py -- [--what hero,axes,turntable,app,glb] [--quick] [--cpu]

Everything comes from dimensions.json (millimetres; "measured: false" = assumed). Change a value there, run this
again, and every picture follows; the app's drawing uses the same numbers (a test compares them).
Cycles renders on the graphics card (OptiX) where there is one, else on the processor.

What the pictures show and what they do not:
- the layout is the robot's as its owner describes it, WITHOUT the shrouds it runs with: a flat aluminium plate with
  cut corners and holes, two clear reaction wheels in a symmetric V with a motor at each hub, one drive wheel at the
  bottom driven by a belt from a white pulley, the control board on top;
- it is plain on purpose, and what nobody measured is assumed: where the motors and the two battery packs sit, how
  the parts are held, what is on the board, the holes in the plate and the wheels;
- the robot has no colour of its own. Colour is kept for the three axes: sideways blue, front to back violet,
  turning teal (docs/design/BRAND.md).

Body frame: x forward, y to the robot's left, z up; the origin is the point where the drive wheel touches the floor.

What turns is a node of its own, its local z the axle: "Reaction wheel A", "Reaction wheel B", "Drive wheel", "Drive
pulley". Under each reaction wheel "... marks" holds what shows that it turns (bolts, bars, the white mark), so that a
viewer can blur or fade it when the wheel is fast. In the glTF up is y, as that format wants it.
"""

import json
import math
import os
import sys

import bpy
from mathutils import Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MM = 0.001
PROCESSOR_ONLY = False

# The view of the app's own drawing (RobotScene): from the front right, a little above.
AZIMUTH, ELEVATION = math.radians(-38), math.radians(17)

# Brand colours (docs/design/BRAND.md), as sRGB hex.
GROUND_DARK, GROUND_LIGHT = "#1D2026", "#E9EBEF"
ROLL, PITCH, YAW, INK = "#7CCBFF", "#9B7CFF", "#2FD5C0", "#F2F2F2"
ROLL_LIGHT, PITCH_LIGHT, YAW_LIGHT, INK_LIGHT = "#0B6BD3", "#4A1FA8", "#00766C", "#1B1B1B"


def arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    what = "hero,axes,turntable,app,glb"
    quick = "--quick" in argv
    if "--cpu" in argv:
        globals()["PROCESSOR_ONLY"] = True
    if "--what" in argv:
        what = argv[argv.index("--what") + 1]
    return set(what.split(",")), quick


def dimensions():
    with open(os.path.join(HERE, "dimensions.json"), encoding="utf-8") as handle:
        data = json.load(handle)
    values = {name: entry["value"] for group in ("dimensions", "render_only") for name, entry in data[group].items()}
    assumed = sorted(name for group in ("dimensions", "render_only") for name, entry in data[group].items() if not entry["measured"])
    return values, assumed


# ---- small helpers -------------------------------------------------------------------------------------------


def linear(hex_colour):
    """sRGB hex to the linear RGBA that Blender's nodes take."""
    def channel(v):
        s = int(v, 16) / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    h = hex_colour.lstrip("#")
    return (channel(h[0:2]), channel(h[2:4]), channel(h[4:6]), 1.0)


def material(name, colour, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = linear(colour)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return mat


def clear(name, colour, alpha, roughness=0.05):
    """Clear plastic. For Cycles light goes through it; the glTF carries it as plain transparency, which every viewer can draw."""
    mat = material(name, colour, roughness=roughness)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Alpha"].default_value = alpha
    shader.inputs["Coat Weight"].default_value = 0.6
    mat.surface_render_method = "BLENDED"
    return mat


def flat_colour(name, colour):
    """A colour that shows exactly as it is, whatever the light: for the axes, whose colours carry a meaning."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (0, 0, 0, 1)
    shader.inputs["Roughness"].default_value = 1.0
    shader.inputs["Emission Color"].default_value = linear(colour)
    shader.inputs["Emission Strength"].default_value = 1.0
    return mat


def finish(obj, name, mat, parent, smooth=True):
    obj.name = name
    obj.data.materials.append(mat)
    obj.parent = parent
    if smooth and obj.type == "MESH":
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        try:
            bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
        except (AttributeError, RuntimeError):
            bpy.ops.object.shade_smooth()
        obj.select_set(False)
    return obj


def along(obj, axis):
    """Turns an object made along z so that it lies along the axis."""
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(axis).normalized())


def cylinder(name, radius, depth, centre, axis, mat, parent, vertices=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius * MM, depth=depth * MM, location=Vector(centre) * MM)
    obj = bpy.context.object
    along(obj, axis)
    return finish(obj, name, mat, parent)


def again(first, name, centre, parent):
    """One more of a part that is there already: the same mesh, so the glTF holds it once."""
    obj = first.copy()
    obj.name, obj.parent = name, parent
    obj.location = Vector(centre) * MM
    bpy.context.collection.objects.link(obj)
    return obj


def torus(name, major, minor, centre, axis, mat, parent):
    bpy.ops.mesh.primitive_torus_add(major_segments=128, minor_segments=32, major_radius=major * MM, minor_radius=minor * MM, location=Vector(centre) * MM)
    obj = bpy.context.object
    along(obj, axis)
    return finish(obj, name, mat, parent)


def box(name, size, centre, mat, parent, axis=None, bevel=0.6):
    bpy.ops.mesh.primitive_cube_add(size=1, location=Vector(centre) * MM)
    obj = bpy.context.object
    obj.scale = Vector(size) * MM
    if axis is not None:
        along(obj, axis)
    if bevel:
        modifier = obj.modifiers.new("Edge", "BEVEL")
        modifier.width = bevel * MM
        modifier.segments = 3
    return finish(obj, name, mat, parent, smooth=bool(bevel))


def bar(name, start, end, width, thickness, mat, parent):
    """A flat bar from one point to another."""
    start, end = Vector(start), Vector(end)
    return box(name, (width, thickness, (end - start).length), (start + end) / 2, mat, parent, axis=end - start)


def sheet(name, outline, holes, thickness, mat, parent, bevel=0.5):
    """A flat sheet in the plane z = 0, from -thickness/2 to +thickness/2: an outline of points or one radius, with holes (each a list of points)."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.fill_mode = "2D", "BOTH"
    curve.extrude = (thickness / 2 - bevel) * MM
    curve.bevel_depth, curve.bevel_resolution = bevel * MM, 1
    for loop in [outline, *holes]:
        spline = curve.splines.new("POLY")
        spline.points.add(len(loop) - 1)
        spline.use_cyclic_u = True
        for point, (x, y) in zip(spline.points, loop):
            point.co = (x * MM, y * MM, 0, 1)
    made = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(made)
    mesh = bpy.data.meshes.new_from_object(made.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(made)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return finish(obj, name, mat, parent)


def circle(radius, centre=(0, 0), points=24):
    return [(centre[0] + radius * math.cos(2 * math.pi * i / points), centre[1] + radius * math.sin(2 * math.pi * i / points)) for i in range(points)]


def slot(centre, length, radius, turned=False, points=10):
    """A hole with round ends."""
    loop = [(length / 2 + radius * math.cos(a), radius * math.sin(a)) for a in (math.pi * (i / points - 0.5) for i in range(points + 1))]
    loop += [(-x, -y) for x, y in loop]
    return [(centre[0] + (y if turned else x), centre[1] + (x if turned else y)) for x, y in loop]


def node(name, centre, axis, parent):
    """An empty whose local z is the axis: what is put under it turns about it."""
    empty = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(empty)
    empty.location = Vector(centre) * MM
    along(empty, axis)
    empty.parent = parent
    return empty


def belt(name, a, b, ra, rb, width, thickness, mat, parent):
    """A belt round two pulleys whose axles lie along y; a and b are their middles."""
    a, b = Vector(a), Vector(b)
    span = b - a
    lean, distance = math.atan2(span.z, span.x), math.hypot(span.x, span.z)
    open_angle = math.acos((ra - rb) / distance)  # where the straight parts leave the pulleys, from the line a to b
    points = []
    for middle, radius, start, end in ((a, ra, open_angle, 2 * math.pi - open_angle), (b, rb, -open_angle, open_angle)):
        for i in range(25):
            t = lean + start + (end - start) * i / 24
            points.append((middle.x + radius * math.cos(t), middle.z + radius * math.sin(t), math.cos(t), math.sin(t)))
    vertices, faces, n = [], [], len(points)
    for x, z, nx, nz in points:
        for out, side in ((0, -1), (thickness, -1), (thickness, 1), (0, 1)):
            vertices.append(((x + nx * out) * MM, (a.y + side * width / 2) * MM, (z + nz * out) * MM))
    for i in range(n):
        for k in range(4):
            faces.append((4 * i + k, 4 * ((i + 1) % n) + k, 4 * ((i + 1) % n) + (k + 1) % 4, 4 * i + (k + 1) % 4))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return finish(obj, name, mat, parent)


# ---- the robot -----------------------------------------------------------------------------------------------


def build_robot(d):
    robot = bpy.data.objects.new("Robot", None)
    bpy.context.collection.objects.link(robot)

    steel = material("Steel", "#C9CED6", metallic=1.0, roughness=0.28)
    dark_metal = material("Dark metal", "#3B4048", metallic=1.0, roughness=0.45)
    aluminium = material("Aluminium", "#A9AFB8", metallic=1.0, roughness=0.5)
    rubber = material("Rubber", "#17191C", roughness=0.85)
    white = material("White plastic", "#EDEEF0", roughness=0.45)
    board = material("Board", "#22262B", roughness=0.6)
    pack = material("Battery pack", "#2C3037", roughness=0.7)
    part = material("Part", "#0E0F11", roughness=0.4)
    glass = clear("Clear plastic", "#DDE6EE", 0.22)

    x, y, z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    r, w = d["drive_wheel_radius"], d["drive_wheel_width"]
    plate_low, plate_top = d["plate_height"], d["plate_height"] + d["plate_thickness"]
    origin = Vector((0, 0, 0))

    # The body plate: flat, its four corners cut, with holes to save weight and to screw things on.
    length, width, cut = d["plate_half_length"], d["plate_half_width"], d["plate_corner_cut"]
    outline = [(-length, -width + cut), (-length + cut, -width), (length - cut, -width), (length, -width + cut),
               (length, width - cut), (length - cut, width), (-length + cut, width), (-length, width - cut)]
    holes = [slot((sx * (length - 14), 0), 70, 5, turned=True) for sx in (-1, 1)]
    holes += [slot((0, sy * (width - 14)), 70, 5) for sy in (-1, 1)]
    holes += [circle(4.5, (sx * (length - 23), sy * (width - 23))) for sx in (-1, 1) for sy in (-1, 1)]
    holes += [circle(2.2, (sx * 60, sy * 62), 16) for sx in (-1, 1) for sy in (-1, 1)]
    holes += [circle(9, (0, sy * 58)) for sy in (-1, 1)]
    plate = sheet("Body plate", outline, holes, d["plate_thickness"], aluminium, robot)
    plate.location = z * (plate_low + plate_top) / 2 * MM

    # The drive wheel: a tyre on a rim with five spokes, its axle across the robot.
    axle = z * r
    wheel = node("Drive wheel", axle, y, robot)
    tyre = w * 0.36
    ring = [(r - tyre) * 0.98, w]
    torus_like = sheet("Drive wheel tyre", circle(r, points=96), [circle(ring[0], points=96)], w, rubber, wheel, bevel=w * 0.22)
    torus_like.location = (0, 0, 0)
    windows = [circle(5.2, (13.5 * math.cos(2 * math.pi * i / 5), 13.5 * math.sin(2 * math.pi * i / 5))) for i in range(5)]
    sheet("Drive wheel rim", circle(ring[0], points=96), windows, w * 0.55, white, wheel)
    cylinder("Drive wheel hub", 5.5, w + 4, origin, z, dark_metal, wheel, vertices=32)

    # The fork: a flat bar on each side, from the axle to the plate. The belt runs on the side the pictures show (which side is not recorded).
    belt_side = -1
    for side in (-1, 1):
        offset = y * side * (w / 2 + 5 + (d["belt_width"] + 6 if side == belt_side else 0))
        bar(f"Fork {'left' if side > 0 else 'right'}", axle + offset - z * 7, z * plate_low + offset, 16, 3, aluminium, robot)
    cylinder("Axle", 3, w + 2 * 5 + d["belt_width"] + 14, axle + y * belt_side * (d["belt_width"] + 6) / 2, y, steel, robot, vertices=32)

    # The drive: a motor under the plate, behind the wheel; the white pulley on it; a belt down to the wheel's own pulley.
    belt_at = y * belt_side * (w / 2 + 4 + d["belt_width"] / 2)
    shaft = x * d["drive_motor_offset"] + z * d["drive_motor_height"]
    cylinder("Drive motor", d["drive_motor_radius"], d["drive_motor_length"], shaft + belt_at - y * belt_side * (d["belt_width"] / 2 + 4 + d["drive_motor_length"] / 2), y, dark_metal, robot, vertices=64)
    box("Drive motor mount", (34, 3, plate_low - shaft.z + 16), shaft + belt_at - y * belt_side * (d["belt_width"] / 2 + 2.5) + z * ((plate_low - shaft.z - 16) / 2), aluminium, robot, bevel=0.5)
    pulley = node("Drive pulley", shaft + belt_at, y, robot)
    rp, rw = d["drive_pulley_radius"], d["wheel_pulley_radius"]
    cylinder("Drive pulley body", rp, d["belt_width"] + 1, origin, z, white, pulley, vertices=48)
    for side in (-1, 1):
        cylinder("Drive pulley rim", rp + 3, 1.2, z * side * (d["belt_width"] / 2 + 1), z, white, pulley, vertices=48)
    cylinder("Drive pulley screw", 2.2, d["belt_width"] + 6, origin, z, steel, pulley, vertices=24)
    cylinder("Drive pulley mark", 1.3, d["belt_width"] + 4, x * rp * 0.72, z, part, pulley, vertices=16)
    for side in (-1, 1):
        cylinder("Wheel pulley rim", rw + 2.4, 1.2, z * (belt_at.y + side * (d["belt_width"] / 2 + 1)), z, white, wheel, vertices=64)
    cylinder("Wheel pulley body", rw, d["belt_width"] + 1, z * belt_at.y, z, white, wheel, vertices=64)
    belt("Belt", axle + belt_at, shaft + belt_at, rw, rp, d["belt_width"], 1.6, rubber, robot)

    # Two battery packs under the plate, across, one in front of the wheel and one behind (their place is assumed).
    for side in (-1, 1):
        centre = (side * (length - d["battery_width"] / 2 - 8), 0, plate_low - d["battery_height"] / 2 - 0.5)
        box(f"Battery pack {'front' if side > 0 else 'rear'}", (d["battery_width"], d["battery_length"], d["battery_height"]), centre, pack, robot, bevel=3)

    # The control board on top, in the opening of the V, on four posts, the sensor's chip at the sensor's height.
    board_top = d["sensor_height"] - 1
    half_x, half_y = d["board_width"] / 2, d["board_length"] / 2
    pcb = sheet("Control board", [(-half_x, -half_y), (half_x, -half_y), (half_x, half_y), (-half_x, half_y)],
                [circle(1.7, (sx * (half_x - 4), sy * (half_y - 4)), 16) for sx in (-1, 1) for sy in (-1, 1)], 1.6, board, robot, bevel=0.2)
    pcb.location = z * (board_top - 0.8) * MM
    # The posts stand outside the wheels' rims: near the plate's middle the V leaves no room for them.
    for sx in (-1, 1):
        for sy in (-1, 1):
            top = Vector((sx * (half_x - 4), sy * (half_y - 4), 0))
            cylinder("Board post", 2.4, board_top - 1.6 - plate_top, top + z * (plate_top + board_top - 1.6) / 2, z, white, robot, vertices=24)
            cylinder("Board screw", 2.8, 1.6, top + z * (board_top + 0.8), z, steel, robot, vertices=24)
    box("Sensor chip", (4, 4, 1), (4, 0, d["sensor_height"] - 0.5), part, robot, bevel=0)
    box("Processor", (12, 12, 1.4), (4, 20, board_top + 0.7), part, robot, bevel=0)
    box("Display", (15, 27, 3), (-10, -20, board_top + 1.5), part, robot, bevel=0.4)
    box("Display frame", (18, 30, 1.6), (-10, -20, board_top + 0.8), board, robot, bevel=0.3)
    for i in range(3):
        box("Connector", (7, 10, 6), (-half_x + 6, 8 + 13 * i, board_top + 3), white, robot, bevel=0.4)

    # The two reaction wheels: clear discs at the same height, each leaning 30 degrees from vertical, a V: bottoms together, tops apart.
    tilt = math.radians(d["reaction_wheel_tilt"])
    rr, rw = d["reaction_wheel_radius"], d["reaction_wheel_width"]
    for name, side in (("A", -1), ("B", 1)):
        hub = x * side * d["reaction_wheel_offset"] + z * d["reaction_wheel_height"]
        outward = Vector((side * math.cos(tilt), 0, -math.sin(tilt)))  # away from the middle and down: where the motor is
        # Local z points inwards and up, so that a positive reading is a positive turn about it, for both wheels. That follows from the plant model's signs
        # (docs/research/data-pack/model: A - B pushes the body to its left, A + B turns it to its right), and only a V with A behind gives both.
        turning = node(f"Reaction wheel {name}", hub, -outward, robot)
        holes = [circle(rr * 0.17, (rr * 0.56 * math.cos(2 * math.pi * (i + 0.5) / 6), rr * 0.56 * math.sin(2 * math.pi * (i + 0.5) / 6)), 40) for i in range(6)]
        sheet(f"Reaction wheel {name} disc", circle(rr, points=128), holes, rw, glass, turning, bevel=0.6)
        cylinder(f"Reaction wheel {name} hub", rr * 0.16, rw + 5, origin, z, dark_metal, turning, vertices=48)
        marks = node(f"Reaction wheel {name} marks", origin, z, turning)
        bolt = None
        for i in range(12):  # the weight: steel bolts through the rim
            a = 2 * math.pi * (i + 0.5) / 12
            at = (rr * 0.88 * math.cos(a), rr * 0.88 * math.sin(a), 0)
            bolt = again(bolt, f"Rim bolt {name}", at, marks) if bolt else cylinder(f"Rim bolt {name}", 3.4, rw + 5, at, z, steel, marks, vertices=20)
        for i in range(3):  # the hub's screws
            a = 2 * math.pi * (i + 0.5) / 3
            cylinder(f"Hub screw {name}", 1.5, rw + 7, (rr * 0.1 * math.cos(a), rr * 0.1 * math.sin(a), 0), z, steel, marks, vertices=16)
        # Two strips of tape from hub to rim, one white and one black: they show which way a clear wheel turns, on a dark and on a light ground.
        for word, colour, sign in (("White", white, 1), ("Black", rubber, -1)):
            strip = [(rr * sign * u, v) for u, v in ((0.2, -3.2), (0.97, -3.2), (0.97, 3.2), (0.2, 3.2))]
            sheet(f"{word} mark {name}", strip, [], rw + 1, colour, marks, bevel=0.1)

        cylinder(f"Motor {name}", d["motor_radius"], d["motor_length"], hub + outward * (rw / 2 + 4 + d["motor_length"] / 2), outward, dark_metal, robot, vertices=96)
        cylinder(f"Motor cap {name}", d["motor_radius"] * 0.8, 3, hub + outward * (rw / 2 + 5 + d["motor_length"] + 1), outward, aluminium, robot, vertices=64)
        # An arm on each side of the motor, from its back down to the plate.
        back = hub + outward * (rw / 2 + 4 + d["motor_length"] * 0.7)
        for sy in (-1, 1):
            bar(f"Motor arm {name}", Vector((side * (length - 12), sy * 26, plate_top)), back + y * sy * (d["motor_radius"] + 1), 14, 3, aluminium, robot)

    return robot


SPINS = {"Reaction wheel A": 9, "Reaction wheel B": 7, "Drive wheel": 1, "Drive pulley": 2}


# ---- the three axes, for the picture that explains -----------------------------------------------------------


def lean_drawn(lean):
    """As the app draws it (LeanDrawing): small leans four times larger."""
    return lean * 4 if lean <= 10 else max(40.0, lean)


def arrow(name, centre, start, positive, radius, sweep, mat, parent, thickness=2.4):
    """An arc about centre from the direction start towards positive, sweep degrees long, with a head."""
    steps = max(8, int(abs(sweep) / 3))
    points = []
    for i in range(steps + 1):
        a = math.radians(sweep * i / steps)
        points.append((Vector(centre) + (Vector(start) * math.cos(a) + Vector(positive) * math.sin(a)) * radius) * MM)
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = thickness * MM
    curve.bevel_resolution = 6
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, position in zip(spline.points, points):
        point.co = (*position, 1)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    obj.parent = parent

    direction = (points[-1] - points[-2]).normalized()
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=thickness * 2.6 * MM, radius2=0, depth=thickness * 6 * MM, location=points[-1] + direction * thickness * 2.4 * MM)
    head = bpy.context.object
    along(head, direction)
    finish(head, name + " head", mat, parent)
    return obj


def build_axes(d, parent, light_page=False):
    roll, pitch, yaw, ink = (ROLL_LIGHT, PITCH_LIGHT, YAW_LIGHT, INK_LIGHT) if light_page else (ROLL, PITCH, YAW, INK)
    m_roll, m_pitch, m_yaw = (flat_colour(n, c) for n, c in (("Sideways", roll), ("Front to back", pitch), ("Turning", yaw)))
    m_ink = flat_colour("Plumb", ink)
    x, y, z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    floor_radius = 176

    # On the floor: the two directions it can fall in, and the rings at 2, 5 and 8 degrees (drawn as the app draws them).
    box("Sideways line", (1.6, floor_radius * 2, 0.6), (0, 0, 0.4), m_roll, parent, bevel=0)
    box("Front to back line", (floor_radius * 2, 1.6, 0.6), (0, 0, 0.4), m_pitch, parent, bevel=0)
    for lean in (2, 5, 8):
        torus(f"Ring {lean}", d["weight_height"] * math.sin(math.radians(lean_drawn(lean))), 0.5, (0, 0, 0.4), z, m_ink, parent)

    # True vertical through the point it stands on.
    top = 316
    cylinder("Plumb line", 0.7, top, z * top / 2, z, m_ink, parent, vertices=16)

    # What the motors do: round the drive wheel, across the two reaction wheels, above the robot.
    side = -y * (d["drive_wheel_width"] / 2 + 8)
    arrow("Front to back arrow", z * d["drive_wheel_radius"] + side, z, x, d["drive_wheel_radius"] + 15, 75, m_pitch, parent)
    arrow("Sideways arrow", z * d["reaction_wheel_height"], z, -y, d["reaction_wheel_radius"] + 13, 75, m_roll, parent)
    # Most of a circle, so that it reads as "round the upright"; it ends on the side the picture is seen from.
    behind = Vector((math.cos(AZIMUTH + math.radians(100)), math.sin(AZIMUTH + math.radians(100)), 0))
    arrow("Turning arrow", z * (d["reaction_wheel_height"] + d["reaction_wheel_radius"] + 18), behind, z.cross(behind), 54, 250, m_yaw, parent)


# ---- stage, light, camera ------------------------------------------------------------------------------------


def build_stage(ground_colour, floor=True, light=1.0, world_strength=1.0):
    # Without a floor the robot stands on nothing: for pictures the app lays on its own page.
    # (A floor that only catches shadows also catches where the lamps do not reach, as one large dark patch.)
    if floor:
        bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))  # large enough that no edge of it is ever in the picture
        bpy.context.object.name = "Floor"
        bpy.context.object.data.materials.append(material("Floor", ground_colour, roughness=0.7))

    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = linear(ground_colour)
    background.inputs["Strength"].default_value = world_strength
    bpy.context.scene.world = world

    def area(name, location, power, size, colour=(1, 1, 1)):
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.size, data.color = power, size, colour
        light = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(light)
        light.location = location
        light.rotation_mode = "QUATERNION"
        light.rotation_quaternion = Vector((0, 0, -1)).rotation_difference((Vector((0, 0, 0.12)) - Vector(location)).normalized())
        return light

    # Lit from the upper left of the picture, with a soft fill and a light from behind for the edges.
    area("Key", (0.25, -0.75, 0.85), 11 * light, 0.7)
    area("Fill", (0.9, 0.35, 0.35), 2.5 * light, 1.0, (0.85, 0.9, 1.0))
    area("Rim", (-0.7, 0.55, 0.6), 9 * light, 0.5)
    return floor


def build_camera(distance=1.06, lens=70, target_height=0.134):
    target = bpy.data.objects.new("Camera target", None)
    bpy.context.collection.objects.link(target)
    target.location = (0, 0, target_height)
    data = bpy.data.cameras.new("Camera")
    data.lens = lens
    camera = bpy.data.objects.new("Camera", data)
    bpy.context.collection.objects.link(camera)
    camera.parent = target
    camera.location = Vector((math.cos(ELEVATION) * math.cos(AZIMUTH), math.cos(ELEVATION) * math.sin(AZIMUTH), math.sin(ELEVATION))) * distance
    constraint = camera.constraints.new("TRACK_TO")
    constraint.target = target
    constraint.track_axis, constraint.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    bpy.context.scene.camera = camera
    return target


def graphics_card():
    """Switches on the first kind of graphics card that Cycles can use, OptiX first. False: none, or --cpu."""
    if PROCESSOR_ONLY:
        return False
    preferences = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            preferences.compute_device_type = kind
        except TypeError:
            continue
        preferences.get_devices()
        found = [device for device in preferences.devices if device.type == kind]
        if found:
            for device in preferences.devices:
                device.use = device.type == kind
            print("RENDERS WITH", kind)  # the kind only: which card is nobody's business in a log
            return True
    return False


def spin(turns, frames):
    """Whole turns of each wheel over the frames, so that the animation closes; the camera's shutter smears what is fast."""
    for name, count in SPINS.items():
        obj = bpy.data.objects[name]
        rest = obj.rotation_quaternion.copy()
        step = 2 * math.pi * count * turns / frames
        for frame in range(-1, frames + 2):
            obj.rotation_quaternion = rest @ Quaternion((0, 0, 1), step * frame)
            obj.keyframe_insert("rotation_quaternion", frame=frame)
    bpy.context.scene.render.use_motion_blur = True
    bpy.context.scene.render.motion_blur_shutter = 0.5


def setup_render(width, height, samples, transparent=False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.device = "GPU" if graphics_card() else "CPU"
    scene.cycles.transparent_max_bounces = 24
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = width, height, 100
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.image_settings.compression = 90
    # Nothing about the day or the machine goes into the pictures (finish_pictures.py removes what is left).
    for name in dir(scene.render):
        if name.startswith("use_stamp"):
            setattr(scene.render, name, False)
    try:  # the brand's colours as they are, not through a film look
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
    except TypeError:
        pass


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("WROTE", os.path.relpath(path, HERE))


def new_scene(d, ground, axes=False, light_page=False, floor=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    robot = build_robot(d)
    if axes:
        build_axes(d, robot, light_page)
    # A light page reflects much more light back: less from the lamps, or the metal washes out.
    on_light = ground == GROUND_LIGHT
    build_stage(ground, floor, light=0.42 if on_light else 1.0, world_strength=0.75 if on_light else 1.0)
    return robot, build_camera() if axes else build_camera(distance=0.95, target_height=0.131)


def ancestors(obj):
    while obj.parent:
        obj = obj.parent
        yield obj


# ---- what to make --------------------------------------------------------------------------------------------


def main():
    what, quick = arguments()
    d, assumed = dimensions()
    print("ASSUMED, not measured:", ", ".join(assumed))
    renders, export = os.path.join(HERE, "renders"), os.path.join(HERE, "export")
    os.makedirs(renders, exist_ok=True)
    os.makedirs(export, exist_ok=True)
    samples = 48 if quick else 512
    size = (800, 600) if quick else (1600, 1200)

    if "hero" in what:
        for name, ground in (("dark", GROUND_DARK), ("light", GROUND_LIGHT)):
            new_scene(d, ground)
            setup_render(*size, samples)
            render(os.path.join(renders, f"robot-hero-{name}.png"))

    if "axes" in what:
        for name, ground, light_page in (("dark", GROUND_DARK, False), ("light", GROUND_LIGHT, True)):
            new_scene(d, ground, axes=True, light_page=light_page)
            setup_render(*size, samples)
            render(os.path.join(renders, f"robot-axes-{name}.png"))

    if "turntable" in what:
        frames = 24 if quick else 120
        # The robot turns on its wheel's point; the camera, the lamps and the floor stay, as on a real turntable. The wheels spin meanwhile.
        robot, _ = new_scene(d, GROUND_DARK)
        setup_render(*((360, 360) if quick else (720, 720)), 32 if quick else 160)
        spin(3, frames)
        for frame in range(-1, frames + 2):
            robot.rotation_euler = (0, 0, 2 * math.pi * frame / frames)
            robot.keyframe_insert("rotation_euler", frame=frame)
        folder = os.path.join(renders, "turntable")
        for old in os.listdir(folder) if os.path.isdir(folder) else ():
            os.remove(os.path.join(folder, old))  # frames of the last run, never committed
        for frame in range(frames):
            bpy.context.scene.frame_set(frame)
            render(os.path.join(folder, f"frame-{frame:03d}.png"))

    if "app" in what:
        # For the app's first screen and its About: the robot alone on nothing, lit as on its page.
        for name, ground in (("dark", GROUND_DARK), ("light", GROUND_LIGHT)):
            new_scene(d, ground, floor=False)
            setup_render(*((400, 400) if quick else (800, 800)), samples, transparent=True)
            render(os.path.join(export, "app", f"robot-{name}.png"))

    if "glb" in what:
        robot, _ = new_scene(d, GROUND_DARK)
        bpy.ops.object.select_all(action="DESELECT")
        for obj in bpy.data.objects:
            if obj is robot or robot in ancestors(obj):
                obj.select_set(True)
        path = os.path.join(export, "robot.glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_animations=False)
        print("WROTE", os.path.relpath(path, HERE))


if __name__ == "__main__":
    main()
