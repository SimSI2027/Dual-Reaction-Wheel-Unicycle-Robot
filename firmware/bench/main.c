/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The bench program on the chip. Same clocks, sensor, encoders, links and 5 ms
 * rhythm as the firmware, from the same files; no control, no supervisor, no
 * flash writing. With BENCH_MOTORS it can give single pushes (bench_motor.c);
 * without, every motor pin stays where the safe state put it.
 */
#include <string.h>

#include "bench.h"
#include "board_config.h"
#include "stm32f1/chip.h"
#include "stm32f1/i2c.h"
#include "stm32f1/imu.h"
#include "stm32f1/regs.h"
#include "stm32f1/serial.h"
#include "stm32f1/ticker.h"
#include "stm32f1/wiring.h"
#ifdef BENCH_MOTORS
#include "bench_motor.h"
#endif

static uint8_t sensor_address;
static bool sensor_ok;
static uint16_t last_count[3], took_us;

static void delay_ms(uint32_t ms) { while (ms-- > 0u) { chip_wait_us(1000); } }
static uint16_t most_16(uint32_t v) { return v > 0xFFFFu ? 0xFFFFu : (uint16_t)v; }

void app_tick(void)
{
    const uint32_t from = chip_cycles();
    uint8_t rx[32];
    bench_in_t in;
    bench_motor_t out;

    memset(&in, 0, sizeof in);
    in.sample = sensor_ok && !ticker_silent() && imu_read(&SENSOR_BUS, sensor_address, in.gyro, in.accel, &in.temperature);
    for (int i = 0; i < 3; i++) {
        const uint16_t count = wiring_count(i); /* in the order of bench_which_t */
        in.turned[i] = (int16_t)(uint16_t)(count - last_count[i]);
        last_count[i] = count;
    }
    in.battery_mv = wiring_battery_mv();
    in.gap_us = most_16(ticker_gap_us());
    in.took_us = took_us;
    in.false_edges = ticker_false_edges();
    in.rx = rx;
    in.rx_len = serial_bt_receive(rx, sizeof rx);

    bench_tick(&in, &out);
#ifdef BENCH_MOTORS
    bench_motor_write(&out);
#endif
    chip_watchdog_feed();
    took_us = most_16((chip_cycles() - from) / (chip_clock_hz() / 1000000u));
}

uint32_t bench_lock(void) { return chip_lock(); }
void     bench_unlock(uint32_t before) { chip_unlock(before); }
bool     bench_send_usb(const uint8_t *data, uint16_t len) { return serial_usb_send(data, len); }
bool     bench_send_bt(const uint8_t *data, uint16_t len) { return serial_bt_send(data, len); }

int bench_eeprom_read(uint8_t address, uint16_t at, uint8_t *dst, uint16_t len)
{
    const uint8_t where[2] = {(uint8_t)(at >> 8), (uint8_t)at};
    return EEPROM_BUS.xfer(EEPROM_BUS.ctx, address, where, len > 0u ? 2u : 0u, dst, len);
}

int main(void)
{
    bench_start_t found = {.motors = false};
    chip_safe_state(); /* HW-9 */
    ticker_init();
    found.clock_ok = chip_clock_crystal();
    /* Only read: the flag then stays until the power goes, and no other reset ends the lockout. */
    found.by_watchdog = (rd32(RCC_CSR) & CSR_IWDGRSTF) != 0u;

    set32(RCC_APB2ENR, APB2_AFIO | APB2_GPIO(PORT_A) | APB2_GPIO(PORT_B) | APB2_GPIO(PORT_C) | APB2_GPIO(PORT_D));
    set32(RCC_APB1ENR, APB1_TIM2 | APB1_TIM4 | APB1_TIM5 | APB1_TIM6);
    wr32(AFIO_MAPR, MAPR_JTAG_OFF | MAPR_TIM2_PARTIAL_1);
#ifdef BENCH_MOTORS
    found.motors = true;
    bench_motor_init();
#endif
    wiring_encoders_start();
    wiring_battery_start();
    serial_bt_start();
    serial_usb_start();
    chip_pin_mode(BOARD_IMU_READY_PIN, PIN_INPUT);
    wiring_buses_start();
    sensor_ok = found.sensor_ok = imu_init(&SENSOR_BUS, delay_ms, &sensor_address);

    bench_init(&found);
    ticker_start();
    for (;;) { bench_loop(ticker_millis()); }
}
