/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The sensor and EEPROM drivers against a simulated I2C device that sees only
 * the two pins: it watches the edges, acknowledges, and keeps its own memory.
 * The storage record then goes all the way through: storage, EEPROM driver,
 * bit-banged bus, simulated chip.
 */
#include <string.h>

#include "board_config.h"
#include "stm32f1/eeprom.h"
#include "stm32f1/imu.h"
#include "storage.h"
#include "t.h"

/* ---- the simulated device ---- */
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

static device_t dev;

static bool line_sda(void) { return dev.master_sda && dev.slave_sda; }

static void next_read_byte(void)
{
    dev.shift = dev.mem[dev.pointer++ % sizeof dev.mem];
    dev.bits = 0;
    dev.state = READ;
    dev.slave_sda = (dev.shift & 0x80u) != 0u;
}

static void rising_scl(void)
{
    if (dev.state == ADDRESS || dev.state == WRITE) {
        dev.shift = (uint8_t)(((unsigned)dev.shift << 1) | (line_sda() ? 1u : 0u));
        dev.bits++;
    } else if (dev.state == ACK_IN) {
        dev.after_ack = line_sda() ? IDLE : READ;
    }
}

static void falling_scl(void)
{
    switch (dev.state) {
    case ADDRESS:
        if (dev.bits < 8) { break; }
        if (dev.absent || (dev.shift >> 1) != dev.address || dev.busy_probes > 0) {
            if ((dev.shift >> 1) == dev.address && dev.busy_probes > 0) { dev.busy_probes--; }
            dev.state = IDLE;
            break;
        }
        dev.after_ack = (dev.shift & 1u) ? READ : WRITE;
        if (!(dev.shift & 1u)) { dev.got_address_bytes = 0; dev.stored_in_this_write = false; }
        dev.slave_sda = false;
        dev.state = ACK_OUT;
        break;
    case WRITE:
        if (dev.bits < 8) { break; }
        if (dev.got_address_bytes < dev.address_bytes) {
            dev.pointer = dev.got_address_bytes == 0 ? dev.shift : (uint16_t)((dev.pointer << 8) | dev.shift);
            dev.got_address_bytes++;
            dev.write_first = dev.pointer;
        } else {
            if (dev.pointer / 8u != dev.write_first / 8u && dev.address_bytes == 2) { dev.chunk_crossings++; }
            if (dev.pointer != dev.read_only_reg || dev.read_only_reg == 0u) { dev.mem[dev.pointer % sizeof dev.mem] = dev.shift; }
            dev.pointer++;
            dev.writes_stored++;
            dev.stored_in_this_write = true;
        }
        dev.after_ack = WRITE;
        dev.slave_sda = false;
        dev.state = ACK_OUT;
        break;
    case ACK_OUT:
        dev.slave_sda = true;
        dev.bits = 0;
        dev.shift = 0;
        if (dev.after_ack == READ) { next_read_byte(); } else { dev.state = dev.after_ack; }
        break;
    case READ:
        dev.bits++;
        if (dev.bits < 8) {
            dev.slave_sda = (dev.shift & (0x80u >> dev.bits)) != 0u;
        } else {
            dev.slave_sda = true;
            dev.state = ACK_IN;
        }
        break;
    case ACK_IN:
        if (dev.after_ack == READ) { next_read_byte(); } else { dev.state = IDLE; }
        break;
    default:
        break;
    }
}

static void pin_scl(void *c, bool high)
{
    (void)c;
    if (high == dev.master_scl) { return; }
    dev.master_scl = high;
    if (dev.stretch_forever) { return; }
    if (high) { rising_scl(); } else { falling_scl(); }
}

static void pin_sda(void *c, bool high)
{
    (void)c;
    bool before = line_sda();
    dev.master_sda = high;
    if (!dev.master_scl || before == line_sda()) { return; }
    if (before) { /* start */
        dev.state = ADDRESS;
        dev.bits = 0;
        dev.shift = 0;
        dev.slave_sda = true;
    } else {      /* stop */
        if (dev.state != IDLE && dev.stored_in_this_write) { dev.busy_probes = dev.busy_after_write; dev.stored_in_this_write = false; }
        dev.state = IDLE;
    }
}

static bool read_scl(void *c) { (void)c; return dev.master_scl && !dev.stretch_forever; }
static bool read_sda(void *c) { (void)c; return line_sda(); }
static long half_bits;
static void half_bit(void *c) { (void)c; half_bits++; }

static softi2c_pins_t pins = {pin_scl, pin_sda, read_scl, read_sda, half_bit, 0};
static const i2c_bus_t BUS = {softi2c_xfer, &pins};

static uint32_t waited_ms;
static void delay_ms(uint32_t ms) { waited_ms += ms; }

static void device(uint8_t address, int address_bytes)
{
    memset(&dev, 0, sizeof dev);
    dev.address = address;
    dev.address_bytes = address_bytes;
    dev.master_scl = dev.master_sda = dev.slave_sda = true;
    waited_ms = 0;
}

