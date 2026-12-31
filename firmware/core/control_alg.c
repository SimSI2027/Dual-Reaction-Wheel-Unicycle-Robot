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
#include "fw_math.h"

_Static_assert(ALG_AHEAD == ALG_ROLL_DELAY, "the plan runs as far ahead as a command acts late");

#define Q 16
#define ONE ((int32_t)1 << Q)

/* 3.7.0 (F28): front to back the law's numbers are a table, so that a second law of the same form can be tried beside the one of 3.2.0 to 3.6.0 (computed for a
   drive of 34 ms; sets 5, 7 and 8 have it, number for number). The second, computed for the whole range of this drive, 15 ms inside the belt's play and 148 ms
   beyond (algorithm/both.py), is built only with ALG_TWO_LAWS, on the PC: simulated on 48 robots it was not better by the numbers (legs half a second longer,
   standing rougher), so 3.7.0's chip does not have it. The shifts are the same by generation. */
typedef struct {
    const int32_t (*m)[3]; const int32_t (*a)[6]; const int32_t *b, *k;
    int32_t lean_per_acc, pwm_per_speed, pwm_per_acc, friction, speed_per_rate;
    float   place_most, ride_snap, ride_slow;
    uint8_t acc_sh; /* (the shift of pwm_per_acc: the one number whose size is another for a slower drive) */
} pitch_law_t;
static const pitch_law_t PITCH[] = {
    {ALG_P_M, ALG_P_A, ALG_P_B, ALG_P_K, ALG_LEAN_PER_ACC, ALG_PWM_PER_SPEED, ALG_PWM_PER_ACC, ALG_FRICTION, ALG_SPEED_PER_RATE, ALG_PLACE_MOST, ALG_RIDE_SNAP, ALG_RIDE_SLOW, ALG_PWM_PER_ACC_SH},
#ifdef ALG_TWO_LAWS
    {ALG_L_M, ALG_L_A, ALG_L_B, ALG_L_K, ALG_L_LEAN_PER_ACC, ALG_L_PWM_PER_SPEED, ALG_L_PWM_PER_ACC, ALG_L_FRICTION, ALG_L_SPEED_PER_RATE, ALG_L_PLACE_MOST, ALG_L_RIDE_SNAP, ALG_L_RIDE_SLOW, ALG_L_PWM_PER_ACC_SH},
#endif
};
static const pitch_law_t *L = &PITCH[0];

static struct {
    int32_t xp[6], xc[6]; /* front to back: pitch, rate, speed, driver, friction, balance point */
    int32_t u1;           /* the drive's command of the tick before, PWM */
    int32_t fed;          /* the friction that is fed forward while a drive is planned, counts a tick per second */
    int32_t xr[5], xrc[5]; /* sideways: roll, rate, A - B, acceleration arriving, balance point */
    int32_t h[ALG_ROLL_DELAY]; /* the acceleration asked of A - B one, two, ... ticks ago */
    int8_t  swing_side[2]; /* 3.3.0: the side the rate was last beyond its limit on, how often it changed, and how long ago */
    uint8_t swings[2], swing_ago[2];
    int32_t shake[2];     /* the smoothed size of the pitch rate and of the roll rate */
    int32_t om_ref;       /* 3.4.0: deg/s the lean of the plan changes at */
    int32_t acc_more;     /* ... and counts a tick per second the command's reference holds beside the plan's acceleration */
    int32_t leans_q;      /* ... and what this robot's lean for an acceleration is beside the computed one, in 1/4096 (0: the computed one) */
    /* 3.7.0, set 8 (alg_strays): the rate the body is off its plan by as the observer sees it (0 front to back, 1 sideways), deg/s; the plan's lean sideways of the
       tick before; and of each axis the side of its swing, the half swings in a row that did not get smaller, the ticks since the last one began, this one's largest
       rate and the last one's */
    int32_t off_rate[2], lean_was;
    int8_t  stray_side[2];
    uint8_t stray_n[2], stray_ago[2];
    int32_t stray_peak[2], stray_last[2];
    bool    seen_p, seen_r;
} a;

