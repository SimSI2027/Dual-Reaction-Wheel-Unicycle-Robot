# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""What the jolt is made of (session F13): the black boxes of flights 1 to 3 (200 a second) by frequency. Nothing here touches a robot.

    python firmware/scripts/jolt_by_frequency.py [--json FILE]
    python firmware/scripts/jolt_by_frequency.py --sim [--version 2.6.1] [--robots 8]

The jolt (silk.py) is the body's angular acceleration over 40 ms, all three axes together. Such a second difference passes 12.5 Hz, 37.5 Hz, 62.5 Hz and
87.5 Hz in full and nothing at 25, 50 and 75 Hz. A reaction wheel that is not quite balanced shakes the sensor once a turn: one unit of its speed is 0.98
turns a second, so wheels at 10 to 80 are 10 to 78 Hz, inside what the box records. If the jolt is that, its frequency follows the wheels' speed.

For every whole slot: the spectrum of the angular acceleration from one tick to the next (roll, pitch, heading), in windows of 64 records (0.32 s) with
the wheels' speeds nearly steady; how much of it lies within 4 Hz of a wheel's turning frequency, and how much within 4 Hz of the same frequency moved
by 17 Hz (what chance would put there); the jolt as silk.py takes it, and again with everything above CUT_HZ taken out.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "tests" / "model"), str(HERE.parent.parent / "docs" / "research" / "data-pack" / "prep")]

import restless  # noqa: E402
import silk  # noqa: E402

HZ = 200.0
WINDOW = 64
TURN_HZ = 4000.0 / 4096.0        # a unit of wheel speed (20 counts a tick) in turns a second
NEAR_HZ = 4.0
DECOY_HZ = 17.0
CUT_HZ = 8.0                     # the body itself: a sweep's 0.24 s up and 0.36 s down, a catch, a wall's first tenth of a second
BANDS = ((0.0, 5.0), (5.0, 10.0), (10.0, 20.0), (20.0, 40.0), (40.0, 70.0), (70.0, 100.1))
AXES = ("roll", "pitch", "heading")


def low(x: np.ndarray, cut: float) -> np.ndarray:
    """x with everything above cut Hz taken out (no phase shift; the ends are held)."""
    n = len(x)
    pad = np.concatenate([np.full(n, x[0]), x, np.full(n, x[-1])])
    spec = np.fft.rfft(pad - np.linspace(pad[0], pad[-1], len(pad)))
    f = np.fft.rfftfreq(len(pad), 1.0 / HZ)
    spec[f > cut] = 0.0
    return (np.fft.irfft(spec, len(pad)) + np.linspace(pad[0], pad[-1], len(pad)))[n:2 * n]


