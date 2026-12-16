/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Roll, pitch and heading from raw gyro and accelerometer (CT-2 to CT-4, HW-6).
 * Design and figures: docs/firmware/CONTROL.md, "Attitude".
 *
 * The state is one vector: "up", seen from the body. The gyro turns it, the
 * accelerometer pulls it slowly towards what it feels, and the angles are read
 * off it. A vector has no singular pose, so the filter works the same lying
 * down as upright; only the two angles taken from it are delicate there.
 *
 * Body axes: x backward, y right, z up, right-handed. With roll r (positive =
 * leaning left) and pitch p (positive = leaning forward) up reads
 * (sin p cos r, sin r, cos p cos r).
 *
 * The drive wheel's acceleration would tilt the accelerometer's "up" by several
 * degrees. It is known from the wheel's encoder and taken out. What is added to
 * the state over any time is then proportional to the change of wheel speed,
 * so the encoder's coarse steps cancel instead of piling up.
 */
#include "fw_math.h"
#include <string.h>

#include "modules.h"

#define DT_S            0.005f
#define G               9.81f
#define DEG             57.2957795f
#define RAD_PER_COUNT   (1.0f / (GYRO_COUNTS_PER_DEG_S * DEG))
#define G_PER_COUNT     (1.0f / 16384.0f)  /* +-2 g */

/* Pull of the accelerometer, 1/s: its error fades with the time constant 1 / PULL. */
#define PULL_RUNNING    0.2f   /* 5 s: little of what the drive wheel does gets in, and still ahead of the gyro's drift */
#define PULL_IDLE       1.0f
#define PULL_QUIET      3.0f   /* motors off and nothing moves: CT-3, 0.1 deg after 2 s */
#define BIAS_RUNNING    0.01f  /* 1/s2: roll and pitch bias tracked while running; critically damped with PULL_RUNNING */
#define FORCE_LO        0.49f  /* squared specific force, g2: outside 0.7 to 1.3 g it says nothing about "up" */
#define FORCE_HI        1.69f

/* Stillness, judged over one second at a time (CT-4). */
#define BLOCK           200
#define STILL_SPREAD    30.0f  /* standard deviation of each gyro axis, counts */
#define STILL_DRIFT     8.0f   /* between the two halves of the second, counts */
#define STILL_TILT      0.01f  /* "up" must not have moved by more than this (0.6 deg) between the halves */
#define BIAS_MAX        410.0f /* 25 deg/s: more than the sensor's datasheet allows is motion, not bias */
#define BLOCKS_AVERAGED 8
/* The heading's bias while running: only in seconds in which the floor holds the body, and never by much, so that a
   body that really creeps round is still seen to. */
#define HELD_RATE       2.0f   /* counts, 0.12 deg/s: more is motion */
#define HELD_COUNTS     30     /* of the drive wheel in that second: rolling takes the heading along a little */
#define HELD_SHIFT      0.5f   /* counts, 0.03 deg/s: at most this far from what was measured at rest */
#define HELD_AVERAGED   30
#define QUIET_COUNTS    60.0f
#define QUIET_TICKS     50
#define MISSED_MOST     3      /* ticks turned by the last rate; from the fourth on nobody knows (SF-8 stops a run there) */
#define ROLLING_TICKS   100    /* the wheel turned within the last half second, motors on or not */

static attitude_config_t cfg = {0, 1, 1, -1, 0.0002f}; /* the simulation's sensor; the robot's comes from board_config.h */

static struct {
    bool  have, settled;
    float up[3];
    float bias[3];            /* counts, body axes */
    float heading;            /* deg */
    float rate[3];            /* counts, body axes, bias-corrected; kept over a missing sample */
    int   missed;             /* ticks since the last sample that were turned by its rate */
    int16_t last_drive;
    int   quiet, rolling;
    /* the second being judged */
    int   n;
    float sum[2][3], square[3], accel[2][3];
    int   blocks;
    /* the same while running */
    bool  held;
    int   held_n, held_blocks, held_counts;
    float held_sum, held_shift;
} a;

void attitude_configure(const attitude_config_t *c) { cfg = *c; }

void attitude_init(void) { memset(&a, 0, sizeof a); }

static void normalise(float v[3])
{
    float n = sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
    if (n < 1e-6f) { return; }
    for (int i = 0; i < 3; i++) { v[i] /= n; }
}

void attitude_heading_held(bool held) { a.held = held; }

