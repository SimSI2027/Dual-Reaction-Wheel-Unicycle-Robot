/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H1, H2, H4 (logic part) of 08-acceptance: the supervisor. Start checks with
 * every reason and their order (SF-13), fault hold (SF-12), stop (SF-17),
 * dead-man (SF-6), held direction (SF-7), button (SF-18), write and update
 * gates (SF-16, SF-19), safe outputs (SF-11), watchdog feed (SF-10), sensor
 * health (SF-20), joystick table (PR-9).
 */
#include <string.h>

#include "joystick.h"
#include "supervisor.h"
#include "t.h"

static sup_t sup;
static sup_in_t in;
static sup_out_t out;
static int16_t gyro_tick;

static const sup_boot_t BOOT_OK = {.sensor_ok = true, .storage_ok = true, .clock_ok = true};

static void upright(void)
{
    memset(&in, 0, sizeof in);
    in.s.roll_cd = 300;
    in.s.pitch_cd = 100;
    in.s.stored_roll_cd = 300;
    in.s.zero_roll_cd = 300;
    in.s.zero_pitch_cd = 100;
    in.s.battery_mv = 24000;
    in.s.sample_new = true;
    in.attitude_settled = true;
}

static void lying(void)
{
    upright();
    in.s.pitch_cd = -9500;
}

static void tick(void)
{
    in.s.gyro_raw[0] = gyro_tick++;
    sup_step(&sup, &in, &out);
}

static void ticks(int n)
{
    for (int i = 0; i < n; i++) { tick(); }
}

/* Powered on, upright and still for 5 s, a frame just received: a start would be taken. */
static void ready(void)
{
    sup_init(&sup, &BOOT_OK);
    upright();
    ticks(START_UPTIME_TICKS);
    sup_on_valid_frame(&sup);
}

/* Moved evenly by `by` in n ticks; the last of them is the next start()'s. */
static void drift(int32_t *angle, int by, int n)
{
    const int32_t from = *angle;
    for (int i = 1; i < n; i++) {
        *angle = from + by * i / n;
        tick();
    }
    *angle = from + by;
}

static bool has_event(uint8_t id, int a)
{
    for (int i = 0; i < out.n_events; i++) {
        if (out.events[i].id == id && out.events[i].a == a) { return true; }
    }
    return false;
}

/* Asks for a start by key and returns the reason of the refusal (0 = taken). */
static int start(void)
{
    sup_on_valid_frame(&sup); /* the start key is itself a valid frame */
    sup_request_start(&sup, SUP_SRC_KEY);
    tick();
    if (out.motors_on) { return 0; }
    if (sup.waiting_start != SUP_SRC_NONE) { /* 2.4.0: posture, motion and wheels are waited for; what it waits for is the reason it would be refused with */
        CHECK(out.n_events == 0 && sup.wait_ticks == 1);
        sup.waiting_start = SUP_SRC_NONE;
        return sup.wait_reason;
    }
    CHECK(out.n_events == 1 && out.events[0].id == SUP_EV_START_REFUSED && out.events[0].a == sup.reason);
    return sup.reason;
}

static void running(void)
{
    ready();
    CHECK_EQ(start(), 0);
    for (int k = 1; k <= T_FALL_TICKS + T_UPRIGHT_TICKS; k++) { /* he lets go, it is caught and stands (CT-13) */
        in.s.roll_cd = 300 + (k <= T_FALL_TICKS ? t_fall_cd(k) : 0);
        if (k <= T_FALL_TICKS) { CHECK_EQ(out.mode, MODE_STARTING); }
        sup_on_valid_frame(&sup);
        tick();
    }
    CHECK_EQ(out.mode, MODE_RUNNING);
    CHECK(!out.opposed_bounded && out.held_stage == SF_STAGE_FREE);
}

static void test_power_on(void)
{
    sup_motor_out_t m = {1, 1, 1, true, false};
    sup_init(&sup, &BOOT_OK);
    CHECK_EQ(sup.mode, MODE_OFF);
    CHECK(!sup_motors_on(&sup));
    sup_gate_outputs(&sup, 3000, -3000, 5000, &m); /* SF-11: nothing gets through while off */
    CHECK(!m.enable && m.fly_a == 0 && m.fly_b == 0 && m.drive == 0);
}

