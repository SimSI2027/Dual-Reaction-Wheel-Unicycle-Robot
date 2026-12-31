# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F28's study for F29: ONE SMOOTH PATH instead of separate arcs. SIMULATED robots only; nothing here is in the firmware.

    python algorithm/live/path.py [robots on each judge, default 32] [--figure slalom|eight|ride] [--plan]

A figure is one path whose curvature and whose change of curvature are continuous: raised-cosine bumps of curvature (the slalom, the ride) or a heading that
swings as a sine (the eight: with an amplitude of 2.405 rad the curve closes, and its turning sums to nothing). Speed and lean follow from it:
tan(lean) = v2 k (1 - k h sin(lean)) / g, with h the height of the body's centre over the floor (the centre runs on the smaller circle).

A follower steers by the distance beside the path and by the heading: every 0.4 s it asks the frozen firmware (3.7.0, set 8) for the turn that brings its course to
the path's heading 0.6 s ahead, less atan(K e / (v + V0)) for the e metres it is beside the line. It knows its place as the robot would: counted from the wheel and
the gyro, with a gyro scale 1 % off and 2 deg a minute of drift (one sigma). The firmware cannot be told a speed or a rate of turning, only turns and drives, so this
is an outer loop over today's arcs: what the chip's own follower would gain on top is not measured here. What was measured of the orders on the way: turn orders add
up (the course is their sum); a new drive by distance ends the arc under way, and the next turn counts from the heading the robot has then; two frames in one tick
lose the first; an arc keeps the wheel rolling until it is made, so the path ends with "come home".