/* 3.5.0 (F26), set 6: round, and sideways and round as one law (algorithm/turn.py). */
enum { T_LEAN, T_LEAN_RATE, T_APART, T_APART_ACC, T_TURN_RATE, T_COMMON_ACC, T_ASK_APART, T_ASK_COMMON, T_REFS };
static struct {
    int32_t xp[5], xc[5];                 /* heading (deg from `base`), turn rate, A + B, its acceleration arriving, the pull */
    int32_t hc[ALG_ROLL_DELAY];           /* the acceleration asked of A + B one, two, ... ticks ago */
    int32_t ref[ALG_ROLL_DELAY][T_REFS];  /* what the plan asked for the tick ALG_ROLL_DELAY ahead, as it was told one, two, ... ticks ago */
    float   base;
    float   was[2];                       /* the accelerations the plan asked in the tick before */
    bool    seen;
} rd;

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
    a.fed = (int32_t)(((int64_t)ALG_FRICTION << Q) >> ALG_FRICTION_SH);
    L = &PITCH[0];
    for (unsigned i = 0; i < sizeof rd; i++) { ((uint8_t *)&rd)[i] = 0; }
    rd.xp[4] = rd.xc[4] = (int32_t)(ALG_T_PULL * (float)ONE);
}

#ifdef ALG_TWO_LAWS
/* Which of the two laws front to back (PC only). The observer's states mean the same in both but the friction, which each has in its own measure (counts a tick
   per second of its own drive): what it has found and what is fed forward go over as the same PWM. */
void alg_law(uint8_t which)
{
    const pitch_law_t *to = &PITCH[which != 0u ? 1 : 0];
    if (to == L) { return; }
    const float same = (float)L->pwm_per_acc / (float)to->pwm_per_acc * (to->acc_sh >= L->acc_sh ? (float)(1u << (to->acc_sh - L->acc_sh)) : 1.0f / (float)(1u << (L->acc_sh - to->acc_sh)));
    a.xp[4] = (int32_t)((float)a.xp[4] * same);
    a.fed = (int32_t)((float)a.fed * same);
    L = to;
}
uint8_t alg_law_is(void) { return L == &PITCH[0] ? 0u : 1u; }
#endif

/* A run begins: the estimates begin again, what was tuned and the friction that was learned stay (until power-off). */
void alg_start(void)
{
    for (int i = 0; i < 6; i++) { a.xp[i] = a.xc[i] = 0; }
    for (int i = 0; i < 5; i++) { a.xr[i] = a.xrc[i] = 0; }
    for (int i = 0; i < ALG_ROLL_DELAY; i++) { a.h[i] = 0; }
    a.u1 = 0;
    a.om_ref = a.acc_more = a.leans_q = 0;
    for (int i = 0; i < 2; i++) { a.off_rate[i] = a.stray_peak[i] = a.stray_last[i] = 0; a.stray_side[i] = 0; a.stray_n[i] = a.stray_ago[i] = 0u; }
    a.lean_was = 0;
    a.seen_p = a.seen_r = false;
    rd.seen = false; /* (the pull it has learned stays) */
}


float alg_hum(void) { return (float)ALG_HUM / (float)((int32_t)1 << ALG_HUM_SH); }

/* (3.2.0 to 3.6.0: three of the law's sums could be told a share of 70 to 130 per cent by command 68, for the lab's tuning. Both went with 3.7.0, for room: at
   100 per cent, which is all a robot ever flew with, the sums are the same to the bit.) */
#define tuned(x, which) (x)

/* ---- front to back ---- */

