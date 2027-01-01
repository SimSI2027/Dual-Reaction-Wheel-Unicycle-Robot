/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H1 and H3 (08-acceptance): every rule that applies while the motors are on,
 * at its threshold: one step below does nothing, at the threshold it stops
 * with its reason. SF-1, SF-2, SF-3, SF-4, SF-5, SF-8, SF-9, SF-14, SF-21, CT-13.
 */
#include "sf_run.h"
#include "t.h"

static sf_run_t run;
static sf_sample_t in;
static int16_t gyro_tick;

/* Upright at the zeros, everything at rest, a live sensor. */
static void calm(void)
{
    sf_sample_t z = {0};
    in = z;
    in.roll_cd = 300;
    in.pitch_cd = 100;
    in.stored_roll_cd = 300;
    in.zero_roll_cd = 300;
    in.zero_pitch_cd = 100;
    in.battery_mv = 24000;
    in.sample_new = true;
}

static fw_reason_t step(void)
{
    in.gyro_raw[0] = gyro_tick++; /* a living sensor never repeats all three */
    return sf_run_step(&run, &in);
}

/* n steps with the present sample; the 1-based step of the first trip, or 0. */
static int steps(int n, fw_reason_t *why)
{
    for (int i = 1; i <= n; i++) {
        fw_reason_t r = step();
        if (r != REASON_NONE) {
            if (why) { *why = r; }
            return i;
        }
    }
    return 0;
}

/* He lets go: the body falls, the catch begins, and upright again for HELD_GOOD_TICKS it runs. */
static void let_go(void)
{
    for (int k = 1; k <= T_FALL_TICKS; k++) { in.roll_cd = 300 + t_fall_cd(k); CHECK_EQ(step(), REASON_NONE); }
    CHECK_EQ(run.stage, SF_STAGE_FREE);
    in.roll_cd = 300;
    CHECK_EQ(steps(T_UPRIGHT_TICKS, 0), 0);
}

/* A run that is past its start: it was in the hand, let go, caught, and stands. */
static void running(void)
{
    calm();
    sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    let_go();
    CHECK_EQ(run.phase, SF_PHASE_RUNNING);
}

/* The condition set by `set` must trip exactly in step n with `want`, and not when it ends one step earlier. */
#define TRIPS_AT(set, n, want) \
    do { \
        fw_reason_t t_why = REASON_NONE; \
        running(); set; \
        CHECK_EQ(steps((n) - 1, 0), 0); \
        calm(); run.wheel_last = 0; /* the wheel ran out long ago: SF-21 */ \
        CHECK_EQ(steps(2000, 0), 0); \
        running(); set; \
        CHECK_EQ(steps((n) + 5, &t_why), (n)); \
        CHECK_EQ(t_why, (want)); \
    } while (0)

#define NEVER(set, n) \
    do { running(); set; CHECK_EQ(steps((n), 0), 0); } while (0)

static void test_tilt(void)
{
    /* The zero is moved, not the angle: an angle that steps by 15 deg is a sensor jump (SF-8), tested below. */
    TRIPS_AT(in.zero_roll_cd = 300 - 1501, SF1_TICKS, REASON_TILT);
    TRIPS_AT(in.zero_roll_cd = 300 + 1501, SF1_TICKS, REASON_TILT);
    TRIPS_AT(in.zero_pitch_cd = 100 - 1501, SF1_TICKS, REASON_TILT);
    TRIPS_AT(in.zero_pitch_cd = 100 + 1501, SF1_TICKS, REASON_TILT);
    NEVER(in.zero_roll_cd = 300 - 1500, 500); /* exactly 15.00 deg is not "more than" */
    NEVER(in.zero_pitch_cd = 100 + 1500, 500);
    /* 3.4.0 (the owner, F25): 20 deg front to back only while it brakes: it rolls one way at SF1_BRAKE_DRIVE or more and leans the other. (The zero above the angle: it leans back.) */
    NEVER((in.zero_pitch_cd = 100 + 2000, run.t = SF1_BRAKE_FROM, in.drive = run.wheel_last = SF1_BRAKE_DRIVE), 90);
    NEVER((in.zero_pitch_cd = 100 - 2000, run.t = SF1_BRAKE_FROM, in.drive = run.wheel_last = -SF1_BRAKE_DRIVE), 90);
    TRIPS_AT((in.zero_pitch_cd = 100 + 2001, run.t = SF1_BRAKE_FROM, in.drive = run.wheel_last = SF1_BRAKE_DRIVE), SF1_TICKS, REASON_TILT);
    TRIPS_AT((in.zero_pitch_cd = 100 - 2001, run.t = SF1_BRAKE_FROM, in.drive = run.wheel_last = -SF1_BRAKE_DRIVE), SF1_TICKS, REASON_TILT);
    TRIPS_AT((in.zero_pitch_cd = 100 + 1501, run.t = SF1_BRAKE_FROM - 20, in.drive = run.wheel_last = SF1_BRAKE_DRIVE), SF1_TICKS, REASON_TILT); /* in the first second after the motors came on: 15 deg (R1's u9b-00 tips so) */
    TRIPS_AT((in.zero_pitch_cd = 100 + 1501, in.drive = run.wheel_last = SF1_BRAKE_DRIVE - 1), SF1_TICKS, REASON_TILT);   /* too slow to be braking: 15 */
    TRIPS_AT((in.zero_pitch_cd = 100 + 1501, in.drive = run.wheel_last = -20), SF1_TICKS, REASON_TILT);                   /* it rolls the way it leans: 15 */
    TRIPS_AT((in.zero_pitch_cd = 100 - 1501, in.drive = run.wheel_last = 20), SF1_TICKS, REASON_TILT);
    TRIPS_AT((in.zero_roll_cd = 300 + 1501, in.zero_pitch_cd = 100 + 1000, in.drive = run.wheel_last = 20), SF1_TICKS, REASON_TILT); /* sideways always 15 */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);      /* in a start, before it runs: 15 */
    in.zero_pitch_cd = 100 + 1501; in.drive = SF1_BRAKE_DRIVE;
    { fw_reason_t why = REASON_NONE; CHECK(steps(SF1_TICKS + 5, &why) <= SF1_TICKS); CHECK(why != REASON_NONE); }
    /* 3.8.0 (F29, the dial of the planned lean): the stop front to back where it is 15 deg may be told, 16 to 20; sideways it is 15 whatever is told, a brake
       has its 20 and a limit run its 30 */
    NEVER((in.tilt_deg = 18, in.zero_pitch_cd = 100 + 1800), 500);
    TRIPS_AT((in.tilt_deg = 18, in.zero_pitch_cd = 100 + 1801), SF1_TICKS, REASON_TILT);
    TRIPS_AT((in.tilt_deg = 18, in.zero_pitch_cd = 100 - 1801), SF1_TICKS, REASON_TILT);
    TRIPS_AT((in.tilt_deg = 20, in.zero_roll_cd = 300 + 1501), SF1_TICKS, REASON_TILT);
    NEVER((in.tilt_deg = 16, in.zero_pitch_cd = 100 + 2000, run.t = SF1_BRAKE_FROM, in.drive = run.wheel_last = SF1_BRAKE_DRIVE), 90);
    NEVER((in.tilt_deg = 16, in.limit_run = true, in.zero_pitch_cd = 100 + 2900), 90);
}

