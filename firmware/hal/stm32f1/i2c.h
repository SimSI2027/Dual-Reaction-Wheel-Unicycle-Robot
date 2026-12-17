/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The two I2C buses as the drivers see them, both bit-banged: the EEPROM's
 * pins have no I2C peripheral (01-hardware), and one tested driver with a
 * bounded time serves the sensor as well. Another can go behind the same call.
 */
#ifndef FW_I2C_H
#define FW_I2C_H

#include <stdbool.h>
#include <stdint.h>

/*
 * One transfer to a 7-bit address: the wn bytes written, then, if rn > 0, a
 * repeated start and rn bytes read. wn = rn = 0 only asks whether the address
 * is acknowledged. Returns 0, or not 0 for no answer or a stuck bus. Always
 * returns within a bounded time.
 */
typedef struct {
    int (*xfer)(void *ctx, uint8_t address, const uint8_t *w, uint16_t wn, uint8_t *r, uint16_t rn);
    void *ctx;
} i2c_bus_t;

/* Open-drain pins: high = released, pulled up by the board. */
typedef struct {
    void (*scl)(void *ctx, bool high);
    void (*sda)(void *ctx, bool high);
    bool (*scl_in)(void *ctx);
    bool (*sda_in)(void *ctx);
    void (*half_bit)(void *ctx); /* half a clock period */
    void *ctx;
} softi2c_pins_t;

/* The xfer of a bit-banged bus; ctx is its softi2c_pins_t. */
int softi2c_xfer(void *ctx, uint8_t address, const uint8_t *w, uint16_t wn, uint8_t *r, uint16_t rn);
/* Frees a bus a device holds after a reset in mid-transfer: up to nine clocks, then a stop. */
void softi2c_recover(const softi2c_pins_t *pins);

#endif
