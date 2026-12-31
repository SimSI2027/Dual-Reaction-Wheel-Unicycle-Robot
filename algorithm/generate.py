# Copyright (c) 2026 ED. MIT licence, see LICENSE.
# SPDX-License-Identifier: MIT
"""Writes firmware/core/control_alg_gains.h: every number of the law, computed from algorithm/params.json by algorithm/law.py. Nobody edits that file.

    python algorithm/generate.py            # write it
    python algorithm/generate.py --check    # 0 if the file in the firmware is what the model gives today

Fixed point: the firmware's chip has no floating-point unit. A state is a 32-bit integer of 1/65536 of its unit (Q16); a coefficient is a 32-bit integer
with its own shift, the largest that keeps it below 2^30; a product is taken in 64 bits and shifted back.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

import both
import law
import model
import turn

OUT = Path(__file__).resolve().parents[1] / "firmware" / "core" / "control_alg_gains.h"


def shift_of(a) -> int:
    top = float(np.max(np.abs(a)))
    return 30 if top == 0 else min(30, 30 - max(0, math.ceil(math.log2(top + 1e-12))))     # 30: the number still fits 32 bits, and a sum of seven products of it with a state (2^29 at most) fits 64


def fixed(a, sh: int):
    return np.round(np.asarray(a, float) * (1 << sh)).astype(np.int64)


def array(name: str, a, comment: str, sh: int | None = None) -> tuple[str, dict]:
    a = np.asarray(a, float)
    sh = shift_of(a) if sh is None else sh
    q = fixed(a, sh)
    assert np.max(np.abs(q)) < 2 ** 31, name
    if a.ndim == 0:
        text = f"/* {comment} */\n#define {name}_SH {sh}\n#define {name} ((int32_t){int(q)})\n"
        return text, {"shift": sh, "q": q, "value": a}
    dims = "".join(f"[{n}]" for n in a.shape)
    if a.ndim == 1:
        body = "{" + ", ".join(str(int(v)) for v in q) + "}"
    elif a.ndim == 2:
        body = "{\n" + "\n".join("    {" + ", ".join(str(int(v)) for v in row) + "}," for row in q) + "\n}"
    else:
        body = "{\n" + "\n".join("    {" + ", ".join("{" + ", ".join(str(int(v)) for v in row) + "}" for row in block) + "}," for block in q) + "\n}"
    text = f"/* {comment} */\n#define {name}_SH {sh}\nstatic const int32_t {name}{dims} = {body};\n"
    return text, {"shift": sh, "q": q, "value": a}


def tables(P: dict | None = None) -> tuple[str, dict]:
    P = P or model.load()
    D = law.design_all(P)
    k = law.constants(law.design_model(P))
    dp, dr = D["pitch"], D["roll"]
    ob, kt = turn.observer(P), turn.constants(P)
    lean = both.firmware()                         # 3.7.0, set 8: front to back for the whole range of the drive, from flight 11's model (algorithm/both.py)
    parts = [
        ("ALG_P_M", dp["M"], "front to back: the observer's correction, rows pitch, rate, speed, driver, friction, balance point; columns angle, gyro, encoder"),
        ("ALG_P_A", dp["Ao"], "front to back: one tick of the model, the same six states"),
        ("ALG_P_B", dp["Bo"][:, 0], "front to back: what a PWM of the command of the tick before does in one tick (the shift of ALG_P_A)", "ALG_P_A"),
        ("ALG_P_K", dp["K"][0], "front to back: the feedback, PWM per deg, deg/s, count a tick, PWM (driver), count (place), PWM (command of the tick before)"),
        ("ALG_R_M", dr["M"], "sideways: the observer's correction, rows roll, rate, A - B, acceleration, balance point; columns angle, gyro, encoders"),
        ("ALG_R_A", dr["Ao"], "sideways: one tick of the model, the same five states"),
        ("ALG_R_B", dr["Bo"].T, "sideways: what the acceleration asked four ticks ago does (row 0), and a known push on the roll rate, deg/s2 (row 1: a curve); the shift of ALG_R_A", "ALG_R_A"),
        ("ALG_R_K", dr["K"][0], "sideways: the feedback, units/s2 per deg, deg/s, unit of A - B, unit/s2 arriving, and per unit/s2 asked 4, 3, 2, 1 ticks ago"),
        ("ALG_LEAN_PER_ACC", k["lean_per_acc"], "deg of lean that goes with a count a tick per second of planned acceleration: -c / w2"),
        ("ALG_PWM_PER_SPEED", k["pwm_per_speed"], "PWM that holds a count a tick: 1 / kv"),
        ("ALG_PWM_PER_ACC", k["pwm_per_acc"], "PWM for a count a tick per second: tau / kv"),
        ("ALG_FRICTION", k["friction"], "counts a tick per second: the drive's friction as fitted, where the fed-forward one begins"),
        ("ALG_CURVE", k["curve"], "deg/s2 of roll for each count a tick times deg/s of turning: -w2r M / (DT g)"),
        ("ALG_HUM", k["hum"], "PWM: the hum, from what holds a standing wheel to what a rolling one takes: (fs - fc) tau / kv"),
        ("ALG_SPEED_PER_RATE", k["speed_per_rate"], "3.4.0: counts a tick the wheel is behind its plan for each deg/s the body is to tip forward: 1 / c"),
        ("ALG_T_K", turn.table(P), "3.5.0 (set 6): sideways and round as one feedback, on what the motors can reach (algorithm/turn.py). [speed][A - B, A + B] over the errors of roll, its rate, A - B, its acceleration, "
                                   "heading, turn rate, A + B's acceleration, then A - B's command of 4, 3, 2, 1 ticks ago, then A + B's"),
        ("ALG_T_M", ob["M"], "3.5.0: round, the observer's correction, rows heading, turn rate, A + B, its acceleration, the pull; columns heading, gyro, encoders"),
        ("ALG_T_A", ob["Ao"], "3.5.0: round, one tick of the model, the same five states"),
        ("ALG_T_B", ob["Bo"].T, "3.5.0: round, what the acceleration asked of A + B four ticks ago does (row 0), and a known push on the turn rate, deg/s2 (row 1); the shift of ALG_T_A", "ALG_T_A"),
        ("ALG_L_M", lean["M"], "3.7.0 (set 8, algorithm/both.py): front to back for a drive of 15 to 148 ms: the observer's correction, as ALG_P_M", "ALG_P_M"),
        ("ALG_L_A", lean["Ao"], "3.7.0: one tick of that law's model, as ALG_P_A", "ALG_P_A"),
        ("ALG_L_B", lean["Bo"], "3.7.0: as ALG_P_B", "ALG_P_A"),
        ("ALG_L_K", lean["K"], "3.7.0: the feedback, as ALG_P_K", "ALG_P_K"),
        ("ALG_L_LEAN_PER_ACC", lean["lean_per_acc"], "3.7.0: as ALG_LEAN_PER_ACC, from flight 11's model", "ALG_LEAN_PER_ACC"),
        ("ALG_L_PWM_PER_SPEED", lean["pwm_per_speed"], "3.7.0: as ALG_PWM_PER_SPEED", "ALG_PWM_PER_SPEED"),
        ("ALG_L_PWM_PER_ACC", lean["pwm_per_acc"], "3.7.0: as ALG_PWM_PER_ACC, for the drive that law's observer is computed for (its own shift: a slower drive, a larger number)"),
        ("ALG_L_FRICTION", lean["friction"], "3.7.0: as ALG_FRICTION", "ALG_FRICTION"),
        ("ALG_L_SPEED_PER_RATE", lean["speed_per_rate"], "3.7.0: as ALG_SPEED_PER_RATE", "ALG_SPEED_PER_RATE"),
    ]
    text = ["/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */", "/* SPDX-License-Identifier: MIT */",
            "/* GENERATED by algorithm/generate.py from algorithm/params.json and algorithm/law.py. Do not edit: change the model or the tolerances and generate again.",
            "   scripts/verify_algorithm.py recomputes every number here and fails if one differs. */",
            "#ifndef CONTROL_ALG_GAINS_H", "#define CONTROL_ALG_GAINS_H", "", "#include <stdint.h>", "",
            f"#define ALG_ROLL_DELAY {law.ROLL_DELAY}", f"#define ALG_PLACE_MOST {law.place_most(P, dp['K'][0]):.1f}f", f"#define ALG_FADE_FULL {law.FADE_FULL:.1f}f",
            f"#define ALG_FRICTION_LEARNS {law.FRICTION_LEARNS:.2f}f", f"#define ALG_TUNE_LEAST {round(100 * law.TUNE_LEAST)}", f"#define ALG_TUNE_MOST {round(100 * law.TUNE_MOST)}",
            f"#define ALG_RIDE_SNAP {law.ride(P)['snap']:.6f}f /* 3.4.0: -1 / w2 */", f"#define ALG_RIDE_SLOW {law.ride(P)['slow']:.4f}f /* 3.4.0: the drive's time constant as fitted over the one the law is computed for */",
            f"#define ALG_ACC_PER_LEAN {1.0 / k['lean_per_acc']:.4f}f /* 3.7.0: counts a tick per s for a degree of lean, w2 / -c */", f"#define ALG_L_ACC_PER_LEAN {1.0 / lean['lean_per_acc']:.4f}f",
            f"#define ALG_L_PLACE_MOST {lean['place_most']:.1f}f /* 3.7.0 (set 8): as ALG_PLACE_MOST */", f"#define ALG_L_RIDE_SNAP {lean['snap']:.6f}f", f"#define ALG_L_RIDE_SLOW {lean['slow']:.4f}f",
            "/* 3.5.0 (set 6), all from the model (algorithm/turn.py, constants()) */",
            f"#define ALG_T_SPEEDS {len(kt['speeds'])}", f"#define ALG_T_SPEED_FIRST {kt['speeds'][0]:.3f}f /* counts a tick: the first row of ALG_T_K */", f"#define ALG_T_SPEED_STEP {kt['speeds'][1] - kt['speeds'][0]:.3f}f",
            f"#define ALG_T_HAND_OVER {kt['hand_over']:.2f}f /* counts a tick: below, turns keep their rules */",
            f"#define ALG_T_LEANS {kt['leans']:.4f}f /* deg/s2 of turning for each degree the rolling wheel leans: kp lr / r */",
            f"#define ALG_T_GRIP {kt['grip']:.4f}f /* 1/s times counts a tick: how fast the rolling patch takes a turn rate away, kp lr / v */",
            f"#define ALG_T_GRIP_DESIGN {kt['grip_design']:.4f}f /* 1/s: the same at the speed the observer is computed for */",
            f"#define ALG_T_SLIDES {kt['slides']:.2f}f /* deg/s2: the most the patch holds, kp zmax */", f"#define ALG_T_DAMPS {kt['damps']:.4f}f /* 1/s: dz */",
            f"#define ALG_T_TURNS {kt['turns']:.4f}f /* deg/s2 per unit/s2 of A + B: kz */", f"#define ALG_T_TILTS {kt['tilts']:.4f}f /* deg/s2 per unit/s2 of A - B: kr */",
            f"#define ALG_T_LEAN_PRICE {kt['lean_price']:.6f}f /* 1/s for each count a tick: what the lean's own steering pays of a degree's price */",
            f"#define ALG_T_LAG {kt['lag']:.4f}f /* ticks: the reaction wheels' lag */", f"#define ALG_T_GAIN {kt['gain']:.4f}f /* of an asked acceleration this share arrives */",
            f"#define ALG_T_TAN {model.MPS / model.G * model.DEG:.6e}f /* tan of the lean for each count a tick and deg/s of turning: v omega / g */", f"#define ALG_T_PULL {kt['pull']:.3f}f /* units/s2 of A + B: the pull as fitted */", f"#define ALG_T_LEAN_MOST {kt['lean_most']:.1f}f /* deg a plan leans at most */", ""]
    out = {}
    for name, a, comment, *like in parts:
        t, out[name] = array(name, a, comment, out[like[0]]["shift"] if like else None)
        assert not like or float(np.max(np.abs(np.asarray(a, float)))) * (1 << out[name]["shift"]) < 2 ** 31 - 1, f"{name} does not fit the shift of {like[0]}"
        text.append(t)
    text += ["#endif", ""]
    return "\n".join(text), out


if __name__ == "__main__":
    text, _ = tables()
    if "--check" in sys.argv:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("control_alg_gains.h is what the model gives" if same else "control_alg_gains.h DIFFERS from what the model gives: run algorithm/generate.py")
        sys.exit(0 if same else 1)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"written: {OUT.name}, {len(text.splitlines())} lines")
