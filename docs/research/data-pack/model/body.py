"""The body of the robot without small-angle shortcuts. Our own derivation (Kane's method, textbook mechanics); no vendor content.

dyn.py takes sin x = x and cos x = 1 and treats leaning, pitching and turning as three separate motions. Here they are one rigid body on
one wheel, with two reaction wheels in it. New against dyn.py:
    gravity acts with the sine of the lean; the drive wheel's push on the body with the cosine of the pitch;
    the spinning reaction wheels resist being turned about another axis (gyroscopic torques): pitching with both wheels spinning the
        same way pushes the body sideways, turning or rolling over with spinning wheels pushes it front to back;
    turning while the wheel rolls pushes the body outwards; turning while leaning pulls it further over; and so on.
With small angles and no turning it is dyn.py again, to the last digit that matters: the fitted numbers keep their meaning.

Body axes as in the firmware: x backward, y right, z up. Roll r is positive to the left, pitch p forward, heading y to the left.
"up" seen from the body is (sin p cos r, sin r, cos p cos r). The wheel touches the floor at one point below the axle, which moves along the
heading with the speed the drive gives it (a wheel that does not slip); the body turns about the axle front to back and about
that point sideways.

All masses and lengths enter as ratios, with the roll inertia about the floor as the unit. Most follow from the fits (w2r, w2, c, kr, kz).
Three do not, because near upright they cancel out: BODY below. They are reasoned, not measured:
    yaw    inertia about the vertical / roll inertia about the floor. The reaction wheels stand 30 degrees from vertical, so kr : kz = sin 30
           : cos 30 times this ratio: 0.63. The recordings show the gyroscopic push of these wheels with 0.3 to 0.4 (docs/firmware/TRIG-STUDY.md)
    lever  height of the body's mass above the axle / above the floor
    share  part of the roll inertia that comes from the mass's height (the rest: its width)
"""
import math

import numpy as np

G = 9.81
DEG = math.pi / 180
BODY = {"yaw": 0.6, "lever": 0.727, "share": 0.76}


def constants(w2r, w2, body):
    """(mass, inertia about x y z through the centre, axle height, height of the mass above the axle), roll inertia about the floor = 1."""
    first = w2r / G                                  # mass x height of the mass: what gravity pulls at
    height = body["share"] / first
    mass, above = first / height, body["lever"] * height
    pitch = G * mass * above / w2                    # inertia about the axle
    return mass, (1 - body["share"], pitch - mass * above ** 2, body["yaw"]), height - above, above


def cross(a, b):
    return np.array((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]))


def directions(r, p):
    """In body axes: up, the roll axis (level, backward), the pitch axis, the wheel's radius (from the floor to the axle)."""
    sr, cr, sp, cp = math.sin(r), math.cos(r), math.sin(p), math.cos(p)
    return np.array((sp * cr, sr, cp * cr)), np.array((cp, 0.0, -sp)), np.array((0.0, -1.0, 0.0)), np.array((sp, 0.0, cp))


def without_acceleration(r, p, wr, wp, wy, speed, push, axle, above):
    """Acceleration of a point `above` the axle on the body's own axis, and of the turning itself, if no rate changed (m/s2, rad/s2)."""
    up, back, side, radius = directions(r, p)
    frame = wr * back + wy * up                      # how the wheel's plane turns
    spin = frame + wp * side                         # how the body turns
    frame_change = wr * wy * cross(up, back)
    spin_change = frame_change + wp * cross(frame, side)
    arm = np.array((0.0, 0.0, above))
    a = (-push * back - speed * wy * cross(up, back) + axle * (cross(frame_change, radius) + cross(frame, cross(frame, radius)))
         + cross(spin_change, arm) + cross(spin, cross(spin, arm)))
    return a, spin_change, spin


