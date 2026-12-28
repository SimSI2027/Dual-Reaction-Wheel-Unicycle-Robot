# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Flown runs side by side, one column a run, one row a figure (flight 6: the same three runs before and with the tension wheel). No robot.

    python side_by_side.py <group>=<folder>:<run,run...>[+<folder>:<run>...] <group>=... [--out page.md]
    python side_by_side.py before=2026-12-27-e:2,3,4

A run is counted from 1 in its folder, as run_line.py counts (a folder of incoming/, or a path). Every figure is measured by the script that has always measured it: the seconds
that shake (shake.py), the swing at 9 to 17 Hz in the black boxes (shake.py), the catch (catch_apart.py), the turns (flight_report.py), the turns' errors
and the waits (exact.py), the slack and the friction (slack.py). New here is only the rocking while it stands: over whole seconds from 6 s on in which no
turn and no drive is on and the wheel goes less than 1.5 counts a tick in the mean, how far the drive wheel goes to and fro (its way's size, 2 x the
standard deviation, in mm), how fast (counts a tick, the same way), and how often it turns round.
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np

import catch_apart
import pack
import shake
import slack

import exact  # noqa: E402  (firmware/scripts: catch_apart put it on the path)
import flight_report  # noqa: E402
import run_line  # noqa: E402

MM = 0.0665  # a count of the drive wheel


def lines_of(folder: str) -> tuple[str, list[dict]]:
    path = Path(folder) if Path(folder).exists() else pack.ROOT / "incoming" / folder
    with gzip.open(path / "recording.jsonl.gz", "rt", encoding="utf-8") as f:
        return path.name, sorted((json.loads(x) for x in f), key=lambda x: x.get("t", 0.0))


def rocking(rows: list[dict], began: float, busy: list[tuple[float, float]]) -> dict:
    """rows: 25 a second."""
    t, v = np.array([x["t"] for x in rows]), np.array([x["drive"] for x in rows], float)
    far, fast, round_ = [], [], []
    for s in np.arange(began + 6, t[-1] - 1, 1.0):
        m = (t >= s) & (t < s + 1)
        if m.sum() < 20 or abs(v[m].mean()) >= 1.5 or any(a - 0.2 < s + 1 and s < b + 0.5 for a, b in busy):
            continue
        way = np.cumsum(v[m] - v[m].mean()) * 8 * MM
        far.append(2 * way.std())
        fast.append(2 * v[m].std())
        round_.append(int((np.sign(v[m][1:]) * np.sign(v[m][:-1]) < 0).sum()))
    return {"seconds": len(far), "mm": far, "speed": fast, "round": round_}


def of_run(name: str, lines: list[dict], number: int, starts: list[dict]) -> dict:
    runs = run_line.runs_of(lines)
    began, ended = runs[number - 1]
    until = runs[number][0] if number < len(runs) else 1e12
    fd, fn = [x for x in lines if x["k"] == "fd"], [x for x in lines if x["k"] == "fn"]
    rows = [x for x in run_line.at_25(fd) if began <= x["t"] <= ended]
    shook: dict = {}
    shake.seconds_that_shake(rows, began, shook)
    wins: list = []
    for s in flight_report.box_of(lines, ended, until):
        shake.windows([r for r in s["rows"] if r.get("running", True)], wins)
    moves = [m for m in (flight_report.measure(m, fd, fn) for m in flight_report.moves_of(lines, began, ended) if m["kind"] == "turn") if m]
    ex = exact.of_run(lines, began, ended)
    orders = exact.orders_of(lines, began, ended)
    busy = [(a, (flight_report.over_at(lines, a, orders[i + 1][0] if i + 1 < len(orders) else ended) or a + 4.0) if what == "drive" else a + 4.0)
            for i, (a, what, _) in enumerate(orders)]
    battery = [x["battery"] for x in lines if x["k"] == "s" and began - 8 <= x["t"] <= began and x.get("battery")]
    pattern = next((x["msg"].split(": ", 1)[-1] for x in reversed(lines) if x["k"] == "event" and x["t"] <= began and x["msg"].startswith("Test pattern ON")), "?")
    return {"name": f"{name}:{number}", "pattern": pattern, "battery": float(np.median(battery)) if battery else None, "seconds": ended - began, "end": flight_report.ended_by(lines, began, ended),
            "shook": shook, "wins": wins, "catch": next((s for s in starts if s["name"] == f"{name}:{number}"), None), "rock": rocking(rows, began, busy),
            "turns": moves, "exact": ex, "wheel": max(max(abs(x["fly_a"]), abs(x["fly_b"])) for x in rows)}


