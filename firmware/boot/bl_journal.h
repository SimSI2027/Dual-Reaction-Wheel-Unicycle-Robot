/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Boot state journal (07-bootloader BL-3): 16-byte records written one after
 * another into two flash pages. The newest record with a correct CRC is the
 * state. A power cut at any point leaves a readable state: either the one
 * before or the new one.
 *
 * Record, little-endian:
 *   0  u16 magic 0x4A42
 *   2  u16 sequence (newer when the signed 16-bit difference is positive)
 *   4  u8  confirmed slot (0, 1, 0xFF none)
 *   5  u8  slot on trial (0, 1, 0xFF none)
 *   6  u8  how often the trial slot was started
 *   7  u8  flags of the slot      8  u8  was: flags of slot B (3.9.0: there is one slot; kept, so that an old record still reads)
 *   9  5 bytes 0
 *   14 u16 CRC-16/CCITT-FALSE of bytes 0 to 13
 *
 * Only the bootloader writes. The firmware reads (bl_journal_scan) at most.
 */
#ifndef BL_JOURNAL_H
#define BL_JOURNAL_H

#include <stdbool.h>
#include <stdint.h>

#include "bl_layout.h"

#define BL_RECORD_SIZE     16u
#define BL_RECORDS_A_PAGE  (BL_PAGE_SIZE / BL_RECORD_SIZE) /* 128 */

#define BL_FLAG_BAD              1u /* failed its check or its trial; cleared only by a new upload */
#define BL_FLAG_NEVER_CONFIRMED  2u /* uploaded, not yet confirmed by itself */

typedef struct {
    uint16_t seq;
    uint8_t  confirmed;      /* BL_SLOT_A or BL_SLOT_NONE (an old record may name BL_SLOT_GONE: it is started no more) */
    uint8_t  trial;
    uint8_t  trial_starts;
    uint8_t  slot_flags[2];
} bl_state_t;

/* Flash access. All return 0 on success. program16: the half-word must be erased (0xFFFF) before. */
typedef struct {
    int (*read)(void *ctx, uint32_t address, uint8_t *dst, uint32_t len);
    int (*program16)(void *ctx, uint32_t address, uint16_t value);
    int (*erase_page)(void *ctx, uint32_t address);
    void *ctx;
} bl_flash_t;

typedef struct {
    bool       valid;        /* a state was found */
    bl_state_t state;
    uint8_t    page;         /* page holding the state, where the next record goes */
    uint16_t   next;         /* next free record in that page; BL_RECORDS_A_PAGE = full */
    bool       other_dirty;  /* the other page is not erased */
} bl_journal_t;

/* The state when nothing was ever written: no slot confirmed, none on trial. */
void bl_state_empty(bl_state_t *st);
void bl_state_encode(const bl_state_t *st, uint8_t raw[BL_RECORD_SIZE]);
bool bl_state_decode(const uint8_t raw[BL_RECORD_SIZE], bl_state_t *st);

int bl_journal_scan(const bl_flash_t *f, bl_journal_t *j);
/* Writes next as the new state (its sequence number is set here). Changes pages when one is full. */
int bl_journal_append(const bl_flash_t *f, bl_journal_t *j, const bl_state_t *next);
/* Erases the page that does not hold the state if it is not erased. At every boot, bootloader only. */
int bl_journal_tidy(const bl_flash_t *f, bl_journal_t *j);

#endif
