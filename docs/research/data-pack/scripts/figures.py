"""Every figure of the data pack, from the CSV files alone:  python figures.py  ->  ../figures/*.png  (numpy, matplotlib)

fig1_balance_point.png   where the robot really balanced, run by run, against the zero stored in it
fig2_standing.png        standing quality: stock program against the reworked firmware 1.0.0, extras off and on
fig3_turn.png            one turn burst of each program: heading and turn rate
fig4_starts.png          a free start against a held start (1.0.0)
fig5_loop_time.png       the loop time the reworked firmware reports, and its 1 ms steps
fig6_model.png           plant model against the recording, flywheel speed 0.5 s ahead
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pack import (
    GYRO_PER_DEG_S,
    ROOT,
    STORED_ZERO,
    band_rms,
    index,
    motors_on_until,
    run,
    states,
    window,
)

OUT = ROOT / "figures"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
STOCK, ON, OFF = "#257de0", "#f47230", "#00b894"  # categorical slots 1 to 3 of the reference palette (validated together)
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False, "lines.linewidth": 1.6, "savefig.dpi": 150})


def kind(m: dict) -> tuple[str, str]:
    if m["firmware"] == "stock":
        return "stock program", STOCK
    return ("1.0.0, extras on", ON) if m["features"] == "7" else ("1.0.0, extras off", OFF)


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)
    print("wrote", OUT / name)


def fig1(runs: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    seen = set()
    for x, m in enumerate(runs):
        r = run(m["run"])
        if motors_on_until(r) < 8:
            continue
        label, color = kind(m)
        ax.plot(x, r["roll"][window(r, 1.5, 7.5)].mean(), "o", ms=7, color=color, mec="white", mew=1.5,
                label=None if label in seen else label)
        seen.add(label)
    ax.axhline(STORED_ZERO[0], color=INK2, lw=1, ls="--")
    ax.text(0, STORED_ZERO[0] + 0.03, "zero stored in the robot (3.0)", color=INK2, va="bottom")
    ax.set_xticks(range(len(runs)), [m["run"].replace("2026-12-", "")[3:] for m in runs], rotation=90, fontsize=7)
    ax.set_ylabel("sideways lean, mean of 1.5-7.5 s (deg)")
    ax.set_title("The balance point moves by about 0.5 deg between runs and sessions", loc="left", color=INK, fontsize=10)
    ax.legend(loc="upper left", ncols=3)
    save(fig, "fig1_balance_point.png")


def fig2(runs: list[dict]) -> None:
    measures = (("sideways sway, sd (deg)", lambda r, w: r["roll"][w].std()),
                ("front-to-back sway, sd (deg)", lambda r, w: r["pitch"][w].std()),
                ("shake 7-25 Hz (deg/s)", lambda r, w: band_rms(r["gyro_pitch"][w] / GYRO_PER_DEG_S, 7, 25)),
                ("flywheels against each other", lambda r, w: abs(((r["fly_a"][w] - r["fly_b"][w]) / 2).mean())))
    groups = ("stock program", "1.0.0, extras off", "1.0.0, extras on")
    colors = (STOCK, OFF, ON)
    fig, axes = plt.subplots(1, 4, figsize=(9, 3.0))
    for ax, (name, f) in zip(axes, measures):
        for g, (group, color) in enumerate(zip(groups, colors)):
            ys = []
            for m in runs:
                r = run(m["run"])
                if motors_on_until(r) < 8 or kind(m)[0] != group:
                    continue
                ys.append(f(r, window(r, 1.5, 7.5)))
            xs = g + np.linspace(-0.15, 0.15, len(ys)) if len(ys) > 1 else [g]
            ax.plot(xs, ys, "o", ms=6, color=color, mec="white", mew=1.2)
            ax.plot([g - 0.25, g + 0.25], [np.median(ys)] * 2, color=INK, lw=1.2)
        ax.set_xticks(range(3), ["stock", "1.0.0\noff", "1.0.0\non"])
        ax.set_title(name, fontsize=9, color=INK)
        ax.set_ylim(bottom=0)
    fig.suptitle("Standing, first 6 s after the start (one dot per run, bar = median)", x=0.01, ha="left", fontsize=10, color=INK)
    save(fig, "fig2_standing.png")


def fig3() -> None:
    cases = (("2026-12-13-u10-5-01", 15.0, "stock program: spin right, 0.43 s", STOCK),
             ("2026-12-14-s5-01", 20.2, "1.0.0: turn right, cut at flywheel 30", ON))
    fig, axes = plt.subplots(2, 1, figsize=(7, 4.6), sharex=True)
    for rid, t0, label, color in cases:
        r = run(rid)
        w = window(r, t0, t0 + 2.5)
        t = r["t"][w] - t0
        axes[0].plot(t, r["yaw"][w] - r["yaw"][w][0], color=color, label=label)
        axes[1].plot(t, r["gyro_yaw"][w] / GYRO_PER_DEG_S, color=color)
    axes[0].set_ylabel("heading change (deg)")
    axes[1].set_ylabel("turn rate (deg/s)")
    axes[1].set_xlabel("seconds from just before the burst")
    axes[0].legend(loc="lower left")
    axes[0].set_title("A short turn: 1.0.0 cuts it early, then the body turns back", loc="left", fontsize=10, color=INK)
    save(fig, "fig3_turn.png")


def fig4() -> None:
    cases = (("2026-12-14-s4-04", "free start (let go at once)", OFF), ("2026-12-14-s4-07", "held start (stopped by the firmware)", ON))
    fig, axes = plt.subplots(2, 1, figsize=(7, 4.6), sharex=True)
    for rid, label, color in cases:
        r = run(rid)
        w = window(r, -0.05, 0.6)
        axes[0].plot(r["t"][w], r["roll"][w] - r["roll"][w][0], color=color, label=label)
        axes[1].plot(r["t"][w], (r["fly_a"][w] - r["fly_b"][w]) / 2, color=color)
    axes[1].axhline(85, color=INK2, lw=1, ls="--")
    axes[1].text(0.0, 86, "stop rule: 85 for 5 ticks", color=INK2, va="bottom")
    axes[0].set_ylabel("sideways lean change (deg)")
    axes[1].set_ylabel("flywheels against each other")
    axes[1].set_xlabel("seconds after the motors came on")
    axes[0].legend(loc="lower left")
    axes[0].set_title("A held robot cannot answer, so the flywheels run away", loc="left", fontsize=10, color=INK)
    save(fig, "fig4_starts.png")


def fig5() -> None:
    fig, ax = plt.subplots(figsize=(7, 3.0))
    for session, color in (("2026-12-14-s4", ON), ("2026-12-14-s5", STOCK)):
        s = states(session)
        ax.step([x["rec_s"] / 60 for x in s], [x["tick_us_max"] / 1000 for x in s], where="post", color=color, label=session[-2:])
    ax.set_ylim(0, 5)
    ax.axhline(5, color=INK2, lw=1, ls="--")
    ax.set_ylabel("longest control step so far (ms)")
    ax.set_xlabel("minutes since the recording began")
    ax.legend(loc="lower right")
    ax.set_title("The reported maximum jumps by about 1 ms: a timer read race, not a slow step", loc="left", fontsize=10, color=INK)
    save(fig, "fig5_loop_time.png")


def fig6() -> None:
    path = ROOT / "results" / "model_check.json"
    if not path.exists():
        print("run model_check.py first for fig6")
        return
    res = json.loads(path.read_text())
    fig, ax = plt.subplots(figsize=(6, 3.2))
    names = list(res)
    for k, key in enumerate(("fly_a", "fly_b")):
        ax.plot(range(len(names)), [res[n][key][0] for n in names], "o", ms=6, color=(STOCK, OFF)[k], mec="white", mew=1.2,
                label=f"model, flywheel {'AB'[k]}")
        ax.plot(range(len(names)), [res[n]["unchanged"][k] for n in names], "s", ms=5, color=(STOCK, OFF)[k], mfc="white",
                label=f"baseline \"speed stays\", {'AB'[k]}")
    ax.set_xticks(range(len(names)), [n.replace("2026-12-13-", "") + ("*" if res[n]["held_out"] else "") for n in names],
                  rotation=90, fontsize=7)
    ax.set_ylabel("r2, 0.5 s ahead")
    ax.set_ylim(-0.3, 1.05)
    ax.legend(loc="lower right", fontsize=7, ncols=2)
    ax.set_title("Plant model, open loop (* = held out of every fit)", loc="left", fontsize=10, color=INK)
    save(fig, "fig6_model.png")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    runs = index()
    fig1(runs)
    fig2(runs)
    fig3()
    fig4()
    fig5()
    fig6()


if __name__ == "__main__":
    main()