def cell(values, form: str = ".2f", least: int = 1) -> str:
    return f"{np.median(values):{form}} ({len(values)})" if len(values) >= least else "-"


def rows_for(run: dict) -> list[tuple[str, str]]:
    shook = {k: v for k, v in run["shook"].items()}
    all_ = [sum(v[i] for v in shook.values()) for i in (0, 1)]
    part = lambda k: f"{shook[k][0]} of {shook[k][1]}" if k in shook else "-"  # noqa: E731
    w = run["wins"]
    size = lambda keep: cell([x[0] for x in w if keep(x)])  # noqa: E731
    c, rock, ex = run["catch"], run["rock"], run["exact"]
    clean = lambda deg: [m for m in run["turns"] if abs(m["deg"]) == deg and "spent" in m]  # noqa: E731
    half = clean(180)
    waits = [d["wait"] for d in ex["drives"]]
    within = lambda deg: [abs(x["error"]) for x in ex["turns"] if abs(x["deg"]) == deg]  # noqa: E731
    err = lambda e: f"{np.median(e):.1f}; {sum(x <= 1 for x in e)} of {len(e)}" if e else "-"  # noqa: E731
    return [("the run", run["pattern"]), ("battery at its start, V", f"{run['battery']:.1f}" if run["battery"] else "-"), ("on its wheels, s; its end", f"{run['seconds']:.0f}; {run['end']}"),
            ("**seconds that shake**", f"**{all_[0]} of {all_[1]} ({100 * all_[0] / max(1, all_[1]):.0f} %)**"),
            ("- in the first 6 s; standing", f"{part('first 6 s')}; {part('stands')}"), ("- creeping; driving", f"{part('creeps (1.5 to 6 counts a tick)')}; {part('drives')}"),
            ("**swing at 9 to 17 Hz in the box**, deg, middle (windows)", size(lambda x: True)), ("- under the firm law; under the gentle one", f"{size(lambda x: x[1])}; {size(lambda x: not x[1])}"),
            ("- creeping (1.5 to 6 counts a tick)", size(lambda x: 1.5 < x[2] < 6)),
            ("**the catch: the way at 2 to 2.5 s, cm**", f"**{c['way_cm']:.1f}**" if c else "-"), ("- at letting go: angle, deg; raised at, deg/s", f"{c['in_hand_deg']:+.1f}; {c['raised_deg_s']:.0f}" if c else "-"),
            ("- the wheel's speed as it counts as running", f"{c['wheel_as_running']:.1f}" if c else "-"),
            ("**rocking while it stands**: mm to and fro (seconds)", cell(rock["mm"], ".1f")), ("- counts a tick; turns round a second", f"{np.median(rock['speed']):.1f}; {np.mean(rock['round']):.1f}" if rock["mm"] else "-"),
            ("quarter turns clean", f"{sum(m['clean'] for m in clean(90))} of {len(clean(90))}" if clean(90) else "-"), ("- error, deg; within 1 deg (by its own gyro)", err(within(90))),
            ("half turns in 3 s", f"{sum((m['took'] or 99) <= 3.0 for m in half)} of {len(half)}" if half else "-"), ("- error, deg; within 1 deg (by its own gyro)", err(within(180))),
            ("drives that waited over 1 s; longest; together, s", f"{sum(x > 1 for x in waits)} of {len(waits)}; {max(waits):.1f}; {sum(waits):.0f}" if waits else "-"),
            ("fastest reaction wheel", f"{run['wheel']:.0f}")]


