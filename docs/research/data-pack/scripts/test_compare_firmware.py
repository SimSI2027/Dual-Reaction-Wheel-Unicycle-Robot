# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""compare_firmware.py on made-up runs whose numbers are known, on the runs of 19 December, and on simulated runs of 2.0.0.

    python test_compare_firmware.py [--must]      # --must: fail, not skip, without a C compiler for the simulated runs
"""

from __future__ import annotations

import contextlib
import csv
import gzip
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

import compare_firmware as cf
import numpy as np

INCOMING = cf.REPO / "docs" / "research" / "data-pack" / "incoming"
COLUMNS = ("t", "roll", "pitch", "yaw", "gyro_roll", "gyro_pitch", "gyro_yaw", "fly_a", "fly_b", "drive", "pwm_a", "pwm_b", "pwm_c")
INDEX = ("run", "session", "firmware", "settings", "features", "start_rec_s", "seconds_on", "roll_at_start", "pitch_at_start", "peak_fly", "peak_drive",
         "firmware_reason_after", "started_by", "ended_by", "keys", "note", "source", "rate_hz")


def made(seconds=30.0, rock=(0.1, 0.3), wheel=20.0, early=30.0, until=10.0, way=0, turned=0.0, lean_until=0.0, bluetooth=False, fast=0):
    """One run: rocking as sines of a known size, a wheel at `early` for 1 s, at `wheel` until `until` s and at 5 after, the place moving by `way` counts.
    fast: as the open firmware's fast data carries it, this many rows a second: the speeds as means over the steps of a row (finer than whole numbers), no gyro."""
    step = 0.2 if bluetooth else 0.005
    t = np.arange(round(-2 / step), round((seconds + 2) / step)) * step
    c = {k: np.zeros_like(t) for k in COLUMNS}
    c["t"], on = t, (t >= 0) & (t <= seconds)
    c["roll"] = 3 + rock[0] * np.sqrt(2) * np.sin(2 * np.pi * 2 * t) + np.where(t < lean_until, 1.0, 0.0)
    c["pitch"] = 1 + rock[1] * np.sqrt(2) * np.sin(2 * np.pi * 2 * t)
    c["fly_a"] = np.where(on, np.where(t < 1, early, np.where(t < until, wheel, 5)), 0)
    c["fly_b"] = -c["fly_a"] / 2
    c["yaw"] = turned * np.clip((t - 2) / (seconds - 2.5), 0, 1)
    if way:  # spread evenly over the time that is looked at
        k = np.flatnonzero((t >= 2) & (t <= seconds - 0.5))
        c["drive"][k[np.linspace(0, len(k) - 1, abs(way)).astype(int)]] = np.sign(way)
    c["pwm_c"] = np.where(on, 100, 0)
    if bluetooth:
        for k in ("yaw", "gyro_roll", "gyro_pitch", "gyro_yaw", "pwm_a", "pwm_b", "pwm_c"):
            c[k] = np.full(len(t), np.nan)
    if fast:
        n = 200 // fast
        first = int(np.flatnonzero(np.isclose(t, 0))[0]) % n + 1  # the row at 0 is the last step of its frame
        rows = (len(t) - first) // n
        for k in COLUMNS:
            block = c[k][first:first + rows * n].reshape(rows, n)
            c[k] = block.mean(1) + (0.25 if k == "fly_a" else 0) if k in ("fly_a", "fly_b", "drive") else np.full(rows, np.nan) if k.startswith("gyro") else block[:, -1]
    return c


