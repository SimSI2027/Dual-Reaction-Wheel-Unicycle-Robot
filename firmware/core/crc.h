/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#ifndef FW_CRC_H
#define FW_CRC_H

#include <stddef.h>
#include <stdint.h>

/* CRC-8/SMBUS: poly 0x07, init 0, no reflection, no final XOR (02-protocol). */
uint8_t crc8_smbus(const uint8_t *data, size_t len);
/* CRC-16/CCITT-FALSE: poly 0x1021, init 0xFFFF (06-storage, 07-bootloader). */
uint16_t crc16_ccitt_false(const uint8_t *data, size_t len);
/* CRC-32 IEEE 802.3, reflected, init and final XOR 0xFFFFFFFF (07-bootloader). */
uint32_t crc32_ieee(const uint8_t *data, size_t len);

#endif