def table(groups: list[tuple[str, list[dict]]]) -> list[str]:
    columns = [(f"{label} {r['name'].removeprefix('2026-')}", rows_for(r)) for label, runs in groups for r in runs]
    out = ["| | " + " | ".join(c for c, _ in columns) + " |", "|---" * (len(columns) + 1) + "|"]
    return out + ["| " + " | ".join([columns[0][1][i][0], *(rows[i][1] for _, rows in columns)]) + " |" for i in range(len(columns[0][1]))]


def groups_together(groups: list[tuple[str, list[dict]]], stretches: dict[str, dict]) -> list[str]:
    """Each group as one: what needs more than one run to say."""
    out = ["| All of its runs together | " + " | ".join(label for label, _ in groups) + " |", "|---" * (len(groups) + 1) + "|"]
    line = lambda what, f: out.append(f"| {what} | " + " | ".join(f(label, runs) for label, runs in groups) + " |")  # noqa: E731
    total = lambda runs, i: sum(v[i] for r in runs for v in r["shook"].values())  # noqa: E731
    line("seconds that shake", lambda _, r: f"{total(r, 0)} of {total(r, 1)} ({100 * total(r, 0) / max(1, total(r, 1)):.1f} %)")
    line("swing at 9 to 17 Hz, deg: middle; nine in ten under", lambda _, r: (lambda w: f"{np.median(w):.2f}; {np.percentile(w, 90):.2f} ({len(w)})")([x[0] for q in r for x in q["wins"]]))
    line("the catch, cm, start by start", lambda _, r: ", ".join(f"{q['catch']['way_cm']:.1f}" for q in r if q["catch"]))
    line("rocking while it stands, mm; turns round a second", lambda _, r: f"{np.median([x for q in r for x in q['rock']['mm']]):.1f}; {np.mean([x for q in r for x in q['rock']['round']]):.1f}")
    line("quarter turns clean", lambda _, r: (lambda m: f"{sum(x['clean'] for x in m)} of {len(m)}")([x for q in r for x in q["turns"] if abs(x["deg"]) == 90 and "spent" in x]))
    line("half turns in 3 s", lambda _, r: (lambda m: f"{sum((x['took'] or 99) <= 3 for x in m)} of {len(m)}")([x for q in r for x in q["turns"] if abs(x["deg"]) == 180 and "spent" in x]))
    line("drives that waited over 1 s; together, s", lambda _, r: (lambda w: f"{sum(x > 1 for x in w)} of {len(w)}; {sum(w):.0f}")([d["wait"] for q in r for d in q["exact"]["drives"]]))

    def reversal(label, _):
        x = slack.by_reversals(stretches[label])[8]
        x = x[x[:, 0] <= slack.FAR, 0] if len(x) else x
        return slack.mid(x) if len(x) else "none"
    line("slack: counts from the motor turning round to the push (middle half; reversals)", reversal)
    line("PWM to start a standing wheel", lambda label, _: slack.mid(slack.friction(stretches[label])[0]))
    for band, words in (((1, 4), "1 to 4"), ((4, 8), "4 to 8")):
        line(f"PWM to keep it rolling at {words} counts a tick", lambda label, _, b=band: slack.mid(slack.friction(stretches[label])[1][b]))
    return out


def main() -> None:
    args = sys.argv[1:]
    out_file = Path(args[args.index("--out") + 1]) if "--out" in args else None
    groups, stretches, starts = [], {}, None
    given = [a for a in args if "=" in a]
    read: dict[str, tuple[str, list[dict]]] = {}
    for a in given:
        label, _, rest = a.partition("=")
        runs = []
        stretches[label] = {}
        for piece in rest.split("+"):
            folder, _, only = piece.rpartition(":")
            if folder not in read:
                read[folder] = lines_of(folder)
            starts = starts if starts is not None else catch_apart.starts()
            numbers = [int(x) for x in only.split(",")]
            runs += [of_run(*read[folder], n, starts) for n in numbers]
            stretches[label] |= slack.boxes(folder, set(numbers))
        groups.append((label, runs))
    text = "\n".join([*table(groups), "", *groups_together(groups, stretches), ""])
    print(text)
    if out_file:
        out_file.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
