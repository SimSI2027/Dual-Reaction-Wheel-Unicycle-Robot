/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The chip's float arithmetic against the PC's floating-point unit: bit for bit, every NaN taken as the same.
 * Pairs: all of a list of awkward numbers; random bits; random numbers close together, where rounding and
 * cancelling happen. `test_soft_float 1000` runs a thousand times as many.
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "../../hal/stm32f1/soft_float.h"
#include "t.h"

static uint64_t seed = 0x9E3779B97F4A7C15u;
static uint32_t next(void)
{
    seed ^= seed << 13;
    seed ^= seed >> 7;
    seed ^= seed << 17;
    return (uint32_t)(seed >> 32);
}

static float number(uint32_t x) { float f; memcpy(&f, &x, 4); return f; }
static uint32_t bits(float f) { uint32_t x; memcpy(&x, &f, 4); return (x << 1) > 0xFF000000u ? 0x7FC00000u : x; }

static long wrong, pairs;
static void pair(uint32_t a, uint32_t b)
{
    volatile float x = number(a), y = number(b); /* not worked out by the compiler */
    const bool ok = float_add(a, b) == bits(x + y) && float_add(a, b ^ 0x80000000u) == bits(x - y) && float_mul(a, b) == bits(x * y)
        && float_less(a, b) == (x < y) && float_less_equal(a, b) == (x <= y) && float_equal(a, b) == (x == y);
    pairs++;
    if (!ok && wrong++ < 10) { printf("  %08x %08x\n", (unsigned)a, (unsigned)b); }
}

int main(int argc, char **argv)
{
    const long times = argc > 1 ? atol(argv[1]) : 1;
    static const uint32_t FRACTION[] = {0, 1, 2, 3, 0x3FFFFF, 0x400000, 0x400001, 0x555555, 0x7FFFFE, 0x7FFFFF};
    static const uint32_t EXPONENT[] = {0, 1, 2, 3, 22, 23, 24, 25, 26, 63, 64, 101, 102, 103, 125, 126, 127, 128, 129, 150, 151, 152, 153, 190, 191, 252, 253, 254, 255};
    enum { F = sizeof FRACTION / 4, E = sizeof EXPONENT / 4, ALL = 2 * F * E };
    static uint32_t list[ALL];
    int n = 0;
    for (int s = 0; s < 2; s++) {
        for (int e = 0; e < E; e++) {
            for (int f = 0; f < F; f++) { list[n++] = (uint32_t)s << 31 | EXPONENT[e] << 23 | FRACTION[f]; }
        }
    }
    for (int i = 0; i < ALL; i++) {
        for (int k = 0; k < ALL; k++) { pair(list[i], list[k]); }
    }
    CHECK_EQ(wrong, 0);
    for (long i = 0; i < times * 1000000; i++) { pair(next(), next()); }
    CHECK_EQ(wrong, 0);
    for (long i = 0; i < times * 2000000; i++) { /* up to 31 powers of two apart, fractions with long runs of zeros or ones */
        const uint32_t r = next(), a = next();
        uint32_t f = next() & 0x7FFFFFu;
        if ((r & 1u) != 0u) { f &= 0x7FFFFFu << (r >> 8 & 23u); }
        if ((r & 2u) != 0u) { f |= 0x7FFFFFu >> (r >> 16 & 23u); }
        if ((r & 4u) != 0u) { f = (a & 0x7FFFFFu) ^ (r >> 28); }
        pair(a, (r & 0x80000000u) | (((a >> 23) + (r >> 3 & 31u) - 15u) & 255u) << 23 | f);
    }
    CHECK_EQ(wrong, 0);
    printf("  %ld pairs, five operations each\n", pairs);
    return t_done("soft_float");
}
