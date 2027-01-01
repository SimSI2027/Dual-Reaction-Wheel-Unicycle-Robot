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
    s->stage = HELD_MOST_TICKS > 0 ? SF_STAGE_IN_HAND : SF_STAGE_FREE;
    s->roll_start_cd = roll_start_cd;
    s->pitch_start_cd = pitch_start_cd;
}

void sf_run_leaving(sf_run_t *s, int32_t lean_roll_cd, int32_t moved_roll_cd, int32_t lean_pitch_cd, int32_t moved_pitch_cd)
{
    const int32_t roll_away = (lean_roll_cd < 0 ? -moved_roll_cd : moved_roll_cd) * 10, pitch_away = (lean_pitch_cd < 0 ? -moved_pitch_cd : moved_pitch_cd) * 10;
    if (HELD_MOST_TICKS > 0 && (roll_away >= HELD_FALLS_CDS || pitch_away >= HELD_FALLS_CDS)) { s->stage = SF_STAGE_FREE; }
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

/* 3.1.2: the start goes on from another balance point (BALANCE_REACH_CD). */
static void balances_at(sf_run_t *s, const sf_sample_t *in, int32_t balance_cd)
{
    const int32_t stored = in->stored_roll_cd - in->zero_roll_cd;
    if (balance_cd > stored + BALANCE_REACH_CD) { balance_cd = stored + BALANCE_REACH_CD; }
    if (balance_cd < stored - BALANCE_REACH_CD) { balance_cd = stored - BALANCE_REACH_CD; }
    for (int i = 0; i < HELD_PAST; i++) { s->past_lean_cd[0][i] += s->balance_cd - balance_cd; }
    s->balance_cd = balance_cd;
}

/*
 * SF-14 and the held start (CT-13, 2.2.0). The motors come on while he still holds it. In the hand the law is gentle: it keeps the wheels
 * within small bounds, and once they have gone half of that it takes the place where it is held for its target. A wheel at a steady speed
 * pushes nobody.
 *
 * Let go at its balance point, it stands on those slow wheels. Standing and held look the same then, so the firmware tries: quiet for
 * 0.3 s after the ramp (within 0.75 deg of its zero, no wheel has ever been at half its bound), the catch's law takes it. Hands show
 * there within 0.1 s, as below, and get it back; a body that answers runs after 0.3 s. Once the law has given way, slow wheels say less
 * (the target is where it is held), and it tries only after 1.5 s as quiet, within 1.5 deg. Held exactly where it balances, nothing
 * shows: it runs in his hands then, as every start before 2.2.0 did, and SF-3 ends it if he holds on.
 *
 * Let go, the body falls: away from the zero, faster and faster. His hands seldom moved it at 9 deg/s and still faster, three ticks in a
 * row; a body let go a degree off does after 0.15 s, one let go 4 deg off after 0.07 s. Then the catch begins: the law brings the body
 * upright with all the wheels have.
 *
 * Hands that only moved it like that show at once: wheels that push a free body move it, and a body in hands stays where it is.
 * Then the law is gentle again, nothing has ended, and for half a second the next catch needs twice the fall. Upright for 0.3 s
 * with no hands felt: it runs.
 * Of the robot itself this uses one number: what gravity asks of the wheels for each degree of lean (HELD_WEIGHT_X2). Once it runs, hands are
 * SF-3's business, as before.
 * True: stop (reason 11): the law lost the wheels in the hand, or the start did not get to Running in HELD_MOST_TICKS (one last try is made
 * a second before that).
 */
static bool held_start(sf_run_t *s, const sf_sample_t *in)
{
    if (s->phase != SF_PHASE_STARTING) { return false; }
    if (HELD_MOST_TICKS == 0) { /* built without the held start */
        s->phase = SF_PHASE_RUNNING;
        s->stage = SF_STAGE_FREE;
        return false;
    }
    const int32_t apart = (int32_t)in->fly_a - (int32_t)in->fly_b;
    for (uint16_t at = s->t == 0u ? 0u : (uint16_t)(s->t % HELD_PAST), n = s->t == 0u ? HELD_PAST : 1u; n > 0u; n--, at++) {
        /* at the start as if it had stood like this before: SF-13 saw that it hardly moved */
        s->past_lean_cd[0][at] = in->roll_cd - in->zero_roll_cd - s->balance_cd;
        s->past_lean_cd[1][at] = angle_diff_cd(in->pitch_cd, in->zero_pitch_cd);
        s->past_wheel[at] = (int16_t)apart;
    }
#define AGO(past, ticks) ((past)[(s->t + HELD_PAST - (uint16_t)(ticks)) % HELD_PAST])
    bool falls = false, comes = false;
    int32_t rate_side = 0, balances = s->balance_cd;
    const int32_t fall = s->felt && s->n_stage < HELD_AGAIN_TICKS ? 2 * HELD_FALLS_CDS : HELD_FALLS_CDS;
    for (int axis = 0; axis < 2; axis++) {
        const int32_t *lean = s->past_lean_cd[axis];
        const int32_t per_s = (int32_t)TICK_HZ / HELD_RATE_TICKS;
        const int32_t rate = per_s * (AGO(lean, 0) - AGO(lean, HELD_RATE_TICKS)), before = per_s * (AGO(lean, HELD_RATE_TICKS) - AGO(lean, 2 * HELD_RATE_TICKS));
        const int32_t way = AGO(lean, 0) < 0 ? -1 : 1; /* away from the zero */
        falls = falls || (way * rate >= fall && way * (rate - before) >= HELD_FASTER_CDS);
        if (axis == 0) {
            rate_side = rate;
            /* 3.1.2: where it must balance to fall as it does: its lean less what its speed gained, but for the wheels' part (0.75 deg/s2 for a unit/s2) */
            const int32_t gained = per_s * (rate - before), wheels = per_s * (AGO(s->past_wheel, 0) + AGO(s->past_wheel, 1) - AGO(s->past_wheel, HELD_RATE_TICKS) - AGO(s->past_wheel, HELD_RATE_TICKS + 1)) / 2;
            balances = s->balance_cd + AGO(lean, HELD_RATE_TICKS) - (gained - 75 * wheels) / BALANCE_FALL;
            comes = -way * rate >= fall && -way * (rate - before) >= HELD_FASTER_CDS && abs32(balances - s->balance_cd) > BALANCE_SURE_CD; /* it falls towards where it was believed to balance */
        }
    }
    if (s->stage == SF_STAGE_IN_HAND && (falls || comes) && s->n_free + 1u >= HELD_FALLS_TICKS && abs32(balances - s->balance_cd) > BALANCE_SURE_CD) { balances_at(s, in, balances); }
    falls = falls || comes;
    const int32_t lean_side = AGO(s->past_lean_cd[0], 0), lean_front = AGO(s->past_lean_cd[1], 0);
    const int32_t given = abs32(apart - AGO(s->past_wheel, HELD_LOOK_TICKS));
    const int32_t *side = s->past_lean_cd[0];
    int32_t low = lean_side, high = lean_side; /* how far it went in that time, there and back: a catch turns it round, and at the turn it is where it was */
    for (uint16_t ago = 1; ago <= HELD_LOOK_TICKS; ago++) {
        const int32_t was = AGO(side, ago);
        low = was < low ? was : low;
        high = was > high ? was : high;
    }
    const int32_t moved = high - low;
    /* What the push did to the body's speed in that time. A free body answers it, also where a catch turns it round slowly and it has hardly
       gone anywhere; a body in hands does not. */
    const int32_t answered = abs32(rate_side - (int32_t)TICK_HZ / HELD_RATE_TICKS * (AGO(side, HELD_LOOK_TICKS) - AGO(side, HELD_LOOK_TICKS + HELD_RATE_TICKS)));
    /* A free body that leans and stays there has its wheels speeding up against gravity: so much is no push into hands. */
    const int32_t weight = abs32(lean_side) * HELD_WEIGHT_X2 / 100;
    const bool pushed = answered < HELD_ANSWER_CDS
                        && ((given >= HELD_PUSH_X2 + weight && moved < HELD_STILL_CD && abs32(rate_side) < HELD_STAYS_CDS)
                            || (given >= HELD_NEAR_PUSH_X2 && moved < HELD_NEAR_STILL_CD && abs32(lean_side) < HELD_OFF_CD));
#undef AGO
    if (s->n_stage < UINT16_MAX) { s->n_stage++; }

    if (s->stage == SF_STAGE_IN_HAND) {
        /* A wheel at half its bound: the law gives way to hands from here on (control.c), and wheels that are slow after that say less. */
        if (abs32(apart) >= HELD_OPPOSED_X2 / 2 || abs32(in->drive) > HELD_DRIVE / 2) { s->gave_way = true; }
        const bool first = !s->gave_way && abs32(lean_side) < HELD_QUIET_ROLL_CD;
        const bool again = s->gave_way && abs32(lean_side) < HELD_OFF_CD
                           && abs32(apart) < HELD_OPPOSED_X2 * 3 / 4 && abs32(in->drive) <= HELD_DRIVE * 3 / 4;
        /* 3.1.2: ... and one that stands quietly elsewhere, within reach, once the law has given way to where it is, may stand at another balance point */
        const bool elsewhere = s->gave_way && !again && abs32(lean_side) < BALANCE_REACH_CD + HELD_OFF_CD && abs32(apart) < HELD_OPPOSED_X2 * 3 / 4 && abs32(in->drive) <= HELD_DRIVE * 3 / 4;
        const bool quiet = s->t >= SOFT_RAMP_TICKS && (first || again || elsewhere) && abs32(lean_front) < (s->gave_way ? HELD_TRY_PITCH_CD : HELD_QUIET_PITCH_CD);
        /* A free robot can swing slowly under the gentle law, its wheels from bound to bound, and never be quiet for long enough. Before the
           start is given up it is tried once more, unless the wheels are far out of their bounds (then something holds it): free, it runs; in
           hands, they are felt and the start ends as it would. */
        const bool last = !s->last_try && s->t >= HELD_MOST_TICKS - HELD_LAST_TICKS && abs32(lean_side) < HELD_OFF_CD
                          && abs32(apart) < SF14_OPPOSED_X2 / 2 && abs32(in->drive) <= HELD_DRIVE;
        if (in_a_row(&s->n_free, falls, HELD_FALLS_TICKS) || in_a_row(&s->n_good, quiet, s->gave_way ? HELD_TRY_TICKS : HELD_QUIET_TICKS) || last) {
            if (elsewhere && !falls && !last) { balances_at(s, in, s->balance_cd + lean_side); }
            s->stage = SF_STAGE_FREE; /* it falls, or it may stand by itself: the catch's law takes it and finds out */
            s->n_stage = s->n_held = s->n_good = s->n_free = 0;
            s->last_try = s->last_try || last;
        }
    } else {
        if (in_a_row(&s->n_held, pushed, HELD_BACK_TICKS)) {
            s->stage = SF_STAGE_IN_HAND;
            s->n_stage = s->n_free = s->n_good = 0;
            s->felt = s->gave_way = true;
            balances_at(s, in, 0); /* hands moved it: that said nothing of its balance */
        } else if (in_a_row(&s->n_good, abs32(lean_side) < HELD_OFF_CD && !pushed, HELD_GOOD_TICKS)) {
            s->phase = SF_PHASE_RUNNING; /* nobody holds it */
            return false;
        }
    }
    /* Gentle, the law holds the wheels within its bounds. Beyond them after the time it has to bring them back, it has lost them:
       hands that turn a wheel, or the drive wheel in the air. */
    if (s->stage == SF_STAGE_IN_HAND && s->n_stage > HELD_SETTLE_TICKS
        && (abs32(apart) >= SF14_OPPOSED_X2 || abs32(in->drive) > SF14_DRIVE)) { return true; }
    return s->t >= HELD_MOST_TICKS;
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
    /* 2.3.0: in a sweep the body turns a sideways lean into one front to back, 130 deg/s fast, and at a wall the wall answers: neither is
       a wheel in the air. The count waits; SF-5's speeds do not. */
    return in_a_row(&s->n_no_answer, !in->swept && wheel && size >= 16 * SF21_EXPECTED_CD_S && along < size / 100 * SF21_ANSWER_PERCENT, SF21_TICKS);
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
    /* 3.4.0: while it brakes (it rolls one way and leans the other) the limit front to back is SF1_BRAKE_CD; sideways, standing, rolling the way it leans and in a start: SF1_TILT_CD */
    const int32_t tips = angle_diff_cd(in->pitch_cd, in->zero_pitch_cd); /* positive: forward, as the drive wheel's speed */
    const bool brakes = s->phase == SF_PHASE_RUNNING && s->t >= SF1_BRAKE_FROM && ((tips < 0 && in->drive >= SF1_BRAKE_DRIVE) || (tips > 0 && in->drive <= -SF1_BRAKE_DRIVE));
    bool tilt = in_a_row(&s->n_tilt,
                         abs32(in->roll_cd - in->zero_roll_cd - s->balance_cd) > (in->limit_run ? SF1_LIMIT_ROLL_CD : SF1_TILT_CD)
                             || abs32(tips) > (in->limit_run ? SF1_LIMIT_PITCH_CD : brakes ? SF1_BRAKE_CD : in->tilt_deg != 0u ? 100 * (int32_t)in->tilt_deg : SF1_TILT_CD), /* 3.7.0: a limit run has its own; 3.8.0: a dial */
                         SF1_TICKS);
    bool starting = s->phase == SF_PHASE_STARTING;
    bool held = held_start(s, in);
    bool no_floor = wheel_free(s, in);

    int32_t fly = max32(abs32(in->fly_a), abs32(in->fly_b));
    /* 3.8.0 (the owner, F29): "LIMIT RUNS only ...: the reaction wheels' stop at 150 at once and 135 for half a second"; and the dial that moves all three (10 or 20) */
    const int32_t fly_more = in->fly_more & 0x7F, fly_limit = (in->fly_more & 0x80) != 0;
    bool fly_fast = in_a_row(&s->n_fly_fast, fly >= (fly_limit ? SF3_LIMIT_FAST : SF3_FAST + fly_more), SF3_FAST_TICKS);
    bool fly_high = in_a_row(&s->n_fly_high, fly >= (fly_limit ? SF3_LIMIT_HIGH : SF3_HIGH + fly_more), SF3_HIGH_TICKS);
    if (fly >= SF3_LONG + fly_more) { s->n_fly_long++; }
    else if (s->n_fly_long > 0u) { s->n_fly_long--; }
    bool fly_long = s->n_fly_long >= SF3_LONG_TICKS;
    bool fly_cmd = in_a_row(&s->n_fly_cmd,
                            max32(abs32(in->cmd_a), abs32(in->cmd_b)) >= FLY_CMD_MAX, SF4_TICKS);

    int32_t drive = abs32(in->drive);
    bool drive_fast = in_a_row(&s->n_drive_fast, drive > (in->limit_run ? SF5_LIMIT_FAST : SF5_FAST), SF5_FAST_TICKS); /* 3.7.0: a limit run has its own */
    bool drive_high = in_a_row(&s->n_drive_high, drive > (in->limit_run ? SF5_LIMIT_HIGH : SF5_HIGH), SF5_HIGH_TICKS);
    bool drive_cmd = in_a_row(&s->n_drive_cmd, abs32(in->cmd_drive) >= (in->cmd_drive_max > 0 ? in->cmd_drive_max : DRIVE_CMD_MAX), in->cmd_tens != 0u ? 10u * in->cmd_tens : SF5_CMD_TICKS); /* (3.8.0: a limit run under set 9, and the dial) */
    bool in_vain = drive_in_vain(s, in);

    bool battery = in_a_row(&s->n_battery, in->battery_mv < SF2_STOP_MV, SF2_TICKS);
    bool late = in_a_row(&s->n_late,
                         in->start_delay_us > SF9_START_LATE_US || in->prev_duration_us > SF9_DURATION_US,
                         SF9_TIMES);

    if (sensor) { reason = REASON_SENSOR; }
    else if (tilt) { reason = REASON_TILT; }
    else if (held || (no_floor && starting)) { reason = REASON_HELD; }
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
    return s->phase == SF_PHASE_STARTING && s->stage == SF_STAGE_IN_HAND;
}

int16_t sf_run_balance_cd(const sf_run_t *s) { return (int16_t)s->balance_cd; }

sf_stage_t sf_run_stage(const sf_run_t *s)
{
    return s->phase == SF_PHASE_STARTING ? (sf_stage_t)s->stage : SF_STAGE_FREE;
}

int16_t sf_run_opposed_bound(const sf_run_t *s)
{
    (void)s;
    return HELD_OPPOSED_X2;
}
