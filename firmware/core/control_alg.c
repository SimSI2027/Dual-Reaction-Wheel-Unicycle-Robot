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
    bool    seen_p, seen_r;
} a;

static int32_t q_of(float x) { return (int32_t)(x * (float)ONE); }
static float   f_of(int32_t x) { return (float)x * (1.0f / (float)ONE); }
#define MOST ((int64_t)1 << 30)
static int32_t narrow(int64_t x) { return (int32_t)(x > MOST ? MOST : x < -MOST ? -MOST : x); } /* a state or a command never leaves 32 bits */
static int32_t times(int32_t x, int32_t coef, int sh) { return narrow(((int64_t)x * coef) >> sh); }
static int32_t bound(int32_t x, int32_t most) { return x > most ? most : x < -most ? -most : x; }

void alg_init(void)
{
    for (unsigned i = 0; i < sizeof a; i++) { ((uint8_t *)&a)[i] = 0; }
    for (int i = 0; i < ALG_TUNES; i++) { a.tune[i] = 100u; }
    a.fed = (int32_t)(((int64_t)ALG_FRICTION << Q) >> ALG_FRICTION_SH);
}

/* A run begins: the estimates begin again, what was tuned and the friction that was learned stay (until power-off). */
void alg_start(void)
{
    for (int i = 0; i < 6; i++) { a.xp[i] = a.xc[i] = 0; }
    for (int i = 0; i < 5; i++) { a.xr[i] = a.xrc[i] = 0; }
    for (int i = 0; i < ALG_ROLL_DELAY; i++) { a.h[i] = 0; }
    a.u1 = 0;
    a.seen_p = a.seen_r = false;
}

bool alg_tune(uint8_t which, uint8_t per_cent)
{
    if (which >= ALG_TUNES || per_cent < ALG_TUNE_LEAST || per_cent > ALG_TUNE_MOST) { return false; }
    a.tune[which] = per_cent;
    return true;
}

uint8_t alg_tuned(uint8_t which) { return which < ALG_TUNES ? a.tune[which] : 0u; }

float alg_hum(void) { return 0.01f * (float)a.tune[ALG_TUNE_HUM] * ((float)ALG_HUM / (float)((int32_t)1 << ALG_HUM_SH)); }

static int32_t tuned(int32_t x, int which) { return (int32_t)(((int64_t)x * a.tune[which]) / 100); }

/* ---- front to back ---- */

