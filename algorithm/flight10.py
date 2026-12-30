# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Which model is the robot? Asked of flight 10 (3.5.0, 2026-12-30), as flight9.py asks it of flight 9.

    python algorithm/flight10.py       # under a minute; writes nothing

The candidates: the model before F23, F23's (params.json, which the firmware's law is computed from), the one fitted again with flight 9 (params-flight9.json: it has not
seen flight 10, so this is a prediction) and the one fitted again with flights 9 and 10 (params-flight10.json: judged on the held-out runs 3 and 6 only).
Rows after a collision are left out (data.BUMPS_OUT).
"""
from __future__ import annotations

import sys

import data
import fit
import flight9
import numpy as np
import play
import predict

import model

flight9.FLIGHT = "2026-12-30-a"


def drive(part: str, say=print) -> dict:
    w = flight9.only(part, 60, 30)
    u, flown = -w["pwm_c"].astype(float), w["drive"].astype(float)
    smooth = lambda a: (a[:, 6:-2] + a[:, 7:-1] + a[:, 8:]) / 3
    mean = np.abs(flown).mean(1)
    groups = {"all": mean >= 0, "standing": mean < 1, "slow": (mean >= 1) & (mean < 15), "above 0.2 m/s": mean >= 15, "changing by 10": np.ptp(smooth(flown), axis=1) >= 10}
    old, nine, ten = model.load(), model.load("params-flight9.json"), model.load("params-flight10.json")
    worlds = {"the model before F23 (15 ms)": (model.quick({**old}), 0.0, 1.0)}
    for name, P in (("F23's", old), ("with flight 9", nine), ("with flights 9 and 10", ten)):
        worlds[f"{name} ({1000 * P['tau']:.0f} ms)"] = (P, 0.0, model.TAU_MOTOR / P["tau"])
        worlds[f"{name}, with play"] = (P, model.PLAY, model.TAU_MOTOR / P["tau"])
    say(f"the drive, {'every run' if part == 'all' else 'held-out runs'}: error of the wheel's speed 0.25 s ahead, counts a tick; windows " + ", ".join(f"{g} {int(s.sum())}" for g, s in groups.items()))
    out = {}
    for name, (P, gap, share) in worlds.items():
        e = ((smooth(play.sim(P, u, flown[:, 0], gap, share, warm=flown[:, :7])) - smooth(flown)) ** 2).mean(1)
        out[name] = {g: float(np.sqrt(e[s].mean())) if s.any() else float("nan") for g, s in groups.items()}
        say(f"  {name:36s}" + "  ".join(f"{g} {v:.2f}" for g, v in out[name].items()))
    return out


def robot(part: str, say=print) -> dict:
    w = flight9.only(part, predict.WARM + predict.AHEAD[-1] + 1, 55)
    bal = fit._bal(w)
    old, nine, ten = model.load(), model.load("params-flight9.json"), model.load("params-flight10.json")
    rows = {"it goes on as it was": predict.baseline(w), "the model before F23": predict.todays_model(w, bal), "F23's": predict.new_model(old, w, bal), "with flight 9": predict.new_model(nine, w, bal),
            "with flight 9, with play": predict.new_model(model.with_play(nine), w, bal), "with flights 9 and 10": predict.new_model(ten, w, bal)}
    say(f"\nthe robot, {'every run' if part == 'all' else 'held-out runs'}: {len(w['run'])} stretches, middle error after 0.2 s / 0.5 s")
    say(f"  {'':26s}" + "".join(f"{x:>16s}" for x in predict.AXES))
    out = {}
    for name, pred in rows.items():
        out[name] = predict.errors(pred, w)
        say(f"  {name:26s}" + "".join(f"{out[name][40][j]:7.2f} /{out[name][100][j]:6.2f} " for j in range(6)))
    return out


def main() -> int:
    data.WITH = data.FLIGHT_10
    for part in ("all", "test"):
        drive(part)
        robot(part)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
