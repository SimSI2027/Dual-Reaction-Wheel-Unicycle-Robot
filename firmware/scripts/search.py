# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Let the PC work (F12): try many settings of the stand, the turn and the let-down by simulated runs, on all cores. No robot.

    python firmware/scripts/search.py --minutes 45 [--robots 6] [--json firmware/build/search.json]
    python firmware/scripts/search.py --prove "LET_TO=10.0f,LET_TICKS=900" [--robots 24]      # a setting on robots it never saw, and on worse ones

A setting is today's firmware built with other numbers (-DNAME=VALUE, for the constants control.c and control_turn.c let a study set: SPACE). Each
setting plays the hard turns (right after a drive, two the same way: turn_room.py --flight hard) and flight 4's first two runs in the landing, on
the CHOOSING robots (motion.flight_robot, numbers from 81000), on the better model (the sensor's misfit of flights 1 to 3, another size for each robot).
The search: first every constant alone at each of its values, then the best ones together, then steps away from the best so far, until the time is up.

One number orders the settings (score): the share of clean hard turns, less what breaks: runs not played whole count ten times, sway, jolt and
the place after flight 4's laps count as far as they are worse than today's firmware. The order is only for the search: which version flies is
decided by decide.py, on other robots.

--prove plays the settings named (and today's firmware) on robots that no choice was made on (from 91000), and on worse ones: 1.6 times the belt's
slack, a floor that holds 0.65 times as much about the vertical, a balance point that moves by 2 deg in mid-run (ROBOT_WORSE).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import statistics
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "tests" / "model"), str(Path(__file__).resolve().parent)]

# the constants a study may set, with the values tried; the first of each is what the firmware has
SPACE = {
    # the let-down after a turn that was asked for
    "LET_TO": ("20.0f", "0.0f", "10.0f", "35.0f"),          # A + B it leaves in the wheels at most
    "LET_TICKS": ("600", "300", "1000"),                    # for so long at most
    "LET_SHORT": ("1.5f", "0.5f", "3.0f"),                  # deg short of its course it may leave the body
    "LET_OFF": ("2.5f", "1.2f", "4.0f"),                    # deg within which the let-down ends the turn
    "LET_BEYOND": ("4.0f", "2.0f", "7.0f"),                 # deg a sweep is planned beyond for it
    "LET_FROM": ("8.0f", "3.0f", "16.0f"),
    "WIND_CREEP": ("0.07f", "0.05f", "0.10f"),              # deg the body creeps for a unit wound
    # the turn
    "WIND_SURE": ("1.05f", "1.0f", "1.15f"),
    "HOLD_FLIGHT": ("85.0f", "65.0f", "105.0f"),            # units/s a wind-up begins with
    "OPPOSED_SPARE": ("-6.0f", "0.0f", "-12.0f"),
    "SW_UP": ("0.24f", "0.18f", "0.32f"),
    "SW_DOWN": ("0.28f", "0.22f", "0.36f"),
    "SW_OVER": ("1.5f", "0.5f", "2.5f"),
    "WIND_ROLLS": ("3.0f", "1.5f", "5.0f"),                 # the drive wheel rolls: no wind-up yet
    "STILL_FROM": ("0.4f", "0.2f", "0.8f"),                 # a rolling wheel: wind and let down slower
    "STILL_LEAST": ("0.1f", "0.3f", "0.03f"),
    "COURSE_SWEEPS": ("2.5f", "1.8f", "3.5f"),
    # the stand
    "TRIM_MOST": ("30.0f", "15.0f", "45.0f"),               # A + B beyond which a standing trim speeds the wheels up no further
    "PLAN_STANDS": ("100u", "50u", "200u"),
    "PITCH_TRIM_MAX": ("1.5f", "2.5f"),
    "GO_READY": ("30.0f", "20.0f", "40.0f"),                # A + B to which the wheels are let down, standing, before a drive by distance
    "TURN_DONE": ("0.8f", "1.2f"),
    "TRIM_AWAY": ("1.2f", "0.6f", "2.4f"),
}
CHOOSING, UNSEEN = 81000, 91000
WORSE = ("slack", "slippery", "balance")
HARD = ("Flight 3: brisk after drives", "Flight 4: turns the same way")
REST = ("Flight 4: out and back",)


