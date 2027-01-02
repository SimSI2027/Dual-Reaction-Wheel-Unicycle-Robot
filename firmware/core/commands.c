/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * What each valid Bluetooth frame does, and when it is refused (02-protocol,
 * PR-8 to PR-12, PR-17 to PR-19). The parser has already checked the frame's form; this
 * file checks only whether it may be taken now. A command that is not taken
 * changes nothing and raises flag 128 until the next one that is taken.
 */
#include <string.h>

#include "modules.h"

/* Command bytes (79 78 CC) and short commands (79 76 VV). */
enum {
    CC_TURN = 0x10, CC_TURN_END = 0x11, CC_CALIBRATE = 0x20, CC_ROLL_ZERO = 0x22, CC_PITCH_ZERO = 0x23, CC_ADOPT = 0x24,
    CC_SAVE = 0x30, CC_DEFAULTS = 0x32, CC_FEATURES = 0x40, CC_UPDATE = 0x50, CC_PAGE_5 = 0x60, CC_PAGE_6 = 0x61, CC_SCALE = 0x66,
    CC_BLACKBOX = 0x62, CC_VARIANT = 0x63, CC_HOME = 0x64, CC_GO = 0x65, CC_LAB = 0x67, CC_TUNE = 0x68,
    CC_LIMIT = 0x69, CC_PWM = 0x6B, /* 3.7.0 (F28). (6A was the camera's true place and heading; 3.8.0 refuses it: no camera) */
    CC_TRUTH = 0x6A, /* 3.9.1 (F32): again, from the owner's keys at home */
    CC_DIAL = 0x6C,  /* 3.8.0 (F29) */
    VV_CALIBRATE = 0xC1, VV_FACTORY_ZERO = 0xC2
};

/* Arguments that say "yes, this one". */
#define ARG_SAVE      0x5356
#define ARG_DEFAULTS  0x4446
#define ARG_UPDATE    0x5550
#define TURN_LIMIT    3600   /* 360.0 deg */
#define GO_LIMIT      40     /* quarter turns of the drive wheel: 2.08 m */
#define FACTORY_ROLL  300
#define FACTORY_PITCH 100

static commands_state_t st;

/* 3.3.0, the set that always answers: an order that comes while the start still holds the robot for hands' sake (it may take the robot some seconds to be sure that it
   was let go) is not refused but kept, the newest one, and given in the tick the robot is free. Any stop, a new run and a direction forget it. */
static struct { uint8_t cc; int16_t arg; } early;
/* 3.7.0 (F28, command 6B): the drive's PWM at 10 kHz, as until 3.6.0, in place of the 20 kHz it has after switch-on. RAM only. */
static bool pwm_slow;
bool commands_pwm_fast(void) { return !pwm_slow; }

void commands_init(void)
{
    memset(&st, 0, sizeof st);
    early.cc = 0u;
    st.page = 1; /* PR-14 */
}

const commands_state_t *commands_state(void) { return &st; }

void commands_clear_events(void) { st.n_events = 0; }

void commands_link_lost(void) { early.cc = 0u; st.fast = FAST_OFF; }

bool commands_take_save_request(void)
{
    bool wanted = st.save_request;
    st.save_request = false;
    return wanted;
}

uint16_t commands_take_reset_request(void)
{
    uint16_t word = st.reset_request;
    st.reset_request = 0;
    return word;
}

static void event(uint8_t id, int32_t a, int32_t b, int32_t c)
{
    if (st.n_events >= COMMANDS_MAX_EVENTS) { return; }
    sup_event_t *e = &st.events[st.n_events++];
    e->id = id;
    e->a = (int16_t)a;
    e->b = (int16_t)b;
    e->c = (int16_t)c;
}

static void verdict(bool taken)
{
    if (taken) { st.flags &= (uint16_t)~FLAG_CMD_REFUSED; }
    else { st.flags |= FLAG_CMD_REFUSED; }
}

void commands_settings_refused(void)
{
    verdict(false);
    event(EVENT_SETTINGS, SETTINGS_EVENT_REFUSED, 0, 0);
}

static bool motors_off(const sup_t *sup) { return !sup_motors_on(sup); }

/* "Running, stick released": a joystick direction is a command of its own and goes first. */
static bool running_released(const sup_t *sup) { return sup->mode == MODE_RUNNING && !sup->dir_active; }

