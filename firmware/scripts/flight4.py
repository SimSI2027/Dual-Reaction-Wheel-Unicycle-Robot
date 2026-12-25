# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Flight 4, foretold lap by lap: the owner's five runs on simulated robots, on his floor. No robot.

    python firmware/scripts/flight4.py [--robots 24] [--version now] [--gyro 1.5] [--only wall] [--json docs/firmware/figures/flight-4-by-lap.json]
    python firmware/scripts/flight4.py --flown <the day's recordings>     # after the flight: what the robot itself counted, leg by leg
    python firmware/scripts/flight4.py --self-test

Flight 4 (the owner, 2026-12-25): one run tests one thing, many times over, so that the data has statistics, and a run is judged lap by lap, so that
we see where an error starts and how it grows. The runs are motion.FLIGHT4; a lap ends at a mark of its pattern (an out-and-back lap, a turn on the
spot, a way to the wall and back). For every lap: how far the wheel is from where the run began, how far off the direction it should face, and how
far from the run's own line (through the start, the way the robot faced when the hands let go) and from the floor's middle line. The floor is
room.ROOMS["flight4"]: 3.65 by 1.3 m, hard on all sides, the tape on its middle line 1.3 m from the end wall it faces; set down up to 10 deg crooked, 10 cm off.

--gyro: the gyro's scale is not known to better than about this, per cent either way; a turn the robot counts as 180 deg is then not quite one, and
the robot cannot know. The patterns turn left and right in turn so that this does not add up; the figure shows what is left.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent), str(ROOT / "docs" / "research" / "data-pack" / "prep")]

SHOULD = {"lap": lambda i: 0.0, "back": lambda i: 0.0}          # deg it should face after the i-th mark of a run, by the kind of the mark
LAP_CM = 83.2                                                   # motion.LAP quarter turns of the drive wheel, 5.2 cm each
TURNS = {"Flight 4: turns the same way": [90] * 8 + [-90] * 8, "Flight 4: half and full turns": [180, -180, 360, -360, 180, -180, 360, -360]}


def three(values: list[float]) -> list[float]:
    """The middle, 9 in 10, the worst."""
    v = sorted(values)
    return [round(float(x), 2) for x in (statistics.median(v), v[min(len(v) - 1, int(0.9 * len(v)))], v[-1])] if v else []


def should_face(name: str, i: int) -> float:
    if name in TURNS:
        return (sum(TURNS[name][:i + 1]) + 180.0) % 360.0 - 180.0
    return 0.0


def gathered(name: str, rows: list[dict]) -> dict:
    whole = [r for r in rows if r["how"] == "whole"]
    out = {"robots": len(rows), "whole": len(whole), "seconds": round(statistics.median(r["seconds"] for r in rows)), "walls_touched": sum(r["walls"] for r in rows),
           "wheels_spent_in_a_drive": sum(r["spent"] for r in rows), "broke_off": [f"robot {r['robot']}: {r['how']} in step {r['step'] + 1} of {r['of']}, reason {r['reason']}" for r in rows if r["how"] != "whole"],
           "home_cm": three([100 * r["from_home_m"] for r in whole]), "laps": []}
    for i in range(max((len(r["course"]["laps"]) for r in rows), default=0)):
        got = [r["course"]["laps"][i] for r in rows if len(r["course"]["laps"]) > i]
        want = should_face(name, i)
        out["laps"].append({"lap": i + 1, "runs": len(got), "at_s": round(statistics.median(g["t"] for g in got), 1),
                            "from_start_cm": three([100 * g["from_start_m"] for g in got]),
                            "off_direction_deg": three([abs((g["faces_deg"] - want + 180.0) % 360.0 - 180.0) for g in got]),
                            "from_its_line_cm": three([100 * abs(g["beside_m"]) for g in got]),
                            "from_the_middle_line_cm": three([100 * abs(g["middle_m"]) for g in got])})
    out["furthest_from_the_middle_line_cm"] = three([100 * r["course"]["middle_m"] for r in rows])
    out["furthest_from_its_line_cm"] = three([100 * r["course"]["beside_m"] for r in rows])
    gone = [(abs(g) - 10 * LAP_CM) / 10.0 for r in rows for g in r["gone_mm"]]
    if gone:                                                    # a drive by distance (note 9): how far beyond its order the wheel stood, cm
        out["drives_by_distance"] = {"n": len(gone), "beyond_cm": three(gone), "short_cm_at_most": round(-min(gone), 1)}
    turns = [m for r in rows for m in r["turned"] if not m.get("home_next")]
    quarter = [m for m in turns if abs(m["deg"]) == 90]
    if quarter:
        out["quarter_turns"] = {"n": len(quarter), "clean": sum(m["clean"] for m in quarter), "seconds": three([m["took"] for m in quarter if m["took"] is not None]),
                                "wrong_way_deg": three([m["wrong_way"] for m in quarter])}
    other = [m for m in turns if abs(m["deg"]) != 90]
    if other:
        out["other_turns"] = {"n": len(other), "arrived": sum(m["took"] is not None for m in other), "seconds": three([m["took"] for m in other if m["took"] is not None]),
                              "sweeps": round(statistics.mean(m["sweeps"] for m in other), 2)}
    return out


