# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""The algorithm's proof, one command. Nothing here touches a robot; it reads recordings, computes, compiles the firmware's C for this PC, and simulates.

    python scripts/verify_algorithm.py            # about 3 minutes on a desktop PC, well over 10 on a slow one (CI runs this one, on a fresh Linux machine)
    python scripts/verify_algorithm.py --quick    # without the fit and the simulated flights: under a minute
    python scripts/verify_algorithm.py --full     # also the simulated lab and the jagged seconds of three old versions: some minutes more

Each line is one claim of docs/ALGORITHM.md and says PASS or FAIL with the numbers it was judged by. What counts as a pass stands in this file, next to
the check, and was written before the check was run. Some checks are expected to fail and say so (KNOWN FAIL): the model does not give the size of the
jagged seconds of the flown versions (docs/ALGORITHM.md, objection 3), and some of the owner's bounds for 3.3.0 and 3.4.0 are not met to the letter (chapters 9 and 11; docs/firmware/F25-LOG.md). The exit status is 0 if nothing else failed.

Needs the tools of requirements-tools.txt (numpy, scipy, ziglang or another C compiler).
"""

from __future__ import annotations

import argparse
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
    Pass: the median error is smaller on each of the six axes at both horizons (the owner's criterion, written down before the fit: docs/firmware/F23-LOG.md)."""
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
    Pass: over 20,000 ticks of lively made-up sensor readings and plans, with a change from standing to driving and back and tuned numbers among them, the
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
    c.alg_tune.argtypes, c.alg_tune.restype = [ctypes.c_uint8, ctypes.c_uint8], ctypes.c_bool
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
        if tick == 6000:                 # the lab's numbers: 115, 85, 130 per cent
            for which, per_cent in ((0, 115), (1, 85), (2, 130)):
                c.alg_tune(which, per_cent)
                ref.tune[which] = per_cent / 100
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
    """Claims (SIMULATED, not flown): with the firmware's C code in the loop, on 16 robots each 20 % off the new model, the algorithm (set 2) stands and
    drives without a fall and tips less front to back than the old law (set 1). On the model the project had before (the data pack's, whose drive answers in
    15 ms where the new one says 80) the algorithm tips faster than the old law, the old law takes the robot back (control.c: ALG_SHAKE_MOST), and nothing falls.
    Pass: no fall of the algorithm's 32 runs on the new model; a smaller median pitch rate than set 1 in standing; no fall of its 32 on the old model.
    On the new model with play in its drive (model.with_play) the algorithm has fewer jagged seconds than the old law while standing and turning, and
    none of its 32 runs falls; --full: the same on the new model with a quick drive throughout (model.quick: the variant that gives the flown jagged
    seconds in full)."""
    import fly
    import fwcore
    import patterns
    library = str(fwcore.build(FW / "build" / "model-verify"))
    table = {k: v for k, v in patterns.SETS.items() if "set 1" in k or "set 2" in k}
    for kind in ("new", "play", "old", "quick") if full else ("new", "play", "old"):
        rows = fly.fly(table, library, kind, 16)
        by = {name: [r for r in rows if r["pattern"] == name] for name in table}
        alg = [r for name, rs in by.items() if "set 2" in name for r in rs]
        old = [r for name, rs in by.items() if "set 1" in name for r in rs]
        rate = {name: float(np.median([r["pitch_rate"] for r in rs if "pitch_rate" in r])) for name, rs in by.items() if "stand" in name}
        text = "; ".join(f"{name}: whole {sum(r['how'] == 'whole' for r in rs)} of {len(rs)}, fell {sum(r['fell'] for r in rs)}" for name, rs in by.items())
        stand = "; pitch rate standing: " + ", ".join(f"{'set 1' if 'set 1' in k else 'set 2'} {v:.1f} deg/s" for k, v in rate.items())
        trips = sum(1 for r in alg for t in r["told"] if t[1] == 25)
        if kind == "new":
            r1, r2 = [v for k, v in rate.items() if "set 1" in k][0], [v for k, v in rate.items() if "set 2" in k][0]
            far = max(r["ends_m"] for r in alg if "stand" in r["pattern"])        # (a drive that the guard interrupted is not made again: only the standing runs are judged by where they end)
            check("SIMULATED, the new model: the algorithm stands and drives without a fall, tips less than the old law and stays at its place", not any(r["fell"] for r in alg) and r2 < r1 and far < 0.3,
                  text + stand + f"; the old law took it back {trips} times; old law's falls: {sum(r['fell'] for r in old)}; standing and turning under the algorithm ends {100 * far:.0f} cm from its place at most")
        elif kind in ("play", "quick"):
            share = {("set 1" if "set 1" in k else "set 2"): 100.0 * sum(r.get("jagged", 0) for r in rs) / max(1, sum(r.get("stood", 0) for r in rs)) for k, rs in by.items() if "stand" in k}
            check("SIMULATED, the new model with play between motor and wheel (one count; the motor alone 15 ms): the algorithm has fewer jagged seconds than the old law, and nothing falls" if kind == "play" else
                  "SIMULATED, the new model with a quick drive throughout (15 ms: the variant that gives the flown jagged seconds in full): the algorithm has fewer of them than the old law, and nothing falls",
                  not any(r["fell"] for r in alg) and share["set 2"] < share["set 1"],
                  text + stand + f"; jagged standing seconds: set 1 {share['set 1']:.0f} %, set 2 {share['set 2']:.0f} %; the old law took it back {trips} times")
        else:
            check("SIMULATED, the model before (the pessimist's): the guard hands the robot back and nothing falls", not any(r["fell"] for r in alg),
                  text + stand + f"; the old law took it back {trips} times in {len(alg)} runs")
    if not full:
        return
    for kind in ("new", "old"):
        rows = fly.fly(patterns.LAB, library, kind, 16)
        pairs = [r for r in rows if "pairs" in r["pattern"]]
        won = [int(t[2]) for r in pairs for t in r["told"] if t[1] == 19]
        sure = [t[3] / 10 for r in pairs for t in r["told"] if t[1] == 27 and t[3] > 0]
        fell = sum(r["fell"] for r in rows)
        check(f"SIMULATED, the lab on the {kind} model: at most 10 falls in 100 (the owner's bound for lab runs)", fell <= 0.1 * len(rows),
              f"{len(rows)} lab runs, fell {fell}; the duel kept set 1 in {won.count(1)}, set 2 in {won.count(2)}, set 3 in {won.count(3)} of {len(pairs)}"
              + (f"; the winner's lead in units of its scatter: median {np.median(sure):.1f}, least {min(sure):.1f}" if sure else ""))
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


