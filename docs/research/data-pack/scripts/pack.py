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


HELD_OUT = ("2026-12-13-u10-2-00", "2026-12-13-u10-4-00", "2026-12-13-u10-5-01", "2026-12-13-u10-11-00")  # of the first 30 runs
FIRST_SESSIONS = ("2026-12-13-", "2026-12-14-s")


def index(every: bool = False) -> list[dict]:
    """One dict per run (runs/index.csv): the runs recorded at 200 a second. every: also those that Bluetooth carried, about 5 a
    second and without rates, heading and motor commands. No table and no fit can use those. (An index without the column is older than 2026-12-16: all from USB.)"""
    with open(ROOT / "runs" / "index.csv", encoding="utf-8") as f:
        return [row for row in csv.DictReader(f) if every or row.get("source", "usb") == "usb"]


def held_out() -> set[str]:
    """Runs that no fit may use, so that they can judge it: the four of the first 30, and of everything imported later the
    second, sixth, tenth ... run of 5 s or more, in the order of the index."""
    later = [m["run"] for m in index() if not m["run"].startswith(FIRST_SESSIONS) and float(m["seconds_on"]) >= 5]
    return set(HELD_OUT) | set(later[1::4])


def run(run_id: str) -> dict[str, np.ndarray]:
    """One run as columns. t = seconds since the motors came on (negative before)."""
    with gzip.open(ROOT / "runs" / f"{run_id}.csv.gz", "rt", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    assert tuple(rows[0]) == COLUMNS, rows[0]
    data = np.array([[x or "nan" for x in row] for row in rows[1:]], dtype=float)  # empty: Bluetooth does not carry it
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
