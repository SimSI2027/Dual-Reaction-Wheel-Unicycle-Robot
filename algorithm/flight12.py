# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Which model is the robot? Asked of flight 12 (3.7.0 under set 8, 2026-12-31), as flight11.py asks it of flight 11.

    python algorithm/flight12.py       # about a minute; writes nothing

Every candidate but params-flight12.json is a prediction on every run; that one has seen two thirds of this flight and is judged on the held-out runs 3, 6 and 9 only.
The last run ends in a fall down a flight of stairs: only its rows with the motors on count. At the end: the speed the wheel has at the drive's full command, flown and by the numbers.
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

FILES = {"F23's, the law's": "params.json", "with flight 9": "params-flight9.json", "with flights 9 and 10": "params-flight10.json", "with flights 9 to 11": "params-flight11.json",
         "with flights 9 to 12": "params-flight12.json"}


def candidates(part: str) -> dict:
    return {n: model.load() if f == "params.json" else model.load(f) for n, f in FILES.items() if part == "test" or "12" not in f}


def drive(part: str) -> None:
    w = flight9.only(part, 60, 30)
    u, flown = -w["pwm_c"].astype(float), w["drive"].astype(float)
    smooth = lambda a: (a[:, 6:-2] + a[:, 7:-1] + a[:, 8:]) / 3
    mean = np.abs(flown).mean(1)
    groups = {"all": mean >= 0, "standing": mean < 1, "slow": (mean >= 1) & (mean < 15), "above 0.2 m/s": mean >= 15, "above 0.55 m/s": mean >= 41}
    print(f"\nthe drive, {'every run' if part == 'all' else 'held-out runs'}: error of the wheel's speed 0.25 s ahead, counts a tick; windows " + ", ".join(f"{g} {int(s.sum())}" for g, s in groups.items()))
    for name, P in candidates(part).items():
        off = smooth(play.sim(P, u, flown[:, 0], 0.0, model.TAU_MOTOR / P["tau"], warm=flown[:, :7])) - smooth(flown)
        e, bias = (off ** 2).mean(1), (off * np.sign(flown.mean(1))[:, None]).mean(1)
        print(f"  {name + f' ({1000 * P['tau']:.0f} ms)':32s}" + "  ".join(f"{g} {np.sqrt(e[s].mean()):.2f}" for g, s in groups.items() if s.any()) + f"  (above 0.55 m/s it is {bias[groups['above 0.55 m/s']].mean():+.1f} too fast)")


def robot(part: str) -> None:
    w = flight9.only(part, predict.WARM + predict.AHEAD[-1] + 1, 55)
    bal = fit._bal(w)
    rows = {"it goes on as it was": predict.baseline(w), **{n: predict.new_model(P, w, bal) for n, P in candidates(part).items()}}
    print(f"\nthe robot, {'every run' if part == 'all' else 'held-out runs'}: {len(w['run'])} stretches, middle error after 0.2 s / 0.5 s\n  {'':26s}" + "".join(f"{x:>16s}" for x in predict.AXES))
    for name, pred in rows.items():
        e = predict.errors(pred, w)
        print(f"  {name:26s}" + "".join(f"{e[40][j]:7.2f} /{e[100][j]:6.2f} " for j in range(6)))


def full_command() -> None:
    print("\nthe wheel's speed at the full command of 7,000, the last 0.2 s before the motors went off, counts a tick (m/s)")
    for run in range(1, 12):
        bx = [b for b in data.load(flight9.FLIGHT)["boxes"] if b["run"] == run]
        t = np.concatenate([b["tick"] for b in bx])
        o = np.argsort(t)
        c, v = (np.concatenate([b[k] for b in bx])[o] for k in ("pwm_c", "drive"))
        k = np.flatnonzero(np.abs(c) >= 6990)[-40:]
        if len(k) == 40:
            print(f"  run {run}: {np.abs(v[k]).mean():.1f} ({np.abs(v[k]).mean() * 0.0133:.2f})")
    for name, P in candidates("test").items():
        top = P["kv"] * 7000 - P["fc"] * P["tau"]
        print(f"  {name}: {top:.1f} ({top * 0.0133:.2f})")


if __name__ == "__main__":
    flight9.FLIGHT = "2026-12-31-a"
    data.WITH = data.FLIGHT_12
    for p in ("all", "test"):
        drive(p)
        robot(p)
    full_command()
    sys.exit(0)
