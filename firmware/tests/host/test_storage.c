/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * H6: the storage record, bounds, the choice of the newer slot with wrapping
 * sequence numbers, a power cut after every byte of a save (one valid slot
 * always remains) and no write ever below 96 or above 223.
 */
#include <string.h>

#include "crc.h"
#include "storage.h"
#include "t.h"

/* ---- a 24-series chip: 256 bytes, chunk writes, a write cycle, a power cut after `budget` bytes ---- */
static struct {
    uint8_t  mem[256];
    long     budget;       /* bytes still written before the power goes; negative: forever */
    bool     dead;
    uint8_t  cut_value;    /* what the byte being written holds after the cut */
    int      busy_polls;   /* how long each write cycle lasts */
    int      busy_left;
    bool     absent, write_refused;
    long     writes, out_of_range;
} chip;

static int chip_read(void *ctx, uint16_t a, uint8_t *dst, uint16_t len)
{
    (void)ctx;
    if (chip.absent || chip.dead) { return -1; }
    memcpy(dst, chip.mem + a, len);
    return 0;
}

static int chip_write(void *ctx, uint16_t a, const uint8_t *src, uint8_t len)
{
    (void)ctx;
    if (chip.absent || chip.dead || chip.write_refused) { return -1; }
    CHECK(len <= 8 && a % 8 == 0);
    for (uint8_t i = 0; i < len; i++) {
        uint16_t at = (uint16_t)(a + i);
        if (at < 96 || at > 223) { chip.out_of_range++; }
        if (chip.budget == 0) {
            chip.mem[at] = chip.cut_value;
            chip.dead = true;
            return -1;
        }
        if (chip.budget > 0) { chip.budget--; }
        chip.mem[at] = src[i];
        chip.writes++;
    }
    chip.busy_left = chip.busy_polls;
    return 0;
}

static bool chip_busy(void *ctx)
{
    (void)ctx;
    if (chip.busy_left > 0) { chip.busy_left--; return true; }
    return false;
}

static const storage_dev_t CHIP = {chip_read, chip_write, chip_busy, 0};

static void blank(void)
{
    memset(&chip, 0, sizeof chip);
    memset(chip.mem, 0xFF, sizeof chip.mem);
    chip.budget = -1;
    chip.busy_polls = 3;
}

/* Saves what is given, stepping like a main loop; returns how it ended. */
static storage_status_t save(const settings_t *s)
{
    uint32_t ms = 1000;
    storage_status_t r;
    int calls = 0;
    storage_save_begin(&CHIP, s);
    do {
        r = storage_save_step(ms++);
        CHECK(++calls < 1000);
    } while (r == STORAGE_WORKING && calls < 1000);
    CHECK_EQ(storage_save_step(ms), STORAGE_IDLE);
    return r;
}

static storage_image_t power_on(void)
{
    storage_image_t image;
    chip.dead = false;
    chip.budget = -1;
    settings_init();
    storage_load(&CHIP, &image);
    storage_init(&image);
    return image;
}

static settings_t values(uint32_t first)
{
    settings_t s;
    settings_defaults(&s);
    s.gain[0] = first;
    s.gain[14] = 6;
    s.zero_roll_cd = 345;
    s.zero_pitch_cd = -55;
    s.features = 5;
    s.belt[0] = 35;
    s.belt[1] = 321;
    return s;
}