def told(name: str, f: dict) -> None:
    print(f"\n{name}: whole {f['whole']} of {f['robots']}, {f['seconds']} s; walls touched {f['walls_touched']}, a drive's wheels spent {f['wheels_spent_in_a_drive']}; "
          f"home at the end {f['home_cm']} cm; furthest from the middle line {f['furthest_from_the_middle_line_cm']} cm, from its own line {f['furthest_from_its_line_cm']} cm")
    for line in f["broke_off"]:
        print("   " + line)
    for key in ("drives_by_distance", "quarter_turns", "other_turns"):
        if key in f:
            print(f"   {key}: {f[key]}")
    print("   lap  runs   at s | from the start, cm | off its direction, deg | from its line, cm | from the middle line, cm      (middle, 9 in 10, worst)")
    for lap in f["laps"]:
        print(f"   {lap['lap']:3d}  {lap['runs']:4d}  {lap['at_s']:5.1f} | {str(lap['from_start_cm']):18s} | {str(lap['off_direction_deg']):22s} | {str(lap['from_its_line_cm']):17s} | {lap['from_the_middle_line_cm']}")


def flown(lines: list[dict]) -> list[str]:
    """What the robot itself told of a recording's runs, leg by leg: every drive by distance (note 9), every "home" (note 8), every wall (2), touch
    from the side (10) and drive cut short by spent wheels (5), each with the place and the direction the robot counted then (notes 6 and 7: cm ahead
    and to the left of where the hands let go, degrees off the direction it had there). Its own count, not the truth: the gyro's drift is not in it."""
    import run_line

    said = {2: "a wall", 5: "wheels spent", 8: "home", 9: "drive by distance", 10: "touch from the side"}
    out = []
    for n, (began, ended) in enumerate(run_line.runs_of(lines), 1):
        notes = [x for x in lines if x["k"] == "fn" and began <= x["t"] <= ended + 1.0]
        legs = [x for x in notes if x["what"] in said]
        if not any(x["what"] in (8, 9) for x in legs):
            continue
        out += ["", f"Run {n}, {ended - began:.0f} s: what the robot counted", "",
                "| At s | What | Its two numbers | Place: ahead, left, cm | From the start, cm | Faces, deg off |", "|---|---|---|---|---|---|"]
        for x in legs:
            place = next((y for y in notes if y["what"] == 6 and y["t"] >= x["t"]), None) or next((y for y in reversed(notes) if y["what"] == 6), None)
            faces = next((y for y in notes if y["what"] == 7 and y["t"] >= x["t"]), None) or next((y for y in reversed(notes) if y["what"] == 7), None)
            two = {9: f"rolled {x['a'] / 10:.1f} cm, {x['b'] / 10:.1f} cm beside its line", 8: f"{x['a'] / 10:.1f} cm from home, {x['b'] / 10:.1f} deg off",
                   10: f"{x['a'] / 10:.1f} deg turned, {x['b'] / 10:.1f} deg off or to go"}.get(x["what"], f"{x['a']}, {x['b']}")
            out.append(f"| {x['t'] - began:.1f} | {said[x['what']]} | {two} | {'-' if place is None else f'{place['a']}, {place['b']}'} | "
                       f"{'-' if place is None else f'{(place['a'] ** 2 + place['b'] ** 2) ** 0.5:.0f}'} | {'-' if faces is None else f'{faces['a'] / 10:.1f}'} |")
    return out


