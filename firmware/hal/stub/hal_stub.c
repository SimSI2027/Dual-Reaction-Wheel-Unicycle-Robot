/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Empty hardware calls, so that the firmware links for Cortex-M3 before the
 * hardware layer exists (scripts/budget.py: sizes and instruction counts).
 * Never part of a build for the robot.
 */
#include <string.h>

#include "hal.h"

void hal_safe_state(void) { }
void app_tick(void); /* app/main.c: on the robot the tick interrupt calls it */
static void (*volatile tick_vector)(void);

void hal_init(sup_boot_t *found)
{
    tick_vector = app_tick; /* keeps the tick in the linked program, as the vector table will */
    memset(found, 0, sizeof *found);
}
uint16_t hal_backup_read(uint8_t index) { (void)index; return 0; }
void hal_backup_write(uint8_t index, uint16_t value) { (void)index; (void)value; }
void hal_read_inputs(hal_inputs_t *in) { memset(in, 0, sizeof *in); }
void hal_write_motors(const sup_motor_out_t *m) { (void)m; }
void hal_watchdog_feed(void) { }
uint32_t hal_cycles(void) { return 0; }
uint32_t hal_cycles_to_us(uint32_t cycles) { return cycles / 72u; }
uint16_t hal_bt_receive(uint8_t *dst, uint16_t max) { (void)dst; (void)max; return 0; }
bool hal_bt_send(const uint8_t *data, uint16_t len) { (void)data; (void)len; return true; }
bool hal_usb_send(const uint8_t *data, uint16_t len) { (void)data; (void)len; return true; }
int hal_eeprom_read(uint16_t address, uint8_t *dst, uint16_t len) { (void)address; (void)dst; (void)len; return -1; }
int hal_eeprom_write_chunk(uint16_t address, const uint8_t *src, uint8_t len) { (void)address; (void)src; (void)len; return -1; }
bool hal_eeprom_busy(void) { return false; }
void hal_led(bool on) { (void)on; }
void hal_reset(void) { }
