/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* SHA-256, written from FIPS 180-4. */
#ifndef FW_SHA256_H
#define FW_SHA256_H

#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t h[8];
    uint64_t total;      /* bytes taken in */
    uint8_t  block[64];
    uint8_t  fill;
} sha256_t;

void sha256_init(sha256_t *s);
void sha256_update(sha256_t *s, const uint8_t *data, size_t len);
void sha256_final(sha256_t *s, uint8_t digest[32]);

#endif
