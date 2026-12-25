# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The owner's room, rebuilt (his order F9, 2026-12-24: "no crutches"): flight 3's four runs, played whole in it.

    python firmware/scripts/room.py [--robots 10] [--version 2.4.0] [--only turns] [--json firmware/build/room.json]

The room: 3 m of hard floor the way the robot is meant to face, 2.4 m wide, hard walls on three sides (plant_port.c's wall, as flight 2 met it), and on
the fourth side a carpet 1 m wide with a wall behind it: more to roll against on it, and a ridge at its edge. The robot begins in the middle of the hard
floor, up to 0.15 m off, and CROOKED by up to 20 degrees. Each simulated robot (motion.flight_robot: the bench robots without a cable, on the flight's
floor) plays each of the four runs once. A run is whole if the pattern was played to its end, "Come home" included, and the robot still stands.

It prints, for each run: whole of how many, how far from home and how many degrees off its first direction the robot really was at the end (the
simulation's truth, not the robot's own count), walls touched, and silk.py's smoothness figures. --version plays an older firmware (versions.py) in the
same room: it has no "Come home", so its runs end where the last move left them.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent)]

import delay_budget  # noqa: E402
import delay_proof  # noqa: E402
import monte_carlo  # noqa: E402
import motion  # noqa: E402
import silk  # noqa: E402
from monte_carlo import fwcore, scenario  # noqa: E402

GO = motion.GO
LONG, FLOOR_WIDE, CARPET_WIDE = 3.0, 2.4, 1.0
CARPET = (1.5, 14.0)          # on the carpet: rolling resistance (deg, dyn.ground); its edge: a ridge so steep (deg) over scenario.CARPET_EDGE
CROOKED, OFF = 20.0, 0.15     # deg and m: how far from square and from the middle a run may begin
RUN_MOST = 200.0
# F11: the floor flight 3 was flown on, and flight 4 will be: a landing 3.65 m long and 1.3 m wide, hard on all sides (banisters, walls, doors), no carpet. The robot
# begins in the middle of its width, 1.4 m from the end behind it, facing along it, up to 0.1 m off and crooked by up to 10 degrees (the heading after the hands
# let go was 0 to 5 deg on flight 3).
ROOMS = {"f9": None, "landing": {"long": 3.65, "wide": 1.3, "behind": 1.4, "crooked": 10.0, "off": 0.10}}
BOX = {"turn": (0.5, 1.0), "drive": (0.5, 1.0), "bump": (0.5, 1.0)}   # s before and after the moment, as the black box keeps them; start: 2 s; end: 3 s
ROUND_AB, ROUND_C = 28.0, 48.0                                        # PWM: what the black box keeps of a command


def prepare(library: str) -> None:
    delay_proof.prepare(library, monte_carlo.SLACK)


def figures(rec, i0: int, i1: int, sent: list, told: list) -> dict:
    """silk.py's figures of a simulated run, from windows as the black box cuts them. F10: a turn's window begins where the firmware's own black box
    begins it, half a second before the SWEEP, not before the order: until then a version that wound its wheels up first (2.5.0: 1.4 to 2.9 s) was
    measured while it stood, and one that swept at once (flight 2's, 2.6.0) while it swept. **A drive's window likewise** (2.6.1): from half a second
    before the firmware's own drive moment, the tick its plan begins to roll, not from the order. A dash that makes its wheels ready first stands
    for up to a second and more after the order, and a robot that stands rocks front to back at 110 to 180 deg/s2 by this measure, three times what it
    does rolling: cut at the order, the figure counted the wait as jolt. The wait is told beside it (waits: drive)."""
    truth, cmd, counts = np.array(rec.truth), np.array(rec.cmd, float), np.array(rec.counts, float)
    yaw = truth[:, 2]

    def rows(a: float, b: float) -> list[dict]:
        ka, kb = max(i0, round(a / silk.DT)), min(i1, round(b / silk.DT))
        return [{"pitch": truth[k, 1], "roll": truth[k, 0], "heading": yaw[k], "pwm_a": round(cmd[k, 0] / ROUND_AB) * ROUND_AB, "pwm_b": round(cmd[k, 1] / ROUND_AB) * ROUND_AB,
                 "pwm_c": round(cmd[k, 2] / ROUND_C) * ROUND_C} for k in range(ka, kb)]

    moments, asked, spans = [], [], []
    for t, name, value in sent:
        if name == "turn_by":
            moments.append(("turn", t)); asked.append({"t": t, "kind": "turn", "deg": value}); spans.append((t, t + 3.0))
        elif name in ("forward", "back"):
            moments.append(("drive", t)); asked.append({"t": t, "kind": "drive", "way": 1 if name == "forward" else -1}); spans.append([t, t + 3.0])
        elif name == "neutral" and spans and isinstance(spans[-1], list):
            spans[-1][1] = t + 1.0
        elif name == "come_home":
            spans.append((t, t + 60.0))
    asked.sort(key=lambda m: m["t"])
    spans = silk.spans_of(motion.lines_of(rec, 8), i0 * silk.DT, i1 * silk.DT)   # F11, as silk.py has a flight's: busy until a move is over, not until the next is asked
    swept = [t for t, kind in rec.notes.get("moments", []) if kind == 3]
    if swept:
        moments = [m for m in moments if m[0] != "turn"] + [("turn", t) for t in swept]
    rolled = [t for t, kind in rec.notes.get("moments", []) if kind == 5]
    if rolled:
        moments = [m for m in moments if m[0] != "drive"] + [("drive", t) for t in rolled]
    moments += [("bump", t) for t, what, _, _ in told if what == 2]
    out = {kind: [] for kind in ("start", "turn", "drive", "bump", "end")}
    out["start"].append(silk.moment(rows(i0 * silk.DT, i0 * silk.DT + 2.0)))
    out["end"].append(silk.moment(rows(i1 * silk.DT - 3.0, i1 * silk.DT)))
    for kind, t in moments:
        out[kind].append(silk.moment(rows(t - BOX[kind][0], t + BOX[kind][1])))
    ks = np.arange(i0, i1, 8)                                         # the fast data, 25 a second
    t25 = ks * silk.DT
    drive = np.array([counts[max(0, k - 7):k + 1, 2].mean() for k in ks])
    stood = silk.sway(t25, truth[ks, 1], truth[ks, 0], yaw[ks], drive, [tuple(s) for s in spans], i0 * silk.DT, i1 * silk.DT)
    return {"moments": {k: silk.gather(v) for k, v in out.items() if v}, **stood, **silk.waits(asked, t25, yaw[ks], drive)}