static void test_record(void)
{
    uint8_t raw[STORAGE_RECORD_SIZE];
    settings_t s = values(432), back;
    uint16_t seq;

    CHECK_EQ(crc16_ccitt_false((const uint8_t *)"123456789", 9), 0x29B1);
    storage_encode(&s, 0xBEEF, raw);
    CHECK(raw[0] == 'U' && raw[1] == '2' && raw[2] == 2 && raw[3] == 64 && raw[4] == 0xEF && raw[5] == 0xBE);
    CHECK(raw[6] == 0xB0 && raw[7] == 0x01 && raw[8] == 0);        /* first gain, 3 bytes little-endian */
    CHECK(raw[51] == 0x59 && raw[52] == 0x01 && raw[53] == 0xC9 && raw[54] == 0xFF && raw[55] == 5);
    CHECK(raw[2] == 2 && raw[57] == 35 && raw[58] == 0 && raw[59] == (321 & 0xFF) && raw[60] == (321 >> 8) && raw[61] == 0);
    CHECK(storage_decode(raw, &back, &seq));
    CHECK(seq == 0xBEEF && memcmp(&back, &s, sizeof s) == 0);

    /* any one bit wrong: not a record */
    for (int bit = 0; bit < 64 * 8; bit++) {
        raw[bit / 8] ^= (uint8_t)(1u << (bit % 8));
        CHECK(!storage_decode(raw, &back, &seq));
        raw[bit / 8] ^= (uint8_t)(1u << (bit % 8));
    }

    /* a good CRC is not enough: every value within its bounds (ST-3) */
    for (int which = 0; which < 4; which++) {
        settings_t bad = values(400);
        if (which == 0) { bad.gain[0] = 99999; }
        if (which == 1) { bad.zero_roll_cd = 900; }
        if (which == 2) { bad.zero_pitch_cd = -900; }
        if (which == 3) { bad.features = 8; }
        storage_encode(&bad, 1, raw);
        CHECK(!storage_decode(raw, &back, &seq));
    }
}

static void test_load_and_save(void)
{
    storage_image_t image;
    settings_t s = values(411);

    /* an empty chip: built-in values, flag 2, and nothing written by reading */
    blank();
    image = power_on();
    CHECK(image.answered && !image.valid);
    CHECK_EQ(storage_flags(settings_get()), FLAG_NO_SAVED_BLOCK);
    CHECK_EQ(chip.writes, 0);
    settings_set_gain(0, 422);
    CHECK_EQ(storage_flags(settings_get()), FLAG_NO_SAVED_BLOCK | FLAG_UNSAVED_CHANGES);

    /* no chip at all (Q5) */
    blank(); chip.absent = true;
    image = power_on();
    CHECK(!image.answered && !image.valid);
    CHECK_EQ(storage_flags(settings_get()), FLAG_NO_SAVED_BLOCK);

    /* save, and power on again */
    blank();
    power_on();
    CHECK_EQ(save(&s), STORAGE_SAVED);
    CHECK_EQ(storage_flags(&s), FLAG_SAVED_IN_USE);
    CHECK_EQ(chip.writes, 64);
    image = power_on();
    CHECK(image.valid && image.slot == 0 && image.sequence == 1);
    CHECK_EQ(settings_get()->gain[0], 411);
    CHECK_EQ(settings_get()->features, 5);
    CHECK_EQ(storage_flags(settings_get()), FLAG_SAVED_IN_USE);
    settings_set_zeros(350, -55);
    CHECK_EQ(storage_flags(settings_get()), FLAG_SAVED_IN_USE | FLAG_UNSAVED_CHANGES);

    /* the next saves alternate between the slots, sequence one higher each time */
    for (int n = 2; n <= 7; n++) {
        s = values(400u + (uint32_t)n);
        CHECK_EQ(save(&s), STORAGE_SAVED);
        image = power_on();
        CHECK(image.valid && image.slot == (uint8_t)((n - 1) % 2) && image.sequence == n);
        CHECK_EQ(settings_get()->gain[0], 400u + (uint32_t)n);
    }
    CHECK_EQ(chip.out_of_range, 0);
    for (int i = 0; i < 96; i++) { CHECK_EQ(chip.mem[i], 0xFF); }
    for (int i = 224; i < 256; i++) { CHECK_EQ(chip.mem[i], 0xFF); }
}