def slot_figures(rows: list[dict]) -> dict | None:
    rows = [r for r in rows if r.get("running", True)]              # as silk.py: only the records with the motors on (an end slot holds the fall after them)
    if len(rows) < 2 * WINDOW:
        return None
    angle = {k: np.array([r[k] for r in rows], float) for k in AXES}
    wheel = {k: np.array([r[k] for r in rows], float) for k in ("fly_a", "fly_b")}        # units: 20 counts a tick
    rms, peak = silk.jolt(angle["pitch"], angle["roll"], angle["heading"])
    calm = {k: low(v, CUT_HZ) for k, v in angle.items()}
    rms_low, peak_low = silk.jolt(calm["pitch"], calm["roll"], calm["heading"])
    out = {"jolt": rms, "jolt_peak": peak, "jolt_low": rms_low, "jolt_peak_low": peak_low, "wheel": float(max(np.abs(wheel["fly_a"]).max(), np.abs(wheel["fly_b"]).max())),
           "bands": {a: [0.0] * len(BANDS) for a in AXES}, "near": 0.0, "decoy": 0.0, "above": 0.0, "windows": 0, "peaks": []}
    f = np.fft.rfftfreq(WINDOW, 1.0 / HZ)
    taper = np.hanning(WINDOW)
    span = 4.0 * np.sin(np.pi * f * silk.SPAN / HZ) ** 2 / (silk.SPAN / HZ) ** 2          # what the jolt's 40 ms second difference passes of an angle
    for i in range(0, len(rows) - WINDOW + 1, WINDOW // 2):
        speeds = [float(np.mean(np.abs(wheel[k][i:i + WINDOW]))) for k in wheel]
        steady = all(float(np.ptp(wheel[k][i:i + WINDOW])) * TURN_HZ <= 2 * NEAR_HZ for k in wheel)
        total = np.zeros(len(f))
        for a in AXES:
            x = angle[a][i:i + WINDOW]
            power = np.abs(np.fft.rfft((x - np.linspace(x[0], x[-1], WINDOW)) * taper) * span) ** 2
            total += power
            for j, (lo, hi) in enumerate(BANDS):
                out["bands"][a][j] += float(power[(f >= lo) & (f < hi)].sum())
        out["windows"] += 1
        if not steady:
            continue
        mine = [s * TURN_HZ for s in speeds if CUT_HZ + NEAR_HZ < s * TURN_HZ < HZ / 2 - NEAR_HZ]
        if not mine:
            continue
        fast = f > CUT_HZ
        near = np.zeros(len(f), bool)
        decoy = np.zeros(len(f), bool)
        for hz in mine:
            near |= np.abs(f - hz) <= NEAR_HZ
            other = hz + DECOY_HZ if hz + DECOY_HZ < HZ / 2 - NEAR_HZ else hz - DECOY_HZ
            decoy |= np.abs(f - other) <= NEAR_HZ
        out["near"] += float(total[near & fast].sum())
        out["decoy"] += float(total[decoy & fast & ~near].sum())
        out["above"] += float(total[fast].sum())
        k = int(np.argmax(np.where(fast, total, 0.0)))
        out["peaks"].append([float(f[k]), *[float(s * TURN_HZ) for s in speeds], float(total[k] / max(total[fast].sum(), 1e-12))])
    return out


def flown() -> list[dict]:
    import flight_report
    import run_line

    out = []
    for flight, folders in restless.FLIGHTS.items():
        for folder in folders:
            if not (restless.INCOMING / folder).is_dir():
                continue
            lines = run_line.read(restless.INCOMING / folder / "recording.jsonl.gz")
            runs = run_line.runs_of(lines)
            for k, (began, ended) in enumerate(runs):
                how = flight_report.ended_by(lines, began, ended)
                for slot in flight_report.box_of(lines, ended, runs[k + 1][0] if k + 1 < len(runs) else float("inf")):
                    if slot["whole"]:
                        got = slot_figures(slot["rows"])
                        if got:
                            kind = slot["kind_name"]
                            out.append({"flight": flight, "folder": folder, "run": k, "kind": f"end ({how})" if kind == "end" else kind, **got})
    return out


def told(name: str, slots: list[dict]) -> dict:
    if not slots:
        return {}
    middle = lambda key: statistics.median(s[key] for s in slots)  # noqa: E731
    bands = {a: [sum(s["bands"][a][j] for s in slots) for j in range(len(BANDS))] for a in AXES}
    whole = sum(sum(v) for v in bands.values())
    near, decoy, above = (sum(s[k] for s in slots) for k in ("near", "decoy", "above"))
    peaks = [p for s in slots for p in s["peaks"] if p[3] > 0.25]
    follows = sum(1 for p in peaks if min(abs(p[0] - p[1]), abs(p[0] - p[2])) <= NEAR_HZ)
    out = {"slots": len(slots), "jolt": middle("jolt"), "jolt_peak": middle("jolt_peak"), "jolt_low": middle("jolt_low"), "jolt_peak_low": middle("jolt_peak_low"),
           "by_band": {f"{lo:.0f} to {min(hi, 100):.0f} Hz": sum(bands[a][j] for a in AXES) / whole for j, (lo, hi) in enumerate(BANDS)},
           "by_axis": {a: sum(bands[a]) / whole for a in AXES}, "above_cut_by_axis": {a: sum(bands[a][1:]) / max(sum(sum(bands[b][1:]) for b in AXES), 1e-12) for a in AXES},
           "near_wheel": near / above if above else None, "near_decoy": decoy / above if above else None, "strong_peaks": len(peaks), "peaks_at_a_wheel": follows}
    print(f"{name:34s} {len(slots):3d} slots: jolt {out['jolt']:5.0f} (peak {out['jolt_peak']:5.0f}); below {CUT_HZ:.0f} Hz alone {out['jolt_low']:5.0f} (peak {out['jolt_peak_low']:5.0f})"
          f" | of the jolt's square, by band: " + ", ".join(f"{k}: {100 * v:.0f} %" for k, v in out["by_band"].items())
          + " | by axis: " + ", ".join(f"{a} {100 * v:.0f} %" for a, v in out["by_axis"].items())
          + (f" | above {CUT_HZ:.0f} Hz, within {NEAR_HZ:.0f} Hz of a wheel's turning: {100 * out['near_wheel']:.0f} % (by chance: {100 * out['near_decoy']:.0f} %); "
             f"strong peaks at a wheel's turning: {follows} of {len(peaks)}" if above else ""), flush=True)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    slots = flown()
    result = {"cut_hz": CUT_HZ, "groups": {}}
    groups = defaultdict(list)
    for s in slots:
        groups[f"{s['flight']}, {s['kind']}"].append(s)
        groups[f"all flights, {s['kind']}"].append(s)
    for name in sorted(groups):
        result["groups"][name] = told(name, groups[name])
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