def answers(full: bool) -> None:
    """Claims (SIMULATED, not flown; the owner's order F24): the set that always answers (4) beside the algorithm of 3.2.0 (2): the same robots, the same ten random orders each
    (algorithm/live/response.py), and flight 9's day (day.py). His bounds were written before anything was built. Those it does not meet are KNOWN FAIL and stand in the log.
    Pass: at least 90 of 100 orders right on the fitted worlds, 60 on the model before; the motors act within 0.1 s in at least 95 % of the orders; a start that does not have to turn
    round first within 0.6 s in 9 of 10 and within 1.0 s in 97 of 100 (new, play); no more falls than set 2 in any world, in the orders or in the day (the day on the model before misses that, with 53 for 50 in 576 runs: KNOWN FAIL); forward held keeps at least 60 % of
    its best speed for 12 s where set 2 does not; it stands no rougher than set 2."""
    sys.path.insert(0, str(ROOT / "algorithm" / "live"))
    import bench
    import build
    import day
    import fly
    import fwcore
    import patterns
    import response
    library = str(build.build("verify"))
    kinds, robots = ("play", "new", "quick", "old") if full else ("play", "old"), 100
    asks = lambda t, k: float(t[k].split()[0])  # noqa: E731
    always, soon, falls, right, text = [], [], [], [], []
    for kind in kinds:
        t = {hold: response.table(response.measure(library, kind, hold, robots)) for hold in (2, 4)}
        right.append(t[4]["right"] >= (60 if kind == "old" else 90) and t[4]["right"] > t[2]["right"] and asks(t[4], "motors_01") >= 95)
        always.append(asks(t[4], "motors_01") >= 100 and asks(t[4], "drive_06") >= 90 and asks(t[4], "drive_10") >= 100)
        if kind in ("play", "new"):
            soon.append(asks(t[4], "forth_06") >= 90 and asks(t[4], "forth_10") >= 97)
        falls.append(t[4]["fell"] <= t[2]["fell"])
        text.append(f"{kind}: right {t[2]['right']:.0f} -> {t[4]['right']:.0f}, motors within 0.1 s {t[2]['motors_01']} -> {t[4]['motors_01']}, 0.08 m/s within 0.6 s {t[2]['drive_06']} -> {t[4]['drive_06']} and "
                    f"1.0 s {t[2]['drive_10']} -> {t[4]['drive_10']} (not turning round first: {t[4]['forth_06']}, {t[4]['forth_10']}), fell {t[2]['fell']} -> {t[4]['fell']}")
    what = f"{robots} robots, 10 random orders each, set 2 -> set 4. "
    check("SIMULATED, random orders: the set that always answers does more of them right than the algorithm of 3.2.0 and its motors act within 0.1 s in 95 of 100", all(right), what + "; ".join(text))
    check("SIMULATED: a start that has not to turn round first reaches 0.08 m/s within 0.6 s in 9 of 10 and within 1.0 s in 97 of 100", all(soon), "worlds new and play; the figures are in the line above")
    check("SIMULATED: no more robots fall in these orders than with set 2, in any world", all(falls), "the figures are in the line above")
    check("... the owner's bounds to the letter: the motors within 0.1 s always, every drive within 0.6 s in 9 of 10 and 1.0 s at worst", all(always),
          "not met: gentle wind-ups of long turns act later than 0.1 s, and a robot that rolls the other way must stop first (the_edge(), above). docs/firmware/F24-LOG.md", known=True)
    kept = {}
    for hold in (2, 4):
        kept[hold] = []
        for number in range(1, 17):
            f = bench.Flight(library, "play", number)
            f.up(4.0, hold, 1, 3)
            f.stick(bench.FORWARD)
            v = np.convolve(f.run(2400)[:, bench.C["v"]], np.ones(100) / 100, mode="valid")
            kept[hold].append((float(v.max()), float(v[-1]) if len(v) > 2200 else 0.0))
    share = {hold: float(np.median([b / a for a, b in rows])) for hold, rows in kept.items()}
    check("SIMULATED: forward held for 12 s keeps at least 60 % of its best speed; with set 2 it sinks (its leash)", share[4] >= 0.6 > share[2],
          "; ".join(f"set {hold}: best {np.median([a for a, _ in rows]) * bench.M * 200:.2f} m/s, after 12 s {np.median([b for _, b in rows]) * bench.M * 200:.2f}" for hold, rows in kept.items()))
    model = str(fwcore.build(FW / "build" / "model-verify"))
    stands = {k: v for k, v in patterns.SETS.items() if "stand" in k and ("set 2" in k or "set 4" in k)}
    for kind in kinds:
        n, first = 48 if kind == "old" else 24 if full else 8, 9000      # (robots no number was chosen on)
        flown = fly.fly({**day.DAY, **stands}, model, kind, n, first=first)
        rate = {s: float(np.median([r["pitch_rate"] for r in flown if s in r["pattern"] and "stand" in r["pattern"]])) for s in ("set 2", "set 4")}
        rows = [r for r in flown if r["pattern"] in day.DAY]
        old = fly.fly({k: [{"hold": 2} if "hold" in x else x for x in v] for k, v in day.DAY.items() if k != "orders, set 2"}, model, kind, n, first=first)
        new = [r for r in rows if r["pattern"] != "orders, set 2"]
        fell, before = sum(r["fell"] for r in new), sum(r["fell"] for r in old)
        points = {k: 100 * sum(r["score"][0] for r in rs) / max(1, sum(r["score"][1] for r in rs)) for k, rs in (("set 4", new), ("set 2", old))}
        check(f"SIMULATED, flight 9's day, {'the ' + kind + ' model' if kind in ('new', 'old') else kind}: no more falls than with set 2 in the same runs, a higher score, and it stands no rougher",
              fell <= before and points["set 4"] > points["set 2"] and rate["set 4"] <= 1.1 * rate["set 2"],
              f"{len(new)} runs each: fell {before} -> {fell}; orders right {points['set 2']:.0f} -> {points['set 4']:.0f} of 100; standing {rate['set 2']:.1f} -> {rate['set 4']:.1f} deg/s"
              + ("; the pessimist's model, 53 for 50 falls over two groups of robots: docs/firmware/F24-LOG.md" if kind == "old" else ""), known=kind == "old")