Compared with today's orders (flight 12's slalom and eight, as the app plays them) on the same robots: centimetres beside the line each was asked to follow,
tracks that cross a wall of the landing (3.15 m ahead, 0.65 m to each side, 0.5 m behind the start), falls, the share of the time leaning beyond 6 degrees,
seconds standing still.
"""
from __future__ import annotations

import argparse
import math
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import bench
from bench import DT, C, M

import build

MPS = M / DT
G, H = 9.81, 0.225                      # m/s2; m: the body's centre over the floor (g / 6.6^2, the rate at which a fall grows)
DS = 0.005                              # m between two points of a path
AHEAD, SIDE, BEHIND = 3.15, 0.65, 0.5   # m: the landing, from the rear centre
STEP = 0.4                              # s between two orders of the follower (at 0.1 s the frozen firmware follows worse: 19 deg rms for 5)
LOOK, K, V0 = 0.60, 1.2, 0.3            # s of path ahead whose heading is asked; 1/s for a metre beside the line; m/s
GAP = 10                                # ticks between two frames: 50 ms, as the app keeps them
QUARTER = 0.052                         # m: a quarter turn of the drive wheel
SET, TURNS, DRIVES = 8, 2, 3


def bump(angle: float, radius: float) -> np.ndarray:
    """Curvature (1/m) of a turn by so many degrees whose tightest point has this radius: a raised cosine, 2 angle radius long."""
    th = math.radians(angle)
    n = max(2, round(2.0 * abs(th) * radius / DS))
    u = (np.arange(n) + 0.5) / n
    return th / (n * DS) * (1.0 - np.cos(2.0 * np.pi * u))


def line(metres: float) -> np.ndarray:
    return np.zeros(round(metres / DS))


def eight(radius: float) -> np.ndarray:
    """A closed eight: the heading is 2.405 (1 - cos u) rad, so the curvature begins and ends at zero and the turning sums to nothing."""
    psi0 = 2.404826
    length = 2.0 * np.pi * psi0 * radius
    n = round(length / DS)
    u = 2.0 * np.pi * (np.arange(n) + 0.5) / n
    return psi0 * (2.0 * np.pi / length) * np.sin(u)


def teardrop(side: float, radius: float) -> list[np.ndarray]:
    """Round and back onto the line it came on, the other way: a turn away by q, round by 180 + 2 q, and away by q again; q is found so that it meets its line."""
    lo, hi = 20.0, 85.0
    for _ in range(40):
        q = 0.5 * (lo + hi)
        k = np.concatenate([bump(-q, radius), bump(180.0 + 2.0 * q, radius), bump(-q, radius)])
        psi = np.cumsum(k) * DS
        y = float(np.sum(np.sin(psi)) * DS)
        lo, hi = (q, hi) if y > 0.0 else (lo, q)
    return [side * bump(-q, radius), side * bump(180.0 + 2.0 * q, radius), side * bump(-q, radius)]


class Line:
    """A path from (0, 0) heading 0: its points, headings (rad) and curvatures, DS apart, with a straight metre after its end."""

    def __init__(self, kappa: np.ndarray):
        self.n = len(kappa)
        self.kappa = np.concatenate([kappa, np.zeros(round(1.0 / DS))])
        self.psi = np.cumsum(self.kappa) * DS - 0.5 * self.kappa * DS
        self.x = np.cumsum(np.cos(self.psi)) * DS
        self.y = np.cumsum(np.sin(self.psi)) * DS
        self.length = self.n * DS

    def beside(self, x: np.ndarray, y: np.ndarray, start: int = 0) -> tuple[np.ndarray, np.ndarray]:
        """For each point of a track: (metres to the left of the line, the index of the nearest point of the line), looked for forward from the point before."""
        e, at, k = np.empty(len(x)), np.empty(len(x), int), start
        for i in range(len(x)):
            lo, hi = k, min(len(self.x), k + 60)
            j = lo + int(np.argmin((self.x[lo:hi] - x[i]) ** 2 + (self.y[lo:hi] - y[i]) ** 2))
            k = j
            e[i] = -(x[i] - self.x[j]) * math.sin(self.psi[j]) + (y[i] - self.y[j]) * math.cos(self.psi[j])
            at[i] = j
        return e, at


def plan(kappa: np.ndarray, top: float, lean: float, up: float = 0.5, down: float = 0.8) -> tuple[np.ndarray, np.ndarray]:
    """The speed (m/s) and the lean (deg) along a path: as fast as the lean allows, reached and left with these m/s2, from standing to standing."""
    k = np.abs(kappa)
    t = math.tan(math.radians(lean))
    v = np.where(k > 1e-6, np.sqrt(G * t / np.maximum(1e-6, k * (1.0 - k * H * math.sin(math.radians(lean))))), top)
    v = np.minimum(v, top)
    v[0] = v[-1] = 0.05
    for i in range(1, len(v)):
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2.0 * up * DS))
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2.0 * down * DS))
    leans = np.zeros(len(v))
    for i in range(len(v)):
        q = 0.0
        for _ in range(4):
            q = math.atan(v[i] ** 2 * k[i] * (1.0 - k[i] * H * math.sin(q)) / G)
        leans[i] = math.degrees(q)
    return v, leans


FIGURES = {
    # the smooth path; today's orders (radius cm, the roll's quarters and seconds, the arcs' degrees); where it begins (m to the left of the rear centre)
    "slalom": {"path": lambda: np.concatenate([line(0.25), bump(45, 0.20), bump(-90, 0.20), bump(90, 0.20), bump(-45, 0.20), line(0.15)]),
               "radius": 20, "today": {"radius": 30, "roll": (12, 0.6), "arcs": (45, -90, 90, -45)}, "left": 0.0},
    "eight": {"path": lambda: np.concatenate([line(0.10), eight(0.15), line(0.05)]),
              "radius": 15, "today": {"radius": 15, "roll": (6, 0.3), "arcs": (360, -360)}, "left": 0.07},
    # the ride as one path: out in a slalom, round in a teardrop to the left, straight back along its own line, round in a teardrop to the right: its turning sums
    # to nothing, and it ends 0.75 m ahead of where it began, facing as it began
    "ride": {"path": lambda: np.concatenate([line(0.25), bump(45, 0.20), bump(-90, 0.20), bump(90, 0.20), bump(-45, 0.20), line(0.05), *teardrop(1, 0.26), line(1.20),
                                             *teardrop(-1, 0.26), line(0.10)]),
             "radius": 20, "today": None, "left": 0.0},
}


class Own:
    """Where the robot believes it is: counted from the wheel's way and the gyro's heading, with the gyro's scale and drift a little off."""

    def __init__(self, f: bench.Flight, rng: np.random.Generator, row: np.ndarray):
        self.scale, self.drift = 1.0 + 0.01 * rng.standard_normal(), 2.0 / 60.0 * rng.standard_normal()
        self.yaw0, self.way, self.x, self.y, self.t = row[C["yaw"]], row[C["way"]], 0.0, 0.0, 0.0

    def take(self, log: np.ndarray) -> tuple[float, float, float]:
        for row in log:
            self.t += DT
            psi = math.radians((row[C["yaw"]] - self.yaw0) * self.scale + self.drift * self.t)
            d = (row[C["way"]] - self.way) * M
            self.way = row[C["way"]]
            self.x += d * math.cos(psi)
            self.y += d * math.sin(psi)
        return self.x, self.y, psi


