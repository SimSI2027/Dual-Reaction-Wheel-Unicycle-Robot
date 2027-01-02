# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""SIMULATED. Eyes: two small distance sensors that look sideways from the leaning robot, on the owner's landing. A study on the PC; nothing here talks to a robot.

    LIVE_BATTERY=1 python algorithm/eyes/eyes.py [robots]          # the flights, then both kinds of sensor and no sensor on each
    LIVE_BATTERY=1 python algorithm/eyes/eyes.py 8 --cardboard 0.25 --bulge 0.02

The owner, F32: "two small distance sensors looking sideways (VL53L5CX or TF-Luna) on an ESP32 that talks to the PC. Simulate them on the leaning robot on my
landing: centimetres and degrees, while it drives."

THE FLIGHT is the firmware's own simulation (algorithm/live): set down up to 4 deg askew at the rear centre, two legs of 2 m out and back, a ring of 40 cm, a
tight ring of 20 cm, legs again. Its log gives the wheel's true place, the true heading and the true lean at 200 a second.

THE LANDING as the sensors see it: cardboard along both sides, 65 cm from the middle line, `--cardboard` m high (0.30: not measured, an assumption), not flat
(it bulges by `--bulge` m, 1.2 m from crest to crest) and not exactly where the map says (1 cm); the wall behind, 50 cm behind home; ahead the stairs: nothing.
What a ray meets above the cardboard is not known and is made up (something 0.2 to 1.5 times further away).

THE SENSORS, at the robot's top, 20 cm above the floor, one looking left and one right:
  VL53L5CX   8 x 8 zones over 45 x 45 deg, 15 frames a second. Each zone: its true range along its middle ray, noise of 5 mm and 1.5 % of the range (more the
             flatter the ray meets the wall), 0.5 % of its own that stays, 1 cm of the whole sensor's that stays; nothing beyond 3 m, beyond 70 deg of incidence,
             or in 5 of 100 zones.
  TF-Luna    one ray, 2 deg wide, 100 readings a second, used as the mean of five: noise 1 cm, up to 4 cm of its own that stays (the maker says within 6 cm),
             blind below 20 cm.
Those noise figures are the makers' accuracy claims read cautiously, not measurements.

WHAT KNOWS THE PLACE: the firmware's own way (the wheel's counts, 1.5 % off; the gyro about the vertical with a zero that is off by up to 0.05 deg/s and wanders, a
scale 0.3 % off), and with eyes an extended Kalman filter over the place, the heading and the gyro's zero that holds every zone's range against the map (the
textbook's localisation in a known map: Thrun, Burgard, Fox, Probabilistic Robotics, chapters 3 and 7; no code was read for it). The lean it needs for each ray is
the robot's own, known to 0.3 deg and off by up to 0.5 deg.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "live"), str(HERE.parent)]

W, BEHIND, AHEAD = 0.65, 0.50, 3.15          # m: the cardboard from the middle line, the wall behind home, the stairs ahead of home
HEIGHT = 0.20                                # m: the sensors above the floor
DT = 0.005
ZONE = np.radians([-19.6875, -14.0625, -8.4375, -2.8125, 2.8125, 8.4375, 14.0625, 19.6875])


def rays(kind: str) -> np.ndarray:
    """unit vectors of the zones of the sensor that looks to the left, in the body's frame (x ahead, y left, z up); the other one's are mirrored in y"""
    if kind == "luna":
        return np.array([[0.0, 1.0, 0.0]])
    a, e = np.meshgrid(ZONE, ZONE)
    return np.stack([np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)], axis=-1).reshape(-1, 3)


def turned(yaw: float, pitch: float, roll: float) -> np.ndarray:
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    return np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]]) @ np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]]) @ np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])


