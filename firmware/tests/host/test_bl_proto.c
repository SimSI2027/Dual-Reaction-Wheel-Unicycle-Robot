/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H7, the update protocol (07-bootloader BL-5 to BL-8): a small host, a link
 * that loses frames, a simulated flash with the driver's guard and a power
 * switch. After every accident the bootloader's own decision (bl_decide) is
 * asked what would start: never anything that was not confirmed or verified.
 * The signature function is a stand-in here; the real one: test_verify.c.
 */
#include <string.h>

#include "bl_decide.h"
#include "bl_guard.h"
#include "bl_proto.h"
#include "crc.h"
#include "sha256.h"
#include "t.h"

/* ---- flash ---- */
#define FLASH_SIZE (BL_FLASH_END - BL_LOADER_BASE)
static uint8_t flash[FLASH_SIZE];
static uint8_t open_slot = BL_SLOT_NONE;
static uint8_t protect = BL_SLOT_NONE;  /* the confirmed slot: must never change */
static long ops_left = -1;              /* flash operations until the power goes; -1: it stays on */
static bool power_off, flash_broken;
static long ops;
static uint32_t now;

static int f_read(void *ctx, uint32_t a, uint8_t *dst, uint32_t len)
{
    (void)ctx;
    if (power_off || a < BL_LOADER_BASE || a + len > BL_FLASH_END) { return -1; }
    memcpy(dst, &flash[a - BL_LOADER_BASE], len);
    return 0;
}

static bool allowed(uint32_t a)
{
    CHECK(bl_guard_allows(open_slot, a)); /* the protocol never even asks for another address */
    CHECK(protect == BL_SLOT_NONE || a < bl_slot_base(protect) || a >= bl_slot_base(protect) + BL_SLOT_SIZE);
    CHECK(a >= BL_STATE_BASE);              /* never the bootloader itself */
    if (power_off || flash_broken) { return false; }
    ops++;
    if (ops_left == 0) { power_off = true; }
    if (ops_left > 0) { ops_left--; }
    return true;
}

static int f_program16(void *ctx, uint32_t a, uint16_t v)
{
    uint8_t *p = &flash[a - BL_LOADER_BASE];
    (void)ctx;
    if (!allowed(a) || (a & 1u) != 0u || p[0] != 0xFFu || p[1] != 0xFFu) { return -1; }
    if (power_off) { p[0] = (uint8_t)(v | 0x5Au); return -1; }
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
    return 0;
}

static int f_erase(void *ctx, uint32_t a)
{
    uint8_t *p = &flash[(a - BL_LOADER_BASE) & ~(BL_PAGE_SIZE - 1u)];
    (void)ctx;
    if (!allowed(a)) { return -1; }
    if (power_off) { memset(p, 0xFF, BL_PAGE_SIZE / 2u); return -1; } /* half erased */
    memset(p, 0xFF, BL_PAGE_SIZE);
    now += 25;
    return 0;
}
static const bl_flash_t FLASH = {f_read, f_program16, f_erase, 0};

/* ---- link: the bootloader's side ---- */
static uint8_t to_boot[1024], to_host[1024];
static uint16_t to_boot_len, to_boot_at, to_host_len;
static int lose_answer;   /* drop that many of the next answers */
static int busy_frames;
static bool signature_good = true;

static uint16_t l_receive(void *ctx, uint8_t *dst, uint16_t max)
{
    (void)ctx;
    if (max == 0u || to_boot_at == to_boot_len) { return 0; }
    *dst = to_boot[to_boot_at++];
    return 1;
}
static void l_send(void *ctx, const uint8_t *d, uint16_t len)
{
    (void)ctx;
    CHECK(len >= 8u && len <= 48u && d[0] == 0xA5u && d[1] == 0x5Au);
    if (d[2] == 0x86u) { busy_frames++; return; }
    if (lose_answer > 0) { lose_answer--; return; }
    memcpy(to_host, d, len);
    to_host_len = len;
}
static void l_open(void *ctx, uint8_t slot) { (void)ctx; open_slot = slot; }
static bool verify(const uint8_t s[64], const uint8_t *m, uint32_t n, const uint8_t k[32]) { (void)s; (void)m; (void)k; CHECK_EQ(n, 56); return signature_good; }