def waits(f: bench.Flight, logs: list, least: float, done, most: float = 30.0) -> None:
    t = 0.0
    while not f.over and t < most:
        logs.append(f.run(4))
        t += 4 * DT
        if t >= least and done(logs[-1][-1]):
            return


def fly_today(f: bench.Flight, fig: dict) -> tuple[np.ndarray, int]:
    """Today's orders, as the app plays them: the radius, a drive by distance, the arcs one after the other. Returns the log and the tick of the first arc's order."""
    today = fig["today"]
    logs: list = []
    f.order(0x67, 0x0200 | today["radius"])
    logs.append(f.run(80))
    f.order(0x65, today["roll"][0])
    logs.append(f.run(round(today["roll"][1] / DT)))
    first = sum(len(x) for x in logs)
    for deg in today["arcs"]:
        if f.over:
            break
        f.order(0x10, round(deg * 10))
        waits(f, logs, 0.4, lambda row: not int(row[C["flags"]]) & 32)
    waits(f, logs, 0.4, lambda row: not int(row[C["flags"]]) & 16384)
    return np.concatenate(logs), first


def fly_path(f: bench.Flight, fig: dict, path: Line, rng: np.random.Generator) -> tuple[np.ndarray, int]:
    """The follower: the path's heading a little ahead, less the way back to the line, asked as turns every STEP seconds while one drive by distance rolls."""
    logs: list = []
    f.order(0x67, 0x0200 | fig["radius"])
    logs.append(f.run(80))
    first = sum(len(x) for x in logs)
    own = Own(f, rng, logs[-1][-1])
    asked, at, ordered, rolled0, psi, e = 0.0, 0, 0.0, logs[-1][-1][C["way"]], 0.0, np.zeros(1)
    t = 0.0
    while not f.over and t < 60.0:
        left = path.length - at * DS
        rolled = (logs[-1][-1][C["way"]] - rolled0) * M
        if left <= 0.05:
            break
        anchor = False
        # the drive by distance: 2.08 m at most an order, the newest wins. It ends the arc under way (measured: the turn rolls on by 15 to 50 deg, and the next
        # turn order counts from the heading the robot has then), so it is ordered where the path is straightest, and a turn order follows it 50 ms later
        if ordered - rolled < min(left - 0.10, 0.45) or (ordered - rolled < min(left - 0.10, 1.0) and abs(path.kappa[at]) < 0.7):
            q = min(40, max(1, round(left / QUARTER)))
            f.order(0x65, q)
            ordered = rolled + q * QUARTER
            logs.append(f.run(GAP))
            if len(logs[-1]):
                _, _, psi = own.take(logs[-1])
            asked, anchor = math.degrees(psi), t > 0.0
        if t > 0.0:
            v = abs(logs[-1][-1][C["v"]]) * MPS
            ahead = min(len(path.psi) - 1, at + round(LOOK * max(v, 0.2) / DS))
            want = math.degrees(path.psi[ahead] - math.atan2(K * e[0], v + V0))
            inc = round((want - asked) * 10)                           # the firmware adds the turn orders up: the course is their sum
            if abs(inc) >= 5 or anchor:
                inc = inc if inc else 1
                f.order(0x10, inc)
                asked += inc / 10
        logs.append(f.run(round(STEP / DT)))
        t += STEP
        if not len(logs[-1]):
            break
        x, y, psi = own.take(logs[-1])
        e, j = path.beside(np.array([x]), np.array([y]), at)
        at = int(j[0])
    if not f.over:                                                     # at its end: "come home", as every block of a flight ends (an arc would keep the wheel rolling)
        logs.append(f.run(GAP))
        f.order(0x64, 0)
        logs.append(f.run(600))                                        # three seconds of the way home are looked at as well: does it leave the figure cleanly?
    return np.concatenate(logs), first