float alg_pitch(float pitch, float rate, float wheel, float plan_speed, float plan_acc, float place, float limit)
{
    const int32_t y[3] = {q_of(pitch), q_of(rate), q_of(wheel)};
    if (!a.seen_p) { a.xp[0] = y[0]; a.xp[1] = y[1]; a.xp[2] = y[2]; a.seen_p = true; }
    const int32_t e[3] = {y[0] - a.xp[0] - a.xp[5], y[1] - a.xp[1], y[2] - a.xp[2]};
    for (int i = 0; i < 6; i++) {
        int64_t s = 0;
        for (int j = 0; j < 3; j++) { s += (int64_t)L->m[i][j] * e[j]; }
        a.xc[i] = narrow(a.xp[i] + SHR(s, ALG_P_M_SH));
    }
    /* What the plan asks: its speed, the lean that goes with its acceleration, and the command that holds both against the friction. */
    const int32_t v_ref = q_of(plan_speed), a_ref = q_of(plan_acc);
    const int32_t fast = v_ref < 0 ? -v_ref : v_ref;
    const int32_t way = v_ref > 0 ? 1 : v_ref < 0 ? -1 : 0;
    const int32_t fade = fast >= (int32_t)(ALG_FADE_FULL * (float)ONE) ? ONE : (int32_t)(((int64_t)fast * (int32_t)((float)ONE / ALG_FADE_FULL)) >> Q);
    if (fade >= ONE) { /* a drive is planned: the friction has one side, and what the observer finds of it is learned */
        a.fed += (int32_t)(((int64_t)(way * a.xc[4] - a.fed) * (int32_t)(0.005f / ALG_FRICTION_LEARNS * (float)ONE)) >> Q);
        const int32_t most = (int32_t)(((int64_t)L->friction << (Q + 1)) >> ALG_FRICTION_SH);
        a.fed = a.fed > most ? most : a.fed < 0 ? 0 : a.fed;
    }
    const int32_t friction = way * (int32_t)(((int64_t)a.fed * fade) >> Q);
    const int32_t u_ref = times(v_ref, L->pwm_per_speed, ALG_PWM_PER_SPEED_SH) + times(a_ref + friction + a.acc_more, L->pwm_per_acc, L->acc_sh);
    const int32_t th_computed = times(a_ref, L->lean_per_acc, ALG_LEAN_PER_ACC_SH);
    const int32_t th_ref = a.leans_q != 0 ? th_computed + narrow(SHR((int64_t)th_computed * a.leans_q, 12)) : th_computed;
    const int32_t off = bound(q_of(place), (int32_t)(L->place_most * (float)ONE));
    /* 3.4.0: a plan whose lean changes: the body is to tip at om_ref, and its wheel is om_ref / c beside the plan's speed meanwhile (0 in sets 0 to 4: nothing added, nothing taken) */
    const int32_t v_lean = a.om_ref != 0 ? times(a.om_ref, L->speed_per_rate, ALG_SPEED_PER_RATE_SH) : 0;
    const int64_t firm = (int64_t)L->k[0] * (a.xc[0] - th_ref) + (int64_t)L->k[1] * (a.xc[1] - a.om_ref);
    a.off_rate[0] = a.xc[1] - a.om_ref;
    const int64_t hold = (int64_t)L->k[2] * (a.xc[2] - v_ref - v_lean) + (int64_t)L->k[4] * off;
    const int64_t rest = (int64_t)L->k[3] * (a.xc[3] - u_ref) + (int64_t)L->k[5] * (a.u1 - u_ref);
    const int32_t u = narrow((int64_t)u_ref - tuned(narrow(SHR(firm, ALG_P_K_SH)), ALG_TUNE_FIRM) - tuned(narrow(SHR(hold, ALG_P_K_SH)), ALG_TUNE_HOLD) - narrow(SHR(rest, ALG_P_K_SH)));
    return f_of(bound(u, q_of(limit)));
}

#ifdef ALG_TWO_LAWS
float alg_acc_per_lean(void) { return L == &PITCH[0] ? ALG_ACC_PER_LEAN : ALG_L_ACC_PER_LEAN; }
#else
float alg_acc_per_lean(void) { return ALG_ACC_PER_LEAN; }
#endif
float alg_lean_per_acc(void) { return (float)L->lean_per_acc / (float)(1u << ALG_LEAN_PER_ACC_SH); }
float alg_within(float share) { return share < 0.01f * (float)ALG_TUNE_LEAST ? 0.01f * (float)ALG_TUNE_LEAST : share > 0.01f * (float)ALG_TUNE_MOST ? 0.01f * (float)ALG_TUNE_MOST : share; }

float alg_pitch_jerk(float jerk, float acc, float snap, float leans)
{
    const float share = alg_within(leans);
    a.leans_q = (int32_t)((share - 1.0f) * 4096.0f + (share >= 1.0f ? 0.5f : -0.5f));
    a.om_ref = jerk != 0.0f ? times(q_of(jerk * share), L->lean_per_acc, ALG_LEAN_PER_ACC_SH) : 0;
    a.acc_more = acc != 0.0f || snap != 0.0f ? q_of((L->ride_slow - 1.0f) * acc + (L->ride_slow * L->ride_snap) * snap) : 0;
    return a.om_ref != 0 ? f_of(times(a.om_ref, L->speed_per_rate, ALG_SPEED_PER_RATE_SH)) : 0.0f;
}