/* Q3: the count lives in a backup register; only a power-on reset clears it. */
static void test_watchdog_lockout(void)
{
    static const struct { bool power_on, by_watchdog; uint16_t count; int reason; } RESETS[] = {
        {true, false, 0, 0},                 /* switched on */
        {false, true, 1, REASON_WATCHDOG},   /* the watchdog fired */
        {false, false, 1, REASON_WATCHDOG},  /* then a pin reset, */
        {false, false, 1, REASON_WATCHDOG},  /* a software reset (update, confirmation) */
        {false, true, 2, REASON_WATCHDOG},
        {true, false, 0, 0},                 /* power off and on: clear */
        {true, true, 1, REASON_WATCHDOG},    /* impossible flags: the watchdog still counts */
    };
    uint16_t stored = 7u; /* whatever the register held */
    for (unsigned i = 0; i < sizeof RESETS / sizeof RESETS[0]; i++) {
        sup_boot_t boot = BOOT_OK;
        boot.power_on_reset = RESETS[i].power_on;
        boot.reset_by_watchdog = RESETS[i].by_watchdog;
        stored = sup_watchdog_count(stored, boot.power_on_reset, boot.reset_by_watchdog);
        boot.watchdog_resets = stored;
        CHECK_EQ(stored, RESETS[i].count);
        sup_init(&sup, &boot);
        CHECK_EQ((sup.flags & FLAG_WATCHDOG_RESET) != 0, RESETS[i].reason != 0);
        upright(); ticks(START_UPTIME_TICKS);
        CHECK_EQ(start(), RESETS[i].reason);
    }
    CHECK_EQ(sup_watchdog_count(0xFFFFu, false, true), 0xFFFF); /* saturates */

    /* SF-13's order: 27 before 9, 9 before 28 */
    {
        sup_boot_t boot = BOOT_OK;
        boot.watchdog_resets = 1; boot.trial_unconfirmed = true;
        sup_init(&sup, &boot); upright(); ticks(START_UPTIME_TICKS); CHECK_EQ(start(), REASON_WATCHDOG);
        boot.clock_ok = false;
        sup_init(&sup, &boot); upright(); ticks(START_UPTIME_TICKS); CHECK_EQ(start(), REASON_START_HW_FAULT);
    }
}

/* 2.4.0 (the owner's order F8): a start that cannot be taken yet waits, and takes the first tick in which the robot can be caught. */
static void test_start_waits(void)
{
    /* asked for while it lies: nothing is refused; stood up, it is taken as soon as the last 0.1 s say where it is heading */
    ready(); lying(); ticks(SUP_HISTORY);
    sup_on_valid_frame(&sup); sup_request_start(&sup, SUP_SRC_KEY); tick();
    CHECK(!out.motors_on && sup.waiting_start == SUP_SRC_KEY && out.n_events == 0 && sup.wait_reason == REASON_START_POSTURE);
    for (int i = 0; i < 300; i++) { sup_on_valid_frame(&sup); tick(); }
    CHECK(!out.motors_on && sup.waiting_start == SUP_SRC_KEY && out.n_events == 0);
    upright();
    for (int i = 0; i < SUP_HISTORY - 1; i++) { sup_on_valid_frame(&sup); tick(); CHECK(!out.motors_on); } /* it came up 95 deg in one tick: where is it heading? */
    sup_on_valid_frame(&sup); tick();
    CHECK(out.motors_on && out.run_started && sup.mode == MODE_STARTING && sup.waiting_start == SUP_SRC_NONE && has_event(SUP_EV_START_TAKEN, 300));
    /* the wait has an end: 10 s, then the refusal with what was missing */
    ready(); lying(); ticks(SUP_HISTORY);
    sup_on_valid_frame(&sup); sup_request_start(&sup, SUP_SRC_KEY);
    for (int i = 0; i < START_WAIT_TICKS; i++) { tick(); sup_on_valid_frame(&sup); CHECK(out.n_events == 0 && !out.motors_on); }
    tick(); CHECK(has_event(SUP_EV_START_REFUSED, REASON_START_POSTURE) && sup.reason == REASON_START_POSTURE && sup.waiting_start == SUP_SRC_NONE);
    upright(); for (int i = 0; i < 100; i++) { sup_on_valid_frame(&sup); tick(); } CHECK(!out.motors_on); /* and it is over: nothing starts later */
    /* a stop ends the wait (SF-17), from any source */
    ready(); lying(); ticks(SUP_HISTORY);
    sup_on_valid_frame(&sup); sup_request_start(&sup, SUP_SRC_KEY); tick(); CHECK(sup.waiting_start == SUP_SRC_KEY);
    sup_request_stop(&sup, SUP_SRC_KEY); tick(); CHECK(sup.waiting_start == SUP_SRC_NONE);
    upright(); for (int i = 0; i < 100; i++) { sup_on_valid_frame(&sup); tick(); } CHECK(!out.motors_on);
    /* ... and so does the button, which would stop a run */
    ready(); lying(); ticks(SUP_HISTORY);
    sup_on_valid_frame(&sup); sup_request_start(&sup, SUP_SRC_KEY); tick(); CHECK(sup.waiting_start == SUP_SRC_KEY);
    sup_button_click(&sup); tick(); CHECK(sup.waiting_start == SUP_SRC_NONE);
    /* a lost link ends it: no frame for 1.0 s, refused with 26, and it does not start when it is stood up afterwards */
    ready(); lying(); ticks(SUP_HISTORY);
    sup_on_valid_frame(&sup); sup_request_start(&sup, SUP_SRC_KEY);
    ticks(START_LINK_TICKS + 1); CHECK(sup.waiting_start == SUP_SRC_KEY);
    tick(); CHECK(has_event(SUP_EV_START_REFUSED, REASON_START_NO_LINK) && sup.waiting_start == SUP_SRC_NONE);
    upright(); ticks(100); CHECK(!out.motors_on);
    /* what cannot be waited for is refused at once, as before: the battery */
    ready(); in.s.battery_mv = 22999; CHECK_EQ(start(), REASON_START_BATTERY); CHECK(sup.waiting_start == SUP_SRC_NONE);
    /* already falling when it is taken: the catch has it from the first tick; otherwise in his hands, gently */
    ready(); in.s.roll_cd += 100; ticks(SUP_HISTORY); drift(&in.s.roll_cd, 100, START_RATE_TICKS); CHECK_EQ(start(), 0);
    CHECK(out.held_stage == SF_STAGE_FREE && !out.opposed_bounded);                  /* 2 deg off, leaving at 10 deg/s */
    ready(); in.s.roll_cd += 300; ticks(SUP_HISTORY); drift(&in.s.roll_cd, -100, START_RATE_TICKS); CHECK_EQ(start(), 0);
    CHECK(out.held_stage == SF_STAGE_IN_HAND && out.opposed_bounded);                /* coming up: nobody knows yet whether he holds it */
}

