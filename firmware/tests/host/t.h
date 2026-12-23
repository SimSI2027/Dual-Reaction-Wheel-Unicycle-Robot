/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* The smallest test harness that does the job: counted checks, a summary line, an exit code. */
#ifndef T_H
#define T_H

#include <stdio.h>

static int t_checks, t_failed;

#define CHECK(cond) \
    do { \
        t_checks++; \
        if (!(cond)) { \
            if (++t_failed <= 25) { printf("  FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); } \
        } \
    } while (0)

#define CHECK_EQ(a, b) \
    do { \
        long long t_a = (long long)(a), t_b = (long long)(b); \
        t_checks++; \
        if (t_a != t_b) { \
            if (++t_failed <= 25) { printf("  FAIL %s:%d: %s = %lld, expected %lld\n", __FILE__, __LINE__, #a, t_a, t_b); } \
        } \
    } while (0)

/* The held start (CT-13, SF-14), for the tests that need a run past it: he lets go, and the body falls sideways at 100 deg/s2. Its lean in
   tick k, 0.01 deg; within T_FALL_TICKS the catch has begun. Upright again for T_UPRIGHT_TICKS (HELD_GOOD_TICKS and two), it runs. */
#define T_FALL_TICKS 30
#define T_UPRIGHT_TICKS (HELD_GOOD_TICKS + 2)
/* Or he lets go at its balance point and nothing falls: so long after the start it runs. */
#define T_STANDS_TICKS   (SOFT_RAMP_TICKS + HELD_QUIET_TICKS + HELD_GOOD_TICKS + 5)   /* quiet at its zero from the start: tried, and it runs */
static inline int t_fall_cd(int k) { return k * k / 8; }

static int t_done(const char *name)
{
    printf("%s test_%s: %d checks, %d failed\n", t_failed ? "FAIL" : "ok  ", name, t_checks, t_failed);
    return t_failed != 0;
}

#endif
