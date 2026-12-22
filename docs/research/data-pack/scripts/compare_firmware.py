# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Firmware 1.0.0 against 2.0.0 on the same 30 s standing runs: which stands better, and by how much?

    python compare_firmware.py <session folder> [<session folder> ...] [--cable RUN ...] [--free RUN ...] [--leave RUN ...] [--out report.md]
    python compare_firmware.py ../incoming/2026-12-19-a --simulate 10      # today's 1.0.0 runs against 2.0.0 on simulated robots

A session folder is what the app or the toolkit exports (runs/index.csv and one file per run, protocol/recording-format.md); both firmwares may be in one
folder or in several. Nothing is written but --out. Nothing here talks to a robot.

What is taken from each standing run (no key, at least 25 s, see LONG):
  wheel peak   the fastest reading of either reaction wheel, over the whole run and later than 2 s after the start
  rocking      RMS of the angle about its own mean, sideways and front to back, from 5 s to 0.5 s before the end
  settling     seconds until, from then on, the faster reaction wheel stays at 15 or less and both leans within 0.5 degrees of where the robot stands
               in the last 10 s (each averaged over 1 s; 15 is half of what an untrimmed zero costs the wheels). Not settled by the end: the run's length, marked ">"
  drift        from 2 s to 0.5 s before the end: how far it ended from its place, how far it was away at most (mm, from the drive wheel's counts), and how
               far it had turned (degrees)
Starts: every run counts, also the short ones. Good = it reached its time limit, or still stood 5 s after the start. Failed = it ended before
that by a rule, or with a wheel at 60 or a lean of 5 degrees. Ended early by the user with nothing wrong: not counted. Refused = a start was sent (or the firmware reported a refusal) and no motor came on; it stands apart, a refusal is not a fall.

A run with a hanging cable is marked. It is one if its note in index.csv says "cable", or if --cable names it (--free takes the mark off). Marked runs are left out of
the comparison as long as the same firmware has free ones; if it has none they are used, and the report says in its first lines what may not be concluded.
If a run came over Bluetooth (5 readings a second instead of 200) every run is read at 5 a second, so that both firmwares are looked at through the same
keyhole; the way is then not known.
A run of the open firmware's fast data (source `fast`, 50 or 25 rows a second, no cable; firmware-spec PR-19) has everything but the gyro. Its wheel speeds are
means over the control steps of a row and finer than USB's, which are cut to whole numbers; here they are cut the same way, and a run from USB that is compared
with one is read as the fast data would have carried it (the mean of the same steps, the angles of the last). What is left: USB's speed may read up to 1 lower.

--pattern FIRST LAST (bench day 6: --pattern 10 60): a run with keys that is FIRST + LAST seconds or longer is one test pattern, which stands FIRST
seconds after the start and LAST seconds at its end. Its end is then measured as a standing run of its own, named "<run>, last <LAST> s"; its two
wheel peaks also take in the first FIRST seconds, where the start is. The whole run still counts as one start, and its driving and turning are not
compared: firmware 1.0.0 has no such runs.

The middle of the runs is compared (median). "Apart" = every run of one firmware lies on the same side of every run of the other, with three of each at least.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[4]
OLD, NEW = "rework 1.0.0", "open 2.0.0"
LONG, GOOD = 25.0, 5.0                      # s: a standing run for the numbers; a start that worked
EARLY, CALM, TAIL = 2.0, 5.0, 0.5           # s
STILL_WHEEL, STILL_LEAN, MEAN_S = 15.0, 0.5, 1.0
FAST, FALLING = 60, 5.0                     # a start that went wrong, whoever ended it: the limits of "Bench day"
MM_PER_COUNT = math.pi * 66 / 3117          # bench day 2 (docs/firmware/bench-day-3-values.toml)
TICK, LINE = 0.005, 0.2                     # s: a control step over USB, a status line over Bluetooth
LIBRARY: list = []                          # the firmware for the PC, compiled once: Windows does not let a loaded file be written again
APART = 3                                   # runs of each firmware
# name, unit, decimals, smallest 1.0.0 value of which a percentage says anything, the cable pulls at it
METRICS = {
    "peak": ("Wheel peak, whole run", "", 0, 1, True),
    "peak_late": ("Wheel peak later than 2 s", "", 0, 1, True),
    "rock_roll": ("Rocking sideways, RMS", "°", 2, 0.02, True),
    "rock_pitch": ("Rocking front to back, RMS", "°", 2, 0.02, False),
    "settle": ("Time to settle", "s", 1, 0.5, True),
    "way_end": ("Drift: from its place at the end", "mm", 0, 2, False),
    "way_most": ("Drift: furthest from its place", "mm", 0, 2, False),
    "turned": ("Drift: turned", "°", 1, 0.5, True),
}


@dataclass
class Run:
    name: str
    firmware: str
    seconds: float
    ended_by: str
    reason: str
    keys: str
    cable: bool
    bluetooth: bool
    simulated: bool
    columns: dict[str, np.ndarray] = field(repr=False, default_factory=dict)
    values: dict[str, float] = field(default_factory=dict)
    settled: bool = True
    part: bool = False                              # the standing end of a test pattern (--pattern): no start of its own
    start_peaks: tuple[float, float] | None = None  # of that pattern's first seconds: the wheel peak, and the one later than 2 s
    rate: float = 200.0                             # rows a second: 200 from USB, 50 or 25 of fast data, about 5 of status lines

    @property
    def fast(self) -> bool:
        return not self.bluetooth and self.rate < 200

    @property
    def standing(self) -> bool:
        return self.seconds >= LONG and not self.keys.strip()

    @property
    def start(self) -> str:
        """good, failed, or "" for one the user ended early although nothing was wrong with it."""
        how = self.ended_by.lower()
        if "time limit" in how or self.seconds >= GOOD:
            return "good"
        on = (self.columns["t"] >= 0) & (self.columns["t"] <= self.seconds)
        wheel = np.fmax(np.abs(self.columns["fly_a"]), np.abs(self.columns["fly_b"]))[on].max()
        lean = max(np.abs(self.columns[k][on] - self.columns[k][on][0]).max() for k in ("roll", "pitch"))
        return "failed" if wheel >= FAST or lean >= FALLING or any(word in how for word in ("safety", "firmware", "limit", "cut-off", "itself")) else ""


def lines_of(path: Path) -> list[dict]:
    """The lines of a recording; a last line that is cut short is dropped."""
    out = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except ValueError:
                break
    return out


def read_run(path: Path) -> dict[str, np.ndarray]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    data = np.array([[x or "nan" for x in row] for row in rows[1:]], dtype=float)
    return {name: data[:, k] for k, name in enumerate(rows[0])}


def load(folder: Path, cable: set[str], free: set[str]) -> tuple[list[Run], dict[str, int]]:
    """The runs of one exported session, and how many starts were refused with each firmware."""
    index = folder / "runs" / "index.csv"
    if not index.exists():
        raise SystemExit(f"{folder.name}: no runs/index.csv in it. Export the recording first (the app's Recordings page)")
    recordings = {name: lines_of(folder / name) for name in ("recording.jsonl.gz", "usb.jsonl.gz") if (folder / name).exists()}
    simulated = any(lines and lines[0].get("demo") for lines in recordings.values())
    runs, refused = [], {}
    rows = list(csv.DictReader(io.StringIO(index.read_text(encoding="utf-8"))))
    for m in rows:
        marked = (m["run"] in cable or "cable" in m["note"].lower()) and m["run"] not in free
        source = m.get("source", "usb")
        runs.append(Run(m["run"], m["firmware"], float(m["seconds_on"]), m["ended_by"], m["firmware_reason_after"], m["keys"], marked, source == "bluetooth", simulated,
                        read_run(folder / "runs" / f"{m['run']}.csv.gz"), rate=float(m.get("rate_hz") or 50) if source == "fast" else 1 / LINE if source == "bluetooth" else 1 / TICK))
    starts = [float(m["start_rec_s"]) for m in rows if m["start_rec_s"]]
    asked = [x["t"] for x in recordings.get("recording.jsonl.gz", []) if x.get("k") == "tx" and x.get("name") == "start"]
    said = [x for x in recordings.get("usb.jsonl.gz", []) if x.get("k") == "f3" and x.get("event") == 2]
    count = sum(not any(t - 0.5 <= s <= t + 2 for s in starts) for t in asked) if asked else len(said)
    if count:
        names = {r.firmware for r in runs}
        refused[names.pop() if len(names) == 1 else "unknown"] = count
    return runs, refused


def thin(c: dict[str, np.ndarray], rate: float = 1 / TICK) -> dict[str, np.ndarray]:
    """A run over USB, or of fast data, as the status line would have shown it."""
    step = round(LINE * rate)
    return {k: v[::step] for k, v in c.items()}


def as_fast(c: dict[str, np.ndarray], rate: float) -> dict[str, np.ndarray]:
    """A run over USB as the fast data would have carried it at `rate` rows a second: the speeds as means over the steps of a row, everything else as at its last step."""
    n = round(1 / (TICK * rate))
    whole = len(c["t"]) // n * n
    return {k: v[:whole].reshape(-1, n).mean(1) if k in ("fly_a", "fly_b", "drive") else v[n - 1:whole:n] for k, v in c.items()}


def smooth(x: np.ndarray, n: int) -> np.ndarray:
    """The mean of the n readings up to and including each one (fewer at the beginning)."""
    s = np.concatenate([[0.0], np.cumsum(x)])
    at = np.arange(1, len(x) + 1)
    back = np.minimum(at, n)
    return (s[at] - s[at - back]) / back


def measure(run: Run, coarse: bool, rate: float | None = None) -> None:
    """Fills in run.values. coarse: at 5 readings a second, as Bluetooth has them. rate: a run of fast data is in the comparison, with this many rows a second."""
    c, rows = run.columns, run.rate
    if rate and not run.bluetooth and rows > rate:
        c, rows = as_fast(c, rate), rate
    if rows < 1 / TICK and not run.bluetooth:
        c = {k: np.trunc(v) if k in ("fly_a", "fly_b") else v for k, v in c.items()}  # whole numbers, cut towards 0: as USB and the status line have them
    if coarse and not run.bluetooth:
        c = thin(c, rows)
    t, end = c["t"], run.seconds
    step = LINE if coarse or run.bluetooth else 1 / rows
    on, calm, moved = (t >= 0) & (t <= end), (t >= CALM) & (t <= end - TAIL), (t >= EARLY) & (t <= end - TAIL)
    wheel = np.maximum(np.abs(c["fly_a"]), np.abs(c["fly_b"]))
    v = run.values
    v["peak"], v["peak_late"] = float(wheel[on].max()), float(wheel[on & (t > EARLY)].max())
    if run.start_peaks:
        v["peak"], v["peak_late"] = max(v["peak"], run.start_peaks[0]), max(v["peak_late"], run.start_peaks[1])
    away = smooth(wheel[on], round(MEAN_S / step)) > STILL_WHEEL
    for axis in ("roll", "pitch"):
        x = c[axis]
        v[f"rock_{axis}"] = float(x[calm].std())
        away |= np.abs(smooth(x[on], round(MEAN_S / step)) - x[calm][-round(10 / step):].mean()) > STILL_LEAN
    last = np.flatnonzero(away)
    v["settle"] = float(t[on][last[-1]] + step) if len(last) else 0.0
    run.settled = v["settle"] < end - MEAN_S
    if not run.settled:
        v["settle"] = end
    if not coarse:
        way = np.cumsum(c["drive"][moved]) * step / TICK * MM_PER_COUNT  # counts a control step
        v["way_end"], v["way_most"] = abs(float(way[-1])), float(np.abs(way).max())
        v["turned"] = abs(float(c["yaw"][moved][-1] - c["yaw"][moved][0]))


def stand_of(run: Run, first: float, last: float) -> Run:
    """The standing end of a test pattern as a run of its own: its last `last` seconds, and the wheel peaks of its first `first` seconds."""
    c, begins = run.columns, run.seconds - last
    wheel, keep = np.maximum(np.abs(c["fly_a"]), np.abs(c["fly_b"])), c["t"] >= begins
    cut = {k: v[keep] for k, v in c.items()}
    cut["t"] = cut["t"] - begins
    early = (c["t"] >= 0) & (c["t"] <= first)
    peaks = (float(wheel[early].max()), float(wheel[early & (c["t"] > EARLY)].max()))
    return Run(f"{run.name}, last {last:g} s", run.firmware, last, run.ended_by, run.reason, "", run.cable, run.bluetooth, run.simulated, cut, part=True, start_peaks=peaks, rate=run.rate)


def chosen(runs: list[Run], firmware: str) -> tuple[list[Run], bool]:
    """The runs a firmware is judged by, and whether a cable pulled in them."""
    mine = [r for r in runs if r.firmware == firmware and r.standing]
    clean = [r for r in mine if not r.cable]
    return (clean, False) if clean else (mine, bool(mine))


def compare(runs: list[Run], refused: dict[str, int], old: str = OLD, new: str = NEW) -> dict:
    """Everything the report says, as numbers."""
    (a, cable_a), (b, cable_b) = chosen(runs, old), chosen(runs, new)
    coarse = any(r.bluetooth for r in a + b)
    rate = min((r.rate for r in a + b if r.fast), default=None)
    for r in runs:
        if r.standing:
            measure(r, coarse, rate)
    rows = {}
    for key, (_, _, _, least, _) in METRICS.items():
        x, y = ([r.values[key] for r in side if key in r.values] for side in (a, b))
        row: dict = {"old": spread(x), "new": spread(y), "percent": None, "apart": None}
        if x and y:
            before, after = row["old"][0], row["new"][0]
            row["percent"] = 100 * (after - before) / before if before >= least else None
            row["apart"] = (max(x) < min(y) or max(y) < min(x)) if min(len(x), len(y)) >= APART else None
        rows[key] = row
    starts = {}
    for side, name in (("old", old), ("new", new)):
        whole = [r for r in runs if r.firmware == name and not r.part]
        each = [r.start for r in whole if r.start]
        starts[side] = {"good": each.count("good"), "of": len(each), "refused": refused.get(name, 0), "ended_by_user": sum(not r.start for r in whole)}
    if all(s["of"] for s in starts.values()):
        starts["points"] = 100 * (starts["new"]["good"] / starts["new"]["of"] - starts["old"]["good"] / starts["old"]["of"])
    return {"old": old, "new": new, "runs": {"old": a, "new": b}, "cable": {"old": cable_a, "new": cable_b}, "coarse": coarse, "fast": rate, "metrics": rows, "starts": starts,
            "unknown_refused": refused.get("unknown", 0)}


def spread(x: list[float]) -> tuple[float, float, float] | None:
    return (float(np.median(x)), min(x), max(x)) if x else None


def number(x: float, places: int, sign: bool = False) -> str:
    s = f"{x:{'+' if sign else ''}.{places}f}"
    return s.replace("-", "−") if float(s.replace("−", "-")) else s.lstrip("+-")


def report(result: dict, runs: list[Run]) -> str:
    names = {side: result[side] + (" (simulated)" if any(r.simulated for r in result["runs"][side]) else "") for side in ("old", "new")}
    out = [f"# {names['old']} against {names['new']}, standing 30 s", ""]
    for side in ("old", "new"):
        if not result["runs"][side]:
            out.append(f"**No standing run of {LONG:.0f} s and more with {names[side]}: nothing to compare.**")
        if result["cable"][side]:
            out.append(f"**Every run of {names[side]} has a hanging cable (marked 🔌).** What the cable pulls at (sideways, the reaction wheels, settling, turning: marked * below) says nothing about the firmware.")
    if any(r.simulated for r in runs):
        out.append("**Simulated runs are no measurement of the robot**: they show that the comparison works and roughly what to expect.")
    few = min(len(result["runs"][s]) for s in ("old", "new"))
    if 0 < few < APART:
        out.append(f"**Only {few} run{'s' if few > 1 else ''} on one side**: a difference may be chance. {APART} of each are the least.")
    if result["coarse"]:
        out.append("A run came over Bluetooth: every run is read at 5 readings a second. Peaks between two readings are missed, the way is not known.")
    elif result.get("fast"):
        out.append(f"A run is made of fast data over Bluetooth: every run is read at {result['fast']:g} rows a second, the wheel speeds as means over a row. A speed from USB may read up to 1 lower.")
    marked = any(result["cable"].values())
    out += ["", f"| | {names['old']} | {names['new']} | Difference | Apart? |", "|---|---|---|---|---|"]
    for key, (title, unit, places, _, pulled) in METRICS.items():
        row = result["metrics"][key]
        cells = []
        for side in ("old", "new"):
            s, late = row[side], key == "settle" and any(not r.settled for r in result["runs"][side])
            cells.append("–" if s is None else f"{number(s[0], places)} {unit}".strip() + (f" ({number(s[1], places)} to {'>' if late else ''}{number(s[2], places)})" if s[1] != s[2] else ""))
        percent = "–" if row["percent"] is None else number(row["percent"], 0, True) + " %"
        out.append(f"| {title}{' *' if pulled and marked else ''} | {cells[0]} | {cells[1]} | {percent} | {'–' if row['apart'] is None else 'yes' if row['apart'] else 'no'} |")
    s = result["starts"]
    cells = [f"{s[side]['good']} of {s[side]['of']}" + (f" ({100 * s[side]['good'] / s[side]['of']:.0f} %)" if s[side]["of"] else "") for side in ("old", "new")]
    out.append(f"| Starts that worked | {cells[0]} | {cells[1]} | {number(s['points'], 0, True) + ' points' if 'points' in s else '–'} | – |")
    out.append(f"| Starts refused | {s['old']['refused']} | {s['new']['refused']} | | |")
    out += ["", "Middle of the runs (smallest to largest). Difference: from the left column to the right one; − is less, and less is better everywhere but in \"Starts that worked\". "
            "Apart: every run of one firmware is better than every run of the other."]
    if result["unknown_refused"]:
        out.append(f"{result['unknown_refused']} refused starts in a session with both firmwares: not counted for either.")
    out += ["", "## The runs", "", "| Run | Firmware | Stood | Ended by | Start | Wheel peak | Rocking sideways / front to back | Settled | In the comparison |", "|---|---|---|---|---|---|---|---|---|"]
    used = {id(r) for side in ("old", "new") for r in result["runs"][side]}
    for r in runs:
        why = "yes" if id(r) in used else "no: cable" if r.cable and r.standing else "no: a key was used" if r.keys.strip() else "starts only"
        wheel = np.fmax(np.abs(r.columns["fly_a"]), np.abs(r.columns["fly_b"])).max()
        v = r.values
        out.append(f"| {r.name}{' 🔌' if r.cable else ''}{' (Bluetooth)' if r.bluetooth else f' (fast data, {r.rate:g}/s)' if r.fast else ''} | {r.firmware}{' sim.' if r.simulated else ''} | {r.seconds:.1f} s | {r.ended_by or '–'} | {r.start or 'ended by the user'} | {wheel:.0f} | "
                   + (f"{v['rock_roll']:.2f}° / {v['rock_pitch']:.2f}° | {'' if r.settled else '>'}{v['settle']:.1f} s" if v else "– | –") + f" | {why} |")
    if any(r.cable for r in runs):
        out += ["", "🔌 a USB cable hung from the robot and may have pulled at it."]
    return "\n".join(out) + "\n"


def simulate(number_of: int, parent: Path, seconds: float = 30.0, first: int = 0) -> Path:
    """number_of standing runs of the firmware in firmware/ on simulated robots (monte_carlo.py's, as big as measured, the drive with its belt and
    the spring behind it; the older drive model no longer judges, F3-LOG CD-23), as an exported session.
    Compiles the firmware for the PC into build/compare; changes nothing under firmware/."""
    fw = REPO / "firmware"
    sys.path[:0] = [str(fw / "scripts"), str(fw / "tests" / "model"), str(fw / "tests" / "replay")]
    import exporter
    import fwcore
    import monte_carlo
    import scenario
    import world
    world.METRES_PER_DRIVE_COUNT, world.SENSOR_HEIGHT_M = MM_PER_COUNT / 1000, 0.165
    if not LIBRARY:
        LIBRARY.append(fwcore.Firmware(fwcore.build(REPO / "build" / "compare")))
    firmware = LIBRARY[0]
    go, records = 6.0, []
    for n in range(first, first + number_of):
        p, extra = monte_carlo.robot(n, monte_carlo.SLACK)
        script = {"title": "stand", "duration_s": go + seconds + 1.5, "robot": {}, "actions": [
            {"at": go, "do": "start"}, {"at": go, "do": "hold", "value": False}, {"at": go + seconds, "do": "stop"}, {"at": go + seconds + 0.1, "do": "hold", "value": True}]}
        records.append(scenario.play(firmware, script, params=p, roll=p["place"]["roll_balance"] + extra["start"][0], pitch=p["place"]["pitch_balance"] + extra["start"][1],
                                     delay_ticks=extra["delay_ticks"], seed=n, stop_after_run=None))
    folder = exporter.export(parent / "2026-01-01-sim", records, NEW, bluetooth=False, fill=True)
    path = folder / "runs" / "index.csv"
    rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
    for m in rows:  # the exporter calls every end a time limit
        if float(m["seconds_on"]) < seconds - 0.5:
            m["ended_by"] = f"firmware (reason {m['firmware_reason_after']})"
    text = io.StringIO()
    w = csv.DictWriter(text, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    path.write_text(text.getvalue(), encoding="utf-8", newline="\n")
    return folder


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("sessions", nargs="+", type=Path, help="folders of exported sessions")
    ap.add_argument("--cable", nargs="+", default=[], metavar="RUN", help="runs in which a cable hung from the robot")
    ap.add_argument("--free", nargs="+", default=[], metavar="RUN", help="runs whose note names the cable but which were free")
    ap.add_argument("--leave", nargs="+", default=[], metavar="RUN", help="runs to leave out altogether (the bench program's, a robot that was touched)")
    ap.add_argument("--old", default=OLD, help=f"firmware of the left column (default: {OLD})")
    ap.add_argument("--new", default=NEW, help=f"firmware of the right column (default: {NEW})")
    ap.add_argument("--simulate", type=int, default=0, metavar="N", help="add N runs of 2.0.0 on simulated robots (needs a C compiler, as the firmware's tests do)")
    ap.add_argument("--pattern", nargs=2, type=float, metavar=("FIRST", "LAST"), help="runs with keys are test patterns that stand FIRST s at the start and LAST s at the end; the end is compared")
    ap.add_argument("--out", type=Path, help="write the report to this file too")
    args = ap.parse_args(argv)
    runs, refused = [], {}
    folders = list(args.sessions)
    if args.simulate:
        import tempfile
        folders.append(simulate(args.simulate, Path(tempfile.mkdtemp(prefix="compare-"))))
    for folder in folders:
        more, no = load(folder, set(args.cable), set(args.free))
        runs += more
        for k, n in no.items():
            refused[k] = refused.get(k, 0) + n
    unknown = {*args.cable, *args.free, *args.leave} - {r.name for r in runs}
    if unknown:
        raise SystemExit(f"no such run: {', '.join(sorted(unknown))}. There are: {', '.join(r.name for r in runs)}")
    others = sorted({r.firmware for r in runs} - {args.old, args.new})
    runs = [r for r in runs if r.name not in args.leave and r.firmware in (args.old, args.new)]
    if args.pattern:
        runs += [stand_of(r, *args.pattern) for r in runs if r.keys.strip() and r.seconds >= sum(args.pattern)]
    result = compare(runs, refused, args.old, args.new)
    text = report(result, runs)
    if others:
        text += f"\nLeft out: runs of {', '.join(others)}.\n"
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    return 0 if result["runs"]["old"] and result["runs"]["new"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
