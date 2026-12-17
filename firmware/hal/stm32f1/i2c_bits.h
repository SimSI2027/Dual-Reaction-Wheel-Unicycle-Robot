/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * I2C by two ordinary pins, after the I2C-bus specification (NXP UM10204).
 *
 * All of it is inlined where it is used. With pins that are constants (wiring.c, the sensor's) the compiler then
 * resolves every call to them: at 400 kHz a third of a bit is 60 cycles, and calls through pointers took more than that.
 */
#ifndef FW_I2C_BITS_H
#define FW_I2C_BITS_H

#include "i2c.h"

#define BITS static inline __attribute__((always_inline))
#define STRETCH_LIMIT 100 /* half bits a device may hold the clock low */

/* Releases the clock and waits for it to rise. False: held low for too long. */
BITS bool i2c_clock_high(const softi2c_pins_t *p)
{
    p->scl(p->ctx, true);
    for (int i = 0; i < STRETCH_LIMIT; i++) {
        p->half_bit(p->ctx);
        if (p->scl_in(p->ctx)) { return true; }
    }
    return false;
}

BITS void i2c_clock_low(const softi2c_pins_t *p)
{
    p->scl(p->ctx, false);
    p->half_bit(p->ctx);
}

BITS bool i2c_start(const softi2c_pins_t *p)
{
    p->sda(p->ctx, true);
    p->half_bit(p->ctx); /* for a repeated start: the clock has been low for one of them only */
    if (!i2c_clock_high(p) || !p->sda_in(p->ctx)) { return false; }
    p->sda(p->ctx, false);
    p->half_bit(p->ctx);
    i2c_clock_low(p);
    return true;
}

BITS void i2c_stop(const softi2c_pins_t *p)
{
    p->sda(p->ctx, false);
    p->half_bit(p->ctx);
    (void)i2c_clock_high(p);
    p->sda(p->ctx, true);
    p->half_bit(p->ctx);
}

/* True if the device acknowledged. */
BITS bool i2c_write_byte(const softi2c_pins_t *p, uint8_t value)
{
    bool ack;
    for (int bit = 7; bit >= 0; bit--) {
        p->sda(p->ctx, ((value >> (unsigned)bit) & 1u) != 0u);
        p->half_bit(p->ctx);
        if (!i2c_clock_high(p)) { return false; }
        i2c_clock_low(p);
    }
    p->sda(p->ctx, true);
    p->half_bit(p->ctx);
    if (!i2c_clock_high(p)) { return false; }
    ack = !p->sda_in(p->ctx);
    i2c_clock_low(p);
    return ack;
}

BITS bool i2c_read_byte(const softi2c_pins_t *p, uint8_t *value, bool more)
{
    uint8_t v = 0;
    p->sda(p->ctx, true);
    for (int bit = 7; bit >= 0; bit--) {
        p->half_bit(p->ctx);
        if (!i2c_clock_high(p)) { return false; }
        v = (uint8_t)(((unsigned)v << 1) | (p->sda_in(p->ctx) ? 1u : 0u));
        i2c_clock_low(p);
    }
    p->sda(p->ctx, !more); /* acknowledge all but the last */
    p->half_bit(p->ctx);
    if (!i2c_clock_high(p)) { return false; }
    i2c_clock_low(p);
    p->sda(p->ctx, true);
    *value = v;
    return true;
}

BITS int i2c_transfer(const softi2c_pins_t *p, uint8_t address, const uint8_t *w, uint16_t wn, uint8_t *r, uint16_t rn)
{
    bool ok = true;

    if (wn > 0u || rn == 0u) {
        ok = i2c_start(p) && i2c_write_byte(p, (uint8_t)(address << 1));
        for (uint16_t i = 0; ok && i < wn; i++) { ok = i2c_write_byte(p, w[i]); }
    }
    if (ok && rn > 0u) {
        ok = i2c_start(p) && i2c_write_byte(p, (uint8_t)(((unsigned)address << 1) | 1u));
        for (uint16_t i = 0; ok && i < rn; i++) { ok = i2c_read_byte(p, &r[i], i + 1u < rn); }
    }
    i2c_stop(p);
    return ok ? 0 : -1;
}

#endif