static uint8_t KEY[32] = {1, 2, 3};
static bl_proto_t proto;
static bl_journal_t journal;

static void boot(void) /* power on into update mode: RAM is gone */
{
    const bl_proto_config_t cfg = {&FLASH, l_open, l_receive, l_send, 0, KEY, verify, 0x10036414u, 256, false};
    memset(&proto, 0xA7, sizeof proto);
    power_off = false;
    ops_left = -1;
    to_boot_len = to_boot_at = to_host_len = 0;
    open_slot = BL_SLOT_NONE;
    CHECK_EQ(bl_journal_scan(&FLASH, &journal), 0);
    bl_journal_tidy(&FLASH, &journal);
    bl_proto_init(&proto, &cfg, &journal, now);
}

/* ---- the host ---- */
static uint8_t seq;
static bool was_reset;

static void put_frame(uint8_t type, uint8_t s, const uint8_t *payload, uint16_t len)
{
    uint8_t *f = to_boot;
    uint16_t crc;
    f[0] = 0xA5; f[1] = 0x5A; f[2] = type; f[3] = s; f[4] = (uint8_t)len; f[5] = (uint8_t)(len >> 8);
    if (len) { memcpy(&f[6], payload, len); }
    crc = crc16_ccitt_false(&f[2], 4u + len);
    f[6u + len] = (uint8_t)crc;
    f[7u + len] = (uint8_t)(crc >> 8);
    to_boot_at = 0;
    to_boot_len = (uint16_t)(8u + len);
}

/* Sends and waits; repeats after 1 s of silence, five times (BL-5). Returns the answer's type, 0 = none. */
static uint8_t ask(uint8_t type, const uint8_t *payload, uint16_t len)
{
    seq++;
    for (int attempt = 0; attempt < 6; attempt++) {
        uint32_t quiet = now;
        int busy = busy_frames;
        put_frame(type, seq, payload, len);
        to_host_len = 0;
        while (now - quiet < 1000u) {
            uint32_t before = now;
            if (bl_proto_poll(&proto, now) == BL_RESET) { was_reset = true; return 0; }
            CHECK(now - before <= 50u); /* one page, two when the journal changes pages: the link keeps being served */
            if (busy_frames != busy) { busy = busy_frames; quiet = now; }
            if (to_host_len != 0u) { CHECK(to_host[3] == seq); return to_host[2]; }
            now += 1;
        }
    }
    return 0;
}
static uint8_t code(void) { return to_host[7]; } /* of a refusal */
static uint32_t offset_at(int i) { return to_host[i] | ((uint32_t)to_host[i + 1] << 8) | ((uint32_t)to_host[i + 2] << 16) | ((uint32_t)to_host[i + 3] << 24); }

static void put32(uint8_t *p, uint32_t v) { for (int i = 0; i < 4; i++) { p[i] = (uint8_t)(v >> (8 * i)); } }

static uint8_t image[BL_SLOT_SIZE];
static uint32_t make_image(uint8_t slot, uint32_t size, uint8_t fill)
{
    sha256_t s;
    memset(image, 0, BL_HEADER_SIZE);
    for (uint32_t i = 0; i < size; i++) { image[BL_HEADER_SIZE + i] = (uint8_t)(fill + i * 7u); }
    put32(&image[BL_HEADER_SIZE], BL_RAM_END);
    put32(&image[BL_HEADER_SIZE + 4u], bl_slot_base(slot) + BL_HEADER_SIZE + 9u);
    memcpy(image, "UBL2", 4);
    image[4] = 1;
    image[7] = 2;
    put32(&image[8], size);
    put32(&image[12], bl_slot_base(slot) + BL_HEADER_SIZE);
    put32(&image[16], 0x00010002u);
    sha256_init(&s);
    sha256_update(&s, &image[BL_HEADER_SIZE], size);
    sha256_final(&s, &image[24]);
    uint8_t d[32];
    sha256_init(&s);
    sha256_update(&s, KEY, 32);
    sha256_final(&s, d);
    memcpy(&image[120], d, 4);
    put32(&image[508], crc32_ieee(image, 508));
    return size + BL_HEADER_SIZE;
}

