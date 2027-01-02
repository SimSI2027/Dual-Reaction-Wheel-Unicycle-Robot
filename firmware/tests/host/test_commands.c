/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * T2: every frame of 02-protocol, taken and refused as its table says (PR-9 to
 * PR-12, PR-17). The frames go through the real parser and the real supervisor;
 * the control law's calls are recorded by the stand-ins below.
 */
#include <string.h>

#include "crc.h"
#include "modules.h"
#include "t.h"

/* ---- stand-ins for the control law ---- */
static bool turning, calibrating;
static int turn_calls, end_calls, cal_calls;
static int16_t last_turn;
static int16_t balance_roll = 350, balance_pitch = 80;
static bool refuse_turn;

static uint32_t built_in(uint8_t slot)
{
    uint32_t lo, hi, def;
    settings_bounds(slot, &lo, &hi, &def);
    return def;
}
bool control_turn_by(int16_t t) { turn_calls++; last_turn = t; if (refuse_turn) { return false; } turning = true; return true; }
bool control_turn_end(void) { end_calls++; turning = false; return true; }
bool control_calibrate(void) { cal_calls++; calibrating = true; return true; }
bool control_turning(void) { return turning; }
bool control_calibrating(void) { return calibrating; }
void control_balance_point(int16_t *r, int16_t *p) { *r = balance_roll; *p = balance_pitch; }
/* 2.3.0: the law variants and the black box, recorded */
static int choose_calls, fetch_calls;
static uint8_t chosen_turn, chosen_drive;
static uint16_t fetched;
static bool box_recording;
bool control_choose(uint8_t tv, uint8_t dv) { choose_calls++; if (tv >= TURN_VARIANTS || dv >= DRIVE_VARIANTS || turning) { return false; } chosen_turn = tv; chosen_drive = dv; return true; }
static int home_calls;
static bool home_refuses;
bool control_home(void) { home_calls++; return !home_refuses && !turning; }
static int go_calls;
static int16_t gone;
static int scale_calls, scale_left, scale_right;
void attitude_scale_set(int8_t left, int8_t right) { scale_calls++; scale_left = left; scale_right = right; }
bool control_go(int16_t quarters) { go_calls++; if (home_refuses || turning) { return false; } gone = quarters; return true; }
/* 3.1.0: the lab and the hold's set, recorded */
static int lab_calls, hold_calls;
static uint8_t lab_program, hold_set;
static bool lab_refuses, arcs;
bool control_lab(uint8_t program) { lab_calls++; if (lab_refuses) { return false; } lab_program = program; return true; }
bool control_hold_choose(uint8_t set) { hold_calls++; if (set >= HOLD_SETS || ((HOLD_ARE >> set) & 1u) == 0u) { return false; } hold_set = set; return true; }
static bool lab_runs;
static int limit_calls, limit_what, limit_value, dial_calls, dial_which, dial_value, pwm_changes, pwm_told, pwm_khz;
static bool limit_is;
bool control_limit_run(uint8_t what, uint8_t value) { limit_calls++; if (what > 3u) { return false; } limit_what = what; limit_value = value; limit_is = what != 0u; return true; }
bool control_limit_on(void) { return limit_is; }
bool control_dial(uint8_t which, uint8_t value) { dial_calls++; if (which > 15u && which != 0xFFu) { return false; } dial_which = which; dial_value = value; return true; }
uint8_t control_dial_is(uint8_t which) { (void)which; return 0; }
static int truth_calls, truth_which, truth_value;
bool control_truth(uint8_t which, int16_t value) { truth_calls++; if (which > 2u) { return false; } truth_which = which; truth_value = value; return true; }
void control_pwm_told(uint8_t khz, bool changed) { pwm_told++; pwm_khz = khz; if (changed) { pwm_changes++; } }
bool control_lab_on(void) { return lab_runs; }
static bool answers; /* 3.3.0: the set that always answers is chosen */
bool control_answers(void) { return answers; }
bool control_arcs(void) { return arcs; }
static int radius_calls;
static uint8_t radius_cm;
bool control_arc_radius(uint8_t cm) { radius_calls++; if (cm != 0u && (cm < 12u || cm > 60u)) { return false; } radius_cm = cm; return true; }
bool bb_fetch(uint16_t which) { fetch_calls++; if (box_recording || (which > 5u && which != BB_FETCH_ALL && which != BB_FETCH_STOP)) { return false; } fetched = which; return true; }

static const sup_boot_t BOOT_OK = {.sensor_ok = true, .storage_ok = true, .clock_ok = true};
static sup_t sup;
static sup_in_t in;
static sup_out_t out;
static pp_t parser;
static uint32_t now;
static int16_t gyro_tick;

static void tick(void)
{
    in.s.gyro_raw[0] = gyro_tick++;
    sup_step(&sup, &in, &out);
    now++;
}

static void ticks(int n)
{
    for (int i = 0; i < n; i++) { tick(); }
}

static void feed(const uint8_t *b, int n)
{
    pp_frame_t f;
    for (int i = 0; i < n; i++) {
        pp_push(&parser, b[i], now);
        while (pp_next(&parser, now, &f)) { commands_handle(&f, &sup); }
    }
}

static void key(uint8_t k) { const uint8_t b[] = {0x79, 0x62, k, 0x0A, 0x0D}; feed(b, 5); }
static void joystick(uint8_t a, uint8_t c) { const uint8_t b[] = {0x79, 0x64, a, c, 0x0A, 0x0D}; feed(b, 6); }
static void short_cmd(uint8_t v) { const uint8_t b[] = {0x79, 0x76, v, 0x0A, 0x0D}; feed(b, 5); }

static void command(uint8_t cc, int arg)
{
    uint8_t b[] = {0x79, 0x78, cc, (uint8_t)((unsigned)arg >> 8), (uint8_t)arg, 0, 0x0A, 0x0D};
    b[5] = crc8_smbus(&b[2], 3);
    feed(b, 8);
}

static void settings_frame(const uint32_t *v, const uint8_t *len)
{
    uint8_t b[34] = {0xAA, 0xAF};
    int n = 7;
    for (int s = 0; s < 5; s++) {
        b[2 + s] = len[s];
        uint32_t x = v[s];
        for (int d = len[s] - 1; d >= 0; d--) { b[n + d] = (uint8_t)('0' + x % 10u); x /= 10u; }
        n += len[s];
    }
    b[n++] = 0x0A; b[n++] = 0x0D;
    feed(b, n);
}

