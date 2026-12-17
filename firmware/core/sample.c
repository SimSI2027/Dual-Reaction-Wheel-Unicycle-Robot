/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * Is this sensor sample one a body can have made? (SF-8, added in S7.)
 * The angles are summed up from the gyro: one false reading would put them
 * degrees off for seconds. A reading too far from the last good one is refused
 * and the tick counts as one without a sample.
 */
#include <string.h>

#include "modules.h"

static struct {
    bool    have;
    int16_t last[3];
    uint8_t refused; /* in a row */
} s;

void sample_init(void) { memset(&s, 0, sizeof s); }

bool sample_good(const int16_t gyro[3])
{
    bool near = true;
    for (int i = 0; i < 3; i++) {
        const int32_t d = (int32_t)gyro[i] - s.last[i];
        near = near && d <= SF8_STEP_COUNTS && d >= -SF8_STEP_COUNTS;
    }
    if (s.have && !near && s.refused < SF8_MISSING_TICKS) {
        s.refused++; /* the fourth in a row stops a run; after it the new readings are believed again */
        return false;
    }
    s.have = true;
    s.refused = 0;
    memcpy(s.last, gyro, sizeof s.last);
    return true;
}