def one(job: tuple) -> dict:
    library, kind, number, name, how = job
    fig = FIGURES[name]
    f = bench.Flight(library, kind, number)
    up = f.up(4.0, SET, TURNS, DRIVES)
    roll0, pitch0 = np.median(up[-200:, C["roll"]]), np.median(up[-200:, C["pitch"]])
    path = Line(fig["path"]())
    rng = np.random.default_rng(number)
    log, first = fly_today(f, fig) if how == "today" else fly_path(f, fig, path, rng)
    if not len(log) or first >= len(log):
        return {"name": name, "how": how, "kind": kind, "fell": True, "beside": float("nan"), "most": float("nan"), "wall": False, "leans": 0.0, "stands": 0.0, "seconds": 0.0,
                "took": f.took_back, "top": 0.0, "wheels": 0.0, "off": float("nan")}
    # the track, in the frame of where it stood as the figure began (ahead, to the left), by the truth
    x0, y0, yaw0 = log[0, C["x"]], log[0, C["y"]], math.radians(log[0, C["yaw"]])
    dx, dy = log[:, C["x"]] - x0, log[:, C["y"]] - y0
    tx, ty = dx * math.cos(yaw0) + dy * math.sin(yaw0), -dx * math.sin(yaw0) + dy * math.cos(yaw0)
    if how == "today":
        # the line today's orders describe: from where and how it rolled as the first arc was asked, arcs of the asked radius, then straight on
        r = fig["today"]["radius"] / 100.0
        kappa = np.concatenate([np.full(max(1, round(abs(math.radians(a)) * r / DS)), math.copysign(1.0 / r, a)) for a in fig["today"]["arcs"]])
        ref = Line(kappa)
        px, py = tx[first:] - tx[first], ty[first:] - ty[first]
    else:
        ref, px, py = path, tx[first:], ty[first:]
    e, at = ref.beside(px, py)
    ended = int(np.argmax(at >= ref.n - 1)) if (at >= ref.n - 1).any() else len(at)
    e = e[:max(1, ended)]
    part = log[first:]
    lean = np.maximum(np.abs(part[:, C["roll"]] - roll0), np.abs(part[:, C["pitch"]] - pitch0))
    v = np.abs(part[:, C["v"]]) * MPS
    gx, gy = tx, ty + fig["left"]
    end = part[-1]
    psi_end = end[C["yaw"]] - log[first if how == "today" else 0, C["yaw"]] - math.degrees(ref.psi[-1])
    return {"name": name, "how": how, "kind": kind, "fell": bool(f.over or bench.fell(log)), "beside": float(np.sqrt(np.mean(e ** 2))), "most": float(np.abs(e).max()),
            "wall": bool((gx > AHEAD).any() or (gx < -BEHIND).any() or (np.abs(gy) > SIDE).any()), "leans": float((lean > 6.0).mean()), "stands": float((v < 0.05).sum() * DT),
            "seconds": len(part) * DT, "took": f.took_back, "top": float(v.max()), "wheels": float(np.abs(part[:, C["a"]] + part[:, C["b"]]).max()),
            "off": float(abs((psi_end + 180.0) % 360.0 - 180.0)), "reached": bool(ended < len(at)),
            "room": (float(gx.max()), float(-gx.min()), float(gy.max()), float(-gy.min()))}