static void test_start_checks(void)
{
    /* taken */
    ready();
    CHECK_EQ(start(), 0);
    CHECK_EQ(out.mode, MODE_STARTING);
    CHECK(out.run_started && out.opposed_bounded && has_event(SUP_EV_START_TAKEN, 300));
    CHECK(out.held_stage == SF_STAGE_IN_HAND && out.opposed_bound == HELD_OPPOSED_X2); /* CT-13: in his hands, gently */

    /* 24: 5 s since power-on, and the attitude settled */
    sup_init(&sup, &BOOT_OK); upright(); ticks(START_UPTIME_TICKS - 2);
    CHECK_EQ(start(), REASON_START_UNSETTLED); /* tick 999 */
    CHECK(has_event(SUP_EV_START_REFUSED, REASON_START_UNSETTLED));
    CHECK_EQ(start(), 0);                      /* tick 1000 */
    ready(); in.attitude_settled = false; CHECK_EQ(start(), REASON_START_UNSETTLED);

    /* 23: battery, also USB power only (HW-8) */
    ready(); in.s.battery_mv = 22999; CHECK_EQ(start(), REASON_START_BATTERY);
    ready(); in.s.battery_mv = 23000; CHECK_EQ(start(), 0);
    ready(); in.s.battery_mv = 4800; CHECK_EQ(start(), REASON_START_BATTERY);

    /* 20: within 5.5 deg sideways of where it balanced last (3.1.2) and 5 of the zero front to back, both ways (2.4.0, F8: 5 and 5; 4 and 5 in 2.2.0; 2 and 3 since Q39) */
    ready(); in.s.zero_roll_cd = 300 - START_NEAR_ROLL_CD - 1; CHECK_EQ(start(), REASON_START_POSTURE);
    ready(); in.s.zero_roll_cd = 300 + START_NEAR_ROLL_CD + 1; CHECK_EQ(start(), REASON_START_POSTURE);
    ready(); in.s.zero_roll_cd = 300 - START_NEAR_ROLL_CD; CHECK_EQ(start(), 0);
    ready(); in.s.zero_roll_cd = 300 + START_NEAR_ROLL_CD; CHECK_EQ(start(), 0);
    ready(); in.s.zero_pitch_cd = 100 + START_NEAR_PITCH_CD + 1; CHECK_EQ(start(), REASON_START_POSTURE);
    ready(); in.s.zero_pitch_cd = 100 + START_NEAR_PITCH_CD; CHECK_EQ(start(), 0);
    CHECK(START_NEAR_ROLL_CD == 550 && START_NEAR_PITCH_CD == 500 && START_FAR_CD == 800 && START_RATE_CD == 400 && START_WHEEL == 8 && START_WAIT_TICKS == 2000);

    /* 21 (2.4.0, F8): stillness is not asked for. Flight 1's four refusals had gone 7 to 24 deg in the half second before the frame came */
    ready(); in.s.pitch_cd -= 2400; ticks(60); in.s.pitch_cd += 2400; ticks(SUP_HISTORY); CHECK_EQ(start(), 0);
    ready(); drift(&in.s.roll_cd, 300, 90); CHECK_EQ(start(), 0);                              /* 3 deg in 0.45 s, and heading for 3.8 */
    /* ... but slower than 40 deg/s over the last 0.1 s */
    ready(); in.s.roll_cd -= 400; ticks(SUP_HISTORY); drift(&in.s.roll_cd, START_RATE_CD, START_RATE_TICKS); CHECK_EQ(start(), REASON_START_MOVING); /* from 4 off to its zero, too fast */
    ready(); in.s.pitch_cd -= 380; ticks(SUP_HISTORY); drift(&in.s.pitch_cd, START_RATE_CD - 1, START_RATE_TICKS); CHECK_EQ(start(), REASON_START_POSTURE); /* heading for 5.8 beyond */
    /* 20: where it is heading decides, lean and speed together. 4 deg off and coming up at 20 deg/s: heading for 1.6, taken */
    ready(); in.s.roll_cd -= 600; ticks(SUP_HISTORY); drift(&in.s.roll_cd, 200, START_RATE_TICKS); CHECK_EQ(start(), 0);
    /* 3.3 deg off and leaving at 20 deg/s: heading for 5.7, not taken */
    ready(); in.s.roll_cd += 130; ticks(SUP_HISTORY); drift(&in.s.roll_cd, 200, START_RATE_TICKS); CHECK_EQ(start(), REASON_START_POSTURE);
    /* front to back the body falls more slowly: 2 deg in 0.1 s count for 2.8 */
    ready(); in.s.pitch_cd += 20; ticks(SUP_HISTORY); drift(&in.s.pitch_cd, 200, START_RATE_TICKS); CHECK_EQ(start(), 0);          /* 2.2 + 2.8 = 5.0 */
    ready(); in.s.pitch_cd += 30; ticks(SUP_HISTORY); drift(&in.s.pitch_cd, 200, START_RATE_TICKS); CHECK_EQ(start(), REASON_START_POSTURE);
    /* further than 8 deg off it is not taken, wherever it is heading */
    ready(); in.s.roll_cd -= 1210; ticks(SUP_HISTORY); drift(&in.s.roll_cd, 399, START_RATE_TICKS); CHECK_EQ(start(), REASON_START_POSTURE); /* 8.11 off, heading for 3.3 */

    /* 22: every wheel below 8 (2.4.0; 3 before) */
    ready(); in.s.fly_a = START_WHEEL; CHECK_EQ(start(), REASON_START_WHEEL);
    ready(); in.s.fly_b = -START_WHEEL; CHECK_EQ(start(), REASON_START_WHEEL);
    ready(); in.s.drive = START_WHEEL; CHECK_EQ(start(), REASON_START_WHEEL);
    ready(); in.s.fly_a = 7; in.s.fly_b = -7; in.s.drive = -7; CHECK_EQ(start(), 0);

    /* 25: saving */
    ready(); sup.saving = true; CHECK_EQ(start(), REASON_START_SAVING);

    /* 27: hardware fault at power-on (SF-20, Q5): the angle sensor (flag 256) or the crystal (flag 512) */
    for (int cause = 0; cause < 2; cause++) {
        sup_boot_t boot = BOOT_OK;
        if (cause == 0) { boot.sensor_ok = false; }
        if (cause == 1) { boot.clock_ok = false; }
        sup_init(&sup, &boot); upright(); ticks(START_UPTIME_TICKS);
        CHECK_EQ(sup.mode, MODE_HW_FAULT);
        CHECK_EQ(sup.flags, cause == 1 ? FLAG_INTERNAL_CLOCK : FLAG_HW_FAULT);
        CHECK_EQ(start(), REASON_START_HW_FAULT);
        ticks(5000); CHECK_EQ(sup.mode, MODE_HW_FAULT); /* until power-off */
    }

    /* Q5: an EEPROM that does not answer blocks nothing; flags 2 and 256 are the warning; nothing is saved */
    {
        sup_boot_t boot = BOOT_OK;
        boot.storage_ok = false;
        sup_init(&sup, &boot);
        CHECK_EQ(sup.mode, MODE_OFF);
        CHECK_EQ(sup.flags, FLAG_HW_FAULT | FLAG_NO_SAVED_BLOCK);
        upright(); ticks(START_UPTIME_TICKS);
        CHECK_EQ(start(), 0);
        sup_request_stop(&sup, SUP_SRC_KEY); tick();
        lying(); ticks(STILL_TICKS + 1);
        CHECK(!sup_may_save(&sup)); CHECK(!sup_begin_write(&sup));
        CHECK(sup_may_enter_update(&sup)); /* an update needs no EEPROM */
        ready(); CHECK(sup_may_save(&sup));
    }

    /* 9: after a watchdog reset the motors stay off (SF-10); reason 9 and flag 8 are shown */
    {
        sup_boot_t boot = BOOT_OK;
        boot.reset_by_watchdog = true;
        sup_init(&sup, &boot);
        CHECK_EQ(sup.reason, REASON_WATCHDOG);
        CHECK_EQ(sup.flags, FLAG_WATCHDOG_RESET);
        upright(); ticks(START_UPTIME_TICKS);
        CHECK_EQ(start(), REASON_WATCHDOG);
        CHECK(!out.motors_on);
    }
    test_watchdog_lockout();

    /* 28: a trial image that has not confirmed itself (BL-4); flag 1024 */
    {
        sup_boot_t boot = BOOT_OK;
        boot.trial_unconfirmed = true;
        sup_init(&sup, &boot); upright(); ticks(START_UPTIME_TICKS);
        CHECK_EQ(sup.flags, FLAG_TRIAL);
        CHECK_EQ(start(), REASON_START_TRIAL);
    }

    /* Which reason shows when several apply (bench tests B6 and B8 depend on it). */
    ready(); lying(); ticks(SUP_HISTORY); CHECK_EQ(start(), REASON_START_POSTURE);            /* B8: lying down */
    ready(); lying(); in.s.battery_mv = 4800; ticks(SUP_HISTORY); CHECK_EQ(start(), REASON_START_BATTERY); /* B6: USB only */
    ready(); lying(); in.s.battery_mv = 4800; ticks(START_LINK_TICKS + 1);
    sup_button_click(&sup); tick(); CHECK_EQ(sup.reason, REASON_START_NO_LINK);                   /* B8: button, no link */

    /* a start while it runs is ignored */
    running(); sup_request_start(&sup, SUP_SRC_KEY); tick();
    CHECK(out.motors_on && out.n_events == 0 && sup.reason == 0);
}

