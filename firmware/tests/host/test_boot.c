/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H7 (08-acceptance), the parts written in S2: SHA-256 and CRC-32 check
 * values, the image check with every way to be wrong, the boot-state journal
 * under a power cut after every flash operation, and every row of the
 * decision list "At every reset" (07-bootloader) with rollback.
 * Still owed (WORKPLAN): the update protocol and the Ed25519 vectors.
 */
#include <string.h>

#include "bl_decide.h"
#include "bl_image.h"
#include "bl_journal.h"
#include "crc.h"
#include "sha256.h"
#include "t.h"

/* ---- a flash that behaves like the real one, with a power switch ---- */

#define FLASH_SIZE (BL_FLASH_END - BL_LOADER_BASE)
static uint8_t flash[FLASH_SIZE];
static long ops_left = -1; /* flash operations until the power goes; -1 = it stays on */
static bool power_off;
static int erases;
static uint32_t rng_state = 0x1234ABCDu;

static uint32_t rng(void)
{
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 17;
    rng_state ^= rng_state << 5;
    return rng_state;
}

static int f_read(void *ctx, uint32_t address, uint8_t *dst, uint32_t len)
{
    (void)ctx;
    if (power_off || address < BL_LOADER_BASE || address + len > BL_FLASH_END) { return -1; }
    memcpy(dst, &flash[address - BL_LOADER_BASE], len);
    return 0;
}

static bool power_goes_now(void)
{
    if (power_off) { return true; }
    if (ops_left == 0) { power_off = true; return true; }
    if (ops_left > 0) { ops_left--; }
    return false;
}

static int f_program16(void *ctx, uint32_t address, uint16_t value)
{
    uint8_t *p = &flash[address - BL_LOADER_BASE];
    (void)ctx;
    if (power_off) { return -1; }
    CHECK((address & 1u) == 0u && address >= BL_STATE_BASE && address < BL_SLOT_A_BASE); /* BL-6: the journal stays in its pages */
    if (p[0] != 0xFFu || p[1] != 0xFFu) { return -1; } /* this flash programs erased half-words only */
    if (power_goes_now()) { /* torn: only some of the bits made it */
        uint16_t torn = (uint16_t)(value | (uint16_t)rng());
        p[0] = (uint8_t)torn;
        p[1] = (uint8_t)(torn >> 8);
        return -1;
    }
    p[0] = (uint8_t)value;
    p[1] = (uint8_t)(value >> 8);
    return 0;
}

static int f_erase(void *ctx, uint32_t address)
{
    uint8_t *p = &flash[(address - BL_LOADER_BASE) & ~(BL_PAGE_SIZE - 1u)];
    (void)ctx;
    if (power_off) { return -1; }
    CHECK(address >= BL_STATE_BASE && address < BL_SLOT_A_BASE);
    if (power_goes_now()) { /* a broken-off erase leaves anything */
        for (uint32_t i = 0; i < BL_PAGE_SIZE; i++) { p[i] = (uint8_t)(rng() | rng()); }
        return -1;
    }
    memset(p, 0xFF, BL_PAGE_SIZE);
    erases++;
    return 0;
}

static const bl_flash_t FLASH = {f_read, f_program16, f_erase, 0};

static void power_cycle(void)
{
    power_off = false;
    ops_left = -1;
}

/* ---- check values ---- */

static void sha_of(const char *text, uint8_t digest[32])
{
    sha256_t s;
    sha256_init(&s);
    sha256_update(&s, (const uint8_t *)text, strlen(text));
    sha256_final(&s, digest);
}

static void test_hashes(void)
{
    static const uint8_t ABC[32] = {0xba, 0x78, 0x16, 0xbf, 0x8f, 0x01, 0xcf, 0xea, 0x41, 0x41, 0x40, 0xde, 0x5d, 0xae, 0x22, 0x23,
                                    0xb0, 0x03, 0x61, 0xa3, 0x96, 0x17, 0x7a, 0x9c, 0xb4, 0x10, 0xff, 0x61, 0xf2, 0x00, 0x15, 0xad};
    static const uint8_t EMPTY[32] = {0xe3, 0xb0, 0xc4, 0x42, 0x98, 0xfc, 0x1c, 0x14, 0x9a, 0xfb, 0xf4, 0xc8, 0x99, 0x6f, 0xb9, 0x24,
                                      0x27, 0xae, 0x41, 0xe4, 0x64, 0x9b, 0x93, 0x4c, 0xa4, 0x95, 0x99, 0x1b, 0x78, 0x52, 0xb8, 0x55};
    static const uint8_t TWO_BLOCKS[32] = {0x24, 0x8d, 0x6a, 0x61, 0xd2, 0x06, 0x38, 0xb8, 0xe5, 0xc0, 0x26, 0x93, 0x0c, 0x3e, 0x60, 0x39,
                                           0xa3, 0x3c, 0xe4, 0x59, 0x64, 0xff, 0x21, 0x67, 0xf6, 0xec, 0xed, 0xd4, 0x19, 0xdb, 0x06, 0xc1};
    uint8_t d[32];
    sha_of("abc", d); CHECK(memcmp(d, ABC, 32) == 0); /* FIPS 180-4 */
    sha_of("", d); CHECK(memcmp(d, EMPTY, 32) == 0);
    sha_of("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq", d); CHECK(memcmp(d, TWO_BLOCKS, 32) == 0);
    CHECK_EQ(crc32_ieee((const uint8_t *)"123456789", 9), 0xCBF43926u);
}

