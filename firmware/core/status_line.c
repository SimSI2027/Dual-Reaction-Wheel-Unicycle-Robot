/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The Bluetooth status line (02-protocol PR-13 to PR-18):
 *
 *   A:<roll>B:<pitch>C:<volts>VD:<A>E:<B>F:<drive>G<g>H<h>I<i>J<j>K<k>;
 *
 * Integers only, no printf (TM-4). Every value is limited to the digits the
 * app's pattern allows, whatever it is handed.
 */
#include "modules.h"

typedef struct {
    char    *dst;
    uint16_t size, len;
} writer_t;

static void put_char(writer_t *w, char c)
{
    if (w->len < w->size) { w->dst[w->len] = c; }
    w->len++;
}

static void put_text(writer_t *w, const char *s)
{
    while (*s) { put_char(w, *s++); }
}

static void put_unsigned(writer_t *w, uint32_t v, uint8_t min_digits)
{
    char digits[10];
    uint8_t n = 0;
    do {
        digits[n++] = (char)('0' + v % 10u);
        v /= 10u;
    } while (v != 0u || n < min_digits);
    while (n > 0u) { put_char(w, digits[--n]); }
}

static void put_int(writer_t *w, int32_t v, int32_t limit)
{
    if (v > limit) { v = limit; }
    if (v < -limit) { v = -limit; }
    if (v < 0) {
        put_char(w, '-');
        v = -v;
    }
    put_unsigned(w, (uint32_t)v, 1);
}

/* An angle in 0.01 deg, written in degrees with exactly one decimal, rounded half away from zero. */
static void put_angle(writer_t *w, int32_t cd)
{
    bool negative = cd < 0;
    uint32_t tenths;
    if (cd > 3600000) { cd = 3600000; }
    if (cd < -3600000) { cd = -3600000; }
    tenths = ((uint32_t)(negative ? -cd : cd) + 5u) / 10u;
    if (negative && tenths != 0u) { put_char(w, '-'); }
    put_unsigned(w, tenths / 10u, 1);
    put_char(w, '.');
    put_unsigned(w, tenths % 10u, 1);
}

static void put_field(writer_t *w, char tag, int32_t v)
{
    put_char(w, tag);
    put_int(w, v, 999999);
}

uint16_t status_line_format(char *dst, uint16_t size, const status_in_t *in)
{
    writer_t w = {dst, size, 0};
    uint32_t centivolts = ((uint32_t)in->battery_mv + 5u) / 10u;
    int32_t field[5] = {0, 0, 0, 0, 0};

    put_text(&w, "A:");
    put_angle(&w, in->roll_cd);
    put_text(&w, "B:");
    put_angle(&w, in->pitch_cd);
    put_text(&w, "C:");
    put_unsigned(&w, centivolts / 100u, 1);
    put_char(&w, '.');
    put_unsigned(&w, centivolts % 100u, 2);
    put_text(&w, "VD:");
    put_int(&w, in->fly_a, 99999);
    put_text(&w, "E:");
    put_int(&w, in->fly_b, 99999);
    put_text(&w, "F:");
    put_int(&w, in->drive, 99999);

    if (in->page >= 1u && in->page <= 3u) {
        for (int i = 0; i < 5; i++) {
            uint32_t g = in->gain[5 * (in->page - 1) + i];
            field[i] = g > 999999u ? 999999 : (int32_t)g;
        }
    } else if (in->page == 4u) {
        field[0] = in->zero_roll_cd;
        field[1] = in->zero_pitch_cd;
        field[2] = FW_VERSION;
        field[3] = in->reason;
        field[4] = (int32_t)(in->flags & FLAGS_V1_MASK); /* PR-16 */
    } else if (in->page == PAGE_BELT) { /* PR-18 */
        field[0] = in->belt[BELT_SLACK];
        field[1] = in->belt[BELT_STEP];
        field[4] = (int32_t)PAGE_BELT;
    } else { /* PR-17: page 5 */
        field[0] = (int32_t)PAGE_ALL_FLAGS;
        field[1] = in->flags;
    }
    for (int i = 0; i < 5; i++) { put_field(&w, (char)('G' + i), field[i]); }
    put_text(&w, ";\r\n");

    return w.len <= size ? w.len : 0u;
}
