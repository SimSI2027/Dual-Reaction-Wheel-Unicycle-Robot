/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Image check of the update bootloader (07-bootloader: image header, "At
 * every reset" step 6, BL-7). Pure logic over a read function, so the same
 * file runs on the PC and in the bootloader.
 */
#ifndef BL_IMAGE_H
#define BL_IMAGE_H

#include <stdbool.h>
#include <stdint.h>

#include "bl_layout.h"

/* Also the code sent with "failed" in the update protocol. */
typedef enum {
    BL_IMG_OK = 0,
    BL_IMG_HEADER_CRC = 1,
    BL_IMG_MAGIC = 2,
    BL_IMG_HEADER_FORMAT = 3,  /* header version, header size or a byte that must be 0 */
    BL_IMG_SIZE = 4,
    BL_IMG_ADDRESS = 5,        /* built for the other slot */
    BL_IMG_HASH = 6,
    BL_IMG_SIGNATURE = 7,
    BL_IMG_KEY = 8,            /* signed with a key this bootloader does not hold, or no key built in */
    BL_IMG_VECTORS = 9,        /* stack pointer or reset vector outside RAM or the slot */
    BL_IMG_READ = 10
} bl_img_result_t;

typedef struct {
    uint32_t image_size;
    uint32_t vector_address;
    uint32_t version;          /* major, minor, patch, 0 from the low byte up */
    uint32_t build;
    uint8_t  sha256[32];
    uint8_t  signature[64];
    uint8_t  key_id[4];
} bl_header_t;

/* Returns 0 on success. */
typedef int (*bl_read_fn)(void *ctx, uint32_t address, uint8_t *dst, uint32_t len);
/* Ed25519: true if the signature of msg by this public key is valid. */
typedef bool (*bl_verify_fn)(const uint8_t signature[64], const uint8_t *msg, uint32_t len, const uint8_t public_key[32]);

/* Header alone: CRC, magic, format, size, slot address. */
bl_img_result_t bl_header_check(const uint8_t raw[BL_HEADER_SIZE], uint8_t slot, bl_header_t *out);

/* Step 6, before a slot is started: header, vectors, SHA-256 of the image. */
bl_img_result_t bl_slot_check(bl_read_fn read, void *ctx, uint8_t slot, bl_header_t *out);

/* BL-7, at "end" of an update: the signature over header bytes 0 to 55 by the built-in key. */
bl_img_result_t bl_signature_check(const uint8_t raw[BL_HEADER_SIZE], const uint8_t public_key[32], bl_verify_fn verify);

#endif
