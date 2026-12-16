/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* What a test may set on the control stand-in. */
#ifndef STUB_CONTROL_H
#define STUB_CONTROL_H

#include <stdbool.h>
#include <stdint.h>

extern int32_t stub_fly_a, stub_fly_b, stub_drive; /* the commands it asks for, whatever the robot does */
extern bool stub_not_finite;                       /* it reports a number that is none (SF-22) */

#endif
