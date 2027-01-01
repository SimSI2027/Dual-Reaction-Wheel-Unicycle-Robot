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
    int32_t  stored_roll_cd;              /* 3.1.2: the stored zero sideways; zero_roll_cd is where it balanced last, within BALANCE_REACH_CD of it */
    int32_t  zero_roll_cd, zero_pitch_cd; /* the zeros in use */
    int16_t  fly_a, fly_b;             /* flywheel units */
    int16_t  drive;                    /* drive units */
    int16_t  cmd_a, cmd_b, cmd_drive;  /* motor commands */
    int16_t  cmd_drive_max;            /* 3.6.0 (CT-54): the drive command's limit in that tick; 0: DRIVE_CMD_MAX */
    int16_t  gyro_raw[3];              /* raw sensor counts, before any correction */
    uint8_t  cmd_tens;       /* 3.8.0 (F29): tens of ticks the drive's command may be at its limit; 0: SF5_CMD_TICKS */
    uint8_t  fly_more;       /* 3.8.0: units SF-3's three speeds are higher by; bit 7: a limit run under set 9, SF3_LIMIT_FAST at once and SF3_LIMIT_HIGH for half a second */
    uint8_t  tilt_deg;       /* 3.8.0: deg of SF-1 front to back where it is SF1_TILT_CD; 0: that */
    bool     limit_run;      /* 3.7.0: a limit run is under way (command 69): SF-1 at SF1_LIMIT_PITCH_CD front to back and SF1_LIMIT_ROLL_CD sideways, SF-5 at SF5_LIMIT_FAST and SF5_LIMIT_HIGH */
    bool     driving;        /* told to drive forward or back (PR-10) */
    bool     swept;          /* 2.3.0: the law sweeps the body round, or rolls back from a wall it felt, or did so 0.3 s ago: SF-21 waits */
    bool     sample_new;     /* a sample came, and it is one a body can have made (core/sample.c) */
    bool     false_edge;     /* an edge on the ready line that was none */
    uint16_t battery_mv;
    uint16_t start_delay_us;           /* data-ready edge to the start of this step */
    uint16_t prev_duration_us;         /* how long the previous step took */
} sf_sample_t;

typedef enum { SF_PHASE_STARTING = 0, SF_PHASE_RUNNING = 1 } sf_phase_t;
/* The held start (CT-13), while the phase is STARTING. In the hand: gentle, the wheels within small bounds, and the law gives way to where
 * it is held. Free: it fell, the law brings it upright (the catch); so it is while it runs. */
typedef enum { SF_STAGE_FREE = 0, SF_STAGE_IN_HAND = 1 } sf_stage_t;

typedef struct {
    uint16_t n_tilt, n_battery, n_fly_fast, n_fly_high, n_fly_cmd;
    uint16_t n_drive_fast, n_drive_high, n_drive_cmd;
    uint16_t n_effort;                 /* SF-5, third clause: ticks of work without an answer ... */
    int32_t  effort_pitch_cd;          /* ... and the pitch they began at */
    uint16_t drive_grace;              /* ticks for which it still counts as told to drive */
    uint16_t n_missing, n_same, n_late;
    uint8_t  bad_ticks[SF8_WINDOW_TICKS / 8]; /* one bit a tick of the last second: no sample, or a doubtful one */
    uint8_t  bad_at, n_bad;
    uint16_t n_fly_long, n_no_answer;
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
    /* the held start: the last 0.1 s, sideways [0] and front to back [1] */
    int32_t  past_lean_cd[2][HELD_PAST];  /* the angle from its zero */
    int16_t  past_wheel[HELD_PAST];       /* A - B */
    uint16_t n_free, n_held, n_good;
    uint16_t n_stage;                  /* ticks in this stage */
    uint8_t  stage;                    /* sf_stage_t */
    bool     felt;                     /* hands were felt in a catch */
    bool     gave_way;                 /* in the hand a wheel has been at half its bound: the law's target is where hands hold it */
    int32_t  balance_cd;               /* 3.1.2: where it balances sideways, from the zero it was started with: 0 until the catch shows another */
    bool     last_try;                 /* the one try before the start is given up has been made */
} sf_run_t;

/* Call at the start (the tick the motors come on), with the angles of that tick. */
void sf_run_begin(sf_run_t *s, int32_t roll_start_cd, int32_t pitch_start_cd);

/* 2.4.0: after sf_run_begin, with each lean from its zero and what it moved in the last 0.1 s (0.01 deg): a body that already leaves its zero at
 * HELD_FALLS_CDS or faster is caught from the first tick, not felt for first. */
void sf_run_leaving(sf_run_t *s, int32_t lean_roll_cd, int32_t moved_roll_cd, int32_t lean_pitch_cd, int32_t moved_pitch_cd);

/* One tick. Returns REASON_NONE, or the reason to stop in this same tick. */
fw_reason_t sf_run_step(sf_run_t *s, const sf_sample_t *in);

/* CT-13: share of full authority, 0 to 1000, ramping over SOFT_RAMP_TICKS. */
uint16_t sf_run_authority_permille(const sf_run_t *s);
/* CT-13: true while the body may be in the hand: the wheels' speeds must be held within their bounds. */
bool sf_run_opposed_bounded(const sf_run_t *s);
/* CT-13: that bound for |A - B|, units. */
int16_t sf_run_opposed_bound(const sf_run_t *s);
/* CT-13: what the law does about where the body is held. Running: SF_STAGE_FREE. */
sf_stage_t sf_run_stage(const sf_run_t *s);
/* 3.1.2: where the start found it to balance sideways, 0.01 deg from in->zero_roll_cd; 0: where it was believed to. */
int16_t sf_run_balance_cd(const sf_run_t *s);

/* Smallest signed difference of two angles on the full circle, 0.01 deg. */
int32_t angle_diff_cd(int32_t a, int32_t b);

#endif
