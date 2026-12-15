/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The saved settings (06-storage): a 64-byte record in two slots of a 24-series
 * EEPROM, slot A at 96 to 159 and slot B at 160 to 223 (ST-1, ST-2). Reading
 * never writes (ST-3). A save writes the slot not in use, in 8-byte chunks, one
 * per call, and reads it back before it counts (ST-4, ST-5).
 *
 * The device is three functions, so the same code runs on the PC.
 */
#ifndef STORAGE_H
#define STORAGE_H

#include "modules.h"

#define STORAGE_RECORD_SIZE  64u
#define STORAGE_SLOT_A       96u
#define STORAGE_SLOT_B       160u
#define STORAGE_CHUNK        8u
#define STORAGE_BUSY_MS      25u   /* a chunk's write cycle: 5 ms by the datasheets; then the save failed */

typedef struct {
    int  (*read)(void *ctx, uint16_t address, uint8_t *dst, uint16_t len);              /* 0 = done */
    int  (*write_chunk)(void *ctx, uint16_t address, const uint8_t *src, uint8_t len); /* 0 = accepted */
    bool (*busy)(void *ctx);                                                           /* in its write cycle */
    void *ctx;
} storage_dev_t;

/* What the chip held at power-on. */
typedef struct {
    bool       answered;    /* false: no chip (Q5: a warning, built-in settings, no saving) */
    bool       valid;       /* a slot with a good record */
    uint8_t    slot;        /* 0 = A, 1 = B */
    uint16_t   sequence;
    settings_t settings;    /* if valid */
} storage_image_t;

typedef enum { STORAGE_IDLE = 0, STORAGE_WORKING = 1, STORAGE_SAVED = 2, STORAGE_FAILED = 3 } storage_status_t;

void storage_encode(const settings_t *s, uint16_t sequence, uint8_t raw[STORAGE_RECORD_SIZE]);
/* False: wrong magic, layout, length or CRC, or a value out of bounds. */
bool storage_decode(const uint8_t raw[STORAGE_RECORD_SIZE], settings_t *s, uint16_t *sequence);

void storage_load(const storage_dev_t *dev, storage_image_t *out);

/* The module's state, after settings_init(): the image's values come into use. */
void     storage_init(const storage_image_t *image);
/* Flags 1, 2 and 4 for the settings now in use (02-protocol). */
uint16_t storage_flags(const settings_t *in_use);
void     storage_save_begin(const storage_dev_t *dev, const settings_t *s);
/* One step of a save: at most one chunk written or read. SAVED and FAILED are reported once. */
storage_status_t storage_save_step(uint32_t now_ms);

#endif
