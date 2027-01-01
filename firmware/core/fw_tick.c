/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The tick, in the order of TM-2. Skeleton: it is complete as far as the
 * safety core goes; attitude, control, commands and telemetry are the modules
 * of modules.h, still to be written (WORKPLAN). Until they exist this file is
 * only type-checked by the host tests, not linked.
 */
#include "fw_tick.h"

#include <string.h>

#include "fw_math.h"
#include "joystick.h"
#include "modules.h"
#include "proto_parser.h"

#define FLY_COUNTS_PER_UNIT 20

static sup_t sup;
static pp_t parser;
static uint32_t tick_count;
static sup_motor_out_t last_motors;
static status_in_t status;
static uint16_t watchdog_resets;
static bool save_reported, save_ok;
static bool trial, clock_ok, settings_read, rolled_back;
static control_box_t last_box;
static bool last_swept;
static struct { uint8_t what, turn, drive; int16_t a, b; uint32_t tick; } note; /* 2.3.0: one that the fast data's queue had no room for comes again */

void fw_init(const sup_boot_t *boot)
{
    sup_init(&sup, boot);
    pp_init(&parser);
    sample_init();
    attitude_init();
    settings_init();
    control_init();
    commands_init();
    telemetry_init();
    fast_init();
    bb_init();
    memset(&note, 0, sizeof note);
    tick_count = 0;
    memset(&last_motors, 0, sizeof last_motors);
    last_swept = false;
    memset(&status, 0, sizeof status);
    status.page = 1;
    watchdog_resets = boot->watchdog_resets;
    save_reported = false;
    trial = boot->trial_unconfirmed;
    clock_ok = boot->clock_ok;
    settings_read = false;
    rolled_back = false;
    const storage_image_t none = {0};
    storage_init(&none);
}

void fw_apply_stored(const storage_image_t *image)
{
    storage_init(image);
    settings_read = true;
}

void fw_note_rolled_back(void) { rolled_back = true; }

uint16_t fw_reset_request(void)
{
    update_in_t u;
    u.update_asked = commands_take_reset_request() != 0u;
    u.trial = trial;
    u.ticks = tick_count;
    u.valid_frames = parser.valid_frames;
    u.self_test_ok = clock_ok && sup.mode != MODE_HW_FAULT;
    u.settings_read = settings_read;
    u.may_reset = sup_may_enter_update(&sup);
    return update_request(&u);
}

bool fw_take_save_request(void) { return commands_take_save_request(); }

bool fw_save_begin(const storage_dev_t *dev)
{
    if (!sup_begin_write(&sup)) { return false; } /* motors off, lying still (SF-16); starts refused from here (25) */
    storage_save_begin(dev, settings_get());
    return true;
}

bool fw_save_step(uint32_t now_ms)
{
    storage_status_t r = storage_save_step(now_ms);
    if (r == STORAGE_WORKING) { return true; }
    if (r != STORAGE_IDLE) {
        sup_end_write(&sup);
        save_ok = r == STORAGE_SAVED;
        save_reported = true; /* the next tick sends the event */
    }
    return false;
}

void fw_status(status_in_t *out) { *out = status; }

const control_box_t *fw_box(void) { return &last_box; } /* for the tests on a PC: what the law told the black box in the last tick */

uint16_t fw_fast_take(uint8_t *dst, uint16_t max)
{
    const uint16_t n = fast_take(dst, max);
    return n != 0u ? n : bb_fetch_take(dst, max); /* PR-22: the black box goes out when no fast data waits */
}

static void forward_events(const sup_event_t *events, uint8_t n)
{
    for (uint8_t i = 0; i < n; i++) { telemetry_event(&events[i], tick_count); }
}

static void take_frames(void)
{
    pp_frame_t frame;
    while (pp_next(&parser, tick_count, &frame)) { commands_handle(&frame, &sup); }
}