def mid(values: list, digits: int = 1) -> str:
    a = np.array([x for x in values if not math.isnan(x)])
    return "-" if not len(a) else f"{np.median(a):.{digits}f} ({np.percentile(a, 90):.{digits}f})"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("robots", nargs="?", type=int, default=32)
    ap.add_argument("--figure", action="append")
    ap.add_argument("--plan", action="store_true", help="only the paths: their length, room, speed, lean and what the turning costs the reaction wheels")
    ap.add_argument("--first", type=int, default=7000)
    args = ap.parse_args()
    names = args.figure or list(FIGURES)
    print("ONE SMOOTH PATH instead of separate arcs: SIMULATED, the frozen 3.7.0 under set 8; the follower is an outer loop of the PC over the firmware's own arcs.")
    for name in names:
        fig = FIGURES[name]
        path = Line(fig["path"]())
        kappa = path.kappa[:path.n]
        v, leans = plan(kappa, 0.60, 12.0)
        seconds = float((DS / np.maximum(v, 0.05)).sum())
        turned = np.degrees(path.psi[:path.n])
        print(f"{name}: {path.length:.2f} m; room {path.x[:path.n].max() * 100:.0f} cm ahead, {-path.x[:path.n].min() * 100:.0f} behind, {(path.y[:path.n].max() + fig['left']) * 100:.0f} left, "
              f"{-(path.y[:path.n].min() + fig['left']) * 100:.0f} right of the rear centre; tightest {1 / np.abs(kappa).max() * 100:.0f} cm; planned at up to 0.6 m/s and 12 deg: {seconds:.1f} s, "
              f"lean beyond 6 deg in {100 * float(((leans > 6) * DS / np.maximum(v, 0.05)).sum()) / seconds:.0f} % of the time, {leans.max():.1f} deg at most; "
              f"the heading goes from {turned.min():+.0f} to {turned.max():+.0f} deg and ends at {turned[-1]:+.0f}: at 0.3 units of A + B a degree the wheels need {0.3 * (turned.max() - turned.min()):.0f} units of their range")
        if fig["today"]:
            arcs = fig["today"]["arcs"]
            run = np.cumsum(arcs)
            print(f"    today's orders: arcs of {', '.join(str(a) for a in arcs)} deg at {fig['today']['radius']} cm: the heading goes from {min(0, run.min()):+.0f} to {max(0, run.max()):+.0f} deg: "
                  f"{0.3 * (max(0, run.max()) - min(0, run.min())):.0f} units; the curvature jumps by {100 / fig['today']['radius']:.1f} to {200 / fig['today']['radius']:.1f} per m at each order")
    if args.plan:
        return 0
    library = str(build.build("path"))
    jobs = [(library, kind, number, name, how) for name in names for how in ("today", "path") if how == "path" or FIGURES[name]["today"]
            for kind in ("play11", "play10") for number in range(args.first, args.first + args.robots)]
    with Pool(8) as pool:
        rows = pool.map(one, jobs, chunksize=2)
    print(f"{2 * args.robots} robots a row ({args.robots} on each judge, play11 and play10), from {args.first}. In the middle of the robots, nine in ten within in brackets.")
    for name in names:
        for how in ("today", "path"):
            r = [x for x in rows if x["name"] == name and x["how"] == how]
            if not r:
                continue
            print(f"{name:7s} {'today`s arcs' if how == 'today' else 'one path':12s} | beside the line {mid([100 * x['beside'] for x in r])} cm rms, {mid([100 * x['most'] for x in r])} at most | "
                  f"crossed a wall {sum(x['wall'] for x in r):2d} of {len(r)} | fell {sum(x['fell'] for x in r):2d} | leaning beyond 6 deg {mid([100 * x['leans'] for x in r], 0)} % of the time | "
                  f"standing still {mid([x['stands'] for x in r])} s | {mid([x['seconds'] for x in r])} s in all | top {mid([x['top'] for x in r], 2)} m/s | A + B {mid([x['wheels'] for x in r], 0)} | "
                  f"heading at the end {mid([x['off'] for x in r], 0)} deg off | taken back {sum(x['took'] for x in r)} | reached its end {sum(x.get('reached', False) for x in r)} | "
                  f"floor, nine in ten within (the worst): " + ", ".join(
                      f"{np.percentile([x['room'][k] for x in r if 'room' in x], 90) * 100:.0f} ({max(x['room'][k] for x in r if 'room' in x) * 100:.0f}) {word}"
                      for k, word in enumerate(("ahead", "behind", "left", "right"))) + f" | by judge: walls {[sum(x['wall'] for x in r if x['kind'] == k) for k in ('play11', 'play10')]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
