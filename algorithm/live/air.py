# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""A wheel in the air or a shove? What tells them apart, for the rule for a drive wheel without hold (SF-21). SIMULATED; a study for F29, nothing is built on it.

    python algorithm/live/air.py [robots]

Under set 8 SF-21 waits while the body falls off its plan, so that a shove can be caught (docs/firmware-spec/04-safety.md). The second attack of F28 showed the
price: a robot lifted and swung in the hands looks like a fall, and its motors go off late (docs/firmware/history/F28-LOG.md, section 16). This flies the firmware's own
C code on the fault campaign's simulated robots (firmware/scripts/monte_carlo.py): each stands, then it is shoved on the floor, or lifted and swung, or tipped,
or rocked by a hand on its top. Two things are measured in the first tenths of a second after that:

1. how fast the drive wheel answers: the largest change of its speed in 40 ms, counts a tick;
2. whether the body answers the wheel: the change of the pitch rate over a window that begins 60 ms after (a shove of 50 ms is over by then), less gravity's
   part (49.4 /s2 times the lean), as a share of what the wheel's change of speed must have done to it (7 deg/s a count a tick, against the wheel): the rule's
   own numbers, taken from the change of the rate and not from the rate.

Found (16 robots): the wheel's speed changes alike on the floor and in the air (20 to 26 counts a tick in 40 ms: the motor and the belt's play decide), so
that tells nothing. The body's answer does: 52 to 109 % on the floor after a shove of 120 to 200 deg/s, -41 to +47 % in the hands.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "firmware" / "scripts"), str(ROOT / "firmware" / "tests" / "model")]
os.environ["FW_FIRST_HOLD"] = "8"
import monte_carlo
import numpy as np
from monte_carlo import fwcore, scenario

T, LONG = 14.0, 3.0                      # s: the hands or the shove come after 8 s of standing
FIRST = 9100                             # the first simulated robot
LOOSE, FIRM = [2.0, 0.3, 0.0], [5.0, 0.7, 0.0]   # hands: Hz, damping, play
WINDOWS = ((12, 32), (12, 52))           # ticks after the event: 60 to 160 ms, 60 to 260 ms


def swing(amp: float, hz: float, bias: float = 0.0) -> list:
    """A hand that moves: pieces of 25 ms of a sine, deg/s2 on the body."""
    return [{"at": round(T + k * 0.025, 3), "do": "push", "pitch": bias + amp * math.sin(2 * math.pi * hz * k * 0.025), "seconds": 0.025} for k in range(int(LONG / 0.025))]


def cases() -> dict:
    out = {f"floor: shoved {'forward' if way > 0 else 'back'} to {rate} deg/s": [{"at": T, "do": "push", "pitch": way * rate / 0.05, "seconds": 0.05}]
           for rate in (120, 160, 200) for way in (1, -1)}
    air = {"at": T, "do": "hold", "value": "air"}
    out.update({
        "air: swung 6 deg at 1 Hz": [{**air, "hands": LOOSE}, *swing(6 * 118, 1.0)],
        "air: swung 6 deg at 1.5 Hz": [{**air, "hands": LOOSE}, *swing(6 * 69, 1.5)],
        "air: swung 3 deg at 1.5 Hz": [{**air, "hands": LOOSE}, *swing(3 * 69, 1.5)],
        "air: firm hands, swung 4 deg at 2.5 Hz": [{**air, "hands": FIRM}, *swing(4 * 740, 2.5)],
        "air: lifted and tipped 8 deg": [{**air, "hands": LOOSE}, *swing(0, 1, bias=8 * 158)],
        "floor: a hand on its top rocks it 6 deg at 1.5 Hz": [{"at": T, "do": "hold", "value": True, "hands": [*LOOSE, 1]}, *swing(6 * 69, 1.5)],
    })
    return out


def one(number: int, actions: list) -> dict | None:
    p, extra = monte_carlo.robot(number, monte_carlo.SLACK)
    scn = {"title": "air", "duration_s": T + LONG, "robot": {}, "actions": [{"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False}, *actions]}
    place = p["place"]
    rec = scenario.play(monte_carlo.FIRMWARE[0], scn, params=p, roll=place["roll_balance"] + extra["start"][0], pitch=place["pitch_balance"] + extra["start"][1],
                        delay_ticks=extra["delay_ticks"], seed=number)
    runs = rec.runs()
    if not runs or (runs[0][1] is not None and runs[0][1] < T):
        return None
    end = runs[0][1]
    k0 = round(T * 200)
    k1 = len(rec.t) if end is None else round(end * 200)
    wheel = np.array(rec.wheels)[k0:min(k1, k0 + 120), 2].astype(float)
    got = {"jump": float(np.abs(wheel[8:] - wheel[:-8]).max()) if len(wheel) > 8 else None, "off": None if end is None else end - T}
    pitch = np.array(rec.truth)[k0 - 400:k1, 1].astype(float)
    zero, pitch = pitch[:300].mean(), pitch[400:]
    rate = np.gradient(pitch) * 200.0 if len(pitch) > 2 else pitch
    for a, b in WINDOWS:
        owed = -7.0 * (wheel[b] - wheel[a]) if b < len(wheel) else 0.0
        if abs(owed) >= 20.0:                # the wheel changed its speed by 3 counts a tick or more
            got[(a, b)] = (rate[b] - rate[a] - 49.4 * float((pitch[a:b] - zero).sum()) * 0.005) / owed
    return got


def main() -> None:
    robots = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    monte_carlo.prepare(str(fwcore.build(fwcore.FW / "build" / "air")), monte_carlo.SLACK, None)
    print(f"SIMULATED, set 8, {robots} robots of the fault campaign. The body's answer: the share of what the wheel's change of speed must have done to the pitch rate.")
    for name, actions in cases().items():
        rows = [r for r in (one(n, actions) for n in range(FIRST, FIRST + robots)) if r]
        jump = sorted(r["jump"] for r in rows if r["jump"] is not None)
        off = sorted(r["off"] for r in rows if r["off"] is not None)
        line = f"{name:50} wheel: {jump[0]:4.0f} to {jump[-1]:4.0f} counts a tick in 40 ms |" if jump else f"{name:50} |"
        for a, b in WINDOWS:
            share = sorted(r[(a, b)] for r in rows if (a, b) in r)
            line += f" answer {a * 5} to {b * 5} ms: {100 * share[0]:+4.0f} to {100 * share[-1]:+4.0f} %, middle {100 * share[len(share) // 2]:+4.0f} ({len(share):2}) |" if share else " - |"
        print(line + (f" motors off in {len(off)} of {len(rows)}, middle {off[len(off) // 2]:.2f} s" if off else " motors stay on"), flush=True)


if __name__ == "__main__":
    main()
