/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The words the bootloader and the firmware pass each other in backup
 * registers (07-bootloader). Header only: both include it.
 */
#ifndef BOOT_INFO_H
#define BOOT_INFO_H

#include <stdbool.h>
#include <stdint.h>

/* Request words the firmware leaves before a reset (register 1). */
#define BL_REQUEST_NONE     0x0000u
#define BL_REQUEST_UPDATE   0x5550u  /* command 50: stay in the bootloader */
#define BL_REQUEST_CONFIRM  0x4F4Bu  /* the trial image passed its self-test (BL-4) */

/*
 * What the bootloader tells the firmware it starts (register 2). The
 * bootloader reads and clears the reset flags, so it passes the cause on.
 */
typedef struct {
    uint8_t slot;              /* 0 = A, 1 = B */
    bool    trial;             /* not yet confirmed: no start (BL-4) */
    bool    rolled_back;       /* a trial or a damaged slot was given up (flag 2048) */
    bool    reset_by_watchdog; /* the reset that led here (SF-10) */
    bool    power_on_reset;    /* the power was off */
} boot_info_t;

#define BOOT_INFO_MARK 0xB100u /* high byte: a word the bootloader wrote */

static inline uint16_t boot_info_encode(const boot_info_t *i)
{
    return (uint16_t)(BOOT_INFO_MARK | (i->slot == 1u ? 1u : 0u) | (i->trial ? 2u : 0u) | (i->rolled_back ? 4u : 0u)
                      | (i->reset_by_watchdog ? 8u : 0u) | (i->power_on_reset ? 16u : 0u));
}

/* False: not a word of the bootloader's; the firmware then goes by its own reset flags. */
static inline bool boot_info_decode(uint16_t word, boot_info_t *i)
{
    if ((word & 0xFF00u) != BOOT_INFO_MARK || (word & 0x00E0u) != 0u) { return false; }
    i->slot = (uint8_t)(word & 1u);
    i->trial = (word & 2u) != 0u;
    i->rolled_back = (word & 4u) != 0u;
    i->reset_by_watchdog = (word & 8u) != 0u;
    i->power_on_reset = (word & 16u) != 0u;
    return true;
}

#endif
