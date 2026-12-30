# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Which model is the robot? Asked of flight 9 (3.3.0, 2026-12-29), a flight that no number of the model had seen.

    python algorithm/flight9.py       # under a minute; writes nothing

1. the drive   the wheel's speed 0.25 s ahead from its recorded command (as play.py counts it), standing and rolling apart, for: the model before F23 (its drive
               at 14.6 ms, its friction the same in PWM), F23's without play, F23's with play, and F23's with the numbers fitted again with this flight
2. the robot   every axis 0.2 s and 0.5 s ahead from the three commands (as predict.py counts it): "it goes on as it was", the model before F23, F23's, with play, fitted again
The numbers fitted again (params-flight9.json) have seen two thirds of this flight, so they are judged on the held-out runs 3 and 6 only.
"""
from __future__ import annotations

import sys

import data
import fit
import numpy as np
import play
import predict

import model

FLIGHT = "2026-12-29-a"


def only(part: str, length: int, stride: int) -> dict:
    w = fit.windows(part, length=length, stride=stride)
    keep = np.array([s == FLIGHT for s in w["session"]])
    return {k: (v[keep] if isinstance(v, np.ndarray) else [x for x, y in zip(v, keep) if y]) for k, v in w.items()}


def drive(part: str, say=print) -> dict:
    w = only(part, 60, 30)
    u, flown = -w["pwm_c"].astype(float), w["drive"].astype(float)
    smooth = lambda a: (a[:, 6:-2] + a[:, 7:-1] + a[:, 8:]) / 3
    mean = np.abs(flown).mean(1)
    groups = {"all": mean >= 0, "standing": mean < 1, "slow": (mean >= 1) & (mean < 15), "above 0.2 m/s": mean >= 15, "changing by 10": np.ptp(smooth(flown), axis=1) >= 10}
    old, new = model.load(), model.load("params-flight9.json")
    share = model.TAU_MOTOR / old["tau"]
    worlds = {"the model before F23 (14.6 ms)": (model.quick({**old}), 0.0, 1.0), "F23's, no play (80 ms)": (old, 0.0, share), "F23's with play": (old, model.PLAY, share),
              f"fitted again, no play ({1000 * new['tau']:.0f} ms)": (new, 0.0, share), "fitted again, with play": (new, model.PLAY, model.TAU_MOTOR / new["tau"])}
    say(f"the drive, {'every run' if part == 'all' else 'held-out runs'}: error of the wheel's speed, counts a tick; windows " + ", ".join(f"{g} {int(s.sum())}" for g, s in groups.items()))
    out, rng = {}, np.random.default_rng(1)
    for name, (P, gap, sh) in worlds.items():
        e = ((smooth(play.sim(P, u, flown[:, 0], gap, sh, warm=flown[:, :7])) - smooth(flown)) ** 2).mean(1)
        out[name] = e
        say(f"  {name:36s}" + "  ".join(f"{g} {np.sqrt(e[s].mean()):.2f}" for g, s in groups.items()))
    a, b = out["F23's, no play (80 ms)"], out["F23's with play"]
    picks = [rng.integers(0, len(a), len(a)) for _ in range(1000)]
    gain = [np.sqrt(a[i].mean()) - np.sqrt(b[i].mean()) for i in picks]
    say(f"  play gains {np.sqrt(a.mean()) - np.sqrt(b.mean()):.3f}, drawn again 1,000 times {np.percentile(gain, 2.5):.3f} to {np.percentile(gain, 97.5):.3f}")
    return out


def robot(part: str, say=print) -> dict:
    w = only(part, predict.WARM + predict.AHEAD[-1] + 1, 55)
    bal = fit._bal(w)
    old, new = model.load(), model.load("params-flight9.json")
    rows = {"it goes on as it was": predict.baseline(w), "the model before F23": predict.todays_model(w, bal), "F23's, no play": predict.new_model(old, w, bal),
            "F23's with play": predict.new_model(model.with_play(old), w, bal), "fitted again, no play": predict.new_model(new, w, bal),
            "fitted again, with play": predict.new_model(model.with_play(new), w, bal)}
    say(f"\nthe robot, {'every run' if part == 'all' else 'held-out runs'}: {len(w['run'])} stretches, middle error after 0.2 s / 0.5 s")
    say(f"  {'':26s}" + "".join(f"{x:>16s}" for x in predict.AXES))
    out = {}
    for name, pred in rows.items():
        e = predict.errors(pred, w)
        out[name] = e
        say(f"  {name:26s}" + "".join(f"{e[40][j]:7.2f} /{e[100][j]:6.2f} " for j in range(6)))
    return out


def main() -> int:
    data.WITH = data.FLIGHT_9
    for part in ("all", "test"):
        drive(part)
        robot(part)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
