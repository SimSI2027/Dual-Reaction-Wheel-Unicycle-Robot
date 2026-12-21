# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Does the automatic fit find what is there? (data pack, scripts/refit.py)

    python firmware/scripts/test_refit.py        # some minutes

A made-up robot that is not the one of the data pack (other belt, other motors, other floor, another balance point) is recorded in the simulation: eight
runs of 30 s in which it stands, drives and turns. They are exported, imported into a copy of the data pack and fitted there, from that session on. The
fit must come near the numbers the robot was made with, describe the runs it has not seen better than the old model, and say so. Then that fit is the
model in use, the same robot is recorded again, and the fit to the new session must say "the same": nothing about the robot has changed.
"""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FW = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(FW / "tests" / "model"), str(FW / "tests" / "replay")]
import exporter  # noqa: E402
import numpy as np  # noqa: E402
import fwcore  # noqa: E402
import scenario  # noqa: E402
import world as worlds  # noqa: E402  (it also finds the data pack's model)
import dyn  # noqa: E402  isort: skip

# (name, the made-up robot's value as a factor of the nominal one, how near the fit must come)
# The slack, since F3: the body feels the drive through its springy train and no longer through the slack (dyn.sway), so the slack's size shows only
# in how the motor runs while it is free. That there is one shows clearly (the misfit nearly doubles without it); how big, hardly: between 4 and 17
# counts the misfit of these runs changes by 7 % (F3-LOG, step 4). It was asked within 15 % while the body felt the slack, then within half. Since the tyre
# (S23) the quick fit finds about half of it, every time (0.46 to 0.57 of it, 8 seeds), so half was a matter of chance: now within 65 %, which is the
# range that the runs can tell. **Do not take a slack from the quick fit into the model without another measurement.** (S23, CD-29)
OTHER = {"slack": (1.4, 0.65), "kv": (0.88, 0.08), "lag": (1.0, 0.5)}


def robot() -> dict:
    p = copy.deepcopy(worlds.parameters(0))
    for name, (factor, _) in OTHER.items():
        p["pitch"][name] *= factor
    p["side"]["fa"] = [p["side"]["fa"][0] * 0.85, *p["side"]["fa"][1:]]
    p["side"]["fb"] = [p["side"]["fb"][0] * 1.10, *p["side"]["fb"][1:]]
    p["side"]["kz"] *= 1.25
    p["place"].update(roll_balance=3.4, pitch_balance=1.1)
    # The wandering twist (sense.wander) that bench day 6 showed stays in. refit.py does not fit it, and with it the turn rate of the runs that judge is partly
    # chance. S25 left it out, because the verdict then took each error by itself; since F4 the verdict is one combined score with a band (Q59), which the
    # same robot stays inside with the wander as without it (0.96 to 1.00 and 0.95 to 1.03, six seeds each).
    return p


def runs(fw, p: dict, seed: int) -> list:
    out = []
    for n in range(8):
        way = 1 if n % 2 else -1
        scn = {"title": "to be fitted", "duration_s": 39.0, "robot": {}, "actions": [
            {"at": 6.0, "do": "start"}, {"at": 6.0, "do": "hold", "value": False}, {"at": 12.0, "do": "turn", "deg": 45 * way},
            {"at": 18.0, "do": "drive", "angle": 270 if n % 3 else 90, "for": 1.5}, {"at": 23.0, "do": "turn", "deg": -90 * way},
            {"at": 31.0, "do": "drive", "angle": 90 if n % 3 else 270, "for": 1.0}, {"at": 36.0, "do": "stop"}]}
        rec = scenario.play(fw, scn, params=copy.deepcopy(p), roll=p["place"]["roll_balance"], pitch=p["place"]["pitch_balance"], seed=seed + n, stop_after_run=2.5)
        out.append(rec)
    return out


def fitted(fw, where: Path, session: str, seed: int) -> tuple[dict, dict, dict, str]:
    """Records the made-up robot, imports that session into the copy of the pack and fits the model to it; the fit is the model in use then."""
    pack = where / "pack"
    folder = exporter.export(where / session, runs(fw, robot(), seed))
    for line in exporter.imp.write(exporter.imp.read_export(folder, allow_demo=True), pack):
        print(" ", line)
    out = where / f"fit-{session}"
    done = subprocess.run([sys.executable, "refit.py", "--out", str(out), "--since", session, "--quick"], cwd=pack / "scripts", capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(done.stdout + done.stderr)
    for name in ("params.json", "belt.json"):
        shutil.copyfile(out / name, pack / "model" / name)
    read = lambda name: json.loads((out / name).read_text(encoding="utf-8"))  # noqa: E731
    return read("params.json"), read("belt.json"), read("refit.json"), (out / "refit.md").read_text(encoding="utf-8")


def main() -> int:
    fw, failed = fwcore.Firmware(fwcore.build()), []
    with tempfile.TemporaryDirectory() as tmp:
        where, truth = Path(tmp), robot()
        shutil.copytree(exporter.PACK, where / "pack", ignore=shutil.ignore_patterns("__pycache__", "figures", "results"))
        params, drive, said, text = fitted(fw, where, "2031-01-02-a", 100)
        print(text)
        side, at = params["nominal"]["side"], params["nominal"]["place"]
        found = [(f"belt.{k}", drive["nominal"][k], truth["pitch"][k], near) for k, (_, near) in OTHER.items()]
        found += [(f"side.{w}, push", side[w][0], truth["side"][w][0], 0.06) for w in ("fa", "fb")]
        found += [("side.kz", side["kz"], truth["side"]["kz"], 0.12)]
        for name, is_, was, near in found:
            good = abs(is_ / was - 1) <= near
            failed += [] if good else [name]
            print(f"  {'ok  ' if good else 'FAIL'} {name}: {is_:.4g}, made with {was:.4g} (within {near:.0%})")
        # What a wheel does at 20 units, driven, braked and left alone. Brake strength and brake dead band can stand in for each other, and these runs
        # hold few hard brakings (nor do the real ones: 95 % are below 455), so the numbers themselves say little.
        for wheel in ("fa", "fb"):
            for what, commands, near in (("driven", (600, 1000, 2000, 3000), 0.05), ("braked", (-300, -500, -800, -1200), 0.25), ("switched off", (None,), 0.25)):
                off = []
                for u in commands:
                    is_, was = (float(dyn.fly_step(tuple(p[wheel]), np.float64(20.0), np.float64(u or 0), u is not None, 0.0025)[1]) for p in (side, truth["side"]))
                    off.append(abs(is_ / was - 1))
                failed += [] if max(off) <= near else [f"side.{wheel} {what}"]
                print(f"  {'ok  ' if max(off) <= near else 'FAIL'} side.{wheel}, {what}: acceleration at most {max(off):.0%} off (within {near:.0%})")
        for name, limit in (("roll_balance", 0.4), ("pitch_balance", 0.2)):
            good = abs(at[name] - truth["place"][name]) <= limit
            failed += [] if good else [name]
            print(f"  {'ok  ' if good else 'FAIL'} {name}: {at[name]:.2f}, made with {truth['place'][name]:.2f} (within {limit} deg)")
        if said["verdict"] != "better":
            failed.append(f"verdict on another robot: {said['verdict']} (score {said['score']})")
        _, _, said, text = fitted(fw, where, "2031-01-03-a", 200)
        print(text)
        if said["verdict"] != "the same":
            failed.append(f"says {said['verdict']} (score {said['score']}) although the robot is the same")
    print(f"{'FAIL ' + '; '.join(failed) if failed else 'ok  '} the automatic fit finds a made-up robot's numbers")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
