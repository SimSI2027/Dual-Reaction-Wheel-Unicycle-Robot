/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "eeprom.h"

#include <string.h>

#include "board_config.h"

int eeprom_read(const i2c_bus_t *bus, uint16_t address, uint8_t *dst, uint16_t len)
{
    const uint8_t at[BOARD_EEPROM_ADDRESS_BYTES] = {(uint8_t)(address >> 8), (uint8_t)address};
    return bus->xfer(bus->ctx, BOARD_EEPROM_ADDRESS, at, sizeof at, dst, len);
}

int eeprom_write_chunk(const i2c_bus_t *bus, uint16_t address, const uint8_t *src, uint8_t len)
{
    uint8_t w[BOARD_EEPROM_ADDRESS_BYTES + EEPROM_CHUNK];
    if (len == 0u || (uint32_t)(address % EEPROM_CHUNK) + len > EEPROM_CHUNK) { return -1; }
    w[0] = (uint8_t)(address >> 8);
    w[1] = (uint8_t)address;
    memcpy(w + BOARD_EEPROM_ADDRESS_BYTES, src, len);
    return bus->xfer(bus->ctx, BOARD_EEPROM_ADDRESS, w, (uint16_t)(BOARD_EEPROM_ADDRESS_BYTES + len), 0, 0);
}

/* In its write cycle the chip does not acknowledge its address. A chip that is gone looks the same: the caller has a limit. */
bool eeprom_busy(const i2c_bus_t *bus)
{
    return bus->xfer(bus->ctx, BOARD_EEPROM_ADDRESS, 0, 0, 0, 0) != 0;
}
