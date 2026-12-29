/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The algorithm's page (web/site/algorithm): the live bench of algorithm/live, that is the firmware's own C code round the robot fitted to the flown recordings, for the browser.
 * Both files are taken in whole and unchanged; what stands here only looks into them: what the observer believes, and what each part of the law asks for.
 */
#include "../../algorithm/live/live.c"

/* Who has the robot: the firmware asks the law in every tick, and commands what it asked only while the guard leaves it the robot. Its two functions get
   another name here, and what stands in front of them compares the command asked with the command given. */
#define alg_pitch law_pitch
#define alg_pitch_applied law_pitch_applied
#include "../../firmware/core/control_alg.c"
#undef alg_pitch
#undef alg_pitch_applied

static float asked;
static int32_t law_has;
float alg_pitch(float pitch, float rate, float wheel, float plan_speed, float plan_acc, float place, float limit)
{
    asked = law_pitch(pitch, rate, wheel, plan_speed, plan_acc, place, limit);
    return asked;
}
void alg_pitch_applied(float pwm) { law_has = pwm == asked; law_pitch_applied(pwm); }

#define EXPORT(name) __attribute__((export_name(#name))) name

uint8_t control_hold(void);
void sim_geometry(double metres, double height);
void sim_sensor_known(double roll, double pitch);

enum { ROWS = 64 };
static double params[sizeof(robot_t) / sizeof(double)], world[8], rows[ROWS * COLUMNS], seen[16];

double *EXPORT(params_at)(void) { return params; }
double *EXPORT(world_at)(void) { return world; }
double *EXPORT(rows_at)(void) { return rows; }
double *EXPORT(seen_at)(void) { return seen; }
int32_t EXPORT(params_count)(void) { return (int32_t)(sizeof params / sizeof *params); }
int32_t EXPORT(columns)(void) { return COLUMNS; }

/* Switched on in the hand, so far off its balance point (deg), as algorithm/live/bench.py does it. */
void EXPORT(power_on)(double roll, double pitch, double delay, uint32_t seed, double known_roll, double known_pitch)
{
    live_reset(0, params, world, world[0] + roll, world[1] + pitch, delay, seed, 0, 0);
    sim_geometry(PI * 0.066 / 3117, SENSOR_HEIGHT);
    sim_sensor_known(known_roll, known_pitch);
    live_power_on();
}

int32_t EXPORT(run)(int32_t ticks) { return live_run(ticks > ROWS ? ROWS : ticks, rows); }
void EXPORT(hold)(int32_t held) { live_hold(held); }
void EXPORT(steer)(int32_t angle) { live_stick(angle); }
void EXPORT(push)(double roll, double pitch, double yaw, int32_t ticks) { live_push(roll, pitch, yaw, ticks); }
int32_t EXPORT(has)(void) { return law_has; }
int32_t EXPORT(set_of_hold)(void) { return control_hold(); }

/* One byte of a frame at a time: the page needs no memory of its own in here. */
static uint8_t frame[16];
static int32_t frame_length;
void EXPORT(byte)(int32_t b) { if (frame_length < (int32_t)sizeof frame) { frame[frame_length++] = (uint8_t)b; } }
int32_t EXPORT(send)(void) { const int32_t n = frame_length; frame_length = 0; return live_send(frame, n); }

/* A weight on one side: the body stays where it is in this moment, and its balance point is another from now on (deg). */
void EXPORT(weight)(double roll, double pitch)
{
    w.balance[0] += roll; w.s.ph -= roll;
    w.balance[1] += pitch; w.s.th -= pitch;
}

/* What the observer believes after the last tick, and the command front to back in its parts, PWM. */
void EXPORT(look)(void)
{
    for (int i = 0; i < 6; i++) { seen[i] = f_of(a.xc[i]); }         /* pitch from its balance point, rate, speed, driver, friction, balance point */
    seen[6] = f_of(a.u1);
    for (int i = 0; i < 5; i++) { seen[7 + i] = f_of(a.xrc[i]); }    /* roll from its balance point, rate, A - B, acceleration arriving, balance point */
    const double one = (double)((int64_t)1 << ALG_P_K_SH);
    seen[12] = -ALG_P_K[0] / one * seen[0];                          /* the answer to the lean */
    seen[13] = -ALG_P_K[1] / one * seen[1];                          /* ... and to the tipping */
    seen[14] = w.balance[0]; seen[15] = w.balance[1];                /* where this robot really balances */
}