static uint8_t ask_begin(uint8_t slot, uint32_t total, uint32_t crc)
{
    uint8_t b[9] = {slot};
    put32(&b[1], total);
    put32(&b[5], crc);
    return ask(0x02, b, 9);
}
static uint8_t ask_data(uint32_t at, uint32_t n)
{
    uint8_t b[4 + BL_DATA_MAX + 8];
    put32(b, at);
    memcpy(&b[4], &image[at % BL_SLOT_SIZE], n);
    return ask(0x03, b, (uint16_t)(4u + n));
}
static uint8_t ask_activate(uint8_t slot) { return ask(0x05, &slot, 1); }
static uint32_t header_crc(void) { return (uint32_t)image[508] | ((uint32_t)image[509] << 8) | ((uint32_t)image[510] << 16) | ((uint32_t)image[511] << 24); }

static bool upload(uint8_t slot, uint32_t total)
{
    if (ask_begin(slot, total, header_crc()) != 0x82u) { return false; }
    for (uint32_t at = 0; at < total;) {
        uint32_t n = total - at < BL_DATA_MAX ? total - at : BL_DATA_MAX;
        if (at % 1240u == 0u) { lose_answer = 1; } /* every fifth answer gets lost: the repeat must not be written twice */
        if (ask_data(at, n) != 0x82u) { return false; }
        at += n;
        CHECK_EQ(offset_at(7), at);
    }
    return true;
}

static bool slot_ok(void *ctx, uint8_t slot) { bl_header_t h; (void)ctx; return bl_slot_check(f_read, 0, slot, &h) == BL_IMG_OK; }

static bl_decision_t reset(uint16_t request)
{
    bl_journal_t j;
    bl_decide_in_t in = {.request = request, .slot_ok = slot_ok};
    bl_decision_t d;
    power_off = false;
    ops_left = -1;
    in.journal_valid = bl_journal_scan(&FLASH, &j) == 0 && j.valid;
    in.state = j.state;
    bl_decide(&in, &d);
    if (d.state_changed) { CHECK_EQ(bl_journal_append(&FLASH, &j, &d.state), 0); }
    return d;
}

static void install_first(void) /* a robot with a confirmed image in its slot */
{
    memset(flash, 0xFF, sizeof flash);
    protect = BL_SLOT_NONE;
    boot();
    uint32_t total = make_image(BL_SLOT_A, 4096, 3);
    CHECK(upload(BL_SLOT_A, total));
    CHECK_EQ(ask(0x04, 0, 0), 0x84);
    CHECK_EQ(ask_activate(BL_SLOT_A), 0x82);
    bl_decision_t d = reset(0);
    CHECK(d.action == BL_ACT_START && d.slot == BL_SLOT_A && d.trial);
    d = reset(BL_REQUEST_CONFIRM);
    CHECK(d.action == BL_ACT_START && d.slot == BL_SLOT_A && !d.trial);
    boot();
}