static void test_stop(void)
{
    sup_motor_out_t m;

    /* SF-17: motors off in the tick of the frame; the reason is not touched; source 1 = key */
    running(); sup.reason = 0;
    sup_gate_outputs(&sup, 9000, -9000, 9000, &m);
    CHECK(m.enable && m.fly_a == FLY_CMD_MAX && m.fly_b == -FLY_CMD_MAX && m.drive == DRIVE_CMD_FULL); /* 3.6.0 (CT-54): the law keeps DRIVE_CMD_MAX itself, except while it catches a fall; 3.8.0: and DRIVE_CMD_CATCH, except in a limit run under set 9 */
    sup_request_stop(&sup, SUP_SRC_KEY); tick();
    CHECK(!out.motors_on); CHECK_EQ(out.mode, MODE_OFF); CHECK_EQ(sup.reason, 0);
    CHECK(out.n_events == 1 && out.events[0].id == SUP_EV_RUN_ENDED && out.events[0].a == 0 && out.events[0].b == SUP_SRC_KEY);
    sup_gate_outputs(&sup, 9000, -9000, 9000, &m);
    CHECK(!m.enable && m.fly_a == 0 && m.fly_b == 0 && m.drive == 0);

    /* during the soft start too */
    ready(); CHECK_EQ(start(), 0);
    sup_request_stop(&sup, SUP_SRC_COMMAND); tick(); CHECK(!out.motors_on);

    /* a stop and a start in one tick: the stop wins */
    running(); sup_request_start(&sup, SUP_SRC_KEY); sup_request_stop(&sup, SUP_SRC_KEY); tick(); CHECK(!out.motors_on);
    ready(); sup_request_stop(&sup, SUP_SRC_KEY); sup_request_start(&sup, SUP_SRC_KEY); tick(); CHECK(!out.motors_on);
    /* a stop while off does nothing and is forgotten */
    ready(); sup_request_stop(&sup, SUP_SRC_KEY); tick(); CHECK_EQ(out.n_events, 0); CHECK_EQ(start(), 0);
}

