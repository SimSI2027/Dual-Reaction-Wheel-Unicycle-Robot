/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * What the firmware and the bench program (bench/) both read from the board:
 * the two I2C buses, the three encoder counters, the battery. Nothing in here
 * can switch a motor on.
 */
#ifndef FW_WIRING_H
#define FW_WIRING_H

#include <stdbool.h>
#include <stdint.h>

#include "i2c.h"

extern const i2c_bus_t SENSOR_BUS, EEPROM_BUS;
void wiring_buses_start(void);    /* after the clock is set */

void wiring_encoders_start(void); /* JTAG must be off already (AFIO_MAPR) */
enum { WIRING_TIM4, WIRING_TIM5, WIRING_DRIVE };
uint16_t wiring_count(int encoder); /* the counter as it is: 16 bits, no sign applied */

void     wiring_battery_start(void); /* converts in the background from here on */
uint16_t wiring_battery_mv(void);    /* mean of the last 16 readings */

#endif