def rides(full: bool) -> None:
    """The set that rides, 3.4.0 (the owner's order F25). His goals were written before anything was built: the leg of 1.46 m in 3.5 s, 0.5 m/s to standing in 0.5 s, no
    more than 5 cm past the place, arcs that end within 4 deg 9 times in 10, a slalom that scores 85 or more, the asked radius at once and within a quarter, falls at most
    3 in 100. Those it does not meet are KNOWN FAIL and stand in docs/firmware/F25-LOG.md. The judges are the model with play, with the numbers of flights 6 to 8 (play)
    and with flight 9's (play9). Set 4 is 3.3.0's behaviour, tick for tick (algorithm/live/same.py)."""
    sys.path.insert(0, str(ROOT / "algorithm" / "live"))
    import brake
    import build
    import day
    import fly
    import fwcore
    import workers
    library = str(build.build("verify-rides"))        # (its own copy: the one above is still loaded in this process, and a loaded library cannot be built again)
    n = 30 if full else 12
    with workers.Pool() as pool:
        got = {kind: {hold: brake.measure(library, kind, hold, n, pool=pool) for hold in (4, 5)} for kind in ("play", "play9")}
    text = "; ".join(f"{kind}: the leg {m[4]['leg_s']:.1f} -> {m[5]['leg_s']:.1f} s, from 0.5 m/s to standing {m[4]['stop_s']:.2f} -> {m[5]['stop_s']:.2f} s, {m[5]['past_9']:.1f} cm past its goal "
                     f"(9 in 10), fell {m[5]['fell']} of {m[5]['runs']}" for kind, m in got.items())
    check("SIMULATED: set 5 makes the leg of 1.46 m 1.5 s sooner than set 4 and stands from 0.5 m/s 0.15 s sooner, with at most one fall in these runs",
          all(m[4]["leg_s"] - m[5]["leg_s"] >= 1.5 and m[4]["stop_s"] - m[5]["stop_s"] >= 0.15 and m[5]["fell"] <= 1 for m in got.values()), f"{n} robots a judge; {text}")
    # (The 5 cm stood in the line above when it was first run, and failed there: 6.0 cm in 9 of 10 on one judge with 12 robots; 4.5 and 10.5 cm with 100. It is the owner's goal, so it stands here.)
    # F26 (the owner: "add to the proof the fastest leg and stop that the model allows (a linear program over lean, speed and acceleration) ... Show ours beside them;
    # these replace the goals of 3.5 s and 0.5 s"). Until then this line also asked for the leg in 3.5 s and 0.5 m/s to standing in 0.5 s, and was KNOWN FAIL for them too.
    check("... the owner's goal: 9 robots in 10 no more than 5 cm past their place", all(m[5]["past_9"] <= 5.0 for m in got.values()),
          "not met on one judge: " + ", ".join(f"{kind} {m[5]['past_9']:.1f} cm" for kind, m in got.items()) + "; the middle robot stops 2.4 cm past its place. docs/firmware/F25-LOG.md", known=True)
    import limit
    lim = limit.limits()
    stops = {kind: (float(np.median([x["stops"] for x in m[5]["legs"] if not x["over"]])), float(np.median([x["stops_from"] for x in m[5]["legs"] if not x["over"]]))) for kind, m in got.items()}
    check("by physics: within 9 deg of lean and 0.56 m/s no leg of 1.46 m from standing to standing takes less than 3.2 to 3.4 s, and no stop from 0.5 m/s to standing upright less than "
          "0.65 to 0.75 s (a linear program on the model's own equation, pitch'' = w2 pitch + c v')",
          3.2 <= lim["leg"]["s"] <= 3.4 and 0.65 <= lim["stop"]["s"] <= 0.75,
          f"the leg {lim['leg']['s']:.2f} s (the owner's own program: 3.35), the stop {lim['stop']['s']:.2f} s (0.73); without the motor's bound {lim['leg_no_motor']['s']:.2f} and {lim['stop_no_motor']['s']:.2f} s; "
          f"with 15 deg of lean {lim['leg_15']['s']:.2f} and {lim['stop_15']['s']:.2f} s; a degree of lean is {lim['per_degree']:.3f} m/s2")
    check("SIMULATED beside it: set 5 is no faster than the limit (or the limit is wrong), and takes at most half as long again for the leg",
          all(lim["leg"]["s"] <= m[5]["leg_s"] <= 1.5 * lim["leg"]["s"] and stops[kind][0] >= lim["stop"]["s"] for kind, m in got.items()),
          "; ".join(f"{kind}: the leg {m[5]['leg_s']:.2f} s for {lim['leg']['s']:.2f} ({100 * (m[5]['leg_s'] / lim['leg']['s'] - 1):.0f} % more); the whole stop at the leg's end, from {stops[kind][1]:.2f} m/s as the body begins "
                    f"to tip back until it stands within 1.5 deg, {stops[kind][0]:.2f} s for the {lim['stop']['s']:.2f} from 0.5 m/s ({100 * (stops[kind][0] / lim['stop']['s'] - 1):.0f} % more); the wheel itself first stands after "
                    f"{m[5]['stop_s']:.2f} s of an order to go back, with the body still leaning" for kind, m in got.items()))
    # Flight 10's order: the disturbance enters at the motor and the observer is not told of it (until then it was told, and the peak came out as 1.31); the friction found is fed
    # forward through the firmware's own 0.5 s. The owner's own figures, driving, at the motor / the gyro / the encoder, for a drive of 15, 34, 80 and 125 ms, and sideways at the motor:
    said = {"driving, drive of 15 ms": (1.97, 2.94, 2.41), "driving, drive of 34 ms": (1.49, 2.18, 2.59), "driving, drive of 80 ms": (1.44, 2.54, 3.07), "driving, drive of 125 ms": (1.55, 3.04, 3.78)}
    pk = limit.peaks()
    check("the sensitivity peak at the motor: a disturbance that comes in there, and of which the observer is not told, is made at most twice as large at any frequency, front to back with a "
          "drive of 15, 34, 80 or 125 ms and sideways", all(k["motor"][0] <= 2.0 for k in pk.values()), "; ".join(f"{name}: {k['motor'][0]:.2f} at {k['motor'][1]:.1f} Hz" for name, k in pk.items()))
    check("... and the owner's own calculation gives the same peaks, to 0.02: at the motor, the gyro and the encoder for the four drives, and 1.80 sideways",
          all(abs(pk[name][at][0] - x) <= 0.02 for name, row in said.items() for at, x in zip(("motor", "gyro", "encoder"), row)) and abs(pk["sideways"]["motor"][0] - 1.80) <= 0.02,
          "; ".join(f"{name}: " + " / ".join(f"{pk[name][at][0]:.2f}" for at in ("motor", "gyro", "encoder")) for name in said) + f"; sideways {pk['sideways']['motor'][0]:.2f}")
    check("... and no sensor's own loop, broken alone, more than twice (the angle, the gyro, the encoder)", all(k[at][0] <= 2.0 for k in pk.values() for at in ("angle", "gyro", "encoder")),
          "; ".join(f"{name}: " + ", ".join(f"{k[at][0]:.2f}" for at in ("angle", "gyro", "encoder")) for name, k in pk.items())
          + ". The angle's loop is within 2 everywhere; the gyro's and the encoder's are not: a reading that is wrong at 2 to 19 Hz is made up to 3.8 times larger, most with the slowest drive. The observer leans on "
          "each of them where the other two say little", known=True)
    model = str(fwcore.build(FW / "build" / "model-rides"))
    robots = 32 if full else 12
    met, tight, texts = [], [], []
    for kind in ("play", "play9"):
        flown = {hold: fly.fly({"the slalom": [*day.begin(2, 3, hold), *day.SLALOM, *day.SLALOM, *day.SLALOM, {"stand": 1}],
                                "tight curves": [*day.begin(2, 3, hold), *day.CURVES, *day.CURVES, {"stand": 1}]}, model, kind, robots, first=9000) for hold in (4, 5)}
        within = {hold: float(np.mean([abs(a["miss"]) <= 4.0 for r in rows for a in r["arc_ends"]])) for hold, rows in flown.items()}
        points = {hold: 100 * sum(r["score"][0] for r in rows if r["pattern"] == "the slalom") / max(1, sum(r["score"][1] for r in rows if r["pattern"] == "the slalom")) for hold, rows in flown.items()}
        radius = {hold: {cm: 100 * float(np.median([r["arcs"][k]["radius"] for r in rows if r["pattern"] == "tight curves" and len(r["arcs"]) == 4 for k in at])) for cm, at in ((20, (0, 2)), (15, (1, 3)))}
                  for hold, rows in flown.items()}
        fell = sum(r["fell"] for r in flown[5])
        met.append(within[5] >= 0.9 and within[5] > within[4] and points[5] >= 85 and points[5] > points[4] and fell <= 1)
        tight.append((abs(radius[5][20] - 20) <= 5.0, abs(radius[5][15] - 15) <= 3.75))
        texts.append(f"{kind}: arcs within 4 deg {100 * within[4]:.0f} -> {100 * within[5]:.0f} in 100, the slalom's score {points[4]:.0f} -> {points[5]:.0f}, asked 20 cm: {radius[4][20]:.0f} -> {radius[5][20]:.0f} cm, "
                     f"asked 15 cm: {radius[4][15]:.0f} -> {radius[5][15]:.0f} cm, fell {fell} of {len(flown[5])}")
    check("SIMULATED, set 4 -> set 5: nine arcs in ten of the slalom and the curves end within 4 deg (0.1 s after the robot says its turn is over), the slalom scores 85 or more, at most one fall",
          all(met), f"{robots} robots a judge; " + "; ".join(texts))
    check("SIMULATED: an asked radius of 20 cm is driven at once and within a quarter (the sets before kept 30)", all(t[0] for t in tight), "the figures are in the line above")
    check("... and one of 15 cm in a quarter circle", all(t[1] for t in tight), "not met: a quarter circle is over before the curve is that tight; a full circle asked at 15 cm is driven at 13 (docs/firmware/F25-LOG.md)", known=True)