def equations(w2r, w2, body, r, p, wr, wp, wy, speed, push, wheels, wheels_change):
    """Mass matrix and right side of: matrix x (roll, pitch, heading acceleration) = side. Radians, seconds, metres.
    wheels: the reaction wheels' momentum about x and z; speed, push: of the drive wheel over the floor, m/s and m/s2."""
    mass, inertia, axle, above = constants(w2r, w2, body)
    inertia = np.array(inertia)
    up, back, side, radius = directions(r, p)
    a, change, spin = without_acceleration(r, p, wr, wp, wy, speed, push, axle, above)
    h = np.array((wheels[0], 0.0, wheels[1])); dh = np.array((wheels_change[0], 0.0, wheels_change[1]))
    torque = inertia * change + cross(spin, inertia * spin + h) + dh
    arm = np.array((0.0, 0.0, above))
    turns = (back, side, up)                         # what a rate of 1 in roll, pitch, heading turns ...
    moves = (cross(back, axle * radius + arm), cross(side, arm), cross(up, axle * radius + arm))   # ... and how it moves the mass
    matrix = np.array([[mass * moves[i] @ moves[k] + turns[i] @ (inertia * turns[k]) for k in range(3)] for i in range(3)])
    return matrix, np.array([-mass * (a + G * up) @ moves[i] - torque @ turns[i] for i in range(3)])


def accelerations(P2, body, state, drive, wheels, wheels_change, extra, floor):
    """deg/s2 of roll, pitch and heading. P2 = (w2r, w2, kr, kz, c) as fitted; state = (r, p, wr, wp, wy) in deg and deg/s; drive = (speed,
    change of it) of the wheel, counts per tick and per second; wheels = speeds of A and B, units, wheels_change per second; extra = what
    dyn.py adds to each, deg/s2 as it acts on an upright body; floor = (Coulomb, viscous) friction against turning; h: see below."""
    w2r, w2, kr, kz, c = P2
    r, p, wr, wp, wy = (x * DEG for x in state)
    metres = -c * DEG * G / w2                       # of the wheel per count a tick, so that its push is the fitted one
    hx = lambda a, b: -kr * DEG * (a - b)
    hz = lambda a, b: body["yaw"] * kz * DEG * (a + b)
    matrix, b = equations(w2r, w2, body, r, p, wr, wp, wy, metres * drive[0], metres * drive[1],
                          (hx(*wheels), hz(*wheels)), (hx(*wheels_change), hz(*wheels_change)))
    upright = constants(w2r, w2, body)
    scale = (1.0, upright[1][1] + upright[0] * upright[3] ** 2, body["yaw"])
    b = b + np.array([scale[i] * extra[i] * DEG for i in range(3)])

    def with_heading(heading):
        """Roll and pitch when the heading's acceleration is this (rad/s2), and what that takes from the floor (deg/s2)."""
        x = np.linalg.solve(matrix[:2, :2], b[:2] - matrix[:2, 2] * heading)
        return x, (b[2] - matrix[2, :2] @ x - matrix[2, 2] * heading) / scale[2] / DEG

    coulomb, viscous, h = floor
    slow = abs(state[4]) < .5
    drive_yaw = with_heading(0.0)[1]
    if slow and abs(drive_yaw) < coulomb:            # the floor holds it
        heading = -wy / h
        x = with_heading(heading)[0]
        return x[0] / DEG, x[1] / DEG, heading / DEG, drive_yaw
    b[2] -= scale[2] * DEG * (coulomb * (np.sign(drive_yaw) if slow else np.sign(state[4])) + viscous * state[4])
    x = np.linalg.solve(matrix, b)
    return x[0] / DEG, x[1] / DEG, x[2] / DEG, drive_yaw


def felt(r, p, wr, wp, wy, ar, ap, ay, speed, push, axle, above):
    """What an accelerometer on the body's axis, `above` the axle, feels: g, body axes. Angles and rates in radians, speed in m/s."""
    up, back, side, radius = directions(r, p)
    a = without_acceleration(r, p, wr, wp, wy, speed, push, axle, above)[0]
    arm = np.array((0.0, 0.0, above))
    a = a + ar * cross(back, axle * radius + arm) + ap * cross(side, arm) + ay * cross(up, axle * radius + arm)
    return a / G + up