/* The last event of this kind since the last clear; 0 if none. */
static const sup_event_t *last_event(uint8_t id)
{
    const commands_state_t *c = commands_state();
    for (int i = c->n_events - 1; i >= 0; i--) {
        if (c->events[i].id == id) { return &c->events[i]; }
    }
    return 0;
}

static bool refused(void) { return (commands_state()->flags & FLAG_CMD_REFUSED) != 0; }

/* Command 8 event: (command byte, argument, 0 taken / 1 refused). */
static bool reported(uint8_t cc, int arg, int taken)
{
    const sup_event_t *e = last_event(EVENT_COMMAND);
    return e && e->a == cc && e->b == (int16_t)arg && e->c == (taken ? 0 : 1);
}

/* Did the last command get taken? Flag, event and nothing else said. */
static void expect(uint8_t cc, int arg, bool taken)
{
    CHECK_EQ(refused(), !taken);
    CHECK(reported(cc, arg, taken));
    commands_clear_events();
}

static void upright(void)
{
    memset(&in, 0, sizeof in);
    in.s.roll_cd = 300; in.s.pitch_cd = 100; in.s.zero_roll_cd = 300; in.s.zero_pitch_cd = 100;
    in.s.battery_mv = 24000; in.s.sample_new = true; in.attitude_settled = true;
}

/* Powered on, upright and quiet, 5 s later. */
static void ready(void)
{
    sup_init(&sup, &BOOT_OK);
    pp_init(&parser);
    commands_init();
    settings_init();
    turning = calibrating = refuse_turn = false;
    turn_calls = end_calls = cal_calls = 0;
    upright();
    now = 0;
    ticks(START_UPTIME_TICKS);
}

static void lying_still(void)
{
    ready();
    in.s.pitch_cd = -9500;
    ticks(STILL_TICKS + 2);
}

static void running(void)
{
    ready();
    key(1);
    ticks(T_STANDS_TICKS); /* let go at its balance point, it stands by itself (CT-13) */
    joystick(0xFF, 0xFF); /* released */
    tick();
    CHECK_EQ(sup.mode, MODE_RUNNING);
}

static void test_keys_and_joystick(void)
{
    ready();
    CHECK_EQ(commands_state()->page, 1);
    key(1); tick(); CHECK(out.motors_on);                    /* key 1: start */
    key(2); tick(); CHECK(!out.motors_on);                   /* key 2: stop, in the tick of the frame */
    CHECK_EQ(out.events[0].b, SUP_SRC_KEY);

    /* key 8: 1, 2, 3, 4, 1 */
    ready();
    for (int p = 2; p <= 5; p++) { key(8); CHECK_EQ(commands_state()->page, p == 5 ? 1 : p); }

    /* any other key does nothing, not even to flag 128 */
    for (int k = 0; k < 256; k++) {
        if (k == 1 || k == 2 || k == 8) { continue; }
        ready();
        key((uint8_t)k); tick();
        CHECK(!out.motors_on && !out.run_started && commands_state()->page == 1 && !refused() && commands_state()->n_events == 0);
        CHECK(!commands_state()->save_request && commands_state()->reset_request == 0);
    }

    running();
    joystick(0xFF, 0x0F); tick();                            /* forward, 270 */
    CHECK(out.direction_active && out.direction_angle == 270);
    joystick(0xFF, 0xFF); tick(); CHECK(!out.direction_active);

    /* every frame renews the link (PR-8), even one that is refused */
    ready(); key(1); tick();
    for (int i = 0; i < 4; i++) { ticks(SF6_LINK_TICKS - 5); command(0x99, 0); }
    CHECK(out.motors_on);
}

static void test_short_commands(void)
{
    /* C1: running, stick released, no turn */
    running(); short_cmd(0xC1); CHECK_EQ(cal_calls, 1); expect(0xC1, 0, true);
    ready(); short_cmd(0xC1); CHECK_EQ(cal_calls, 0); expect(0xC1, 0, false);
    running(); turning = true; short_cmd(0xC1); CHECK_EQ(cal_calls, 0); expect(0xC1, 0, false);
    running(); joystick(0xFF, 0x0F); tick(); commands_clear_events(); short_cmd(0xC1); CHECK_EQ(cal_calls, 0); expect(0xC1, 0, false);
    ready(); key(1); tick(); short_cmd(0xC1); expect(0xC1, 0, false); /* starting is not running */

    /* C2: factory zeros, motors off */
    ready(); settings_set_zeros(350, 50); short_cmd(0xC2);
    CHECK_EQ(settings_get()->zero_roll_cd, 300); CHECK_EQ(settings_get()->zero_pitch_cd, 100); expect(0xC2, 0, true);
    running(); settings_set_zeros(350, 50); short_cmd(0xC2); CHECK_EQ(settings_get()->zero_roll_cd, 350); expect(0xC2, 0, false);

    /* C3 and every other value: ignored */
    for (int v = 0; v < 256; v++) {
        if (v == 0xC1 || v == 0xC2) { continue; }
        lying_still();
        settings_set_zeros(350, 50);
        short_cmd((uint8_t)v);
        CHECK(!refused() && commands_state()->n_events == 0 && cal_calls == 0 && settings_get()->zero_roll_cd == 350);
    }
}

static void test_turn_commands(void)
{
    /* 10: running, stick released, no calibration */
    running(); command(0x10, 900); CHECK(turn_calls == 1 && last_turn == 900); expect(0x10, 900, true);
    running(); command(0x10, -3600); CHECK_EQ(last_turn, -3600); expect(0x10, -3600, true);
    running(); command(0x10, 3601); CHECK_EQ(turn_calls, 0); expect(0x10, 3601, false);
    running(); command(0x10, -3601); expect(0x10, -3601, false);
    ready(); command(0x10, 900); CHECK_EQ(turn_calls, 0); expect(0x10, 900, false);
    running(); calibrating = true; command(0x10, 900); CHECK_EQ(turn_calls, 0); expect(0x10, 900, false);
    running(); joystick(0xB4, 0x00); tick(); commands_clear_events(); command(0x10, 900); expect(0x10, 900, false);
    running(); refuse_turn = true; command(0x10, 900); expect(0x10, 900, false); /* the control law says no */

    /* 11: only while a turn is in progress */
    running(); turning = true; command(0x11, 0); CHECK_EQ(end_calls, 1); expect(0x11, 0, true);
    running(); command(0x11, 0); CHECK_EQ(end_calls, 0); expect(0x11, 0, false);
    running(); turning = true; command(0x11, 1); CHECK_EQ(end_calls, 0); expect(0x11, 1, false);

    /* 20: as C1 */
    running(); command(0x20, 0); CHECK_EQ(cal_calls, 1); expect(0x20, 0, true);
    running(); turning = true; command(0x20, 0); expect(0x20, 0, false);
    running(); command(0x20, 1); CHECK_EQ(cal_calls, 0); expect(0x20, 1, false);
}