/* ---- images ---- */

static void put32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24);
}

static void seal_header(uint8_t *h) { put32(h + BL_HEADER_SIZE - 4u, crc32_ieee(h, BL_HEADER_SIZE - 4u)); }

/* A good image of `size` bytes in a slot: vectors, body, header with hash and CRC. */
static void make_image(uint8_t slot, uint32_t size)
{
    uint8_t *h = &flash[bl_slot_base(slot) - BL_LOADER_BASE];
    uint8_t *image = h + BL_HEADER_SIZE;
    sha256_t s;
    for (uint32_t i = 0; i < size; i++) { image[i] = (uint8_t)rng(); }
    put32(image, BL_RAM_BASE + 0x2000u);                              /* stack pointer */
    put32(image + 4, bl_slot_base(slot) + BL_HEADER_SIZE + 0x101u);   /* reset vector, thumb */
    memset(h, 0, BL_HEADER_SIZE);
    memcpy(h, "UBL2", 4);
    h[4] = 1; h[6] = 0x00; h[7] = 0x02;
    put32(h + 8, size);
    put32(h + 12, bl_slot_base(slot) + BL_HEADER_SIZE);
    put32(h + 16, 0x00000002u); /* 2.0.0 */
    put32(h + 20, 7);
    sha256_init(&s); sha256_update(&s, image, size); sha256_final(&s, h + 24);
    seal_header(h);
}

static bl_img_result_t check(uint8_t slot)
{
    bl_header_t hdr;
    return bl_slot_check(f_read, 0, slot, &hdr);
}

static bool verify_yes(const uint8_t sig[64], const uint8_t *msg, uint32_t len, const uint8_t key[32])
{
    (void)sig; (void)msg; (void)key;
    return len == 56u;
}
static bool verify_no(const uint8_t sig[64], const uint8_t *msg, uint32_t len, const uint8_t key[32])
{
    (void)sig; (void)msg; (void)len; (void)key;
    return false;
}

