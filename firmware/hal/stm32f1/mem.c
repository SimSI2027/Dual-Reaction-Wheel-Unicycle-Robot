/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Copying and filling memory a word at a time (3.2.0, F23). The compiler's own helpers move one byte per turn of their loop; a tick copies and clears
 * some 700 bytes of structures, and the black box copies 1,600 in the tick that keeps a moment: 13,700 instructions of the 90,000 a tick may take.
 * Here: bytes until both ends stand on a word, then whole words, then the bytes that are left. Our own, from the definition of the two functions.
 *
 * Linked into the firmware only (build_target.py): the bootloader keeps what it has, byte for byte.
 * tests/host/test_mem.c holds both against the PC's own, for every length, offset and overlap-free pair it can think of.
 */
#include <stddef.h>
#include <stdint.h>

typedef uint32_t __attribute__((may_alias)) word_t; /* a word that may lie over bytes of any type */

/* An empty line of assembly in a loop: the compiler may not turn the loop back into a call of memcpy or memset, which would be a call of itself. */
#define NOT_AN_IDIOM __asm__ volatile("")

void *chip_copy(void *to, const void *from, size_t n)
{
    uint8_t *d = to;
    const uint8_t *s = from;
    if ((((uintptr_t)d ^ (uintptr_t)s) & 3u) == 0u) { /* both reach a word's edge together */
        while (n != 0u && ((uintptr_t)d & 3u) != 0u) { *d++ = *s++; n--; NOT_AN_IDIOM; }
        word_t *dw = (word_t *)(void *)d;
        const word_t *sw = (const word_t *)(const void *)s;
        while (n >= 4u) { *dw++ = *sw++; n -= 4u; NOT_AN_IDIOM; }
        d = (uint8_t *)dw;
        s = (const uint8_t *)sw;
    }
    while (n != 0u) { *d++ = *s++; n--; NOT_AN_IDIOM; }
    return to;
}

void *chip_fill(void *to, int value, size_t n)
{
    uint8_t *d = to;
    const uint8_t byte = (uint8_t)value;
    while (n != 0u && ((uintptr_t)d & 3u) != 0u) { *d++ = byte; n--; NOT_AN_IDIOM; }
    word_t *dw = (word_t *)(void *)d;
    const uint32_t word = (uint32_t)byte * 0x01010101u;
    while (n >= 4u) { *dw++ = word; n -= 4u; NOT_AN_IDIOM; }
    d = (uint8_t *)dw;
    while (n != 0u) { *d++ = byte; n--; NOT_AN_IDIOM; }
    return to;
}

#ifndef MEM_HOST_TEST /* on the chip these are the two functions themselves */
void *memcpy(void *to, const void *from, size_t n) { return chip_copy(to, from, n); }
void *memset(void *to, int value, size_t n) { return chip_fill(to, value, n); }
#endif
