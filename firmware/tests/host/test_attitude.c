/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The attitude filter (CT-2 to CT-4) on made-up motions whose truth is known:
 * a body with roll, pitch and heading as functions of time, the gyro and the
 * accelerometer a chip in any of its mountings would give, and the drive
 * wheel's acceleration. The closed loop and the recordings are in tests/model.
 */
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "fw_math.h"
#include "modules.h"
#include "t.h"

#define RAD 0.017453292519943295
#define DT  0.005
#define M_PER_COUNT 0.0002

static const attitude_config_t SIM = {0, 1, 1, -1, (float)M_PER_COUNT, 0.0f, 0.0f, 0.0f};
static attitude_config_t mount;
static double bias[3]; /* counts, body axes */
static double noise_g, noise_a;
static uint32_t seed = 1;
static attitude_t at;
static int tick_no;
static bool lost; /* the sample of this tick does not arrive */

static double uniform(void)
{
    seed = seed * 1664525u + 1013904223u;
    return (double)seed / 4294967296.0;
}

static double normal(void)
{
    double s = 0;
    for (int i = 0; i < 12; i++) { s += uniform(); }
    return s - 6.0;
}

typedef struct { double r, p, dr, dp, dy, forward; int drive; } motion_t; /* deg, deg/s, m/s2, counts per tick */

/* What a chip mounted as "mount" says reads, from the body's motion (body axes x backward, y right, z up). */
static void sense(const motion_t *m, int16_t gyro[3], int16_t accel[3])
{
    double sr = sin(m->r * RAD), cr = cos(m->r * RAD), sp = sin(m->p * RAD), cp = cos(m->p * RAD);
    double w[3] = {m->dr * cp + m->dy * sp * cr, -m->dp + m->dy * sr, -m->dr * sp + m->dy * cp * cr};
    double f[3] = {sp * cr - cp * m->forward / 9.81, sr, cp * cr + sp * m->forward / 9.81};
    int k = 3 - mount.roll_axis - mount.pitch_axis;
    /* body axes as vectors of the chip */
    int x[3] = {0}, y[3] = {0}, z[3];
    x[mount.roll_axis] = mount.roll_sign;
    y[mount.pitch_axis] = -mount.pitch_sign;
    z[0] = x[1] * y[2] - x[2] * y[1]; z[1] = x[2] * y[0] - x[0] * y[2]; z[2] = x[0] * y[1] - x[1] * y[0];
    CHECK(z[k] == 1 || z[k] == -1);
    for (int i = 0; i < 3; i++) {
        gyro[i] = (int16_t)lround(x[i] * (w[0] * 16.4 + bias[0]) + y[i] * (w[1] * 16.4 + bias[1]) + z[i] * (w[2] * 16.4 + bias[2])
                                  + noise_g * normal());
        accel[i] = (int16_t)lround(16384.0 * (x[i] * f[0] + y[i] * f[1] + z[i] * f[2]) + noise_a * normal());
    }
}

static void step(const motion_t *m, bool motors_on)
{
    int16_t g[3], a[3];
    sense(m, g, a);
    attitude_update(g, a, (int16_t)m->drive, !lost, motors_on, &at);
    tick_no++;
}

static void rest(double r, double p, double seconds)
{
    const motion_t m = {r, p, 0, 0, 0, 0, 0};
    for (int i = 0; i < seconds / DT; i++) { step(&m, false); }
}

static void fresh(const attitude_config_t *c)
{
    mount = *c;
    attitude_configure(c);
    attitude_init();
}

static double off(double r, double p)
{
    double dp = fabs(at.pitch_deg - p);
    if (dp > 180) { dp = 360 - dp; }
    return fmax(fabs(at.roll_deg - r), dp);
}

/* CT-33 (2.9.3): the gyro's scale as calibrated, to the left and to the right apart: the direction it faces turns by so much more, or less;
   nothing else changes, and a start clears it. */
