/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The chip's own copy and fill (hal/stm32f1/mem.c) against the PC's: every length from 0 to 70 at every offset of source and target within a word,
 * and random longer ones; the bytes before and after the target stay as they were.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "t.h"

void *chip_copy(void *to, const void *from, size_t n);
void *chip_fill(void *to, int value, size_t n);

static uint32_t seed = 20261228u;
static uint8_t next(void) { seed = seed * 1664525u + 1013904223u; return (uint8_t)(seed >> 24); }

#define ROOM 2200
static uint32_t words_a[ROOM / 4 + 4], words_b[ROOM / 4 + 4], words_c[ROOM / 4 + 4]; /* on a word's edge, whatever the PC does with byte arrays */

static void one(size_t n, size_t from_off, size_t to_off)
{
    uint8_t *from = (uint8_t *)words_a, *got = (uint8_t *)words_b, *want = (uint8_t *)words_c;
    for (size_t i = 0; i < ROOM; i++) { from[i] = next(); got[i] = want[i] = next(); }
    CHECK(chip_copy(got + 8 + to_off, from + 8 + from_off, n) == got + 8 + to_off);
    memcpy(want + 8 + to_off, from + 8 + from_off, n);
    CHECK(memcmp(got, want, ROOM) == 0);
    const int value = next();
    CHECK(chip_fill(got + 8 + to_off, value, n) == got + 8 + to_off);
    memset(want + 8 + to_off, value, n);
    CHECK(memcmp(got, want, ROOM) == 0);
}

int main(void)
{
    for (size_t n = 0; n <= 70; n++) {
        for (size_t a = 0; a < 4; a++) { for (size_t b = 0; b < 4; b++) { one(n, a, b); } }
    }
    for (int k = 0; k < 2000; k++) { one((size_t)(next() * 8u + next() % 8u), next() % 4u, next() % 4u); }
    CHECK(chip_fill(words_b, 0x1FF, 0) == words_b); /* nothing to do is nothing done; a value beyond a byte is its low byte */
    one(1600, 0, 0);                                  /* the black box's moment */
    return t_done("mem");
}
