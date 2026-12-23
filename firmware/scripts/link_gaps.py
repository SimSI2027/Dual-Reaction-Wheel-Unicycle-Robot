# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The Bluetooth link from the PC to the robot, as the app's recordings have it: how long an answer takes, and how far apart the frames arrive in a run. No robot.

    python firmware/scripts/link_gaps.py            # every recording of the data pack; writes docs/firmware/figures/link-gaps.json
    python firmware/scripts/link_gaps.py --check    # the same, writes nothing; exit status 1 if the firmware's and the app's limits no longer fit what was recorded (CI)

What it is for (F6): the firmware switches its motors off when no frame has come for SF6_LINK_TICKS (SF-6), and the app gives a write up after its write timeout.
Both should be as short as the recordings allow: a run must not end because the app's own rhythm, or a slow answer, left a gap.

A frame "arrives" when its write is answered (the app's "ack" line); the robot has it a little earlier. The gaps are taken inside runs only (from the app's
"running" to its end), between one answered frame and the next. A recording that is byte for byte the same as an earlier one is counted once.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path

import numpy as np

FW = Path(__file__).resolve().parents[1]
PACK = FW.parent / "docs" / "research" / "data-pack" / "incoming"
OUT = FW.parent / "docs" / "firmware" / "figures" / "link-gaps.json"
DEFS = FW / "core" / "fw_defs.h"
LIMITS = FW.parent / "app" / "src" / "BalanceControl.Core" / "Safety" / "SafetyLimits.cs"
TICK_S = 0.005
RHYTHM_S = 0.42          # the app's longest planned pause between two frames of a run: 0.40 s for a held direction, and one look of 20 ms
LEAST_MARGIN = 2.0       # the firmware's time must be at least so many times the largest gap on record ...
LEAST_SLACK_S = 0.2      # ... and so much longer than the app's rhythm plus one answer that only just came in time


def firmware_link_s() -> float:
    return int(re.search(r"#define\s+SF6_LINK_TICKS\s+(\d+)", DEFS.read_text("utf-8")).group(1)) * TICK_S


def app_write_timeout_s() -> float:
    return int(re.search(r"WriteTimeout\s*=\s*TimeSpan\.FromMilliseconds\((\d+)\)", LIMITS.read_text("utf-8")).group(1)) / 1000.0


def read(path: Path) -> dict | None:
    """One recording: its answered frames, the ones that got no answer, and the gaps inside its runs."""
    sent, answer, running, runs, fast, firmware = {}, {}, None, [], 0, None
    with gzip.open(path, "rt", encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line)
            kind = row.get("k")
            if kind == "tx":
                sent[row["n"]] = row
            elif kind == "ack":
                answer[row["n"]] = row
            elif kind == "fw":
                firmware = row.get("name")
            elif kind == "fd":
                fast += 1
            elif kind == "state":
                if row.get("running") and running is None:
                    running = row["t"]
                elif not row.get("running") and running is not None:
                    runs.append((running, row["t"]))
                    running = None
    if not sent:
        return None
    took = sorted(a["ms"] for a in answer.values() if a.get("ok"))
    unanswered = sorted(n for n, a in answer.items() if not a.get("ok"))
    gaps, seconds = [], 0.0
    for begin, end in runs:
        arrived = sorted(answer[n]["t"] for n, frame in sent.items() if n in answer and answer[n].get("ok") and begin <= frame["t"] <= end)
        gaps += [b - a for a, b in itertools.pairwise(arrived)]
        seconds += end - begin
    first = unanswered[0] if unanswered else None
    return {"firmware": firmware, "fast_data": fast > 0, "frames": len(sent), "answered": len(took), "unanswered": len(unanswered),
            "answered_before_the_first_unanswered": sum(1 for n in sent if first is None or n < first),
            "link_dropped_s_after_it": None if first is None else round(max(a["t"] for a in answer.values()) - sent[first]["t"], 1),
            "answer_ms": took, "runs": len(runs), "run_s": round(seconds), "gaps_s": gaps}


