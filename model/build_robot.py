"""Builds the robot in Blender from model/dimensions.json and renders it. Our own artwork: nothing is traced or copied.

    blender --background --python model/build_robot.py -- [--what hero,axes,turntable,app,glb] [--quick]

Everything comes from dimensions.json (millimetres; "measured: false" = assumed). Change a value there, run this
again, and every picture follows; the app's drawing uses the same numbers (a test compares them).

What the pictures show and what they do not:
- the layout is the robot's (one drive wheel under the middle of a flat plate with one corner cut off, two reaction
  wheels at the same height, each 30 degrees from vertical with their tops together, electronics on top);
- every size is assumed until measured, and so are the parts whose place nobody recorded: where the motors sit,
  where the two battery packs hang, what the board looks like. They are drawn plain on purpose;
- the robot has no colour of its own. Colour is kept for the three axes: sideways blue, front to back violet,
  turning teal (docs/design/BRAND.md).

Body frame: x forward, y to the robot's left, z up; the origin is the point where the drive wheel touches the floor.
"""

import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MM = 0.001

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


def prism(name, outline, z_low, z_high, mat, parent):
    """A flat plate with the given outline (x, y pairs), from z_low to z_high."""
    n = len(outline)
    vertices = [(x * MM, y * MM, z_low * MM) for x, y in outline] + [(x * MM, y * MM, z_high * MM) for x, y in outline]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    modifier = obj.modifiers.new("Edge", "BEVEL")
    modifier.width = 0.8 * MM
    modifier.segments = 3
    return finish(obj, name, mat, parent, smooth=True)


# ---- the robot -----------------------------------------------------------------------------------------------


