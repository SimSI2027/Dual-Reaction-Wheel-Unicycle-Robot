/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * A simulated I2C device that sees only the two wires: it watches the edges,
 * acknowledges, and keeps its own memory. For test_drivers and test_hal.
 */
#ifndef SIM_I2C_H
#define SIM_I2C_H

#include <stdbool.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    uint8_t address;          /* 7 bits */
    int     address_bytes;    /* 1: a sensor's register number; 2: the EEPROM */
    bool    absent;
    int     busy_probes;      /* does not acknowledge its address this many times (a write cycle) */
    int     busy_after_write;
    uint8_t mem[4096];
    uint8_t read_only_reg;    /* writes to this register are ignored (0: none) */
    int     writes_stored;
    /* the wires */
    bool    master_scl, master_sda, slave_sda, stretch_forever;
    /* protocol state */
    enum { IDLE, ADDRESS, WRITE, READ, ACK_OUT, ACK_IN } state, after_ack;
    int     bits, got_address_bytes;
    uint8_t shift;
    uint16_t pointer;
    bool    stored_in_this_write;
    int     chunk_crossings;  /* writes that went over an 8-byte boundary */
    uint16_t write_first;
} device_t;

static bool device_sda(const device_t *d) { return d->master_sda && d->slave_sda; }

static void device_next_read_byte(device_t *d)
{
    d->shift = d->mem[d->pointer++ % sizeof d->mem];
    d->bits = 0;
    d->state = READ;
    d->slave_sda = (d->shift & 0x80u) != 0u;
}

static void device_rising_scl(device_t *d)
{
    if (d->state == ADDRESS || d->state == WRITE) {
        d->shift = (uint8_t)(((unsigned)d->shift << 1) | (device_sda(d) ? 1u : 0u));
        d->bits++;
    } else if (d->state == ACK_IN) {
        d->after_ack = device_sda(d) ? IDLE : READ;
    }
}

static void device_falling_scl(device_t *d)
{
    switch (d->state) {
    case ADDRESS:
        if (d->bits < 8) { break; }
        if (d->absent || (d->shift >> 1) != d->address || d->busy_probes > 0) {
            if ((d->shift >> 1) == d->address && d->busy_probes > 0) { d->busy_probes--; }
            d->state = IDLE;
            break;
        }
        d->after_ack = (d->shift & 1u) ? READ : WRITE;
        if (!(d->shift & 1u)) { d->got_address_bytes = 0; d->stored_in_this_write = false; }
        d->slave_sda = false;
        d->state = ACK_OUT;
        break;
    case WRITE:
        if (d->bits < 8) { break; }
        if (d->got_address_bytes < d->address_bytes) {
            d->pointer = d->got_address_bytes == 0 ? d->shift : (uint16_t)((d->pointer << 8) | d->shift);
            d->got_address_bytes++;
            d->write_first = d->pointer;
        } else {
            if (d->pointer / 8u != d->write_first / 8u && d->address_bytes == 2) { d->chunk_crossings++; }
            if (d->pointer != d->read_only_reg || d->read_only_reg == 0u) { d->mem[d->pointer % sizeof d->mem] = d->shift; }
            d->pointer++;
            d->writes_stored++;
            d->stored_in_this_write = true;
        }
        d->after_ack = WRITE;
        d->slave_sda = false;
        d->state = ACK_OUT;
        break;
    case ACK_OUT:
        d->slave_sda = true;
        d->bits = 0;
        d->shift = 0;
        if (d->after_ack == READ) { device_next_read_byte(d); } else { d->state = d->after_ack; }
        break;
    case READ:
        d->bits++;
        if (d->bits < 8) {
            d->slave_sda = (d->shift & (0x80u >> d->bits)) != 0u;
        } else {
            d->slave_sda = true;
            d->state = ACK_IN;
        }
        break;
    case ACK_IN:
        if (d->after_ack == READ) { device_next_read_byte(d); } else { d->state = IDLE; }
        break;
    default:
        break;
    }
}

static void device_set_scl(device_t *d, bool high)
{
    if (high == d->master_scl) { return; }
    d->master_scl = high;
    if (d->stretch_forever) { return; }
    if (high) { device_rising_scl(d); } else { device_falling_scl(d); }
}

static void device_set_sda(device_t *d, bool high)
{
    bool before = device_sda(d);
    d->master_sda = high;
    if (!d->master_scl || before == device_sda(d)) { return; }
    if (before) { /* start */
        d->state = ADDRESS;
        d->bits = 0;
        d->shift = 0;
        d->slave_sda = true;
    } else {      /* stop */
        if (d->state != IDLE && d->stored_in_this_write) { d->busy_probes = d->busy_after_write; d->stored_in_this_write = false; }
        d->state = IDLE;
    }
}

static void device_init(device_t *d, uint8_t address, int address_bytes)
{
    memset(d, 0, sizeof *d);
    d->address = address;
    d->address_bytes = address_bytes;
    d->master_scl = d->master_sda = d->slave_sda = true;
}

#endif