static void test_settings_commands(void)
{
    /* 22, 23: a zero by value, motors off */
    ready(); command(0x22, 350); CHECK(settings_get()->zero_roll_cd == 350 && settings_get()->zero_pitch_cd == 100); expect(0x22, 350, true);
    ready(); command(0x22, 501); CHECK_EQ(settings_get()->zero_roll_cd, 300); expect(0x22, 501, false);
    ready(); command(0x22, -1); expect(0x22, -1, false);
    ready(); command(0x23, -100); CHECK_EQ(settings_get()->zero_pitch_cd, -100); expect(0x23, -100, true);
    ready(); command(0x23, 301); CHECK_EQ(settings_get()->zero_pitch_cd, 100); expect(0x23, 301, false);
    running(); command(0x22, 350); CHECK_EQ(settings_get()->zero_roll_cd, 300); expect(0x22, 350, false);
    running(); command(0x23, 0); expect(0x23, 0, false);

    /* 24: motors off, after a run of at least 10 s */
    ready(); command(0x24, 0); CHECK_EQ(settings_get()->zero_roll_cd, 300); expect(0x24, 0, false);
    running();
    while (sup.run_ticks < ADOPT_MIN_RUN_TICKS) { joystick(0xFF, 0xFF); tick(); }
    command(0x24, 0); expect(0x24, 0, false);               /* still running */
    key(2); tick(); commands_clear_events();
    command(0x24, 0);
    CHECK_EQ(settings_get()->zero_roll_cd, 350); CHECK_EQ(settings_get()->zero_pitch_cd, 80); expect(0x24, 0, true);
    settings_init(); balance_roll = 900; command(0x24, 0); CHECK_EQ(settings_get()->zero_roll_cd, 300); expect(0x24, 0, false);
    balance_roll = 350;
    running(); ticks(100); key(2); tick(); command(0x24, 0); expect(0x24, 0, false); /* a short run */

    /* 32: built-in gains and factory zeros, motors off; argument 0x4446 */
    ready(); settings_set_gain(0, 433); settings_set_zeros(350, 50);
    command(0x32, 0x4446);
    CHECK(settings_get()->zero_roll_cd == 300 && settings_get()->gain[0] == built_in(0));
    CHECK(last_event(EVENT_SETTINGS) && last_event(EVENT_SETTINGS)->a == SETTINGS_EVENT_DEFAULTS);
    expect(0x32, 0x4446, true);
    ready(); settings_set_gain(0, 433); command(0x32, 0x4445); CHECK_EQ(settings_get()->gain[0], 433); expect(0x32, 0x4445, false);
    running(); command(0x32, 0x4446); expect(0x32, 0x4446, false);

    /* 40: features, motors off */
    ready(); command(0x40, 5); CHECK_EQ(settings_get()->features, 5); expect(0x40, 5, true);
    ready(); command(0x40, 8); CHECK_EQ(settings_get()->features, 7); expect(0x40, 8, false);
    ready(); command(0x40, -1); expect(0x40, -1, false);
    running(); command(0x40, 0); CHECK_EQ(settings_get()->features, 7); expect(0x40, 0, false);
}

static void test_save_and_update(void)
{
    /* 30: motors off, lying still 2 s, argument 0x5356, once in 10 s */
    lying_still(); command(0x30, 0x5356); CHECK(commands_state()->save_request); expect(0x30, 0x5356, true);
    CHECK(commands_take_save_request()); CHECK(!commands_take_save_request());
    command(0x30, 0x5356); CHECK(!commands_state()->save_request); expect(0x30, 0x5356, false); /* too soon */
    ticks(SAVE_MIN_TICKS); command(0x30, 0x5356); expect(0x30, 0x5356, true);
    lying_still(); command(0x30, 0x5355); CHECK(!commands_state()->save_request); expect(0x30, 0x5355, false);
    ready(); ticks(STILL_TICKS); command(0x30, 0x5356); expect(0x30, 0x5356, false); /* upright: somebody holds it */
    ready(); in.s.pitch_cd = -9500; ticks(STILL_TICKS - 2); command(0x30, 0x5356); expect(0x30, 0x5356, false);
    lying_still(); sup.saving = true; command(0x30, 0x5356); expect(0x30, 0x5356, false);
    lying_still(); sup.no_storage = true; command(0x30, 0x5356); expect(0x30, 0x5356, false); /* Q5: no saving */

    /* 50: update bootloader, motors off, lying still 2 s, argument 0x5550 */
    lying_still(); command(0x50, 0x5550); CHECK_EQ(commands_state()->reset_request, 0x5550); expect(0x50, 0x5550, true);
    CHECK_EQ(commands_take_reset_request(), 0x5550); CHECK_EQ(commands_take_reset_request(), 0);
    lying_still(); command(0x50, 0x5551); CHECK_EQ(commands_state()->reset_request, 0); expect(0x50, 0x5551, false);
    ready(); command(0x50, 0x5550); CHECK_EQ(commands_state()->reset_request, 0); expect(0x50, 0x5550, false);
    running(); command(0x50, 0x5550); CHECK_EQ(commands_state()->reset_request, 0); expect(0x50, 0x5550, false);
    lying_still(); sup.no_storage = true; command(0x50, 0x5550); expect(0x50, 0x5550, true); /* needs no EEPROM */
}