def name_of(setting: dict) -> str:
    return ",".join(f"{k}={v}" for k, v in sorted(setting.items()))


def measured(job: tuple) -> dict:
    """One setting on its robots, in this one process: plays, and returns the figures the score is made of."""
    setting, robots, first, worse, library = job
    os.environ["ROBOT_WORSE"] = worse
    import delay_proof  # noqa: F401
    import room
    import silk

    defines = name_of(setting)
    room.prepare(library)
    rows = [room.one((name, first + i, "now", "flight4" if name.startswith("Flight 4") else "landing")) for name in (*HARD, *REST) for i in range(robots)]
    turns = [m for r in rows for m in r["turned"] if abs(m["deg"]) == 90 and not m.get("home_next") and r["pattern"] in HARD]
    kinds = {key: [m["clean"] for m in turns if m["after"] == key] for key in ("drive", "same", "other")}
    share = lambda values: sum(values) / len(values) if values else None
    middle = lambda values: statistics.median(values) if values else None
    stood = silk.gather([{k: r[k] for k in ("sway", "wander", "rocks", "wait_turn", "wait_drive")} for r in rows])
    jolt = silk.gather([r["moments"]["turn"] for r in rows if "turn" in r["moments"]])
    laps = [r for r in rows if r["pattern"] in REST]
    return {"setting": defines, "worse": worse, "robots": robots, "clean": share([m["clean"] for m in turns]), "after_drive": share(kinds["drive"]), "same_way": share(kinds["same"]),
            "took": middle([m["took"] for m in turns if m["took"] is not None]), "whole": sum(r["how"] == "whole" for r in rows) / len(rows), "runs": len(rows),
            "sway": stood.get("sway"), "rocks": stood.get("rocks"), "jolt": jolt.get("jolt"), "home_m": middle([r["from_home_m"] for r in laps]),
            "spent": sum(r["spent"] for r in rows) / len(rows)}


def built(settings: list[dict]) -> dict:
    """Each setting's firmware, built here before any worker loads one: several at a time, each in a folder of its own."""
    from multiprocessing.pool import ThreadPool

    import delay_proof  # noqa: F401
    from monte_carlo import fwcore

    def one(setting: dict) -> tuple[str, str]:
        defines = name_of(setting)
        folder = fwcore.BUILD.with_name("search-" + (hashlib.sha256(defines.encode()).hexdigest()[:10] if setting else "as-it-is"))
        return defines, str(fwcore.build(folder, *(f"-D{d}" for d in defines.split(",") if d)))

    with ThreadPool(os.cpu_count() or 4) as threads:
        return dict(threads.map(one, settings))


def score(f: dict, base: dict | None) -> float:
    """Higher is better. Only for the search's order."""
    s = 100.0 * (f["clean"] or 0.0) - 1000.0 * (1.0 - f["whole"])
    if base:
        s -= 100.0 * max(0.0, (f["sway"] or 0.0) - 1.1 * (base["sway"] or 0.0))
        s -= 0.2 * max(0.0, (f["jolt"] or 0.0) - 1.1 * (base["jolt"] or 0.0))
        s -= 100.0 * max(0.0, (f["home_m"] or 0.0) - (base["home_m"] or 0.0) - 0.03)
    return s