/* ---- tests ---- */
static void whole_update(void)
{
    uint32_t t0;
    install_first();
    CHECK_EQ(ask(0x01, 0, 0), 0x81);
    CHECK_EQ(to_host[4], BL_INFO_SIZE);
    CHECK_EQ(to_host[6 + BL_INFO_VERSION + 1], 1); /* bootloader 1.1: one slot */
    CHECK_EQ(to_host[6 + BL_INFO_SLOTS], 3);      /* the slot: valid, confirmed */
    CHECK_EQ(offset_at(6 + BL_INFO_SLOTS + 1), 0x00010002);
    CHECK(to_host[6 + BL_INFO_SLOTS + 5] == 0 && offset_at(6 + BL_INFO_SLOTS + 6) == 0);  /* what told of slot B: nothing */
    CHECK_EQ(to_host[6 + BL_INFO_TRIAL], 0xFF);
    CHECK_EQ(offset_at(6 + BL_INFO_CHIP), 0x10036414);

    uint32_t total = make_image(BL_SLOT_A, BL_IMAGE_MAX, 9); /* the largest there is: 220 kB, to the last byte of the flash */
    busy_frames = 0;
    CHECK(upload(BL_SLOT_A, total));
    CHECK(total == 0x37000u && busy_frames >= 6 && memcmp(&flash[BL_SLOT_A_BASE - BL_LOADER_BASE], image, total) == 0);
    CHECK_EQ(ask(0x04, 0, 0), 0x84);
    lose_answer = 1; /* the answer to "activate" is lost: the repeat still gets it */
    CHECK_EQ(ask_activate(BL_SLOT_A), 0x82);
    t0 = now;
    was_reset = false;
    while (!was_reset && now - t0 < 5000u) { was_reset = bl_proto_poll(&proto, now) == BL_RESET; now++; }
    CHECK(was_reset);
    bl_decision_t d = reset(0);
    CHECK(d.action == BL_ACT_START && d.slot == BL_SLOT_A && d.trial);
    reset(0);
    reset(0);
    d = reset(0); /* three starts, never confirmed: there is no other program (3.9.0), so it waits for an update and starts nothing */
    CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE && d.rolled_back);
    boot();       /* ... and takes one */
    total = make_image(BL_SLOT_A, 4096, 5);
    CHECK(upload(BL_SLOT_A, total) && ask(0x04, 0, 0) == 0x84 && ask_activate(BL_SLOT_A) == 0x82);
    d = reset(0);
    CHECK(d.action == BL_ACT_START && d.slot == BL_SLOT_A && d.trial);
    d = reset(BL_REQUEST_CONFIRM);
    CHECK(d.action == BL_ACT_START && d.slot == BL_SLOT_A && !d.trial);
}

static void refusals(void)
{
    uint32_t total;
    uint8_t b[16] = {0};
    install_first();
    total = make_image(BL_SLOT_A, 2048, 1);
    CHECK(ask_data(0, 16) == 0x83 && code() == BL_REF_NOT_BEGUN);
    CHECK(ask(0x04, 0, 0) == 0x83 && code() == BL_REF_NOT_BEGUN);
    CHECK(ask_activate(BL_SLOT_A) == 0x83 && code() == BL_REF_NOT_VERIFIED);
    CHECK(ask_begin(BL_SLOT_GONE, total, 0) == 0x83 && code() == BL_REF_SLOT); /* what was slot B */
    CHECK(ask_begin(2, total, 0) == 0x83 && code() == BL_REF_SLOT);
    CHECK(ask_begin(BL_SLOT_A, BL_SLOT_SIZE + 4u, 0) == 0x83 && code() == BL_REF_SIZE);
    CHECK(ask_begin(BL_SLOT_A, 516, 0) == 0x83 && code() == BL_REF_SIZE);
    CHECK(ask_begin(BL_SLOT_A, total + 2u, 0) == 0x83 && code() == BL_REF_SIZE);
    CHECK(ask(0x02, b, 8) == 0x83 && code() == BL_REF_FORMAT);
    CHECK(ask(0x44, 0, 0) == 0x83 && code() == BL_REF_UNKNOWN);
    CHECK(reset(0).action == BL_ACT_START);   /* a "begin" that is refused costs nothing: the program is still there and starts */
    boot();

    CHECK_EQ(ask_begin(BL_SLOT_A, total, header_crc()), 0x82);
    CHECK_EQ(ask_data(0, 248), 0x82);
    CHECK(ask_data(400, 16) == 0x83 && code() == BL_REF_OFFSET && offset_at(8) == 248); /* a gap */
    CHECK(ask_data(0, 248) == 0x83 && code() == BL_REF_OFFSET);                         /* backward */
    CHECK(ask_data(0xFFFFFFF0u, 16) == 0x83 && code() == BL_REF_OFFSET);
    CHECK(ask(0x03, b, 7) == 0x83 && code() == BL_REF_FORMAT);                          /* odd */
    CHECK(ask(0x03, b, 4) == 0x83 && code() == BL_REF_FORMAT);                          /* empty */
    CHECK(ask(0x04, 0, 0) == 0x83 && code() == BL_REF_INCOMPLETE);
    for (uint32_t at = 248; at < 2480; at += 248) { CHECK_EQ(ask_data(at, 248), 0x82); }
    CHECK(ask_data(2480, 248) == 0x83 && code() == BL_REF_SIZE);                        /* beyond the length of "begin" */
    CHECK_EQ(ask_data(2480, 80), 0x82);
    CHECK_EQ(ask(0x04, 0, 0), 0x84);
    CHECK(ask_activate(BL_SLOT_GONE) == 0x83 && code() == BL_REF_SLOT);
    CHECK_EQ(ask(0x06, 0, 0), 0x82); /* abort: the image is gone, and what was verified with it */
    CHECK(flash[BL_SLOT_A_BASE - BL_LOADER_BASE] == 0xFFu && !slot_ok(0, BL_SLOT_A));
    CHECK(ask_activate(BL_SLOT_A) == 0x83 && code() == BL_REF_NOT_VERIFIED);

    flash_broken = true;
    CHECK(ask_begin(BL_SLOT_A, total, 0) == 0x83 && code() == BL_REF_FLASH);
    flash_broken = false;
    CHECK_EQ(ask_begin(BL_SLOT_A, total, 0), 0x82);
    flash_broken = true;
    CHECK(ask_data(0, 248) == 0x83 && code() == BL_REF_FLASH);
    flash_broken = false;
    CHECK(ask_data(0, 248) == 0x83 && code() == BL_REF_NOT_BEGUN); /* begin again */
}

