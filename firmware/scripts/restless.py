# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Why a standing robot is restless (F12): every stand of flights 1 to 3, what its turns leave behind, and the same of simulated runs. No robot.

    python firmware/scripts/restless.py                         every stand flown, by flight; what a turn leaves in the angles, the wheels and the place
    python firmware/scripts/restless.py --sim [--robots 16]     the same of today's firmware on simulated robots that play flight 3's patterns on the landing
    python firmware/scripts/restless.py --sim --version 2.6.1   ... of an older firmware (versions.py)
    python firmware/scripts/restless.py --held-out              also the run that is held out (flight 3's last start), by itself
    python firmware/scripts/restless.py --fit                   the size of the sensor's misfit in the model, by a grid, against flight 3 without the held-out run
    python firmware/scripts/restless.py --beginning [--sim --version 2.6.1]   the first seconds after the motors came on: how far off its upright, what the catch costs
    python firmware/scripts/restless.py --json <file>

A stand is a stretch between two moves, from half a second after one is over (silk.spans_of) to the next order, not the first 3 s after the hands and not
the last; cut into pieces of 4 s of fast data at 25 a second (RESTLESS_PIECE: another length; 2.6 gives 78 flown pieces). Of each piece:
  sway        deg: root mean square of the lean front to back and sideways about their own mean (silk.py's figure), as the firmware believes them
  rocks       counts a tick: root mean square of the drive wheel's speed
  travel      counts: how far the wheel goes to and fro, peak to peak (the patch of the tyre keeps its hold on the heading while this is small)
  slow share  the part of the movement's power below 0.6 Hz, of the pitch and of the wheel's speed (then 0.6 to 1.5, 1.5 to 3, above)
  wander      deg: the heading, peak to peak
  creep       deg of heading for a unit of A + B wound, in pieces where A + B changed by 6 or more

What a turn leaves (the finding, results/restless.md): the calm half seconds after turns, regressed on what is left of the turn (the heading's
changes, fading as the accelerometer's pull makes an error of that angle fade: FADES): the believed roll and pitch in per cent of the turn, and
the reaction wheels' difference A - B; and for every quarter turn asked standing, by its direction: where the drive wheel is 3 s later, the roll
and A - B. On a robot whose sensor fits, all of these are nothing (the model until F12: -0.06 per cent). MODEL_CROSS="roll,pitch" simulates
another sensor ("0,0": the model until F12); the flown one is world.FLOWN, with another size for each robot (motion.flight_robot).

The held-out run (HELD_OUT) was named before any model was changed; no number of the model is chosen from it.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent), str(ROOT / "docs" / "research" / "data-pack" / "prep")]

INCOMING = ROOT / "docs" / "research" / "data-pack" / "incoming"
FLIGHTS = {"flight 1": ("2026-12-24-a", "2026-12-24-b", "2026-12-24-c", "2026-12-24-d", "2026-12-24-e", "2026-12-24-f", "2026-12-24-g"),
           "flight 2": ("2026-12-24-h", "2026-12-24-i", "2026-12-24-j", "2026-12-24-k"), "flight 3": ("2026-12-25-a", "2026-12-25-b"), "flight 4": ("2026-12-26-a",)}
FITTED = ("flight 1", "flight 2", "flight 3")   # the model was fitted to these; flight 4 (2.9.0) stands beside them, and nothing is fitted to it
HELD_OUT = ("2026-12-25-b", 2)      # flight 3's last start (the third run of the second recording), as F11 held it out
PIECE = float(os.environ.get("RESTLESS_PIECE", "4"))   # s
AFTER, BEFORE = 0.5, 0.1            # s: a stand begins so long after a move is over (silk.spans_of: a turn has stood within 5 deg, a drive's last frame is 2 s old) and ends so long before the next order
RATE = 25.0
N = int(PIECE * RATE)
EDGES = (0.6, 1.5, 3.0)             # Hz
BANDS = ("under 0.6 Hz", "0.6 to 1.5", "1.5 to 3", "above 3")
SIM_PATTERNS = tuple(x for x in os.environ.get("RESTLESS_PATTERNS", "Flight 3: turns;Flight 3: brisk after drives").split(";"))


def pieces_of(lines: list[dict], began: float, ended: float) -> list[dict]:
    """Every stand of one run, in pieces of PIECE s at 25 a second: arrays of pitch, roll, yaw (deg), drive (counts a tick), both = A + B, apart = A - B."""
    import silk

    fd = [x for x in lines if x["k"] == "fd" and began <= x["t"] <= ended]
    if len(fd) < 100:
        return []
    every = fd[0].get("every", 8)
    step = max(1, round(8 / every))
    t = np.array([x["t"] for x in fd])
    busy = np.zeros(len(t), bool)
    for a, b in silk.spans_of(lines, began, ended):
        busy |= (t > a - BEFORE) & (t < b + AFTER)
    busy |= (t < began + 3.0) | (t > ended - 1.0)        # the first 3 s are the hands and the catch: they are point 5's, not a stand
    ticks = np.array([x["tick"] for x in fd])
    busy[1:] |= np.diff(ticks) != every                          # a frame that did not arrive ends a piece
    yaw = np.array([x["yaw"] for x in fd], float)
    yaw[1:] -= np.cumsum(np.round(np.diff(yaw) / 163.84) * 163.84) if np.abs(np.diff(yaw)).max(initial=0) > 100 else 0.0
    col = {k: np.array([x[k] for x in fd], float) for k in ("pitch", "roll", "drive", "fly_a", "fly_b")}
    out, i, n = [], 0, N * step
    while i + n <= len(t):
        if busy[i:i + n].any():
            i += int(np.argmax(busy[i:i + n])) + 1
            continue
        sl = slice(i, i + n)
        mean = lambda x: x[sl].reshape(N, step).mean(1)          # noqa: E731  (50 a second: two rows are one)
        out.append({"t": float(t[i] - began), "pitch": mean(col["pitch"]), "roll": mean(col["roll"]), "yaw": yaw[sl][step - 1::step], "drive": mean(col["drive"]),
                    "both": mean(col["fly_a"] + col["fly_b"]), "apart": mean(col["fly_a"] - col["fly_b"])})
        i += n
    return out


def shares(x: np.ndarray) -> np.ndarray:
    """The power of x about its mean in the four bands, as shares of all of it. A straight drift over the piece is taken out first: it is no swing."""
    k = np.arange(len(x))
    x = x - np.polyval(np.polyfit(k, x, 1), k)
    power, f = np.abs(np.fft.rfft(x)[1:]) ** 2, np.fft.rfftfreq(len(x), 1.0 / RATE)[1:]
    total = power.sum()
    if total <= 0:
        return np.zeros(4)
    return np.array([power[f < EDGES[0]].sum(), power[(f >= EDGES[0]) & (f < EDGES[1])].sum(), power[(f >= EDGES[1]) & (f < EDGES[2])].sum(), power[f >= EDGES[2]].sum()]) / total


def band_rms(x: np.ndarray) -> np.ndarray:
    """Root mean square of x in each band (the same detrending), in x's own unit."""
    k = np.arange(len(x))
    x = x - np.polyval(np.polyfit(k, x, 1), k)
    return np.sqrt(shares(x) * np.mean(x ** 2))


def figures_of(piece: dict) -> dict:
    travel = np.cumsum(piece["drive"]) * 8.0
    wound = float(piece["both"][-5:].mean() - piece["both"][:5].mean())
    turned = float(piece["yaw"][-5:].mean() - piece["yaw"][:5].mean())
    return {"sway": float(np.hypot(np.std(piece["pitch"]), np.std(piece["roll"]))), "pitch_sd": float(np.std(piece["pitch"])), "roll_sd": float(np.std(piece["roll"])),
            "rocks": float(np.sqrt(np.mean(piece["drive"] ** 2))), "travel": float(np.ptp(travel)), "wander": float(np.ptp(piece["yaw"])),
            "pitch_bands": shares(piece["pitch"]).tolist(), "drive_bands": shares(piece["drive"]).tolist(), "roll_bands": shares(piece["roll"]).tolist(),
            "pitch_rms": band_rms(piece["pitch"]).tolist(), "drive_rms": band_rms(piece["drive"]).tolist(),
            "net_mean": float(np.mean(piece["drive"])), "drive_sd": float(np.std(piece["drive"])), "wound": wound, "turned": turned, "both": float(np.mean(piece["both"])), "apart": float(np.mean(piece["apart"])), "lean": float(np.mean(piece["pitch"]))}


def gather(figs: list[dict]) -> dict:
    if not figs:
        return {"pieces": 0}
    mid = lambda key: float(np.median([f[key] for f in figs]))                          # noqa: E731
    mean_bands = lambda key: (np.mean([f[key] for f in figs], axis=0)).tolist()         # noqa: E731
    rms_bands = lambda key: np.sqrt(np.mean(np.square([f[key] for f in figs]), axis=0)).tolist()   # noqa: E731
    wound = [f for f in figs if abs(f["wound"]) >= 6.0]
    return {"pieces": len(figs), "sway": mid("sway"), "pitch_sd": mid("pitch_sd"), "roll_sd": mid("roll_sd"), "rocks": mid("rocks"), "travel": mid("travel"), "wander": mid("wander"),
            "pitch_bands": mean_bands("pitch_bands"), "drive_bands": mean_bands("drive_bands"), "roll_bands": mean_bands("roll_bands"),
            "pitch_rms": rms_bands("pitch_rms"), "drive_rms": rms_bands("drive_rms"),
            "creep": float(np.median([abs(f["turned"] / f["wound"]) for f in wound])) if wound else None, "wound_pieces": len(wound),
            "travel_over_70": float(np.mean([f["travel"] > 70.0 for f in figs]))}


def told(name: str, g: dict) -> None:
    if not g.get("pieces"):
        print(f"{name:30s} no stand")
        return
    pct = lambda v: " ".join(f"{100 * x:3.0f}" for x in v)                                # noqa: E731
    print(f"{name:30s} {g['pieces']:4d} pieces  sway {g['sway']:.2f} (pitch {g['pitch_sd']:.2f} roll {g['roll_sd']:.2f})  rocks {g['rocks']:.1f}  travel {g['travel']:4.0f}  "
          f"wander {g['wander']:.1f}  pitch % {pct(g['pitch_bands'])}  wheel % {pct(g['drive_bands'])}  roll % {pct(g['roll_bands'])}  "
          f"pitch rms {' '.join(f'{x:.2f}' for x in g['pitch_rms'])}  wheel rms {' '.join(f'{x:.1f}' for x in g['drive_rms'])}  "
          f"creep {'-' if g['creep'] is None else format(g['creep'], '.3f')} ({g['wound_pieces']})")


def flown(only_flight: str | None = None) -> dict:
    """Every stand flown: {flight: [figures of each piece, with its run]}; the held-out run under "held out" and in no flight."""
    import run_line

    out: dict = {name: [] for name in FLIGHTS}
    out["held out"] = []
    for flight, folders in FLIGHTS.items():
        if only_flight and flight != only_flight:
            continue
        for folder in folders:
            if not (INCOMING / folder).is_dir():
                continue
            lines = run_line.read(INCOMING / folder / "recording.jsonl.gz")
            for k, (began, ended) in enumerate(run_line.runs_of(lines)):
                for piece in pieces_of(lines, began, ended):
                    out["held out" if (folder, k) == HELD_OUT else flight].append({**figures_of(piece), "run": f"{folder} {k + 1}", "t": piece["t"]})
    return out


# ---------------------------------------------------------------- what a turn leaves in the angles the robot believes

FADES = (5.0, 1.25)                 # s: the accelerometer's pull on pitch and on roll while it runs (attitude.c: 0.2 and 0.8 a second)


def calm_seconds(lines: list[dict], began: float, ended: float) -> np.ndarray | None:
    """Every calm second of a run, in steps of half a second: (what the turns of the last seconds left: for pitch, for roll; pitch; roll; A - B). Calm: the
    wheel all but stands, the heading moves less than 3 deg. "What the turns left": the heading's changes, each fading with the accelerometer's pull."""
    fd = [x for x in lines if x["k"] == "fd" and began + 2.0 <= x["t"] <= ended - 1.0]
    if len(fd) < 200:
        return None
    dt = fd[0].get("every", 8) * 0.005
    yaw = np.array([x["yaw"] for x in fd], float)
    if np.abs(np.diff(yaw)).max() > 100:
        yaw[1:] -= np.cumsum(np.round(np.diff(yaw) / 163.84) * 163.84)
    col = {k: np.array([x[k] for x in fd], float) for k in ("pitch", "roll", "drive", "fly_a", "fly_b")}
    left = []
    for fades in FADES:
        keep, memory = np.exp(-dt / fades), np.zeros(len(yaw))
        for i, d in enumerate(np.diff(yaw)):
            memory[i + 1] = memory[i] * keep + d
        left.append(memory)
    n, out = int(round(1.0 / dt)), []
    for i in range(0, len(yaw) - n, n // 2):
        sl = slice(i, i + n)
        if abs(col["drive"][sl].mean()) < 0.8 and col["drive"][sl].std() < 1.5 and np.ptp(yaw[sl]) < 3.0 and col["pitch"][sl].std() < 0.4:
            out.append((left[0][sl].mean(), left[1][sl].mean(), col["pitch"][sl].mean(), col["roll"][sl].mean(), (col["fly_a"][sl] - col["fly_b"][sl]).mean()))
    return np.array(out) if len(out) >= 5 else None


def turn_shifts(lines: list[dict], began: float, ended: float) -> list[tuple]:
    """Every turn that was asked while the robot stood: (degrees asked; where the drive wheel is 3 s later, counts, + = it rolled on the way a turn to
    the left would be read as leaning; the roll just after the sweep against the second before; A - B likewise), each times the turn's direction."""
    import flight_report

    fd = [x for x in lines if x["k"] == "fd" and began <= x["t"] <= ended]
    if len(fd) < 50:
        return []
    every = fd[0].get("every", 8)
    n = int(200 / every)
    t = np.array([x["t"] for x in fd])
    yaw = np.array([x["yaw"] for x in fd], float)
    if np.abs(np.diff(yaw)).max() > 100:
        yaw[1:] -= np.cumsum(np.round(np.diff(yaw) / 163.84) * 163.84)
    col = {k: np.array([x[k] for x in fd], float) for k in ("roll", "drive", "fly_a", "fly_b")}
    apart, out = col["fly_a"] - col["fly_b"], []
    for move in flight_report.moves_of(lines, began, ended):
        if move["kind"] != "turn":
            continue
        a = int(np.searchsorted(t, move["t"]))
        b, pre = min(len(t), a + 3 * n), slice(max(0, a - n), a)
        if pre.stop - pre.start < n // 2 or b - a < 2 * n or abs(col["drive"][pre].mean()) > 1.5:
            continue
        turned = yaw[a:b] - yaw[a]
        if abs(turned[-1]) < 0.5 * abs(move["deg"]):
            continue
        way = float(np.sign(turned[-1]))
        there = a + int(np.argmax(way * turned > 0.9 * abs(turned[-1]))) + 1
        post = slice(there, min(len(t), there + n // 2))
        out.append((abs(move["deg"]), way * float(col["drive"][a:b].sum() * every), way * float(col["roll"][post].mean() - col["roll"][pre].mean()),
                    way * float(apart[post].mean() - apart[pre].mean()), abs(float(col["drive"][a:b].sum() * every))))
    return out


def shifts(rows: list[tuple]) -> dict:
    """Quarter turns only: the mean of each by the turn's direction, with its standard error; how far a turn moves the wheel either way (median)."""
    mine = np.array([r for r in rows if abs(r[0] - 90) < 1])
    if len(mine) < 4:
        return {"turns": len(mine)}
    mean = lambda k: (float(mine[:, k].mean()), float(mine[:, k].std() / np.sqrt(len(mine))))   # noqa: E731
    return {"turns": len(mine), "place": mean(1), "roll": mean(2), "apart": mean(3), "moved": float(np.median(mine[:, 4])), "place_sd": float(mine[:, 1].std())}


def shifts_told(name: str, f: dict) -> None:
    if f["turns"] < 4:
        return
    print(f"{name:26s} a quarter turn asked standing, by its direction ({f['turns']}): the wheel's place {f['place'][0]:+.0f} counts (se {f['place'][1]:.0f}; scatter {f['place_sd']:.0f}), roll {f['roll'][0]:+.2f} deg "
          f"(se {f['roll'][1]:.2f}), A - B {f['apart'][0]:+.1f} (se {f['apart'][1]:.1f}); it moves the wheel {f['moved']:.0f} counts either way")


ROLLS = ((0.0, 1.0), (1.0, 2.5), (2.5, 5.0), (5.0, 12.0))    # counts a tick: how fast the drive wheel rolls, as F11 cut it


def creeps(lines: list[dict], began: float, ended: float) -> list[tuple]:
    """How far the heading goes for a unit of A + B wound up or let down, outside a sweep: every second in which A + B changed by 8 or more while the
    heading moved slower than 25 deg/s all the time: (the wheel's mean speed, counts a tick, without its sign; deg a unit, + = the way the wheels push)."""
    fd = [x for x in lines if x["k"] == "fd" and began + 3.0 <= x["t"] <= ended - 1.0]
    if len(fd) < 100:
        return []
    dt = fd[0].get("every", 8) * 0.005
    n = int(round(1.0 / dt))
    yaw = np.array([x["yaw"] for x in fd], float)
    if np.abs(np.diff(yaw)).max() > 100:
        yaw[1:] -= np.cumsum(np.round(np.diff(yaw) / 163.84) * 163.84)
    both, drive = np.array([x["fly_a"] + x["fly_b"] for x in fd], float), np.array([x["drive"] for x in fd], float)
    out = []
    for i in range(0, len(yaw) - n, n):
        wound = both[i + n] - both[i]
        if abs(wound) >= 8.0 and np.abs(np.diff(yaw[i:i + n + 1])).max() / dt < 25.0:
            out.append((float(np.abs(drive[i:i + n]).mean()), float(-(yaw[i + n] - yaw[i]) / wound)))
    return out


def creep_table(rows: list[tuple]) -> dict:
    out = {}
    for a, b in ROLLS:
        mine = [c for v, c in rows if a <= v < b]
        out[f"{a:g} to {b:g}"] = {"seconds": len(mine), "creep": float(np.median(mine)) if mine else None, "mean": float(np.mean(mine)) if mine else None}
    return out


def creep_told(name: str, f: dict) -> None:
    print(f"{name:26s} the heading for a unit of A + B, by the wheel's rolling (counts a tick): "
          + "; ".join(f"{key}: {'-' if v['creep'] is None else format(v['creep'], '.3f')} ({v['seconds']} s)" for key, v in f.items()))


def leak(groups: list[np.ndarray]) -> dict:
    """How much of a turn is left in the pitch, the roll and A - B of the calm seconds after it: one slope for all runs, each run about its own mean.
    {name: (per cent of the turn, its standard error, seconds)}."""
    out = {}
    for name, cx, cy in (("pitch", 0, 2), ("roll", 1, 3), ("apart", 1, 4)):
        x = np.concatenate([g[:, cx] - g[:, cx].mean() for g in groups])
        y = np.concatenate([g[:, cy] - g[:, cy].mean() for g in groups])
        k = float(x @ y / (x @ x))
        rest = y - k * x
        out[name] = (100 * k, 100 * float(np.sqrt(rest @ rest / max(1, len(x) - len(groups) - 1) / (x @ x))), len(x))
    return out


def leak_flown() -> dict:
    import run_line

    out = {}
    for flight, folders in FLIGHTS.items():
        groups, turns, crept = [], [], []
        for folder in folders:
            if (INCOMING / folder).is_dir():
                lines = run_line.read(INCOMING / folder / "recording.jsonl.gz")
                for k, (began, ended) in enumerate(run_line.runs_of(lines)):
                    rows = None if (folder, k) == HELD_OUT else calm_seconds(lines, began, ended)
                    if rows is not None:
                        groups.append(rows)
                    if (folder, k) != HELD_OUT:
                        turns += turn_shifts(lines, began, ended)
                        crept += creeps(lines, began, ended)
        out[flight] = {**leak(groups), "shifts": shifts(turns), "creep": creep_table(crept)}
    return out


def leak_held_out() -> dict:
    """The held-out run alone: what its turns left. Nothing is fitted to it."""
    import run_line

    folder, k = HELD_OUT
    lines = run_line.read(INCOMING / folder / "recording.jsonl.gz")
    began, ended = run_line.runs_of(lines)[k]
    rows = calm_seconds(lines, began, ended)
    return {**leak([rows] if rows is not None else []), "shifts": shifts(turn_shifts(lines, began, ended)), "creep": creep_table(creeps(lines, began, ended))}


def leak_told(name: str, f: dict) -> None:
    print(f"{name:26s} left of a turn in the calm seconds after it: " + "; ".join(f"{key} {v[0]:+.2f} % (se {v[1]:.2f})" for key, v in f.items() if key in ("pitch", "roll", "apart"))
          + f"; {f['roll'][2]} half seconds")
    if "shifts" in f:
        shifts_told(name, f["shifts"])
    if "creep" in f:
        creep_told(name, f["creep"])


def sim_one(task: tuple) -> tuple[list[dict], np.ndarray | None]:
    import motion
    import room

    rec, _place, _crooked = room.played(task)
    runs = rec.runs()
    ended = runs[0][1] if runs and runs[0][1] is not None else len(rec.t) * 0.005
    lines = motion.lines_of(rec, 8, believed=True)               # what the robot's own fast data has: the angles it believes
    for x in lines:                                              # the box keeps an angle to 0.01 deg
        if x["k"] == "fd":
            x["pitch"], x["roll"], x["yaw"] = round(x["pitch"], 2), round(x["roll"], 2), round(x["yaw"], 2)
    return ([{**figures_of(piece), "run": f"{task[0]} {task[1]}", "t": piece["t"]} for piece in pieces_of(lines, motion.GO, ended)], calm_seconds(lines, motion.GO, ended),
            turn_shifts(lines, motion.GO, ended), creeps(lines, motion.GO, ended))


def simulated(version: str, robots: int, first: int, patterns=SIM_PATTERNS, where: str = "landing") -> tuple[list[dict], dict]:
    import room
    from monte_carlo import fwcore

    if version == "now":
        library = str(fwcore.build())
    else:
        import versions
        library = str(versions.library(version))
    tasks = [(name, first + i, version, where) for name in patterns for i in range(robots)]
    with Pool(min(len(tasks), os.cpu_count() or 4), initializer=room.prepare, initargs=(library,)) as pool:
        rows = pool.map(sim_one, tasks, chunksize=1)
    return [f for figs, _, _, _ in rows for f in figs], {**leak([calm for _, calm, _, _ in rows if calm is not None]), "shifts": shifts([x for _, _, turns, _ in rows for x in turns]),
                                                         "creep": creep_table([x for _, _, _, crept in rows for x in crept])}


FIT_TO = "flight 3"                 # the robot as it is now, with the firmware that is simulated (2.6.1); flights 1 and 2 are other days and other firmware
FIT_GRID = ((0.008, 0.010, 0.012, 0.014, 0.017, 0.020), (-0.004, -0.007, -0.010, -0.013, -0.016))


def misfit(flown_f: dict, sim_f: dict) -> tuple[float, list[str]]:
    """How far a simulated robot is from the flown one in the six figures a turn leaves, each in the flown figure's own standard errors (squared, summed)."""
    total, words = 0.0, []
    for name, a, b in (("roll left", flown_f["roll"], sim_f["roll"]), ("A-B left", flown_f["apart"], sim_f["apart"]), ("pitch left", flown_f["pitch"], sim_f["pitch"]),
                       ("place", flown_f["shifts"]["place"], sim_f["shifts"]["place"]), ("roll shift", flown_f["shifts"]["roll"], sim_f["shifts"]["roll"]),
                       ("A-B shift", flown_f["shifts"]["apart"], sim_f["shifts"]["apart"])):
        z = (b[0] - a[0]) / a[1]
        total += z * z
        words.append(f"{name} {b[0]:+.2f} ({a[0]:+.2f})")
    return total, words


def fit(robots: int, first: int, version: str) -> dict:
    """The size of what the sensor reads of a turn as roll and as pitch (world.FLOWN), by a grid: simulated robots play flight 3's patterns with each pair."""
    import delay_proof  # noqa: F401

    target, out = leak_flown()[FIT_TO], {}
    for roll in FIT_GRID[0]:
        for pitch in FIT_GRID[1]:
            os.environ["MODEL_CROSS"] = f"{roll},{pitch}"      # the worker processes build their robots with it (world.FLOWN)
            figs, left = simulated(version, robots, first)
            total, words = misfit(target, left)
            g = gather(figs)
            out[f"{roll},{pitch}"] = {"misfit": total, "left": left, "stands": g}
            print(f"cross {roll:.3f} {pitch:+.3f}: misfit {total:6.1f}  " + "; ".join(words) + f"  | stands: sway {g['sway']:.2f} rocks {g['rocks']:.1f} travel {g['travel']:.0f} wander {g['wander']:.1f}", flush=True)
    best = min(out, key=lambda k: out[k]["misfit"])
    print(f"the smallest misfit: MODEL_CROSS={best} ({out[best]['misfit']:.1f}); without any: see --sim with MODEL_CROSS=0,0")
    return {"best": best, "grid": out}


# ---------------------------------------------------------------- the first seconds after the motors came on (the order's point 5: a look, nothing more)

BEGINS = ("pitch at 0", "roll at 0", "pitch peak", "roll peak", "A peak", "B peak", "apart peak", "drive travel", "pitch rms 4 to 6", "roll rms 4 to 6", "quiet after")
QUIET = (0.7, 0.5, 4.0)


def beginning_of(lines: list[dict], began: float) -> dict | None:
    """The first 6 s of one run, from its fast data. The angles count from where they are 4 to 6 s later (the robot's own upright):
    at 0: deg off it in the first 0.15 s; peak: the furthest in 3 s; A, B, apart (A - B): the reaction wheels' fastest in 3 s; drive travel: counts to and fro in 3 s."""
    fd = [x for x in lines if x["k"] == "fd" and began <= x["t"] <= began + 6.0]
    if len(fd) < 60:
        return None
    t = np.array([x["t"] for x in fd]) - began
    col = {k: np.array([x[k] for x in fd], float) for k in ("pitch", "roll", "drive", "fly_a", "fly_b")}
    late, early, soon = t > 4.0, t < 0.15, t < 3.0
    if late.sum() < 10 or not early.any():
        return None
    out = {}
    for k in ("pitch", "roll"):
        x = col[k] - col[k][late].mean()
        out[f"{k} at 0"], out[f"{k} peak"], out[f"{k} rms 4 to 6"] = float(abs(x[early].mean())), float(np.abs(x[soon]).max()), float(np.sqrt((x[late] ** 2).mean()))
    out["A peak"], out["B peak"] = float(np.abs(col["fly_a"][soon]).max()), float(np.abs(col["fly_b"][soon]).max())
    out["apart peak"] = float(np.abs(col["fly_a"] - col["fly_b"])[soon].max())
    out["drive travel"] = float(np.ptp(np.cumsum(col["drive"][soon])) * fd[0].get("every", 8))
    # F13: from when on it stands quietly: the last moment the pitch is more than QUIET[0] deg, the roll more than QUIET[1] deg from where they are 4 to 6 s
    # later, or the drive wheel faster than QUIET[2] counts a tick (6: never within these 6 s)
    loud = (np.abs(col["pitch"] - col["pitch"][late].mean()) > QUIET[0]) | (np.abs(col["roll"] - col["roll"][late].mean()) > QUIET[1]) | (np.abs(col["drive"]) > QUIET[2])
    out["quiet after"] = float(t[np.nonzero(loud)[0][-1]]) if loud.any() else 0.0
    return out


def beginning_sim(task: tuple) -> dict | None:
    import motion
    import room

    rec, _place, _crooked = room.played(task)
    runs = rec.runs()                                                 # F13: the model's robot is raised into its start too: the run begins when the firmware takes it
    return beginning_of(motion.lines_of(rec, 8, believed=True), runs[0][0] if runs else motion.GO)


def beginnings_told(name: str, rows: list[dict | None]) -> dict:
    rows = [r for r in rows if r]
    out = {k: [round(float(np.median([r[k] for r in rows])), 2), round(float(np.percentile([r[k] for r in rows], 90)), 2)] for k in BEGINS} if rows else {}
    print(f"{name:<26s} {len(rows):3d} runs, the middle and 9 in 10: " + "; ".join(f"{k} {a:g} and {b:g}" for k, (a, b) in out.items()))
    return {"runs": len(rows), **out}


def beginnings(version: str | None, robots: int, first: int) -> dict:
    import run_line

    out = {}
    for flight, folders in FLIGHTS.items():
        rows = []
        for folder in folders:
            if (INCOMING / folder).is_dir():
                lines = run_line.read(INCOMING / folder / "recording.jsonl.gz")
                rows += [beginning_of(lines, began) for began, ended in run_line.runs_of(lines) if ended - began > 8]
        out[flight] = beginnings_told(flight, rows)
    if version:
        import room
        import versions
        from monte_carlo import fwcore

        library = str(fwcore.build() if version == "now" else versions.library(version))
        tasks = [(SIM_PATTERNS[0], first + i, version, "landing") for i in range(robots)]
        with Pool(min(len(tasks), os.cpu_count() or 4), initializer=room.prepare, initargs=(library,)) as pool:
            out["simulated " + version] = beginnings_told("simulated " + version, pool.map(beginning_sim, tasks, chunksize=1))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--beginning", action="store_true", help="the first seconds after the motors came on, flown, and with --sim simulated")
    parser.add_argument("--sim", action="store_true")
    parser.add_argument("--version", default="now")
    parser.add_argument("--robots", type=int, default=16)
    parser.add_argument("--first", type=int, default=7000)
    parser.add_argument("--held-out", action="store_true")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--fit", action="store_true", help="the size of the sensor's cross-axis reading, by a grid, against flight 3 (the held-out run left out)")
    args = parser.parse_args()
    if args.beginning:
        found = beginnings(args.version if args.sim else None, args.robots, args.first)
        if args.json:
            args.json.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
        return 0
    if args.fit:
        found = fit(args.robots, args.first, "2.6.1" if args.version == "now" else args.version)
        if args.json:
            args.json.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
        return 0
    print("bands: " + ", ".join(BANDS) + "; shares in per cent of each piece's power, the mean over pieces; rms: of all pieces together")
    out: dict = {}
    by_flight = flown()
    for name, figs in by_flight.items():
        if args.held_out or name != "held out":
            out[name] = gather(figs)
            told(name, out[name])
    everything = [f for name in FITTED for f in by_flight[name]]
    out["flown, fitted to"] = gather(everything)
    told("flights 1 to 3, fitted to", out["flown, fitted to"])
    out["left of a turn"] = leak_flown()
    for flight, f in out["left of a turn"].items():
        leak_told(flight, f)
    if args.held_out:
        out["left of a turn"]["held out"] = leak_held_out()
        leak_told("held out", out["left of a turn"]["held out"])
    if args.sim:
        import delay_proof  # noqa: F401
        figs, left = simulated(args.version, args.robots, args.first)
        out["simulated " + args.version] = gather(figs)
        told("simulated " + args.version, out["simulated " + args.version])
        out["left of a turn"]["simulated " + args.version] = left
        leak_told("simulated " + args.version, left)
    if args.json:
        args.json.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