void fw_tick(const fw_tick_in_t *in, fw_tick_out_t *out)
{
    attitude_t att;
    sup_in_t sin;
    sup_out_t sout;
    control_in_t cin;
    control_out_t cout;
    telemetry_in_t tin;
    fast_in_t fin;
    bb_in_t bin;
    const settings_t *set = settings_get();

    tick_count++;

    /* 1. Input: the bytes since the last tick, complete frames acted on (TM-3: a stop acts in this tick). */
    for (uint16_t i = 0; i < in->rx_len; i++) {
        pp_push(&parser, in->rx[i], tick_count);
        take_frames();
    }
    take_frames(); /* the time limit of a frame that stopped half way (PR-4) */
    commands_give_early(&sup);
    if (pp_take_settings_refused(&parser)) { commands_settings_refused(); } /* PR-11 */
    if (pp_take_raw_stop(&parser)) { sup_request_stop(&sup, SUP_SRC_KEY); } /* SF-17: the stop bytes always stop */
    if (in->button_click) { sup_button_click(&sup); }
    sup_flow_mark(&sup, SUP_FLOW_INPUT);

    /* 2. Attitude from the raw sensor data. A sample no body can have made counts as none (SF-8). */
    const bool sample = in->sample_new && sample_good(in->gyro);
    if (sample) { attitude_temperature(in->temperature); }
    attitude_update(in->gyro, in->accel, in->enc_drive, sample, sup_motors_on(&sup), &att);

    /* 3. Safety: everything it looks at, then the rules. Commands are those written in the last tick. */
    memset(&sin, 0, sizeof sin);
    sin.s.roll_cd = att.roll_cd;
    sin.s.pitch_cd = att.pitch_cd;
    sin.s.stored_roll_cd = set->zero_roll_cd;
    sin.s.zero_roll_cd = control_balances_at(); /* 3.1.2: where it balanced last; after switch-on the stored zero */
    sin.s.zero_pitch_cd = set->zero_pitch_cd;
    sin.s.fly_a = (int16_t)(in->enc_fly_a / FLY_COUNTS_PER_UNIT); /* cut towards 0, as in the data pack */
    sin.s.fly_b = (int16_t)(in->enc_fly_b / FLY_COUNTS_PER_UNIT);
    sin.s.drive = in->enc_drive;
    sin.s.cmd_a = last_motors.fly_a;
    sin.s.cmd_b = last_motors.fly_b;
    sin.s.cmd_drive = last_motors.drive;
    sin.s.cmd_drive_max = (int16_t)control_drive_limit();
    sin.s.limit_run = control_limit_on();
    { uint8_t stops[3]; control_stops(stops); sin.s.cmd_tens = stops[0]; sin.s.fly_more = stops[1]; sin.s.tilt_deg = stops[2]; }
    memcpy(sin.s.gyro_raw, in->gyro, sizeof sin.s.gyro_raw);
    sin.s.driving = sup.dir_active && joy_map(sup.dir_angle).drive_target != 0;
    sin.s.swept = last_swept;
    sin.s.sample_new = sample;
    sin.s.false_edge = in->false_edge;
    sin.s.battery_mv = in->battery_mv;
    sin.s.start_delay_us = in->start_delay_us;
    sin.s.prev_duration_us = in->prev_duration_us;
    sin.attitude_settled = att.settled;
    sup_step(&sup, &sin, &sout);

    /* 4. Control. It may compute what it likes: only the gate below reaches the pins. */
    cin.att = &att;
    cin.enc_fly_a = in->enc_fly_a;
    cin.enc_fly_b = in->enc_fly_b;
    cin.enc_drive = in->enc_drive;
    cin.sup = &sout;
    cin.battery_mv = in->battery_mv;
    memset(&cout, 0, sizeof cout);
    control_step(&cin, &cout);
    if (cout.not_finite) { sup_stop_not_finite(&sup, &sout); } /* SF-22: before the gate */
    sup_flow_mark(&sup, SUP_FLOW_CONTROL);

    /* 5. Outputs, through the supervisor's gate (SF-11). */
    sup_gate_outputs(&sup, cout.fly_a, cout.fly_b, cout.drive, &out->motors);
    out->motors.drive_fast = commands_pwm_fast(); /* 3.7.0, command 6B: the drive's PWM at 20 kHz, or at 10 */
    last_motors = out->motors;
    sup_flow_mark(&sup, SUP_FLOW_OUTPUT);

    /* 6. Events, and one USB frame built from the state of this tick (PR-15). */
    forward_events(sout.events, sout.n_events);
    forward_events(commands_state()->events, commands_state()->n_events);
    commands_clear_events();
    forward_events(cout.events, cout.n_events);
    if (save_reported) {
        const sup_event_t e = {EVENT_SETTINGS, save_ok ? SETTINGS_EVENT_SAVED : SETTINGS_EVENT_FAILED, 0, 0};
        forward_events(&e, 1);
        save_reported = false;
    }

    tin.att = &att;
    tin.fly_a = sin.s.fly_a;
    tin.fly_b = sin.s.fly_b;
    tin.drive = sin.s.drive;
    tin.motors = out->motors;
    tin.mode = (uint8_t)sup.mode;
    tin.reason = sup.reason;
    /* PR-22: the black box, every tick of a run. It only keeps. */
    bin.roll_cd = att.roll_cd;
    bin.pitch_cd = att.pitch_cd;
    bin.heading_cd = att.heading_cd;
    bin.roll_rate = (int16_t)(int32_t)(10.0f * att.roll_rate);
    bin.pitch_rate = (int16_t)(int32_t)(10.0f * att.pitch_rate);
    bin.turn_rate = (int16_t)(int32_t)(10.0f * att.turn_rate);
    bin.enc_fly_a = in->enc_fly_a;
    bin.enc_fly_b = in->enc_fly_b;
    bin.enc_drive = in->enc_drive;
    bin.cmd_a = out->motors.fly_a;
    bin.cmd_b = out->motors.fly_b;
    bin.cmd_drive = out->motors.drive;
    bin.motors_on = out->motors.enable;
    bin.running = sup.mode == MODE_RUNNING;
    bin.reason = sup.reason;
    bin.tick = tick_count;
    bin.law = cout.box;
    last_box = cout.box;
    last_swept = cout.swept;
    bb_tick(&bin);

    tin.flags = (uint16_t)(sup.flags | cout.flags | commands_state()->flags | storage_flags(set)
                           | (rolled_back ? FLAG_ROLLED_BACK : 0u) | (bb_waits() ? FLAG_BOX_WAITS : 0u));
    tin.zero_roll_cd = set->zero_roll_cd;
    tin.zero_pitch_cd = set->zero_pitch_cd;
    tin.balance_roll_cd = cout.balance_roll_cd;
    tin.balance_pitch_cd = cout.balance_pitch_cd;
    tin.features = set->features;
    tin.battery_mv = in->battery_mv;
    tin.step_us = in->prev_duration_us;
    tin.tick = tick_count;
    tin.sample_late = !sample || in->false_edge;
    tin.valid_frames = parser.valid_frames;
    tin.link_errors = parser.link_errors;
    tin.watchdog_resets = watchdog_resets;
    out->usb_len = telemetry_tick(&tin, &out->usb);

    /* PR-19: the same tick for the Bluetooth link, if an app asked for it and is still there. */
    if (sup.link_age >= FAST_LINK_TICKS) { commands_link_lost(); bb_fetch(BB_FETCH_STOP); }
    fin.att = &att;
    fin.enc_fly_a = in->enc_fly_a;
    fin.enc_fly_b = in->enc_fly_b;
    fin.enc_drive = in->enc_drive;
    fin.motors = out->motors;
    fin.mode = (uint8_t)sup.mode;
    fin.reason = sup.reason;
    fin.balance_roll_cd = cout.balance_roll_cd;
    fin.balance_pitch_cd = cout.balance_pitch_cd;
    fin.battery_mv = in->battery_mv;
    fin.tick = tick_count;
    fin.sample_late = tin.sample_late;
    fin.level = bb_fetching() ? FAST_OFF : commands_state()->fast; /* PR-22: while the black box is fetched the link is its own */
    memset(&fin.told, 0, sizeof fin.told);
    if (fin.level != FAST_OFF && fast_law_due(tick_count)) { control_told(&fin.told); }
    fast_tick(&fin);
    if (cout.box.note != 0u) {
        note.what = cout.box.note;
        note.turn = cout.box.turn_variant;
        note.drive = cout.box.drive_variant;
        note.a = cout.box.note_a;
        note.b = cout.box.note_b;
        note.tick = tick_count;
    }
    if (note.what != 0u && (fin.level == FAST_OFF || fast_note(note.tick, note.what, note.turn, note.drive, note.a, note.b))) { note.what = 0; }

    status.roll_cd = att.roll_cd;
    status.pitch_cd = att.pitch_cd;
    status.battery_mv = in->battery_mv;
    status.fly_a = sin.s.fly_a;
    status.fly_b = sin.s.fly_b;
    status.drive = sin.s.drive;
    status.page = commands_state()->page;
    memcpy(status.gain, set->gain, sizeof status.gain);
    memcpy(status.belt, set->belt, sizeof status.belt);
    status.zero_roll_cd = set->zero_roll_cd;
    status.zero_pitch_cd = set->zero_pitch_cd;
    status.reason = sup.reason;
    status.flags = tin.flags;

    /* 7. The watchdog is fed only if every stage above ran, once and in order (SF-10). */
    out->feed_watchdog = sup_watchdog_may_feed(&sup);
}
