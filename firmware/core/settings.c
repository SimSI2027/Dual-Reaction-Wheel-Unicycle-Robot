/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The 15 gains, the two belt settings, the zeros and the features in use (RAM). CT-16 to CT-18, ST-3.
 * The meaning, unit, value and bounds of each slot: docs/firmware/GAINS.md.
 *
 * How the values were found: docs/firmware/CONTROL.md.
 * No safety rule reads any of them (CT-16).
 */
#include <string.h>

#include "modules.h"

typedef struct { uint32_t lo, hi, def; } gain_t;

static const gain_t GAIN[SETTINGS_GAINS] = {
    /* page 1: sideways balance (reaction wheels, differential) */
    {360, 1080, 720}, {450, 1350, 900}, {300, 900, 600}, {0, 800, 100}, {0, 30, 10},
    /* page 2: front-to-back balance and drive (drive wheel) */
    {310, 930, 620}, {280, 840, 560}, {100, 300, 200}, {0, 500, 250}, {0, 900, 300},
    /* page 3: heading (reaction wheels, common) and turns */
    {20, 90, 60}, {10, 100, 20}, {0, 10, 10}, {10, 90, 90}, {5, 30, 25},
};

/* Page 6: the slack of the drive belt in 0.1 counts of its encoder (0: none, no take-up); the drive command's largest change a tick.
   3.0.0 (F19): 1.0 count, not 8.5: the belt has a tension wheel now (flight 6), and what is here is only where the law's own belief begins (CT-38). */
static const struct { uint16_t lo, hi, def; } BELT[SETTINGS_BELT] = {{0, 200, 10}, {250, 1000, 380}};

#define ZERO_ROLL_CD    300
#define ZERO_PITCH_CD   100
#define ZERO_RANGE_CD   200  /* within 2 deg of the factory zeros (QUESTIONS Q18) */
#define FEATURE_BITS    7u

static settings_t in_use;

void settings_bounds(uint8_t slot, uint32_t *lo, uint32_t *hi, uint32_t *def)
{
    const gain_t *g = &GAIN[slot < SETTINGS_GAINS ? slot : 0];
    *lo = g->lo;
    *hi = g->hi;
    *def = g->def;
}

void settings_belt_bounds(uint8_t slot, uint32_t *lo, uint32_t *hi, uint32_t *def)
{
    const uint8_t i = slot < SETTINGS_BELT ? slot : 0;
    *lo = BELT[i].lo;
    *hi = BELT[i].hi;
    *def = BELT[i].def;
}

void settings_defaults(settings_t *s)
{
    memset(s, 0, sizeof *s); /* padding too: records compare byte for byte */
    for (int i = 0; i < SETTINGS_GAINS; i++) { s->gain[i] = GAIN[i].def; }
    s->zero_roll_cd = ZERO_ROLL_CD;
    s->zero_pitch_cd = ZERO_PITCH_CD;
    for (int i = 0; i < SETTINGS_BELT; i++) { s->belt[i] = BELT[i].def; }
    s->features = FEATURE_BITS;
}

static bool gain_in_bounds(uint8_t slot, uint32_t v) { return v >= GAIN[slot].lo && v <= GAIN[slot].hi; }

static bool zeros_in_range(int32_t roll_cd, int32_t pitch_cd)
{
    return roll_cd >= ZERO_ROLL_CD - ZERO_RANGE_CD && roll_cd <= ZERO_ROLL_CD + ZERO_RANGE_CD
        && pitch_cd >= ZERO_PITCH_CD - ZERO_RANGE_CD && pitch_cd <= ZERO_PITCH_CD + ZERO_RANGE_CD;
}

bool settings_in_bounds(const settings_t *s)
{
    for (uint8_t i = 0; i < SETTINGS_GAINS; i++) {
        if (!gain_in_bounds(i, s->gain[i])) { return false; }
    }
    for (uint8_t i = 0; i < SETTINGS_BELT; i++) {
        if (s->belt[i] < BELT[i].lo || s->belt[i] > BELT[i].hi) { return false; }
    }
    return zeros_in_range(s->zero_roll_cd, s->zero_pitch_cd) && s->features <= FEATURE_BITS;
}

void settings_init(void) { settings_defaults(&in_use); }

const settings_t *settings_get(void) { return &in_use; }

bool settings_set_gain(uint8_t slot, uint32_t value)
{
    if (slot >= SETTINGS_GAINS || !gain_in_bounds(slot, value)) { return false; }
    in_use.gain[slot] = value;
    return true;
}

bool settings_set_zeros(int16_t roll_cd, int16_t pitch_cd)
{
    if (!zeros_in_range(roll_cd, pitch_cd)) { return false; }
    in_use.zero_roll_cd = roll_cd;
    in_use.zero_pitch_cd = pitch_cd;
    return true;
}

bool settings_set_features(uint16_t features)
{
    if (features > FEATURE_BITS) { return false; }
    in_use.features = features;
    return true;
}

void settings_factory(void)
{
    uint16_t features = in_use.features;
    settings_defaults(&in_use);
    in_use.features = features;
}

bool settings_apply(const settings_t *s)
{
    if (!settings_in_bounds(s)) { return false; }
    memcpy(&in_use, s, sizeof in_use);
    return true;
}