static void test_image(void)
{
    uint8_t *a = &flash[BL_SLOT_A_BASE - BL_LOADER_BASE];
    uint8_t keep[BL_HEADER_SIZE + 16];
    bl_header_t hdr;
    memset(&hdr, 0, sizeof hdr);
    memset(flash, 0xFF, sizeof flash);
    power_cycle();

    CHECK_EQ(check(BL_SLOT_A), BL_IMG_HEADER_CRC); /* an erased slot */
    make_image(BL_SLOT_A, BL_IMAGE_MAX);           /* the largest that fits: the one slot to the last byte of the flash (3.9.0) */
    CHECK_EQ(bl_slot_check(f_read, 0, BL_SLOT_A, &hdr), BL_IMG_OK);
    CHECK(hdr.image_size == 224768u && BL_SLOT_A_BASE + BL_SLOT_SIZE == BL_FLASH_END);
    make_image(BL_SLOT_A, 60000);
    CHECK_EQ(bl_slot_check(f_read, 0, BL_SLOT_A, &hdr), BL_IMG_OK);
    CHECK(hdr.image_size == 60000 && hdr.vector_address == 0x08009200u && hdr.version == 2 && hdr.build == 7);
    CHECK_EQ(check(BL_SLOT_GONE), BL_IMG_ADDRESS); /* what was slot B is no slot */
    CHECK_EQ(check(2), BL_IMG_ADDRESS);

#define DAMAGED(change, reseal, want) \
    do { \
        memcpy(keep, a, sizeof keep); \
        change; \
        if (reseal) { seal_header(a); } \
        CHECK_EQ(check(BL_SLOT_A), (want)); \
        memcpy(a, keep, sizeof keep); \
        CHECK_EQ(check(BL_SLOT_A), BL_IMG_OK); \
    } while (0)

    DAMAGED(a[30] ^= 1, false, BL_IMG_HEADER_CRC);               /* a flipped bit in the header */
    DAMAGED(a[0] = 'X', true, BL_IMG_MAGIC);
    DAMAGED(a[4] = 2, true, BL_IMG_HEADER_FORMAT);               /* header version */
    DAMAGED(a[7] = 1, true, BL_IMG_HEADER_FORMAT);               /* header size */
    DAMAGED(a[200] = 1, true, BL_IMG_HEADER_FORMAT);             /* a byte that must be 0 */
    DAMAGED(put32(a + 8, 0), true, BL_IMG_SIZE);
    DAMAGED(put32(a + 8, 60002), true, BL_IMG_SIZE);             /* not a multiple of 4 */
    DAMAGED(put32(a + 8, BL_IMAGE_MAX + 4u), true, BL_IMG_SIZE); /* would run past the end of the flash */
    DAMAGED(put32(a + 12, 0x08024800u + BL_HEADER_SIZE), true, BL_IMG_ADDRESS); /* built for what was slot B */
    DAMAGED(put32(a + 8, 59996), true, BL_IMG_HASH);             /* a valid, wrong size */
    DAMAGED(a[24] ^= 0x80, true, BL_IMG_HASH);
    DAMAGED(a[BL_HEADER_SIZE + 12] ^= 1, false, BL_IMG_HASH);    /* one bit of the image */
    DAMAGED(put32(a + BL_HEADER_SIZE, 0x08001000u), false, BL_IMG_VECTORS);                /* stack pointer not in RAM */
    DAMAGED(put32(a + BL_HEADER_SIZE, BL_RAM_END + 4u), false, BL_IMG_VECTORS);
    DAMAGED(put32(a + BL_HEADER_SIZE + 4, BL_SLOT_A_BASE + 0x300u), false, BL_IMG_VECTORS); /* not a thumb address */
    DAMAGED(put32(a + BL_HEADER_SIZE + 4, BL_SLOT_A_BASE + BL_HEADER_SIZE + 60000u + 0x101u), false, BL_IMG_VECTORS); /* jumps out of the image */
    a[BL_SLOT_SIZE - 1u] ^= 1; CHECK_EQ(check(BL_SLOT_A), BL_IMG_OK); /* bytes after the image are not its business */

    /* BL-7: the signature over header bytes 0 to 55, by the built-in key only */
    {
        uint8_t key[32] = {1, 2, 3}, zero[32] = {0}, id[32];
        sha256_t s;
        sha256_init(&s); sha256_update(&s, key, 32); sha256_final(&s, id);
        CHECK_EQ(bl_signature_check(a, zero, verify_yes), BL_IMG_KEY);   /* no key built in: nothing passes */
        CHECK_EQ(bl_signature_check(a, key, verify_yes), BL_IMG_KEY);    /* signed for another key */
        memcpy(a + 120, id, 4);
        CHECK_EQ(bl_signature_check(a, key, 0), BL_IMG_KEY);
        CHECK_EQ(bl_signature_check(a, key, verify_no), BL_IMG_SIGNATURE);
        CHECK_EQ(bl_signature_check(a, key, verify_yes), BL_IMG_OK);
    }
}

/* ---- journal ---- */

static bool same_state(const bl_state_t *x, const bl_state_t *y)
{
    return x->confirmed == y->confirmed && x->trial == y->trial && x->trial_starts == y->trial_starts
        && x->slot_flags[0] == y->slot_flags[0] && x->slot_flags[1] == y->slot_flags[1];
}

static bl_state_t some_state(unsigned n)
{
    bl_state_t st;
    st.seq = 0;
    st.confirmed = (uint8_t)(n & 1u);
    st.trial = (n & 2u) ? (uint8_t)(1u - st.confirmed) : BL_SLOT_NONE;
    st.trial_starts = (uint8_t)((n >> 2) & 1u);
    st.slot_flags[0] = (uint8_t)((n >> 3) & 3u);
    st.slot_flags[1] = (uint8_t)((n >> 5) & 3u);
    return st;
}

static void erase_state_pages(void)
{
    memset(&flash[BL_STATE_BASE - BL_LOADER_BASE], 0xFF, BL_STATE_PAGES * BL_PAGE_SIZE);
}

static bool print_cuts;