def summary(some: list[dict]) -> dict:
    took = np.array(sorted(ms for r in some for ms in r["answer_ms"]))
    gaps = np.array(sorted(g for r in some for g in r["gaps_s"]))
    return {"recordings": len(some), "frames_answered": len(took), "frames_unanswered_first": sum(1 for r in some if r["unanswered"]),
            "run_minutes": round(sum(r["run_s"] for r in some) / 60.0, 1),
            "answer_ms": {"middle": float(np.median(took)), "99_of_100": float(np.percentile(took, 99)), "999_of_1000": float(np.percentile(took, 99.9)), "slowest": [int(x) for x in took[-5:]]},
            "gap_s": {"middle": round(float(np.median(gaps)), 3), "99_of_100": round(float(np.percentile(gaps, 99)), 3), "largest": [round(float(x), 3) for x in gaps[-5:]]}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    seen, rows = {}, {}
    for path in sorted(PACK.glob("*/recording.jsonl.gz")):
        with gzip.open(path, "rb") as packed:
            same = seen.setdefault(hashlib.sha256(packed.read()).hexdigest(), path.parent.name)
        if same != path.parent.name:
            print(f"{path.parent.name}: the same recording as {same}, counted once")
            continue
        row = read(path)
        if row:
            rows[path.parent.name] = row
    for name, r in rows.items():
        lost = f", THEN {r['unanswered']} UNANSWERED (the link dropped {r['link_dropped_s_after_it']} s after the first)" if r["unanswered"] else ""
        print(f"{name}  {r['firmware'] or '?':24} {'fast data' if r['fast_data'] else '         '} {r['answered']:5} answered, slowest {r['answer_ms'][-1]:3} ms; "
              f"{r['runs']} runs, {r['run_s']:4} s, largest gap {max(r['gaps_s'], default=0):.2f} s{lost}")
    every = list(rows.values())
    report = {"all": summary(every), "with_fast_data": summary([r for r in every if r["fast_data"]]), "without_fast_data": summary([r for r in every if not r["fast_data"]]),
              "unanswered": {name: {"after_answered_frames": r["answered_before_the_first_unanswered"], "then_unanswered": r["unanswered"], "link_dropped_s_after_it": r["link_dropped_s_after_it"]}
                             for name, r in rows.items() if r["unanswered"]}}
    link, write = firmware_link_s(), app_write_timeout_s()
    largest_gap, slowest = report["all"]["gap_s"]["largest"][-1], report["all"]["answer_ms"]["slowest"][-1]
    report["limits"] = {"firmware_link_loss_s": link, "app_write_timeout_s": write, "app_rhythm_s": RHYTHM_S,
                        "largest_gap_on_record_s": largest_gap, "slowest_answer_on_record_ms": slowest,
                        "firmware_time_over_largest_gap": round(link / largest_gap, 2),
                        "longest_gap_the_app_still_calls_answered_s": round(RHYTHM_S + write, 2),
                        "write_timeout_over_slowest_answer": round(write * 1000.0 / slowest, 2)}
    for name in ("all", "without_fast_data", "with_fast_data"):
        s = report[name]
        print(f"{name:18} {s['recordings']:2} recordings, {s['frames_answered']:5} frames answered, {s['run_minutes']:5} min of runs: an answer takes {s['answer_ms']['middle']:.0f} ms "
              f"(99 of 100: {s['answer_ms']['99_of_100']:.0f}, slowest {s['answer_ms']['slowest']}); gap in a run {s['gap_s']['middle']:.2f} s (largest {s['gap_s']['largest']})")
    lim = report["limits"]
    print(f"Firmware: motors off {link:.1f} s after the last frame = {lim['firmware_time_over_largest_gap']} times the largest gap on record ({largest_gap:.2f} s); "
          f"the longest gap the app still calls answered is {lim['longest_gap_the_app_still_calls_answered_s']:.2f} s.\n"
          f"App: a write is given up after {write * 1000:.0f} ms = {lim['write_timeout_over_slowest_answer']} times the slowest answer on record ({slowest} ms).")
    bad = []
    if link < LEAST_MARGIN * largest_gap:
        bad.append(f"the firmware's {link:.2f} s is less than {LEAST_MARGIN} times the largest recorded gap of {largest_gap:.2f} s: it would stop runs that the app keeps alive")
    if link < RHYTHM_S + write + LEAST_SLACK_S:
        bad.append(f"the firmware's {link:.2f} s leaves less than {LEAST_SLACK_S} s over the app's rhythm of {RHYTHM_S} s plus a write of {write} s that was only just answered")
    if write * 1000.0 < 1.5 * slowest:
        bad.append(f"the app gives a write up after {write * 1000:.0f} ms, less than 1.5 times the slowest answer on record ({slowest} ms)")
    report["bad"] = bad
    if not args.check:
        OUT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(bad) or "The firmware's link-loss time and the app's write timeout fit every gap and answer on record.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
