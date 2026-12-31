/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The few functions the core needs beyond + - * / and sqrtf. Our own, so that
 * the robot needs no C library and the PC tests compute exactly what it does.
 * Checked against the PC's library in tests/host/test_attitude.c.
 */
#ifndef FW_MATH_H
#define FW_MATH_H

#include <math.h>
#include <stdbool.h>
#include <stdint.h>

/* false for infinite and for no number at all: both have every bit of the exponent set. No arithmetic, which the robot does in software. */
static inline bool fw_finite(float x)
{
    const union { float number; uint32_t bits; } u = {x};
    return (u.bits & 0x7F800000u) != 0x7F800000u;
}

/* Nearest whole number, halves away from zero. 0 for what no int32_t holds: infinite, no number at all, 2^30 or more. */
/* 3.7.0: on the chip the two larger helpers are in the program once (weak: the linker keeps one copy; until 3.6.0 every file that used them had its own, 800 bytes
   in all). On the PC each file has its own, as before. The sums are the same either way. */
#if defined(__arm__)
#define FW_ONE_COPY __attribute__((weak, noinline))
#else
#define FW_ONE_COPY static inline
#endif
FW_ONE_COPY int32_t fw_round(float x) /* (tried in every file again at the gate: 0.012 ms a tick for 800 bytes; the bytes were worth more) */
{
    return fabsf(x) < 1073741824.0f ? (int32_t)(x + (x < 0.0f ? -0.5f : 0.5f)) : 0;
}

/*
 * Angle of (x, y) in rad, -pi to pi; 0 for (0, 0). Error below 1e-6 rad.
 * One octant by swapping, half of it by atan t = pi/4 + atan((t - 1) / (t + 1)),
 * the rest by a polynomial fitted to |t| <= tan(pi/8) for the smallest largest error.
 */
FW_ONE_COPY float fw_atan2(float y, float x)
{
    const float ax = fabsf(x), ay = fabsf(y), big = ax >= ay ? ax : ay, small = ax >= ay ? ay : ax;
    float t, t2, a = 0.0f;

    if (!(big > 0.0f)) { return 0.0f; }
    t = small / big;
    if (t > 0.41421356f) {
        t = (t - 1.0f) / (t + 1.0f);
        a = 0.78539816f;
    }
    t2 = t * t;
    a += t + t * t2 * (-0.33332756f + t2 * (0.19971879f + t2 * (-0.13824452f + t2 * 0.07902594f)));
    if (ay > ax) { a = 1.57079633f - a; }
    if (x < 0.0f) { a = 3.14159265f - a; }
    return y < 0.0f ? -a : a;
}

/* Arc sine in rad of a value that may be a rounding error outside -1 to 1. */
static inline float fw_asin(float s)
{
    const float rest = (1.0f - s) * (1.0f + s);
    return fw_atan2(s, rest > 0.0f ? sqrtf(rest) : 0.0f);
}

/* 2.5.0: sine and cosine of an angle in deg, of any size the heading may reach. Error below 4e-6. */
static inline void fw_sincos(float deg, float *sine, float *cosine)
{
    float turns = deg * (1.0f / 360.0f), flip = 1.0f;
    turns -= (float)fw_round(turns); /* -0.5 to 0.5 */
    float x = turns * 6.28318531f;
    if (x > 1.57079633f) { x = 3.14159265f - x; flip = -1.0f; }
    else if (x < -1.57079633f) { x = -3.14159265f - x; flip = -1.0f; }
    const float x2 = x * x;
    *sine = x * (1.0f + x2 * (-0.166666667f + x2 * (8.33333333e-3f + x2 * (-1.98412698e-4f + x2 * 2.75573192e-6f))));
    *cosine = flip * (1.0f + x2 * (-0.5f + x2 * (4.16666667e-2f + x2 * (-1.38888889e-3f + x2 * (2.48015873e-5f - x2 * 2.75573192e-7f)))));
}

static inline float clampf(float x, float limit) { return x > limit ? limit : x < -limit ? -limit : x; }

#endif
