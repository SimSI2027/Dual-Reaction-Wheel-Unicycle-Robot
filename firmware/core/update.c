/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "update.h"

uint16_t update_request(const update_in_t *in)
{
    if (!in->may_reset) { return BL_REQUEST_NONE; }
    if (in->update_asked) { return BL_REQUEST_UPDATE; }
    if (in->trial && in->ticks >= UPDATE_CONFIRM_TICKS && in->valid_frames > 0u && in->self_test_ok && in->settings_read) {
        return BL_REQUEST_CONFIRM;
    }
    return BL_REQUEST_NONE;
}