static void test_dead_man(void)
{
    /* SF-6, H2 (2.9.1): counted from the start command; 1.000 s without a valid frame and the link counts as lost. The motors stay on: the stick is
       released, the control law is told, flag 32768 is up. 63 s without a frame: stop, reason 7. (2.2.0 to 2.9.0 stopped at 1.0 s; 3.0 s before) */
    CHECK_EQ(SF6_LINK_TICKS, 200); CHECK_EQ(SF6_OFF_TICKS, 12600);
    ready(); CHECK_EQ(start(), 0);       /* the frame and its tick: T */
    ticks(SF6_LINK_TICKS - 20);
    sup_set_direction(&sup, 270);        /* (a direction is held for SF-7's time only: set late, without renewing the link) */
    ticks(19);                           /* T+1 to T+199 */
    CHECK(out.motors_on && !out.link_held && out.direction_active && !(sup.flags & FLAG_LINK_HELD));
    tick();                              /* T+200 */
    CHECK(out.motors_on && out.link_held && !out.direction_active && (sup.flags & FLAG_LINK_HELD));
    CHECK(has_event(SUP_EV_LINK, 1));
    ticks(SF6_OFF_TICKS - SF6_LINK_TICKS - 1);
    CHECK(out.motors_on && out.link_held);
    tick();                              /* T+12600 */
    CHECK(!out.motors_on); CHECK_EQ(out.mode, MODE_FAULT_HOLD); CHECK_EQ(sup.reason, REASON_LINK);
    CHECK(has_event(SUP_EV_RUN_ENDED, REASON_LINK));
    CHECK(!(sup.flags & FLAG_LINK_HELD));

    /* the link comes back: it is told once, with the time it was away, and the flag stays for 5 s more */
    ready(); CHECK_EQ(start(), 0);
    ticks(SF6_LINK_TICKS + 400); CHECK(out.motors_on && out.link_held);
    sup_on_valid_frame(&sup); tick();
    CHECK(out.motors_on && !out.link_held && has_event(SUP_EV_LINK, 0) && (sup.flags & FLAG_LINK_HELD));
    for (int i = 0; i < 9; i++) { ticks(100); sup_on_valid_frame(&sup); }
    CHECK(sup.flags & FLAG_LINK_HELD);
    ticks(100);
    CHECK(out.motors_on && !(sup.flags & FLAG_LINK_HELD));
    /* every other rule holds while the link is lost: a stop by the button, for one */
    ticks(SF6_LINK_TICKS + 50); CHECK(out.motors_on && out.link_held);
    sup_button_click(&sup); tick(); CHECK(!out.motors_on && !(sup.flags & FLAG_LINK_HELD));

    /* any valid frame renews it */
    ready(); CHECK_EQ(start(), 0);
    for (int i = 0; i < 20; i++) { ticks(SF6_LINK_TICKS - 1); sup_on_valid_frame(&sup); }
    CHECK(out.motors_on && !out.link_held && !(sup.flags & FLAG_LINK_HELD));

    /* started by the button with a 1.0 s old frame (SF-13 allows that): the run gets its 1.0 s all the same, then the link counts as lost */
    ready(); ticks(START_LINK_TICKS); sup_button_click(&sup); tick(); CHECK(out.motors_on);
    ticks(SF6_LINK_TICKS - 1); CHECK(out.motors_on && !out.link_held);
    tick(); CHECK(out.motors_on && out.link_held);
    /* and a frame in that second keeps it, like any other */
    ready(); ticks(START_LINK_TICKS); sup_button_click(&sup); tick(); CHECK(out.motors_on);
    ticks(SF6_LINK_TICKS - 1); sup_on_valid_frame(&sup); ticks(SF6_LINK_TICKS); CHECK(out.motors_on && !out.link_held);
    tick(); CHECK(out.motors_on && out.link_held);
}