def turns_of(rec, began: float, ended: float) -> list[dict]:
    """Every turn of a simulated run as flight_report.py measures a flown one, from fast data at 25 a second as flight 3's: with the room its wheels had (spent),
    whether it was clean, and what came before it (after: "drive", "same" for a turn the same way, "other")."""
    import flight_report

    lines = motion.lines_of(rec, 8)
    fd, fn = [x for x in lines if x["k"] == "fd"], [x for x in lines if x["k"] == "fn"]
    counts = np.array(rec.counts, float)
    out, before = [], None
    for move in flight_report.moves_of(lines, began, ended):
        m = flight_report.measure(move, fd, fn)
        if m and m["kind"] == "turn":
            k = min(len(counts) - 1, round(m["t"] / silk.DT))
            out.append({**{key: v for key, v in m.items() if key not in ("until", "n", "kind")}, "rolls": float(counts[max(0, k - 20):k + 1, 2].mean()),
                        "after": "first" if before is None else "drive" if before["kind"] != "turn" else "same" if before["deg"] * m["deg"] > 0 else "other"})
        before = m or before
    return out


def one(task: tuple) -> dict:
    name, number, version, *where = task
    late = delay_budget.budget()["expected_us"] / 1000
    p, extra = motion.flight_robot(number)
    own = np.random.default_rng(770000 + number * 7 + list(motion.PATTERNS).index(name) - len(motion.FLIGHT))
    place = ROOMS[where[0]] if where else None
    if place:                                                         # F11: the landing, hard on all sides
        crooked, off = float(own.uniform(-place["crooked"], place["crooked"])), (float(own.uniform(-place["off"], place["off"])), float(own.uniform(-place["off"], place["off"])))
        room = {"at": GO + 0.5, "do": "room", "long": place["long"], "wide": place["wide"], "start": (place["behind"] - place["long"] / 2 + off[0], off[1]), "heading": crooked,
                "hard": scenario.HARD_WALL}
    else:
        crooked, off = float(own.uniform(-CROOKED, CROOKED)), (float(own.uniform(-OFF, OFF)), float(own.uniform(-OFF, OFF)))
        wide = FLOOR_WIDE + CARPET_WIDE
        room = {"at": GO + 0.5, "do": "room", "long": LONG, "wide": wide, "start": (off[0], -CARPET_WIDE / 2 + off[1]), "heading": crooked, "hard": scenario.HARD_WALL,
                "carpet": (wide / 2 - CARPET_WIDE, *CARPET)}
    actions = [{"at": GO, "do": "start"}, {"at": GO, "do": "hold", "value": False}, room, {"at": GO + 1.0, "do": "pattern", "steps": motion.PATTERNS[name]}]
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": name, "duration_s": GO + RUN_MOST, "robot": {}, "actions": actions}, stop_after_run=1.0, params=p,
                        roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1], delay_ticks=late / 5, seed=number)
    state = rec.notes.get("pattern_state", {})
    how, step, at = state.get("ended", ("time", state.get("at", 0), len(rec.t) * silk.DT))
    runs = rec.runs()
    i0 = round(GO / silk.DT)
    i1 = min(len(rec.t) - 1, round((runs[0][1] if runs and runs[0][1] is not None else len(rec.t) * silk.DT) / silk.DT))
    path = rec.notes["room"]["path"]
    home = next((x for x in path if x[0] >= GO), path[0])
    last = next((x for x in reversed(path) if x[0] <= i1 * silk.DT - 0.5), path[-1])
    truth = np.array(rec.truth)
    sent, told = rec.notes.get("sent", []), [x for x in rec.told]
    said = next(((a, b) for t, what, a, b in reversed(told) if what == 8), None)
    return {"pattern": name, "robot": number, "how": how, "step": step, "of": len(motion.PATTERNS[name]), "turned": turns_of(rec, GO, i1 * silk.DT), "seconds": at - GO, "reason": runs[0][2] if runs and runs[0][1] is not None else 0,
            "crooked": crooked, "from_home_m": math.hypot(last[1] - home[1], last[2] - home[2]), "faces_deg": float((truth[i1 - 100, 2] - truth[i0, 2] + 180) % 360 - 180),
            "said_mm": None if said is None else said[0], "said_deg": None if said is None else said[1] / 10,
            "walls": len(rec.notes.get("wall_hits", [])), "felt": sum(1 for x in told if x[1] == 2), "spent": sum(1 for x in told if x[1] == 5),
            "on_carpet_s": 0.0 if place else sum(1 for x in path if x[2] > FLOOR_WIDE + CARPET_WIDE - CARPET_WIDE - (FLOOR_WIDE + CARPET_WIDE) / 2) * 0.1,
            "came_home": any(n == "come_home" for _, n, _ in sent), **figures(rec, i0, i1, sent, told)}


