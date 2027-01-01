/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "supervisor.h"

#include <string.h>

#include "joystick.h"

#define LINK_AGE_NEVER 0x7FFFFFFFu

static int32_t abs32(int32_t v) { return v < 0 ? -v : v; }

static int16_t clamp16(int32_t v, int32_t limit)
{
    if (v > limit) { v = limit; }
    if (v < -limit) { v = -limit; }
    return (int16_t)v;
}

static void push_event(sup_out_t *out, uint8_t id, int32_t a, int32_t b, int32_t c)
{
    if (out->n_events >= SUP_MAX_EVENTS) { return; }
    sup_event_t *e = &out->events[out->n_events++];
    e->id = id;
    e->a = clamp16(a, INT16_MAX);
    e->b = clamp16(b, INT16_MAX);
    e->c = clamp16(c, INT16_MAX);
}

bool sup_motors_on(const sup_t *sup)
{
    return sup->mode == MODE_STARTING || sup->mode == MODE_RUNNING;
}

uint16_t sup_watchdog_count(uint16_t stored, bool power_on_reset, bool reset_by_watchdog)
{
    uint16_t n = power_on_reset ? 0u : stored;
    if (reset_by_watchdog && n < UINT16_MAX) { n++; }
    return n;
}

void sup_init(sup_t *sup, const sup_boot_t *boot)
{
    memset(sup, 0, sizeof *sup);
    sup->mode = MODE_OFF; /* SF-11 */
    sup->link_age = LINK_AGE_NEVER;
    if (!boot->sensor_ok) { sup->flags |= FLAG_HW_FAULT; }
    if (!boot->clock_ok) { sup->flags |= FLAG_INTERNAL_CLOCK; }
    if (!boot->sensor_ok || !boot->clock_ok) { sup->mode = MODE_HW_FAULT; } /* SF-20: these block starts */
    if (!boot->storage_ok) { /* Q5: built-in settings and a warning, nothing blocked */
        sup->flags |= FLAG_HW_FAULT | FLAG_NO_SAVED_BLOCK;
        sup->no_storage = true;
    }
    if (boot->reset_by_watchdog || boot->watchdog_resets != 0u) { /* SF-10, Q3: until a power-on reset */
        sup->reason = REASON_WATCHDOG;
        sup->flags |= FLAG_WATCHDOG_RESET;
        sup->wdg_lockout = true;
    }
    if (boot->trial_unconfirmed) {
        sup->flags |= FLAG_TRIAL;
        sup->trial_unconfirmed = true;
    }
}

void sup_on_valid_frame(sup_t *sup) { sup->link_age = 0; }
void sup_request_start(sup_t *sup, sup_source_t src) { sup->pending_start = (uint8_t)src; }
void sup_request_stop(sup_t *sup, sup_source_t src) { sup->pending_stop = (uint8_t)src; }

void sup_button_click(sup_t *sup)
{
    if (sup_motors_on(sup) || sup->waiting_start != SUP_SRC_NONE) { sup_request_stop(sup, SUP_SRC_BUTTON); } /* 2.4.0: also a start that waits */
    else { sup_request_start(sup, SUP_SRC_BUTTON); }
}

void sup_set_direction(sup_t *sup, uint16_t angle)
{
    sup->dir_active = !joy_map(angle).released;
    sup->dir_angle = angle;
    sup->dir_age = 0;
}

/* Angles far from every start, wheels and body at rest: SF-12, SF-16, SF-19. */
static void track_stillness(sup_t *sup, const sf_sample_t *s)
{
    bool wheels = abs32(s->fly_a) < STILL_WHEEL && abs32(s->fly_b) < STILL_WHEEL && abs32(s->drive) < STILL_WHEEL;
    bool body = abs32(s->roll_cd - sup->still_roll_cd) <= STILL_ANGLE_CD
             && abs32(angle_diff_cd(s->pitch_cd, sup->still_pitch_cd)) <= STILL_ANGLE_CD;
    if (s->sample_new && wheels && body) {
        if (sup->n_still < UINT16_MAX) { sup->n_still++; }
    } else {
        sup->n_still = 0;
        sup->still_roll_cd = s->roll_cd;
        sup->still_pitch_cd = s->pitch_cd;
    }
    sup->lying = abs32(s->roll_cd - s->stored_roll_cd) > LYING_CD
              || abs32(angle_diff_cd(s->pitch_cd, s->zero_pitch_cd)) > LYING_CD;
}