static void test_page_5_and_flag_128(void)
{
    /* 60: always; neither sets nor clears flag 128 (PR-17) */
    ready(); command(0x60, 0); CHECK_EQ(commands_state()->page, PAGE_ALL_FLAGS); CHECK(!refused()); CHECK(reported(0x60, 0, 1));
    key(8); CHECK_EQ(commands_state()->page, 1);             /* from 5: 1 */
    command(0x99, 0); CHECK(refused());                       /* unknown: flag 128 */
    command(0x60, 0); CHECK(refused() && commands_state()->page == 5);
    running(); command(0x60, 0); CHECK_EQ(commands_state()->page, 5);

    /* flag 128 stays until the next command that is taken (PR-12) */
    ready(); command(0x99, 7); expect(0x99, 7, false);
    CHECK(refused()); key(8); joystick(0xFF, 0xFF); key(2); tick(); CHECK(refused()); /* keys and the stick do not clear it */
    command(0x23, 100); CHECK(!refused());
    command(0x23, 999); CHECK(refused()); short_cmd(0xC2); CHECK(!refused());
}

/* PR-22: command 62 fetches the black box, with the motors off only. PR-23: command 63 chooses the laws, in RAM, standing. */
static void test_black_box_and_variants(void)
{
    /* 62: every slot, one slot, enough; only reads, so it needs nothing but still motors */
    ready(); fetch_calls = 0; box_recording = false;
    command(0x62, 0x00FF); expect(0x62, 0x00FF, true); CHECK_EQ(fetched, BB_FETCH_ALL);
    command(0x62, 3); expect(0x62, 3, true); CHECK_EQ(fetched, 3);
    command(0x62, 0x0100); expect(0x62, 0x0100, true); CHECK_EQ(fetched, BB_FETCH_STOP);
    command(0x62, 6); expect(0x62, 6, false);                           /* no such slot */
    box_recording = true; command(0x62, 0); expect(0x62, 0, false);     /* the half second after a run is still being written */
    box_recording = false;
    lying_still(); command(0x62, 0); expect(0x62, 0, true);
    running(); fetch_calls = 0; command(0x62, 0x00FF); expect(0x62, 0x00FF, false); CHECK_EQ(fetch_calls, 0); /* never in a run: the link is the stop's */
    CHECK_EQ(sup.mode, MODE_RUNNING);                                   /* and a refused fetch changes nothing */

    /* 63: turn variant in the high four bits, drive variant in the low four */
    ready(); choose_calls = 0;
    command(0x63, 0x21); expect(0x63, 0x21, true); CHECK_EQ(chosen_turn, 2); CHECK_EQ(chosen_drive, 1);
    command(0x63, 0x00); expect(0x63, 0x00, true); CHECK_EQ(chosen_turn, 0); CHECK_EQ(chosen_drive, 0);
    command(0x63, 0x40); expect(0x63, 0x40, false);                     /* no such turning law */
    command(0x63, 0x04); expect(0x63, 0x04, false);                     /* no such driving law */
    command(0x63, 0x100); expect(0x63, 0x100, false);
    CHECK_EQ(chosen_turn, 0); CHECK_EQ(chosen_drive, 0);
    lying_still(); command(0x63, 0x33); expect(0x63, 0x33, true);
    running(); command(0x63, 0x12); expect(0x63, 0x12, true); CHECK_EQ(chosen_turn, 1); CHECK_EQ(chosen_drive, 2); /* standing, the stick released */
    joystick(0x01, 0x0E); tick(); choose_calls = 0;                     /* 270: forward */
    command(0x63, 0x31); expect(0x63, 0x31, false); CHECK_EQ(choose_calls, 0); CHECK_EQ(chosen_turn, 1); /* not in a drive */
    joystick(0xFF, 0xFF); tick(); command(0x10, 900); CHECK(turning);
    command(0x63, 0x31); expect(0x63, 0x31, false); CHECK_EQ(chosen_turn, 1); /* nor in a turn: the law says no */
    /* neither saves anything nor leaves a flag behind */
    CHECK_EQ(commands_state()->flags & FLAG_UNSAVED_CHANGES, 0);
}

/* PR-25 (2.7.0): drive by distance. Only in a run, standing with the stick released; 1 to 40 quarter turns of the drive wheel either way; the law may say no. */
static void test_drive_by_distance(void)
{
    ready(); go_calls = 0; gone = 0; home_refuses = false;
    command(0x65, 16); expect(0x65, 16, false); CHECK_EQ(go_calls, 0);   /* the motors are off */
    lying_still(); command(0x65, 16); expect(0x65, 16, false); CHECK_EQ(go_calls, 0);
    running(); command(0x65, 16); expect(0x65, 16, true); CHECK_EQ(go_calls, 1); CHECK_EQ(gone, 16);
    command(0x65, 0xFFF0); expect(0x65, 0xFFF0, true); CHECK_EQ(gone, -16); /* back */
    command(0x65, 40); expect(0x65, 40, true); CHECK_EQ(gone, 40);
    command(0x65, 0xFFD8); expect(0x65, 0xFFD8, true); CHECK_EQ(gone, -40);
    go_calls = 0;
    command(0x65, 0); expect(0x65, 0, false);                             /* nothing, and more than 2.08 m, are no orders */
    command(0x65, 41); expect(0x65, 41, false);
    command(0x65, 0xFFD7); expect(0x65, 0xFFD7, false);
    command(0x65, 0x1000); expect(0x65, 0x1000, false); CHECK_EQ(go_calls, 0);
    joystick(0x01, 0x0E); tick();                                        /* 270: forward. Not in a drive: the stick is the owner's */
    command(0x65, 16); expect(0x65, 16, false); CHECK_EQ(go_calls, 0);
    joystick(0xFF, 0xFF); tick();
    home_refuses = true; command(0x65, 16); expect(0x65, 16, false); CHECK_EQ(go_calls, 1); /* the law says no: a turn, a wall, on its way home */
    home_refuses = false; command(0x65, 16); expect(0x65, 16, true);
    CHECK_EQ(sup.mode, MODE_RUNNING);
    CHECK_EQ(commands_state()->flags & FLAG_UNSAVED_CHANGES, 0);
}

