/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * A 24-series EEPROM with two address bytes (06-storage, ST-2). Writes go in
 * chunks of at most 8 bytes inside one 8-byte block, so no page is crossed;
 * the end of a write cycle is found by asking for the acknowledge.
 */
#ifndef FW_EEPROM_H
#define FW_EEPROM_H

#include "i2c.h"

#define EEPROM_CHUNK 8u

int  eeprom_read(const i2c_bus_t *bus, uint16_t address, uint8_t *dst, uint16_t len);
int  eeprom_write_chunk(const i2c_bus_t *bus, uint16_t address, const uint8_t *src, uint8_t len);
bool eeprom_busy(const i2c_bus_t *bus);

#endif