static void watch_heading(float rate, int16_t drive)
{
    if (!a.held) { a.held_n = 0; }
    if (a.held_n == 0) { a.held_sum = 0.0f; a.held_counts = 0; }
    if (!a.held) { return; }
    a.held_sum += rate;
    a.held_counts += drive;
    if (++a.held_n < BLOCK) { return; }
    a.held_n = 0;
    float mean = a.held_sum / (float)BLOCK;
    if (fabsf(mean) > HELD_RATE || a.held_counts > HELD_COUNTS || a.held_counts < -HELD_COUNTS) { return; }
    if (a.held_blocks < HELD_AVERAGED) { a.held_blocks++; }
    float shift = a.held_shift + mean / (float)a.held_blocks;
    shift = shift > HELD_SHIFT ? HELD_SHIFT : shift < -HELD_SHIFT ? -HELD_SHIFT : shift;
    a.bias[2] += shift - a.held_shift;
    a.held_shift = shift;
}

/* Sensor axes to body axes. Two axes are told (board_config.h); the third follows, because both frames are right-handed. */
static void to_body(const int16_t s[3], float b[3])
{
    uint8_t third = (uint8_t)(3u - cfg.roll_axis - cfg.pitch_axis);
    bool even = (cfg.roll_axis + 1u) % 3u == cfg.pitch_axis;
    int sign = -cfg.roll_sign * cfg.pitch_sign * (even ? 1 : -1);
    b[0] = (float)(cfg.roll_sign * s[cfg.roll_axis]);
    b[1] = (float)(-cfg.pitch_sign * s[cfg.pitch_axis]);
    b[2] = (float)(sign * s[third]);
}

static void block_reset(void)
{
    a.n = 0;
    memset(a.sum, 0, sizeof a.sum);
    memset(a.square, 0, sizeof a.square);
    memset(a.accel, 0, sizeof a.accel);
}

/* One second of samples with the motors off: if nothing moved, its mean rate is the gyro's bias. */
static void watch_stillness(const float gyro[3], const float force[3])
{
    int half = a.n < BLOCK / 2 ? 0 : 1;
    for (int i = 0; i < 3; i++) {
        float d = gyro[i] - a.bias[i];
        a.sum[half][i] += d;
        a.square[i] += d * d;
        a.accel[half][i] += force[i];
    }
    if (++a.n < BLOCK) { return; }

    bool still = true;
    float mean[3], up[3];
    for (int i = 0; i < 3; i++) {
        mean[i] = (a.sum[0][i] + a.sum[1][i]) / (float)BLOCK;
        float variance = a.square[i] / (float)BLOCK - mean[i] * mean[i];
        float drift = (a.sum[1][i] - a.sum[0][i]) / (float)(BLOCK / 2);
        float tilt = (a.accel[1][i] - a.accel[0][i]) / (float)(BLOCK / 2);
        still = still && variance < STILL_SPREAD * STILL_SPREAD && fabsf(drift) < STILL_DRIFT && fabsf(tilt) < STILL_TILT
             && fabsf(a.bias[i] + mean[i]) < BIAS_MAX;
        up[i] = a.accel[0][i] + a.accel[1][i];
    }
    block_reset();
    if (!still) {
        a.blocks = 0;
        return;
    }
    /* Held upright by hand it may also be turning slowly, so later seconds only share in the average. */
    if (a.blocks < BLOCKS_AVERAGED) { a.blocks++; }
    float share = a.settled && a.blocks == 1 ? 0.25f : 1.0f / (float)a.blocks;
    for (int i = 0; i < 3; i++) { a.bias[i] += share * mean[i]; }
    if (!a.settled) {
        a.settled = true;
        normalise(up);
        memcpy(a.up, up, sizeof a.up);
    }
}

/* Turn "up" by an angle (rad, body axes): up += up x w, with the second-order term, then back to length 1. */
static void turn_up(const float w[3])
{
    const float *u = a.up;
    const float d[3] = {u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]};
    const float dd[3] = {d[1] * w[2] - d[2] * w[1], d[2] * w[0] - d[0] * w[2], d[0] * w[1] - d[1] * w[0]};
    for (int i = 0; i < 3; i++) { a.up[i] += d[i] + 0.5f * dd[i]; }
    normalise(a.up);
}

/* The gyro's part of a turn: rates in counts, for this many ticks. */
static void turn_by_rates(const float rate[3], float ticks)
{
    float w[3], turn = 0.0f;
    for (int i = 0; i < 3; i++) {
        turn += rate[i] * a.up[i];
        w[i] = rate[i] * RAD_PER_COUNT * DT_S * ticks;
    }
    a.heading += turn * ticks * (DT_S / GYRO_COUNTS_PER_DEG_S);
    turn_up(w);
}