/* PR-26 (2.9.3): the gyro's scale as calibrated: two signed bytes, to the left and to the right, in steps of 1/4000. Only with the motors off; RAM. */
/* 3.3.0: an order that comes while the start still feels hands is kept, the newest one, and given as soon as the robot is free; only under the set that always answers. */
static void test_early_order(void)
{
    lying_still(); home_refuses = false; turning = false; arcs = false; go_calls = turn_calls = 0; gone = 0;
    CHECK_EQ(sup.mode, MODE_OFF);
    sup.mode = MODE_STARTING;
    command(0x65, 12); expect(0x65, 12, false);                            /* any other set: refused, as ever */
    commands_give_early(&sup); CHECK_EQ(go_calls, 0);
    answers = true;
    command(0x65, 12); expect(0x65, 12, true); CHECK_EQ(go_calls, 0);
    command(0x65, 41); expect(0x65, 41, false);                            /* (no order: nothing is kept) */
    command(0x65, 14); expect(0x65, 14, true); CHECK_EQ(go_calls, 0);
    commands_give_early(&sup); CHECK_EQ(go_calls, 0);
    sup.mode = MODE_RUNNING;
    home_refuses = true; commands_give_early(&sup); CHECK_EQ(gone, 0);     /* the law is not ready in this tick: the next one */
    home_refuses = false; commands_give_early(&sup); CHECK_EQ(gone, 14);
    gone = 0; commands_give_early(&sup); CHECK_EQ(gone, 0);                /* once */
    sup.mode = MODE_STARTING; command(0x10, 900); expect(0x10, 900, true); /* a newer order wins over the kept one */
    sup.mode = MODE_RUNNING; go_calls = 0; command(0x65, 8); CHECK_EQ(gone, 8);
    const int before = turn_calls; commands_give_early(&sup); CHECK_EQ(turn_calls, before);
    sup.mode = MODE_STARTING; command(0x65, 9); expect(0x65, 9, true);
    sup.mode = MODE_OFF; gone = 0; commands_give_early(&sup);              /* the run ended: it is forgotten */
    sup.mode = MODE_RUNNING; commands_give_early(&sup); CHECK_EQ(gone, 0);
    sup.mode = MODE_STARTING; command(0x65, 9); expect(0x65, 9, true);
    commands_link_lost();                                                  /* ... and with the link */
    sup.mode = MODE_RUNNING; commands_give_early(&sup); CHECK_EQ(gone, 0);
    answers = false; sup.mode = MODE_OFF;
}

static void test_gyro_scale(void)
{
    ready(); scale_calls = 0;
    command(0x66, 0x50D8); expect(0x66, 0x50D8, true); CHECK_EQ(scale_calls, 1); CHECK_EQ(scale_left, 80); CHECK_EQ(scale_right, -40);
    command(0x66, 0x0000); expect(0x66, 0x0000, true); CHECK_EQ(scale_left, 0); CHECK_EQ(scale_right, 0);   /* none: also a calibration's answer */
    command(0x66, 0x7F81); expect(0x66, 0x7F81, true); CHECK_EQ(scale_left, 127); CHECK_EQ(scale_right, -127);
    lying_still(); command(0x66, 0x0A0A); expect(0x66, 0x0A0A, true); CHECK_EQ(scale_left, 10);
    scale_calls = 0;
    command(0x66, 0x8000); expect(0x66, 0x8000, false);                  /* -128 is no value */
    command(0x66, 0x0080); expect(0x66, 0x0080, false); CHECK_EQ(scale_calls, 0);
    running(); command(0x66, 0x50D8); expect(0x66, 0x50D8, false); CHECK_EQ(scale_calls, 0); CHECK_EQ(scale_left, 10);   /* never in a run */
    CHECK_EQ(sup.mode, MODE_RUNNING);
    CHECK_EQ(commands_state()->flags & FLAG_UNSAVED_CHANGES, 0);         /* nothing is saved, and no flag is left behind */
}

/* PR-27 (3.1.0): the lab. 67 00 PP: its program, 1 to 3, only in a run, standing with the stick released; 0 ends it at any time. 67 01 SS: the set of the
   standing wheel's hold (3.9.1: 0, 1, 8, 9, 10 and 11), with the motors off or standing between two moves. Nothing else; RAM. */
