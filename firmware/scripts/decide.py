# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Which version flies: two firmwares side by side on the owner's rule of F10 (2026-12-24). No robot.

    python firmware/scripts/decide.py [--old 2.5.0] [--new now] [--robots 24] [--json firmware/build/decide.json]
    python firmware/scripts/decide.py --one 2.5.0      # one version's figures alone

Both play flight 3's four runs in the owner's room (room.py: crooked starts, walls, the carpet) and on the open floor (motion.py --flight), on the same
simulated robots (motion.flight_robot: the tyre fitted to flights 1 and 2, fit_flights.py). The rule:

    The new version replaces the old one only if it is BETTER in the wait before a turn and in the drives that end early, and NO WORSE in jolt, in
    direction and place after the 24 turns of run 1, in home, and in whole runs in the room (at least 9 of 10).

"No worse" allows what so many robots cannot tell apart (SAME): a tenth of the figure and a small absolute amount. The exit status is 0 always: it
informs, the session decides and writes down why.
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
SAME = {"jolt": (0.10, 10.0), "peak": (0.15, 40.0), "faces": (0.10, 0.5), "place": (0.10, 0.02), "home": (0.10, 0.02), "home_deg": (0.10, 0.5)}


def library(version: str) -> str:
    if version == "now":
        return str(fwcore.build())
    import versions
    return str(versions.library(version))


def played(version: str, robots: int) -> dict:
    """One version's figures: the room's four runs and the same four on the open floor."""
    lib, late = library(version), delay_budget.budget()["expected_us"] / 1000
    motion.FLIGHT.clear()
    motion.FLIGHT.update(motion.FLIGHT3)
    in_room = [(name, delay_proof.FIRST + i, version) for name in motion.FLIGHT3 for i in range(robots)]
    in_open = [(name, delay_proof.FIRST + i, late) for name in motion.FLIGHT3 for i in range(robots)]
    with Pool(os.cpu_count() or 4, initializer=room.prepare, initargs=(lib,)) as pool:
        rows = pool.map(room.one, in_room, chunksize=1)
        flown = pool.map(motion.flight_job, in_open, chunksize=1)
    out: dict = {"version": version, "robots": robots, "room": {}, "rows": rows}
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
    def jolt(f: dict, which: str) -> float:
        return max(f["room"][n]["silk"]["turn"].get(which) or 0.0 for n in motion.FLIGHT3)

    def spent(f: dict) -> float:
        d = f["open"]["drives"].get("1") or {"n": 0, "early": 0}
        return d["early"] / max(1, d["n"])

    def home(f: dict, k: int) -> float:
        return max(f["room"][n]["from_home_m"][k] for n in (BACK, SQUARE, WALL) if f["room"][n]["from_home_m"])

    def home_deg(f: dict) -> float:
        return max(f["room"][n]["faces_deg"][0] for n in (BACK, SQUARE, WALL) if f["room"][n]["faces_deg"])

    lines = [
        ("better: the wait before a turn moves, s (the middle of all runs)", old["wait_turn"]["middle"], new["wait_turn"]["middle"], new["wait_turn"]["middle"] < old["wait_turn"]["middle"]),
        ("better: dashes that end early, wheels spent (share)", spent(old), spent(new), spent(new) < spent(old)),
        ("no worse: a turn's jolt, deg/s2 (the roughest run)", jolt(old, "jolt"), jolt(new, "jolt"), no_worse(jolt(new, "jolt"), jolt(old, "jolt"), "jolt")),
        ("no worse: a turn's peak, deg/s2", jolt(old, "jolt_peak"), jolt(new, "jolt_peak"), no_worse(jolt(new, "jolt_peak"), jolt(old, "jolt_peak"), "peak")),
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
                       + f"; walls {r['walls']}, spent {r['spent']}; turn jolt {s.get('jolt') or 0:.0f} (peak {s.get('jolt_peak') or 0:.0f}), steps {s.get('step_ab') or 0:.0f}; wander {r['standing'].get('wander') or 0:.1f}, sway {r['standing'].get('sway') or 0:.2f}"
                       + (f"; ended early: {r['ended']}" if r["ended"] else ""))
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
    args = parser.parse_args()
    began = time.time()
    if args.one:
        one = played(args.one, args.robots)
        print("\n".join(told(one, one, verdict(one, one)).split("\n")[4 + 9:-2]))
        if args.json:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps({k: x for k, x in one.items() if k != "rows"}, indent=1, default=float) + "\n", encoding="utf-8", newline="\n")
        print(f"{time.time() - began:.0f} s")
        return 0
    old, new = played(args.old, args.robots), played(args.new, args.robots)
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