static void test_direction(void)
{
    /* SF-7, PR-10: a direction holds 0.6 s after the frame that set it */
    running(); sup_set_direction(&sup, 270); /* in tick T, before its step */
    for (int i = 0; i < SF7_HOLD_TICKS; i++) { sup_on_valid_frame(&sup); tick(); CHECK(out.direction_active && out.direction_angle == 270); }
    sup_on_valid_frame(&sup); tick();        /* T+120: 0.600 s */
    CHECK(!out.direction_active); CHECK(has_event(SUP_EV_DIRECTION_RELEASED, 270));

    /* a repeat renews it; the released stick ends it at once */
    running(); sup_set_direction(&sup, 180);
    for (int i = 0; i < 300; i++) { if (i % 40 == 0) { sup_set_direction(&sup, 180); } sup_on_valid_frame(&sup); tick(); CHECK(out.direction_active); }
    sup_set_direction(&sup, JOY_RELEASED_ANGLE); tick(); CHECK(!out.direction_active);
    sup_set_direction(&sup, 400); tick(); CHECK(!out.direction_active); /* 360 to 509: released */

    /* a direction set before the start does not move the new run */
    ready(); sup_set_direction(&sup, 270); CHECK_EQ(start(), 0); CHECK(!out.direction_active);
}

static void fault_by_tilt(void)
{
    running();
    in.s.zero_roll_cd = 300 - 1501; /* as if it leaned past 15 deg */
    for (int i = 0; i < SF1_TICKS - 1; i++) { sup_on_valid_frame(&sup); tick(); CHECK(out.motors_on); }
    sup_on_valid_frame(&sup); tick();
}