static void track_history(sup_t *sup, const sf_sample_t *s)
{
    if (!s->sample_new) { /* no knowledge: start the half second again */
        sup->hist_count = 0;
        return;
    }
    sup->hist_roll[sup->hist_pos] = clamp16(s->roll_cd, INT16_MAX);
    sup->hist_pitch[sup->hist_pos] = clamp16(s->pitch_cd, INT16_MAX);
    sup->hist_pos = (uint16_t)((sup->hist_pos + 1u) % SUP_HISTORY);
    if (sup->hist_count < SUP_HISTORY) { sup->hist_count++; }
}

/* SF-13, reasons 20 and 21 (2.4.0, the owner's order F8). What each angle did over the last 0.1 s, 0.01 deg; false: not known yet. */
static bool moved_lately(const sup_t *sup, const sf_sample_t *s, int32_t *roll, int32_t *pitch)
{
    if (sup->hist_count < SUP_HISTORY) { return false; }
    const uint16_t ago = sup->hist_pos; /* the oldest: the newest is this tick's, START_RATE_TICKS after it */
    *roll = s->roll_cd - sup->hist_roll[ago];
    *pitch = angle_diff_cd(s->pitch_cd, sup->hist_pitch[ago]);
    return true;
}

/* SF-13. The order decides which reason is shown when several apply. */
static fw_reason_t start_refusal(const sup_t *sup, const sup_in_t *in)
{
    const sf_sample_t *s = &in->s;
    if (sup->mode == MODE_FAULT_HOLD) { /* SF-12: refused whatever else holds; the fault's reason stays */
        return sup->reason != REASON_NONE ? (fw_reason_t)sup->reason : REASON_START_MOVING;
    }
    if (sup->mode == MODE_HW_FAULT) { return REASON_START_HW_FAULT; }
    if (sup->wdg_lockout) { return REASON_WATCHDOG; }
    if (sup->trial_unconfirmed) { return REASON_START_TRIAL; }
    if (sup->saving) { return REASON_START_SAVING; }
    if (sup->tick < START_UPTIME_TICKS || !in->attitude_settled || !s->sample_new) { return REASON_START_UNSETTLED; }
    if (sup->link_age > START_LINK_TICKS) { return REASON_START_NO_LINK; }
    if (s->battery_mv < START_BATTERY_MV) { return REASON_START_BATTERY; } /* also USB power only (HW-8) */
    /* Where it is heading, not where it is: a body that comes up towards its zero can be caught, one that leaves it at the same angle cannot. */
    const int32_t lean_roll = s->roll_cd - s->zero_roll_cd, lean_pitch = angle_diff_cd(s->pitch_cd, s->zero_pitch_cd);
    int32_t moved_roll = 0, moved_pitch = 0;
    const bool known = moved_lately(sup, s, &moved_roll, &moved_pitch);
    if (abs32(lean_roll) > START_FAR_CD || abs32(lean_pitch) > START_FAR_CD
        || abs32(lean_roll + moved_roll * START_HEAD_ROLL_X10 / 10) > START_NEAR_ROLL_CD
        || abs32(lean_pitch + moved_pitch * START_HEAD_PITCH_X10 / 10) > START_NEAR_PITCH_CD) {
        return REASON_START_POSTURE;
    }
    if (!known || abs32(moved_roll) >= START_RATE_CD || abs32(moved_pitch) >= START_RATE_CD) { return REASON_START_MOVING; }
    if (abs32(s->fly_a) >= START_WHEEL || abs32(s->fly_b) >= START_WHEEL || abs32(s->drive) >= START_WHEEL) {
        return REASON_START_WHEEL;
    }
    return REASON_NONE;
}

static void end_run(sup_t *sup, sup_out_t *out, fw_mode_t next, fw_reason_t reason, sup_source_t src)
{
    sup->mode = next;
    sup->dir_active = false;
    sup->link_held = false;
    sup->held_told = 0u;
    sup->flags &= (uint16_t)~FLAG_LINK_HELD;
    sup->n_still = 0; /* the 2 s of stillness start after the stop */
    if (reason != REASON_NONE) { sup->reason = (uint8_t)reason; }
    push_event(out, SUP_EV_RUN_ENDED, (int32_t)reason, (int32_t)src, (int32_t)(sup->run_ticks / 2u));
}

