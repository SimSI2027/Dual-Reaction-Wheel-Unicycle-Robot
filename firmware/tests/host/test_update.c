/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H7, the whole cycle: the bootloader's decision and journal on a simulated
 * flash, the boot-info word, and the real firmware tick. A firmware that
 * confirms itself, one that cannot, and command 50.
 */
#include <math.h>
#include <string.h>

#include "bl_decide.h"
#include "crc.h"
#include "fw_tick.h"
#include "t.h"
#include "update.h"

/* ---- the boot-state pages ---- */
static uint8_t pages[BL_STATE_PAGES * BL_PAGE_SIZE];
static int f_read(void *c, uint32_t a, uint8_t *d, uint32_t n) { (void)c; memcpy(d, &pages[a - BL_STATE_BASE], n); return 0; }
static int f_program(void *c, uint32_t a, uint16_t v)
{
    (void)c;
    pages[a - BL_STATE_BASE] = (uint8_t)v;
    pages[a - BL_STATE_BASE + 1u] = (uint8_t)(v >> 8);
    return 0;
}
static int f_erase(void *c, uint32_t a) { (void)c; memset(&pages[(a - BL_STATE_BASE) & ~(BL_PAGE_SIZE - 1u)], 0xFF, BL_PAGE_SIZE); return 0; }
static const bl_flash_t FLASH = {f_read, f_program, f_erase, 0};
static bool slot_ok(void *c, uint8_t slot) { (void)c; (void)slot; return true; }

/* ---- the robot around them ---- */
static uint16_t request_register;
static bool watchdog_fired, power_was_off;
static boot_info_t info;
static fw_tick_in_t in;
static fw_tick_out_t out;
static int16_t jitter;

/* The bootloader's reset path, as boot_main.c does it. Returns what it did. */
static bl_decision_t bootloader(void)
{
    bl_journal_t journal;
    bl_decide_in_t d;
    bl_decision_t r;
    CHECK_EQ(bl_journal_scan(&FLASH, &journal), 0);
    d.journal_valid = journal.valid;
    d.state = journal.state;
    d.request = request_register;
    request_register = 0;
    d.button_held = false;
    d.reset_by_watchdog = watchdog_fired;
    d.slot_ok = slot_ok;
    d.ctx = 0;
    bl_decide(&d, &r);
    if (r.state_changed) { CHECK_EQ(bl_journal_append(&FLASH, &journal, &r.state), 0); }
    if (r.action == BL_ACT_START) {
        const boot_info_t note = {r.slot, r.trial, r.rolled_back, watchdog_fired, power_was_off};
        CHECK(boot_info_decode(boot_info_encode(&note), &info));
    }
    watchdog_fired = false;
    power_was_off = false;
    return r;
}

static void firmware_starts(void)
{
    sup_boot_t boot = {.sensor_ok = true, .storage_ok = true, .clock_ok = true};
    const storage_image_t empty = {.answered = true};
    boot.trial_unconfirmed = info.trial;
    boot.reset_by_watchdog = info.reset_by_watchdog;
    boot.power_on_reset = info.power_on_reset;
    fw_init(&boot);
    if (info.rolled_back) { fw_note_rolled_back(); }
    fw_apply_stored(&empty);
}

/* Lying on its side, still. */
static void ticks(uint32_t n, const uint8_t *frame, uint16_t len)
{
    for (uint32_t i = 0; i < n; i++) {
        memset(&in, 0, sizeof in);
        in.sample_new = true;
        in.battery_mv = 24000;
        in.accel[0] = -16323;
        in.accel[2] = -1428;
        in.gyro[0] = (int16_t)(jitter++ % 3);
        if (i == 0) { in.rx = frame; in.rx_len = len; }
        fw_tick(&in, &out);
    }
}

static const uint8_t NEUTRAL[6] = {0x79, 0x64, 0xFF, 0xFF, 0x0A, 0x0D};

