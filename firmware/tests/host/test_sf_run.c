/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H1 and H3 (08-acceptance): every rule that applies while the motors are on,
 * at its threshold: one step below does nothing, at the threshold it stops
 * with its reason. SF-1, SF-2, SF-3, SF-4, SF-5, SF-8, SF-9, SF-14, CT-13.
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

/* A run that is past its soft start (the body answered by staying calm). */
static void running(void)
{
    calm();
    sf_run_begin(&run, in.roll_cd);
    CHECK_EQ(steps(SOFT_CALM_TICKS, 0), 0);
    CHECK_EQ(run.phase, SF_PHASE_RUNNING);
}

/* The condition set by `set` must trip exactly in step n with `want`, and not when it ends one step earlier. */
#define TRIPS_AT(set, n, want) \
    do { \
        fw_reason_t t_why = REASON_NONE; \
        running(); set; \
        CHECK_EQ(steps((n) - 1, 0), 0); \
        calm(); \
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
}

static void test_battery(void)
{
    TRIPS_AT(in.battery_mv = 22199, SF2_TICKS, REASON_BATTERY);
    NEVER(in.battery_mv = 22200, 3000);
}

static void test_flywheels(void)
{
    TRIPS_AT(in.fly_a = 85, SF3_FAST_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_b = -85, SF3_FAST_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_a = 72, SF3_HIGH_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_b = -84, SF3_HIGH_TICKS, REASON_FLY_SPEED);
    NEVER(in.fly_a = 71, 3000);
    NEVER((in.fly_a = 71, in.fly_b = -71), 3000);
    TRIPS_AT(in.cmd_a = 3500, SF4_TICKS, REASON_FLY_CMD);
    TRIPS_AT(in.cmd_b = -3500, SF4_TICKS, REASON_FLY_CMD);
    NEVER((in.cmd_a = 3499, in.cmd_b = -3499), 3000);
}

static void test_drive(void)
{
    TRIPS_AT(in.drive = 41, SF5_FAST_TICKS, REASON_DRIVE_SPEED);
    TRIPS_AT(in.drive = -41, SF5_FAST_TICKS, REASON_DRIVE_SPEED);
    TRIPS_AT(in.drive = 40, SF5_HIGH_TICKS, REASON_DRIVE_SPEED); /* 40 is not "above 40", but above 25 */
    TRIPS_AT(in.drive = -26, SF5_HIGH_TICKS, REASON_DRIVE_SPEED);
    NEVER(in.drive = 25, 3000);
    TRIPS_AT(in.cmd_drive = 6000, SF5_CMD_TICKS, REASON_DRIVE_CMD);
    TRIPS_AT(in.cmd_drive = -6000, SF5_CMD_TICKS, REASON_DRIVE_CMD);
    NEVER(in.cmd_drive = 5999, 3000);
}

static void test_sensor(void)
{
    fw_reason_t why = REASON_NONE;

    TRIPS_AT(in.sample_new = false, SF8_MISSING_TICKS, REASON_SENSOR);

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
    calm(); in.zero_pitch_cd = 17990; in.pitch_cd = 17990; sf_run_begin(&run, in.roll_cd); CHECK_EQ(step(), REASON_NONE);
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

static void test_soft_start(void)
{
    fw_reason_t why = REASON_NONE;

    /* authority ramps over 0.25 s */
    calm(); sf_run_begin(&run, in.roll_cd);
    CHECK_EQ(sf_run_authority_permille(&run), 0);
    CHECK(sf_run_opposed_bounded(&run));
    step(); CHECK_EQ(sf_run_authority_permille(&run), 20);
    steps(SOFT_RAMP_TICKS - 2, 0); CHECK_EQ(sf_run_authority_permille(&run), 980);
    step(); CHECK_EQ(sf_run_authority_permille(&run), 1000);

    /* the body answers by moving 0.35 deg: Running, and the held-start rule is over */
    calm(); sf_run_begin(&run, in.roll_cd);
    in.fly_a = 20; in.fly_b = -20; in.roll_cd = 300 + 34; CHECK_EQ(steps(10, 0), 0);
    CHECK_EQ(run.phase, SF_PHASE_STARTING);
    in.roll_cd = 300 + 35; CHECK_EQ(step(), REASON_NONE);
    CHECK_EQ(run.phase, SF_PHASE_RUNNING);
    CHECK(!sf_run_opposed_bounded(&run));
    in.fly_a = 40; in.fly_b = -40; CHECK_EQ(steps(50, 0), 0);

    /* it answers by staying calm: opposed speed under 15 for 0.5 s */
    calm(); sf_run_begin(&run, in.roll_cd);
    in.fly_a = 14; in.fly_b = -15; /* opposed 14.5 */
    CHECK_EQ(steps(SOFT_CALM_TICKS - 1, 0), 0); CHECK_EQ(run.phase, SF_PHASE_STARTING);
    step(); CHECK_EQ(run.phase, SF_PHASE_RUNNING);

    /* held: opposed speed reaches 35 within the first second, roll has not moved */
    calm(); sf_run_begin(&run, in.roll_cd);
    in.fly_a = 35; in.fly_b = -34; CHECK_EQ(steps(20, 0), 0);            /* 34.5: not yet */
    in.fly_b = -35; CHECK_EQ(steps(5, &why), 1); CHECK_EQ(why, REASON_HELD);
    /* the same after the first second does not stop at once */
    calm(); sf_run_begin(&run, in.roll_cd);
    in.fly_a = 15; in.fly_b = -15; CHECK_EQ(steps(SF14_FAST_TICKS, 0), 0);
    in.fly_a = 40; in.fly_b = -40; CHECK_EQ(steps(10, 0), 0);

    /* held: no answer within 2.0 s (opposed speed at 15 or more, roll still) */
    calm(); sf_run_begin(&run, in.roll_cd);
    in.fly_a = 15; in.fly_b = -15;
    CHECK_EQ(steps(SF14_LIMIT_TICKS, 0), 0);            /* ticks 0 to 399: up to 1.995 s */
    CHECK_EQ(steps(1, &why), 1); CHECK_EQ(why, REASON_HELD); /* tick 400: 2.000 s */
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
    test_sensor();
    test_late();
    test_soft_start();
    test_angle_diff();
    return t_done("sf_run");
}