static void test_scale(void)
{
    const attitude_config_t c = {0, 1, 1, 1, (float)M_PER_COUNT, 0.0f, 0.0f, 0.0f};
    fresh(&c);
    CHECK(!attitude_scale_known());
    rest(0.0, 0.0, 1.5);
    motion_t m = {0, 0, 0, 0, 0, 0, 0};
    double h = at.heading_deg;
    for (int i = 0; i < 600; i++) { m.dy = 120; step(&m, true); }          /* a full turn to the left, as the gyro reads it */
    CHECK(fabs(at.heading_deg - h - 360) < 0.5);
    attitude_scale_set(80, -40);                                            /* 2 per cent more to the left, 1 per cent less to the right */
    CHECK(attitude_scale_known() && attitude_scale(0) == 80 && attitude_scale(1) == -40);
    h = at.heading_deg;
    for (int i = 0; i < 600; i++) { m.dy = 120; step(&m, true); }
    CHECK(fabs(at.heading_deg - h - 367.2) < 0.5 && fabs(at.turn_rate - 122.4) < 0.5);
    h = at.heading_deg;
    for (int i = 0; i < 600; i++) { m.dy = -120; step(&m, true); }
    CHECK(fabs(at.heading_deg - h + 356.4) < 0.5 && fabs(at.turn_rate + 118.8) < 0.5);
    CHECK(fabs(at.roll_deg) < 0.2 && fabs(at.pitch_deg) < 0.2);
    attitude_init();
    CHECK(!attitude_scale_known() && attitude_scale(0) == 0);
}

/* CT-2: the conventions, in every way a chip can be mounted along the body's axes. */
static void test_conventions(void)
{
    int mountings = 0;
    for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) for (int sa = -1; sa <= 1; sa += 2) for (int sb = -1; sb <= 1; sb += 2) {
        if (a == b) { continue; }
        const attitude_config_t c = {(uint8_t)a, (uint8_t)b, (int8_t)sa, (int8_t)sb, (float)M_PER_COUNT, 0.0f, 0.0f, 0.0f};
        mountings++;
        fresh(&c);
        rest(3.0, 1.0, 1.5);
        CHECK(off(3.0, 1.0) < 0.02 && at.settled);
        CHECK(at.roll_cd >= 298 && at.roll_cd <= 302 && at.pitch_cd >= 98 && at.pitch_cd <= 102);
        /* roll, pitch and heading grow with positive rates, and the raw rates carry the data pack's signs */
        motion_t m = {3, 1, 0, 0, 0, 0, 0};
        for (int i = 0; i < 100; i++) { m.dr = 10; m.r += 10 * DT; step(&m, true); }
        CHECK(off(8.0, 1.0) < 0.1 && at.rate_roll > 150 && fabs(at.roll_rate - 10) < 0.2);
        m.dr = 0;
        for (int i = 0; i < 100; i++) { m.dp = 10; m.p += 10 * DT; step(&m, true); }
        CHECK(off(8.0, 6.0) < 0.1 && at.rate_pitch > 150 && fabs(at.pitch_rate - 10) < 0.2);
        m.dp = 0;
        double h = at.heading_deg;
        for (int i = 0; i < 200; i++) { m.dy = 30; step(&m, true); }
        CHECK(fabs(at.heading_deg - h - 30) < 0.2 && at.rate_yaw > 450 && fabs(at.turn_rate - 30) < 0.2);
        /* turning about the vertical while leaning changes neither angle, whatever the body's gyros say */
        CHECK(off(8.0, 6.0) < 0.15 && fabs(at.roll_rate) < 0.2 && fabs(at.pitch_rate) < 0.2 && fabs(at.rate_pitch) > 60);
    }
    CHECK_EQ(mountings, 24);
    /* lying as it usually lies, on the other face, and on its sides */
    fresh(&SIM); rest(1.0, -95.0, 1.5); CHECK(off(1.0, -95.0) < 0.02);
    fresh(&SIM); rest(-2.0, 170.0, 1.5); CHECK(off(-2.0, 170.0) < 0.02);
    fresh(&SIM); rest(80.0, 0.0, 1.5); CHECK(off(80.0, 0.0) < 0.1);
    fresh(&SIM); rest(90.0, 0.0, 1.5); CHECK(at.roll_cd > 8900 && at.roll_cd <= 9000);
}

