/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The flash driver, after the flash programming manual PM0075. Every single
 * operation first asks bl_guard_allows() (BL-6). The option bytes have a lock
 * of their own; its key appears nowhere in this project (HW-10).
 */
#include <string.h>

#include "bl_guard.h"
#include "boot_hal.h"
#include "stm32f1/chip.h"
#include "stm32f1/regs.h"

#define FLASH_KEYR   0x40022004u
#define FLASH_SR     0x4002200Cu
#define   SR_BSY     BIT(0)
#define   SR_PGERR   BIT(2)
#define   SR_WRPRTERR BIT(4)
#define   SR_EOP     BIT(5)
#define FLASH_CR     0x40022010u
#define   CR_PG      BIT(0)
#define   CR_PER     BIT(1)
#define   CR_STRT    BIT(6)
#define   CR_LOCK    BIT(7)
#define FLASH_AR     0x40022014u

#define PROGRAM_US   200u    /* datasheet: at most 70 us a half-word */
#define ERASE_US     100000u /* at most 40 ms a page */

static uint8_t open_slot = BL_SLOT_NONE;

void boot_flash_open_slot(void *ctx, uint8_t slot) { (void)ctx; open_slot = slot; }

static bool finished(uint32_t limit_us)
{
    const uint32_t from = chip_cycles(), limit = limit_us * (chip_clock_hz() / 1000000u);
    while ((rd32(FLASH_SR) & SR_BSY) != 0u) {
        if (chip_cycles() - from > limit) { return false; }
    }
    return true;
}

static void unlock(void)
{
    wr32(FLASH_KEYR, 0x45670123u);
    wr32(FLASH_KEYR, 0xCDEF89ABu);
}

/* Ends an operation: locked again, whatever happened. */
static int result(uint32_t limit_us)
{
    const bool ended = finished(limit_us);
    const uint32_t status = rd32(FLASH_SR);
    wr32(FLASH_CR, CR_LOCK);
    wr32(FLASH_SR, SR_PGERR | SR_WRPRTERR | SR_EOP);
    return ended && (status & (SR_PGERR | SR_WRPRTERR)) == 0u ? 0 : -1;
}

#ifdef FW_SIM_REGS
int  flash_copy(uint32_t address, uint8_t *dst, uint32_t len);
void flash_put16(uint32_t address, uint16_t value);
#else
static int flash_copy(uint32_t address, uint8_t *dst, uint32_t len) { memcpy(dst, (const void *)address, len); return 0; }
static void flash_put16(uint32_t address, uint16_t value) { *(volatile uint16_t *)address = value; }
#endif

static int flash_read(void *ctx, uint32_t address, uint8_t *dst, uint32_t len)
{
    (void)ctx;
    if (address < BL_LOADER_BASE || address >= BL_FLASH_END || len > BL_FLASH_END - address) { return -1; }
    /* (3.9.0, F30's attack: with one slot of 220 KB the check of an image of 140 KB, read piece by piece, takes 0.6 s of the watchdog's 2 at the loader's clock,
       but longer than 2 s at 8 MHz, should the clock's multiplier ever not lock: the loader would reset for ever and never start a good program. A read is no
       hang: each one feeds the watchdog. A loop that hangs without reading is still caught.) */
    boot_hal_feed();
    return flash_copy(address, dst, len);
}

static int flash_program16(void *ctx, uint32_t address, uint16_t value)
{
    uint8_t now[2];
    (void)ctx;
    if ((address & 1u) != 0u || !bl_guard_allows(open_slot, address)) { return -1; }
    if (flash_read(0, address, now, 2) != 0 || now[0] != 0xFFu || now[1] != 0xFFu) { return -1; }
    if (value == 0xFFFFu) { return 0; }
    if (!finished(ERASE_US)) { return -1; }
    unlock();
    wr32(FLASH_CR, CR_PG);
    flash_put16(address, value);
    return result(PROGRAM_US);
}

static int flash_erase_page(void *ctx, uint32_t address)
{
    (void)ctx;
    if ((address & (BL_PAGE_SIZE - 1u)) != 0u || !bl_guard_allows(open_slot, address)) { return -1; }
    if (!finished(ERASE_US)) { return -1; }
    unlock();
    wr32(FLASH_CR, CR_PER);
    wr32(FLASH_AR, address);
    wr32(FLASH_CR, CR_PER | CR_STRT);
    return result(ERASE_US);
}

const bl_flash_t BOOT_FLASH = {flash_read, flash_program16, flash_erase_page, 0};
