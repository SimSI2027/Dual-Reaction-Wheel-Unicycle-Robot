"""Every table of the data pack, from the CSV files alone: python tables.py  ->  ../results/*.md

standing.md  standing quality of each run (sway, shake, drive rocking, flywheel speeds)
starts.md    how each run began: lean at the start against the stored zero and against the run's own balance point
limits.md    how close each run came to the reworked firmware's stop rules
turns.md     every turn burst found in the motor commands, and what it did to the heading
timing.md    the reworked firmware's state frames: loop time, missing telemetry frames, battery
"""

from __future__ import annotations

import numpy as np
from pack import (
    GYRO_PER_DEG_S,
    ROOT,
    STORED_ZERO,
    TICK,
    band_rms,
    index,
    motors_on_until,
    run,
    states,
    window,
)

OUT = ROOT / "results"


def table(head: list[str], rows: list[list], note: str = "") -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines) + ("\n\n" + note if note else "") + "\n"


def standing_row(r: dict, w: slice) -> list:
    a, b = r["fly_a"][w], r["fly_b"][w]
    c = r["pwm_c"][w]
    seconds = (w.stop - w.start) * TICK
    return [f"{r['roll'][w].mean():.2f}", f"{r['roll'][w].std():.2f}", f"{r['pitch'][w].std():.2f}",
            f"{band_rms(r['gyro_pitch'][w] / GYRO_PER_DEG_S, 7, 25):.1f}",
            f"{((c[1:] * c[:-1]) < 0).sum() / seconds:.0f}", f"{((a - b) / 2).mean():.0f}", f"{((a + b) / 2).mean():.0f}",
            f"{max(np.abs(a).max(), np.abs(b).max()):.0f}"]


def standing(runs: list[dict]) -> str:
    head = ["run", "firmware", "extras", "window s", "roll mean", "roll sd", "pitch sd", "shake 7-25 Hz", "drive reversals /s",
            "flywheels against each other", "together", "peak"]
    first, whole = [], []
    for m in runs:
        r = run(m["run"])
        end = motors_on_until(r)
        if end < 8:
            continue
        first.append([m["run"], m["firmware"], m["features"], "1.5-7.5", *standing_row(r, window(r, 1.5, 7.5))])
        if (not m["keys"] or m["keys"].startswith("zero calibration")) and end > 25:
            whole.append([m["run"], m["firmware"], m["features"], f"1.5-{end - 0.5:.1f}", *standing_row(r, window(r, 1.5, end - 0.5))])
    note = ("Units: degrees, degrees/s (shake: RMS of the front-to-back gyro between 7 and 25 Hz), flywheel units of the status line "
            "(encoder counts per 5 ms / 20). Extras: the reworked firmware's control features (7 = slow trim, heading fixes and the "
            "unused dead-zone lift switched on, 0 = all off). The stock program has none. A drive reversal is a sign change of the drive "
            "motor command.")
    return ("# Standing quality\n\n## First 6 s after the start (every run of 8 s or more)\n\n" + table(head, first) +
            "\n## Whole run, runs without any key\n\n" + table(head, whole, note))


def starts(runs: list[dict]) -> str:
    head = ["run", "firmware", "roll at start, off stored zero", "pitch off stored zero", "roll rate at start deg/s",
            "balance point (roll mean 1.5-7.5 s)", "roll at start, off balance point", "fastest flywheel in the first 0.5 s", "ended by"]
    rows = []
    for m in runs:
        r = run(m["run"])
        k = int(np.flatnonzero(r["on"])[0])
        rate = r["gyro_roll"][max(0, k - 10):k + 1].mean() / GYRO_PER_DEG_S
        end = motors_on_until(r)
        point = r["roll"][window(r, 1.5, 7.5)].mean() if end >= 8 else None
        w = window(r, 0, 0.5)
        rows.append([m["run"], m["firmware"], f"{r['roll'][k] - STORED_ZERO[0]:+.2f}", f"{r['pitch'][k] - STORED_ZERO[1]:+.2f}",
                     f"{rate:+.1f}", "" if point is None else f"{point:.2f}",
                     "" if point is None else f"{r['roll'][k] - point:+.2f}",
                     f"{max(np.abs(r['fly_a'][w]).max(), np.abs(r['fly_b'][w]).max()):.0f}", m["ended_by"]])
    note = ("Stored zeros: roll 3.0, pitch 1.0 degrees in every run. The balance point is where the robot really stood, so it is "
            "known only for runs that lasted 8 s or more. Roll rate: mean of the last 50 ms before the first motor command.")
    return "# Starts\n\n" + table(head, rows, note)


def longest(mask: np.ndarray) -> int:
    best = n = 0
    for x in mask:
        n = n + 1 if x else 0
        best = max(best, n)
    return best


