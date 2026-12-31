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


def room(full: bool) -> None:
    """Claims (3.6.0, set 7; docs/ALGORITHM.md, chapter 9, "3.6.0"). The room to catch itself: a body that leans q deg and tips at r deg/s is caught only if the wheel
    can still gain dv = (w q + r)(1 + w tau) / c; the formula is the model's own equations, solved (algorithm/room.py integrates them and finds the least dv by
    bisection), the firmware's constants are that formula's, and the command goes beyond 6,000 only up to the owner's 7,000 of 7,200. Simulated with flight 10's
    numbers: set 5 falls in the slalom as on flight 10, set 7 does not; nine arcs in ten end within 4 deg. Which way is forward: lying on its side and turned, set 7
    counts the turn; after a run and a rest, with a gyro that warms by 4 deg in the run, six knocks and flight 10's two scales, it is within 5 deg in the middle robot after flight 11's
    run A. Known fails, written down: 9 robots in 10 within 5 deg; flight 10's longer run; the first run after switch-on; the slalom asked early and cut, 9 in 10."""
    import re
    sys.path.insert(0, str(ROOT / "algorithm" / "live"))
    import importlib.util

    import forward
    import turns
    spec = importlib.util.spec_from_file_location("room_law", ROOT / "algorithm" / "room.py")   # (the model's folder has a room.py of its own: the floor)
    law = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(law)
    r = law.check(say=lambda *a, **k: None)
    text = (FW / "core" / "control.c").read_text(encoding="utf-8")
    defs = (FW / "core" / "fw_defs.h").read_text(encoding="utf-8")
    have = {k: float(re.search(rf"#define\s+{k}\s+\(?([-0-9.]+)", text).group(1)) for k in ("ROOM_W", "ROOM_PER_FALL", "ROOM_RATE", "ROOM_LEAN", "ROOM_TIPS")}
    catch, limit = (int(re.search(rf"#define\s+{k}\s+(\d+)", defs).group(1)) for k in ("DRIVE_CMD_CATCH", "DRIVE_CMD_MAX"))
    per_fall, rate = (1 + r["w"] * r["tau"]) / r["c"], r["w"] / (1 + r["w"] * r["tau"])
    check("the room to catch itself: dv = (w q + r)(1 + w tau) / c is what the model's own equations give when they are integrated (eight falls, each within 3 %)",
          r["agree"] <= 0.03, f"largest difference {100 * r['agree']:.1f} %; w {r['w']:.2f} /s, c {r['c']:.2f} deg/s2 per count a tick per s, tau {1000 * r['tau']:.0f} ms; "
          f"4 deg and 15 deg/s need {r['dv']:.1f} counts a tick, {r['dv'] * 0.0133:.2f} m/s (the owner's sum: 0.22)")
    check("the firmware's constants are that law's (within 3 %), and the command goes beyond 6,000 only to the owner's 7,000 of 7,200",
          abs(have["ROOM_W"] - r["w"]) <= 0.03 * r["w"] and abs(have["ROOM_PER_FALL"] - per_fall) <= 0.03 * per_fall and abs(have["ROOM_RATE"] - rate) <= 0.03 * rate
          and (have["ROOM_LEAN"], have["ROOM_TIPS"]) == (4.0, 15.0) and (limit, catch) == (6000, 7000),
          f"control.c: w {have['ROOM_W']:g} ({r['w']:.2f}), counts a tick per deg/s of falling {have['ROOM_PER_FALL']:g} ({per_fall:.3f}), a plan's gain per count a tick of room "
          f"{have['ROOM_RATE']:g} /s ({rate:.2f}); DRIVE_CMD_MAX {limit}, DRIVE_CMD_CATCH {catch}")
    top = [(s, plan * 0.0133, was * 0.0133) for s, t6, t7, plan, was in r["rows"]]
    check("the planned top speed follows the room: top speed at 7,000 less the catch, for every strength of the drive (a low battery is a weak drive), never above SF-5's 0.56 m/s",
          all(plan <= (t7 - r["dv"]) + 1e-9 and plan <= 42.0 + 1e-9 for s, t6, t7, plan, was in r["rows"]),
          "; ".join(f"strength {s:.2f}: {plan:.2f} m/s (3.5.0: {was:.2f})" for s, plan, was in top))
    robots = 48 if full else 24
    names = ("the slalom", "the slalom with a push", "curves, 20 cm", "curves, 15 cm", "curves with a push")
    got = turns.measure(["play10", "play"], [5, 7], robots, say=lambda *a, **k: None)
    falls = {(kind, hold): sum(got[(kind, hold, name)]["fell"] for name in names) for kind in ("play10", "play") for hold in (5, 7)}
    runs = sum(got[("play10", 7, name)]["runs"] for name in names)
    check("SIMULATED with flight 10's numbers (the drive at 146 ms): set 5 falls in the slalom as it did on flight 10, set 7 falls in none of the slalom and the curves",
          falls[("play10", 5)] > 0 and falls[("play10", 7)] == 0 and falls[("play", 7)] == 0,
          f"{robots} robots, {runs} runs a set: set 5 fell {falls[('play10', 5)]} times (the slalom {got[('play10', 5, 'the slalom')]['fell']}, with a push {got[('play10', 5, 'the slalom with a push')]['fell']}), "
          f"set 7 {falls[('play10', 7)]}; on the model before, set 5 {falls[('play', 5)]}, set 7 {falls[('play', 7)]}")
    arcs = "; ".join(f"{kind}: " + ", ".join(f"{name} {got[(kind, 5, name)]['arcs']:.0f} -> {got[(kind, 7, name)]['arcs']:.0f}" for name in names) for kind in ("play10", "play"))
    check("SIMULATED, set 5 -> set 7: nine arcs in ten end within 4 deg in the slalom and the quarter curves, with the slow drive and with a push in every lap",
          all(got[(kind, 7, name)]["arcs"] >= 90.0 for kind in ("play10", "play") for name in names), f"arcs within 4 deg in 100; {arcs}")
    cut = {(kind, hold): got[(kind, hold, "the slalom, early and cut")]["cut"] for kind in ("play10", "play") for hold in (5, 7)}
    check("SIMULATED: the slalom asked before the law's speed and each arc cut by the next order: under set 7 the four arcs add up (their sum off by less than 4 deg in the middle; set 5: 40 or more)",
          all(cut[(kind, 7)][0] < 4.0 for kind in ("play10", "play")) and all(cut[(kind, 5)][0] > 20.0 for kind in ("play10", "play")),
          "; ".join(f"{kind}: set 5 off {cut[(kind, 5)][0]:.1f} deg, set 7 {cut[(kind, 7)][0]:.1f} (9 in 10 within {cut[(kind, 7)][1]:.1f})" for kind in ("play10", "play")))
    check("... the owner's goal there too: nine in ten within 4 deg", all(cut[(kind, 7)][2] >= 90.0 for kind in ("play10", "play")),
          "not met: " + ", ".join(f"{kind} {cut[(kind, 7)][2]:.0f} in 100" for kind in ("play10", "play")) + ". An arc that waited for its speed and was then cut has "
          "its rest made up after the next one; what is left when the drive ends is turned on the spot, and that end is what misses", known=True)
    h = forward.hands(say=lambda *a, **k: None)
    check("which way is forward, in the hands: lying on its side and turned by 50 deg about the vertical, set 7's heading counts the turn (set 5's sum loses it)",
          abs(h["set 7"][0] - h["set 7"][1]) <= 2.0 and abs(h["set 5"][0] - h["set 5"][1]) >= 20.0,
          "; ".join(f"{k}: turned {v[1]:+.0f} deg, the heading says {v[0]:+.1f}" for k, v in h.items()) + " (the firmware's own filter, a perfect sensor)")
    f5, f7 = (quiet(forward.simulated, "play", 32, hold, build="model-forward-run", flight=11, say=lambda *a, **k: None) for hold in (5, 7))   # (its own folder: the library above is still loaded here)
    check("SIMULATED: after flight 11's run A (seven and a half minutes, as far left as right), the second run of the day, with a gyro that warms by 4 deg in the run, six knocks and the "
          "two scales flight 10 was told, set 7 knows forward within 5 deg in the middle robot",
          f7["end"] <= 5.0 and f5["end"] > 20.0, f"32 robots, believed against true heading at the end: set 5 {f5['end']:.1f} deg off (9 in 10 within {f5['end9']:.1f}), set 7 {f7['end']:.1f} ({f7['end9']:.1f}; "
          f"worst {f7['worst']:.1f}; within 5 deg {f7['within5']} of 32)")
    more = [quiet(forward.simulated, "play", 32, 7, build="model-forward-run", say=lambda *a, **k: None),
            quiet(forward.simulated, "play", 32, 7, rests=0, build="model-forward-run", flight=11, say=lambda *a, **k: None)] if full else None
    check("... the owner's goal: within 5 deg after 12 minutes, for nine robots in ten, and in the first run after switch-on as well",
          f7["end9"] <= 5.0 and more is not None and more[0]["end"] <= 5.0 and more[1]["end"] <= 5.0,
          f"not met: 9 in 10 within {f7['end9']:.1f} deg; after flight 10's run A (nine and a half minutes, more to the left than to the right) "
          + (f"{more[0]['end']:.1f} deg off in the middle; in the first run after switch-on {more[1]['end']:.1f}" if more else "6.1 deg off in the middle (set 5: 69.5); in the first run after "
             "switch-on 42.9 (measured in F27; --full measures both again)")
          + ": the gyro's bias per degree of warmth is learnt from the rests, lying still with the motors off, and before the first run there is one rest. "
            "The simulated warming (4 deg in a run) is an assumption; flight 11's yardstick measures the real one", known=True)