/* Picked up from lying to upright and put down again, and once right round through pitch 180. */
static void test_full_circle(void)
{
    fresh(&SIM);
    rest(0.0, -95.0, 2.0);
    motion_t m = {0, -95, 0, 0, 0, 0, 0};
    double worst = 0;
    for (int i = 0; i < 200; i++) { m.dp = 96; m.p += 96 * DT; step(&m, false); worst = fmax(worst, off(m.r, m.p)); }
    CHECK(off(0.0, 1.0) < 0.3);
    for (int i = 0; i < 720; i++) {
        m.dp = 100; m.p += 100 * DT;
        if (m.p > 180) { m.p -= 360; }
        step(&m, false);
        worst = fmax(worst, off(m.r, m.p));
        CHECK(at.pitch_cd >= -18000 && at.pitch_cd <= 18000 && abs(at.roll_cd) <= 9000);
    }
    CHECK(worst < 0.5);
}

/* CT-3: at rest within 0.1 deg of the accelerometer after 2 s, also after having been moved about. */
static void test_rest(void)
{
    noise_g = 2; noise_a = 30;
    bias[0] = 40; bias[1] = -35; bias[2] = 25;
    fresh(&SIM);
    rest(3.0, 1.0, 2.0);
    double worst = 0;
    const motion_t still = {3, 1, 0, 0, 0, 0, 0};
    for (int i = 0; i < 1000; i++) { step(&still, false); worst = fmax(worst, off(3, 1)); }
    CHECK(worst <= 0.1);
    /* half a second of shaking with 3 m/s2 that no encoder explains */
    motion_t shaken = {3, 1, 0, 0, 0, 0, 0};
    for (int i = 0; i < 100; i++) { shaken.forward = 3.0 * (i % 40 < 30 ? 1 : -1); step(&shaken, false); }
    rest(3.0, 1.0, 2.0);
    CHECK(off(3, 1) <= 0.1);
    noise_g = noise_a = 0; memset(bias, 0, sizeof bias);
}

/* CT-4: the bias is found while it lies still; the heading then stays within 2 deg a minute. */
static void test_drift(void)
{
    noise_g = 2; noise_a = 30;
    bias[0] = 12; bias[1] = -30; bias[2] = 41;
    fresh(&SIM);
    attitude_t before;
    rest(0.0, -95.0, 0.9);
    CHECK(!at.settled);
    rest(0.0, -95.0, 1.1);
    CHECK(at.settled);
    rest(0.0, -95.0, 6.0);
    before = at;
    rest(0.0, -95.0, 60.0);
    CHECK(fabs(at.heading_deg - before.heading_deg) <= 2.0);
    /* moved about all the time: never settled */
    fresh(&SIM);
    motion_t m = {0, -95, 0, 0, 0, 0, 0};
    for (int i = 0; i < 2000; i++) { m.dp = 40 * cos(i * 0.02); m.p += m.dp * DT; step(&m, false); }
    CHECK(!at.settled);
    /* turned slowly and evenly: the bias must not swallow a motion the accelerometer sees */
    fresh(&SIM);
    m = (motion_t){0, -95, 0, 2.0, 0, 0, 0};
    for (int i = 0; i < 1000; i++) { m.p += m.dp * DT; step(&m, false); }
    CHECK(!at.settled);
    /* running: a pitch bias that changes by 10 counts is found again, and costs little meanwhile */
    memset(bias, 0, sizeof bias);
    fresh(&SIM);
    rest(3.0, 1.0, 3.0);
    bias[1] = 10;
    double worst = 0;
    const motion_t still = {3, 1, 0, 0, 0, 0, 0};
    for (int i = 0; i < 200 * 120; i++) { step(&still, true); worst = fmax(worst, off(3, 1)); }
    CHECK(worst < 3.2 && off(3, 1) < 0.15);
    noise_g = noise_a = 0; memset(bias, 0, sizeof bias);
}

