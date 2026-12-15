/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "proto_parser.h"

#include <string.h>

#include "crc.h"

enum { LOOK_SKIP, LOOK_BROKEN, LOOK_MORE, LOOK_FRAME };

static const uint8_t STOP_FRAME[5] = {0x79, 0x62, 0x02, 0x0A, 0x0D};

void pp_init(pp_t *pp) { memset(pp, 0, sizeof *pp); }

/* The trailer 0A 0D at total-2 and total-1, as far as the bytes are there. */
static bool trailer_possible(const uint8_t *b, uint8_t len, uint8_t total)
{
    if (len > (uint8_t)(total - 2u) && b[total - 2u] != 0x0A) { return false; }
    if (len > (uint8_t)(total - 1u) && b[total - 1u] != 0x0D) { return false; }
    return true;
}

/*
 * Looks at the stored bytes from the first one. Every byte is checked as soon
 * as it is there, so a wrong frame is given up at its first wrong byte and
 * never waits for bytes that belong to the next frame.
 */
static int look(const uint8_t *b, uint8_t len, uint8_t *total)
{
    if (b[0] == 0x79) {
        if (len < 2u) { return LOOK_MORE; }
        switch (b[1]) {
        case 0x62: *total = 5; break;
        case 0x64: *total = 6; break;
        case 0x76: *total = 5; break;
        case 0x78: *total = 8; break;
        default: return LOOK_BROKEN;
        }
        if (b[1] == 0x78 && len > 5u && crc8_smbus(&b[2], 3) != b[5]) { return LOOK_BROKEN; }
        if (!trailer_possible(b, len, *total)) { return LOOK_BROKEN; }
        return len < *total ? LOOK_MORE : LOOK_FRAME;
    }
    if (b[0] == 0xAA) {
        uint8_t digits = 0;
        if (len < 2u) { return LOOK_MORE; }
        if (b[1] != 0xAF) { return LOOK_BROKEN; }
        for (uint8_t i = 2; i < 7u && i < len; i++) {
            if (b[i] > 5u) { return LOOK_BROKEN; }
            digits = (uint8_t)(digits + b[i]);
        }
        if (len < 7u) { return LOOK_MORE; }
        *total = (uint8_t)(7u + digits + 2u); /* at most 34 */
        for (uint8_t i = 7; i < (uint8_t)(7u + digits) && i < len; i++) {
            if (b[i] < '0' || b[i] > '9') { return LOOK_BROKEN; }
        }
        if (!trailer_possible(b, len, *total)) { return LOOK_BROKEN; }
        return len < *total ? LOOK_MORE : LOOK_FRAME;
    }
    return LOOK_SKIP; /* PR-7: bytes outside a frame */
}

static void drop_front(pp_t *pp, uint8_t n)
{
    pp->len = (uint8_t)(pp->len - n);
    memmove(pp->buf, pp->buf + n, pp->len);
    memmove(pp->at, pp->at + n, (size_t)pp->len * sizeof pp->at[0]);
}

static void decode(const uint8_t *b, pp_frame_t *out)
{
    memset(out, 0, sizeof *out);
    if (b[0] == 0xAA) {
        const uint8_t *digit = &b[7];
        out->kind = PP_FRAME_SETTINGS;
        for (int slot = 0; slot < 5; slot++) {
            out->present[slot] = b[2 + slot] != 0u;
            for (uint8_t k = 0; k < b[2 + slot]; k++) {
                out->values[slot] = out->values[slot] * 10u + (uint32_t)(*digit++ - '0');
            }
        }
        return;
    }
    switch (b[1]) {
    case 0x62:
        out->kind = PP_FRAME_KEY;
        out->key = b[2];
        break;
    case 0x64:
        out->kind = PP_FRAME_JOYSTICK;
        out->angle = (uint16_t)(b[2] + b[3]);
        break;
    case 0x76:
        out->kind = PP_FRAME_SHORT;
        out->value = b[2];
        break;
    default:
        out->kind = PP_FRAME_COMMAND;
        out->command = b[2];
        out->argument = (int16_t)(uint16_t)(((uint16_t)b[3] << 8) | b[4]);
        break;
    }
}

void pp_push(pp_t *pp, uint8_t byte, uint32_t now_tick)
{
    /* The raw stop matcher sees every byte, before and apart from the frames. */
    if (byte == STOP_FRAME[pp->stop_progress]) {
        if (++pp->stop_progress == sizeof STOP_FRAME) {
            pp->raw_stop = true;
            pp->stop_progress = 0;
        }
    } else {
        pp->stop_progress = byte == STOP_FRAME[0] ? 1u : 0u;
    }

    if (pp->len >= PP_MAX_FRAME) { /* cannot happen while pp_next() is called after each push */
        pp->link_errors++;
        return;
    }
    pp->buf[pp->len] = byte;
    pp->at[pp->len] = (uint16_t)now_tick;
    pp->len++;
}

/* PR-4: the first n stored bytes arrived close enough together, and not too long apart end to end. */
static bool in_time(const pp_t *pp, uint8_t n)
{
    for (uint8_t i = 1; i < n; i++) {
        if ((uint16_t)(pp->at[i] - pp->at[i - 1u]) > PP_GAP_TICKS) { return false; }
    }
    return (uint16_t)(pp->at[n - 1u] - pp->at[0]) <= PP_FRAME_TICKS;
}

bool pp_next(pp_t *pp, uint32_t now_tick, pp_frame_t *out)
{
    while (pp->len > 0u) {
        uint8_t total = 0;
        int what = look(pp->buf, pp->len, &total);
        if (what == LOOK_MORE) {
            if (in_time(pp, pp->len) && (uint16_t)((uint16_t)now_tick - pp->at[pp->len - 1u]) <= PP_GAP_TICKS
                && (uint16_t)((uint16_t)now_tick - pp->at[0]) <= PP_FRAME_TICKS) {
                return false;
            }
            what = LOOK_BROKEN; /* PR-4: not complete in time */
        }
        if (what == LOOK_FRAME && !in_time(pp, total)) {
            what = LOOK_BROKEN; /* PR-4 again, for a caller that did not ask every tick */
        }
        if (what == LOOK_FRAME) {
            decode(pp->buf, out);
            drop_front(pp, total);
            pp->valid_frames++;
            return true;
        }
        if (what == LOOK_BROKEN) {
            pp->link_errors++;
            if (pp->buf[0] == 0xAA) { pp->settings_refused = true; }
        }
        drop_front(pp, 1); /* PR-3: go on from the byte after the one that started it */
    }
    return false;
}

bool pp_take_raw_stop(pp_t *pp)
{
    bool seen = pp->raw_stop;
    pp->raw_stop = false;
    return seen;
}

bool pp_take_settings_refused(pp_t *pp)
{
    bool seen = pp->settings_refused;
    pp->settings_refused = false;
    return seen;
}