def leans(full: bool) -> None:
    """Claims (3.7.0, set 8; docs/ALGORITHM.md, chapter 9, "3.7.0"). How long a lean can be held at all is a linear program on flight 10's model (algorithm/lean_lp.py),
    and it confirms the sum the owner was given. The rest is SIMULATED with the fitted drive of flights 10 and 11 (its play, 146 ms beyond it); not flown.
    Front to back the plan leans to its limit (12 deg) in every start, stop and reversal, and the guard judges the body against what the plan asks: the hard stop
    from 0.5 m/s stands within 0.9 s leaning 9 deg or more (the owner's goal); the long lean, from 0.6 m/s back to 0.45 m/s forward, is over at least 0.4 s sooner
    than under set 7; the guard hands the robot to the old law less than half as often as under set 7, with no more falls; standing is jagged in less than 3 seconds
    of 100 and the command jumps by less than 75 PWM from tick to tick. Sideways an arc leans into its circle: the eight and the circles lean 9.5 deg or more
    (set 7: 4 to 7), nine arcs in ten of the slalom and the curves still end within 4 deg. Known fail, written down: with flight 10's numbers set 8 falls more
    often in arcs than set 7 (a start's overshoot with the slow drive)."""
    sys.path.insert(0, str(ROOT / "algorithm" / "live"))
    import build
    import lean
    import turns
    import workers
    import lean_lp
    flown = lean_lp.model.load("params-flight10.json")
    said = {8.6: 1.0, 12.3: 0.6, 17.6: 0.3, 23.8: 0.0}
    held = lean_lp.table(flown, 0.64 / lean_lp.COUNT, asks=flown["kv"] * 7000.0)
    check("mathematics, how long a lean can be held by any law: a linear program on flight 10's model, the wheel within 0.64 m/s and the command within 7,000 PWM, "
          "confirms the sum the owner was given (8.6 deg for 1.0 s, 12.3 for 0.6 s, 17.6 for 0.3 s, 23.8 for a moment) within 0.15 s",
          all(abs(lp - said[q]) <= 0.15 for q, lp, _ in held),
          "; ".join(f"{q:.1f} deg: {lp:.2f} s (said {said[q]:.1f}; by one line of algebra {alg:.2f})" for q, lp, alg in held)
          + ". Upright and still before and after, the lean held without a break; the price is the wheel's speed: (w2 / c) q a second, and w q (1 + w tau) / c to tip in and as much to tip out")
    robots = 48 if full else 24
    library = str(build.build("verify"))
    with workers.Pool() as pool:
        m = {(kind, hold): lean.measure(library, kind, hold, robots, pool=pool) for kind in ("play10", "play11") for hold in (7, 8)}
    mid = lambda kind, hold, part, key: float(np.median([r[key] for r in m[(kind, hold)][part]["whole"]]))  # noqa: E731
    worlds = ("play10", "play11")
    stop = {k: (mid(k[0], k[1], "stop", "s"), mid(k[0], k[1], "stop", "lean")) for k in m}
    check("SIMULATED, set 8: the hard stop from 0.5 m/s stands within 0.9 s and leans 9 deg or more (the owner's goal), with the drive of flight 10 and of flight 11",
          all(stop[(kind, 8)][0] <= 0.9 and stop[(kind, 8)][1] >= 9.0 for kind in worlds),
          f"{robots} robots a world; " + "; ".join(f"{kind}: set 7 {stop[(kind, 7)][0]:.2f} s at {stop[(kind, 7)][1]:.1f} deg, set 8 {stop[(kind, 8)][0]:.2f} s at {stop[(kind, 8)][1]:.1f} deg" for kind in worlds))
    long = {k: (mid(k[0], k[1], "long", "s"), mid(k[0], k[1], "long", "lean"), mid(k[0], k[1], "long", "moves")) for k in m}
    check("SIMULATED, the long lean (rolling back at 0.6 m/s, one order: forward): set 8 is at 0.45 m/s forward at least 0.4 s sooner than set 7, in one lean",
          all(long[(kind, 8)][0] <= long[(kind, 7)][0] - 0.4 for kind in worlds),
          "; ".join(f"{kind}: set 7 {long[(kind, 7)][0]:.2f} s leaning {long[(kind, 7)][1]:.1f} deg, set 8 {long[(kind, 8)][0]:.2f} s leaning {long[(kind, 8)][1]:.1f} deg (moving {long[(kind, 8)][2]:.1f} deg meanwhile)"
                    for kind in worlds))
    fell = {hold: sum(m[(kind, hold)][part]["fell"] for kind in worlds for part in lean.PARTS) for hold in (7, 8)}
    back = {hold: sum(m[(kind, hold)]["took_back"] for kind in worlds) for hold in (7, 8)}
    runs = 2 * robots * len(lean.PARTS)
    # (One fall in 192 runs is chance: the sources of commit 550da98 gave 4 -> 1 on the PC they were written on and 0 -> 1 on GitHub's Linux, whose compiler and
    # sines differ in the last digit. So set 8 may fall in one run in a hundred where set 7 fell in none.)
    check("SIMULATED, the guard that judges the body against the plan: the old law takes the robot back less than half as often as under set 7, and set 8 falls no more often, "
          "or in no more than one run in a hundred",
          2 * back[8] < back[7] and fell[8] <= max(fell[7], runs // 100),
          f"{runs} runs a set (a leg, a hard stop, the long lean, standing): taken back {back[7]} -> {back[8]} times; fell {fell[7]} -> {fell[8]}")
    st = {k: m[k]["stands"]["whole"] for k in m}
    jag = {k: 100.0 * sum(r["jagged"] for r in v) / max(1, sum(r["seconds"] for r in v)) for k, v in st.items()}
    jump = {k: (float(np.median([r["jump"] for r in v])), float(np.median([r["jump_90"] for r in v]))) for k, v in st.items()}
    check("SIMULATED, standing under set 8: jagged in less than 3 seconds of 100 (the owner's goal), and the command jumps by less than 75 PWM from tick to tick (flown, 3.6.0: about 150)",
          all(jag[(kind, 8)] < 3.0 and jump[(kind, 8)][0] < 75.0 for kind in worlds),
          "; ".join(f"{kind}: jagged set 7 {jag[(kind, 7)]:.1f} %, set 8 {jag[(kind, 8)]:.1f} %; jumps set 7 {jump[(kind, 7)][0]:.0f} PWM a tick (1 tick in 10: {jump[(kind, 7)][1]:.0f}), set 8 {jump[(kind, 8)][0]:.0f} ({jump[(kind, 8)][1]:.0f})"
                    for kind in worlds) + ". The simulated drive hums less than the flown one: the flown figure is flight 12's to measure")
    got = turns.measure(list(worlds), [7, 8], robots, say=lambda *a, **k: None)
    names = ("the slalom", "the slalom with a push", "curves, 20 cm", "curves, 15 cm", "curves with a push")
    round_ = ("the eight", "circles")
    check("SIMULATED, sideways: under set 8 the eight and the circles lean 9.5 deg or more into their curve in the middle (set 7: 4 to 7)",
          all(got[(kind, 8, name)]["lean"] >= 9.5 for kind in worlds for name in round_),
          "; ".join(f"{kind}, {name}: set 7 {got[(kind, 7, name)]['lean']:.1f} deg, set 8 {got[(kind, 8, name)]['lean']:.1f} deg (turned {got[(kind, 8, name)]['turned']:.0f} of 360 deg in the middle)"
                    for kind in worlds for name in round_))
    check("SIMULATED, set 8: nine arcs in ten of the slalom and the quarter curves still end within 4 deg, also with a push in every lap",
          all(got[(kind, 8, name)]["arcs"] >= 90.0 for kind in worlds for name in names),
          "arcs within 4 deg in 100; " + "; ".join(f"{kind}: " + ", ".join(f"{name} {got[(kind, 7, name)]['arcs']:.0f} -> {got[(kind, 8, name)]['arcs']:.0f}" for name in names) for kind in worlds))
    every = (*names, "the slalom, early and cut", *round_)
    falls = {(kind, hold): sum(got[(kind, hold, name)]["fell"] for name in every) for kind in worlds for hold in (7, 8)}
    runs = sum(got[("play10", 8, name)]["runs"] for name in every)
    check("SIMULATED: in the slalom, the curves, the eight and the circles set 8 falls no more often than set 7, with the drive of flight 10 and of flight 11",
          all(falls[(kind, 8)] <= falls[(kind, 7)] for kind in worlds),
          f"{runs} runs a set and world: " + "; ".join(f"{kind}: set 7 fell {falls[(kind, 7)]} times, set 8 {falls[(kind, 8)]}" for kind in worlds)
          + ". (Before the guard waited for twelve half swings: 2 for 0 with flight 10's numbers, whose drive beyond its play answers in 146 ms: at a start the body falls into its lean before the "
            "wheel moves, the wheel overshoots to about twice its goal, and a swing front to back follows, under both sets; set 8 starts harder. One fall in 192 is no more than chance, and "
            "the claim is 'no more often'.) docs/ALGORITHM.md, chapter 9; docs/firmware/F28-LOG.md", known=True)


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
    """Claims: every set's longest tick stays under the 2.9 ms of the specification (2.6 until 3.6.0, 2.5 until 3.4.0) (docs/firmware/BUDGET.md, measured on the emulated chip; made again by
    firmware/scripts/budget.py), and the black box gives back what it was given: rates to 0.1 deg/s and the accelerations asked to 1 unit/s2 (tests/host/test_blackbox.c)."""
    import json
    b = json.loads((ROOT / "docs" / "firmware" / "figures" / "budget.json").read_text(encoding="utf-8"))
    ms = {hold: max(v for k, v in each.items() if k != "seed") * 2 / 72000 for hold, each in b["moves"].items()}
    check("the longest tick of every set of the hold is under 2.9 ms (2.6 until 3.6.0; 3.7.0 has the sets 1, 5, 7 and 8)", max(ms.values()) < 2.9, "; ".join(f"set {hold} {v:.2f} ms" for hold, v in ms.items()) + " (docs/firmware/figures/budget.json)")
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
    ap.add_argument("--part", choices=["1", "2", "3"], help="one part alone, as CI runs the three side by side: 1 the model, the law, the observer, the C code, the old law against the algorithm; 2 set 7 against set 5; 3 set 8 against set 7")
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
        print("ROOM TO CATCH ITSELF, FORWARD, THE LAW IN EVERY ARC (3.6.0, set 7 against set 5: mathematics and simulated; flown on flight 11, see its log)")
        room(args.full)
    if args.part in (None, "3") and not args.quick:
        print("THE LEAN (3.7.0, set 8 against set 7: simulated; not flown)")
        leans(args.full)
        print("THE CATCH MAP (mathematics and simulated: what any law could catch, and what set 8 does)")
        catches()
    failed = [r for r in RESULTS if r[0] == "FAIL"]
    known = [r for r in RESULTS if r[0] == "KNOWN FAIL"]
    print(f"\n{sum(r[0] == 'PASS' for r in RESULTS)} PASS, {len(failed)} FAIL, {len(known)} KNOWN FAIL (written down in docs/ALGORITHM.md){f', part {args.part} of 3' if args.part else ''}; {time.time() - began:.0f} s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