def line(f: dict, base: dict | None) -> str:
    show = lambda x, d=0, k=1.0: "  -" if x is None else f"{k * x:.{d}f}"
    return (f"score {score(f, base):6.1f} | clean {show(f['clean'], 0, 100)}% (after a drive {show(f['after_drive'], 0, 100)}, the same way {show(f['same_way'], 0, 100)}) took {show(f['took'], 1)} s | "
            f"whole {show(f['whole'], 0, 100)}% | sway {show(f['sway'], 2)} rocks {show(f['rocks'], 1)} jolt {show(f['jolt'])} | laps end {show(f['home_m'], 2)} m | spent {show(f['spent'], 1)} | "
            f"{f['worse'] or 'as flown'} | {f['setting'] or 'as it is'}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--minutes", type=float, default=45.0)
    parser.add_argument("--robots", type=int, default=6)
    parser.add_argument("--prove", nargs="*", metavar="NAME=VALUE[,NAME=VALUE]")
    parser.add_argument("--json", type=Path, default=ROOT / "firmware" / "build" / "search.json")
    args = parser.parse_args()
    cores = os.cpu_count() or 4
    as_it_is: dict = {}
    if args.prove is not None:
        settings = [as_it_is, *(dict(d.split("=") for d in text.split(",") if d) for text in args.prove)]
        libraries = built(settings)
        jobs = [(s, args.robots, UNSEEN, worse, libraries[name_of(s)]) for worse in ("", *WORSE) for s in settings]
        with Pool(min(cores, len(jobs)), maxtasksperchild=1) as pool:
            found = pool.map(measured, jobs, chunksize=1)
        for worse in ("", *WORSE):
            mine = [f for f in found if f["worse"] == worse]
            for f in mine:
                print(line(f, mine[0]), flush=True)
        args.json.with_name(args.json.stem + "-proof.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
        return 0

    ends, rng, seen, found = time.monotonic() + 60.0 * args.minutes, random.Random(12), set(), []

    def run(pool, settings: list[dict]) -> list[dict]:
        fresh = [s for s in settings if name_of(s) not in seen]
        seen.update(name_of(s) for s in fresh)
        libraries = built(fresh)
        out = pool.map(measured, [(s, args.robots, CHOOSING, "", libraries[name_of(s)]) for s in fresh], chunksize=1)
        found.extend(out)
        base = found[0]
        for f in out:
            print(line(f, base), flush=True)
        args.json.write_text(json.dumps(sorted(found, key=lambda f: -score(f, base)), indent=1), encoding="utf-8")
        return out

    as_dict = lambda f: dict(d.split("=") for d in f["setting"].split(",") if d)
    with Pool(cores, maxtasksperchild=1) as pool:
        run(pool, [as_it_is])
        print("-- every constant alone", flush=True)
        run(pool, [{k: v} for k, values in SPACE.items() for v in values[1:]])
        base = found[0]
        while time.monotonic() < ends:
            ranked = sorted(found, key=lambda f: -score(f, base))
            singles = [as_dict(f) for f in ranked if f["setting"].count("=") == 1 and score(f, base) > score(base, base)]
            batch = []
            for _ in range(200):
                if len(batch) >= cores:
                    break
                if rng.random() < 0.5 and len(singles) >= 2:              # some of the single changes that helped, together
                    s = {}
                    for part in rng.sample(singles[:8], rng.randint(2, min(4, len(singles[:8])))):
                        s.update(part)
                else:                                                     # one of the best so far, with one constant set otherwise
                    s = dict(as_dict(rng.choice(ranked[:5])))
                    k = rng.choice(list(SPACE))
                    v = rng.choice(SPACE[k])
                    if v == SPACE[k][0]:
                        s.pop(k, None)
                    else:
                        s[k] = v
                if name_of(s) not in seen and name_of(s) not in {name_of(b) for b in batch}:
                    batch.append(s)
            if not batch:
                break
            print(f"-- {max(0.0, (ends - time.monotonic()) / 60.0):.0f} minutes left", flush=True)
            run(pool, batch)
    base = found[0]
    print("-- the best ten of", len(found))
    for f in sorted(found, key=lambda f: -score(f, base))[:10]:
        print(line(f, base))
    return 0


if __name__ == "__main__":
    sys.exit(main())
