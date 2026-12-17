/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "bl_verify.h"

#include "ed25519/monocypher-ed25519.h"

#include "bl_key.h"

const uint8_t bl_public_key[32] = BL_PUBLIC_KEY_INIT;

bool bl_verify_ed25519(const uint8_t signature[64], const uint8_t *msg, uint32_t len, const uint8_t public_key[32])
{
    return crypto_ed25519_check(signature, public_key, msg, len) == 0;
}