static void test_battery(void)
{
    TRIPS_AT(in.battery_mv = 22199, SF2_TICKS, REASON_BATTERY);
    NEVER(in.battery_mv = 22200, 3000);
}

static void test_flywheels(void)
{
    /* 2.9.2 (the owner's decision, F16): 130 at once, 120 for half a second, 110 for a second (2.0.1, CD-22: 110, 100 and 90); the law asks a wheel
       for less from 100 and for nothing more at 115 */
    TRIPS_AT(in.fly_a = 130, SF3_FAST_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_b = -130, SF3_FAST_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_a = 120, SF3_HIGH_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_b = -129, SF3_HIGH_TICKS, REASON_FLY_SPEED);
    NEVER(in.fly_a = 119, SF3_LONG_TICKS - 1); /* longer is the rule below, added in S7 */
    NEVER((in.fly_a = 119, in.fly_b = -119), SF3_LONG_TICKS - 1);
    /* S7: held at 110 or more for 1 s (Q26, was 2 s), also when it dips below now and then */
    TRIPS_AT(in.fly_a = 110, 200, REASON_FLY_SPEED); /* the number itself, not its name */
    TRIPS_AT(in.fly_a = 110, SF3_LONG_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_b = -119, SF3_LONG_TICKS, REASON_FLY_SPEED);
    NEVER((in.fly_a = 109, in.fly_b = -109), 3000);
    /* 3.8.0 (the owner, F29): "LIMIT RUNS only ...: the reaction wheels' stop at 150 at once and 135 for half a second" (bit 7: a limit run under set 9);
       110 for a second is as it was there */
    CHECK(SF3_LIMIT_FAST == 150 && SF3_LIMIT_HIGH == 135);
    NEVER((in.fly_more = 0x80, in.fly_a = 149), SF3_HIGH_TICKS - 1);
    TRIPS_AT((in.fly_more = 0x80, in.fly_a = 150), SF3_FAST_TICKS, REASON_FLY_SPEED);
    TRIPS_AT((in.fly_more = 0x80, in.fly_b = -150), SF3_FAST_TICKS, REASON_FLY_SPEED);
    TRIPS_AT((in.fly_more = 0x80, in.fly_a = 135), SF3_HIGH_TICKS, REASON_FLY_SPEED);
    TRIPS_AT((in.fly_more = 0x80, in.fly_b = -149), SF3_HIGH_TICKS, REASON_FLY_SPEED);
    NEVER((in.fly_more = 0x80, in.fly_a = 134), SF3_LONG_TICKS - 1);
    TRIPS_AT((in.fly_more = 0x80, in.fly_a = 134), SF3_LONG_TICKS, REASON_FLY_SPEED);
    /* ... and the dial of the wheels' stops: all three 10 or 20 higher, in any run */
    TRIPS_AT((in.fly_more = 20, in.fly_a = 150), SF3_FAST_TICKS, REASON_FLY_SPEED);
    TRIPS_AT((in.fly_more = 20, in.fly_a = 149), SF3_HIGH_TICKS, REASON_FLY_SPEED);
    TRIPS_AT((in.fly_more = 20, in.fly_a = 139), SF3_LONG_TICKS, REASON_FLY_SPEED);
    NEVER((in.fly_more = 20, in.fly_a = 129, in.fly_b = -129), 3000);
    TRIPS_AT((in.fly_more = 10, in.fly_b = -120), SF3_LONG_TICKS, REASON_FLY_SPEED);
    fw_reason_t why = REASON_NONE;
    int n = 0;
    running();
    while (n < 3000 && why == REASON_NONE) { in.fly_a = n % 10 < 8 ? 112 : 105; why = step(); n++; }
    CHECK(why == REASON_FLY_SPEED && n > 300 && n < 350);
    running(); /* bursts of 0.5 s with as long between them are no runaway: a turn's bursts take a wheel to 70 and more */
    for (n = 0; n < 4000; n++) { in.fly_a = n % 200 < 100 ? 115 : 80; CHECK_EQ(step(), REASON_NONE); }
    TRIPS_AT(in.cmd_a = 3500, SF4_TICKS, REASON_FLY_CMD);
    TRIPS_AT(in.cmd_b = -3500, SF4_TICKS, REASON_FLY_CMD);
    NEVER((in.cmd_a = 3499, in.cmd_b = -3499), 3000);
}

