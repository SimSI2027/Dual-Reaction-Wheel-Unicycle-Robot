/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Single-precision arithmetic for a chip without a floating-point unit, on the numbers' bits (IEEE 754): the compiler's
 * helpers for +, -, * and the comparisons, exactly the same results in about half the instructions. Rounds to the
 * nearest, ties to even. Every NaN that comes out is the same one, 0x7FC00000.
 */
#ifndef FW_SOFT_FLOAT_H
#define FW_SOFT_FLOAT_H

#include <stdint.h>

uint32_t float_add(uint32_t a, uint32_t b);
uint32_t float_mul(uint32_t a, uint32_t b);
int float_less(uint32_t a, uint32_t b);       /* a < b;  0 if one of them is no number */
int float_less_equal(uint32_t a, uint32_t b); /* a <= b; 0 if one of them is no number */
int float_equal(uint32_t a, uint32_t b);

#endif
