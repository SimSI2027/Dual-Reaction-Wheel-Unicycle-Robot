# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Which version flies: two firmwares side by side on the owner's rule of F10 (2026-12-24). No robot.

    python firmware/scripts/decide.py [--old 2.5.0] [--new now] [--robots 24] [--json firmware/build/decide.json]
    python firmware/scripts/decide.py --one 2.5.0      # one version's figures alone
    python firmware/scripts/decide.py --first 71000    # other robots than the 70000 and following that every choice was made on

Both play flight 3's four runs in the owner's room (room.py: crooked starts, walls, the carpet) and on the open floor (motion.py --flight), on the same
simulated robots (motion.flight_robot: the tyre fitted to flights 1 and 2, fit_flights.py). The rule:

    F10: the new version replaces the old one only if it is BETTER in the wait before a turn and in the drives that end early, and NO WORSE in jolt,
    in direction and place after the 24 turns of run 1, in home, and in whole runs in the room (at least 9 of 10).
    F11 (the owner, 2026-12-25), which is the rule now: the new version flies only if it is CLEARLY BETTER in clean turns (the hard kind: right after
    a drive and two the same way, turn_room.py --flight hard; clearly = ten in a hundred more) and NO WORSE in starts, drives, home, wall and whole
    runs: every line of F10's table, the two that had to be better now among them, and the start's jolt.
    F12 (the owner, 2026-12-25): on the BETTER model (the sensor's misfit of flights 1 to 3: motion.flight_robot, data pack results/restless.md), and
    CLEARLY BETTER IN STANDING too: the sway of the stands of the four runs, as the black box holds it, a tenth less at least.

"No worse" allows what so many robots cannot tell apart (SAME): a tenth of the figure and a small absolute amount. **Jolt is every moment silk.py
measures**: a turn, a drive's beginning, the end of a run and a touch at the wall, each run by itself, and the line shows the run in which the new
version compares worst. (Until 2.6.0 was built only the turn's jolt was in the table; a drive's beginning was rougher with it, and nobody saw. 2.6.1.)
The exit status is 0 always: it informs, the session decides and writes down why.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent)]

import delay_budget  # noqa: E402
import delay_proof  # noqa: E402
import motion  # noqa: E402
import room  # noqa: E402
import silk  # noqa: E402
from monte_carlo import fwcore  # noqa: E402

TURNS, BACK, SQUARE, WALL = motion.FLIGHT3
# what counts as the same: (share of the old figure, absolute), the larger of the two
FEW = 8   # runs: a kind of moment seen in fewer says nothing
SAME = {"jolt": (0.10, 10.0), "peak": (0.15, 40.0), "faces": (0.10, 0.5), "place": (0.10, 0.02), "home": (0.10, 0.02), "home_deg": (0.10, 0.5), "wait": (0.10, 0.05), "spent": (0.10, 0.02), "rocks": (0.10, 0.1)}
CLEARLY = 0.10  # "clearly better" in clean turns: ten turns in a hundred more


def library(version: str) -> str:
    if version == "now":
        return str(fwcore.build())
    import versions
    return str(versions.library(version))


