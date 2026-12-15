# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The figures of docs/firmware/STATUS.md, from host runs. Writes docs/firmware/figures/ and, through budget.py, BUDGET.md.

    python firmware/scripts/figures.py [--quick]     # --quick: only the simulated robot

Needs requirements-tools.txt. Builds into firmware/build/ only; no robot.
"""

from __future__ import annotations

import csv
import io
import json
import math
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import budget  # noqa: E402  beside this file
import host_tests  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

import fwcore  # noqa: E402  tests/model, put on the path by budget.py
import scenario  # noqa: E402
import world as worlds  # noqa: E402

FIGURES = host_tests.ROOT / "docs" / "firmware" / "figures"
# Chart colours and inks (a colour-blind-safe pair, checked for adjacent use).
BLUE, ORANGE, BAR, INK, MUTED, GRID = "#257de0", "#f47230", "#b9bec6", "#191919", "#666666", "#e6e6e6"
AQUA, VIOLET = "#00b894", "#6a4ce2"  # reaction wheels A and B
BUILD_GIF = host_tests.BUILD / "simulated-robot.gif"
REASONS = {1: "tilt", 3: "wheel speed", 11: "held start"}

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
    # measures, and writes BUDGET.md and figures/budget.json; in a process of its own
    if subprocess.run([sys.executable, budget.__file__]).returncode != 0:
        raise SystemExit("over budget: see the output of budget.py")
    n = json.loads((FIGURES / "budget.json").read_text(encoding="utf-8"))
    rows = [("motors off", n["idle"]), ("balancing", n["running"]), ("turning", n["turning"]), ("balancing, flooded\nwith commands", n["burst"])]
    values = [budget.milliseconds(count) for _, count in rows]
    fig, ax = plt.subplots(figsize=(7.6, 2.4))
    ax.barh(range(len(rows)), values, height=0.55, color=BLUE)
    for i, v in enumerate(values):
        ax.annotate(f"{v:.2f} ms", (v, i), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9)
    ax.axvline(budget.TICK_LIMIT_MS, color=MUTED, linewidth=1.5, linestyle=(0, (6, 4)))
    ax.annotate(f"limit {budget.TICK_LIMIT_MS:.1f} ms", (budget.TICK_LIMIT_MS, -0.45), xytext=(6, 0), textcoords="offset points", va="center",
                fontsize=9, color=MUTED)
    ax.set_yticks(range(len(rows)), [name for name, _ in rows], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, 2.4)
    bare(ax)
    ax.set_xlabel("longest control step, estimated at 72 MHz (emulated instructions × 2 cycles)")
    ax.set_title("Time of one control step; a new one starts every 5 ms", loc="left", fontsize=11)
    save(fig, "time-budget")


# ---- the simulated robot ----

START, LET_GO = 6.0, 6.5   # it lies in the hand for 6 s first, as the start checks want
OPENING = [{"at": START, "do": "start"}, {"at": LET_GO, "do": "hold", "value": False}]


def simulate(firmware: fwcore.Firmware, seconds: float, actions: list[dict], roll: float = 0.0, pitch: float = 0.0) -> dict:
    """The nominal plant with noise and wandering balance point; roll, pitch: how far from balance the hand holds it."""
    place = worlds.parameters(0)["place"]
    scn = {"title": "", "duration_s": seconds, "robot": {"variant": 0, "seed": 4}, "actions": OPENING + actions}
    rec = scenario.play(firmware, scn, None, roll=place["roll_balance"] + roll, pitch=place["pitch_balance"] + pitch)
    if [end for _, end, _ in rec.runs()] != [None]:
        raise SystemExit(f"the simulated robot did not stand to the end: {rec.runs()}")
    t = np.array(rec.t)
    truth, wheels = np.array(rec.truth), np.array(rec.wheels, dtype=float)
    return {"t": t, "roll": truth[:, 0] - place["roll_balance"], "pitch": truth[:, 1] - place["pitch_balance"], "yaw": truth[:, 2],
            "a": wheels[:, 0], "b": wheels[:, 1], "drive": wheels[:, 2], "on": np.array(rec.enable, dtype=bool)}


def smooth(x: np.ndarray, n: int = 10) -> np.ndarray:
    """Wheel speeds come in whole counts; the mean of 50 ms reads easier."""
    return np.convolve(np.pad(x, (n - 1, 0), mode="edge"), np.ones(n) / n, mode="valid")


def panel(ax, t, lines: list[tuple[str, np.ndarray, str]], title: str) -> None:
    """Lines named in a legend above the panel."""
    for name, y, colour in lines:
        ax.plot(t, y, color=colour, linewidth=2, solid_capstyle="round", solid_joinstyle="round", label=name)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    ax.grid(axis="y", color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    ax.set_title(title, loc="left", fontsize=9, color=MUTED, pad=6)
    if len(lines) > 1:
        ax.legend(loc="lower right", bbox_to_anchor=(1, 1.0), ncol=2, frameon=False, fontsize=9, borderaxespad=0)


def moment(axes, at: float, text: str) -> None:
    for ax in axes:
        ax.axvline(at, color=MUTED, linewidth=1, zorder=1)
    low, high = axes[0].get_ylim()
    axes[0].annotate(text, (at, high), xytext=(4, -2), textcoords="offset points", va="top", fontsize=8.5, color=INK)


def two_panels(r: dict, t0: float, t1: float, top, title: str, name: str, moments, xlabel: str) -> None:
    k = (r["t"] >= t0) & (r["t"] <= t1)
    t = r["t"][k] - START
    fig, (upper, lower) = plt.subplots(2, 1, figsize=(7.6, 4.6), sharex=True, gridspec_kw={"hspace": 0.42})
    panel(upper, t, [(n, r[key][k], colour) for n, key, colour in top[1]], top[0])
    panel(lower, t, [("wheel A", smooth(r["a"])[k], AQUA), ("wheel B", smooth(r["b"])[k], VIOLET)],
          "reaction-wheel speeds (safety limit 85)")
    peak = max(8.0, 1.15 * max(abs(smooth(r["a"])[k]).max(), abs(smooth(r["b"])[k]).max()))
    lower.set_ylim(-peak, peak)
    low, high = upper.get_ylim()
    upper.set_ylim(low, high + 0.12 * (high - low))
    for at, text in moments:
        moment((upper, lower), at - START, text)
    lower.set_xlabel(xlabel)
    fig.suptitle(title, x=0.125, ha="left", fontsize=11, y=1.0)
    save(fig, name)


LEAN = ("lean away from the balance point (degrees)", [("sideways", "roll", BLUE), ("forward", "pitch", ORANGE)])


def simulation_figures(firmware: fwcore.Firmware) -> dict:
    """Balance from a start in the hand, push recovery, a turn of 360 degrees; the figures quoted in STATUS.md."""
    facts = {}
    r = simulate(firmware, 18, [], roll=1.0, pitch=-1.0)
    two_panels(r, 5.5, 18, LEAN, "Simulated: started in the hand 1° off balance, then let go", "start-in-hand",
               [(LET_GO, "let go")], "seconds after the start")
    later = r["t"] >= LET_GO + 3
    facts["start"] = {"lean_sideways": float(abs(r["roll"][later]).max()), "lean_forward": float(abs(r["pitch"][later]).max()),
                      "wheel_peak": float(max(abs(r["a"]).max(), abs(r["b"]).max())),
                      "wheel_later": float(max(abs(smooth(r["a"])[later]).max(), abs(smooth(r["b"])[later]).max()))}

    side, front = 14.0, 20.0
    r = simulate(firmware, 27, [{"at": side, "do": "push", "roll": 300, "pitch": 0, "seconds": 0.1},
                                {"at": front, "do": "push", "roll": 0, "pitch": 400, "seconds": 0.1}])
    two_panels(r, 12.5, 26, LEAN, "Simulated: two pushes, caught; the wheels come back to rest", "push-recovery",
               [(side, "push from the side"), (front, "push from behind")], "seconds after the start")
    for what, at, key in (("side", side, "roll"), ("front", front, "pitch")):
        k = (r["t"] >= at) & (r["t"] < at + 5)
        wheel = np.maximum(abs(smooth(r["a"])), abs(smooth(r["b"])))[k]
        away = np.nonzero(abs(r[key][k]) > 1.0)[0]
        facts[f"push_{what}"] = {"lean": float(abs(r[key][k]).max()), "back_within_1_deg_s": float((away[-1] + 1) * 0.005) if len(away) else 0.0,
                                 "wheel_peak": float(wheel.max()), "wheel_after_4_s": float(wheel[800:].max())}

    turn = 12.0
    r = simulate(firmware, 110, [{"at": turn, "do": "turn", "deg": 360}])
    there = np.nonzero(abs(r["yaw"] - r["yaw"][int(turn / 0.005)] - 360) < 5)[0]
    if not len(there):
        raise SystemExit("the simulated robot did not finish its turn")
    done = float(r["t"][there[0]])
    end = min(109.0, done + 12)
    two_panels(r, 10, end, ("heading (degrees)", [("heading", "yaw", BLUE)]),
               "Simulated: a turn of 360° in bursts; the wheels slow down in between", "turn-360",
               [(turn, "turn by 360°")], "seconds after the start")
    last = r["t"] > done + 8
    facts["turn"] = {"seconds": done - turn, "end_heading": float(r["yaw"][last].mean() - r["yaw"][int(turn / 0.005)]),
                     "wheel_peak": float(max(abs(r["a"]).max(), abs(r["b"]).max())),
                     "wheel_at_end": float(max(abs(smooth(r["a"])[last]).max(), abs(smooth(r["b"])[last]).max()))}
    return facts


BEFORE = "a69e1eb"  # the last state whose control law knew nothing of the belt's slack (S4's, unchanged)


def belt_figure() -> dict:
    """The same push on the same robot with a slack belt: the firmware before the belt was handled, taken from git, and today's."""
    script = host_tests.FW / "tests" / "model" / "belt_trace.py"
    archive = subprocess.run(["git", "archive", BEFORE, "firmware", "docs/research/data-pack/model"], cwd=host_tests.ROOT,
                             capture_output=True, check=True).stdout
    runs = []
    with tempfile.TemporaryDirectory() as folder:  # not in firmware/build: the source rules look at every file there
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(folder, filter="data")
        old = Path(folder) / "firmware"
        (old / "tests" / "model" / script.name).write_bytes(script.read_bytes())
        for tree in (old, host_tests.FW):
            out = Path(folder) / "trace.json"
            subprocess.run([sys.executable, str(tree / "tests" / "model" / script.name), str(out)], check=True)
            runs.append({k: np.array(v) for k, v in json.loads(out.read_text(encoding="utf-8")).items()})
    push, t0, t1 = 14.0, 13.9, 15.5
    fig, axes = plt.subplots(4, 2, figsize=(9.2, 7.6), sharex=True, sharey="row", gridspec_kw={"hspace": 0.5, "wspace": 0.08})
    facts = {}
    for column, (name, r) in enumerate(zip(("before", "now"), runs)):
        k = (r["t"] >= t0) & (r["t"] <= t1)
        t = r["t"][k] - push
        hit = np.diff(r["rate"], prepend=r["rate"][0])  # what the body gets within one tick
        for ax, lines, title in zip(axes[:, column], (
                [("command", r["command"], BLUE)],
                [("motor", r["motor"], BLUE), ("wheel behind the belt", r["wheel"], ORANGE)],
                [("hit", hit, BLUE)],
                [("lean", r["lean"], BLUE)]),
                ("motor command (PWM)", "speed (counts per tick)", "push on the body within one tick (degrees per second)", "lean front to back (degrees)")):
            panel(ax, t, [(n, y[k], colour) for n, y, colour in lines], title)
            ax.axvline(0, color=MUTED, linewidth=1, zorder=1)
        axes[0, column].annotate({"before": "Before: the belt's slack ignored", "now": "Now: slack taken up gently"}[name], (0, 1), xytext=(0, 24),
                                 xycoords="axes fraction", textcoords="offset points", fontsize=10.5, color=INK)
        axes[-1, column].set_xlabel("seconds after a push from behind")
        calm = (r["t"] >= 10) & (r["t"] < push)
        after = (r["t"] >= push) & (r["t"] < push + 3)
        facts[name] = {"stood": bool(r["stood"]), "hardest_hit_standing": round(float(abs(hit[calm]).max()), 1),
                       "hits_over_3_a_second_standing": round(float((abs(hit[calm]) > 3).sum() / 4), 1),
                       "hardest_hit_after_the_push": round(float(abs(hit[after]).max()), 1),
                       "sway": round(float(r["lean"][calm].std()), 2), "lean_after_the_push": round(float(abs(r["lean"][after]).max()), 1),
                       "strongest_command_after_the_push": round(float(abs(r["command"][after]).max()))}
    save(fig, "belt-slack")
    return facts


