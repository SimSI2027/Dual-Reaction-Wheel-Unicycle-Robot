/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * 3.2.0 (F23): the algorithm. One law from the robot's model instead of rules set by hand: an observer with steady gains that
 * estimates what the sensors show and what none shows (the drive's friction, the balance points), and optimal state feedback
 * from that estimate. Every number is computed from the model (algorithm/params.json) by algorithm/law.py and stands in
 * control_alg_gains.h, which algorithm/generate.py writes; the derivation is docs/ALGORITHM.md, the proof
 * scripts/verify_algorithm.py.
 *
 * One tick, for each of the two parts (front to back: the drive wheel; sideways: A - B):
 *     xc = xp + M (y - C xp)             the estimate, corrected by what the sensors say
 *     u  = ref - K (xc - ref)            the command
 *     xp = A xc + B u(as applied)        what the model expects for the next tick
 * The chip has no floating-point unit: states are 32-bit integers of 1/65536 of their unit, coefficients 32-bit integers with
 * their own shift, products 64 bits wide. About 130 multiplications a tick.
 *
 * The observer always runs while the motors are on, whoever commands them, so that the law can take over in any tick
 * (the lab changes between the old law and this one in mid-run).
 */
#include "control_alg.h"

#include "control_alg_gains.h"

#define Q 16
#define ONE ((int32_t)1 << Q)

static struct {
    int32_t xp[6], xc[6]; /* front to back: pitch, rate, speed, driver, friction, balance point */
    int32_t u1;           /* the drive's command of the tick before, PWM */
    int32_t fed;          /* the friction that is fed forward while a drive is planned, counts a tick per second */
    int32_t xr[5], xrc[5]; /* sideways: roll, rate, A - B, acceleration arriving, balance point */
    int32_t h[ALG_ROLL_DELAY]; /* the acceleration asked of A - B one, two, ... ticks ago */
    uint8_t tune[ALG_TUNES];
    int32_t gain[ALG_TUNES]; /* the same as a factor, 1/65536 */
    int8_t  swing_side[2]; /* 3.3.0: the side the rate was last beyond its limit on, how often it changed, and how long ago */
    uint8_t swings[2], swing_ago[2];
    int32_t shake[2];     /* the smoothed size of the pitch rate and of the roll rate */
    int32_t om_ref;       /* 3.4.0: deg/s the lean of the plan changes at */
    int32_t acc_more;     /* ... and counts a tick per second the command's reference holds beside the plan's acceleration */
    int32_t leans_q;      /* ... and what this robot's lean for an acceleration is beside the computed one, in 1/4096 (0: the computed one) */
    bool    seen_p, seen_r;
} a;

#define MOST ((int64_t)1 << 29) /* so that the sum of three of them still fits 32 bits */
/* From a float to 1/65536 and back by the float's own bits (sign, 8 bits of exponent, 23 of fraction): the same value as x * 65536 cut towards zero,
   without the soft-float multiplication, which costs this chip about a hundred instructions each time. Beyond 2^29 (8,192 units) it stays there. */
static int32_t q_of(float x)
{
    union { float f; uint32_t b; } v = {x};
    const int e = (int)((v.b >> 23) & 0xFFu) - 134; /* 127 for the exponent's offset, 23 for the fraction, less 16 for our scale */
    const uint32_t m = (v.b & 0x7FFFFFu) | 0x800000u;
    const int32_t r = e > 5 ? (int32_t)MOST : e >= 0 ? (int32_t)(m << e) : e > -24 ? (int32_t)(m >> -e) : 0;
    return (v.b >> 31) != 0u ? -r : r;
}
static float f_of(int32_t x)
{
    union { float f; uint32_t b; } v;
    v.f = (float)x;
    if (x != 0) { v.b -= (uint32_t)Q << 23; } /* divided by 65536: sixteen off the exponent (never below its range: |x| is 1 or more) */
    return v.f;
}
static int32_t narrow(int64_t x) { return (int32_t)(x > MOST ? MOST : x < -MOST ? -MOST : x); } /* a state or a command never leaves 32 bits */
#define SHR(x, sh) (((x) + ((int64_t)1 << ((sh) - 1))) >> (sh)) /* to the nearest: a shift alone rounds down, tick after tick, and a slow estimate would creep */
static int32_t times(int32_t x, int32_t coef, int sh) { return narrow(SHR((int64_t)x * coef, sh)); }
static int32_t bound(int32_t x, int32_t most) { return x > most ? most : x < -most ? -most : x; }

void alg_init(void)
{
    for (unsigned i = 0; i < sizeof a; i++) { ((uint8_t *)&a)[i] = 0; }
    for (int i = 0; i < ALG_TUNES; i++) { a.tune[i] = 100u; a.gain[i] = ONE; }
    a.fed = (int32_t)(((int64_t)ALG_FRICTION << Q) >> ALG_FRICTION_SH);
}

/* A run begins: the estimates begin again, what was tuned and the friction that was learned stay (until power-off). */
void alg_start(void)
{
    for (int i = 0; i < 6; i++) { a.xp[i] = a.xc[i] = 0; }
    for (int i = 0; i < 5; i++) { a.xr[i] = a.xrc[i] = 0; }
    for (int i = 0; i < ALG_ROLL_DELAY; i++) { a.h[i] = 0; }
    a.u1 = 0;
    a.om_ref = a.acc_more = a.leans_q = 0;
    a.seen_p = a.seen_r = false;
}

bool alg_tune(uint8_t which, uint8_t per_cent)
{
    if (which >= ALG_TUNES || per_cent < ALG_TUNE_LEAST || per_cent > ALG_TUNE_MOST) { return false; }
    a.tune[which] = per_cent;
    a.gain[which] = (int32_t)(((int32_t)per_cent * ONE + 50) / 100);
    return true;
}

uint8_t alg_tuned(uint8_t which) { return which < ALG_TUNES ? a.tune[which] : 0u; }

float alg_hum(void) { return 0.01f * (float)a.tune[ALG_TUNE_HUM] * ((float)ALG_HUM / (float)((int32_t)1 << ALG_HUM_SH)); }

static int32_t tuned(int32_t x, int which) { return (int32_t)(((int64_t)x * a.gain[which]) >> Q); } /* (no division in the tick: the chip has none for 64 bits) */

/* ---- front to back ---- */

float alg_pitch(float pitch, float rate, float wheel, float plan_speed, float plan_acc, float place, float limit)
{
    const int32_t y[3] = {q_of(pitch), q_of(rate), q_of(wheel)};
    if (!a.seen_p) { a.xp[0] = y[0]; a.xp[1] = y[1]; a.xp[2] = y[2]; a.seen_p = true; }
    const int32_t e[3] = {y[0] - a.xp[0] - a.xp[5], y[1] - a.xp[1], y[2] - a.xp[2]};
    for (int i = 0; i < 6; i++) {
        int64_t s = 0;
        for (int j = 0; j < 3; j++) { s += (int64_t)ALG_P_M[i][j] * e[j]; }
        a.xc[i] = narrow(a.xp[i] + SHR(s, ALG_P_M_SH));
    }
    /* What the plan asks: its speed, the lean that goes with its acceleration, and the command that holds both against the friction. */
    const int32_t v_ref = q_of(plan_speed), a_ref = q_of(plan_acc);
    const int32_t fast = v_ref < 0 ? -v_ref : v_ref;
    const int32_t way = v_ref > 0 ? 1 : v_ref < 0 ? -1 : 0;
    const int32_t fade = fast >= (int32_t)(ALG_FADE_FULL * (float)ONE) ? ONE : (int32_t)(((int64_t)fast * (int32_t)((float)ONE / ALG_FADE_FULL)) >> Q);
    if (fade >= ONE) { /* a drive is planned: the friction has one side, and what the observer finds of it is learned */
        a.fed += (int32_t)(((int64_t)(way * a.xc[4] - a.fed) * (int32_t)(0.005f / ALG_FRICTION_LEARNS * (float)ONE)) >> Q);
        const int32_t most = (int32_t)(((int64_t)ALG_FRICTION << (Q + 1)) >> ALG_FRICTION_SH);
        a.fed = a.fed > most ? most : a.fed < 0 ? 0 : a.fed;
    }
    const int32_t friction = way * (int32_t)(((int64_t)a.fed * fade) >> Q);
    const int32_t u_ref = times(v_ref, ALG_PWM_PER_SPEED, ALG_PWM_PER_SPEED_SH) + times(a_ref + friction + a.acc_more, ALG_PWM_PER_ACC, ALG_PWM_PER_ACC_SH);
    const int32_t th_computed = times(a_ref, ALG_LEAN_PER_ACC, ALG_LEAN_PER_ACC_SH);
    const int32_t th_ref = a.leans_q != 0 ? th_computed + narrow(SHR((int64_t)th_computed * a.leans_q, 12)) : th_computed;
    const int32_t off = bound(q_of(place), (int32_t)(ALG_PLACE_MOST * (float)ONE));
    /* 3.4.0: a plan whose lean changes: the body is to tip at om_ref, and its wheel is om_ref / c beside the plan's speed meanwhile (0 in sets 0 to 4: nothing added, nothing taken) */
    const int32_t v_lean = a.om_ref != 0 ? times(a.om_ref, ALG_SPEED_PER_RATE, ALG_SPEED_PER_RATE_SH) : 0;
    const int64_t firm = (int64_t)ALG_P_K[0] * (a.xc[0] - th_ref) + (int64_t)ALG_P_K[1] * (a.xc[1] - a.om_ref);
    const int64_t hold = (int64_t)ALG_P_K[2] * (a.xc[2] - v_ref - v_lean) + (int64_t)ALG_P_K[4] * off;
    const int64_t rest = (int64_t)ALG_P_K[3] * (a.xc[3] - u_ref) + (int64_t)ALG_P_K[5] * (a.u1 - u_ref);
    const int32_t u = narrow((int64_t)u_ref - tuned(narrow(SHR(firm, ALG_P_K_SH)), ALG_TUNE_FIRM) - tuned(narrow(SHR(hold, ALG_P_K_SH)), ALG_TUNE_HOLD) - narrow(SHR(rest, ALG_P_K_SH)));
    return f_of(bound(u, q_of(limit)));
}

float alg_lean_per_acc(void) { return (float)ALG_LEAN_PER_ACC / (float)(1u << ALG_LEAN_PER_ACC_SH); }
float alg_within(float share) { return share < 0.01f * (float)ALG_TUNE_LEAST ? 0.01f * (float)ALG_TUNE_LEAST : share > 0.01f * (float)ALG_TUNE_MOST ? 0.01f * (float)ALG_TUNE_MOST : share; }

float alg_pitch_jerk(float jerk, float acc, float snap, float leans)
{
    const float share = alg_within(leans);
    a.leans_q = (int32_t)((share - 1.0f) * 4096.0f + (share >= 1.0f ? 0.5f : -0.5f));
    a.om_ref = jerk != 0.0f ? times(q_of(jerk * share), ALG_LEAN_PER_ACC, ALG_LEAN_PER_ACC_SH) : 0;
    a.acc_more = acc != 0.0f || snap != 0.0f ? q_of((ALG_RIDE_SLOW - 1.0f) * acc + (ALG_RIDE_SLOW * ALG_RIDE_SNAP) * snap) : 0;
    return a.om_ref != 0 ? f_of(times(a.om_ref, ALG_SPEED_PER_RATE, ALG_SPEED_PER_RATE_SH)) : 0.0f;
}

void alg_pitch_applied(float pwm)
{
    for (int i = 0; i < 6; i++) {
        int64_t s = (int64_t)ALG_P_B[i] * a.u1;
        for (int j = 0; j < 6; j++) { s += (int64_t)ALG_P_A[i][j] * a.xc[j]; }
        a.xp[i] = narrow(SHR(s, ALG_P_A_SH)); /* (generate.py gives A and B one shift) */
    }
    a.u1 = q_of(pwm);
}

/* The law takes over from the old one: it begins with the balance point the old one believed in. */
void alg_pitch_from(float pitch, float believed)
{
    a.xp[5] = q_of(believed);
    a.xp[0] = q_of(pitch - believed);
}

float alg_pitch_zero(void) { return f_of(a.xc[5]); }
float alg_friction(void) { return f_of(a.xc[4]); }
float alg_friction_fed(void) { return f_of(a.fed); }

/* ---- sideways ---- */

float alg_roll(float roll, float rate, float opposed, float lean_ref, float apart, float limit)
{
    const int32_t y[3] = {q_of(roll), q_of(rate), q_of(opposed)};
    if (!a.seen_r) { a.xr[0] = y[0]; a.xr[1] = y[1]; a.xr[2] = y[2]; a.seen_r = true; }
    const int32_t e[3] = {y[0] - a.xr[0] - a.xr[4], y[1] - a.xr[1], y[2] - a.xr[2]};
    for (int i = 0; i < 5; i++) {
        int64_t s = 0;
        for (int j = 0; j < 3; j++) { s += (int64_t)ALG_R_M[i][j] * e[j]; }
        a.xrc[i] = narrow(a.xr[i] + SHR(s, ALG_R_M_SH));
    }
    const int64_t firm = (int64_t)ALG_R_K[0] * (a.xrc[0] - q_of(lean_ref)) + (int64_t)ALG_R_K[1] * a.xrc[1];
    int64_t rest = (int64_t)ALG_R_K[2] * (a.xrc[2] - q_of(apart)) + (int64_t)ALG_R_K[3] * a.xrc[3];
    for (int i = 0; i < ALG_ROLL_DELAY; i++) { rest += (int64_t)ALG_R_K[4 + i] * a.h[ALG_ROLL_DELAY - 1 - i]; }
    return f_of(bound(narrow(-(int64_t)tuned(narrow(SHR(firm, ALG_R_K_SH)), ALG_TUNE_SIDE) - narrow(SHR(rest, ALG_R_K_SH))), q_of(limit)));
}

/* acc: the acceleration of A - B that was asked in this tick, whoever asked. speed (counts a tick) and turn_rate (deg/s): a body
   that rolls round a curve is pushed outwards, and the model knows by how much. */
void alg_roll_applied(float acc, float speed, float turn_rate)
{
    const int32_t both = narrow(((int64_t)q_of(speed) * q_of(turn_rate)) >> (Q + 6));                   /* speed x turn rate / 64 (the product can be 3000: kept below 2^15 units) */
    const int32_t curve = times(both, ALG_CURVE, ALG_CURVE_SH - 6);
    for (int i = 0; i < 5; i++) {
        int64_t s = (int64_t)ALG_R_B[0][i] * a.h[ALG_ROLL_DELAY - 1] + (int64_t)ALG_R_B[1][i] * curve;
        for (int j = 0; j < 5; j++) { s += (int64_t)ALG_R_A[i][j] * a.xrc[j]; }
        a.xr[i] = narrow(SHR(s, ALG_R_A_SH));
    }
    for (int i = ALG_ROLL_DELAY - 1; i > 0; i--) { a.h[i] = a.h[i - 1]; }
    a.h[0] = q_of(acc);
}

void alg_roll_from(float roll, float believed)
{
    a.xr[4] = q_of(believed);
    a.xr[0] = q_of(roll - believed);
}

float alg_roll_zero(void) { return f_of(a.xrc[4]); }

/* ---- the guard's eye: how hard the body shakes ---- */

/* The size of the body's rate front to back and sideways, each smoothed over a quarter of a second (a share of 0.02 a tick). Bit 0: front to back it is
   above `most` deg/s; bit 1: sideways above `most_sideways`. control.c hands the robot back to the old law then: on a robot whose drive is quicker than the
   model says, this law is too firm. */
uint8_t alg_shakes(float pitch_rate, float roll_rate, float most, float most_sideways)
{
    const int32_t p = q_of(pitch_rate), r = q_of(roll_rate);
    a.shake[0] += (int32_t)(((int64_t)((p < 0 ? -p : p) - a.shake[0]) * 1311) >> Q);
    a.shake[1] += (int32_t)(((int64_t)((r < 0 ? -r : r) - a.shake[1]) * 1311) >> Q);
    return (uint8_t)((a.shake[0] > q_of(most) ? 1u : 0u) | (a.shake[1] > q_of(most_sideways) ? 2u : 0u));
}

#ifndef SWING_TICKS
#define SWING_TICKS 100u /* half a second */
#endif
uint8_t alg_swings(float pitch_rate, float roll_rate, float most, float most_sideways, uint8_t swings)
{
    const float rate[2] = {pitch_rate, roll_rate}, limit[2] = {most, most_sideways};
    uint8_t out = 0u;
    for (int i = 0; i < 2; i++) {
        const int8_t side = rate[i] > limit[i] ? 1 : rate[i] < -limit[i] ? -1 : 0;
        if (a.swing_ago[i] < 255u) { a.swing_ago[i]++; }
        if (a.swing_ago[i] > SWING_TICKS) { a.swings[i] = 0u; a.swing_side[i] = 0; }
        if (side != 0) {
            if (side != a.swing_side[i]) { a.swings[i]++; a.swing_ago[i] = 0u; }
            a.swing_side[i] = side;
        }
        if (a.swings[i] >= swings) { out |= (uint8_t)(1u << i); a.swings[i] = 0u; }
    }
    return out;
}

float alg_shake(int which) { return f_of(a.shake[which != 0 ? 1 : 0]); }
