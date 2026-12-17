/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* From the number format in IEEE 754: sign, 8 bits of exponent (offset 127), 23 bits of fraction below a leading 1. */
#include "soft_float.h"

#include <stdbool.h>

#define SIGN     0x80000000u
#define INFINITE 0x7F800000u
#define NO_NUMBER 0x7FC00000u
#define EXPONENT(x) (((x) >> 23) & 255u)

/*
 * Between unpacking and packing a number has its leading 1 in bit 30 and 7 bits below its last one; the lowest of them
 * also stands for everything that was shifted out further down.
 */
#define LEADING  0x40000000u
#define UNPACK(x) ((((x) << 8) | SIGN) >> 1)

static inline uint32_t shift_down(uint32_t m, uint32_t by)
{
    if (by > 31u) { return m != 0u ? 1u : 0u; }
    return by == 0u ? m : (m >> by) | ((m << (32u - by)) != 0u ? 1u : 0u);
}

/* e from 1 to 254, or lower for what is too small for a leading 1. */
static inline uint32_t round_up_or_down(uint32_t sign, uint32_t e, uint32_t m)
{
    const uint32_t r = (m + 0x3Fu + ((m >> 7) & 1u)) >> 7; /* exactly one half goes up only from an odd number */
    return sign | (((e - 1u) << 23) + r); /* the leading 1 counts the exponent up; so does a carry out of the rounding */
}

static uint32_t pack_any(uint32_t sign, int32_t e, uint32_t m)
{
    if (e > 254) { return sign | INFINITE; }
    if (e < 1) {
        m = shift_down(m, (uint32_t)(1 - e));
        e = 1;
    }
    return round_up_or_down(sign, (uint32_t)e, m);
}

/* The leading 1 to bit 30; m is not 0. */
static uint32_t lead(uint32_t m, int32_t *e)
{
    const int up = __builtin_clz(m) - 1;
    *e -= up;
    return m << up;
}

/* A number without its leading 1 (exponent 0) gets one, and the exponent that goes with it. */
static uint32_t unpack_any(uint32_t x, int32_t *e)
{
    *e = (int32_t)EXPONENT(x);
    if (*e != 0) { return UNPACK(x); }
    *e = 1;
    return (x << 9) == 0u ? 0u : lead((x << 8) >> 1, e);
}

static bool no_number(uint32_t x) { return (x << 1) > (INFINITE << 1); }

/* |a| >= |b|; everything float_add leaves out */
static __attribute__((noinline)) uint32_t add_any(uint32_t a, uint32_t b)
{
    if (no_number(a) || no_number(b)) { return NO_NUMBER; }
    if (EXPONENT(a) == 255u) { return b == (a ^ SIGN) ? NO_NUMBER : a; }
    if ((b << 1) == 0u) { return (a << 1) == 0u ? a & b : a; } /* -0 only from two of them */
    int32_t ea, eb;
    uint32_t ma = unpack_any(a, &ea), mb = unpack_any(b, &eb);
    mb = shift_down(mb, (uint32_t)(ea - eb));
    if (((a ^ b) & SIGN) == 0u) {
        ma += mb;
        if ((ma & SIGN) != 0u) {
            ma = shift_down(ma, 1);
            ea++;
        }
    } else {
        ma -= mb;
        if (ma == 0u) { return 0; }
        ma = lead(ma, &ea);
    }
    return pack_any(a & SIGN, ea, ma);
}

uint32_t float_add(uint32_t a, uint32_t b)
{
    if ((a << 1) < (b << 1)) {
        const uint32_t t = a;
        a = b;
        b = t;
    }
    uint32_t e = EXPONENT(a);
    const uint32_t eb = EXPONENT(b), apart = e - eb;
    if (eb == 0u || e >= 254u) { return add_any(a, b); }
    if (apart > 25u) { return a; } /* less than half of the last bit, even below a power of two */
    uint32_t ma = UNPACK(a), mb = UNPACK(b);
    if (apart != 0u) { mb = (mb >> apart) | ((mb << (32u - apart)) != 0u ? 1u : 0u); }
    if ((int32_t)(a ^ b) >= 0) {
        ma += mb;
        if ((ma & SIGN) != 0u) {
            ma = (ma >> 1) | (ma & 1u);
            e++;
        }
    } else {
        ma -= mb;
        if (ma == 0u) { return 0; }
        const uint32_t up = (uint32_t)__builtin_clz(ma) - 1u;
        if (up >= e) { return add_any(a, b); }
        ma <<= up;
        e -= up;
    }
    return round_up_or_down(a & SIGN, e, ma);
}