/*
 * S7: while the floor holds the body the drive wheel still rolls to and fro and takes the heading along a little. The
 * heading's bias is what is left when nothing rolls: found although it has moved by 0.3 counts since the rest, and not
 * mixed up with the arc. Returns the heading's error after two minutes, deg.
 */
static double held_drift(double arc, double moved, double creep)
{
    memset(bias, 0, sizeof bias);
    noise_g = 1; noise_a = 30;  /* motors off it is quiet */
    fresh(&SIM);
    rest(3.0, 1.0, 5.0);
    noise_g = 8;
    bias[2] = moved;
    double heading = 0, h0 = at.heading_deg;
    motion_t m = {3, 1, 0, 0, 0, 0, 0};
    for (int i = 0; i < 200 * 120; i++) {
        m.drive = (int)lround(2.0 * sin(i * 0.023) + 1.5 * sin(i * 0.0071)); /* seconds of up to 300 counts one way */
        m.dy = arc * m.drive / DT + creep;
        heading += m.dy * DT;
        attitude_heading_held(true);
        step(&m, true);
    }
    noise_g = noise_a = 0;
    memset(bias, 0, sizeof bias);
    return fabs(at.heading_deg - h0 - heading);
}

static void test_held_heading(void)
{
    CHECK(held_drift(0.0, 0.0, 0.0) < 0.6);
    CHECK(held_drift(-0.0012, 0.0, 0.0) < 0.6);  /* the data pack's arc */
    CHECK(held_drift(0.0012, 0.0, 0.0) < 0.6);
    CHECK(held_drift(-0.0012, 0.3, 0.0) < 1.6);  /* 2.2 deg if nothing were learned; the first minute costs most */
    CHECK(held_drift(0.0, 0.0, 0.1) < 4.0);      /* a body that creeps round, 12 deg in all: at most 0.03 deg/s is taken for bias */
    CHECK(held_drift(0.0, 0.0, 0.2) < 2.0);      /* faster than 0.12 deg/s: hardly any of 24 deg */
}

/*
 * S11: the sensor warms up and its bias moves, far more than the 0.03 deg/s above. Its own thermometer says so (raw, 340 a degree).
 * Ten minutes on the floor that holds the body: `drift` deg/s in the end with the time constant of the soak, `late`: it lags behind
 * the temperature; `rise` degrees of warming as told; `creep`: what the body really does. Returns the heading's error, deg.
 */
enum { TOLD, SILENT, GARBAGE };
static double warm_drift(double drift, bool late, double rise, int thermometer, double creep)
{
    memset(bias, 0, sizeof bias);
    noise_g = 1; noise_a = 30;
    fresh(&SIM);
    for (int i = 0; i < 1000; i++) { attitude_temperature(thermometer == SILENT ? 0 : -3900); rest(3.0, 1.0, DT); } /* 25 degrees */
    noise_g = 8;
    const double h0 = at.heading_deg;
    double heading = 0;
    motion_t m = {3, 1, 0, 0, 0, 0, 0};
    for (int i = 0; i < 200 * 600; i++) {
        const double x = 1.0 - exp(-i * DT / 300.0);
        bias[2] = 16.4 * drift * (late ? x * x : x);
        attitude_temperature((int16_t)(thermometer == TOLD ? lround(-3900 + 340.0 * rise * x + 10 * normal())
                                       : thermometer == SILENT ? 0 : (i % 2 == 0 ? 32767 : -32768)));
        m.drive = (int)lround(2.0 * sin(i * 0.023) + 1.5 * sin(i * 0.0071));
        m.dy = -0.0012 * m.drive / DT + creep;
        heading += m.dy * DT;
        attitude_heading_held(true);
        step(&m, true);
    }
    noise_g = noise_a = 0;
    memset(bias, 0, sizeof bias);
    return fabs(at.heading_deg - h0 - heading);
}