static void test_lab(void)
{
    ready(); lab_calls = hold_calls = 0; lab_refuses = false; arcs = false;
    command(0x67, 0x0001); expect(0x67, 0x0001, false); CHECK_EQ(lab_calls, 0);            /* the motors are off: no lab */
    command(0x67, 0x0101); expect(0x67, 0x0101, true); CHECK_EQ(hold_set, 1);              /* ... but the set may be told */
    command(0x67, 0x0108); expect(0x67, 0x0108, true); CHECK_EQ(hold_set, 8);              /* 3.7.0: the lean */
    command(0x67, 0x0109); expect(0x67, 0x0109, true); CHECK_EQ(hold_set, 9);              /* 3.8.0: the lean by the speed that is left */
    command(0x67, 0x010A); expect(0x67, 0x010A, true); CHECK_EQ(hold_set, 10);             /* 3.9.0: silk and long runs */
    command(0x67, 0x010B); expect(0x67, 0x010B, true); CHECK_EQ(hold_set, 11);             /* 3.9.1: the map and the ring */
    command(0x67, 0x010C); expect(0x67, 0x010C, false); CHECK_EQ(hold_set, 11);
    for (int16_t old = 2; old <= 7; old++) {                                              /* the sets 2, 3, 4 and 6 went with 3.7.0, 5 and 7 with 3.8.0 */
        command(0x67, (int16_t)(0x0100 + old)); expect(0x67, (int16_t)(0x0100 + old), false); CHECK_EQ(hold_set, 11);
    }
    command(0x67, 0x0100); expect(0x67, 0x0100, true); CHECK_EQ(hold_set, 0);
    lying_still(); command(0x67, 0x0002); expect(0x67, 0x0002, false); CHECK_EQ(lab_calls, 0);
    running();
    command(0x67, 0x0002); expect(0x67, 0x0002, true); CHECK_EQ(lab_program, LAB_PUSHES);
    lab_calls = 0;
    command(0x67, 0x0001); expect(0x67, 0x0001, false);                                    /* 3.7.0: the tuning, the duel and the random orders are gone */
    command(0x67, 0x0003); expect(0x67, 0x0003, false);
    command(0x67, 0x0004); expect(0x67, 0x0004, false); CHECK_EQ(lab_calls, 0);
    command(0x67, 0x022D); expect(0x67, 0x022D, true); CHECK_EQ(radius_cm, 45);            /* 02 RR: the radius of the arcs to come */
    command(0x67, 0x020C); expect(0x67, 0x020C, true); CHECK_EQ(radius_cm, 12);
    command(0x67, 0x020B); expect(0x67, 0x020B, false); CHECK_EQ(radius_cm, 12);           /* 12 to 60 cm ... */
    command(0x67, 0x023D); expect(0x67, 0x023D, false);
    command(0x67, 0x0200); expect(0x67, 0x0200, true); CHECK_EQ(radius_cm, 0);             /* ... or 0: the turning law's own */
    command(0x67, 0x0000); expect(0x67, 0x0000, true); CHECK_EQ(lab_program, LAB_END);
    lab_calls = 0;
    command(0x67, 0x0005); expect(0x67, 0x0005, false);                                    /* no such program */
    command(0x67, 0x0300); expect(0x67, 0x0300, false);
    command(0x67, (int16_t)0xFF01); expect(0x67, (int16_t)0xFF01, false); CHECK_EQ(lab_calls, 0);
    lab_refuses = true; command(0x67, 0x0002); expect(0x67, 0x0002, false); CHECK_EQ(lab_calls, 1); lab_refuses = false;  /* the law may say no */
    command(0x67, 0x0100); expect(0x67, 0x0100, true); CHECK_EQ(hold_set, 0);              /* standing in a run: the set */
    turning = true; hold_calls = 0;
    command(0x67, 0x0105); expect(0x67, 0x0105, false); CHECK_EQ(hold_calls, 0);           /* not in a turn */
    command(0x67, 0x0002); expect(0x67, 0x0002, true);                                     /* (the law itself refuses a lab in a turn) */
    turning = false; arcs = true;
    command(0x67, 0x0105); expect(0x67, 0x0105, false); CHECK_EQ(hold_calls, 0);           /* nor in an arc */
    radius_calls = 0; command(0x67, 0x021E); expect(0x67, 0x021E, false); CHECK_EQ(radius_calls, 0);
    end_calls = 0; command(0x11, 0); expect(0x11, 0, true); CHECK_EQ(end_calls, 1);        /* 11 ends an arc as it ends a turn */
    arcs = false;
    joystick(0x00, 0xFF); command(0x67, 0x0001); expect(0x67, 0x0001, false);              /* not with the stick held */
    joystick(0xFF, 0xFF);
    /* PR-28 (3.2.0 to 3.6.0), command 68: gone with 3.7.0, with the lab's tuning: refused */
    lab_runs = false;
    command(0x68, 0x0073); expect(0x68, 0x0073, false);
    command(0x68, 0x0164); expect(0x68, 0x0164, false);
    /* PR-29 (3.7.0), command 69 KK VV: the limit run. Standing between two moves; 00 00 ends it at any time; RAM only */
    limit_calls = 0;
    command(0x69, 0x010C); expect(0x69, 0x010C, true); CHECK_EQ(limit_what, 1); CHECK_EQ(limit_value, 12); CHECK(control_limit_on());
    command(0x69, 0x0210); expect(0x69, 0x0210, true); CHECK_EQ(limit_what, 2); CHECK_EQ(limit_value, 16);
    command(0x69, 0x0328); expect(0x69, 0x0328, true); CHECK_EQ(limit_what, 3); CHECK_EQ(limit_value, 40);
    command(0x69, 0x0401); expect(0x69, 0x0401, false);                                    /* no such part */
    limit_calls = 0;
    turning = true; command(0x69, 0x010C); expect(0x69, 0x010C, false); CHECK_EQ(limit_calls, 0); turning = false;  /* not in a turn */
    arcs = true; command(0x69, 0x010C); expect(0x69, 0x010C, false); CHECK_EQ(limit_calls, 0); arcs = false;        /* nor in an arc */
    lab_runs = true; command(0x69, 0x010C); expect(0x69, 0x010C, false); CHECK_EQ(limit_calls, 0); lab_runs = false;
    joystick(0x00, 0xFF); command(0x69, 0x010C); expect(0x69, 0x010C, false); CHECK_EQ(limit_calls, 0);            /* nor with the stick held */
    command(0x69, 0x0000); expect(0x69, 0x0000, true); CHECK(!control_limit_on());         /* its end is taken whatever it does */
    joystick(0xFF, 0xFF);
    /* PR-37 (3.9.1, the owner's approval F32), command 6A again: the true place and heading, from the owner's keys at home. The top two bits say the part,
       the other fourteen its signed value; standing between two moves with the stick released. (3.7.0 had it for a camera, PR-30; 3.8.0 and 3.9.0 refused it.) */
    truth_calls = 0;
    command(0x6A, 0x0064); expect(0x6A, 0x0064, true); CHECK_EQ(truth_which, 0); CHECK_EQ(truth_value, 100);          /* 100 cm ahead of home */
    command(0x6A, 0x7FF6); expect(0x6A, 0x7FF6, true); CHECK_EQ(truth_which, 1); CHECK_EQ(truth_value, -10);          /* 10 cm to its right */
    command(0x6A, (int16_t)0x8384); expect(0x6A, (int16_t)0x8384, true); CHECK_EQ(truth_which, 2); CHECK_EQ(truth_value, 900); /* 90.0 deg to the left */
    command(0x6A, (int16_t)0xC000); expect(0x6A, (int16_t)0xC000, false);                                            /* no such part */
    truth_calls = 0;
    turning = true; command(0x6A, 0x0000); expect(0x6A, 0x0000, false); CHECK_EQ(truth_calls, 0); turning = false;   /* not in a turn */
    arcs = true; command(0x6A, 0x0000); expect(0x6A, 0x0000, false); CHECK_EQ(truth_calls, 0); arcs = false;         /* nor in an arc */
    joystick(0x00, 0xFF); command(0x6A, 0x0000); expect(0x6A, 0x0000, false); CHECK_EQ(truth_calls, 0);              /* nor with the stick held */
    joystick(0xFF, 0xFF);
    /* PR-36 (3.8.0), command 6C DD VV: a rule as a dial, or a side of the landing. Standing between two moves, or with the motors off; RAM only */
    dial_calls = 0;
    command(0x6C, 0x0004); expect(0x6C, 0x0004, true); CHECK_EQ(dial_which, 0); CHECK_EQ(dial_value, 4);
    command(0x6C, 0x0C3F); expect(0x6C, 0x0C3F, true); CHECK_EQ(dial_which, 12); CHECK_EQ(dial_value, 63);
    command(0x6C, (int16_t)0xFFFF); expect(0x6C, (int16_t)0xFFFF, true); CHECK_EQ(dial_which, 255); CHECK_EQ(dial_value, 255);
    command(0x6C, 0x1005); expect(0x6C, 0x1005, false);                                    /* no such dial: the law says no */
    dial_calls = 0;
    turning = true; command(0x6C, 0x0004); expect(0x6C, 0x0004, false); CHECK_EQ(dial_calls, 0); turning = false;  /* not in a turn */
    arcs = true; command(0x6C, 0x0004); expect(0x6C, 0x0004, false); CHECK_EQ(dial_calls, 0); arcs = false;        /* nor in an arc */
    joystick(0x00, 0xFF); command(0x6C, 0x0004); expect(0x6C, 0x0004, false); CHECK_EQ(dial_calls, 0);            /* nor with the stick held */
    joystick(0xFF, 0xFF);
    /* PR-31 (3.7.0), command 6B: the drive's PWM at 10 or 20 kHz; 20 after switch-on */
    pwm_changes = 0;
    CHECK(commands_pwm_fast());
    command(0x6B, 20); expect(0x6B, 20, true); CHECK_EQ(pwm_changes, 0); CHECK(commands_pwm_fast()); CHECK_EQ(pwm_told, 1); CHECK_EQ(pwm_khz, 20); /* told also where nothing changes (the gate): the app waits for the note */
    command(0x6B, 10); expect(0x6B, 10, true); CHECK_EQ(pwm_changes, 1); CHECK(!commands_pwm_fast()); CHECK_EQ(pwm_told, 2); CHECK_EQ(pwm_khz, 10);
    command(0x6B, 15); expect(0x6B, 15, false); CHECK(!commands_pwm_fast()); CHECK_EQ(pwm_told, 2);
    turning = true; command(0x6B, 20); expect(0x6B, 20, false); CHECK(!commands_pwm_fast()); turning = false;     /* not in a turn */
    command(0x6B, 20); expect(0x6B, 20, true); CHECK_EQ(pwm_changes, 2); CHECK(commands_pwm_fast());
    CHECK_EQ(sup.mode, MODE_RUNNING);
    CHECK_EQ(commands_state()->flags & FLAG_UNSAVED_CHANGES, 0);
}