static void test_drive(void)
{
    /* S7: the wheel has been turning like this for long. Reaching the speed at once without tilting the body is SF-21, below. */
    /* 3.1.0 (the owner's approval, F20): above 70 for 10 ticks, above 52 for 100 (3.0.0: 55 and 38; until 2.9.4: 40 and 25; he allows up to 80 and 60) */
    CHECK(SF5_FAST == 70 && SF5_HIGH == 52 && SF5_FAST <= 80 && SF5_HIGH <= 60);
    TRIPS_AT(in.drive = run.wheel_last = SF5_FAST + 1, SF5_FAST_TICKS, REASON_DRIVE_SPEED);
    TRIPS_AT(in.drive = run.wheel_last = -(SF5_FAST + 1), SF5_FAST_TICKS, REASON_DRIVE_SPEED);
    TRIPS_AT(in.drive = run.wheel_last = SF5_FAST, SF5_HIGH_TICKS, REASON_DRIVE_SPEED); /* 55 is not "above 55", but above 38 */
    TRIPS_AT(in.drive = run.wheel_last = -(SF5_HIGH + 1), SF5_HIGH_TICKS, REASON_DRIVE_SPEED);
    NEVER(in.drive = run.wheel_last = 25, 3000);
    /* 3.7.0 (the owner, 2026-12-31): in a limit run only, above 95 for 10 ticks and above 70 for 100; everywhere else as above */
    CHECK(SF5_LIMIT_FAST == 95 && SF5_LIMIT_HIGH == 70);
    NEVER((in.limit_run = true, in.drive = run.wheel_last = SF5_LIMIT_HIGH), 3000);          /* 70 is not "above 70" ... */
    NEVER((in.limit_run = true, in.drive = run.wheel_last = -SF5_LIMIT_HIGH), 3000);
    TRIPS_AT((in.limit_run = true, in.drive = run.wheel_last = SF5_LIMIT_HIGH + 1), SF5_HIGH_TICKS, REASON_DRIVE_SPEED);
    TRIPS_AT((in.limit_run = true, in.drive = run.wheel_last = -(SF5_LIMIT_FAST)), SF5_HIGH_TICKS, REASON_DRIVE_SPEED);   /* 95 is not "above 95", but above 70 */
    TRIPS_AT((in.limit_run = true, in.drive = run.wheel_last = SF5_LIMIT_FAST + 1), SF5_FAST_TICKS, REASON_DRIVE_SPEED);
    TRIPS_AT((in.limit_run = true, in.drive = run.wheel_last = -(SF5_LIMIT_FAST + 1)), SF5_FAST_TICKS, REASON_DRIVE_SPEED);
    TRIPS_AT((in.limit_run = false, in.drive = run.wheel_last = SF5_HIGH + 1), SF5_HIGH_TICKS, REASON_DRIVE_SPEED);        /* no limit run: 52 */
    TRIPS_AT(in.cmd_drive = 6000, SF5_CMD_TICKS, REASON_DRIVE_CMD);
    TRIPS_AT(in.cmd_drive = -6000, SF5_CMD_TICKS, REASON_DRIVE_CMD);
    NEVER(in.cmd_drive = 5999, 199); /* S11: longer is the clause below */
    /* 3.6.0 (CT-54): the clause follows the limit of the tick. Under set 7 a catch may have 7,000: 6,500 is then no command at its limit, 7,000 is */
    NEVER((in.cmd_drive = 6500, in.cmd_drive_max = 7000), 199);
    TRIPS_AT((in.cmd_drive = 7000, in.cmd_drive_max = 7000), SF5_CMD_TICKS, REASON_DRIVE_CMD);
    TRIPS_AT((in.cmd_drive = -6000, in.cmd_drive_max = 6000), SF5_CMD_TICKS, REASON_DRIVE_CMD);
    /* 3.8.0 (the owner, F29): "the stop for a drive at its limit after 200 ticks instead of 100" in a limit run under set 9, where the limit is 7,200; and the
       dial, 100 to 200 ticks. (At 200 ticks the clause for a drive that works in vain is as near: the body is moved here, as a robot that leans is.) */
    TRIPS_AT((in.cmd_tens = 15, in.cmd_drive = 7000, in.cmd_drive_max = 7000), 150, REASON_DRIVE_CMD);
    TRIPS_AT((in.cmd_tens = 10, in.cmd_drive = -6000), 100, REASON_DRIVE_CMD);
    NEVER((in.cmd_tens = 20, in.cmd_drive = 7199, in.cmd_drive_max = 7200), 199);
    running();
    in.cmd_tens = 20; in.cmd_drive = 7200; in.cmd_drive_max = 7200;
    fw_reason_t why = REASON_NONE;
    int n = 0;
    while (n < 400 && why == REASON_NONE) { in.pitch_cd = n % 300 < 150 ? 100 : 201; why = step(); n++; }
    CHECK(why == REASON_DRIVE_CMD && n == 200);
}