def build_robot(d):
    robot = bpy.data.objects.new("Robot", None)
    bpy.context.collection.objects.link(robot)

    steel = material("Steel", "#C9CED6", metallic=1.0, roughness=0.28)
    dark_metal = material("Dark metal", "#3B4048", metallic=1.0, roughness=0.45)
    aluminium = material("Aluminium", "#A9AFB8", metallic=1.0, roughness=0.38)
    rubber = material("Rubber", "#17191C", roughness=0.85)
    board = material("Board", "#22262B", roughness=0.6)
    pack = material("Battery pack", "#2C3037", roughness=0.7)
    part = material("Part", "#0E0F11", roughness=0.4)

    x, y, z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    r, w = d["drive_wheel_radius"], d["drive_wheel_width"]
    plate_low, plate_top = d["plate_height"], d["plate_height"] + d["plate_thickness"]

    # The drive wheel: a tyre on a rim, its axle across the robot.
    axle = z * r
    tyre = w / 2
    torus("Drive wheel tyre", r - tyre, tyre, axle, y, rubber, robot)
    cylinder("Drive wheel rim", r - tyre * 1.25, w * 0.62, axle, y, aluminium, robot)
    cylinder("Drive wheel hub", r * 0.2, w + 6, axle, y, dark_metal, robot)

    # The fork: a flat bar on each side, from the axle to the plate.
    for side in (-1, 1):
        offset = y * side * (w / 2 + 6)
        bar(f"Fork {'left' if side > 0 else 'right'}", axle + offset, z * plate_low + offset, 14, 3, aluminium, robot)

    # The body plate, one corner cut off.
    length, width, cut = d["plate_half_length"], d["plate_half_width"], d["plate_corner_cut"]
    outline = [(-length, -width), (length - cut, -width), (length, -width + cut), (length, width), (-length, width)]
    prism("Body plate", outline, plate_low, plate_top, aluminium, robot)

    # Two battery packs under the plate, across, one in front of the wheel and one behind (their place is assumed).
    for side in (-1, 1):
        centre = (side * (length - d["battery_width"] / 2 - 2), 0, plate_low - d["battery_height"] / 2)
        box(f"Battery pack {'front' if side > 0 else 'rear'}", (d["battery_width"], d["battery_length"], d["battery_height"]), centre, pack, robot, bevel=3)

    # The electronics on top: one board on four posts, with the sensor's chip at the sensor's height.
    board_top = d["sensor_height"] - 1
    board_low = board_top - 1.6
    half_l, half_w = d["board_length"] / 2, d["board_width"] / 2
    box("Board", (d["board_length"], d["board_width"], 1.6), (0, 0, board_top - 0.8), board, robot, bevel=0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            foot = Vector((sx * (half_l - 5), sy * (half_w - 5), 0))
            cylinder("Board post", 2.2, board_low - plate_top, foot + z * (plate_top + board_low) / 2, z, steel, robot, vertices=24)
    box("Sensor chip", (4, 4, 1), (0, 0, d["sensor_height"] - 0.5), part, robot, bevel=0)
    box("Processor", (12, 12, 1.4), (-22, 4, board_top + 0.7), part, robot, bevel=0)
    box("Display", (26, 14, 3), (24, -14, board_top + 1.5), part, robot, bevel=0.4)

    # The two reaction wheels: at the same height, each leaning 30 degrees from vertical, tops together.
    tilt = math.radians(d["reaction_wheel_tilt"])
    rr, rw = d["reaction_wheel_radius"], d["reaction_wheel_width"]
    for name, side in (("A", -1), ("B", 1)):
        hub = x * side * d["reaction_wheel_offset"] + z * d["reaction_wheel_height"]
        # The disc's plane holds y and the line that leans towards the middle; its axle points along the normal.
        normal = Vector((math.cos(tilt), 0, side * math.sin(tilt)))
        outward = normal * side  # away from the middle: where the motor sits (assumed)
        rim = rw / 2
        torus(f"Reaction wheel {name} rim", rr - rim, rim, hub, normal, steel, robot)
        cylinder(f"Reaction wheel {name} disc", rr - rim, rw * 0.3, hub, normal, steel, robot)
        cylinder(f"Reaction wheel {name} hub", rr * 0.2, rw + 4, hub, normal, dark_metal, robot)
        motor = hub + outward * (rw / 2 + 3 + d["motor_length"] / 2)
        cylinder(f"Motor {name}", d["motor_radius"], d["motor_length"], motor, normal, dark_metal, robot)
        # A bracket from the plate up to the motor.
        foot = Vector((motor.x, 0, plate_top))
        bar(f"Bracket {name}", foot, motor - z * d["motor_radius"] * 0.6, 20, 3, aluminium, robot)

    return robot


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
    floor_radius = 168

    # On the floor: the two directions it can fall in, and the rings at 2, 5 and 8 degrees (drawn as the app draws them).
    box("Sideways line", (1.6, floor_radius * 2, 0.6), (0, 0, 0.4), m_roll, parent, bevel=0)
    box("Front to back line", (floor_radius * 2, 1.6, 0.6), (0, 0, 0.4), m_pitch, parent, bevel=0)
    for lean in (2, 5, 8):
        torus(f"Ring {lean}", d["weight_height"] * math.sin(math.radians(lean_drawn(lean))), 0.5, (0, 0, 0.4), z, m_ink, parent)

    # True vertical through the point it stands on.
    top = 284
    cylinder("Plumb line", 0.7, top, z * top / 2, z, m_ink, parent, vertices=16)

    # What the motors do: round the drive wheel, across the two reaction wheels, above the robot.
    side = -y * (d["drive_wheel_width"] / 2 + 8)
    arrow("Front to back arrow", z * d["drive_wheel_radius"] + side, z, x, d["drive_wheel_radius"] + 15, 75, m_pitch, parent)
    arrow("Sideways arrow", z * d["reaction_wheel_height"], z, -y, d["reaction_wheel_radius"] + 13, 75, m_roll, parent)
    # Most of a circle, so that it reads as "round the upright"; it ends on the side the picture is seen from.
    behind = Vector((math.cos(AZIMUTH + math.radians(100)), math.sin(AZIMUTH + math.radians(100)), 0))
    arrow("Turning arrow", z * (d["reaction_wheel_height"] + d["reaction_wheel_radius"] + 36), behind, z.cross(behind), 54, 250, m_yaw, parent)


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


def build_camera(distance=0.93, lens=70, target_height=0.122):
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


def setup_render(width, height, samples, transparent=False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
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
    build_stage(ground, floor, light=0.5 if on_light else 1.2, world_strength=0.8 if on_light else 1.0)
    return robot, build_camera()


# ---- what to make --------------------------------------------------------------------------------------------


def main():
    what, quick = arguments()
    d, assumed = dimensions()
    print("ASSUMED, not measured:", ", ".join(assumed))
    renders, export = os.path.join(HERE, "renders"), os.path.join(HERE, "export")
    os.makedirs(renders, exist_ok=True)
    os.makedirs(export, exist_ok=True)
    samples = 24 if quick else 96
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
        frames = 12 if quick else 48
        # The robot turns on its wheel's point; the camera, the lamps and the floor stay, as on a real turntable.
        robot, _ = new_scene(d, GROUND_DARK)
        setup_render(480, 480, 16 if quick else 64)
        for frame in range(frames):
            robot.rotation_euler = (0, 0, 2 * math.pi * frame / frames)
            render(os.path.join(renders, "turntable", f"frame-{frame:03d}.png"))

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
            if obj.parent is robot:
                obj.select_set(True)
        path = os.path.join(export, "robot.glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True)
        print("WROTE", os.path.relpath(path, HERE))


if __name__ == "__main__":
    main()
