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

static int t_done(const char *name)
{
    printf("%s test_%s: %d checks, %d failed\n", t_failed ? "FAIL" : "ok  ", name, t_checks, t_failed);
    return t_failed != 0;
}

#endif
