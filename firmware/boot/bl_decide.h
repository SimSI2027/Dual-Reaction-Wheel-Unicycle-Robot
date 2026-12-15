/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * What the bootloader does at a reset (07-bootloader, "At every reset") and
 * how the update commands change the boot state. Pure logic: the caller reads
 * the journal, asks here, writes the new state to the journal BEFORE acting on
 * the answer, and goes to update mode if that write fails.
 *
 * 07-bootloader (firmware/QUESTIONS.md Q10, answered):
 *  - a slot is started only if it was confirmed once, or is on trial; an image
 *    that was merely uploaded is never a fallback;
 *  - a trial gets three starts, one if the watchdog fired after it;
 *  - an empty or unreadable journal, or no startable slot, means update mode.
 */
#ifndef BL_DECIDE_H
#define BL_DECIDE_H

#include "bl_journal.h"

/* Request words the firmware leaves in the backup register before a reset. */
#define BL_REQUEST_NONE     0x0000u
#define BL_REQUEST_UPDATE   0x5550u  /* command 50: stay in the bootloader */
#define BL_REQUEST_CONFIRM  0x4F4Bu  /* the trial image passed its self-test (BL-4) */

#define BL_MAX_TRIAL_STARTS 3u

typedef enum { BL_ACT_START = 1, BL_ACT_UPDATE = 2 } bl_action_t;
typedef enum { BL_WHY_NONE = 0, BL_WHY_REQUESTED = 1, BL_WHY_BUTTON = 2, BL_WHY_NO_IMAGE = 3 } bl_why_t;

typedef struct {
    bool       journal_valid;
    bl_state_t state;                           /* if journal_valid */
    uint16_t   request;                         /* backup register word; the caller clears the register at once */
    bool       button_held;                     /* held for 3 s from power-on */
    bool     (*slot_ok)(void *ctx, uint8_t slot); /* step 6: header, vectors and hash of that slot */
    void      *ctx;
    bool       reset_by_watchdog;               /* this reset was the watchdog's (step 4) */
} bl_decide_in_t;

typedef struct {
    bl_action_t action;
    uint8_t     slot;          /* BL_ACT_START: which one */
    bl_why_t    why;           /* BL_ACT_UPDATE: why */
    bool        state_changed; /* write `state` to the journal before acting */
    bl_state_t  state;
    bool        trial;         /* the started slot is on trial: the firmware refuses starts until confirmed */
    bool        rolled_back;   /* a trial or a damaged slot was given up at this reset: note for the firmware (flag 2048) */
} bl_decision_t;

void bl_decide(const bl_decide_in_t *in, bl_decision_t *out);

/* Update protocol, state changes. Each returns false, changing nothing, when BL-6 forbids it. */
bool bl_state_begin(bl_state_t *st, uint8_t slot);    /* before the slot is erased */
bool bl_state_activate(bl_state_t *st, uint8_t slot); /* after "end" verified it, signature included */

#endif