static void test_journal(void)
{
    static uint8_t snapshot[BL_STATE_PAGES * BL_PAGE_SIZE];
    uint8_t *pages = &flash[BL_STATE_BASE - BL_LOADER_BASE];
    uint8_t raw[BL_RECORD_SIZE];
    bl_journal_t j, k;
    bl_state_t st;
    long cuts = 0;

    /* a record: round trip, and nothing but a whole one counts */
    st = some_state(0x35); st.seq = 0x1234;
    bl_state_encode(&st, raw);
    CHECK(bl_state_decode(raw, &st) && st.seq == 0x1234 && same_state(&st, &(bl_state_t){0, 1, BL_SLOT_NONE, 1, {2, 1}}));
    for (unsigned bit = 0; bit < BL_RECORD_SIZE * 8u; bit++) {
        raw[bit / 8u] ^= (uint8_t)(1u << (bit % 8u));
        CHECK(!bl_state_decode(raw, &st));
        raw[bit / 8u] ^= (uint8_t)(1u << (bit % 8u));
    }
    memset(raw, 0xFF, sizeof raw); CHECK(!bl_state_decode(raw, &st));
    memset(raw, 0x00, sizeof raw); CHECK(!bl_state_decode(raw, &st));

    /* nothing written yet */
    erase_state_pages(); power_cycle(); erases = 0;
    CHECK_EQ(bl_journal_scan(&FLASH, &j), 0);
    CHECK(!j.valid && j.next == 0 && !j.other_dirty && j.state.confirmed == BL_SLOT_NONE && j.state.trial == BL_SLOT_NONE);

    /* 700 states one after another, across five page changes; a fresh scan always finds the newest */
    for (unsigned n = 0; n < 700; n++) {
        st = some_state(n);
        CHECK_EQ(bl_journal_append(&FLASH, &j, &st), 0);
        CHECK_EQ(bl_journal_scan(&FLASH, &k), 0);
        CHECK(k.valid && same_state(&k.state, &st) && k.state.seq == n + 1u && k.page == j.page && k.next == j.next && !k.other_dirty);
    }
    CHECK_EQ(erases, 2 * 5);
    /* the sequence number wraps without losing the order */
    erase_state_pages(); bl_journal_scan(&FLASH, &j); j.valid = true; j.state.seq = 0xFFFE;
    for (unsigned n = 0; n < 4; n++) { st = some_state(n); CHECK_EQ(bl_journal_append(&FLASH, &j, &st), 0); }
    bl_journal_scan(&FLASH, &k); CHECK(k.state.seq == 2 && same_state(&k.state, &st));

    /*
     * Power cut after every flash operation of a write, from every interesting position: a page with room, the last
     * free record, and a full page (the page change: erase, write, erase). After it: the old state or the new one,
     * never anything else, and the journal takes the next write.
     */
    for (unsigned fill = 0; fill <= BL_RECORDS_A_PAGE + 1u; fill += (fill == 2u ? BL_RECORDS_A_PAGE - 4u : 1u)) {
        bl_state_t before, after = some_state(0x5A), third = some_state(0x27);
        erase_state_pages(); power_cycle();
        bl_journal_scan(&FLASH, &j);
        for (unsigned n = 0; n < fill; n++) { st = some_state(n + 1u); CHECK_EQ(bl_journal_append(&FLASH, &j, &st), 0); }
        before = j.state;
        memcpy(snapshot, pages, sizeof snapshot);
        for (long cut = 0; cut < 40; cut++) {
            int result;
            memcpy(pages, snapshot, sizeof snapshot);
            power_cycle(); bl_journal_scan(&FLASH, &j);
            ops_left = cut;
            result = bl_journal_append(&FLASH, &j, &after);
            if (!power_off) { CHECK_EQ(result, 0); cut = 1000; } /* enough operations to finish: the last round */
            power_cycle();
            CHECK_EQ(bl_journal_scan(&FLASH, &k), 0);
            if (print_cuts) { /* for scripts/figures.py: how this cut ended */
                printf("CUT %u %ld %s\n", fill, cut, !k.valid ? "none" : same_state(&k.state, &after) ? "new" : "old");
            }
            if (fill == 0u) { CHECK(!k.valid || same_state(&k.state, &after)); }
            else { CHECK(k.valid && (same_state(&k.state, &before) || same_state(&k.state, &after))); }
            if (result == 0) { CHECK(k.valid && same_state(&k.state, &after)); }
            CHECK_EQ(bl_journal_tidy(&FLASH, &k), 0);
            CHECK_EQ(bl_journal_append(&FLASH, &k, &third), 0);
            CHECK_EQ(bl_journal_scan(&FLASH, &j), 0);
            CHECK(j.valid && same_state(&j.state, &third) && !j.other_dirty);
            cuts++;
        }
    }
    printf("  journal: %ld power cuts, each left the old state or the new one\n", cuts);
}