/* S11, Q29: SF-5's third clause. The drive motor works at 5000 or more and the pitch stays where it was. */
static void test_drive_in_vain(void)
{
    /* the numbers themselves, not their names */
    TRIPS_AT(in.cmd_drive = 5000, 200, REASON_DRIVE_SPEED);
    TRIPS_AT(in.cmd_drive = -5000, 200, REASON_DRIVE_SPEED);
    TRIPS_AT(in.cmd_drive = 5999, 200, REASON_DRIVE_SPEED);
    NEVER((in.cmd_drive = 4999), 3000);
    NEVER((in.cmd_drive = -4999), 3000);

    /* a body that is moved answers: 1.01 deg further every 150 ticks, to and fro */
    for (int way = -1; way <= 1; way += 2) {
        running();
        in.cmd_drive = (int16_t)(way * 5500);
        for (int n = 0; n < 3000; n++) { in.pitch_cd = n % 300 < 150 ? 100 : 201; CHECK_EQ(step(), REASON_NONE); }
        /* 1.00 deg is not "more than": the stretch goes on */
        fw_reason_t why = REASON_NONE;
        int n = 0;
        running();
        in.cmd_drive = (int16_t)(way * 5500);
        while (n < 3000 && why == REASON_NONE) { in.pitch_cd = n % 300 < 150 ? 100 : 200; why = step(); n++; }
        CHECK(why == REASON_DRIVE_SPEED && n == 200);
    }

    /* a single tick at 4999 begins anew; so does the other end of a stretch that had nearly run out */
    running();
    in.cmd_drive = 5000; CHECK_EQ(steps(199, 0), 0);
    in.cmd_drive = 4999; CHECK_EQ(steps(1, 0), 0);
    in.cmd_drive = 5000; CHECK_EQ(steps(199, 0), 0);
    CHECK_EQ(steps(1, 0), 1);

    /* the command may change its sign: a motor driven to and fro in the air works in vain all the same */
    fw_reason_t why = REASON_NONE;
    int n = 0;
    running();
    while (n < 3000 && why == REASON_NONE) { in.cmd_drive = (int16_t)(n % 40 < 20 ? 5200 : -5200); why = step(); n++; }
    CHECK(why == REASON_DRIVE_SPEED && n == 200);

    /* Told to drive over a heavy carpet, a weak motor works like that for seconds, and the body leans into the work: no work in vain. A positive
       command drives backward. Only while it is told to drive and for 1 s after, and only with 2.50 deg and more the right way. */
    for (int way = -1; way <= 1; way += 2) {
        const int32_t into = 100 + way * 250, less = 100 + way * 249, other = 100 - way * 600;
        running(); in.cmd_drive = (int16_t)(way * 5500); in.driving = true; in.zero_pitch_cd = into;
        CHECK_EQ(steps(3000, 0), 0);
        in.driving = false; CHECK_EQ(steps(600, &why), 400); CHECK_EQ(why, REASON_DRIVE_SPEED); /* 200 ticks of grace, then the clause's own 200 */
        running(); in.cmd_drive = (int16_t)(way * 5500); in.driving = true; in.zero_pitch_cd = less;
        CHECK_EQ(steps(205, &why), 200); CHECK_EQ(why, REASON_DRIVE_SPEED);
        running(); in.cmd_drive = (int16_t)(way * 5500); in.driving = true; in.zero_pitch_cd = other;
        CHECK_EQ(steps(205, &why), 200); CHECK_EQ(why, REASON_DRIVE_SPEED);
        /* not told to drive: the clause as the owner approved it, however it leans (lifted, the balance law drives towards the lean) */
        running(); in.cmd_drive = (int16_t)(way * 5500); in.zero_pitch_cd = into;
        CHECK_EQ(steps(205, &why), 200); CHECK_EQ(why, REASON_DRIVE_SPEED);
        /* the stretch begins anew once it stops leaning */
        running(); in.cmd_drive = (int16_t)(way * 5500); in.driving = true; CHECK_EQ(steps(199, 0), 0);
        in.zero_pitch_cd = into; CHECK_EQ(steps(1, 0), 0);
        in.zero_pitch_cd = 100; CHECK_EQ(steps(205, &why), 200);
    }
}

static void test_sensor(void)
{
    fw_reason_t why = REASON_NONE;

    TRIPS_AT(in.sample_new = false, SF8_MISSING_TICKS, REASON_SENSOR);


    /* S7: more than 10 % bad ticks within a second, in whatever order; a false edge counts like a missing sample */
    for (int edges = 0; edges < 2; edges++) {
        for (int every = 2; every <= 12; every++) {
            running();
            int at = 0;
            for (int n = 1; n <= 1000 && at == 0; n++) {
                const bool hit = n % every == 0;
                in.sample_new = edges != 0 || !hit;
                in.false_edge = edges != 0 && hit;
                why = step();
                if (why != REASON_NONE) { at = n; }
            }
            CHECK_EQ(at, every < 10 ? 21 * every : 0); /* the 21st within 200 ticks; every 10th makes 20 */
            CHECK_EQ(why, every < 10 ? REASON_SENSOR : REASON_NONE);
        }
    }
    running(); /* three of four missing: never four in a row, so only this rule sees it */
    int n = 0;
    for (why = REASON_NONE; n < 1000 && why == REASON_NONE; n++) { in.sample_new = n % 4 == 3; why = step(); }
    CHECK(why == REASON_SENSOR && n == 27);
    running(); /* 20 bad ones, then a good second: forgotten */
    for (int k = 0; k < 5; k++) {
        for (int i = 0; i < 40; i++) { in.sample_new = i % 2 == 0; CHECK_EQ(step(), REASON_NONE); }
        in.sample_new = true;
        CHECK_EQ(steps(200, 0), 0);
    }

    /* frozen: the same three readings in 20 samples in a row */
    running();
    for (int i = 0; i < SF8_FROZEN_SAMPLES - 2; i++) { CHECK_EQ(sf_run_step(&run, &in), REASON_NONE); } /* 19 alike */
    CHECK_EQ(step(), REASON_NONE);                                                                    /* then it moves */
    for (int i = 0; i < SF8_FROZEN_SAMPLES - 1; i++) { CHECK_EQ(sf_run_step(&run, &in), i < SF8_FROZEN_SAMPLES - 2 ? REASON_NONE : REASON_SENSOR); }

    /* a jump between two samples: more than 10 deg */
    running(); in.roll_cd += 1000; CHECK_EQ(step(), REASON_NONE);
    running(); in.roll_cd += 1001; CHECK_EQ(step(), REASON_SENSOR);
    running(); in.pitch_cd -= 1000; CHECK_EQ(step(), REASON_NONE);
    running(); in.pitch_cd -= 1001; CHECK_EQ(step(), REASON_SENSOR);
    /* pitch covers the full circle: 179.90 to -179.90 is 0.2 deg, not a jump */
    calm(); in.zero_pitch_cd = 17990; in.pitch_cd = 17990; sf_run_begin(&run, in.roll_cd, in.pitch_cd); CHECK_EQ(step(), REASON_NONE);
    in.pitch_cd = -17990; CHECK_EQ(step(), REASON_NONE);
    /* a missing sample is not compared */
    running(); in.sample_new = false; in.roll_cd += 5000; CHECK_EQ(steps(3, &why), 0);
}

static void test_late(void)
{
    TRIPS_AT(in.start_delay_us = 2501, SF9_TIMES, REASON_LATE);
    TRIPS_AT(in.prev_duration_us = 4001, SF9_TIMES, REASON_LATE);
    NEVER((in.start_delay_us = 2500, in.prev_duration_us = 4000), 3000);
    /* three times in a row: late, late, in time, late, late does not stop */
    running();
    for (int k = 0; k < 20; k++) {
        in.start_delay_us = (k % 3 == 2) ? 0 : 3000;
        CHECK_EQ(step(), REASON_NONE);
    }
}