static bool keeps_early(uint8_t cc, int16_t arg, const sup_t *sup)
{
    if (sup->mode != MODE_STARTING || sup->dir_active || !control_answers()) { return false; }
    if (!(cc == CC_TURN && arg >= -TURN_LIMIT && arg <= TURN_LIMIT) && !(cc == CC_GO && arg != 0 && arg >= -GO_LIMIT && arg <= GO_LIMIT) && !(cc == CC_HOME && arg == 0)) { return false; }
    early.cc = cc;
    early.arg = arg;
    return true;
}

static bool calibrate(const sup_t *sup)
{
    return running_released(sup) && !control_turning() && control_calibrate();
}

/* Command 24: the balance-point estimate becomes the zeros. */
static bool adopt_balance_point(const sup_t *sup)
{
    int16_t roll, pitch;
    if (!motors_off(sup) || sup->run_ticks < ADOPT_MIN_RUN_TICKS) { return false; }
    control_balance_point(&roll, &pitch);
    return settings_set_zeros(roll, pitch);
}

static bool save(const sup_t *sup)
{
    if (!sup_lying_still(sup) || !sup_may_save(sup) || sup->saving || st.save_request) { return false; }
    if (st.save_tick != 0u && sup->tick - st.save_tick < SAVE_MIN_TICKS) { return false; }
    st.save_tick = sup->tick;
    st.save_request = true;
    return true;
}

