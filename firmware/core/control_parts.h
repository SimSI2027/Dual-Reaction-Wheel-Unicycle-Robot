/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Between the three files of the control law: control.c (balance, drive,
 * motor outputs), control_turn.c (heading and turns), control_zero.c (balance
 * point and calibration). Nobody else includes this. The public side is
 * modules.h; the derivation is docs/firmware/CONTROL.md.
 */
#ifndef CONTROL_PARTS_H
#define CONTROL_PARTS_H

#include "fw_math.h"

#include "joystick.h"
#include "modules.h"

#define DT       0.005f /* s, one tick */
#define FALL     68.0f  /* 1/s2: how fast the body falls sideways, data pack: w2r */
#define REACTION 0.75f  /* deg/s2 of roll per unit/s2 of A - B, data pack: kr */

/* What one tick looks like to all three parts. Speeds are in reaction-wheel units (encoder counts / 20). */
typedef struct {
    const attitude_t *att;
    float opposed;          /* A - B: leans the body */
    float common;           /* A + B: turns it */
    float drive;            /* drive wheel, counts per tick */
    bool  running;          /* the soft start is over */
    bool  run_started;      /* first tick of a run */
    joy_cmd_t joy;          /* what the joystick asks for */
    uint16_t features;
    const uint32_t *gain;
    const uint16_t *belt;   /* BELT_SLACK, BELT_STEP */
} view_t;

/* F3 event identifiers of this part (02-protocol). */
enum { EVENT_TURN_BEGUN = 4, EVENT_TURN_ENDED = 5, EVENT_CALIBRATION = 6 };
void control_event(uint8_t id, float a, float b, float c); /* rounded and limited to 16 bits */

/* control_turn.c: the change of A + B it wants, units/s per second. */
void  turn_init(void);
float turn_step(const view_t *v);
void  turn_abort(const view_t *v);      /* the motors went off */

/* control_zero.c */
void  zero_init(void);
void  zero_step(const view_t *v, bool still_wanted); /* estimate, roll target, calibration; still_wanted: no drive, no turn */
void  zero_abort(void);
float zero_roll_target(void);           /* deg */
float zero_pitch_target(void);          /* deg */
uint16_t zero_flags(void);

static inline float clampf(float x, float limit) { return x > limit ? limit : x < -limit ? -limit : x; }
static inline float towards(float x, float target, float step) { return x + clampf(target - x, step); }

#endif