/* In the hand for n ticks, the wheels at the speed the law holds them at there (W each). Then the roll steps by `step_cd` within one tick and
   stays: over the 8 ticks that follow, its rate is 25 times that. */
#define W (HELD_OPPOSED_X2 / 4 + 2)
static void held_then_step(int n, int from_cd, int step_cd)
{
    calm(); in.roll_cd = 300 + from_cd; in.fly_a = W; in.fly_b = -W; sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    CHECK_EQ(steps(n, 0), 0);
    in.roll_cd += step_cd;
}

static void test_held_start(void)
{
    fw_reason_t why = REASON_NONE;
    const int fall = HELD_FALLS_CDS * HELD_RATE_TICKS / (int)TICK_HZ; /* 0.36 deg in 40 ms */
    const int weight = (200 + fall) * HELD_WEIGHT_X2 / 100;           /* what gravity takes of a push at the lean of held_then_step(40, 200, fall): 21 */

    /* authority ramps over 0.25 s */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    CHECK_EQ(sf_run_authority_permille(&run), 0);
    CHECK(sf_run_opposed_bounded(&run)); CHECK_EQ(sf_run_stage(&run), SF_STAGE_IN_HAND); CHECK_EQ(sf_run_opposed_bound(&run), HELD_OPPOSED_X2);
    step(); CHECK_EQ(sf_run_authority_permille(&run), 20);
    steps(SOFT_RAMP_TICKS - 2, 0); CHECK_EQ(sf_run_authority_permille(&run), 980);
    step(); CHECK_EQ(sf_run_authority_permille(&run), 1000);

    /* in the hand, the wheels within the law's bounds: nothing ends, it stays in the hand, and after 10 s the start is over */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = 34; in.fly_b = -35; in.drive = SF14_DRIVE;
    CHECK_EQ(steps(HELD_MOST_TICKS, 0), 0);            /* ticks 0 to 1999: up to 9.995 s */
    CHECK_EQ(run.phase, SF_PHASE_STARTING); CHECK(sf_run_opposed_bounded(&run));
    CHECK_EQ(steps(1, &why), 1); CHECK_EQ(why, REASON_HELD); /* tick 2000: 10.000 s */

    /* the law lost the wheels in the hand: |A - B| at 70, or the drive wheel above 15, once it had 0.3 s to bring them back */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = 35; in.fly_b = -35;
    CHECK_EQ(steps(HELD_SETTLE_TICKS, 0), 0);
    why = REASON_NONE; CHECK_EQ(steps(1, &why), 1); CHECK_EQ(why, REASON_HELD);
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.drive = -(SF14_DRIVE + 1);
    CHECK_EQ(steps(HELD_SETTLE_TICKS, 0), 0);
    why = REASON_NONE; CHECK_EQ(steps(1, &why), 1); CHECK_EQ(why, REASON_HELD);

    /* Let go at its balance point it stands by itself, on wheels that hardly turn: within 0.75 deg of its zero sideways and 1 deg front to back, every
       wheel under half its bound, for 0.3 s after the ramp. Then the catch's law tries it, and with no hands felt for 0.3 s it runs. Once a wheel was
       at half its bound the law gave way, and it is tried only after 1.5 s as quiet. Not at its zero, it is not tried at all. */
    for (int which = 0; which <= 4; which++) {
        calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
        in.fly_a = HELD_OPPOSED_X2 / 2 - 5; in.fly_b = -4; in.drive = -(HELD_DRIVE / 2); in.roll_cd = 300 - (HELD_QUIET_ROLL_CD - 1); in.pitch_cd = 100 + HELD_QUIET_PITCH_CD - 1;
        if (which == 1) { in.fly_a++; }                         /* |A - B| at half its bound */
        if (which == 2) { in.drive = HELD_DRIVE / 2 + 1; }      /* the drive wheel above half of its */
        if (which == 3) { in.roll_cd = 300 - HELD_QUIET_ROLL_CD; }     /* not at its zero */
        if (which == 4) { in.pitch_cd = 100 + HELD_QUIET_PITCH_CD; }
        CHECK_EQ(steps(SOFT_RAMP_TICKS + HELD_QUIET_TICKS - 1, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND); CHECK(sf_run_opposed_bounded(&run));
        if (which == 0) {
            CHECK_EQ(step(), REASON_NONE); CHECK_EQ(run.stage, SF_STAGE_FREE); CHECK(!sf_run_opposed_bounded(&run));
            CHECK_EQ(steps(HELD_GOOD_TICKS - 1, 0), 0); CHECK_EQ(run.phase, SF_PHASE_STARTING);
            CHECK_EQ(step(), REASON_NONE); CHECK_EQ(run.phase, SF_PHASE_RUNNING);
        } else if (which <= 2) {
            CHECK_EQ(steps(HELD_TRY_TICKS - HELD_QUIET_TICKS, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
            CHECK_EQ(step(), REASON_NONE); CHECK_EQ(run.stage, SF_STAGE_FREE); CHECK_EQ(run.phase, SF_PHASE_STARTING);
        } else {
            CHECK_EQ(steps(600, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND); CHECK_EQ(run.phase, SF_PHASE_STARTING);
        }
    }
    /* a wheel that was at half its bound, once: the law gave way to hands then. Tried after 1.5 s, within 1.5 deg and the wheels within three quarters
       of their bounds; hands felt there (the wheels change by 30 in 0.1 s, and by what gravity takes at that lean, and the body stays), and the
       law is gentle again. */
    calm(); in.roll_cd = 300 + HELD_OFF_CD - 1; sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = HELD_OPPOSED_X2 / 2; CHECK_EQ(step(), REASON_NONE);
    in.fly_a = 0;
    CHECK_EQ(steps(SOFT_RAMP_TICKS + HELD_TRY_TICKS - 2, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
    CHECK_EQ(step(), REASON_NONE); CHECK_EQ(run.stage, SF_STAGE_FREE);
    in.fly_a = HELD_PUSH_X2 + (HELD_OFF_CD - 1) * HELD_WEIGHT_X2 / 100; CHECK_EQ(steps(HELD_BACK_TICKS - 1, 0), 0); CHECK_EQ(run.stage, SF_STAGE_FREE);
    CHECK_EQ(step(), REASON_NONE); CHECK_EQ(run.stage, SF_STAGE_IN_HAND); CHECK_EQ(run.phase, SF_PHASE_STARTING);
    /* The same push, but the body went 0.5 deg and came back within those 0.1 s: a catch turned it round. At the turn it is where it was,
       yet it travelled, so these are no hands (seen in delay_proof.py: braking the wheels there threw 2 robots of 100 over). */
    calm(); in.roll_cd = 300 + HELD_OFF_CD - 60; sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = HELD_OPPOSED_X2 / 2; CHECK_EQ(step(), REASON_NONE);
    in.fly_a = 0;
    CHECK_EQ(steps(SOFT_RAMP_TICKS + HELD_TRY_TICKS - 1, 0), 0); CHECK_EQ(run.stage, SF_STAGE_FREE);
    in.fly_a = HELD_NEAR_PUSH_X2;
    for (int k = 1; k <= 5; k++) { in.roll_cd += 10; CHECK_EQ(step(), REASON_NONE); }
    for (int k = 1; k <= 5; k++) { in.roll_cd -= 10; CHECK_EQ(step(), REASON_NONE); }
    CHECK_EQ(run.stage, SF_STAGE_FREE);                                              /* by where it is now alone, hands were felt after 6 ticks */
    CHECK_EQ(steps(HELD_LOOK_TICKS + HELD_BACK_TICKS, 0), 0); CHECK_EQ(run.stage, SF_STAGE_FREE); /* and the push is 0.1 s old: nothing to feel */
    /* The same push where a catch turns the body round slowly: it came at 5.6 deg/s, went 0.2 deg further in those 0.1 s and comes back, so it
       hardly travelled, but its speed changed by 8 deg/s. A free body answers a push like that; hands do not (seen in turn_floors.py: 1 start in
       2000 fell this way, its balance point half a degree from its zero, so that gravity took more of the push than the rule knew). */
    calm(); in.roll_cd = 300 + HELD_OFF_CD - 138; sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = HELD_OPPOSED_X2 / 2; CHECK_EQ(step(), REASON_NONE);
    in.fly_a = 0;
    CHECK_EQ(steps(SOFT_RAMP_TICKS + HELD_TRY_TICKS - 1, 0), 0); CHECK_EQ(run.stage, SF_STAGE_FREE);
    for (int k = -41; k <= 14; k++) {
        in.roll_cd = (int16_t)(300 + HELD_OFF_CD - 60 + (k < -14 ? 28 * (k + 14) : 196 - k * k) / 10);
        if (k > -14) { in.fly_a = (int16_t)(2 * (k + 14)); }   /* the wheels' push, 40 in 0.1 s, while it turns round */
        CHECK_EQ(step(), REASON_NONE);
        CHECK_EQ(run.stage, SF_STAGE_FREE);
    }
    for (int which = 0; which <= 3; which++) {  /* not tried: 6 deg off (3.1.2: 1.5 beyond where it may balance), a wheel at three quarters of its bound, or 2 deg off front to back */
        calm();
        if (which == 0) { in.roll_cd = 300 + BALANCE_REACH_CD + HELD_OFF_CD; }
        if (which == 3) { in.pitch_cd = (int16_t)(in.pitch_cd + HELD_TRY_PITCH_CD); }
        sf_run_begin(&run, in.roll_cd, in.pitch_cd);
        in.fly_a = HELD_OPPOSED_X2 / 2; CHECK_EQ(step(), REASON_NONE);
        in.fly_a = 0;
        if (which == 1) { in.fly_a = HELD_OPPOSED_X2 * 3 / 4; }
        if (which == 2) { in.drive = HELD_DRIVE * 3 / 4 + 1; }
        CHECK_EQ(steps(800, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND); CHECK_EQ(run.phase, SF_PHASE_STARTING);
        /* A second before the start is given up it is tried once, within 1.5 deg sideways and the wheels not far out of their bounds (seen in
           turn_floors.py: a free robot swung slowly under the gentle law, its wheels from bound to bound, and was switched off after 10 s).
           Free, it runs after 0.3 s. */
        CHECK_EQ(steps(HELD_MOST_TICKS - HELD_LAST_TICKS - 801, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
        if (which == 0) {
            CHECK_EQ(steps(HELD_LAST_TICKS, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
            why = REASON_NONE; CHECK_EQ(steps(1, &why), 1); CHECK_EQ(why, REASON_HELD);
            continue;
        }
        CHECK_EQ(step(), REASON_NONE); CHECK_EQ(run.stage, SF_STAGE_FREE); CHECK_EQ(run.phase, SF_PHASE_STARTING);
        if (which == 1) { /* hands, felt in that try: gentle again, no second try, and the start ends when its time is over */
            in.fly_a = (int16_t)(in.fly_a + HELD_NEAR_PUSH_X2); CHECK_EQ(steps(HELD_BACK_TICKS, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
            CHECK_EQ(steps(HELD_LAST_TICKS - 1 - HELD_BACK_TICKS, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
            why = REASON_NONE; CHECK_EQ(steps(1, &why), 1); CHECK_EQ(why, REASON_HELD);
            continue;
        }
        CHECK_EQ(steps(HELD_GOOD_TICKS - 1, 0), 0); CHECK_EQ(run.phase, SF_PHASE_STARTING);
        CHECK_EQ(step(), REASON_NONE); CHECK_EQ(run.phase, SF_PHASE_RUNNING);
    }

    /* It falls: away from the zero at 9 deg/s, 2 deg/s faster than 40 ms before, three ticks in a row. Either way, and front to back as well. */
    for (int way = -1; way <= 1; way += 2) {
        held_then_step(40, 0, way * fall);
        CHECK_EQ(steps(HELD_FALLS_TICKS - 1, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
        CHECK_EQ(step(), REASON_NONE); CHECK_EQ(run.stage, SF_STAGE_FREE);
        CHECK(!sf_run_opposed_bounded(&run)); CHECK_EQ(run.phase, SF_PHASE_STARTING);
        held_then_step(40, 0, way * (fall - 1));                                  /* slower: his hands */
        CHECK_EQ(steps(100, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
        held_then_step(40, 0, way * fall);                                        /* two ticks only */
        CHECK_EQ(steps(HELD_FALLS_TICKS - 1, 0), 0); in.roll_cd -= way; CHECK_EQ(steps(100, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
        held_then_step(40, -way * 200, way * (fall - 1));                         /* towards the zero, slowly: his hands */
        CHECK_EQ(steps(100, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND); CHECK_EQ(sf_run_balance_cd(&run), 0);
        /* 3.1.2: towards the zero as fast as a body falls: it balances beyond where it is, on the other side; 4.5 deg from the stored zero at most */
        held_then_step(40, -way * 200, way * fall);
        CHECK_EQ(steps(HELD_FALLS_TICKS, 0), 0); CHECK_EQ(run.stage, SF_STAGE_FREE); CHECK_EQ(sf_run_balance_cd(&run), -way * BALANCE_REACH_CD);
        held_then_step(40, 0, 0);                                                 /* front to back */
        in.pitch_cd += way * fall; CHECK_EQ(steps(HELD_FALLS_TICKS, 0), 0); CHECK_EQ(run.stage, SF_STAGE_FREE);
        /* hands that move it as fast, but steadily: 12 deg/s reached over 0.4 s gains 1.2 deg/s in 40 ms */
        held_then_step(0, 0, 0);
        for (int k = 1; k <= 200; k++) { in.roll_cd = 300 + way * (k < 80 ? 3 * k * k / 80 : 6 * k - 240); CHECK_EQ(step(), REASON_NONE); }
        CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
    }

    /* 3.1.2: held quietly 3 deg from the zero while the law gave way to there: after 1.5 s it is tried, as one that balances there; it runs, and SF-1 goes by that */
    calm(); in.roll_cd = 600; sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = HELD_OPPOSED_X2 / 2; CHECK_EQ(step(), REASON_NONE);
    in.fly_a = 0;
    CHECK_EQ(steps(SOFT_RAMP_TICKS + HELD_TRY_TICKS + HELD_GOOD_TICKS, 0), 0); CHECK_EQ(run.phase, SF_PHASE_RUNNING); CHECK_EQ(sf_run_balance_cd(&run), 300);
    in.zero_roll_cd = 300 - SF1_TILT_CD; CHECK_EQ(steps(100, 0), 0);
    in.zero_roll_cd--; why = REASON_NONE; CHECK_EQ(steps(SF1_TICKS, &why), SF1_TICKS); CHECK_EQ(why, REASON_TILT);

    /* Caught and upright, within 1.5 deg for 0.3 s: it runs. */
    held_then_step(40, 0, fall); CHECK_EQ(steps(HELD_FALLS_TICKS, 0), 0);
    in.roll_cd = 300 + sf_run_balance_cd(&run) + HELD_OFF_CD - 1; /* (a fall as sharp as this one is one far from its balance point) */
    CHECK_EQ(steps(HELD_GOOD_TICKS - 1, 0), 0); CHECK_EQ(run.phase, SF_PHASE_STARTING);
    CHECK_EQ(step(), REASON_NONE); CHECK_EQ(run.phase, SF_PHASE_RUNNING);
    CHECK(!sf_run_opposed_bounded(&run)); CHECK_EQ(sf_run_stage(&run), SF_STAGE_FREE);
    in.fly_a = 60; in.fly_b = -60; CHECK_EQ(steps(3000, 0), 0);                   /* running, wheels are SF-3's business: 60 is nothing to it */
    in.fly_a = 110; in.fly_b = -110; CHECK_EQ(steps(SF3_LONG_TICKS - 1, 0), 0);
    why = REASON_NONE; CHECK_EQ(steps(5, &why), 1); CHECK_EQ(why, REASON_FLY_SPEED);
    held_then_step(40, 0, fall); CHECK_EQ(steps(HELD_FALLS_TICKS, 0), 0);         /* 1.5 deg off is not upright; then the 10 s end it */
    in.roll_cd = 300 + sf_run_balance_cd(&run) + HELD_OFF_CD;
    CHECK_EQ(steps(HELD_MOST_TICKS - 40 - HELD_FALLS_TICKS, 0), 0); CHECK_EQ(run.phase, SF_PHASE_STARTING);
    why = REASON_NONE; CHECK_EQ(steps(1, &why), 1); CHECK_EQ(why, REASON_HELD);

    /* Hands in the catch: the wheels' push changed A - B by 30 within 0.1 s, not counting what gravity takes at that lean (a free body that leans
       and stays has its wheels speeding up against it), and the body went less than 0.3 deg and its speed did not change, six ticks in a row. The
       law is gentle again and nothing has ended. (The fall that began the catch must be out of the look first: it was a change of speed.) */
    for (int given = HELD_PUSH_X2 + weight - 1; given <= HELD_PUSH_X2 + weight; given++) {
        held_then_step(40, 200, fall); CHECK_EQ(steps(HELD_FALLS_TICKS + HELD_PAST, 0), 0); CHECK_EQ(run.stage, SF_STAGE_FREE);
        in.fly_a = (int16_t)(W + given);
        CHECK_EQ(steps(HELD_BACK_TICKS - 1, 0), 0); CHECK_EQ(run.stage, SF_STAGE_FREE);
        CHECK_EQ(step(), REASON_NONE);
        CHECK_EQ(run.stage, given == HELD_PUSH_X2 + weight ? SF_STAGE_IN_HAND : SF_STAGE_FREE); CHECK_EQ(run.phase, SF_PHASE_STARTING);
    }
    /* a body that moved 0.3 deg in that time took the push: free */
    held_then_step(40, 200, fall); CHECK_EQ(steps(HELD_FALLS_TICKS + HELD_PAST, 0), 0);
    for (int k = 1; k <= 40; k++) { in.fly_a = (int16_t)(W + 2 * k); in.roll_cd -= 2; CHECK_EQ(step(), REASON_NONE); } /* 4 deg/s: 0.4 deg in 0.1 s */
    CHECK_EQ(run.stage, SF_STAGE_FREE);
    /* near the zero gravity is weak: 40 of A - B with less than 0.4 deg of motion is hands there, further out it is not */
    for (int far = 0; far <= 1; far++) {
        const int off = far ? HELD_OFF_CD + 46 : HELD_OFF_CD - 1;
        held_then_step(40, off - fall, fall); CHECK_EQ(steps(HELD_FALLS_TICKS, 0), 0);
        const int from = 300 + sf_run_balance_cd(&run) + off; /* 3.1.2: from where that fall says it balances */
        in.roll_cd = from; CHECK_EQ(steps(HELD_PAST, 0), 0);
        for (int k = 1; k <= HELD_LOOK_TICKS + HELD_BACK_TICKS; k++) {
            in.fly_a = (int16_t)(W + 2 * k); in.roll_cd = from - 7 * k / 4;  /* it moves at 3.5 deg/s: 0.35 deg in 0.1 s */
            CHECK_EQ(step(), REASON_NONE);
        }
        CHECK_EQ(run.stage, far ? SF_STAGE_FREE : SF_STAGE_IN_HAND);
    }
    /* for 0.5 s after that the next catch needs twice the fall */
    held_then_step(40, 200, fall); CHECK_EQ(steps(HELD_FALLS_TICKS + HELD_PAST, 0), 0);
    in.fly_a = (int16_t)(W + HELD_PUSH_X2 + weight); CHECK_EQ(steps(HELD_BACK_TICKS, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
    CHECK_EQ(steps(30, 0), 0);
    in.roll_cd += 2 * fall - 1; CHECK_EQ(steps(40, 0), 0); CHECK_EQ(run.stage, SF_STAGE_IN_HAND);
    in.roll_cd += 2 * fall; CHECK_EQ(steps(HELD_FALLS_TICKS, 0), 0); CHECK_EQ(run.stage, SF_STAGE_FREE);
    held_then_step(40, 200, fall); CHECK_EQ(steps(HELD_FALLS_TICKS + HELD_PAST, 0), 0);
    in.fly_a = (int16_t)(W + HELD_PUSH_X2 + weight); CHECK_EQ(steps(HELD_BACK_TICKS, 0), 0);
    in.fly_a = W; CHECK_EQ(steps(HELD_AGAIN_TICKS, 0), 0);          /* later the usual fall does again */
    in.roll_cd += fall; CHECK_EQ(steps(HELD_FALLS_TICKS, 0), 0); CHECK_EQ(run.stage, SF_STAGE_FREE);
}

/* A body that answers the wheel as the data pack's plant does: 7 deg/s a count, times how much of it arrives. */
static double body_rate, body_pitch;
static void wheel_to(int16_t speed, double share)
{
    body_rate += -7.0 * share * (speed - in.drive) + 49.4 * (body_pitch - 1.0) * 0.005;
    body_pitch += body_rate * 0.005;
    in.drive = speed;
    in.pitch_cd = (int32_t)(body_pitch * 100.0 + (body_pitch < 0 ? -0.5 : 0.5));
}

static void test_wheel_free(void)
{
    for (int way = -1; way <= 1; way += 2) {
        for (int ramp = 1; ramp <= 4; ramp++) {
            /* in the air: the wheel gathers speed and the pitch stays where the hands hold it */
            fw_reason_t why = REASON_NONE;
            running();
            int n = 0;
            while (n < 400 && why == REASON_NONE) { in.drive = (int16_t)(way * (n < 60 / ramp ? n * ramp : 60)); why = step(); n++; }
            CHECK(why == REASON_DRIVE_SPEED && n * ramp >= 9 && n <= 30);
            /* on the floor: the same wheel, up to what a hard catch takes, and the body answers, fully or by half */
            for (int half = 0; half < 2; half++) {
                running();
                body_rate = way * 60.0; /* it was pushed over */
                body_pitch = 1.0;
                for (n = 0; n < 12; n++) { wheel_to((int16_t)(in.drive + way * ramp / 2), half ? 0.5 : 1.0); CHECK_EQ(step(), REASON_NONE); }
            }
        }
        /* a lean that is held while the wheel stands still is not this rule's business */
        running();
        in.pitch_cd = 100 + way * 1000;
        run.last_pitch_cd = run.wheel_pitch_cd = in.pitch_cd;
        CHECK_EQ(steps(4000, 0), 0);
        /* nor is a steady lean with the wheel gathering speed under it: that is how it drives off */
        running();
        in.pitch_cd = 100 + way * 400;
        run.last_pitch_cd = run.wheel_pitch_cd = in.pitch_cd;
        for (int k = 0; k < 150; k++) { in.drive = (int16_t)(way * k * 28 / 200); CHECK_EQ(step(), REASON_NONE); } /* 4 deg hold 28 counts a tick a second */
        /* the slack of the belt: ten counts of motor without wheel, again and again */
        running();
        for (int n = 0; n < 2000; n++) { in.drive = (int16_t)(way * (n % 20 < 2 ? 5 : n % 20 >= 10 && n % 20 < 12 ? -5 : 0)); CHECK_EQ(step(), REASON_NONE); }
    }
    /* in the start it ends as a held start (the wheel in the air under his hands), by the missing answer */
    fw_reason_t why = REASON_NONE;
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    CHECK_EQ(step(), REASON_NONE);
    in.drive = 14; CHECK_EQ(steps(50, &why), SF21_TICKS); CHECK_EQ(why, REASON_HELD);
}

static void test_angle_diff(void)
{
    CHECK_EQ(angle_diff_cd(100, 300), -200);
    CHECK_EQ(angle_diff_cd(17990, -17990), -20);
    CHECK_EQ(angle_diff_cd(-17990, 17990), 20);
    CHECK_EQ(angle_diff_cd(-9500, 100), -9600);
}

int main(void)
{
    test_tilt();
    test_battery();
    test_flywheels();
    test_drive();
    test_drive_in_vain();
    test_sensor();
    test_late();
    test_held_start();
    test_wheel_free();
    test_angle_diff();
    return t_done("sf_run");
}
