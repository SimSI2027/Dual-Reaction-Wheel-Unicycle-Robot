/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The firmware's side of an update: when to reset into the bootloader
 * (command 50) and when a trial image may confirm itself (07-bootloader
 * BL-4). The firmware never writes flash: it leaves a word and resets.
 */
#ifndef FW_UPDATE_H
#define FW_UPDATE_H

#include "boot_info.h"
#include "fw_defs.h"

#define UPDATE_CONFIRM_TICKS (30u * TICK_HZ) /* BL-4: 30 s without a watchdog reset */

typedef struct {
    bool     update_asked;   /* command 50 was taken */
    bool     trial;          /* running unconfirmed */
    uint32_t ticks;          /* since this firmware started */
    uint32_t valid_frames;   /* received on the Bluetooth link */
    bool     self_test_ok;   /* clock and angle sensor working */
    bool     settings_read;  /* the attempt to read the EEPROM is over (Q19) */
    bool     may_reset;      /* motors off, lying still for 2 s, nothing being saved (SF-19) */
} update_in_t;

/* The request word to leave before resetting; BL_REQUEST_NONE = carry on. */
uint16_t update_request(const update_in_t *in);

#endif
