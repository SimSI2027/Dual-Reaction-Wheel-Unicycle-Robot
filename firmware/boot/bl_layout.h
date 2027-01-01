/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Flash layout of 07-bootloader: 256 KB in 2 KB pages. 3.9.0 (F30): ONE slot over what were two of 110 KB. The robot only ever ran the first, the
 * second held nothing, and no update could reach it (no key is built in). What is lost: an update over Bluetooth can no longer keep the old program
 * as its way back; from "begin" on there is no program until the new one is whole (07-bootloader, BL-6).
 */
#ifndef BL_LAYOUT_H
#define BL_LAYOUT_H

#include <stdbool.h>
#include <stdint.h>

#define BL_PAGE_SIZE      2048u
#define BL_LOADER_BASE    0x08000000u  /* 32 KB, 16 pages */
#define BL_STATE_BASE     0x08008000u  /* boot state: two pages */
#define BL_STATE_PAGES    2u
#define BL_SLOT_A_BASE    0x08009000u  /* 220 KB, 110 pages: the one slot */
#define BL_SLOT_SIZE      0x00037000u
#define BL_FLASH_END      0x08040000u
#define BL_HEADER_SIZE    512u
#define BL_IMAGE_MAX      (BL_SLOT_SIZE - BL_HEADER_SIZE) /* 224 768 */
#define BL_RAM_BASE       0x20000000u
#define BL_RAM_END        0x2000C000u  /* 48 KB */

#define BL_SLOT_A         0u
#define BL_SLOT_GONE      1u     /* what was slot B: a number the journal and the protocol still know, and no slot */
#define BL_SLOT_NONE      0xFFu

static inline bool bl_is_slot(uint8_t slot) { return slot == BL_SLOT_A; }
static inline uint32_t bl_slot_base(uint8_t slot) { (void)slot; return BL_SLOT_A_BASE; }

#endif
