"""Builds the robot in Blender from model/dimensions.json and renders it. Our own artwork, built in code: nothing is traced or copied.

    blender --background --python model/build_robot.py -- [--what hero,axes,turntable,app,glb,preview] [--frames 60-119] [--quick] [--cpu]

The turntable's frames can be made in parts at the same time: --frames takes the first and the last one of a part (0 to 119).
Everything comes from dimensions.json (millimetres; "measured: false" = assumed). Change a value there, run this
again, and every picture follows; the app's drawing uses the same numbers (a test compares them).
Cycles renders on the graphics card (OptiX) where there is one, else on the processor.

What the pictures show and what they do not:
- the layout is the robot's, WITHOUT the shrouds it runs with: two upright aluminium plates side by side with cut corners,
  the drive wheel between them at the bottom, driven by a belt from a white pulley; two clear reaction wheels, each on
  three arms like a Y, leaning like a roof (tops together) through both plates, a motor at each hub; the control board
  on top. Photographs of the robot and its outline drawing were looked at for shape and proportion; nothing was traced
  or copied, and every size but the measured ones is an estimate (dimensions.json says which);
- the control board is at the BACK (the owner, 2026-12-22): forward is the opposite end, and the belt is on the robot's left.
  Reaction wheel A is in front, B behind;
- it is plain on purpose, and what nobody measured is assumed: how the parts are held, what is on the board;
- the robot has no colour of its own. Colour is kept for the three axes: sideways blue, front to back violet,
  turning teal (docs/design/BRAND.md).
Body frame: x forward, y to the robot's left, z up; the origin is the point where the drive wheel touches the floor.

What turns is a node of its own, its local z the axle: "Reaction wheel A", "Reaction wheel B", "Drive wheel", "Drive
pulley". Under each reaction wheel "... marks" holds what shows that it turns (its three arms, the tape, the screws), so that a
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

# The view of the app's own drawing (RobotScene): from the front left, the belt's side, a little above.
AZIMUTH, ELEVATION = math.radians(38), math.radians(17)

# Brand colours (docs/design/BRAND.md), as sRGB hex.
GROUND_DARK, GROUND_LIGHT = "#1D2026", "#E9EBEF"
ROLL, PITCH, YAW, INK = "#7CCBFF", "#9B7CFF", "#2FD5C0", "#F2F2F2"
ROLL_LIGHT, PITCH_LIGHT, YAW_LIGHT, INK_LIGHT = "#0B6BD3", "#4A1FA8", "#00766C", "#1B1B1B"


def arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    what = "hero,axes,turntable,app,glb,preview"
    quick = "--quick" in argv
    if "--cpu" in argv:
        globals()["PROCESSOR_ONLY"] = True
    if "--what" in argv:
        what = argv[argv.index("--what") + 1]
    part = tuple(map(int, argv[argv.index("--frames") + 1].split("-"))) if "--frames" in argv else None
    return set(what.split(",")), quick, part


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


def cylinder(name, radius, depth, centre, axis, mat, parent, vertices=96, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius * MM, depth=depth * MM, location=Vector(centre) * MM)
    obj = bpy.context.object
    along(obj, axis)
    if bevel:  # rounded rims
        modifier = obj.modifiers.new("Edge", "BEVEL")
        modifier.width, modifier.segments, modifier.limit_method, modifier.angle_limit = bevel * MM, 4, "ANGLE", math.radians(60)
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


def lathe(name, profile, mat, parent, steps=96):
    """A shape turned about its own z: the profile is a closed loop of (radius, height) points."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(profile, profile[1:] + profile[:1]))
    if area > 0:  # the faces look outwards when the loop runs clockwise
        profile = profile[::-1]
    count = len(profile)
    turn = [(math.cos(2 * math.pi * s / steps), math.sin(2 * math.pi * s / steps)) for s in range(steps)]
    points = [(radius * MM * c, radius * MM * n, height * MM) for c, n in turn for radius, height in profile]
    faces = [(s * count + i, s * count + (i + 1) % count, ((s + 1) % steps) * count + (i + 1) % count, ((s + 1) % steps) * count + i)
             for s in range(steps) for i in range(count)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return finish(obj, name, mat, parent)


def tyre_crown(outer, rim, half, height):
    """How far out a tyre's surface is at a height across it: round over the top, widest a third of the way up from the rim."""
    widest = rim + (outer - rim) * 0.35
    return widest + (outer - widest) * math.sqrt(max(0.0, 1 - (height / half) ** 2))


def tyre_profile(outer, rim, width):
    """The section of a small bicycle tyre: round, on a rim narrower than itself, with a low rib round the middle."""
    half, seat = width / 2, width / 2 - 1.6
    widest = rim + (outer - rim) * 0.35
    rib, proud = 1.3, 0.5
    profile = []
    heights = [half * math.sin(math.radians(t)) for t in range(-90, 91, 6)]
    for h in heights:  # over the top, from one side to the other
        if abs(h) < rib:
            continue
        if h > 0 and profile and profile[-1][1] < 0:  # the rib, with a step at each side
            profile += [(tyre_crown(outer, rim, half, -rib), -rib), (outer + proud, -rib), (outer + proud, rib), (tyre_crown(outer, rim, half, rib), rib)]
        profile.append((tyre_crown(outer, rim, half, h), h))
    for i in range(1, 7):  # the side wall, in to the rim
        u = i / 6
        profile.append((widest - (widest - rim) * u, seat + (half - seat) * math.cos(u * math.pi / 2)))
    profile += [(rim - 1.5, seat - 0.8), (rim - 1.5, -seat + 0.8)]  # the part inside the rim
    for i in range(6, 0, -1):
        u = i / 6
        profile.append((widest - (widest - rim) * u, -seat - (half - seat) * math.cos(u * math.pi / 2)))
    return profile


def tread(name, outer, rim, width, mat, parent, blocks=44):
    """A light tread: low blocks on each shoulder, one side half a step after the other, a groove between each two."""
    half = width / 2
    points, faces = [], []
    step = 2 * math.pi / blocks
    for side in (-1, 1):
        for n in range(blocks):
            middle = n * step + (step / 2 if side > 0 else 0)
            rings = []
            for k in range(6):
                h = side * (2.1 + (half - 3.4) * k / 5)
                top, slant = tyre_crown(outer, rim, half, h) + 0.5, 0.12 * k / 5  # the blocks lean a little, like a tyre's
                rings.append((h, top, middle + slant * side - step * 0.31, middle + slant * side + step * 0.31))
            first = len(points)
            for h, top, start, end in rings:
                for radius, angle in ((top, start), (top, end), (top - 1.0, end), (top - 1.0, start)):
                    points.append((radius * MM * math.cos(angle), radius * MM * math.sin(angle), h * MM))
            for k in range(5):
                a, b = first + 4 * k, first + 4 * (k + 1)
                faces += [(a + i, a + (i + 1) % 4, b + (i + 1) % 4, b + i) for i in range(4)]
            faces += [(first + 3, first + 2, first + 1, first), tuple(first + 20 + i for i in range(4))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.select_set(False)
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


def plate_outline(d):
    """One side plate seen from the side (x forward, z up): the lower corners and the upper front corner cut, a step at the upper rear for the board."""
    length, low, top = d["plate_half_length"], d["plate_bottom"], d["plate_top"]
    cut, foot, rise = d["plate_corner_cut"], d["plate_foot_cut_length"], d["plate_foot_cut_height"]
    step, depth = d["plate_notch_length"], d["plate_notch_depth"]
    return [(length - foot, low), (-length + foot, low), (-length, low + rise), (-length, top - depth), (-length + step, top - depth),
            (-length + step, top), (length - cut, top), (length, top - cut), (length, low + rise)]


def wheel_opening(d, side):
    """The opening in a side plate for one reaction wheel: a slot the disc passes through, and beside it the window its motor sits in."""
    tilt = math.radians(d["reaction_wheel_tilt"])
    hub = (side * d["reaction_wheel_offset"], d["reaction_wheel_height"])
    along_disc, outward = (-side * math.sin(tilt), math.cos(tilt)), (side * math.cos(tilt), math.sin(tilt))
    half = math.sqrt(d["reaction_wheel_radius"] ** 2 - (d["plate_half_gap"] - d["plate_thickness"] / 2) ** 2) + 3
    slot_half, window_half = d["reaction_wheel_width"] / 2 + 2, d["motor_radius"] - 3
    window_far = d["reaction_wheel_width"] / 2 + 2 + d["motor_length"] + 2
    shape = [(-half, -slot_half), (half, -slot_half), (half, slot_half), (window_half, slot_half), (window_half, window_far),
             (-window_half, window_far), (-window_half, slot_half), (-half, slot_half)]
    return [(hub[0] + u * along_disc[0] + v * outward[0], hub[1] + u * along_disc[1] + v * outward[1]) for u, v in shape]


def build_robot(d):
    robot = bpy.data.objects.new("Robot", None)
    bpy.context.collection.objects.link(robot)

    steel = material("Steel", "#C9CED6", metallic=1.0, roughness=0.28)
    dark_metal = material("Dark metal", "#3B4048", metallic=1.0, roughness=0.45)
    aluminium = material("Aluminium", "#C6CBD2", metallic=0.8, roughness=0.5)
    brass = material("Brass", "#B89A56", metallic=1.0, roughness=0.4)
    rubber = material("Rubber", "#17191C", roughness=0.85)
    grey = material("Grey plastic", "#8D939B", roughness=0.55)
    white = material("White plastic", "#EDEEF0", roughness=0.45)
    board = material("Board", "#22262B", roughness=0.6)
    pack = material("Battery pack", "#70767E", roughness=0.6)
    part = material("Part", "#0E0F11", roughness=0.4)
    glass = clear("Clear plastic", "#9DB6C9", 0.42)
    edge = material("Cut edge", "#7C95A8", roughness=0.5)  # the cut edge of clear plastic is frosted: neither light nor dark, so it shows on both grounds

    x, y, z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    r, w = d["drive_wheel_radius"], d["drive_wheel_width"]
    gap, thick = d["plate_half_gap"], d["plate_thickness"]
    low, top, length = d["plate_bottom"], d["plate_top"], d["plate_half_length"]
    outside = gap + thick / 2  # the outer face of a side plate
    origin = Vector((0, 0, 0))

    # The body: two upright aluminium plates side by side, the wheel between them at the bottom. Each has two openings, like a roof, for the reaction wheels.
    outline, openings = plate_outline(d), [wheel_opening(d, side) for side in (1, -1)]
    for name, side in (("left", 1), ("right", -1)):
        plate = sheet(f"Side plate {name}", outline, openings, thick, aluminium, robot)
        plate.rotation_euler = (math.pi / 2, 0, 0)  # the sheet's own y becomes up
        plate.location = y * side * gap * MM

    # Spacers hold the two plates apart; a screw head on each side.
    spacers = [(length - 11, low + 39), (-length + 11, low + 39), (length - 9, top - 29), (-length + d["plate_notch_length"] + 8, top - 7), (-length + 9, top - d["plate_notch_depth"] - 9)]
    for px, pz in spacers:
        cylinder("Spacer", 2.6, 2 * gap - thick, (px, 0, pz), y, brass, robot, vertices=6)
        for side in (-1, 1):
            cylinder("Screw head", 3.0, 1.4, (px, side * (outside + 0.7), pz), y, steel, robot, vertices=24)

    # The drive wheel between the plates, like a small bicycle wheel: a narrow black tyre, round in section, with a light tread; a grey rim
    # whose edges show beside the tyre; a disc with five holes from the rim to the hub, which shows that it turns. Its axle lies across the robot.
    axle = z * r
    wheel = node("Drive wheel", axle, y, robot)
    rim = d["drive_rim_radius"]
    lathe("Drive wheel tyre", tyre_profile(r - 0.5, rim, w), rubber, wheel)  # the rib round the middle stands 0.5 higher: 66 mm across, as measured
    tread("Drive wheel tread", r - 0.5, rim, w, rubber, wheel)
    lip = w / 2 - 1.2  # the rim is narrower than the tyre, as on a bicycle
    lathe("Drive wheel rim", [(rim + 1.0, lip), (rim + 1.0, lip - 1.2), (rim - 1.6, lip - 2.2), (rim - 1.6, -lip + 2.2), (rim + 1.0, -lip + 1.2), (rim + 1.0, -lip),
                              (rim - 4.2, -lip), (rim - 5.0, -lip + 1.4), (rim - 5.0, lip - 1.4), (rim - 4.2, lip)], grey, wheel)
    holes = [circle(4.3, ((rim - 10.5) * math.cos(2 * math.pi * i / 5), (rim - 10.5) * math.sin(2 * math.pi * i / 5)), points=24) for i in range(5)]
    sheet("Drive wheel disc", circle(rim - 4.6, points=64), holes, 4.0, grey, wheel)
    cylinder("Drive wheel hub", 6.5, w + 1.2, origin, z, grey, wheel, vertices=48, bevel=0.8)
    cylinder("Axle", 3, 2 * outside + d["belt_width"] + 10, axle + y * (d["belt_width"] + 10) / 2, y, steel, robot, vertices=32)

    # The drive, on the robot's left (with the board at the back the belt is there): the motor between the plates under the roof of the two wheels, a small pulley on it,
    # a toothed belt down to the white pulley on the wheel's axle.
    belt_at = y * (outside + 2.5 + d["belt_width"] / 2)
    shaft = x * d["drive_motor_offset"] + z * d["drive_motor_height"]
    cylinder("Drive motor", d["drive_motor_radius"], d["drive_motor_length"], shaft, y, dark_metal, robot, vertices=64)
    cylinder("Drive motor board", d["drive_motor_radius"] + 1, 2, shaft - y * (outside + 1), y, board, robot, vertices=64)
    cylinder("Drive motor cap", 6, 5, shaft - y * (outside + 3.5), y, part, robot, vertices=32)
    cylinder("Drive shaft", 2.5, outside + 2.5 + d["belt_width"] + 3, shaft + y * (outside + 2.5 + d["belt_width"] + 3) / 2, y, steel, robot, vertices=24)
    pulley = node("Drive pulley", shaft + belt_at, y, robot)
    rp, rw = d["drive_pulley_radius"], d["wheel_pulley_radius"]
    cylinder("Drive pulley body", rp, d["belt_width"] + 1, origin, z, aluminium, pulley, vertices=48)
    for side in (-1, 1):
        cylinder("Drive pulley rim", rp + 2.4, 1.2, z * side * (d["belt_width"] / 2 + 1), z, aluminium, pulley, vertices=48)
    cylinder("Drive pulley mark", 1.3, d["belt_width"] + 4, x * rp * 0.6, z, part, pulley, vertices=16)
    for side in (-1, 1):
        cylinder("Wheel pulley rim", rw + 2.4, 1.2, z * (belt_at.y + side * (d["belt_width"] / 2 + 1)), z, white, wheel, vertices=64)
    cylinder("Wheel pulley body", rw, d["belt_width"] + 1, z * belt_at.y, z, white, wheel, vertices=64)
    cylinder("Wheel pulley mark", 1.6, d["belt_width"] + 4, x * rw * 0.62 + z * belt_at.y, z, part, wheel, vertices=16)
    belt("Belt", axle + belt_at, shaft + belt_at, rw, rp, d["belt_width"], 1.6, rubber, robot)

    # The battery between the plates, at the top in front of the board.
    box("Battery pack", (d["battery_length"], d["battery_width"], d["battery_height"]),
        (length - 15 - d["battery_length"] / 2, 0, top - 7 - d["battery_height"] / 2), pack, robot, bevel=3)

    # The control board on top, in the step at the back of the plates: two boards one above the other, the sensor's chip at the sensor's height.
    board_top = d["sensor_height"] - 1
    half_x, half_y = d["board_width"] / 2, d["board_length"] / 2
    middle = -length + d["plate_notch_length"] / 2
    seat = top - d["plate_notch_depth"]
    corners = [(sx * (half_x - 4), sy * (half_y - 4)) for sx in (-1, 1) for sy in (-1, 1)]
    for name, height in (("Control board", board_top), ("Lower board", board_top - 13)):
        pcb = sheet(name, [(-half_x, -half_y), (half_x, -half_y), (half_x, half_y), (-half_x, half_y)], [], 1.6, board, robot, bevel=0.2)
        pcb.location = Vector((middle, 0, height - 0.8)) * MM
    for sx, sy in corners:
        cylinder("Board post", 2.2, 13 - 1.6, (middle + sx, sy, board_top - 1.6 - (13 - 1.6) / 2), z, brass, robot, vertices=6)
    for sx in (-1, 1):
        for sy in (-1, 1):  # the lower board stands on the plates' edges
            cylinder("Board foot", 2.2, board_top - 13 - 1.6 - seat, (middle + sx * (half_x - 6), sy * gap, (board_top - 13 - 1.6 + seat) / 2), z, brass, robot, vertices=6)
    for sy in (-1, 1):  # the rows of pins that join the two boards
        box("Pin row", (half_x * 2 - 14, 2.6, 13 - 1.6), (middle, sy * (half_y - 3.5), board_top - 1.6 - (13 - 1.6) / 2), part, robot, bevel=0.3)
    box("Sensor chip", (4, 4, 1), (middle + 6, 8, d["sensor_height"] - 0.5), part, robot, bevel=0)
    box("Processor", (11, 11, 1.4), (middle - 2, -6, board_top + 0.7), part, robot, bevel=0)
    box("Display frame", (17, 27, 1.6), (middle - 12, 0, board_top + 6.8), board, robot, bevel=0.3)
    box("Display", (13, 25, 1.6), (middle - 13, 0, board_top + 8.2), part, robot, bevel=0.3)
    for sy in (-1, 1):
        cylinder("Display post", 1.4, 6, (middle - 5, sy * 11.5, board_top + 3), z, brass, robot, vertices=6)
        box("Button", (5, 5, 3.4), (middle + 17, sy * 4.5 - 12, board_top + 1.7), steel, robot, bevel=0.4)

    # The two reaction wheels: clear discs, each with three arms like a Y, leaning 30 degrees from vertical like a roof: tops together, bottoms apart,
    # one in front of the drive wheel and one behind it. Each passes through both plates; its motor sits at its hub, between the plates. A is in front.
    tilt = math.radians(d["reaction_wheel_tilt"])
    rr, wide = d["reaction_wheel_radius"], d["reaction_wheel_width"]
    rim, boss, arm = rr * 0.2, rr * 0.25, rr * 0.15  # the rim's width, the middle's radius, an arm's width
    for name, side in (("A", 1), ("B", -1)):
        hub = x * side * d["reaction_wheel_offset"] + z * d["reaction_wheel_height"]
        outward = Vector((side * math.cos(tilt), 0, math.sin(tilt)))  # away from the middle and up: where the motor is
        # Local z points outwards and up, so that a positive reading is a positive turn about it, for both wheels. That follows from the plant model's signs
        # (docs/research/data-pack/model: A - B pushes the body to its left, A + B turns it to its right), and with the roof seen on bench day 6 that puts A in front.
        turning = node(f"Reaction wheel {name}", hub, outward, robot)
        # What looks the same at every angle is the disc; what shows the turning (arms, tape, screws) is under "marks", so that a viewer can smear it when the wheel is fast.
        sheet(f"Reaction wheel {name} rim", circle(rr - 0.6, points=128), [circle(rr - rim, points=128)], wide, glass, turning, bevel=0.6)
        sheet(f"Reaction wheel {name} middle", circle(boss, points=64), [circle(4, points=32)], wide, glass, turning, bevel=0.6)
        for at in (rr - 0.3, rr - rim):  # the rim's two cut edges
            sheet(f"Reaction wheel {name} edge", circle(at + 0.45, points=128), [circle(at - 0.45, points=128)], wide + 0.3, edge, turning, bevel=0.1)
        cylinder(f"Reaction wheel {name} hub", rr * 0.17, wide + 5, origin, z, dark_metal, turning, vertices=48)
        marks = node(f"Reaction wheel {name} marks", origin, z, turning)
        down = 0 if side > 0 else math.pi  # the node's own x runs down the front wheel's slope and up the rear one's
        for i in range(3):  # like a Y while it rests: one arm down, two up
            a = down + 2 * math.pi * i / 3
            strip = [(boss - 1, -arm / 2), (rr - rim + 1, -arm / 2), (rr - rim + 1, arm / 2), (boss - 1, arm / 2)]
            spoke = sheet(f"Reaction wheel {name} arm", strip, [], wide - 1.6, glass, marks, bevel=0.5)
            spoke.rotation_euler = (0, 0, a)
            cylinder(f"Hub screw {name}", 1.5, wide + 7, (rr * 0.105 * math.cos(a + math.pi / 3), rr * 0.105 * math.sin(a + math.pi / 3), 0), z, steel, marks, vertices=16)
        # One arm carries a strip of tape, half white and half black: it shows which way a clear wheel turns, on a dark and on a light ground.
        for word, colour, sign in (("White", white, 1), ("Black", rubber, -1)):
            near, far = boss + 2, rr - rim - 2
            strip = [(near, 0), (far, 0), (far, sign * arm * 0.42), (near, sign * arm * 0.42)]
            tape = sheet(f"{word} mark {name}", strip, [], wide + 0.4, colour, marks, bevel=0.1)
            tape.rotation_euler = (0, 0, down)

        start = wide / 2 + 2
        cylinder(f"Motor {name}", d["motor_radius"], d["motor_length"], hub + outward * (start + d["motor_length"] / 2), outward, steel, robot, vertices=96, bevel=1)
        cylinder(f"Motor end {name}", d["motor_radius"] * 0.9, 4, hub + outward * (start + d["motor_length"] + 2), outward, dark_metal, robot, vertices=64)

    return robot

# Turns of each part for one of the turntable's three rounds of spinning. Both reaction wheels turn the way they did while the real robot stood
# (both readings below zero, 120 s run of 2026-12-20), slower than there (about nine turns a second) so that the way they turn can be seen.
SPINS = {"Reaction wheel A": -4, "Reaction wheel B": -5, "Drive wheel": 1, "Drive pulley": 2}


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
    floor_radius = 124

    # On the floor: the two directions it can fall in, and the rings at 2, 5 and 8 degrees (drawn as the app draws them).
    box("Sideways line", (1.6, floor_radius * 2, 0.6), (0, 0, 0.4), m_roll, parent, bevel=0)
    box("Front to back line", (floor_radius * 2, 1.6, 0.6), (0, 0, 0.4), m_pitch, parent, bevel=0)
    for lean in (2, 5, 8):
        torus(f"Ring {lean}", d["weight_height"] * math.sin(math.radians(lean_drawn(lean))), 0.5, (0, 0, 0.4), z, m_ink, parent)

    # True vertical through the point it stands on.
    top = d["plate_top"] + 59
    cylinder("Plumb line", 0.7, top, z * top / 2, z, m_ink, parent, vertices=16)

    # What the motors do: round the drive wheel, across the two reaction wheels, above the robot.
    side = y * (d["plate_half_gap"] + 26)  # outside the belt
    arrow("Front to back arrow", z * d["drive_wheel_radius"] + side, z, x, d["drive_wheel_radius"] + 15, 75, m_pitch, parent)
    arrow("Sideways arrow", z * (d["plate_top"] - 50), z, y, 64, 75, m_roll, parent)  # over the top of the plates
    # Most of a circle, so that it reads as "round the upright"; it ends on the side the picture is seen from.
    behind = Vector((math.cos(AZIMUTH + math.radians(100)), math.sin(AZIMUTH + math.radians(100)), 0))
    arrow("Turning arrow", z * (d["plate_top"] + 30), behind, z.cross(behind), 46, 250, m_yaw, parent)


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
        # The places are given for a camera at -38 degrees; the lamps go round with the camera, so the picture's light stays where it is.
        location = Quaternion((0, 0, 1), AZIMUTH + math.radians(38)) @ Vector(location)
        light.location = location
        light.rotation_mode = "QUATERNION"
        light.rotation_quaternion = Vector((0, 0, -1)).rotation_difference((Vector((0, 0, 0.12)) - location).normalized())
        return light

    # Lit from the upper left of the picture, with a soft fill and a light from behind for the edges.
    area("Key", (0.25, -0.75, 0.85), 11 * light, 0.7)
    area("Fill", (0.9, 0.35, 0.35), 2.5 * light, 1.0, (0.85, 0.9, 1.0))
    area("Rim", (-0.7, 0.55, 0.6), 9 * light, 0.5)
    return floor


def build_camera(distance=0.84, lens=70, target_height=0.108):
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


def new_scene(d, ground, axes=False, light_page=False, floor=True, distance=0.66):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    robot = build_robot(d)
    if axes:
        build_axes(d, robot, light_page)
    # A light page reflects much more light back: less from the lamps, or the metal washes out.
    on_light = ground == GROUND_LIGHT
    build_stage(ground, floor, light=0.42 if on_light else 1.0, world_strength=0.75 if on_light else 1.0)
    return robot, build_camera() if axes else build_camera(distance=distance, target_height=0.093)


def ancestors(obj):
    while obj.parent:
        obj = obj.parent
        yield obj


# ---- what to make --------------------------------------------------------------------------------------------


def main():
    what, quick, part = arguments()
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

    if "preview" in what:
        # The demo page's picture for links to it: wide, so the camera stands further back. finish_pictures.py makes web/site/preview.jpg of it.
        new_scene(d, GROUND_DARK, distance=0.9)
        setup_render(1200, 630, samples)
        render(os.path.join(renders, "preview.png"))

    if "axes" in what:
        for name, ground, light_page in (("dark", GROUND_DARK, False), ("light", GROUND_LIGHT, True)):
            new_scene(d, ground, axes=True, light_page=light_page)
            setup_render(*size, samples)
            render(os.path.join(renders, f"robot-axes-{name}.png"))

    if "turntable" in what:
        frames = 24 if quick else 120
        # The robot turns on its wheel's point; the camera, the lamps and the floor stay, as on a real turntable. The wheels spin meanwhile.
        robot, _ = new_scene(d, GROUND_DARK, distance=0.52)  # a square picture: nearer
        setup_render(*((360, 360) if quick else (720, 720)), 32 if quick else 160)
        spin(3, frames)
        for frame in range(-1, frames + 2):
            robot.rotation_euler = (0, 0, 2 * math.pi * frame / frames)
            robot.keyframe_insert("rotation_euler", frame=frame)
        folder = os.path.join(renders, "turntable")
        for old in os.listdir(folder) if os.path.isdir(folder) and part is None else ():
            os.remove(os.path.join(folder, old))  # frames of the last run, never committed
        first, last = part or (0, frames - 1)
        for frame in range(first, last + 1):
            bpy.context.scene.frame_set(frame)
            render(os.path.join(folder, f"frame-{frame:03d}.png"))

    if "app" in what:
        # For the app's first screen and its About: the robot alone on nothing, lit as on its page.
        for name, ground in (("dark", GROUND_DARK), ("light", GROUND_LIGHT)):
            new_scene(d, ground, floor=False, distance=0.5)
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
