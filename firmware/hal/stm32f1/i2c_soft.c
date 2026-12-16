/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* I2C by any two pins. The work is in i2c_bits.h. */
#include "i2c_bits.h"

int softi2c_xfer(void *ctx, uint8_t address, const uint8_t *w, uint16_t wn, uint8_t *r, uint16_t rn)
{
    return i2c_transfer(ctx, address, w, wn, r, rn);
}

void softi2c_recover(const softi2c_pins_t *p)
{
    p->sda(p->ctx, true);
    for (int i = 0; i < 9 && !p->sda_in(p->ctx); i++) {
        i2c_clock_low(p);
        (void)i2c_clock_high(p);
    }
    i2c_clock_low(p);
    i2c_stop(p);
}
