/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Everything the firmware needs from the board. Implemented once for the
 * STM32F103RC at register level (firmware/hal/stm32f1/: no vendor library, own
 * start-up code with our own handler names). The host test H4 runs that same
 * code on a simulated register map.
 *
 * What is NOT here, on purpose: any function that unlocks, erases or writes
 * the MCU's flash or its option bytes (SF-16, HW-10). The firmware cannot
 * write flash because it holds no code that does; a test greps for it.
 */
#ifndef FW_HAL_H
#define FW_HAL_H

#include <stdbool.h>
#include <stdint.h>

#include "supervisor.h"

/* HW-9: both enables to their off level, every PWM pin low. The first thing after reset, before any clock change. */
void hal_safe_state(void);

/* Clocks (HW-1), timers, links, sensor, EEPROM, watchdog. Reports what it found for sup_init(). */
void hal_init(sup_boot_t *found);

/*
 * The last step of the start, once everything the tick uses is ready: from here app_tick() (app/main.c) runs every
 * 5 ms in an interrupt, and the watchdog of 50 ms runs, fed by complete ticks only (SF-10).
 */
void hal_start_tick(void);
uint32_t hal_millis(void); /* since hal_start_tick() */
/* Keep the tick out for a moment, at most some tens of microseconds. hal_lock() returns what hal_unlock() wants back. */
uint32_t hal_lock(void);
void     hal_unlock(uint32_t before);

/*
 * Backup registers: they survive a reset, not a power cut (06-storage, 07-bootloader). Register 3 is also the
 * watchdog lockout of SF-10: not 0 = no start until a power-on reset (sup_watchdog_count).
 */
enum { HAL_BKP_REQUEST = 1, HAL_BKP_BOOT_INFO = 2, HAL_BKP_WATCHDOG_COUNT = 3 };
uint16_t hal_backup_read(uint8_t index);
void     hal_backup_write(uint8_t index, uint16_t value);

/* The tick: called from the data-ready interrupt, or by the 1 kHz timer when the sensor stays silent for 6 ms. */
typedef struct {
    bool     sample_new;
    bool     false_edge;                      /* since the last tick: an edge on the ready line too early to be a sample */
    int16_t  gyro[3], accel[3];
    int16_t  temperature;                     /* the sensor's own, raw */
    int16_t  enc_fly_a, enc_fly_b, enc_drive; /* signed 16-bit difference since the last read (HW-7), signs from board_config.h */
    uint16_t battery_mv;                      /* converted in the background, filtered */
    uint16_t start_delay_us;                  /* how much more than 5 ms after the last one this tick started */
    bool     button_click;                    /* debounced, one per press */
} hal_inputs_t;
void     hal_read_inputs(hal_inputs_t *in);
void     hal_write_motors(const sup_motor_out_t *m); /* the only function that drives a motor pin */
void     hal_watchdog_feed(void);
uint32_t hal_cycles(void);                           /* DWT cycle counter (TM-6) */
uint32_t hal_cycles_to_us(uint32_t cycles);

/* Links: never block (PR-1). */
uint16_t hal_bt_receive(uint8_t *dst, uint16_t max); /* from the ring buffer; dropped bytes are counted */
bool     hal_bt_send(const uint8_t *data, uint16_t len);  /* DMA; false while the last one is still going */
bool     hal_usb_send(const uint8_t *data, uint16_t len); /* DMA; the USB receiver stays off (PR-2) */

/* EEPROM, on a bit-banged bus of its own (PB4 clock, PD2 data, address 0x50, two address bytes): one chunk of at most 8 bytes per call, aligned to 8 (ST-2); the main loop polls. */
int  hal_eeprom_read(uint16_t address, uint8_t *dst, uint16_t len);
int  hal_eeprom_write_chunk(uint16_t address, const uint8_t *src, uint8_t len);
bool hal_eeprom_busy(void);

void hal_led(bool on);
void hal_reset(void); /* system reset; the caller has put the motors in the safe state */

#endif