def cast(pose, lean, side: int, body: np.ndarray, world: dict | None, cardboard: float):
    """ranges of one sensor's rays (m), what each meets (1 left wall, 2 right wall, 3 the wall behind, 4 the floor, 0 nothing, 5 over the cardboard) and the cosine
    of the angle it meets it at. `world`: the true landing (bulges, the map's own error); None: the map as the filter has it."""
    x, y, yaw = pose
    r = turned(yaw, lean[1], lean[0])
    d = (body * np.array([1.0, side, 1.0])) @ r.T
    o = np.array([x, y, 0.0]) + r @ np.array([0.0, 0.0, HEIGHT])
    n = len(d)
    best, what, cosine = np.full(n, np.inf), np.zeros(n, dtype=int), np.ones(n)
    with np.errstate(divide="ignore", invalid="ignore"):
        for wall, sign in ((1, 1.0), (2, -1.0)):
            t = (sign * W - o[1]) / d[:, 1]
            hx = o[0] + t * d[:, 0]
            if world is not None:                       # the cardboard is where it is, not where the map has it
                off = world["off"][wall - 1] + world["bulge"] * np.sin(2 * math.pi * hx / 1.2 + world["phase"][wall - 1])
                t = (sign * (W + off) - o[1]) / d[:, 1]
                hx = o[0] + t * d[:, 0]
            hz = o[2] + t * d[:, 2]
            ok = (t > 0) & (hx > -BEHIND) & (hx < AHEAD) & (hz > 0) & (t < best)
            over = ok & (hz > cardboard)
            best, what, cosine = np.where(ok, t, best), np.where(ok, np.where(over, 5, wall), what), np.where(ok, np.abs(d[:, 1]), cosine)
        t = (-BEHIND - o[0]) / d[:, 0]
        hy, hz = o[1] + t * d[:, 1], o[2] + t * d[:, 2]
        ok = (t > 0) & (np.abs(hy) < W) & (hz > 0) & (hz < 2.0) & (t < best)
        best, what, cosine = np.where(ok, t, best), np.where(ok, 3, what), np.where(ok, np.abs(d[:, 0]), cosine)
        t = -o[2] / d[:, 2]
        hx, hy = o[0] + t * d[:, 0], o[1] + t * d[:, 1]
        ok = (t > 0) & (hx > -BEHIND) & (hx < AHEAD) & (np.abs(hy) < W) & (t < best)
        best, what, cosine = np.where(ok, t, best), np.where(ok, 4, what), np.where(ok, np.abs(d[:, 2]), cosine)
    return best, what, cosine


def flown(task) -> dict:
    """one robot's flight in the firmware's own simulation: the true path and lean, 200 a second"""
    import bench
    import fence
    import whole
    from bench import C, Flight

    library, world, number = task
    me = whole.robot_of(number, 4.0, 1)
    f = Flight(library, world, number)
    f.lib.live_warm.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_set_down.argtypes = [bench.ctypes.c_double] * 5
    f.lib.live_warm(whole.WARM[0], whole.WARM[1], whole.WARM[2], me["slope"], me["scale"])
    bal = f.balance
    f.run(100)
    fence.tell(f)
    f.lib.live_set_down(0.0, 0.0, me["askew"][0], bal[0] + 0.2, bal[1] + 0.2)
    f.over = False
    f.run(round(60 / bench.DT))
    f.order(whole.LAW, 2 << 4 | 3)
    f.run(20)
    f.order(whole.LAB, 0x0100 | 11)
    f.run(20)
    f.send(whole.KEY_START)
    f.lib.live_hold(0)
    logs, marks = [f.run(1000)], []

    def run(s: float) -> None:
        if not f.over:                       # (nothing is flown, and nothing judged, after a fall or a stop)
            rows = f.run(round(s / bench.DT))
            if len(rows):
                logs.append(rows)

    def until(flag: int, most: float) -> None:
        run(0.4)
        for _ in range(round(most / 0.1)):
            if f.over or not int(logs[-1][-1, C["flags"]]) & flag:
                break
            run(0.1)
        run(0.2)

    def order(code: int, arg: int) -> None:
        if not f.over:                       # (a robot that fell takes no more orders: its flight ends there, and is judged as far as it went)
            f.order(code, arg)

    def home() -> None:
        came = len(logs)
        order(whole.HOME, 0)
        run(0.5)
        for _ in range(600):                 # until it says that it is home (note 8)
            if f.over or (np.concatenate(logs[came:])[:, C["note"]].astype(int) == 8).any():
                break
            run(0.1)
        run(3.0)

    def mark(name: str) -> None:
        marks.append((sum(len(q) for q in logs), name))

    def legs() -> None:
        for quarters in (40, -40, 40, -40):
            order(whole.GO, whole.S(quarters))
            until(whole.DRIVES, 25)
            run(2.0)
        home()

    def ring(cm: int, seconds: float) -> None:
        order(whole.TURN, whole.S(-900))
        until(whole.TURNS, 75)
        order(whole.GO, whole.S(round(cm / 5.2)))
        until(whole.DRIVES, 20)
        order(whole.TURN, whole.S(900))
        until(whole.TURNS, 75)
        order(whole.GO, whole.S(10))
        until(whole.DRIVES, 20)
        order(whole.LAB, 0x0200 | cm)
        run(0.4)
        order(whole.GO, whole.S(40))
        run(0.1)
        for _ in range(3):
            order(whole.TURN, whole.S(3600))
            run(0.1)
        for _ in range(round(seconds / 0.1)):
            run(0.1)
            last = logs[-1][-1]
            if f.over or (not int(last[C["flags"]]) & whole.DRIVES and abs(float(last[C["v"]])) < 1.0):
                break
        home()

    mark("standing")
    legs()
    mark("legs")
    ring(40, 90.0)
    mark("the ring, 40 cm")
    ring(20, 60.0)
    mark("the ring, 20 cm")
    legs()
    mark("legs")
    log = np.concatenate([q for q in logs if len(q)])
    return {"number": number, "world": world, "fell": bool(f.over), "marks": marks,
            "x": log[:, C["x"]].copy(), "y": log[:, C["y"]].copy(), "yaw": np.radians(log[:, C["yaw"]]), "roll": np.radians(log[:, C["roll"]]),
            "pitch": np.radians(log[:, C["pitch"]]), "v": log[:, C["v"]] * 200 * bench.M}


