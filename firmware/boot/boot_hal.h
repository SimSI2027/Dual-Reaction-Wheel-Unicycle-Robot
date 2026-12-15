/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * What the bootloader needs from the chip. No motor function except the safe
 * state (BL-2, SF-19), no sensor, no EEPROM, no interrupt.
 */
#ifndef BOOT_HAL_H
#define BOOT_HAL_H

#include "bl_decide.h"
#include "bl_journal.h"

void     boot_hal_safe_state(void);           /* HW-9: first action */
void     boot_hal_init(void);                 /* internal oscillator, Bluetooth serial, LED, a watchdog of 2 s */
uint16_t boot_hal_take_request(void);         /* reads the request word and clears it at once */
bool     boot_hal_reset_by_watchdog(void);    /* from the reset flags, which boot_hal_init() has read and cleared */
bool     boot_hal_reset_by_power_on(void);
bool     boot_hal_button_held_3s(void);       /* returns at once if it is not pressed */
void     boot_hal_note_for_firmware(uint16_t info); /* backup register 2 (core/boot_info.h) */
void     boot_hal_start_image(uint32_t vector_address); /* peripherals to reset state, vector table, stack, jump */
void     boot_hal_feed(void);
uint32_t boot_hal_millis(void);               /* call at least once a minute */
void     boot_hal_led(bool on);
uint16_t boot_hal_receive(void *ctx, uint8_t *dst, uint16_t max);
void     boot_hal_send(void *ctx, const uint8_t *data, uint16_t len); /* waits for the frame before it, at most 0.2 s */
uint32_t boot_hal_chip_id(void);
uint16_t boot_hal_flash_kb(void);
void     boot_hal_reset(void);

/* boot_flash.c: the only code in this project that erases or programs flash (SF-16). */
extern const bl_flash_t BOOT_FLASH;
void boot_flash_open_slot(void *ctx, uint8_t slot); /* BL-6, bl_guard.h: nothing else but the boot state can be changed */

void boot_update_mode(bl_journal_t *journal, bool rolled_back); /* boot_update.c: BL-5 to BL-8; ends in a reset */

#endif