static void test_warm_gyro(void)
{
    const double followed[] = {warm_drift(1.5, false, 10, TOLD, 0), warm_drift(-1.5, false, 10, TOLD, 0), warm_drift(1.5, true, 10, TOLD, 0),
                               warm_drift(-0.4, false, 5, TOLD, 0)};
    for (int i = 0; i < 4; i++) { /* ten minutes; 590 deg and more if nothing were learned */
        CHECK(followed[i] < 10.0);
        if (followed[i] >= 10.0) { printf("  warm gyro %d: the heading moved by %.1f deg in ten minutes\n", i, followed[i]); }
    }
    CHECK(warm_drift(0.0, false, 10, TOLD, 0) < 5.0);      /* it gets warm and nothing drifts */
    /* no thermometer, or a broken one: never more than 0.03 deg/s is learned, as before. A body that creeps is seen to. */
    CHECK(warm_drift(0.0, false, 0, SILENT, 0.1) < 20.0);   /* 60 deg in all */
    CHECK(warm_drift(0.0, false, 0, TOLD, 0.1) < 20.0);
    CHECK(warm_drift(0.0, false, 0, GARBAGE, 0.1) < 20.0);
}

/* S25: the accelerometer's upright is 2.2 deg left and 0.5 deg behind the gyro's. Turning on the spot must not look like a lean, and does without the correction. */
static double turning_on_the_spot(float roll, float pitch)
{
    const attitude_config_t c = {0, 1, 1, -1, (float)M_PER_COUNT, 0.0f, roll, pitch};
    fresh(&c);
    double worst = 0;
    const double r = 2.2 * RAD, p = -0.5 * RAD; /* the gyro's axes in the accelerometer's body */
    for (int i = 0; i < 600; i++) {
        motion_t m = {0, 0, 0, 0, i < 300 ? 0.0 : 90.0, 0, 0};
        int16_t g[3], a[3];
        sense(&m, g, a);
        /* mounted as SIM the sensor's axes are the body's; the gyro's own stand r and p askew to them */
        const double x = g[0], y = g[1], z = g[2];
        g[0] = (int16_t)lround(x - p * z);
        g[1] = (int16_t)lround(y - r * z);
        g[2] = (int16_t)lround(z + p * x + r * y);
        attitude_update(g, a, 0, true, true, &at);
        worst = fmax(worst, off(0, 0));
    }
    return worst;
}

static void test_misfit(void)
{
    const double with = turning_on_the_spot((float)(2.2 * RAD), (float)(-0.5 * RAD)), without = turning_on_the_spot(0.0f, 0.0f);
    if (with >= 0.1 || without <= 1.0) { printf("  misfit: worst %.2f deg with the correction, %.2f without\n", with, without); }
    CHECK(with < 0.1 && without > 1.0);
}

/* S7: the sensor sits 0.2 m up and swings with the body. Rocking sideways at 1.2 Hz must not pull the roll along. */
static double rocking(float height)
{
    const attitude_config_t high = {0, 1, 1, -1, (float)M_PER_COUNT, height, 0.0f, 0.0f};
    fresh(&high);
    rest(3.0, 1.0, 2.0);
    double worst = 0;
    motion_t m = {3, 1, 0, 0, 0, 0, 0};
    for (int i = 1; i < 4000; i++) {
        const double w = 6.283 * 1.2, t = i * DT;
        int16_t g[3], a[3];
        m.r = 3 + 3 * sin(w * t);
        m.dr = 3 * w * cos(w * t);
        sense(&m, g, a);
        a[1] = (int16_t)(a[1] + lround(16384.0 * 0.2 * 3 * RAD * w * w * sin(w * t) / 9.81)); /* it feels its own swing */
        attitude_update(g, a, 0, true, true, &at);
        if (i > 1000) { worst = fmax(worst, off(m.r, m.p)); }
    }
    return worst;
}

