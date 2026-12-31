# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The planner's arithmetic: what a move costs before it is begun, from flown data and from the model, side by side. Nothing here talks to a robot.

    python algorithm/planner.py

A turn spends the common speed of the two reaction wheels (A + B): the floor holds the tyre, and only the wheels can turn the body against it.
A + B has an end (the firmware's stop is 110 units for each wheel), so every turn has a price and every run a purse. This file answers, with numbers:

  1. what a turn costs: on the spot, and rolling round a curve, flown and by the model;
  2. the pull: what rolling straight ahead does to A + B;
  3. how far a purse carries: curves, circles, and ten spins in a circle (to which side, at which radius, how fast);
  4. the lean of a curve and the reserve of the drive in a sprint.

FLOWN figures come from 1 s windows of the fast rows of flights 6 to 8 (docs/research/data-pack/incoming). MODEL figures from algorithm/params.json.
"""
from __future__ import annotations

import math

import numpy as np

import data
import law
import model

SWING_EACH = 80.0      # units: how far each reaction wheel is let go to either side in a plan (the firmware stops at 110 for 1 s, 120 for 0.5 s, 130 at once: SF-3)
PWM_MOST = 6048.0      # the drive's full command
RESERVE_DEG = 1.5      # deg of pitch error the feedback must still be able to answer at the top speed of a sprint


def windows(length: float = 1.0) -> np.ndarray:
    """Rows: mean speed (m/s), its spread, turn rate (deg/s), how far the two halves' turn rates differ, A + B a second, mean roll (deg)."""
    rows = []
    for s in data.sessions():
        d = data.load(s)["fd"]
        t = d["tick"] * data.TICK
        c = d["fly_a"] + d["fly_b"]
        yaw = np.degrees(np.unwrap(np.radians(d["yaw"])))
        v = d["drive"] * model.MPS
        i = 0
        while i < len(t) - 5:
            j = int(np.searchsorted(t, t[i] + length))
            if j >= len(t) or j - i < 15 * length or t[j] - t[i] > 1.2 * length or np.any(np.diff(t[i:j + 1]) > 0.2):
                i += 5
                continue
            m = (i + j) // 2
            rows.append((float(np.mean(v[i:j + 1])), float(np.std(v[i:j + 1])), (yaw[j] - yaw[i]) / (t[j] - t[i]),
                         abs((yaw[m] - yaw[i]) / (t[m] - t[i]) - (yaw[j] - yaw[m]) / (t[j] - t[m])), (c[j] - c[i]) / (t[j] - t[i]), float(np.mean(d["roll"][i:j + 1]))))
            i = j
    return np.array(rows, float)


def flown() -> dict:
    """The three prices as flown. Signs: a turn to the left (heading up) takes A + B down; rolling forward takes it up."""
    vm, vs, w, dw, cr, _ = windows().T
    spot = (np.abs(vm) < 0.03) & (np.abs(w) > 40) & (dw < 0.5 * np.abs(w))
    roll = (np.abs(vm) > 0.2) & (vs < 0.06) & (np.abs(w) > 20) & (dw < 0.4 * np.abs(w))
    straight = (np.abs(vm) > 0.2) & (vs < 0.06) & (np.abs(w) < 8)
    cost = -cr[spot] * np.sign(w[spot])
    bands = {f"{lo} to {hi} deg/s": (int(((np.abs(w[spot]) >= lo) & (np.abs(w[spot]) < hi)).sum()), float(np.median(cost[(np.abs(w[spot]) >= lo) & (np.abs(w[spot]) < hi)])))
             for lo, hi in ((80, 110), (110, 140), (140, 400))}
    sel = roll | straight
    A = np.c_[w[sel], np.sign(vm[sel]), np.ones(sel.sum())]
    coef, *_ = np.linalg.lstsq(A, cr[sel], rcond=None)
    explained = 1 - np.var(cr[sel] - A @ coef) / np.var(cr[sel])
    return {"spot": {"windows": int(spot.sum()), "a_second": float(np.median(cost)), "by_rate": bands,
                     "left": float(np.median(cost[w[spot] > 0])), "right": float(np.median(cost[w[spot] < 0]))},
            "rolling": {"windows": int(roll.sum()), "speed": [float(x) for x in np.percentile(np.abs(vm[roll]), [0, 50, 100])],
                        "turn_rate": [float(x) for x in np.percentile(np.abs(w[roll]), [0, 50, 100])], "per_deg": float(-coef[0]), "explained": float(explained)},
            "pull": {"windows": int(straight.sum()), "a_second": float(coef[1]), "median_straight": float(np.median(cr[straight] * np.sign(vm[straight])))}}


def by_model(P: dict, speed: float) -> dict:
    """The same three prices by the model at a speed (m/s): on the spot the patch slides (kp zmax / kz a second); rolling, the conserved sum of law.tie()."""
    t = law.tie(P, speed)
    return {"spot_a_second": P["kp"] * P["zmax"] / P["kz"], "per_deg": t["common_per_deg"], "pull_a_second": P["kp"] * P["lr"] * P["camber"] / (model.R_WHEEL * P["kz"])}


def circle(per_deg: float, pull: float, turn_rate: float, degrees: float, left: bool = True) -> dict:
    """What `degrees` of a rolling curve at `turn_rate` (deg/s) take from A + B: the price of the angle, less (to the left) or plus (to the right) the pull over its time."""
    seconds = degrees / turn_rate
    return {"seconds": seconds, "units": per_deg * degrees - (pull if left else -pull) * seconds}


def ten_spins(per_deg: float, pull: float, swing: float = 4 * SWING_EACH) -> list[dict]:
    """Ten turns in a rolling circle to the left, at several turn rates: what they take, and how many turns the purse carries
    (`swing`: A + B from its end on one side to its end on the other, the circle begun wound to the far side)."""
    out = []
    for rate in (15.0, 17.6, 20.0, 25.0, 30.0, 40.0, 63.0, 90.0):
        net = per_deg - pull / rate                       # units a degree
        out.append({"turn_rate": rate, "net_per_deg": net, "units_for_ten": 3600 * net, "seconds_for_ten": 3600 / rate,
                    "turns_carried": float("inf") if net <= 0 else swing / net / 360, "speed_at_45cm": math.radians(rate) * 0.45, "speed_at_15cm": math.radians(rate) * 0.15})
    return out


# Flight 9's rolling arcs (docs/firmware/history/FLIGHT-9.md; the app's TestPattern.Flight9Day): the run, then each arc of one drive as (degrees, left positive; radius in cm).
# The speed is what the simulated flights rolled round them at: 0.30 m/s under driving law 1, 0.36 under law 3.
DAY_ARCS = (
    ("curves, 45 cm", 0.30, ((90, 45),)), ("curves, 30 cm", 0.30, ((90, 30),)), ("curves, 15 cm", 0.30, ((90, 15),)),
    ("circles, 45 cm", 0.36, ((360, 45),)), ("circles, 30 cm", 0.36, ((360, 30),)), ("circles, 20 cm", 0.36, ((360, 20),)), ("circles, 15 cm", 0.36, ((360, 15),)), ("circles, 12 cm", 0.36, ((360, 12),)),
    ("the slalom, 30 cm", 0.30, ((45, 30), (-90, 30), (90, 30), (-45, 30))),
    ("the fast eight, 15 cm", 0.36, ((360, 15), (-360, 15))),
    ("ten spins, 15 cm", 0.36, tuple((360, 15) for _ in range(10))),
)
SET_OUT = (-70.0, 0.0, 45.0)   # A + B a drive may set out with (control.c: up to 45 on the side rolling winds it to, 70 on the other; the pull winds it up)


def through(arcs, speed: float, per_deg: float, pull: float, begin: float, most: float = 2 * SWING_EACH) -> dict:
    """A + B through the arcs of one drive, begun at `begin`: each arc takes the price of its angle (down for a left arc, up for a right one) and the pull
    adds its share for the arc's time. Returns where A + B ends and how many degrees were turned before it left -most to most (the firmware ends an arc there)."""
    c, turned = begin, 0.0
    asked = sum(abs(d) for d, _ in arcs)
    for deg, cm in arcs:
        rate = math.degrees(speed / (cm / 100.0))              # deg/s round this circle
        slope = -math.copysign(per_deg, deg) + pull / rate      # units of A + B a degree of this arc
        room = (most - c) / slope if slope > 0 else (-most - c) / slope if slope < 0 else float("inf")
        if room < abs(deg):
            return {"ends": c + slope * room, "turned": turned + room, "asked": asked, "whole": False}
        c += slope * abs(deg)
        turned += abs(deg)
    return {"ends": c, "turned": turned, "asked": asked, "whole": True}


def lean(speed: float, radius: float) -> float:
    """deg: the lean at which gravity turns a body that rolls round a curve: tan(lean) = v2 / (g R)."""
    return math.degrees(math.atan(speed * speed / (model.G * radius)))


def sprint(P: dict, K_pitch: float) -> dict:
    """The fastest plan that leaves the feedback RESERVE_DEG of pitch error to answer: (full command - friction - reserve) x kv."""
    reserve = RESERVE_DEG * abs(K_pitch)
    friction = P["fc"] * P["tau"] / P["kv"]
    counts = (PWM_MOST - friction - reserve) * P["kv"]
    return {"reserve_pwm": reserve, "friction_pwm": friction, "counts_a_tick": counts, "m_s": counts * model.MPS,
            "pwm_at": {v: (v / model.MPS) / P["kv"] + friction for v in (0.33, 0.5, 0.6)}}


def main() -> None:
    P = model.load()
    f = flown()
    print("FLOWN (flights 6 to 8, windows of 1 s in which speed and turn rate are steady)")
    print(f"  on the spot: {f['spot']['a_second']:.0f} units of A + B a second ({f['spot']['windows']} windows); by turn rate: "
          + "; ".join(f"{k}: {v[1]:.0f} ({v[0]})" for k, v in f["spot"]["by_rate"].items()) + f"; left {f['spot']['left']:.0f}, right {f['spot']['right']:.0f}")
    print("    -> on the spot a turn costs TIME, not angle (the patch slides: Coulomb friction)")
    r = f["rolling"]
    print(f"  rolling: {r['per_deg']:.2f} units a degree of heading ({r['windows']} windows only, {r['speed'][0]:.2f} to {r['speed'][2]:.2f} m/s, {r['turn_rate'][0]:.0f} to {r['turn_rate'][2]:.0f} deg/s; "
          f"with the straight windows {100 * r['explained']:.0f} % explained)")
    print("    -> rolling, a turn costs ANGLE, not time")
    print(f"  the pull: {f['pull']['a_second']:+.1f} units a second while it rolls forward ({f['pull']['windows']} straight windows, median {f['pull']['median_straight']:+.1f}); with the sign of the speed")
    print("MODEL (algorithm/params.json)")
    for v in (0.2, 0.3, 0.42, 0.57):
        m = by_model(P, v)
        print(f"  at {v:.2f} m/s: rolling {m['per_deg']:.2f} units a degree; pull {m['pull_a_second']:.1f} a second; on the spot {m['spot_a_second']:.0f} a second")
    print(f"    -> at the flown speeds (0.42 m/s) the model's {by_model(P, 0.42)['per_deg']:.2f} a degree is the flown {r['per_deg']:.2f}; on the spot it is "
          f"{100 * (1 - by_model(P, 0.42)['spot_a_second'] / f['spot']['a_second']):.0f} % low; below 0.29 m/s nothing was flown in a steady curve, and the model's price rises there")
    per_deg, pull = r["per_deg"], f["pull"]["a_second"]
    print(f"THE PURSE: each wheel let go to {SWING_EACH:.0f} units either side: A + B from {-2 * SWING_EACH:.0f} to {2 * SWING_EACH:.0f}, {4 * SWING_EACH:.0f} units if a move begins wound to the far side, {2 * SWING_EACH:.0f} from rest")
    for name, deg, rate in (("a quarter turn on the spot at 120 deg/s", 90, 120), ("a full turn on the spot at 120 deg/s", 360, 120)):
        print(f"  {name}: {f['spot']['a_second'] * deg / rate:.0f} units")
    for name, deg, rate in (("a quarter curve at 63 deg/s", 90, 63), ("a full circle at 63 deg/s", 360, 63), ("a full circle at 30 deg/s", 360, 30)):
        a, b = circle(per_deg, pull, rate, deg, True), circle(per_deg, pull, rate, deg, False)
        print(f"  {name}: to the left {a['units']:.0f} units, to the right {b['units']:.0f} ({a['seconds']:.1f} s)")
    print("TEN SPINS IN A ROLLING CIRCLE, to the left (the side on which the pull pays; to the right the pull is added and every row is worse)")
    for row in ten_spins(per_deg, pull):
        carried = "all ten and more" if row["turns_carried"] > 10 else f"{row['turns_carried']:.1f} turns"
        print(f"  {row['turn_rate']:5.1f} deg/s: {row['net_per_deg']:+.2f} units a degree, ten spins {row['units_for_ten']:+6.0f} units in {row['seconds_for_ten']:4.0f} s; the purse carries {carried}; "
              f"{row['speed_at_45cm']:.2f} m/s at 45 cm, {row['speed_at_15cm']:.2f} m/s at 15 cm")
    print(f"    -> 20 units a second (a fast spin, 63 deg/s) carry {4 * SWING_EACH / 20:.0f} s = {4 * SWING_EACH / 20 * 63 / 360:.1f} turns from the far side, {2 * SWING_EACH / 20 * 63 / 360:.1f} from rest: NOT ten.")
    print(f"    -> ten spins need the pull to pay: to the LEFT at {pull / per_deg:.1f} deg/s or slower: 45 cm of radius at {math.radians(pull / per_deg) * 0.45:.2f} m/s, about {3600 / (pull / per_deg) / 60:.1f} minutes;")
    print("       at 20 deg/s (0.16 m/s at 45 cm) they take 3 minutes and about 200 units. This rests on 10 flown windows above 0.29 m/s: below it the price is not measured.")
    print("FLIGHT 9'S ARCS BY THE FLOWN PRICE: degrees turned before A + B leaves its purse, for three values a drive may set out with")
    print("  (a forecast from 10 flown windows; the firmware ends an arc whose wheels are spent, and the drive goes straight on)")
    for name, speed, arcs in DAY_ARCS:
        first = circle(per_deg, pull, math.degrees(speed / (arcs[0][1] / 100.0)), abs(arcs[0][0]), arcs[0][0] > 0)
        cells = []
        for begin in SET_OUT:
            row = through(arcs, speed, per_deg, pull, begin)
            made = "whole" if row["whole"] else f"{row['turned']:.0f} of {row['asked']:.0f} deg"
            cells.append(f"from {begin:+.0f}: {made}, ends at {row['ends']:+.0f}")
        print(f"  {name:22} at {speed:.2f} m/s: its first arc takes {first['units']:4.0f} units in {first['seconds']:4.1f} s, lean {lean(speed, arcs[0][1] / 100.0):4.1f} deg; " + "; ".join(cells))
    print("    -> every arc of the day but two of the slalom's and the eight's second is to the LEFT, where the pull pays: a left circle is whole from 0 or above")
    print("       and cut short from -70; the eight is whole only begun near 0 (left circle first, the right one brings A + B back); ten spins end in their second turn.")
    print("LEAN AND RESERVE")
    for v, R in ((0.3, 0.45), (0.36, 0.30), (0.4, 0.15), (0.5, 0.45)):
        print(f"  {v:.2f} m/s round {100 * R:.0f} cm: lean {lean(v, R):.1f} deg, {math.degrees(v / R):.0f} deg/s")
    print(f"  the speed at which the lean of the curve and the wheel's own rolling round agree: sqrt(g r) = {math.sqrt(model.G * model.R_WHEEL):.2f} m/s")
    D = law.design_all(P)
    s = sprint(P, D["pitch"]["K"][0][0])
    print(f"  sprint: full command {PWM_MOST:.0f} PWM, friction {s['friction_pwm']:.0f}, reserve for {RESERVE_DEG} deg of pitch error {s['reserve_pwm']:.0f}: plan at most {s['counts_a_tick']:.0f} counts a tick = {s['m_s']:.2f} m/s; "
          + "; ".join(f"{v} m/s takes {u:.0f} PWM" for v, u in s["pwm_at"].items()))


if __name__ == "__main__":
    main()