static void test_fault_hold(void)
{
    sup_motor_out_t m;

    fault_by_tilt();
    CHECK(!out.motors_on); CHECK_EQ(out.mode, MODE_FAULT_HOLD); CHECK_EQ(sup.reason, REASON_TILT);
    CHECK(out.events[0].id == SUP_EV_RUN_ENDED && out.events[0].a == REASON_TILT && out.events[0].b == SUP_SRC_FIRMWARE);
    sup_gate_outputs(&sup, 3000, 3000, 3000, &m); CHECK(!m.enable && m.fly_a == 0); /* off in the same tick */

    /* SF-12: no start until it has been still for 2 s; the refusal keeps the fault's reason */
    lying(); in.s.fly_b = 70; /* fallen, a flywheel still coasting */
    ticks(1000);
    CHECK_EQ(sup.mode, MODE_FAULT_HOLD); CHECK_EQ(start(), REASON_TILT);
    in.s.fly_b = 2; ticks(STILL_TICKS - 2);
    CHECK_EQ(sup.mode, MODE_FAULT_HOLD); CHECK_EQ(start(), REASON_TILT); /* that was tick 399 of stillness */
    tick(); CHECK_EQ(sup.mode, MODE_OFF);
    CHECK_EQ(start(), REASON_START_POSTURE); /* now an ordinary refusal: it lies */
    /* the hold does not depend on a reason being there */
    fault_by_tilt(); sup.reason = 0; CHECK_EQ(start(), REASON_START_MOVING); CHECK_EQ(sup.mode, MODE_FAULT_HOLD);

    /* moving the body by more than 1 deg starts the 2 s again */
    fault_by_tilt(); lying(); ticks(STILL_TICKS - 10);
    in.s.pitch_cd += 101; ticks(STILL_TICKS - 1); CHECK_EQ(sup.mode, MODE_FAULT_HOLD);
    tick(); tick(); CHECK_EQ(sup.mode, MODE_OFF);

    /* every running rule leads here: one more example, the flywheel speed */
    running();
    in.s.fly_a = SF3_FAST;
    for (int i = 0; i < SF3_FAST_TICKS; i++) { sup_on_valid_frame(&sup); tick(); }
    CHECK_EQ(out.mode, MODE_FAULT_HOLD); CHECK_EQ(sup.reason, REASON_FLY_SPEED);
}

static void test_button(void)
{
    /* SF-18: no link, no start */
    sup_init(&sup, &BOOT_OK); upright(); ticks(START_UPTIME_TICKS);
    sup_button_click(&sup); tick(); CHECK(!out.motors_on); CHECK_EQ(sup.reason, REASON_START_NO_LINK);
    ready(); ticks(START_LINK_TICKS + 1); sup_button_click(&sup); tick(); CHECK_EQ(sup.reason, REASON_START_NO_LINK);
    ready(); ticks(START_LINK_TICKS); sup_button_click(&sup); tick(); CHECK(out.motors_on);
    /* a click while it runs stops; source 2 = button */
    running(); sup_button_click(&sup); tick(); CHECK(!out.motors_on); CHECK_EQ(out.events[0].b, SUP_SRC_BUTTON);
}

static void test_gates(void)
{
    /* SF-16, SF-19: writes and updates only with the motors off and the robot lying still for 2 s */
    ready(); ticks(STILL_TICKS);
    CHECK(!sup_begin_write(&sup)); CHECK(!sup_may_enter_update(&sup)); /* still, but upright: somebody holds it */
    lying(); ticks(STILL_TICKS);
    CHECK(!sup_begin_write(&sup));                                      /* 399 ticks of stillness since it was laid down */
    tick();
    CHECK(sup_may_enter_update(&sup)); CHECK(sup_begin_write(&sup));
    CHECK(!sup_begin_write(&sup)); CHECK(!sup_may_enter_update(&sup)); /* one at a time */
    upright(); ticks(SUP_HISTORY + 1); CHECK_EQ(start(), REASON_START_SAVING);
    sup_end_write(&sup); CHECK_EQ(start(), 0);
    lying(); CHECK(!sup_begin_write(&sup)); CHECK(!sup_may_enter_update(&sup)); /* never with the motors on */
    /* a wheel turning is not still */
    ready(); lying(); in.s.fly_a = 5; ticks(2 * STILL_TICKS); CHECK(!sup_may_enter_update(&sup));
}

