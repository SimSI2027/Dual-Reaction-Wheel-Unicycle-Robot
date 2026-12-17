/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The board table against 01-hardware and 09-open-points: the facts that are
 * known, those measured at bench day 1, and the 5 still open. host_tests.py also checks
 * that a robot build does not compile while one is open.
 */
#include "board_config.h"
#include "t.h"

int main(void)
{
#ifndef FW_FILLED_BOARD /* fill_and_build.py's copy has none */
    CHECK_EQ(BOARD_OPEN_COUNT, 5);
    CHECK(BOARD_DRIVE_COUNTS_PER_TURN == BOARD_OPEN && BOARD_WHEEL_RADIUS_MM == BOARD_OPEN && BOARD_IMU_HEIGHT_MM == BOARD_OPEN);
    CHECK(BOARD_DRIVE_DIRECTION_SEEN == BOARD_OPEN && BOARD_IMU_DELAY_US == BOARD_OPEN);
#endif
    CHECK(BOARD_OPEN != -1 && BOARD_OPEN != 0 && BOARD_OPEN != 1); /* levels and signs: never the same as "not measured" */

    /* measured on the robot, 2026-12-16 (09-open-points) */
    CHECK_EQ(BOARD_FLY_ENABLE_ACTIVE, 0);
    CHECK_EQ(BOARD_FLY_A_DIR_POSITIVE, 0);
    CHECK_EQ(BOARD_FLY_B_DIR_POSITIVE, 0);
    CHECK_EQ(BOARD_FLY_A_ENCODER_SIGN, -1);
    CHECK_EQ(BOARD_FLY_B_ENCODER_SIGN, -1);
    CHECK_EQ(BOARD_DRIVE_ENCODER_SIGN, -1);
    CHECK_EQ(BOARD_DRIVE_FWD_IS_CH1, 1);
    CHECK_EQ(BOARD_IMU_ROLL_AXIS, 1);
    CHECK_EQ(BOARD_IMU_ROLL_SIGN, -1);
    CHECK_EQ(BOARD_IMU_PITCH_AXIS, 0);
    CHECK_EQ(BOARD_IMU_PITCH_SIGN, -1);
    CHECK_EQ(BOARD_IMU_DELAY_US_MOST, 10000);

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
