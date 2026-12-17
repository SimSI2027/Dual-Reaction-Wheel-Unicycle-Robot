/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/* SF-8, the added half (S7): which gyro readings are samples at all. */
#include "modules.h"
#include "t.h"

static bool take(int x, int y, int z)
{
    const int16_t g[3] = {(int16_t)x, (int16_t)y, (int16_t)z};
    return sample_good(g);
}

int main(void)
{
    for (int axis = 0; axis < 3; axis++) {
        for (int way = -1; way <= 1; way += 2) {
            int v[3] = {100, -50, 30};
            sample_init();
            CHECK(take(v[0], v[1], v[2])); /* the first one has nothing to be compared with */
            v[axis] += way * SF8_STEP_COUNTS;
            CHECK(take(v[0], v[1], v[2])); /* 150 deg/s is allowed */
            v[axis] += way * (SF8_STEP_COUNTS + 1);
            CHECK(!take(v[0], v[1], v[2])); /* more is not */
            v[axis] -= way * (SF8_STEP_COUNTS + 1);
            CHECK(take(v[0], v[1], v[2])); /* and the next true one is, compared with the last good one */
            /* a level that stays: three refused, the fourth too (it stops a run), then believed */
            v[axis] -= way * 8000;
            for (int i = 0; i < SF8_MISSING_TICKS; i++) { CHECK(!take(v[0], v[1], v[2])); }
            CHECK(take(v[0], v[1], v[2]));
            CHECK(take(v[0], v[1], v[2]));
        }
    }
    /* full scale to full scale: no overflow */
    sample_init();
    CHECK(take(32767, -32768, 0));
    CHECK(!take(-32768, 32767, 0));
    /* a fall on the mat, 39 deg/s between samples as recorded, and five times that rate */
    sample_init();
    for (int i = 0; i < 40; i++) { CHECK(take(i * 640, 0, 0)); }
    return t_done("sample");
}