static void test_watchdog(void)
{
    /* SF-10: fed only after a complete step, every stage once and in order */
    ready();
    sup_watchdog_may_feed(&sup);
    sup_flow_mark(&sup, SUP_FLOW_INPUT); tick(); sup_flow_mark(&sup, SUP_FLOW_CONTROL); sup_flow_mark(&sup, SUP_FLOW_OUTPUT);
    CHECK(sup_watchdog_may_feed(&sup));
    CHECK(!sup_watchdog_may_feed(&sup)); /* once per step */
    sup_flow_mark(&sup, SUP_FLOW_INPUT); tick(); sup_flow_mark(&sup, SUP_FLOW_OUTPUT);
    CHECK(!sup_watchdog_may_feed(&sup)); /* the control did not run */
    tick(); sup_flow_mark(&sup, SUP_FLOW_CONTROL); sup_flow_mark(&sup, SUP_FLOW_OUTPUT);
    CHECK(!sup_watchdog_may_feed(&sup)); /* no input stage */
    sup_flow_mark(&sup, SUP_FLOW_INPUT); tick(); sup_flow_mark(&sup, SUP_FLOW_OUTPUT); sup_flow_mark(&sup, SUP_FLOW_CONTROL);
    CHECK(!sup_watchdog_may_feed(&sup)); /* wrong order */
    sup_flow_mark(&sup, SUP_FLOW_INPUT); tick(); tick(); sup_flow_mark(&sup, SUP_FLOW_CONTROL); sup_flow_mark(&sup, SUP_FLOW_OUTPUT);
    CHECK(!sup_watchdog_may_feed(&sup)); /* a stage twice */
    sup_flow_mark(&sup, SUP_FLOW_INPUT); tick(); sup_flow_mark(&sup, SUP_FLOW_CONTROL); sup_flow_mark(&sup, SUP_FLOW_OUTPUT);
    CHECK(sup_watchdog_may_feed(&sup));  /* and a clean step feeds again */
}

static void test_sensor_idle(void)
{
    /* SF-20: more than 10 % of the samples late in a second, motors off: hardware fault */
    sup_init(&sup, &BOOT_OK); upright();
    for (int i = 0; i < SF20_WINDOW_TICKS; i++) { in.s.sample_new = i >= SF20_MAX_LATE; tick(); }
    CHECK_EQ(sup.mode, MODE_OFF);                    /* 20 of 200: exactly 10 % */
    for (int i = 0; i < SF20_WINDOW_TICKS; i++) { in.s.sample_new = i > SF20_MAX_LATE; tick(); }
    CHECK_EQ(sup.mode, MODE_HW_FAULT); CHECK_EQ(sup.flags, FLAG_HW_FAULT);
    upright(); ticks(START_UPTIME_TICKS); CHECK_EQ(start(), REASON_START_HW_FAULT);
    /* while it runs, a silent sensor is SF-8: stop with reason 8 */
    running(); in.s.sample_new = false; ticks(SF8_MISSING_TICKS);
    CHECK_EQ(out.mode, MODE_FAULT_HOLD); CHECK_EQ(sup.reason, REASON_SENSOR);
}

static void test_joystick(void)
{
    /* PR-9, H2: every angle 0 to 510, against the table written out a second time */
    static const struct { uint16_t lo, hi; int8_t drive, turn; } TABLE[] = {
        {0, 20, 0, -1},   {21, 69, -10, 1},   {70, 110, -12, 0},  {111, 159, -10, -1}, {160, 200, 0, 1},
        {201, 249, 10, 1}, {250, 290, 12, 0}, {291, 339, 10, -1}, {340, 359, 0, -1},   {360, 510, 0, 0},
    };
    static const struct { uint8_t a, b; int8_t drive, turn; } APP[] = { /* the frames the app sends */
        {0xFF, 0x0F, 12, 0}, {0x5A, 0x00, -12, 0}, {0xB4, 0x00, 0, 1},   {0x01, 0x00, 0, -1}, {0xDF, 0x00, 10, 1},
        {0xFF, 0x3B, 10, -1}, {0x86, 0x00, -10, -1}, {0x2B, 0x00, -10, 1}, {0xFF, 0xFF, 0, 0},
    };
    unsigned covered = 0;
    for (unsigned r = 0; r < sizeof TABLE / sizeof TABLE[0]; r++) {
        for (uint16_t angle = TABLE[r].lo; angle <= TABLE[r].hi; angle++) {
            joy_cmd_t c = joy_map(angle);
            CHECK(c.drive_target == TABLE[r].drive && c.turn == TABLE[r].turn);
            CHECK_EQ(c.released, TABLE[r].drive == 0 && TABLE[r].turn == 0);
            covered++;
        }
    }
    CHECK_EQ(covered, 511);
    for (unsigned i = 0; i < sizeof APP / sizeof APP[0]; i++) {
        joy_cmd_t c = joy_map((uint16_t)(APP[i].a + APP[i].b));
        CHECK(c.drive_target == APP[i].drive && c.turn == APP[i].turn);
    }
}

int main(void)
{
    test_power_on();
    test_start_checks();
    test_start_waits();
    test_stop();
    test_dead_man();
    test_direction();
    test_fault_hold();
    test_button();
    test_gates();
    test_watchdog();
    test_sensor_idle();
    test_joystick();
    return t_done("supervisor");
}
