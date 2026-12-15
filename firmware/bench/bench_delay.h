/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * How late the gyro tells of a push (REVIEW-S6, finding 5). A reaction wheel
 * that speeds up turns the body the other way at the same instant, so the gyro
 * must follow the wheel's own speed, only smaller. The delay is the shift in
 * time at which the two curves fit best; how strongly the body answers does
 * not matter. Wheel and gyro are read in the same step, so the motor's own
 * slow start drops out.
 */
#ifndef BENCH_DELAY_H
#define BENCH_DELAY_H

#include <stdint.h>

#define DELAY_STEPS     61    /* -5.0 to +25.0 ms ... */
#define DELAY_FIRST     (-10) /* ... in half milliseconds */
#define DELAY_MARGIN    6     /* ticks needed before and after the stretch that is compared */

typedef struct { int16_t gyro[3], turned[3]; } bench_row_t; /* one tick: gyro counts, encoder counts of this tick */

typedef struct {
    float gg, gw[2][3][DELAY_STEPS], ww[2][DELAY_STEPS];
    int   pulses;
} bench_delay_t;

typedef struct { int half_ms, percent, pulses; } bench_delay_result_t; /* percent of the gyro's movement explained */

/* rows[0..n-1], the push beginning after rows[lead - 1]; wheel 0 = A, 1 = B. */
void bench_delay_add(bench_delay_t *d, const bench_row_t *rows, int n, int lead, int wheel);
bench_delay_result_t bench_delay_result(const bench_delay_t *d);

#endif
