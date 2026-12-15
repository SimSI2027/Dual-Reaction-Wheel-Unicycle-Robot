"""Load the data pack. Everything else in scripts/ builds on this file. Needs numpy."""

from __future__ import annotations

import csv
import gzip
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TICK = 0.005  # s per frame: one telemetry frame per 5 ms control tick
GYRO_PER_DEG_S = 16.4  # gyro counts per degree/s (full scale 2000 deg/s)
COLUMNS = ("t", "roll", "pitch", "yaw", "gyro_roll", "gyro_pitch", "gyro_yaw", "fly_a", "fly_b", "drive", "pwm_a", "pwm_b",
           "pwm_c")
STORED_ZERO = (3.0, 1.0)  # roll and pitch zero stored in the robot in every recorded run (degrees)


def index() -> list[dict]:
    """One dict per run (runs/index.csv)."""
    with open(ROOT / "runs" / "index.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run(run_id: str) -> dict[str, np.ndarray]:
    """One run as columns. t = seconds since the motors came on (negative before)."""
    with gzip.open(ROOT / "runs" / f"{run_id}.csv.gz", "rt", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    assert tuple(rows[0]) == COLUMNS, rows[0]
    data = np.array(rows[1:], dtype=float)
    out = {name: data[:, k] for k, name in enumerate(COLUMNS)}
    out["on"] = (out["pwm_a"] != 0) | (out["pwm_b"] != 0) | (out["pwm_c"] != 0)
    return out


def states(session: str) -> list[dict] | None:
    """The reworked firmware's state frames of one session, or None (stock program: it has none)."""
    path = ROOT / "states" / f"{session}.csv"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]


def window(r: dict, t0: float, t1: float) -> slice:
    """Frames with t0 <= t < t1 (seconds after the motors came on)."""
    t = r["t"]
    return slice(int(np.searchsorted(t, t0 - 1e-9)), int(np.searchsorted(t, t1 - 1e-9)))


def motors_on_until(r: dict) -> float:
    """Seconds from the start to the last frame with a motor command."""
    return float(r["t"][np.flatnonzero(r["on"])[-1]])


def band_rms(x: np.ndarray, lo: float, hi: float) -> float:
    """RMS of x in the band lo..hi Hz (mean removed), from its spectrum."""
    x = x - x.mean()
    p = np.abs(np.fft.rfft(x)) ** 2 * 2 / len(x) ** 2
    f = np.fft.rfftfreq(len(x), TICK)
    return float(np.sqrt(p[(f > lo) & (f < hi)].sum()))
