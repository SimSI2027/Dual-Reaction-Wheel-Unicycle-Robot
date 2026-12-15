/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "bl_image.h"

#include <string.h>

#include "crc.h"
#include "sha256.h"

#define SIGNED_BYTES 56u

static uint32_t le32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

bl_img_result_t bl_header_check(const uint8_t raw[BL_HEADER_SIZE], uint8_t slot, bl_header_t *out)
{
    if (slot != BL_SLOT_A && slot != BL_SLOT_B) { return BL_IMG_ADDRESS; }
    if (crc32_ieee(raw, BL_HEADER_SIZE - 4u) != le32(&raw[BL_HEADER_SIZE - 4u])) { return BL_IMG_HEADER_CRC; }
    if (memcmp(raw, "UBL2", 4) != 0) { return BL_IMG_MAGIC; }
    if (raw[4] != 1u || raw[5] != 0u || raw[6] != (BL_HEADER_SIZE & 0xFFu) || raw[7] != (BL_HEADER_SIZE >> 8)) {
        return BL_IMG_HEADER_FORMAT;
    }
    for (uint32_t i = 124; i < BL_HEADER_SIZE - 4u; i++) {
        if (raw[i] != 0u) { return BL_IMG_HEADER_FORMAT; }
    }
    out->image_size = le32(&raw[8]);
    out->vector_address = le32(&raw[12]);
    out->version = le32(&raw[16]);
    out->build = le32(&raw[20]);
    memcpy(out->sha256, &raw[24], 32);
    memcpy(out->signature, &raw[56], 64);
    memcpy(out->key_id, &raw[120], 4);
    if (out->image_size == 0u || (out->image_size & 3u) != 0u || out->image_size > BL_IMAGE_MAX) { return BL_IMG_SIZE; }
    if (out->vector_address != bl_slot_base(slot) + BL_HEADER_SIZE) { return BL_IMG_ADDRESS; }
    return BL_IMG_OK;
}

bl_img_result_t bl_slot_check(bl_read_fn read, void *ctx, uint8_t slot, bl_header_t *out)
{
    uint8_t buf[BL_HEADER_SIZE];
    uint8_t digest[32];
    sha256_t sha;
    uint32_t base;
    bl_img_result_t r;

    if (slot != BL_SLOT_A && slot != BL_SLOT_B) { return BL_IMG_ADDRESS; }
    base = bl_slot_base(slot);
    if (read(ctx, base, buf, BL_HEADER_SIZE) != 0) { return BL_IMG_READ; }
    r = bl_header_check(buf, slot, out);
    if (r != BL_IMG_OK) { return r; }
    if (out->image_size < 8u) { return BL_IMG_SIZE; }

    sha256_init(&sha);
    for (uint32_t done = 0; done < out->image_size;) {
        uint32_t n = out->image_size - done;
        if (n > sizeof buf) { n = sizeof buf; }
        if (read(ctx, base + BL_HEADER_SIZE + done, buf, n) != 0) { return BL_IMG_READ; }
        if (done == 0u) {
            /* The first two words of the vector table: stack pointer and reset vector. */
            uint32_t sp = le32(&buf[0]);
            uint32_t reset = le32(&buf[4]);
            if (sp <= BL_RAM_BASE || sp > BL_RAM_END || (sp & 3u) != 0u) { return BL_IMG_VECTORS; }
            if ((reset & 1u) == 0u || reset < out->vector_address || reset >= out->vector_address + out->image_size) {
                return BL_IMG_VECTORS;
            }
        }
        sha256_update(&sha, buf, n);
        done += n;
    }
    sha256_final(&sha, digest);
    return memcmp(digest, out->sha256, 32) == 0 ? BL_IMG_OK : BL_IMG_HASH;
}

bl_img_result_t bl_signature_check(const uint8_t raw[BL_HEADER_SIZE], const uint8_t public_key[32], bl_verify_fn verify)
{
    uint8_t digest[32];
    uint8_t any = 0;
    sha256_t sha;

    for (int i = 0; i < 32; i++) { any |= public_key[i]; }
    if (any == 0u || verify == 0) { return BL_IMG_KEY; } /* no key built in: nothing can be activated */
    sha256_init(&sha);
    sha256_update(&sha, public_key, 32);
    sha256_final(&sha, digest);
    if (memcmp(digest, &raw[120], 4) != 0) { return BL_IMG_KEY; }
    return verify(&raw[56], raw, SIGNED_BYTES, public_key) ? BL_IMG_OK : BL_IMG_SIGNATURE;
}
