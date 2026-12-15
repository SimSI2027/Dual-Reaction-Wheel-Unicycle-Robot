/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* I2C by two ordinary pins, after the I2C-bus specification (NXP UM10204). */
#include "i2c.h"

#define STRETCH_LIMIT 100 /* half bits a device may hold the clock low */

/* Releases the clock and waits for it to rise. False: held low for too long. */
static bool clock_high(const softi2c_pins_t *p)
{
    p->scl(p->ctx, true);
    for (int i = 0; i < STRETCH_LIMIT; i++) {
        p->half_bit(p->ctx);
        if (p->scl_in(p->ctx)) { return true; }
    }
    return false;
}

static void clock_low(const softi2c_pins_t *p)
{
    p->scl(p->ctx, false);
    p->half_bit(p->ctx);
}

static bool start(const softi2c_pins_t *p)
{
    p->sda(p->ctx, true);
    if (!clock_high(p) || !p->sda_in(p->ctx)) { return false; }
    p->sda(p->ctx, false);
    p->half_bit(p->ctx);
    clock_low(p);
    return true;
}

static void stop(const softi2c_pins_t *p)
{
    p->sda(p->ctx, false);
    p->half_bit(p->ctx);
    (void)clock_high(p);
    p->sda(p->ctx, true);
    p->half_bit(p->ctx);
}

/* True if the device acknowledged. */
static bool write_byte(const softi2c_pins_t *p, uint8_t value)
{
    bool ack;
    for (int bit = 7; bit >= 0; bit--) {
        p->sda(p->ctx, ((value >> (unsigned)bit) & 1u) != 0u);
        p->half_bit(p->ctx);
        if (!clock_high(p)) { return false; }
        clock_low(p);
    }
    p->sda(p->ctx, true);
    p->half_bit(p->ctx);
    if (!clock_high(p)) { return false; }
    ack = !p->sda_in(p->ctx);
    clock_low(p);
    return ack;
}

static bool read_byte(const softi2c_pins_t *p, uint8_t *value, bool more)
{
    uint8_t v = 0;
    p->sda(p->ctx, true);
    for (int bit = 7; bit >= 0; bit--) {
        p->half_bit(p->ctx);
        if (!clock_high(p)) { return false; }
        v = (uint8_t)(((unsigned)v << 1) | (p->sda_in(p->ctx) ? 1u : 0u));
        clock_low(p);
    }
    p->sda(p->ctx, !more); /* acknowledge all but the last */
    p->half_bit(p->ctx);
    if (!clock_high(p)) { return false; }
    clock_low(p);
    p->sda(p->ctx, true);
    *value = v;
    return true;
}

int softi2c_xfer(void *ctx, uint8_t address, const uint8_t *w, uint16_t wn, uint8_t *r, uint16_t rn)
{
    const softi2c_pins_t *p = ctx;
    bool ok = true;

    if (wn > 0u || rn == 0u) {
        ok = start(p) && write_byte(p, (uint8_t)(address << 1));
        for (uint16_t i = 0; ok && i < wn; i++) { ok = write_byte(p, w[i]); }
    }
    if (ok && rn > 0u) {
        ok = start(p) && write_byte(p, (uint8_t)(((unsigned)address << 1) | 1u));
        for (uint16_t i = 0; ok && i < rn; i++) { ok = read_byte(p, &r[i], i + 1u < rn); }
    }
    stop(p);
    return ok ? 0 : -1;
}

void softi2c_recover(const softi2c_pins_t *p)
{
    p->sda(p->ctx, true);
    for (int i = 0; i < 9 && !p->sda_in(p->ctx); i++) {
        clock_low(p);
        (void)clock_high(p);
    }
    clock_low(p);
    stop(p);
}
