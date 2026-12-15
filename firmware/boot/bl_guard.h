/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * BL-6: where the bootloader's flash driver may erase and program at all: the
 * two boot-state pages and the one slot opened for an update. The driver asks
 * before every single operation; nothing above it can reach another address.
 */
#ifndef BL_GUARD_H
#define BL_GUARD_H

#include <stdbool.h>

#include "bl_layout.h"

static inline bool bl_guard_allows(uint8_t open_slot, uint32_t address)
{
    if (address >= BL_STATE_BASE && address < BL_STATE_BASE + BL_STATE_PAGES * BL_PAGE_SIZE) { return true; }
    if (open_slot != BL_SLOT_A && open_slot != BL_SLOT_B) { return false; }
    return address >= bl_slot_base(open_slot) && address < bl_slot_base(open_slot) + BL_SLOT_SIZE;
}

#endif
