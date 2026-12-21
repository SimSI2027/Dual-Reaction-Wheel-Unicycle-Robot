/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The safety rules that apply while the motors are on (04-safety: SF-1 to
 * SF-5, SF-8, SF-9, SF-14, SF-21) and the soft-start phase they depend on (CT-13).
 * Pure logic: one call per tick, integers only, no hardware. The supervisor
 * (supervisor.c) owns the mode and adds the link rules; the replay test (R1)
 * feeds recorded runs straight into this file.
 */
#ifndef SF_RUN_H
#define SF_RUN_H

#include "fw_defs.h"

/* What one tick sees. Commands are the ones last written to the outputs. */
typedef struct {
    int32_t  roll_cd, pitch_cd;        /* attitude, 0.01 deg */
    int32_t  turned_cd;                /* pitch by the gyro alone since the motors came on */
    int32_t  zero_roll_cd, zero_pitch_cd; /* the zeros in use */
    int16_t  fly_a, fly_b;             /* flywheel units */
    int16_t  drive;                    /* drive units */
    int16_t  cmd_a, cmd_b, cmd_drive;  /* motor commands */
    int16_t  gyro_raw[3];              /* raw sensor counts, before any correction */
    bool     driving;        /* told to drive forward or back (PR-10) */
    bool     sample_new;     /* a sample came, and it is one a body can have made (core/sample.c) */
    bool     false_edge;     /* an edge on the ready line that was none */
    uint16_t battery_mv;
    uint16_t start_delay_us;           /* data-ready edge to the start of this step */
    uint16_t prev_duration_us;         /* how long the previous step took */
} sf_sample_t;

typedef enum { SF_PHASE_STARTING = 0, SF_PHASE_RUNNING = 1 } sf_phase_t;

typedef struct {
    uint16_t n_tilt, n_battery, n_fly_fast, n_fly_high, n_fly_cmd;
    uint16_t n_drive_fast, n_drive_high, n_drive_cmd;
    uint16_t n_effort;                 /* SF-5, third clause: ticks of work without an answer ... */
    int32_t  effort_pitch_cd;          /* ... and the pitch they began at */
    uint16_t drive_grace;              /* ticks for which it still counts as told to drive */
    uint16_t n_missing, n_same, n_late;
    uint8_t  bad_ticks[SF8_WINDOW_TICKS / 8]; /* one bit a tick of the last second: no sample, or a doubtful one */
    uint8_t  bad_at, n_bad;
    uint16_t n_fly_long, n_no_answer, n_wheel_free;
    bool     have_last;
    int16_t  last_gyro[3];
    int32_t  last_roll_cd, last_pitch_cd;
    /* SF-21, in 1/16 of 0.01 deg/s */
    bool     have_wheel;
    int16_t  wheel_last;
    int32_t  wheel_pitch_cd, wheel_step_cd; /* pitch of the last tick, and how far it had moved in that tick */
    int32_t  pushed, expected, answered;    /* by the wheel; by wheel and gravity; what the pitch rate did */
    /* soft start */
    sf_phase_t phase;
    uint16_t t;                        /* ticks since the start; 0 in the first motor tick */
    int32_t  roll_start_cd, pitch_start_cd;
    uint16_t n_calm, n_run_up;
    int32_t  apart_start, lean_sum_cd, roll_past_cd[SF14_RATE_TICKS]; /* SF-14: A - B at the start, the lean added up, the roll of the last ticks */
} sf_run_t;

/* Call at the start (the tick the motors come on), with the angles of that tick. */
void sf_run_begin(sf_run_t *s, int32_t roll_start_cd, int32_t pitch_start_cd);

/* One tick. Returns REASON_NONE, or the reason to stop in this same tick. */
fw_reason_t sf_run_step(sf_run_t *s, const sf_sample_t *in);

/* CT-13: share of full authority, 0 to 1000, ramping over SOFT_RAMP_TICKS. */
uint16_t sf_run_authority_permille(const sf_run_t *s);
/* CT-13: true while the opposed flywheel speed must be held within the bound. */
bool sf_run_opposed_bounded(const sf_run_t *s);

/* Smallest signed difference of two angles on the full circle, 0.01 deg. */
int32_t angle_diff_cd(int32_t a, int32_t b);

#endif