static __attribute__((noinline)) uint32_t mul_any(uint32_t a, uint32_t b)
{
    const uint32_t sign = (a ^ b) & SIGN;
    if (no_number(a) || no_number(b)) { return NO_NUMBER; }
    const bool zero = (a << 1) == 0u || (b << 1) == 0u;
    if (EXPONENT(a) == 255u || EXPONENT(b) == 255u) { return zero ? NO_NUMBER : sign | INFINITE; }
    if (zero) { return sign; }
    int32_t ea, eb;
    const uint32_t ma = unpack_any(a, &ea), mb = unpack_any(b, &eb);
    const uint64_t p = (uint64_t)(ma << 1) * mb;
    uint32_t m = (uint32_t)(p >> 32) | ((uint32_t)p != 0u ? 1u : 0u);
    int32_t e = ea + eb - 126;
    m = lead(m, &e);
    return pack_any(sign, e, m);
}

uint32_t float_mul(uint32_t a, uint32_t b)
{
    const uint32_t ea = EXPONENT(a), eb = EXPONENT(b);
    uint32_t e = ea + eb - 126u;
    if (ea - 1u >= 254u || eb - 1u >= 254u || e - 2u >= 252u) { return mul_any(a, b); }
    const uint64_t p = (uint64_t)((a << 8) | SIGN) * UNPACK(b);
    uint32_t m = (uint32_t)(p >> 32) | ((uint32_t)p != 0u ? 1u : 0u);
    if (m < LEADING) {
        m <<= 1;
        e--;
    }
    return round_up_or_down((a ^ b) & SIGN, e, m);
}

/* As whole numbers in the same order; -0 becomes 0. */
static inline int32_t in_order(uint32_t x) { return (int32_t)((x & SIGN) != 0u ? SIGN - x : x); }

int float_less(uint32_t a, uint32_t b) { return !no_number(a) && !no_number(b) && in_order(a) < in_order(b); }
int float_less_equal(uint32_t a, uint32_t b) { return !no_number(a) && !no_number(b) && in_order(a) <= in_order(b); }
int float_equal(uint32_t a, uint32_t b) { return !no_number(a) && !no_number(b) && in_order(a) == in_order(b); }

#ifdef __arm__
/* The names the compiler calls (Arm's run-time ABI, IHI 0043). Not called so in the tests on the PC, which has the unit. */
uint32_t __aeabi_fadd(uint32_t a, uint32_t b);
uint32_t __aeabi_fsub(uint32_t a, uint32_t b);
uint32_t __aeabi_fmul(uint32_t a, uint32_t b);
int __aeabi_fcmplt(uint32_t a, uint32_t b);
int __aeabi_fcmple(uint32_t a, uint32_t b);
int __aeabi_fcmpgt(uint32_t a, uint32_t b);
int __aeabi_fcmpge(uint32_t a, uint32_t b);
int __aeabi_fcmpeq(uint32_t a, uint32_t b);

uint32_t __aeabi_fadd(uint32_t a, uint32_t b) { return float_add(a, b); }
uint32_t __aeabi_fsub(uint32_t a, uint32_t b) { return float_add(a, b ^ SIGN); }
uint32_t __aeabi_fmul(uint32_t a, uint32_t b) { return float_mul(a, b); }
int __aeabi_fcmplt(uint32_t a, uint32_t b) { return float_less(a, b); }
int __aeabi_fcmple(uint32_t a, uint32_t b) { return float_less_equal(a, b); }
int __aeabi_fcmpgt(uint32_t a, uint32_t b) { return float_less(b, a); }
int __aeabi_fcmpge(uint32_t a, uint32_t b) { return float_less_equal(b, a); }
int __aeabi_fcmpeq(uint32_t a, uint32_t b) { return float_equal(a, b); }
#endif