/* Verified lasts for this session and this content only. */
static void verified_is_forgotten(void)
{
    uint32_t total;
    bl_decision_t d;
    install_first();
    total = make_image(BL_SLOT_A, 2048, 1);
    CHECK(upload(BL_SLOT_A, total) && ask(0x04, 0, 0) == 0x84);
    boot();
    CHECK(ask_activate(BL_SLOT_A) == 0x83 && code() == BL_REF_NOT_VERIFIED); /* a reset in between */
    d = reset(0);
    CHECK(slot_ok(0, BL_SLOT_A) && d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE); /* and a merely uploaded image never starts */
    boot();
    CHECK(upload(BL_SLOT_A, total) && ask(0x04, 0, 0) == 0x84);
    CHECK_EQ(ask_data(0, 248), 0x83);
    CHECK(ask_activate(BL_SLOT_A) == 0x83 && code() == BL_REF_NOT_VERIFIED);
}

static void bad_images(void)
{
    static const struct { int at; uint8_t flip; bool fix_crc, bad_signature; uint32_t size_off, crc_off; bl_img_result_t want; } CASES[] = {
        {0, 1, true, false, 0, 0, BL_IMG_MAGIC},        {11, 1, true, false, 0, 0, BL_IMG_SIZE},
        {14, 1, true, false, 0, 0, BL_IMG_ADDRESS},     {30, 1, true, false, 0, 0, BL_IMG_HASH},
        {700, 1, false, false, 0, 0, BL_IMG_HASH},      {508, 1, false, false, 0, 0, BL_IMG_HEADER_CRC},
        {120, 1, true, false, 0, 0, BL_IMG_KEY},        {3, 0, false, true, 0, 0, BL_IMG_SIGNATURE},
        {3, 0, false, false, 4, 0, BL_IMG_SIZE},        {3, 0, false, false, 0, 1, BL_IMG_HEADER_CRC},
        {515, 0x40, false, false, 0, 0, BL_IMG_VECTORS}, {519, 0x40, false, false, 0, 0, BL_IMG_VECTORS},
    };
    install_first();
    for (unsigned i = 0; i < sizeof CASES / sizeof CASES[0]; i++) {
        uint32_t total = make_image(BL_SLOT_A, 2048, 1) + CASES[i].size_off;
        image[CASES[i].at] ^= CASES[i].flip;
        if (CASES[i].fix_crc) { put32(&image[508], crc32_ieee(image, 508)); }
        signature_good = !CASES[i].bad_signature;
        CHECK_EQ(ask_begin(BL_SLOT_A, total, header_crc() + CASES[i].crc_off), 0x82);
        for (uint32_t at = 0; at < total; at += 244) { CHECK_EQ(ask_data(at, total - at < 244 ? total - at : 244), 0x82); }
        CHECK_EQ(ask(0x04, 0, 0), 0x85);
        CHECK_EQ(to_host[6], CASES[i].want);
        signature_good = true;
        CHECK(ask_activate(BL_SLOT_A) == 0x83 && code() == BL_REF_NOT_VERIFIED);
        CHECK(reset(0).action == BL_ACT_UPDATE);   /* a broken image is never started; the bootloader waits for a whole one */
        boot();
    }
    make_image(BL_SLOT_A, 2048, 1); /* built for what was slot B */
    put32(&image[12], 0x08024800u + BL_HEADER_SIZE);
    put32(&image[508], crc32_ieee(image, 508));
    CHECK(upload(BL_SLOT_A, 2560) && ask(0x04, 0, 0) == 0x85 && to_host[6] == BL_IMG_ADDRESS);
}

