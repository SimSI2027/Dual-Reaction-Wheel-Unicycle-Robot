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

/* A run that is past its soft start (the body answered by staying calm) and past its first 2.0 s, in which a fast wheel means hands (Q48). */
static void running(void)
{
    calm();
    sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    CHECK_EQ(steps(SF14_RUN_UP_TICKS, 0), 0);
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
}

static void test_battery(void)
{
    TRIPS_AT(in.battery_mv = 22199, SF2_TICKS, REASON_BATTERY);
    NEVER(in.battery_mv = 22200, 3000);
}

static void test_flywheels(void)
{
    /* 2.0.1 (CD-22): 110 at once, 100 for half a second, 90 for a second; the law asks a wheel for less from 80 and for nothing more at 95 */
    TRIPS_AT(in.fly_a = 110, SF3_FAST_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_b = -110, SF3_FAST_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_a = 100, SF3_HIGH_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_b = -109, SF3_HIGH_TICKS, REASON_FLY_SPEED);
    NEVER(in.fly_a = 99, SF3_LONG_TICKS - 1); /* longer is the rule below, added in S7 */
    NEVER((in.fly_a = 99, in.fly_b = -99), SF3_LONG_TICKS - 1);
    /* S7: held at 90 or more for 1 s (Q26, was 2 s), also when it dips below now and then */
    TRIPS_AT(in.fly_a = 90, 200, REASON_FLY_SPEED); /* the number itself, not its name */
    TRIPS_AT(in.fly_a = 90, SF3_LONG_TICKS, REASON_FLY_SPEED);
    TRIPS_AT(in.fly_b = -99, SF3_LONG_TICKS, REASON_FLY_SPEED);
    NEVER((in.fly_a = 89, in.fly_b = -89), 3000);
    fw_reason_t why = REASON_NONE;
    int n = 0;
    running();
    while (n < 3000 && why == REASON_NONE) { in.fly_a = n % 10 < 8 ? 92 : 85; why = step(); n++; }
    CHECK(why == REASON_FLY_SPEED && n > 300 && n < 350);
    running(); /* bursts of 0.5 s with as long between them are no runaway: a turn's bursts take a wheel to 70 and more */
    for (n = 0; n < 4000; n++) { in.fly_a = n % 200 < 100 ? 95 : 60; CHECK_EQ(step(), REASON_NONE); }
    TRIPS_AT(in.cmd_a = 3500, SF4_TICKS, REASON_FLY_CMD);
    TRIPS_AT(in.cmd_b = -3500, SF4_TICKS, REASON_FLY_CMD);
    NEVER((in.cmd_a = 3499, in.cmd_b = -3499), 3000);
}