/* ---- the decision at a reset ---- */

static bool slot_good[2];
static int asked[2];

static bool slot_ok(void *ctx, uint8_t slot)
{
    (void)ctx;
    asked[slot]++;
    return slot_good[slot];
}

static bool watchdog_reset; /* the next decide() is after a watchdog reset */

static bl_decision_t decide(const bl_state_t *st, uint16_t request, bool button)
{
    bl_decide_in_t in = {st != 0, {0}, request, button, slot_ok, 0, false};
    bl_decision_t out;
    if (st) { in.state = *st; }
    in.reset_by_watchdog = watchdog_reset;
    watchdog_reset = false;
    asked[0] = asked[1] = 0;
    bl_decide(&in, &out);
    return out;
}

#define A BL_SLOT_A
#define B BL_SLOT_GONE /* what was slot B: the journal may still name it, nothing starts it */
#define NONE BL_SLOT_NONE
#define NEVER BL_FLAG_NEVER_CONFIRMED
#define BAD BL_FLAG_BAD

static void test_decide(void)
{
    bl_decision_t d;
    bl_state_t st;

    slot_good[A] = slot_good[B] = true;

    /* no journal (a chip with nothing but the bootloader, or unreadable pages): update mode, nothing started */
    d = decide(0, BL_REQUEST_NONE, false);
    CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && !d.state_changed && asked[A] == 0 && asked[B] == 0);

    /* step 5: the confirmed slot, checked first (step 6) */
    st = (bl_state_t){9, A, NONE, 0, {0, NEVER}};
    d = decide(&st, BL_REQUEST_NONE, false);
    CHECK(d.action == BL_ACT_START && d.slot == A && !d.trial && !d.rolled_back && !d.state_changed && asked[A] == 1 && asked[B] == 0);

    /* step 2: update mode by request or by the button; nothing is checked or changed */
    d = decide(&st, BL_REQUEST_UPDATE, false); CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_REQUESTED && !d.state_changed && asked[A] == 0);
    d = decide(&st, BL_REQUEST_NONE, true); CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_BUTTON && !d.state_changed);
    d = decide(&st, 0x1234, false); CHECK(d.action == BL_ACT_START && d.slot == A); /* any other word is no request */

    /* step 3: the slot on trial, not started yet: note the start, then start it. Nothing is confirmed then: an upload took the place of what ran (3.9.0) */
    st = (bl_state_t){9, NONE, A, 0, {NEVER, 0}};
    d = decide(&st, BL_REQUEST_NONE, false);
    CHECK(d.action == BL_ACT_START && d.slot == A && d.trial && !d.rolled_back && d.state_changed);
    CHECK(d.state.trial == A && d.state.trial_starts == 1 && d.state.confirmed == NONE);

    /* steps 3 and 4 (Q10): three starts in all; a fourth reset gives it up, and there is no other program: update mode */
    for (int n = 2; n <= 3; n++) {
        st = d.state;
        d = decide(&st, BL_REQUEST_NONE, false);
        CHECK(d.action == BL_ACT_START && d.slot == A && d.trial && d.state.trial_starts == n);
    }
    st = d.state;
    d = decide(&st, BL_REQUEST_NONE, false);
    CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && d.rolled_back && d.state_changed && asked[A] == 0 && asked[B] == 0);
    CHECK(d.state.trial == NONE && d.state.trial_starts == 0 && d.state.confirmed == NONE && d.state.slot_flags[A] == (NEVER | BAD));
    /* ... and it stays that way: the bad slot is not tried again */
    st = d.state;
    d = decide(&st, BL_REQUEST_NONE, false); CHECK(d.action == BL_ACT_UPDATE && !d.state_changed && !d.rolled_back && asked[A] == 0);

    /* one start only if the watchdog fired after it */
    st = (bl_state_t){9, NONE, A, 1, {NEVER, 0}};
    watchdog_reset = true;
    d = decide(&st, BL_REQUEST_NONE, false);
    CHECK(d.action == BL_ACT_UPDATE && d.rolled_back && d.state.trial == NONE && d.state.slot_flags[A] == (NEVER | BAD));
    /* a watchdog reset before the trial was ever started is not the trial's fault */
    st = (bl_state_t){9, NONE, A, 0, {NEVER, 0}};
    watchdog_reset = true;
    d = decide(&st, BL_REQUEST_NONE, false); CHECK(d.action == BL_ACT_START && d.slot == A && d.trial && d.state.trial_starts == 1);
    /* nor does a watchdog reset with no trial pending change anything */
    st = (bl_state_t){9, A, NONE, 0, {0, 0}};
    watchdog_reset = true;
    d = decide(&st, BL_REQUEST_NONE, false); CHECK(d.action == BL_ACT_START && d.slot == A && !d.state_changed);

    /* BL-4: the trial image confirmed itself (request word over the reset): it becomes the confirmed slot */
    st = (bl_state_t){9, NONE, A, 1, {NEVER, 0}};
    d = decide(&st, BL_REQUEST_CONFIRM, false);
    CHECK(d.action == BL_ACT_START && d.slot == A && !d.trial && !d.rolled_back && d.state_changed);
    CHECK(d.state.confirmed == A && d.state.trial == NONE && d.state.slot_flags[A] == 0);
    /* a confirmation from an image that was never started on trial, or with no trial at all, counts for nothing */
    st = (bl_state_t){9, NONE, A, 0, {NEVER, 0}};
    d = decide(&st, BL_REQUEST_CONFIRM, false); CHECK(d.slot == A && d.trial && d.state.confirmed == NONE);
    st = (bl_state_t){9, A, NONE, 0, {0, NEVER}};
    d = decide(&st, BL_REQUEST_CONFIRM, false); CHECK(d.slot == A && !d.state_changed);

    /* step 6: the trial image fails its check: never started, bad, update mode */
    st = (bl_state_t){9, NONE, A, 0, {NEVER, 0}};
    slot_good[A] = false;
    d = decide(&st, BL_REQUEST_NONE, false);
    CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && d.rolled_back && d.state.trial == NONE && (d.state.slot_flags[A] & BAD));

    /* step 6: the confirmed slot fails its check: bad, update mode. What an old record says of slot B is not looked at: it is no slot (3.9.0) */
    st = (bl_state_t){9, A, NONE, 0, {0, 0}};
    slot_good[A] = false; slot_good[B] = true;
    d = decide(&st, BL_REQUEST_NONE, false);
    CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && d.state.slot_flags[A] == BAD && d.state_changed && asked[A] == 1 && asked[B] == 0);
    /* a slot marked bad is not even checked again */
    st = (bl_state_t){9, A, NONE, 0, {BAD, BAD}};
    slot_good[A] = slot_good[B] = true;
    d = decide(&st, BL_REQUEST_NONE, false); CHECK(d.action == BL_ACT_UPDATE && asked[A] == 0 && asked[B] == 0 && !d.state_changed);
    /* records of a chip that still had two slots: slot B confirmed, or on trial: nothing of it is started */
    st = (bl_state_t){9, B, NONE, 0, {0, 0}};
    d = decide(&st, BL_REQUEST_NONE, false); CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && asked[A] == 0 && asked[B] == 0);
    st = (bl_state_t){9, A, B, 0, {0, NEVER}};
    d = decide(&st, BL_REQUEST_NONE, false); CHECK(d.action == BL_ACT_START && d.slot == A && !d.trial && asked[B] == 0);
    d = decide(&st, BL_REQUEST_CONFIRM, false); CHECK(d.action == BL_ACT_START && d.slot == A && d.state.confirmed == A);

    /* the update commands (BL-6 from 3.9.0 on): one slot, and an upload takes the place of the program that ran */
    st = (bl_state_t){9, A, NONE, 0, {0, 0}};
    CHECK(!bl_state_begin(&st, B)); CHECK(!bl_state_begin(&st, 2)); CHECK(!bl_state_activate(&st, A)); CHECK(!bl_state_activate(&st, B));
    CHECK(bl_state_begin(&st, A) && st.slot_flags[A] == NEVER && st.confirmed == NONE);
    d = decide(&st, BL_REQUEST_NONE, false);   /* the power fails now: nothing is started, though the old image may still be whole */
    CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && asked[A] == 0);
    CHECK(bl_state_activate(&st, A) && st.trial == A && st.trial_starts == 0);
    CHECK(bl_state_begin(&st, A) && st.trial == NONE); /* a new upload ends a pending trial */
    st.slot_flags[A] = NEVER | BAD; CHECK(!bl_state_activate(&st, A));
    st = (bl_state_t){9, A, NONE, 0, {BAD, 0}};       /* a confirmed slot that went bad may be written again */
    CHECK(bl_state_begin(&st, A) && st.confirmed == NONE && st.slot_flags[A] == NEVER);
}

