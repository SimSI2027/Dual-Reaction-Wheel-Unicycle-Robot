# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The data pack's importer (prep/import_session.py): a good export comes in whole, a spoiled one not at all.

The export is made here: the firmware runs in the simulation and exporter.py writes its USB frames down as protocol/recording-format.md says. All
of it happens in a copy of the data pack; the real one is only asked to refuse.
"""

from __future__ import annotations

import csv
import gzip
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import exporter
from exporter import PACK, imp, zipped

FW = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW / "tests" / "model"))
import fwcore  # noqa: E402
import host_tests  # noqa: E402
import scenario  # noqa: E402

EXAMPLE = FW.parent / "protocol" / "recording-example.jsonl"
FAILED: list[str] = []


def ok(condition: bool, what: str) -> None:
    if not condition:
        FAILED.append(what)


def refused(call, words: str, what: str) -> None:
    try:
        call()
    except imp.Refused as error:
        ok(words in str(error), f"{what}: refused, but for another reason: {str(error)[:200]}")
    else:
        FAILED.append(f"{what}: not refused")


def run_of(fw, seconds: float, variant: int, *more: dict) -> scenario.Record:
    scn = scenario.load("m7-no-frames")
    scn["duration_s"] = 9.0 + seconds
    scn["actions"] = [{"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False}, *more, {"at": 6.0 + seconds, "do": "stop"}]
    return scenario.play(fw, scn, variant=variant, stop_after_run=2.5)


def example() -> None:
    """The format's own example, and what its page says about reading."""
    text = EXAMPLE.read_text(encoding="utf-8")
    lines = imp.recording(text)
    ok(len(lines) == 97 and lines[-1]["k"] == "end" and lines[-1]["lines"] == 97, f"the example has {len(lines)} lines")
    ok(any(x["k"] == "something_new" for x in lines), "a kind nobody knows is no error")
    ok(len(imp.recording(text + '{"k":"rx","t":17.')) == 97, "a last line that is cut short is ignored")
    refused(lambda: imp.recording(text.replace('"format":1', '"format":2', 1)), "format 2", "a later format")
    refused(lambda: imp.recording("\n".join(text.split("\n")[1:])), "first line", "no first line")
    refused(lambda: imp.recording(text.replace('{"k":"ack"', '{"k":ack"', 1)), "not a JSON object", "a broken line in the middle")
    ok(bool(imp.private("x", text)), "the example is a local recording: its start time must be noticed")


def change_rows(path: Path, change) -> None:
    rows = list(csv.reader(gzip.decompress(path.read_bytes()).decode().splitlines()))
    change(rows)
    path.write_bytes(zipped(exporter.table(rows)))


def change_lines(path: Path, change) -> None:
    lines = [json.loads(x) for x in gzip.decompress(path.read_bytes()).decode().splitlines()]
    change(lines)
    path.write_bytes(zipped("".join(json.dumps(x) + "\n" for x in lines)))


