/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* F1 review: what the bootloader's own decision code does with the image of bench day 2 (slot A on trial, nothing confirmed). */
#include <stdio.h>
#include "bl_decide.h"
static bool ok(void *c, uint8_t s) { (void)c; (void)s; return true; }
int main(void)
{
    bl_decide_in_t in = {0};
    bl_decision_t d;
    in.journal_valid = true;
    in.state.confirmed = BL_SLOT_NONE; in.state.trial = BL_SLOT_A; in.state.trial_starts = 0;
    in.state.slot_flags[0] = BL_FLAG_NEVER_CONFIRMED; in.state.slot_flags[1] = 0;
    in.slot_ok = ok;
    const char *what[] = {"the reset that leaves the ROM loader", "a reset by the reset pin (a serial port opened)", "a switch-on", "a switch-on"};
    for (int i = 0; i < 4; i++) {
        bl_decide(&in, &d);
        printf("reset %d (%s): %s, trial starts counted %u, rolled back %d\n", i + 1, what[i],
               d.action == BL_ACT_START ? "firmware started" : "UPDATE MODE, nothing started", d.state.trial_starts, d.rolled_back);
        in.state = d.state;
    }
    /* the same image, on trial, and somebody in range sends "begin" for slot A while the bootloader waits (button held 3 s at power-on) */
    bl_state_t st = {0};
    st.confirmed = BL_SLOT_NONE; st.trial = BL_SLOT_A; st.slot_flags[0] = BL_FLAG_NEVER_CONFIRMED;
    printf("begin for the slot on trial, no key built in: %s\n", bl_state_begin(&st, BL_SLOT_A) ? "accepted: the slot is erased" : "refused");
    st.confirmed = BL_SLOT_A; st.trial = BL_SLOT_NONE; st.slot_flags[0] = 0;
    printf("begin for the confirmed slot: %s\n", bl_state_begin(&st, BL_SLOT_A) ? "accepted" : "refused");
    /* one watchdog reset during the trial */
    in.state.confirmed = BL_SLOT_NONE; in.state.trial = BL_SLOT_A; in.state.trial_starts = 1; in.state.slot_flags[0] = BL_FLAG_NEVER_CONFIRMED;
    in.reset_by_watchdog = true;
    bl_decide(&in, &d);
    printf("a watchdog reset after the first trial start: %s\n", d.action == BL_ACT_START ? "firmware started" : "UPDATE MODE, nothing started");
    return 0;
}