/*
 * S9: a body that sways in a circle, sideways and front to back, without ever turning: the turn about the vertical adds up (a cone,
 * 0.12 deg each time round here), the heading does not move.
 */
static void test_circling(void)
{
    fresh(&SIM);
    rest(4.5, 1.0, 2.0);
    const double h0 = at.heading_deg;
    double worst = 0;
    motion_t m = {4.5, 1, 0, 0, 0, 0, 0};
    for (int i = 1; i <= 12000; i++) {
        const double w = 2 * 3.14159265358979, t = i * DT;
        m.r = 3 + 1.5 * cos(w * t);
        m.p = 1 + 1.5 * sin(w * t);
        m.dr = -1.5 * w * sin(w * (t - DT / 2)); /* what a gyro tells of this step */
        m.dp = 1.5 * w * cos(w * (t - DT / 2));
        step(&m, true);
        worst = fmax(worst, fabs(at.heading_deg - h0));
    }
    if (worst >= 0.5) { printf("  a minute of circling: the heading moved by %.2f deg\n", worst); }
    CHECK(worst < 0.5);
}

static void test_swing(void)
{
    CHECK(rocking(0.2f) < 0.12);
    CHECK(rocking(0.0f) > 0.3); /* without knowing the height: the case exists */
}

/* CT-3: the drive wheel to 12 and back along CT-9's ramp, and harder; encoder in whole counts. */
static double drive_error(double ramp, double scale)
{
    fresh(&SIM);
    rest(3.0, 1.0, 2.0);
    motion_t m = {3, 1, 0, 0, 0, 0, 0};
    double v = 0, rest_of_count = 0, worst = 0;
    for (int i = 0; i < 1600; i++) {
        double target = i < 600 ? 12 : 0, dv = fmax(-ramp * DT, fmin(ramp * DT, target - v));
        v += dv;
        m.forward = dv / DT / DT * M_PER_COUNT * scale;
        rest_of_count += v;
        m.drive = (int)lround(rest_of_count);
        rest_of_count -= m.drive;
        step(&m, true);
        worst = fmax(worst, off(3, 1));
    }
    return worst;
}

static void test_driving(void)
{
    CHECK(drive_error(24, 1.0) <= 0.1);
    CHECK(drive_error(200, 1.0) <= 0.1);   /* the wheel jerking under the body */
    CHECK(drive_error(24, 1.4) <= 0.3);    /* the wheel's size 40 % wrong (O5) */
    CHECK(drive_error(24, 0.6) <= 0.3);
    /* bumps beyond 1.3 g or near free fall are no "up" */
    fresh(&SIM);
    rest(3.0, 1.0, 2.0);
    const int16_t g[3] = {0, 0, 0}, hit[3] = {20000, 9000, 16000}, fall[3] = {1500, -900, 800};
    for (int i = 0; i < 20; i++) { attitude_update(g, i < 10 ? hit : fall, 0, true, true, &at); }
    CHECK(off(3, 1) < 0.02);
}

/* The first sample gives a sane answer at once; without any there is none. Missed samples: the next test. */
static void test_samples(void)
{
    const int16_t g[3] = {500, 500, 500}, a0[3] = {0, 0, 0};
    fresh(&SIM);
    attitude_update(g, a0, 0, false, false, &at);
    CHECK(!at.settled && at.roll_cd == 0);
    rest(3.0, 1.0, 2.0);
    attitude_t before = at;
    for (int i = 0; i < 10; i++) { attitude_update(g, a0, 0, false, true, &at); } /* at rest, so nothing to go on with */
    CHECK(at.roll_cd == before.roll_cd && at.pitch_cd == before.pitch_cd && at.heading_cd == before.heading_cd);
    fresh(&SIM);
    attitude_update(g, a0, 0, true, false, &at); /* all zero: no direction at all */
    CHECK(at.roll_deg == at.roll_deg && at.pitch_deg == at.pitch_deg);
}

