/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "imu.h"

#define REG_SMPLRT_DIV   0x19u
#define REG_CONFIG       0x1Au
#define REG_GYRO_CONFIG  0x1Bu
#define REG_ACCEL_CONFIG 0x1Cu
#define REG_INT_PIN_CFG  0x37u
#define REG_INT_ENABLE   0x38u
#define REG_DATA         0x3Bu /* accelerometer x, y, z, temperature, gyro x, y, z: 14 bytes, high byte first */
#define REG_PWR_MGMT_1   0x6Bu
#define REG_WHO_AM_I     0x75u
#define WHO_AM_I_VALUE   0x68u /* the same at both addresses */

static const struct { uint8_t reg, value; } SETUP[] = {
    {REG_PWR_MGMT_1, 0x01},   /* awake, clock from the x gyro */
    {REG_CONFIG, 0x02},       /* low-pass 94/98 Hz; the gyro then samples at 1 kHz */
    {REG_SMPLRT_DIV, 4},      /* 1 kHz / 5 = 200 Hz */
    {REG_GYRO_CONFIG, 0x18},  /* +-2000 deg/s */
    {REG_ACCEL_CONFIG, 0x00}, /* +-2 g */
    {REG_INT_PIN_CFG, 0x00},  /* active high, a 50 us pulse */
    {REG_INT_ENABLE, 0x01},   /* data ready */
};

static bool read_regs(const i2c_bus_t *bus, uint8_t address, uint8_t reg, uint8_t *dst, uint16_t len)
{
    return bus->xfer(bus->ctx, address, &reg, 1, dst, len) == 0;
}

static bool write_reg(const i2c_bus_t *bus, uint8_t address, uint8_t reg, uint8_t value)
{
    const uint8_t w[2] = {reg, value};
    return bus->xfer(bus->ctx, address, w, 2, 0, 0) == 0;
}

bool imu_init(const i2c_bus_t *bus, void (*delay_ms)(uint32_t ms), uint8_t *address)
{
    static const uint8_t CANDIDATES[2] = {0x68, 0x69};
    uint8_t found = 0;
    for (int i = 0; i < 2 && found == 0u; i++) {
        uint8_t id = 0;
        if (read_regs(bus, CANDIDATES[i], REG_WHO_AM_I, &id, 1) && id == WHO_AM_I_VALUE) { found = CANDIDATES[i]; }
    }
    if (found == 0u) { return false; }

    if (!write_reg(bus, found, REG_PWR_MGMT_1, 0x80)) { return false; } /* device reset */
    delay_ms(100);
    for (unsigned i = 0; i < sizeof SETUP / sizeof SETUP[0]; i++) {
        uint8_t back = 0;
        if (!write_reg(bus, found, SETUP[i].reg, SETUP[i].value)) { return false; }
        if (!read_regs(bus, found, SETUP[i].reg, &back, 1) || back != SETUP[i].value) { return false; }
    }
    *address = found;
    return true;
}

static int16_t be16(const uint8_t *p) { return (int16_t)(uint16_t)(((uint16_t)p[0] << 8) | p[1]); }

bool imu_read(const i2c_bus_t *bus, uint8_t address, int16_t gyro[3], int16_t accel[3], int16_t *temperature)
{
    uint8_t raw[14];
    if (!read_regs(bus, address, REG_DATA, raw, sizeof raw)) { return false; }
    for (int i = 0; i < 3; i++) {
        accel[i] = be16(raw + 2 * i);
        gyro[i] = be16(raw + 8 + 2 * i);
    }
    *temperature = be16(raw + 6);
    return true;
}