static uint16_t command(uint8_t cc, uint16_t argument, uint8_t f[8])
{
    f[0] = 0x79; f[1] = 0x78; f[2] = cc; f[3] = (uint8_t)(argument >> 8); f[4] = (uint8_t)argument;
    f[5] = crc8_smbus(&f[2], 3);
    f[6] = 0x0A; f[7] = 0x0D;
    return 8;
}

static void installed(void) /* a program was confirmed; a new one was uploaded over it (3.9.0: one slot), verified and activated */
{
    bl_journal_t journal;
    bl_state_t st;
    memset(pages, 0xFF, sizeof pages);
    bl_state_empty(&st);
    st.confirmed = BL_SLOT_A;
    CHECK(bl_state_begin(&st, BL_SLOT_A));
    CHECK(bl_state_activate(&st, BL_SLOT_A));
    CHECK_EQ(bl_journal_scan(&FLASH, &journal), 0);
    CHECK_EQ(bl_journal_append(&FLASH, &journal, &st), 0);
    request_register = 0;
    watchdog_fired = false;
    power_was_off = true;
}

static void test_word(void)
{
    for (int bits = 0; bits < 32; bits++) {
        const boot_info_t a = {(uint8_t)(bits & 1), bits & 2, bits & 4, bits & 8, bits & 16};
        boot_info_t b;
        CHECK(boot_info_decode(boot_info_encode(&a), &b));
        CHECK(memcmp(&a, &b, sizeof a) == 0);
    }
    boot_info_t b;
    CHECK(!boot_info_decode(0, &b));
    CHECK(!boot_info_decode(0xFFFF, &b));
    CHECK(!boot_info_decode(BL_REQUEST_UPDATE, &b));
}

static void test_confirms(void)
{
    status_in_t s;
    uint8_t start[5] = {0x79, 0x62, 0x01, 0x0A, 0x0D};
    installed();
    bl_decision_t r = bootloader();
    CHECK(r.action == BL_ACT_START && r.slot == BL_SLOT_A && r.trial);
    firmware_starts();

    ticks(1000, 0, 0);
    ticks(1, start, 5);
    fw_status(&s);
    CHECK(s.reason == REASON_START_TRIAL && (s.flags & FLAG_TRIAL));
    CHECK_EQ(fw_reset_request(), BL_REQUEST_NONE);       /* too early */
    ticks(UPDATE_CONFIRM_TICKS, NEUTRAL, 6);             /* 30 s, one frame heard */
    CHECK_EQ(fw_reset_request(), BL_REQUEST_CONFIRM);
    request_register = BL_REQUEST_CONFIRM;

    r = bootloader();
    CHECK(r.action == BL_ACT_START && r.slot == BL_SLOT_A && !r.trial && !r.rolled_back);
    CHECK_EQ(r.state.confirmed, BL_SLOT_A);
    firmware_starts();
    ticks(UPDATE_CONFIRM_TICKS + 1000, NEUTRAL, 6);
    CHECK_EQ(fw_reset_request(), BL_REQUEST_NONE);       /* confirmed: nothing more to do */
    fw_status(&s);
    CHECK(!(s.flags & (FLAG_TRIAL | FLAG_ROLLED_BACK)));
}

static void test_one_frame_is_enough(void)
{
    installed();
    bootloader();
    firmware_starts();
    ticks(1, NEUTRAL, 5);                                /* cut short: not a frame */
    ticks(UPDATE_CONFIRM_TICKS + 1000, 0, 0);
    CHECK_EQ(fw_reset_request(), BL_REQUEST_NONE);
    ticks(1, NEUTRAL, 6);
    ticks(5, 0, 0);
    CHECK_EQ(fw_reset_request(), BL_REQUEST_CONFIRM);
}

