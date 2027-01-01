/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "bl_decide.h"

static bool is_slot(uint8_t slot) { return bl_is_slot(slot); }

static void give_up_trial(bl_decision_t *out)
{
    out->state.slot_flags[out->state.trial] |= BL_FLAG_BAD;
    out->state.trial = BL_SLOT_NONE;
    out->state.trial_starts = 0;
    out->state_changed = true;
    out->rolled_back = true;
}

void bl_decide(const bl_decide_in_t *in, bl_decision_t *out)
{
    bl_state_t *st = &out->state;

    out->action = BL_ACT_UPDATE;
    out->slot = BL_SLOT_NONE;
    out->why = BL_WHY_NONE;
    out->state_changed = false;
    out->trial = false;
    out->rolled_back = false;
    if (in->journal_valid) { *st = in->state; }
    else { bl_state_empty(st); }

    /* BL-4: the trial image confirmed itself. Only an image that was really started on trial can. */
    if (in->request == BL_REQUEST_CONFIRM && is_slot(st->trial) && st->trial_starts > 0u) {
        st->confirmed = st->trial;
        st->slot_flags[st->trial] = 0;
        st->trial = BL_SLOT_NONE;
        st->trial_starts = 0;
        out->state_changed = true;
    }

    /* Step 2: update mode on request or by the button. */
    if (in->request == BL_REQUEST_UPDATE || in->button_held) {
        out->why = in->button_held ? BL_WHY_BUTTON : BL_WHY_REQUESTED;
        return;
    }

    /* Steps 3 and 4: a slot on trial gets three starts, one if the watchdog fired; then it did not confirm itself. */
    if (is_slot(st->trial)) {
        uint8_t t = st->trial;
        bool hung = in->reset_by_watchdog && st->trial_starts > 0u;
        if (!hung && st->trial_starts < BL_MAX_TRIAL_STARTS && (st->slot_flags[t] & BL_FLAG_BAD) == 0u && in->slot_ok(in->ctx, t)) {
            st->trial_starts++;
            out->state_changed = true;
            out->action = BL_ACT_START;
            out->slot = t;
            out->trial = true;
            return;
        }
        give_up_trial(out);
    }

    /* Step 5: the confirmed slot. Step 6: if it fails its check it is bad, and there is no other (3.9.0: one slot): update mode. */
    if (is_slot(st->confirmed)) {
        uint8_t c = st->confirmed;
        if ((st->slot_flags[c] & BL_FLAG_BAD) == 0u) {
            if (in->slot_ok(in->ctx, c)) {
                out->action = BL_ACT_START;
                out->slot = c;
                return;
            }
            st->slot_flags[c] |= BL_FLAG_BAD;
            out->state_changed = true;
        }
    }
    out->why = BL_WHY_NO_IMAGE;
}

bool bl_state_begin(bl_state_t *st, uint8_t slot)
{
    if (!is_slot(slot)) { return false; }
    /* BL-6 as it is from 3.9.0 on: there is one slot, so an upload takes the place of the program that runs. From here on nothing is confirmed:
     * whatever a power cut leaves, the bootloader starts nothing and waits for the upload again. */
    if (slot == st->confirmed) { st->confirmed = BL_SLOT_NONE; }
    if (slot == st->trial) {
        st->trial = BL_SLOT_NONE;
        st->trial_starts = 0;
    }
    st->slot_flags[slot] = BL_FLAG_NEVER_CONFIRMED;
    return true;
}

bool bl_state_activate(bl_state_t *st, uint8_t slot)
{
    if (!is_slot(slot) || slot == st->confirmed) { return false; }   /* confirmed: nothing was uploaded since */
    if ((st->slot_flags[slot] & BL_FLAG_BAD) != 0u) { return false; }
    st->trial = slot;
    st->trial_starts = 0;
    return true;
}