def played(version: str, robots: int, first: int = delay_proof.FIRST) -> dict:
    """One version's figures: the room's four runs and the same four on the open floor."""
    lib, late = library(version), delay_budget.budget()["expected_us"] / 1000
    motion.FLIGHT.clear()
    motion.FLIGHT.update(motion.FLIGHT3)
    in_room = [(name, first + i, version) for name in motion.FLIGHT3 for i in range(robots)]
    in_open = [(name, first + i, late) for name in motion.FLIGHT3 for i in range(robots)]
    with Pool(os.cpu_count() or 4, initializer=room.prepare, initargs=(lib,)) as pool:
        rows = pool.map(room.one, in_room, chunksize=1)
        flown = pool.map(motion.flight_job, in_open, chunksize=1)
    import turn_room

    turns, hard_rows = turn_room.simulated(version, robots, first, list(motion.HARD), "landing")   # F11: the hard quarter turns, by the wheels' room
    turns = [m for m in turns if abs(m["deg"]) == 90 and not m.get("home_next")]
    kinds = {"drive": "right after a drive", "same": "the second of two the same way"}
    out: dict = {"version": version, "robots": robots, "room": {}, "rows": rows,
                 "hard": {"n": len(turns), "clean": sum(bool(m["clean"]) for m in turns), "whole": sum(r["how"] == "whole" for r in hard_rows), "of": len(hard_rows),
                          **{key: [sum(bool(m["clean"]) for m in turns if m["after"] == key), sum(m["after"] == key for m in turns)] for key in kinds}}}
    for name in motion.FLIGHT3:
        mine = [r for r in rows if r["pattern"] == name]
        whole = [r for r in mine if r["how"] == "whole"]
        out["room"][name] = {
            "whole": len(whole), "of": len(mine), "spent": int(sum(r["spent"] for r in mine)), "walls": int(sum(r["walls"] for r in mine)),
            "from_home_m": [float(np.median([r["from_home_m"] for r in whole])), float(max(r["from_home_m"] for r in whole))] if whole else None,
            "faces_deg": [float(np.median([abs(r["faces_deg"]) for r in whole])), float(max(abs(r["faces_deg"]) for r in whole))] if whole else None,
            "silk": {kind: silk.gather([r["moments"][kind] for r in mine if kind in r["moments"]]) for kind in ("start", "turn", "drive", "bump", "end")},
            "standing": silk.gather([{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")} for r in mine]),
            "ended": sorted((r["robot"], r["how"], r["step"], r["reason"]) for r in mine if r["how"] != "whole")}
    waits = [r["wait_turn"] for r in rows if r.get("wait_turn") is not None]
    out["wait_turn"] = {"middle": float(np.median(waits)), "by_run": [out["room"][n]["standing"].get("wait_turn") for n in motion.FLIGHT3], "most": float(max(waits))}
    out["whole"], out["of"] = sum(f["whole"] for f in out["room"].values()), sum(f["of"] for f in out["room"].values())
    drives = [m for r in flown for m in r["moves"] if m["kind"] == "drive"]
    turns = [m for r in flown for m in r["moves"] if m["kind"] == "turn"]
    out["open"] = {"whole": sum(r["how"] == "whole" for r in flown), "of": len(flown), "drives": {}, "turns": {}}
    for law in sorted({m["laws"][1] for m in drives}):
        mine = [m for m in drives if m["laws"][1] == law]
        early = [m for m in mine if m.get("ended") == "wheels used up"]
        out["open"]["drives"][str(law)] = {"n": len(mine), "early": len(early), "m": float(np.median([m["m"] for m in mine])), "heading": float(np.median([m["heading"] for m in mine]))}
    for law in sorted({m["laws"][0] for m in turns}):
        mine = [m for m in turns if m["laws"][0] == law and abs(m["deg"]) == 90]
        out["open"]["turns"][str(law)] = {"n": len(mine), "took": float(np.median([m["took"] for m in mine if m["took"] is not None] or [0.0])),
                                          "wrong_way": float(np.median([m["wrong_way"] for m in mine])), "over": float(np.median([m["over"] for m in mine])),
                                          "sweeps": float(np.mean([m["sweeps"] for m in mine])), "arrived": sum(1 for m in mine if m["arrived"])}
    return out


def no_worse(new: float, old: float, kind: str) -> bool:
    share, least = SAME[kind]
    return new <= old + max(share * abs(old), least)


def verdict(old: dict, new: dict) -> dict:
    """The rule, line by line: (what, old, new, holds)."""
    def jolt(kind: str, which: str, same: str) -> tuple[float, float, bool]:
        """(old, new, holds) of the run in which the new one compares worst; holds: no run is worse. A moment seen in fewer than FEW runs says nothing."""
        pairs = [(old["room"][n]["silk"][kind][which], new["room"][n]["silk"][kind][which]) for n in motion.FLIGHT3
                 if min(old["room"][n]["silk"][kind].get("n", 0), new["room"][n]["silk"][kind].get("n", 0)) >= FEW]
        if not pairs:
            return 0.0, 0.0, True
        a, b = max(pairs, key=lambda x: x[1] / max(1e-9, x[0]))
        return a, b, all(no_worse(y, x, same) for x, y in pairs)

    def clean(f: dict) -> float:
        return f["hard"]["clean"] / max(1, f["hard"]["n"])

    def spent(f: dict) -> float:
        d = f["open"]["drives"].get("1") or {"n": 0, "early": 0}
        return d["early"] / max(1, d["n"])

    def home(f: dict, k: int) -> float:
        return max(f["room"][n]["from_home_m"][k] for n in (BACK, SQUARE, WALL) if f["room"][n]["from_home_m"])

    def home_deg(f: dict) -> float:
        return max(f["room"][n]["faces_deg"][0] for n in (BACK, SQUARE, WALL) if f["room"][n]["faces_deg"])

    def stood(f: dict, key: str) -> float:
        return silk.gather([{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")} for r in f["rows"]]).get(key) or 0.0

    lines = [
        # F11's rule (the owner, 2026-12-25): clearly better in clean turns, by the wheels' room; no worse in starts, drives, home, wall and whole runs
        ("CLEARLY BETTER: clean quarter turns of the hard kind (after a drive, two the same way; brisk law), share", clean(old), clean(new), clean(new) >= clean(old) + CLEARLY),
        # F12's rule: and clearly better in standing
        ("CLEARLY BETTER (F12): sway in the stands of the four runs, deg (clearly: a tenth less)", stood(old, "sway"), stood(new, "sway"), stood(new, "sway") <= 0.9 * stood(old, "sway")),
        ("no worse: the drive wheel rocks in the stands, counts a tick", stood(old, "rocks"), stood(new, "rocks"), no_worse(stood(new, "rocks"), stood(old, "rocks"), "rocks")),
        ("no worse: the wait before a turn moves, s (the middle of all runs)", old["wait_turn"]["middle"], new["wait_turn"]["middle"],
         no_worse(new["wait_turn"]["middle"], old["wait_turn"]["middle"], "wait")),
        ("no worse: dashes that end early, wheels spent (share)", spent(old), spent(new), no_worse(spent(new), spent(old), "spent")),
        *((f"no worse: {what}, {'peak' if which == 'jolt_peak' else 'jolt'}, deg/s2", *jolt(kind, which, same))
          for kind, what in (("start", "the start"), ("turn", "a turn"), ("drive", "a drive's beginning"), ("end", "the end of a run"), ("bump", "a touch at the wall"))
          for which, same in (("jolt", "jolt"), ("jolt_peak", "peak"))),
        ("no worse: direction after 24 turns, deg (the middle)", old["room"][TURNS]["faces_deg"][0], new["room"][TURNS]["faces_deg"][0],
         no_worse(new["room"][TURNS]["faces_deg"][0], old["room"][TURNS]["faces_deg"][0], "faces")),
        ("no worse: place after 24 turns, m (the middle)", old["room"][TURNS]["from_home_m"][0], new["room"][TURNS]["from_home_m"][0],
         no_worse(new["room"][TURNS]["from_home_m"][0], old["room"][TURNS]["from_home_m"][0], "place")),
        ("no worse: home, m (the middle; the worst of runs 2 to 4)", home(old, 0), home(new, 0), no_worse(home(new, 0), home(old, 0), "home")),
        ("no worse: home, deg off", home_deg(old), home_deg(new), no_worse(home_deg(new), home_deg(old), "home_deg")),
        ("whole runs in the room, share (at least 0.9, and no fewer)", old["whole"] / old["of"], new["whole"] / new["of"],
         new["whole"] / new["of"] >= 0.9 and new["whole"] >= old["whole"] - max(1, round(0.02 * old["of"]))),
    ]
    return {"lines": [{"what": w, "old": float(a), "new": float(b), "holds": bool(ok)} for w, a, b, ok in lines], "new_flies": all(ok for *_, ok in lines)}


def told(old: dict, new: dict, v: dict) -> str:
    out = [f"{old['robots']} robots a run; old {old['version']}, new {new['version']}", "", f"| | {old['version']} | {new['version']} | |", "|---|---|---|---|"]
    out += [f"| {x['what']} | {x['old']:.2f} | {x['new']:.2f} | {'yes' if x['holds'] else '**NO**'} |" for x in v["lines"]]
    for f in (old, new):
        out += ["", f"{f['version']}: whole in the room {f['whole']} of {f['of']}; on the open floor {f['open']['whole']} of {f['open']['of']}; wait before a turn by run "
                + ", ".join("-" if w is None else f"{w:.2f}" for w in f["wait_turn"]["by_run"]) + f" s (longest {f['wait_turn']['most']:.1f})"]
        for name, r in f["room"].items():
            s = r["silk"]["turn"]
            out.append(f"   {name}: {r['whole']} of {r['of']}; home " + ("-" if not r["from_home_m"] else f"{r['from_home_m'][0]:.2f} m (worst {r['from_home_m'][1]:.2f}), {r['faces_deg'][0]:.1f} deg (worst {r['faces_deg'][1]:.1f})")
                       + f"; walls {r['walls']}, spent {r['spent']}; turn jolt {s.get('jolt') or 0:.0f} (peak {s.get('jolt_peak') or 0:.0f}), steps {s.get('step_ab') or 0:.0f}; "
                       + "; ".join(f"{kind} {r['silk'][kind]['jolt']:.0f} ({r['silk'][kind]['jolt_peak']:.0f})" for kind in ("drive", "end", "bump") if r["silk"][kind].get("n"))
                       + f"; waits {r['standing'].get('wait_turn') or 0:.2f} and {r['standing'].get('wait_drive') or 0:.2f} s; wander {r['standing'].get('wander') or 0:.1f}, sway {r['standing'].get('sway') or 0:.2f}"
                       + (f"; ended early: {r['ended']}" if r["ended"] else ""))
        out.append(f"   hard turns (turn_room.py --flight hard): clean {f['hard']['clean']} of {f['hard']['n']}; right after a drive {f['hard']['drive'][0]} of {f['hard']['drive'][1]}; "
                   f"the second of two the same way {f['hard']['same'][0]} of {f['hard']['same'][1]}; whole runs {f['hard']['whole']} of {f['hard']['of']}")
        out.append("   open floor: " + "; ".join(f"drive law {k}: {d['early']} of {d['n']} end early, {d['m']:.2f} m, heading {d['heading']:.1f}" for k, d in f["open"]["drives"].items()))
        out.append("   open floor: " + "; ".join(f"turn law {k} (quarter turns): {d['took']:.1f} s, wrong way {d['wrong_way']:.1f}, beyond {d['over']:.1f}, sweeps {d['sweeps']:.2f}, arrived {d['arrived']} of {d['n']}"
                                                  for k, d in f["open"]["turns"].items()))
    out += ["", f"THE NEW VERSION {'FLIES' if v['new_flies'] else 'DOES NOT REPLACE THE OLD ONE'} by the rule."]
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--old", default="2.5.0")
    parser.add_argument("--new", default="now")
    parser.add_argument("--robots", type=int, default=24)
    parser.add_argument("--one", help="only this version's figures, no verdict")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--first", type=int, default=delay_proof.FIRST, help="the first robot's number: others than those a version was made on")
    args = parser.parse_args()
    began = time.time()
    if args.one:
        one = played(args.one, args.robots, args.first)
        v = verdict(one, one)
        print("\n".join(told(one, one, v).split("\n")[4 + len(v["lines"]):-2]))
        if args.json:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps({k: x for k, x in one.items() if k != "rows"}, indent=1, default=float) + "\n", encoding="utf-8", newline="\n")
        print(f"{time.time() - began:.0f} s")
        return 0
    old, new = played(args.old, args.robots, args.first), played(args.new, args.robots, args.first)
    v = verdict(old, new)
    print(told(old, new, v))
    print(f"{time.time() - began:.0f} s")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps({"old": {k: x for k, x in old.items() if k != "rows"}, "new": {k: x for k, x in new.items() if k != "rows"}, "verdict": v}, indent=1, default=float) + "\n",
                             encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