static bool run_command(uint8_t cc, int16_t arg, sup_t *sup)
{
    const settings_t *s = settings_get();
    switch (cc) {
    case CC_TURN:
        return arg >= -TURN_LIMIT && arg <= TURN_LIMIT && running_released(sup) && !control_calibrating() && control_turn_by(arg);
    case CC_TURN_END:
        return arg == 0 && (control_turning() || control_arcs()) && control_turn_end();
    case CC_CALIBRATE:
        return arg == 0 && calibrate(sup);
    case CC_ROLL_ZERO:
        return motors_off(sup) && settings_set_zeros(arg, s->zero_pitch_cd);
    case CC_PITCH_ZERO:
        return motors_off(sup) && settings_set_zeros(s->zero_roll_cd, arg);
    case CC_ADOPT:
        return arg == 0 && adopt_balance_point(sup);
    case CC_SAVE:
        return arg == ARG_SAVE && save(sup);
    case CC_DEFAULTS:
        if (arg != ARG_DEFAULTS || !motors_off(sup)) { return false; }
        settings_factory();
        event(EVENT_SETTINGS, SETTINGS_EVENT_DEFAULTS, 0, 0);
        return true;
    case CC_FEATURES:
        return motors_off(sup) && arg >= 0 && settings_set_features((uint16_t)arg);
    case CC_BLACKBOX: /* PR-22: reads only; with the motors off, once the half second after a run is recorded */
        return arg >= 0 && motors_off(sup) && bb_fetch((uint16_t)arg);
    case CC_VARIANT:  /* PR-23: RAM only; with the motors off, or standing between two moves with the stick released */
        return arg >= 0 && arg <= 0xFF && (motors_off(sup) || running_released(sup)) && control_choose((uint8_t)(arg >> 4), (uint8_t)(arg & 15));
    case CC_HOME:     /* PR-24 (2.5.0): come home; standing, the stick released, no turn that was asked for under way */
        return arg == 0 && running_released(sup) && !control_calibrating() && control_home();
    case CC_GO:       /* PR-25 (2.7.0): drive by distance, so many quarter turns of the drive wheel; standing, the stick released, as "come home" */
        return arg != 0 && arg >= -GO_LIMIT && arg <= GO_LIMIT && running_released(sup) && !control_calibrating() && control_go(arg);
    case CC_LAB: {    /* PR-27 (3.1.0): the lab. 00 PP: its program (0 ends it; 2, the pushes, begins as "come home" does; 3.7.0: 1, 3 and 4 are gone); 01 SS: the hold's set (0, 1, 5, 7, 8), standing between two
                         moves or with the motors off; 02 RR: the radius of the arcs to come, standing between two moves. RAM only; nothing else is taken */
        const uint8_t what = (uint8_t)((uint16_t)arg >> 8), which = (uint8_t)((uint16_t)arg & 0xFFu);
        if (what == 0u) { return which == LAB_END ? control_lab(LAB_END) : which == LAB_PUSHES && running_released(sup) && !control_calibrating() && control_lab(which); }
        if (what == 1u) { return which < HOLD_SETS && (motors_off(sup) || (running_released(sup) && !control_turning() && !control_arcs())) && control_hold_choose(which); }
        if (what == 2u) { return running_released(sup) && !control_turning() && !control_arcs() && control_arc_radius(which); } /* 02 RR: the radius of the arcs to come, cm */
        return false;
    }
    /* (CC_TUNE, PR-28, 3.2.0 to 3.6.0: one of the algorithm's numbers at 70 to 130 per cent. Gone with 3.7.0, with the lab's tuning that used it: refused.) */
    case CC_LIMIT: {  /* PR-33 (3.7.0, the owner's approval F28): the limit run, KK VV. 00 00 ends it (at any time); 01 VV the planned lean front to back and 02 VV into an
                         arc, in deg, standing between two moves; 03 VV a tip sideways on the spot, in 0.1 deg, standing. not in a drive by distance or on the way home. RAM only; over with "come home", the link's hold, a direction, another set and the run; nothing else is taken */
        const uint8_t what = (uint8_t)((uint16_t)arg >> 8), value = (uint8_t)((uint16_t)arg & 0xFFu);
        if (what == 0u) { return control_limit_run(0u, value); }
        return running_released(sup) && !control_turning() && !control_arcs() && !control_calibrating() && !control_lab_on() && control_limit_run(what, value);
    }
    case CC_PWM:      /* PR-35 (3.7.0, the owner's approval F28): the drive's PWM at 10 or at 20 kHz, for a comparison by ear. With the motors off, or standing between two
                         moves. RAM only: after switch-on it is 20 */
        if ((arg != 10 && arg != 20) || !(motors_off(sup) || (running_released(sup) && !control_turning() && !control_arcs()))) { return false; }
        control_pwm_told((uint8_t)arg, pwm_slow != (arg == 10));
        pwm_slow = arg == 10;
        return true;
    case CC_TRUTH: {  /* PR-37 (3.9.1, the owner's approval F32: "command 6A again (true place and heading, bounded, blended in, RAM only), now also from the arrow
                         keys"): in three frames: the top two bits say which part (0: cm ahead of home, 1: cm to its left, 2: 0.1 deg from home's direction), the
                         other fourteen are its value, signed. Under set 11, standing between two moves with the stick released; RAM only */
        const uint8_t which = (uint8_t)((uint16_t)arg >> 14);
        const int16_t value = (int16_t)((int16_t)((uint16_t)arg << 2) >> 2);
        return running_released(sup) && !control_turning() && !control_arcs() && control_truth(which, value);
    }
    case CC_DIAL:     /* PR-36 (3.8.0, the owner's approval F29): a rule as a dial, DD VV: one of twelve numbers within its bounds (0: as built), or a side of the landing
                         the fence keeps the robot in, in steps of 5 cm; FF FF: every rule as built again. With the motors off, or standing between two moves. RAM only */
        return (motors_off(sup) || (running_released(sup) && !control_turning() && !control_arcs())) && control_dial((uint8_t)((uint16_t)arg >> 8), (uint8_t)((uint16_t)arg & 0xFFu));
    case CC_SCALE: {  /* PR-26 (2.9.3): the gyro's scale as calibrated, two signed bytes, to the left and to the right; RAM only; with the motors off */
        const int8_t left = (int8_t)(uint8_t)((uint16_t)arg >> 8), right = (int8_t)(uint8_t)((uint16_t)arg & 0xFFu);
        if (left == -128 || right == -128 || !motors_off(sup)) { return false; }
        attitude_scale_set(left, right);
        return true;
    }
    case CC_UPDATE:
        if (arg != ARG_UPDATE || !sup_may_enter_update(sup)) { return false; }
        st.reset_request = ARG_UPDATE;
        return true;
    default:
        return false;
    }
}

