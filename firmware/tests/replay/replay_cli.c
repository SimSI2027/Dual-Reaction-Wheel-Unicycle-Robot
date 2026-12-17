/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Replay test R1 (08-acceptance): one recorded run through the running rules.
 * stdin: one line per tick from the first motor tick to the first tick after,
 *   "roll pitch gyro_roll gyro_pitch gyro_yaw fly_a fly_b drive pwm_a pwm_b pwm_c"
 * stdout: "<reason> <tick>" for the first trip, or "0 -1" for none.
 * The code observes; it does not drive the recording. Not replayable from the
 * data pack and therefore held quiet here: battery (SF-2), link (SF-6),
 * step times (SF-9).
 */
#include <math.h>
#include <stdio.h>

#include "sf_run.h"

int main(void)
{
    sf_run_t run;
    sf_sample_t in = {0};
    double v[11];
    long tick = 0;
    int32_t first = 0;

    in.zero_roll_cd = 300;  /* the zeros stored in the robot in every run */
    in.zero_pitch_cd = 100;
    in.battery_mv = 24000;
    in.sample_new = true;

    while (scanf("%lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf", &v[0], &v[1], &v[2], &v[3], &v[4], &v[5],
                 &v[6], &v[7], &v[8], &v[9], &v[10]) == 11) {
        in.roll_cd = (int32_t)lround(v[0] * 100.0);
        in.pitch_cd = (int32_t)lround(v[1] * 100.0);
        for (int k = 0; k < 3; k++) { in.gyro_raw[k] = (int16_t)lround(v[2 + k]); }
        in.fly_a = (int16_t)v[5];
        in.fly_b = (int16_t)v[6];
        in.drive = (int16_t)v[7];
        in.cmd_a = (int16_t)v[8];
        in.cmd_b = (int16_t)v[9];
        in.cmd_drive = (int16_t)v[10];
        if (tick == 0) { first = in.pitch_cd; }
        in.turned_cd = in.pitch_cd - first; /* the recordings have no gyro angle of their own */
        if (tick == 0) { sf_run_begin(&run, in.roll_cd, in.pitch_cd); }
        fw_reason_t reason = sf_run_step(&run, &in);
        if (reason != REASON_NONE) {
            printf("%d %ld\n", (int)reason, tick);
            return 0;
        }
        tick++;
    }
    printf("0 -1\n");
    return 0;
}
