/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Ways to a sine on a chip without a floating-point unit, for firmware/scripts/trig_cost.py to count and compare.
 * Not part of any program. Angles in degrees, because the control law computes with them.
 */
#include <stdint.h>

#include "../../core/fw_math.h"

#define RAD 0.0174532925f

float sine_one_term(float x);
float sine_two_terms(float x);
float sine_any_angle(float x);
float sine_table(float x);
float sine_table_whole(int32_t cd);
void  sine_and_cosine(float x, float *both);
float angle_of(float y, float x);
float angle_of_sine(float s);

/* Up to 30 degrees: one term beyond x. Enough for gravity. */
float sine_one_term(float x) { return x * (RAD - 8.6756e-7f * x * x); }

/* Up to 45 degrees. */
float sine_two_terms(float x)
{
    const float r = x * RAD, rr = r * r;
    return r * (1.0f + rr * (-0.16666012f + rr * 0.0081610f));
}

/* Any angle from -180 to 180: folded to -90 to 90, then four terms. */
float sine_any_angle(float x)
{
    if (x > 90.0f) { x = 180.0f - x; }
    if (x < -90.0f) { x = -180.0f - x; }
    const float r = x * RAD, rr = r * r;
    return r * (0.99999995f + rr * (-0.16666648f + rr * (0.00833219f + rr * (-0.000198105f + rr * 2.6000e-6f))));
}

/* sin(0) to sin(90 + 1.40625) in steps of 90 / 64 degrees, times 2^15. */
static const uint16_t TABLE[66] = {
#include "trig_table.inc"
};

/* Between two entries in a straight line. -90 to 90. */
float sine_table(float x)
{
    const float at = fabsf(x) * (64.0f / 90.0f);
    const int32_t i = (int32_t)at;
    const float y = ((float)TABLE[i] + (at - (float)i) * (float)((int32_t)TABLE[i + 1] - (int32_t)TABLE[i])) * (1.0f / 32768.0f);
    return x < 0.0f ? -y : y;
}

/* The same from an angle in hundredths of a degree, in whole numbers until the end. -9000 to 9000. */
float sine_table_whole(int32_t cd)
{
    const uint32_t at = (uint32_t)(cd < 0 ? -cd : cd) * 477218u >> 10; /* 65536 * 64 / 9000, with 10 more bits */
    const int32_t i = (int32_t)(at >> 16), part = (int32_t)(at & 0xFFFFu);
    const int32_t y = ((int32_t)TABLE[i] << 8) + ((((int32_t)TABLE[i + 1] - (int32_t)TABLE[i]) * part) >> 8);
    return (float)(cd < 0 ? -y : y) * (1.0f / 8388608.0f);
}

void sine_and_cosine(float x, float *both)
{
    const float r = x * RAD, rr = r * r;
    both[0] = r * (1.0f + rr * (-0.16666012f + rr * 0.0081610f));
    both[1] = 1.0f + rr * (-0.49999330f + rr * (0.04162989f + rr * -0.0013346f));
}

/* What the attitude filter already pays, for comparison. */
float angle_of(float y, float x) { return fw_atan2(y, x); }
float angle_of_sine(float s) { return fw_asin(s); }
