/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * A STAND-IN for the attitude filter (work plan T5), so that the whole tick can
 * be linked and run on the PC. It is not firmware: a plain complementary
 * filter, with the axis convention of the simulation (sensor x, y, z = roll,
 * pitch, yaw rates; at rest the accelerometer reads 1 g as
 * (sin p cos r, sin r, cos p cos r)). T5 replaces it.
 */
#include <math.h>
#include <string.h>

#include "modules.h"

#define GYRO_PER_DEG_S 16.4f
#define DT_S           0.005f
#define ACCEL_SHARE    0.005f
#define RAD_TO_DEG     57.2957795f

static struct {
    bool  have;
    float roll, pitch, heading;
    float bias[3];
    int   n_still;
    bool  settled;
} a;

void attitude_init(void) { memset(&a, 0, sizeof a); }

static float wrap180(float d)
{
    while (d > 180.0f) { d -= 360.0f; }
    while (d < -180.0f) { d += 360.0f; }
    return d;
}

void attitude_update(const int16_t gyro[3], const int16_t accel[3], bool sample_new, bool motors_on, attitude_t *out)
{
    if (sample_new) {
        float ax = accel[0], ay = accel[1], az = accel[2];
        float acc_roll = atan2f(ay, sqrtf(ax * ax + az * az)) * RAD_TO_DEG;
        float acc_pitch = atan2f(ax, az) * RAD_TO_DEG;
        bool still = !motors_on && fabsf(gyro[0] - a.bias[0]) < 40.0f && fabsf(gyro[1] - a.bias[1]) < 40.0f
                  && fabsf(gyro[2] - a.bias[2]) < 40.0f;
        if (still) {
            for (int i = 0; i < 3; i++) { a.bias[i] += 0.01f * ((float)gyro[i] - a.bias[i]); }
            if (++a.n_still >= 200) { a.settled = true; }
        } else {
            a.n_still = 0;
        }
        if (!a.have) {
            a.have = true;
            a.roll = acc_roll;
            a.pitch = acc_pitch;
        } else {
            a.roll += ((float)gyro[0] - a.bias[0]) / GYRO_PER_DEG_S * DT_S;
            a.pitch += ((float)gyro[1] - a.bias[1]) / GYRO_PER_DEG_S * DT_S;
            a.roll += ACCEL_SHARE * (acc_roll - a.roll);
            a.pitch = wrap180(a.pitch + ACCEL_SHARE * wrap180(acc_pitch - a.pitch));
        }
        a.heading += ((float)gyro[2] - a.bias[2]) / GYRO_PER_DEG_S * DT_S;
    }
    out->roll_cd = (int32_t)lroundf(a.roll * 100.0f);
    out->pitch_cd = (int32_t)lroundf(a.pitch * 100.0f);
    out->heading_cd = (int32_t)lroundf(a.heading * 100.0f);
    out->rate_roll = (float)gyro[0] - a.bias[0];
    out->rate_pitch = (float)gyro[1] - a.bias[1];
    out->rate_yaw = (float)gyro[2] - a.bias[2];
    out->settled = a.settled;
}
