/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "bl_journal.h"

#include <string.h>

#include "crc.h"

#define MAGIC_LO 0x42u
#define MAGIC_HI 0x4Au

static uint32_t record_address(uint8_t page, uint16_t index)
{
    return BL_STATE_BASE + (uint32_t)page * BL_PAGE_SIZE + (uint32_t)index * BL_RECORD_SIZE;
}

static bool slot_value_ok(uint8_t slot) { return slot == BL_SLOT_A || slot == BL_SLOT_GONE || slot == BL_SLOT_NONE; }

void bl_state_empty(bl_state_t *st)
{
    st->seq = 0;
    st->confirmed = BL_SLOT_NONE;
    st->trial = BL_SLOT_NONE;
    st->trial_starts = 0;
    st->slot_flags[0] = BL_FLAG_NEVER_CONFIRMED;
    st->slot_flags[1] = BL_FLAG_NEVER_CONFIRMED;
}

void bl_state_encode(const bl_state_t *st, uint8_t raw[BL_RECORD_SIZE])
{
    uint16_t crc;
    memset(raw, 0, BL_RECORD_SIZE);
    raw[0] = MAGIC_LO;
    raw[1] = MAGIC_HI;
    raw[2] = (uint8_t)st->seq;
    raw[3] = (uint8_t)(st->seq >> 8);
    raw[4] = st->confirmed;
    raw[5] = st->trial;
    raw[6] = st->trial_starts;
    raw[7] = st->slot_flags[0];
    raw[8] = st->slot_flags[1];
    crc = crc16_ccitt_false(raw, BL_RECORD_SIZE - 2u);
    raw[14] = (uint8_t)crc;
    raw[15] = (uint8_t)(crc >> 8);
}

bool bl_state_decode(const uint8_t raw[BL_RECORD_SIZE], bl_state_t *st)
{
    uint16_t crc = (uint16_t)(raw[14] | ((uint16_t)raw[15] << 8));
    if (raw[0] != MAGIC_LO || raw[1] != MAGIC_HI) { return false; }
    if (crc16_ccitt_false(raw, BL_RECORD_SIZE - 2u) != crc) { return false; }
    if (!slot_value_ok(raw[4]) || !slot_value_ok(raw[5])) { return false; }
    if (raw[5] != BL_SLOT_NONE && raw[5] == raw[4]) { return false; } /* the confirmed slot is never on trial */
    for (int i = 9; i < 14; i++) {
        if (raw[i] != 0u) { return false; }
    }
    st->seq = (uint16_t)(raw[2] | ((uint16_t)raw[3] << 8));
    st->confirmed = raw[4];
    st->trial = raw[5];
    st->trial_starts = raw[6];
    st->slot_flags[0] = raw[7];
    st->slot_flags[1] = raw[8];
    return true;
}

static bool is_erased(const uint8_t raw[BL_RECORD_SIZE])
{
    for (uint32_t i = 0; i < BL_RECORD_SIZE; i++) {
        if (raw[i] != 0xFFu) { return false; }
    }
    return true;
}

int bl_journal_scan(const bl_flash_t *f, bl_journal_t *j)
{
    int used[BL_STATE_PAGES] = {0, 0}; /* records in use from the page start, counting damaged ones */
    memset(j, 0, sizeof *j);
    bl_state_empty(&j->state);
    for (uint8_t page = 0; page < BL_STATE_PAGES; page++) {
        for (uint16_t i = 0; i < BL_RECORDS_A_PAGE; i++) {
            uint8_t raw[BL_RECORD_SIZE];
            bl_state_t st;
            if (f->read(f->ctx, record_address(page, i), raw, BL_RECORD_SIZE) != 0) { return -1; }
            if (is_erased(raw)) { continue; }
            used[page] = (int)i + 1;
            if (!bl_state_decode(raw, &st)) { continue; }
            if (!j->valid || (int16_t)(uint16_t)(st.seq - j->state.seq) > 0) {
                j->valid = true;
                j->state = st;
                j->page = page;
            }
        }
    }
    if (j->valid) {
        j->next = (uint16_t)used[j->page];
        j->other_dirty = used[1u - j->page] != 0;
    } else {
        /* Nothing readable. Page 0 counts as full if anything is in it, so the first write erases first. */
        j->page = 0;
        j->next = used[0] != 0 ? BL_RECORDS_A_PAGE : 0u;
        j->other_dirty = used[1] != 0;
    }
    return 0;
}

static int write_record(const bl_flash_t *f, uint8_t page, uint16_t index, const uint8_t raw[BL_RECORD_SIZE])
{
    uint8_t back[BL_RECORD_SIZE];
    uint32_t address = record_address(page, index);
    for (uint32_t i = 0; i < BL_RECORD_SIZE; i += 2u) {
        if (f->program16(f->ctx, address + i, (uint16_t)(raw[i] | ((uint16_t)raw[i + 1u] << 8))) != 0) { return -1; }
    }
    if (f->read(f->ctx, address, back, BL_RECORD_SIZE) != 0) { return -1; }
    return memcmp(back, raw, BL_RECORD_SIZE) == 0 ? 0 : -1;
}

int bl_journal_append(const bl_flash_t *f, bl_journal_t *j, const bl_state_t *next)
{
    uint8_t raw[BL_RECORD_SIZE];
    bl_state_t st = *next;
    uint8_t other = (uint8_t)(1u - j->page);

    st.seq = j->valid ? (uint16_t)(j->state.seq + 1u) : 1u;
    bl_state_encode(&st, raw);

    /* Room in the page: the next free record. One that will not take the write is skipped. */
    while (j->next < BL_RECORDS_A_PAGE) {
        uint16_t index = j->next++;
        if (write_record(f, j->page, index, raw) == 0) {
            j->valid = true;
            j->state = st;
            return 0;
        }
    }
    /* Page full: erase the other page, write the state there, and only then erase the full page. */
    if (f->erase_page(f->ctx, record_address(other, 0)) != 0) { return -1; }
    if (write_record(f, other, 0, raw) != 0) { return -1; }
    j->valid = true;
    j->state = st;
    j->other_dirty = true; /* the full page, until it is erased */
    if (f->erase_page(f->ctx, record_address(j->page, 0)) == 0) { j->other_dirty = false; }
    j->page = other;
    j->next = 1;
    return 0;
}

int bl_journal_tidy(const bl_flash_t *f, bl_journal_t *j)
{
    if (!j->other_dirty) { return 0; }
    if (f->erase_page(f->ctx, record_address((uint8_t)(1u - j->page), 0)) != 0) { return -1; }
    j->other_dirty = false;
    return 0;
}
