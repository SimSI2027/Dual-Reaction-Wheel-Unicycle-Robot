/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * What the firmware and the bootloader both need from the chip: the safe
 * state, pins, clocks, time, backup registers, reset. Nothing in here can
 * switch a motor on (BL-2, SF-19).
 */
#ifndef FW_CHIP_H
#define FW_CHIP_H

#include <stdbool.h>
#include <stdint.h>

/*
 * HW-9, SF-11: both enables to their off level, then every PWM pin low, all as
 * ordinary outputs. Works from any state, also with the timers running; needs
 * no clock set up and no memory initialised. While the reaction wheels' enable
 * level is an open point (O3) their enable pin stays an input, as after reset.
 */
void chip_safe_state(void);

/* Pins, named as in board_config.h; mode: a PIN_ value of regs.h. */
void chip_pin_mode(int pin, uint32_t mode);
void chip_pin_write(int pin, bool high);
bool chip_pin_read(int pin);

/* HW-1. Crystal good: 72 MHz, true. Otherwise 64 MHz from the internal oscillator, false. At most about 60 ms. */
bool chip_clock_crystal(void);
/* 64 MHz from the internal oscillator (BL-2). */
void chip_clock_internal(void);
/* Back to the 8 MHz the chip starts with. */
void chip_clock_as_after_reset(void);
uint32_t chip_clock_hz(void); /* of the core, APB2 and all timers; APB1 runs at half of it */

/* The cycle counter (TM-6): 32 bits, wraps. */
void     chip_cycles_start(void);
uint32_t chip_cycles(void);
void     chip_wait_us(uint32_t us); /* at most 1 s at a time */

void     chip_backup_open(void);
uint16_t chip_backup_read(uint8_t index);
void     chip_backup_write(uint8_t index, uint16_t value);

typedef struct { bool watchdog, power_on; } chip_reset_cause_t;
chip_reset_cause_t chip_take_reset_cause(void); /* reads the flags and clears them: whoever reads first must pass them on */

/* The independent watchdog, 40 kHz nominal (30 to 60). It cannot be stopped again. At most 6500 ms. */
void chip_watchdog(uint32_t ms);
void chip_watchdog_feed(void);

void chip_reset(void);

/* Masks every interrupt and returns what was set before. */
uint32_t chip_lock(void);
void     chip_unlock(uint32_t before);

#endif
