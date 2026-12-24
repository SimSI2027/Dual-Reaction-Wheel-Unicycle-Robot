# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The quick suite: what decides before a flight (owner's order F7, 2026-12-23). At most 15 minutes on the owner's PC; nothing here touches a robot.

    python firmware/scripts/quick_suite.py [--no-app] [--runs 12]

It decides:   the firmware's host tests with the simulated balance and the replays (host_tests.py),
              that the programs for the chip link and fit (build_target.py),
              the app's tests (dotnet test), with the single write path and the stops among them,
              the toolkit's tests (pytest).
It informs:   motion.py, the laws of 2.3.0 on a few simulated robots: its figures are printed and never fail the suite.

The long campaigns (hundreds of robots, faults, ten minutes at a stretch) run every night in CI (.github/workflows/campaign.yml). They inform,
and block nothing. Steps that do not depend on each other run side by side; the exit status is 0 only if every deciding step passed.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
ROOT = FW.parent
LIMIT_MIN = 15.0


def steps(app: bool, runs: int) -> list[tuple[str, list[str], Path, bool, float]]:
    """(name, command, where, decides, minutes it may take). motion.py builds the simulated firmware in a folder of its own (FW_MODEL_BUILD, below):
    the host tests build theirs at the same time."""
    py = sys.executable
    found = [
        ("firmware: host tests, simulated balance, replays", [py, str(FW / "scripts" / "host_tests.py")], ROOT, True, 13.0),
        ("firmware: the chip's programs link and fit", [py, str(FW / "scripts" / "build_target.py")], ROOT, True, 3.0),
        ("motion of the laws aboard (informs)", [py, str(FW / "scripts" / "motion.py"), "--runs", str(runs)], ROOT, False, 6.0),
        ("toolkit: pytest", [py, "-m", "pytest", "-q", "toolkit"], ROOT, True, 6.0),
    ]
    if app and shutil.which("dotnet"):
        found.append(("app: dotnet test", ["dotnet", "test"], ROOT / "app", True, 10.0))
    elif app:
        print("SKIP the app's tests: no dotnet on this PC")
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--no-app", action="store_true", help="leave the app's tests out")
    ap.add_argument("--runs", type=int, default=12, help="simulated robots for motion.py")
    args = ap.parse_args()
    began = time.monotonic()
    running = []
    env = {**os.environ, "FW_MODEL_BUILD": "model-motion"}
    for name, command, where, decides, minutes in steps(not args.no_app, args.runs):
        log = (FW / "build" / "quick").resolve()
        log.mkdir(parents=True, exist_ok=True)
        out = open(log / (name.split(":")[0].replace(" ", "_") + f"_{len(running)}.txt"), "w", encoding="utf-8")  # closed below
        running.append((name, decides, minutes, out, time.monotonic(), subprocess.Popen(command, cwd=where, stdout=out, stderr=subprocess.STDOUT, env=env if "motion" in name else None)))
    failed = 0
    rows = []
    done: dict = {}
    while len(done) < len(running):                      # each step's own minutes: all are watched at once
        for name, _, minutes, _, since, process in running:
            if name in done:
                continue
            status = process.poll()
            if status is None and time.monotonic() - since > minutes * 60:
                process.kill()
                status = -1
            if status is not None:
                done[name] = (status, time.monotonic() - since)
        time.sleep(0.5)
    for name, decides, _, out, _, _ in running:
        status, took = done[name]
        out.close()
        text = Path(out.name).read_text(encoding="utf-8", errors="replace")
        good = status == 0
        failed += decides and not good
        rows.append((name, "ok" if good else ("too slow" if status == -1 else "FAILED") if decides else "see below", took))
        if not good or not decides:
            print(f"\n---- {name} ----\n" + "\n".join(text.splitlines()[-40:]))
    total = (time.monotonic() - began) / 60
    print("\n| Step | Result | Minutes |\n|---|---|---|")
    for name, result, took in rows:
        print(f"| {name} | {result} | {took / 60:.1f} |")
    late = total > LIMIT_MIN
    print(f"\nQUICK SUITE: {'FAILED' if failed else 'PASS'} in {total:.1f} minutes (the limit is {LIMIT_MIN:.0f}{'; OVER IT' if late else ''})")
    return 1 if failed or late else 0


if __name__ == "__main__":
    sys.exit(main())
