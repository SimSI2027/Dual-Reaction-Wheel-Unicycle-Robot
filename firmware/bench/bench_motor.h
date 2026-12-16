/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* The bench program's only way to a motor pin; linked into the "push" build alone. */
#ifndef BENCH_MOTOR_H
#define BENCH_MOTOR_H

#include "bench.h"

void bench_motor_init(void);                  /* timers at duty 0; not one pin changes */
/*
 * Every tick. Anything but a push within the limits of bench.h switches
 * everything off. After BENCH_TICKS_MOST ticks or BENCH_MS_MOST ms on it stays
 * off, whatever is asked, until it was asked for nothing once: a second limit
 * of its own.
 */
void bench_motor_write(const bench_motor_t *m);

#endif