/* An update from start to finish through the journal, twice: one that confirms, one that does not. */
static void test_update_cycle(void)
{
    bl_journal_t j;
    bl_decision_t d;
    bl_state_t st;

    erase_state_pages(); power_cycle();
    slot_good[A] = slot_good[B] = true;

    /* first installation over the air: empty journal, upload to A, trial, confirmation */
    bl_journal_scan(&FLASH, &j);
    d = decide(j.valid ? &j.state : 0, BL_REQUEST_NONE, false); CHECK_EQ(d.action, BL_ACT_UPDATE);
    st = j.state; CHECK(bl_state_begin(&st, A)); CHECK_EQ(bl_journal_append(&FLASH, &j, &st), 0);
    st = j.state; CHECK(bl_state_activate(&st, A)); CHECK_EQ(bl_journal_append(&FLASH, &j, &st), 0);
    bl_journal_scan(&FLASH, &j); d = decide(&j.state, BL_REQUEST_NONE, false);
    CHECK(d.action == BL_ACT_START && d.slot == A && d.trial); CHECK_EQ(bl_journal_append(&FLASH, &j, &d.state), 0);
    bl_journal_scan(&FLASH, &j); d = decide(&j.state, BL_REQUEST_CONFIRM, false);
    CHECK(d.action == BL_ACT_START && d.slot == A && !d.trial); CHECK_EQ(bl_journal_append(&FLASH, &j, &d.state), 0);

    /* a new image over it that never confirms itself: three trials, then update mode: with one slot there is no way back (3.9.0) */
    bl_journal_scan(&FLASH, &j);
    st = j.state; CHECK(!bl_state_begin(&st, B)); CHECK(bl_state_begin(&st, A)); CHECK_EQ(bl_journal_append(&FLASH, &j, &st), 0);
    st = j.state; CHECK(bl_state_activate(&st, A)); CHECK_EQ(bl_journal_append(&FLASH, &j, &st), 0);
    bl_journal_scan(&FLASH, &j); d = decide(&j.state, BL_REQUEST_NONE, false);
    CHECK(d.slot == A && d.trial); CHECK_EQ(bl_journal_append(&FLASH, &j, &d.state), 0);
    for (int n = 2; n <= 3; n++) { /* power cycles */
        bl_journal_scan(&FLASH, &j); d = decide(&j.state, BL_REQUEST_NONE, false);
        CHECK(d.slot == A && d.trial); CHECK_EQ(bl_journal_append(&FLASH, &j, &d.state), 0);
    }
    bl_journal_scan(&FLASH, &j); d = decide(&j.state, BL_REQUEST_NONE, false);
    CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && d.rolled_back); CHECK_EQ(bl_journal_append(&FLASH, &j, &d.state), 0);
    bl_journal_scan(&FLASH, &j);
    CHECK(j.state.confirmed == NONE && j.state.trial == NONE && j.state.slot_flags[A] == (NEVER | BAD) && j.state.seq == 10);
}

