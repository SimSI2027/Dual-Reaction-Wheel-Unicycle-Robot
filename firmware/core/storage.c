/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "storage.h"

#include <string.h>

#include "crc.h"

#define LAYOUT_VERSION 2u /* 2: the drive belt at 57 */

static const uint16_t SLOT_ADDRESS[2] = {STORAGE_SLOT_A, STORAGE_SLOT_B};

typedef enum { STEP_NONE = 0, STEP_WRITE, STEP_WAIT, STEP_VERIFY } step_t;

static struct {
    bool       have_block;     /* a good record is on the chip */
    uint8_t    slot;           /* where it is */
    uint16_t   sequence;
    settings_t saved;          /* what it holds, or the built-in values when there is none */
    /* a save under way */
    step_t     step;
    const storage_dev_t *dev;
    settings_t pending;
    uint8_t    target;
    uint16_t   done;           /* bytes written, or verified */
    uint32_t   wait_since;
    bool       waiting;
    uint8_t    raw[STORAGE_RECORD_SIZE];
} st;

/* ---- the record ---- */

static void put16(uint8_t *p, uint32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static uint16_t get16(const uint8_t *p) { return (uint16_t)(p[0] | ((uint16_t)p[1] << 8)); }

void storage_encode(const settings_t *s, uint16_t sequence, uint8_t raw[STORAGE_RECORD_SIZE])
{
    memset(raw, 0, STORAGE_RECORD_SIZE);
    raw[0] = 'U';
    raw[1] = '2';
    raw[2] = LAYOUT_VERSION;
    raw[3] = STORAGE_RECORD_SIZE;
    put16(raw + 4, sequence);
    for (int i = 0; i < SETTINGS_GAINS; i++) {
        uint8_t *g = raw + 6 + 3 * i;
        g[0] = (uint8_t)s->gain[i];
        g[1] = (uint8_t)(s->gain[i] >> 8);
        g[2] = (uint8_t)(s->gain[i] >> 16);
    }
    put16(raw + 51, (uint16_t)s->zero_roll_cd);
    put16(raw + 53, (uint16_t)s->zero_pitch_cd);
    put16(raw + 55, s->features);
    for (int i = 0; i < SETTINGS_BELT; i++) { put16(raw + 57 + 2 * i, s->belt[i]); }
    put16(raw + 62, crc16_ccitt_false(raw, 62));
}

bool storage_decode(const uint8_t raw[STORAGE_RECORD_SIZE], settings_t *s, uint16_t *sequence)
{
    if (raw[0] != 'U' || raw[1] != '2' || raw[2] != LAYOUT_VERSION || raw[3] != STORAGE_RECORD_SIZE) { return false; }
    if (get16(raw + 62) != crc16_ccitt_false(raw, 62)) { return false; }
    memset(s, 0, sizeof *s);
    for (int i = 0; i < SETTINGS_GAINS; i++) {
        const uint8_t *g = raw + 6 + 3 * i;
        s->gain[i] = (uint32_t)g[0] | ((uint32_t)g[1] << 8) | ((uint32_t)g[2] << 16);
    }
    s->zero_roll_cd = (int16_t)get16(raw + 51);
    s->zero_pitch_cd = (int16_t)get16(raw + 53);
    s->features = get16(raw + 55);
    for (int i = 0; i < SETTINGS_BELT; i++) { s->belt[i] = get16(raw + 57 + 2 * i); }
    *sequence = get16(raw + 4);
    return settings_in_bounds(s);
}

void storage_load(const storage_dev_t *dev, storage_image_t *out)
{
    memset(out, 0, sizeof *out);
    out->answered = true;
    for (uint8_t slot = 0; slot < 2u; slot++) {
        uint8_t raw[STORAGE_RECORD_SIZE];
        settings_t s;
        uint16_t sequence;
        if (dev->read(dev->ctx, SLOT_ADDRESS[slot], raw, STORAGE_RECORD_SIZE) != 0) {
            out->answered = false;
            out->valid = false;
            return;
        }
        if (!storage_decode(raw, &s, &sequence)) { continue; }
        if (!out->valid || (int16_t)(uint16_t)(sequence - out->sequence) > 0) { /* newer, wrapping (06) */
            out->valid = true;
            out->slot = slot;
            out->sequence = sequence;
            out->settings = s;
        }
    }
}

/* ---- the state in use ---- */

void storage_init(const storage_image_t *image)
{
    memset(&st, 0, sizeof st);
    settings_defaults(&st.saved);
    if (image->answered && image->valid && settings_apply(&image->settings)) {
        st.have_block = true;
        st.slot = image->slot;
        st.sequence = image->sequence;
        st.saved = image->settings;
    }
}

uint16_t storage_flags(const settings_t *in_use)
{
    uint16_t flags = st.have_block ? FLAG_SAVED_IN_USE : FLAG_NO_SAVED_BLOCK;
    if (memcmp(in_use->gain, st.saved.gain, sizeof st.saved.gain) != 0 || in_use->zero_roll_cd != st.saved.zero_roll_cd
        || in_use->zero_pitch_cd != st.saved.zero_pitch_cd
        || memcmp(in_use->belt, st.saved.belt, sizeof st.saved.belt) != 0) {
        flags |= FLAG_UNSAVED_CHANGES;
    }
    return flags;
}

/* ---- saving ---- */

void storage_save_begin(const storage_dev_t *dev, const settings_t *s)
{
    st.dev = dev;
    st.pending = *s;
    st.target = st.have_block ? (uint8_t)(1u - st.slot) : 0u; /* never the one in use */
    storage_encode(s, (uint16_t)(st.have_block ? st.sequence + 1u : 1u), st.raw);
    st.done = 0;
    st.waiting = false;
    st.step = STEP_WRITE;
}

static storage_status_t fail(void)
{
    st.step = STEP_NONE; /* the other slot stays in use */
    return STORAGE_FAILED;
}

storage_status_t storage_save_step(uint32_t now_ms)
{
    uint16_t address;
    if (st.step == STEP_NONE) { return STORAGE_IDLE; }
    address = (uint16_t)(SLOT_ADDRESS[st.target] + st.done);

    switch (st.step) {
    case STEP_WRITE:
        if (st.dev->write_chunk(st.dev->ctx, address, st.raw + st.done, STORAGE_CHUNK) != 0) { return fail(); }
        st.wait_since = now_ms;
        st.step = STEP_WAIT;
        break;

    case STEP_WAIT:
        if (st.dev->busy(st.dev->ctx)) {
            if (now_ms - st.wait_since > STORAGE_BUSY_MS) { return fail(); }
            break;
        }
        st.done = (uint16_t)(st.done + STORAGE_CHUNK);
        st.step = st.done < STORAGE_RECORD_SIZE ? STEP_WRITE : STEP_VERIFY;
        if (st.step == STEP_VERIFY) { st.done = 0; }
        break;

    default: { /* STEP_VERIFY: read back and compare, a chunk a call (TM-5) */
        uint8_t back[STORAGE_CHUNK];
        if (st.dev->read(st.dev->ctx, address, back, STORAGE_CHUNK) != 0 || memcmp(back, st.raw + st.done, STORAGE_CHUNK) != 0) {
            return fail();
        }
        st.done = (uint16_t)(st.done + STORAGE_CHUNK);
        if (st.done >= STORAGE_RECORD_SIZE) {
            st.have_block = true;
            st.slot = st.target;
            st.sequence = (uint16_t)get16(st.raw + 4);
            st.saved = st.pending;
            st.step = STEP_NONE;
            return STORAGE_SAVED;
        }
        break;
    }
    }
    return STORAGE_WORKING;
}