def change_text(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, old
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def change_index(path: Path, column: str, value: str) -> None:
    rows = list(csv.reader(path.read_text(encoding="utf-8").splitlines()))
    rows[1][rows[0].index(column)] = value
    path.write_text(exporter.table(rows), encoding="utf-8", newline="\n")


def spoiled(session: str) -> list:
    """(what, how the folder is spoiled, words the refusal must hold)"""
    run, index, usb = f"runs/{session}-00.csv.gz", "runs/index.csv", "usb.jsonl.gz"

    def cell(row, column, value):
        return lambda d: change_rows(d / run, lambda rows: rows[row].__setitem__(column, value))

    def first(**fields):
        return lambda d: change_lines(d / usb, lambda lines: lines[0].update(fields))

    note = lambda text: lambda d: change_text(d / index, "time limit", text)  # noqa: E731
    return [
        ("the start time", first(start_utc="x"), "a local recording"), ("a clock time", first(program="21:04:05"), "a clock time"),
        ("another robot", first(robot="self-balancing-bicycle"), "not of the Dual"), ("a later format", first(format=2), "format 2"),
        ("a Bluetooth address", note(":".join(["0A", "1B", "2C", "3D", "4E", "5F"])), "a device address"),
        ("a serial port", note("seen on COM" + "7"), "a serial port"), ("a path", note("C:" + "\\Temp"), "a path"),
        ("an e-mail address", note("me@" + "example.org"), "an e-mail address"), ("a network address", note(".".join(["10", "0", "0", "7"])), "an IP address"),
        ("a device id", note("0000ffe1-0000-1000-8000-" + "00805f9b34fb"), "a device id"),
        ("a path in a file's text", lambda d: (d / "README.txt").write_text("/User" + "s/somebody"), "a path"),
        ("a foreign file", lambda d: (d / "notes.doc").write_text("x"), "does not belong"),
        ("no telemetry file", lambda d: (d / run).unlink(), "not the same runs"), ("a run twice", lambda d: change_text(d / index, f"{session}-01,", f"{session}-00,"), "not the same runs"),
        ("no recording at all", lambda d: (d / usb).unlink(), "neither"), ("no index", lambda d: (d / index).unlink(), "missing"),
        ("an index with other columns", lambda d: change_text(d / index, "rate_hz", "rate"), "not the columns"),
        ("a file cut off", lambda d: (d / run).write_bytes((d / run).read_bytes()[:-400]), "not a whole gzip file"),
        ("a column renamed", cell(0, 1, "pitch"), "the header"), ("a word for a number", cell(900, 3, "up"), "not a number"),
        ("not finite", cell(900, 1, "nan"), "out of range"), ("an empty cell from USB", cell(900, 4, ""), "missing"),
        ("a speed no wheel has", cell(900, 7, "4000"), "out of range"), ("a value that was changed", cell(900, 1, "2.5"), "not what usb.jsonl.gz says"),
        ("a missing row", lambda d: change_rows(d / run, lambda rows: rows.pop(900)), "time goes from"),
        ("a run left out", lambda d: change_lines(d / usb, lambda lines: lines.__delitem__(slice(1, 2600))), "usb.jsonl.gz"),
        ("another length in the index", lambda d: change_index(d / index, "seconds_on", "9.00"), "seconds_on"),
        ("a source nobody knows", lambda d: change_index(d / index, "source", "wlan"), "source 'wlan'"), ("a firmware nobody knows", lambda d: change_text(d / index, "open 2.0.0", "open two"), "firmware"),
        ("states with other columns", lambda d: change_text(d / f"states2/{session}.csv", "est_roll", "roll"), "the header"),
    ]


def contents(pack: Path) -> dict[str, bytes]:
    return {p.relative_to(pack).as_posix(): p.read_bytes() for d in ("runs", "states", "states2") for p in (pack / d).rglob("*") if p.is_file()}


def main() -> int:
    example()
    fw = fwcore.Firmware(fwcore.build())
    records = [run_of(fw, 6.0, 0), run_of(fw, 9.0, 4), run_of(fw, 9.0, 2, {"at": 9.0, "do": "block", "wheel": "a", "value": True})]
    with tempfile.TemporaryDirectory() as tmp:
        work, session = Path(tmp), "2031-01-02-a"
        pack = work / "pack"
        shutil.copytree(PACK, pack, ignore=shutil.ignore_patterns("__pycache__", "figures", "results"))
        good = exporter.export(work / session, records)
        # A run of fast data over Bluetooth may be in runs/ as well (bench day 8: 50 rows a second, source "fast"). pack.py's index() leaves it out, as it
        # leaves out the slow ones; R8 counted every line of the index as a run from USB and failed on such a pack (BD8-LOG). One is put into the copy here.
        fast = next(((index, row) for index in sorted(PACK.glob("incoming/*/runs/index.csv")) for row in index.read_text("utf-8").splitlines()[1:] if row.split(",")[-2] == "fast"), None)
        if fast is not None:
            name = fast[1].split(",")[0]
            shutil.copyfile(fast[0].parent / f"{name}.csv.gz", pack / "runs" / f"{name}.csv.gz")
            with open(pack / "runs" / "index.csv", "a", encoding="utf-8", newline="\n") as f:
                f.write(fast[1] + "\n")
        before = contents(pack)

        cases = spoiled(session)
        for n, (what, spoil, words) in enumerate(cases):
            bad = work / f"bad{n}" / session
            shutil.copytree(good, bad)
            spoil(bad)
            refused(lambda bad=bad: imp.write(imp.read_export(bad, True), pack), words, what)
        refused(lambda: imp.read_export(good), "simulated robot", "a simulated robot's recording")
        command = [sys.executable, str(PACK / "prep" / "import_session.py"), str(good)]
        real = contents(PACK)
        for extra in ([], ["--allow-demo"]):
            done = subprocess.run([*command, *extra], capture_output=True, text=True)
            ok(done.returncode == 1 and "refused" in done.stdout, f"the real pack took a simulated robot's recording {extra}")
        ok(contents(PACK) == real and contents(pack) == before, "a refused export left something in a pack")

        done = subprocess.run([*command, "--allow-demo", "--out", str(pack)], capture_output=True, text=True)
        ok(done.returncode == 0 and "4 runs" in done.stdout, f"the good export: {done.stdout}{done.stderr}")
        after = contents(pack)
        ok(all(after[k] == v for k, v in before.items() if k != "runs/index.csv"), "the import changed older runs")
        ok(after["runs/index.csv"].startswith(before["runs/index.csv"]), "the import changed older lines of the index")
        for n, rec in enumerate(records):  # every step of the simulation, once, and nothing that is not from it
            rows = list(csv.DictReader(gzip.decompress(after[f"runs/{session}-{n:02d}.csv.gz"]).decode().splitlines()))
            first = next(k for k, c in enumerate(rec.cmd) if any(c))
            on = [r for r in rows if float(r["t"]) >= 0]
            # the event "start taken" goes out in the first step with a motor command, instead of that step's telemetry: t = 0 may be the second
            off = min(sum(1 for r, c in zip(on, rec.cmd[first + late:]) if tuple(int(r[k]) for k in ("pwm_a", "pwm_b", "pwm_c")) != c) for late in (0, 1))
            ok(len(rows) > 900 and off <= 12 + n * 4, f"run {n}: {off} of {len(on)} rows are not those of the simulation (one a second may repeat)")
        again = imp.write(imp.read_export(good, True), pack)
        ok("nothing changed" in again[0] and contents(pack) == after, "the same export a second time")
        filled = exporter.export(work / "filled" / session, records, fill=True)
        ok("nothing changed" in imp.write(imp.read_export(filled, True), pack)[0], "an export that fills the gaps gives other rows")
        other = exporter.export(work / "other" / session, records[:1])
        refused(lambda: imp.write(imp.read_export(other, True), pack), "other contents", "another session of the same name")
        imp.write(imp.read_export(other, True), pack, replace=True)
        ok(f"runs/{session}-03.csv.gz" not in contents(pack), "--replace left a run of the old one")
        imp.write(imp.read_export(good, True), pack, replace=True)
        ok(contents(pack) == after, "--replace back")

        done = subprocess.run([sys.executable, "-c", "import pack; print(len(pack.index()), len(pack.index(every=True)), len(pack.held_out()), "
                               f"pack.run('{session}-03')['yaw'][0])"], cwd=pack / "scripts", capture_output=True, text=True)
        older = list(csv.DictReader(before["runs/index.csv"].decode().splitlines()))
        n, cabled = len(older), sum(r["source"] == "usb" for r in older)   # index() gives the runs from USB, index(every=True) all of them
        ok(fast is None or n == cabled + 1, f"the run of fast data is in the copy's index: {n} lines, {cabled} from USB")
        # of all runs of 5 s or more since the first 30, the second, sixth, tenth ... are held out; two of this session's are that long
        later = [r for r in older if r["run"] >= "2026-12-15" and r["source"] == "usb" and float(r["seconds_on"]) >= 5]
        held = 4 + len(range(1, len(later) + 2, 4))
        ok(done.stdout.split() == [str(cabled + 3), str(n + 4), str(held), "nan"], f"pack.py on the new runs: {done.stdout}{done.stderr[-300:]}")
        done = subprocess.run([sys.executable, "tables.py"], cwd=pack / "scripts", capture_output=True, text=True)
        text = (pack / "results" / "standing.md").read_text(encoding="utf-8") if done.returncode == 0 else done.stderr
        ok(f"| {session}-01 " in text and f"{session}-03" not in text, f"tables.py: {text[-300:]}")
        exe = host_tests.build(host_tests.find_compiler(), "replay_cli", host_tests.REPLAY, False)
        stopped = host_tests.r1_expected(host_tests.usb_runs(pack)[f"{session}-02"])
        ok(stopped is not None and stopped[0] == 4, f"the blocked wheel's run: {stopped}")
        ok(host_tests.replay(exe, pack, only=session) == 0, "R1 on the new runs")
    for line in FAILED:
        print(f"  FAIL {line}")
    print(f"{'FAIL' if FAILED else 'ok  '} R8: an exported session comes into the data pack, {len(cases) + 3} spoiled ones do not")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