static void test_sequence_wrap(void)
{
    static const struct { uint16_t a, b; int newer; } CASES[] = {
        {1, 2, 1}, {2, 1, 0}, {0xFFFF, 0, 1}, {0, 0xFFFF, 0}, {0x7FFF, 0x8000, 1}, {5, 5, 0},
    };
    for (unsigned i = 0; i < sizeof CASES / sizeof CASES[0]; i++) {
        settings_t a = values(410), b = values(420);
        storage_image_t image;
        blank();
        storage_encode(&a, CASES[i].a, chip.mem + 96);
        storage_encode(&b, CASES[i].b, chip.mem + 160);
        image = power_on();
        CHECK(image.valid && image.slot == CASES[i].newer);
        /* and the next save goes to the other slot, with the next number */
        settings_t c = values(430);
        CHECK_EQ(save(&c), STORAGE_SAVED);
        image = power_on();
        CHECK(image.slot == 1 - CASES[i].newer);
        CHECK_EQ(image.sequence, (uint16_t)((CASES[i].newer ? CASES[i].b : CASES[i].a) + 1u));
    }
}

static void test_power_cuts(void)
{
    /* ST-5: cut after every byte of a save, with three states of the byte in flight, over a full and a half chip */
    static const uint8_t IN_FLIGHT[3] = {0xFF, 0x00, 0x5A};
    for (int history = 0; history < 3; history++) {
        for (int cut = 0; cut <= 64; cut++) {
            for (int v = 0; v < 3; v++) {
                settings_t old = values(500), next = values(501);
                storage_image_t image;
                blank();
                power_on();
                for (int i = 0; i < history; i++) {
                    settings_t h = values(400u + (uint32_t)i);
                    CHECK_EQ(save(&h), STORAGE_SAVED);
                }
                if (history == 0) { CHECK_EQ(save(&old), STORAGE_SAVED); }
                else { old = *settings_get(); CHECK_EQ(save(&old), STORAGE_SAVED); }
                power_on();
                old = *settings_get();

                chip.budget = cut;
                chip.cut_value = IN_FLIGHT[v];
                storage_status_t r = save(&next);
                image = power_on();
                CHECK(image.valid);
                if (cut < 64) {
                    CHECK_EQ(r, STORAGE_FAILED);
                    CHECK_EQ(settings_get()->gain[0], old.gain[0]);
                } else {
                    CHECK_EQ(settings_get()->gain[0], 501);
                }
                CHECK_EQ(chip.out_of_range, 0);
            }
        }
    }
}

static void test_failures(void)
{
    settings_t s = values(477);
    /* a write refused, a chip that stays busy, a read-back that differs: failed, the old record stays in use */
    blank(); power_on(); CHECK_EQ(save(&s), STORAGE_SAVED);
    s = values(478);
    chip.write_refused = true; CHECK_EQ(save(&s), STORAGE_FAILED); chip.write_refused = false;
    CHECK_EQ(storage_flags(&s), FLAG_SAVED_IN_USE | FLAG_UNSAVED_CHANGES);
    chip.busy_polls = 1000; CHECK_EQ(save(&s), STORAGE_FAILED); chip.busy_polls = 3; chip.busy_left = 0;
    chip.busy_polls = (int)STORAGE_BUSY_MS; CHECK_EQ(save(&s), STORAGE_SAVED); chip.busy_polls = 3;
    CHECK_EQ(power_on().valid, true);

    blank(); power_on();
    storage_save_begin(&CHIP, &s);
    uint32_t ms = 0;
    storage_status_t r;
    do {
        r = storage_save_step(ms++);
        if (chip.writes == 64) { chip.mem[100] ^= 1; chip.writes++; }  /* a bit that did not take */
    } while (r == STORAGE_WORKING);
    CHECK_EQ(r, STORAGE_FAILED);
    CHECK(!power_on().valid);
}

int main(void)
{
    test_record();
    test_load_and_save();
    test_sequence_wrap();
    test_power_cuts();
    test_failures();
    return t_done("storage");
}