float alg_pitch(float pitch, float rate, float wheel, float plan_speed, float plan_acc, float place, float limit)
{
    const int32_t y[3] = {q_of(pitch), q_of(rate), q_of(wheel)};
    if (!a.seen_p) { a.xp[0] = y[0]; a.xp[1] = y[1]; a.xp[2] = y[2]; a.seen_p = true; }
    const int32_t e[3] = {y[0] - a.xp[0] - a.xp[5], y[1] - a.xp[1], y[2] - a.xp[2]};
    for (int i = 0; i < 6; i++) {
        int64_t s = 0;
        for (int j = 0; j < 3; j++) { s += (int64_t)ALG_P_M[i][j] * e[j]; }
        a.xc[i] = narrow(a.xp[i] + (s >> ALG_P_M_SH));
    }
    /* What the plan asks: its speed, the lean that goes with its acceleration, and the command that holds both against the friction. */
    const int32_t v_ref = q_of(plan_speed), a_ref = q_of(plan_acc);
    const float fast = plan_speed < 0.0f ? -plan_speed : plan_speed;
    const int32_t way = plan_speed > 0.0f ? 1 : plan_speed < 0.0f ? -1 : 0;
    const int32_t fade = fast >= ALG_FADE_FULL ? ONE : q_of(fast * (1.0f / ALG_FADE_FULL));
    if (fade >= ONE) { /* a drive is planned: the friction has one side, and what the observer finds of it is learned */
        a.fed += (int32_t)(((int64_t)(way * a.xc[4] - a.fed) * q_of(0.005f / ALG_FRICTION_LEARNS)) >> Q);
        const int32_t most = (int32_t)(((int64_t)ALG_FRICTION << (Q + 1)) >> ALG_FRICTION_SH);
        a.fed = a.fed > most ? most : a.fed < 0 ? 0 : a.fed;
    }
    const int32_t friction = way * (int32_t)(((int64_t)a.fed * fade) >> Q);
    const int32_t u_ref = times(v_ref, ALG_PWM_PER_SPEED, ALG_PWM_PER_SPEED_SH) + times(a_ref + friction, ALG_PWM_PER_ACC, ALG_PWM_PER_ACC_SH);
    const int32_t th_ref = times(a_ref, ALG_LEAN_PER_ACC, ALG_LEAN_PER_ACC_SH);
    const int32_t off = bound(q_of(place), q_of(ALG_PLACE_MOST));
    const int64_t firm = (int64_t)ALG_P_K[0] * (a.xc[0] - th_ref) + (int64_t)ALG_P_K[1] * a.xc[1];
    const int64_t hold = (int64_t)ALG_P_K[2] * (a.xc[2] - v_ref) + (int64_t)ALG_P_K[4] * off;
    const int64_t rest = (int64_t)ALG_P_K[3] * (a.xc[3] - u_ref) + (int64_t)ALG_P_K[5] * (a.u1 - u_ref);
    const int32_t u = narrow((int64_t)u_ref - tuned(narrow(firm >> ALG_P_K_SH), ALG_TUNE_FIRM) - tuned(narrow(hold >> ALG_P_K_SH), ALG_TUNE_HOLD) - narrow(rest >> ALG_P_K_SH));
    const float out = f_of(u);
    return out > limit ? limit : out < -limit ? -limit : out;
}

void alg_pitch_applied(float pwm)
{
    for (int i = 0; i < 6; i++) {
        int64_t s = (int64_t)ALG_P_B[i] * a.u1;
        for (int j = 0; j < 6; j++) { s += (int64_t)ALG_P_A[i][j] * a.xc[j]; }
        a.xp[i] = narrow(s >> ALG_P_A_SH); /* (generate.py gives A and B one shift) */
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
        a.xrc[i] = narrow(a.xr[i] + (s >> ALG_R_M_SH));
    }
    const int64_t firm = (int64_t)ALG_R_K[0] * (a.xrc[0] - q_of(lean_ref)) + (int64_t)ALG_R_K[1] * a.xrc[1];
    int64_t rest = (int64_t)ALG_R_K[2] * (a.xrc[2] - q_of(apart)) + (int64_t)ALG_R_K[3] * a.xrc[3];
    for (int i = 0; i < ALG_ROLL_DELAY; i++) { rest += (int64_t)ALG_R_K[4 + i] * a.h[ALG_ROLL_DELAY - 1 - i]; }
    const float out = f_of(narrow(-(int64_t)tuned(narrow(firm >> ALG_R_K_SH), ALG_TUNE_SIDE) - narrow(rest >> ALG_R_K_SH)));
    return out > limit ? limit : out < -limit ? -limit : out;
}

/* acc: the acceleration of A - B that was asked in this tick, whoever asked. speed (counts a tick) and turn_rate (deg/s): a body
   that rolls round a curve is pushed outwards, and the model knows by how much. */
void alg_roll_applied(float acc, float speed, float turn_rate)
{
    const int32_t curve = times(q_of(speed * turn_rate * (1.0f / 64.0f)), ALG_CURVE, ALG_CURVE_SH - 6); /* (the product can be 3000: kept below 2^15 units) */
    for (int i = 0; i < 5; i++) {
        int64_t s = (int64_t)ALG_R_B[0][i] * a.h[ALG_ROLL_DELAY - 1] + (int64_t)ALG_R_B[1][i] * curve;
        for (int j = 0; j < 5; j++) { s += (int64_t)ALG_R_A[i][j] * a.xrc[j]; }
        a.xr[i] = narrow(s >> ALG_R_A_SH);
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
