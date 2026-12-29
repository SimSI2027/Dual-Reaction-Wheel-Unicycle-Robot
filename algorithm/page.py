# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""What the algorithm's web page (web/site/algorithm) needs from the model and the recordings, as one JSON file. web/build.py calls it.

    python algorithm/page.py web/dist/algorithm/robot.json

The simulated robot is the one of algorithm/live/bench.py with play in its drive ("play", number 0: the fitted numbers as they are). The prices of a turn are planner.py's flown ones.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "live"), str(HERE)]
import bench  # noqa: E402
import law  # noqa: E402
import model  # noqa: E402
import planner  # noqa: E402


def numbers() -> dict:
    p, _ = bench.robot("play", 0)
    P = p["algo"]
    balance = [p["place"]["roll_balance"], p["place"]["pitch_balance"]]
    axle = bench.robot_world.old.body.constants(P["w2r"], P["w2"], bench.robot_world.old.body.BODY)[2]
    f = planner.flown()
    k = law.design_all(model.load())
    version = int(re.search(r"#define FW_VERSION\s+(\d+)", (HERE.parent / "firmware" / "core" / "fw_defs.h").read_text(encoding="utf-8"))[1])
    return {
        "firmware": f"{version // 100}.{version // 10 % 10}.{version % 10}",
        "params": [float(P.get(name, 0.0)) for name in bench.build.NAMES] + [float(x) for x in P["_fa"] + P["_fb"]],
        "world": [float(x) for x in (*balance, *p["sense"]["tilt"], *p["sense"]["cross"], axle)],
        "known": [float(x) for x in p["sense"]["known"]], "late": bench.LATE_TICKS, "columns": list(bench.COLUMNS),
        "gains": {"pitch": [float(x) for x in k["pitch"]["K"][0]], "roll": [float(x) for x in k["roll"]["K"][0]]},
        "turn": {"spot_a_second": f["spot"]["a_second"], "spot_windows": f["spot"]["windows"], "per_degree": f["rolling"]["per_deg"], "rolling_windows": f["rolling"]["windows"],
                 "rolling_speed": [f["rolling"]["speed"][0], f["rolling"]["speed"][2]], "pull_a_second": f["pull"]["a_second"], "purse": 2 * planner.SWING_EACH},
        "g": model.G, "wheel": model.R_WHEEL, "metres_per_count": model.MPS,
    }


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(numbers()), encoding="utf-8")