static void test_drive(void)
{
    /* S7: the wheel has been turning like this for long. Reaching the speed at once without tilting the body is SF-21, below. */
    TRIPS_AT(in.drive = run.wheel_last = 41, SF5_FAST_TICKS, REASON_DRIVE_SPEED);
    TRIPS_AT(in.drive = run.wheel_last = -41, SF5_FAST_TICKS, REASON_DRIVE_SPEED);
    TRIPS_AT(in.drive = run.wheel_last = 40, SF5_HIGH_TICKS, REASON_DRIVE_SPEED); /* 40 is not "above 40", but above 25 */
    TRIPS_AT(in.drive = run.wheel_last = -26, SF5_HIGH_TICKS, REASON_DRIVE_SPEED);
    NEVER(in.drive = run.wheel_last = 25, 3000);
    TRIPS_AT(in.cmd_drive = 6000, SF5_CMD_TICKS, REASON_DRIVE_CMD);
    TRIPS_AT(in.cmd_drive = -6000, SF5_CMD_TICKS, REASON_DRIVE_CMD);
    NEVER(in.cmd_drive = 5999, 199); /* S11: longer is the clause below */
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

static void test_soft_start(void)
{
    fw_reason_t why = REASON_NONE;

    /* authority ramps over 0.25 s */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    CHECK_EQ(sf_run_authority_permille(&run), 0);
    CHECK(sf_run_opposed_bounded(&run));
    step(); CHECK_EQ(sf_run_authority_permille(&run), 20);
    steps(SOFT_RAMP_TICKS - 2, 0); CHECK_EQ(sf_run_authority_permille(&run), 980);
    step(); CHECK_EQ(sf_run_authority_permille(&run), 1000);

    /* the body answers by moving 0.35 deg: Running, and the held-start rule is over */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = 20; in.fly_b = -20; in.roll_cd = 300 + 34; CHECK_EQ(steps(10, 0), 0);
    CHECK_EQ(run.phase, SF_PHASE_STARTING);
    in.roll_cd = 300 + 35; CHECK_EQ(step(), REASON_NONE);
    CHECK_EQ(run.phase, SF_PHASE_RUNNING);
    CHECK(!sf_run_opposed_bounded(&run));
    in.fly_a = 40; in.fly_b = -40; CHECK_EQ(steps(50, 0), 0);

    /* Held by hands that give way (Q48; 2.0.1): the body has answered, and within the first 2.0 s a wheel reaches 60, three ticks in a row, with
       speed that the body's own motion does not account for. The wheels stand at the first tick: what they gain is counted from there. */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd); CHECK_EQ(step(), REASON_NONE);
    in.roll_cd = 300 + 35; in.fly_a = 59; in.fly_b = -59; CHECK_EQ(steps(100, 0), 0); CHECK_EQ(run.phase, SF_PHASE_RUNNING);
    in.fly_a = 60; CHECK_EQ(steps(5, &why), SF14_RUN_UP_TIMES); CHECK_EQ(why, REASON_HELD);
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd); CHECK_EQ(step(), REASON_NONE);      /* either wheel, either way */
    in.roll_cd = 300 + 35; in.fly_b = -60; CHECK_EQ(steps(5, &why), SF14_RUN_UP_TIMES); CHECK_EQ(why, REASON_HELD);
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd); CHECK_EQ(step(), REASON_NONE);      /* twice, once not, twice: no stop */
    in.roll_cd = 300 + 35; in.fly_a = 60; CHECK_EQ(steps(2, 0), 0); in.fly_a = 59; CHECK_EQ(steps(1, 0), 0); in.fly_a = 60; CHECK_EQ(steps(2, 0), 0);
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd); CHECK_EQ(step(), REASON_NONE);      /* half a second in, after a calm beginning */
    in.roll_cd = 300 + 35; in.fly_a = 20; in.fly_b = -20; CHECK_EQ(steps(100, 0), 0);
    in.fly_a = 60; in.fly_b = -60; CHECK_EQ(steps(5, &why), SF14_RUN_UP_TIMES); CHECK_EQ(why, REASON_HELD);
    /* A free start 0.75 deg off its balance point (2026-12-20: three such were stopped at 60): gravity pulls, the wheels' speed is what holds
       against it, and nothing is missing. The wheels pass 60 within the 2.0 s and it runs on. */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd); CHECK_EQ(step(), REASON_NONE);
    in.roll_cd = 300 - 75;
    for (int k = 1; k < SF14_RUN_UP_TICKS; k++) {
        const int each = 17 * k / 100; /* units: 0.75 deg x 68 /s2 / 0.75 deg/s per unit of A - B = 68 units of A - B a second, 0.34 a tick */
        in.fly_a = (int16_t)each; in.fly_b = (int16_t)-each;
        CHECK_EQ(step(), REASON_NONE);
    }
    CHECK(in.fly_a >= 65);
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);      /* after the 2.0 s it is SF-3's business: 60 is nothing to it */
    in.roll_cd = 300 + 35; in.fly_a = 20; in.fly_b = -20; CHECK_EQ(steps(SF14_RUN_UP_TICKS, 0), 0);
    in.fly_a = 60; in.fly_b = -60; CHECK_EQ(steps(3000, 0), 0);
    in.fly_a = 90; in.fly_b = -90; CHECK_EQ(steps(SF3_LONG_TICKS - 1, 0), 0);
    CHECK_EQ(steps(5, &why), 1); CHECK_EQ(why, REASON_FLY_SPEED);

    /* it answers by staying calm: opposed speed under 15 for 0.5 s */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = 14; in.fly_b = -15; /* opposed 14.5 */
    CHECK_EQ(steps(SOFT_CALM_TICKS - 1, 0), 0); CHECK_EQ(run.phase, SF_PHASE_STARTING);
    step(); CHECK_EQ(run.phase, SF_PHASE_RUNNING);

    /* held: opposed speed reaches 35 within the first second, roll has not moved */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = 35; in.fly_b = -34; CHECK_EQ(steps(20, 0), 0);            /* 34.5: not yet */
    in.fly_b = -35; CHECK_EQ(steps(5, &why), 1); CHECK_EQ(why, REASON_HELD);
    /* the same after the first second does not stop at once */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = 15; in.fly_b = -15; CHECK_EQ(steps(SF14_FAST_TICKS, 0), 0);
    in.fly_a = 40; in.fly_b = -40; CHECK_EQ(steps(10, 0), 0);

    /* held: no answer within 2.0 s (opposed speed at 15 or more, roll still) */
    calm(); sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.fly_a = 15; in.fly_b = -15;
    CHECK_EQ(steps(SF14_LIMIT_TICKS, 0), 0);            /* ticks 0 to 399: up to 1.995 s */
    CHECK_EQ(steps(1, &why), 1); CHECK_EQ(why, REASON_HELD); /* tick 400: 2.000 s */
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
    /* in the soft start it ends as a held start, and earlier: above 15 for three ticks with the pitch where it was */
    fw_reason_t why = REASON_NONE;
    int n;
    calm(); in.fly_a = 20; in.fly_b = -20; sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.drive = 15; CHECK_EQ(steps(8, 0), 0);
    in.drive = 16; CHECK_EQ(steps(5, &why), 3); CHECK_EQ(why, REASON_HELD);
    calm(); in.fly_a = 20; in.fly_b = -20; sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    for (n = 0; n < 8; n++) { in.drive = -16; in.pitch_cd += 60; in.turned_cd += 60; CHECK_EQ(step(), REASON_NONE); } /* it moves: no held start */
    /* S11: in the air the accelerometer does not feel the wheel, so the pitch runs away although nothing turns. The gyro knows */
    calm(); in.fly_a = 20; in.fly_b = -20; sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    for (n = 0, why = REASON_NONE; n < 8 && why == REASON_NONE; n++) { in.drive = -16; in.pitch_cd += 60; in.turned_cd = 49; why = step(); }
    CHECK(n == 3 && why == REASON_HELD);
    calm(); in.fly_a = 20; in.fly_b = -20; sf_run_begin(&run, in.roll_cd, in.pitch_cd);
    in.drive = -16; in.turned_cd = 600; CHECK_EQ(steps(5, &why), 3); /* and the pitch alone is enough, as before */
    /* and by the missing answer alone */
    calm(); in.fly_a = 20; in.fly_b = -20; sf_run_begin(&run, in.roll_cd, in.pitch_cd);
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
    test_soft_start();
    test_wheel_free();
    test_angle_diff();
    return t_done("sf_run");
}
