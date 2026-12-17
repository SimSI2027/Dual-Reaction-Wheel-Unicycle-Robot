/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H7: Ed25519 (RFC 8032, 7.1, tests 1 to 3) and the images pack_image.py makes.
 * Arguments: the packed images for slot A and slot B, signed with the RFC's
 * test key 1 (a public test key: never a real one).
 */
#include <string.h>

#include "bl_image.h"
#include "bl_verify.h"
#include "t.h"

static void unhex(const char *hex, uint8_t *out)
{
    while (*hex) {
        unsigned v;
        sscanf(hex, "%2x", &v);
        *out++ = (uint8_t)v;
        hex += 2;
    }
}

static const struct { const char *pub, *msg, *sig; uint32_t len; } VECTORS[3] = {
    {"d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
     "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
     "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b", 0},
    {"3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
     "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
     "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00", 1},
    {"fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
     "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac"
     "18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a", 2},
};

static void test_vectors(void)
{
    for (int v = 0; v < 3; v++) {
        uint8_t pub[32], msg[4] = {0}, sig[64];
        unhex(VECTORS[v].pub, pub);
        unhex(VECTORS[v].msg, msg);
        unhex(VECTORS[v].sig, sig);
        CHECK(bl_verify_ed25519(sig, msg, VECTORS[v].len, pub));
        for (int i = 0; i < 64; i++) {
            sig[i] ^= 1;
            CHECK(!bl_verify_ed25519(sig, msg, VECTORS[v].len, pub));
            sig[i] ^= 1;
        }
        CHECK(!bl_verify_ed25519(sig, msg, VECTORS[v].len + 1u, pub));
        pub[0] ^= 2;
        CHECK(!bl_verify_ed25519(sig, msg, VECTORS[v].len, pub));
    }
}

/* ---- a packed image, read as the bootloader reads a slot ---- */
static uint8_t slot_memory[BL_SLOT_SIZE];
static uint32_t slot_base;

static int slot_read(void *ctx, uint32_t address, uint8_t *dst, uint32_t len)
{
    (void)ctx;
    if (address < slot_base || address - slot_base + len > BL_SLOT_SIZE) { return -1; }
    memcpy(dst, slot_memory + (address - slot_base), len);
    return 0;
}

static void test_image(const char *path, uint8_t slot)
{
    uint8_t key[32], zero_key[32] = {0};
    bl_header_t header;
    FILE *f = fopen(path, "rb");
    CHECK(f != 0);
    if (!f) { return; }
    memset(slot_memory, 0xFF, sizeof slot_memory);
    size_t n = fread(slot_memory, 1, sizeof slot_memory, f);
    fclose(f);
    slot_base = bl_slot_base(slot);
    unhex(VECTORS[0].pub, key);

    CHECK_EQ(bl_slot_check(slot_read, 0, slot, &header), BL_IMG_OK);
    CHECK_EQ(header.image_size + BL_HEADER_SIZE, n);
    CHECK_EQ(header.version, 2u | 3u << 8 | 4u << 16);
    CHECK_EQ(header.build, 77u);
    CHECK_EQ(bl_signature_check(slot_memory, key, bl_verify_ed25519), BL_IMG_OK);
    CHECK_EQ(bl_signature_check(slot_memory, zero_key, bl_verify_ed25519), BL_IMG_KEY);
    CHECK_EQ(bl_signature_check(slot_memory, bl_public_key, bl_verify_ed25519), BL_IMG_KEY); /* none built in here */
    CHECK_EQ(bl_slot_check(slot_read, 0, (uint8_t)(1u - slot), &header) == BL_IMG_OK, 0);

    /* one changed byte anywhere: the slot check or the signature fails */
    for (size_t i = 0; i < n; i += i < BL_HEADER_SIZE ? 1u : 97u) {
        slot_memory[i] ^= 0x10;
        bl_img_result_t a = bl_slot_check(slot_read, 0, slot, &header);
        bl_img_result_t b = bl_signature_check(slot_memory, key, bl_verify_ed25519);
        CHECK(a != BL_IMG_OK || b != BL_IMG_OK);
        slot_memory[i] ^= 0x10;
    }

    /* header and hash made good again after a change: only the signature can tell */
    slot_memory[20] ^= 1; /* build number, a signed byte */
    CHECK_EQ(bl_signature_check(slot_memory, key, bl_verify_ed25519), BL_IMG_SIGNATURE);
}

int main(int argc, char **argv)
{
    test_vectors();
    CHECK_EQ(argc, 3);
    if (argc == 3) {
        test_image(argv[1], BL_SLOT_A);
        test_image(argv[2], BL_SLOT_B);
    }
    return t_done("verify");
}