/* PLAN-F1 task 6: without a key no update can succeed, so "begin" must not cost a program, not even a trial's only one. */
static void no_key(void)
{
    static uint8_t before[FLASH_SIZE];
    for (int only_a_trial = 0; only_a_trial < 2; only_a_trial++) {
        install_first();
        make_image(BL_SLOT_A, 2048, 1);
        if (only_a_trial) { /* as after a flight day's writing: the slot on trial, nothing confirmed */
            CHECK(upload(BL_SLOT_A, 2560) && ask(0x04, 0, 0) == 0x84);
            CHECK_EQ(ask_activate(BL_SLOT_A), 0x82);
        }
        boot();
        memcpy(before, flash, sizeof flash);
        memset(KEY, 0, sizeof KEY);
        for (uint8_t slot = BL_SLOT_A; slot <= BL_SLOT_GONE; slot++) {
            CHECK(ask_begin(slot, 2560, header_crc()) == 0x83 && code() == BL_REF_NO_KEY);
            CHECK(ask_data(0, 248) == 0x83 && code() == BL_REF_NOT_BEGUN);
            CHECK(ask(0x04, 0, 0) == 0x83 && code() == BL_REF_NOT_BEGUN);
            CHECK(ask_activate(slot) == 0x83 && code() == (slot == BL_SLOT_A ? BL_REF_NOT_VERIFIED : BL_REF_SLOT));
            CHECK_EQ(ask(0x06, 0, 0), 0x82); /* abort: nothing was begun, nothing is erased */
        }
        CHECK(memcmp(before, flash, sizeof flash) == 0);
        CHECK(ask(0x01, 0, 0) == 0x81 && memcmp(&to_host[6 + BL_INFO_KEY], "\0\0\0\0", 4) == 0); /* it still answers, and says so */
        CHECK(reset(0).action == BL_ACT_START);   /* and the program, confirmed or on trial, still starts */
        KEY[0] = 1; KEY[1] = 2; KEY[2] = 3;
    }
}

/*
 * 3.9.0, one slot: the power fails at every single flash operation of an update over the program that ran. Afterwards the bootloader starts the old
 * program (the cut came before "begin" was on flash, and not one byte of it has changed), or the new one on trial (the very last write was whole), or
 * NOTHING: it waits in update mode, and the same update, sent again, goes through. Never a program that is not whole.
 */
static void power_cuts(void)
{
    static uint8_t before[FLASH_SIZE];
    long all, old = 0, none = 0;
    uint32_t total;
    install_first();
    total = make_image(BL_SLOT_A, 1024, 1);
    memcpy(before, flash, sizeof flash);
    ops = 0;
    CHECK(upload(BL_SLOT_A, total) && ask(0x04, 0, 0) == 0x84 && ask_activate(BL_SLOT_A) == 0x82);
    all = ops;
    CHECK(all > 800);
    for (long cut = 0; cut < all; cut++) {
        memcpy(flash, before, sizeof flash);
        boot();
        ops_left = cut;
        bool activated = upload(BL_SLOT_A, total) && ask(0x04, 0, 0) == 0x84 && ask_activate(BL_SLOT_A) == 0x82;
        CHECK(!activated && power_off);
        power_off = false;
        bl_decision_t d = reset(0);
        if (d.action == BL_ACT_START && !d.trial) {
            old++;
            CHECK(memcmp(&flash[BL_SLOT_A_BASE - BL_LOADER_BASE], &before[BL_SLOT_A_BASE - BL_LOADER_BASE], BL_SLOT_SIZE) == 0);
        } else if (d.action == BL_ACT_START) {
            CHECK(cut == all - 1 && memcmp(&flash[BL_SLOT_A_BASE - BL_LOADER_BASE], image, total) == 0);
        } else {
            none++;
            CHECK(d.action == BL_ACT_UPDATE && d.why == BL_WHY_NO_IMAGE);
        }
        CHECK(memcmp(flash, before, BL_STATE_BASE - BL_LOADER_BASE) == 0); /* the bootloader itself is never touched */
        boot();
        if (cut % 25 == 0 || cut > all - 12) { /* and it can be done again, to the end */
            CHECK(upload(BL_SLOT_A, total) && ask(0x04, 0, 0) == 0x84 && ask_activate(BL_SLOT_A) == 0x82);
            d = reset(0);
            CHECK(d.action == BL_ACT_START && d.slot == BL_SLOT_A && d.trial && memcmp(&flash[BL_SLOT_A_BASE - BL_LOADER_BASE], image, total) == 0);
            d = reset(BL_REQUEST_CONFIRM);
            CHECK(d.action == BL_ACT_START && !d.trial && d.state.confirmed == BL_SLOT_A);
        }
    }
    CHECK(old >= 1 && old <= 12 && none > 800);   /* the old program survives only the cuts inside the first record */
}

