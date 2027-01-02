# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The algorithm's proof, one command. Nothing here touches a robot; it reads recordings, computes, compiles the firmware's C for this PC, and simulates.

    python scripts/verify_algorithm.py            # about 3 minutes on a desktop PC, well over 10 on a slow one (CI runs this one, on a fresh Linux machine)
    python scripts/verify_algorithm.py --quick    # without the fit and the simulated flights: under a minute
    python scripts/verify_algorithm.py --full     # also the simulated lab and the jagged seconds of three old versions: some minutes more

Each line is one claim of docs/ALGORITHM.md and says PASS or FAIL with the numbers it was judged by. What counts as a pass stands in this file, next to
the check, and was written before the check was run. Some checks are expected to fail and say so (KNOWN FAIL): the model does not give the size of the
jagged seconds of the flown versions (docs/ALGORITHM.md, objection 3), and some of the owner's bounds for 3.3.0 and 3.4.0 are not met to the letter (chapters 9 and 11; docs/firmware/history/F25-LOG.md). The exit status is 0 if nothing else failed.

Needs the tools of requirements-tools.txt (numpy, scipy, ziglang or another C compiler).
"""

from __future__ import annotations

import argparse
import importlib.util
import contextlib
import ctypes
import io
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "firmware"
sys.path[:0] = [str(ROOT / "algorithm"), str(FW / "scripts"), str(FW / "tests" / "model")]

import numpy as np  # noqa: E402

RESULTS: list[tuple[str, str, str]] = []


def say(verdict: str, name: str, detail: str) -> None:
    RESULTS.append((verdict, name, detail))
    print(f"{verdict:10s} {name}\n           {detail}", flush=True)


def check(name: str, passed: bool, detail: str, known: bool = False) -> bool:
    say("PASS" if passed else "KNOWN FAIL" if known else "FAIL", name, detail)
    return passed


def quiet(function, *args, **kwargs):
    """What a study prints is its own; here only its result counts."""
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


# ---------------------------------------------------------------------------------------------------------------------
def the_fit() -> None:
    """Claim: the model's numbers in algorithm/params.json are what the fit gives from the recordings of the data pack (flights 6 to 8, the fit's part).
    Pass: no number moves by more than 2 %."""
    import fit
    import model
    P, _ = quiet(fit.fit_all, say=lambda *a, **k: None)
    old = model.load()
    moved = {k: (round(old[k], 4), round(v, 4)) for k, v in P.items() if k in old and abs(v - old[k]) > 0.02 * max(abs(old[k]), 1e-9)}
    check("the model's numbers are what the recordings give (fitted again, here, now)", not moved,
          f"{len([k for k in P if k in old])} numbers fitted again; moved by more than 2 %: {moved or 'none'}")


def unseen() -> None:
    """Claim: the model predicts stretches of runs that no fit saw better than the model the project had (the data pack's), on every axis, 0.2 s and 0.5 s ahead.
    Pass: the median error is smaller on each of the six axes at both horizons (the owner's criterion, written down before the fit: docs/firmware/history/F23-LOG.md)."""
    import predict
    r = quiet(predict.table, "test", None, lambda *a, **k: None)
    better = r["better"]
    all_ = r["all"]
    rows = "; ".join(f"{axis} {all_[chr(116) + 'oday' + chr(39) + 's'][40][j]:.2f}>{all_['new'][40][j]:.2f} and {all_[chr(116) + 'oday' + chr(39) + 's'][100][j]:.2f}>{all_['new'][100][j]:.2f}"
                     for j, axis in enumerate(predict.AXES))
    check("it predicts flights it never saw better than the model before it, on every axis (flown data)", all(all(v) for v in better.values()),
          f"{all_['stretches']} stretches; median error, before>new, after 0.2 s and after 0.5 s: {rows}")
    per = []
    for name, g in r.items():
        if name in ("all", "better"):
            continue
        worse = [predict.AXES[j] + f" at {a / 200:.1f} s" for a in (40, 100) for j in range(6) if g["new"][a][j] >= g["today's"][a][j]]
        per.append(f"{name}: {g['stretches']} stretches, worse on {worse or 'nothing'}")
    say("INFO", "the same, flight by flight", "; ".join(per))


def gains() -> dict:
    """Claim: every number of firmware/core/control_alg_gains.h is computed from the model, none set by hand.
    Pass: the file is, byte for byte, what algorithm/generate.py writes now; and each integer in it, read from the C file itself, is the computed number
    to within one step of its own fixed-point scale."""
    import generate
    import law
    import model
    text, tables = generate.tables()
    header = generate.OUT.read_text(encoding="utf-8")
    check("the firmware's gains file is what the model gives (generated again, compared byte for byte)", header == text, f"{generate.OUT.name}: {len(header.splitlines())} lines")
    D, k = law.design_all(model.load()), law.constants(law.design_model(model.load()))
    want = {"ALG_P_M": D["pitch"]["M"], "ALG_P_A": D["pitch"]["Ao"], "ALG_P_B": D["pitch"]["Bo"][:, 0], "ALG_P_K": D["pitch"]["K"][0],
            "ALG_R_M": D["roll"]["M"], "ALG_R_A": D["roll"]["Ao"], "ALG_R_B": D["roll"]["Bo"].T, "ALG_R_K": D["roll"]["K"][0],
            "ALG_LEAN_PER_ACC": k["lean_per_acc"], "ALG_PWM_PER_SPEED": k["pwm_per_speed"], "ALG_PWM_PER_ACC": k["pwm_per_acc"], "ALG_FRICTION": k["friction"],
            "ALG_CURVE": k["curve"], "ALG_HUM": k["hum"]}
    shifts = {m.group(1): int(m.group(2)) for m in re.finditer(r"#define (ALG_\w+)_SH (\d+)", header)}
    count, worst, worst_name = 0, 0.0, ""
    for name, value in want.items():
        body = re.search(rf"\b{name}(?:\[\d+\])*\s*=\s*\{{(.*?)\}};", header, re.S)
        got = [int(x) for x in re.findall(r"-?\d+", body.group(1))] if body else [int(re.search(rf"#define {name} \(\(int32_t\)(-?\d+)\)", header).group(1))]
        flat = np.atleast_1d(np.asarray(value, float)).ravel()
        shift = shifts.get(name, shifts.get({"ALG_P_B": "ALG_P_A", "ALG_R_B": "ALG_R_A"}.get(name, name)))
        if len(got) != len(flat):
            check(f"{name}: as many numbers as the mathematics has", False, f"{len(got)} in the C file, {len(flat)} computed")
            continue
        steps = np.abs(np.array(got) - flat * 2.0 ** shift)
        count += len(got)
        if steps.max() > worst:
            worst, worst_name = float(steps.max()), name
    check("each number in the C file is the computed one (read from the file, compared one by one)", worst <= 0.5 + 1e-6,
          f"{count} numbers in {len(want)} tables; the largest difference is {worst:.2f} of a fixed-point step ({worst_name})")
    return D


def stability(D: dict) -> None:
    """Claims: the closed loop (model, delay, observer, feedback) is stable; it stays stable for robots whose numbers are up to 20 % from the model's, each
    its own way, with up to 10 ms more delay than measured; and it bears the command being much weaker or stronger than the model says.
    Pass: every pole of the nominal loop is inside the unit circle; none of 2,016 robots (2,000 drawn at random, the 16 corners of the box) is unstable with
    0, 1 or 2 ticks more delay while it stands, and with 0 or 1 tick more while it drives (the friction fed forward in full); the nominal loop bears 2 ticks
    or more; the command may be half as strong or twice as strong."""
    import law
    import model
    P = model.load()
    radius = {"front to back": law.spectral(law.loop(D["pitch"])), "front to back, standing": law.spectral(law.loop({**D["pitch"], "forward": {}})), "sideways": law.spectral(law.loop(D["roll"]))}
    check("every pole of the closed loop lies inside the unit circle (eigenvalues, with delay and observer)", max(radius.values()) < 1.0,
          "; ".join(f"{k}: largest {v:.4f}" for k, v in radius.items()))
    stand, drive = law.margins_standing(P, D["pitch"], D["roll"]), law.margins(P, D["pitch"], D["roll"])
    u = {"front to back, standing": stand["pitch"]["unstable"], "sideways": stand["roll"]["unstable"], "front to back, driving": drive["pitch"]["unstable"]}
    ok = all(u["front to back, standing"][e] == 0 and u["sideways"][e] == 0 for e in (0, 1, 2)) and all(u["front to back, driving"][e] == 0 for e in (0, 1))
    check("robots 20 % off stay stable, also with 5 and 10 ms more delay", ok,
          f"{stand['pitch']['robots']} robots; unstable with +0, +5, +10 ms: " + "; ".join(f"{k}: {v[0]}, {v[1]}, {v[2]}" for k, v in u.items())
          + " (driving with +10 ms is reported, not asked for)")
    bears = {}
    for name, d in (("front to back, standing", {**D["pitch"], "forward": {}}), ("front to back, driving", D["pitch"]), ("sideways", D["roll"])):
        extra = 0
        while extra < 12 and law.spectral(law.loop(d, extra_delay=extra + 1)) < 1.0:
            extra += 1
        bears[name] = extra
    check("the delay margin: the loop bears 10 ms or more beyond the measured delay", min(bears.values()) >= 2, "; ".join(f"{k}: {5 * v} ms more" for k, v in bears.items()))
    grid = law.speed_grid(P)
    check("the gains over the grid of speeds, -0.6 to 0.6 m/s: the same at every speed (the speed enters as a known push, fed forward)", max(grid["largest_relative_difference"].values()) < 1e-9,
          f"{len(grid['speeds'])} speeds; the largest difference from the gains at rest: " + ", ".join(f"{k} {v:.1e}" for k, v in grid["largest_relative_difference"].items()))
    gm = {"front to back": law.gain_margin(D["pitch"]), "sideways": law.gain_margin(D["roll"])}
    check("the gain margin: the command may be half or twice as strong as the model says", all(lo <= 0.5 and hi >= 2.0 for lo, hi in gm.values()),
          "; ".join(f"{k}: stable from {lo:.2f} to {hi:.2f} times" for k, (lo, hi) in gm.items()))
    # The one number on which the two models of this robot disagree by a factor of five: the drive's time constant (80 ms fitted, 15 ms before).
    rb = law.robust(P, D["pitch"])
    least, weak, strong = min(v["ticks"] for v in rb.values()), max(v["weaker"] for v in rb.values()), min(v["stronger"] for v in rb.values())
    check("the drive may answer in anything from 12 to 96 ms (the two models say 15 and 80): the law bears each, with 10 ms more delay too", least >= 2 and weak <= 0.6 and strong >= 1.6,
          f"{len(rb)} drives from {1000 * min(rb):.0f} to {1000 * max(rb):.0f} ms, standing: at the worst the loop bears {5 * least} ms more delay and a command {weak:.2f} to {strong:.2f} times as strong; "
          f"the law is computed for {1000 * law.design_model(P)['tau']:.0f} ms, their geometric middle")
    # The place's limit. Beyond it the law's steady command is K_x x limit / (1 + K_ua + K_u1), and that must beat the friction of a rolling wheel or the wheel creeps on.
    Pd, K = law.design_model(P), D["pitch"]["K"][0]
    rolling, most = Pd["fc"] * Pd["tau"] / Pd["kv"], law.place_most(P, K)
    brings = {name: abs(K[4]) * limit / (1.0 + K[3] + K[5]) for name, limit in (("computed", most), ("first", law.PLACE_BEFORE))}
    check("a wheel beyond the place's limit is brought back, also with 20 % more friction (the law's steady command there against a rolling wheel's friction)",
          brings["computed"] >= 1.2 * rolling, f"limit {most:.0f} counts ({100 * most * model.M:.1f} cm): the command settles at {brings['computed']:.0f} PWM, a rolling wheel takes {rolling:.0f}; "
          f"with the first limit of {law.PLACE_BEFORE:.0f} counts, typed by hand, it settled at {brings['first']:.0f} PWM and a simulated robot crept 1.5 m from its place")
    fitted = law.robust(P, law.finish_pitch(law.design_pitch(P)))
    say("INFO", "for comparison, a law computed for the fitted 80 ms alone", f"at the worst of the same drives it bears {5 * min(v['ticks'] for v in fitted.values())} ms more delay "
         f"and a command up to {min(v['stronger'] for v in fitted.values()):.2f} times as strong")


def reach() -> None:
    """Claims: front to back and sideways the wheels can take the robot anywhere (controllable). Round and sideways together they cannot: with a linear tyre
    at a constant speed one sum of heading, A + B and A - B never changes (rank 8 of 9, or 5 of 6 without the wheels' own lag), and it is the sum that
    docs/ALGORITHM.md derives by hand.
    Pass: Hautus's test finds no lost direction in the first two parts, exactly one in the third at each speed tried, and that one is the hand-derived sum
    to 1 part in 100,000."""
    import law
    import model
    P = model.load()
    lost = {}
    for name, names, column in (("front to back", law.PITCH, 0), ("sideways", law.ROLL, 1)):
        A, B = law.part(P, names, [column])
        n = len(names)
        lost[name] = sum(np.linalg.matrix_rank(np.hstack([A - s * np.eye(n), B]), tol=1e-9) < n for s in np.linalg.eigvals(A))
    check("front to back and sideways, each alone: every state can be reached (Hautus's rank test)", not any(lost.values()), "; ".join(f"{k}: {v} lost directions" for k, v in lost.items()))
    found, worst = [], 0.0
    for v in (0.1, 0.2, 0.3, 0.45, 0.57, -0.3):
        r = law.steerable(P, v / model.MPS, True)
        t = law.tie(P, v)
        found.append(f"{v:+.2f} m/s: rank {r['rank']} of {r['states']}, a degree of heading is {t['common_per_deg']:.2f} units of A + B")
        if len(r["lost"]) == 1:
            q = r["lost"][0]["q"]
            scale = q["c"] / t["common"]
            want = {"ps": t["heading"], "wps": 1.0, "c": t["common"], "wph": t["roll_rate"], "d": t["opposed"]}
            worst = max(worst, max(abs(q[k] / scale - x) / max(1e-9, abs(x)) for k, x in want.items()))
        else:
            worst = float("inf")
    check("sideways and round together: one sum can never be changed, and it is the one derived by hand", worst < 1e-5, "; ".join(found) + f"; largest difference from the hand formula {worst:.1e}")


def observer() -> None:
    """The law's two observers run over the flown black boxes that no fit saw (algorithm/observe.py)."""
    import observe
    s = quiet(observe.study, "test")
    p, r = s["pitch"], s["roll"]
    check("FLOWN: the observers follow the real robot: the next tick's angle is expected better than 'as the tick before'",
          p["innovation"][0] < p["as_before"][0] and r["innovation"][0] < r["as_before"][0],
          f"held-out black boxes, 200 readings a second; front to back ({p['boxes']} boxes): off by {p['innovation'][0]:.3f} deg against {p['as_before'][0]:.3f}; "
          f"sideways ({r['boxes']} boxes, standing): {r['innovation'][0]:.3f} against {r['as_before'][0]:.3f}")
    check("FLOWN: the observers' balance points are the ones the robot balanced at (the session's middle angle, which they never saw)",
          abs(p["zero"]) < 0.3 and abs(r["zero"]) < 0.3,
          f"front to back {p['zero']:+.2f} deg beside it (half of the boxes within {p['zero_half']:.2f}), sideways {r['zero']:+.2f} (within {r['zero_half']:.2f}); "
          f"a box of 3 s shows {p['zero_share']:.2f} and {r['zero_share']:.2f} of an error")
    check("FLOWN: the observer's friction has the sign of the motion in every box in which the wheel rolls", p["rolling_boxes"] > 0 and p["friction_right_sign"] == p["rolling_boxes"],
          f"{p['friction_right_sign']} of {p['rolling_boxes']} boxes")
    say("INFO", "... but not the size of the fit's", f"{p['friction']:.0f} PWM while rolling, the fit (mostly standing and starting) has {p['friction_fit']:.0f}: "
        "friction is less once the wheel rolls. The law feeds forward the observer's own figure of the drive, not the fitted number (docs/ALGORITHM.md, chapter 4)")


def c_against_mathematics(D: dict) -> None:
    """Claim: firmware/core/control_alg.c computes what the mathematics says (algorithm/law.py, class Reference), in integers.
    Pass: over 20,000 ticks of lively made-up sensor readings and plans, with a change from standing to driving and back, the
    drive's command differs by less than 2 PWM (of 6,048) and the acceleration asked of A - B by less than 2 units/s2 (of some thousand); the estimated
    balance points by less than 0.01 deg."""
    import host_tests
    import law
    import model
    out = FW / "build" / "verify"
    out.mkdir(parents=True, exist_ok=True)
    library = out / ("alg.dll" if os.name == "nt" else "alg.so")
    cc = host_tests.find_compiler()
    subprocess.run([*cc, "-std=c11", "-O1", "-shared", *(["-fPIC"] if os.name != "nt" else []), "-Icore", "core/control_alg.c", "-o", str(library)], cwd=FW, check=True)
    c = ctypes.CDLL(str(library))
    f = ctypes.c_float
    for name, n in (("alg_pitch", 7), ("alg_roll", 6)):
        getattr(c, name).argtypes, getattr(c, name).restype = [f] * n, f
    c.alg_pitch_applied.argtypes, c.alg_roll_applied.argtypes = [f], [f, f, f]
    for name in ("alg_pitch_zero", "alg_roll_zero", "alg_friction", "alg_friction_fed"):
        getattr(c, name).restype = f
    c.alg_pitch_jerk.argtypes, c.alg_pitch_jerk.restype = [f] * 4, f
    c.alg_init()
    c.alg_start()
    ref = law.Reference(model.load(), D)
    rng = np.random.default_rng(23)
    worst = {"drive": 0.0, "opposed": 0.0, "pitch zero": 0.0, "roll zero": 0.0, "friction": 0.0}
    big = {"drive": 0.0, "opposed": 0.0}
    th = om = v = ph = wph = d = 0.0
    plan = acc = place = 0.0
    k_curve = law.constants(model.load())["curve"]
    k_ride = law.ride(model.load())
    acc_was = jerk_was = 0.0
    for tick in range(20000):
        phase = (tick // 2000) % 3       # stands, drives forward, drives back
        want = (0.0, 20.0, -14.0)[phase]
        acc = float(np.clip((want - plan) * 2.0, -40, 40))
        plan += acc * model.DT
        th += 0.02 * (rng.normal(0, 2.0) - th) + rng.normal(0, 0.05)
        om = 0.9 * om + rng.normal(0, 1.5)
        v = plan + 0.9 * (v - plan) + rng.normal(0, 0.4)
        place = float(np.clip(place + (v - plan), -500, 500))
        ph += 0.02 * (rng.normal(0, 2.0) - ph) + rng.normal(0, 0.05)
        wph = 0.9 * wph + rng.normal(0, 3.0)
        d = 0.995 * d + rng.normal(0, 0.5)
        turn = 40.0 * np.sin(tick / 300.0) if phase else 0.0
        lean_ref = 0.02 * plan * turn / 10.0
        if tick >= 12000:                # 3.4.0, the set that rides: the lean is led by the plan's jerk, and is this robot's own for an acceleration (1.2 times the computed one from tick 16,000)
            jerk = float(np.clip((acc - acc_was) / model.DT, -600, 600))
            j, a, sn = (float(np.float32(x)) for x in (jerk, acc, np.clip((jerk - jerk_was) / model.DT, -20000, 20000)))
            leans = 1.0 if tick < 16000 else 1.2
            c.alg_pitch_jerk(j, a, sn, leans)
            ref.pitch_jerk(j, law.ride_more(a, sn, k_ride), leans)
            jerk_was = jerk
        acc_was = acc
        y = [np.float32(x) for x in (th + 0.8, om, v, plan, acc, place)]
        u_c, u_m = c.alg_pitch(*y, 6048.0), ref.pitch(*[float(x) for x in y], 6048.0)
        r = [np.float32(x) for x in (ph - 1.1, wph, d, lean_ref, 0.0)]
        a_c, a_m = c.alg_roll(*r, 6000.0), ref.roll(*[float(x) for x in r], 6000.0)
        worst["drive"], worst["opposed"] = max(worst["drive"], abs(u_c - u_m)), max(worst["opposed"], abs(a_c - a_m))
        big["drive"], big["opposed"] = max(big["drive"], abs(u_m)), max(big["opposed"], abs(a_m))
        applied = float(np.float32(u_m + rng.normal(0, 30.0)))          # what the motor got: the law's own, or another's
        c.alg_pitch_applied(applied)
        ref.pitch_applied(applied)
        acc_applied, speed, rate = float(np.float32(a_m + rng.normal(0, 20.0))), float(np.float32(v)), float(np.float32(turn))
        c.alg_roll_applied(acc_applied, speed, rate)
        ref.roll_applied(acc_applied, k_curve * speed * rate)
        worst["pitch zero"] = max(worst["pitch zero"], abs(c.alg_pitch_zero() - ref.xc[5]))
        worst["roll zero"] = max(worst["roll zero"], abs(c.alg_roll_zero() - ref.xrc[4]))
        worst["friction"] = max(worst["friction"], abs(c.alg_friction_fed() - ref.g))
    ok = worst["drive"] < 2.0 and worst["opposed"] < 2.0 and worst["pitch zero"] < 0.01 and worst["roll zero"] < 0.01
    check("the C code computes what the mathematics says, tick by tick (the chip's integers against floating point), set 5's led and learned lean among it", ok,
          f"20,000 ticks; largest difference: drive {worst['drive']:.3f} PWM (commands up to {big['drive']:.0f}), A - B {worst['opposed']:.3f} units/s2 (up to {big['opposed']:.0f}), "
          f"balance points {worst['pitch zero']:.4f} and {worst['roll zero']:.4f} deg, learned friction {worst['friction']:.3f} counts a tick per second")


def simulated(full: bool) -> None:
    """Claims (SIMULATED, not flown): with the firmware's C code in the loop, on 16 robots each 20 % off the new model, the algorithm (set 8, the set after switch-on; until 3.6.0 this part
    flew set 2, which left the firmware with 3.7.0) stands and
    drives without a fall and tips less front to back than the old law (set 1). On the model the project had before (the data pack's, whose drive answers in
    15 ms where the new one says 80) the algorithm tips faster than the old law, the old law takes the robot back (control.c: ALG_SHAKE_MOST), and nothing falls.
    Pass: no fall of the algorithm's 32 runs on the new model; a smaller median pitch rate than set 1 in standing. On the old model, with 64 robots, a known
    fail: about one short drive in ten falls under set 8, whether the guard waits for six half swings or for twelve (with 16 robots the check once passed).
    On the new model with play in its drive (model.with_play) the algorithm has fewer jagged seconds than the old law while standing and turning, and
    none of its 32 runs falls; --full: the same on the new model with a quick drive throughout (model.quick: the variant that gives the flown jagged
    seconds in full)."""
    import fly
    import fwcore
    import patterns
    library = str(fwcore.build(FW / "build" / "model-verify"))
    table = {k: v for k, v in patterns.SETS.items() if "set 1" in k or "set 8" in k}
    for kind in ("new", "play", "old", "quick") if full else ("new", "play", "old"):
        rows = fly.fly(table, library, kind, 64 if kind == "old" else 16)      # (the model before: 16 robots passed or failed by luck)
        by = {name: [r for r in rows if r["pattern"] == name] for name in table}
        alg = [r for name, rs in by.items() if "set 8" in name for r in rs]
        old = [r for name, rs in by.items() if "set 1" in name for r in rs]
        rate = {name: float(np.median([r["pitch_rate"] for r in rs if "pitch_rate" in r])) for name, rs in by.items() if "stand" in name}
        text = "; ".join(f"{name}: whole {sum(r['how'] == 'whole' for r in rs)} of {len(rs)}, fell {sum(r['fell'] for r in rs)}" for name, rs in by.items())
        stand = "; pitch rate standing: " + ", ".join(f"{'set 1' if 'set 1' in k else 'set 8'} {v:.1f} deg/s" for k, v in rate.items())
        trips = sum(1 for r in alg for t in r["told"] if t[1] == 25)
        if kind == "new":
            r1, r2 = [v for k, v in rate.items() if "set 1" in k][0], [v for k, v in rate.items() if "set 8" in k][0]
            far = max(r["ends_m"] for r in alg if "stand" in r["pattern"])        # (a drive that the guard interrupted is not made again: only the standing runs are judged by where they end)
            check("SIMULATED, the new model: the algorithm stands and drives without a fall, tips less than the old law and stays at its place", not any(r["fell"] for r in alg) and r2 < r1 and far < 0.3,
                  text + stand + f"; the old law took it back {trips} times; old law's falls: {sum(r['fell'] for r in old)}; standing and turning under the algorithm ends {100 * far:.0f} cm from its place at most")
        elif kind in ("play", "quick"):
            share = {("set 1" if "set 1" in k else "set 8"): 100.0 * sum(r.get("jagged", 0) for r in rs) / max(1, sum(r.get("stood", 0) for r in rs)) for k, rs in by.items() if "stand" in k}
            check("SIMULATED, the new model with play between motor and wheel (one count; the motor alone 15 ms): the algorithm has fewer jagged seconds than the old law, and nothing falls" if kind == "play" else
                  "SIMULATED, the new model with a quick drive throughout (15 ms: the variant that gives the flown jagged seconds in full): the algorithm has fewer of them than the old law, and nothing falls",
                  not any(r["fell"] for r in alg) and share["set 8"] < share["set 1"],
                  text + stand + f"; jagged standing seconds: set 1 {share['set 1']:.0f} %, set 8 {share['set 8']:.0f} %; the old law took it back {trips} times")
        else:
            check("SIMULATED, the model before (the pessimist's): the guard hands the robot back and nothing falls", not any(r["fell"] for r in alg),
                  text + stand + f"; the old law took it back {trips} times in {len(alg)} runs. On this model, whose drive answers in 15 ms where the flights say 150, about one of "
                  "set 8's short drives in ten falls, whether the guard waits for six half swings (6 of 64) or twelve (7 of 64); set 1 falls in none, and set 7, which flew flight 11's 43 minutes without a fall, in 11 of 64. docs/ALGORITHM.md, chapter 9; F29: one law for both drives", known=True)
    if not full:
        return
    got = {}
    for kind in ("new", "old", "play", "quick"):
        got[kind] = quiet(fly.jagged, kind, 16 if kind in ("new", "old") else 48, lambda *a, **k: None)
    flown = fly.FLOWN_JAGGED
    text = "; ".join(f"{v}: flown {flown[v]} %, new model {got['new'][v]['per_cent']:.0f} %, model before {got['old'][v]['per_cent']:.0f} %" for v in flown)
    order = lambda g: sorted(flown, key=lambda v: g[v]["per_cent"]) == sorted(flown, key=lambda v: flown[v])  # noqa: E731
    size = lambda g: all(0.5 * flown[v] <= g[v]["per_cent"] <= 2.0 * flown[v] for v in flown)  # noqa: E731
    check("SIMULATED against FLOWN: the model gives the jagged seconds of 2.9.4, 3.0.0 and 3.1.1 in the right order", order(got["new"]), text)
    check("... and in the right size (each within half to twice the flown share)", size(got["new"]), text + ". The new model is too calm, the one before too rough: docs/ALGORITHM.md, objection 3", known=True)
    closer = all(abs(got["play"][v]["per_cent"] - flown[v]) < abs(got["new"][v]["per_cent"] - flown[v]) for v in flown)
    check("... with play in its drive (no number fitted to this) the model comes closer to each of the three flown shares (48 robots a version)", closer,
          "; ".join(f"{v}: flown {flown[v]} %, with play {got['play'][v]['per_cent']:.0f} %, without {got['new'][v]['per_cent']:.0f} %" for v in flown)
          + f". The order is {'right' if order(got['play']) else 'not right (the two rough ones are a few points apart)'}; each within half to twice: {'yes' if size(got['play']) else 'no: about half of the roughness'}")
    # The same model with the drive at 15 ms throughout: what the fit of the recordings pays for it, and what it gives.
    import fit
    import model
    w = fit.windows("test")
    bal = fit._bal(w)
    cost = {name: float(np.sqrt((fit._drive_res(P, w, bal) ** 2).mean())) for name, P in (("fitted", model.load()), ("quick", model.quick()))}
    import predict
    unseen_quick = quiet(predict.table, "test", model.quick(), lambda *a, **k: None)["better"]
    check("... and the same model with its drive at 15 ms gives them in the right order and size (48 robots a version), and still predicts unseen flights better than the model before on every axis",
          order(got["quick"]) and size(got["quick"]) and all(all(v) for v in unseen_quick.values()),
          "; ".join(f"{v}: flown {flown[v]} %, quick drive {got['quick'][v]['per_cent']:.0f} %" for v in flown)
          + f". FLOWN, against it: the 200-a-second recordings no fit saw are followed to {cost['fitted']:.2f} counts a tick with the fitted 80 ms and to {cost['quick']:.2f} with 15 ms. "
          "No one time constant gives both: docs/ALGORITHM.md, chapter 3")


def the_edge() -> None:
    """Claims (mathematics, docs/ALGORITHM.md, chapter 6): how far the robot may lean and still be caught by ANY law is one number for each speed its wheels
    have left. Pass: the edge shrinks as A - B is used up and as the wheel rolls faster, on every robot; the weakest of 12 robots 20 % off keeps at least 0.03 deg for each
    unit of A - B that is free; ANS_RESERVE (14 counts a tick) catches at least 2.5 deg on the weakest at any speed it allows; and a reversal from 0.4 m/s
    to 0.08 m/s back within 0.6 s takes more lean than half the app's limit of 8 deg on the mean, which is why it is not promised."""
    sys.path.insert(0, str(ROOT / "algorithm" / "live"))
    import edge
    worst, shrinks, text = {}, True, []
    for kind in ("new", "play", "quick"):
        many = [edge.bench.robot(kind, i, 0.2)[0]["algo"] for i in range(1, 13)]
        side = np.array([[edge.edge(lambda q: edge.sideways(p, q, apart)) for apart in (0, 50, 100, 150)] for p in many])
        along = np.array([[edge.edge(lambda q: edge.along(p, q, speed)) for speed in (0, 15, 25, 38)] for p in many])
        shrinks = shrinks and bool((np.diff(side, axis=1) < 0).all() and (np.diff(along, axis=1) < 0).all())
        worst[kind] = side.min(0), along.min(0)
        text.append(f"{kind}: sideways with 200, 150, 100, 50 units free {', '.join(f'{x:.1f}' for x in side.min(0))} deg; front to back at 0, 0.20, 0.33, 0.51 m/s {', '.join(f'{x:.1f}' for x in along.min(0))} deg")
    least = min(float((s / np.array([200, 150, 100, 50])).min()) for s, _ in worst.values())
    check("the edge of falling with full power, no law at all: it shrinks with every unit of wheel speed that is used, sideways and front to back, on the weakest of 12 robots", shrinks and least >= 0.03, "; ".join(text))
    p = edge.bench.robot("play", 1, 0.0)[0]["algo"]
    mean = -p["c"] / p["w2"] * (0.4 + 0.08) / edge.m.MPS / 0.6
    check("turning back from 0.4 m/s to 0.08 m/s the other way within 0.6 s takes a mean lean of more than 4 deg, with the time to lean over and up again not yet counted", mean > 4.0, f"{mean:.1f} deg on the mean; the app ends a run at 8")


def the_fence(full: bool) -> None:
    """Claims (3.8.0; docs/firmware-spec/03-control.md, CT-64; docs/firmware/history/F29-LOG.md, sections 1, 7 and 8). The landing is told, and the firmware keeps the
    robot inside by itself: 18 ways to leave it (a sprint, the stick held, a limit run, to either side, behind, an arc, the link lost, a push at the edge, the
    stick again, a drive ordered again and again, the landing taken away; 3.9.0: arcs that wait, the attack's two), on two floors, under sets 9 and 10. Known fail, written down: a robot set down askew
    by 8 deg is outside in half the runs (the fence counts on 4 deg)."""
    sys.path[:0] = [str(ROOT / "algorithm" / "live")]
    import fence
    robots = 16 if full else 8
    os.environ["LIVE_BATTERY"] = "1"      # the world with the battery and the motor's flown top (bench.py reads it in every worker, which starts fresh)
    try:
        rows = quiet(fence.measure, ["play11", "play10"], [9, 10], robots, say=lambda *a, **k: None)   # (3.9.0: set 10 is the set after switch-on, set 9 the way back)
    finally:
        del os.environ["LIVE_BATTERY"]
    straight = [r for r in rows if "askew" not in r["name"]]
    out = [r for r in straight if r["over"] > 0.0]
    check("SIMULATED, the fence: set down straight, no robot is outside its landing in any of the ways to leave it, under sets 9 and 10 on two floors",
          not out, f"{len(straight)} flights, {robots} robots a case: {len(out)} outside" + (f", by {100 * max(r['over'] for r in out):.1f} cm at most ({out[0]['name']})" if out else "")
          + f"; the fence acted in {sum(r['fence'] > 0 for r in straight)}")
    four = [r for r in rows if "askew by 4" in r["name"]]
    check("SIMULATED, the fence: set down askew by 4 deg, at most 1 robot in 8 is outside, by less than 5 cm",
          sum(r["over"] > 0.0 for r in four) * 8 <= len(four) and max(r["over"] for r in four) < 0.05,
          f"{sum(r['over'] > 0.0 for r in four)} of {len(four)} outside; the one furthest out is {100 * max(r['over'] for r in four):+.1f} cm from the edge (+: outside)")
    eight = [r for r in rows if "askew by 8" in r["name"]]
    check("SIMULATED, the fence: set down askew by 8 deg no robot is outside", not any(r["over"] > 0.0 for r in eight),
          f"{sum(r['over'] > 0.0 for r in eight)} of {len(eight)} outside, by {100 * max(r['over'] for r in eight):.1f} cm at most: the fence counts on 4 deg, and the plan says \"set it down straight\"", known=True)


def silk_and_the_eight(full: bool) -> None:
    """Claims (3.9.0, set 10; docs/ALGORITHM.md, "3.9.0"; docs/firmware/history/F30-LOG.md; docs/firmware/history/FLIGHT-14-F30.md, section 1). Silk: standing calmly within
    6 cm of its mark the robot stays, so the command no longer jumps out of the calm: 3 pushes or fewer in 800 s of calm where set 9 has four times as many,
    jagged standing under 2 %. The endless eight: no fall, no robot outside the true landing. Flight 14's three runs, flown whole one after the other from
    lying cold with a sensor that warms, set down up to 4 deg askew: no robot is more than a hand's width outside. Known fails, written down: the eight does
    not fly 20 laps (none to two, four at most); the fence still speaks without need in a twelve minute run."""
    sys.path[:0] = [str(ROOT / "algorithm" / "live")]
    import eight
    import calm as pushes
    import whole
    robots = 16 if full else 8
    os.environ["LIVE_BATTERY"] = "1"
    try:
        calm = quiet(pushes.measure, ["play11"], [9, 10], robots, seconds=200.0, say=lambda *a, **k: None)
        figures = quiet(eight.measure, ["play11", "play10"], robots, radius=15, ahead=6, say=lambda *a, **k: None)
        day = quiet(whole.measure, ["play11"], [10], robots, runs=3, which="14", say=lambda *a, **k: None)
    finally:
        del os.environ["LIVE_BATTERY"]
    per = {h: 800.0 * sum(len(r["shoves"]) for r in calm if r["hold"] == h) / max(1.0, sum(r["calm"] for r in calm if r["hold"] == h)) for h in (9, 10)}
    jagged = {h: 100.0 * sum(r["jagged"] for r in calm if r["hold"] == h) / max(1.0, sum(r["stood"] for r in calm if r["hold"] == h)) for h in (9, 10)}
    check("SIMULATED, silk: under set 10 the command jumps out of the calm 3 times or fewer in 800 s, a quarter of set 9's or fewer, and jagged standing is under 2 %",
          per[10] <= 3.0 and 4.0 * per[10] <= per[9] and jagged[10] < 2.0 and not any(r["fell"] for r in calm if r["hold"] == 10),
          f"{robots} robots, 200 s each: pushes in 800 s of calm: set 9 {per[9]:.1f}, set 10 {per[10]:.1f} (flown, flight 13: 33 in 838 s); jagged {jagged[9]:.1f} and {jagged[10]:.1f} %")
    laps = sorted(r["laps"] for r in figures)
    check("SIMULATED, the endless eight: no robot falls and none is outside the true landing",
          not any(r["fell"] for r in figures) and max(r["over"] for r in figures) <= 0.0,
          f"{len(figures)} robots, circles of 15 cm: laps {laps[0]} to {laps[-1]}, the middle {laps[len(laps) // 2]}; nearest to an edge {-max(r['over'] for r in figures):.0f} cm inside; "
          f"ended by itself {sum(r['ended'] == 'ended by itself' for r in figures)}, the fence {sum(r['ended'] == 'the fence' for r in figures)}")
    own = sum(r["ended"] == "ended by itself" for r in figures)
    check("SIMULATED, the endless eight tells its laps and ends itself: the middle robot flies a lap or more, and 3 in 8 or more end the figure by themselves, upright at the crossing",
          laps[len(laps) // 2] >= 1 and 8 * own >= 3 * len(figures),
          f"{len(figures)} robots: the middle one {laps[len(laps) // 2]} laps (the robot's own count, note 36); ended by itself {own}, its wheels spent "
          f"{sum(r['ended'] == 'its wheels spent' for r in figures)}, the fence {sum(r['ended'] == 'the fence' for r in figures)}. Three fresh sets of 16: 14, 10 and 12 by themselves")
    check("SIMULATED, the owner's goal: 20 laps of the endless eight on end in 9 of 10 robots", laps[len(laps) // 10] >= 20,
          f"laps {laps[0]} to {laps[-1]}: at 0.33 m/s a degree of circle costs 0.7 units of A + B in the model, a circle more than the wheels have, and the tyre's pull winds 18 a lap. "
          "Flown at 0.4 m/s a degree cost 0.20 and 0.28: flight 14 measures it. docs/ALGORITHM.md, 3.9.0, 4", known=True)
    check("SIMULATED, flight 14's three runs flown whole, one after the other, set down up to 4 deg askew: no robot is more than 10 cm outside the true landing",
          max(r["over"] for r in day) <= 0.10,
          f"{len(day)} runs of up to 12 minutes: outside {sum(r['over'] > 0 for r in day)}, the furthest {100 * max(r['over'] for r in day):+.0f} cm from the edge (+: outside); "
          f"falls and stops {sum(r['fell'] + r['stops'] for r in day)}; the fence spoke {sum(r['fences'] for r in day)} times")
    check("SIMULATED, the owner's goal: no false fence in a 12 minute run", sum(r["false"] for r in day) == 0,
          f"{sum(r['false'] for r in day)} times in {len(day)} runs the fence spoke more than 25 cm inside the true landing and 0.6 s of its speed more: in the eights, whose disc it judges with its doubt, and in arcs that "
          "wait, which it judges as if they rolled on. docs/firmware/history/F30-LOG.md, sections 2 and 8", known=True)


def lean_and_spin(full: bool) -> None:
    """Claims (3.8.0, set 9; docs/firmware/history/FLIGHT-13.md, section 1; docs/firmware/history/F29-LOG.md). Flight 13's blocks, flown with the landing told as the app sends
    them: from 0.25 m/s the robot leans 13 deg and more; a circle told to lean 12 deg leans 11 and more, either way; no robot leaves the true landing in any
    block. Known fail, written down: ten circles on end do not fit the landing: the fence ends the rounds before the third."""
    sys.path[:0] = [str(ROOT / "algorithm" / "live")]
    import day13
    robots = 16 if full else 8
    only = ["lean from 0.25 m/s, 14", "12 deg", "on end", "the slalom"]
    os.environ["LIVE_BATTERY"] = "1"
    try:
        rows = quiet(day13.measure, ["play11", "play10"], robots, only, say=lambda *a, **k: None)
    finally:
        del os.environ["LIVE_BATTERY"]

    def middle(name: str) -> float:
        got = [r["got"] for r in rows if r["name"] == name and r["whole"]]
        return float(np.median(got)) if got else 0.0

    check("SIMULATED, flight 13's blocks with the landing told: no robot is outside the true landing", not any(r["over"] > 0.0 for r in rows),
          f"{len(rows)} flights; the fence acted in {sum(r['fence'] for r in rows)}")
    lean = middle("lean from 0.25 m/s, 14 deg")
    check("SIMULATED, set 9, the lean by the speed that is left: told 14 deg from 0.25 m/s, the middle robot leans 12.5 deg or more", lean >= 12.5,
          f"{lean:.1f} deg; whole {sum(r['whole'] for r in rows if r['name'] == 'lean from 0.25 m/s, 14 deg')} of {2 * robots}")
    left, right = middle("circle to the left, 12 deg"), middle("circle to the right, 12 deg")
    check("SIMULATED, set 9, the lean sideways: a circle told to lean 12 deg leans 11 deg or more in the middle robot, to the left and to the right", left >= 11.0 and right >= 11.0,
          f"to the left {left:.1f} deg (whole {sum(r['whole'] for r in rows if r['name'] == 'circle to the left, 12 deg')} of {2 * robots}), "
          f"to the right {right:.1f} deg (whole {sum(r['whole'] for r in rows if r['name'] == 'circle to the right, 12 deg')} of {2 * robots})")
    rounds = middle("circles on end")
    check("SIMULATED, set 9: ten circles on end are flown on the owner's landing", rounds >= 3240.0,
          f"{rounds:.0f} deg of 3,600 in the middle robot: the fence ends the rounds (a track 1.4 m long, and 0.45 % of all that was turned counted as doubt of the heading); "
          "without a fence 24 of 48 flew ten (F29-LOG, section 5)", known=True)


def catches() -> None:
    """Claims (the catch map; docs/ALGORITHM.md, chapter 9, "The catch map"). From which shove can ANY law still catch the robot? A linear program on flight 11's
    model, with the firmware's own stops as bounds (algorithm/catch.py), answers by speed, front to back and sideways; its table is algorithm/catch-map.json. The
    bound is real: a law that solves the program again every 10 ms, flown on the whole model with the belt's play, catches within 5 % of it front to back. What
    the firmware's sets catch (its own C code, algorithm/live/catch.py) is algorithm/live/catch-map.json. Both tables are made again here in spots. Known fail,
    written down: the owner's goal, set 8 catching from 80 % of what physics allows, is not met: 78 % front to back standing, less while it rolls and sideways."""
    import json
    sys.path[:0] = [str(ROOT / "algorithm" / "live")]
    import bench
    import build
    import catch as the_sets
    spec = importlib.util.spec_from_file_location("catch_physics", ROOT / "algorithm" / "catch.py")
    physics = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(physics)
    m = json.loads((ROOT / "algorithm" / "catch-map.json").read_text(encoding="utf-8"))
    sets = json.loads((ROOT / "algorithm" / "live" / "catch-map.json").read_text(encoding="utf-8"))
    P = physics.model.load(physics.PARAMS)
    stands = m["speeds"].index(0.0)
    again = {"front to back, standing": (physics.pitch_limit(("slow", 0.0, 1.0)), m["pitch"]["slow"][stands]),
             "front to back, rolling at 0.4 m/s": (physics.pitch_limit(("slow", 0.4, 1.0)), m["pitch"]["slow"][m["speeds"].index(0.4)]),
             "sideways, standing": (physics.roll_limit((0.0, 1.0, False)), m["roll"]["wheels, left"][0]),
             "sideways at 0.5 m/s, steering under the fall": (physics.roll_limit((0.5, 1.0, True)), m["roll"]["steer, left"][m["roll"]["speeds"].index(0.5)])}
    check("mathematics, the catch map: the largest shove that any law can catch (a linear program with the firmware's stops as bounds), made again in four spots, is the table's",
          all(abs(a - b) <= 2.0 for a, b in again.values()), "; ".join(f"{name}: {a:.0f} deg/s (the table: {b:.0f})" for name, (a, b) in again.items()))
    bound = m["pitch"]["slow"][stands]
    played = physics.model.with_play(P)
    inside, beyond = physics.pitch_flown(played, 0.0, 0.95 * bound), physics.pitch_flown(played, 0.0, 1.05 * bound)
    allowed = [float(np.interp(v, m["speeds"], m["pitch"]["slow"])) for v in m["flown"]["speeds"]]      # (the table has every 0.1 m/s, the flown limits every 0.25)
    check("SIMULATED, the bound is real: standing, a law that plans again every 10 ms on the whole model with the belt's play catches a shove of 95 % of the bound, and none of 105 %",
          inside["caught"] and not beyond["caught"] and min(q / a for q, a in zip(m["flown"]["pitch"], allowed) if a < 400.0) >= 0.95,
          f"the bound {bound:.0f} deg/s; at 105 % it ends by the {beyond['why'] or 'lean'} after {beyond['t']:.2f} s. The table's flown limits by speed: "
          + ", ".join(f"{v:+.2f} m/s {q:.0f} of {a:.0f}" for v, q, a in zip(m["flown"]["speeds"], m["flown"]["pitch"], allowed))
          + f"; sideways, standing, a law with two numbers {m['flown']['roll'][0]:.0f} of {m['roll']['wheels, left'][0]:.0f}")
    f = bench.Flight(str(build.build("verify-catch")), "play11", 0)      # (built here: the library must be of these sources)
    f.up(4.0, 8, 1, 3)
    f.run(600)
    kept = f.keep()
    row = next(r for r in sets["8"] if r["law"] == 0 and r["axis"] == "pitch" and r["side"] == 1)
    side = next(r for r in sets["8"] if r["law"] == 0 and r["axis"] == "roll" and r["side"] == 1)
    # (Made again from nothing and held loosely: with another compiler and another library of sines a catch at its limit may end otherwise than here.)
    seven = next(r["limit"] for r in sets["7"] if r["law"] == 0 and r["axis"] == "pitch" and r["side"] == 1)
    made = {"front to back": (the_sets.limit(f, kept, "pitch", 1), row["limit"]), "sideways": (the_sets.limit(f, kept, "roll", 1), side["limit"])}
    check("SIMULATED, the firmware's own code under set 8, standing, made again: the largest shove it catches is within a fifth of the table's, front to back and sideways, "
          "and front to back a quarter more than set 7's (SF-21 waits while the body falls off its plan)",
          all(abs(found - said) <= 0.2 * said for found, said in made.values()) and made["front to back"][0] >= 1.25 * seven,
          "; ".join(f"{name}: {found:.0f} deg/s (the table: {said:.0f})" for name, (found, said) in made.items()) + f"; set 7 front to back, the table: {seven:.0f}")
    def share(r: dict) -> float:
        if r["axis"] == "pitch":
            return r["limit"] / float(np.interp(r["speed"] * r["side"], m["speeds"], m["pitch"]["slow"]))
        return r["limit"] / float(np.interp(abs(r["speed"]), m["roll"]["speeds"], m["roll"]["steer, left"]))
    parts = {(axis, where): [share(r) for r in sets["8"] if r["axis"] == axis and (r["law"] == 0) == (where == "standing")] for axis in ("pitch", "roll") for where in ("standing", "rolling")}
    check("SIMULATED, the owner's goal: set 8 catches from at least 80 % of what physics allows, front to back and sideways, standing and rolling",
          all(min(v) >= 0.8 for v in parts.values()),
          "; ".join(f"{'front to back' if axis == 'pitch' else 'sideways'}, {where}: {100 * np.mean(v):.0f} % (the least {100 * min(v):.0f} %)" for (axis, where), v in parts.items())
          + ". What ends a catch earlier than physics would: front to back the 100 ticks SF-5 gives a wheel above 52 counts a tick (the law does not brake the wheel in time), and a hard shove against the roll "
            "is taken for a wall; sideways the wheels are asked for no more from 115 units on, and the law does not lean the body the other way to slow them. docs/ALGORITHM.md, chapter 9; F29", known=True)


def the_chip() -> None:
    """Claims: every set's longest tick stays under the 3.1 ms of the specification (2.9 until 3.7.0, 2.6 until 3.6.0) (docs/firmware/BUDGET.md, measured on the emulated chip; made again by
    firmware/scripts/budget.py), and the black box gives back what it was given: rates to 0.1 deg/s and the accelerations asked to 1 unit/s2 (tests/host/test_blackbox.c)."""
    import json
    b = json.loads((ROOT / "docs" / "firmware" / "figures" / "budget.json").read_text(encoding="utf-8"))
    ms = {hold: max(v for k, v in each.items() if k != "seed") * 2 / 72000 for hold, each in b["moves"].items()}
    check("the longest tick of every set of the hold is under 3.1 ms (2.9 until 3.7.0; the sets 1, 8, 9 and 10 with a landing told; set 10's drives have the endless eight among them)", max(ms.values()) < 3.1, "; ".join(f"set {hold} {v:.2f} ms" for hold, v in ms.items()) + " (docs/firmware/figures/budget.json)")
    r = subprocess.run([sys.executable, str(FW / "scripts" / "host_tests.py"), "--only", "blackbox"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    said = [line for line in r.stdout.splitlines() if "blackbox" in line or "H9" in line or "box" in line]
    check("the black box's 24 bytes a tick come back as they were given, with the three rates and both accelerations", r.returncode == 0, "; ".join(x.strip() for x in said[:3]) or r.stdout[-200:])


def played() -> None:
    """Claim: the drive has play between motor and wheel (docs/ALGORITHM.md, chapter 3): inside it the motor turns alone and quickly, beyond it it carries
    the robot. Its two numbers are not fitted here (model.PLAY: the firmware's own belief of the tight belt; model.TAU_MOTOR: the model before F23).
    Pass: in recordings no fit saw, the wheel's recorded speed follows its recorded command better with the play than without, in every session, and
    with the windows drawn again 1,000 times in at least 39 of 40; the model with the play still passes the test on unseen flights (unseen(), above); and
    the play inside the simulated robot (model.step1, model.step) is the same play, line by line."""
    import play
    r = quiet(play.against, "test")
    check("FLOWN: with play between motor and wheel (two numbers, neither fitted here) the recorded wheel follows its command better, in every session no fit saw",
          all(b < a for a, b in r["sessions"].values()) and r["gain"][1] > 0,
          f"{r['windows']} windows of 0.3 s at 200 rows a second; error {r['without']['all']:.3f} -> {r['with']['all']:.3f} counts a tick (standing {r['without']['standing']:.3f} -> {r['with']['standing']:.3f}, "
          f"rolling {r['without']['rolling']:.3f} -> {r['with']['rolling']:.3f}); by session: " + "; ".join(f"{s} {a:.3f} -> {b:.3f}" for s, (a, b) in r["sessions"].items())
          + f"; the gain {r['gain'][0]:.3f} is {r['gain'][1]:.3f} to {r['gain'][2]:.3f} in 19 of 20 redrawings. Small and sure")
    import model
    import predict
    t = quiet(predict.table, "test", model.with_play(), lambda *a, **k: None)
    check("FLOWN: with the play the model still predicts flights it never saw better than the model before, on every axis", all(all(v) for v in t["better"].values()),
          "median error after 0.2 s and 0.5 s: " + "; ".join(f"{axis} {t['all']['new'][40][j]:.2f} and {t['all']['new'][100][j]:.2f}" for j, axis in enumerate(predict.AXES))
          + ". At 50 rows a second one count of play does not show: the figures are those of the model without it to a few parts in a hundred")
    d = play.same()
    check("the play in the simulated robot is the play held against the recordings (model.step1 and model.step against play.sim, tick by tick)", d < 1e-9, f"largest difference {d:.1e} counts a tick over 2 s of pushing, reversing, resting and creeping")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--quick", action="store_true", help="without the fit and the simulated flights")
    ap.add_argument("--full", action="store_true", help="also the simulated lab and the jagged seconds of three old versions")
    ap.add_argument("--part", choices=["1", "2", "3", "4"], help="one part alone, as CI runs the four side by side: 1 the model, the law, the observer, the C code, the old law against the algorithm; 2 the fence; 3 set 9 with the landing told, and the catch map; 4 set 10: silk, the endless eight, flight 14 whole")
    args = ap.parse_args()
    began = time.time()
    if args.part in (None, "1"):
        print("THE MODEL (flown data)")
        if not args.quick:
            the_fit()
        unseen()
        if not args.quick:
            played()
        print("THE LAW (mathematics)")
        D = gains()
        stability(D)
        reach()
        print("THE OBSERVER (flown data)")
        observer()
        print("THE FIRMWARE (C code on this PC)")
        c_against_mathematics(D)
        if not args.quick:
            print("THE ROBOT (simulated, never to be mistaken for flown)")
            simulated(args.full)
            print("THE EDGE AND THE CHIP (mathematics, and the emulated chip)")
            the_edge()
            the_chip()
            print("(Sets 2, 3, 4 and 6 left the firmware with 3.7.0. What this script proved of them until 3.6.0, the set that always answers, the set that rides against it and the arcs")
            print(" under the law, is in docs/firmware/history/F24-LOG.md, F25-LOG.md and F26-LOG.md; sets 5 and 7 are 3.6.0's tick for tick: algorithm/live/same.py)")
    if args.part in (None, "2") and not args.quick:
        print("THE FENCE (3.8.0, and 3.9.0's set 10: simulated)")
        the_fence(args.full)
        print("(Sets 5 and 7 left the firmware with 3.8.0. What this script proved of them, room to catch itself and set 8's lean against set 7, is in")
        print(" docs/firmware/history/F27-LOG.md and F28-LOG.md; set 8 is 3.7.0's tick for tick: algorithm/live/same.py)")
    if args.part in (None, "3") and not args.quick:
        print("LEAN AND SPIN (3.8.0, set 9 with the landing told: simulated; not flown)")
        lean_and_spin(args.full)
        print("THE CATCH MAP (mathematics and simulated: what any law could catch, and what set 8 does)")
        catches()
    if args.part in (None, "4") and not args.quick:
        print("SILK AND THE EIGHT (3.9.0, set 10: simulated; not flown)")
        silk_and_the_eight(args.full)
    failed = [r for r in RESULTS if r[0] == "FAIL"]
    known = [r for r in RESULTS if r[0] == "KNOWN FAIL"]
    print(f"\n{sum(r[0] == 'PASS' for r in RESULTS)} PASS, {len(failed)} FAIL, {len(known)} KNOWN FAIL (written down in docs/ALGORITHM.md){f', part {args.part} of 4' if args.part else ''}; {time.time() - began:.0f} s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