def animation(firmware: fwcore.Firmware) -> None:
    """The simulated robot from the side and from behind, our own plain drawing, in real time."""
    from matplotlib.animation import FuncAnimation, PillowWriter
    from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
    from matplotlib.transforms import Affine2D

    pushes = [(11.0, "pushed from the side", "roll", 300), (14.5, "pushed from behind", "pitch", 400)]
    drive = 18.0
    r = simulate(firmware, 27, [{"at": at, "do": "push", "roll": 0, "pitch": 0, key: size, "seconds": 0.1} for at, _, key, size in pushes]
                 + [{"at": drive, "do": "drive", "angle": 270, "for": 3.0}], roll=0.8, pitch=-0.8)
    fps, first, last = 10, 5.0, 26.5
    travelled = np.cumsum(r["drive"]) * worlds.METRES_PER_DRIVE_COUNT * 10  # 10 drawing units a metre
    spin = {w: np.cumsum(smooth(r[w])) * 0.02 for w in "ab"}

    fig, (side, behind) = plt.subplots(1, 2, figsize=(6.4, 3.7), dpi=100)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.84, bottom=0.13, wspace=0.04)
    for ax, name in ((side, "from the side"), (behind, "from behind")):
        ax.set_xlim(-3, 3)
        ax.set_ylim(-0.35, 4.75)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.plot([-3, 3], [0, 0], color=MUTED, linewidth=1.5, zorder=0)
        ax.text(0, 4.5, name, ha="center", fontsize=9, color=MUTED)
        ax.plot([0, 0], [0, 4.2], color=GRID, linewidth=1.5, zorder=0)
    caption = fig.text(0.03, 0.925, "", fontsize=11)
    clock = fig.text(0.97, 0.925, "", fontsize=9, color=MUTED, ha="right")
    fig.text(0.03, 0.03, "Simulation, real time. Plain drawing, not to scale; the lean is drawn 5 times larger than it is.", fontsize=8, color=MUTED)

    body, wheel = "#dfe3e8", "#5b6470"
    ticks = [side.plot([], [], color=MUTED, linewidth=1.5)[0] for _ in range(8)]
    side_parts = [side.add_patch(FancyBboxPatch((-0.55, 1.3), 1.1, 1.9, boxstyle="round,pad=0,rounding_size=0.15", facecolor=body, edgecolor=wheel)),
                  side.add_patch(Rectangle((-0.09, 0.75), 0.18, 0.6, facecolor=wheel)),
                  side.add_patch(FancyBboxPatch((-0.85, 3.32), 1.7, 0.16, boxstyle="round,pad=0,rounding_size=0.07", facecolor=AQUA, linewidth=0))]
    side.add_patch(Circle((0, 0.75), 0.75, facecolor="white", edgecolor=wheel, linewidth=5))
    spokes = [side.plot([], [], color=wheel, linewidth=1.5)[0] for _ in range(3)]
    behind_parts = [behind.add_patch(FancyBboxPatch((-0.6, 1.6), 1.2, 1.4, boxstyle="round,pad=0,rounding_size=0.15", facecolor=body, edgecolor=wheel)),
                    behind.add_patch(FancyBboxPatch((-0.16, 0), 0.32, 1.5, boxstyle="round,pad=0,rounding_size=0.12", facecolor=wheel, linewidth=0))]
    discs = []
    for name, x, tilt, colour in (("a", -0.95, 30, AQUA), ("b", 0.95, -30, VIOLET)):
        place = Affine2D().rotate_deg(tilt).translate(x, 3.35)
        disc = behind.add_patch(FancyBboxPatch((-0.8, -0.11), 1.6, 0.22, boxstyle="round,pad=0,rounding_size=0.08", facecolor=colour, linewidth=0))
        marks = [behind.plot([], [], color="white", linewidth=2)[0] for _ in range(3)]
        label = behind.text(x * 2.2, 1.85, "", ha="center", fontsize=9)
        discs.append((name, place, disc, marks, label))

    def what(t: float) -> str:
        if t < START:
            return "held in the hand"
        if t < LET_GO:
            return "started, still held"
        for at, text, _, _ in pushes:
            if at - 0.04 <= t < at + 1.6:
                return text
        if drive <= t < drive + 3:
            return "drives forward"
        return "balances by itself"

    def draw(frame: int):
        k = round((first + frame / fps) / 0.005)
        lean, tip = -5 * r["pitch"][k], 5 * r["roll"][k]
        turned = Affine2D().rotate_deg_around(0, 0.75, lean)
        for part in side_parts:
            part.set_transform(turned + side.transData)
        for i, spoke in enumerate(spokes):
            angle = -travelled[k] / 0.75 + i * math.pi / 3
            dx, dy = 0.66 * math.cos(angle), 0.66 * math.sin(angle)
            spoke.set_data([-dx, dx], [0.75 - dy, 0.75 + dy])
        for i, tick in enumerate(ticks):
            x = (i * 0.75 - travelled[k] + 3) % 6 - 3
            tick.set_data([x, x - 0.12], [0, -0.16])
        tipped = Affine2D().rotate_deg_around(0, 0, tip)
        for part in behind_parts:
            part.set_transform(tipped + behind.transData)
        for name, place, disc, marks, label in discs:
            disc.set_transform(place + tipped + behind.transData)
            for i, mark in enumerate(marks):
                angle = spin[name][k] + i * 2 * math.pi / 3
                x = 0.72 * math.sin(angle)
                mark.set_data([x, x] if math.cos(angle) > 0 else [], [-0.1, 0.1] if math.cos(angle) > 0 else [])
                mark.set_transform(place + tipped + behind.transData)
            label.set_text(f"wheel {name.upper()}\nspeed {round(float(smooth(r[name])[k]))}")
        caption.set_text(what(r["t"][k]))
        clock.set_text(f"{r['t'][k] - START:+.1f} s")
        return []

    FuncAnimation(fig, draw, frames=round((last - first) * fps), interval=1000 / fps).save(BUILD_GIF, writer=PillowWriter(fps=fps))
    plt.close(fig)
    # few colours, the same for all frames, so that only what moves is stored
    from PIL import Image, ImageSequence

    with Image.open(BUILD_GIF) as film:
        pictures = [f.convert("RGB") for f in ImageSequence.Iterator(film)]
    colours = pictures[60].quantize(24, dither=Image.Dither.NONE)
    frames = [f.quantize(palette=colours, dither=Image.Dither.NONE) for f in pictures]
    frames[0].save(FIGURES / "simulated-robot.gif", save_all=True, append_images=frames[1:], duration=round(1000 / fps), loop=0, optimize=True)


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


def main(argv: list[str]) -> int:
    cc = host_tests.find_compiler()
    FIGURES.mkdir(parents=True, exist_ok=True)
    host_tests.BUILD.mkdir(parents=True, exist_ok=True)
    if "--quick" not in argv:
        replay_figure(cc)
        budget_figure()  # before the next line: it builds the same library, which Windows locks once it is loaded
        power_cut_figure(cc)
    belt = belt_figure()  # this too builds the library, so before it is loaded here
    firmware = fwcore.Firmware(fwcore.build())
    facts = {**simulation_figures(firmware), "belt": belt}
    (FIGURES / "simulation.json").write_text(json.dumps(facts, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(facts, indent=1))
    animation(firmware)
    print("wrote", ", ".join(sorted(p.name for p in FIGURES.iterdir())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