/*
 * The single image of bench day 2 (fill_and_build.py): slot A on trial, nothing confirmed, nothing in slot B. PLAN-F1 task 4, Q10 and Q42: every reset
 * counts as a start, the first one too, whatever caused it; the fourth, or one watchdog reset after a start, ends in update mode with nothing started.
 * The rows hold the rule as it is, so that it cannot change unseen. REVIEW-F1, finding 1; its trial.c gives the same answers.
 */
static void test_single_image(void)
{
    static const bl_state_t FRESH = {1, NONE, A, 0, {NEVER, NEVER}}, FRESH_B = {1, NONE, B, 0, {NEVER, NEVER}};
    bl_journal_t j;
    bl_decision_t d;
    bl_state_t st;

    slot_good[A] = true; slot_good[B] = false;

    /* the bootloader cannot tell a pin reset from a switch-on or a program's own reset, and need not: any word but its two requests counts the same */
    static const uint16_t WORDS[4] = {BL_REQUEST_NONE, 0x1234, 0xFFFF, BL_REQUEST_NONE};
    st = FRESH;
    for (int n = 1; n <= 3; n++) {
        d = decide(&st, WORDS[n - 1], false);
        CHECK(d.action == BL_ACT_START && d.slot == A && d.trial && !d.rolled_back && d.state_changed && d.state.trial_starts == n && d.state.confirmed == NONE);
        st = d.state;
    }
    d = decide(&st, WORDS[3], false); /* the fourth: not even looked at */
    CHECK(d.action == BL_ACT_UPDATE && d.slot == NONE && d.why == BL_WHY_NO_IMAGE && d.rolled_back && d.state_changed && asked[A] == 0 && asked[B] == 0);
    CHECK(d.state.trial == NONE && d.state.confirmed == NONE && d.state.trial_starts == 0 && d.state.slot_flags[A] == (NEVER | BAD));
    for (int n = 0; n < 3; n++) { /* and it stays so, whatever is tried; only writing it again helps */
        st = d.state;
        watchdog_reset = n == 1;
        d = decide(&st, n == 2 ? BL_REQUEST_CONFIRM : BL_REQUEST_NONE, false);
        CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && !d.state_changed && !d.rolled_back && asked[A] == 0);
    }
    CHECK(!bl_state_activate(&st, A)); /* not on trial again without a new upload */

    /* one watchdog reset after the first, the second or the third start ends it at once */
    for (uint8_t starts = 1; starts <= 3; starts++) {
        st = FRESH; st.trial_starts = starts;
        watchdog_reset = true;
        d = decide(&st, BL_REQUEST_NONE, false);
        CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && d.rolled_back && d.state.trial == NONE && d.state.slot_flags[A] == (NEVER | BAD));
    }
    /* before the first start it is not the image's fault, but it is a start like any other */
    st = FRESH; watchdog_reset = true;
    d = decide(&st, BL_REQUEST_NONE, false); CHECK(d.action == BL_ACT_START && d.slot == A && d.trial && d.state.trial_starts == 1);

    /* confirmed after any of its three starts: no longer on trial, no reset of any kind counts any more */
    for (uint8_t starts = 1; starts <= 3; starts++) {
        st = FRESH; st.trial_starts = starts;
        d = decide(&st, BL_REQUEST_CONFIRM, false);
        CHECK(d.action == BL_ACT_START && d.slot == A && !d.trial && d.state_changed && d.state.confirmed == A && d.state.trial == NONE && d.state.slot_flags[A] == 0);
        st = d.state;
        for (int n = 0; n < 10; n++) {
            watchdog_reset = (n & 1) != 0;
            d = decide(&st, BL_REQUEST_NONE, false);
            CHECK(d.action == BL_ACT_START && d.slot == A && !d.trial && !d.state_changed);
        }
    }
    /* never started, it cannot confirm itself */
    st = FRESH;
    d = decide(&st, BL_REQUEST_CONFIRM, false); CHECK(d.slot == A && d.trial && d.state.confirmed == NONE && d.state.trial_starts == 1);

    /* the button and the request lead to update mode and are no start: the count stays */
    st = FRESH; st.trial_starts = 2;
    d = decide(&st, BL_REQUEST_NONE, true); CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_BUTTON && !d.state_changed && d.state.trial == A && d.state.trial_starts == 2);
    d = decide(&st, BL_REQUEST_UPDATE, false); CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_REQUESTED && !d.state_changed && d.state.trial_starts == 2);

    /* a damaged image is not started once */
    slot_good[A] = false;
    st = FRESH;
    d = decide(&st, BL_REQUEST_NONE, false);
    CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && d.rolled_back && asked[A] == 1 && d.state.slot_flags[A] == (NEVER | BAD));

    /* the same for slot B, and with another slot that was uploaded but never confirmed: it is no way out */
    slot_good[A] = slot_good[B] = true;
    st = FRESH_B; st.trial_starts = 3;
    d = decide(&st, BL_REQUEST_NONE, false); CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && asked[A] == 0 && asked[B] == 0);

    /* through the journal, as the chip does it: the count is written before the image starts, so a reset in the middle of a start has counted too */
    erase_state_pages(); power_cycle();
    bl_journal_scan(&FLASH, &j);
    st = FRESH; CHECK_EQ(bl_journal_append(&FLASH, &j, &st), 0);
    for (int n = 1; n <= 4; n++) {
        bl_journal_scan(&FLASH, &j);
        d = decide(&j.state, BL_REQUEST_NONE, false);
        CHECK(d.action == (n <= 3 ? BL_ACT_START : BL_ACT_UPDATE) && d.state_changed);
        CHECK_EQ(bl_journal_append(&FLASH, &j, &d.state), 0);
    }
    bl_journal_scan(&FLASH, &j);
    CHECK(j.valid && j.state.trial == NONE && j.state.confirmed == NONE && j.state.slot_flags[A] == (NEVER | BAD));
}

int main(int argc, char **argv)
{
    print_cuts = argc > 1 && strcmp(argv[1], "--cuts") == 0;
    test_hashes();
    test_image();
    test_journal();
    test_decide();
    test_update_cycle();
    test_single_image();
    return t_done("boot");
}