def laws(full: bool) -> None:
    """Arcs under the law, 3.5.0's set 6 (the owner's order F26). Claims: the feedback is the regulator of everything the motors can reach, with the tie taken out
    and booked on A + B (algorithm/turn.py), so it never works against the one sum no command can change; and on the firmware itself, on both judges, set 6 ends
    nine arcs in ten within 4 deg, with a push too, where set 5 does not. His goals were written before anything was built; those it does not meet are KNOWN FAIL
    and stand in docs/firmware/F26-LOG.md."""
    sys.path.insert(0, str(ROOT / "algorithm" / "live"))
    import model
    import turn
    import turns
    P = model.load()
    worst = {"tie": 0.0, "column": 0.0, "second": 0.0, "first": 0.0}
    for d in turn.gains(P):
        n = d["Aa"].shape[0]
        worst["tie"] = max(worst["tie"], float(np.abs(d["l"] @ (d["Aa"] - np.eye(n))).max()), float(np.abs(d["l"] @ d["Ba"]).max()))
        worst["column"] = max(worst["column"], float(np.abs(d["K"][:, turn.I["c"]]).max()))
        worst["first"], worst["second"] = max(worst["first"], abs(float(d["poles"][-1]) - 1.0)), max(worst["second"], float(d["poles"][-2]))
    check("the tie: at every speed one combination of the sideways states is moved by no command (l'(A - I) = 0, l'B = 0), the feedback's column for A + B is zero, "
          "and the closed loop has that one pole at 1 and every other inside 0.999",
          worst["tie"] < 1e-8 and worst["column"] < 1e-8 and worst["first"] < 1e-8 and worst["second"] < 0.999,
          f"speeds {', '.join(f'{v:.2f}' for v in turn.SPEEDS)} m/s: the tie's rest {worst['tie']:.1e}, A + B's column {worst['column']:.1e}, the second pole at most {worst['second']:.4f}")
    robots = 32 if full else 12
    got = turns.measure(["play", "play9"], [5, 6], robots, say=lambda *a, **k: None)
    names = ("the slalom", "the slalom with a push", "curves, 20 cm", "curves, 15 cm", "curves with a push")
    text = "; ".join(f"{kind}: " + ", ".join(f"{name} {got[(kind, 5, name)]['arcs']:.0f} -> {got[(kind, 6, name)]['arcs']:.0f}" for name in names) for kind in ("play", "play9"))
    check("SIMULATED, set 5 -> set 6: nine arcs in ten end within 4 deg in the slalom and the quarter curves of 20 and 15 cm, also with a push in every lap, and the slalom scores 90 or more",
          all(got[(kind, 6, name)]["arcs"] >= 90.0 for kind in ("play", "play9") for name in names) and all(got[(kind, 6, "the slalom")]["score"] >= 90.0 for kind in ("play", "play9")),
          f"{robots} robots a judge, arcs within 4 deg in 100; {text}; the slalom's score " + ", ".join(f"{got[(kind, 5, 'the slalom')]['score']:.0f} -> {got[(kind, 6, 'the slalom')]['score']:.0f}" for kind in ("play", "play9")))
    falls = {hold: sum(got[(kind, hold, name)]["fell"] for kind in ("play", "play9") for name in (*names, "the eight", "circles")) for hold in (5, 6)}
    runs = sum(got[(kind, 6, name)]["runs"] for kind in ("play", "play9") for name in (*names, "the eight", "circles"))
    check("SIMULATED: in these figures set 6 falls at most 3 times in 100", 100.0 * falls[6] / runs <= 3.0, f"set 5 fell {falls[5]} and set 6 {falls[6]} times in {runs} runs")
    check("... the owner's goal for the eight: 85 points, or as much as the wheels allow",
          all(got[(kind, 6, "the eight")]["score"] >= 85.0 for kind in ("play", "play9")),
          "not met: " + ", ".join(f"{kind} {got[(kind, 5, 'the eight')]['score']:.0f} -> {got[(kind, 6, 'the eight')]['score']:.0f} points, a full circle turned {got[(kind, 5, 'the eight')]['turned']:.0f} -> "
                                  f"{got[(kind, 6, 'the eight')]['turned']:.0f} deg" for kind in ("play", "play9"))
          + ". A circle of 15 cm costs 260 to 400 units of A + B and the wheels have 110 to 160 from rest: set 6 cuts it before it begins, set 5 runs into its wheels. Starting wound to the far side "
            "is not built; and in flight 9's fast eight set 6 fell 5 times in 48 on one judge for set 5's 1, which is why set 5 is still the set after switch-on. docs/firmware/F26-LOG.md", known=True)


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


