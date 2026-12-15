/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* H5, H6, H7: the check values of the three CRCs and the CRC-8 examples of 02-protocol. */
#include "crc.h"
#include "t.h"

int main(void)
{
    static const uint8_t digits[] = "123456789";
    static const uint8_t examples[][4] = {
        {0x10, 0x03, 0x84, 0x08}, {0x10, 0xFC, 0x7C, 0x39}, {0x10, 0x0E, 0x10, 0x04}, {0x11, 0x00, 0x00, 0xC9},
        {0x20, 0x00, 0x00, 0x43}, {0x22, 0x01, 0x2C, 0x44}, {0x23, 0x00, 0x64, 0xC5}, {0x30, 0x53, 0x56, 0x77},
        {0x50, 0x55, 0x50, 0xDE},
    };
    CHECK_EQ(crc8_smbus(digits, 9), 0xF4);
    CHECK_EQ(crc16_ccitt_false(digits, 9), 0x29B1);
    CHECK_EQ(crc32_ieee(digits, 9), 0xCBF43926u);
    for (unsigned i = 0; i < sizeof examples / sizeof examples[0]; i++) {
        CHECK_EQ(crc8_smbus(examples[i], 3), examples[i][3]);
    }
    return t_done("crc");
}