/* PR-24 (2.5.0): come home. Only in a run, standing with the stick released; no argument but 0; the law may say no. */
static void test_come_home(void)
{
    ready(); home_calls = 0; home_refuses = false;
    command(0x64, 0); expect(0x64, 0, false); CHECK_EQ(home_calls, 0);  /* the motors are off: there is no home yet */
    lying_still(); command(0x64, 0); expect(0x64, 0, false); CHECK_EQ(home_calls, 0);
    running(); command(0x64, 0); expect(0x64, 0, true); CHECK_EQ(home_calls, 1);
    command(0x64, 1); expect(0x64, 1, false); CHECK_EQ(home_calls, 1);  /* no other argument */
    command(0x64, 0x00FF); expect(0x64, 0x00FF, false); CHECK_EQ(home_calls, 1);
    joystick(0x01, 0x0E); tick();                                       /* 270: forward. Not in a drive: the stick is the owner's */
    command(0x64, 0); expect(0x64, 0, false); CHECK_EQ(home_calls, 1);
    joystick(0xFF, 0xFF); tick();
    home_refuses = true; command(0x64, 0); expect(0x64, 0, false); CHECK_EQ(home_calls, 2); /* the law says no: a turn, a wall, already on its way */
    home_refuses = false; command(0x64, 0); expect(0x64, 0, true);
    CHECK_EQ(sup.mode, MODE_RUNNING);
    CHECK_EQ(commands_state()->flags & FLAG_UNSAVED_CHANGES, 0);
}

/* PR-18: page 6, the drive belt */
/* PR-19: the fast data comes on by a second command 60 within a second, while page 5 is shown, and by nothing else. */
static void test_fast_data(void)
{
    ready(); CHECK_EQ(commands_state()->fast, FAST_OFF);
    command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_OFF); CHECK(reported(0x60, 0, 1));       /* once: the page, as ever */
    ticks(40); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_25); CHECK(reported(0x60, FAST_25, 1)); /* 25 a second first (2.2.0) */
    CHECK(!refused()); CHECK_EQ(commands_state()->page, PAGE_ALL_FLAGS);
    ticks(40); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_50);                            /* again: the faster rate */
    ticks(40); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_OFF);                           /* again: off */
    ticks(40); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_25);                            /* and round */
    ticks(FAST_AGAIN_TICKS); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_25);             /* a second later: only the page, nothing changes */
    ticks(FAST_AGAIN_TICKS - 1); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_50);         /* just within it */

    /* an app that only reads its pages: 60, later 60 again, with or without other frames between: never on */
    ready(); command(0x60, 0); ticks(FAST_AGAIN_TICKS + 1); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_OFF);
    ticks(600); command(0x60, 0); joystick(0xFF, 0xFF); ticks(250); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_OFF);
    /* not from another page: 60 right after key 8 or command 61 shows page 5 and no more, however soon after the last 60 */
    ready(); command(0x60, 0); key(8); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_OFF); CHECK_EQ(commands_state()->page, 5);
    ready(); command(0x60, 0); command(0x61, 0); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_OFF);
    ready(); command(0x61, 0); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_OFF);
    ready(); command(0x60, 1); command(0x60, 1); CHECK_EQ(commands_state()->fast, FAST_OFF); CHECK(refused()); /* an argument: not this command */

    /* it ends with page 5: key 8, command 61; and when the link is lost */
    ready(); command(0x60, 0); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_25);
    key(8); CHECK_EQ(commands_state()->fast, FAST_OFF); CHECK_EQ(commands_state()->page, 1);
    command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_OFF);                                      /* the 60 before it is too far back in pages, not in time */
    command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_25);
    command(0x61, 0); CHECK_EQ(commands_state()->fast, FAST_OFF); CHECK_EQ(commands_state()->page, PAGE_BELT);
    ready(); command(0x60, 0); command(0x60, 0); commands_link_lost(); CHECK_EQ(commands_state()->fast, FAST_OFF);
    CHECK_EQ(commands_state()->page, PAGE_ALL_FLAGS);                                                 /* the page stays, as before */
    /* everything else leaves it alone: the stick, a start, a stop, a turn, a refused command */
    running(); command(0x60, 0); command(0x60, 0); CHECK_EQ(commands_state()->fast, FAST_25);
    joystick(0x00, 0x2D); joystick(0xFF, 0xFF); tick(); command(0x10, 900); command(0x11, 0); command(0x99, 0); key(2); tick();
    CHECK_EQ(commands_state()->fast, FAST_25);
}

