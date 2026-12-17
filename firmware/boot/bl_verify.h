/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* The bootloader's Ed25519 check (BL-7) and the public key built into it (07-bootloader, image header). */
#ifndef BL_VERIFY_H
#define BL_VERIFY_H

#include <stdbool.h>
#include <stdint.h>

/* A bl_verify_fn for bl_signature_check(). */
bool bl_verify_ed25519(const uint8_t signature[64], const uint8_t *msg, uint32_t len, const uint8_t public_key[32]);

/* All zero until the owner builds in their own key: then nothing can be activated. */
extern const uint8_t bl_public_key[32];

#endif
