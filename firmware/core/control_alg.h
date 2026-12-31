/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* 3.2.0 (F23): the algorithm (control_alg.c). Angles in deg from the stored zero, rates in deg/s, the drive wheel in counts a
   tick, the reaction wheels in units (encoder counts / 20), commands in PWM and units/s2. */
#ifndef CONTROL_ALG_H
#define CONTROL_ALG_H

#include <stdbool.h>
#include <stdint.h>

/* The numbers the lab may change, each within 30 % of the computed one (the owner's approval, F23), in per cent. RAM only. */
enum { ALG_TUNE_FIRM = 0, /* front to back: the answer to lean and tipping */
       ALG_TUNE_HOLD = 1, /* front to back: the answer to the wheel's speed and place */
       ALG_TUNE_SIDE = 2, /* sideways: the answer to lean and tipping */
       ALG_TUNE_HUM = 3,  /* the size of the hum */
       ALG_TUNES = 4 };

void  alg_init(void);
void  alg_start(void);
float alg_hum(void);                    /* PWM */

float alg_pitch(float pitch, float rate, float wheel, float plan_speed, float plan_acc, float place, float limit); /* the drive's command, PWM */
float alg_lean_per_acc(void);           /* 3.4.0: deg of lean for a count a tick per second, as computed: -c / w2 */
float alg_within(float share);          /* ... and a share of a computed number, held within ALG_TUNE_LEAST to ALG_TUNE_MOST per cent */
float alg_pitch_jerk(float jerk, float acc, float snap, float leans); /* 3.4.0 (set 5): the plan's change of acceleration in this tick, counts a tick per s2: the lean's rate and the wheel's speed that go with it are in the
                                           reference of the next alg_pitch (th'' = w2 th + c v'). Never called, or 0: the reference of 3.2.0. acc: the plan's acceleration; snap: the jerk's own change, counts a tick per s3: the command's
                                           reference holds what a drive slower than the law's and the lean's own acceleration ask of the wheel (ALG_RIDE_SLOW, ALG_RIDE_SNAP).
                                           leans: how much of the computed lean this robot needs for an
                                           acceleration (ALG_TUNE_LEAST to ALG_TUNE_MOST per cent; 1 with 0, 0, 0: the computed one).
                                           Returns the counts a tick the wheel is ahead of the plan's speed for the lean's rate */
void  alg_pitch_applied(float pwm);     /* what the drive was given in this tick, whoever asked */
void  alg_pitch_from(float pitch, float believed);
float alg_pitch_zero(void);             /* deg: where it finds the balance point, from the stored zero */
float alg_friction(void);               /* counts a tick per second: the drive's friction as the observer finds it */
float alg_friction_fed(void);

float alg_roll(float roll, float rate, float opposed, float lean_ref, float apart, float limit); /* the acceleration asked of A - B, units/s2 */
void  alg_roll_applied(float acc, float speed, float turn_rate);
void  alg_roll_from(float roll, float believed);
float alg_roll_zero(void);

/* 3.5.0 (F26), set 6: turning under the law (algorithm/turn.py; docs/ALGORITHM.md, chapter 6). */
#ifndef ALG_PULL_MOST
#define ALG_PULL_MOST 40.0f             /* units/s2: the most the pull is believed to be, either way (fitted: 10) */
#endif
#define ALG_AHEAD     4                 /* ticks a command of the reaction wheels acts late (ALG_ROLL_DELAY of the generated numbers) */
#define ALG_HAND_OVER 15.0f             /* counts a tick (0.20 m/s): below, the tyre's patch sticks and slides and turns keep their rules (ALG_T_HAND_OVER, rounded) */
typedef struct {
    float lean, lean_rate;              /* deg, deg/s: tan(lean) = v x turn rate / g */
    float apart, apart_acc;             /* units, units/s2: A - B, which leans the body in and stands it up again */
    float turn_rate, common_acc;        /* deg/s; units/s2 of A + B: the heading's own equation along the plan (the tie, and the pull) */
    float ask_apart, ask_common;        /* units/s2: the two commands that are fed forward */
} alg_plan_t;
void  alg_round(float heading, float rate, float common, bool rolls); /* the observer round: heading, turn rate, A + B, its acceleration, the pull */
void  alg_round_applied(float acc, float speed);
float alg_pull(void);                   /* units/s2 of A + B that rolling straight winds the wheels up by, as the observer finds it */
float alg_heading(void);                /* deg */
float alg_turn_price(float speed);      /* units of A + B a degree of heading costs at this speed, counts a tick: the tie of chapter 6 */
void  alg_side_plan(float rate, float rate1, float rate2, float speed, float apart, bool begins, alg_plan_t *ahead); /* the plan's turn rate and its derivatives -> what the model says goes with it */
float alg_side(const alg_plan_t *ahead, float heading_off, float speed, float limit, float limit_common, float *opposed_acc, float *common_acc);

/* The guard's eye: the size of the body's rate, smoothed over a quarter of a second. Bit 0: front to back it is above `most` deg/s; bit 1: sideways above
   `most_sideways`. Called every tick. */
uint8_t alg_shakes(float pitch_rate, float roll_rate, float most, float most_sideways);
/* 3.3.0 (F24): the guard's eye of the set that always answers. A hard start, a shove and a stop are large rates one way; a robot this law does not fit swings
   to and fro, further each time. So it counts how often the rate goes beyond `most` on one side and then on the other, each within SWING_TICKS of the last.
   The same bits, once `swings` were counted. Called every tick. */
uint8_t alg_swings(float pitch_rate, float roll_rate, float most, float most_sideways, uint8_t swings);
float alg_shake(int which); /* 0: front to back, 1: sideways; deg/s */
/* 3.7.0 (F28), set 8: the guard's eye on what the law itself is off by: the observer's rate less the rate the plan's lean changes at. Bit 0 front to back, bit 1
   sideways: it swings beyond `most`, `swings` half swings in a row of which none is smaller than the one before. Called every tick, after alg_pitch and alg_roll. */
float alg_acc_per_lean(void); /* 3.7.0: counts a tick per s of planned acceleration that go with a degree of lean: w2 / -c */
#ifdef ALG_TWO_LAWS
void alg_law(uint8_t which); /* front to back, 0: the law of 3.2.0 to 3.7.0, computed for a drive of 34 ms; 1: the law for the drive under load, 80 to 148 ms (algorithm/both.py; PC only) */
uint8_t alg_law_is(void);
#endif
uint8_t alg_strays(float most, float most_sideways, uint8_t swings);
float alg_stray(int which); /* deg/s: the largest rate of the last half swing */

#endif