static void test_page_6(void)
{
    static const uint8_t BOTH[5] = {3, 3, 0, 0, 0}, SLACK[5] = {2, 0, 0, 0, 0}, STEP[5] = {0, 3, 0, 0, 0}, MARK[5] = {2, 0, 0, 0, 1},
                         WIDE[5] = {5, 0, 0, 0, 0}, NONE[5] = {0, 0, 0, 0, 0};
    const uint32_t v[5] = {120, 300, 0, 0, 6};
    uint32_t lo, hi, def0, def1;
    settings_belt_bounds(1, &lo, &hi, &def1);
    settings_belt_bounds(0, &lo, &hi, &def0);

    /* reached by command 61 only, always, flag 128 untouched; key 8 leads to page 1 */
    ready(); command(0x61, 0); CHECK_EQ(commands_state()->page, PAGE_BELT); CHECK(!refused()); CHECK(reported(0x61, 0, 1));
    key(8); CHECK_EQ(commands_state()->page, 1);
    command(0x61, 1); expect(0x61, 1, false); CHECK_EQ(commands_state()->page, 1);
    command(0x61, 0); CHECK(refused() && commands_state()->page == PAGE_BELT);
    running(); command(0x61, 0); CHECK_EQ(commands_state()->page, PAGE_BELT);
    settings_frame(v, BOTH); CHECK(refused() && settings_get()->belt[0] == def0 && settings_get()->belt[1] == def1); /* motors on */

    ready(); command(0x61, 0); commands_clear_events();
    settings_frame(v, BOTH);
    CHECK(!refused() && last_event(EVENT_SETTINGS)->a == SETTINGS_EVENT_TAKEN);
    CHECK(settings_get()->belt[0] == 120 && settings_get()->belt[1] == 300);
    const uint32_t one[5] = {35, 250, 0, 0, 6};
    settings_frame(one, SLACK); CHECK(settings_get()->belt[0] == 35 && settings_get()->belt[1] == 300);
    settings_frame(one, STEP); CHECK(settings_get()->belt[0] == 35 && settings_get()->belt[1] == 250);
    settings_frame(one, NONE); CHECK(!refused());
    for (uint8_t i = 0; i < SETTINGS_GAINS; i++) { CHECK_EQ(settings_get()->gain[i], built_in(i)); }

    /* the empty slots and the mark cannot be written; a value out of bounds, or too wide for 16 bits, refuses the frame */
    const uint32_t other[5] = {40, 0, 0, 0, 6}, wide[5] = {65536u + 40u, 0, 0, 0, 0}, much[5] = {hi + 1u, 300, 0, 0, 0};
    settings_frame(other, MARK); CHECK(refused() && settings_get()->belt[0] == 35);
    settings_frame(wide, WIDE); CHECK(refused() && settings_get()->belt[0] == 35);
    settings_frame(much, BOTH); CHECK(refused() && settings_get()->belt[0] == 35 && settings_get()->belt[1] == 250);
    command(0x32, 0x4446); CHECK(settings_get()->belt[0] == def0 && settings_get()->belt[1] == def1);
}

static void test_settings_frame(void)
{
    static const uint8_t ALL[5] = {3, 3, 3, 2, 1}, FIRST[5] = {3, 0, 0, 0, 0}, NONE[5] = {0, 0, 0, 0, 0};
    const uint32_t v[5] = {432, 456, 321, 89, 9};
    ready();
    settings_frame(v, ALL);                                   /* page 1 */
    CHECK_EQ(settings_get()->gain[0], 432); CHECK_EQ(settings_get()->gain[1], 456); CHECK_EQ(settings_get()->gain[4], 9);
    CHECK(!refused() && last_event(EVENT_SETTINGS)->a == SETTINGS_EVENT_TAKEN);
    commands_clear_events();

    key(8); key(8);                                           /* page 3 */
    const uint32_t w[5] = {21, 31, 5, 20, 8};
    static const uint8_t LEN3[5] = {2, 2, 1, 2, 1};
    settings_frame(w, LEN3);
    CHECK(settings_get()->gain[10] == 21 && settings_get()->gain[14] == 8);

    /* one value out of bounds: the whole frame is refused, nothing changes */
    ready();
    const uint32_t bad[5] = {450, 2000, 0, 0, 0};              /* slot 2: at most 750 */
    static const uint8_t LENB[5] = {3, 4, 0, 0, 0};
    settings_frame(bad, LENB);
    CHECK(refused()); CHECK_EQ(settings_get()->gain[0], built_in(0));
    CHECK(last_event(EVENT_SETTINGS)->a == SETTINGS_EVENT_REFUSED);

    /* a zero length leaves the slot alone */
    ready(); settings_frame(v, FIRST); CHECK_EQ(settings_get()->gain[0], 432); CHECK_EQ(settings_get()->gain[1], built_in(1));
    ready(); settings_frame(v, NONE); CHECK(!refused()); CHECK_EQ(settings_get()->gain[0], built_in(0));

    /* only pages 1 to 3, only with the motors off */
    for (int page = 4; page <= 5; page++) {
        ready();
        if (page == 5) { command(0x60, 0); } else { key(8); key(8); key(8); }
        CHECK_EQ(commands_state()->page, page);
        settings_frame(v, ALL);
        CHECK(refused()); CHECK_EQ(settings_get()->gain[0], built_in(0));
    }
    running(); settings_frame(v, ALL); CHECK(refused()); CHECK_EQ(settings_get()->gain[0], built_in(0));

    /* a taken frame clears flag 128, a damaged one sets it */
    ready(); command(0x99, 0); settings_frame(v, ALL); CHECK(!refused());
    commands_settings_refused(); CHECK(refused()); CHECK(last_event(EVENT_SETTINGS)->a == SETTINGS_EVENT_REFUSED);

    /* events never overrun their queue */
    ready();
    for (int i = 0; i < 50; i++) { command(0x99, i); }
    CHECK_EQ(commands_state()->n_events, COMMANDS_MAX_EVENTS);
}

int main(void)
{
    test_keys_and_joystick();
    test_short_commands();
    test_turn_commands();
    test_settings_commands();
    test_save_and_update();
    test_page_5_and_flag_128();
    test_fast_data();
    test_black_box_and_variants();
    test_come_home();
    test_drive_by_distance();
    test_early_order();
    test_gyro_scale();
    test_lab();
    test_page_6();
    test_settings_frame();
    return t_done("commands");
}