static void test_cannot_confirm(void)
{
    status_in_t s;
    installed();
    /* nobody can talk to it: after three starts the bootloader goes back */
    for (int start = 1; start <= 3; start++) {
        bl_decision_t r = bootloader();
        CHECK(r.action == BL_ACT_START && r.slot == BL_SLOT_A && r.trial);
        firmware_starts();
        ticks(UPDATE_CONFIRM_TICKS + 2000, 0, 0);
        CHECK_EQ(fw_reset_request(), BL_REQUEST_NONE);
        power_was_off = true;
    }
    /* 3.9.0, one slot: there is no old program to go back to. The bootloader starts nothing and waits for an update, and says "given up" there */
    bl_decision_t r = bootloader();
    CHECK(r.action == BL_ACT_UPDATE && r.why == BL_WHY_NO_IMAGE && r.rolled_back);
    r = bootloader();
    CHECK(r.action == BL_ACT_UPDATE && r.why == BL_WHY_NO_IMAGE);   /* and at every reset after it */

    /* one that hangs: one watchdog reset is enough */
    installed();
    r = bootloader();
    CHECK(r.trial);
    firmware_starts();
    watchdog_fired = true;
    r = bootloader();
    CHECK(r.action == BL_ACT_UPDATE && r.why == BL_WHY_NO_IMAGE && r.rolled_back);

    /* a confirmed program that the watchdog reset refuses starts until the power is off, as ever (SF-10) */
    installed();
    r = bootloader();
    firmware_starts();
    ticks(UPDATE_CONFIRM_TICKS, NEUTRAL, 6);
    request_register = fw_reset_request();
    r = bootloader();
    CHECK(r.action == BL_ACT_START && !r.trial);
    watchdog_fired = true;
    r = bootloader();
    CHECK(r.action == BL_ACT_START && !r.trial && !r.rolled_back);
    firmware_starts();
    ticks(1000, 0, 0);
    uint8_t start_key[5] = {0x79, 0x62, 0x01, 0x0A, 0x0D};
    ticks(1, start_key, 5);
    fw_status(&s);
    CHECK_EQ(s.reason, REASON_WATCHDOG);
}

static void test_command_50(void)
{
    static const uint8_t AS_SPECIFIED[8] = {0x79, 0x78, 0x50, 0x55, 0x50, 0xDE, 0x0A, 0x0D};
    uint8_t f[8];
    installed();
    bootloader();
    firmware_starts();
    ticks(1000, 0, 0);
    command(0x50, 0x5550, f);
    CHECK(memcmp(f, AS_SPECIFIED, 8) == 0);
    ticks(1, f, command(0x50, 0x5055, f));               /* the wrong argument */
    CHECK_EQ(fw_reset_request(), BL_REQUEST_NONE);
    ticks(1, AS_SPECIFIED, 8);
    CHECK_EQ(fw_reset_request(), BL_REQUEST_UPDATE);
    CHECK_EQ(fw_reset_request(), BL_REQUEST_NONE);       /* asked once, answered once */
    request_register = BL_REQUEST_UPDATE;
    bl_decision_t r = bootloader();
    CHECK(r.action == BL_ACT_UPDATE && r.why == BL_WHY_REQUESTED);

    /* refused while standing: nothing to reset for */
    installed();
    bootloader();
    firmware_starts();
    for (int i = 0; i < 1000; i++) {
        memset(&in, 0, sizeof in);
        in.sample_new = true;
        in.battery_mv = 24000;
        in.accel[2] = 16384;                             /* upright */
        in.gyro[0] = (int16_t)(jitter++ % 3);
        if (i == 999) { in.rx = AS_SPECIFIED; in.rx_len = 8; }
        fw_tick(&in, &out);
    }
    CHECK_EQ(fw_reset_request(), BL_REQUEST_NONE);
}

int main(void)
{
    test_word();
    test_confirms();
    test_one_frame_is_enough();
    test_cannot_confirm();
    test_command_50();
    return t_done("update");
}