static void take_settings(const pp_frame_t *f, const sup_t *sup)
{
    bool taken = false;
    if (st.page >= 1u && st.page <= 3u && motors_off(sup)) { /* PR-11 */
        settings_t next = *settings_get();
        for (int slot = 0; slot < 5; slot++) {
            if (f->present[slot]) { next.gain[5 * (st.page - 1) + slot] = f->values[slot]; }
        }
        taken = settings_apply(&next); /* every value in bounds, or none is taken */
    } else if (st.page == PAGE_BELT && motors_off(sup) && !f->present[2] && !f->present[3] && !f->present[4]) { /* PR-18 */
        settings_t next = *settings_get();
        taken = true;
        for (int slot = 0; slot < SETTINGS_BELT; slot++) {
            if (!f->present[slot]) { continue; }
            if (f->values[slot] > 0xFFFFu) { taken = false; } /* more than the setting can hold: never cut to fit */
            else { next.belt[slot] = (uint16_t)f->values[slot]; }
        }
        taken = taken && settings_apply(&next);
    }
    verdict(taken);
    event(EVENT_SETTINGS, taken ? SETTINGS_EVENT_TAKEN : SETTINGS_EVENT_REFUSED, 0, 0);
}

/* Every tick, after the frames: the order that was kept. */
void commands_give_early(sup_t *sup)
{
    if (early.cc == 0u || sup->mode == MODE_STARTING) { if (sup->dir_active) { early.cc = 0u; } return; }
    if (sup->mode != MODE_RUNNING || sup->dir_active || run_command(early.cc, early.arg, sup)) { early.cc = 0u; }
}

void commands_handle(const pp_frame_t *frame, sup_t *sup)
{
    bool taken;

    sup_on_valid_frame(sup); /* PR-8: any valid frame */

    switch (frame->kind) {
    case PP_FRAME_KEY:
        if (frame->key == 1u) { sup_request_start(sup, SUP_SRC_KEY); }
        else if (frame->key == 2u) { sup_request_stop(sup, SUP_SRC_KEY); }
        else if (frame->key == 8u) {
            st.page = (uint8_t)(st.page >= 4u ? 1u : st.page + 1u);
            st.fast = FAST_OFF; /* PR-19: only beside page 5 */
        }
        break;

    case PP_FRAME_JOYSTICK:
        sup_set_direction(sup, frame->angle);
        break;

    case PP_FRAME_SHORT:
        if (frame->value == VV_CALIBRATE) {
            taken = calibrate(sup);
        } else if (frame->value == VV_FACTORY_ZERO) {
            taken = motors_off(sup) && settings_set_zeros(FACTORY_ROLL, FACTORY_PITCH);
        } else {
            break; /* ignored, C3 too */
        }
        verdict(taken);
        event(EVENT_COMMAND, frame->value, 0, taken ? 0 : 1);
        break;

    case PP_FRAME_COMMAND:
        if ((frame->command == CC_PAGE_5 || frame->command == CC_PAGE_6) && frame->argument == 0) { /* PR-17, PR-18: flag 128 untouched */
            if (frame->command == CC_PAGE_6) {
                st.fast = FAST_OFF;
            } else {
                /* PR-19: asked again within a second while page 5 is shown: fast data on at 25 a second, at 50, off. The rate that leaves half
                   the link free comes first (2.2.0; before it the 50). No app that only reads the page does that; one that does not know the
                   fast data would lose its status lines among the frames. */
                if (st.page == PAGE_ALL_FLAGS && st.flags_asked && sup->tick - st.flags_tick < FAST_AGAIN_TICKS) {
                    st.fast = st.fast == FAST_OFF ? FAST_25 : st.fast == FAST_25 ? FAST_50 : FAST_OFF;
                }
                st.flags_asked = true;
                st.flags_tick = sup->tick;
            }
            st.page = frame->command == CC_PAGE_5 ? PAGE_ALL_FLAGS : PAGE_BELT;
            event(EVENT_COMMAND, frame->command, frame->command == CC_PAGE_5 ? st.fast : 0, 0);
            break;
        }
        if (frame->command == CC_TURN || frame->command == CC_GO || frame->command == CC_HOME) { early.cc = 0u; } /* the newest order wins over a kept one */
        taken = run_command(frame->command, frame->argument, sup) || keeps_early(frame->command, frame->argument, sup);
        verdict(taken);
        event(EVENT_COMMAND, frame->command, frame->argument, taken ? 0 : 1);
        break;

    case PP_FRAME_SETTINGS:
        take_settings(frame, sup);
        break;

    default:
        break;
    }
}
