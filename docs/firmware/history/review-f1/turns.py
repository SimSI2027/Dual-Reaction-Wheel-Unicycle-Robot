# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""F1 review: Q37 (37.5 or 39.5 per burst), Q38 (how fast the body really turns), and what the wait between bursts costs. Simulated robots only.

    python turns.py <variant name> "<-D flags>" [q]      environment: F1_LAB. q: without the right turn

20 seeds, belt and older drive. Single 15 deg burst: angle kept after 2.5 s, fastest wheel, fastest body rate, how far the body gets ahead
of a heading that runs at 45 deg/s, largest sideways lean off its mean. 360 deg: time, error, fastest wheel, bursts.
"""
import json
import multiprocessing
import sys

import numpy as np

import common

GRIPPY = {"kz": 2.295, "cz": 74.35, "dz": 5.244, "czv": 0.02322, "kyv": -2.117}
FWS = []


def prepare(build, defs):
    FWS.append(common.firmware(build, defs))


def one(job):
    import scenario
    kind, seed, belt, changes, deg = job
    scn = {"title": "turn", "duration_s": 12.0 + (8.0 if kind == "burst" else 125.0), "robot": {"variant": 0}, "actions": [
        {"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False}, {"at": 12.0, "do": "turn", "deg": deg}]}
    rec = scenario.play(FWS[0], scn, seed=seed, belt=belt, **changes)
    runs = rec.runs()
    if not runs or runs[0][1] is not None:
        return {"ended": True}
    truth, wheels, t = np.array(rec.truth), np.array(rec.wheels), np.array(rec.t)
    k0 = round(12.0 / 0.005)
    yaw = (truth[:, 2] - truth[k0, 2]) * (1 if deg > 0 else -1)
    fly = int(np.abs(wheels[k0:, :2]).max())
    if kind == "burst":
        k1 = k0 + round(2.5 / 0.005)
        rate = np.diff(yaw[k0:k1]) / 0.005
        smooth = np.convolve(rate, np.ones(4) / 4, mode="valid")  # 20 ms: the body's rate, not the model's jolts
        ahead = yaw[k0:k1] - 45.0 * (t[k0:k1] - 12.0)
        moving = yaw[k0:k1] < yaw[k0:k1].max() - 0.5
        roll = truth[k0:k1, 0]
        return {"ended": False, "kept": float(yaw[k1]), "fly": fly, "rate": float(smooth.max()), "ahead": float(ahead[moving].max()) if moving.any() else 0.0,
                "roll_off": float(np.abs(roll - truth[k0 - 400:k0, 0].mean()).max()),
                "burst_s": float((np.argmax(yaw[k0:k1] > yaw[k1] - 1.0)) * 0.005)}
    err = np.abs(yaw[k0:] - abs(deg))
    late = np.nonzero(err > 2.0)[0]
    seconds = float(t[k0 + late[-1]] - 12.0) if len(late) else 0.0
    return {"ended": False, "seconds": seconds, "error": float(err[-1]), "fly": fly}


def p(values, q):
    return round(float(np.percentile(values, q)), 2)


def main():
    name, defs = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
    cases = [("burst", "model, floor 0.5", {"floor": 0.5}, 15), ("full", "model, floor 0.5", {"floor": 0.5}, 360),
             ("burst", "model, floor 1", {"floor": 1.0}, 15), ("burst", "model, floor 2", {"floor": 2.0}, 15),
             ("burst", "fit S13, floor 2", {"floor": 2.0, "side": GRIPPY}, 15),
             ("full", "model, floor 1", {"floor": 1.0}, 360), ("full", "model, floor 2", {"floor": 2.0}, 360),
             ("full", "fit S13, floor 2", {"floor": 2.0, "side": GRIPPY}, 360), ("full", "fit S13, floor 2, right", {"floor": 2.0, "side": GRIPPY}, -360)]
    if len(sys.argv) > 3:
        cases = [c for c in cases if c[0] == "burst" or c[1] in ("model, floor 0.5", "model, floor 1", "model, floor 2", "fit S13, floor 2")]
    out = []
    common.firmware(f"v-{name}", defs)  # built once, here: eight workers building the same file at once never finish
    with multiprocessing.Pool(initializer=prepare, initargs=(f"v-{name}", defs)) as pool:
        for belt in (True, False):
            for kind, label, changes, deg in cases:
                res = pool.map(one, [(kind, seed, belt, changes, deg) for seed in range(20)], chunksize=1)
                good = [r for r in res if not r["ended"]]
                row = {"variant": name, "drive": "belt" if belt else "older", "case": f"{kind}: {label}", "ended": len(res) - len(good)}
                if kind == "burst":
                    row.update(kept_p5=p([r["kept"] for r in good], 5), kept_median=p([r["kept"] for r in good], 50), fly_max=max(r["fly"] for r in good),
                               rate_max=p([r["rate"] for r in good], 100), rate_median=p([r["rate"] for r in good], 50),
                               ahead_max=p([r["ahead"] for r in good], 100), roll_off_max=p([r["roll_off"] for r in good], 100))
                else:
                    row.update(seconds_p95=p([r["seconds"] for r in good], 95), seconds_max=p([r["seconds"] for r in good], 100),
                               error_p95=p([r["error"] for r in good], 95), fly_max=max(r["fly"] for r in good))
                print(json.dumps(row), flush=True)
                out.append(row)
    (common.OUT / f"turns-{name}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