void alg_pitch_applied(float pwm)
{
    for (int i = 0; i < 6; i++) {
        int64_t s = (int64_t)L->b[i] * a.u1;
        for (int j = 0; j < 6; j++) { s += (int64_t)L->a[i][j] * a.xc[j]; }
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

#define STRAY_PLAN_RATE 40.0f /* deg/s: the most a plan's lean sideways is taken to change at (a step of the lean it is steered by is no rate) */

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
    const int32_t lean_q = q_of(lean_ref);
    a.off_rate[1] = a.xrc[1] - bound((lean_q - a.lean_was) * 200, (int32_t)(STRAY_PLAN_RATE * (float)ONE)); a.lean_was = lean_q;
    const int64_t firm = (int64_t)ALG_R_K[0] * (a.xrc[0] - lean_q) + (int64_t)ALG_R_K[1] * a.xrc[1];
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

/* ---- 3.5.0 (F26), set 6: round ---- */

/* The observer of heading, turn rate, A + B, its acceleration and the pull: every tick. rolls: the wheel rolls forward fast enough for the tyre's patch to be the
   model's (a patch at rest in itself: a damping of the turn rate and a push by the lean). Slower, the patch sticks and slides and is no linear thing: the estimate
   rests on the sensors then, and the pull stays as it was learned. */
void alg_round(float heading, float rate, float common, bool rolls)
{
    if (!rolls || !rd.seen) {
        rd.base = heading;
        rd.xp[0] = 0; rd.xp[1] = q_of(rate); rd.xp[2] = q_of(common); rd.xp[3] = 0;
        for (int i = 0; i < 5; i++) { rd.xc[i] = rd.xp[i]; }
        rd.seen = rolls;
        return;
    }
    if (rd.xp[0] > (1000 << Q) || rd.xp[0] < -(1000 << Q)) { rd.base += f_of(rd.xp[0]); rd.xp[0] = 0; } /* ten full turns are 3,600 deg: the state counts from where it last was 1,000 */
    const int32_t e[3] = {q_of(heading - rd.base) - rd.xp[0], q_of(rate) - rd.xp[1], q_of(common) - rd.xp[2]};
    for (int i = 0; i < 5; i++) {
        int64_t s = 0;
        for (int j = 0; j < 3; j++) { s += (int64_t)ALG_T_M[i][j] * e[j]; }
        rd.xc[i] = narrow(rd.xp[i] + SHR(s, ALG_T_M_SH));
    }
}

/* acc: the acceleration of A + B that was asked in this tick, whoever asked. speed: counts a tick. The known push on the turn rate: the lean steers the rolling
   wheel (a cone), and the patch damps a turn rate by kp lr / v, of which the model has the share of its own speed; together no more than the patch holds. */
void alg_round_applied(float acc, float speed)
{
    if (rd.seen) {
        const float rate = f_of(rd.xc[1]);
        const float held = ALG_T_GRIP / speed * rate - ALG_T_LEANS * f_of(a.xrc[0]);
        const int32_t known = q_of(ALG_T_GRIP_DESIGN * rate - (held > ALG_T_SLIDES ? ALG_T_SLIDES : held < -ALG_T_SLIDES ? -ALG_T_SLIDES : held));
        for (int i = 0; i < 5; i++) {
            int64_t s = (int64_t)ALG_T_B[0][i] * rd.hc[ALG_ROLL_DELAY - 1] + (int64_t)ALG_T_B[1][i] * known;
            for (int j = 0; j < 5; j++) { s += (int64_t)ALG_T_A[i][j] * rd.xc[j]; }
            rd.xp[i] = narrow(SHR(s, ALG_T_A_SH));
        }
        rd.xp[4] = bound(rd.xp[4], (int32_t)(ALG_PULL_MOST * (float)ONE));
    }
    for (int i = ALG_ROLL_DELAY - 1; i > 0; i--) { rd.hc[i] = rd.hc[i - 1]; }
    rd.hc[0] = q_of(acc);
}

float alg_pull(void) { return f_of(rd.xc[4]); }
float alg_heading(void) { return rd.base + f_of(rd.xc[0]); }

float alg_turn_price(float speed) { return (ALG_T_GRIP / speed + ALG_T_DAMPS - ALG_T_LEAN_PRICE * speed) * (1.0f / ALG_T_TURNS); }

/* A plan begins: until now nothing was asked but to stand upright sideways, roll straight on and hold the pull. */
static void alg_side_rest(float apart)
{
    for (int i = 0; i < ALG_ROLL_DELAY; i++) {
        for (int j = 0; j < T_REFS; j++) { rd.ref[i][j] = 0; }
        rd.ref[i][T_APART] = q_of(apart);
        rd.ref[i][T_COMMON_ACC] = rd.xc[4];
        rd.ref[i][T_ASK_COMMON] = q_of(f_of(rd.xc[4]) / ALG_T_GAIN);
    }
}

/* What goes with a planned turn rate (deg/s, with its first two derivatives) at this speed, by the model: the lean tan(lean) = v x rate / g and its rate; A - B, which
   pays for the lean's rate; the twist of a patch at rest in itself, and with it the acceleration of A + B by the heading's own equation (the tie), and the pull;
   and the two commands whose lagged motors give those accelerations. */
void alg_side_plan(float rate, float rate1, float rate2, float speed, float apart, bool begins, alg_plan_t *ahead)
{
    const float k = ALG_T_TAN * speed, kw = k * rate, den = 1.0f / (1.0f + kw * kw);
    ahead->lean = 57.29578f * fw_atan2(kw, 1.0f);
    ahead->lean_rate = 57.29578f * k * rate1 * den;
    ahead->apart_acc = 57.29578f * k * den * (rate2 - 2.0f * kw * k * rate1 * rate1 * den) * (1.0f / ALG_T_TILTS);
    ahead->apart = apart + ahead->lean_rate * (1.0f / ALG_T_TILTS);
    ahead->turn_rate = rate;
    const float held = ALG_T_GRIP / speed * rate - ALG_T_LEANS * ahead->lean;
    ahead->common_acc = f_of(rd.xc[4]) - (rate1 + (held > ALG_T_SLIDES ? ALG_T_SLIDES : held < -ALG_T_SLIDES ? -ALG_T_SLIDES : held) + ALG_T_DAMPS * rate) * (1.0f / ALG_T_TURNS);
    if (begins) { alg_side_rest(apart); rd.was[0] = 0.0f; rd.was[1] = f_of(rd.xc[4]); }
    ahead->ask_apart = (ahead->apart_acc + ALG_T_LAG * (ahead->apart_acc - rd.was[0])) * (1.0f / ALG_T_GAIN);
    ahead->ask_common = (ahead->common_acc + ALG_T_LAG * (ahead->common_acc - rd.was[1])) * (1.0f / ALG_T_GAIN);
    rd.was[0] = ahead->apart_acc; rd.was[1] = ahead->common_acc;
}

/* Sideways and round as one feedback with two inputs, on what the motors can reach: u = u_plan - K e, e the estimate beside the plan and the commands on their
   way beside the plan's. K is computed where the tie of chapter 6 is taken out (an error of A + B alone is never answered), for a row of speeds.
   ahead: what the plan asks ALG_ROLL_DELAY ticks from now (a command acts that much later); what it asked for this tick was told that long ago.
   heading_off: deg the estimated heading is beside the plan's course of this tick. Returns the lean the plan has for this tick. */
float alg_side(const alg_plan_t *ahead, float heading_off, float speed, float limit, float limit_common, float *opposed_acc, float *common_acc)
{
    const int32_t *now = rd.ref[ALG_ROLL_DELAY - 1];
    int32_t e[15];
    e[0] = a.xrc[0] - now[T_LEAN]; e[1] = a.xrc[1] - now[T_LEAN_RATE]; e[2] = a.xrc[2] - now[T_APART]; e[3] = a.xrc[3] - now[T_APART_ACC];
    e[4] = q_of(heading_off); e[5] = rd.xc[1] - now[T_TURN_RATE]; e[6] = rd.xc[3] - now[T_COMMON_ACC];
    for (int i = 0; i < ALG_ROLL_DELAY; i++) { /* K's column 7 + i is the command of ALG_ROLL_DELAY - i ticks ago; h[j] is that of j + 1 ticks ago */
        e[7 + i] = a.h[ALG_ROLL_DELAY - 1 - i] - rd.ref[ALG_ROLL_DELAY - 1 - i][T_ASK_APART];
        e[7 + ALG_ROLL_DELAY + i] = rd.hc[ALG_ROLL_DELAY - 1 - i] - rd.ref[ALG_ROLL_DELAY - 1 - i][T_ASK_COMMON];
    }
    int row = (int)((speed - ALG_T_SPEED_FIRST) * (1.0f / ALG_T_SPEED_STEP) + 0.5f);
    row = row < 0 ? 0 : row >= ALG_T_SPEEDS ? ALG_T_SPEEDS - 1 : row;
    const float asked[2] = {ahead->ask_apart, ahead->ask_common}, most[2] = {limit, limit_common};
    float out[2];
    for (int k = 0; k < 2; k++) {
        int64_t s = 0;
        for (int j = 0; j < 15; j++) { s += (int64_t)ALG_T_K[row][k][j] * e[j]; }
        out[k] = f_of(bound(narrow((int64_t)q_of(asked[k]) - SHR(s, ALG_T_K_SH)), q_of(most[k])));
    }
    *opposed_acc = out[0];
    *common_acc = out[1];
    const float lean = f_of(now[T_LEAN]);
    for (int i = ALG_ROLL_DELAY - 1; i > 0; i--) { for (int j = 0; j < T_REFS; j++) { rd.ref[i][j] = rd.ref[i - 1][j]; } }
    const float told[T_REFS] = {ahead->lean, ahead->lean_rate, ahead->apart, ahead->apart_acc, ahead->turn_rate, ahead->common_acc, ahead->ask_apart, ahead->ask_common};
    for (int j = 0; j < T_REFS; j++) { rd.ref[0][j] = q_of(told[j]); }
    return lean;
}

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

/* 3.7.0 (F28), set 8: the guard's eye is on what the law itself is off by. Until 3.6.0 the guard looked at the body's rate against nothing: a planned brake of 9 deg tips the
   body at 45 deg/s one way and then the other, a start does, a catch after the wheel stuck does, and five such crossings of 15 deg/s in a row were "it swings": the old law
   took the robot back for a second in 11 of 11 fast legs of flight 11 and after the planned brakes, and a strike while it stood made it gentle for a minute. Here it is the
   observer's own estimate (no sensor's noise) less what the plan asks in this tick: its lean and the rate that lean changes at. A planned lean, however hard, is nothing in
   it. A fault is a swing that does not die away: the rate it is off by goes beyond `most` to one side and the other, half swing after half swing, each within STRAY_TICKS
   of the one before and none smaller than STRAY_KEEPS of the one before it, `swings` times in a row (bit 0 front to back, bit 1 sideways). A catch rings down, each half
   swing about half of the last, and is never counted beyond two. (How far off the plan the body is says nothing: a plan's lean comes on in an eighth of a second and
   the body takes three to follow, so every hard brake is 9 deg and 60 deg/s "off" for a moment: tried, and it struck in every one.)
   Called every tick, after alg_pitch and alg_roll. */
#ifndef STRAY_TICKS
#define STRAY_TICKS 120u /* 0.6 s */
#endif
#ifndef STRAY_KEEPS
#define STRAY_KEEPS 52429 /* 0.8, in 1/65536 */
#endif
uint8_t alg_strays(float most, float most_sideways, uint8_t swings)
{
    const int32_t limit[2] = {q_of(most), q_of(most_sideways)};
    uint8_t out = 0u;
    for (int i = 0; i < 2; i++) {
        const int32_t r = a.off_rate[i], size = r < 0 ? -r : r;
        const int8_t side = r > limit[i] ? 1 : r < -limit[i] ? -1 : 0;
        if (a.stray_ago[i] < 255u) { a.stray_ago[i]++; }
        if (a.stray_ago[i] > STRAY_TICKS) { a.stray_n[i] = 0u; a.stray_side[i] = 0; a.stray_last[i] = a.stray_peak[i] = 0; }
        if (side != 0) {
            if (side != a.stray_side[i]) { /* a half swing begins: was the one before as large as the one before it? */
                const bool kept = a.stray_peak[i] >= (int32_t)(((int64_t)a.stray_last[i] * STRAY_KEEPS) >> Q);
                a.stray_n[i] = a.stray_side[i] != 0 && kept ? (uint8_t)(a.stray_n[i] + 1u) : 1u;
                a.stray_last[i] = a.stray_peak[i];
                a.stray_peak[i] = 0;
                a.stray_side[i] = side;
                a.stray_ago[i] = 0u;
            }
            if (size > a.stray_peak[i]) { a.stray_peak[i] = size; }
        }
        if (a.stray_n[i] >= swings) { out |= (uint8_t)(1u << i); a.stray_n[i] = 0u; }
    }
    return out;
}

float alg_stray(int which) { return f_of(a.stray_peak[which] > a.stray_last[which] ? a.stray_peak[which] : a.stray_last[which]); }