/*
 * S7 (REVIEW-S6, C3): a body that turns while samples are missing has turned. Rocking as the standing robot does, only
 * harder, and turning on the spot. `skip` of every `every` samples are missing. Returns the worst error of roll and pitch.
 */
static double gap_error(int every, int skip, double *heading_error)
{
    fresh(&SIM);
    rest(3.0, 1.0, 2.0);
    const double h0 = at.heading_deg;
    double worst = 0, heading = 0;
    motion_t m = {3, 1, 0, 0, 0, 0, 0};
    for (int i = 0; i < 2000; i++) {
        const double t = i * DT, w1 = 6.283 * 1.3, w2 = 6.283 * 2.1;
        m.r = 3 + 4 * sin(w1 * t);
        m.p = 1 + 5 * sin(w2 * t);
        m.dr = 4 * w1 * cos(w1 * t);
        m.dp = 5 * w2 * cos(w2 * t);
        m.dy = 30 * sin(0.7 * t);
        heading += m.dy * DT;
        lost = i % every >= every - skip;
        step(&m, true);
        worst = fmax(worst, off(m.r, m.p));
    }
    lost = false;
    *heading_error = fabs(at.heading_deg - h0 - heading);
    return worst;
}

static void test_gaps(void)
{
    double h, whole = gap_error(1, 0, &h);
    CHECK(whole < 0.5 && h < 0.5);
    CHECK(gap_error(2, 1, &h) < whole + 0.15 && h < 0.5);
    CHECK(gap_error(4, 3, &h) < whole + 0.7 && h < 0.5); /* during the gap it can only guess; nothing of it stays */
    CHECK(off(3 + 4 * sin(6.283 * 1.3 * 9.995), 1 + 5 * sin(6.283 * 2.1 * 9.995)) < 0.9);
    /* three ticks, then no more: whoever falls silent is not followed for ever */
    fresh(&SIM);
    rest(3.0, 1.0, 2.0);
    motion_t m = {3, 1, 0, 0, 0, 0, 0};
    m.dr = 100;
    step(&m, true); /* 0.5 deg */
    lost = true;
    for (int i = 0; i < 50; i++) { step(&m, true); }
    lost = false;
    CHECK(fabs(at.roll_deg - 5.0) < 0.05);
}

/* core/fw_math.h against the PC's library. */
/* CT-71 (3.9.1, set 11): a knock and a thermometer that stands. Felt in free flight, three samples of four beyond 1.7 g are a knock: the zero is lost
   until the owner's fix or a rest; in the hands, under another set or for one sample it is none. A thermometer that gives the same reading 2,000 times
   in a row is stuck: the zero is trusted less, and it is said. Note 38 carries the largest acceleration since the last one, in 0.01 g. */