def session(folder: Path, runs: list[dict], starts_sent: list[float] = (), refusals: int = 0, demo=False) -> Path:
    """Writes an export. runs: firmware, ended_by, and what made() takes."""
    (folder / "runs").mkdir(parents=True)
    index = []
    for n, given in enumerate(runs):
        extra = {k: given.pop(k) for k in ("firmware", "ended_by", "keys", "note") if k in given}
        c, name = made(**given), f"{folder.name}-{n:02d}"
        with gzip.open(folder / "runs" / f"{name}.csv.gz", "wt", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(COLUMNS)
            w.writerows([["" if np.isnan(x) else f"{x:.4f}" for x in row] for row in np.column_stack([c[k] for k in COLUMNS])])
        index.append({**dict.fromkeys(INDEX, ""), "run": name, "session": folder.name, "firmware": cf.OLD, "ended_by": "app (time limit)", "start_rec_s": f"{100 * (n + 1)}",
                      "seconds_on": f"{given.get('seconds', 30.0):.2f}", "source": "bluetooth" if given.get("bluetooth") else "fast" if given.get("fast") else "usb",
                      "rate_hz": str(given.get("fast") or ""), **extra})
    with open(folder / "runs" / "index.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, INDEX)
        w.writeheader()
        w.writerows(index)
    head = {"k": "recording", "t": 0, "format": 1, "source": "app", "demo": demo}
    for name, lines in (("recording.jsonl.gz", [{"k": "tx", "t": t, "n": 1, "name": "start"} for t in starts_sent]),
                        ("usb.jsonl.gz", [{"k": "f3", "t": 5 + n, "event": 2, "args": [20, 0, 0]} for n in range(refusals)])):
        if lines or name.startswith("recording"):
            with gzip.open(folder / name, "wt", encoding="utf-8") as f:
                f.write("".join(json.dumps(x) + "\n" for x in [head, *lines]) + '{"k":"cut sho')
    return folder


def compared(*folders: Path, cable=(), free=()) -> tuple[dict, list[cf.Run]]:
    runs, refused = [], {}
    for folder in folders:
        more, no = cf.load(folder, set(cable), set(free))
        runs += more
        refused |= no
    return cf.compare(runs, refused), runs


def near(a, b, by):
    assert a is not None and abs(a - b) <= by, f"{a} is not {b} within {by}"


def test_numbers(tmp: Path) -> None:
    one = session(tmp / "2026-01-02-a", [dict(rock=(0.2, 0.4), wheel=40, early=50, until=12, way=1000, turned=2.0) for _ in range(3)])
    two = session(tmp / "2026-01-02-b", [dict(firmware=cf.NEW, rock=(0.1, 0.5), wheel=10, early=25, until=12, way=-2000, turned=-1.0, lean_until=3.0) for _ in range(3)])
    r, _ = compared(one, two)
    m = r["metrics"]
    for key, old, new, percent, by in (("peak", 50, 25, -50, 0.01), ("peak_late", 40, 10, -75, 0.01), ("rock_roll", 0.2, 0.1, -50, 0.5), ("rock_pitch", 0.4, 0.5, 25, 0.5),
                                       ("way_end", 1000 * cf.MM_PER_COUNT, 2000 * cf.MM_PER_COUNT, 100, 0.5), ("turned", 2.0, 1.0, -50, 0.5)):
        near(m[key]["old"][0], old, 0.01 * max(1, old))
        near(m[key]["new"][0], new, 0.01 * max(1, new))
        near(m[key]["percent"], percent, by)
        assert m[key]["apart"] is True, key
    # The wheel falls from 40 to 5 at 12 s: its mean over 1 s is below 15 from 12.71 s on. In the other run only the lean of 1 degree until 3 s counts: below 0.5 from 3.5 s on.
    near(m["settle"]["old"][0], 12.72, 0.1)
    near(m["settle"]["new"][0], 3.5, 0.1)
    text = cf.report(r, sum(r["runs"].values(), []))
    assert "−50 %" in text and "Only" not in text and "cable" not in text, text


def test_not_settled_and_nothing_to_divide_by(tmp: Path) -> None:
    r, runs = compared(session(tmp / "2026-01-03-a", [dict(until=40), dict(firmware=cf.NEW, way=1000)]))
    assert not runs[0].settled and r["metrics"]["settle"]["old"][0] == 30
    assert r["metrics"]["way_end"]["percent"] is None                # from 0 mm nothing is a percentage
    assert all(row["apart"] is None for row in r["metrics"].values())  # one run of each says nothing about chance
    text = cf.report(r, runs)
    assert "Only 1 run on one side" in text and ">30.0 s" in text, text


def test_cable(tmp: Path) -> None:
    note = "USB cable hung to one side"
    folder = session(tmp / "2026-01-04-a", [dict(wheel=40, note=note), dict(wheel=20), dict(wheel=22), dict(firmware=cf.NEW, wheel=10)])
    r, runs = compared(folder)
    assert [x.cable for x in runs] == [True, False, False, False] and not any(r["cable"].values())
    near(r["metrics"]["peak_late"]["old"][0], 21, 0.01)               # the marked run is not in it
    text = cf.report(r, runs)
    assert "2026-01-04-a-00 🔌" in text and "no: cable" in text
    r, runs = compared(folder, free=["2026-01-04-a-00"])
    near(r["metrics"]["peak_late"]["old"][0], 22, 0.01)
    r, runs = compared(folder, cable=["2026-01-04-a-01", "2026-01-04-a-02"])  # nothing else is left: used, and said
    assert r["cable"] == {"old": True, "new": False}
    text = cf.report(r, runs)
    assert "Every run of rework 1.0.0 has a hanging cable" in text and "Rocking sideways, RMS *" in text and "Rocking front to back, RMS |" in text, text


def test_starts(tmp: Path) -> None:
    folder = session(tmp / "2026-01-05-a", [
        dict(seconds=3.0),                                             # its time limit: good
        dict(seconds=8.0, ended_by="app (Space)"),                     # stood 5 s: good
        dict(seconds=0.6, ended_by="the robot itself, or its switch"),  # failed
        dict(seconds=0.7, ended_by="app (safety)"),                    # failed
        dict(seconds=1.5, ended_by="app (Space)", early=65),           # the user ended it, but a wheel was at 65: failed
        dict(seconds=1.5, ended_by="app (Space)"),                     # nothing wrong: not counted
        dict(keys="forward 5.2 to 6.0"),                               # driven: a start, but no standing run
    ], starts_sent=[100.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0, 600.0, 700.0])
    r, runs = compared(folder)
    assert [x.start for x in runs] == ["good", "good", "failed", "failed", "failed", "", "good"], [x.start for x in runs]
    assert r["starts"]["old"] == {"good": 3, "of": 6, "refused": 2, "ended_by_user": 1}, r["starts"]
    assert not r["runs"]["old"]
    r, _ = compared(session(tmp / "2026-01-05-b", [dict(firmware=cf.NEW)], refusals=3))  # no frame of the app's: what the firmware said counts
    assert r["starts"]["new"]["refused"] == 3


def test_pattern(tmp: Path) -> None:
    """Bench day 6: one run stands, drives, turns and stands again. Its end is compared as a standing run; its start's wheel peak goes along."""
    folder = session(tmp / "2026-01-07-a", [
        dict(), dict(), dict(),
        dict(firmware=cf.NEW, seconds=200.0, keys="forward 10.0 to 11.0", early=80.0, wheel=40.0, until=130.0, rock=(0.05, 0.2)),
        dict(firmware=cf.NEW, seconds=50.0, keys="forward 10.0 to 11.0"),                      # ended before its last stand: a start, nothing more
    ])
    r, runs = compared(folder)
    assert not r["runs"]["new"] and r["starts"]["new"]["of"] == 2
    runs += [cf.stand_of(x, 10.0, 60.0) for x in runs if x.keys.strip() and x.seconds >= 70.0]
    r = cf.compare(runs, {})
    (part,) = r["runs"]["new"]
    assert part.part and part.name.endswith(", last 60 s") and part.seconds == 60.0
    assert r["starts"]["new"] == {"good": 2, "of": 2, "refused": 0, "ended_by_user": 0}, r["starts"]   # the part is no start of its own
    assert part.values["peak"] == 80.0 and part.values["peak_late"] == 40.0, part.values                 # the start's first second, then the rest of its ten; 5 at the end
    near(part.values["rock_roll"], 0.05, 0.02)
    near(part.values["rock_pitch"], 0.2, 0.02)
    assert part.values["settle"] == 0.0, part.values                                                      # the turning before it is not in it


def test_bluetooth(tmp: Path) -> None:
    """One firmware over USB, one over Bluetooth: both are read at 5 a second."""
    r, runs = compared(session(tmp / "2026-01-06-a", [dict(), dict(firmware=cf.NEW, bluetooth=True)]))
    assert r["coarse"] and r["metrics"]["way_end"]["old"] is None and r["metrics"]["turned"]["new"] is None
    near(r["metrics"]["rock_pitch"]["percent"], 0, 1)
    assert "5 readings a second" in cf.report(r, runs)


def test_fast_data(tmp: Path) -> None:
    """One firmware over USB, the other without the cable as fast data, and the two runs are the same run: nothing differs, and the way and the turn are known."""
    for rate in (50, 25):
        same = dict(rock=(0.2, 0.4), wheel=40, early=50, until=12, way=1000, turned=2.0)
        r, runs = compared(session(tmp / f"2026-01-07-{'ab'[rate == 25]}", [dict(same), dict(same), dict(same, firmware=cf.NEW, fast=rate), dict(same, firmware=cf.NEW, fast=rate)]))
        m = r["metrics"]
        assert not r["coarse"] and r["fast"] == rate and [x.rate for x in runs] == [200, 200, rate, rate]
        for key, by in (("peak", 0), ("peak_late", 0), ("rock_roll", 0.002), ("rock_pitch", 0.004), ("settle", 0.05), ("way_end", 0.5), ("way_most", 0.5), ("turned", 0.02)):
            near(m[key]["new"][0], m[key]["old"][0], by)
        near(m["peak"]["new"][0], 50, 0)       # 50.25 in the frame: cut to a whole number as USB has it
        near(m["way_end"]["new"][0], 1000 * cf.MM_PER_COUNT, 0.5)
        near(m["turned"]["new"][0], 2.0, 0.02)
        text = cf.report(r, runs)
        assert f"read at {rate} rows a second" in text and f"(fast data, {rate}/s)" in text and "5 readings a second" not in text, text
    # Beside a run of status lines everything is read at 5 a second, the fast data too.
    r, runs = compared(session(tmp / "2026-01-07-c", [dict(bluetooth=True), dict(firmware=cf.NEW, fast=50)]))
    assert r["coarse"] and r["metrics"]["way_end"]["new"] is None
    near(r["metrics"]["rock_pitch"]["percent"], 0, 2)
    near(r["metrics"]["peak"]["percent"], 0, 0.01)


def test_december(_: Path) -> None:
    """The four runs of bench day 2: every one with the cable, what is known about them, and nothing of theirs is changed."""
    r, runs = compared(INCOMING / "2026-12-19-a")
    assert [x.cable for x in runs] == [True] * 4 and [round(x.seconds) for x in runs] == [3, 3, 10, 30]
    assert r["starts"]["old"]["good"] == r["starts"]["old"]["of"] == 4 and r["starts"]["old"]["refused"] == 0
    (only,) = r["runs"]["old"]
    assert only.name.endswith("-03") and only.values["peak"] == 40 and only.values["way_end"] < 2 and not only.settled
    near(only.values["rock_roll"], 0.16, 0.01)
    near(only.values["rock_pitch"], 0.41, 0.01)
    with contextlib.redirect_stdout(io.StringIO()) as said:
        assert cf.main([str(INCOMING / "2026-12-19-a"), str(INCOMING / "2026-12-16-a")]) == 1
    assert "nothing to compare" in said.getvalue()
    r, runs = compared(INCOMING / "2026-12-19-a", INCOMING / "2026-12-16-a")
    assert [x.name for x in r["runs"]["old"]] == ["2026-12-16-a-01"]  # the one without cable and without a key
    assert r["starts"]["old"]["good"] == 6 and r["starts"]["old"]["of"] == 7


def test_simulated(tmp: Path) -> None:
    folder = cf.simulate(4, tmp / "x")
    again = cf.simulate(4, tmp / "y")
    assert (folder / "runs" / "2026-01-01-sim-02.csv.gz").read_bytes() == (again / "runs" / "2026-01-01-sim-02.csv.gz").read_bytes()
    r, runs = compared(INCOMING / "2026-12-19-a", folder)
    new = r["runs"]["new"]
    assert len(new) == 4 and all(x.simulated and x.firmware == cf.NEW and not x.cable for x in new)
    assert r["starts"]["new"] == {"good": 4, "of": 4, "refused": 0, "ended_by_user": 0}
    for x in new:  # inside the limits of the day, and no number missing
        assert 0 < x.values["peak"] < 60 and 0 < x.values["rock_pitch"] < 2 and set(x.values) == set(cf.METRICS), x.values
    text = cf.report(r, runs)
    assert "no measurement of the robot" in text and "open 2.0.0 (simulated)" in text


def main(argv: list[str]) -> int:
    failed = 0
    sys.path[:0] = [str(cf.REPO / "firmware" / "scripts")]
    import host_tests
    try:
        compiler = bool(host_tests.find_compiler())
    except SystemExit:
        compiler = False
    for name, test in [(k, v) for k, v in globals().items() if k.startswith("test_")]:
        if test is test_simulated and not compiler and "--must" not in argv:
            print(f"SKIPPED {name}: no C compiler")
            continue
        folder = Path(tempfile.mkdtemp(prefix="compare-test-"))
        try:
            test(folder)
            print(f"ok      {name}")
        except AssertionError as error:
            failed += 1
            print(f"FAILED  {name}: {error}")
        finally:
            shutil.rmtree(folder, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