def report(rows: list[dict], version: str) -> dict:
    out = {"version": version, "runs": {}}
    print(f"\nfirmware {version}: the room is {LONG} m of hard floor, {FLOOR_WIDE} m wide, a carpet beside it; starts crooked by up to {CROOKED:.0f} deg")
    for name in motion.FLIGHT3:
        mine = [r for r in rows if r["pattern"] == name]
        if not mine:
            continue
        whole = [r for r in mine if r["how"] == "whole"]
        f = {"robots": len(mine), "whole": len(whole), "seconds": float(np.median([r["seconds"] for r in mine])),
             "from_home_m": [float(np.median([r["from_home_m"] for r in whole])), float(max(r["from_home_m"] for r in whole))] if whole else None,
             "faces_deg": [float(np.median([abs(r["faces_deg"]) for r in whole])), float(max(abs(r["faces_deg"]) for r in whole))] if whole else None,
             "walls": int(sum(r["walls"] for r in mine)), "felt": int(sum(r["felt"] for r in mine)), "spent": int(sum(r["spent"] for r in mine)),
             "silk": {kind: silk.gather([r["moments"][kind] for r in mine if kind in r["moments"]]) for kind in ("start", "turn", "drive", "bump", "end")},
             "standing": silk.gather([{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")} for r in mine])}
        out["runs"][name] = f
        print(f"\n{name}: whole {len(whole)} of {len(mine)}, {f['seconds']:.0f} s; walls touched {f['walls']} (felt {f['felt']}), drives ended with wheels spent {f['spent']}")
        if whole:
            print(f"   at the end: {f['from_home_m'][0]:.2f} m from home (worst {f['from_home_m'][1]:.2f}), {f['faces_deg'][0]:.1f} deg off its first direction (worst {f['faces_deg'][1]:.1f})")
        for r in sorted((r for r in mine if r["how"] != "whole"), key=lambda r: r["robot"]):
            print(f"   robot {r['robot']}: {r['how']} in step {r['step'] + 1} of {r['of']} after {r['seconds']:.0f} s, reason {r['reason']}, crooked {r['crooked']:+.0f} deg, walls {r['walls']}")
        for kind in ("start", "turn", "drive", "bump"):
            if f["silk"][kind].get("n"):
                print("   " + silk.line(f"{kind} ({f['silk'][kind]['n']} runs)", f["silk"][kind]))
        print("   " + silk.line("standing and waits", {"jolt": None, **f["standing"]}))
    whole, runs = sum(f["whole"] for f in out["runs"].values()), sum(f["robots"] for f in out["runs"].values())
    out["whole"], out["of"] = whole, runs
    print(f"\nwhole runs in the room: {whole} of {runs}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--robots", type=int, default=10)
    parser.add_argument("--version", default="now")
    parser.add_argument("--only", nargs="*", help="only the runs whose name holds one of these words")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--workers", type=int, default=0)
    args = parser.parse_args()
    began = time.time()
    if args.version == "now":
        library = str(fwcore.build())
    else:
        import versions
        library = str(versions.library(args.version))
    names = [n for n in motion.FLIGHT3 if not args.only or any(x in n for x in args.only)]
    tasks = [(name, delay_proof.FIRST + i, args.version) for name in names for i in range(args.robots)]
    import os
    with Pool(args.workers or min(len(tasks), os.cpu_count() or 4), initializer=prepare, initargs=(library,)) as pool:
        rows = pool.map(one, tasks, chunksize=1)
    out = report(rows, args.version)
    out["rows"] = [{k: v for k, v in r.items()} for r in rows]
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"{time.time() - began:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
