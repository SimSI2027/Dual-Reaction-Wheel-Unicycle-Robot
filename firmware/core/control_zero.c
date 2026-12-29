/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The balance point (CT-14) and its calibration by command (CT-15).
 *
 * While the robot stands, its mean lean over a stretch is the balance point,
 * but for what the wheels gained meanwhile: the body obeys
 *     d(rate)/dt = FALL (lean - balance) + REACTION d(A - B)/dt
 * so over any stretch
 *     balance = mean(lean) - (change of rate - REACTION change of (A - B)) / (FALL time).
 * The estimate is a running mean of that, tick by tick.
 */
#include "control_parts.h"

#include <string.h>

#define ESTIMATE_FROM   400      /* calm ticks before it is believed: 2 s */
#define ESTIMATE_MEMORY 800.0f   /* ticks: 4 s */
#define CALM_LEAN       1.5f     /* deg from the target */
#define CALM_RATE       8.0f     /* deg/s */
#define SETTLE_TICKS    100      /* after a disturbance */
#define ESTIMATE_REACH  1.5f     /* deg from the zeros (CT-14) */
#define ROLL_REACH      (0.01f * (float)BALANCE_REACH_CD) /* 3.1.2: ... and sideways: a weight on one side moves it (F22) */
#define START_REACH     1.0f     /* deg from its goal that the roll target may begin at: where the hands hold the body */

/* Calibration: 5 s as 50 blocks of 0.1 s, the window moves on by a block. */
#define BLOCK_TICKS  20
#define BLOCKS       50
#define CAL_TICKS    3000        /* 15 s */
#define CAL_WHEEL    10.0f       /* units each wheel may change over the window */
#define CAL_SWAY     0.5f        /* deg, standard deviation */

typedef struct { float roll, roll_sq, pitch, wheel_a, wheel_b; } block_t;

static struct {
    float roll, pitch;           /* the estimate, deg; kept between runs */
    float target;                /* the roll the body is asked to take */
    int16_t seen_roll_cd, seen_pitch_cd; /* the zeros it started from */
    float mean, mean_pitch;
    int   calm;                  /* ticks, negative while it settles */
    float last_rate, last_opposed;
    int16_t found_cd;            /* 3.1.2: what the start has found so far (sup_out_t, balance_cd) */
    float began;                 /* deg: where it was believed to balance as the run began */
} z;

static struct {
    bool    active, refused;
    int     ticks, in_block, blocks, at;
    block_t sum, ring[BLOCKS];
} cal;

static void take_zeros(const settings_t *s)
{
    z.seen_roll_cd = s->zero_roll_cd;
    z.seen_pitch_cd = s->zero_pitch_cd;
    z.roll = z.target = 0.01f * (float)s->zero_roll_cd;
    z.pitch = 0.01f * (float)s->zero_pitch_cd;
    z.calm = -SETTLE_TICKS;
    z.began = z.roll;
    z.found_cd = 0;
}

void zero_init(void)
{
    memset(&z, 0, sizeof z);
    memset(&cal, 0, sizeof cal);
    take_zeros(settings_get());
}

float zero_roll_target(void) { return z.target; }
int16_t control_balances_at(void) { return (int16_t)fw_round(100.0f * z.began); }
float zero_pitch_target(void) { return 0.01f * (float)z.seen_pitch_cd; }
uint16_t zero_flags(void) { return (uint16_t)((cal.active ? FLAG_CALIBRATING : 0u) | (cal.refused ? FLAG_CAL_REFUSED : 0u)); }

void control_balance_point(int16_t *roll_cd, int16_t *pitch_cd)
{
    *roll_cd = (int16_t)fw_round(100.0f * z.roll);
    *pitch_cd = (int16_t)fw_round(100.0f * z.pitch);
}

/* ---- estimate and target ---- */

static void estimate(const view_t *v, bool still)
{
    const attitude_t *a = v->att;
    if (!still || fabsf(v->roll - z.target) > CALM_LEAN + ESTIMATE_REACH || fabsf(v->roll_rate) > CALM_RATE) {
        z.calm = -SETTLE_TICKS;
    } else {
        z.calm++;
    }
    if (z.calm > 0) {
        float n = fminf((float)z.calm, ESTIMATE_MEMORY);
        float now = v->roll - (v->roll_rate - z.last_rate - REACTION * (v->opposed_calm - z.last_opposed)) / (FALL * DT);
        z.mean = z.calm == 1 ? now : z.mean + (now - z.mean) / n;
        z.mean_pitch = z.calm == 1 ? a->pitch_deg : z.mean_pitch + (a->pitch_deg - z.mean_pitch) / n;
    }
    z.last_rate = v->roll_rate;
    z.last_opposed = v->opposed_calm;
    if (z.calm >= ESTIMATE_FROM) {
        const float zero_roll = 0.01f * (float)z.seen_roll_cd, zero_pitch = 0.01f * (float)z.seen_pitch_cd;
        z.roll = zero_roll + clampf(z.mean - zero_roll, ROLL_REACH);
        z.pitch = zero_pitch + clampf(z.mean_pitch - zero_pitch, ESTIMATE_REACH);
    }
}