/* SF-20: more than 10 % of the samples late in a second, motors off. */
static void watch_sensor_idle(sup_t *sup, const sf_sample_t *s)
{
    if (!s->sample_new || s->false_edge) { sup->win_late++; }
    if (++sup->win_ticks >= SF20_WINDOW_TICKS) {
        if (sup->win_late > SF20_MAX_LATE) {
            sup->mode = MODE_HW_FAULT;
            sup->flags |= FLAG_HW_FAULT;
        }
        sup->win_ticks = 0;
        sup->win_late = 0;
    }
}

void sup_step(sup_t *sup, const sup_in_t *in, sup_out_t *out)
{
    const sf_sample_t *s = &in->s;
    memset(out, 0, sizeof *out);
    sup->tick++;
    track_history(sup, s);
    track_stillness(sup, s);

    /* 1. A stop by the user: first, and it beats a start of the same tick (SF-17). */
    if (sup->pending_stop != SUP_SRC_NONE) {
        if (sup_motors_on(sup)) { end_run(sup, out, MODE_OFF, REASON_NONE, (sup_source_t)sup->pending_stop); }
        sup->pending_start = SUP_SRC_NONE;
        sup->waiting_start = SUP_SRC_NONE; /* 2.4.0: a stop ends a start that waits */
    }
    sup->pending_stop = SUP_SRC_NONE;

    /* 2. Fault hold ends after 2 s of stillness (SF-12). */
    if (sup->mode == MODE_FAULT_HOLD && sup->n_still >= STILL_TICKS) { sup->mode = MODE_OFF; }

    /* 3. A start: every check (SF-13, SF-18). 2.4.0: what a person cannot hold exactly (posture, motion, a wheel that still turns) is waited for, up to
       START_WAIT_TICKS; anything else, or the wait's end, is a refusal with its reason. A stop (above) ends the wait, and so does a lost link (26). */
    if (sup->pending_start != SUP_SRC_NONE && !sup_motors_on(sup)) {
        sup->waiting_start = sup->pending_start;
        sup->wait_ticks = 0;
    }
    sup->pending_start = SUP_SRC_NONE;
    if (sup_motors_on(sup)) { sup->waiting_start = SUP_SRC_NONE; }
    if (sup->waiting_start != SUP_SRC_NONE) {
        fw_reason_t why = start_refusal(sup, in);
        const bool can_wait = why == REASON_START_POSTURE || why == REASON_START_MOVING || why == REASON_START_WHEEL;
        if (why == REASON_NONE) {
            int32_t moved_roll = 0, moved_pitch = 0;
            (void)moved_lately(sup, s, &moved_roll, &moved_pitch);
            sup->mode = MODE_STARTING;
            sup->run_ticks = 0;
            sup->dir_active = false; /* no old direction moves a new run */
            sup->waiting_start = SUP_SRC_NONE;
            sf_run_begin(&sup->run, s->roll_cd, s->pitch_cd);
            /* It already leaves its zero as a body does that nobody holds: the catch has it from this tick. */
            sf_run_leaving(&sup->run, s->roll_cd - s->zero_roll_cd, moved_roll, angle_diff_cd(s->pitch_cd, s->zero_pitch_cd), moved_pitch);
            out->run_started = true;
            push_event(out, SUP_EV_START_TAKEN, s->roll_cd, s->pitch_cd, s->battery_mv / 10);
        } else if (can_wait && sup->wait_ticks < START_WAIT_TICKS) {
            sup->wait_ticks++;
            sup->wait_reason = (uint8_t)why;
        } else {
            sup->waiting_start = SUP_SRC_NONE;
            sup->reason = (uint8_t)why;
            push_event(out, SUP_EV_START_REFUSED, (int32_t)why, s->roll_cd, s->pitch_cd);
        }
    }

    /* 4. The rules while the motors are on; a trip stops in this same tick. */
    if (sup_motors_on(sup)) {
        fw_reason_t trip = sf_run_step(&sup->run, s);
        /* SF-6: no valid frame for 1.0 s, and the run that old: a start by the button, with a frame up to 1.0 s back (SF-13), gets as long as any.
           2.9.1: that no longer drops the robot. Every order ends (the stick is released here, the control law ends a turn, a drive by distance and
           the way home), it holds its place and balances on, under every other rule; only 63 s without a frame switch the motors off, reason 7. */
        const bool lost = sup->link_age >= SF6_LINK_TICKS && sup->run_ticks >= SF6_LINK_TICKS;
        if (trip == REASON_NONE && lost && sup->link_age >= SF6_OFF_TICKS) { trip = REASON_LINK; }
        if (trip != REASON_NONE) {
            end_run(sup, out, MODE_FAULT_HOLD, trip, SUP_SRC_FIRMWARE);
        } else {
            sup->mode = sup->run.phase == SF_PHASE_RUNNING ? MODE_RUNNING : MODE_STARTING;
            sup->run_ticks++;
            if (lost && !sup->link_held) {
                sup->dir_active = false;
                sup->flags |= FLAG_LINK_HELD;
                push_event(out, SUP_EV_LINK, 1, 0, 0);
            } else if (!lost && sup->link_held) {
                sup->held_told = SF6_TOLD_TICKS;
                push_event(out, SUP_EV_LINK, 0, (int32_t)(sup->held_for / 20u), 0);
            } else if (!lost && sup->held_told > 0u && --sup->held_told == 0u) {
                sup->flags &= (uint16_t)~FLAG_LINK_HELD;
            }
            sup->held_for = lost ? sup->link_age : 0u;
            sup->link_held = lost;
            if (sup->dir_active) { /* SF-7 */
                if (sup->dir_age >= SF7_HOLD_TICKS) {
                    sup->dir_active = false;
                    push_event(out, SUP_EV_DIRECTION_RELEASED, sup->dir_angle, 0, 0);
                } else {
                    sup->dir_age++;
                }
            }
        }
        sup->win_ticks = 0;
        sup->win_late = 0;
    } else if (sup->mode != MODE_HW_FAULT) {
        watch_sensor_idle(sup, s);
    }

    if (sup->link_age < LINK_AGE_NEVER) { sup->link_age++; }
    sup_flow_mark(sup, SUP_FLOW_SAFETY);

    out->mode = sup->mode;
    out->motors_on = sup_motors_on(sup);
    if (out->motors_on) {
        out->authority_permille = sf_run_authority_permille(&sup->run);
        out->opposed_bounded = sf_run_opposed_bounded(&sup->run);
        out->opposed_bound = sf_run_opposed_bound(&sup->run);
        out->balance_cd = sf_run_balance_cd(&sup->run);
        out->held_stage = (uint8_t)sf_run_stage(&sup->run);
        out->link_held = sup->link_held;
        out->direction_active = sup->dir_active;
        out->direction_angle = sup->dir_angle;
    }
}