def the_chip() -> None:
    """Claims: every set's longest tick stays under the 2.6 ms of the specification (2.5 until 3.4.0) (docs/firmware/BUDGET.md, measured on the emulated chip; made again by
    firmware/scripts/budget.py), and the black box gives back what it was given: rates to 0.1 deg/s and the accelerations asked to 1 unit/s2 (tests/host/test_blackbox.c)."""
    import json
    b = json.loads((ROOT / "docs" / "firmware" / "figures" / "budget.json").read_text(encoding="utf-8"))
    ms = {hold: max(each.values()) * 2 / 72000 for hold, each in b["moves"].items()}
    check("the longest tick of every set of the hold is under 2.6 ms (2.5 until 3.4.0: 3.5.0 and 3.6.0 are built smaller so that sets 6 and 7 fit the slot)", max(ms.values()) < 2.6, "; ".join(f"set {hold} {v:.2f} ms" for hold, v in ms.items()) + " (docs/firmware/figures/budget.json)")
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
    ap.add_argument("--part", choices=["1", "2", "3"], help="one part alone, as CI runs the three side by side: 1 the model, the law, the observer, the C code and the sets up to 4; 2 sets 5 and 6; 3 set 7")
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
            print("THE SET THAT ALWAYS ANSWERS (mathematics, the chip, and simulated)")
            the_edge()
            the_chip()
            answers(args.full)
    if args.part in (None, "2") and not args.quick:
        print("THE SET THAT RIDES (3.4.0: simulated; flown on flight 10, see its log)")
        rides(args.full)
        print("ARCS UNDER THE LAW (3.5.0, set 6: simulated; flown on flight 10, see its log)")
        laws(args.full)
    if args.part in (None, "3") and not args.quick:
        print("ROOM TO CATCH ITSELF, FORWARD, THE LAW IN EVERY ARC (3.6.0, set 7: mathematics and simulated; not flown)")
        room(args.full)
    failed = [r for r in RESULTS if r[0] == "FAIL"]
    known = [r for r in RESULTS if r[0] == "KNOWN FAIL"]
    print(f"\n{sum(r[0] == 'PASS' for r in RESULTS)} PASS, {len(failed)} FAIL, {len(known)} KNOWN FAIL (written down in docs/ALGORITHM.md){f', part {args.part} of 3' if args.part else ''}; {time.time() - began:.0f} s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