/* ---- calibration ---- */

bool control_calibrate(void)
{
    if (cal.active) { return false; }
    memset(&cal, 0, sizeof cal);
    cal.active = true;
    return true;
}

bool control_calibrating(void) { return cal.active; }

static void cal_end(int outcome, float roll, float pitch)
{
    cal.active = false;
    cal.refused = outcome != 0;
    control_event(EVENT_CALIBRATION, (float)outcome, 100.0f * roll, 100.0f * pitch);
}

void zero_abort(void)
{
    if (cal.active) { cal_end(2, 0.0f, 0.0f); }
}

static void cal_block_done(const view_t *v)
{
    block_t s;
    memset(&s, 0, sizeof s);
    cal.ring[cal.at] = cal.sum;
    cal.at = (cal.at + 1) % BLOCKS;
    cal.blocks++;
    cal.in_block = 0;
    if (cal.blocks < BLOCKS) { return; }
    for (int i = 0; i < BLOCKS; i++) {
        s.roll += cal.ring[i].roll;
        s.roll_sq += cal.ring[i].roll_sq;
        s.pitch += cal.ring[i].pitch;
    }
    const block_t *first = &cal.ring[cal.at];
    const float n = (float)(BLOCKS * BLOCK_TICKS), zero_roll = 0.01f * (float)z.seen_roll_cd;
    const float a = 0.5f * (v->common + v->opposed), b = 0.5f * (v->common - v->opposed);
    const float mean = s.roll / n;
    if (fabsf(a - first->wheel_a) > CAL_WHEEL || fabsf(b - first->wheel_b) > CAL_WHEEL) { return; }
    if (s.roll_sq / n - mean * mean > CAL_SWAY * CAL_SWAY) { return; }
    const float roll = zero_roll + mean, pitch = s.pitch / n;
    if (!settings_set_zeros((int16_t)fw_round(100.0f * roll), (int16_t)fw_round(100.0f * pitch))) { /* over 2 deg off */
        cal_end(1, roll, pitch);
        return;
    }
    take_zeros(settings_get());
    cal_end(0, roll, pitch);
}

static void calibrate(const view_t *v, bool still)
{
    if (!v->joy.released || (control_turning() && !turn_own())) { zero_abort(); }
    if (!cal.active) { return; }
    if (++cal.ticks > CAL_TICKS) { cal_end(3, 0.0f, 0.0f); return; }
    if (!still) { cal.blocks = cal.in_block = 0; return; }
    if (cal.in_block == 0) {
        memset(&cal.sum, 0, sizeof cal.sum);
        cal.sum.wheel_a = 0.5f * (v->common + v->opposed);
        cal.sum.wheel_b = 0.5f * (v->common - v->opposed);
    }
    const float lean = v->att->roll_deg - 0.01f * (float)z.seen_roll_cd; /* small numbers: the squares stay exact */
    cal.sum.roll += lean;
    cal.sum.roll_sq += lean * lean;
    cal.sum.pitch += v->att->pitch_deg;
    if (++cal.in_block == BLOCK_TICKS) { cal_block_done(v); }
}

/* ---- one tick ---- */

void zero_step(const view_t *v, bool still)
{
    const settings_t *s = settings_get();
    if (s->zero_roll_cd != z.seen_roll_cd || s->zero_pitch_cd != z.seen_pitch_cd) {
        float roll = z.roll, pitch = z.pitch;
        bool adopted = fabsf(100.0f * roll - (float)s->zero_roll_cd) < 1.0f;
        take_zeros(s);
        if (adopted) { z.roll = z.target = roll; z.pitch = pitch; } /* command 24: the same numbers, unrounded */
    }
    if (!v->running && !v->starts) { z.began = z.roll; z.found_cd = 0; } /* the motors are off: the next start goes by what this one learned */
    if (v->starts && v->found_cd != z.found_cd) { /* 3.1.2: the body fell as one does that balances elsewhere: there it is to be */
        z.found_cd = v->found_cd;
        z.roll = z.target = z.began + 0.01f * (float)z.found_cd;
        z.calm = -SETTLE_TICKS;
    }
    if (v->run_started) {
        /* 2.0.1 (BD5, finding 3): a start is from hands that hold the body where it balances, and that is where the body is first asked to stay.
           The zeros and the estimate are a day or a place old; half a degree between them and the hands cost a sway of 0.6 deg and 20 units of
           wheel speed in every start. From there the target goes to its goal as before, and control.c's trim learns the rest.
           With feature bit 0 off the target is the zero and nothing else, as before. */
        if (v->features & 1u) { z.target = z.roll + clampf(v->roll - z.roll, START_REACH); }
        else { z.target = 0.01f * (float)s->zero_roll_cd; }
    }
    calibrate(v, still);
    estimate(v, still);
    if (still) {
        float goal = (v->features & 1u) ? z.roll : 0.01f * (float)s->zero_roll_cd;
        z.target = towards(z.target, goal, 0.001f * (float)v->gain[4] * DT);
    }
}
