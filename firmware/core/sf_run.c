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

void sf_run_begin(sf_run_t *s, int32_t roll_start_cd, int32_t pitch_start_cd)
{
    memset(s, 0, sizeof *s);
    s->phase = SF_PHASE_STARTING;
    s->roll_start_cd = roll_start_cd;
    s->pitch_start_cd = pitch_start_cd;
}

/* SF-8: sensor missing, frozen or jumping. */
static bool sensor_bad(sf_run_t *s, const sf_sample_t *in)
{
    /* S7: the share of bad ticks in the last second */
    uint8_t *byte = &s->bad_ticks[s->bad_at / 8u];
    const uint8_t bit = (uint8_t)(1u << (s->bad_at % 8u));
    if ((*byte & bit) != 0u) { s->n_bad--; *byte &= (uint8_t)~bit; }
    if (!in->sample_new || in->false_edge) { s->n_bad++; *byte |= bit; }
    s->bad_at = (uint8_t)((s->bad_at + 1u) % SF8_WINDOW_TICKS);
    bool bad = s->n_bad > SF8_WINDOW_MAX;

    if (!in->sample_new) {
        return in_a_row(&s->n_missing, true, SF8_MISSING_TICKS) || bad;
    }
    s->n_missing = 0;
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

/*
 * Whose push was it? A free body obeys  d(rate)/dt = FALL (lean - balance) + REACTION d(A - B)/dt,  so since the start
 *     rate = FALL * sum(lean) * tick + REACTION * (change of A - B)
 * if it balances where it stood when the motors came on. What is missing from that went into hands. A body that was let go a little off
 * its balance point is short of it too, by FALL * that * time: so much is allowed for (SF14_OFF_CD). True: at least half of what the
 * wheels gave is missing even so. All in 0.0001 deg/s.
 */
static bool wheels_into_hands(sf_run_t *s, const sf_sample_t *in)
{
    const int32_t apart = (int32_t)in->fly_a - (int32_t)in->fly_b;
    if (s->t == 0u) {
        s->apart_start = apart;
        s->lean_sum_cd = 0;
        for (int i = 0; i < SF14_RATE_TICKS; i++) { s->roll_past_cd[i] = in->roll_cd; }
    }
    s->lean_sum_cd += in->roll_cd - s->roll_start_cd;
    const int32_t wheels = 100 * SF14_REACTION_CD * (apart - s->apart_start);
    const int32_t gravity = SF14_FALL * 100 / (int32_t)TICK_HZ * s->lean_sum_cd;
    const int32_t rate = 100 * (int32_t)TICK_HZ / SF14_RATE_TICKS * (in->roll_cd - s->roll_past_cd[s->t % SF14_RATE_TICKS]);
    s->roll_past_cd[s->t % SF14_RATE_TICKS] = in->roll_cd;
    const int32_t missing = wheels + gravity - rate, allowed = SF14_FALL * 100 / (int32_t)TICK_HZ * SF14_OFF_CD * (int32_t)s->t;
    return (wheels < 0 ? -missing : missing) - allowed >= abs32(wheels) / 2;
}

/* SF-14 and the end of the soft start (CT-13). True: held, stop. */
static bool held_start(sf_run_t *s, const sf_sample_t *in)
{
    /* Hands that give way let the body answer and hold it all the same: the wheels then run up against them, to SF-3's limit or to a fall
       when they open (F2, Q48). A free start gets there too, when it begins off its balance point (2026-12-20: three of them were stopped
       at 60): so the wheels' speed alone does not say it, but speed that the body's own motion does not account for (2.0.1). */
    const bool hands = s->t < SF14_RUN_UP_TICKS && wheels_into_hands(s, in);
    if (in_a_row(&s->n_run_up, hands && max32(abs32(in->fly_a), abs32(in->fly_b)) >= SF14_RUN_UP, SF14_RUN_UP_TIMES)) { return true; }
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

/*
 * SF-21: the drive wheel runs and the body does not answer, so the wheel is in
 * the air, slips, or somebody holds the robot. `expected` is what wheel and
 * gravity must have done to the pitch rate lately, `answered` what it did.
 */
static bool wheel_free(sf_run_t *s, const sf_sample_t *in)
{
    const int32_t lean = angle_diff_cd(in->pitch_cd, in->zero_pitch_cd);
    if (!s->have_wheel) {
        s->have_wheel = true;
        s->wheel_last = in->drive;
        s->wheel_pitch_cd = in->pitch_cd;
    }
    const int32_t step = angle_diff_cd(in->pitch_cd, s->wheel_pitch_cd);
    const int32_t push = -16 * SF21_PUSH_CD_S * ((int32_t)in->drive - s->wheel_last);
    s->pushed += push - s->pushed / SF21_FADE_TICKS;
    s->expected += push + 4 * lean - s->expected / SF21_FADE_TICKS; /* gravity: 49.4 / 200 * 16 = 4 */
    s->answered += 16 * (int32_t)TICK_HZ * (step - s->wheel_step_cd) - s->answered / SF21_FADE_TICKS;
    s->wheel_last = in->drive;
    s->wheel_pitch_cd = in->pitch_cd;
    s->wheel_step_cd = step;
    const int32_t size = abs32(s->expected), along = s->expected < 0 ? -s->answered : s->answered;
    const bool wheel = (s->pushed < 0) == (s->expected < 0) && abs32(s->pushed) >= 16 * SF21_EXPECTED_CD_S; /* a lean alone is not its business */
    return in_a_row(&s->n_no_answer, wheel && size >= 16 * SF21_EXPECTED_CD_S && along < size / 100 * SF21_ANSWER_PERCENT, SF21_TICKS);
}

/*
 * SF-5, third clause (Q29): the drive motor works hard and the pitch stays where
 * it was when that began. A weak motor that is told to drive over a heavy carpet
 * does the same for seconds; but there its torque has the body's weight against
 * it, so the body leans into the work. The lean alone would not do: in the air
 * the balance law drives towards it, too.
 */
static bool drive_in_vain(sf_run_t *s, const sf_sample_t *in)
{
    const int32_t lean = angle_diff_cd(in->pitch_cd, in->zero_pitch_cd); /* positive forward; the command is positive backward (HW-5) */
    const bool told = in->driving || s->drive_grace > 0u;
    if (in->driving) { s->drive_grace = SF5_EFFORT_GRACE; }
    else if (s->drive_grace > 0u) { s->drive_grace--; }
    const bool carpet = told && (in->cmd_drive < 0 ? lean : -lean) >= SF5_EFFORT_LEAN_CD;
    if (abs32(in->cmd_drive) < SF5_EFFORT || carpet) {
        s->n_effort = 0;
        return false;
    }
    if (s->n_effort == 0u || abs32(angle_diff_cd(in->pitch_cd, s->effort_pitch_cd)) > SF5_EFFORT_PITCH_CD) {
        s->effort_pitch_cd = in->pitch_cd;
        s->n_effort = 0;
    }
    return in_a_row(&s->n_effort, true, SF5_EFFORT_TICKS);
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
    bool starting = s->phase == SF_PHASE_STARTING;
    bool held = held_start(s, in);
    bool no_floor = wheel_free(s, in);
    bool raced = in_a_row(&s->n_wheel_free, starting && abs32(in->drive) > SF21_START_DRIVE
                              && (abs32(angle_diff_cd(in->pitch_cd, s->pitch_start_cd)) < SF21_START_PITCH_CD
                                  || abs32(in->turned_cd) < SF21_START_PITCH_CD), /* in the air the accelerometer misleads the pitch */
                          SF21_START_TICKS);

    int32_t fly = max32(abs32(in->fly_a), abs32(in->fly_b));
    bool fly_fast = in_a_row(&s->n_fly_fast, fly >= SF3_FAST, SF3_FAST_TICKS);
    bool fly_high = in_a_row(&s->n_fly_high, fly >= SF3_HIGH, SF3_HIGH_TICKS);
    if (fly >= SF3_LONG) { s->n_fly_long++; }
    else if (s->n_fly_long > 0u) { s->n_fly_long--; }
    bool fly_long = s->n_fly_long >= SF3_LONG_TICKS;
    bool fly_cmd = in_a_row(&s->n_fly_cmd,
                            max32(abs32(in->cmd_a), abs32(in->cmd_b)) >= FLY_CMD_MAX, SF4_TICKS);

    int32_t drive = abs32(in->drive);
    bool drive_fast = in_a_row(&s->n_drive_fast, drive > SF5_FAST, SF5_FAST_TICKS);
    bool drive_high = in_a_row(&s->n_drive_high, drive > SF5_HIGH, SF5_HIGH_TICKS);
    bool drive_cmd = in_a_row(&s->n_drive_cmd, abs32(in->cmd_drive) >= DRIVE_CMD_MAX, SF5_CMD_TICKS);
    bool in_vain = drive_in_vain(s, in);

    bool battery = in_a_row(&s->n_battery, in->battery_mv < SF2_STOP_MV, SF2_TICKS);
    bool late = in_a_row(&s->n_late,
                         in->start_delay_us > SF9_START_LATE_US || in->prev_duration_us > SF9_DURATION_US,
                         SF9_TIMES);

    if (sensor) { reason = REASON_SENSOR; }
    else if (tilt) { reason = REASON_TILT; }
    else if (held || raced || (no_floor && starting)) { reason = REASON_HELD; }
    else if (fly_fast || fly_high || fly_long) { reason = REASON_FLY_SPEED; }
    else if (fly_cmd) { reason = REASON_FLY_CMD; }
    else if (drive_fast || drive_high || no_floor || in_vain) { reason = REASON_DRIVE_SPEED; }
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
