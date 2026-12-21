# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""From an exported recording to a tested plant model, in one command. PC only; nothing here talks to a robot.

    python firmware/scripts/new_recording.py <session folder> [<session folder> ...]
    python firmware/scripts/new_recording.py                 # no new recording: fit and test again with the runs that are in the pack
    ... --since 2026-12-20-a   fit only sessions from this one on (the robot was changed: belt tightened, another tyre)
    ... --quick                a coarser spread of the drive, minutes instead of half an hour
    ... --adopt                if everything passed and the new model is better, put it into the data pack

1. Import (data pack, prep/import_session.py): everything is checked, a spoiled export changes nothing.
2. The safety rules over the new runs (R1), the data pack's tables, and how well the model in use describes each session.
3. The plant model fitted again into firmware/build/refit/ (scripts/refit.py), judged on runs that no fit has seen.
4. The acceptance tests on that model: margins of the gains, the tests of 08-acceptance in closed loop, 200 made-up robots on both drives, 200 with a
   fault, ten minutes at a stretch. The model in use stays in use until --adopt.

The report is firmware/build/refit/report.md. Exit code 0: nothing failed. Commit what changed in docs/research/data-pack/ yourself, after a look at it.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import host_tests

FW = Path(__file__).resolve().parent.parent
PACK = host_tests.PACK
OUT = FW / "build" / "refit"
ACCEPTANCE = [  # as in .github/workflows/ci.yml
    ("Margins of the built-in gains, all plants", ["scripts/design_control.py", "--check"]),
    ("Acceptance tests in closed loop", ["tests/model/acceptance.py"]),
    ("200 robots, belt", ["scripts/monte_carlo.py", "--runs", "200", "--least", "0.985"]),
    ("200 robots, older drive (reported only: F3-LOG, CD-23)", ["scripts/monte_carlo.py", "--runs", "200", "--older-drive", "--least", "0"]),
    ("200 robots, one fault each", ["scripts/fault_campaign.py", "--runs", "200"]),
    ("8 robots, ten minutes", ["scripts/soak.py", "--runs", "8", "--minutes", "10"]),
]


def run(command: list[str], cwd: Path, **env: str) -> tuple[int, str]:
    done = subprocess.run([sys.executable, *command], cwd=cwd, env={**os.environ, "PYTHONIOENCODING": "utf-8", **env}, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    return done.returncode, (done.stdout + ("\n" + done.stderr if done.returncode else "")).strip()


def failures(text: str) -> list[str]:
    """The lines of the tests that failed, each with what it says below it."""
    out, inside = [], False
    for line in text.splitlines():
        if not line.startswith(" "):
            inside = line.startswith(("FAIL", "ERROR"))
        if inside:
            out.append(line)
    return out[:80]


def accept(model: Path) -> tuple[bool, list[str]]:
    """The acceptance tests with the plant model of that folder. Returns whether all passed, and the lines of the report."""
    good, lines = True, ["| Test | Result | Last line |", "|---|---|---|"]
    details = []
    for title, command in ACCEPTANCE:
        began = time.monotonic()
        code, text = run(command, FW, UNICYCLE_MODEL=str(model), FW_MODEL_BUILD="model-refit")
        good = good and code == 0
        last = text.splitlines()[-1][:160].replace("|", "/") if text else ""
        print(f"  {'ok  ' if code == 0 else 'FAIL'} {title} ({time.monotonic() - began:.0f} s)", flush=True)
        lines.append(f"| {title} | {'passed' if code == 0 else '**failed**'} | {last} |")
        if code:
            details += ["", f"### {title}", "", "```text", *(failures(text) or text.splitlines()[-40:]), "```"]
    return good, lines + details


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("export", type=Path, nargs="*", help="folders of exported sessions")
    ap.add_argument("--since", default="", help="the first session to fit")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--adopt", action="store_true", help="use the new model if it is better and everything passed")
    ap.add_argument("--replace", action="store_true", help="import a session again that is in the pack with other contents")
    args = ap.parse_args()
    importer, scripts, good = str(PACK / "prep" / "import_session.py"), PACK / "scripts", True
    report = ["# New recordings: import, model, acceptance", ""]

    # every export is looked at before the first one is written
    for extra in (["--check"], ["--replace"] if args.replace else []):
        for folder in args.export:
            code, text = run([importer, str(folder.resolve()), *extra], FW)
            print(f"{folder.name}: {text}", flush=True)
            if code:
                return 1
            if "--check" not in extra:
                report.append(f"- {folder.name}: {text.splitlines()[-1]}")

    exe = host_tests.build(host_tests.find_compiler(), "replay_cli", host_tests.REPLAY, False)
    for folder in args.export:
        failures = host_tests.replay(exe, only=folder.resolve().name)
        good = good and failures == 0
        report.append(f"- {folder.name}: safety rules over the new runs (R1): {'as expected' if not failures else f'**{failures} not as expected**'}")
    for script in ("tables.py", "model_check.py"):
        code, text = run([script], scripts)
        good = good and code == 0
        print(f"{'ok  ' if code == 0 else 'FAIL'} {script}", flush=True)
        if code:
            report += ["", f"{script} failed:", "```text", text[-1500:], "```"]
    code, text = run(["refit.py", "--check"], scripts)
    report += ["", text.replace("# How", "## How", 1), ""]

    shutil.rmtree(OUT, ignore_errors=True)
    print("fitting the model again ...", flush=True)
    code, text = run(["refit.py", "--out", str(OUT), *(["--since", args.since] if args.since else []), *(["--quick"] if args.quick else [])], scripts)
    better = False
    if code:
        good = False
        print("FAIL the fit:\n" + text[-800:])
        report += ["The fit failed:", "```text", text[-1500:], "```"]
    else:
        better = "**Verdict: better.**" in text
        report.append(text.replace("# The", "## The", 1))
        print(next(x for x in text.splitlines() if x.startswith("**Verdict")), flush=True)
        passed, lines = accept(OUT)
        good = good and passed
        report += ["", "## Acceptance tests on the new model", "", *lines]
    if args.adopt:
        if good and better:
            for name in ("params.json", "belt.json"):
                shutil.copyfile(OUT / name, PACK / "model" / name)
            shutil.copyfile(OUT / "refit.md", PACK / "results" / "refit.md")
            said = "The new model is in the data pack now. By hand: MODEL.md, the numbers of the plant in core/control.c, and the robots in rare_robots.py, which are others now."
        else:
            said = f"The model in use stays: {'the new one is not better' if good else 'something failed'}."
        report += ["", said]
        print(said)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
    print(f"{'ok  ' if good else 'FAIL'} report: firmware/build/refit/report.md")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
