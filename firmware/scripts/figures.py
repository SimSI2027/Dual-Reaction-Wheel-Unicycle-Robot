# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The figures of docs/firmware/STATUS.md, from host runs. Writes docs/firmware/figures/ and, through budget.py, BUDGET.md.

    python firmware/scripts/figures.py

Needs requirements-tools.txt. Builds into firmware/build/ only; no robot.
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys

import matplotlib

matplotlib.use("Agg")
import budget  # noqa: E402  beside this file
import host_tests  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

FIGURES = host_tests.ROOT / "docs" / "firmware" / "figures"
# Chart colours and inks (a colour-blind-safe pair, checked for adjacent use).
BLUE, ORANGE, BAR, INK, MUTED, GRID = "#257de0", "#f47230", "#b9bec6", "#191919", "#666666", "#e6e6e6"
REASONS = {1: "tilt", 3: "flywheel speed", 11: "held start"}

plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.edgecolor": GRID, "svg.hashsalt": "firmware", "font.family": "DejaVu Sans"})


def bare(ax, xgrid=True):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    if xgrid:
        ax.grid(axis="x", color=GRID, linewidth=1)
        ax.set_axisbelow(True)


def save(fig, name: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    path = FIGURES / f"{name}.svg"
    fig.savefig(path, format="svg", metadata={"Date": None}, bbox_inches="tight", facecolor="white")
    text = path.read_text(encoding="utf-8")
    path.write_text("\n".join(line.rstrip() for line in text.splitlines()) + "\n", encoding="utf-8", newline="\n")
    plt.close(fig)


def replay_figure(cc: list[str]) -> None:
    """R1: how long each recorded run had its motors on, and where the open firmware's rules would have stopped it."""
    exe = host_tests.build(cc, "replay_cli", host_tests.REPLAY, False)
    with open(host_tests.PACK / "runs" / "index.csv", encoding="utf-8") as f:
        ids = [row["run"] for row in csv.DictReader(f)]
    runs = []
    for run_id in ids:
        rows = host_tests.run_rows(run_id)
        out = subprocess.run([str(exe)], input="\n".join(rows) + "\n", capture_output=True, text=True, check=True).stdout.split()
        runs.append((run_id[11:], len(rows) * host_tests.TICK, int(out[0]), int(out[1]) * host_tests.TICK))

    fig, ax = plt.subplots(figsize=(7.6, 7.2))
    y = range(len(runs))
    ax.barh(list(y), [r[1] for r in runs], height=0.6, color=BAR)
    for i, (_, seconds, reason, at) in enumerate(runs):
        if reason:
            ax.plot([at], [i], marker="o", markersize=8, color=ORANGE, markeredgecolor="white", markeredgewidth=1.5, zorder=3)
            ax.annotate(f"{REASONS.get(reason, reason)}, {at:.2f} s", (max(seconds, at), i), xytext=(8, 0),
                        textcoords="offset points", va="center", fontsize=9)
    ax.set_yticks(list(y), [r[0] for r in runs], fontsize=8)
    ax.invert_yaxis()
    bare(ax)
    ax.set_xlabel("seconds with the motors on")
    ax.set_title("Safety rules replayed over the 30 recorded runs", loc="left", fontsize=11, pad=28)
    ax.legend(handles=[Patch(color=BAR, label="the run as recorded"),
                       plt.Line2D([], [], marker="o", linestyle="", color=ORANGE, markersize=8, label="a rule would stop it here")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=9)
    save(fig, "replay-stop-rules")


def budget_figure() -> None:
    if budget.main() != 0:  # measures, and writes BUDGET.md and figures/budget.json
        raise SystemExit("over budget: see the output of budget.py")
    n = json.loads((FIGURES / "budget.json").read_text(encoding="utf-8"))["instructions"]
    rows = [("tick, motors off", n["idle"]), ("tick, motors on", n["running"]), ("tick, worst found", n["worst"]),
            ("status line (main loop)", n["status"])]
    values = [budget.milliseconds(count) for _, count in rows]
    fig, ax = plt.subplots(figsize=(7.6, 2.4))
    ax.barh(range(len(rows)), values, height=0.55, color=BLUE)
    for i, v in enumerate(values):
        ax.annotate(f"{v:.2f} ms", (v, i), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9)
    ax.axvline(2.0, color=MUTED, linewidth=1.5, linestyle=(0, (6, 4)))
    ax.annotate("budget 2.0 ms", (2.0, -0.45), xytext=(-6, 0), textcoords="offset points", ha="right", va="center", fontsize=9,
                color=MUTED)
    ax.set_yticks(range(len(rows)), [name for name, _ in rows], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, 2.15)
    bare(ax)
    ax.set_xlabel("estimated at 72 MHz (emulated instruction count × 2 cycles). Stand-in filter; the control law is not in it yet")
    ax.set_title("Time of one 5 ms control step, so far", loc="left", fontsize=11)
    save(fig, "time-budget")


def power_cut_figure(cc: list[str]) -> None:
    """H7: the boot-state journal with the power cut after every flash operation of a write."""
    exe = host_tests.build(cc, "test_boot", host_tests.TESTS["boot"], False)
    done = subprocess.run([str(exe), "--cuts"], cwd=host_tests.FW, capture_output=True, text=True, check=True)
    cuts: dict[int, list[str]] = {}
    for line in done.stdout.splitlines():
        if line.startswith("CUT "):
            _, fill, _, outcome = line.split()
            cuts.setdefault(int(fill), []).append(outcome)
    names = {0: "empty journal", 1: "1 record", 2: "2 records", 126: "page nearly full (126)", 127: "page nearly full (127)",
             128: "page full: change of page", 129: "first records of the next page"}
    colour = {"old": BLUE, "new": ORANGE, "none": BAR}
    widest = max(len(v) for v in cuts.values())
    fig, ax = plt.subplots(figsize=(7.6, 0.42 * len(cuts) + 1.1))
    for row, (fill, outcomes) in enumerate(sorted(cuts.items())):
        for i, outcome in enumerate(outcomes):
            ax.barh(row, 0.92, left=i, height=0.62, color=colour[outcome])
            ax.text(i + 0.46, row, outcome, ha="center", va="center", fontsize=7,
                    color="white" if outcome == "old" else INK)
    ax.set_yticks(range(len(cuts)), [names.get(f, f"{f} records") for f in sorted(cuts)], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, widest)
    ax.set_xticks([i + 0.46 for i in range(widest)], [str(i) for i in range(widest)], fontsize=8)
    bare(ax, xgrid=False)
    ax.spines["bottom"].set_visible(False)
    ax.set_xlabel("flash operations completed before the power went (the last cell of a row: the write finished)")
    ax.set_title("Power cut during a boot-state write: the old state or the new one, never a broken one", loc="left",
                 fontsize=11, pad=26)
    ax.legend(handles=[Patch(color=BLUE, label="old state read back"), Patch(color=ORANGE, label="new state read back"),
                       Patch(color=BAR, label="no state yet (nothing was ever written)")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, frameon=False, fontsize=9)
    save(fig, "bootloader-power-cut")


def main() -> int:
    cc = host_tests.find_compiler()
    replay_figure(cc)
    budget_figure()
    power_cut_figure(cc)
    print("wrote", ", ".join(sorted(p.name for p in FIGURES.glob("*.svg"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
