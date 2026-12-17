/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * MPU6050, raw data only (HW-6): no motion processor. Registers after the
 * register map RM-MPU-6000A. 200 Hz, gyro +-2000 deg/s, accelerometer +-2 g,
 * data-ready pulse on its interrupt pin (01-hardware).
 */
#ifndef FW_IMU_H
#define FW_IMU_H

#include "i2c.h"

/*
 * Looks for the sensor at both addresses and checks its identity (open point
 * O8), then sets it up and reads the settings back. False: no sensor to trust.
 * Takes about 100 ms (the sensor's reset).
 */
bool imu_init(const i2c_bus_t *bus, void (*delay_ms)(uint32_t ms), uint8_t *address);
/* One sample, sensor axes, counts; its thermometer raw, 340 a degree, 0 at 36.53 degrees C (datasheet). False: not read; the values are unchanged. */
bool imu_read(const i2c_bus_t *bus, uint8_t address, int16_t gyro[3], int16_t accel[3], int16_t *temperature);

#endif
