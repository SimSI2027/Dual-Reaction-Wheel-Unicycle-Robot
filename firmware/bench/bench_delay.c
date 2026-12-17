/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
#include "bench_delay.h"

/* The wheel's speed at time t (ticks). Row k holds the way from k - 1 to k: the speed in the middle of the two. */
static float speed_at(const bench_row_t *rows, int wheel, float t)
{
    const float x = t + 0.5f;
    int i = (int)x;
    if ((float)i > x) { i--; }
    const float part = x - (float)i;
    return (float)rows[i].turned[wheel] * (1.0f - part) + (float)rows[i + 1].turned[wheel] * part;
}

void bench_delay_add(bench_delay_t *d, const bench_row_t *rows, int n, int lead, int wheel)
{
    float rest[3] = {0.0f, 0.0f, 0.0f};
    for (int k = 0; k < lead; k++) {
        for (int i = 0; i < 3; i++) { rest[i] += (float)rows[k].gyro[i] / (float)lead; }
    }
    for (int k = DELAY_MARGIN; k < n - DELAY_MARGIN; k++) {
        float g[3];
        for (int i = 0; i < 3; i++) {
            g[i] = (float)rows[k].gyro[i] - rest[i];
            d->gg += g[i] * g[i];
        }
        for (int s = 0; s < DELAY_STEPS; s++) {
            const float w = speed_at(rows, wheel, (float)k - (float)(s + DELAY_FIRST) * 0.1f);
            d->ww[wheel][s] += w * w;
            for (int i = 0; i < 3; i++) { d->gw[wheel][i][s] += g[i] * w; }
        }
    }
    d->pulses++;
}

bench_delay_result_t bench_delay_result(const bench_delay_t *d)
{
    bench_delay_result_t r = {0, 0, d->pulses};
    float best = 0.0f;
    for (int s = 0; s < DELAY_STEPS; s++) {
        float explained = 0.0f;
        for (int wheel = 0; wheel < 2; wheel++) {
            if (d->ww[wheel][s] <= 0.0f) { continue; }
            for (int i = 0; i < 3; i++) { explained += d->gw[wheel][i][s] * d->gw[wheel][i][s] / d->ww[wheel][s]; }
        }
        if (explained > best) {
            best = explained;
            r.half_ms = s + DELAY_FIRST;
        }
    }
    if (d->gg > 0.0f) { r.percent = (int)(100.0f * best / d->gg); }
    return r;
}
