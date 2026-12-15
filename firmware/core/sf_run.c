/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "sf_run.h"

#include <string.h>

static int32_t abs32(int32_t v) { return v < 0 ? -v : v; }
static int32_t max32(int32_t a, int32_t b) { return a > b ? a : b; }

int32_t angle_diff_cd(int32_t a, int32_t b)
{
    int32_t d = (a - b) % 36000;
    if (d > 18000) { d -= 36000; }
    if (d < -18000) { d += 36000; }
    return d;
}

/* Counts ticks in a row for which a condition holds; true once it reaches n. */
static bool in_a_row(uint16_t *counter, bool condition, uint16_t n)
{
    if (!condition) {
        *counter = 0;
        return false;
    }
    if (*counter < UINT16_MAX) { (*counter)++; }
    return *counter >= n;
}

void sf_run_begin(sf_run_t *s, int32_t roll_start_cd)
{
    memset(s, 0, sizeof *s);
    s->phase = SF_PHASE_STARTING;
    s->roll_start_cd = roll_start_cd;
}

/* SF-8: sensor missing, frozen or jumping. */
static bool sensor_bad(sf_run_t *s, const sf_sample_t *in)
{
    if (!in->sample_new) {
        return in_a_row(&s->n_missing, true, SF8_MISSING_TICKS);
    }
    s->n_missing = 0;
    bool bad = false;
    if (s->have_last) {
        bool same = in->gyro_raw[0] == s->last_gyro[0] && in->gyro_raw[1] == s->last_gyro[1]
                 && in->gyro_raw[2] == s->last_gyro[2];
        /* 20 samples in a row with the same three readings: 19 repeats. */
        if (in_a_row(&s->n_same, same, SF8_FROZEN_SAMPLES - 1)) { bad = true; }
        if (abs32(angle_diff_cd(in->roll_cd, s->last_roll_cd)) > SF8_JUMP_CD
            || abs32(angle_diff_cd(in->pitch_cd, s->last_pitch_cd)) > SF8_JUMP_CD) {
            bad = true;
        }
    }
    s->have_last = true;
    memcpy(s->last_gyro, in->gyro_raw, sizeof s->last_gyro);
    s->last_roll_cd = in->roll_cd;
    s->last_pitch_cd = in->pitch_cd;
    return bad;
}

/* SF-14 and the end of the soft start (CT-13). True: held, stop. */
static bool held_start(sf_run_t *s, const sf_sample_t *in)
{
    if (s->phase != SF_PHASE_STARTING) { return false; }
    int32_t opposed_x2 = abs32((int32_t)in->fly_a - (int32_t)in->fly_b);
    bool moved = abs32(in->roll_cd - s->roll_start_cd) >= SOFT_ANSWER_ROLL_CD;
    bool calm = in_a_row(&s->n_calm, opposed_x2 < SOFT_CALM_OPPOSED_X2, SOFT_CALM_TICKS);
    if (moved || calm) {
        s->phase = SF_PHASE_RUNNING; /* the body answered */
        return false;
    }
    if (s->t < SF14_FAST_TICKS && opposed_x2 >= SF14_OPPOSED_X2) { return true; }
    return s->t >= SF14_LIMIT_TICKS;
}

fw_reason_t sf_run_step(sf_run_t *s, const sf_sample_t *in)
{
    fw_reason_t reason = REASON_NONE;

    /* Every counter is updated every tick; the first rule that trips, in this
     * fixed order, names the reason. */
    bool sensor = sensor_bad(s, in);
    bool tilt = in_a_row(&s->n_tilt,
                         abs32(in->roll_cd - in->zero_roll_cd) > SF1_TILT_CD
                             || abs32(angle_diff_cd(in->pitch_cd, in->zero_pitch_cd)) > SF1_TILT_CD,
                         SF1_TICKS);
    bool held = held_start(s, in);

    int32_t fly = max32(abs32(in->fly_a), abs32(in->fly_b));
    bool fly_fast = in_a_row(&s->n_fly_fast, fly >= SF3_FAST, SF3_FAST_TICKS);
    bool fly_high = in_a_row(&s->n_fly_high, fly >= SF3_HIGH, SF3_HIGH_TICKS);
    bool fly_cmd = in_a_row(&s->n_fly_cmd,
                            max32(abs32(in->cmd_a), abs32(in->cmd_b)) >= FLY_CMD_MAX, SF4_TICKS);

    int32_t drive = abs32(in->drive);
    bool drive_fast = in_a_row(&s->n_drive_fast, drive > SF5_FAST, SF5_FAST_TICKS);
    bool drive_high = in_a_row(&s->n_drive_high, drive > SF5_HIGH, SF5_HIGH_TICKS);
    bool drive_cmd = in_a_row(&s->n_drive_cmd, abs32(in->cmd_drive) >= DRIVE_CMD_MAX, SF5_CMD_TICKS);

    bool battery = in_a_row(&s->n_battery, in->battery_mv < SF2_STOP_MV, SF2_TICKS);
    bool late = in_a_row(&s->n_late,
                         in->start_delay_us > SF9_START_LATE_US || in->prev_duration_us > SF9_DURATION_US,
                         SF9_TIMES);

    if (sensor) { reason = REASON_SENSOR; }
    else if (tilt) { reason = REASON_TILT; }
    else if (held) { reason = REASON_HELD; }
    else if (fly_fast || fly_high) { reason = REASON_FLY_SPEED; }
    else if (fly_cmd) { reason = REASON_FLY_CMD; }
    else if (drive_fast || drive_high) { reason = REASON_DRIVE_SPEED; }
    else if (drive_cmd) { reason = REASON_DRIVE_CMD; }
    else if (battery) { reason = REASON_BATTERY; }
    else if (late) { reason = REASON_LATE; }

    if (s->t < UINT16_MAX) { s->t++; }
    return reason;
}

uint16_t sf_run_authority_permille(const sf_run_t *s)
{
    if (s->t >= SOFT_RAMP_TICKS) { return 1000; }
    return (uint16_t)(((uint32_t)s->t * 1000u) / SOFT_RAMP_TICKS);
}

bool sf_run_opposed_bounded(const sf_run_t *s)
{
    return s->phase == SF_PHASE_STARTING;
}