def self_test() -> int:
    """One simulated robot flies the first run; its notes, written as the app records them, are read back leg by leg."""
    import delay_budget
    import delay_proof
    import monte_carlo
    import motion
    import room
    import scenario
    from monte_carlo import fwcore

    room.prepare(str(fwcore.build()))
    name, number = "Flight 4: out and back", 70003
    p, extra = motion.flight_robot(number)
    place = room.ROOMS["flight4"]
    floor = {"at": room.GO + 0.5, "do": "room", "long": place["long"], "wide": place["wide"], "start": (place["behind"] - place["long"] / 2, 0.0), "heading": 0.0, "hard": scenario.HARD_WALL}
    actions = [{"at": room.GO, "do": "start"}, {"at": room.GO, "do": "hold", "value": False}, floor, {"at": room.GO + 1.0, "do": "pattern", "steps": motion.PATTERNS[name]}]
    rec = scenario.play(monte_carlo.FIRMWARE[0], {"title": name, "duration_s": room.GO + room.RUN_MOST, "robot": {}, "actions": actions}, stop_after_run=1.0, params=p,
                        roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1],
                        delay_ticks=delay_budget.budget()["expected_us"] / 5000, seed=number)
    assert delay_proof.FIRST                                      # (the import prepares the robots' numbers)
    end = len(rec.t) * 0.005
    lines = [{"k": "state", "t": room.GO, "running": True}, *({"k": "fn", "t": t, "what": what, "a": a, "b": b} for t, what, a, b in rec.told), {"k": "state", "t": end, "running": False}]
    lines.sort(key=lambda x: x["t"])
    text = flown(lines)
    print("\n".join(text))
    legs = [line for line in text if "drive by distance" in line]
    good = len(legs) == 12 and any("| home |" in line for line in text) and all(abs(float(line.split("rolled ")[1].split(" cm")[0])) > 70 for line in legs)
    print("\nself-test:", "ok: 12 drives by distance and home, read back from the notes" if good else "FAILED")
    return 0 if good else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--flown", nargs="+", type=Path, help="recordings of the day (a folder or files): what the robot itself counted, leg by leg; nothing is simulated")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--robots", type=int, default=24)
    parser.add_argument("--version", default="now")
    parser.add_argument("--first", type=int, default=70001)
    parser.add_argument("--gyro", type=float, default=0.0, help="per cent the gyro's scale may be off, either way")
    parser.add_argument("--only", nargs="*", help="only the runs whose name holds one of these words")
    parser.add_argument("--study", default="", metavar="NAME=VALUE[,NAME=VALUE]", help="today's firmware with other numbers (as turn_room.py --study)")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if args.flown:
        import flight_report

        for file, lines in flight_report.recordings_of(args.flown):
            print(f"\n## {file}")
            print("\n".join(flown(lines)))
        return 0
    os.environ["ROOM_GYRO"] = str(args.gyro)                    # room.py reads it when a worker loads it
    import motion
    import turn_room

    began = time.time()
    names = [n for n in motion.FLIGHT4 if not args.only or any(x in n for x in args.only)]
    _turns, rows = turn_room.simulated(args.version, args.robots, args.first, names, "flight4", weights={}, defines=tuple(x for x in args.study.split(",") if x))
    out = {"version": args.version, "robots": args.robots, "gyro_scale_off_per_cent": args.gyro, "figures": "middle, 9 in 10, worst", "runs": {}}
    print(f"firmware {args.version}, {args.robots} robots a run, on the landing (3.65 by 1.3 m); the gyro's scale off by up to {args.gyro} per cent")
    for name in names:
        out["runs"][name] = gathered(name, [r for r in rows if r["pattern"] == name])
        told(name, out["runs"][name])
    print(f"\n{time.time() - began:.0f} s")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
        print("wrote", args.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