def limits(runs: list[dict]) -> str:
    head = ["run", "firmware", "s on", "fastest flywheel", "s above 60", "longest at 72+ (s)", "longest at 85+ (ticks)",
            "longest flywheel command at 3500 (s)", "fastest drive", "longest drive command at 6000 (s)",
            "largest angle step per tick (deg)", "ended by"]
    rows = []
    for m in runs:
        r = run(m["run"])
        on = np.flatnonzero(r["on"])
        w = slice(int(on[0]), int(on[-1]) + 1)
        fly = np.maximum(np.abs(r["fly_a"][w]), np.abs(r["fly_b"][w]))
        sat = (np.abs(r["pwm_a"][w]) >= 3500) | (np.abs(r["pwm_b"][w]) >= 3500)
        step = max(np.abs(np.diff(r["roll"][w])).max(initial=0), np.abs(np.diff(r["pitch"][w])).max(initial=0))
        rows.append([m["run"], m["firmware"], m["seconds_on"], f"{fly.max():.0f}", f"{(fly >= 60).sum() * TICK:.2f}",
                     f"{longest(fly >= 72) * TICK:.2f}", longest(fly >= 85), f"{longest(sat) * TICK:.2f}",
                     f"{np.abs(r['drive'][w]).max():.0f}", f"{longest(np.abs(r['pwm_c'][w]) >= 6000) * TICK:.2f}", f"{step:.2f}",
                     m["ended_by"]])
    note = ("Stop rules of the reworked firmware 1.0.0, for comparison: a flywheel at 85 or more for 5 ticks, or at 72 or more for 0.5 s; "
            "a flywheel command at its limit (3500) for 0.3 s; drive wheel above 40 for 10 ticks or above 25 for 0.5 s; drive command at "
            "6000 for 0.5 s; an angle step above 10 degrees in one tick. The stock program has none of these.")
    return "# How close each run came to the stop rules\n\n" + table(head, rows, note)


def turns(runs: list[dict]) -> str:
    """A turn command adds the same amount to both flywheel commands and the body turns the other way. So a turn burst is a
    stretch where half the sum of the two flywheel commands is beyond 200 while the yaw gyro reads beyond 200 counts
    (12 deg/s) the opposite way; stretches less than 0.1 s apart count as one, and a burst lasts at least 0.05 s."""
    head = ["run", "firmware", "burst at s", "direction", "length s", "flywheels before (A, B)", "flywheel peak", "yaw rate peak (deg/s)",
            "yaw during the burst (deg)", "yaw rate back after it (deg/s)", "yaw change in 1 s (deg)", "in 2.5 s (deg)"]
    rows = []
    for m in runs:
        r = run(m["run"])
        common = (r["pwm_a"] + r["pwm_b"]) / 2
        g = r["gyro_yaw"]
        hot = r["on"] & (np.abs(common) > 200) & (np.abs(g) > 200) & (np.sign(common) != np.sign(g))
        idx = np.flatnonzero(hot)
        groups = np.split(idx, np.flatnonzero(np.diff(idx) > 20) + 1) if len(idx) else []
        for grp in groups:
            k, j = int(grp[0]), int(grp[-1]) + 1
            if (j - k) * TICK < 0.05:
                continue
            sign = np.sign(g[k:j].mean())
            b0 = max(0, k - 20)
            one, two = min(len(g) - 1, k + 200), min(len(g) - 1, k + 500)
            back = g[j:j + 60] * sign
            peak = max(np.abs(r["fly_a"][k:j + 40]).max(), np.abs(r["fly_b"][k:j + 40]).max())
            rows.append([m["run"], m["firmware"], f"{r['t'][k]:.2f}", "left" if sign > 0 else "right", f"{(j - k) * TICK:.2f}",
                         f"{r['fly_a'][b0]:.0f}, {r['fly_b'][b0]:.0f}", f"{peak:.0f}",
                         f"{np.abs(g[k:j]).max() / GYRO_PER_DEG_S:.0f}", f"{r['yaw'][j] - r['yaw'][k]:+.1f}",
                         f"{min(0.0, back.min(initial=0)) / GYRO_PER_DEG_S:.0f}",
                         f"{r['yaw'][one] - r['yaw'][k]:+.1f}", f"{r['yaw'][two] - r['yaw'][k]:+.1f}"])
    note = ("Left = positive yaw. Yaw is the angle sensor's integrated heading (no magnetometer). \"Yaw rate back\": the fastest turn the "
            "other way in the 0.3 s after the burst (0 if none). The stock program spins as long as the key is held; the reworked "
            "firmware 1.0.0 ends a turn by itself once a flywheel reads 30 in the turn's direction or after 0.6 s.")
    return "# Turn bursts\n\n" + table(head, rows, note)


def timing() -> str:
    head = ["session", "state frames", "loop time max, first frame (us)", "loop time max, last frame (us)", "steps of the maximum (us)",
            "telemetry frames per 200 ticks, median (min)", "battery min..max (V)", "imu missing"]
    rows = []
    for m in sorted(p.stem for p in (ROOT / "states").glob("*.csv")):
        s = states(m)
        if not s:
            continue
        tmax = [x["tick_us_max"] for x in s]
        steps = sorted({int(b - a) for a, b in zip(tmax, tmax[1:]) if b > a})
        per = []
        for a, b in zip(s, s[1:]):
            dt = b["ticks"] - a["ticks"]
            if 150 <= dt <= 250:  # one second apart, no restart in between
                per.append((b["frame"] - a["frame"]) * 200 / dt)
        volts = [x["battery_v"] for x in s if x["battery_v"] > 20]
        rows.append([m, len(s), f"{tmax[0]:.0f}", f"{tmax[-1]:.0f}", ", ".join(map(str, steps)) or "-",
                     f"{np.median(per):.0f} ({min(per):.0f})" if per else "-",
                     f"{min(volts):.2f}..{max(volts):.2f}" if volts else "-", f"{max(x['imu_missing'] for x in s):.0f}"])
    note = ("The state frame is sent once a second while the motors are off, in place of one telemetry frame. Loop time max is the "
            "longest control step since power-on as the firmware measured it. Battery: readings above 20 V only (below that the "
            "board ran on USB power).")
    return "# The reworked firmware's state frames\n\n" + table(head, rows, note)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    runs = index()
    for name, text in (("standing", standing(runs)), ("starts", starts(runs)), ("limits", limits(runs)), ("turns", turns(runs)),
                       ("timing", timing())):
        (OUT / f"{name}.md").write_text(text, encoding="utf-8")
        print("wrote", OUT / f"{name}.md")


if __name__ == "__main__":
    main()
