/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* Flash layout of 07-bootloader: 256 KB in 2 KB pages. */
#ifndef BL_LAYOUT_H
#define BL_LAYOUT_H

#include <stdint.h>

#define BL_PAGE_SIZE      2048u
#define BL_LOADER_BASE    0x08000000u  /* 32 KB, 16 pages */
#define BL_STATE_BASE     0x08008000u  /* boot state: two pages */
#define BL_STATE_PAGES    2u
#define BL_SLOT_A_BASE    0x08009000u  /* 110 KB, 55 pages */
#define BL_SLOT_B_BASE    0x08024800u  /* 110 KB, 55 pages */
#define BL_SLOT_SIZE      0x0001B800u
#define BL_FLASH_END      0x08040000u
#define BL_HEADER_SIZE    512u
#define BL_IMAGE_MAX      (BL_SLOT_SIZE - BL_HEADER_SIZE) /* 112 128 */
#define BL_RAM_BASE       0x20000000u
#define BL_RAM_END        0x2000C000u  /* 48 KB */

#define BL_SLOT_A         0u
#define BL_SLOT_B         1u
#define BL_SLOT_NONE      0xFFu

static inline uint32_t bl_slot_base(uint8_t slot) { return slot == BL_SLOT_A ? BL_SLOT_A_BASE : BL_SLOT_B_BASE; }

#endif
