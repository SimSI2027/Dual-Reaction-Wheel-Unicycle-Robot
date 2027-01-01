# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Loads the flown recordings of the data pack for the algorithm's fits: fast rows (25 or 50 a second), black boxes (200 a second), notes.

    sessions()            -> the session folders flown with the tension wheel on the belt (the robot as it is now)
    load(session)         -> dict(fd=rows, boxes=[slot...], notes=[...], states=[...], fw=version, tx=[...])

Rows are numpy arrays by column. Everything is read from docs/research/data-pack/incoming; nothing here talks to a robot.
Units are the firmware's: degrees, reaction wheels in units (encoder counts a tick / 20), drive in counts a tick, commands in PWM.
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
INCOMING = ROOT / "docs" / "research" / "data-pack" / "incoming"
sys.path.insert(0, str(ROOT / "docs" / "research" / "data-pack" / "prep"))
import fast_frames  # noqa: E402

TICK = 0.005
# the robot as it is now: tension wheel on the drive belt (flight 6 on). What flew, by session.
TIGHT = {"2026-12-27-f": "2.9.2", "2026-12-27-g": "2.9.4", "2026-12-28-a": "3.0.0", "2026-12-28-b": "3.0.0", "2026-12-28-c": "3.1.1"}
# flown since the numbers in params.json were fitted: not in their fit, so what they say of it is a prediction (flight9.py; fit.py --with-flight9, --with-flight10)
LATER = {"2026-12-29-a": "3.3.0", "2026-12-30-a": "3.5.0", "2026-12-30-b": "3.6.0", "2026-12-31-a": "3.7.0", "2027-01-01-a": "3.8.0", "2027-01-01-b": "3.8.0"}
WITH: tuple[str, ...] = ()                             # the later flights that are looked at as well
FLIGHT_9 = ("2026-12-29-a",)
FLIGHT_10 = ("2026-12-29-a", "2026-12-30-a")           # flight 9 and flight 10
FLIGHT_11 = ("2026-12-29-a", "2026-12-30-a", "2026-12-30-b")   # flights 9 to 11
FLIGHT_12 = (*FLIGHT_11, "2026-12-31-a")                       # flights 9 to 12
FLIGHT_13 = (*FLIGHT_12, "2027-01-01-a", "2027-01-01-b")      # flights 9 to 13 (flight13.py; in no fit yet)
BUMPS_OUT = ("2026-12-30-a", "2026-12-30-b", "2026-12-31-a")                        # its boxes hold two collisions: what follows a touch is a wall's push, not the model's, and is left out
FD = ("tick", "roll", "pitch", "yaw", "fly_a", "fly_b", "drive", "pwm_a", "pwm_b", "pwm_c")
BB = ("tick", "roll", "pitch", "heading", "enc_a", "enc_b", "drive", "pwm_a", "pwm_b", "pwm_c", "phase", "running", "firm", "bumped")
_cache: dict = {}


def sessions() -> list[str]:
    return sorted({**TIGHT, **{k: v for k, v in LATER.items() if k in WITH}})


def lines_of(session: str) -> list[dict]:
    with gzip.open(INCOMING / session / "recording.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def load(session: str) -> dict:
    if session in _cache:
        return _cache[session]
    lines = lines_of(session)
    fd = [x for x in lines if x["k"] == "fd"]
    out = {"fd": {k: np.array([x[k] for x in fd], float) for k in FD}}
    out["fd"]["every"] = np.array([x.get("every", 8) for x in fd], float)
    out["fd"]["rec_t"] = np.array([x["t"] for x in fd], float)
    out["notes"] = [x for x in lines if x["k"] == "fn"]
    out["states"] = [x for x in lines if x["k"] == "fs"]
    out["app"] = [x for x in lines if x["k"] == "state"]
    out["tx"] = [x for x in lines if x["k"] == "tx"]
    out["fw"] = [x for x in lines if x["k"] == "fw"]
    frames = []
    for x in lines:
        if x["k"] == "bb":
            try:
                f = fast_frames.decode(bytes.fromhex(x["hex"].replace(" ", "")))
            except ValueError:
                f = None
            if f:
                frames.append(f)
    boxes, seen = [], set()
    for s in fast_frames.box(frames):
        key = (s["run"], s["slot"], s["last_tick"])
        if not s["whole"] or key in seen:
            continue
        seen.add(key)
        rows = s["rows"]
        b = {k: np.array([r[k] for r in rows], float) for k in BB}
        b["want_common"] = np.array([np.nan if r["want_common"] is None else r["want_common"] for r in rows])
        b["want_opposed"] = np.array([np.nan if r["want_opposed"] is None else r["want_opposed"] for r in rows])
        b["plan_speed"] = np.array([np.nan if r["plan_speed"] is None else r["plan_speed"] for r in rows])
        b["to_go"] = np.array([np.nan if r["to_go"] is None else r["to_go"] for r in rows])
        boxes.append({"session": session, "run": s["run"], "slot": s["slot"], "kind": s["kind_name"], "reason": s["reason"], "before": s["before"],
                      "turn_law": s["turn_law"], "drive_law": s["drive_law"], **b})
    out["boxes"] = boxes
    _cache[session] = out
    return out


if __name__ == "__main__":
    for s in sessions():
        d = load(s)
        n = sum(len(b["tick"]) for b in d["boxes"])
        off = sum(int((b["running"] == 0).sum()) for b in d["boxes"])
        kinds = {}
        for b in d["boxes"]:
            kinds[b["kind"]] = kinds.get(b["kind"], 0) + 1
        print(f"{s} fw {({**TIGHT, **LATER})[s]}: {len(d['fd']['tick'])} fast rows, {len(d['boxes'])} boxes, {n} rows at 200 a second ({n * TICK:.0f} s), {off} of them with the motors off; {kinds}")