static void test_knock(void)
{
    const motion_t still = {0, 0, 0, 0, 0, 0, 0}, jolt = {0, 0, 0, 0, 0, 15.0, 0};
    int16_t peak, stood;
    fresh(&SIM);
    for (int i = 0; i < 400; i++) { attitude_temperature((int16_t)(-3900 + i % 3)); rest(0, 0, DT); }
    attitude_forward_eleven(true, true);
    for (int i = 0; i < 200; i++) { attitude_temperature((int16_t)(-3900 + i % 3)); step(&still, true); }
    CHECK_EQ(attitude_zero_lost(), 0); CHECK(!attitude_knocked());
    attitude_felt(false, &peak, &stood); CHECK(peak >= 95 && peak <= 105); CHECK(stood <= 1);
    step(&jolt, true); step(&still, true); step(&still, true); step(&still, true);       /* one sample: none */
    CHECK_EQ(attitude_zero_lost(), 0);
    attitude_felt(false, &peak, &stood); CHECK(peak >= 175 && peak <= 190);            /* 1 g up and 1.53 g forward: 1.83 g */
    attitude_felt(false, &peak, &stood); CHECK(peak == 0);                                /* told once */
    attitude_forward_eleven(true, false);                                                /* in the hands: none */
    for (int i = 0; i < 4; i++) { step(&jolt, true); }
    CHECK_EQ(attitude_zero_lost(), 0);
    attitude_forward_eleven(true, true);
    step(&jolt, true); step(&jolt, true); step(&still, true); step(&jolt, true);         /* three of four, in free flight */
    CHECK_EQ(attitude_zero_lost(), 1); CHECK(attitude_knocked()); CHECK(attitude_zero_unsure() >= 999.0f);
    attitude_forward_eleven(false, true);                                                /* another set has no such rule */
    CHECK_EQ(attitude_zero_lost(), 0);
    attitude_forward_eleven(true, true);
    CHECK_EQ(attitude_zero_lost(), 1);
    attitude_zero_forgiven();                                                            /* the owner's fix */
    CHECK_EQ(attitude_zero_lost(), 0); CHECK(!attitude_knocked()); CHECK(attitude_zero_unsure() < 1.0f);
    for (int i = 0; i < 1999; i++) { attitude_temperature(-3900); }                      /* the thermometer stands */
    CHECK_EQ(attitude_zero_lost(), 0);
    attitude_temperature(-3900); attitude_temperature(-3900);
    CHECK_EQ(attitude_zero_lost(), 2); CHECK(attitude_zero_unsure() >= 0.25f);
    attitude_felt(false, &peak, &stood); CHECK(stood >= 2000);
    attitude_temperature(-3899);                                                         /* it moves again */
    CHECK_EQ(attitude_zero_lost(), 0);
}

static void test_math(void)
{
    double worst_angle = 0.0, worst_asin = 0.0;
    for (int i = -20000; i <= 20000; i++) {
        double t = i * 3.14159265 / 20000.0, size = pow(10.0, i % 7);
        float y = (float)(size * sin(t)), x = (float)(size * cos(t)), s = (float)(i / 20000.0);
        worst_angle = fmax(worst_angle, fabs((double)fw_atan2(y, x) - atan2((double)y, (double)x)));
        worst_asin = fmax(worst_asin, fabs((double)fw_asin(s) - asin((double)s)));
        CHECK(fw_round(0.5f * (float)i) == (int32_t)lround(0.5 * i));
    }
    CHECK(worst_angle < 1e-6 && worst_asin < 1e-6);
    CHECK(fw_atan2(0.0f, 0.0f) == 0.0f && fw_asin(1.0000001f) > 1.5707f && fw_asin(-1.0000001f) < -1.5707f);
    /* 2.5.0: sine and cosine of a heading, in deg, over twenty turns either way (the place is counted with them) */
    double worst_sine = 0.0;
    for (int i = -72000; i <= 72000; i++) {
        const float deg = 0.1f * (float)i;
        float sine, cosine;
        fw_sincos(deg, &sine, &cosine);
        worst_sine = fmax(worst_sine, fmax(fabs((double)sine - sin((double)deg * 3.14159265358979 / 180.0)), fabs((double)cosine - cos((double)deg * 3.14159265358979 / 180.0))));
    }
    CHECK(worst_sine < 2e-5); /* the float of the angle itself is most of that, twenty turns out */
}

int main(void)
{
    test_math();
    test_conventions();
    test_scale();
    test_full_circle();
    test_rest();
    test_drift();
    test_held_heading();
    test_warm_gyro();
    test_circling();
    test_swing();
    test_misfit();
    test_driving();
    test_samples();
    test_gaps();
    test_knock();
    return t_done("attitude");
}