static void test_imu(void)
{
    uint8_t address = 0;
    int16_t gyro[3] = {1, 1, 1}, accel[3] = {1, 1, 1};

    for (uint8_t a = 0x68; a <= 0x69; a++) {
        device(a, 1);
        dev.mem[0x75] = 0x68;
        CHECK(imu_init(&BUS, delay_ms, &address));
        CHECK_EQ(address, a);
        CHECK(waited_ms >= 100);
        CHECK(dev.mem[0x6B] == 0x01 && dev.mem[0x19] == 4 && dev.mem[0x1A] == 2 && dev.mem[0x1B] == 0x18 && dev.mem[0x1C] == 0);
        CHECK_EQ(dev.mem[0x38], 1);
    }

    device(0x68, 1); dev.mem[0x75] = 0x70;                 /* another chip */
    CHECK(!imu_init(&BUS, delay_ms, &address));
    CHECK_EQ(dev.writes_stored, 0);                         /* it is not written to */
    device(0x68, 1); dev.absent = true;
    CHECK(!imu_init(&BUS, delay_ms, &address));
    device(0x68, 1); dev.mem[0x75] = 0x68; dev.read_only_reg = 0x1B;  /* a setting that does not take */
    CHECK(!imu_init(&BUS, delay_ms, &address));

    device(0x68, 1);
    static const uint8_t DATA[14] = {0x40, 0x00, 0xFF, 0xFE, 0x80, 0x00, 0x12, 0x34, 0x00, 0x10, 0x7F, 0xFF, 0xFF, 0xFF};
    memcpy(&dev.mem[0x3B], DATA, sizeof DATA);
    CHECK(imu_read(&BUS, 0x68, gyro, accel));
    CHECK(accel[0] == 16384 && accel[1] == -2 && accel[2] == -32768);
    CHECK(gyro[0] == 16 && gyro[1] == 32767 && gyro[2] == -1);
    dev.absent = true;
    CHECK(!imu_read(&BUS, 0x68, gyro, accel));
    CHECK(gyro[0] == 16 && accel[0] == 16384);              /* unchanged */
}

static void test_bus_faults(void)
{
    uint8_t b = 0, reg = 0;
    device(0x68, 1);
    dev.stretch_forever = true;                             /* the clock is held low: gives up */
    half_bits = 0;
    CHECK(softi2c_xfer(&pins, 0x68, &reg, 1, &b, 1) != 0);
    CHECK(half_bits < 2000);
    dev.stretch_forever = false;

    /* a reset left the device in the middle of a byte: it holds the data line */
    device(0x68, 1);
    dev.mem[0] = 0x00;
    dev.pointer = 0;
    next_read_byte();
    CHECK(!line_sda());
    CHECK(softi2c_xfer(&pins, 0x68, &reg, 1, &b, 1) != 0);
    softi2c_recover(&pins);
    CHECK(line_sda());
    CHECK_EQ(softi2c_xfer(&pins, 0x68, &reg, 1, &b, 1), 0);
}

static int ee_read(void *c, uint16_t a, uint8_t *d, uint16_t n) { (void)c; return eeprom_read(&BUS, a, d, n); }
static int ee_write(void *c, uint16_t a, const uint8_t *s, uint8_t n) { (void)c; return eeprom_write_chunk(&BUS, a, s, n); }
static bool ee_busy(void *c) { (void)c; return eeprom_busy(&BUS); }
static const storage_dev_t EEPROM = {ee_read, ee_write, ee_busy, 0};

static void test_eeprom(void)
{
    uint8_t data[64], back[64];
    device(BOARD_EEPROM_ADDRESS, 2);
    dev.busy_after_write = 5;
    memset(dev.mem, 0xFF, sizeof dev.mem);
    for (int i = 0; i < 64; i++) { data[i] = (uint8_t)(i * 7 + 1); }

    CHECK_EQ(eeprom_write_chunk(&BUS, 0x0120, data, 8), 0);
    CHECK(eeprom_busy(&BUS));                               /* in its write cycle */
    int polls = 1;
    while (eeprom_busy(&BUS)) { polls++; }
    CHECK_EQ(polls, 5);
    CHECK_EQ(eeprom_read(&BUS, 0x0120, back, 8), 0);
    CHECK(memcmp(back, data, 8) == 0 && dev.mem[0x0120] == data[0] && dev.mem[0x0128] == 0xFF);

    /* never over an 8-byte boundary, never more than 8, never nothing */
    int stored = dev.writes_stored;
    CHECK(eeprom_write_chunk(&BUS, 0x0124, data, 8) != 0);
    CHECK(eeprom_write_chunk(&BUS, 0x0100, data, 9) != 0);
    CHECK(eeprom_write_chunk(&BUS, 0x0100, data, 0) != 0);
    CHECK_EQ(dev.writes_stored, stored);
    CHECK_EQ(eeprom_write_chunk(&BUS, 0x0124, data, 4), 0);
    while (eeprom_busy(&BUS)) { }

    dev.absent = true;
    CHECK(eeprom_read(&BUS, 0, back, 1) != 0);
    CHECK(eeprom_busy(&BUS));
}

static void test_storage_over_the_wires(void)
{
    storage_image_t image;
    settings_t s;
    uint32_t ms = 0;
    storage_status_t r;

    device(BOARD_EEPROM_ADDRESS, 2);
    dev.busy_after_write = 3;
    memset(dev.mem, 0xFF, sizeof dev.mem);
    settings_init();
    storage_load(&EEPROM, &image);
    CHECK(image.answered && !image.valid);
    storage_init(&image);
    settings_defaults(&s);
    s.zero_roll_cd = 333;
    storage_save_begin(&EEPROM, &s);
    do { r = storage_save_step(ms++); } while (r == STORAGE_WORKING && ms < 1000);
    CHECK_EQ(r, STORAGE_SAVED);
    CHECK_EQ(dev.chunk_crossings, 0);
    CHECK(dev.mem[96] == 'U' && dev.mem[97] == '2' && dev.mem[95] == 0xFF && dev.mem[160] == 0xFF);
    settings_init();
    storage_load(&EEPROM, &image);
    CHECK(image.answered && image.valid && image.settings.zero_roll_cd == 333);
}

int main(void)
{
    test_imu();
    test_bus_faults();
    test_eeprom();
    test_storage_over_the_wires();
    return t_done("drivers");
}
