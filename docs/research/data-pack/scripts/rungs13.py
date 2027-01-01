# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Flight 13, block by block, from what the robot sent: did it really lean, did it really come round, what ended it, where did the fence speak.

    python docs/research/data-pack/scripts/rungs13.py [recording.jsonl.gz ...] [--json FILE]

The plan's rule (docs/firmware/history/FLIGHT-13.md, section 4): a rung counts only if the robot was whole at its end and leant at least four fifths of the lean told, by
the recorded pitch or roll against where it stood, or came round nine tenths of the turn asked for, by the recorded heading. The lean is the largest from the
order that asks for it (the turn-round, the arc, the tip) to the end of the limit; the heading is the robot's own.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path

import numpy as np

M_S = 0.0133          # m/s for a count a tick
PACK = Path(__file__).resolve().parents[1] / "incoming"
KEYS = ("t", "tick", "roll", "pitch", "yaw", "fly_a", "fly_b", "drive", "pwm_c")
WHY = {1: "the lean stop", 3: "a reaction wheel", 5: "the drive wheel", 6: "the drive at its limit", 8: "the angle sensor", 21: "no hold", 22: "the battery"}


def load(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def hexes(lines, a, b, *starts):
    return [(x["t"], x["hex"]) for x in lines if x["k"] == "tx" and a <= x["t"] < b and str(x.get("hex", "")).upper().startswith(starts)]


def blocks(lines: list[dict]) -> list[dict]:
    """Every block: its name, when it began, when the next one did or the run ended, and whether the run ended in it by itself or by a stop."""
    out, begun = [], None
    for x in (x for x in lines if x["k"] == "event"):
        msg, detail = str(x.get("msg", "")), str(x.get("detail", ""))
        if msg.startswith("Run started"):
            begun = x["t"]
        found = re.match(r'block "([^"]+)"', detail) if msg.startswith("Test pattern: step") else None
        over = msg.startswith(("Run ended", "Stop and disarm"))
        if (found or over) and out and out[-1]["end"] is None:
            out[-1].update(end=x["t"], ended="stop" if msg.startswith("Stop and") else "over" if over else "next", why=f"{msg.split(': ')[-1]}" if msg.startswith("Stop and") else "")
        if found and out and out[-1]["ended"] == "next" and out[-1]["name"] == found[1] and out[-1]["end"] - out[-1]["t"] < 3:
            out.pop()  # a run that goes on here says its first step twice
        if found:
            out.append({"name": found[1], "t": x["t"], "run": begun, "end": None, "ended": None, "why": ""})
    return [b for b in out if b["end"] is not None]


def measure(lines: list[dict], name: str = "") -> list[dict]:
    fd = [x for x in lines if x["k"] == "fd"]
    all_ = {k: np.array([x[k] for x in fd], float) for k in KEYS}
    notes = [x for x in lines if x["k"] == "fn"]
    states = [x for x in lines if x["k"] == "fs"]
    volts = [(x["t"], x["battery"]) for x in lines if x["k"] == "s" and x.get("battery")]
    out = []
    for b in blocks(lines):
        a, z = b["t"], b["end"]
        limits = hexes(lines, a, z, "79786901", "79786902", "79786903")
        rolls, turns = hexes(lines, a, z, "797865"), hexes(lines, a, z, "797810")
        orders = sorted(rolls + turns + limits)
        still = (all_["t"] >= a) & (all_["t"] < (orders[0][0] if orders else z))
        over = next((t for t, _ in hexes(lines, a, z, "7978690000") if limits and t > limits[0][0]), z)
        degrees = re.search(r"(\d+) degrees", b["name"])
        told = int(degrees[1]) if degrees else 0
        kind = "pitch" if "the lean from" in b["name"] else "roll" if "circle to the" in b["name"] or "catch" in b["name"] else "turn" if "circle" in b["name"] else ""
        mark = orders[0][0] if orders else a
        arcs = [t for t, h in turns if rolls and h[6:10].upper() in ("0E10", "F1F0") and any(r < t for r, _ in rolls)]
        if kind == "pitch":
            mark = rolls[-1][0] if rolls else z
        elif limits:
            mark = limits[0][0]
        if "circle" in b["name"] and "catch" not in b["name"]:
            late = [t for t in arcs if t >= (limits[0][0] if limits else a)]
            mark = late[0] if late and (limits or "on end" in b["name"] or "two circles" in b["name"]) else z
        m = (all_["t"] >= mark) & (all_["t"] <= over)
        d = {k: v[m] for k, v in all_.items()}
        row = {"session": name, "block": b["name"], "at": round(a, 1), "since_start": round(a - b["run"], 1), "seconds": round(z - a, 1), "whole": b["ended"] != "stop", "why": b["why"], "told": told, "kind": kind}
        row["fence"] = [(round(x["t"] - a, 1), x["a"], x["b"]) for x in notes if x["what"] == 34 and a <= x["t"] < z]
        low = [v for t, v in volts if a <= t < z]
        row["volts"] = (round(float(np.median(low[:3])), 2), round(min(low), 2)) if low else None
        if b["ended"] == "stop":
            codes = [x["reason"] for x in states if z - 0.5 <= x["t"] <= z + 3 and x.get("reason")]
            row["code"] = WHY.get(codes[0], str(codes[0])) if codes else "the app"
        if still.sum() > 5 and m.sum() > 5:
            zero = {k: float(np.median(all_[k][still])) for k in ("pitch", "roll")}
            speed = d["drive"] * M_S
            smooth = np.convolve(speed, np.ones(5) / 5, "same")
            before = (all_["t"] >= mark - 0.3) & (all_["t"] < mark)
            yaw = np.unwrap(d["yaw"], period=360)
            row |= {"pitch": round(float(np.abs(d["pitch"] - zero["pitch"]).max()), 1), "roll": round(float(np.abs(d["roll"] - zero["roll"]).max()), 1),
                    "from": round(float(np.abs(all_["drive"][before]).mean() * M_S), 2) if before.any() else None, "fast": round(float(np.abs(smooth).max()), 2),
                    "command": int(np.abs(d["pwm_c"]).max()), "full_s": round(float((np.abs(d["pwm_c"]) > 6900).mean() * (d["t"][-1] - d["t"][0])), 2),
                    "wheels": int(max(np.abs(d["fly_a"]).max(), np.abs(d["fly_b"]).max())), "turned": round(float(np.ptp(yaw))),
                    "turned_s": round(float(d["t"][-1] - d["t"][0]), 1), "moved": round(float((d["fly_a"] + d["fly_b"])[-1] - (d["fly_a"] + d["fly_b"])[0]))}
            fenced = [t for t, _, _ in row["fence"]]
            asked = 360 * len(arcs) if "circle" in b["name"] and "catch" not in b["name"] else 0
            row["asked"] = asked
            lean = row["pitch"] if kind == "pitch" else row["roll"]
            row["leant"] = lean
            row["counts"] = bool(row["whole"] and (kind == "turn" and asked and row["turned"] >= 0.9 * asked or kind in ("pitch", "roll") and lean >= 0.8 * told))
            row["round"] = bool(asked and row["turned"] >= 0.9 * asked and row["roll"] > 2)  # (an arc asked for after the fence had acted was turned on the spot: no circle)
            row["before_it_began"] = bool(fenced and a + fenced[0] < mark)
        else:
            row |= {"counts": False, "before_it_began": bool(row["fence"])}
        out.append(row)
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    save = Path(args.pop()) if "--json" in sys.argv else None
    paths = [Path(a) for a in args] or [PACK / s / "recording.jsonl.gz" for s in ("2027-01-01-a", "2027-01-01-b")]
    rows = []
    for p in paths:
        rows += measure(load(p), p.parent.name if p.name == "recording.jsonl.gz" else p.stem[:15])
    for r in rows:
        print(f"{r['block'][:44]:44} {r['since_start']:5.0f}s {'whole' if r['whole'] else 'BROKE'} {'COUNTS' if r['counts'] else '-':6} told {r['told']:2} pitch {r.get('pitch', '-')!s:>5} roll {r.get('roll', '-')!s:>5} turned {r.get('turned', '-')!s:>4}"
              f"/{r.get('asked', 0)} from {r.get('from', '-')!s:>4} fast {r.get('fast', '-')!s:>4} cmd {r.get('command', '-')!s:>4} full {r.get('full_s', '-')!s:>4}s wheels {r.get('wheels', '-')!s:>3} {r['volts']}"
              f"{' FENCE ' + str(r['fence']) + (' before it began' if r.get('before_it_began') else '') if r['fence'] else ''} {r['why']} {r.get('code', '')}")
    if save:
        save.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