static void link_trouble(void)
{
    uint32_t t0;
    install_first();
    for (int i = 0; i < 300; i++) { to_boot[i] = (uint8_t)(i % 3 ? 0xA5 : 0x5A); } /* noise, then a frame cut short */
    to_boot_at = 0;
    to_boot_len = 300;
    while (to_boot_at < to_boot_len) { bl_proto_poll(&proto, now); }
    CHECK_EQ(to_host_len, 0);
    now += 300;
    CHECK_EQ(ask(0x01, 0, 0), 0x81);
    put_frame(0x01, 77, 0, 0);
    to_boot[7] ^= 1; /* wrong checksum: silence */
    to_host_len = 0;
    for (int i = 0; i < 50; i++) { bl_proto_poll(&proto, now++); }
    CHECK_EQ(to_host_len, 0);
    put_frame(0x01, 78, 0, 0);
    to_boot_len = 5; /* broken off: forgotten after the gap, the next one is understood at once */
    for (int i = 0; i < 250; i++) { bl_proto_poll(&proto, now++); }
    put_frame(0x07, 79, 0, 0);
    for (int i = 0; i < 12; i++) { bl_proto_poll(&proto, now++); }
    CHECK(to_host_len != 0u && to_host[2] == 0x81u && to_host[3] == 79u);
    t0 = now; /* BL-5: 120 s without a valid frame */
    while (bl_proto_poll(&proto, now) == BL_STAY && now - t0 < 200000u) { now++; }
    CHECK(now - t0 > 119900u && now - t0 < 120100u);
    boot();
    was_reset = false;
    CHECK_EQ(ask(0x08, 0, 0), 0x82); /* leave */
    for (int i = 0; i < 2000 && !was_reset; i++) { was_reset = bl_proto_poll(&proto, now++) == BL_RESET; }
    CHECK(was_reset && reset(0).slot == BL_SLOT_A);
}

static void guard(void)
{
    for (uint32_t a = BL_LOADER_BASE; a < BL_FLASH_END + BL_PAGE_SIZE; a += BL_PAGE_SIZE / 2u) {
        bool state = a >= 0x08008000u && a < 0x08009000u, in_a = a >= 0x08009000u && a < 0x08040000u;   /* 3.9.0: one slot, to the end of the flash */
        CHECK(bl_guard_allows(BL_SLOT_NONE, a) == state);
        CHECK(bl_guard_allows(BL_SLOT_A, a) == (state || in_a));
        CHECK(bl_guard_allows(BL_SLOT_GONE, a) == state);
        CHECK(bl_guard_allows(7, a) == state);
    }
    CHECK(!bl_guard_allows(BL_SLOT_GONE, 0x1FFFF800u) && !bl_guard_allows(BL_SLOT_A, 0x40022000u)); /* option bytes, registers */
}

int main(void)
{
    guard();
    whole_update();
    refusals();
    verified_is_forgotten();
    bad_images();
    no_key();
    power_cuts();
    link_trouble();
    return t_done("bl_proto");
}