void sup_stop_not_finite(sup_t *sup, sup_out_t *out)
{
    if (sup_motors_on(sup)) { end_run(sup, out, MODE_FAULT_HOLD, REASON_SENSOR, SUP_SRC_FIRMWARE); }
}

bool sup_lying_still(const sup_t *sup)
{
    return !sup_motors_on(sup) && sup->lying && sup->n_still >= STILL_TICKS;
}

bool sup_may_save(const sup_t *sup) { return !sup->no_storage; }

bool sup_begin_write(sup_t *sup)
{
    if (!sup_may_save(sup) || sup->saving || !sup_lying_still(sup)) { return false; }
    sup->saving = true;
    return true;
}

void sup_end_write(sup_t *sup) { sup->saving = false; }

bool sup_may_enter_update(const sup_t *sup)
{
    return !sup->saving && sup_lying_still(sup);
}

void sup_gate_outputs(const sup_t *sup, int32_t fly_a, int32_t fly_b, int32_t drive, sup_motor_out_t *out)
{
    if (!sup_motors_on(sup)) {
        out->fly_a = 0;
        out->fly_b = 0;
        out->drive = 0;
        out->enable = false;
        return;
    }
    out->fly_a = clamp16(fly_a, FLY_CMD_MAX);
    out->fly_b = clamp16(fly_b, FLY_CMD_MAX);
    out->drive = clamp16(drive, DRIVE_CMD_FULL); /* 3.6.0: the law itself keeps DRIVE_CMD_MAX except while it catches a fall (CT-54); 3.8.0: and DRIVE_CMD_CATCH but in a limit run under set 9 */
    out->enable = true;
}

void sup_flow_mark(sup_t *sup, uint8_t stage)
{
    /* Each stage once, and only after every earlier one. Anything else poisons the tick. */
    if ((sup->flow & stage) != 0u || sup->flow != (uint8_t)(stage - 1u)) { sup->flow = 0x80u; }
    else { sup->flow |= stage; }
}

bool sup_watchdog_may_feed(sup_t *sup)
{
    bool ok = sup->flow == SUP_FLOW_ALL;
    sup->flow = 0;
    return ok;
}