def judged(flight: dict, kind: str, cardboard: float, bulge: float, seed: int) -> dict:
    """the flight with one kind of eyes ("vl53", "luna") or none ("none"): how far the place and the heading it knows are from the true ones, tick by tick"""
    rng = np.random.default_rng(seed)
    n = len(flight["x"])
    world = {"off": rng.uniform(-0.01, 0.01, 2), "bulge": bulge, "phase": rng.uniform(0, 2 * math.pi, 2)}
    body = rays("luna" if kind == "luna" else "vl53")
    zones = len(body)
    stays = rng.normal(0, 0.005, (2, zones)) if kind == "vl53" else np.zeros((2, 1))      # a share of the range, a zone
    sensor = rng.uniform(-0.01, 0.01, 2) if kind == "vl53" else rng.uniform(-0.04, 0.04, 2)  # m, a sensor
    lean_off = rng.uniform(-math.radians(0.5), math.radians(0.5), 2)
    # what the robot has of its own motion: the wheel's way and the gyro about the vertical
    way = flight["v"] * DT * (1 + rng.uniform(-0.015, 0.015))
    zero = np.radians(rng.uniform(-0.05, 0.05)) + np.cumsum(rng.normal(0, np.radians(0.0004), n)) * math.sqrt(DT)
    rate = np.diff(flight["yaw"], prepend=flight["yaw"][0]) / DT * (1 + rng.uniform(-0.003, 0.003)) + zero + rng.normal(0, np.radians(0.3), n)
    s = np.array([0.0, 0.0, 0.0, 0.0])                   # x, y, heading, the gyro's zero: it believes it was set down at home, straight
    p = np.diag([0.03 ** 2, 0.03 ** 2, math.radians(5) ** 2, math.radians(0.06) ** 2])
    every = 0 if kind == "none" else round(1 / 15 / DT) if kind == "vl53" else round(0.05 / DT)
    err, used = np.zeros((n, 3)), 0
    for k in range(n):
        s[2] += (rate[k] - s[3]) * DT
        s[0] += way[k] * math.cos(s[2])
        s[1] += way[k] * math.sin(s[2])
        g = np.eye(4)
        g[0, 2], g[1, 2], g[2, 3] = -way[k] * math.sin(s[2]), way[k] * math.cos(s[2]), -DT
        q = np.diag([(0.03 * way[k]) ** 2 + 1e-10, (0.03 * way[k]) ** 2 + 1e-10, (math.radians(0.3) * DT) ** 2, (math.radians(0.0004)) ** 2 * DT])
        p = g @ p @ g.T + q
        if every and k % every == 0:
            truth = (flight["x"][k], flight["y"][k], flight["yaw"][k])
            lean = (flight["roll"][k], flight["pitch"][k])
            mine = (lean[0] + lean_off[0] + rng.normal(0, math.radians(0.3)), lean[1] + lean_off[1] + rng.normal(0, math.radians(0.3)))
            zs, hs, rs, js = [], [], [], []
            for i, side in enumerate((1, -1)):
                t, what, cosine = cast(truth, lean, side, body, world, cardboard)
                seen = np.where(what == 5, t * (1 + rng.uniform(0.2, 1.5, zones)), t)                    # over the cardboard: something further away
                sigma = (0.005 + 0.015 * np.where(np.isfinite(t), t, 0.0)) / np.maximum(cosine, 0.3) if kind == "vl53" else np.full(zones, 0.01 / math.sqrt(5))
                seen = np.where(np.isfinite(seen), seen, 9.0) * (1 + stays[i]) + sensor[i] + rng.normal(0, 1, zones) * sigma
                valid = np.isfinite(t) & (what != 0) & (t < 3.0) & (cosine > math.cos(math.radians(70))) & (rng.uniform(0, 1, zones) > 0.05)
                valid &= t > (0.02 if kind == "vl53" else 0.20)
                # what the filter expects of each ray, from where it believes it is: only rays that meet a wall well below the cardboard's edge count
                e, ewhat, ecos = cast(s[:3], mine, side, body, None, cardboard - 0.06)
                take = valid & np.isin(ewhat, (1, 2, 3)) & (ecos > math.cos(math.radians(65))) & (np.abs(seen - e) < 0.15)
                if not take.any():
                    continue
                jac = np.zeros((int(take.sum()), 4))
                for c, step in enumerate((0.002, 0.002, math.radians(0.2))):
                    moved = s[:3].copy()
                    moved[c] += step
                    jac[:, c] = (cast(moved, mine, side, body, None, cardboard - 0.06)[0][take] - e[take]) / step
                good = np.isfinite(jac).all(axis=1) & (np.abs(jac) < 50).all(axis=1)
                zs.append(seen[take][good])
                hs.append(e[take][good])
                js.append(jac[good])
                rs.append(np.maximum(sigma[take][good], 0.01) ** 2)
            if zs and sum(len(z) for z in zs):
                z, h, j, r = np.concatenate(zs), np.concatenate(hs), np.vstack(js), np.concatenate(rs)
                r = r * max(1.0, len(z) / 6.0) + 0.015 ** 2          # the zones of one frame share their errors (the sensor's own, the wall's bulge): they count as six
                gain = p @ j.T @ np.linalg.inv(j @ p @ j.T + np.diag(r))
                s = s + gain @ (z - h)
                p = (np.eye(4) - gain @ j) @ p
                p = (p + p.T) / 2
                used += len(z)
        err[k] = (s[0] - flight["x"][k], s[1] - flight["y"][k], (s[2] - flight["yaw"][k] + math.pi) % (2 * math.pi) - math.pi)
    return {"kind": kind, "err": err, "used": used / max(1, n // every) if every else 0.0}


def one(task) -> dict:
    flight, cardboard, bulge = task
    out = {"number": flight["number"], "world": flight["world"], "marks": flight["marks"], "n": len(flight["x"])}
    for kind in ("none", "luna", "vl53"):
        out[kind] = judged(flight, kind, cardboard, bulge, 50_000 + flight["number"])
    return out


def main() -> int:
    import multiprocessing

    import build

    args = sys.argv[1:]
    robots = int(args[0]) if args and args[0].isdigit() else 8
    cardboard = float(args[args.index("--cardboard") + 1]) if "--cardboard" in args else 0.30
    bulge = float(args[args.index("--bulge") + 1]) if "--bulge" in args else 0.01
    library = str(build.build("live"))
    with multiprocessing.Pool() as pool:
        flights = pool.map(flown, [(library, world, 7000 + i) for world in ("play11", "play10") for i in range(robots)])
        fell = sum(f["fell"] for f in flights)
        flights = [f for f in flights if not f["fell"]]
        rows = pool.map(one, [(f, cardboard, bulge) for f in flights])
    print(f"SIMULATED. Eyes: {len(rows)} flights of {np.median([r['n'] for r in rows]) * DT:.0f} s (legs of 2 m, a ring of 40 cm, a ring of 20 cm, legs; {fell} more fell and are left out); "
          f"cardboard {100 * cardboard:.0f} cm high, bulging {100 * bulge:.0f} cm; sensors {100 * HEIGHT:.0f} cm above the floor")
    names = {"none": "no eyes (wheel and gyro)", "luna": "two TF-Luna", "vl53": "two VL53L5CX"}
    parts = ["legs", "the ring, 40 cm", "the ring, 20 cm", "all"]
    print("  how far off the place and the heading it knows are: middle / 95 in 100 of the time; to the side cm, along cm, heading deg")
    print(f"  {'':26s} " + " ".join(f"{p:>34s}" for p in parts))
    for kind, label in names.items():
        cells = []
        for part in parts:
            e = []
            for r in rows:
                a = 0
                for b, name in r["marks"]:
                    if name == part or (part == "all" and name != "standing"):
                        e.append(np.abs(r[kind]["err"][a:b]))
                    a = b
            e = np.concatenate(e)
            cells.append(f"{100 * np.median(e[:, 1]):4.1f}/{100 * np.percentile(e[:, 1], 95):4.1f} {100 * np.median(e[:, 0]):5.1f}/{100 * np.percentile(e[:, 0], 95):5.1f} "
                         f"{np.degrees(np.median(e[:, 2])):5.1f}/{np.degrees(np.percentile(e[:, 2], 95)):4.1f}")
        print(f"  {label:26s} " + " ".join(f"{c:>34s}" for c in cells) + (f"    {np.mean([r[kind]['used'] for r in rows]):.0f} zones a frame" if kind != "none" else ""))
    for kind, label in names.items():
        end = np.array([np.abs(r[kind]["err"][-200:]).mean(axis=0) for r in rows])
        print(f"  at the end, {label}: {100 * np.median(end[:, 1]):.1f} cm to the side, {100 * np.median(end[:, 0]):.1f} cm along, "
              f"{np.degrees(np.median(end[:, 2])):.1f} deg (worst robot: {100 * end[:, 1].max():.1f} cm, {100 * end[:, 0].max():.1f} cm, {np.degrees(end[:, 2].max()):.1f} deg)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