void attitude_update(const int16_t gyro[3], const int16_t accel[3], int16_t enc_drive, bool sample_new, bool motors_on, attitude_t *out)
{
    if (sample_new) {
        float raw[3], force[3], felt, w[3];
        to_body(gyro, raw);
        to_body(accel, force);
        for (int i = 0; i < 3; i++) { force[i] *= G_PER_COUNT; }
        felt = force[0] * force[0] + force[1] * force[1] + force[2] * force[2];
        if (!a.have) {
            a.have = true;
            memcpy(a.up, force, sizeof a.up);
            normalise(a.up);
            a.last_drive = enc_drive;
        }

        /* What the accelerometer would feel without the drive wheel's push. Forward is level and towards -x. One count a
           tick more is 0.8 g for that one tick: wrong now, right on average, so nothing below may cut it off. */
        float push = (float)(enc_drive - a.last_drive) * cfg.metres_per_count / (DT_S * DT_S * G);
        force[0] += push * a.up[2];
        force[2] -= push * a.up[0];

        if (motors_on) {
            if (a.blocks > 0) { a.held_blocks = a.blocks; a.held_shift = 0.0f; } /* the run begins */
            block_reset();
            a.blocks = 0;
            watch_heading(raw[2] - a.bias[2], enc_drive);
        } else {
            a.held = false;
            watch_stillness(raw, force);
        }

        /* Over missed ticks the body was turned by the rate before them. Its way to the new rate was rather a straight line:
           add the other half. */
        if (a.missed > 0) {
            float more[3];
            for (int i = 0; i < 3; i++) { more[i] = raw[i] - a.bias[i] - a.rate[i]; }
            turn_by_rates(more, 0.5f * (float)a.missed);
            a.missed = 0;
        }

        bool calm = true;
        for (int i = 0; i < 3; i++) {
            a.rate[i] = raw[i] - a.bias[i];
            calm = calm && fabsf(a.rate[i]) < QUIET_COUNTS;
        }
        if (!calm || motors_on) { a.quiet = 0; }
        else if (a.quiet < QUIET_TICKS) { a.quiet++; }

        /* Turn "up" by the rates, plus the pull towards the measured force. */
        if (motors_on || enc_drive != 0) { a.rolling = ROLLING_TICKS; }
        else if (a.rolling > 0) { a.rolling--; }
        float pull = a.rolling > 0 ? PULL_RUNNING : a.quiet >= QUIET_TICKS ? PULL_QUIET : PULL_IDLE;
        if (felt < FORCE_LO || felt > FORCE_HI) { pull = 0.0f; }
        const float *u = a.up;
        const float err[3] = {force[1] * u[2] - force[2] * u[1], force[2] * u[0] - force[0] * u[2],
                              force[0] * u[1] - force[1] * u[0]};
        for (int i = 0; i < 3; i++) {
            if (motors_on && pull > 0.0f) { a.bias[i] -= BIAS_RUNNING * DT_S / RAD_PER_COUNT * err[i]; }
            w[i] = (a.rate[i] * RAD_PER_COUNT + pull * err[i]) * DT_S;
        }
        a.heading += (a.rate[0] * u[0] + a.rate[1] * u[1] + a.rate[2] * u[2]) * (DT_S / GYRO_COUNTS_PER_DEG_S);
        turn_up(w);
    } else if (a.have && a.missed < MISSED_MOST) {
        a.missed++;
        turn_by_rates(a.rate, 1.0f);
    }
    a.last_drive = enc_drive;

    const float *u = a.up;
    float y = u[1] > 1.0f ? 1.0f : u[1] < -1.0f ? -1.0f : u[1];
    out->roll_deg = fw_asin(y) * DEG;
    out->pitch_deg = fw_atan2(u[0], u[2]) * DEG;
    out->heading_deg = a.heading;
    out->roll_cd = fw_round(out->roll_deg * 100.0f);
    out->pitch_cd = fw_round(out->pitch_deg * 100.0f);
    out->heading_cd = fw_round(a.heading * 100.0f);
    out->rate_roll = a.rate[0];
    out->rate_pitch = -a.rate[1];
    out->rate_yaw = a.rate[2];
    /* How fast the angles themselves change: a body that turns while it leans shows part of the turn in the other two
       axes. Near upright only (the control law's range): the division by cos(roll) is replaced by its series. */
    float turn = a.rate[0] * u[0] + a.rate[1] * u[1] + a.rate[2] * u[2];
    float yy = y * y;
    out->roll_rate = (a.rate[0] * u[2] - a.rate[2] * u[0]) * (1.0f + 0.5f * yy) / GYRO_COUNTS_PER_DEG_S;
    out->pitch_rate = (turn * y - a.rate[1]) * (1.0f + yy) / GYRO_COUNTS_PER_DEG_S;
    out->turn_rate = turn / GYRO_COUNTS_PER_DEG_S;
    out->settled = a.settled;
}
