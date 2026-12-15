/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Empty bootloader hardware calls, so that the bootloader links for Cortex-M3
 * before its hardware layer exists (scripts/budget.py). The update protocol
 * (work plan T8) is not written: update mode here only checks a signature, so
 * that the verification code is counted in the size.
 */
#include <string.h>

#include "bl_decide.h"
#include "bl_image.h"
#include "bl_journal.h"
#include "bl_verify.h"

void boot_hal_safe_state(void) { }
void boot_hal_init(void) { }
uint16_t boot_hal_take_request(void) { return 0; }
bool boot_hal_reset_by_watchdog(void) { return false; }
bool boot_hal_reset_by_power_on(void) { return false; }
bool boot_hal_button_held_3s(void) { return false; }
void boot_hal_note_for_firmware(uint16_t info) { (void)info; }
void boot_hal_start_image(uint32_t vector_address) { (void)vector_address; }

static int read(void *c, uint32_t a, uint8_t *d, uint32_t n) { (void)c; memcpy(d, (const void *)(uintptr_t)a, n); return 0; }
static int program(void *c, uint32_t a, uint16_t v) { (void)c; *(volatile uint16_t *)(uintptr_t)a = v; return 0; }
static int erase(void *c, uint32_t a) { (void)c; (void)a; return 0; }
const bl_flash_t BOOT_FLASH = {read, program, erase, 0};

volatile uint8_t boot_stub_header[512];

void boot_update_mode(bl_journal_t *journal, bl_why_t why)
{
    (void)journal;
    (void)why;
    (void)bl_signature_check((const uint8_t *)boot_stub_header, bl_public_key, bl_verify_ed25519);
}
