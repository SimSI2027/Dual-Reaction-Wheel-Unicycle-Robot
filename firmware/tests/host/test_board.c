/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The board table against 01-hardware and 09-open-points: the facts that are
 * known, and the 14 values still to be measured. host_tests.py also checks
 * that a robot build does not compile while one is open.
 */
#include "board_config.h"
#include "t.h"

int main(void)
{
    CHECK_EQ(BOARD_OPEN_COUNT, 14);
    CHECK(BOARD_OPEN != -1 && BOARD_OPEN != 0 && BOARD_OPEN != 1); /* levels and signs: never the same as "not measured" */

    /* schematic */
    CHECK_EQ(BOARD_IMU_SCL_PIN, BOARD_PIN(PORT_B, 10));
    CHECK_EQ(BOARD_IMU_SDA_PIN, BOARD_PIN(PORT_B, 11));
    CHECK_EQ(BOARD_IMU_ADDRESS, 0x68);
    CHECK_EQ(BOARD_DRIVE_ENABLE_ACTIVE, 1);
    CHECK_EQ(BOARD_BUTTON_PRESSED, 0);
    CHECK_EQ(BOARD_FLY_A_ENCODER_TIMER, 4);

    /* program: the EEPROM has a bus of its own */
    CHECK_EQ(BOARD_EEPROM_SCL_PIN, BOARD_PIN(PORT_B, 4));
    CHECK_EQ(BOARD_EEPROM_SDA_PIN, BOARD_PIN(PORT_D, 2));
    CHECK_EQ(BOARD_EEPROM_ADDRESS, 0x50);
    CHECK_EQ(BOARD_EEPROM_ADDRESS_BYTES, 2);
    CHECK_EQ(BOARD_EEPROM_ON_IMU_BUS, 0);
    CHECK(BOARD_EEPROM_SCL_PIN != BOARD_IMU_SCL_PIN && BOARD_EEPROM_SDA_PIN != BOARD_IMU_SDA_PIN);
    return t_done("board");
}
