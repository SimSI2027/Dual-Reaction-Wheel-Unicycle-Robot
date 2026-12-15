/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* The robot has no C library: what the compiler itself provides. Everything else: core/fw_math.h. */
#ifndef FW_TARGET_MATH_H
#define FW_TARGET_MATH_H
static inline float fabsf(float x) { return __builtin_fabsf(x); }
static inline float fminf(float a, float b) { return b < a ? b : a; }
static inline float fmaxf(float a, float b) { return b > a ? b : a; }
float sqrtf(float x);
#endif
