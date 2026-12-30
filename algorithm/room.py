# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Room to catch itself (F27, firmware 3.6.0, CT-54; docs/ALGORITHM.md chapter 9). Nothing here talks to a robot.

    python algorithm/room.py            # the law, checked against the model's own equations; the table of planned speeds; about a second

A body that leans by q deg and tips at r deg/s is caught only by a wheel that gains

    dv = (w q + r) (1 + w tau) / c

of speed. The model (model.py, stage A and E): th'' = w2 th - c v', with th in deg and v in counts a tick. The part of the fall that grows is
x = th + th'/w (x' = w x - (c / w) v'): a gain of speed dv takes dv c / w off it, so x = 0 needs dv = w x / c = (w q + r) / c. The motor gives that
gain after its time constant, v' = (v_asked - v) / tau, and the integral of v' e^(-w t) over the catch is dv / (1 + w tau): the fall has grown by
1 + w tau meanwhile. What the wheel can gain is what the motor has left: the speed it reaches at the command's limit, less the speed it has. So

    planned speed <= top speed - dv(the fall that must always be caught)

and a plan may change its speed only as fast as the lean that goes with the change fits into what is left: a lean of c a / w2 for a change of
a counts a tick per second needs a (1 + w tau) / w counts a tick itself.

The check below does not use the formula: it integrates the model's two equations with the motor's lag for a body that leans and tips, asks the
wheel for a step of speed, and finds by halving the smallest step after which the body does not fall on. Both must agree.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model  # noqa: E402

M_PER_COUNT_TICK = 0.2075 / 3117 * 200.0      # m/s for one count a tick: 3117 counts a turn of the drive wheel, 20.75 cm round
# What the firmware has (control.c): the speed of the wheel for a command, the friction's share, the limits, SF-5's bound less set 5's reserve
SPEED_PER_PWM, FRICTION, CMD_MAX, CMD_CATCH, SF5_PLAN = 0.0109, 600.0, 6000.0, 7000.0, 42.0
LEAN, TIPS = 4.0, 15.0                         # deg, deg/s: the fall that must always be caught (flight 10: 4 to 4.5 deg forward)


def numbers(name: str = "params-flight10.json") -> tuple[float, float, float]:
    P = model.load(name)
    return math.sqrt(P["w2"]), abs(P["c"]), P["tau"]


def formula(q: float, r: float, w: float, c: float, tau: float) -> float:
    """Counts a tick the wheel must gain."""
    return (w * q + r) * (1.0 + w * tau) / c


def caught(q: float, r: float, dv: float, w: float, c: float, tau: float, seconds: float = 4.0, dt: float = 0.0005) -> bool:
    """The model's equations, integrated: th'' = w2 th - c v', v' = (dv - v) / tau. True if the body has come back through upright (it then falls the other way:
    the step was enough); False if it fell on."""
    th, om, v = q, r, 0.0
    for _ in range(round(seconds / dt)):
        acc = (dv - v) / tau
        om += (w * w * th - c * acc) * dt
        th += om * dt
        v += acc * dt
        if th <= 0.0:
            return True
        if th > 45.0:
            return False
    return False


def least(q: float, r: float, w: float, c: float, tau: float) -> float:
    lo, hi = 0.0, 500.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if caught(q, r, mid, w, c, tau) else (mid, hi)
    return hi


def check(say=print) -> dict:
    w, c, tau = numbers()
    say(f"The model of flights 6 to 10: w = {w:.2f} /s, c = {c:.2f} deg/s2 per count a tick per second ({c / M_PER_COUNT_TICK:.0f} per m/s2), the drive's time constant {1000 * tau:.0f} ms")
    worst = 0.0
    say("lean deg, tips deg/s:  by the formula   by the model's equations   (m/s)")
    for q, r in ((1.0, 0.0), (2.0, 10.0), (4.0, 0.0), (4.0, 15.0), (4.5, 15.0), (6.0, 20.0), (8.0, 0.0), (0.0, 30.0)):
        f, n = formula(q, r, w, c, tau), least(q, r, w, c, tau)
        worst = max(worst, abs(n - f) / f)
        say(f"   {q:4.1f} {r:5.1f}        {f:6.2f} counts a tick   {n:6.2f}        ({f * M_PER_COUNT_TICK:.2f})")
    dv = formula(LEAN, TIPS, w, c, tau)
    say(f"the two agree within {100 * worst:.1f} per cent. The fall that must always be caught, {LEAN:.0f} deg and {TIPS:.0f} deg/s: {dv:.1f} counts a tick, {dv * M_PER_COUNT_TICK:.2f} m/s")
    say("(the owner's numbers, with c = 370 per m/s2 of the fit before flight 10: 0.22 m/s)")
    say("")
    say("The planned top speed, by how strong this robot's drive is (what the firmware learns as it rolls; a low battery is in it):")
    say("  strength   top at 6,000   top at 7,000   planned <= top(7,000) - dv   set 7 plans   (3.5.0 planned)")
    rows = []
    for strength in (0.75, 0.82, 0.9, 1.0, 1.1):
        t6, t7 = SPEED_PER_PWM * strength * (CMD_MAX - FRICTION), SPEED_PER_PWM * strength * (CMD_CATCH - FRICTION)
        plan, was = min(SF5_PLAN, t7 - dv), min(SF5_PLAN, min(52.0, t6) - 10.0)
        rows.append((strength, t6, t7, plan, was))
        say(f"   {strength:5.2f}     {t6 * M_PER_COUNT_TICK:5.2f} m/s      {t7 * M_PER_COUNT_TICK:5.2f} m/s        {(t7 - dv) * M_PER_COUNT_TICK:5.2f} m/s               {plan * M_PER_COUNT_TICK:5.2f} m/s     ({was * M_PER_COUNT_TICK:5.2f}; it left {(t6 - was) * M_PER_COUNT_TICK:.2f} m/s of room)")
    say("(set 7 plans no faster than 42 counts a tick, 0.56 m/s, whatever the motor has: SF-5 ends a run above 52 for half a second)")
    say("")
    a = 30.0
    say(f"A change of speed needs room too. Flight 10's fall: at 0.42 m/s the plan sped up at {a:.0f} counts a tick per second; the lean that goes with it is "
        f"{c * a / (w * w):.1f} deg, and standing up from it again takes {a * (1 + w * tau) / w:.1f} counts a tick ({a * (1 + w * tau) / w * M_PER_COUNT_TICK:.2f} m/s) of the wheel.")
    say(f"Set 7 gives a plan (top - speed) x {w / (1 + w * tau):.2f} counts a tick per second, and a brake as much as the wheel can run ahead for below 6,000.")
    return {"dv": dv, "agree": worst, "rows": rows, "w": w, "c": c, "tau": tau}


if __name__ == "__main__":
    out = check()
    sys.exit(0 if out["agree"] < 0.03 else 1)
