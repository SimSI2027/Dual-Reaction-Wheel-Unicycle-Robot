# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The push out of the calm (the owner, flight 13): the robot has stopped and stands, and then the drive wheel shoves, with no order behind it.

    python docs/research/data-pack/scripts/shoves.py [session ...] [--show N]

A shove: for half a second the wheel goes less than 1.5 counts a tick in the mean, the body turns front to back less than 12 deg/s (root mean square) and the
command stays under 1,500 PWM; within the next 0.35 s the command passes 2,500; and no order was sent from 1.0 s before it to 0.3 s after it began (the app's
frames: a drive, a turn, home, a limit, a push). "After a move" counts from the last order that moved it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rungs13 import M_S, PACK, load  # noqa: E402

MOVES = ("797810", "797864", "797865", "797869", "79786700")


def find(lines: list[dict]) -> tuple[list[dict], float, dict]:
    fd = [x for x in lines if x["k"] == "fd"]
    d = {k: np.array([x[k] for x in fd], float) for k in ("t", "tick", "roll", "pitch", "yaw", "fly_a", "fly_b", "drive", "pwm_c")}
    orders = np.array([x["t"] for x in lines if x["k"] == "tx" and str(x.get("hex", "")).upper().startswith(MOVES)])
    up, begun = [], None
    for x in lines:
        if x["k"] == "event" and str(x.get("msg", "")).startswith("Run started"):
            begun = x["t"]
        elif x["k"] == "event" and begun and str(x.get("msg", "")).startswith(("Run ended", "Stop and")):
            up.append((begun + 3, x["t"] - 0.5))
            begun = None
    out, calm_s = [], 0.0
    for a, b in up:
        i0, i1 = np.searchsorted(d["t"], (a, b))
        t = d["tick"][i0:i1] * 0.005
        if len(t) < 100:
            continue
        rate = np.diff(d["pitch"][i0:i1], prepend=d["pitch"][i0]) / np.maximum(0.005, np.diff(t, prepend=t[0] - 0.02))
        v, u, wall = d["drive"][i0:i1], d["pwm_c"][i0:i1], d["t"][i0:i1]
        last = -9.0
        for i in range(25, len(t) - 18):
            w = slice(i - 25, i)
            if np.abs(v[w]).mean() > 1.5 or np.sqrt((rate[w] ** 2).mean()) > 12 or np.abs(u[w]).max() > 1500:
                continue
            calm_s += 0.02
            n = slice(i, i + 18)
            if np.abs(u[n]).max() < 2500 or t[i] - last < 1.5 or ((orders > wall[i] - 1.0) & (orders < wall[i] + 0.65)).any():
                continue
            j = i + int(np.argmax(np.abs(u[n]) > 2500))
            m = slice(j, min(len(t), j + 75))
            since = orders[orders < wall[i]]
            out.append({"t": round(float(wall[j]), 2), "i": i0 + j, "after_a_move": round(float(wall[j] - since[-1]), 1) if len(since) else None, "command": int(u[m][np.argmax(np.abs(u[m]))]),
                        "wheel": round(float(np.abs(v[m]).max() * M_S), 2), "way_cm": round(float(np.ptp(np.cumsum(v[m])) * M_S * 2), 1),
                        "lean_before": round(float(d["pitch"][i0:i1][w].mean()), 1), "drift": round(float(d["pitch"][i0:i1][w][-5:].mean() - d["pitch"][i0:i1][w][:5].mean()), 2),
                        "lean_then": round(float(np.ptp(d["pitch"][i0:i1][m])), 1), "turn_then": round(float(np.ptp(np.unwrap(d["yaw"][i0:i1][m], period=360))))})
            last = t[j]
    return out, calm_s, d


def main() -> int:
    show = int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 0
    names = [a for a in sys.argv[1:] if a[:2] == "20"] or ["2027-01-01-a", "2027-01-01-b"]
    for s in names:
        lines = load(PACK / s / "recording.jsonl.gz")
        got, calm, d = find(lines)
        print(f"{s}: {len(got)} shoves out of the calm, in {calm:.0f} s of calm")
        for x in got:
            print("  ", {k: v for k, v in x.items() if k != "i"}, [(round(n["t"] - x["t"], 1), n["what"], n["a"], n["b"]) for n in lines if n["k"] == "fn" and abs(n["t"] - x["t"]) < 1.2 and n["what"] not in (6, 7)])
        for x in got[:show]:
            for i in range(x["i"] - 22, x["i"] + 30, 2):
                print(f"     {d['t'][i] - x['t']:+.2f} pitch {d['pitch'][i]:+.2f} roll {d['roll'][i]:+.2f} v {d['drive'][i] * M_S:+.2f} cmd {d['pwm_c'][i]:+.0f} A+B {d['fly_a'][i] + d['fly_b'][i]:+.0f} yaw {d['yaw'][i]:.1f}")
            print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
